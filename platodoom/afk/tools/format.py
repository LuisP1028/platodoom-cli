"""Dual output formatting, compact text caps, fuzzy name suggestions, and help text for `platodoom afk tools`."""

from __future__ import annotations

import difflib
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

DEFAULT_TEXT_MAX_ITEMS = 20
DEFAULT_TEXT_MAX_CHARS = 1500


def build_json_envelope(
    command: str,
    items: Optional[Sequence[Any]] = None,
    *,
    data: Any = None,
    total: Optional[int] = None,
    truncated: bool = False,
    warnings: Sequence[str] = (),
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "ok": True,
        "command": str(command),
        "truncated": bool(truncated),
        "warnings": [str(w) for w in (warnings or ()) if w],
    }
    if items is not None:
        item_list = list(items)
        out["items"] = item_list
        out["count"] = len(item_list)
        out["total"] = int(total) if total is not None else len(item_list)
    if data is not None:
        out["data"] = data
    if meta:
        out["meta"] = dict(meta)
    return out


def format_list_output(
    items: Sequence[Any],
    format_line_fn: Callable[[Any], str],
    *,
    max_items: int = DEFAULT_TEXT_MAX_ITEMS,
    max_chars: int = DEFAULT_TEXT_MAX_CHARS,
    show_all: bool = False,
    header: Optional[str] = None,
    empty_message: str = "(none)",
) -> str:
    item_list = list(items or ())
    if not item_list:
        return f"{header}\n{empty_message}" if header else empty_message

    lines: List[str] = []
    if header:
        lines.append(header)

    shown = 0
    total = len(item_list)
    char_budget = max_chars if not show_all else 1_000_000
    item_budget = max_items if not show_all else total

    for item in item_list:
        if shown >= item_budget:
            break
        line = str(format_line_fn(item))
        projected_len = sum(len(x) + 1 for x in lines) + len(line)
        if not show_all and shown > 0 and projected_len > char_budget - 60:
            break
        lines.append(line)
        shown += 1

    omitted = total - shown
    if omitted > 0:
        lines.append(f"... ({omitted} more omitted; pass --all or --json to view all {total})")

    return "\n".join(lines)


def suggest_closest_names(
    query: str,
    candidates: Sequence[str],
    max_results: int = 3,
) -> List[str]:
    q = str(query or "").strip().lower()
    if not q or not candidates:
        return []
    unique = sorted({str(c).strip() for c in candidates if isinstance(c, str) and c.strip()})
    by_lower = {c.lower(): c for c in unique}

    scored: List[tuple[float, str]] = []
    for low, orig in by_lower.items():
        if q == low:
            scored.append((1.0, orig))
            continue
        if q in low or low in q:
            scored.append((0.88, orig))
            continue
        ratio = difflib.SequenceMatcher(None, q, low).ratio()
        if ratio >= 0.45:
            scored.append((ratio, orig))

    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [name for _, name in scored[: max(1, int(max_results))]]


_SUBCOMMAND_HELP: Dict[str, str] = {
    "list": "Usage: platodoom afk tools list [--scope project|user|builtin|all] [--include-builtin] [--all] [--json]",
    "search": "Usage: platodoom afk tools search <query> [--remote] [--include-builtin] [--limit N] [--json]",
    "skills": "Usage: platodoom afk tools skills [--scope project|user|builtin|all] [--include-builtin] [--all] [--json]",
    "read": "Usage: platodoom afk tools read <skill-name> [--scope all] [--json]",
    "info": "Usage: platodoom afk tools info <name> [--json]",
    "cli": "Usage: platodoom afk tools cli [--all] [--json] | platodoom afk tools cli inspect <cmd> [--json]",
    "mcp": "Usage: platodoom afk tools mcp [--all] [--json]",
    "inspect": "Usage: platodoom afk tools inspect <mcp-server> [tool-name] [--live] [--json]",
    "enable": "Usage: platodoom afk tools enable <mcp-server> [--json]",
    "disable": "Usage: platodoom afk tools disable <mcp-server> [--json]",
    "call": "Usage: platodoom afk tools call <mcp-server> <tool-name> ['<json-args>'] [--timeout SEC] [--json]",
    "session": "Usage: platodoom afk tools session <start <mcp>|stop <mcp>|status|teardown> [--idle-ms N] [--json]",
}


def get_tools_help_text(subcommand: Optional[str] = None) -> str:
    if subcommand:
        key = str(subcommand).strip().lower()
        if key in _SUBCOMMAND_HELP:
            return _SUBCOMMAND_HELP[key]
    return "\n".join(
        [
            "PlatoDoom AFK Progressive-Disclosure Capability CLI (`platodoom afk tools`)",
            "",
            "Commands:",
            "  list               Summarize local skills, CLI tools, and MCP servers",
            "  search <query>     Ranked cross-catalog search (CLI < skill < stateless MCP < stateful MCP)",
            "  skills             List discoverable skills (project > ~/.platodoom/skills)",
            "  read <skill>       Read full redacted SKILL.md body + sibling paths",
            "  info <name>        Inspect skill, CLI, or MCP server by name",
            "  cli [inspect <c>]  List PATH CLIs & repo scripts or inspect a CLI version/help",
            "  mcp                List discovered MCP servers with tier & credential status",
            "  inspect <srv> [t]  Redacted 2-level MCP inspection (server tools or single tool schema)",
            "  enable <srv>       Enable an MCP server in turn-scoped state (<= 2 stateful cap)",
            "  disable <srv>      Disable an MCP server in turn-scoped state",
            "  call <srv> <t> [j] Invoke an MCP tool (reuses live session or detached one-shot)",
            "  session <cmd>      Manage persistent 0600 Unix-socket MCP sessions (start|stop|status|teardown)",
            "  help [cmd]         Show this help or subcommand usage",
            "",
            "Examples:",
            '  platodoom afk tools search "screenshot" --json',
            "  platodoom afk tools inspect playwright",
            "  platodoom afk tools call echo-server echo '{\"text\":\"hi\"}' --json",
        ]
    )
