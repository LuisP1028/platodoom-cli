"""Batched GitHub Issues & AFK Pull Request trigger scanner (1 GraphQL query across repos)."""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from platodoom.afk.git_gh import run_graphql_batch_query

AFK_BOT_COMMENT_MARKER = "<!-- AFK_FACTORY_BOT -->"

_SLUG_RE = re.compile(r"^([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)$")
_BOT_MARKER_RE = re.compile(
    r"(?:<!--\s*(?:AFK_FACTORY_BOT|AFK_BOT(?::[^>]*)?|afk-managed)\s*-->|"
    r"^\s*#{2,3}\s+AFK\s+(?:Blocked|Branch Sync Blocked|Task Escalated|Cumulative Integration PR)\b|"
    r"^\s*###\s+Turn\s+`[^`]+`\s+[—-])",
    re.IGNORECASE | re.MULTILINE,
)
_PROPOSAL_APPROVAL_RE = re.compile(
    r"(?:^|\s)(?:/approve\b|\bapproved\b|\bapprove this\b|\bgo ahead\b|\blgtm\b|\bship it\b|\brun afk\b)",
    re.IGNORECASE,
)
_SLASH_RSI_RE = re.compile(r"(?:^|\s)/rsi(?:\s|$)", re.IGNORECASE)
_PURE_SLASH_RSI_RE = re.compile(r"^\s*/rsi(?:\s+[^\n]*)?\s*$", re.IGNORECASE)


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso_ms(raw: Any) -> Optional[float]:
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return _dt.datetime.fromisoformat(s).timestamp() * 1000.0
    except ValueError:
        return None


def is_afk_automated_comment(body: Any) -> bool:
    return isinstance(body, str) and bool(_BOT_MARKER_RE.search(body))


def is_approval_comment(body: Any) -> bool:
    return isinstance(body, str) and not is_afk_automated_comment(body) and bool(
        _PROPOSAL_APPROVAL_RE.search(body)
    )


def is_rsi_trigger_comment(body: Any) -> bool:
    return isinstance(body, str) and not is_afk_automated_comment(body) and bool(
        _SLASH_RSI_RE.search(body)
    )


def _parse_slug(slug: Any) -> Tuple[str, str]:
    m = _SLUG_RE.match(str(slug or "").strip())
    if not m:
        raise ValueError(f"Invalid github_slug {slug!r} (expected 'owner/repo')")
    return m.group(1), m.group(2)


def build_batch_github_graphql_query(
    eligible_repos: Sequence[Mapping[str, Any]],
) -> Tuple[str, Dict[str, str]]:
    """Constructs ONE typed-variable GraphQL query across repos that have `github_slug`."""
    var_decls: List[str] = []
    repo_blocks: List[str] = []
    variables: Dict[str, str] = {}

    for idx, repo in enumerate(eligible_repos):
        slug = repo.get("github_slug")
        if not slug:
            continue
        owner, name = _parse_slug(slug)
        alias = f"r{idx}"
        var_decls.extend([f"$owner_{idx}: String!", f"$name_{idx}: String!", f"$head_{idx}: String!"])
        variables[f"owner_{idx}"] = owner
        variables[f"name_{idx}"] = name
        variables[f"head_{idx}"] = str(repo.get("afk_branch") or "afk")

        repo_blocks.append(
            f"""
  {alias}: repository(owner: $owner_{idx}, name: $name_{idx}) {{
    nameWithOwner
    issues(states: OPEN, first: 30, orderBy: {{ field: UPDATED_AT, direction: DESC }}) {{
      nodes {{
        number
        title
        url
        createdAt
        updatedAt
        author {{ login }}
        labels(first: 20) {{ nodes {{ name }} }}
        comments(last: 10) {{
          nodes {{ id body createdAt url author {{ login }} }}
        }}
      }}
    }}
    pullRequests(headRefName: $head_{idx}, states: [OPEN, CLOSED, MERGED], first: 5, orderBy: {{ field: UPDATED_AT, direction: DESC }}) {{
      nodes {{
        number
        title
        url
        state
        isDraft
        reviewDecision
        headRefName
        baseRefName
        headRefOid
        createdAt
        updatedAt
        closedAt
        mergedAt
        author {{ login }}
        labels(first: 20) {{ nodes {{ name }} }}
        reviews(last: 15) {{
          nodes {{ id state body submittedAt url author {{ login }} }}
        }}
        comments(last: 15) {{
          nodes {{ id body createdAt url author {{ login }} }}
        }}
        reviewThreads(last: 15) {{
          nodes {{
            id
            isResolved
            path
            line
            comments(last: 5) {{
              nodes {{ id body createdAt url author {{ login }} }}
            }}
          }}
        }}
      }}
    }}
  }}"""
        )

    query = f"query AfkBatchScan({', '.join(var_decls)}) {{\n" + "\n".join(repo_blocks) + "\n}"
    return query, variables


def _latest_human_comment(comments: Sequence[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
    latest: Optional[Mapping[str, Any]] = None
    latest_ms = float("-inf")
    for c in comments:
        if not isinstance(c, Mapping) or is_afk_automated_comment(c.get("body")):
            continue
        ms = _parse_iso_ms(c.get("createdAt"))
        if ms is not None and ms >= latest_ms:
            latest_ms = ms
            latest = c
    return latest


def parse_batch_github_graphql_response(
    eligible_repos: Sequence[Mapping[str, Any]],
    data: Mapping[str, Any],
    settings: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_iso: Optional[str] = None,
) -> Dict[str, Any]:
    """Pure parser translating batched GraphQL response data into canonical signals & events."""
    gh_cfg = settings.get("github") if isinstance(settings.get("github"), Mapping) else {}
    proposal_label = str(gh_cfg.get("proposal_label") or "agent-proposal")
    approval_label = str(gh_cfg.get("approval_label") or "afk-approved")
    blocked_label = str(gh_cfg.get("blocked_label") or "blocked-needs-human")
    now = now_iso or _utc_now_iso()

    signals: List[Dict[str, Any]] = []
    pr_lifecycle_events: List[Dict[str, Any]] = []
    human_feedback_events: List[Dict[str, Any]] = []
    blocked_auto_unblocked: List[Dict[str, Any]] = []
    open_issue_numbers_by_repo: Dict[str, Set[int]] = {}
    task_attempts = state.get("task_attempts") if isinstance(state.get("task_attempts"), Mapping) else {}
    handled_pr_events = (
        state.get("handled_pr_events_by_repo")
        if isinstance(state.get("handled_pr_events_by_repo"), Mapping)
        else {}
    )

    for idx, repo in enumerate(eligible_repos):
        repo_id = str(repo.get("id") or "")
        repo_node = data.get(f"r{idx}")
        if not isinstance(repo_node, Mapping):
            continue

        issues = ((repo_node.get("issues") or {}).get("nodes") or []) if isinstance(repo_node.get("issues"), Mapping) else []
        open_nums: Set[int] = set()
        for issue in issues:
            if isinstance(issue, Mapping) and isinstance(issue.get("number"), int):
                open_nums.add(int(issue["number"]))
        open_issue_numbers_by_repo[repo_id] = open_nums

        for issue in issues:
            if not isinstance(issue, Mapping) or not isinstance(issue.get("number"), int):
                continue
            num = int(issue["number"])
            labels = [
                str(lbl.get("name") or "").strip()
                for lbl in ((issue.get("labels") or {}).get("nodes") or [])
                if isinstance(lbl, Mapping) and str(lbl.get("name") or "").strip()
            ]
            label_set = set(labels)
            comments = [
                c
                for c in ((issue.get("comments") or {}).get("nodes") or [])
                if isinstance(c, Mapping)
            ]
            human_comments = [c for c in comments if not is_afk_automated_comment(c.get("body"))]
            latest_human = _latest_human_comment(human_comments)

            is_proposal = proposal_label in label_set
            approved_proposal = False
            if is_proposal:
                has_approval_lbl = approval_label in label_set
                has_approval_cmt = any(is_approval_comment(c.get("body")) for c in human_comments)
                if not has_approval_lbl and not has_approval_cmt:
                    continue
                approved_proposal = True

            task_key = f"gh-issue:{repo_id}:#{num}"
            attempt = task_attempts.get(task_key) if isinstance(task_attempts, Mapping) else None
            is_locally_blocked = isinstance(attempt, Mapping) and attempt.get("status") in (
                "blocked",
                "blocked-needs-human",
            )
            is_already_handled = isinstance(attempt, Mapping) and attempt.get("status") in (
                "passed",
                "ignored",
                "skipped",
            )
            has_blocked_lbl = blocked_label in label_set

            if is_already_handled and not has_blocked_lbl:
                handled_ms = _parse_iso_ms(attempt.get("updated_at")) if isinstance(attempt, Mapping) else None
                latest_ms = _parse_iso_ms(latest_human.get("createdAt")) if latest_human else None
                if not (latest_human and latest_human.get("id") and handled_ms and latest_ms and latest_ms > handled_ms):
                    continue

            if has_blocked_lbl or is_locally_blocked:
                blocked_ms = _parse_iso_ms(attempt.get("blocked_at")) if isinstance(attempt, Mapping) else None
                latest_ms = _parse_iso_ms(latest_human.get("createdAt")) if latest_human else None
                label_removed = is_locally_blocked and not has_blocked_lbl
                newer_reply = bool(
                    latest_human
                    and latest_human.get("id")
                    and latest_human.get("id") != (attempt.get("unblock_comment_id") if isinstance(attempt, Mapping) else None)
                    and (blocked_ms is None or (latest_ms is not None and latest_ms > blocked_ms))
                )
                if label_removed or newer_reply:
                    blocked_auto_unblocked.append(
                        {
                            "task_key": task_key,
                            "repo_id": repo_id,
                            "issue_number": num,
                            "comment_id": latest_human.get("id") if latest_human else None,
                            "human_answer": str(latest_human.get("body") or "").strip() if latest_human else None,
                        }
                    )
                else:
                    continue

            signals.append(
                {
                    "signal_id": task_key,
                    "repo_id": repo_id,
                    "source_type": "github-issue",
                    "priority_tier": 1,
                    "priority_subrank": 4,
                    "summary": f"GitHub Issue #{num}: {str(issue.get('title') or '').strip()}",
                    "raw_evidence_paths": [],
                    "metadata": {
                        "issue_number": num,
                        "title": str(issue.get("title") or "").strip(),
                        "url": issue.get("url"),
                        "labels": labels,
                        "approved_proposal": approved_proposal,
                        "latest_human_comment": latest_human.get("body") if latest_human else None,
                    },
                    "discovered_at": now,
                }
            )

        # 2. AFK Pull Requests -> PR feedback, lifecycle & RSI signals
        prs = ((repo_node.get("pullRequests") or {}).get("nodes") or []) if isinstance(repo_node.get("pullRequests"), Mapping) else []
        seen_repo_pr_events = set(handled_pr_events.get(repo_id) or [])
        for pr in prs:
            if not isinstance(pr, Mapping) or not isinstance(pr.get("number"), int):
                continue
            pr_num = int(pr["number"])
            pr_state = str(pr.get("state") or "").upper()
            pr_url = pr.get("url")
            head_oid = pr.get("headRefOid")

            if pr_state in ("MERGED", "CLOSED"):
                ev_id = f"pr-{pr_state.lower()}:{pr_num}:{pr.get('mergedAt') or pr.get('closedAt') or ''}"
                if ev_id not in seen_repo_pr_events:
                    pr_lifecycle_events.append(
                        {
                            "event_id": ev_id,
                            "repo_id": repo_id,
                            "pr_number": pr_num,
                            "state": pr_state.lower(),
                            "merged": pr_state == "MERGED",
                            "pr_url": pr_url,
                            "head_sha": head_oid,
                        }
                    )
                    if pr_state == "CLOSED":
                        human_feedback_events.append(
                            {
                                "event_id": ev_id,
                                "source": "pr_closed_unmerged",
                                "repo_id": repo_id,
                                "pr_number": pr_num,
                                "pr_url": pr_url,
                                "head_sha": head_oid,
                                "note": f"PR #{pr_num} closed without merge",
                                "created_at": pr.get("closedAt") or now,
                            }
                        )
                continue

            # Open PR reviews
            reviews = [r for r in ((pr.get("reviews") or {}).get("nodes") or []) if isinstance(r, Mapping)]
            for rev in reviews:
                rev_id = str(rev.get("id") or "")
                rev_state = str(rev.get("state") or "").upper()
                rev_body = str(rev.get("body") or "").strip()
                if not rev_id or is_afk_automated_comment(rev_body):
                    continue
                if rev_state == "CHANGES_REQUESTED":
                    sig_id = f"pr-feedback:{repo_id}:#{pr_num}:{rev_id}"
                    if rev_id not in seen_repo_pr_events:
                        signals.append(
                            {
                                "signal_id": sig_id,
                                "repo_id": repo_id,
                                "source_type": "pr-feedback",
                                "priority_tier": 1,
                                "priority_subrank": 2,
                                "summary": f"PR #{pr_num} CHANGES_REQUESTED: {rev_body[:160]}",
                                "raw_evidence_paths": [],
                                "metadata": {
                                    "pr_number": pr_num,
                                    "review_id": rev_id,
                                    "pr_url": pr_url,
                                    "head_sha": head_oid,
                                    "body": rev_body,
                                },
                                "discovered_at": now,
                            }
                        )
                        human_feedback_events.append(
                            {
                                "event_id": f"rev:{repo_id}:{pr_num}:{rev_id}",
                                "source": "changes_requested",
                                "repo_id": repo_id,
                                "pr_number": pr_num,
                                "pr_url": pr_url,
                                "head_sha": head_oid,
                                "note": rev_body,
                                "created_at": rev.get("submittedAt") or now,
                            }
                        )

            # Open PR issue-style comments
            pr_comments = [c for c in ((pr.get("comments") or {}).get("nodes") or []) if isinstance(c, Mapping)]
            for cmt in pr_comments:
                cid = str(cmt.get("id") or "")
                body = str(cmt.get("body") or "").strip()
                if not cid or not body or is_afk_automated_comment(body) or cid in seen_repo_pr_events:
                    continue
                if is_rsi_trigger_comment(body):
                    human_feedback_events.append(
                        {
                            "event_id": f"rsi-cmt:{repo_id}:{pr_num}:{cid}",
                            "source": "slash_rsi",
                            "repo_id": repo_id,
                            "pr_number": pr_num,
                            "pr_url": pr_url,
                            "head_sha": head_oid,
                            "note": body,
                            "created_at": cmt.get("createdAt") or now,
                        }
                    )
                if not _PURE_SLASH_RSI_RE.match(body):
                    signals.append(
                        {
                            "signal_id": f"pr-feedback:{repo_id}:#{pr_num}:{cid}",
                            "repo_id": repo_id,
                            "source_type": "pr-feedback",
                            "priority_tier": 1,
                            "priority_subrank": 2,
                            "summary": f"PR #{pr_num} comment: {body[:160]}",
                            "raw_evidence_paths": [],
                            "metadata": {
                                "pr_number": pr_num,
                                "comment_id": cid,
                                "pr_url": pr_url,
                                "head_sha": head_oid,
                                "body": body,
                            },
                            "discovered_at": now,
                        }
                    )

            # Open PR unresolved inline review threads
            threads = [
                t for t in ((pr.get("reviewThreads") or {}).get("nodes") or []) if isinstance(t, Mapping)
            ]
            for thread in threads:
                if thread.get("isResolved") is True:
                    continue
                t_comments = [
                    c for c in ((thread.get("comments") or {}).get("nodes") or []) if isinstance(c, Mapping)
                ]
                latest = _latest_human_comment(t_comments)
                if not latest or not latest.get("id"):
                    continue
                cid = str(latest["id"])
                if cid in seen_repo_pr_events:
                    continue
                body = str(latest.get("body") or "").strip()
                signals.append(
                    {
                        "signal_id": f"pr-feedback:{repo_id}:#{pr_num}:{cid}",
                        "repo_id": repo_id,
                        "source_type": "pr-feedback",
                        "priority_tier": 1,
                        "priority_subrank": 2,
                        "summary": f"PR #{pr_num} inline ({thread.get('path')}:{thread.get('line')}): {body[:140]}",
                        "raw_evidence_paths": [],
                        "metadata": {
                            "pr_number": pr_num,
                            "comment_id": cid,
                            "thread_id": thread.get("id"),
                            "path": thread.get("path"),
                            "line": thread.get("line"),
                            "pr_url": pr_url,
                            "head_sha": head_oid,
                            "body": body,
                        },
                        "discovered_at": now,
                    }
                )

    return {
        "signals": signals,
        "pr_lifecycle_events": pr_lifecycle_events,
        "human_feedback_events": human_feedback_events,
        "blocked_auto_unblocked": blocked_auto_unblocked,
        "open_github_issue_numbers_by_repo": open_issue_numbers_by_repo,
    }


def scan_github_triggers_batch(
    repos: Sequence[Mapping[str, Any]],
    settings: Mapping[str, Any],
    state: Mapping[str, Any],
    *,
    now_iso: Optional[str] = None,
    timeout_sec: float = 15.0,
    gh_bin: Optional[str] = None,
) -> Dict[str, Any]:
    """Scans all `active` + `maintenance` repos with `github_slug != None` in ONE GraphQL call."""
    eligible = [
        r
        for r in (repos or ())
        if isinstance(r, Mapping)
        and r.get("mode") in ("active", "maintenance")
        and isinstance(r.get("github_slug"), str)
        and str(r.get("github_slug")).strip()
    ]
    if not eligible:
        return {
            "signals": [],
            "pr_lifecycle_events": [],
            "human_feedback_events": [],
            "blocked_auto_unblocked": [],
            "open_github_issue_numbers_by_repo": {},
            "graphql_repo_count": 0,
            "errors": [],
        }

    query, variables = build_batch_github_graphql_query(eligible)
    raw_resp = run_graphql_batch_query(query, variables, gh_bin=gh_bin, timeout_sec=timeout_sec)
    data = raw_resp.get("data") if isinstance(raw_resp.get("data"), Mapping) else {}
    errors = raw_resp.get("errors") if isinstance(raw_resp.get("errors"), list) else []

    parsed = parse_batch_github_graphql_response(
        eligible,
        data,
        settings,
        state,
        now_iso=now_iso,
    )
    parsed["graphql_repo_count"] = len(eligible)
    parsed["errors"] = errors
    return parsed
