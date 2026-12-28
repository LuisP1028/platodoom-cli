"""Autonomous standalone AFK RSI loop (`platodoom rsi afk` / `watch`) under `~/.platodoom/rsi/`.

Hard Invariants:
  - Single-instance PID flock (`state/.afk.lock`) prevents concurrent daemon collisions.
  - Empty discovery fast-path exits/sleeps in `< 1.0 s` with `0` Colab boots and `0` LLM calls.
  - Defaults to 1 filtered file -> 1 scorer chat per session, Colab-only (`$0` AGY quota),
    parallel scoring (`concurrency >= 2`), immediate per-conversation checkpointing, resume queue
    on drops/429s, and isolated `--dry-run` proposal staging (never mutating `main`, live
    `~/.platodoom/skills/`, `~/.rsi/`, or `myCastle`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
from pathlib import Path
import signal
import threading
import time
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple

from .config import DEFAULT_MODEL_ALIAS, RsiPaths, resolve_rsi_paths
from .extract import discover_platodoom_sessions, run_extract_stage
from .fs_utils import create_run_logger, ensure_dir_cached, generate_run_id
from .improve import run_improve_stage
from .omp_runner import ColabEndpointManager
from .score import run_score_stage
from .state import (
    afk_instance_lock,
    clear_provider_cooldown,
    flush_watermark_queue,
    is_provider_in_cooldown,
    load_resume_queue,
    load_unreviewed_failures,
    load_watermark,
    write_afk_status,
)
from scripts.provision_colab_serving import discover_warm_colab_endpoints


@dataclass
class AfkLoopConfig:
    interval_sec: float = 60.0
    once: bool = False
    max_cycles: Optional[int] = None
    warm_only: bool = False
    failover: str = "queue"
    improve_threshold: int = 3
    max_staleness_sec: Optional[float] = 86400.0
    dry_run: bool = True
    sources: str = "platodoom,sandcastle"
    include_recent: bool = False
    scan_roots: Tuple[Path, ...] = field(default_factory=tuple)


def _should_trigger_improve(
    unreviewed_doc: Mapping[str, Any],
    *,
    improve_threshold: int,
    max_staleness_sec: Optional[float],
    current_run_fail_count: int,
    once: bool,
) -> bool:
    entries = unreviewed_doc.get("entries") or []
    total_unreviewed = len(entries)
    if total_unreviewed == 0 and current_run_fail_count == 0:
        return False
    if once and current_run_fail_count > 0:
        return True
    if improve_threshold > 0 and (total_unreviewed >= improve_threshold or current_run_fail_count >= improve_threshold):
        return True
    if max_staleness_sec is not None and max_staleness_sec > 0 and total_unreviewed > 0:
        last_rev = unreviewed_doc.get("last_reviewed_at")
        if not isinstance(last_rev, str) or not last_rev:
            first_rec = entries[0].get("recorded_at") if isinstance(entries[0], Mapping) else None
            ref_ts = first_rec
        else:
            ref_ts = last_rev
        if isinstance(ref_ts, str) and ref_ts:
            try:
                norm = ref_ts[:-1] + "+00:00" if ref_ts.endswith("Z") else ref_ts.replace(" ", "T")
                dt = datetime.fromisoformat(norm)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age_sec = (datetime.now(timezone.utc) - dt).total_seconds()
                if age_sec >= max_staleness_sec:
                    return True
            except ValueError:
                pass
    return False


def run_afk_cycle(
    opts: Any,
    afk_cfg: AfkLoopConfig,
    *,
    paths: Optional[RsiPaths] = None,
    endpoint_mgr_factory: Optional[Callable[..., ColabEndpointManager]] = None,
    active_session: Optional[Any] = None,
    attached_endpoint: Optional[Mapping[str, Any]] = None,
    logger: Optional[Any] = None,
    cancel_event: Optional[threading.Event] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Executes one complete standalone AFK RSI cycle.

    Fast-exits in `< 1.0 s` with `0` Colab boots and `0` LLM calls when no eligible new chats
    or queued sessions exist and unreviewed failures are below threshold.
    """
    eff_env = os.environ if env is None else env
    eff_paths = paths or resolve_rsi_paths(env=eff_env)
    eff_cancel = cancel_event or threading.Event()
    started = time.perf_counter()

    wm_bundle = load_watermark(eff_paths)
    scored_set = wm_bundle["scored_set"]
    internal_set = wm_bundle["internal_set"]
    resume_doc = load_resume_queue(eff_paths)
    queued_items = list(resume_doc.get("items") or ())
    unreviewed_doc = load_unreviewed_failures(eff_paths)

    # Fast zero-LLM discovery probe before creating a run dir or touching Colab
    quick_plato = discover_platodoom_sessions(
        scan_roots=afk_cfg.scan_roots,
        since_ms=0.0,
        include_recent=afk_cfg.include_recent,
        paths=eff_paths,
        env=eff_env,
        cancel_event=eff_cancel,
    )
    force_rescore = bool(getattr(opts, "force_rescore", False))
    new_plato_eligible = [
        s
        for s in quick_plato["sessions"]
        if s["session_id"] not in internal_set
        and (force_rescore or s["session_id"] not in scored_set)
    ]

    want_improve_backlog = _should_trigger_improve(
        unreviewed_doc,
        improve_threshold=afk_cfg.improve_threshold,
        max_staleness_sec=afk_cfg.max_staleness_sec,
        current_run_fail_count=0,
        once=False,
    )

    if not new_plato_eligible and not queued_items and not want_improve_backlog and "sandcastle" not in afk_cfg.sources:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return {
            "action": "idle_noop",
            "run_id": None,
            "eligible": 0,
            "scored": 0,
            "failed_entries": 0,
            "colab_boots": 0,
            "llm_calls": 0,
            "elapsed_ms": elapsed_ms,
        }

    # Provider cooldown / cold-boot circuit-breaker fast-path BEFORE creating any run dir
    fleet = str(getattr(opts, "fleet", "colab") or "colab")
    if fleet == "colab" and active_session is None and attached_endpoint is None:
        colab_cd = is_provider_in_cooldown("platodoom-colab", paths=eff_paths)
        if colab_cd.get("blocked"):
            warm_recovered = False
            try:
                warm_probe = discover_warm_colab_endpoints(
                    repo_dir=eff_paths.rsi_home,
                    target_model=str(getattr(opts, "model", DEFAULT_MODEL_ALIAS) or DEFAULT_MODEL_ALIAS),
                    required_gpu_tier=getattr(opts, "gpu", None),
                    allow_leased_switch=False,
                    probe_timeout_sec=1.2,
                    env=dict(eff_env),
                )
                w_cand = warm_probe.get("candidate") if isinstance(warm_probe, Mapping) else None
                if (
                    isinstance(warm_probe, Mapping)
                    and warm_probe.get("match_type") == "exact_model_loaded"
                    and isinstance(w_cand, Mapping)
                    and w_cand.get("endpoint_url")
                ):
                    clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_paths)
                    warm_recovered = True
            except Exception:
                warm_recovered = False
            if not warm_recovered:
                elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
                return {
                    "action": "cooldown_paused",
                    "run_id": None,
                    "eligible": len(new_plato_eligible),
                    "scored": 0,
                    "failed_entries": 0,
                    "colab_boots": 0,
                    "llm_calls": 0,
                    "reason_code": colab_cd.get("reason_code") or colab_cd.get("reason"),
                    "next_retry_at": colab_cd.get("next_retry_at"),
                    "circuit_open": bool(colab_cd.get("circuit_breaker_tripped")),
                    "elapsed_ms": elapsed_ms,
                }

    run_id = str(getattr(opts, "run_id", None) or generate_run_id())
    run_dir = eff_paths.runs_dir / run_id
    ensure_dir_cached(eff_paths.state_dir)
    ensure_dir_cached(eff_paths.runs_dir)
    ensure_dir_cached(eff_paths.logs_dir)

    cycle_logger = logger or create_run_logger(eff_paths.logs_dir / f"{run_id}.log")
    owns_logger = logger is None

    # Step 1: Extract + FS-011 zero-LLM filter + 3-pass secret scrub (0 Colab boots, 0 LLM calls)
    try:
        manifest = run_extract_stage(
            run_id=run_id,
            mode=str(getattr(opts, "mode", "weekly") or "weekly"),
            since=getattr(opts, "since", None) or "2020-01-01",
            limit=getattr(opts, "limit", None),
            session_filter=getattr(opts, "session_filter", None),
            force_rescore=force_rescore,
            no_watermark=bool(getattr(opts, "no_watermark", False)),
            logger=cycle_logger,
            cancel_event=eff_cancel,
            paths=eff_paths,
            sources=afk_cfg.sources,
            include_recent=afk_cfg.include_recent,
            scan_roots=afk_cfg.scan_roots,
            env=eff_env,
        )

        selected_sessions = list(manifest.get("sessions") or ())
        if not selected_sessions and not want_improve_backlog:
            # Clean empty run dir if nothing was selected
            try:
                (run_dir / "manifest.json").unlink(missing_ok=True)
                if run_dir.exists() and not any(run_dir.iterdir()):
                    run_dir.rmdir()
            except OSError:
                pass
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return {
                "action": "idle_noop",
                "run_id": None,
                "eligible": 0,
                "scored": 0,
                "failed_entries": 0,
                "colab_boots": 0,
                "llm_calls": 0,
                "elapsed_ms": elapsed_ms,
            }

        # Build lazy endpoint manager (borrows warm GPU first; respects --warm-only / auto_provision=False)
        model_alias = str(getattr(opts, "model", DEFAULT_MODEL_ALIAS) or DEFAULT_MODEL_ALIAS)
        model_explicit = bool(getattr(opts, "model_explicit", False))
        gpu_tier = getattr(opts, "gpu", None)
        mgr_kwargs: Dict[str, Any] = {
            "model_alias": model_alias,
            "gpu_tier": gpu_tier,
            "workspace_dir": eff_paths.rsi_home,
            "logger": cycle_logger,
            "active_session": active_session,
            "attached_endpoint": attached_endpoint,
            "env": eff_env,
            "auto_provision": not afk_cfg.warm_only,
            "model_explicit": model_explicit,
        }
        endpoint_mgr = (
            endpoint_mgr_factory(**mgr_kwargs)
            if endpoint_mgr_factory is not None
            else ColabEndpointManager(**mgr_kwargs)
        )

        score_index: Optional[Dict[str, Any]] = None
        improve_res: Optional[Dict[str, Any]] = None
        try:
            # Bind cycle-specific opts for Step 2 / Step 3
            setattr(opts, "run_id", run_id)
            setattr(opts, "single_chat", not bool(getattr(opts, "separate_scorers", False)))
            setattr(opts, "failover", afk_cfg.failover)
            setattr(opts, "dry_run", afk_cfg.dry_run)

            if selected_sessions:
                score_index = run_score_stage(
                    opts,
                    manifest,
                    endpoint_mgr,
                    cycle_logger,
                    eff_cancel,
                    paths=eff_paths,
                    env=eff_env,
                )

            current_fails = (
                sum(1 for e in (score_index.get("entries") or ()) if isinstance(e, Mapping) and e.get("status") == "FAIL")
                if isinstance(score_index, dict)
                else 0
            )
            endpoint_paused = score_index.get("endpoint_paused") if isinstance(score_index, dict) else None
            quota_paused = score_index.get("quota_paused") if isinstance(score_index, dict) else None

            fresh_unreviewed = load_unreviewed_failures(eff_paths)
            should_improve = (
                not endpoint_paused
                and not quota_paused
                and not eff_cancel.is_set()
                and _should_trigger_improve(
                    fresh_unreviewed,
                    improve_threshold=afk_cfg.improve_threshold,
                    max_staleness_sec=afk_cfg.max_staleness_sec,
                    current_run_fail_count=current_fails,
                    once=afk_cfg.once,
                )
            )
            if should_improve:
                eff_score_index = score_index or {
                    "run_id": run_id,
                    "entries": [
                        {**dict(e), "status": "FAIL"}
                        for e in (fresh_unreviewed.get("entries") or ())
                        if isinstance(e, Mapping)
                    ],
                }
                improve_res = run_improve_stage(
                    opts,
                    eff_score_index,
                    endpoint_mgr,
                    cycle_logger,
                    eff_cancel,
                    paths=eff_paths,
                    standalone=True,
                )

            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return {
                "action": "paused" if (endpoint_paused or quota_paused) else "completed",
                "run_id": run_id,
                "eligible": len(selected_sessions),
                "scored": int((score_index or {}).get("session_count") or 0),
                "failed_entries": current_fails,
                "endpoint_paused": endpoint_paused,
                "quota_paused": quota_paused,
                "improve_result": improve_res,
                "elapsed_ms": elapsed_ms,
            }
        finally:
            endpoint_mgr.release()
    finally:
        if owns_logger:
            cycle_logger.close()


def run_afk_loop(
    opts: Any,
    afk_cfg: AfkLoopConfig,
    *,
    paths: Optional[RsiPaths] = None,
    endpoint_mgr_factory: Optional[Callable[..., ColabEndpointManager]] = None,
    active_session: Optional[Any] = None,
    attached_endpoint: Optional[Mapping[str, Any]] = None,
    output_fn: Optional[Callable[[str], None]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """Runs the standalone autonomous AFK RSI loop with single-instance locking and SIGINT/SIGTERM handling."""
    eff_env = os.environ if env is None else env
    eff_paths = paths or resolve_rsi_paths(env=eff_env)
    ensure_dir_cached(eff_paths.state_dir)
    ensure_dir_cached(eff_paths.logs_dir)

    afk_logger = create_run_logger(eff_paths.logs_dir / "afk.log", quiet=bool(output_fn))
    cancel_event = threading.Event()

    def _emit(msg: str) -> None:
        if output_fn is not None:
            output_fn(msg)
        else:
            afk_logger.info(msg)

    prev_signals: Dict[int, Any] = {}
    if threading.current_thread() is threading.main_thread():
        def _on_stop(signum: int, _frame: Any) -> None:
            if not cancel_event.is_set():
                afk_logger.warn(f"[afk] Received signal {signum}; shutting down AFK loop cleanly...")
                cancel_event.set()

        for sig_name in ("SIGINT", "SIGTERM"):
            sig_num = getattr(signal, sig_name, None)
            if sig_num is not None:
                try:
                    prev_signals[sig_num] = signal.signal(sig_num, _on_stop)
                except (ValueError, OSError):
                    pass

    cycles_run = 0
    exit_code = 0
    try:
        with afk_instance_lock(eff_paths):
            write_afk_status(
                {
                    "state": "starting",
                    "cycles": 0,
                    "rsi_home": str(eff_paths.rsi_home),
                    "warm_only": afk_cfg.warm_only,
                    "failover": afk_cfg.failover,
                },
                paths=eff_paths,
            )
            while not cancel_event.is_set():
                cycles_run += 1
                write_afk_status(
                    {
                        "state": "running",
                        "cycles": cycles_run,
                        "rsi_home": str(eff_paths.rsi_home),
                    },
                    paths=eff_paths,
                )
                try:
                    # Reset per-cycle run_id unless explicit --once + --run-id was passed
                    if cycles_run > 1:
                        setattr(opts, "run_id", None)
                    res = run_afk_cycle(
                        opts,
                        afk_cfg,
                        paths=eff_paths,
                        endpoint_mgr_factory=endpoint_mgr_factory,
                        active_session=active_session,
                        attached_endpoint=attached_endpoint,
                        logger=afk_logger,
                        cancel_event=cancel_event,
                        env=eff_env,
                    )
                    write_afk_status(
                        {
                            "state": "idle" if res["action"] == "idle_noop" else res["action"],
                            "cycles": cycles_run,
                            "last_cycle": res,
                            "rsi_home": str(eff_paths.rsi_home),
                        },
                        paths=eff_paths,
                    )
                    _emit(
                        f"[platodoom rsi afk] cycle={cycles_run} action={res['action']} "
                        f"eligible={res['eligible']} scored={res['scored']} ({res['elapsed_ms']}ms)"
                    )
                    if (
                        afk_cfg.once
                        and res.get("endpoint_paused")
                        and afk_cfg.failover == "fail-fast"
                    ):
                        exit_code = 1
                except Exception as exc:
                    afk_logger.error(f"[afk] Cycle {cycles_run} failed: {exc}")
                    write_afk_status(
                        {
                            "state": "error",
                            "cycles": cycles_run,
                            "last_error": str(exc),
                            "rsi_home": str(eff_paths.rsi_home),
                        },
                        paths=eff_paths,
                    )
                    if afk_cfg.once:
                        exit_code = 1
                        break

                if afk_cfg.once:
                    break
                if afk_cfg.max_cycles is not None and cycles_run >= afk_cfg.max_cycles:
                    break

                write_afk_status(
                    {
                        "state": "sleeping",
                        "cycles": cycles_run,
                        "interval_sec": afk_cfg.interval_sec,
                        "rsi_home": str(eff_paths.rsi_home),
                    },
                    paths=eff_paths,
                )
                cancel_event.wait(timeout=max(0.1, float(afk_cfg.interval_sec)))

            write_afk_status(
                {
                    "state": "stopped",
                    "cycles": cycles_run,
                    "rsi_home": str(eff_paths.rsi_home),
                },
                paths=eff_paths,
            )
        return exit_code
    except RuntimeError as lock_err:
        _emit(f"[platodoom rsi afk] {lock_err}")
        return 1
    finally:
        for sig_num, prev_h in prev_signals.items():
            try:
                signal.signal(sig_num, prev_h)
            except (ValueError, OSError):
                pass
        try:
            flush_watermark_queue()
        except Exception:
            pass
        afk_logger.close()
