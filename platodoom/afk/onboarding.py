"""Guided, skippable, revisitable authentication & onboarding for PlatoDoom AFK Factory.

Supports:
- Telegram BotFather token setup (live `getMe`, explicit chat ID OR `/start` auto-capture,
  live confirmation ping, `0600` `.env` & `settings.json`, masked output).
- GitHub (`gh`) auth & scope diagnostics (`repo`, optional `admin:repo_hook`).
- Optional named Cloudflare tunnel + 256-bit `AFK_WEBHOOK_SECRET` (`0600`), cleanly skippable
  so Telegram + local watchers mode works out-of-the-box without a domain.
- Provider/model policy & repository enrollment.
"""

from __future__ import annotations

import getpass
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    SchemaValidationError,
    append_enrolled_repo,
    default_settings_dict,
    ensure_default_afk_configs,
    load_and_validate_repos,
    load_and_validate_settings,
    upsert_settings_providers_config,
    upsert_settings_telegram_config,
    upsert_settings_tunnel_config,
)
from platodoom.afk.git_gh import check_gh_auth_detailed
from platodoom.afk.human_questions import update_human_questions_store
from platodoom.afk.paths import (
    DEFAULT_FAILOVER_POLICY,
    DEFAULT_PLATODOOM_MODEL,
    DEFAULT_PROVIDER_MODE,
    AfkPaths,
    ensure_afk_layout,
    resolve_afk_paths,
    resolve_env_secret,
    upsert_afk_env_secret,
)
from platodoom.afk.telegram import (
    DEFAULT_API_BASE_URL,
    fetch_telegram_updates,
    resolve_telegram_credentials,
    send_telegram_message,
    set_telegram_bot_commands,
    verify_telegram_bot,
)
from platodoom.afk.tools.redact import redact_text
from platodoom.afk.tunnel import (
    DEFAULT_WEBHOOK_LOCAL_PORT,
    DEFAULT_WEBHOOK_PATH,
    generate_opaque_tunnel_name,
    generate_opaque_webhook_hostname,
)
from platodoom.onboarding import mask_secret_preview
from platodoom.rsi.fs_utils import read_json_safe


def get_afk_auth_status_summary(
    *,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Strictly zero-network, zero-raw-secret local AFK readiness summary."""
    eff_env = env if env is not None else os.environ
    resolved = paths or resolve_afk_paths(env=eff_env)

    raw_settings = read_json_safe(resolved.settings_path)
    settings_dict = raw_settings if isinstance(raw_settings, dict) else default_settings_dict(resolved)
    tg = settings_dict.get("telegram") if isinstance(settings_dict.get("telegram"), Mapping) else {}
    tun = settings_dict.get("tunnel") if isinstance(settings_dict.get("tunnel"), Mapping) else {}
    prov = settings_dict.get("providers") if isinstance(settings_dict.get("providers"), Mapping) else {}

    token_res = resolve_env_secret("TELEGRAM_BOT_TOKEN", eff_env, paths=resolved)
    token_val = token_res.get("key") or ""
    wh_res = resolve_env_secret("AFK_WEBHOOK_SECRET", eff_env, paths=resolved)
    wh_val = wh_res.get("key") or ""

    raw_repos = read_json_safe(resolved.repos_path)
    repo_count = (
        len(raw_repos.get("repos") or [])
        if isinstance(raw_repos, dict) and isinstance(raw_repos.get("repos"), list)
        else 0
    )

    chat_id_set = bool(tg.get("chat_id") is not None and str(tg.get("chat_id")).strip())
    tg_enabled = bool(tg.get("enabled") is True)
    tg_configured = bool(token_val and chat_id_set and tg_enabled)
    webhook_configured = bool(tun.get("zone_domain") and tun.get("webhook_hostname") and wh_val)

    return {
        "afk_home": str(resolved.afk_home),
        "telegram_configured": tg_configured,
        "telegram_enabled": tg_enabled,
        "telegram_token_configured": bool(token_val),
        "telegram_token_source": token_res.get("source"),
        "telegram_token_preview": mask_secret_preview(token_val) if token_val else None,
        "telegram_chat_id_set": chat_id_set,
        "webhook_tunnel_configured": webhook_configured,
        "webhook_secret_configured": bool(wh_val),
        "webhook_secret_preview": mask_secret_preview(wh_val) if wh_val else None,
        "webhook_hostname": tun.get("webhook_hostname"),
        "tunnel_zone_domain": tun.get("zone_domain"),
        "provider_default": str(prov.get("default") or DEFAULT_PROVIDER_MODE),
        "platodoom_model": str(prov.get("platodoom_model") or DEFAULT_PLATODOOM_MODEL),
        "failover_policy": str(prov.get("failover_policy") or DEFAULT_FAILOVER_POLICY),
        "enrolled_repo_count": repo_count,
    }


def _auto_capture_owner_chat(
    token: str,
    *,
    api_base_url: str,
    timeout_sec: float = 120.0,
    output_fn: Callable[[str], None] = print,
    questions_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """Polls `getUpdates` in a bounded loop until the owner sends `/start` or a verification message."""
    output_fn(
        f"Waiting for you to message your bot in Telegram (open your bot and tap Start or send /start — up to {int(timeout_sec)}s)..."
    )
    deadline = time.monotonic() + max(1.0, float(timeout_sec))
    offset: Optional[int] = None

    while time.monotonic() < deadline:
        remaining = max(0.2, deadline - time.monotonic())
        poll_t = min(2, int(remaining)) if remaining >= 1.5 else 0
        updates = fetch_telegram_updates(
            token,
            offset=offset,
            timeout_seconds=poll_t,
            api_base_url=api_base_url,
        )
        for upd in sorted(
            [u for u in updates if isinstance(u, Mapping) and isinstance(u.get("update_id"), int)],
            key=lambda u: int(u["update_id"]),
        ):
            uid = int(upd["update_id"])
            offset = uid + 1
            msg = upd.get("message")
            if not isinstance(msg, Mapping):
                continue
            sender = msg.get("from") if isinstance(msg.get("from"), Mapping) else {}
            if sender.get("is_bot") is True:
                continue
            chat = msg.get("chat") if isinstance(msg.get("chat"), Mapping) else {}
            raw_cid = chat.get("id")
            if raw_cid is None:
                continue
            chat_id = str(raw_cid).strip()
            user_id = str(sender.get("id")).strip() if sender.get("id") is not None else None
            # Persist update_offset past the captured message so it isn't reprocessed later!
            update_human_questions_store(
                lambda d, nxt=offset: d.__setitem__(
                    "update_offset", max(int(d.get("update_offset") or 0), nxt)
                ),
                questions_path=questions_path,
            )
            return {"chat_id": chat_id, "user_id": user_id, "update_id": uid}
        if time.monotonic() < deadline:
            time.sleep(min(0.25, max(0.05, deadline - time.monotonic())))

    raise TimeoutError(
        f"Timed out after {timeout_sec:.1f}s waiting for owner /start message in Telegram."
    )


def setup_telegram_auth(
    *,
    token: Optional[str] = None,
    chat_id: Optional[str] = None,
    allowed_user_ids: Optional[Sequence[str]] = None,
    auto_capture: bool = False,
    capture_timeout_sec: float = 120.0,
    api_base_url: Optional[str] = None,
    send_confirmation: bool = True,
    non_interactive: bool = False,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Guided/non-interactive Telegram Bot setup with live `getMe`, owner chat binding, confirmation ping, and `0600` persistence."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved = ensure_afk_layout(paths or resolve_afk_paths(env=eff_env))
    ensure_default_afk_configs(resolved)

    eff_base = (
        str(api_base_url).strip().rstrip("/")
        if isinstance(api_base_url, str) and api_base_url.strip()
        else str(
            eff_env.get("PLATODOOM_AFK_TELEGRAM_API_BASE_URL")
            or eff_env.get("AFK_TELEGRAM_API_BASE_URL")
            or DEFAULT_API_BASE_URL
        )
        .strip()
        .rstrip("/")
    )

    clean_token = str(token or "").strip()
    if not clean_token:
        existing_tok = resolve_env_secret("TELEGRAM_BOT_TOKEN", eff_env, paths=resolved).get("key")
        if non_interactive:
            clean_token = str(existing_tok or "").strip()
        else:
            prompt = (
                f"Telegram BotFather token (Enter to keep {mask_secret_preview(existing_tok)}): "
                if existing_tok
                else "Telegram BotFather token (from @BotFather): "
            )
            entered = (input_fn(prompt) if input_fn is not None else getpass.getpass(prompt)).strip()
            clean_token = entered or str(existing_tok or "").strip()

    if not clean_token:
        raise ValueError("Missing Telegram bot token. Pass --token or paste a BotFather token.")

    # 1. Validate token live via getMe
    bot_info = verify_telegram_bot(clean_token, api_base_url=eff_base)
    bot_username = str(bot_info.get("username") or bot_info.get("first_name") or "bot")

    # 2. Resolve owner chat_id (explicit OR auto-captured via /start)
    captured_user_id: Optional[str] = None
    clean_chat_id = str(chat_id).strip() if chat_id is not None and str(chat_id).strip() else None

    if not clean_chat_id:
        if auto_capture:
            cap = _auto_capture_owner_chat(
                clean_token,
                api_base_url=eff_base,
                timeout_sec=capture_timeout_sec,
                output_fn=output_fn,
                questions_path=resolved.human_questions_path,
            )
            clean_chat_id = cap["chat_id"]
            captured_user_id = cap.get("user_id")
        elif not non_interactive:
            raw_cid = (
                input_fn("Owner Telegram chat_id (press Enter to auto-capture from your /start message): ")
                if input_fn is not None
                else input("Owner Telegram chat_id (press Enter to auto-capture from your /start message): ")
            ).strip()
            if raw_cid:
                clean_chat_id = raw_cid
            else:
                cap = _auto_capture_owner_chat(
                    clean_token,
                    api_base_url=eff_base,
                    timeout_sec=capture_timeout_sec,
                    output_fn=output_fn,
                    questions_path=resolved.human_questions_path,
                )
                clean_chat_id = cap["chat_id"]
                captured_user_id = cap.get("user_id")
        else:
            raise ValueError("Non-interactive Telegram setup requires --chat-id or --auto-capture.")

    eff_allowed: List[str] = [str(u).strip() for u in (allowed_user_ids or ()) if str(u).strip()]
    if captured_user_id and captured_user_id not in eff_allowed:
        eff_allowed.append(captured_user_id)

    # 3. Persist 0600 secret & validated settings.json atomically
    upsert_afk_env_secret("TELEGRAM_BOT_TOKEN", clean_token, paths=resolved, env=eff_env)
    updated_settings = upsert_settings_telegram_config(
        {
            "enabled": True,
            "chat_id": clean_chat_id,
            "allowed_user_ids": eff_allowed,
        },
        settings_path=resolved.settings_path,
        paths=resolved,
    )

    # Best-effort bot command registration
    try:
        set_telegram_bot_commands(clean_token, api_base_url=eff_base)
    except Exception:
        pass

    # 4. Send live confirmation ping
    confirmation_sent = False
    confirmation_msg_id: Optional[int] = None
    if send_confirmation:
        ping = send_telegram_message(
            clean_token,
            clean_chat_id,
            f"PlatoDoom AFK Factory connected to @{bot_username}. Owner chat bound successfully. Send /help anytime.",
            api_base_url=eff_base,
        )
        confirmation_sent = True
        confirmation_msg_id = ping.get("first_message_id")

    return {
        "ok": True,
        "bot_username": bot_username,
        "token_preview": mask_secret_preview(clean_token),
        "chat_id": clean_chat_id,
        "allowed_user_ids": eff_allowed,
        "confirmation_sent": confirmation_sent,
        "confirmation_message_id": confirmation_msg_id,
        "env_file": str(resolved.env_file),
        "settings_path": str(resolved.settings_path),
        "telegram": updated_settings.get("telegram"),
    }


def check_github_onboarding_status(*, gh_bin: Optional[str] = None) -> Dict[str, Any]:
    info = check_gh_auth_detailed(gh_bin=gh_bin)
    remediation: Optional[str] = None
    if not info["authenticated"]:
        remediation = "Run `gh auth login --scopes repo,admin:repo_hook` to enable GitHub PRs, issues, and webhooks (optional — local-only repos still work)."
    elif not info["has_repo_scope"]:
        remediation = "Run `gh auth refresh -s repo` to grant repository access."
    elif not info["has_admin_hook_scope"]:
        remediation = "Optional: run `gh auth refresh -s admin:repo_hook` to allow automatic GitHub webhook sync."
    return {**info, "remediation": remediation}


def run_interactive_github_login(
    *,
    gh_bin: Optional[str] = None,
    output_fn: Callable[[str], None] = print,
) -> Dict[str, Any]:
    """Runs interactive `gh auth login --web --scopes repo,admin:repo_hook` and returns refreshed status."""
    import subprocess

    exe = str(gh_bin or resolve_afk_paths().gh_bin or "gh").strip()
    output_fn(f"Launching `{exe} auth login --web --scopes repo,admin:repo_hook`...")
    try:
        subprocess.run(
            [exe, "auth", "login", "--hostname", "github.com", "--git-protocol", "https", "--web", "--scopes", "repo,admin:repo_hook"],
            check=False,
        )
    except OSError as exc:
        return {
            "ok": False,
            "authenticated": False,
            "username": None,
            "scopes": [],
            "has_repo_scope": False,
            "has_admin_hook_scope": False,
            "detail": f"Unable to run '{exe}': {exc}",
        }
    return check_github_onboarding_status(gh_bin=exe)


def setup_webhook_tunnel_config(
    *,
    zone_domain: Optional[str] = None,
    local_port: int = DEFAULT_WEBHOOK_LOCAL_PORT,
    webhook_path: str = DEFAULT_WEBHOOK_PATH,
    generate_secret: bool = True,
    skip: bool = False,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Configures user-chosen Cloudflare tunnel settings + 256-bit `0600` HMAC secret, or skips cleanly."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved = ensure_afk_layout(paths or resolve_afk_paths(env=eff_env))
    ensure_default_afk_configs(resolved)

    if skip or not zone_domain or not str(zone_domain).strip():
        return {
            "ok": True,
            "skipped": True,
            "configured": False,
            "mode": "telegram_and_local_watchers",
            "note": "Webhook tunnel skipped; AFK factory operates cleanly in Telegram + local-watchers mode.",
        }

    clean_zone = str(zone_domain).strip().lower().strip(".")
    tunnel_name = generate_opaque_tunnel_name()
    webhook_hostname = generate_opaque_webhook_hostname(clean_zone)

    secret_preview: Optional[str] = None
    if generate_secret:
        existing_sec = resolve_env_secret("AFK_WEBHOOK_SECRET", eff_env, paths=resolved).get("key")
        secret_val = existing_sec or secrets.token_hex(32)
        upsert_afk_env_secret("AFK_WEBHOOK_SECRET", secret_val, paths=resolved, env=eff_env)
        secret_preview = mask_secret_preview(secret_val)

    updated = upsert_settings_tunnel_config(
        {
            "tunnel_name": tunnel_name,
            "webhook_hostname": webhook_hostname,
            "webhook_path": webhook_path,
            "local_port": int(local_port),
            "zone_domain": clean_zone,
        },
        settings_path=resolved.settings_path,
        paths=resolved,
    )
    return {
        "ok": True,
        "skipped": False,
        "configured": True,
        "tunnel": updated.get("tunnel"),
        "webhook_secret_preview": secret_preview,
        "cloudflared_installed": bool(resolved.cloudflared_bin),
        "env_file": str(resolved.env_file),
    }


def run_interactive_afk_setup(
    *,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
) -> Dict[str, Any]:
    """Guided, 5-step skippable, revisitable interactive AFK onboarding wizard."""
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved = ensure_afk_layout(paths or resolve_afk_paths(env=eff_env))
    ensure_default_afk_configs(resolved)
    ask = input_fn if input_fn is not None else input

    output_fn("PlatoDoom AFK Factory — Guided Setup (press Enter to skip any step)")
    summary: Dict[str, Any] = {"ok": True, "afk_home": str(resolved.afk_home), "steps": {}}

    # Step 1: Telegram
    tg_choice = ask("[1/5] Configure Telegram Bot control plane? [y/N]: ").strip().lower()
    if tg_choice in ("y", "yes"):
        try:
            tg_res = setup_telegram_auth(
                input_fn=input_fn,
                output_fn=output_fn,
                env=eff_env,
                paths=resolved,
            )
            summary["steps"]["telegram"] = {"configured": True, "bot": tg_res["bot_username"]}
            output_fn(f"  ✓ Telegram bound to @{tg_res['bot_username']} ({tg_res['token_preview']})")
        except Exception as exc:
            summary["steps"]["telegram"] = {"configured": False, "error": redact_text(str(exc))}
            output_fn(f"  ! Telegram setup skipped after error: {redact_text(str(exc))}")
    else:
        summary["steps"]["telegram"] = {"skipped": True}

    # Step 2: GitHub CLI check / interactive sign-in
    gh_status = check_github_onboarding_status(gh_bin=resolved.gh_bin)
    if gh_status["authenticated"] and gh_status.get("has_repo_scope"):
        output_fn(
            f"[2/5] GitHub CLI: ✓ authenticated as {gh_status['username']} "
            f"(scopes: {', '.join(gh_status['scopes']) or 'default'})"
        )
    else:
        output_fn(f"[2/5] GitHub CLI: ○ not fully authenticated ({gh_status.get('remediation')})")
        gh_go = ask("  Sign into GitHub in browser now via `gh auth login`? [y/N]: ").strip().lower()
        if gh_go in ("y", "yes"):
            gh_status = run_interactive_github_login(gh_bin=resolved.gh_bin, output_fn=output_fn)
            if gh_status.get("authenticated"):
                output_fn(f"  ✓ GitHub authenticated as {gh_status['username']}")
    summary["steps"]["github"] = {
        "authenticated": gh_status["authenticated"],
        "username": gh_status["username"],
        "has_repo_scope": gh_status["has_repo_scope"],
        "has_admin_hook_scope": gh_status["has_admin_hook_scope"],
    }

    # Step 3: Optional Cloudflare Tunnel
    zone = ask("[3/5] Optional Cloudflare webhook zone domain (e.g. example.com; Enter to skip): ").strip()
    tun_res = setup_webhook_tunnel_config(
        zone_domain=zone or None,
        skip=not bool(zone),
        env=eff_env,
        paths=resolved,
    )
    summary["steps"]["tunnel"] = tun_res
    if tun_res.get("configured"):
        output_fn(f"  ✓ Configured opaque webhook host: {tun_res['tunnel']['webhook_hostname']}")
    else:
        output_fn("  ○ Skipped webhook tunnel (Telegram + local watchers mode active).")

    # Step 4: Provider / model policy
    prov_mode = ask(
        f"[4/5] Default LLM provider [platodoom-colab / hybrid / agy] (Enter for {DEFAULT_PROVIDER_MODE}): "
    ).strip().lower()
    if prov_mode:
        try:
            upsert_settings_providers_config(
                {"default": prov_mode},
                settings_path=resolved.settings_path,
                paths=resolved,
            )
            summary["steps"]["provider"] = {"default": prov_mode}
            output_fn(f"  ✓ Provider set to '{prov_mode}'")
        except SchemaValidationError as exc:
            summary["steps"]["provider"] = {"error": str(exc)}
            output_fn(f"  ! Invalid provider ignored: {exc}")
    else:
        summary["steps"]["provider"] = {"default": DEFAULT_PROVIDER_MODE, "kept_default": True}

    # Step 5: Optional repository enrollment
    repo_path_str = ask("[5/5] Local git repository path to enroll (Enter to skip): ").strip()
    if repo_path_str:
        rp = Path(repo_path_str).expanduser().resolve()
        slug = rp.name.lower().replace("_", "-").replace(" ", "-")
        iface = ask("  Interface type [gui/cli] (Enter for cli): ").strip().lower() or "cli"
        try:
            append_enrolled_repo(
                {
                    "id": slug,
                    "local_path": str(rp),
                    "github_slug": None,
                    "mode": "active",
                    "default_branch": "main",
                    "afk_branch": "afk",
                    "interface_type": iface if iface in ("gui", "cli") else "cli",
                    "runtime": {"bootstrap": True},
                },
                repos_path=resolved.repos_path,
                check_paths_exist=True,
                paths=resolved,
            )
            summary["steps"]["repo"] = {"enrolled": slug, "local_path": str(rp)}
            output_fn(f"  ✓ Enrolled repository '{slug}' ({rp})")
        except Exception as exc:
            summary["steps"]["repo"] = {"error": str(exc)}
            output_fn(f"  ! Could not enroll repository: {exc}")
    else:
        summary["steps"]["repo"] = {"skipped": True}

    return summary


def run_auth_afk_cli(
    argv: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
    output_fn: Callable[[str], None] = print,
) -> int:
    """Entrypoint for `platodoom auth telegram|github|afk [...]`."""
    args = list(argv or ())
    if not args:
        output_fn(
            "Usage: platodoom auth telegram [setup|status|test] | "
            "platodoom auth github [login|status] | platodoom auth afk [setup|status]"
        )
        return 2

    target = args[0].strip().lower()
    rest = args[1:]
    as_json = "--json" in rest

    if target == "github":
        sub = next((a for a in rest if not a.startswith("-")), "login").lower()
        if sub == "status":
            gh = check_github_onboarding_status()
            if as_json:
                output_fn(json.dumps(gh, indent=2))
            else:
                if gh["authenticated"]:
                    output_fn(
                        f"GitHub CLI: ✓ signed in as {gh['username']} "
                        f"(scopes: {', '.join(gh['scopes']) or 'default'})"
                    )
                else:
                    output_fn(f"GitHub CLI: ○ not signed in ({gh.get('remediation')})")
            return 0
        gh = run_interactive_github_login(output_fn=output_fn)
        if as_json:
            output_fn(json.dumps(gh, indent=2))
        elif gh.get("authenticated"):
            output_fn(
                f"✓ GitHub CLI signed in as {gh['username']} "
                f"(scopes: {', '.join(gh['scopes']) or 'default'})"
            )
        else:
            output_fn(f"! GitHub sign-in did not complete: {gh.get('detail')}")
            return 1
        return 0

    if target == "telegram":
        sub = next((a for a in rest if not a.startswith("-")), "setup").lower()
        if sub == "status":
            st = get_afk_auth_status_summary(env=env)
            if as_json:
                output_fn(json.dumps({"ok": True, **st}, indent=2))
            else:
                output_fn(
                    f"AFK Telegram: {'configured' if st['telegram_configured'] else 'not configured'} "
                    f"(token={st['telegram_token_preview'] or 'unset'}, chat_id_set={st['telegram_chat_id_set']})"
                )
            return 0
        from platodoom.afk.cli import run_afk_cli

        return run_afk_cli(["telegram", *rest], output_fn=output_fn, env=env)

    if target == "afk":
        sub = next((a for a in rest if not a.startswith("-")), "setup").lower()
        if sub == "status":
            st = get_afk_auth_status_summary(env=env)
            if as_json:
                output_fn(json.dumps({"ok": True, **st}, indent=2))
            else:
                output_fn(
                    f"AFK Home: {st['afk_home']}\n"
                    f"  Telegram : {'configured' if st['telegram_configured'] else 'not configured'} ({st['telegram_token_preview'] or 'unset'})\n"
                    f"  Webhook  : {'configured' if st['webhook_tunnel_configured'] else 'skipped/local-only'}\n"
                    f"  Provider : {st['provider_default']} (model={st['platodoom_model']}, failover={st['failover_policy']})"
                )
            return 0
        res = run_interactive_afk_setup(env=env, output_fn=output_fn)
        if as_json:
            output_fn(json.dumps(res, indent=2))
        return 0

    output_fn(f"Unknown auth target '{target}'.")
    return 2
