"""
User-Agnostic, Skippable First-Run Onboarding & Credential Management for platodoom.

Provides a seamless single-browser Google Colab sign-in plus clean terminal prompts
for optional HuggingFace and ngrok tokens (using ngrok primary when configured, with
free zero-account Cloudflare Quick Tunnels as automatic fallback). Every step is skippable on first launch and revisitable anytime via
`platodoom auth` or `/auth` inside the REPL.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import time
import webbrowser
from typing import Any, Callable, Dict, Mapping, Optional

from platodoom.config import (
    load_user_config,
    resolve_platodoom_config,
    resolve_user_config_path,
    save_user_config,
)

HF_TOKENS_URL = "https://huggingface.co/settings/tokens"
NGROK_TOKEN_URL = "https://dashboard.ngrok.com/get-started/your-authtoken"


def mask_secret_preview(secret: Optional[str]) -> str:
    """Returns a non-sensitive redacted preview of a token for terminal/JSON status display."""
    raw = str(secret or "").strip()
    if not raw:
        return "<not set>"
    if len(raw) <= 8:
        return "***"
    return f"{raw[:4]}...{raw[-4:]}"


def _resolve_colab_auth_profile_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    eff_env = env if env is not None else os.environ
    home_raw = eff_env.get("HOME")
    base_home = Path(home_raw).expanduser() if (home_raw and str(home_raw).strip()) else Path.home()
    return base_home / ".mcp-colab" / "chrome_profiles" / "colab_auth_mock"


_CHROME_EPOCH_OFFSET_SEC = 11644473600.0


def _inspect_colab_browser_session(env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """
    Inspects the `colab_auth_mock` Chromium profile's SQLite `Cookies` and `Device Bound Sessions`
    databases for real Google authentication state without reading or returning raw secret values (`ERR-20-09` #2).
    """
    profile_dir = _resolve_colab_auth_profile_dir(env=env)
    cookies_db = profile_dir / "Default" / "Cookies"
    dbsc_db = profile_dir / "Default" / "Device Bound Sessions"
    base_res: Dict[str, Any] = {
        "authenticated": False,
        "cookies_file_exists": False,
        "valid_sqlite": False,
        "has_sid": False,
        "has_psid": False,
        "has_dbsc": False,
        "dbsc_row_count": 0,
        "rotating_cookie_age_days": None,
        "reason": "no Cookies file found",
    }
    try:
        if not cookies_db.is_file():
            return base_res
        base_res["cookies_file_exists"] = True
        with cookies_db.open("rb") as fh:
            header = fh.read(16)
        if header != b"SQLite format 3\x00":
            base_res["reason"] = "Cookies file is empty or not a valid SQLite database"
            return base_res
        base_res["valid_sqlite"] = True
    except OSError:
        base_res["reason"] = "unable to read Cookies file"
        return base_res

    try:
        from scripts.provision_colab_serving import _inspect_dbsc_state, _inspect_google_cookie_state

        ck = _inspect_google_cookie_state(cookies_db)
        dbsc = _inspect_dbsc_state(dbsc_db) if dbsc_db.is_file() else None
    except Exception:
        ck = None
        dbsc = None

    if not isinstance(ck, Mapping):
        base_res["reason"] = "Cookies SQLite database could not be queried or lacks cookies table"
        return base_res

    has_sid = bool(ck.get("has_sid"))
    has_psid = bool(ck.get("has_psid"))
    has_dbsc = bool(isinstance(dbsc, Mapping) and dbsc.get("has_google"))
    dbsc_rows = int(dbsc.get("row_count") or 0) if isinstance(dbsc, Mapping) else 0

    rot_utc = int(ck.get("rotating_max_update_utc") or ck.get("psidts_max_update_utc") or 0)
    age_days: Optional[float] = None
    if rot_utc > 0:
        if rot_utc > 11_644_473_600_000_000:
            unix_ts = (rot_utc / 1_000_000.0) - _CHROME_EPOCH_OFFSET_SEC
        elif rot_utc > 1_000_000_000_000:
            unix_ts = rot_utc / 1_000.0
        else:
            unix_ts = float(rot_utc)
        age_days = round(max(0.0, (time.time() - unix_ts) / 86400.0), 2)

    authenticated = bool(has_sid and has_psid)
    if authenticated:
        reason = "Google auth cookies + DBSC verified" if has_dbsc else "Google auth cookies verified"
    elif not has_sid and not has_psid:
        reason = "missing Google SID and __Secure-1PSID/__Secure-3PSID auth cookies"
    elif not has_sid:
        reason = "missing Google SID auth cookie"
    else:
        reason = "missing Google __Secure-1PSID/__Secure-3PSID auth cookie"

    base_res.update(
        {
            "authenticated": authenticated,
            "has_sid": has_sid,
            "has_psid": has_psid,
            "has_dbsc": has_dbsc,
            "dbsc_row_count": dbsc_rows,
            "rotating_cookie_age_days": age_days,
            "reason": reason,
        }
    )
    return base_res


def _has_colab_browser_session(env: Optional[Mapping[str, str]] = None) -> bool:
    return bool(_inspect_colab_browser_session(env=env).get("authenticated"))


def _has_google_drive_oauth_token(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> bool:
    eff_env = env if env is not None else os.environ
    home_raw = eff_env.get("HOME")
    base_home = Path(home_raw).expanduser() if (home_raw and str(home_raw).strip()) else Path.home()
    raw_tok = str(((config or {}).get("auth") or {}).get("google_token_path") or "~/.mcp-colab/token.json").strip()
    if raw_tok.startswith("~/"):
        tok_path = base_home / raw_tok[2:]
    else:
        tok_path = Path(raw_tok).expanduser()
    try:
        return tok_path.is_file()
    except OSError:
        return False


def get_auth_status(
    config: Optional[Dict[str, Any]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    include_github: bool = False,
) -> Dict[str, Any]:
    """
    Inspects active authentication & onboarding state without ever returning raw secrets.
    """
    eff_env = dict(env) if env is not None else dict(os.environ)
    user_cfg = load_user_config(env=eff_env)
    resolved = dict(config) if isinstance(config, dict) else resolve_platodoom_config(env=eff_env)

    auth_user = user_cfg.get("auth") if isinstance(user_cfg.get("auth"), dict) else {}
    auth_resolved = resolved.get("auth") if isinstance(resolved.get("auth"), dict) else {}
    onboarding_cfg = user_cfg.get("onboarding") if isinstance(user_cfg.get("onboarding"), dict) else {}

    hf_env_name = str(auth_user.get("hf_token_env") or "PLATODOOM_HF_TOKEN")
    hf_from_env = str(
        eff_env.get(hf_env_name)
        or eff_env.get("PLATODOOM_HF_TOKEN")
        or eff_env.get("HF_TOKEN")
        or eff_env.get("HUGGING_FACE_HUB_TOKEN")
        or ""
    ).strip()
    hf_from_cfg = str(auth_user.get("hf_token") or "").strip()
    hf_effective = hf_from_env or hf_from_cfg or str(auth_resolved.get("hf_token") or "").strip()
    hf_source: Optional[str] = "env" if hf_from_env else ("config" if hf_from_cfg else None)

    ngrok_from_env = str(eff_env.get("NGROK_AUTHTOKEN") or "").strip()
    ngrok_from_cfg = str(auth_user.get("ngrok_authtoken") or "").strip()
    ngrok_effective = ngrok_from_env or ngrok_from_cfg or str(auth_resolved.get("ngrok_authtoken") or "").strip()
    ngrok_source: Optional[str] = "env" if ngrok_from_env else ("config" if ngrok_from_cfg else None)

    saved_tunnel = str(auth_user.get("tunnel_provider") or "").strip().lower()
    if saved_tunnel == "cloudflare":
        tunnel_provider = "cloudflare"
    elif ngrok_effective:
        tunnel_provider = "ngrok"
    else:
        tunnel_provider = "cloudflare"

    colab_detail = _inspect_colab_browser_session(env=eff_env)
    colab_logged_in = bool(colab_detail.get("authenticated"))
    drive_oauth_configured = _has_google_drive_oauth_token(config=user_cfg, env=eff_env)
    onboarding_completed = bool(onboarding_cfg.get("completed", False))
    onboarding_skipped = bool(onboarding_cfg.get("skipped", False))

    afk_summary: Optional[Dict[str, Any]] = None
    try:
        from platodoom.afk.onboarding import get_afk_auth_status_summary

        afk_summary = get_afk_auth_status_summary(env=eff_env)
    except Exception:
        afk_summary = None

    github_summary: Optional[Dict[str, Any]] = None
    if include_github:
        try:
            from platodoom.afk.onboarding import check_github_onboarding_status

            github_summary = check_github_onboarding_status()
        except Exception:
            github_summary = None

    result: Dict[str, Any] = {
        "ok": True,
        "colab_logged_in": colab_logged_in,
        "colab_session_detail": colab_detail,
        "colab_profile_path": str(_resolve_colab_auth_profile_dir(env=eff_env)),
        "drive_oauth_configured": drive_oauth_configured,
        "hf_token_configured": bool(hf_effective),
        "hf_token_source": hf_source,
        "hf_token_preview": mask_secret_preview(hf_effective),
        "ngrok_token_configured": bool(ngrok_effective),
        "ngrok_token_source": ngrok_source,
        "ngrok_token_preview": mask_secret_preview(ngrok_effective),
        "tunnel_provider": tunnel_provider,
        "onboarding_completed": onboarding_completed,
        "onboarding_skipped": onboarding_skipped,
        "needs_onboarding": not (onboarding_completed or onboarding_skipped or colab_logged_in),
        "config_path": str(resolve_user_config_path(env=eff_env)),
    }
    if afk_summary is not None:
        result["afk"] = afk_summary
    if github_summary is not None:
        result["github"] = github_summary
    return result


def format_auth_status(status: Mapping[str, Any]) -> str:
    """Formats a clean, human-readable authentication summary with strictly masked secrets."""
    detail = status.get("colab_session_detail") if isinstance(status.get("colab_session_detail"), Mapping) else {}
    detail_reason = str(detail.get("reason") or "").strip()
    if status.get("colab_logged_in"):
        if detail.get("has_dbsc"):
            colab_mark = "✓ Signed in (Google cookies + DBSC)"
        elif detail_reason:
            colab_mark = f"✓ Signed in ({detail_reason})"
        else:
            colab_mark = "✓ Signed in"
    else:
        colab_mark = f"✗ Not signed in ({detail_reason})" if detail_reason else "✗ Not signed in"
    hf_mark = (
        f"✓ Configured ({status.get('hf_token_preview')}, via {status.get('hf_token_source') or 'config'})"
        if status.get("hf_token_configured")
        else "○ Not set (optional — needed for gated HF models / higher rate limits)"
    )
    if status.get("ngrok_token_configured") and status.get("tunnel_provider") == "ngrok":
        tunnel_mark = f"✓ ngrok ({status.get('ngrok_token_preview')}, via {status.get('ngrok_token_source') or 'config'})"
    else:
        tunnel_mark = "✓ Cloudflare Quick Tunnel (automatic fallback, no account required)"

    lines = [
        "platodoom Authentication & Setup Status:",
        f"  Google Colab browser session : {colab_mark}",
        f"  HuggingFace API token        : {hf_mark}",
        f"  Tunnel provider              : {tunnel_mark}",
    ]
    afk_info = status.get("afk") if isinstance(status.get("afk"), Mapping) else None
    if afk_info is not None:
        tg_mark = (
            f"✓ Configured ({afk_info.get('telegram_token_preview') or 'masked'})"
            if afk_info.get("telegram_configured")
            else "○ Not configured (run `platodoom auth` or `platodoom auth telegram`)"
        )
        lines.append(f"  Telegram Bot (AFK Factory)   : {tg_mark}")
        if afk_info.get("webhook_tunnel_configured"):
            lines.append(f"  AFK Webhook tunnel           : ✓ Configured ({afk_info.get('webhook_hostname')})")
    gh_info = status.get("github") if isinstance(status.get("github"), Mapping) else None
    if gh_info is not None:
        if gh_info.get("authenticated"):
            gh_scopes = ", ".join(str(s) for s in (gh_info.get("scopes") or ())) or "default"
            gh_mark = f"✓ Signed in as {gh_info.get('username') or 'authenticated'} (scopes: {gh_scopes})"
            if not gh_info.get("has_repo_scope"):
                gh_mark += " — missing 'repo' scope"
        else:
            gh_mark = "○ Not signed in (run `platodoom auth` or `platodoom auth github`)"
        lines.append(f"  GitHub CLI (AFK Factory)     : {gh_mark}")
    lines.append(f"  Config file (0600)           : {status.get('config_path')}")
    lines.extend(
        [
            "",
            "Run `platodoom auth` or `/auth` anytime to configure Colab, Telegram, GitHub, HuggingFace, or tunnels.",
        ]
    )
    return "\n".join(lines)


def should_run_first_run_onboarding(
    config: Optional[Dict[str, Any]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
    is_tty: Optional[bool] = None,
) -> bool:
    """
    Returns True iff this is an interactive TTY session where the user has neither
    completed/skipped onboarding nor signed into Google Colab yet.
    """
    eff_env = env if env is not None else os.environ
    if str(eff_env.get("PLATODOOM_SKIP_ONBOARDING") or "").strip().lower() in ("1", "true", "yes"):
        return False
    tty_ok = bool(is_tty) if is_tty is not None else bool(getattr(sys.stdin, "isatty", lambda: False)())
    if not tty_ok:
        return False
    status = get_auth_status(config=config, env=eff_env)
    return bool(status["needs_onboarding"])


def _default_colab_login() -> Dict[str, Any]:
    from scripts.provision_colab_serving import interactive_colab_login

    return interactive_colab_login()


def _default_open_url(url: str) -> bool:
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def reset_onboarding_state(*, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """Resets `onboarding.completed` and `onboarding.skipped` in `<platodoom_home>/config.json`."""
    eff_env = dict(env) if env is not None else None
    cfg = load_user_config(env=eff_env)
    cfg["onboarding"] = {"completed": False, "skipped": False}
    cfg_path = save_user_config(cfg, env=eff_env)
    return {
        "ok": True,
        "config_path": str(cfg_path),
        "onboarding": cfg["onboarding"],
    }


def run_interactive_onboarding(
    config: Optional[Dict[str, Any]] = None,
    *,
    force: bool = False,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
    open_url_fn: Optional[Callable[[str], Any]] = None,
    colab_login_fn: Optional[Callable[[], Dict[str, Any]]] = None,
    gh_login_fn: Optional[Callable[[], Dict[str, Any]]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Runs the 5-step skippable onboarding & credential setup wizard:
      1. Single Google Colab browser login (saves cookies to colab_auth_mock)
      2. Optional HuggingFace API token prompt (with [o] to open browser token page)
      3. Optional ngrok authtoken prompt (defaults to free Cloudflare Quick Tunnel)
      4. Optional Telegram Bot setup for the AFK Factory (BotFather token + chat binding + live ping)
      5. Optional GitHub CLI (`gh`) sign-in & scope verification for the AFK Factory

    Persists saved secrets exclusively with `0600` permissions and marks
    `onboarding.completed` / `onboarding.skipped` so subsequent launches never nag.
    """
    eff_env_dict = dict(env) if env is not None else dict(os.environ)
    using_default_stdin = input_fn is None
    tty_ok = True if not using_default_stdin else bool(getattr(sys.stdin, "isatty", lambda: False)())

    if not tty_ok:
        status = get_auth_status(config=config, env=eff_env_dict)
        return {
            **status,
            "ran": False,
            "skipped": False,
            "reason": "non-interactive stdin",
        }

    initial_status = get_auth_status(config=config, env=eff_env_dict)
    if not force and not initial_status["needs_onboarding"]:
        return {
            **initial_status,
            "ran": False,
            "skipped": bool(initial_status.get("onboarding_skipped")),
            "reason": "already_configured_or_skipped",
        }

    read_line = input_fn or input
    open_url = open_url_fn or _default_open_url
    do_colab_login = colab_login_fn or _default_colab_login

    def _safe_prompt(prompt_text: str) -> str:
        raw = read_line(prompt_text)
        if raw is not None and "\x03" in raw:
            raise KeyboardInterrupt
        if raw is not None and "\x04" in raw:
            raise EOFError
        return str(raw or "").strip()

    user_cfg = load_user_config(env=eff_env_dict)
    user_cfg.setdefault("auth", {})
    user_cfg.setdefault("onboarding", {})

    output_fn("")
    output_fn("platodoom setup — all steps are optional. Press [s] to skip now; run `platodoom auth` or `/auth` anytime.")
    output_fn("")

    configured_anything = False
    skipped_all = False
    colab_step_ok = bool(initial_status.get("colab_logged_in"))

    # ------------------------------------------------------------------
    # Step 1/5: Single Google Colab Browser Sign-In
    # ------------------------------------------------------------------
    output_fn("[Step 1/5] Google Colab Browser Sign-In (powers free & Pro GPU sessions)")
    if initial_status.get("colab_logged_in"):
        output_fn("  Current status: ✓ Signed in")
        step1_choice = _safe_prompt("  [Enter] Keep current session | [r] Re-sign in via browser | [q] Skip remaining setup: ").lower()
        should_login = step1_choice in ("r", "relogin", "login", "y", "yes")
        if step1_choice in ("q", "quit", "skip-all"):
            skipped_all = True
    else:
        output_fn("  Current status: Not signed in")
        step1_choice = _safe_prompt("  [Enter] Open browser to sign into Google Colab | [s] Skip for now | [q] Skip all setup: ").lower()
        if step1_choice in ("q", "quit", "skip-all"):
            skipped_all = True
            should_login = False
        elif step1_choice in ("s", "skip", "n", "no"):
            should_login = False
            output_fn("  Skipped Google Colab sign-in. Run `platodoom auth` or `/auth` whenever you're ready.")
        else:
            should_login = True

    if should_login and not skipped_all:
        output_fn("  Opening your browser to Google Colab... Finish signing in and wait for Colab to load.")
        try:
            login_res = do_colab_login()
            if isinstance(login_res, dict) and login_res.get("ok"):
                colab_step_ok = True
                configured_anything = True
                output_fn("  ✓ Google Colab browser session saved.")
            else:
                err_msg = (login_res or {}).get("error", "Sign-in did not complete") if isinstance(login_res, dict) else str(login_res)
                output_fn(f"  ! Google Colab sign-in not completed: {err_msg}")
                output_fn("    You can retry anytime with `platodoom auth` or `/auth`.")
        except Exception as exc:
            output_fn(f"  ! Could not launch browser sign-in ({exc}).")
            output_fn("    You can retry anytime with `platodoom auth` or `/auth`.")

    # ------------------------------------------------------------------
    # Step 2/5: Optional HuggingFace API Token
    # ------------------------------------------------------------------
    if not skipped_all:
        output_fn("")
        output_fn("[Step 2/5] HuggingFace API Token (optional — for gated models & faster downloads)")
        if initial_status.get("hf_token_configured"):
            output_fn(f"  Current status: ✓ Configured ({initial_status.get('hf_token_preview')})")
        else:
            output_fn("  Current status: Not set")

        while True:
            hf_input = _safe_prompt(
                "  Paste HuggingFace token | [o] open huggingface.co/settings/tokens | [c] clear | [Enter] skip: "
            )
            low_hf = hf_input.lower()
            if low_hf in ("q", "quit", "skip-all"):
                skipped_all = True
                break
            if low_hf in ("o", "open"):
                opened = open_url(HF_TOKENS_URL)
                if opened:
                    output_fn(f"  Opened {HF_TOKENS_URL} in your browser. Paste the token below when ready.")
                else:
                    output_fn(f"  Open this link in your browser: {HF_TOKENS_URL}")
                continue
            if low_hf in ("", "s", "skip"):
                output_fn("  Kept existing HuggingFace token setting." if initial_status.get("hf_token_configured") else "  Skipped HuggingFace token.")
                break
            if low_hf in ("c", "clear", "remove"):
                user_cfg["auth"]["hf_token"] = None
                if env is None:
                    os.environ.pop("PLATODOOM_HF_TOKEN", None)
                eff_env_dict.pop("PLATODOOM_HF_TOKEN", None)
                configured_anything = True
                output_fn("  Cleared saved HuggingFace token from config.json.")
                break

            user_cfg["auth"]["hf_token"] = hf_input
            if env is None:
                os.environ["PLATODOOM_HF_TOKEN"] = hf_input
                if not os.environ.get("HF_TOKEN"):
                    os.environ["HF_TOKEN"] = hf_input
            eff_env_dict["PLATODOOM_HF_TOKEN"] = hf_input
            configured_anything = True
            output_fn(f"  ✓ Saved HuggingFace token ({mask_secret_preview(hf_input)}) to config.json (0600).")
            break

    # ------------------------------------------------------------------
    # Step 3/5: Optional Tunnel Provider (Cloudflare default vs ngrok)
    # ------------------------------------------------------------------
    if not skipped_all:
        output_fn("")
        output_fn("[Step 3/5] Tunnel Provider (optional — free Cloudflare Quick Tunnel works out of the box)")
        if initial_status.get("ngrok_token_configured"):
            output_fn(f"  Current status: ✓ ngrok configured ({initial_status.get('ngrok_token_preview')})")
        else:
            output_fn("  Current status: ✓ Cloudflare Quick Tunnel (free default, zero config)")

        while True:
            ng_input = _safe_prompt(
                "  Paste ngrok authtoken | [o] open ngrok dashboard | [c] use Cloudflare default | [Enter] keep default: "
            )
            low_ng = ng_input.lower()
            if low_ng in ("q", "quit", "skip-all"):
                skipped_all = True
                break
            if low_ng in ("o", "open"):
                opened = open_url(NGROK_TOKEN_URL)
                if opened:
                    output_fn(f"  Opened {NGROK_TOKEN_URL} in your browser. Paste your authtoken below when ready.")
                else:
                    output_fn(f"  Open this link in your browser: {NGROK_TOKEN_URL}")
                continue
            if low_ng in ("", "s", "skip"):
                if not user_cfg["auth"].get("tunnel_provider"):
                    user_cfg["auth"]["tunnel_provider"] = "ngrok"
                output_fn(
                    "  Kept existing tunnel configuration."
                    if initial_status.get("ngrok_token_configured")
                    else "  Using free Cloudflare Quick Tunnel fallback (no ngrok token configured)."
                )
                break
            if low_ng in ("c", "clear", "cloudflare"):
                user_cfg["auth"]["ngrok_authtoken"] = None
                user_cfg["auth"]["tunnel_provider"] = "cloudflare"
                if env is None:
                    os.environ.pop("NGROK_AUTHTOKEN", None)
                eff_env_dict.pop("NGROK_AUTHTOKEN", None)
                configured_anything = True
                output_fn("  ✓ Switched to free Cloudflare Quick Tunnel default.")
                break

            user_cfg["auth"]["ngrok_authtoken"] = ng_input
            user_cfg["auth"]["tunnel_provider"] = "ngrok"
            if env is None:
                os.environ["NGROK_AUTHTOKEN"] = ng_input
            eff_env_dict["NGROK_AUTHTOKEN"] = ng_input
            configured_anything = True
            output_fn(f"  ✓ Saved ngrok authtoken ({mask_secret_preview(ng_input)}) to config.json (0600).")
            break

    # ------------------------------------------------------------------
    # Step 4/5: Optional Telegram Bot (AFK Factory Control Plane)
    # ------------------------------------------------------------------
    if not skipped_all:
        output_fn("")
        output_fn("[Step 4/5] Telegram Bot (optional — control PlatoDoom AFK Factory from your phone)")
        afk_init = initial_status.get("afk") if isinstance(initial_status.get("afk"), Mapping) else {}
        tg_is_set = bool(afk_init.get("telegram_configured"))
        if tg_is_set:
            output_fn(f"  Current status: ✓ Configured ({afk_init.get('telegram_token_preview') or 'masked'})")
            tg_prompt = "  Paste BotFather token | [y] Re-configure | [t] Test ping | [Enter] keep | [q] skip rest: "
        else:
            output_fn("  Current status: Not configured")
            tg_prompt = "  Paste BotFather token | [y] Set up Telegram bot | [Enter] Skip | [q] Skip rest: "

        raw_tg_choice = _safe_prompt(tg_prompt)
        tg_choice = raw_tg_choice.lower()
        looks_like_bot_token = (":" in raw_tg_choice and len(raw_tg_choice) >= 20 and " " not in raw_tg_choice)
        if tg_choice in ("q", "quit", "skip-all"):
            skipped_all = True
        elif tg_choice in ("t", "test") and tg_is_set:
            try:
                from platodoom.afk.config_schema import ensure_default_afk_configs
                from platodoom.afk.paths import resolve_afk_paths
                from platodoom.afk.telegram import (
                    resolve_telegram_credentials,
                    send_telegram_message,
                    verify_telegram_bot,
                )

                afk_paths = resolve_afk_paths(env=eff_env_dict)
                afk_settings, _ = ensure_default_afk_configs(afk_paths)
                creds = resolve_telegram_credentials(afk_settings, env=eff_env_dict, paths=afk_paths)
                me = verify_telegram_bot(creds["token"], api_base_url=creds["api_base_url"])
                send_telegram_message(
                    creds["token"],
                    creds["chat_id"],
                    f"PlatoDoom auth check: connected to @{me.get('username') or 'bot'}!",
                    api_base_url=creds["api_base_url"],
                )
                output_fn(f"  ✓ Telegram verified and live ping sent via @{me.get('username') or 'bot'}.")
            except Exception as exc:
                output_fn(f"  ! Telegram test failed: {exc}")
        elif looks_like_bot_token or tg_choice in ("y", "yes", "r", "reconfigure", "setup"):
            try:
                from platodoom.afk.onboarding import setup_telegram_auth

                tg_res = setup_telegram_auth(
                    token=raw_tg_choice if looks_like_bot_token else None,
                    capture_timeout_sec=120.0,
                    input_fn=input_fn,
                    output_fn=output_fn,
                    env=eff_env_dict,
                )
                configured_anything = True
                output_fn(
                    f"  ✓ Telegram connected to @{tg_res['bot_username']} "
                    f"(chat_id={tg_res['chat_id']}, token={tg_res['token_preview']})."
                )
            except Exception as exc:
                output_fn(f"  ! Telegram setup did not complete: {exc}")
                output_fn("    You can retry anytime with `platodoom auth` or `platodoom auth telegram`.")
        else:
            output_fn(
                "  Kept existing Telegram configuration."
                if tg_is_set
                else "  Skipped Telegram setup. Run `platodoom auth` or `platodoom auth telegram` anytime."
            )

    # ------------------------------------------------------------------
    # Step 5/5: Optional GitHub CLI (`gh`) for AFK Factory Projects & PRs
    # ------------------------------------------------------------------
    if not skipped_all:
        output_fn("")
        output_fn("[Step 5/5] GitHub CLI (`gh`) (optional — lets AFK Factory create & work on GitHub projects)")
        try:
            from platodoom.afk.onboarding import (
                check_github_onboarding_status,
                run_interactive_github_login,
            )

            gh_info = check_github_onboarding_status()
            if gh_info.get("authenticated") and gh_info.get("has_repo_scope"):
                gh_scopes = ", ".join(str(s) for s in (gh_info.get("scopes") or ())) or "default"
                output_fn(f"  Current status: ✓ Signed in as {gh_info.get('username')} (scopes: {gh_scopes})")
                gh_choice = _safe_prompt(
                    "  [Enter] Keep current GitHub login | [r] Re-authenticate / refresh scopes: "
                ).lower()
                want_gh_login = gh_choice in ("r", "relogin", "refresh", "y", "yes")
            else:
                if gh_info.get("authenticated"):
                    output_fn(
                        f"  Current status: Signed in as {gh_info.get('username')}, but missing 'repo' scope"
                    )
                else:
                    output_fn("  Current status: Not signed in")
                gh_choice = _safe_prompt(
                    "  [y] Sign into GitHub in browser now (`gh auth login`) | [Enter] Skip for now: "
                ).lower()
                want_gh_login = gh_choice in ("y", "yes", "login", "r")

            if want_gh_login:
                login_res = (
                    gh_login_fn()
                    if gh_login_fn is not None
                    else run_interactive_github_login(output_fn=output_fn)
                )
                if isinstance(login_res, Mapping) and login_res.get("authenticated"):
                    configured_anything = True
                    output_fn(
                        f"  ✓ GitHub authenticated as {login_res.get('username') or 'user'} "
                        f"(scopes: {', '.join(str(s) for s in (login_res.get('scopes') or ())) or 'default'})."
                    )
                else:
                    err_detail = (login_res or {}).get("detail") if isinstance(login_res, Mapping) else str(login_res)
                    output_fn(f"  ! GitHub sign-in did not complete: {err_detail or 'cancelled'}")
            else:
                output_fn(
                    "  Kept existing GitHub sign-in."
                    if gh_info.get("authenticated")
                    else "  Skipped GitHub sign-in. Run `platodoom auth` or `platodoom auth github` anytime."
                )
        except Exception as exc:
            output_fn(f"  ! Could not check GitHub CLI status: {exc}")

    # Persist onboarding completion/skip marker with 0o600 permissions
    if configured_anything or colab_step_ok:
        user_cfg["onboarding"]["completed"] = True
        user_cfg["onboarding"]["skipped"] = False
    else:
        user_cfg["onboarding"]["completed"] = False
        user_cfg["onboarding"]["skipped"] = True

    save_env = dict(env) if env is not None else None
    cfg_path = save_user_config(user_cfg, env=save_env)

    final_status = get_auth_status(env=eff_env_dict, include_github=True)
    output_fn("")
    output_fn(
        "Setup saved! You can revisit or update credentials anytime via `platodoom auth` or `/auth`."
        if (configured_anything or colab_step_ok)
        else "Setup skipped for now. Run `platodoom auth` or `/auth` anytime to configure Colab, Telegram, GitHub, or API tokens."
    )
    output_fn("")

    return {
        **final_status,
        "ran": True,
        "configured_anything": configured_anything,
        "skipped": bool(user_cfg["onboarding"].get("skipped", False)),
        "config_path": str(cfg_path),
    }
