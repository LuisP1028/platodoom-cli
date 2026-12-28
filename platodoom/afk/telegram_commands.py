"""Complete 9-tier owner-only Telegram intent parser, command router, and `TelegramRuntimeHooks`."""

from __future__ import annotations

import datetime as _dt
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from platodoom.afk.config_schema import (
    SchemaValidationError,
    resolve_effective_max_agents,
    update_enrolled_repo,
    upsert_settings_providers_config,
    upsert_settings_satisfaction_loop_config,
)
from platodoom.afk.event_queue import EVENT_PRIORITIES, EventQueue
from platodoom.afk.git_gh import list_authenticated_github_repos
from platodoom.afk.paths import (
    AFK_MAX_AGENTS_LIMIT,
    VALID_FAILOVER_POLICIES,
    VALID_PROVIDER_MODES,
    resolve_afk_paths,
)
from platodoom.afk.project_bootstrap import (
    ProjectBootstrapError,
    create_and_bootstrap_project_from_telegram,
    enroll_existing_github_repo_from_telegram,
)
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    extract_platodoom_alias,
    is_valid_platodoom_alias_syntax,
    resolve_effective_provider_config,
    validate_platodoom_targets_against_catalog,
)
from platodoom.afk.state import set_factory_paused_state
from platodoom.afk.suggestions import (
    approve_suggestion,
    dismiss_suggestion,
    get_open_suggestions,
    load_suggestions_store,
    match_inbound_reply_to_suggestion,
)
from platodoom.afk.llm_runner import release_shared_colab_endpoint_managers
from platodoom.afk.tools.redact import redact_text
from platodoom.rsi.config import resolve_rsi_paths
from platodoom.rsi.state import (
    clear_provider_cooldown,
    get_all_provider_outages,
    record_human_feedback_event,
    reset_cold_boot_circuit_breaker,
)

_BOT_OPT = r"(?:@[a-z0-9_]+)?"
_HELP_RE = re.compile(rf"^(?:/(?:help|start){_BOT_OPT}|help)\s*$", re.IGNORECASE)
_REPOS_RE = re.compile(rf"^/?repos{_BOT_OPT}(?:\s+([\s\S]+))?\s*$", re.IGNORECASE)
_AGENTS_RE = re.compile(rf"^/agents{_BOT_OPT}(?:\s+([\s\S]+))?\s*$", re.IGNORECASE)
_PROVIDER_RE = re.compile(rf"^/provider{_BOT_OPT}(?:\s+([\s\S]+))?\s*$", re.IGNORECASE)
_STATUS_RE = re.compile(rf"^(?:/?(?:status|list|questions){_BOT_OPT})\s*$", re.IGNORECASE)
_PAUSE_RE = re.compile(rf"^/?pause{_BOT_OPT}\s*$", re.IGNORECASE)
_RESUME_RE = re.compile(rf"^/?resume{_BOT_OPT}\s*$", re.IGNORECASE)
_RSI_RE = re.compile(rf"^/rsi{_BOT_OPT}(?:\s+([\s\S]+))?\s*$", re.IGNORECASE)

_SLASH_NEW_BARE_RE = re.compile(rf"^/new{_BOT_OPT}\s*$", re.IGNORECASE)
_SLASH_NEW_BODY_RE = re.compile(rf"^/new{_BOT_OPT}\s+([\s\S]+)$", re.IGNORECASE)
_NEW_PROJECT_RE = re.compile(
    r"^new\s+project(?:\s+((?:--|[\u2013\u2014])agents(?=[\s=:]|$)[^:]*))?\s*:\s*([\s\S]*)$",
    re.IGNORECASE,
)
_SLASH_TASK_BARE_RE = re.compile(rf"^/task{_BOT_OPT}\s*$", re.IGNORECASE)
_SLASH_TASK_BODY_RE = re.compile(rf"^/task{_BOT_OPT}\s+([\s\S]+)$", re.IGNORECASE)
_SLASH_ENROLL_BARE_RE = re.compile(rf"^/(?:add|enroll|clone|import){_BOT_OPT}\s*$", re.IGNORECASE)
_SLASH_ENROLL_BODY_RE = re.compile(rf"^/(?:add|enroll|clone|import){_BOT_OPT}\s+([\s\S]+)$", re.IGNORECASE)

_REPO_FLAG_COLON_RE = re.compile(
    r"^([a-z0-9][a-z0-9._/-]{0,100})\s+((?:--|[\u2013\u2014])agents(?=[\s=:]|$)[^:]*)\s*:\s*([\s\S]*)$",
    re.IGNORECASE,
)
_REPO_COLON_RE = re.compile(r"^([a-z0-9][a-z0-9._/-]{0,100})\s*:\s*([\s\S]+)$", re.IGNORECASE)
_INLINE_AGENTS_PREFIX_RE = re.compile(r"^(?:--|[\u2013\u2014])agents(?=[\s=:]|$)", re.IGNORECASE)
_INLINE_AGENTS_LEADING_RE = re.compile(
    r"^(?:--|[\u2013\u2014])agents(?:\s*=\s*([^\s:]*)|\s+([^\s:]+)|(?=[:\s]|$))([\s\S]*)$",
    re.IGNORECASE,
)
_NAMED_FLAG_COLON_RE = re.compile(
    r"^([a-z0-9][a-z0-9._-]{0,40})\s+((?:--|[\u2013\u2014])agents(?=[\s=:]|$)[^:]*)\s*:\s*([\s\S]*)$",
    re.IGNORECASE,
)
_NAMED_FLAG_SPACE_RE = re.compile(
    r"^([a-z0-9][a-z0-9._-]{0,40})\s+((?:--|[\u2013\u2014])agents(?=[\s=:]|$)[\s\S]*)$",
    re.IGNORECASE,
)
_EXPLICIT_NAME_COLON_RE = re.compile(r"^([a-z0-9][a-z0-9._-]{0,40})\s*:\s*([\s\S]+)$", re.IGNORECASE)
_SINGLE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,40}$", re.IGNORECASE)
_TASK_REPO_SPLIT_RE = re.compile(r"^([a-z0-9][a-z0-9._/-]{0,100})(?:\s*:\s*([\s\S]*)|\s+([\s\S]*)|())$", re.IGNORECASE)

_SUGGESTION_ID_RE = re.compile(r"\b(S-\d+)\b", re.IGNORECASE)
_QUESTION_ID_RE = re.compile(r"\b(Q-\d+)\b", re.IGNORECASE)
_APPROVE_VERB_RE = re.compile(r"^(?:/?approve|yes|go\s+ahead|build(?:\s+it)?|lgtm)\b(?:\s*[:\-\u2014]?\s*([\s\S]*))?$", re.IGNORECASE)
_DISMISS_VERB_RE = re.compile(r"^(?:/?dismiss|mute|ignore|no|reject|close)\b(?:\s*[:\-\u2014]?\s*([\s\S]*))?$", re.IGNORECASE)

_CLEAR_KEYWORDS = frozenset({"off", "clear", "reset", "none", "default", "unlimited"})
_PROVIDER_CLEAR_KEYWORDS = frozenset({"off", "clear", "reset", "none", "default"})
_GLOBAL_KEYWORDS = frozenset({"global", "default"})
_ON_KEYWORDS = frozenset({"on", "true", "yes", "enable", "enabled", "1"})
_OFF_KEYWORDS = frozenset({"off", "false", "no", "disable", "disabled", "0"})


@dataclass
class TelegramRuntimeHooks:
    """Clean Part 2 daemon integration callbacks (all optional for standalone disk fallback)."""

    get_repos: Optional[Callable[[], Sequence[Mapping[str, Any]]]] = None
    get_settings: Optional[Callable[[], Mapping[str, Any]]] = None
    refresh_configs: Optional[Callable[[], Any]] = None
    refresh_repos: Optional[Callable[[], Any]] = None
    refresh_settings: Optional[Callable[[], Any]] = None
    get_daemon_status: Optional[Callable[[], Mapping[str, Any]]] = None
    get_quota_summary: Optional[Callable[[], Mapping[str, Any]]] = None
    get_tunnel_config: Optional[Callable[[], Mapping[str, Any]]] = None
    get_webhook_secret: Optional[Callable[[], Optional[str]]] = None
    is_paused: Optional[Callable[[], bool]] = None
    get_active_turn: Optional[Callable[[], Optional[Mapping[str, Any]]]] = None
    on_pause_changed: Optional[Callable[[bool], Any]] = None
    on_resume: Optional[Callable[[], Any]] = None
    on_rsi_requested: Optional[Callable[[Dict[str, Any]], Any]] = None
    on_question_unblocked: Optional[Callable[[Dict[str, Any]], Any]] = None
    on_webhook_synced: Optional[Callable[[Dict[str, Any]], Any]] = None
    event_queue: Optional[EventQueue] = None
    local_watchers: Any = None


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _levenshtein(a: str, b: str) -> int:
    s, t = a.lower(), b.lower()
    if s == t:
        return 0
    if not s:
        return len(t)
    if not t:
        return len(s)
    prev = list(range(len(t) + 1))
    for i, sc in enumerate(s, start=1):
        curr = [i] + [0] * len(t)
        for j, tc in enumerate(t, start=1):
            cost = 0 if sc == tc else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def find_closest_repo_ids(
    candidate: str,
    repos: Sequence[Mapping[str, Any]] = (),
    max_results: int = 3,
) -> List[str]:
    clean = str(candidate or "").strip().lower()
    ids = [str(r.get("id") or "").strip() for r in (repos or ()) if isinstance(r, Mapping) and r.get("id")]
    if not clean or not ids:
        return []
    ranked = sorted(
        ids,
        key=lambda rid: (
            0 if (clean in rid.lower() or rid.lower() in clean) else 1,
            _levenshtein(clean, rid),
            rid.lower(),
        ),
    )
    return ranked[: max(1, int(max_results))]


def find_enrolled_repo_by_ref(
    ref: str,
    repos: Sequence[Mapping[str, Any]] = (),
) -> Optional[Dict[str, Any]]:
    clean = str(ref or "").strip().lower()
    if not clean:
        return None
    for r in repos or ():
        if isinstance(r, Mapping) and str(r.get("id") or "").strip().lower() == clean:
            return dict(r)
    for r in repos or ():
        if not isinstance(r, Mapping):
            continue
        slug = str(r.get("github_slug") or "").strip().lower()
        gh_name = slug.split("/")[-1] if "/" in slug else slug
        if (slug and slug == clean) or (gh_name and gh_name == clean):
            return dict(r)
    return None


def format_telegram_help_reply(repos: Sequence[Mapping[str, Any]] = ()) -> str:
    active_repo = next(
        (r for r in (repos or ()) if isinstance(r, Mapping) and r.get("mode") in ("active", "maintenance")),
        None,
    )
    example_repo = str(active_repo["id"]) if active_repo and active_repo.get("id") else "demo-app"
    return "\n".join(
        [
            "PlatoDoom AFK Factory — How to Use Telegram",
            "Type plain English commands anytime:",
            "",
            "1. Start a new project from scratch:",
            "   new project: minimalist expense tracker with dark mode",
            f"   /new {example_repo} --agents 4: minimalist CLI productivity tool",
            "",
            "2. View & add GitHub repositories:",
            "   /repos — enrolled repos + paginated GitHub list",
            "   /repos 2 | /repos all | /repos <keyword>",
            "   /add <github-repo> [--agents N] [--cli|--gui] — clone & enroll an existing GitHub repo",
            "",
            f"3. Queue a task on any enrolled OR existing GitHub repo (optional --agents <1..{AFK_MAX_AGENTS_LIMIT}|off>):",
            f"   {example_repo}: add unit tests and tighten validation",
            f"   /task {example_repo} --agents 4 add unit tests",
            "",
            "4. Control factory, agent caps & LLM providers:",
            "   /status | status | /questions — view live status & open Q-NNN / S-NNN",
            "   /pause | /resume — pause or resume autonomous work",
            f"   /agents — view caps; /agents {example_repo} 4 | off; /agents global 6 | off",
            "   /provider — view or switch provider (platodoom-colab | hybrid | agy)",
            "   /provider set platodoom-colab | model active | failover queue",
            f"   /provider repo {example_repo} platodoom-colab|agy|hybrid|off",
            "   /rsi <feedback note> — record operator feedback & queue RSI review",
            "",
            "5. Reply to Q-NNN questions or S-NNN Suggestion Cards:",
            "   Swipe-reply directly or send `Q-001: <answer>` / `S-001 approve` / `S-001 dismiss`.",
        ]
    )


def format_telegram_repos_reply(
    enrolled_repos: Sequence[Mapping[str, Any]] = (),
    github_repos: Sequence[Mapping[str, Any]] = (),
    query: str = "",
    page_size: int = 15,
    settings: Optional[Mapping[str, Any]] = None,
) -> str:
    enrolled = [dict(r) for r in (enrolled_repos or ()) if isinstance(r, Mapping)]
    gh_list = [dict(g) for g in (github_repos or ()) if isinstance(g, Mapping)]
    clean_q = str(query or "").strip()
    lower_q = clean_q.lower()

    is_all = lower_q == "all"
    page_m = re.match(r"^(?:page\s+)?(\d+)$", lower_q)
    req_page = max(1, int(page_m.group(1))) if page_m else 1
    search_term = "" if (is_all or page_m or not clean_q) else lower_q

    def _matches(texts: Sequence[Any]) -> bool:
        return not search_term or any(search_term in str(t or "").lower() for t in texts)

    enrolled_sorted = sorted(
        [r for r in enrolled if _matches([r.get("id"), r.get("github_slug"), r.get("mode")])],
        key=lambda r: (
            0 if r.get("mode") == "active" else (1 if r.get("mode") == "maintenance" else 2),
            str(r.get("id") or "").lower(),
        ),
    )

    enrolled_slugs = {str(r.get("github_slug") or "").strip().lower() for r in enrolled if r.get("github_slug")}
    enrolled_ids = {str(r.get("id") or "").strip().lower() for r in enrolled if r.get("id")}

    other_gh = [
        g
        for g in gh_list
        if str(g.get("nameWithOwner") or "").strip().lower() not in enrolled_slugs
        and str(g.get("name") or "").strip().lower() not in enrolled_ids
        and _matches([g.get("name"), g.get("nameWithOwner")])
    ]

    suffix = f' (search: "{clean_q}")' if search_term else (" (all)" if is_all else "")
    lines = [
        f"PlatoDoom AFK Factory — Repositories{suffix}",
        f"Enrolled: {len(enrolled)} | Live GitHub: {len(gh_list)}",
        "",
        "Enrolled repositories:",
    ]
    if not enrolled_sorted:
        lines.append("  (no enrolled matches)" if search_term else "  (none enrolled yet)")
    else:
        for r in enrolled_sorted:
            tags = [str(r.get("mode") or "active")]
            if not r.get("github_slug"):
                tags.append("local-only")
            eff = resolve_effective_max_agents(r, settings)
            if eff["is_capped"]:
                tags.append(f"max_agents={eff['cap']}")
            if r.get("provider"):
                tags.append(f"provider={r['provider']}")
            lines.append(f"- {r['id']} [{', '.join(tags)}]")

    if other_gh:
        eff_size = max(5, int(page_size))
        total_pages = max(1, (len(other_gh) + eff_size - 1) // eff_size)
        page = min(req_page, total_pages)
        start = 0 if (is_all or search_term) else (page - 1) * eff_size
        end = len(other_gh) if (is_all or search_term) else start + eff_size
        slice_items = other_gh[start:end]
        hdr = (
            f"Other GitHub repos ({len(other_gh)}):"
            if (is_all or search_term)
            else f"Other GitHub repos (page {page}/{total_pages}, showing {len(slice_items)}/{len(other_gh)}):"
        )
        lines.extend(["", hdr])
        for g in slice_items:
            vis = "private" if g.get("isPrivate") else "public"
            lines.append(f"- {g.get('name') or g.get('nameWithOwner')} [{vis}]")
        if not is_all and not search_term and total_pages > 1:
            nxt = page + 1 if page < total_pages else 1
            lines.append(f"More: /repos {nxt} | /repos all | /repos <keyword>")
        lines.append("Tip: send `/add <repo>` or `<repo>: <task>` to auto-clone & work on any GitHub repo.")

    return "\n".join(lines)[:4000]


def format_telegram_agents_reply(
    repos: Sequence[Mapping[str, Any]] = (),
    settings: Optional[Mapping[str, Any]] = None,
    target_repo: Optional[Mapping[str, Any]] = None,
    global_only: bool = False,
) -> str:
    enrolled = [dict(r) for r in (repos or ()) if isinstance(r, Mapping)]
    sat = (settings or {}).get("satisfaction_loop") if isinstance(settings, Mapping) else {}
    global_cap = (sat or {}).get("max_agents")
    global_lbl = f"{global_cap} (global)" if global_cap is not None else f"uncapped ({AFK_MAX_AGENTS_LIMIT})"

    if target_repo is not None:
        eff = resolve_effective_max_agents(target_repo, settings)
        return "\n".join(
            [
                f"Agent Cap — {target_repo['id']} [{target_repo.get('mode')}]",
                f"Effective max_agents: {eff['cap']} ({eff['source']})",
                f"Per-repo override: {eff['repo_cap'] if eff['repo_cap'] is not None else 'none (inherits global)'}",
                f"Global default: {global_lbl}",
            ]
        )

    lines = [f"Sandcastle Agent Caps — Global default: {global_lbl}"]
    if global_only:
        overrides = [r for r in enrolled if r.get("max_agents") is not None]
        lines.append(f"Repos with explicit overrides: {len(overrides)}/{len(enrolled)}")
        for r in overrides:
            lines.append(f"- {r['id']}: max_agents={r['max_agents']}")
        return "\n".join(lines)

    if not enrolled:
        lines.append("  (no repositories enrolled)")
    else:
        for r in enrolled:
            eff = resolve_effective_max_agents(r, settings)
            lines.append(f"- {r['id']} [{r.get('mode')}]: max_agents={eff['cap']} ({eff['source']})")
    return "\n".join(lines)[:4000]


def format_telegram_provider_reply(
    settings: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]] = (),
    *,
    live_colab_summary: Optional[Mapping[str, Any]] = None,
    provider_outages: Optional[Mapping[str, Any]] = None,
) -> str:
    eff = resolve_effective_provider_config(settings)
    lines = [
        "PlatoDoom AFK Factory — Provider Policy",
        f"Global provider: {eff['provider_mode']}",
        f"PlatoDoom model: {eff['platodoom_model']}",
        f"Failover policy: {eff['failover_policy']}",
        f"Allow cold boot: {'on' if eff['allow_cold_boot'] else 'off'}",
    ]
    if live_colab_summary is not None:
        cnt = int(live_colab_summary.get("active_session_count") or 0)
        lines.append(f"Live warm Colab sessions: {cnt}")
        for s in (live_colab_summary.get("alive_sessions") or [])[:5]:
            lines.append(
                f"  - {s.get('session_slug') or 'session'}: {s.get('model_alias')} "
                f"({s.get('gpu_tier')}, vision={'yes' if s.get('vision_capable') else 'no'})"
            )
    else:
        lines.append("Live Colab sessions: skipped (pure agy mode)")

    if provider_outages:
        lines.append("")
        lines.append("Active provider outages:")
        for pk, info in sorted(provider_outages.items()):
            if not isinstance(info, Mapping):
                continue
            code = str(info.get("reason_code") or info.get("reason") or "OUTAGE")
            waiting = list(info.get("waiting_repos") or ())
            wait_str = f" | waiting: {', '.join(waiting)}" if waiting else ""
            if info.get("circuit_breaker_tripped"):
                lines.append(
                    f"- {pk}: {code} — waiting for warm Colab session (circuit breaker open){wait_str}"
                )
            elif info.get("in_cooldown"):
                wait_s = int(round(float(info.get("wait_sec") or 0.0)))
                nxt = info.get("next_retry_at") or info.get("reset_at_iso") or "unknown"
                lines.append(f"- {pk}: {code} — next probe {nxt} (~{wait_s}s){wait_str}")
            else:
                lines.append(f"- {pk}: {code}{wait_str}")

    overrides = [
        r for r in (repos or ()) if isinstance(r, Mapping) and (r.get("provider") or r.get("platodoom_model"))
    ]
    if overrides:
        lines.append("")
        lines.append("Per-repo overrides:")
        for r in overrides:
            r_eff = resolve_effective_provider_config(settings, r)
            lines.append(
                f"- {r['id']}: provider={r_eff['provider_mode']}, model={r_eff['platodoom_model']}"
            )
    return "\n".join(lines)[:4000]


def parse_provider_command_args(raw_args: str) -> Dict[str, Any]:
    cleaned = str(raw_args or "").strip()
    if not cleaned:
        return {"action": "status"}
    tokens = cleaned.split()
    sub = tokens[0].lower()

    if sub in ("status", "show"):
        return {"action": "status"}

    if sub in ("set", "mode"):
        if len(tokens) < 2:
            return {"action": "provider_invalid", "error": "Usage: /provider set <platodoom-colab|hybrid|agy>"}
        mode = tokens[1].strip().lower()
        if mode not in VALID_PROVIDER_MODES:
            return {
                "action": "provider_invalid",
                "error": f"Invalid provider mode '{mode}'. Expected one of: {', '.join(sorted(VALID_PROVIDER_MODES))}",
            }
        return {"action": "set_mode", "mode": mode}

    if sub in VALID_PROVIDER_MODES and len(tokens) == 1:
        return {"action": "set_mode", "mode": sub}

    if sub == "model":
        if len(tokens) < 2:
            return {"action": "provider_invalid", "error": "Usage: /provider model <active|catalog-llm-alias>"}
        raw_model = tokens[1].strip()
        if not is_valid_platodoom_alias_syntax(raw_model):
            return {"action": "provider_invalid", "error": f"Invalid model syntax '{raw_model}'."}
        alias = extract_platodoom_alias(raw_model)
        return {"action": "set_model", "model": "active" if alias.lower() == "active" else alias}

    if sub == "failover":
        if len(tokens) < 2:
            return {"action": "provider_invalid", "error": "Usage: /provider failover <queue|fail-fast|fallback-agy>"}
        pol = tokens[1].strip().lower()
        if pol not in VALID_FAILOVER_POLICIES:
            return {
                "action": "provider_invalid",
                "error": f"Invalid failover policy '{pol}'. Expected: {', '.join(sorted(VALID_FAILOVER_POLICIES))}",
            }
        return {"action": "set_failover", "failover_policy": pol}

    if sub in ("cold-boot", "cold_boot", "coldboot"):
        if len(tokens) < 2:
            return {"action": "provider_invalid", "error": "Usage: /provider cold-boot <on|off>"}
        v = tokens[1].strip().lower()
        if v in _ON_KEYWORDS:
            return {"action": "set_cold_boot", "allow_cold_boot": True}
        if v in _OFF_KEYWORDS:
            return {"action": "set_cold_boot", "allow_cold_boot": False}
        return {"action": "provider_invalid", "error": f"Invalid cold-boot value '{v}'. Expected on|off."}

    if sub == "repo":
        if len(tokens) < 3:
            return {
                "action": "provider_invalid",
                "error": "Usage: /provider repo <repo-id> <platodoom-colab|hybrid|agy|off>",
            }
        repo_ref = tokens[1].strip()
        val = tokens[2].strip().lower()
        if val in _PROVIDER_CLEAR_KEYWORDS:
            return {"action": "set_repo_mode", "target_ref": repo_ref, "mode": None}
        if val not in VALID_PROVIDER_MODES:
            return {
                "action": "provider_invalid",
                "error": f"Invalid provider mode '{val}'. Expected platodoom-colab|hybrid|agy|off.",
            }
        return {"action": "set_repo_mode", "target_ref": repo_ref, "mode": val}

    if sub in ("repo-model", "repo_model"):
        if len(tokens) < 3:
            return {
                "action": "provider_invalid",
                "error": "Usage: /provider repo-model <repo-id> <active|alias|off>",
            }
        repo_ref = tokens[1].strip()
        raw_val = tokens[2].strip()
        if raw_val.lower() in _PROVIDER_CLEAR_KEYWORDS:
            return {"action": "set_repo_model", "target_ref": repo_ref, "model": None}
        if not is_valid_platodoom_alias_syntax(raw_val):
            return {"action": "provider_invalid", "error": f"Invalid model syntax '{raw_val}'."}
        alias = extract_platodoom_alias(raw_val)
        return {
            "action": "set_repo_model",
            "target_ref": repo_ref,
            "model": "active" if alias.lower() == "active" else alias,
        }

    return {
        "action": "provider_invalid",
        "error": f"Unrecognized /provider subcommand '{sub}'. Use status|set|model|failover|cold-boot|repo|repo-model.",
    }


def _parse_inline_agents_value(raw_token: str, *, allow_clear: bool = False) -> Dict[str, Any]:
    tok = str(raw_token or "").strip()
    if not tok:
        return {"ok": False, "error": f"Missing value after --agents (expected 1..{AFK_MAX_AGENTS_LIMIT})."}
    low = tok.lower()
    if low in _CLEAR_KEYWORDS:
        if allow_clear:
            return {"ok": True, "mode": "clear", "max_agents": None}
        return {"ok": False, "error": f"Invalid --agents value '{tok}': specify 1..{AFK_MAX_AGENTS_LIMIT}."}
    if tok.isdigit():
        num = int(tok)
        if 1 <= num <= AFK_MAX_AGENTS_LIMIT:
            return {"ok": True, "mode": "set", "max_agents": num}
    return {"ok": False, "error": f"Invalid --agents value '{tok}': expected integer 1..{AFK_MAX_AGENTS_LIMIT}."}


def _extract_leading_agents_flag(text: str, *, allow_clear: bool = False) -> Optional[Dict[str, Any]]:
    m = _INLINE_AGENTS_LEADING_RE.match(str(text or "").strip())
    if not m:
        return None
    raw_val = m.group(1) if m.group(1) is not None else (m.group(2) or "")
    parsed = _parse_inline_agents_value(raw_val, allow_clear=allow_clear)
    if not parsed["ok"]:
        return {"ok": False, "error": parsed["error"]}
    return {"ok": True, "mode": parsed["mode"], "max_agents": parsed["max_agents"], "rest": m.group(3) or ""}


def _parse_agents_command_args(raw_args: str) -> Dict[str, Any]:
    cleaned = str(raw_args or "").strip()
    if not cleaned:
        return {"intent": "agents", "action": "status"}
    tokens = cleaned.split()
    if len(tokens) == 1:
        t = tokens[0].strip()
        if t.lower() in _GLOBAL_KEYWORDS:
            return {"intent": "agents", "action": "show_global"}
        return {"intent": "agents", "action": "show_repo", "target_ref": t}

    target_tok, val_tok = tokens[0].strip(), tokens[1].strip()
    is_global = target_tok.lower() in _GLOBAL_KEYWORDS
    if val_tok.lower() in _CLEAR_KEYWORDS:
        return (
            {"intent": "agents", "action": "clear_global"}
            if is_global
            else {"intent": "agents", "action": "clear_repo", "target_ref": target_tok}
        )
    if val_tok.isdigit():
        num = int(val_tok)
        if 1 <= num <= AFK_MAX_AGENTS_LIMIT:
            return (
                {"intent": "agents", "action": "set_global", "max_agents": num}
                if is_global
                else {"intent": "agents", "action": "set_repo", "target_ref": target_tok, "max_agents": num}
            )
    return {
        "intent": "agents",
        "action": "invalid",
        "error": f"Invalid max_agents '{val_tok}': expected integer 1..{AFK_MAX_AGENTS_LIMIT} or off.",
    }


def _parse_new_project_body(raw_body: str, initial_max_agents: Optional[int] = None) -> Dict[str, Any]:
    body = str(raw_body or "").strip()
    max_agents = initial_max_agents
    if not body:
        return {
            "intent": "new_project_invalid",
            "error": "Please provide a project description (e.g., `/new my-app --agents 4: minimalist CLI tool`).",
        }
    if _INLINE_AGENTS_PREFIX_RE.match(body):
        ext = _extract_leading_agents_flag(body, allow_clear=False)
        if not ext or not ext["ok"]:
            return {"intent": "new_project_invalid", "error": (ext or {}).get("error", "Invalid --agents flag.")}
        max_agents = ext["max_agents"]
        body = ext["rest"].strip().lstrip(":").strip()
        if not body:
            return {"intent": "new_project_invalid", "error": "Please include a project description after --agents."}

    m_nfc = _NAMED_FLAG_COLON_RE.match(body)
    if m_nfc:
        explicit_name = m_nfc.group(1).strip()
        ext = _extract_leading_agents_flag(m_nfc.group(2).strip(), allow_clear=False)
        if not ext or not ext["ok"]:
            return {"intent": "new_project_invalid", "error": (ext or {}).get("error", "Invalid --agents flag.")}
        desc = m_nfc.group(3).strip()
        if not desc:
            return {"intent": "new_project_invalid", "error": f"Please provide a description after '{explicit_name}:'."}
        return {"intent": "new_project", "explicit_name": explicit_name, "description": desc, "max_agents": ext["max_agents"]}

    m_ec = _EXPLICIT_NAME_COLON_RE.match(body)
    if m_ec:
        explicit_name = m_ec.group(1).strip()
        desc = m_ec.group(2).strip()
        if _INLINE_AGENTS_PREFIX_RE.match(desc):
            ext = _extract_leading_agents_flag(desc, allow_clear=False)
            if not ext or not ext["ok"]:
                return {"intent": "new_project_invalid", "error": (ext or {}).get("error", "Invalid --agents flag.")}
            max_agents = ext["max_agents"]
            desc = ext["rest"].strip()
        return {"intent": "new_project", "explicit_name": explicit_name, "description": desc, "max_agents": max_agents}

    m_nfs = _NAMED_FLAG_SPACE_RE.match(body)
    if m_nfs:
        explicit_name = m_nfs.group(1).strip()
        ext = _extract_leading_agents_flag(m_nfs.group(2).strip(), allow_clear=False)
        if not ext or not ext["ok"]:
            return {"intent": "new_project_invalid", "error": (ext or {}).get("error", "Invalid --agents flag.")}
        desc = ext["rest"].strip().lstrip(":").strip()
        if not desc:
            return {"intent": "new_project_invalid", "error": "Please include a description after --agents."}
        return {"intent": "new_project", "explicit_name": explicit_name, "description": desc, "max_agents": ext["max_agents"]}

    if _SINGLE_SLUG_RE.match(body):
        return {"intent": "new_project", "explicit_name": body, "description": body, "max_agents": max_agents}
    return {"intent": "new_project", "explicit_name": None, "description": body, "max_agents": max_agents}


def _parse_slash_task_body(raw_body: str) -> Dict[str, Any]:
    body = str(raw_body or "").strip()
    agents_action: Optional[str] = None
    max_agents: Optional[int] = None

    if _INLINE_AGENTS_PREFIX_RE.match(body):
        ext = _extract_leading_agents_flag(body, allow_clear=True)
        if not ext or not ext["ok"]:
            return {"intent": "repo_task_invalid", "error": (ext or {}).get("error", "Invalid --agents flag.")}
        agents_action = ext["mode"]
        max_agents = ext["max_agents"]
        body = ext["rest"].strip()

    m = _TASK_REPO_SPLIT_RE.match(body)
    if not m:
        return {"intent": "repo_task_invalid", "error": "Usage: /task <repo> [--agents <1..18|off>] <description>"}
    repo_ref = m.group(1).strip()
    rest = (m.group(2) if m.group(2) is not None else (m.group(3) or "")).strip()

    if _INLINE_AGENTS_PREFIX_RE.match(rest):
        ext = _extract_leading_agents_flag(rest, allow_clear=True)
        if not ext or not ext["ok"]:
            return {"intent": "repo_task_invalid", "repo_ref": repo_ref, "error": (ext or {}).get("error", "Invalid --agents flag.")}
        agents_action = ext["mode"]
        max_agents = ext["max_agents"]
        rest = ext["rest"].strip().lstrip(":").strip()

    if not rest:
        return {"intent": "repo_task_invalid", "repo_ref": repo_ref, "error": f"Please include a task description for '{repo_ref}'."}

    return {
        "intent": "repo_task",
        "repo_ref": repo_ref,
        "request": rest,
        "agents_action": agents_action,
        "max_agents": max_agents,
    }


def _parse_enroll_repo_body(raw_body: str) -> Dict[str, Any]:
    """Parses `/add <repo> [--agents N] [--cli|--gui] [: <optional initial task>]`."""
    body = str(raw_body or "").strip()
    if not body:
        return {
            "intent": "enroll_repo_invalid",
            "error": "Usage: /add <github-repo> [--agents <1..18>] [--cli|--gui] [: <optional task>]",
        }

    # Optional trailing `: <task>` (avoid splitting https:// URLs)
    task_text: Optional[str] = None
    head = body
    m_url_colon = re.match(r"^(https?://[^\s:]+(?:/[^\s:]*)?)\s*(?::\s*([\s\S]+))?$", body, re.IGNORECASE)
    if m_url_colon:
        head = m_url_colon.group(1).strip()
        if m_url_colon.group(2):
            task_text = m_url_colon.group(2).strip() or None
    elif ":" in body:
        left, right = body.split(":", 1)
        if not left.strip().lower().endswith(("http", "https")):
            head = left.strip()
            task_text = right.strip() or None

    parts = head.split()
    if not parts:
        return {
            "intent": "enroll_repo_invalid",
            "error": "Usage: /add <github-repo> [--agents <1..18>] [--cli|--gui]",
        }
    repo_ref = parts[0].strip()
    max_agents: Optional[int] = None
    interface_type: Optional[str] = None
    idx = 1
    while idx < len(parts):
        tok = parts[idx].strip()
        low = tok.lower()
        if low in ("--gui", "--cli"):
            interface_type = low[2:]
            idx += 1
            continue
        if low in ("--agents", "–agents", "—agents"):
            if idx + 1 >= len(parts):
                return {"intent": "enroll_repo_invalid", "error": f"--agents requires an integer between 1 and {AFK_MAX_AGENTS_LIMIT}."}
            val_s = parts[idx + 1].strip()
            if not val_s.isdigit() or not (1 <= int(val_s) <= AFK_MAX_AGENTS_LIMIT):
                return {"intent": "enroll_repo_invalid", "error": f"Invalid --agents '{val_s}': expected 1..{AFK_MAX_AGENTS_LIMIT}."}
            max_agents = int(val_s)
            idx += 2
            continue
        if low.startswith(("--agents=", "–agents=", "—agents=")):
            val_s = tok.split("=", 1)[1].strip()
            if not val_s.isdigit() or not (1 <= int(val_s) <= AFK_MAX_AGENTS_LIMIT):
                return {"intent": "enroll_repo_invalid", "error": f"Invalid --agents '{val_s}': expected 1..{AFK_MAX_AGENTS_LIMIT}."}
            max_agents = int(val_s)
            idx += 1
            continue
        # Treat remaining unflagged text as an optional inline task description
        rem = " ".join(parts[idx:]).strip()
        if rem:
            task_text = f"{rem}: {task_text}" if task_text else rem
        break

    return {
        "intent": "enroll_repo",
        "repo_ref": repo_ref,
        "max_agents": max_agents,
        "interface_type": interface_type,
        "request": task_text,
    }


def parse_owner_telegram_intent(
    message: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]] = (),
    open_questions: Sequence[Mapping[str, Any]] = (),
    all_questions: Optional[Sequence[Mapping[str, Any]]] = None,
    open_suggestions: Sequence[Mapping[str, Any]] = (),
    all_suggestions: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Strict 9-tier owner Telegram intent parser."""
    text = str(message.get("text") or "").strip()
    if not text:
        return {"intent": "empty"}

    reply_to = message.get("reply_to_message")
    reply_mid = reply_to.get("message_id") if isinstance(reply_to, Mapping) and isinstance(reply_to.get("message_id"), int) else None

    # Tier 1: Native Telegram reply to open S-NNN Suggestion Card
    if reply_mid is not None:
        sug_match = match_inbound_reply_to_suggestion(message, open_suggestions, all_suggestions)
        if sug_match.get("matched") and sug_match.get("tier") == "native_reply":
            return {
                "intent": "suggestion_reply",
                "match": sug_match,
            }

    # Tier 2: Native Telegram reply to open Q-NNN question
    if reply_mid is not None:
        for q in open_questions or ():
            if isinstance(q, Mapping) and (
                q.get("telegram_message_id") == reply_mid
                or reply_mid in (q.get("telegram_message_ids") or ())
            ):
                return {"intent": "question_reply", "text": text, "native_question_id": q.get("id")}

    # Tier 3: Built-in control commands
    if _HELP_RE.match(text):
        return {"intent": "help"}
    if _STATUS_RE.match(text):
        return {"intent": "status"}
    if _PAUSE_RE.match(text):
        return {"intent": "pause"}
    if _RESUME_RE.match(text):
        return {"intent": "resume"}

    m_repos = _REPOS_RE.match(text)
    if m_repos:
        return {"intent": "repos", "query": (m_repos.group(1) or "").strip()}

    m_agents = _AGENTS_RE.match(text)
    if m_agents:
        return _parse_agents_command_args(m_agents.group(1) or "")

    m_prov = _PROVIDER_RE.match(text)
    if m_prov:
        parsed_p = parse_provider_command_args(m_prov.group(1) or "")
        return {"intent": "provider", **parsed_p}

    m_rsi = _RSI_RE.match(text)
    if m_rsi:
        return {"intent": "rsi", "note": (m_rsi.group(1) or "").strip()}

    # Tier 4: /new or `new project:` and /add|/enroll|/clone|/import
    if _SLASH_ENROLL_BARE_RE.match(text):
        return {
            "intent": "enroll_repo_invalid",
            "error": "Usage: /add <github-repo> [--agents <1..18>] [--cli|--gui] [: <optional task>]",
        }
    m_senroll = _SLASH_ENROLL_BODY_RE.match(text)
    if m_senroll:
        return _parse_enroll_repo_body(m_senroll.group(1))

    if _SLASH_NEW_BARE_RE.match(text):
        return {
            "intent": "new_project_invalid",
            "error": "Usage: /new <slug> [--agents <1..18>]: <description> or `new project: <description>`",
        }
    m_snew = _SLASH_NEW_BODY_RE.match(text)
    if m_snew:
        return _parse_new_project_body(m_snew.group(1))

    m_np = _NEW_PROJECT_RE.match(text)
    if m_np:
        init_cap: Optional[int] = None
        if m_np.group(1):
            ext = _extract_leading_agents_flag(m_np.group(1).strip(), allow_clear=False)
            if not ext or not ext["ok"]:
                return {"intent": "new_project_invalid", "error": (ext or {}).get("error", "Invalid --agents flag.")}
            init_cap = ext["max_agents"]
        return _parse_new_project_body(m_np.group(2), initial_max_agents=init_cap)

    # Tier 5: Explicit S-NNN
    if _SUGGESTION_ID_RE.search(text):
        sug_match = match_inbound_reply_to_suggestion(message, open_suggestions, all_suggestions)
        return {"intent": "suggestion_reply", "match": sug_match}

    # Tier 6: Explicit Q-NNN
    if _QUESTION_ID_RE.search(text):
        return {"intent": "question_reply", "text": text}

    # Tier 7: /task or `<repo> [--agents ...]: <request>`
    if _SLASH_TASK_BARE_RE.match(text):
        return {"intent": "repo_task_invalid", "error": "Usage: /task <repo> [--agents <1..18|off>] <description>"}
    m_stask = _SLASH_TASK_BODY_RE.match(text)
    if m_stask:
        return _parse_slash_task_body(m_stask.group(1))

    m_rfc = _REPO_FLAG_COLON_RE.match(text)
    if m_rfc:
        repo_ref = m_rfc.group(1).strip()
        ext = _extract_leading_agents_flag(m_rfc.group(2).strip(), allow_clear=True)
        if not ext or not ext["ok"]:
            return {"intent": "repo_task_invalid", "repo_ref": repo_ref, "error": (ext or {}).get("error", "Invalid --agents flag.")}
        req_text = m_rfc.group(3).strip()
        if not req_text:
            return {"intent": "repo_task_invalid", "repo_ref": repo_ref, "error": f"Please include a task for '{repo_ref}'."}
        return {
            "intent": "repo_task",
            "repo_ref": repo_ref,
            "request": req_text,
            "agents_action": ext["mode"],
            "max_agents": ext["max_agents"],
        }

    m_rc = _REPO_COLON_RE.match(text)
    if m_rc:
        repo_ref = m_rc.group(1).strip()
        # Do not steal Q-NNN / S-NNN / http(s) URLs
        if not re.match(r"^(?:Q-\d+|S-\d+|https?)$", repo_ref, re.IGNORECASE):
            req_text = m_rc.group(2).strip()
            agents_action = None
            max_agents = None
            if _INLINE_AGENTS_PREFIX_RE.match(req_text):
                ext = _extract_leading_agents_flag(req_text, allow_clear=True)
                if not ext or not ext["ok"]:
                    return {"intent": "repo_task_invalid", "repo_ref": repo_ref, "error": (ext or {}).get("error", "Invalid --agents flag.")}
                agents_action = ext["mode"]
                max_agents = ext["max_agents"]
                req_text = ext["rest"].strip()
            return {
                "intent": "repo_task",
                "repo_ref": repo_ref,
                "request": req_text,
                "agents_action": agents_action,
                "max_agents": max_agents,
            }

    # Tier 8: Bare approve / dismiss
    if _APPROVE_VERB_RE.match(text) or _DISMISS_VERB_RE.match(text):
        sug_match = match_inbound_reply_to_suggestion(message, open_suggestions, all_suggestions)
        if sug_match.get("matched") or sug_match.get("reason") == "ambiguous_multiple_open":
            return {"intent": "suggestion_reply", "match": sug_match}

    # Tier 9: Fallback question reply
    return {"intent": "question_reply", "text": text}


def _trigger_hooks_refresh(
    runtime_hooks: Optional[TelegramRuntimeHooks],
    *,
    settings_changed: bool = False,
    repos_changed: bool = False,
) -> None:
    if runtime_hooks is None:
        return
    if callable(runtime_hooks.refresh_configs):
        runtime_hooks.refresh_configs()
    if settings_changed and callable(runtime_hooks.refresh_settings):
        runtime_hooks.refresh_settings()
    if repos_changed and callable(runtime_hooks.refresh_repos):
        runtime_hooks.refresh_repos()


def route_authorized_telegram_message(
    *,
    message: Mapping[str, Any],
    update_id: int,
    settings: Mapping[str, Any],
    repos: Sequence[Mapping[str, Any]],
    advance_offset: Callable[[int], None],
    reply_safe: Callable[[str, Optional[int]], Any],
    question_helpers: Mapping[str, Callable[..., Any]],
    runtime_hooks: Optional[TelegramRuntimeHooks] = None,
    logger: Any = None,
    questions_path: Optional[Path | str] = None,
    suggestions_path: Optional[Path | str] = None,
    state_path: Optional[Path | str] = None,
    repos_path: Optional[Path | str] = None,
    settings_path: Optional[Path | str] = None,
    queue_path: Optional[Path | str] = None,
    rsi_paths: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Routes one authorized owner Telegram message: mutate SSOT -> refresh hooks -> advance offset."""
    paths = resolve_afk_paths(env=env)
    eff_rsi = rsi_paths if rsi_paths is not None else resolve_rsi_paths(env=env)
    msg_id = message.get("message_id") if isinstance(message.get("message_id"), int) else None
    eff_queue = (
        runtime_hooks.event_queue
        if (runtime_hooks is not None and runtime_hooks.event_queue is not None)
        else EventQueue(
            queue_path=queue_path or paths.event_queue_path,
            state_path=state_path or paths.afk_state_path,
        )
    )

    open_questions = question_helpers["get_open_questions"]()
    all_questions = question_helpers["get_all_questions"]()
    sug_store = load_suggestions_store(suggestions_path or paths.suggestions_path)
    open_sugs = get_open_suggestions(sug_store)

    parsed = parse_owner_telegram_intent(
        message,
        repos=repos,
        open_questions=open_questions,
        all_questions=all_questions,
        open_suggestions=open_sugs,
        all_suggestions=sug_store.get("suggestions") or (),
    )
    intent = parsed.get("intent")
    result: Dict[str, Any] = {
        "handled_as": intent,
        "config_updated": False,
        "provider_change": None,
        "agents_cap_change": None,
        "created_project": None,
        "enqueued_task": None,
        "suggestion_action": None,
    }

    if intent == "empty":
        advance_offset(update_id + 1)
        return result

    if intent == "help":
        reply_safe(format_telegram_help_reply(repos), msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "status":
        try:
            status_text = question_helpers["format_status"](
                settings=settings,
                repos=repos,
                runtime_hooks=runtime_hooks,
                rsi_paths=eff_rsi,
            )
        except TypeError:
            status_text = question_helpers["format_status"](
                settings=settings,
                repos=repos,
                runtime_hooks=runtime_hooks,
            )
        reply_safe(status_text, msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "pause":
        set_factory_paused_state(True, by="telegram", state_path=state_path or paths.afk_state_path)
        if runtime_hooks is not None and callable(runtime_hooks.on_pause_changed):
            runtime_hooks.on_pause_changed(True)
        reply_safe("PlatoDoom AFK Factory paused. Send /resume to continue queued work.", msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "resume":
        set_factory_paused_state(False, by="telegram", state_path=state_path or paths.afk_state_path)
        cb_res = reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=eff_rsi)
        release_shared_colab_endpoint_managers()
        if runtime_hooks is not None and callable(runtime_hooks.on_pause_changed):
            runtime_hooks.on_pause_changed(False)
        if runtime_hooks is not None and callable(runtime_hooks.on_resume):
            runtime_hooks.on_resume()
        eff_queue.notify_wake()
        result["circuit_breaker_reset"] = cb_res
        extra_notes: List[str] = []
        if cb_res.get("was_open"):
            extra_notes.append("cleared platodoom-colab cold-boot circuit breaker")
        elif cb_res.get("cleared_cooldown"):
            extra_notes.append("cleared platodoom-colab outage cooldown")
        suffix = f" ({', '.join(extra_notes)}; resuming queued work)." if extra_notes else "."
        reply_safe(f"PlatoDoom AFK Factory resumed{suffix}", msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "repos":
        gh_repos = list_authenticated_github_repos(gh_bin=paths.gh_bin)
        reply_safe(
            format_telegram_repos_reply(
                enrolled_repos=repos,
                github_repos=gh_repos,
                query=parsed.get("query") or "",
                settings=settings,
            ),
            msg_id,
        )
        advance_offset(update_id + 1)
        return result

    if intent == "rsi":
        note = str(parsed.get("note") or "").strip()
        if not note:
            reply_safe("Usage: /rsi <feedback note for the self-improvement loop>", msg_id)
            advance_offset(update_id + 1)
            return result
        ev_id = f"tg-rsi-{update_id}-{hashlib.sha256(note.encode('utf-8')).hexdigest()[:8]}"
        fb_event = {
            "event_id": ev_id,
            "source": "telegram_rsi",
            "repo_id": None,
            "note": redact_text(note),
            "telegram_message_id": msg_id,
            "created_at": _utc_now_iso(),
        }
        record_human_feedback_event(fb_event, paths=rsi_paths)
        eff_queue.enqueue(
            {
                "kind": "rsi_review",
                "dedupe_key": f"rsi-review:{ev_id}",
                "priority": EVENT_PRIORITIES["rsi_review"],
                "repo_id": None,
                "source": "telegram-rsi",
                "payload": fb_event,
            }
        )
        if runtime_hooks is not None and callable(runtime_hooks.on_rsi_requested):
            runtime_hooks.on_rsi_requested(fb_event)
        reply_safe(f"Recorded RSI feedback ({ev_id}) and queued an outer-loop RSI review.", msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "provider":
        action = parsed.get("action")
        if action == "provider_invalid":
            reply_safe(str(parsed.get("error") or "Invalid /provider command."), msg_id)
            advance_offset(update_id + 1)
            return result

        if action == "status":
            live_colab = collect_live_colab_status_summary(settings, repos, env=env)
            outages = get_all_provider_outages(only_active=True, paths=eff_rsi)
            reply_safe(
                format_telegram_provider_reply(
                    settings,
                    repos,
                    live_colab_summary=live_colab,
                    provider_outages=outages,
                ),
                msg_id,
            )
            advance_offset(update_id + 1)
            return result

        try:
            if action == "set_mode":
                updated_s = upsert_settings_providers_config(
                    {"default": parsed["mode"]},
                    settings_path=settings_path or paths.settings_path,
                    paths=paths,
                )
                cleared_note = ""
                if parsed["mode"] in ("hybrid", "agy"):
                    clr = clear_provider_cooldown(
                        "platodoom-colab",
                        clear_circuit_breaker=True,
                        paths=eff_rsi,
                    )
                    release_shared_colab_endpoint_managers()
                    if clr.get("cleared"):
                        cleared_note = " Cleared platodoom-colab outage block and resuming queued work."
                    else:
                        cleared_note = " Resuming queued work."
                _trigger_hooks_refresh(runtime_hooks, settings_changed=True)
                if parsed["mode"] in ("hybrid", "agy"):
                    eff_queue.notify_wake()
                result["config_updated"] = True
                result["provider_change"] = {"default": parsed["mode"]}
                live_colab = collect_live_colab_status_summary(updated_s, repos, env=env)
                outages = get_all_provider_outages(only_active=True, paths=eff_rsi)
                reply_safe(
                    f"Updated global provider to '{parsed['mode']}'.{cleared_note}\n\n"
                    + format_telegram_provider_reply(
                        updated_s,
                        repos,
                        live_colab_summary=live_colab,
                        provider_outages=outages,
                    ),
                    msg_id,
                )
            elif action == "set_model":
                cat_errs = validate_platodoom_targets_against_catalog(
                    [("providers.platodoom_model", parsed["model"], False)]
                )
                if cat_errs:
                    raise SchemaValidationError("Invalid model", cat_errs)
                updated_s = upsert_settings_providers_config(
                    {"platodoom_model": parsed["model"]},
                    settings_path=settings_path or paths.settings_path,
                    paths=paths,
                )
                _trigger_hooks_refresh(runtime_hooks, settings_changed=True)
                result["config_updated"] = True
                result["provider_change"] = {"platodoom_model": parsed["model"]}
                reply_safe(f"Updated global PlatoDoom model to '{parsed['model']}'.", msg_id)
            elif action == "set_failover":
                upsert_settings_providers_config(
                    {"failover_policy": parsed["failover_policy"]},
                    settings_path=settings_path or paths.settings_path,
                    paths=paths,
                )
                _trigger_hooks_refresh(runtime_hooks, settings_changed=True)
                result["config_updated"] = True
                result["provider_change"] = {"failover_policy": parsed["failover_policy"]}
                reply_safe(f"Updated provider failover policy to '{parsed['failover_policy']}'.", msg_id)
            elif action == "set_cold_boot":
                upsert_settings_providers_config(
                    {"allow_cold_boot": parsed["allow_cold_boot"]},
                    settings_path=settings_path or paths.settings_path,
                    paths=paths,
                )
                _trigger_hooks_refresh(runtime_hooks, settings_changed=True)
                result["config_updated"] = True
                result["provider_change"] = {"allow_cold_boot": parsed["allow_cold_boot"]}
                reply_safe(
                    f"Updated allow_cold_boot to '{'on' if parsed['allow_cold_boot'] else 'off'}'.",
                    msg_id,
                )
            elif action in ("set_repo_mode", "set_repo_model"):
                target = find_enrolled_repo_by_ref(parsed["target_ref"], repos)
                if target is None:
                    closest = find_closest_repo_ids(parsed["target_ref"], repos)
                    hint = f" Did you mean: {', '.join(closest)}?" if closest else ""
                    reply_safe(f"Unknown enrolled repository '{parsed['target_ref']}'.{hint}", msg_id)
                else:
                    if action == "set_repo_mode":
                        new_val = parsed["mode"]
                        update_enrolled_repo(
                            target["id"],
                            lambda d: d.__setitem__("provider", new_val) if new_val else d.pop("provider", None),
                            repos_path=repos_path or paths.repos_path,
                            paths=paths,
                        )
                        _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
                        if new_val in ("hybrid", "agy"):
                            eff_queue.notify_wake()
                        result["config_updated"] = True
                        result["provider_change"] = {"repo_id": target["id"], "provider": new_val}
                        wake_note = " Resuming queued work." if new_val in ("hybrid", "agy") else ""
                        reply_safe(
                            f"Updated provider for '{target['id']}' to '{new_val or 'inherit global'}'.{wake_note}",
                            msg_id,
                        )
                    else:
                        new_m = parsed["model"]
                        if new_m is not None:
                            cat_errs = validate_platodoom_targets_against_catalog(
                                [(f"repos.{target['id']}.platodoom_model", new_m, False)]
                            )
                            if cat_errs:
                                raise SchemaValidationError("Invalid model", cat_errs)
                        update_enrolled_repo(
                            target["id"],
                            lambda d: d.__setitem__("platodoom_model", new_m)
                            if new_m
                            else d.pop("platodoom_model", None),
                            repos_path=repos_path or paths.repos_path,
                            paths=paths,
                        )
                        _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
                        result["config_updated"] = True
                        result["provider_change"] = {"repo_id": target["id"], "platodoom_model": new_m}
                        reply_safe(
                            f"Updated PlatoDoom model for '{target['id']}' to '{new_m or 'inherit global'}'.",
                            msg_id,
                        )
        except SchemaValidationError as exc:
            reply_safe(f"Provider update rejected:\n{redact_text(str(exc))}", msg_id)

        advance_offset(update_id + 1)
        return result

    if intent == "agents":
        action = parsed.get("action")
        if action == "invalid":
            reply_safe(str(parsed.get("error") or "Invalid /agents command."), msg_id)
        elif action == "status":
            reply_safe(format_telegram_agents_reply(repos=repos, settings=settings), msg_id)
        elif action == "show_global":
            reply_safe(format_telegram_agents_reply(repos=repos, settings=settings, global_only=True), msg_id)
        elif action == "show_repo":
            target = find_enrolled_repo_by_ref(parsed["target_ref"], repos)
            if target is None:
                closest = find_closest_repo_ids(parsed["target_ref"], repos)
                hint = f" Did you mean: {', '.join(closest)}?" if closest else ""
                reply_safe(f"Unknown enrolled repository '{parsed['target_ref']}'.{hint}", msg_id)
            else:
                reply_safe(format_telegram_agents_reply(repos=repos, settings=settings, target_repo=target), msg_id)
        elif action in ("set_global", "clear_global"):
            new_cap = parsed.get("max_agents") if action == "set_global" else None
            upsert_settings_satisfaction_loop_config(
                {"max_agents": new_cap},
                settings_path=settings_path or paths.settings_path,
                paths=paths,
            )
            _trigger_hooks_refresh(runtime_hooks, settings_changed=True)
            result["config_updated"] = True
            result["agents_cap_change"] = {"scope": "global", "max_agents": new_cap}
            reply_safe(
                f"Updated global max_agents cap to {new_cap if new_cap is not None else f'uncapped ({AFK_MAX_AGENTS_LIMIT})'}.",
                msg_id,
            )
        elif action in ("set_repo", "clear_repo"):
            target = find_enrolled_repo_by_ref(parsed["target_ref"], repos)
            if target is None:
                closest = find_closest_repo_ids(parsed["target_ref"], repos)
                hint = f" Did you mean: {', '.join(closest)}?" if closest else ""
                reply_safe(f"Unknown enrolled repository '{parsed['target_ref']}'.{hint}", msg_id)
            else:
                new_cap = parsed.get("max_agents") if action == "set_repo" else None
                update_enrolled_repo(
                    target["id"],
                    lambda d: d.__setitem__("max_agents", new_cap) if new_cap is not None else d.pop("max_agents", None),
                    repos_path=repos_path or paths.repos_path,
                    paths=paths,
                )
                _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
                result["config_updated"] = True
                result["agents_cap_change"] = {"scope": "repo", "repo_id": target["id"], "max_agents": new_cap}
                reply_safe(
                    f"Updated max_agents for '{target['id']}' to {new_cap if new_cap is not None else 'inherit global'}.",
                    msg_id,
                )
        advance_offset(update_id + 1)
        return result

    if intent == "new_project_invalid":
        reply_safe(str(parsed.get("error") or "Invalid /new command."), msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "new_project":
        tun_cfg = runtime_hooks.get_tunnel_config() if (runtime_hooks and callable(runtime_hooks.get_tunnel_config)) else settings.get("tunnel")
        wh_sec = runtime_hooks.get_webhook_secret() if (runtime_hooks and callable(runtime_hooks.get_webhook_secret)) else None
        try:
            boot = create_and_bootstrap_project_from_telegram(
                description=parsed["description"],
                explicit_name=parsed.get("explicit_name"),
                max_agents=parsed.get("max_agents"),
                settings=settings,
                repos=repos,
                tunnel_config=tun_cfg,
                webhook_secret=wh_sec,
                event_queue=eff_queue,
                local_watchers=runtime_hooks.local_watchers if runtime_hooks else None,
                on_webhook_synced=runtime_hooks.on_webhook_synced if runtime_hooks else None,
                logger=logger,
                repos_path=repos_path or paths.repos_path,
                state_path=state_path or paths.afk_state_path,
                queue_path=queue_path or paths.event_queue_path,
                env=env,
            )
            _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
            result["config_updated"] = True
            result["created_project"] = boot
            gh_line = (
                f"GitHub: {boot['github_url']} (webhook: {boot['webhook_status']})"
                if boot.get("github_url")
                else "GitHub: local-only mode (gh unauthenticated — local git repo enrolled & queued)"
            )
            cap_line = f" | max_agents={boot['max_agents']}" if boot.get("max_agents") else ""
            reply_safe(
                f"Created & enrolled project '{boot['slug']}' ({boot['interface_type']}{cap_line}).\n"
                f"Local: {boot['local_path']}\n"
                f"{gh_line}\n"
                f"Queued initial spec: {boot['spec_path']}",
                msg_id,
            )
        except ProjectBootstrapError as exc:
            reply_safe(f"Could not create project: {redact_text(str(exc))}", msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "enroll_repo_invalid":
        reply_safe(str(parsed.get("error") or "Invalid /add command."), msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "enroll_repo":
        tun_cfg = runtime_hooks.get_tunnel_config() if (runtime_hooks and callable(runtime_hooks.get_tunnel_config)) else settings.get("tunnel")
        wh_sec = runtime_hooks.get_webhook_secret() if (runtime_hooks and callable(runtime_hooks.get_webhook_secret)) else None
        try:
            enr = enroll_existing_github_repo_from_telegram(
                repo_ref=parsed["repo_ref"],
                max_agents=parsed.get("max_agents"),
                interface_type=parsed.get("interface_type"),
                settings=settings,
                repos=repos,
                tunnel_config=tun_cfg,
                webhook_secret=wh_sec,
                local_watchers=runtime_hooks.local_watchers if runtime_hooks else None,
                on_webhook_synced=runtime_hooks.on_webhook_synced if runtime_hooks else None,
                logger=logger,
                repos_path=repos_path or paths.repos_path,
                state_path=state_path or paths.afk_state_path,
                env=env,
            )
            if not enr.get("already_enrolled"):
                _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
                result["config_updated"] = True
            result["enrolled_project"] = enr

            req_opt = str(parsed.get("request") or "").strip()
            if req_opt:
                req_text = redact_text(req_opt)
                sig_id = f"telegram-task:{enr['slug']}:{update_id}"
                enq = eff_queue.enqueue(
                    {
                        "kind": "work_signal",
                        "dedupe_key": sig_id,
                        "priority": EVENT_PRIORITIES["telegram_task"],
                        "repo_id": enr["slug"],
                        "source": "telegram-task",
                        "signal": {
                            "signal_id": sig_id,
                            "repo_id": enr["slug"],
                            "source_type": "telegram-task",
                            "priority_tier": 1,
                            "priority_subrank": 0,
                            "summary": f"Telegram task ({enr['slug']}): {req_text[:160]}",
                            "raw_evidence_paths": [],
                            "metadata": {
                                "operator_request": req_text,
                                "telegram_message_id": msg_id,
                                "max_agents": parsed.get("max_agents"),
                            },
                            "discovered_at": _utc_now_iso(),
                        },
                    }
                )
                result["enqueued_task"] = {"repo_id": enr["slug"], "signal_id": sig_id, "enqueued": enq}
                action_lbl = "Already enrolled" if enr.get("already_enrolled") else (
                    "Cloned & enrolled" if enr.get("cloned") else "Enrolled existing local checkout of"
                )
                reply_safe(
                    f"{action_lbl} '{enr['slug']}' ({enr['github_slug']}).\n"
                    f"Local: {enr['local_path']}\n"
                    f"Queued task: {req_text[:180]}",
                    msg_id,
                )
            else:
                action_lbl = "Already enrolled" if enr.get("already_enrolled") else (
                    "Cloned & enrolled" if enr.get("cloned") else "Enrolled existing local checkout of"
                )
                reply_safe(
                    f"{action_lbl} '{enr['slug']}' ({enr['github_slug']}, {enr['interface_type']}).\n"
                    f"Local: {enr['local_path']}\n"
                    f"Send `{enr['slug']}: <what to do>` anytime to queue work.",
                    msg_id,
                )
        except ProjectBootstrapError as exc:
            reply_safe(f"Could not add repository: {redact_text(str(exc))}", msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "repo_task_invalid":
        reply_safe(str(parsed.get("error") or "Invalid task command."), msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "repo_task":
        target = find_enrolled_repo_by_ref(parsed["repo_ref"], repos)
        auto_enrolled_info: Optional[Dict[str, Any]] = None
        if target is None:
            # Automatically clone & enroll an existing repo on the authenticated GitHub account
            tun_cfg = runtime_hooks.get_tunnel_config() if (runtime_hooks and callable(runtime_hooks.get_tunnel_config)) else settings.get("tunnel")
            wh_sec = runtime_hooks.get_webhook_secret() if (runtime_hooks and callable(runtime_hooks.get_webhook_secret)) else None
            try:
                enr = enroll_existing_github_repo_from_telegram(
                    repo_ref=parsed["repo_ref"],
                    max_agents=parsed.get("max_agents") if parsed.get("agents_action") == "set" else None,
                    settings=settings,
                    repos=repos,
                    tunnel_config=tun_cfg,
                    webhook_secret=wh_sec,
                    local_watchers=runtime_hooks.local_watchers if runtime_hooks else None,
                    on_webhook_synced=runtime_hooks.on_webhook_synced if runtime_hooks else None,
                    logger=logger,
                    repos_path=repos_path or paths.repos_path,
                    state_path=state_path or paths.afk_state_path,
                    env=env,
                )
                target = dict(enr["repo"])
                auto_enrolled_info = enr
                result["enrolled_project"] = enr
                if not enr.get("already_enrolled"):
                    _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
                    result["config_updated"] = True
            except ProjectBootstrapError:
                target = None

        if target is None:
            closest = find_closest_repo_ids(parsed["repo_ref"], repos)
            hint = f" Did you mean: {', '.join(closest)}?" if closest else " Use /repos to list enrolled & GitHub projects."
            reply_safe(f"Unknown repository '{parsed['repo_ref']}'.{hint}", msg_id)
            advance_offset(update_id + 1)
            return result

        if target.get("mode") == "paused":
            reply_safe(f"Repository '{target['id']}' is currently paused. Resume it before queueing tasks.", msg_id)
            advance_offset(update_id + 1)
            return result

        if parsed.get("agents_action") in ("set", "clear") and auto_enrolled_info is None:
            new_cap = parsed.get("max_agents") if parsed["agents_action"] == "set" else None
            update_enrolled_repo(
                target["id"],
                lambda d: d.__setitem__("max_agents", new_cap) if new_cap is not None else d.pop("max_agents", None),
                repos_path=repos_path or paths.repos_path,
                paths=paths,
            )
            _trigger_hooks_refresh(runtime_hooks, repos_changed=True)
            result["config_updated"] = True
            result["agents_cap_change"] = {"scope": "repo", "repo_id": target["id"], "max_agents": new_cap}

        req_text = redact_text(parsed["request"])
        sig_id = f"telegram-task:{target['id']}:{update_id}"
        enq = eff_queue.enqueue(
            {
                "kind": "work_signal",
                "dedupe_key": sig_id,
                "priority": EVENT_PRIORITIES["telegram_task"],
                "repo_id": target["id"],
                "source": "telegram-task",
                "signal": {
                    "signal_id": sig_id,
                    "repo_id": target["id"],
                    "source_type": "telegram-task",
                    "priority_tier": 1,
                    "priority_subrank": 0,
                    "summary": f"Telegram task ({target['id']}): {req_text[:160]}",
                    "raw_evidence_paths": [],
                    "metadata": {
                        "operator_request": req_text,
                        "telegram_message_id": msg_id,
                        "max_agents": parsed.get("max_agents"),
                    },
                    "discovered_at": _utc_now_iso(),
                },
            }
        )
        result["enqueued_task"] = {"repo_id": target["id"], "signal_id": sig_id, "enqueued": enq}
        cap_note = f" (max_agents={parsed['max_agents']})" if parsed.get("max_agents") else ""
        if auto_enrolled_info is not None and not auto_enrolled_info.get("already_enrolled"):
            verb = "Cloned & enrolled" if auto_enrolled_info.get("cloned") else "Enrolled"
            reply_safe(
                f"{verb} GitHub repo '{target['id']}' ({auto_enrolled_info.get('github_slug')}) at "
                f"{auto_enrolled_info.get('local_path')}.\n"
                f"Queued task{cap_note}: {req_text[:180]}",
                msg_id,
            )
        else:
            reply_safe(f"Queued task for '{target['id']}'{cap_note}: {req_text[:180]}", msg_id)
        advance_offset(update_id + 1)
        return result

    if intent == "suggestion_reply":
        match = parsed.get("match") or {}
        if not match.get("matched"):
            reason = match.get("reason")
            if reason == "ambiguous_multiple_open":
                ids_str = ", ".join(match.get("open_ids") or ())
                reply_safe(
                    f"Multiple open suggestions ({ids_str}). Reply directly to a Suggestion Card or prefix with S-NNN (e.g. `S-001 approve`).",
                    msg_id,
                )
            elif reason == "already_resolved":
                reply_safe(f"Suggestion {match.get('suggestion_id')} is already resolved.", msg_id)
            else:
                reply_safe(f"Could not match suggestion ({reason or 'not found'}).", msg_id)
            advance_offset(update_id + 1)
            return result

        sug = match["suggestion"]
        act = match.get("action")
        note = str(match.get("note") or "")
        if act == "approve":
            res_s = approve_suggestion(
                sug["id"],
                resolved_via="telegram",
                note=note,
                repos=repos,
                settings=settings,
                event_queue=eff_queue,
                queue_path=queue_path or paths.event_queue_path,
                state_path=state_path or paths.afk_state_path,
                suggestions_path=suggestions_path or paths.suggestions_path,
                logger=logger,
                env=env,
            )
            result["suggestion_action"] = {"action": "approve", "id": sug["id"], "res": res_s}
            reply_safe(f"Approved [{sug['id']}] ({sug['repo_id']}) and queued it for build.", msg_id)
        elif act == "dismiss":
            res_s = dismiss_suggestion(
                sug["id"],
                resolved_via="telegram",
                note=note,
                repos=repos,
                settings=settings,
                suggestions_path=suggestions_path or paths.suggestions_path,
                logger=logger,
                env=env,
            )
            result["suggestion_action"] = {"action": "dismiss", "id": sug["id"], "res": res_s}
            reply_safe(f"Dismissed [{sug['id']}] ({sug['repo_id']}) and permanently muted its fingerprint.", msg_id)
        else:
            reply_safe(f"Reply `{sug['id']} approve` to build or `{sug['id']} dismiss` to mute.", msg_id)
        advance_offset(update_id + 1)
        return result

    # Fallback: Q-NNN question reply
    q_res = question_helpers["handle_question_reply"](
        message=message,
        settings=settings,
        repos=repos,
        event_queue=eff_queue,
        reply_safe=reply_safe,
        runtime_hooks=runtime_hooks,
    )
    result["handled_as"] = q_res.get("handled_as", "question_reply")
    result["question_result"] = q_res
    advance_offset(update_id + 1)
    return result
