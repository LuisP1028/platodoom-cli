"""Proactive `S-NNN` Suggestion Cards store, zero-LLM diff TODO scanner, and dual-channel sync."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.git_gh import (
    close_issue,
    comment_issue,
    create_issue,
    edit_issue_labels,
    ensure_repo_label,
)
from platodoom.afk.paths import resolve_afk_paths
from platodoom.afk.state import with_cross_process_lock
from platodoom.afk.telegram import resolve_telegram_credentials, send_telegram_message
from platodoom.afk.triggers.github_scanner import AFK_BOT_COMMENT_MARKER
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json
from platodoom.rsi.git_gh import exec_cmd

_SUGGESTION_ID_PREFIX_RE = re.compile(
    r"^\s*(?:\[\s*)?(S-\d+)(?:\s*\])?(?:\s*[:\-\u2014]|\s+)?([\s\S]*)$", re.IGNORECASE
)
_SUGGESTION_ID_ANYWHERE_RE = re.compile(r"\b(S-\d+)\b", re.IGNORECASE)
_TODO_LINE_RE = re.compile(
    r"(?:^|//|#|/\*|--)\s*\b(TODO|FIXME|HACK)\b(?:\([^)]*\))?\s*[:\-]?\s*(.+)$",
    re.IGNORECASE,
)
_IGNORED_DIFF_PATH_RE = re.compile(
    r"(?:^|/)(?:node_modules|vendor|dist|build|\.git|coverage|__snapshots__|fixtures|testdata)/|"
    r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|quality\.md)$",
    re.IGNORECASE,
)
_APPROVE_ACTION_RE = re.compile(r"^(?:approve|approved|yes|y|go|go ahead|build|build it|ship|ok)\b", re.IGNORECASE)
_DISMISS_ACTION_RE = re.compile(r"^(?:dismiss|no|n|skip|ignore|mute|cancel|reject|pass)\b", re.IGNORECASE)
_ZERO_SHA = "0000000000000000000000000000000000000000"


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_store(raw: Any) -> Dict[str, Any]:
    if raw is None:
        return {
            "version": 1,
            "next_id": 1,
            "suggestions": [],
            "dismissed_fingerprints": {},
        }
    if not isinstance(raw, dict):
        raise ValueError("Corrupt suggestions.json: expected JSON object")
    suggestions = [dict(s) for s in (raw.get("suggestions") or []) if isinstance(s, Mapping)]
    max_num = 0
    for s in suggestions:
        m = re.match(r"^S-(\d+)$", str(s.get("id") or ""), re.IGNORECASE)
        if m:
            max_num = max(max_num, int(m.group(1)))
    raw_next = raw.get("next_id")
    next_id = raw_next if isinstance(raw_next, int) and raw_next > max_num else max_num + 1
    dismissed = (
        dict(raw["dismissed_fingerprints"])
        if isinstance(raw.get("dismissed_fingerprints"), Mapping)
        else {}
    )
    return {
        "version": 1,
        "next_id": next_id,
        "suggestions": suggestions,
        "dismissed_fingerprints": dismissed,
    }


def _format_suggestion_id(num: int) -> str:
    return f"S-{int(num):03d}"


def compute_suggestion_fingerprint(
    repo_id: str,
    kind: str = "todo-marker",
    file_path: Optional[str] = None,
    summary: str = "",
) -> str:
    norm_sum = str(summary or "").lower()
    norm_sum = re.sub(r"\bline\s+\d+\b", "line <N>", norm_sum, flags=re.IGNORECASE)
    norm_sum = re.sub(r":\d+(?::\d+)?", ":<N>", norm_sum)
    norm_sum = re.sub(
        r"\b20\d{2}-\d{2}-\d{2}[t ]\d{2}:\d{2}:\d{2}(?:\.\d+)?z?\b",
        "<TS>",
        norm_sum,
        flags=re.IGNORECASE,
    )
    norm_sum = re.sub(r"\s+", " ", norm_sum).strip()[:300]
    norm_file = str(file_path or "").strip().replace("\\", "/").lower()
    payload = json.dumps(
        {
            "repoId": str(repo_id or "").strip().lower(),
            "kind": str(kind or "todo-marker").strip().lower(),
            "filePath": norm_file,
            "summary": norm_sum,
        },
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def load_suggestions_store(suggestions_path: Optional[Path | str] = None) -> Dict[str, Any]:
    target = (
        Path(suggestions_path).expanduser().resolve()
        if suggestions_path
        else resolve_afk_paths().suggestions_path
    )
    return _normalize_store(read_json_safe(target))


def update_suggestions_store(
    mutator: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]],
    *,
    suggestions_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    target = (
        Path(suggestions_path).expanduser().resolve()
        if suggestions_path
        else resolve_afk_paths().suggestions_path
    )
    with with_cross_process_lock(target):
        draft = _normalize_store(read_json_safe(target))
        replaced = mutator(draft)
        final_store = _normalize_store(replaced) if isinstance(replaced, dict) else draft
        write_atomic_json(target, final_store, fsync_dir=True, mode=0o600)
        return final_store


def get_open_suggestions(
    store_or_path: Optional[Mapping[str, Any] | Path | str] = None,
) -> List[Dict[str, Any]]:
    if isinstance(store_or_path, Mapping):
        store = _normalize_store(dict(store_or_path))
    else:
        store = load_suggestions_store(store_or_path)
    return [s for s in store["suggestions"] if isinstance(s, dict) and s.get("status") == "open"]


def scan_diff_for_todo_suggestions(
    repo: Mapping[str, Any],
    *,
    before_sha: Optional[str] = None,
    after_sha: str,
    max_findings: int = 3,
) -> List[Dict[str, Any]]:
    """Zero-LLM diff scanner inspecting ONLY `+` added lines for TODO/FIXME/HACK markers."""
    local_path = str(repo.get("local_path") or "").strip() if isinstance(repo, Mapping) else ""
    if not local_path or not after_sha or after_sha == _ZERO_SHA:
        return []
    cap = max(1, min(10, int(max_findings)))
    use_range = bool(
        isinstance(before_sha, str)
        and len(before_sha.strip()) >= 7
        and before_sha.strip() != _ZERO_SHA
        and before_sha.strip() != after_sha
    )
    git_args = (
        ["-C", local_path, "diff", "--no-ext-diff", "--unified=0", f"{before_sha}..{after_sha}"]
        if use_range
        else ["-C", local_path, "show", "--no-ext-diff", "--unified=0", "--format=", after_sha]
    )
    res = exec_cmd(["git", *git_args], timeout_sec=15.0)
    if res.get("code") != 0 or not res.get("stdout"):
        return []

    findings: List[Dict[str, Any]] = []
    seen_fps = set()
    cur_file: Optional[str] = None
    cur_line: Optional[int] = None

    for line in str(res["stdout"]).splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip().replace("\\", "/")
            cur_line = None
            continue
        if line.startswith("@@ "):
            m = re.search(r"\+(\d+)", line)
            cur_line = int(m.group(1)) if m else None
            continue
        if not cur_file or _IGNORED_DIFF_PATH_RE.search(cur_file):
            continue
        if line.startswith("+") and not line.startswith("+++"):
            added = line[1:]
            line_no = cur_line
            if isinstance(cur_line, int):
                cur_line += 1
            m_todo = _TODO_LINE_RE.search(added)
            if not m_todo:
                continue
            tag = m_todo.group(1).upper()
            note = re.sub(r"\*/\s*$", "", m_todo.group(2)).strip()
            if len(note) < 4:
                continue
            fp = compute_suggestion_fingerprint(
                str(repo.get("id") or ""),
                kind="todo-marker",
                file_path=cur_file,
                summary=f"{tag}: {note}",
            )
            if fp in seen_fps:
                continue
            seen_fps.add(fp)
            findings.append(
                {
                    "kind": "todo-marker",
                    "title": f"Address {tag} in {cur_file}: {note[:90]}",
                    "rationale": f"Newly introduced {tag} marker in {cur_file}"
                    + (f":{line_no}" if line_no else "")
                    + f': "{note[:200]}"',
                    "file_path": cur_file,
                    "line_number": line_no,
                    "evidence_paths": [f"{cur_file}:{line_no}" if line_no else cur_file],
                    "evidence_excerpt": added.strip()[:260],
                    "fingerprint": fp,
                }
            )
            if len(findings) >= cap:
                break

    return findings


def _format_github_body(suggestion: Mapping[str, Any], settings: Mapping[str, Any]) -> str:
    approval_label = str((settings.get("github") or {}).get("approval_label") or "afk-approved")
    ev_paths = suggestion.get("evidence_paths") or []
    ev_lines = [f"- `{p}`" for p in ev_paths] if ev_paths else ["- (no file path cited)"]
    lines = [
        AFK_BOT_COMMENT_MARKER,
        f"<!-- AFK_SUGGESTION_ID:{suggestion['id']} -->",
        f"<!-- AFK_SUGGESTION_FP:{suggestion['fingerprint']} -->",
        f"### Proactive Suggestion `[{suggestion['id']}]` ({suggestion['repo_id']})",
        "",
        f"**What was noticed:** {suggestion['title']}",
        "",
        f"**Why it helps:** {suggestion['rationale']}",
        "",
        "### Evidence",
        *ev_lines,
    ]
    if suggestion.get("evidence_excerpt"):
        lines.extend(["", "```", str(suggestion["evidence_excerpt"])[:500], "```"])
    lines.extend(
        [
            "",
            "---",
            f"- **Approve & build:** comment `/approve` or apply label `{approval_label}` (or reply `approve` on Telegram).",
            "- **Dismiss permanently:** close this issue (or reply `dismiss` on Telegram).",
        ]
    )
    return "\n".join(lines)


def _format_telegram_card(suggestion: Mapping[str, Any]) -> str:
    ev_paths = suggestion.get("evidence_paths") or []
    lines = [
        f"[{suggestion['id']}] {suggestion['repo_id']} — Suggestion",
        str(suggestion["title"]),
        f"Why: {str(suggestion.get('rationale') or '')[:280]}",
    ]
    if ev_paths:
        lines.append(f"Evidence: {', '.join(str(p) for p in ev_paths[:3])}")
    if suggestion.get("github_issue_url"):
        lines.append(f"GitHub: {suggestion['github_issue_url']}")
    lines.extend(
        [
            "",
            f'Reply "approve" to build or "dismiss" to mute ({suggestion["id"]} approve / {suggestion["id"]} dismiss).',
        ]
    )
    return "\n".join(lines)[:1500]


def publish_suggestion_card(
    repo: Mapping[str, Any],
    candidate: Mapping[str, Any],
    settings: Mapping[str, Any],
    *,
    logger: Any = None,
    suggestions_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Publishes an `S-NNN` Suggestion Card (GitHub + Telegram, or Telegram-only if local-only repo).

    Honors permanent `dismissed_fingerprints` and rolls back the store reservation if BOTH channels fail.
    """
    if not isinstance(repo, Mapping) or not repo.get("id") or not isinstance(candidate, Mapping):
        raise ValueError("publish_suggestion_card requires repo and candidate")

    repo_id = str(repo["id"]).strip()
    kind = str(candidate.get("kind") or "todo-marker").strip()
    title = str(candidate.get("title") or candidate.get("summary") or "Proposed improvement").strip()[:160]
    rationale = str(candidate.get("rationale") or candidate.get("summary") or title).strip()[:800]
    ev_paths = [
        str(p).strip()
        for p in (candidate.get("evidence_paths") or candidate.get("evidencePaths") or ())
        if isinstance(p, str) and p.strip()
    ]
    if not ev_paths and candidate.get("file_path"):
        fp_str = str(candidate["file_path"])
        ln = candidate.get("line_number")
        ev_paths = [f"{fp_str}:{ln}" if ln else fp_str]

    fingerprint = str(candidate.get("fingerprint") or "").strip() or compute_suggestion_fingerprint(
        repo_id,
        kind=kind,
        file_path=candidate.get("file_path"),
        summary=title,
    )

    reserved: Optional[Dict[str, Any]] = None
    skip_reason: Optional[str] = None

    def _reserve(draft: Dict[str, Any]) -> None:
        nonlocal reserved, skip_reason
        if fingerprint in draft["dismissed_fingerprints"]:
            skip_reason = "dismissed_fingerprint"
            return
        for existing in draft["suggestions"]:
            if existing.get("fingerprint") == fingerprint and existing.get("status") in ("open", "approved"):
                skip_reason = "duplicate_open"
                reserved = dict(existing)
                return
        sid = _format_suggestion_id(draft["next_id"])
        draft["next_id"] += 1
        rec = {
            "id": sid,
            "repo_id": repo_id,
            "kind": kind,
            "title": title,
            "rationale": rationale,
            "evidence_paths": ev_paths,
            "evidence_excerpt": str(candidate.get("evidence_excerpt") or candidate.get("evidenceSnippet") or "")[:500] or None,
            "fingerprint": fingerprint,
            "status": "open",
            "created_at": _utc_now_iso(),
            "github_issue_number": None,
            "github_issue_url": None,
            "telegram_message_id": None,
            "resolved_at": None,
            "resolved_via": None,
            "resolution_note": None,
        }
        draft["suggestions"].append(rec)
        reserved = dict(rec)

    update_suggestions_store(_reserve, suggestions_path=suggestions_path)
    if skip_reason is not None or reserved is None:
        return {
            "published": False,
            "skipped": True,
            "reason": skip_reason or "unknown",
            "suggestion": reserved,
        }

    sid = reserved["id"]
    github_ok = False
    telegram_ok = False
    gh_num: Optional[int] = None
    gh_url: Optional[str] = None
    tg_msg_id: Optional[int] = None
    errors: List[str] = []

    github_slug = repo.get("github_slug")
    if isinstance(github_slug, str) and github_slug.strip():
        proposal_label = str((settings.get("github") or {}).get("proposal_label") or "agent-proposal")
        try:
            ensure_repo_label(github_slug, proposal_label)
            created = create_issue(
                github_slug,
                title=f"[{sid}] {title}",
                body=_format_github_body(reserved, settings),
                labels=[proposal_label],
            )
            gh_num = created.get("number")
            gh_url = created.get("url")
            reserved["github_issue_number"] = gh_num
            reserved["github_issue_url"] = gh_url
            github_ok = True
        except Exception as exc:
            errors.append(f"github: {exc}")

    tg_creds = resolve_telegram_credentials(settings, env=env)
    if tg_creds.get("enabled") and tg_creds.get("token") and tg_creds.get("chat_id"):
        try:
            sent = send_telegram_message(
                tg_creds["token"],
                tg_creds["chat_id"],
                _format_telegram_card(reserved),
                api_base_url=tg_creds["api_base_url"],
                max_chars=tg_creds["max_message_chars"],
            )
            tg_msg_id = sent.get("first_message_id")
            reserved["telegram_message_id"] = tg_msg_id
            telegram_ok = True
        except Exception as exc:
            errors.append(f"telegram: {exc}")

    if not github_ok and not telegram_ok:
        # Transactional rollback: remove reserved card if BOTH channels failed
        def _rollback(draft: Dict[str, Any]) -> None:
            draft["suggestions"] = [s for s in draft["suggestions"] if s.get("id") != sid]

        update_suggestions_store(_rollback, suggestions_path=suggestions_path)
        return {
            "published": False,
            "skipped": False,
            "rolled_back": True,
            "reason": "; ".join(errors) or "no_delivery_channel_configured",
            "suggestion": None,
        }

    def _commit_meta(draft: Dict[str, Any]) -> None:
        for s in draft["suggestions"]:
            if s.get("id") == sid:
                s["github_issue_number"] = gh_num
                s["github_issue_url"] = gh_url
                s["telegram_message_id"] = tg_msg_id
                break

    update_suggestions_store(_commit_meta, suggestions_path=suggestions_path)
    return {
        "published": True,
        "skipped": False,
        "github_ok": github_ok,
        "telegram_ok": telegram_ok,
        "errors": errors,
        "suggestion": reserved,
    }


def run_change_batch_suggestion_scan(
    repo: Mapping[str, Any],
    *,
    before_sha: Optional[str] = None,
    after_sha: str,
    settings: Mapping[str, Any],
    logger: Any = None,
    suggestions_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    max_batch = int(((settings.get("suggestions") or {}).get("max_per_change_batch")) or 3)
    candidates = scan_diff_for_todo_suggestions(
        repo,
        before_sha=before_sha,
        after_sha=after_sha,
        max_findings=max_batch,
    )
    published: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for cand in candidates[:max_batch]:
        res = publish_suggestion_card(
            repo,
            cand,
            settings,
            logger=logger,
            suggestions_path=suggestions_path,
            env=env,
        )
        if res.get("published"):
            published.append(res["suggestion"])
        else:
            skipped.append(res)
    return {"scanned": len(candidates), "published": published, "skipped": skipped}


def _parse_suggestion_action_word(text: str) -> Optional[str]:
    clean = str(text or "").strip()
    if _APPROVE_ACTION_RE.match(clean):
        return "approve"
    if _DISMISS_ACTION_RE.match(clean):
        return "dismiss"
    return None


def match_inbound_reply_to_suggestion(
    message: Mapping[str, Any],
    open_suggestions: Sequence[Mapping[str, Any]],
    all_suggestions: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """4-tier matcher: native reply -> explicit S-NNN -> single-open -> ambiguity guard."""
    text = str(message.get("text") or "").strip()
    open_list = [dict(s) for s in (open_suggestions or ()) if isinstance(s, Mapping)]
    all_list = [dict(s) for s in (all_suggestions if all_suggestions is not None else open_list) if isinstance(s, Mapping)]

    # Tier 1: Native Telegram reply_to_message_id
    reply_to = message.get("reply_to_message")
    if isinstance(reply_to, Mapping) and isinstance(reply_to.get("message_id"), int):
        mid = int(reply_to["message_id"])
        for s in open_list:
            if s.get("telegram_message_id") == mid:
                return {
                    "matched": True,
                    "tier": "native_reply",
                    "suggestion": s,
                    "action": _parse_suggestion_action_word(text),
                    "note": text,
                }

    # Tier 2: Explicit S-NNN prefix or mention
    m_pref = _SUGGESTION_ID_PREFIX_RE.match(text)
    if m_pref:
        sid = m_pref.group(1).upper()
        rest = m_pref.group(2).strip()
        target = next((s for s in open_list if str(s.get("id") or "").upper() == sid), None)
        if target is None:
            closed = next((s for s in all_list if str(s.get("id") or "").upper() == sid), None)
            return {
                "matched": False,
                "reason": "already_resolved" if closed else "unknown_suggestion_id",
                "suggestion_id": sid,
                "suggestion": closed,
            }
        return {
            "matched": True,
            "tier": "explicit_id",
            "suggestion": target,
            "action": _parse_suggestion_action_word(rest),
            "note": rest,
        }

    m_any = _SUGGESTION_ID_ANYWHERE_RE.search(text)
    if m_any:
        sid = m_any.group(1).upper()
        target = next((s for s in open_list if str(s.get("id") or "").upper() == sid), None)
        if target is not None:
            rest = text.replace(m_any.group(0), "").strip()
            return {
                "matched": True,
                "tier": "explicit_id",
                "suggestion": target,
                "action": _parse_suggestion_action_word(rest) or _parse_suggestion_action_word(text),
                "note": rest or text,
            }

    # Tier 3 / 4: Bare approve/dismiss when single open vs >= 2 ambiguous
    bare_action = _parse_suggestion_action_word(text)
    if bare_action:
        if len(open_list) == 1:
            return {
                "matched": True,
                "tier": "single_open",
                "suggestion": open_list[0],
                "action": bare_action,
                "note": text,
            }
        if len(open_list) >= 2:
            return {
                "matched": False,
                "reason": "ambiguous_multiple_open",
                "action": bare_action,
                "open_ids": [str(s.get("id")) for s in open_list],
            }

    return {"matched": False, "reason": "no_match"}


def approve_suggestion(
    suggestion_id: str,
    *,
    resolved_via: str = "telegram",
    note: str = "",
    repos: Sequence[Mapping[str, Any]] = (),
    settings: Optional[Mapping[str, Any]] = None,
    event_queue: Optional[EventQueue] = None,
    queue_path: Optional[Path | str] = None,
    state_path: Optional[Path | str] = None,
    suggestions_path: Optional[Path | str] = None,
    logger: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Marks `S-NNN` approved, co-syncs GitHub/Telegram, and enqueues canonical work signal."""
    target_id = str(suggestion_id or "").strip().upper()
    approved_rec: Optional[Dict[str, Any]] = None

    def _mut(draft: Dict[str, Any]) -> None:
        nonlocal approved_rec
        for s in draft["suggestions"]:
            if str(s.get("id") or "").upper() == target_id:
                if s.get("status") != "open":
                    approved_rec = dict(s)
                    return
                s["status"] = "approved"
                s["resolved_at"] = _utc_now_iso()
                s["resolved_via"] = resolved_via
                s["resolution_note"] = note or None
                approved_rec = dict(s)
                return

    update_suggestions_store(_mut, suggestions_path=suggestions_path)
    if approved_rec is None:
        return {"ok": False, "reason": "not_found", "suggestion": None}

    repo = next((r for r in (repos or ()) if r.get("id") == approved_rec.get("repo_id")), None)
    gh_num = approved_rec.get("github_issue_number")
    if isinstance(gh_num, int):
        signal_id = f"gh-issue:{approved_rec['repo_id']}:#{gh_num}"
        source_type = "github-issue"
    else:
        signal_id = f"suggestion:{approved_rec['repo_id']}:{approved_rec['id']}"
        source_type = "github-issue"

    queue = event_queue or EventQueue(queue_path=queue_path, state_path=state_path)
    enq = queue.enqueue(
        {
            "kind": "work_signal",
            "dedupe_key": signal_id,
            "priority": EVENT_PRIORITIES["approved_suggestion"],
            "repo_id": approved_rec["repo_id"],
            "source": f"suggestion-{resolved_via}",
            "signal": {
                "signal_id": signal_id,
                "repo_id": approved_rec["repo_id"],
                "source_type": source_type,
                "priority_tier": 1,
                "priority_subrank": 4,
                "summary": f"Approved suggestion [{approved_rec['id']}]: {approved_rec['title']}",
                "raw_evidence_paths": list(approved_rec.get("evidence_paths") or []),
                "metadata": {
                    "suggestion_id": approved_rec["id"],
                    "issue_number": gh_num,
                    "approved_proposal": True,
                    "rationale": approved_rec.get("rationale"),
                    "operator_note": note or None,
                },
                "discovered_at": _utc_now_iso(),
            },
        }
    )

    # Opposite-channel best-effort co-sync
    if resolved_via == "telegram" and repo and repo.get("github_slug") and isinstance(gh_num, int):
        approval_label = str(((settings or {}).get("github") or {}).get("approval_label") or "afk-approved")
        try:
            edit_issue_labels(repo["github_slug"], gh_num, add_labels=[approval_label])
            comment_issue(
                repo["github_slug"],
                gh_num,
                f"{AFK_BOT_COMMENT_MARKER}\nApproved via Telegram ({approved_rec['id']}). Queued for autonomous build.",
            )
        except Exception:
            pass
    elif resolved_via == "github" and settings:
        tg_creds = resolve_telegram_credentials(settings, env=env)
        if tg_creds.get("enabled") and tg_creds.get("token") and tg_creds.get("chat_id"):
            try:
                send_telegram_message(
                    tg_creds["token"],
                    tg_creds["chat_id"],
                    f"[{approved_rec['id']}] Approved on GitHub and queued for build ({approved_rec['repo_id']}).",
                    api_base_url=tg_creds["api_base_url"],
                )
            except Exception:
                pass

    return {"ok": True, "suggestion": approved_rec, "enqueued": enq, "signal_id": signal_id}


def dismiss_suggestion(
    suggestion_id: str,
    *,
    resolved_via: str = "telegram",
    note: str = "",
    repos: Sequence[Mapping[str, Any]] = (),
    settings: Optional[Mapping[str, Any]] = None,
    suggestions_path: Optional[Path | str] = None,
    logger: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Marks `S-NNN` dismissed, permanently mutes its fingerprint, and co-syncs opposite channel."""
    target_id = str(suggestion_id or "").strip().upper()
    dismissed_rec: Optional[Dict[str, Any]] = None

    def _mut(draft: Dict[str, Any]) -> None:
        nonlocal dismissed_rec
        for s in draft["suggestions"]:
            if str(s.get("id") or "").upper() == target_id:
                s["status"] = "dismissed"
                s["resolved_at"] = _utc_now_iso()
                s["resolved_via"] = resolved_via
                s["resolution_note"] = note or None
                fp = str(s.get("fingerprint") or "").strip()
                if fp:
                    draft["dismissed_fingerprints"][fp] = {
                        "suggestion_id": s["id"],
                        "repo_id": s.get("repo_id"),
                        "dismissed_at": s["resolved_at"],
                        "resolved_via": resolved_via,
                    }
                dismissed_rec = dict(s)
                return

    update_suggestions_store(_mut, suggestions_path=suggestions_path)
    if dismissed_rec is None:
        return {"ok": False, "reason": "not_found", "suggestion": None}

    repo = next((r for r in (repos or ()) if r.get("id") == dismissed_rec.get("repo_id")), None)
    gh_num = dismissed_rec.get("github_issue_number")
    if resolved_via == "telegram" and repo and repo.get("github_slug") and isinstance(gh_num, int):
        try:
            close_issue(
                repo["github_slug"],
                gh_num,
                comment=f"{AFK_BOT_COMMENT_MARKER}\nDismissed via Telegram ({dismissed_rec['id']}). Permanently muted.",
                reason="not planned",
            )
        except Exception:
            pass
    elif resolved_via == "github" and settings:
        tg_creds = resolve_telegram_credentials(settings, env=env)
        if tg_creds.get("enabled") and tg_creds.get("token") and tg_creds.get("chat_id"):
            try:
                send_telegram_message(
                    tg_creds["token"],
                    tg_creds["chat_id"],
                    f"[{dismissed_rec['id']}] Dismissed on GitHub and muted ({dismissed_rec['repo_id']}).",
                    api_base_url=tg_creds["api_base_url"],
                )
            except Exception:
                pass

    return {"ok": True, "suggestion": dismissed_rec}


def mark_suggestion_shipped(
    suggestion_id: str,
    *,
    pr_url: Optional[str] = None,
    suggestions_path: Optional[Path | str] = None,
) -> Optional[Dict[str, Any]]:
    target_id = str(suggestion_id or "").strip().upper()
    shipped: Optional[Dict[str, Any]] = None

    def _mut(draft: Dict[str, Any]) -> None:
        nonlocal shipped
        for s in draft["suggestions"]:
            if str(s.get("id") or "").upper() == target_id:
                s["status"] = "shipped"
                s["shipped_at"] = _utc_now_iso()
                s["pr_url"] = pr_url
                shipped = dict(s)
                return

    update_suggestions_store(_mut, suggestions_path=suggestions_path)
    return shipped


def reconcile_closed_proposal_issues(
    open_github_issue_numbers_by_repo: Mapping[str, Sequence[int]],
    *,
    suggestions_path: Optional[Path | str] = None,
) -> List[str]:
    """Marks open suggestions whose GitHub proposal issue was closed as dismissed."""
    dismissed_ids: List[str] = []

    def _mut(draft: Dict[str, Any]) -> None:
        now = _utc_now_iso()
        for s in draft["suggestions"]:
            if s.get("status") != "open":
                continue
            repo_id = str(s.get("repo_id") or "")
            gh_num = s.get("github_issue_number")
            if repo_id not in open_github_issue_numbers_by_repo or not isinstance(gh_num, int):
                continue
            open_set = set(open_github_issue_numbers_by_repo[repo_id] or ())
            if gh_num not in open_set:
                s["status"] = "dismissed"
                s["resolved_at"] = now
                s["resolved_via"] = "github-reconcile"
                fp = str(s.get("fingerprint") or "").strip()
                if fp:
                    draft["dismissed_fingerprints"][fp] = {
                        "suggestion_id": s["id"],
                        "repo_id": repo_id,
                        "dismissed_at": now,
                        "resolved_via": "github-reconcile",
                    }
                dismissed_ids.append(str(s["id"]))

    update_suggestions_store(_mut, suggestions_path=suggestions_path)
    return dismissed_ids
