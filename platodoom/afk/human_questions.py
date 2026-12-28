"""`Q-NNN` human-question lifecycle store, 4-tier reply matching, status formatter, and same-batch poll processor."""

from __future__ import annotations

import copy
import datetime as _dt
import hashlib
import json
import re
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    load_and_validate_repos,
    load_and_validate_settings,
    resolve_max_pipeline_iterations_cap,
)
from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.git_gh import comment_issue, edit_issue_labels
from platodoom.afk.paths import resolve_afk_paths
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    resolve_effective_provider_config,
)
from platodoom.afk.state import (
    inspect_pid_lock,
    load_afk_state,
    mark_task_skipped,
    unblock_task,
    with_cross_process_lock,
)
from platodoom.afk.suggestions import get_open_suggestions, load_suggestions_store
from platodoom.afk.telegram import (
    TelegramAuthError,
    fetch_telegram_updates,
    format_question_telegram_message,
    is_authorized_telegram_message,
    resolve_telegram_credentials,
    send_telegram_message,
)
from platodoom.afk.telegram_commands import (
    TelegramRuntimeHooks,
    route_authorized_telegram_message,
)
from platodoom.afk.tools.redact import redact_text
from platodoom.afk.triggers.github_scanner import AFK_BOT_COMMENT_MARKER
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json

MAX_UNAUTHORIZED_ATTEMPTS = 50
_LEADING_QID_RE = re.compile(r"^\s*\[?(Q-(\d{1,6}))\]?(?:\s*[:\-–—]\s*|\s+|$)([\s\S]*)$", re.IGNORECASE)
_INLINE_QID_RE = re.compile(r"\bQ-(\d{1,6})\b", re.IGNORECASE)
_SKIP_ACTION_RE = re.compile(r"^/?(?:skip|cancel|dismiss|ignore)(?:\s+([\s\S]*))?$", re.IGNORECASE)
_STATUS_ACTION_RE = re.compile(r"^/?status$", re.IGNORECASE)


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_qid(digits: str) -> Optional[str]:
    if not str(digits).isdigit():
        return None
    n = int(digits)
    return f"Q-{n:03d}" if n > 0 else None


def _qid_sort_num(qid: Any) -> int:
    m = re.match(r"^Q-(\d+)$", str(qid or "").strip(), re.IGNORECASE)
    return int(m.group(1)) if m else 10**9


def _default_store() -> Dict[str, Any]:
    return {
        "version": 1,
        "next_id": 1,
        "update_offset": None,
        "last_poll_at": None,
        "last_poll_error": None,
        "last_delivery_error": None,
        "unauthorized_attempts": [],
        "questions": [],
    }


def _normalize_store(raw: Any) -> Dict[str, Any]:
    if raw is None:
        return _default_store()
    if not isinstance(raw, dict):
        raise ValueError("Corrupt human-questions.json: expected JSON object")
    next_id = raw.get("next_id")
    off = raw.get("update_offset")
    unauth = raw.get("unauthorized_attempts")
    qs = raw.get("questions")
    return {
        "version": raw.get("version") if isinstance(raw.get("version"), int) else 1,
        "next_id": next_id if isinstance(next_id, int) and next_id >= 1 else 1,
        "update_offset": off if isinstance(off, int) and off >= 0 else None,
        "last_poll_at": raw.get("last_poll_at") if isinstance(raw.get("last_poll_at"), str) else None,
        "last_poll_error": raw.get("last_poll_error"),
        "last_delivery_error": raw.get("last_delivery_error"),
        "unauthorized_attempts": list(unauth[-MAX_UNAUTHORIZED_ATTEMPTS:]) if isinstance(unauth, list) else [],
        "questions": [dict(q) for q in qs if isinstance(q, Mapping)] if isinstance(qs, list) else [],
    }


def compute_question_fingerprint(
    repo_id: str = "",
    signal_id: str = "",
    question_text: str = "",
) -> str:
    norm_q = str(question_text or "")
    norm_q = re.sub(r"\b20\d{6}T\d{6}-\d{3}-[a-z0-9]{4}(?:-r\d+)?\b", "<RUN_ID>", norm_q, flags=re.IGNORECASE)
    norm_q = re.sub(r"\b20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\b", "<TS>", norm_q)
    norm_q = re.sub(r"/worktrees/afk/[^\s:'\"]+", "/worktrees/afk/<WT>", norm_q)
    norm_q = re.sub(r"/\.platodoom/afk/runs/[^\s:'\"]+", "/.platodoom/afk/runs/<RUN>", norm_q)
    norm_q = re.sub(r"\s+", " ", norm_q).strip().lower()
    payload = json.dumps(
        {
            "repo_id": str(repo_id or "").strip().lower(),
            "signal_id": str(signal_id or "").strip(),
            "question": norm_q,
        },
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def load_human_questions_store(questions_path: Optional[Path | str] = None) -> Dict[str, Any]:
    target = (
        Path(questions_path).expanduser().resolve()
        if questions_path
        else resolve_afk_paths().human_questions_path
    )
    return _normalize_store(read_json_safe(target))


def update_human_questions_store(
    mutator: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]],
    *,
    questions_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    target = (
        Path(questions_path).expanduser().resolve()
        if questions_path
        else resolve_afk_paths().human_questions_path
    )
    with with_cross_process_lock(target):
        draft = _normalize_store(read_json_safe(target))
        replaced = mutator(draft)
        final_store = _normalize_store(replaced if isinstance(replaced, dict) else draft)
        if len(final_store["unauthorized_attempts"]) > MAX_UNAUTHORIZED_ATTEMPTS:
            final_store["unauthorized_attempts"] = final_store["unauthorized_attempts"][
                -MAX_UNAUTHORIZED_ATTEMPTS:
            ]
        write_atomic_json(target, final_store, fsync_dir=True, mode=0o600)
        return final_store


def get_open_human_questions(
    store_or_path: Optional[Mapping[str, Any] | Path | str] = None,
) -> List[Dict[str, Any]]:
    store = (
        _normalize_store(dict(store_or_path))
        if isinstance(store_or_path, Mapping)
        else load_human_questions_store(store_or_path)
    )
    open_qs = [q for q in store["questions"] if isinstance(q, dict) and q.get("status") == "open"]
    open_qs.sort(key=lambda q: _qid_sort_num(q.get("id")))
    return open_qs


def resolve_open_questions_for_signal(
    signal_id: str,
    *,
    status: str = "resolved_externally",
    reason: Optional[str] = None,
    questions_path: Optional[Path | str] = None,
) -> Dict[str, List[str]]:
    clean = str(signal_id or "").strip()
    if not clean:
        return {"resolved_ids": []}
    cur = load_human_questions_store(questions_path)
    if not any(q.get("status") == "open" and q.get("signal_id") == clean for q in cur["questions"]):
        return {"resolved_ids": []}

    resolved_ids: List[str] = []
    now = _utc_now_iso()

    def _mut(draft: Dict[str, Any]) -> None:
        for q in draft["questions"]:
            if q.get("status") == "open" and q.get("signal_id") == clean:
                q["status"] = status
                q["answered_at"] = q.get("answered_at") or now
                if reason and not q.get("human_answer"):
                    q["human_answer"] = str(reason)
                resolved_ids.append(str(q["id"]))

    update_human_questions_store(_mut, questions_path=questions_path)
    return {"resolved_ids": resolved_ids}


def escalate_task_to_human(
    *,
    repo: Mapping[str, Any],
    signal: Optional[Mapping[str, Any]],
    settings: Mapping[str, Any],
    source_stage: str = "unknown",
    title: Optional[str] = None,
    question_text: str,
    options: Sequence[str] = (),
    spec_path: Optional[str] = None,
    spec_content_hash: Optional[str] = None,
    issue_number: Optional[int] = None,
    pr_number: Optional[int] = None,
    github_url: Optional[str] = None,
    run_dir: Optional[str] = None,
    logger: Any = None,
    questions_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Unified 5-site human escalation dispatcher with fingerprint dedupe and local recording."""
    repo_id = str(repo.get("id") or (signal or {}).get("repo_id") or "unknown").strip()
    sig_id = str((signal or {}).get("signal_id") or f"manual:{repo_id}").strip()
    clean_q = redact_text(str(question_text or "Human decision required.").strip())
    clean_opts = [redact_text(str(o).strip()) for o in (options or ()) if str(o).strip()]
    clean_title = redact_text(
        str(title or (signal or {}).get("summary") or spec_path or sig_id).strip()[:200]
    )
    meta = (signal or {}).get("metadata") if isinstance((signal or {}).get("metadata"), Mapping) else {}
    eff_spec_path = spec_path if spec_path is not None else meta.get("spec_path")
    eff_spec_hash = spec_content_hash if spec_content_hash is not None else meta.get("spec_content_hash")
    eff_issue_num = issue_number if isinstance(issue_number, int) else (
        meta.get("issue_number") if isinstance(meta.get("issue_number"), int) else None
    )
    eff_pr_num = pr_number if isinstance(pr_number, int) else (
        meta.get("pr_number") if isinstance(meta.get("pr_number"), int) else None
    )
    eff_gh_url = github_url or meta.get("pr_url") or meta.get("url")
    fp = compute_question_fingerprint(repo_id, sig_id, clean_q)
    sig_snap = copy.deepcopy(dict(signal)) if isinstance(signal, Mapping) else None

    tg_creds = resolve_telegram_credentials(settings, env=env)
    tg_enabled = bool(tg_creds.get("enabled") and tg_creds.get("token") and tg_creds.get("chat_id"))

    target_q: Optional[Dict[str, Any]] = None
    deduped = False
    should_send = False

    def _reserve(draft: Dict[str, Any]) -> None:
        nonlocal target_q, deduped, should_send
        for q in draft["questions"]:
            if (
                q.get("status") == "open"
                and q.get("repo_id") == repo_id
                and q.get("signal_id") == sig_id
                and q.get("question_fingerprint") == fp
            ):
                if sig_snap and not q.get("signal_snapshot"):
                    q["signal_snapshot"] = sig_snap
                if q.get("delivery_status") == "sent":
                    target_q = dict(q)
                    deduped = True
                    should_send = False
                    return
                q["title"] = clean_title
                q["question_text"] = clean_q
                q["options"] = clean_opts
                target_q = dict(q)
                deduped = False
                should_send = tg_enabled
                return

        qid = f"Q-{draft['next_id']:03d}"
        draft["next_id"] += 1
        rec = {
            "id": qid,
            "status": "open",
            "repo_id": repo_id,
            "github_slug": repo.get("github_slug"),
            "signal_id": sig_id,
            "signal_snapshot": sig_snap,
            "source_stage": str(source_stage or "unknown"),
            "title": clean_title,
            "spec_path": eff_spec_path,
            "spec_content_hash": eff_spec_hash,
            "issue_number": eff_issue_num,
            "pr_number": eff_pr_num,
            "github_url": eff_gh_url,
            "run_dir": run_dir,
            "question_text": clean_q,
            "options": clean_opts,
            "question_fingerprint": fp,
            "telegram_message_id": None,
            "telegram_message_ids": [],
            "delivery_status": "pending" if tg_enabled else "disabled",
            "delivery_error": None,
            "delivered_at": None,
            "created_at": _utc_now_iso(),
            "answered_at": None,
            "human_answer": None,
            "reply_message_id": None,
        }
        draft["questions"].append(rec)
        target_q = dict(rec)
        deduped = False
        should_send = tg_enabled

    update_human_questions_store(_reserve, questions_path=questions_path)
    assert target_q is not None

    if should_send:
        formatted = format_question_telegram_message(
            target_q, max_message_chars=tg_creds["max_message_chars"]
        )
        try:
            sent = send_telegram_message(
                tg_creds["token"],
                tg_creds["chat_id"],
                formatted,
                api_base_url=tg_creds["api_base_url"],
                max_chars=tg_creds["max_message_chars"],
            )
            now_iso = _utc_now_iso()

            def _mark_sent(draft: Dict[str, Any]) -> None:
                for q in draft["questions"]:
                    if q.get("id") == target_q["id"]:
                        q["delivery_status"] = "sent"
                        q["delivery_error"] = None
                        q["delivered_at"] = now_iso
                        q["telegram_message_id"] = sent.get("first_message_id")
                        q["telegram_message_ids"] = list(sent.get("message_ids") or [])
                        target_q.update(q)
                        break

            update_human_questions_store(_mark_sent, questions_path=questions_path)
        except Exception as exc:
            err_msg = redact_text(str(exc))

            def _mark_failed(draft: Dict[str, Any]) -> None:
                draft["last_delivery_error"] = err_msg
                for q in draft["questions"]:
                    if q.get("id") == target_q["id"]:
                        q["delivery_status"] = "failed"
                        q["delivery_error"] = err_msg
                        target_q.update(q)
                        break

            update_human_questions_store(_mark_failed, questions_path=questions_path)

    return {
        "question": target_q,
        "deduplicated": deduped,
        "sent": target_q.get("delivery_status") == "sent",
    }


def parse_telegram_control_action(text: str) -> Dict[str, Any]:
    clean = str(text or "").strip()
    if not clean:
        return {"action": "empty", "text": ""}
    if _STATUS_ACTION_RE.match(clean):
        return {"action": "status", "text": clean}
    m_skip = _SKIP_ACTION_RE.match(clean)
    if m_skip:
        return {"action": "skip", "text": (m_skip.group(1) or "").strip()}
    return {"action": "answer", "text": clean}


def match_inbound_reply_to_question(
    message: Mapping[str, Any],
    open_questions: Sequence[Mapping[str, Any]],
    all_questions: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """4-tier Q-NNN matcher: native reply -> explicit Q-NNN -> single open -> multi-open ambiguity guard."""
    text = str(message.get("text") or "").strip()
    open_list = [dict(q) for q in (open_questions or ()) if isinstance(q, Mapping)]
    all_list = [
        dict(q)
        for q in (all_questions if all_questions is not None else open_list)
        if isinstance(q, Mapping)
    ]

    # Tier 1: Native Telegram reply_to_message_id
    reply_to = message.get("reply_to_message")
    if isinstance(reply_to, Mapping) and isinstance(reply_to.get("message_id"), int):
        mid = int(reply_to["message_id"])
        for q in open_list:
            mids = set(q.get("telegram_message_ids") or ())
            if q.get("telegram_message_id") is not None:
                mids.add(q["telegram_message_id"])
            if mid in mids:
                return {"matched": True, "tier": "native_reply", "question": q, "answer_text": text}

    # Tier 2: Explicit Q-NNN prefix or inline mention
    m_lead = _LEADING_QID_RE.match(text)
    if m_lead:
        qid = _normalize_qid(m_lead.group(2))
        rest = m_lead.group(3).strip()
        target = next((q for q in open_list if str(q.get("id") or "").upper() == qid), None)
        if target is None:
            closed = next((q for q in all_list if str(q.get("id") or "").upper() == qid), None)
            return {
                "matched": False,
                "reason": "already_resolved" if closed else "unknown_question_id",
                "question_id": qid,
            }
        return {"matched": True, "tier": "explicit_id", "question": target, "answer_text": rest}

    m_inline = _INLINE_QID_RE.search(text)
    if m_inline:
        qid = _normalize_qid(m_inline.group(1))
        target = next((q for q in open_list if str(q.get("id") or "").upper() == qid), None)
        if target is not None:
            cleaned = text.replace(m_inline.group(0), "").strip()
            return {"matched": True, "tier": "explicit_id", "question": target, "answer_text": cleaned or text}

    # Tier 3 / 4: Single open question vs >= 2 ambiguous
    if len(open_list) == 1:
        return {"matched": True, "tier": "single_open", "question": open_list[0], "answer_text": text}
    if len(open_list) >= 2:
        return {
            "matched": False,
            "reason": "ambiguous_multiple_open",
            "open_ids": [str(q.get("id")) for q in open_list],
        }
    return {"matched": False, "reason": "no_open_questions"}


def format_telegram_status_reply(
    questions_store: Mapping[str, Any],
    afk_state: Mapping[str, Any],
    *,
    suggestions_store: Optional[Mapping[str, Any]] = None,
    repos: Sequence[Mapping[str, Any]] = (),
    settings: Optional[Mapping[str, Any]] = None,
    runtime_hooks: Optional[TelegramRuntimeHooks] = None,
    rsi_paths: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Formats concise Telegram `/status` reply with live provider/model, outage/circuit-breaker telemetry, agent caps, queue, Q-NNN, S-NNN."""
    from platodoom.rsi.config import resolve_rsi_paths
    from platodoom.rsi.state import get_all_provider_outages

    paths = resolve_afk_paths(env=env)
    eff_rsi = rsi_paths if rsi_paths is not None else resolve_rsi_paths(env=env)
    lock_info = inspect_pid_lock(paths.afk_lock_path)
    paused = (
        bool(runtime_hooks.is_paused())
        if (runtime_hooks is not None and callable(runtime_hooks.is_paused))
        else bool(afk_state.get("factory_paused"))
    )
    active_turn = (
        runtime_hooks.get_active_turn()
        if (runtime_hooks is not None and callable(runtime_hooks.get_active_turn))
        else afk_state.get("active_turn")
    )

    state_label = "PAUSED" if paused else ("RUNNING" if lock_info.get("alive") else "STANDBY")
    eff_prov = resolve_effective_provider_config(settings)
    live_colab = collect_live_colab_status_summary(settings, repos, env=env)
    provider_outages = get_all_provider_outages(only_active=True, paths=eff_rsi)
    q_depth = 0
    if runtime_hooks is not None and runtime_hooks.event_queue is not None:
        q_depth = runtime_hooks.event_queue.get_summary().get("depth", 0)
    else:
        q_depth = EventQueue(queue_path=paths.event_queue_path, state_path=paths.afk_state_path).get_summary().get("depth", 0)

    open_qs = get_open_human_questions(questions_store)
    open_sugs = get_open_suggestions(suggestions_store) if suggestions_store is not None else []
    max_iters = resolve_max_pipeline_iterations_cap(settings)

    lines = [
        f"PlatoDoom AFK Factory Status: {state_label}",
        f"Provider: {eff_prov['provider_mode']} | Model: {eff_prov['platodoom_model']} | Failover: {eff_prov['failover_policy']}",
        f"Pipeline iterations cap: {max_iters} | Queue depth: {q_depth}",
    ]
    if live_colab is not None:
        lines.append(f"Warm Colab sessions: {live_colab.get('active_session_count', 0)}")
    for pk, info in sorted(provider_outages.items()):
        if not isinstance(info, Mapping):
            continue
        code = str(info.get("reason_code") or info.get("reason") or "OUTAGE")
        waiting = list(info.get("waiting_repos") or ())
        wait_str = f" | waiting: {', '.join(waiting)}" if waiting else ""
        if info.get("circuit_breaker_tripped"):
            lines.append(
                f"Outage [{pk}]: {code} — waiting for warm Colab session (circuit breaker open){wait_str}"
            )
        elif info.get("in_cooldown"):
            wait_s = int(round(float(info.get("wait_sec") or 0.0)))
            nxt = info.get("next_retry_at") or info.get("reset_at_iso") or "unknown"
            lines.append(
                f"Outage [{pk}]: {code} — next probe {nxt} (~{wait_s}s){wait_str}"
            )
        else:
            lines.append(f"Outage [{pk}]: {code}{wait_str}")
    if active_turn:
        lines.append(f"Active turn: {active_turn.get('turn_id')} ({active_turn.get('repo_id')})")

    if repos:
        repo_summaries = []
        for r in repos:
            if not isinstance(r, Mapping):
                continue
            cap_str = f", max_agents={r['max_agents']}" if r.get("max_agents") is not None else ""
            prov_str = f", {r['provider']}" if r.get("provider") else ""
            repo_summaries.append(f"{r['id']}[{r.get('mode')}{cap_str}{prov_str}]")
        lines.append(f"Repos ({len(repo_summaries)}): " + ", ".join(repo_summaries[:10]))
    else:
        lines.append("Repos: none enrolled")

    lines.append(f"Open questions: {len(open_qs)}")
    for q in open_qs[:5]:
        lines.append(f"  - [{q['id']}] {q.get('repo_id')}: {str(q.get('title') or '')[:80]}")

    lines.append(f"Open suggestions: {len(open_sugs)}")
    for s in open_sugs[:5]:
        lines.append(f"  - [{s['id']}] {s.get('repo_id')}: {str(s.get('title') or '')[:80]}")

    return "\n".join(lines)[:4000]


def enqueue_unblocked_question_signal(
    question: Mapping[str, Any],
    *,
    human_answer: str,
    event_queue: Optional[EventQueue] = None,
    queue_path: Optional[Path | str] = None,
    state_path: Optional[Path | str] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Requeues an unblocked Q-NNN task at `EVENT_PRIORITIES['human_unblocked']` (20)."""
    queue = event_queue or EventQueue(queue_path=queue_path, state_path=state_path)
    sig_snap = question.get("signal_snapshot")
    if isinstance(sig_snap, Mapping):
        signal = copy.deepcopy(dict(sig_snap))
        meta = dict(signal.get("metadata") or {})
        meta["human_answer"] = human_answer
        meta["question_id"] = question.get("id")
        signal["metadata"] = meta
    else:
        signal = {
            "signal_id": str(question.get("signal_id") or f"unblocked:{question.get('id')}"),
            "repo_id": question.get("repo_id"),
            "source_type": "telegram-task",
            "priority_tier": 1,
            "priority_subrank": 0,
            "summary": f"Unblocked [{question.get('id')}]: {question.get('title')}",
            "raw_evidence_paths": [],
            "metadata": {"human_answer": human_answer, "question_id": question.get("id")},
            "discovered_at": _utc_now_iso(),
        }

    return queue.enqueue(
        {
            "kind": "work_signal",
            "dedupe_key": str(signal["signal_id"]),
            "priority": EVENT_PRIORITIES["human_unblocked"],
            "repo_id": question.get("repo_id"),
            "source": "telegram-question-unblock",
            "signal": signal,
        }
    )


def poll_and_process_telegram_updates(
    *,
    settings: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]] = (),
    logger: Any = None,
    timeout_seconds: int = 0,
    stop_event: Optional[threading.Event] = None,
    runtime_hooks: Optional[TelegramRuntimeHooks] = None,
    questions_path: Optional[Path | str] = None,
    suggestions_path: Optional[Path | str] = None,
    state_path: Optional[Path | str] = None,
    repos_path: Optional[Path | str] = None,
    settings_path: Optional[Path | str] = None,
    queue_path: Optional[Path | str] = None,
    rsi_paths: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Polls Telegram `getUpdates`, enforces strict owner-only auth, and refreshes config INSIDE the same batch."""
    paths = resolve_afk_paths(env=env)
    eff_q_path = Path(questions_path).expanduser().resolve() if questions_path else paths.human_questions_path
    eff_s_path = Path(suggestions_path).expanduser().resolve() if suggestions_path else paths.suggestions_path
    eff_st_path = Path(state_path).expanduser().resolve() if state_path else paths.afk_state_path
    eff_r_path = Path(repos_path).expanduser().resolve() if repos_path else paths.repos_path
    eff_cfg_path = Path(settings_path).expanduser().resolve() if settings_path else paths.settings_path
    eff_eq_path = Path(queue_path).expanduser().resolve() if queue_path else paths.event_queue_path

    active_settings: Dict[str, Any] = copy.deepcopy(dict(settings))
    active_repos: List[Dict[str, Any]] = [copy.deepcopy(dict(r)) for r in (repos or ()) if isinstance(r, Mapping)]

    tg_creds = resolve_telegram_credentials(active_settings, env=env, paths=paths)
    if not tg_creds.get("enabled") or not tg_creds.get("token"):
        return {
            "ok": False,
            "reason": "telegram_disabled_or_missing_token",
            "processed": 0,
            "unauthorized": 0,
            "outcomes": [],
        }

    # Serialize Telegram `getUpdates` + offset advancement + command dispatch across threads and processes
    # (uses a dedicated lock target sibling to human-questions.json so store updates inside never deadlock).
    poll_lock_target = eff_q_path.parent / "telegram-poll"
    with with_cross_process_lock(poll_lock_target):
        return _poll_and_process_telegram_updates_locked(
            active_settings=active_settings,
            active_repos=active_repos,
            tg_creds=tg_creds,
            paths=paths,
            eff_q_path=eff_q_path,
            eff_s_path=eff_s_path,
            eff_st_path=eff_st_path,
            eff_r_path=eff_r_path,
            eff_cfg_path=eff_cfg_path,
            eff_eq_path=eff_eq_path,
            logger=logger,
            timeout_seconds=timeout_seconds,
            stop_event=stop_event,
            runtime_hooks=runtime_hooks,
            rsi_paths=rsi_paths,
            env=env,
        )


def _poll_and_process_telegram_updates_locked(
    *,
    active_settings: Dict[str, Any],
    active_repos: List[Dict[str, Any]],
    tg_creds: Mapping[str, Any],
    paths: Any,
    eff_q_path: Path,
    eff_s_path: Path,
    eff_st_path: Path,
    eff_r_path: Path,
    eff_cfg_path: Path,
    eff_eq_path: Path,
    logger: Any,
    timeout_seconds: int,
    stop_event: Optional[threading.Event],
    runtime_hooks: Optional[TelegramRuntimeHooks],
    rsi_paths: Any,
    env: Optional[Mapping[str, str]],
) -> Dict[str, Any]:
    store = load_human_questions_store(eff_q_path)
    offset = store.get("update_offset")

    try:
        updates = fetch_telegram_updates(
            tg_creds["token"],
            offset=offset,
            timeout_seconds=timeout_seconds,
            api_base_url=tg_creds["api_base_url"],
            stop_event=stop_event,
        )
    except TelegramAuthError as exc:
        update_human_questions_store(
            lambda d: d.update({"last_poll_at": _utc_now_iso(), "last_poll_error": str(exc)}),
            questions_path=eff_q_path,
        )
        raise
    except Exception as exc:
        err_str = redact_text(str(exc))
        update_human_questions_store(
            lambda d: d.update({"last_poll_at": _utc_now_iso(), "last_poll_error": err_str}),
            questions_path=eff_q_path,
        )
        return {"ok": False, "error": err_str, "processed": 0, "unauthorized": 0, "outcomes": []}

    update_human_questions_store(
        lambda d: d.update({"last_poll_at": _utc_now_iso(), "last_poll_error": None}),
        questions_path=eff_q_path,
    )

    sorted_updates = sorted(
        [u for u in updates if isinstance(u, Mapping) and isinstance(u.get("update_id"), int)],
        key=lambda u: int(u["update_id"]),
    )

    def _advance_offset(next_off: int) -> None:
        update_human_questions_store(
            lambda d: d.__setitem__(
                "update_offset",
                max(int(d.get("update_offset") or 0), int(next_off)),
            ),
            questions_path=eff_q_path,
        )

    def _reply_safe(text: str, reply_to_mid: Optional[int] = None) -> None:
        creds_now = resolve_telegram_credentials(active_settings, env=env, paths=paths)
        if not creds_now.get("token") or not creds_now.get("chat_id"):
            return
        try:
            send_telegram_message(
                creds_now["token"],
                creds_now["chat_id"],
                text,
                reply_to_message_id=reply_to_mid,
                api_base_url=creds_now["api_base_url"],
                max_chars=creds_now["max_message_chars"],
                stop_event=stop_event,
            )
        except Exception as exc:
            if logger is not None and hasattr(logger, "warn"):
                logger.warn(f"[telegram] reply_safe warning: {redact_text(str(exc))}")

    def _handle_question_reply(
        *,
        message: Mapping[str, Any],
        settings: Mapping[str, Any],
        repos: Sequence[Mapping[str, Any]],
        event_queue: EventQueue,
        reply_safe: Callable[[str, Optional[int]], Any],
        runtime_hooks: Optional[TelegramRuntimeHooks] = None,
    ) -> Dict[str, Any]:
        msg_id = message.get("message_id") if isinstance(message.get("message_id"), int) else None
        q_store = load_human_questions_store(eff_q_path)
        open_qs = get_open_human_questions(q_store)
        match = match_inbound_reply_to_question(message, open_qs, q_store["questions"])
        if not match.get("matched"):
            reason = match.get("reason")
            if reason == "ambiguous_multiple_open":
                ids_s = ", ".join(match.get("open_ids") or ())
                reply_safe(
                    f"Multiple open questions ({ids_s}). Swipe-reply to a question or prefix with `Q-NNN: your answer`.",
                    msg_id,
                )
            elif reason == "already_resolved":
                reply_safe(f"Question {match.get('question_id')} is already closed.", msg_id)
            else:
                reply_safe("No open questions right now. Send /help to see available commands.", msg_id)
            return {"handled_as": f"question_{reason}"}

        q = match["question"]
        ctrl = parse_telegram_control_action(match.get("answer_text") or "")
        if ctrl["action"] == "skip":
            reason_txt = ctrl["text"] or "operator-skipped"
            now = _utc_now_iso()

            def _mark_skip(draft: Dict[str, Any]) -> None:
                for item in draft["questions"]:
                    if item.get("id") == q["id"]:
                        item["status"] = "skipped"
                        item["answered_at"] = now
                        item["human_answer"] = reason_txt
                        item["reply_message_id"] = msg_id
                        break

            update_human_questions_store(_mark_skip, questions_path=eff_q_path)
            mark_task_skipped(
                q["signal_id"],
                repo_id=q.get("repo_id"),
                spec_path=q.get("spec_path"),
                content_hash=q.get("spec_content_hash"),
                question_id=q["id"],
                reason=reason_txt,
                state_path=eff_st_path,
            )
            reply_safe(f"Skipped [{q['id']}] ({q.get('repo_id')}).", msg_id)
            return {"handled_as": "question_skipped", "question_id": q["id"]}

        ans_text = redact_text(ctrl["text"] or str(message.get("text") or "").strip())
        if not ans_text:
            reply_safe(f"Please include an answer for [{q['id']}] or send `{q['id']} skip`.", msg_id)
            return {"handled_as": "question_empty_answer", "question_id": q["id"]}

        now = _utc_now_iso()

        def _mark_ans(draft: Dict[str, Any]) -> None:
            for item in draft["questions"]:
                if item.get("id") == q["id"]:
                    item["status"] = "answered"
                    item["answered_at"] = now
                    item["human_answer"] = ans_text
                    item["reply_message_id"] = msg_id
                    break

        update_human_questions_store(_mark_ans, questions_path=eff_q_path)
        unblock_task(
            q["signal_id"],
            state_path=eff_st_path,
            human_answer=ans_text,
            question_id=q["id"],
            question_text=q.get("question_text"),
            unblocked_via="telegram",
            reply_message_id=msg_id,
            spec_path=q.get("spec_path"),
            spec_content_hash=q.get("spec_content_hash"),
        )
        enqueue_unblocked_question_signal(
            q,
            human_answer=ans_text,
            event_queue=event_queue,
            queue_path=eff_eq_path,
            state_path=eff_st_path,
            logger=logger,
        )

        # Best-effort GitHub co-sync when repo has github_slug & issue_number
        if q.get("github_slug") and isinstance(q.get("issue_number"), int):
            blocked_lbl = str(((settings.get("github") or {}).get("blocked_label")) or "blocked-needs-human")
            try:
                edit_issue_labels(q["github_slug"], q["issue_number"], remove_labels=[blocked_lbl])
                comment_issue(
                    q["github_slug"],
                    q["issue_number"],
                    f"{AFK_BOT_COMMENT_MARKER}\nUnblocked via Telegram ({q['id']}). Requeued for autonomous execution.",
                )
            except Exception:
                pass

        if runtime_hooks is not None and callable(runtime_hooks.on_question_unblocked):
            runtime_hooks.on_question_unblocked({"question": q, "answer": ans_text})

        reply_safe(f"Recorded answer for [{q['id']}] ({q.get('repo_id')}) and requeued task.", msg_id)
        return {"handled_as": "question_answered", "question_id": q["id"]}

    question_helpers: Dict[str, Callable[..., Any]] = {
        "get_open_questions": lambda: get_open_human_questions(eff_q_path),
        "get_all_questions": lambda: load_human_questions_store(eff_q_path)["questions"],
        "format_status": lambda *, settings, repos, runtime_hooks=None, rsi_paths=rsi_paths: format_telegram_status_reply(
            load_human_questions_store(eff_q_path),
            load_afk_state(eff_st_path),
            suggestions_store=load_suggestions_store(eff_s_path),
            repos=repos,
            settings=settings,
            runtime_hooks=runtime_hooks,
            rsi_paths=rsi_paths,
            env=env,
        ),
        "handle_question_reply": _handle_question_reply,
    }

    processed = 0
    unauthorized = 0
    outcomes: List[Dict[str, Any]] = []

    for upd in sorted_updates:
        uid = int(upd["update_id"])
        persisted_offset = int(load_human_questions_store(eff_q_path).get("update_offset") or 0)
        if uid < persisted_offset:
            continue
        msg = upd.get("message")
        if not isinstance(msg, Mapping):
            _advance_offset(uid + 1)
            continue

        auth = is_authorized_telegram_message(msg, active_settings.get("telegram"))
        if not auth["authorized"]:
            unauthorized += 1
            unauth_entry = {
                "update_id": uid,
                "chat_id": auth.get("chat_id"),
                "user_id": auth.get("user_id"),
                "reason": auth.get("reason"),
                "received_at": _utc_now_iso(),
            }
            update_human_questions_store(
                lambda d, e=unauth_entry: d["unauthorized_attempts"].append(e),
                questions_path=eff_q_path,
            )
            # Zero replies, zero disclosure, zero state mutation for unauthorized senders!
            _advance_offset(uid + 1)
            outcomes.append({"update_id": uid, "authorized": False, "reason": auth.get("reason")})
            continue

        outcome = route_authorized_telegram_message(
            message=msg,
            update_id=uid,
            settings=active_settings,
            repos=active_repos,
            advance_offset=_advance_offset,
            reply_safe=_reply_safe,
            question_helpers=question_helpers,
            runtime_hooks=runtime_hooks,
            logger=logger,
            questions_path=eff_q_path,
            suggestions_path=eff_s_path,
            state_path=eff_st_path,
            repos_path=eff_r_path,
            settings_path=eff_cfg_path,
            queue_path=eff_eq_path,
            rsi_paths=rsi_paths,
            env=env,
        )
        processed += 1
        outcomes.append({"update_id": uid, "authorized": True, **outcome})

        # CRITICAL SAME-BATCH CONFIG REFRESH INVARIANT:
        # Immediately reload BOTH active_settings and active_repos before the next update in the batch!
        if outcome.get("config_updated") or outcome.get("provider_change") or outcome.get("agents_cap_change") or outcome.get("created_project"):
            if runtime_hooks is not None and callable(runtime_hooks.get_settings):
                active_settings = copy.deepcopy(dict(runtime_hooks.get_settings()))
            elif eff_cfg_path.is_file():
                try:
                    active_settings = load_and_validate_settings(
                        eff_cfg_path, validate_catalog=False, paths=paths
                    )["settings"]
                except Exception:
                    pass

            if runtime_hooks is not None and callable(runtime_hooks.get_repos):
                active_repos = [copy.deepcopy(dict(r)) for r in (runtime_hooks.get_repos() or ())]
            elif eff_r_path.is_file():
                try:
                    active_repos = list(
                        load_and_validate_repos(
                            eff_r_path, check_paths_exist=False, validate_catalog=False, paths=paths
                        )["repos"]
                    )
                except Exception:
                    pass

    return {
        "ok": True,
        "processed": processed,
        "unauthorized": unauthorized,
        "outcomes": outcomes,
        "active_settings": active_settings,
        "active_repos": active_repos,
    }
