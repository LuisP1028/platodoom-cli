"""Always-on event-driven AFK Software Factory Daemon (`platodoom afk on|start`).

Unites:
- Exclusive POSIX PID lock (`afk.lock`) with live-PID contention fail-fast & stale recovery
- Crash-recovery orphan PGID sweep + interrupted active-turn front re-enqueue
- Owner-only Telegram long-poll loop wired to `TelegramRuntimeHooks` (with live same-batch config refresh!)
- Optional HMAC-SHA256 `WebhookServer` + isolated `TunnelSupervisor` (cleanly degrades when unconfigured)
- `LocalWatchers`, `ChoreCalendarTicker`, `SleepWakeMonitor` (clean cancellation without penalty)
- Concurrency-1 `EventQueue` consumer executing `execute_turn_for_signal` / `trigger_explicit_rsi_review`
- Clean `SIGTERM`/`SIGINT` teardown (`<= 15s`, `0` stray factory PIDs, `0` interference with unrelated processes)
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import signal as _signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.chores import ChoreCalendarTicker
from platodoom.afk.config_schema import ensure_default_afk_configs
from platodoom.afk.coordinator import (
    collect_afk_status_snapshot,
    correlate_human_feedback_events,
    execute_turn_for_signal,
    try_recover_warm_colab_outage,
)
from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.git_gh import list_recent_failed_deployments
from platodoom.afk.gui_runtime import cleanup_orphaned_processes, sample_process_rss_mib_by_pids
from platodoom.afk.human_questions import poll_and_process_telegram_updates
from platodoom.afk.llm_runner import release_shared_colab_endpoint_managers
from platodoom.afk.local_watchers import LocalWatchers
from platodoom.afk.outer_loop_hook import (
    check_agy_quota_reserve,
    drain_due_quota_queue,
    trigger_explicit_rsi_review,
)
from platodoom.afk.paths import AfkPaths, ensure_afk_layout, resolve_afk_paths, resolve_env_secret
from platodoom.afk.provider_status import (
    is_pure_agy_configuration,
    is_repo_blocked_by_provider_outage,
)
from platodoom.afk.sleep_wake import (
    ShutdownInterruptedError,
    SleepInterruptedError,
    SleepWakeMonitor,
    is_operational_interruption_error,
)
from platodoom.afk.state import (
    PidLockContentionError,
    acquire_exclusive_pid_lock,
    consume_interrupted_active_turn,
    load_afk_state,
)
from platodoom.afk.telegram import resolve_telegram_credentials
from platodoom.afk.telegram_commands import TelegramRuntimeHooks
from platodoom.afk.tools.redact import redact_text
from platodoom.afk.triggers.index import scan_all_repos
from platodoom.afk.tunnel import TunnelSupervisor
from platodoom.afk.webhook_server import WebhookServer, sync_repo_webhooks
from platodoom.rsi.config import RsiPaths, resolve_rsi_paths
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json
from platodoom.rsi.state import is_provider_in_cooldown, reset_cold_boot_circuit_breaker


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def write_daemon_status(
    status: Mapping[str, Any],
    *,
    paths: Optional[AfkPaths] = None,
) -> Path:
    resolved = ensure_afk_layout(paths or resolve_afk_paths())
    payload = dict(status)
    payload["updated_at"] = _utc_now_iso()
    return write_atomic_json(resolved.daemon_status_path, payload, fsync_dir=False, mode=0o600)


def read_daemon_status(paths: Optional[AfkPaths] = None) -> Optional[Dict[str, Any]]:
    resolved = paths or resolve_afk_paths()
    loaded = read_json_safe(resolved.daemon_status_path)
    return dict(loaded) if isinstance(loaded, dict) else None


def run_catch_up_sync(
    *,
    repos: Sequence[Mapping[str, Any]],
    settings: Mapping[str, Any],
    event_queue: EventQueue,
    runtime_hooks: Optional[TelegramRuntimeHooks] = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
    poll_telegram: bool = True,
) -> Dict[str, Any]:
    """Bounded (`<= 10s`) strictly ZERO-LLM catch-up sync run on startup, wake, `/resume`, and reconnect.

    Skips repos whose effective provider is in active cooldown or circuit-broken (`0` churn, `0` wasted `gh` calls).
    """
    t0 = time.monotonic()
    eff_paths = paths or resolve_afk_paths(env=env)
    eff_rsi = rsi_paths or resolve_rsi_paths(env=env)
    errors: List[str] = []
    enqueued_signals = 0
    hf_count = 0
    tg_updates = 0
    skipped_cooled_down_repos: List[str] = []

    if cancel_event is not None and cancel_event.is_set():
        return {
            "duration_ms": 0,
            "enqueued_signals": 0,
            "human_feedback_count": 0,
            "telegram_updates": 0,
            "skipped_cooled_down_repos": [],
            "errors": [],
        }

    unblocked_repos: List[Mapping[str, Any]] = []
    for r in repos or ():
        if not isinstance(r, Mapping):
            continue
        if r.get("mode") == "paused":
            continue
        blk = is_repo_blocked_by_provider_outage(settings, r, rsi_paths=eff_rsi, env=env)
        if blk["blocked"]:
            rid = str(r.get("id") or "").strip()
            if rid:
                skipped_cooled_down_repos.append(rid)
            continue
        unblocked_repos.append(r)

    state = load_afk_state(eff_paths.afk_state_path)
    if unblocked_repos:
        try:
            scan = scan_all_repos(
                unblocked_repos,
                settings,
                state,
                logger=logger,
                state_path=eff_paths.afk_state_path,
                questions_path=eff_paths.human_questions_path,
                paths=eff_paths,
                gh_bin=eff_paths.gh_bin,
            )
            for sig in scan.get("signals") or ():
                res = event_queue.enqueue(
                    {
                        "kind": "work_signal",
                        "dedupe_key": sig.get("signal_id"),
                        "priority": EVENT_PRIORITIES.get("github_issue", 50),
                        "repo_id": sig.get("repo_id"),
                        "source": "catch-up-scan",
                        "signal": sig,
                    }
                )
                if res.get("enqueued"):
                    enqueued_signals += 1

            hf_events = correlate_human_feedback_events(scan.get("human_feedback_events") or (), state)
            hf_count = len(hf_events)
        except Exception as exc:
            errors.append(f"scan_all_repos: {exc}")

        # Check failed deployments ONLY for unblocked remote repos (bounded, non-fatal)
        for r in unblocked_repos:
            if not r.get("github_slug"):
                continue
            if time.monotonic() - t0 > 7.5:
                break
            try:
                list_recent_failed_deployments(
                    str(r["github_slug"]), limit=3, gh_bin=eff_paths.gh_bin, timeout_sec=3.0
                )
            except Exception:
                pass

    if poll_telegram:
        creds = resolve_telegram_credentials(settings, env=env, paths=eff_paths)
        if creds.get("enabled") and creds.get("token") and creds.get("chat_id"):
            try:
                p_res = poll_and_process_telegram_updates(
                    settings=settings,
                    repos=repos,
                    timeout_seconds=0,
                    stop_event=cancel_event,
                    runtime_hooks=runtime_hooks,
                    questions_path=eff_paths.human_questions_path,
                    suggestions_path=eff_paths.suggestions_path,
                    state_path=eff_paths.afk_state_path,
                    repos_path=eff_paths.repos_path,
                    settings_path=eff_paths.settings_path,
                    queue_path=eff_paths.event_queue_path,
                    rsi_paths=eff_rsi,
                    env=env,
                )
                tg_updates = int(p_res.get("processed") or 0)
            except Exception as exc:
                errors.append(f"telegram_catchup: {exc}")

    return {
        "duration_ms": int((time.monotonic() - t0) * 1000),
        "enqueued_signals": enqueued_signals,
        "human_feedback_count": hf_count,
        "telegram_updates": tg_updates,
        "skipped_cooled_down_repos": skipped_cooled_down_repos,
        "errors": errors,
    }


def run_appliance_foreground(
    *,
    target_repo_id: Optional[str] = None,
    ready_file: Optional[Path | str] = None,
    active_session: Any = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
    rsi_paths: Optional[RsiPaths] = None,
    logger: Any = None,
    stop_event: Optional[threading.Event] = None,
) -> int:
    """Runs the event-driven AFK factory appliance daemon in the foreground until cancelled."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=eff_env))
    eff_rsi = rsi_paths or resolve_rsi_paths(env=eff_env)

    # 1. Exclusive single-instance POSIX PID lock (fail-fast on live holder!)
    lock_handle = acquire_exclusive_pid_lock(
        eff_paths.afk_lock_path,
        mode="daemon",
        metadata={"target_repo_id": target_repo_id},
        logger=logger,
    )

    shutdown_event = stop_event if stop_event is not None else threading.Event()
    turn_cancel_lock = threading.Lock()
    active_turn_cancel: List[Optional[threading.Event]] = [None]
    cfg_lock = threading.RLock()

    settings, repos_doc = ensure_default_afk_configs(eff_paths)
    state_box: Dict[str, Any] = {
        "settings": settings,
        "repos": list(repos_doc.get("repos") or []),
        "paused": bool(load_afk_state(eff_paths.afk_state_path).get("factory_paused")),
        "active_turn": None,
        "webhook_port": None,
        "tunnel_status": "unconfigured",
        "started_at": _utc_now_iso(),
    }

    def _reload_configs() -> None:
        s, rd = ensure_default_afk_configs(eff_paths)
        r_list = list(rd.get("repos") or [])
        if target_repo_id:
            r_list = [r for r in r_list if r.get("id") == target_repo_id]
        with cfg_lock:
            state_box["settings"] = s
            state_box["repos"] = r_list

    _reload_configs()

    def _get_settings() -> Dict[str, Any]:
        with cfg_lock:
            return dict(state_box["settings"])

    def _get_repos() -> List[Dict[str, Any]]:
        with cfg_lock:
            return list(state_box["repos"])

    # 2. Orphan PGID sweep + interrupted active-turn re-enqueue
    cleanup_orphaned_processes(only_dead_owners=True, paths=eff_paths)
    event_queue = EventQueue(
        queue_path=eff_paths.event_queue_path,
        state_path=eff_paths.afk_state_path,
    )
    interrupted = consume_interrupted_active_turn(state_path=eff_paths.afk_state_path)
    if isinstance(interrupted, Mapping) and isinstance(interrupted.get("signal"), Mapping):
        sig = interrupted["signal"]
        event_queue.requeue_front(
            {
                "kind": "work_signal",
                "dedupe_key": sig.get("signal_id"),
                "priority": EVENT_PRIORITIES.get("telegram_task", 10),
                "repo_id": sig.get("repo_id"),
                "source": "crash-recovery",
                "signal": sig,
            }
        )

    # 3. Wire TelegramRuntimeHooks with live same-batch config refresh!
    def _on_pause_changed(paused: bool) -> None:
        with cfg_lock:
            state_box["paused"] = bool(paused)
        _publish_status()

    def _on_resume() -> None:
        _reload_configs()
        release_shared_colab_endpoint_managers()
        reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=eff_rsi)
        event_queue.notify_wake()
        if not shutdown_event.is_set() and not state_box["paused"]:
            try:
                run_catch_up_sync(
                    repos=_get_repos(),
                    settings=_get_settings(),
                    event_queue=event_queue,
                    runtime_hooks=runtime_hooks,
                    cancel_event=shutdown_event,
                    paths=eff_paths,
                    rsi_paths=eff_rsi,
                    env=eff_env,
                    logger=logger,
                    poll_telegram=False,
                )
            except Exception:
                pass

    def _on_rsi_requested(ev: Dict[str, Any]) -> None:
        event_queue.enqueue(
            {
                "kind": "explicit_rsi",
                "dedupe_key": f"explicit-rsi:{ev.get('event_id') or time.time_ns()}",
                "priority": EVENT_PRIORITIES.get("telegram_rsi", 15),
                "source": "telegram-rsi",
                "payload": dict(ev),
            }
        )

    def _get_webhook_secret() -> Optional[str]:
        return (
            resolve_env_secret("AFK_WEBHOOK_SECRET", env=eff_env, paths=eff_paths).get("key")
            or resolve_env_secret("AFK_GITHUB_WEBHOOK_SECRET", env=eff_env, paths=eff_paths).get("key")
            or resolve_env_secret("GITHUB_WEBHOOK_SECRET", env=eff_env, paths=eff_paths).get("key")
        )

    runtime_hooks = TelegramRuntimeHooks(
        get_repos=_get_repos,
        get_settings=_get_settings,
        refresh_configs=_reload_configs,
        refresh_repos=_reload_configs,
        refresh_settings=_reload_configs,
        get_daemon_status=lambda: collect_afk_status_snapshot(paths=eff_paths, rsi_paths=eff_rsi, env=eff_env),
        get_quota_summary=lambda: check_agy_quota_reserve(_get_settings(), paths=eff_paths, rsi_paths=eff_rsi, env=eff_env),
        get_tunnel_config=lambda: dict(_get_settings().get("tunnel") or {}),
        get_webhook_secret=_get_webhook_secret,
        is_paused=lambda: bool(state_box["paused"]),
        get_active_turn=lambda: state_box["active_turn"],
        on_pause_changed=_on_pause_changed,
        on_resume=_on_resume,
        on_rsi_requested=_on_rsi_requested,
        event_queue=event_queue,
    )

    webhook_srv: Optional[WebhookServer] = None
    tunnel_sup: Optional[TunnelSupervisor] = None
    local_watchers: Optional[LocalWatchers] = None
    chore_ticker: Optional[ChoreCalendarTicker] = None
    sleep_mon: Optional[SleepWakeMonitor] = None
    tg_thread: Optional[threading.Thread] = None

    def _publish_status(state_lbl: Optional[str] = None) -> None:
        st = state_lbl or ("paused" if state_box["paused"] else "on")
        write_daemon_status(
            {
                "state": st,
                "pid": os.getpid(),
                "pgid": os.getpgrp(),
                "started_at": state_box["started_at"],
                "webhook_port": state_box["webhook_port"],
                "tunnel": state_box["tunnel_status"],
                "active_turn": state_box["active_turn"],
                "rss_mib": sample_process_rss_mib_by_pids([os.getpid()]),
            },
            paths=eff_paths,
        )

    # Install SIGTERM/SIGINT graceful shutdown handlers if running on main thread
    prev_sigterm = None
    prev_sigint = None
    is_main_thread = threading.current_thread() is threading.main_thread()

    def _request_shutdown(signum: int = 0, _frame: Any = None) -> None:
        del signum, _frame
        shutdown_event.set()
        with turn_cancel_lock:
            ev = active_turn_cancel[0]
            if ev is not None:
                ev.set()

    if is_main_thread:
        prev_sigterm = _signal.signal(_signal.SIGTERM, _request_shutdown)
        prev_sigint = _signal.signal(_signal.SIGINT, _request_shutdown)

    try:
        cur_settings = _get_settings()
        cur_repos = _get_repos()
        tun_cfg = cur_settings.get("tunnel") if isinstance(cur_settings.get("tunnel"), Mapping) else {}
        wh_secret = _get_webhook_secret()

        # 4. Optional local HMAC WebhookServer + isolated TunnelSupervisor (degrades cleanly when unconfigured!)
        env_wh_port = str(eff_env.get("PLATODOOM_AFK_WEBHOOK_PORT") or "").strip()
        if wh_secret or tun_cfg.get("webhook_hostname") or env_wh_port:
            wh_port = int(env_wh_port) if env_wh_port.isdigit() else int(tun_cfg.get("local_webhook_port") or 18790)
            wh_path = str(tun_cfg.get("webhook_path") or "/webhooks/github")
            webhook_srv = WebhookServer(
                host="127.0.0.1",
                port=wh_port,
                webhook_path=wh_path,
                secret_provider=_get_webhook_secret,
                get_repos=_get_repos,
                get_settings=_get_settings,
                get_afk_state=lambda: load_afk_state(eff_paths.afk_state_path),
                event_queue=event_queue,
                state_path=eff_paths.afk_state_path,
                rsi_paths=eff_rsi,
                logger=logger,
            )
            webhook_srv.start()
            state_box["webhook_port"] = getattr(webhook_srv, "port", wh_port)

        if tun_cfg.get("webhook_hostname") and eff_paths.cloudflared_bin and eff_paths.cloudflared_cred_path.is_file():
            try:
                tunnel_sup = TunnelSupervisor(
                    tunnel_config=tun_cfg,
                    cred_path=eff_paths.cloudflared_cred_path,
                    config_path=eff_paths.cloudflared_config_path,
                    log_path=eff_paths.logs_dir / "cloudflared-tunnel.log",
                    pids_path=eff_paths.afk_runtime_pids_path,
                    cloudflared_bin=eff_paths.cloudflared_bin,
                    logger=logger,
                )
                tunnel_sup.start()
                state_box["tunnel_status"] = "connected"
                if wh_secret:
                    try:
                        sync_repo_webhooks(
                            cur_repos,
                            tunnel_config=tun_cfg,
                            webhook_secret=wh_secret,
                            state_path=eff_paths.afk_state_path,
                            gh_bin=eff_paths.gh_bin,
                        )
                    except Exception:
                        pass
            except Exception as tun_exc:
                state_box["tunnel_status"] = f"degraded:{tun_exc}"

        # 5. Local FS watchers + Chore calendar ticker + Sleep/Wake monitor
        def _on_fs_change(info: Dict[str, Any]) -> None:
            if state_box["paused"] or shutdown_event.is_set():
                return
            run_catch_up_sync(
                repos=_get_repos(),
                settings=_get_settings(),
                event_queue=event_queue,
                runtime_hooks=runtime_hooks,
                cancel_event=shutdown_event,
                paths=eff_paths,
                rsi_paths=eff_rsi,
                env=eff_env,
                logger=logger,
                poll_telegram=False,
            )

        local_watchers = LocalWatchers(
            repos=cur_repos,
            on_git_ref_change=_on_fs_change,
            on_server_log_change=_on_fs_change,
            logger=logger,
        )
        local_watchers.start()
        runtime_hooks.local_watchers = local_watchers

        chore_ticker = ChoreCalendarTicker(
            get_repos=_get_repos,
            get_state=lambda: load_afk_state(eff_paths.afk_state_path),
            is_paused=lambda: bool(state_box["paused"]),
            event_queue=event_queue,
            state_path=eff_paths.afk_state_path,
            logger=logger,
        )
        chore_ticker.start()

        def _on_wake(info: Dict[str, Any]) -> None:
            del info
            with turn_cancel_lock:
                ev = active_turn_cancel[0]
                if ev is not None:
                    ev.set()
            if not shutdown_event.is_set() and not state_box["paused"]:
                run_catch_up_sync(
                    repos=_get_repos(),
                    settings=_get_settings(),
                    event_queue=event_queue,
                    runtime_hooks=runtime_hooks,
                    cancel_event=shutdown_event,
                    paths=eff_paths,
                    rsi_paths=eff_rsi,
                    env=eff_env,
                    logger=logger,
                    poll_telegram=False,
                )

        sleep_mon = SleepWakeMonitor(on_wake=_on_wake, logger=logger)
        sleep_mon.start()

        # 6. Telegram long-poll thread (auto-reloads config if Telegram is set up after daemon start)
        def _telegram_poll_loop() -> None:
            last_err_logged = ""
            while not shutdown_event.is_set():
                s_now = _get_settings()
                creds = resolve_telegram_credentials(s_now, env=eff_env, paths=eff_paths)
                if not (creds.get("enabled") and creds.get("token") and creds.get("chat_id")):
                    try:
                        _reload_configs()
                    except Exception:
                        pass
                    shutdown_event.wait(timeout=2.0)
                    continue
                try:
                    poll_res = poll_and_process_telegram_updates(
                        settings=s_now,
                        repos=_get_repos(),
                        timeout_seconds=1,
                        stop_event=shutdown_event,
                        runtime_hooks=runtime_hooks,
                        questions_path=eff_paths.human_questions_path,
                        suggestions_path=eff_paths.suggestions_path,
                        state_path=eff_paths.afk_state_path,
                        repos_path=eff_paths.repos_path,
                        settings_path=eff_paths.settings_path,
                        queue_path=eff_paths.event_queue_path,
                        rsi_paths=eff_rsi,
                        env=eff_env,
                    )
                    if poll_res.get("config_updated"):
                        _reload_configs()
                    if not poll_res.get("ok") and poll_res.get("error"):
                        err_txt = redact_text(str(poll_res.get("error")))
                        if err_txt != last_err_logged:
                            last_err_logged = err_txt
                            sys.stderr.write(f"[afk-telegram] Poll error: {err_txt}\n")
                            sys.stderr.flush()
                    else:
                        last_err_logged = ""
                except Exception as exc:
                    err_txt = redact_text(f"{type(exc).__name__}: {exc}")
                    if err_txt != last_err_logged:
                        last_err_logged = err_txt
                        sys.stderr.write(f"[afk-telegram] Poller exception: {err_txt}\n")
                        sys.stderr.flush()
                    shutdown_event.wait(timeout=1.5)
                    continue
                shutdown_event.wait(timeout=0.3)

        tg_thread = threading.Thread(
            target=_telegram_poll_loop,
            name="platodoom-afk-telegram-poller",
            daemon=True,
        )
        tg_thread.start()

        # 7. Write ready handshake & live daemon-status.json
        _publish_status()
        if ready_file is not None:
            write_atomic_json(
                Path(ready_file),
                {
                    "ok": True,
                    "pid": os.getpid(),
                    "pgid": os.getpgrp(),
                    "webhook_port": state_box["webhook_port"],
                    "started_at": state_box["started_at"],
                },
                fsync_dir=False,
                mode=0o600,
            )

        # Initial zero-LLM catch-up scan (Telegram is exclusively polled by tg_thread)
        if not state_box["paused"]:
            run_catch_up_sync(
                repos=_get_repos(),
                settings=_get_settings(),
                event_queue=event_queue,
                runtime_hooks=runtime_hooks,
                cancel_event=shutdown_event,
                paths=eff_paths,
                rsi_paths=eff_rsi,
                env=eff_env,
                logger=logger,
                poll_telegram=False,
            )

        # 8. Concurrency-1 EventQueue consumer loop with zero-churn cooldown gate & fast passive warm-reconnect poller
        try:
            raw_wp = eff_env.get("PLATODOOM_AFK_WARM_PROBE_INTERVAL_SEC")
            warm_probe_interval = min(max(float(raw_wp) if raw_wp else 3.0, 0.2), 10.0)
        except (TypeError, ValueError):
            warm_probe_interval = 3.0

        def _can_dispatch_item(eq_item: Mapping[str, Any]) -> bool:
            s_now = _get_settings()
            kind_i = str(eq_item.get("kind") or "")
            if kind_i in ("explicit_rsi", "rsi_review"):
                return not is_repo_blocked_by_provider_outage(
                    s_now, None, rsi_paths=eff_rsi, env=eff_env
                )["blocked"]
            if kind_i in ("work_signal", "propose_chore"):
                sig_obj = eq_item.get("signal") if isinstance(eq_item.get("signal"), Mapping) else {}
                rid = eq_item.get("repo_id") or sig_obj.get("repo_id")
                r_match = next((r for r in _get_repos() if r.get("id") == rid), None) if rid else None
                return not is_repo_blocked_by_provider_outage(
                    s_now, r_match, rsi_paths=eff_rsi, env=eff_env
                )["blocked"]
            return True

        last_periodic_sync = time.monotonic()
        last_warm_probe = 0.0
        while not shutdown_event.is_set():
            if state_box["paused"]:
                shutdown_event.wait(timeout=0.5)
                continue

            # Passive warm-reconnect poller (<= 1.5s bounded probe, 0 cold boots, 0 worktrees, <= 15s recovery SLA)
            colab_cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)
            if (
                colab_cd.get("outage_active")
                or colab_cd.get("in_cooldown")
                or colab_cd.get("circuit_breaker_tripped")
            ):
                s_now = _get_settings()
                r_now = _get_repos()
                if not is_pure_agy_configuration(s_now, r_now) and (
                    time.monotonic() - last_warm_probe >= warm_probe_interval
                ):
                    last_warm_probe = time.monotonic()
                    rec = try_recover_warm_colab_outage(
                        settings=s_now,
                        repos=r_now,
                        active_session=active_session,
                        timeout_sec=1.2,
                        paths=eff_paths,
                        rsi_paths=eff_rsi,
                        env=eff_env,
                        notify_telegram=True,
                    )
                    if rec.get("recovered"):
                        event_queue.notify_wake()
                        try:
                            drain_due_quota_queue(
                                s_now,
                                active_session=active_session,
                                logger=logger,
                                cancel_event=shutdown_event,
                                rsi_paths=eff_rsi,
                                afk_paths=eff_paths,
                                env=eff_env,
                            )
                        except Exception:
                            pass
                        try:
                            run_catch_up_sync(
                                repos=r_now,
                                settings=s_now,
                                event_queue=event_queue,
                                runtime_hooks=runtime_hooks,
                                cancel_event=shutdown_event,
                                paths=eff_paths,
                                rsi_paths=eff_rsi,
                                env=eff_env,
                                logger=logger,
                                poll_telegram=False,
                            )
                        except Exception:
                            pass

            wait_slice = min(1.0, warm_probe_interval)
            item = event_queue.wait_for_next(
                stop_event=shutdown_event,
                is_paused=lambda: bool(state_box["paused"]),
                get_context=lambda: {
                    "paused": bool(state_box["paused"]),
                    "repos": _get_repos(),
                    "afk_state": load_afk_state(eff_paths.afk_state_path),
                    "target_repo_id": target_repo_id,
                    "can_dispatch": _can_dispatch_item,
                },
                poll_fallback_sec=wait_slice,
                timeout_sec=wait_slice,
            )
            if shutdown_event.is_set():
                break

            if item is None:
                poll_interval = float((_get_settings().get("scheduling") or {}).get("poll_interval_seconds") or 60.0)
                if time.monotonic() - last_periodic_sync >= max(5.0, poll_interval):
                    last_periodic_sync = time.monotonic()
                    drain_due_quota_queue(
                        _get_settings(),
                        active_session=active_session,
                        logger=logger,
                        cancel_event=shutdown_event,
                        rsi_paths=eff_rsi,
                        afk_paths=eff_paths,
                        env=eff_env,
                    )
                    run_catch_up_sync(
                        repos=_get_repos(),
                        settings=_get_settings(),
                        event_queue=event_queue,
                        runtime_hooks=runtime_hooks,
                        cancel_event=shutdown_event,
                        paths=eff_paths,
                        rsi_paths=eff_rsi,
                        env=eff_env,
                        logger=logger,
                        poll_telegram=False,
                    )
                continue

            kind = str(item.get("kind") or "")
            turn_cancel = threading.Event()
            with turn_cancel_lock:
                active_turn_cancel[0] = turn_cancel
            try:
                if kind in ("explicit_rsi", "rsi_review"):
                    trigger_explicit_rsi_review(
                        item.get("payload") or {},
                        _get_settings(),
                        active_session=active_session,
                        logger=logger,
                        cancel_event=turn_cancel,
                        rsi_paths=eff_rsi,
                        afk_paths=eff_paths,
                        env=eff_env,
                    )
                elif kind in ("work_signal", "propose_chore"):
                    sig = item.get("signal") if isinstance(item.get("signal"), Mapping) else {
                        "signal_id": item.get("dedupe_key") or f"chore-{time.time_ns()}",
                        "repo_id": item.get("repo_id"),
                        "source_type": "propose-chore",
                        "metadata": item.get("payload") or {},
                    }
                    cur_repos = _get_repos()
                    repo_match = next((r for r in cur_repos if r.get("id") == sig.get("repo_id")), None)
                    if repo_match is not None and repo_match.get("mode") != "paused":
                        state_box["active_turn"] = {"repo_id": repo_match["id"], "signal_id": sig.get("signal_id")}
                        _publish_status()
                        turn_res = execute_turn_for_signal(
                            signal=sig,
                            repo=repo_match,
                            repos=cur_repos,
                            settings=_get_settings(),
                            active_session=active_session,
                            cancel_event=turn_cancel,
                            paths=eff_paths,
                            rsi_paths=eff_rsi,
                            env=eff_env,
                            logger=logger,
                        )
                        if isinstance(turn_res, Mapping) and turn_res.get("status") == "queued":
                            event_queue.requeue_front(item)
            except (SleepInterruptedError, ShutdownInterruptedError):
                if not shutdown_event.is_set():
                    event_queue.requeue_front(item)
            except Exception as exc:
                if is_operational_interruption_error(exc, turn_cancel):
                    if not shutdown_event.is_set():
                        event_queue.requeue_front(item)
                elif logger is not None and hasattr(logger, "warn"):
                    logger.warn(f"[appliance] Turn error: {exc}")
            finally:
                with turn_cancel_lock:
                    active_turn_cancel[0] = None
                state_box["active_turn"] = None
                _publish_status()
    finally:
        shutdown_event.set()
        if sleep_mon is not None:
            try:
                sleep_mon.stop()
            except Exception:
                pass
        if chore_ticker is not None:
            try:
                chore_ticker.stop()
            except Exception:
                pass
        if local_watchers is not None:
            try:
                local_watchers.stop()
            except Exception:
                pass
        if tunnel_sup is not None:
            try:
                tunnel_sup.stop()
            except Exception:
                pass
        if webhook_srv is not None:
            try:
                webhook_srv.stop()
            except Exception:
                pass
        if tg_thread is not None and tg_thread.is_alive() and tg_thread is not threading.current_thread():
            tg_thread.join(timeout=3.0)
        release_shared_colab_endpoint_managers()
        write_daemon_status(
            {"state": "off", "pid": None, "pgid": None, "stopped_at": _utc_now_iso()},
            paths=eff_paths,
        )
        lock_handle.release()
        if is_main_thread:
            if prev_sigterm is not None:
                _signal.signal(_signal.SIGTERM, prev_sigterm)
            if prev_sigint is not None:
                _signal.signal(_signal.SIGINT, prev_sigint)

    return 0


def launch_detached_appliance(
    *,
    target_repo_id: Optional[str] = None,
    timeout_sec: float = 15.0,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Spawns the AFK daemon detached (`start_new_session=True`) and awaits ready handshake or fast-fail."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    eff_paths = ensure_afk_layout(paths or resolve_afk_paths(env=eff_env))

    # Fast local lock contention check before spawning child
    lock_info = inspect_pid_lock_safe(eff_paths)
    if lock_info.get("alive"):
        raise PidLockContentionError(
            f"AFK factory daemon is already running (pid={lock_info['pid']}, mode={lock_info.get('mode')})",
            holder_pid=lock_info.get("pid"),
            lock_path=eff_paths.afk_lock_path,
            holder_meta=lock_info,
        )

    pkg_root = str(Path(__file__).resolve().parents[2])
    eff_env["PYTHONPATH"] = f"{pkg_root}{os.pathsep}{eff_env.get('PYTHONPATH', '')}".rstrip(os.pathsep)

    ready_fd, ready_tmp = tempfile.mkstemp(prefix="platodoom-afk-ready-", suffix=".json", dir=str(eff_paths.state_dir))
    os.close(ready_fd)
    ready_path = Path(ready_tmp)
    try:
        ready_path.unlink(missing_ok=True)
    except OSError:
        pass

    log_path = eff_paths.logs_dir / "afk-daemon.log"
    cmd = [sys.executable, "-m", "platodoom.cli", "afk", "on", "--foreground", "--ready-file", str(ready_path)]
    if target_repo_id:
        cmd.extend(["--repo", str(target_repo_id)])

    log_fh = open(log_path, "ab")
    try:
        proc = subprocess.Popen(
            cmd,
            env=eff_env,
            stdin=subprocess.DEVNULL,
            stdout=log_fh,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    finally:
        log_fh.close()

    deadline = time.monotonic() + max(2.0, float(timeout_sec))
    ready_doc: Optional[Dict[str, Any]] = None
    while time.monotonic() < deadline:
        if ready_path.is_file():
            loaded = read_json_safe(ready_path)
            if isinstance(loaded, dict) and loaded.get("ok"):
                ready_doc = loaded
                break
        rc = proc.poll()
        if rc is not None:
            tail = ""
            try:
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-1000:]
            except OSError:
                pass
            raise RuntimeError(f"AFK daemon exited during startup (code={rc}): {tail.strip()}")
        time.sleep(0.08)

    try:
        ready_path.unlink(missing_ok=True)
    except OSError:
        pass

    if ready_doc is None:
        raise TimeoutError(f"AFK daemon did not become ready within {timeout_sec:.1f}s (pid={proc.pid})")

    # Verify daemon stays alive into its event loop (never report false success on immediate crash)
    time.sleep(0.2)
    early_rc = proc.poll()
    if early_rc is not None:
        tail = ""
        try:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1000:]
        except OSError:
            pass
        raise RuntimeError(f"AFK daemon crashed right after startup (code={early_rc}): {tail.strip()}")

    return {
        "ok": True,
        "pid": int(ready_doc.get("pid") or proc.pid),
        "pgid": int(ready_doc.get("pgid") or proc.pid),
        "webhook_port": ready_doc.get("webhook_port"),
        "daemon_status": read_daemon_status(eff_paths),
        "log_path": str(log_path),
    }


def inspect_pid_lock_safe(paths: AfkPaths) -> Dict[str, Any]:
    from platodoom.afk.state import inspect_pid_lock

    return inspect_pid_lock(paths.afk_lock_path)


start_afk_daemon = launch_detached_appliance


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


def handle_afk_on_cli(
    args: List[str],
    *,
    active_session: Any,
    output_fn: Callable[[str], None],
    env: Mapping[str, str],
    paths: AfkPaths,
) -> int:
    as_json = _pop_bool(args, "--json")
    foreground = _pop_bool(args, "--foreground")
    repo_id = _pop_flag(args, "--repo")
    ready_file = _pop_flag(args, "--ready-file")
    to_s = _pop_flag(args, "--timeout")
    timeout = float(to_s) if to_s else 15.0

    try:
        if foreground:
            return run_appliance_foreground(
                target_repo_id=repo_id,
                ready_file=ready_file,
                active_session=active_session,
                env=env,
                paths=paths,
            )
        res = launch_detached_appliance(
            target_repo_id=repo_id,
            timeout_sec=timeout,
            env=env,
            paths=paths,
        )
        if as_json:
            output_fn(redact_text(json.dumps(res, indent=2)))
        else:
            output_fn(
                f"✓ Started PlatoDoom AFK Factory daemon (pid={res['pid']}, pgid={res['pgid']}, log={res['log_path']})"
            )
            try:
                from platodoom.afk.onboarding import get_afk_auth_status_summary

                auth_sum = get_afk_auth_status_summary(env=env, paths=paths)
                if not auth_sum.get("telegram_configured"):
                    output_fn(
                        "  Note: Telegram is not configured yet — run `platodoom auth` or `platodoom auth telegram` to connect your bot."
                    )
            except Exception:
                pass
        return 0
    except PidLockContentionError as exc:
        msg = redact_text(str(exc))
        output_fn(
            json.dumps({"ok": False, "error": msg, "holder_pid": exc.holder_pid}, indent=2)
            if as_json
            else f"Error: {msg}"
        )
        return 1
    except Exception as exc:
        msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": msg}, indent=2) if as_json else f"Error: {msg}")
        return 1
