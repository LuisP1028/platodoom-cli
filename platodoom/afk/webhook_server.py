"""Loopback-only (`127.0.0.1`) HMAC-SHA256 GitHub webhook server, 8-event translator, and repo sync."""

from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.git_gh import (
    create_repo_webhook,
    delete_repo_webhook,
    list_repo_webhooks,
    update_repo_webhook,
)
from platodoom.afk.state import update_afk_state
from platodoom.afk.tools.redact import redact_text
from platodoom.afk.triggers.github_scanner import (
    is_afk_automated_comment,
    is_approval_comment,
    is_rsi_trigger_comment,
)
from platodoom.rsi.state import record_human_feedback_event

MANAGED_WEBHOOK_EVENTS: Sequence[str] = (
    "deployment_status",
    "issue_comment",
    "issues",
    "pull_request",
    "pull_request_review",
    "pull_request_review_comment",
    "push",
    "workflow_run",
)

MAX_WEBHOOK_BODY_BYTES = 1_048_576  # 1 MiB strict cap
_PURE_SLASH_RSI_RE = re.compile(r"^\s*/rsi(?:\s+[^\n]*)?\s*$", re.IGNORECASE)
_SUGGESTION_ID_MARKER_RE = re.compile(r"<!--\s*AFK_SUGGESTION_ID:(S-\d+)\s*-->", re.IGNORECASE)
_SIGNATURE_HEADER_RE = re.compile(r"^sha256=([0-9a-f]{64})$", re.IGNORECASE)
_ZERO_SHA = "0000000000000000000000000000000000000000"
_ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def compute_webhook_signature(raw_body: bytes | str, secret: str) -> str:
    if not isinstance(secret, str) or not secret:
        raise ValueError("compute_webhook_signature requires a non-empty secret")
    raw_bytes = raw_body if isinstance(raw_body, bytes) else str(raw_body).encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(
    raw_body: bytes | str,
    signature_header: Optional[str],
    secret: Optional[str],
) -> Dict[str, Any]:
    """Constant-time HMAC-SHA256 verification of `X-Hub-Signature-256`."""
    if not isinstance(signature_header, str) or not signature_header.strip():
        return {"valid": False, "reason": "missing_header"}
    m = _SIGNATURE_HEADER_RE.match(signature_header.strip())
    if not m:
        return {"valid": False, "reason": "malformed_header"}
    if not isinstance(secret, str) or not secret:
        return {"valid": False, "reason": "missing_secret"}
    expected = compute_webhook_signature(raw_body, secret).lower()
    actual = f"sha256={m.group(1).lower()}"
    if not hmac.compare_digest(actual.encode("utf-8"), expected.encode("utf-8")):
        return {"valid": False, "reason": "signature_mismatch"}
    return {"valid": True, "reason": None}


def compute_secret_fingerprint(secret: str) -> str:
    return hashlib.sha256(str(secret or "").encode("utf-8")).hexdigest()[:16]


def _extract_suggestion_id(body: Any) -> Optional[str]:
    m = _SUGGESTION_ID_MARKER_RE.search(str(body or ""))
    return m.group(1).upper() if m else None


def _extract_label_names(labels: Any) -> List[str]:
    if not isinstance(labels, list):
        return []
    out: List[str] = []
    for item in labels:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
        elif isinstance(item, Mapping) and str(item.get("name") or "").strip():
            out.append(str(item["name"]).strip())
    return out


def _build_q_event(
    *,
    kind: str,
    dedupe_key: str,
    priority: int,
    repo_id: str,
    now_iso: str,
    source: str = "webhook",
    signal: Optional[Dict[str, Any]] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ev: Dict[str, Any] = {
        "kind": kind,
        "dedupe_key": dedupe_key,
        "priority": priority,
        "repo_id": repo_id,
        "source": source,
        "enqueued_at": now_iso,
    }
    if signal is not None:
        ev["signal"] = signal
    if payload is not None:
        ev["payload"] = payload
    return ev


def translate_github_webhook_payload(
    *,
    event_name: str,
    delivery_id: Optional[str],
    payload: Any,
    repos: Sequence[Mapping[str, Any]],
    settings: Optional[Mapping[str, Any]] = None,
    afk_state: Optional[Mapping[str, Any]] = None,
    now_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """Maps verified GitHub webhook events (all 8 types) into canonical factory actions."""
    now = now_iso or _utc_now_iso()
    empty: Dict[str, Any] = {
        "repo": None,
        "ignored_reason": None,
        "queue_events": [],
        "suggestion_actions": [],
        "chore_triggers": [],
        "rsi_events": [],
        "unblock_actions": [],
        "pr_lifecycle_events": [],
    }
    if not isinstance(payload, Mapping):
        return {**empty, "ignored_reason": "empty_payload"}

    repo_obj = payload.get("repository")
    full_name = (
        str(repo_obj.get("full_name") or "").strip().lower() if isinstance(repo_obj, Mapping) else ""
    )
    if not full_name:
        return {**empty, "ignored_reason": "missing_repository"}

    repo = next(
        (
            r
            for r in (repos or ())
            if isinstance(r, Mapping)
            and isinstance(r.get("github_slug"), str)
            and r["github_slug"].strip().lower() == full_name
        ),
        None,
    )
    if repo is None:
        return {**empty, "ignored_reason": "unknown_repo"}
    if repo.get("mode") == "paused":
        return {**empty, "repo": dict(repo), "ignored_reason": "repo_paused"}

    gh_cfg = (settings or {}).get("github") if isinstance(settings, Mapping) else {}
    proposal_label = str((gh_cfg or {}).get("proposal_label") or "agent-proposal")
    approval_label = str((gh_cfg or {}).get("approval_label") or "afk-approved")
    blocked_label = str((gh_cfg or {}).get("blocked_label") or "blocked-needs-human")

    repo_id = str(repo["id"])
    out: Dict[str, Any] = {
        "repo": dict(repo),
        "ignored_reason": None,
        "queue_events": [],
        "suggestion_actions": [],
        "chore_triggers": [],
        "rsi_events": [],
        "unblock_actions": [],
        "pr_lifecycle_events": [],
    }
    evt = str(event_name or "").strip().lower()
    action = str(payload.get("action") or "").strip().lower()

    # 1. issues
    if evt == "issues":
        issue = payload.get("issue")
        if not isinstance(issue, Mapping) or not isinstance(issue.get("number"), int):
            return {**out, "ignored_reason": "missing_issue"}
        num = int(issue["number"])
        labels = _extract_label_names(issue.get("labels"))
        label_set = set(labels)
        sug_id = _extract_suggestion_id(issue.get("body"))
        is_proposal = proposal_label in label_set or bool(sug_id)
        task_key = f"gh-issue:{repo_id}:#{num}"

        if action == "closed":
            if is_proposal:
                out["suggestion_actions"].append(
                    {
                        "action": "dismiss",
                        "repo_id": repo_id,
                        "issue_number": num,
                        "suggestion_id": sug_id,
                        "note": "Closed on GitHub",
                    }
                )
            else:
                out["ignored_reason"] = "issue_closed_non_proposal"
            return out

        if action == "labeled":
            added = str((payload.get("label") or {}).get("name") or "").strip()
            if added == approval_label and is_proposal:
                out["suggestion_actions"].append(
                    {
                        "action": "approve",
                        "repo_id": repo_id,
                        "issue_number": num,
                        "suggestion_id": sug_id,
                        "issue_title": issue.get("title"),
                        "issue_url": issue.get("html_url"),
                        "issue_labels": labels,
                    }
                )
                return out
            out["ignored_reason"] = "issue_labeled_non_trigger"
            return out

        if action == "unlabeled":
            removed = str((payload.get("label") or {}).get("name") or "").strip()
            if removed == blocked_label:
                out["unblock_actions"].append(
                    {
                        "task_key": task_key,
                        "repo_id": repo_id,
                        "issue_number": num,
                        "comment_id": f"label-removed:{delivery_id or now}",
                        "human_answer": None,
                    }
                )
                out["queue_events"].append(
                    _build_q_event(
                        kind="work_signal",
                        dedupe_key=task_key,
                        priority=EVENT_PRIORITIES["human_unblocked"],
                        repo_id=repo_id,
                        now_iso=now,
                        signal={
                            "signal_id": task_key,
                            "repo_id": repo_id,
                            "source_type": "github-issue",
                            "priority_tier": 1,
                            "priority_subrank": 4,
                            "summary": f"GitHub Issue #{num} ({repo_id}): {issue.get('title')}",
                            "raw_evidence_paths": [],
                            "metadata": {
                                "issue_number": num,
                                "title": issue.get("title"),
                                "url": issue.get("html_url"),
                                "labels": labels,
                                "approved_proposal": is_proposal,
                            },
                            "discovered_at": issue.get("updated_at") or now,
                        },
                    )
                )
                return out
            out["ignored_reason"] = "issue_unlabeled_non_blocked"
            return out

        if action in ("opened", "reopened", "edited"):
            if is_proposal and approval_label not in label_set:
                out["ignored_reason"] = "unapproved_proposal"
                return out
            if blocked_label in label_set:
                out["ignored_reason"] = "issue_blocked"
                return out
            out["queue_events"].append(
                _build_q_event(
                    kind="work_signal",
                    dedupe_key=task_key,
                    priority=EVENT_PRIORITIES["github_issue"],
                    repo_id=repo_id,
                    now_iso=now,
                    signal={
                        "signal_id": task_key,
                        "repo_id": repo_id,
                        "source_type": "github-issue",
                        "priority_tier": 1,
                        "priority_subrank": 4,
                        "summary": f"GitHub Issue #{num} ({repo_id}): {issue.get('title')}",
                        "raw_evidence_paths": [],
                        "metadata": {
                            "issue_number": num,
                            "title": issue.get("title"),
                            "url": issue.get("html_url"),
                            "labels": labels,
                            "approved_proposal": is_proposal,
                        },
                        "discovered_at": issue.get("updated_at") or now,
                    },
                )
            )
            return out

        out["ignored_reason"] = f"issues_action_{action or 'unknown'}"
        return out

    # 2. issue_comment (issues AND top-level PR comments)
    if evt == "issue_comment":
        if action != "created":
            return {**out, "ignored_reason": f"issue_comment_{action or 'ignored'}"}
        issue = payload.get("issue")
        comment = payload.get("comment")
        if not isinstance(issue, Mapping) or not isinstance(comment, Mapping):
            return {**out, "ignored_reason": "missing_issue_or_comment"}
        body = str(comment.get("body") or "").strip()
        if not body or is_afk_automated_comment(body):
            return {**out, "ignored_reason": "bot_or_empty_comment"}

        num = int(issue.get("number") or 0)
        cid = str(comment.get("node_id") or comment.get("id") or delivery_id or now)
        is_pr = isinstance(issue.get("pull_request"), Mapping)

        if is_rsi_trigger_comment(body):
            out["rsi_events"].append(
                {
                    "event_id": f"wh-rsi:{repo_id}:{num}:{cid}",
                    "source": "slash_rsi",
                    "repo_id": repo_id,
                    "pr_number": num if is_pr else None,
                    "note": body,
                    "created_at": comment.get("created_at") or now,
                }
            )
            out["queue_events"].append(
                _build_q_event(
                    kind="rsi_review",
                    dedupe_key=f"rsi-review:{repo_id}:{num}:{cid}",
                    priority=EVENT_PRIORITIES["rsi_review"],
                    repo_id=repo_id,
                    now_iso=now,
                    payload={"note": body, "pr_number": num if is_pr else None},
                )
            )
            if _PURE_SLASH_RSI_RE.match(body):
                return out

        if is_pr:
            sig_id = f"pr-feedback:{repo_id}:#{num}:{cid}"
            out["queue_events"].append(
                _build_q_event(
                    kind="work_signal",
                    dedupe_key=sig_id,
                    priority=EVENT_PRIORITIES["pr_feedback"],
                    repo_id=repo_id,
                    now_iso=now,
                    signal={
                        "signal_id": sig_id,
                        "repo_id": repo_id,
                        "source_type": "pr-feedback",
                        "priority_tier": 1,
                        "priority_subrank": 2,
                        "summary": f"PR #{num} comment ({repo_id}): {body[:160]}",
                        "raw_evidence_paths": [],
                        "metadata": {
                            "pr_number": num,
                            "comment_id": cid,
                            "body": body,
                            "pr_url": issue.get("html_url"),
                        },
                        "discovered_at": comment.get("created_at") or now,
                    },
                )
            )
            out["rsi_events"].append(
                {
                    "event_id": f"wh-pr-cmt:{repo_id}:{num}:{cid}",
                    "source": "pr_comment",
                    "repo_id": repo_id,
                    "pr_number": num,
                    "note": body,
                    "created_at": comment.get("created_at") or now,
                }
            )
            return out

        # Issue comment
        labels = _extract_label_names(issue.get("labels"))
        label_set = set(labels)
        sug_id = _extract_suggestion_id(issue.get("body"))
        is_proposal = proposal_label in label_set or bool(sug_id)
        if is_proposal and is_approval_comment(body):
            out["suggestion_actions"].append(
                {
                    "action": "approve",
                    "repo_id": repo_id,
                    "issue_number": num,
                    "suggestion_id": sug_id,
                    "note": body,
                }
            )
            return out

        task_key = f"gh-issue:{repo_id}:#{num}"
        attempt = ((afk_state or {}).get("task_attempts") or {}).get(task_key)
        is_blocked = blocked_label in label_set or (
            isinstance(attempt, Mapping) and attempt.get("status") in ("blocked", "blocked-needs-human")
        )
        if is_blocked:
            out["unblock_actions"].append(
                {
                    "task_key": task_key,
                    "repo_id": repo_id,
                    "issue_number": num,
                    "comment_id": cid,
                    "human_answer": body,
                }
            )
        out["queue_events"].append(
            _build_q_event(
                kind="work_signal",
                dedupe_key=task_key,
                priority=EVENT_PRIORITIES["human_unblocked"] if is_blocked else EVENT_PRIORITIES["github_issue"],
                repo_id=repo_id,
                now_iso=now,
                signal={
                    "signal_id": task_key,
                    "repo_id": repo_id,
                    "source_type": "github-issue",
                    "priority_tier": 1,
                    "priority_subrank": 4,
                    "summary": f"GitHub Issue #{num} comment ({repo_id}): {body[:160]}",
                    "raw_evidence_paths": [],
                    "metadata": {
                        "issue_number": num,
                        "comment_id": cid,
                        "comment_body": body,
                        "url": issue.get("html_url"),
                    },
                    "discovered_at": comment.get("created_at") or now,
                },
            )
        )
        return out

    # 3. pull_request_review
    if evt == "pull_request_review":
        if action != "submitted":
            return {**out, "ignored_reason": f"pull_request_review_{action or 'ignored'}"}
        pr = payload.get("pull_request")
        rev = payload.get("review")
        if not isinstance(pr, Mapping) or not isinstance(rev, Mapping):
            return {**out, "ignored_reason": "missing_pr_or_review"}
        rev_state = str(rev.get("state") or "").upper()
        body = str(rev.get("body") or "").strip()
        if is_afk_automated_comment(body):
            return {**out, "ignored_reason": "bot_review"}
        pr_num = int(pr.get("number") or 0)
        rid = str(rev.get("node_id") or rev.get("id") or delivery_id or now)
        if rev_state == "CHANGES_REQUESTED":
            sig_id = f"pr-feedback:{repo_id}:#{pr_num}:{rid}"
            out["queue_events"].append(
                _build_q_event(
                    kind="work_signal",
                    dedupe_key=sig_id,
                    priority=EVENT_PRIORITIES["pr_feedback"],
                    repo_id=repo_id,
                    now_iso=now,
                    signal={
                        "signal_id": sig_id,
                        "repo_id": repo_id,
                        "source_type": "pr-feedback",
                        "priority_tier": 1,
                        "priority_subrank": 2,
                        "summary": f"PR #{pr_num} CHANGES_REQUESTED ({repo_id}): {body[:160]}",
                        "raw_evidence_paths": [],
                        "metadata": {
                            "pr_number": pr_num,
                            "review_id": rid,
                            "body": body,
                            "pr_url": pr.get("html_url"),
                            "head_sha": (pr.get("head") or {}).get("sha"),
                        },
                        "discovered_at": rev.get("submitted_at") or now,
                    },
                )
            )
            out["rsi_events"].append(
                {
                    "event_id": f"wh-rev:{repo_id}:{pr_num}:{rid}",
                    "source": "changes_requested",
                    "repo_id": repo_id,
                    "pr_number": pr_num,
                    "pr_url": pr.get("html_url"),
                    "head_sha": (pr.get("head") or {}).get("sha"),
                    "note": body or "CHANGES_REQUESTED",
                    "created_at": rev.get("submitted_at") or now,
                }
            )
            return out
        out["ignored_reason"] = f"review_state_{rev_state.lower()}"
        return out

    # 4. pull_request_review_comment
    if evt == "pull_request_review_comment":
        if action != "created":
            return {**out, "ignored_reason": f"pr_review_comment_{action or 'ignored'}"}
        pr = payload.get("pull_request")
        cmt = payload.get("comment")
        if not isinstance(pr, Mapping) or not isinstance(cmt, Mapping):
            return {**out, "ignored_reason": "missing_pr_or_comment"}
        body = str(cmt.get("body") or "").strip()
        if not body or is_afk_automated_comment(body):
            return {**out, "ignored_reason": "bot_or_empty_inline_comment"}
        pr_num = int(pr.get("number") or 0)
        cid = str(cmt.get("node_id") or cmt.get("id") or delivery_id or now)
        sig_id = f"pr-feedback:{repo_id}:#{pr_num}:{cid}"
        out["queue_events"].append(
            _build_q_event(
                kind="work_signal",
                dedupe_key=sig_id,
                priority=EVENT_PRIORITIES["pr_feedback"],
                repo_id=repo_id,
                now_iso=now,
                signal={
                    "signal_id": sig_id,
                    "repo_id": repo_id,
                    "source_type": "pr-feedback",
                    "priority_tier": 1,
                    "priority_subrank": 2,
                    "summary": f"PR #{pr_num} inline ({cmt.get('path')}:{cmt.get('line')}): {body[:140]}",
                    "raw_evidence_paths": [],
                    "metadata": {
                        "pr_number": pr_num,
                        "comment_id": cid,
                        "path": cmt.get("path"),
                        "line": cmt.get("line"),
                        "body": body,
                        "pr_url": pr.get("html_url"),
                    },
                    "discovered_at": cmt.get("created_at") or now,
                },
            )
        )
        out["rsi_events"].append(
            {
                "event_id": f"wh-inline:{repo_id}:{pr_num}:{cid}",
                "source": "pr_inline_comment",
                "repo_id": repo_id,
                "pr_number": pr_num,
                "note": body,
                "created_at": cmt.get("created_at") or now,
            }
        )
        return out

    # 5. pull_request
    if evt == "pull_request":
        pr = payload.get("pull_request")
        if not isinstance(pr, Mapping):
            return {**out, "ignored_reason": "missing_pull_request"}
        pr_num = int(pr.get("number") or 0)
        head_sha = (pr.get("head") or {}).get("sha")
        if action == "closed":
            merged = bool(pr.get("merged"))
            ev_id = f"pr-{'merged' if merged else 'closed'}:{repo_id}:{pr_num}:{delivery_id or now}"
            out["pr_lifecycle_events"].append(
                {
                    "event_id": ev_id,
                    "repo_id": repo_id,
                    "pr_number": pr_num,
                    "merged": merged,
                    "state": "merged" if merged else "closed",
                    "pr_url": pr.get("html_url"),
                    "head_sha": head_sha,
                }
            )
            if merged:
                out["chore_triggers"].append(
                    {
                        "repo_id": repo_id,
                        "event_type": "on_pr_merged",
                        "event_key": f"pr-merged:{pr_num}:{pr.get('merge_commit_sha') or head_sha or delivery_id}",
                        "commit_sha": pr.get("merge_commit_sha") or head_sha,
                    }
                )
            else:
                out["rsi_events"].append(
                    {
                        "event_id": ev_id,
                        "source": "pr_closed_unmerged",
                        "repo_id": repo_id,
                        "pr_number": pr_num,
                        "pr_url": pr.get("html_url"),
                        "head_sha": head_sha,
                        "note": f"PR #{pr_num} closed without merge",
                        "created_at": pr.get("closed_at") or now,
                    }
                )
            return out
        out["ignored_reason"] = f"pull_request_action_{action or 'unknown'}"
        return out

    # 6. workflow_run
    if evt == "workflow_run":
        run = payload.get("workflow_run")
        if not isinstance(run, Mapping):
            return {**out, "ignored_reason": "missing_workflow_run"}
        conclusion = str(run.get("conclusion") or "").lower()
        if action == "completed" and conclusion in ("failure", "timed_out"):
            rid = str(run.get("id") or delivery_id or now)
            sig_id = f"live-error:gha:{repo_id}:{rid}"
            out["queue_events"].append(
                _build_q_event(
                    kind="work_signal",
                    dedupe_key=sig_id,
                    priority=EVENT_PRIORITIES["live_error"],
                    repo_id=repo_id,
                    now_iso=now,
                    signal={
                        "signal_id": sig_id,
                        "repo_id": repo_id,
                        "source_type": "live-error",
                        "priority_tier": 1,
                        "priority_subrank": 1,
                        "summary": f"CI {conclusion} ({repo_id}): {run.get('name') or 'workflow'} #{run.get('run_number') or rid}",
                        "raw_evidence_paths": [],
                        "metadata": {
                            "error_source": "github-actions",
                            "workflow_run_id": rid,
                            "workflow_name": run.get("name"),
                            "head_branch": run.get("head_branch"),
                            "head_sha": run.get("head_sha"),
                            "html_url": run.get("html_url"),
                        },
                        "discovered_at": run.get("updated_at") or now,
                    },
                )
            )
            return out
        out["ignored_reason"] = f"workflow_run_{action}_{conclusion}"
        return out

    # 7. deployment_status
    if evt == "deployment_status":
        ds = payload.get("deployment_status")
        if not isinstance(ds, Mapping):
            return {**out, "ignored_reason": "missing_deployment_status"}
        st = str(ds.get("state") or "").lower()
        if st in ("failure", "error"):
            ds_id = str(ds.get("id") or delivery_id or now)
            sig_id = f"live-error:deploy:{repo_id}:{ds_id}"
            out["queue_events"].append(
                _build_q_event(
                    kind="work_signal",
                    dedupe_key=sig_id,
                    priority=EVENT_PRIORITIES["live_error"],
                    repo_id=repo_id,
                    now_iso=now,
                    signal={
                        "signal_id": sig_id,
                        "repo_id": repo_id,
                        "source_type": "live-error",
                        "priority_tier": 1,
                        "priority_subrank": 1,
                        "summary": f"Deployment {st} ({repo_id}): {ds.get('description') or ds.get('environment') or ds_id}",
                        "raw_evidence_paths": [],
                        "metadata": {
                            "error_source": "deployment-status",
                            "deployment_status_id": ds_id,
                            "environment": ds.get("environment"),
                            "target_url": ds.get("target_url"),
                        },
                        "discovered_at": ds.get("updated_at") or now,
                    },
                )
            )
            out["chore_triggers"].append(
                {
                    "repo_id": repo_id,
                    "event_type": "on_deploy_failed",
                    "event_key": f"deploy-failed:{ds_id}",
                    "commit_sha": (payload.get("deployment") or {}).get("sha"),
                }
            )
            return out
        out["ignored_reason"] = f"deployment_status_{st}"
        return out

    # 8. push
    if evt == "push":
        ref = str(payload.get("ref") or "")
        default_ref = f"refs/heads/{repo.get('default_branch') or 'main'}"
        after_sha = str(payload.get("after") or "")
        before_sha = str(payload.get("before") or "")
        if ref != default_ref or not after_sha or after_sha == _ZERO_SHA:
            return {**out, "ignored_reason": f"push_non_default_ref:{ref}"}

        out["queue_events"].append(
            _build_q_event(
                kind="webhook_sync",
                dedupe_key=f"webhook-sync:{repo_id}:{after_sha[:12]}",
                priority=EVENT_PRIORITIES["webhook_sync"],
                repo_id=repo_id,
                now_iso=now,
                payload={"before_sha": before_sha, "after_sha": after_sha, "ref": ref},
            )
        )
        if repo.get("suggestions_enabled") is True:
            out["queue_events"].append(
                _build_q_event(
                    kind="suggestion_scan",
                    dedupe_key=f"suggestion-scan:{repo_id}:{after_sha[:12]}",
                    priority=EVENT_PRIORITIES["suggestion_scan"],
                    repo_id=repo_id,
                    now_iso=now,
                    payload={"before_sha": before_sha, "after_sha": after_sha},
                )
            )
        out["chore_triggers"].append(
            {
                "repo_id": repo_id,
                "event_type": "on_push",
                "event_key": f"push:{after_sha[:12]}",
                "commit_sha": after_sha,
            }
        )
        return out

    out["ignored_reason"] = f"unhandled_event_{evt}"
    return out


class WebhookServer:
    """Loopback-only (`127.0.0.1`) HTTP GitHub webhook receiver with HMAC-SHA256 & commit-last delivery dedupe."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 18790,
        webhook_path: str = "/webhooks/github",
        secret_provider: Callable[[], Optional[str]],
        get_repos: Callable[[], Sequence[Mapping[str, Any]]],
        get_settings: Callable[[], Mapping[str, Any]],
        get_afk_state: Callable[[], Mapping[str, Any]],
        event_queue: EventQueue,
        on_translated: Optional[Callable[[Dict[str, Any]], Any]] = None,
        state_path: Optional[Path | str] = None,
        rsi_paths: Any = None,
        logger: Any = None,
    ) -> None:
        clean_host = str(host or "127.0.0.1").strip()
        if clean_host not in _ALLOWED_LOOPBACK_HOSTS:
            raise ValueError(
                f"WebhookServer MUST bind strictly to loopback (127.0.0.1/localhost/::1); refused {host!r}"
            )
        self.host = clean_host
        self.requested_port = int(port)
        self.bound_port: Optional[int] = None
        clean_path = str(webhook_path or "/webhooks/github").strip()
        self.webhook_path = clean_path if clean_path.startswith("/") else f"/{clean_path}"
        self._secret_provider = secret_provider
        self._get_repos = get_repos
        self._get_settings = get_settings
        self._get_afk_state = get_afk_state
        self._event_queue = event_queue
        self._on_translated = on_translated
        self._state_path = state_path
        self._rsi_paths = rsi_paths
        self._logger = logger

        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._stats_lock = threading.Lock()
        self._stats: Dict[str, int] = {
            "accepted": 0,
            "duplicates": 0,
            "pings": 0,
            "rejected_auth": 0,
            "rejected_other": 0,
        }

    def _inc(self, key: str) -> None:
        with self._stats_lock:
            self._stats[key] = self._stats.get(key, 0) + 1

    @property
    def port(self) -> Optional[int]:
        return self.bound_port

    def start(self) -> int:
        if self._httpd is not None and self.bound_port is not None:
            return self.bound_port

        outer = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_json(self, code: int, body: Mapping[str, Any]) -> None:
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _reject_method(self) -> None:
                if self.path.split("?", 1)[0] != outer.webhook_path:
                    outer._inc("rejected_other")
                    self._send_json(404, {"ok": False, "error": "not_found"})
                    return
                outer._inc("rejected_other")
                self._send_json(405, {"ok": False, "error": "method_not_allowed"})

            def do_GET(self) -> None:
                self._reject_method()

            def do_PUT(self) -> None:
                self._reject_method()

            def do_DELETE(self) -> None:
                self._reject_method()

            def do_PATCH(self) -> None:
                self._reject_method()

            def do_POST(self) -> None:
                req_path = self.path.split("?", 1)[0]
                if req_path != outer.webhook_path:
                    outer._inc("rejected_other")
                    self._send_json(404, {"ok": False, "error": "not_found"})
                    return

                content_len_hdr = self.headers.get("Content-Length")
                try:
                    content_len = int(content_len_hdr) if content_len_hdr is not None else 0
                except ValueError:
                    outer._inc("rejected_other")
                    self._send_json(400, {"ok": False, "error": "invalid_content_length"})
                    return

                if content_len > MAX_WEBHOOK_BODY_BYTES:
                    # Drain up to 4 MiB in O(1) memory chunks so clients finish sendall and read HTTP 413 cleanly
                    to_drain = min(content_len, MAX_WEBHOOK_BODY_BYTES * 4)
                    drained = 0
                    while drained < to_drain:
                        chunk = self.rfile.read(min(65536, to_drain - drained))
                        if not chunk:
                            break
                        drained += len(chunk)
                    self.close_connection = True
                    outer._inc("rejected_other")
                    self._send_json(413, {"ok": False, "error": "payload_too_large"})
                    return

                raw_body = self.rfile.read(min(content_len, MAX_WEBHOOK_BODY_BYTES + 1)) if content_len > 0 else b""
                if len(raw_body) > MAX_WEBHOOK_BODY_BYTES:
                    outer._inc("rejected_other")
                    self._send_json(413, {"ok": False, "error": "payload_too_large"})
                    return

                sig_hdr = self.headers.get("X-Hub-Signature-256")
                if not sig_hdr or not sig_hdr.strip():
                    outer._inc("rejected_auth")
                    self._send_json(401, {"ok": False, "error": "missing_signature"})
                    return

                secret = outer._secret_provider()
                sig_check = verify_webhook_signature(raw_body, sig_hdr, secret)
                if not sig_check["valid"]:
                    outer._inc("rejected_auth")
                    self._send_json(403, {"ok": False, "error": sig_check["reason"] or "invalid_signature"})
                    return

                event_name = str(self.headers.get("X-GitHub-Event") or "").strip().lower()
                delivery_id = str(self.headers.get("X-GitHub-Delivery") or "").strip()

                if event_name == "ping":
                    outer._inc("pings")
                    self._send_json(200, {"ok": True, "event": "ping"})
                    return

                if delivery_id and outer._event_queue.is_duplicate_delivery(delivery_id):
                    outer._inc("duplicates")
                    self._send_json(200, {"ok": True, "duplicate": True, "delivery_id": delivery_id})
                    return

                try:
                    parsed = json.loads(raw_body.decode("utf-8")) if raw_body else {}
                except (UnicodeDecodeError, json.JSONDecodeError):
                    outer._inc("rejected_other")
                    self._send_json(400, {"ok": False, "error": "invalid_json"})
                    return

                translated = translate_github_webhook_payload(
                    event_name=event_name,
                    delivery_id=delivery_id,
                    payload=parsed,
                    repos=outer._get_repos(),
                    settings=outer._get_settings(),
                    afk_state=outer._get_afk_state(),
                )

                # Durably enqueue/dispatch actions BEFORE committing delivery_id!
                enqueued_count = 0
                for q_ev in translated["queue_events"]:
                    outer._event_queue.enqueue(q_ev)
                    enqueued_count += 1

                for rsi_ev in translated["rsi_events"]:
                    try:
                        record_human_feedback_event(rsi_ev, paths=outer._rsi_paths)
                    except Exception:
                        pass

                if callable(outer._on_translated):
                    try:
                        outer._on_translated(translated)
                    except Exception as exc:
                        if outer._logger is not None and hasattr(outer._logger, "warn"):
                            outer._logger.warn(f"[webhook] on_translated hook warning: {redact_text(str(exc))}")

                # Commit-last delivery idempotency guarantee!
                if delivery_id:
                    outer._event_queue.mark_delivery_seen(delivery_id)

                outer._inc("accepted")
                self._send_json(
                    202,
                    {
                        "ok": True,
                        "accepted": True,
                        "event": event_name,
                        "delivery_id": delivery_id or None,
                        "enqueued": enqueued_count,
                        "ignored_reason": translated["ignored_reason"],
                    },
                )

        class _ReuseThreadingServer(ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        self._httpd = _ReuseThreadingServer((self.host, self.requested_port), _Handler)
        self.bound_port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            kwargs={"poll_interval": 0.1},
            name="platodoom-afk-webhook-server",
            daemon=True,
        )
        self._thread.start()
        return self.bound_port

    def stop(self, timeout_sec: float = 5.0) -> None:
        httpd = self._httpd
        t = self._thread
        self._httpd = None
        self._thread = None
        if httpd is not None:
            try:
                httpd.shutdown()
            except Exception:
                pass
            try:
                httpd.server_close()
            except Exception:
                pass
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=timeout_sec)

    def get_stats(self) -> Dict[str, Any]:
        with self._stats_lock:
            snap = dict(self._stats)
        return {
            "running": self._httpd is not None,
            "host": self.host,
            "port": self.bound_port,
            "webhook_path": self.webhook_path,
            **snap,
        }


def _is_factory_managed_hook(
    hook: Mapping[str, Any],
    *,
    webhook_url: str,
    webhook_path: str,
    zone_domain: Optional[str] = None,
) -> bool:
    cfg = hook.get("config") if isinstance(hook.get("config"), Mapping) else {}
    url = str(cfg.get("url") or "").strip()
    if not url:
        return False
    if url == webhook_url:
        return True
    if zone_domain:
        clean_zone = str(zone_domain).strip().lower().strip(".")
        if f".{clean_zone}{webhook_path}" in url.lower():
            return True
    return False


def sync_single_repo_webhook(
    repo: Mapping[str, Any],
    *,
    tunnel_config: Mapping[str, Any],
    webhook_secret: str,
    afk_state: Optional[Mapping[str, Any]] = None,
    state_path: Optional[Path | str] = None,
    gh_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Idempotently creates or updates the repo's GitHub webhook pointing to the factory tunnel."""
    repo_id = str(repo.get("id") or "")
    if repo.get("mode") == "paused":
        return {"repo_id": repo_id, "status": "skipped_paused"}
    github_slug = repo.get("github_slug")
    if not isinstance(github_slug, str) or not github_slug.strip():
        return {"repo_id": repo_id, "status": "skipped_no_github"}

    hostname = str(tunnel_config.get("webhook_hostname") or "").strip().lower()
    if not hostname:
        return {"repo_id": repo_id, "status": "skipped_unconfigured_tunnel"}
    wh_path = str(tunnel_config.get("webhook_path") or "/webhooks/github").strip()
    if not wh_path.startswith("/"):
        wh_path = f"/{wh_path}"
    webhook_url = f"https://{hostname}{wh_path}"
    zone_domain = tunnel_config.get("zone_domain")
    secret_fp = compute_secret_fingerprint(webhook_secret)

    hooks = list_repo_webhooks(github_slug, gh_bin=gh_bin)
    managed = [
        h
        for h in hooks
        if isinstance(h, Mapping)
        and _is_factory_managed_hook(
            h, webhook_url=webhook_url, webhook_path=wh_path, zone_domain=zone_domain
        )
    ]

    prev_fp = ((afk_state or {}).get("webhook_secret_fp_by_repo") or {}).get(repo_id)
    desired_events = sorted(MANAGED_WEBHOOK_EVENTS)

    if managed:
        primary = managed[0]
        hook_id = primary.get("id")
        cur_url = str((primary.get("config") or {}).get("url") or "")
        cur_events = sorted(str(e) for e in (primary.get("events") or []))
        active = bool(primary.get("active"))
        needs_update = (
            cur_url != webhook_url
            or cur_events != desired_events
            or not active
            or prev_fp != secret_fp
        )
        if needs_update and hook_id is not None:
            update_repo_webhook(
                github_slug,
                hook_id,
                webhook_url=webhook_url,
                secret=webhook_secret,
                events=desired_events,
                gh_bin=gh_bin,
            )
            status = "updated"
        else:
            status = "unchanged"
        for extra in managed[1:]:
            if extra.get("id") is not None:
                try:
                    delete_repo_webhook(github_slug, extra["id"], gh_bin=gh_bin)
                except Exception:
                    pass
    else:
        created = create_repo_webhook(
            github_slug,
            webhook_url=webhook_url,
            secret=webhook_secret,
            events=desired_events,
            gh_bin=gh_bin,
        )
        hook_id = created.get("id")
        status = "created"

    update_afk_state(
        lambda d: d["webhook_secret_fp_by_repo"].__setitem__(repo_id, secret_fp),
        state_path=state_path,
    )
    return {
        "repo_id": repo_id,
        "github_slug": github_slug,
        "status": status,
        "hook_id": hook_id,
        "webhook_url": webhook_url,
    }


def sync_repo_webhooks(
    repos: Sequence[Mapping[str, Any]],
    *,
    tunnel_config: Mapping[str, Any],
    webhook_secret: str,
    afk_state: Optional[Mapping[str, Any]] = None,
    state_path: Optional[Path | str] = None,
    gh_bin: Optional[str] = None,
    max_workers: int = 4,
) -> List[Dict[str, Any]]:
    """Concurrently syncs GitHub webhooks across non-paused repos with `github_slug` (`<= 4` workers)."""
    eligible = [r for r in (repos or ()) if isinstance(r, Mapping)]
    if not eligible:
        return []

    def _run_one(repo: Mapping[str, Any]) -> Dict[str, Any]:
        try:
            return sync_single_repo_webhook(
                repo,
                tunnel_config=tunnel_config,
                webhook_secret=webhook_secret,
                afk_state=afk_state,
                state_path=state_path,
                gh_bin=gh_bin,
            )
        except Exception as exc:
            return {
                "repo_id": str(repo.get("id") or ""),
                "status": "error",
                "error": redact_text(str(exc)),
            }

    with ThreadPoolExecutor(max_workers=max(1, min(4, int(max_workers)))) as pool:
        return list(pool.map(_run_one, eligible))
