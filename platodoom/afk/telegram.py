"""Pure stdlib Telegram Bot API client, strict owner-only auth gate, and chunking.

Zero external dependencies (`urllib.request`). All errors and outbound messages pass through
`redact_text` so bot tokens can never leak into logs, exceptions, or replies.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.paths import AfkPaths, resolve_env_secret
from platodoom.afk.tools.redact import redact_text

TELEGRAM_HARD_MAX_CHARS = 4096
DEFAULT_API_BASE_URL = "https://api.telegram.org"
DEFAULT_SEND_TIMEOUT_SEC = 4.5
DEFAULT_MAX_RETRY_WAIT_SEC = 15.0

TELEGRAM_BOT_COMMANDS: List[Dict[str, str]] = [
    {"command": "help", "description": "Show PlatoDoom AFK Factory commands"},
    {"command": "status", "description": "Show factory status, provider, queue, and questions"},
    {"command": "repos", "description": "List enrolled and GitHub repositories"},
    {"command": "add", "description": "Clone and enroll an existing GitHub repository"},
    {"command": "new", "description": "Create and enroll a new project from scratch"},
    {"command": "task", "description": "Queue a task for an enrolled repository"},
    {"command": "agents", "description": "View or set global/per-repo agent caps (1..18)"},
    {"command": "provider", "description": "View or switch provider/model/failover policy"},
    {"command": "pause", "description": "Pause autonomous factory work"},
    {"command": "resume", "description": "Resume autonomous factory work"},
    {"command": "rsi", "description": "Record operator feedback and queue RSI review"},
    {"command": "questions", "description": "List open clarifying questions (Q-NNN)"},
]


class TelegramAuthError(RuntimeError):
    """Fail-fast error raised on HTTP 401/403 Telegram Bot API responses (0 retries)."""

    def __init__(self, message: str, *, status_code: int = 401) -> None:
        super().__init__(redact_text(message))
        self.status_code = status_code
        self.is_auth_error = True


class TelegramDeliveryError(RuntimeError):
    """Error raised when Telegram API delivery fails after bounded retries."""

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        retry_after_sec: Optional[float] = None,
        attempts: int = 1,
        is_transient: bool = False,
    ) -> None:
        super().__init__(redact_text(message))
        self.status_code = status_code
        self.retry_after_sec = retry_after_sec
        self.attempts = attempts
        self.is_transient = is_transient


def _sleep_abortable(sec: float, stop_event: Optional[threading.Event] = None) -> None:
    if sec <= 0:
        return
    if stop_event is not None:
        stop_event.wait(timeout=sec)
    else:
        time.sleep(sec)


def resolve_telegram_credentials(
    settings: Optional[Mapping[str, Any]],
    env: Optional[Mapping[str, str]] = None,
    *,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Resolves Telegram config + `TELEGRAM_BOT_TOKEN` (from env or `<afk_home>/.env`)."""
    eff_env = env if env is not None else os.environ
    tg = (
        settings.get("telegram")
        if isinstance(settings, Mapping) and isinstance(settings.get("telegram"), Mapping)
        else {}
    )
    enabled = tg.get("enabled") is True
    token_res = resolve_env_secret("TELEGRAM_BOT_TOKEN", eff_env, paths=paths)
    raw_chat = tg.get("chat_id")
    chat_id = str(raw_chat).strip() if raw_chat is not None and str(raw_chat).strip() else None
    raw_allowed = tg.get("allowed_user_ids")
    allowed_user_ids = (
        [str(u).strip() for u in raw_allowed if str(u).strip()]
        if isinstance(raw_allowed, (list, tuple))
        else []
    )

    raw_base = str(
        eff_env.get("PLATODOOM_AFK_TELEGRAM_API_BASE_URL")
        or eff_env.get("AFK_TELEGRAM_API_BASE_URL")
        or DEFAULT_API_BASE_URL
    ).strip()
    api_base_url = raw_base.rstrip("/") or DEFAULT_API_BASE_URL

    poll_timeout = tg.get("poll_timeout_seconds")
    poll_timeout_seconds = (
        min(50, max(1, int(poll_timeout)))
        if isinstance(poll_timeout, int) and not isinstance(poll_timeout, bool)
        else 25
    )
    max_chars_raw = tg.get("max_message_chars")
    max_message_chars = (
        min(TELEGRAM_HARD_MAX_CHARS, max(500, int(max_chars_raw)))
        if isinstance(max_chars_raw, int) and not isinstance(max_chars_raw, bool)
        else 1500
    )

    return {
        "enabled": enabled,
        "token": token_res.get("key"),
        "token_source": token_res.get("source"),
        "chat_id": chat_id,
        "allowed_user_ids": allowed_user_ids,
        "api_base_url": api_base_url,
        "poll_timeout_seconds": poll_timeout_seconds,
        "max_message_chars": max_message_chars,
    }


def _find_safe_split_index(text: str, limit: int) -> int:
    if len(text) <= limit:
        return len(text)
    min_reasonable = int(limit * 0.4)
    para = text.rfind("\n\n", 0, limit)
    if para >= min_reasonable:
        return para + 2
    nl = text.rfind("\n", 0, limit)
    if nl >= min_reasonable:
        return nl + 1
    sp = text.rfind(" ", 0, limit)
    if sp >= min_reasonable:
        return sp + 1
    return limit


def split_telegram_message(text: str, max_chars: int = 4000) -> List[str]:
    """Splits text into chunks strictly `<= min(max_chars, 4096)` with `[i/N]\\n` multi-chunk headers."""
    raw = str(text or "").strip()
    if not raw:
        return [""]
    eff_limit = max(100, min(int(max_chars) if isinstance(max_chars, int) else 4000, TELEGRAM_HARD_MAX_CHARS))
    if len(raw) <= eff_limit:
        return [raw]

    body_limit = max(64, min(eff_limit, TELEGRAM_HARD_MAX_CHARS) - 12)
    chunks: List[str] = []
    remaining = raw
    while remaining:
        if len(remaining) <= body_limit:
            chunks.append(remaining.rstrip())
            break
        split_at = _find_safe_split_index(remaining, body_limit)
        if split_at <= 0:
            split_at = body_limit
        piece = remaining[:split_at].rstrip()
        if piece:
            chunks.append(piece)
        remaining = remaining[split_at:].lstrip("\n")

    if len(chunks) <= 1:
        return chunks if chunks else [raw[:eff_limit]]

    total = len(chunks)
    return [f"[{idx}/{total}]\n{chunk}"[:TELEGRAM_HARD_MAX_CHARS] for idx, chunk in enumerate(chunks, start=1)]


def format_question_telegram_message(
    question: Mapping[str, Any],
    *,
    max_message_chars: int = 1500,
) -> str:
    q = question if isinstance(question, Mapping) else {}
    qid = str(q.get("id") or "Q-000")
    repo_id = str(q.get("repo_id") or "unknown")
    title = str(q.get("title") or q.get("signal_id") or "Blocked task").strip()
    stage = str(q.get("source_stage") or "").strip()
    spec_path = str(q.get("spec_path") or "").strip()
    github_url = str(q.get("github_url") or "").strip()
    run_dir = str(q.get("run_dir") or "").strip()
    options = [
        str(o).strip()
        for o in (q.get("options") or ())
        if isinstance(o, str) and str(o).strip()
    ]

    header_lines = [f"[{qid}] repo: {repo_id}", f"Task: {title}"]
    if spec_path:
        header_lines.append(f"Spec: {spec_path}")
    if stage:
        header_lines.append(f"Stage: {stage}")
    if github_url:
        header_lines.append(f"GitHub: {github_url}")

    options_block = (
        "\nOptions:\n" + "\n".join(f"{i}. {opt}" for i, opt in enumerate(options, start=1))
        if options
        else ""
    )
    footer_text = "\n".join(
        [
            f"Reply directly to this message in Telegram, or reply with: {qid}: your answer",
            f'Send "{qid} skip" to dismiss, or "status" for open questions.',
        ]
    )
    header_text = "\n".join(header_lines)
    raw_q = redact_text(str(q.get("question_text") or "Human decision needed to proceed.").strip())
    budget = max(500, min(int(max_message_chars), 4000))

    def _assemble(body: str, details: str = "") -> str:
        parts = [header_text, "", body + options_block]
        if details:
            parts.extend(["", details])
        parts.extend(["", footer_text])
        return "\n".join(parts).strip()

    full = _assemble(raw_q)
    if len(full) <= budget:
        return full

    details_line = f"Details: {run_dir}" if run_dir else ""
    overhead = len(_assemble("", details_line)) + 24
    max_body = max(120, budget - overhead)
    trunc = f"{raw_q[:max_body].rstrip()}... [truncated]" if len(raw_q) > max_body else raw_q
    return _assemble(trunc, details_line)


def call_telegram_api(
    token: str,
    method: str,
    payload: Optional[Mapping[str, Any]] = None,
    *,
    api_base_url: str = DEFAULT_API_BASE_URL,
    timeout_sec: float = DEFAULT_SEND_TIMEOUT_SEC,
    max_attempts: int = 3,
    retry_base_sec: float = 0.4,
    max_retry_wait_sec: float = DEFAULT_MAX_RETRY_WAIT_SEC,
    stop_event: Optional[threading.Event] = None,
) -> Any:
    """Calls Telegram Bot API via stdlib `urllib.request` with fail-fast 401/403 and bounded retries."""
    clean_token = str(token or "").strip()
    if not clean_token:
        raise TelegramAuthError("Missing TELEGRAM_BOT_TOKEN", status_code=401)
    clean_method = str(method or "").strip().lstrip("/")
    if not clean_method:
        raise ValueError("Telegram API method must be non-empty")

    base = str(api_base_url or DEFAULT_API_BASE_URL).rstrip("/")
    url = f"{base}/bot{clean_token}/{clean_method}"
    body_bytes = json.dumps(dict(payload or {})).encode("utf-8")

    attempts = max(1, int(max_attempts))
    last_err: Optional[Exception] = None

    for attempt in range(1, attempts + 1):
        if stop_event is not None and stop_event.is_set():
            raise TelegramDeliveryError(
                f"Telegram API '{clean_method}' aborted by shutdown signal",
                attempts=attempt,
                is_transient=True,
            )

        req = urllib.request.Request(
            url,
            data=body_bytes,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        status_code: Optional[int] = None
        raw_text = ""
        try:
            with urllib.request.urlopen(req, timeout=max(0.5, float(timeout_sec))) as resp:
                status_code = int(getattr(resp, "status", 200))
                raw_text = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as http_err:
            status_code = int(http_err.code)
            try:
                raw_text = http_err.read().decode("utf-8", errors="replace")
            except Exception:
                raw_text = str(http_err)
        except (urllib.error.URLError, TimeoutError, OSError) as net_err:
            last_err = TelegramDeliveryError(
                f"Telegram API '{clean_method}' network error on attempt {attempt}/{attempts}: {net_err}",
                attempts=attempt,
                is_transient=True,
            )
            if attempt < attempts:
                wait = min(max_retry_wait_sec, retry_base_sec * (2 ** (attempt - 1)))
                _sleep_abortable(wait, stop_event)
                continue
            raise last_err from net_err

        parsed: Dict[str, Any] = {}
        if raw_text.strip():
            try:
                loaded = json.loads(raw_text)
                if isinstance(loaded, dict):
                    parsed = loaded
            except json.JSONDecodeError:
                parsed = {}

        if status_code in (401, 403):
            desc = str(parsed.get("description") or raw_text or "Unauthorized")
            raise TelegramAuthError(
                f"Telegram Bot API auth rejected ({status_code}) on '{clean_method}': {desc}",
                status_code=status_code,
            )

        if status_code == 429:
            params = parsed.get("parameters") if isinstance(parsed.get("parameters"), Mapping) else {}
            ra = params.get("retry_after")
            retry_after = float(ra) if isinstance(ra, (int, float)) and ra > 0 else retry_base_sec
            desc = str(parsed.get("description") or "Too Many Requests")
            last_err = TelegramDeliveryError(
                f"Telegram API rate limited (429) on '{clean_method}': {desc}",
                status_code=429,
                retry_after_sec=retry_after,
                attempts=attempt,
                is_transient=True,
            )
            if attempt < attempts:
                _sleep_abortable(min(max_retry_wait_sec, retry_after), stop_event)
                continue
            raise last_err

        if status_code is not None and 200 <= status_code < 300 and parsed.get("ok") is True:
            return parsed.get("result")

        is_transient = status_code is None or status_code >= 500
        desc = str(parsed.get("description") or raw_text or f"HTTP {status_code}")
        last_err = TelegramDeliveryError(
            f"Telegram API '{clean_method}' failed (HTTP {status_code}): {desc}",
            status_code=status_code,
            attempts=attempt,
            is_transient=is_transient,
        )
        if is_transient and attempt < attempts:
            wait = min(max_retry_wait_sec, retry_base_sec * (2 ** (attempt - 1)))
            _sleep_abortable(wait, stop_event)
            continue
        raise last_err

    assert last_err is not None
    raise last_err


def verify_telegram_bot(
    token: str,
    *,
    api_base_url: str = DEFAULT_API_BASE_URL,
    timeout_sec: float = DEFAULT_SEND_TIMEOUT_SEC,
) -> Dict[str, Any]:
    """Validates bot token via Telegram `getMe`."""
    res = call_telegram_api(
        token,
        "getMe",
        {},
        api_base_url=api_base_url,
        timeout_sec=timeout_sec,
        max_attempts=2,
    )
    return dict(res) if isinstance(res, Mapping) else {}


def send_telegram_message(
    token: str,
    chat_id: str | int,
    text: str,
    *,
    reply_to_message_id: Optional[int] = None,
    api_base_url: str = DEFAULT_API_BASE_URL,
    max_chars: int = 4000,
    timeout_sec: float = DEFAULT_SEND_TIMEOUT_SEC,
    stop_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    """Sends a plain UTF-8 message (auto-chunked `<= 4096`) and returns sent message IDs."""
    scrubbed = redact_text(str(text or ""))
    chunks = split_telegram_message(scrubbed, max_chars=max_chars)
    message_ids: List[int] = []
    for idx, chunk in enumerate(chunks):
        payload: Dict[str, Any] = {
            "chat_id": str(chat_id),
            "text": chunk,
            "disable_web_page_preview": True,
        }
        if idx == 0 and isinstance(reply_to_message_id, int):
            payload["reply_to_message_id"] = reply_to_message_id
        res = call_telegram_api(
            token,
            "sendMessage",
            payload,
            api_base_url=api_base_url,
            timeout_sec=timeout_sec,
            stop_event=stop_event,
        )
        if isinstance(res, Mapping) and isinstance(res.get("message_id"), int):
            message_ids.append(int(res["message_id"]))
    return {
        "first_message_id": message_ids[0] if message_ids else None,
        "message_ids": message_ids,
        "chunk_count": len(chunks),
    }


def fetch_telegram_updates(
    token: str,
    *,
    offset: Optional[int] = None,
    timeout_seconds: int = 0,
    api_base_url: str = DEFAULT_API_BASE_URL,
    stop_event: Optional[threading.Event] = None,
) -> List[Dict[str, Any]]:
    """Polls Telegram `getUpdates` for message updates."""
    poll_sec = max(0, min(50, int(timeout_seconds)))
    payload: Dict[str, Any] = {
        "timeout": poll_sec,
        "allowed_updates": ["message"],
    }
    if isinstance(offset, int) and offset >= 0:
        payload["offset"] = offset
    http_timeout = float(poll_sec) + 5.0 if poll_sec > 0 else 4.0
    res = call_telegram_api(
        token,
        "getUpdates",
        payload,
        api_base_url=api_base_url,
        timeout_sec=http_timeout,
        max_attempts=2 if poll_sec == 0 else 1,
        stop_event=stop_event,
    )
    if not isinstance(res, list):
        return []
    return [dict(item) for item in res if isinstance(item, Mapping)]


def is_authorized_telegram_message(
    message: Optional[Mapping[str, Any]],
    telegram_config: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Strict owner-only auth gate: rejects bots, missing chat IDs, non-owner chats, and unallowed users."""
    if not isinstance(message, Mapping):
        return {"authorized": False, "reason": "missing_message", "chat_id": None, "user_id": None}

    sender = message.get("from") if isinstance(message.get("from"), Mapping) else {}
    chat = message.get("chat") if isinstance(message.get("chat"), Mapping) else {}

    raw_chat_id = chat.get("id")
    chat_id = str(raw_chat_id).strip() if raw_chat_id is not None else None
    raw_user_id = sender.get("id")
    user_id = str(raw_user_id).strip() if raw_user_id is not None else None

    if sender.get("is_bot") is True:
        return {"authorized": False, "reason": "bot_sender_rejected", "chat_id": chat_id, "user_id": user_id}

    cfg = telegram_config if isinstance(telegram_config, Mapping) else {}
    owner_chat_raw = cfg.get("chat_id")
    owner_chat_id = str(owner_chat_raw).strip() if owner_chat_raw is not None and str(owner_chat_raw).strip() else None

    if not owner_chat_id:
        return {"authorized": False, "reason": "owner_chat_id_not_configured", "chat_id": chat_id, "user_id": user_id}

    if not chat_id or chat_id != owner_chat_id:
        return {"authorized": False, "reason": "chat_id_mismatch", "chat_id": chat_id, "user_id": user_id}

    allowed = [
        str(u).strip()
        for u in (cfg.get("allowed_user_ids") or ())
        if str(u).strip()
    ]
    if allowed and (not user_id or user_id not in allowed):
        return {"authorized": False, "reason": "user_id_not_allowed", "chat_id": chat_id, "user_id": user_id}

    return {"authorized": True, "reason": None, "chat_id": chat_id, "user_id": user_id}


_OUTAGE_REASON_DESCRIPTIONS: Dict[str, str] = {
    "COLAB_SESSION_LIMIT": "Google Colab rejected a new runtime (account session / compute-unit limit reached).",
    "COLAB_VLLM_INCOMPATIBLE": "Colab vLLM runtime rejected automatic context-length sizing (--max-model-len auto / -1).",
    "COLAB_AUTH_EXPIRED": "Google Colab authentication expired and requires interactive sign-in.",
    "COLAB_UNAVAILABLE": "Colab serving endpoint is unreachable or went offline.",
    "COLAB_ENDPOINT_DROPPED": "Colab serving tunnel/endpoint dropped mid-turn.",
    "COLAB_RATE_LIMIT": "Colab serving endpoint returned HTTP 429 rate limiting.",
    "COLAB_MODEL_MISMATCH": "Live warm Colab session is serving a different model than configured.",
    "COLAB_VISION_MISMATCH": "Configured Colab model is text-only and cannot serve a vision stage under strict policy.",
    "AGY_QUOTA_EXHAUSTED": "AGY Gemini quota reserve floor was reached.",
}


def format_provider_outage_alert(
    *,
    provider_key: str = "platodoom-colab",
    reason_code: str = "COLAB_UNAVAILABLE",
    reason_detail: str = "",
    waiting_repos: Sequence[str] = (),
    terminal_cold_boot: bool = False,
    next_retry_at: Optional[str] = None,
    preserved_branch: Optional[str] = None,
    preserved_commit_sha: Optional[str] = None,
) -> str:
    """Formats the single consolidated provider-scoped outage Telegram alert (`<= 3800` chars, redacted)."""
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"
    code = str(reason_code or "COLAB_UNAVAILABLE").strip() or "COLAB_UNAVAILABLE"
    cause_desc = _OUTAGE_REASON_DESCRIPTIONS.get(code.upper()) or f"Provider '{pk}' is unavailable ({code})."
    detail_clean = redact_text(str(reason_detail or "").strip())
    if len(detail_clean) > 420:
        detail_clean = detail_clean[:417].rstrip() + "..."

    clean_repos = sorted({str(r).strip() for r in (waiting_repos or ()) if isinstance(r, str) and r.strip()})
    lines = [
        f"⏸ Queued — {pk} unavailable ({code})",
        f"Cause: {cause_desc}",
    ]
    if detail_clean and detail_clean.lower() not in cause_desc.lower():
        lines.append(f"Detail: {detail_clean}")
    if clean_repos:
        lines.append(f"Waiting repos: {', '.join(clean_repos)}")
    if terminal_cold_boot:
        lines.append("Status: waiting for warm Colab session (cold-boot circuit breaker open)")
    elif next_retry_at:
        lines.append(f"Next probe: {next_retry_at}")
    else:
        lines.append("Status: in outage cooldown backoff")
    if preserved_branch and preserved_commit_sha:
        lines.append(f"Preserved branch: `{preserved_branch}` ({preserved_commit_sha})")
    if pk == "platodoom-colab":
        lines.append(
            "Recovery: reconnect a Colab notebook, send /resume, or switch with /provider set hybrid or /provider set agy"
        )
    else:
        lines.append("Recovery: wait for quota reset, send /resume, or switch provider with /provider set platodoom-colab")
    return redact_text("\n".join(lines))[:3800]


def format_provider_recovery_alert(
    *,
    provider_key: str = "platodoom-colab",
    model_alias: Optional[str] = None,
    gpu_tier: Optional[str] = None,
    via: str = "warm_reconnect",
) -> str:
    """Formats the single concise provider recovery Telegram message."""
    del via
    pk = str(provider_key or "platodoom-colab").strip() or "platodoom-colab"
    if pk == "platodoom-colab":
        m = str(model_alias or "").strip()
        if m.lower() in ("", "unknown", "active"):
            m = ""
        g = str(gpu_tier or "").strip()
        if g.lower() in ("", "unknown", "auto"):
            g = ""
        if m and g:
            spec = f" ({m} on {g})"
        elif m:
            spec = f" ({m})"
        elif g:
            spec = f" (on {g})"
        else:
            spec = ""
        return redact_text(f"✓ Colab back online{spec} — resuming queued work")
    return redact_text(f"✓ Provider {pk} back online — resuming queued work")


def set_telegram_bot_commands(
    token: str,
    *,
    commands: Sequence[Mapping[str, str]] = TELEGRAM_BOT_COMMANDS,
    api_base_url: str = DEFAULT_API_BASE_URL,
) -> bool:
    """Registers slash command hints with BotFather via `setMyCommands`."""
    res = call_telegram_api(
        token,
        "setMyCommands",
        {"commands": [dict(c) for c in commands]},
        api_base_url=api_base_url,
        max_attempts=2,
    )
    return bool(res)
