"""Native `platodoom afk <subcommand>` CLI router with clean Part 2 extension seam.

Part 1 subcommands owned directly:
  setup, telegram, provider, repos, schedule, tools, status, preflight, help
Part 2 registers `on/start`, `off/stop`, `drain`, `run-once`, `run-spec`, and upgraded
`status`/`preflight` via `register_subcommand_handler(name, handler)` without editing this file.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    SchemaValidationError,
    append_enrolled_repo,
    ensure_default_afk_configs,
    load_and_validate_repos,
    load_and_validate_settings,
    remove_enrolled_repo,
    update_enrolled_repo,
    upsert_settings_providers_config,
)
from platodoom.afk.event_queue import EventQueue
from platodoom.afk.git_gh import check_gh_auth_detailed
from platodoom.afk.human_questions import (
    get_open_human_questions,
    load_human_questions_store,
    poll_and_process_telegram_updates,
)
from platodoom.afk.onboarding import (
    get_afk_auth_status_summary,
    run_interactive_afk_setup,
    setup_telegram_auth,
)
from platodoom.afk.paths import (
    VALID_FAILOVER_POLICIES,
    VALID_PROVIDER_MODES,
    AfkPaths,
    resolve_afk_paths,
)
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    extract_platodoom_alias,
    resolve_effective_provider_config,
    validate_platodoom_targets_against_catalog,
)
from platodoom.afk.schedule import (
    get_launchd_drain_schedule_status,
    remove_launchd_drain_schedule,
    set_launchd_drain_schedule,
)
from platodoom.afk.state import inspect_pid_lock, load_afk_state
from platodoom.afk.suggestions import get_open_suggestions, load_suggestions_store
from platodoom.afk.telegram import (
    resolve_telegram_credentials,
    send_telegram_message,
    verify_telegram_bot,
)
from platodoom.afk.tools.cli import run_tools_cli
from platodoom.afk.tools.redact import redact_text
from platodoom.rsi.config import resolve_rsi_paths
from platodoom.rsi.state import clear_provider_cooldown, get_all_provider_outages

_SUBCOMMAND_HANDLERS: Dict[str, Callable[..., int]] = {}
_PART2_REGISTERED: bool = False


def _ensure_part2_handlers_registered() -> None:
    """Lazily registers Part 2 native AFK subcommand handlers without clobbering custom overrides."""
    global _PART2_REGISTERED
    if _PART2_REGISTERED:
        return
    _PART2_REGISTERED = True
    try:
        from platodoom.afk.appliance import handle_afk_on_cli
        from platodoom.afk.coordinator import (
            handle_afk_drain_cli,
            handle_afk_off_cli,
            handle_afk_preflight_cli,
            handle_afk_run_once_cli,
            handle_afk_run_spec_cli,
            handle_afk_status_cli,
        )

        defaults: Dict[str, Callable[..., int]] = {
            "on": handle_afk_on_cli,
            "start": handle_afk_on_cli,
            "off": handle_afk_off_cli,
            "stop": handle_afk_off_cli,
            "drain": handle_afk_drain_cli,
            "run-once": handle_afk_run_once_cli,
            "run-spec": handle_afk_run_spec_cli,
            "status": handle_afk_status_cli,
            "preflight": handle_afk_preflight_cli,
        }
        for name, fn in defaults.items():
            _SUBCOMMAND_HANDLERS.setdefault(name, fn)
    except Exception:
        _PART2_REGISTERED = False


def register_subcommand_handler(name: str, handler: Callable[..., int]) -> None:
    """Clean Part 2 extension hook for registering/upgrading `platodoom afk <subcommand>` handlers."""
    clean = str(name or "").strip().lower()
    if not clean or not callable(handler):
        raise ValueError("register_subcommand_handler requires non-empty name and callable handler")
    _SUBCOMMAND_HANDLERS[clean] = handler


def get_registered_subcommand_handlers() -> Dict[str, Callable[..., int]]:
    _ensure_part2_handlers_registered()
    return dict(_SUBCOMMAND_HANDLERS)


def _format_afk_help() -> str:
    _ensure_part2_handlers_registered()
    known = {
        "on",
        "start",
        "off",
        "stop",
        "drain",
        "run-once",
        "run-spec",
        "setup",
        "telegram",
        "provider",
        "repos",
        "schedule",
        "tools",
        "status",
        "preflight",
        "help",
    }
    extra = sorted(k for k in _SUBCOMMAND_HANDLERS.keys() if k not in known)
    lines = [
        "PlatoDoom Autonomous AFK Software Factory (`platodoom afk`)",
        "",
        "Commands:",
        "  on | start               Start event-driven AFK daemon (--foreground, --repo <id>, --json)",
        "  off | stop               Gracefully stop AFK daemon, webhook, tunnel & child PGIDs (<= 15s)",
        "  drain                    Drain queued/discovered work sequentially (--repo, --max-tasks, --max-rounds, --dry-run)",
        "  run-once                 Execute one complete Steps 1-6 scheduling cycle (--repo, --dry-run, --json)",
        "  run-spec                 Execute a human spec file immediately (--repo <id> <spec-path>, --max-rounds, --force)",
        "  setup                    Guided, skippable setup (Telegram, GitHub, optional tunnel, provider, repos)",
        "  telegram <cmd>           setup | status | test | poll [--wait] [--timeout N] [--json]",
        "  provider <cmd>           show | set <mode> | model <alias> | failover <policy> | cold-boot <on|off> | repo ...",
        "  repos <cmd>              list | add <path> [--id slug] [--github owner/repo] [--interface gui|cli] | pause | resume | remove",
        "  schedule <cmd>           status | set HH:MM [--repo <id>] | remove",
        "  tools <cmd>              Progressive-disclosure capability CLI (list, search, skills, read, cli, mcp, inspect, call, session)",
        "  status [--json]          Fast (< 1s, 0 LLM, 0 Colab boot) factory status summary",
        "  preflight [--json]       Read-only configuration, bundled prompts, permission & integration health check",
    ]
    if extra:
        lines.append(f"  extensions               {', '.join(extra)}")
    return "\n".join(lines)


def _pop_flag_val(args: List[str], flag: str) -> Optional[str]:
    for idx, tok in enumerate(args):
        if tok == flag and idx + 1 < len(args):
            val = args[idx + 1]
            del args[idx : idx + 2]
            return val
        if tok.startswith(f"{flag}="):
            val = tok.split("=", 1)[1]
            del args[idx]
            return val
    return None


def _pop_bool_flag(args: List[str], flag: str) -> bool:
    if flag in args:
        args.remove(flag)
        return True
    return False


def _file_mode_octal(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    try:
        return oct(stat.S_IMODE(path.stat().st_mode))
    except OSError:
        return None


def _handle_status(
    args: List[str],
    *,
    paths: AfkPaths,
    env: Mapping[str, str],
    output_fn: Callable[[str], None],
) -> int:
    as_json = _pop_bool_flag(args, "--json")
    t0 = time.monotonic()

    settings, repos_doc = ensure_default_afk_configs(paths)
    repos = list(repos_doc.get("repos") or [])
    state = load_afk_state(paths.afk_state_path)
    lock_info = inspect_pid_lock(paths.afk_lock_path)
    eff_prov = resolve_effective_provider_config(settings)
    live_colab = collect_live_colab_status_summary(settings, repos, env=env)
    provider_outages = get_all_provider_outages(only_active=True, paths=resolve_rsi_paths(env=env))
    queue_sum = EventQueue(
        queue_path=paths.event_queue_path,
        state_path=paths.afk_state_path,
    ).get_summary()
    open_qs = get_open_human_questions(load_human_questions_store(paths.human_questions_path))
    open_sugs = get_open_suggestions(load_suggestions_store(paths.suggestions_path))
    sched = get_launchd_drain_schedule_status(paths=paths)
    auth_sum = get_afk_auth_status_summary(env=env, paths=paths)

    snapshot: Dict[str, Any] = {
        "ok": True,
        "afk_home": str(paths.afk_home),
        "daemon": lock_info,
        "paused": bool(state.get("factory_paused")),
        "provider": eff_prov,
        "provider_outages": provider_outages,
        "live_colab": live_colab,
        "auth": auth_sum,
        "repos": [
            {
                "id": r.get("id"),
                "mode": r.get("mode"),
                "github_slug": r.get("github_slug"),
                "provider": r.get("provider"),
                "max_agents": r.get("max_agents"),
            }
            for r in repos
        ],
        "queue": {"depth": queue_sum["depth"], "by_kind": queue_sum["by_kind"]},
        "open_questions_count": len(open_qs),
        "open_suggestions_count": len(open_sugs),
        "schedule": sched,
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }

    if as_json:
        output_fn(redact_text(json.dumps(snapshot, indent=2)))
    else:
        state_lbl = "PAUSED" if snapshot["paused"] else ("RUNNING" if lock_info["alive"] else "STANDBY")
        outage_lines: List[str] = []
        for pk, info in sorted(provider_outages.items()):
            if not isinstance(info, Mapping):
                continue
            code = str(info.get("reason_code") or info.get("reason") or "OUTAGE")
            waiting = list(info.get("waiting_repos") or ())
            w_part = f" | waiting={','.join(waiting)}" if waiting else ""
            if info.get("circuit_breaker_tripped"):
                outage_lines.append(
                    f"  Outage [{pk}] : {code} — waiting for warm Colab session (circuit breaker open){w_part}"
                )
            elif info.get("in_cooldown"):
                nxt = info.get("next_retry_at") or info.get("reset_at_iso") or "unknown"
                wait_s = int(round(float(info.get("wait_sec") or 0.0)))
                outage_lines.append(f"  Outage [{pk}] : {code} — next probe {nxt} (~{wait_s}s){w_part}")
            else:
                outage_lines.append(f"  Outage [{pk}] : {code}{w_part}")
        lines = [
            f"PlatoDoom AFK Factory Status: {state_lbl}",
            f"  AFK Home     : {paths.afk_home}",
            f"  Provider     : {eff_prov['provider_mode']} (model={eff_prov['platodoom_model']}, failover={eff_prov['failover_policy']})",
            f"  Colab Warm   : {live_colab['active_session_count'] if live_colab is not None else 'skipped (pure agy)'}",
            *outage_lines,
            f"  Telegram     : {'configured' if auth_sum['telegram_configured'] else 'not configured'} ({auth_sum['telegram_token_preview'] or 'unset'})",
            f"  Webhook      : {'configured' if auth_sum['webhook_tunnel_configured'] else 'local-only / skipped'}",
            f"  Enrolled     : {len(repos)} repo(s) | Queue: {queue_sum['depth']} | Q-NNN: {len(open_qs)} | S-NNN: {len(open_sugs)}",
            f"  Schedule     : {sched['time'] if sched.get('configured') else 'not scheduled'}",
        ]
        output_fn(redact_text("\n".join(lines)))
    return 0


def _handle_preflight(
    args: List[str],
    *,
    paths: AfkPaths,
    env: Mapping[str, str],
    output_fn: Callable[[str], None],
) -> int:
    as_json = _pop_bool_flag(args, "--json")
    check_net = _pop_bool_flag(args, "--check-network")
    t0 = time.monotonic()

    checks: List[Dict[str, Any]] = []
    ok = True

    # 1. Config schema validation
    settings: Optional[Dict[str, Any]] = None
    repos: List[Dict[str, Any]] = []
    try:
        s_res = load_and_validate_settings(paths.settings_path, create_if_missing=True, paths=paths)
        settings = s_res["settings"]
        r_res = load_and_validate_repos(
            paths.repos_path, check_paths_exist=False, create_if_missing=True, paths=paths
        )
        repos = list(r_res.get("repos") or [])
        checks.append({"name": "config_schema", "ok": True, "detail": "settings.json and repos.json valid"})
    except SchemaValidationError as exc:
        ok = False
        checks.append({"name": "config_schema", "ok": False, "detail": redact_text(str(exc))})

    # 2. 0600 file permissions check
    bad_perms: List[str] = []
    for fp in (paths.env_file, paths.settings_path, paths.repos_path):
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

    # 3. Disk free space headroom
    min_free = float(((settings or {}).get("retention") or {}).get("min_free_disk_gib") or 10.0)
    try:
        usage = shutil.disk_usage(paths.afk_home if paths.afk_home.exists() else Path.home())
        free_gib = usage.free / (1024**3)
        disk_ok = free_gib >= min_free
        checks.append(
            {
                "name": "disk_headroom",
                "ok": disk_ok,
                "detail": f"{free_gib:.1f} GiB free (min {min_free:.1f} GiB)",
            }
        )
        if not disk_ok:
            ok = False
    except OSError as exc:
        checks.append({"name": "disk_headroom", "ok": False, "detail": str(exc)})

    # 4. Provider readiness (pure-agy 0-probe guarantee)
    if settings is not None:
        eff_prov = resolve_effective_provider_config(settings)
        colab_sum = collect_live_colab_status_summary(settings, repos, env=env)
        checks.append(
            {
                "name": "provider_policy",
                "ok": True,
                "detail": f"mode={eff_prov['provider_mode']}, model={eff_prov['platodoom_model']}, failover={eff_prov['failover_policy']}, warm_colab={colab_sum['active_session_count'] if colab_sum is not None else 'skipped'}",
            }
        )

    # 5. Telegram configuration (local check + optional live getMe if --check-network or loopback override)
    if settings is not None:
        creds = resolve_telegram_credentials(settings, env=env, paths=paths)
        if not creds["enabled"]:
            checks.append({"name": "telegram", "ok": True, "detail": "disabled (optional)"})
        elif not creds["token"] or not creds["chat_id"]:
            ok = False
            checks.append({"name": "telegram", "ok": False, "detail": "enabled in settings.json but missing token or chat_id"})
        else:
            is_loopback = creds["api_base_url"].startswith(("http://127.0.0.1", "http://localhost"))
            if check_net or is_loopback:
                try:
                    me = verify_telegram_bot(creds["token"], api_base_url=creds["api_base_url"], timeout_sec=1.5)
                    checks.append({"name": "telegram", "ok": True, "detail": f"reachable (@{me.get('username')})"})
                except Exception as exc:
                    ok = False
                    checks.append({"name": "telegram", "ok": False, "detail": redact_text(str(exc))})
            else:
                checks.append({"name": "telegram", "ok": True, "detail": "configured (pass --check-network to probe getMe)"})

    # 6. Optional tunnel check
    if settings is not None:
        tun = settings.get("tunnel") or {}
        if not tun.get("zone_domain"):
            checks.append({"name": "webhook_tunnel", "ok": True, "detail": "unconfigured (Telegram + local watchers mode)"})
        else:
            cf_ok = bool(paths.cloudflared_bin)
            checks.append(
                {
                    "name": "webhook_tunnel",
                    "ok": cf_ok,
                    "detail": f"configured ({tun.get('webhook_hostname')}, cloudflared={'found' if cf_ok else 'missing'})",
                }
            )
            if not cf_ok:
                ok = False

    # 7. GitHub CLI check (non-blocking if only local repos)
    has_remote_repo = any(bool(r.get("github_slug")) for r in repos)
    if has_remote_repo or check_net:
        gh_st = check_gh_auth_detailed(gh_bin=paths.gh_bin, timeout_sec=1.5)
        checks.append(
            {
                "name": "github_cli",
                "ok": bool(gh_st["ok"]) if has_remote_repo else True,
                "detail": f"authenticated as {gh_st['username']}" if gh_st["ok"] else "unauthenticated (local-only mode still supported)",
            }
        )
        if has_remote_repo and not gh_st["ok"]:
            ok = False
    else:
        checks.append({"name": "github_cli", "ok": True, "detail": "no remote GitHub repos enrolled (skipped)"})

    report = {
        "ok": ok,
        "afk_home": str(paths.afk_home),
        "checks": checks,
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }
    if as_json:
        output_fn(redact_text(json.dumps(report, indent=2)))
    else:
        lines = [f"PlatoDoom AFK Preflight: {'PASS' if ok else 'FAIL'} ({report['elapsed_ms']} ms)"]
        for c in checks:
            mark = "✓" if c["ok"] else "✗"
            lines.append(f"  {mark} {c['name']}: {c['detail']}")
        output_fn(redact_text("\n".join(lines)))
    return 0 if ok else 1


def _handle_telegram(
    args: List[str],
    *,
    paths: AfkPaths,
    env: Mapping[str, str],
    output_fn: Callable[[str], None],
) -> int:
    as_json = _pop_bool_flag(args, "--json")
    sub = args.pop(0).strip().lower() if args and not args[0].startswith("-") else "status"

    if sub == "setup":
        token = _pop_flag_val(args, "--token")
        chat_id = _pop_flag_val(args, "--chat-id")
        api_base = _pop_flag_val(args, "--api-base-url")
        cap_to_s = _pop_flag_val(args, "--capture-timeout")
        auto_cap = _pop_bool_flag(args, "--auto-capture")
        non_int = _pop_bool_flag(args, "--non-interactive")
        no_ping = _pop_bool_flag(args, "--no-confirm")
        try:
            res = setup_telegram_auth(
                token=token,
                chat_id=chat_id,
                auto_capture=auto_cap,
                capture_timeout_sec=float(cap_to_s) if cap_to_s else 30.0,
                api_base_url=api_base,
                send_confirmation=not no_ping,
                non_interactive=non_int,
                output_fn=lambda msg: None if as_json else output_fn(msg),
                env=env,
                paths=paths,
            )
            if as_json:
                output_fn(redact_text(json.dumps(res, indent=2)))
            else:
                output_fn(
                    f"✓ Telegram configured (@{res['bot_username']}, token={res['token_preview']}, "
                    f"chat_id={res['chat_id']}, confirmed={res['confirmation_sent']})"
                )
            return 0
        except Exception as exc:
            err_msg = redact_text(str(exc))
            if as_json:
                output_fn(json.dumps({"ok": False, "error": err_msg}, indent=2))
            else:
                output_fn(f"Error: {err_msg}")
            return 1

    if sub == "status":
        st = get_afk_auth_status_summary(env=env, paths=paths)
        q_store = load_human_questions_store(paths.human_questions_path)
        payload = {
            "ok": True,
            "telegram_configured": st["telegram_configured"],
            "telegram_enabled": st["telegram_enabled"],
            "token_preview": st["telegram_token_preview"],
            "token_source": st["telegram_token_source"],
            "chat_id_set": st["telegram_chat_id_set"],
            "update_offset": q_store.get("update_offset"),
            "last_poll_at": q_store.get("last_poll_at"),
            "last_poll_error": q_store.get("last_poll_error"),
            "unauthorized_attempts_count": len(q_store.get("unauthorized_attempts") or []),
            "open_questions_count": len(get_open_human_questions(q_store)),
        }
        if as_json:
            output_fn(redact_text(json.dumps(payload, indent=2)))
        else:
            output_fn(
                f"Telegram status: {'configured' if st['telegram_configured'] else 'not configured'} "
                f"(token={st['telegram_token_preview'] or 'unset'}, chat_id_set={st['telegram_chat_id_set']}, "
                f"offset={q_store.get('update_offset')}, open_q={payload['open_questions_count']})"
            )
        return 0

    if sub == "test":
        api_base_override = _pop_flag_val(args, "--api-base-url")
        settings, _ = ensure_default_afk_configs(paths)
        creds = resolve_telegram_credentials(settings, env=env, paths=paths)
        if api_base_override:
            creds["api_base_url"] = api_base_override.rstrip("/")
        if not creds.get("token") or not creds.get("chat_id"):
            msg = "Telegram is not configured (missing TELEGRAM_BOT_TOKEN or chat_id)."
            if as_json:
                output_fn(json.dumps({"ok": False, "error": msg}, indent=2))
            else:
                output_fn(f"Error: {msg}")
            return 1
        try:
            me = verify_telegram_bot(creds["token"], api_base_url=creds["api_base_url"])
            sent = send_telegram_message(
                creds["token"],
                creds["chat_id"],
                "PlatoDoom AFK Factory — Telegram test ping succeeded.",
                api_base_url=creds["api_base_url"],
            )
            res = {"ok": True, "bot_username": me.get("username"), **sent}
            if as_json:
                output_fn(redact_text(json.dumps(res, indent=2)))
            else:
                output_fn(f"✓ Telegram test ping delivered via @{me.get('username')} (msg_id={sent.get('first_message_id')})")
            return 0
        except Exception as exc:
            err_msg = redact_text(str(exc))
            if as_json:
                output_fn(json.dumps({"ok": False, "error": err_msg}, indent=2))
            else:
                output_fn(f"Error: {err_msg}")
            return 1

    if sub == "poll":
        wait_flag = _pop_bool_flag(args, "--wait")
        to_str = _pop_flag_val(args, "--timeout")
        timeout_sec = int(to_str) if to_str and to_str.isdigit() else (10 if wait_flag else 0)
        settings, repos_doc = ensure_default_afk_configs(paths)
        res = poll_and_process_telegram_updates(
            settings=settings,
            repos=repos_doc.get("repos") or [],
            timeout_seconds=timeout_sec,
            questions_path=paths.human_questions_path,
            suggestions_path=paths.suggestions_path,
            state_path=paths.afk_state_path,
            repos_path=paths.repos_path,
            settings_path=paths.settings_path,
            queue_path=paths.event_queue_path,
            rsi_paths=resolve_rsi_paths(env=env),
            env=env,
        )
        if as_json:
            safe_res = {k: v for k, v in res.items() if k not in ("active_settings", "active_repos")}
            output_fn(redact_text(json.dumps(safe_res, indent=2)))
        else:
            output_fn(f"Telegram poll complete: processed={res.get('processed', 0)}, unauthorized={res.get('unauthorized', 0)}")
        return 0 if res.get("ok") else 1

    output_fn(f"Unknown telegram subcommand '{sub}'. Expected: setup | status | test | poll")
    return 2


def _handle_provider(
    args: List[str],
    *,
    paths: AfkPaths,
    env: Mapping[str, str],
    output_fn: Callable[[str], None],
) -> int:
    as_json = _pop_bool_flag(args, "--json")
    settings, repos_doc = ensure_default_afk_configs(paths)
    repos = list(repos_doc.get("repos") or [])
    sub = args.pop(0).strip().lower() if args and not args[0].startswith("-") else "show"

    try:
        if sub in ("show", "status"):
            eff = resolve_effective_provider_config(settings)
            live = collect_live_colab_status_summary(settings, repos, env=env)
            outages = get_all_provider_outages(only_active=True, paths=resolve_rsi_paths(env=env))
            payload = {"ok": True, "effective": eff, "live_colab": live, "provider_outages": outages}
            if as_json:
                output_fn(json.dumps(payload, indent=2))
            else:
                line = (
                    f"Provider: {eff['provider_mode']} | Model: {eff['platodoom_model']} | "
                    f"Failover: {eff['failover_policy']} | Cold-boot: {'on' if eff['allow_cold_boot'] else 'off'}"
                )
                if outages:
                    outage_strs = [
                        f"{pk}={info.get('reason_code') or info.get('reason')}"
                        + (" (circuit-open)" if info.get("circuit_breaker_tripped") else " (cooldown)")
                        for pk, info in sorted(outages.items())
                    ]
                    line += f" | Outages: {', '.join(outage_strs)}"
                output_fn(line)
            return 0

        if sub == "set":
            if not args or args[0].lower() not in VALID_PROVIDER_MODES:
                output_fn(f"Usage: platodoom afk provider set <{'|'.join(sorted(VALID_PROVIDER_MODES))}>")
                return 2
            mode = args[0].lower()
            updated = upsert_settings_providers_config({"default": mode}, settings_path=paths.settings_path, paths=paths)
            cleared_colab = False
            if mode in ("hybrid", "agy"):
                clr = clear_provider_cooldown(
                    "platodoom-colab",
                    clear_circuit_breaker=True,
                    paths=resolve_rsi_paths(env=env),
                )
                cleared_colab = bool(clr.get("cleared"))
                try:
                    from platodoom.afk.llm_runner import release_shared_colab_endpoint_managers

                    release_shared_colab_endpoint_managers()
                except Exception:
                    pass
            res = {"ok": True, "providers": updated["providers"], "cleared_colab_outage": cleared_colab}
            note = " (cleared platodoom-colab outage block; queued work can resume)" if cleared_colab else ""
            output_fn(json.dumps(res, indent=2) if as_json else f"✓ Provider set to '{mode}'{note}")
            return 0

        if sub == "model":
            if not args:
                output_fn("Usage: platodoom afk provider model <active|catalog-llm-alias>")
                return 2
            alias = extract_platodoom_alias(args[0])
            norm = "active" if alias.lower() == "active" else alias
            errs = validate_platodoom_targets_against_catalog([("providers.platodoom_model", norm, False)])
            if errs:
                raise SchemaValidationError("Invalid model alias", errs)
            updated = upsert_settings_providers_config({"platodoom_model": norm}, settings_path=paths.settings_path, paths=paths)
            res = {"ok": True, "providers": updated["providers"]}
            output_fn(json.dumps(res, indent=2) if as_json else f"✓ PlatoDoom model set to '{norm}'")
            return 0

        if sub == "failover":
            if not args or args[0].lower() not in VALID_FAILOVER_POLICIES:
                output_fn(f"Usage: platodoom afk provider failover <{'|'.join(sorted(VALID_FAILOVER_POLICIES))}>")
                return 2
            pol = args[0].lower()
            updated = upsert_settings_providers_config({"failover_policy": pol}, settings_path=paths.settings_path, paths=paths)
            res = {"ok": True, "providers": updated["providers"]}
            output_fn(json.dumps(res, indent=2) if as_json else f"✓ Failover policy set to '{pol}'")
            return 0

        if sub in ("cold-boot", "cold_boot"):
            if not args or args[0].lower() not in ("on", "off"):
                output_fn("Usage: platodoom afk provider cold-boot <on|off>")
                return 2
            val = args[0].lower() == "on"
            updated = upsert_settings_providers_config({"allow_cold_boot": val}, settings_path=paths.settings_path, paths=paths)
            res = {"ok": True, "providers": updated["providers"]}
            output_fn(json.dumps(res, indent=2) if as_json else f"✓ allow_cold_boot set to '{'on' if val else 'off'}'")
            return 0

        if sub == "repo":
            if len(args) < 2:
                output_fn("Usage: platodoom afk provider repo <repo-id> <platodoom-colab|hybrid|agy|off>")
                return 2
            rid, raw_mode = args[0], args[1].lower()
            new_mode = None if raw_mode in ("off", "clear", "default") else raw_mode
            update_enrolled_repo(
                rid,
                lambda d: d.__setitem__("provider", new_mode) if new_mode else d.pop("provider", None),
                repos_path=paths.repos_path,
                paths=paths,
            )
            output_fn(json.dumps({"ok": True, "repo_id": rid, "provider": new_mode}, indent=2) if as_json else f"✓ Repo '{rid}' provider set to '{new_mode or 'inherit global'}'")
            return 0

        if sub in ("repo-model", "repo_model"):
            if len(args) < 2:
                output_fn("Usage: platodoom afk provider repo-model <repo-id> <active|alias|off>")
                return 2
            rid, raw_m = args[0], args[1]
            new_m = None if raw_m.lower() in ("off", "clear", "default") else extract_platodoom_alias(raw_m)
            if new_m is not None:
                new_m = "active" if new_m.lower() == "active" else new_m
            update_enrolled_repo(
                rid,
                lambda d: d.__setitem__("platodoom_model", new_m) if new_m else d.pop("platodoom_model", None),
                repos_path=paths.repos_path,
                paths=paths,
            )
            output_fn(json.dumps({"ok": True, "repo_id": rid, "platodoom_model": new_m}, indent=2) if as_json else f"✓ Repo '{rid}' model set to '{new_m or 'inherit global'}'")
            return 0
    except Exception as exc:
        err_msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": err_msg}, indent=2) if as_json else f"Error: {err_msg}")
        return 1

    output_fn(f"Unknown provider subcommand '{sub}'.")
    return 2


def _handle_repos(
    args: List[str],
    *,
    paths: AfkPaths,
    output_fn: Callable[[str], None],
) -> int:
    as_json = _pop_bool_flag(args, "--json")
    ensure_default_afk_configs(paths)
    sub = args.pop(0).strip().lower() if args and not args[0].startswith("-") else "list"

    try:
        if sub == "list":
            doc = load_and_validate_repos(paths.repos_path, check_paths_exist=False, paths=paths)
            repos = doc["repos"]
            if as_json:
                output_fn(json.dumps({"ok": True, "repos": repos}, indent=2))
            else:
                if not repos:
                    output_fn("(no enrolled repositories)")
                else:
                    for r in repos:
                        output_fn(
                            f"- {r['id']} [{r['mode']}] {r['local_path']} "
                            f"(github={r.get('github_slug') or 'local-only'})"
                        )
            return 0

        if sub == "add":
            repo_id = _pop_flag_val(args, "--id")
            gh_slug = _pop_flag_val(args, "--github")
            iface = (_pop_flag_val(args, "--interface") or "cli").lower()
            default_br = _pop_flag_val(args, "--default-branch") or "main"
            afk_br = _pop_flag_val(args, "--afk-branch") or "afk"
            if not args:
                output_fn("Usage: platodoom afk repos add <local-git-path> [--id slug] [--github owner/repo] [--interface gui|cli]")
                return 2
            lp = Path(args[0]).expanduser().resolve()
            slug = (repo_id or lp.name).lower().replace("_", "-").replace(" ", "-")
            doc = append_enrolled_repo(
                {
                    "id": slug,
                    "local_path": str(lp),
                    "github_slug": gh_slug,
                    "mode": "active",
                    "default_branch": default_br,
                    "afk_branch": afk_br,
                    "interface_type": iface,
                    "runtime": {"bootstrap": True},
                },
                repos_path=paths.repos_path,
                check_paths_exist=True,
                paths=paths,
            )
            output_fn(json.dumps({"ok": True, "id": slug, "repos": doc["repos"]}, indent=2) if as_json else f"✓ Enrolled '{slug}' ({lp})")
            return 0

        if sub in ("pause", "resume"):
            if not args:
                output_fn(f"Usage: platodoom afk repos {sub} <repo-id>")
                return 2
            rid = args[0]
            new_mode = "paused" if sub == "pause" else "active"
            update_enrolled_repo(rid, lambda d: d.__setitem__("mode", new_mode), repos_path=paths.repos_path, paths=paths)
            output_fn(json.dumps({"ok": True, "id": rid, "mode": new_mode}, indent=2) if as_json else f"✓ Repo '{rid}' mode set to '{new_mode}'")
            return 0

        if sub == "remove":
            if not args:
                output_fn("Usage: platodoom afk repos remove <repo-id>")
                return 2
            rid = args[0]
            remove_enrolled_repo(rid, repos_path=paths.repos_path, paths=paths)
            output_fn(json.dumps({"ok": True, "removed": rid}, indent=2) if as_json else f"✓ Removed repo '{rid}'")
            return 0
    except Exception as exc:
        err_msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": err_msg}, indent=2) if as_json else f"Error: {err_msg}")
        return 1

    output_fn(f"Unknown repos subcommand '{sub}'. Expected: list | add | pause | resume | remove")
    return 2


def _handle_schedule(
    args: List[str],
    *,
    paths: AfkPaths,
    output_fn: Callable[[str], None],
) -> int:
    as_json = _pop_bool_flag(args, "--json")
    skip_lc = _pop_bool_flag(args, "--skip-launchctl")
    plist_override = _pop_flag_val(args, "--plist-path")
    sub = args.pop(0).strip().lower() if args and not args[0].startswith("-") else "status"

    try:
        if sub == "status":
            st = get_launchd_drain_schedule_status(plist_path=plist_override, paths=paths)
            if as_json:
                output_fn(json.dumps({"ok": True, **st}, indent=2))
            else:
                output_fn(
                    f"AFK Drain Schedule ({st['label']}): "
                    + (f"daily at {st['time']} (repo={st.get('repo_id') or 'all'})" if st.get("configured") else "not scheduled")
                )
            return 0
        if sub == "set":
            repo_id = _pop_flag_val(args, "--repo")
            if not args:
                output_fn("Usage: platodoom afk schedule set HH:MM [--repo <id>]")
                return 2
            res = set_launchd_drain_schedule(
                time_str=args[0],
                repo_id=repo_id,
                plist_path=plist_override,
                paths=paths,
                skip_launchctl=skip_lc,
            )
            output_fn(json.dumps(res, indent=2) if as_json else f"✓ Scheduled nightly drain at {res['time']} ({res['plist_path']})")
            return 0
        if sub == "remove":
            res = remove_launchd_drain_schedule(plist_path=plist_override, skip_launchctl=skip_lc)
            output_fn(json.dumps(res, indent=2) if as_json else f"✓ Removed nightly drain schedule (removed={res['removed']})")
            return 0
    except Exception as exc:
        err_msg = redact_text(str(exc))
        output_fn(json.dumps({"ok": False, "error": err_msg}, indent=2) if as_json else f"Error: {err_msg}")
        return 1

    output_fn(f"Unknown schedule subcommand '{sub}'. Expected: status | set | remove")
    return 2


def run_afk_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    active_session: Any = None,
    output_fn: Optional[Callable[[str], None]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """Native entrypoint for `platodoom afk <subcommand>`."""
    _ensure_part2_handlers_registered()
    eff_env = dict(env) if env is not None else dict(os.environ)
    emit = output_fn if output_fn is not None else print
    raw_args = list(argv) if argv is not None else list(sys.argv[1:])
    paths = resolve_afk_paths(env=eff_env)

    if not raw_args or raw_args[0].lower() in ("help", "-h", "--help"):
        emit(_format_afk_help())
        return 0

    sub = raw_args[0].strip().lower()
    rest = list(raw_args[1:])

    # Check Part 2 registered extension handlers first
    if sub in _SUBCOMMAND_HANDLERS:
        return int(
            _SUBCOMMAND_HANDLERS[sub](
                rest,
                active_session=active_session,
                output_fn=emit,
                env=eff_env,
                paths=paths,
            )
        )

    if sub == "tools":
        return run_tools_cli(rest, env=eff_env)
    if sub == "setup":
        as_json = _pop_bool_flag(rest, "--json")
        res = run_interactive_afk_setup(env=eff_env, paths=paths, output_fn=emit)
        if as_json:
            emit(redact_text(json.dumps(res, indent=2)))
        return 0
    if sub == "telegram":
        return _handle_telegram(rest, paths=paths, env=eff_env, output_fn=emit)
    if sub == "provider":
        return _handle_provider(rest, paths=paths, env=eff_env, output_fn=emit)
    if sub == "repos":
        return _handle_repos(rest, paths=paths, output_fn=emit)
    if sub == "schedule":
        return _handle_schedule(rest, paths=paths, output_fn=emit)
    if sub == "status":
        return _handle_status(rest, paths=paths, env=eff_env, output_fn=emit)
    if sub == "preflight":
        return _handle_preflight(rest, paths=paths, env=eff_env, output_fn=emit)

    emit(f"Unknown `platodoom afk` subcommand '{sub}'. Run `platodoom afk --help`.")
    return 2


if __name__ == "__main__":
    raise SystemExit(run_afk_cli())
