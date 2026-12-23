"""Progressive-disclosure `platodoom afk tools` CLI dispatcher."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, TextIO

from platodoom.afk.paths import resolve_afk_paths
from platodoom.afk.tools.cli_discovery import discover_cli_tools, inspect_cli_tool
from platodoom.afk.tools.format import (
    build_json_envelope,
    format_list_output,
    get_tools_help_text,
    suggest_closest_names,
)
from platodoom.afk.tools.mcp_catalog import inspect_mcp_server, list_mcp_catalog
from platodoom.afk.tools.mcp_client import probe_and_call_mcp
from platodoom.afk.tools.mcp_session import (
    get_mcp_sessions_status,
    start_mcp_session,
    stop_mcp_session,
    teardown_turn_sessions,
)
from platodoom.afk.tools.redact import redact_text
from platodoom.afk.tools.search import search_capabilities
from platodoom.afk.tools.skills import discover_skills, read_skill
from platodoom.afk.tools.turn_state import (
    StatefulCapExceededError,
    disable_mcp_in_turn_state,
    enable_mcp_in_turn_state,
)

TOOLS_SUBCOMMANDS = (
    "help",
    "list",
    "search",
    "skills",
    "read",
    "info",
    "cli",
    "mcp",
    "inspect",
    "enable",
    "disable",
    "call",
    "session",
)


def _extract_flags(args: Sequence[str]) -> tuple[List[str], Dict[str, Any]]:
    pos: List[str] = []
    flags: Dict[str, Any] = {
        "json": False,
        "all": False,
        "include_builtin": False,
        "remote": False,
        "live": False,
        "scope": "default",
        "limit": 20,
        "timeout": 15.0,
        "idle_ms": 120_000,
    }
    i = 0
    n = len(args)
    while i < n:
        tok = args[i]
        if tok == "--json":
            flags["json"] = True
        elif tok == "--all":
            flags["all"] = True
        elif tok == "--include-builtin":
            flags["include_builtin"] = True
        elif tok == "--remote":
            flags["remote"] = True
        elif tok == "--live":
            flags["live"] = True
        elif tok in ("--scope", "--limit", "--timeout", "--idle-ms") and i + 1 < n:
            key = tok[2:].replace("-", "_")
            val = args[i + 1]
            if key in ("limit", "idle_ms"):
                flags[key] = int(val)
            elif key == "timeout":
                flags[key] = float(val)
            else:
                flags[key] = val
            i += 1
        elif tok.startswith("--") and "=" in tok:
            k, v = tok[2:].split("=", 1)
            k = k.replace("-", "_")
            if k in ("limit", "idle_ms"):
                flags[k] = int(v)
            elif k == "timeout":
                flags[k] = float(v)
            else:
                flags[k] = v
        else:
            pos.append(tok)
        i += 1
    return pos, flags


def _emit(out_stream: TextIO, text: str) -> None:
    out_stream.write(redact_text(text) + "\n")


def _emit_json(out_stream: TextIO, obj: Mapping[str, Any]) -> None:
    out_stream.write(redact_text(json.dumps(obj, indent=2)) + "\n")


def run_tools_cli(
    argv: Optional[Sequence[str]] = None,
    *,
    stdout: Optional[TextIO] = None,
    stderr: Optional[TextIO] = None,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    """Executes `platodoom afk tools <subcommand> ...`. Exit codes: 0 ok, 1 runtime error, 2 usage."""
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    raw_args = list(argv) if argv is not None else []
    paths = resolve_afk_paths(env=env)

    if not raw_args or raw_args[0] in ("-h", "--help"):
        _emit(out, get_tools_help_text())
        return 0

    sub = raw_args[0].strip().lower()
    pos, flags = _extract_flags(raw_args[1:])
    as_json = bool(flags["json"])

    if sub == "help":
        target_sub = pos[0] if pos else None
        _emit(out, get_tools_help_text(target_sub))
        return 0

    if sub not in TOOLS_SUBCOMMANDS:
        sugg = suggest_closest_names(sub, TOOLS_SUBCOMMANDS)
        hint = f" Did you mean: {', '.join(sugg)}?" if sugg else ""
        msg = f"Unknown tools subcommand '{sub}'.{hint}"
        if as_json:
            _emit_json(err, {"ok": False, "error": msg, "suggestions": sugg})
        else:
            _emit(err, msg)
        return 2

    try:
        if sub == "list":
            skills = discover_skills(
                cwd=cwd,
                scope=flags["scope"],
                include_builtin=flags["include_builtin"],
                env=env,
            )
            clis = discover_cli_tools(cwd=cwd, include_scripts=True, env=env)
            mcps = list_mcp_catalog(cwd=cwd, env=env, paths=paths)
            data = {
                "skills": skills,
                "cli_count": len(clis),
                "cli_sample": clis[:20] if not flags["all"] else clis,
                "mcp_servers": mcps,
            }
            if as_json:
                _emit_json(out, build_json_envelope("list", data=data))
            else:
                lines = [
                    f"Capabilities Summary (skills={len(skills)}, clis={len(clis)}, mcp_servers={len(mcps)}):",
                    format_list_output(
                        skills,
                        lambda s: f"  [skill:{s['scope']}] {s['name']} — {s.get('description', '')[:80]}",
                        show_all=flags["all"],
                        header="Skills:",
                    ),
                    format_list_output(
                        mcps,
                        lambda m: f"  [mcp:{m['tier']}] {m['name']} ({m['transport']}, creds={m['credential_status']})",
                        show_all=flags["all"],
                        header="MCP Servers:",
                    ),
                ]
                _emit(out, "\n".join(lines))
            return 0

        if sub == "search":
            query = " ".join(pos).strip()
            if not query:
                _emit(err, get_tools_help_text("search"))
                return 2
            res = search_capabilities(
                query,
                cwd=cwd,
                include_builtin=flags["include_builtin"],
                include_remote=flags["remote"],
                limit=flags["limit"],
                env=env,
                paths=paths,
            )
            if as_json:
                _emit_json(
                    out,
                    build_json_envelope(
                        "search",
                        items=res["items"],
                        total=res.get("total", len(res["items"])),
                        warnings=res.get("warnings") or (),
                        meta={"query": query},
                    ),
                )
            else:
                _emit(
                    out,
                    format_list_output(
                        res["items"],
                        lambda it: f"  [T{it['resource_tier']}:{it['kind']}] {it['name']} — {it.get('summary', '')[:90]}",
                        show_all=flags["all"],
                        header=f'Search results for "{query}":',
                    ),
                )
            return 0

        if sub == "skills":
            skills = discover_skills(
                cwd=cwd,
                scope=flags["scope"],
                include_builtin=flags["include_builtin"],
                env=env,
            )
            if as_json:
                _emit_json(out, build_json_envelope("skills", items=skills))
            else:
                _emit(
                    out,
                    format_list_output(
                        skills,
                        lambda s: f"  [{s['scope']}] {s['name']} — {s.get('description', '')[:90]}",
                        show_all=flags["all"],
                        header="Discoverable Skills:",
                    ),
                )
            return 0

        if sub == "read":
            if not pos:
                _emit(err, get_tools_help_text("read"))
                return 2
            try:
                doc = read_skill(
                    pos[0],
                    cwd=cwd,
                    scope=flags["scope"] if flags["scope"] != "default" else "all",
                    include_builtin=True,
                    env=env,
                )
            except FileNotFoundError:
                all_s = discover_skills(cwd=cwd, scope="all", include_builtin=True, env=env)
                sugg = suggest_closest_names(pos[0], [s["name"] for s in all_s])
                msg = f"Skill '{pos[0]}' not found." + (f" Did you mean: {', '.join(sugg)}?" if sugg else "")
                if as_json:
                    _emit_json(err, {"ok": False, "error": msg, "suggestions": sugg})
                else:
                    _emit(err, msg)
                return 1
            if as_json:
                _emit_json(out, build_json_envelope("read", data=doc))
            else:
                _emit(out, f"# Skill: {doc['name']} ({doc['scope']})\nPath: {doc['skill_file']}\n\n{doc['body']}")
            return 0

        if sub == "cli":
            if pos and pos[0].lower() == "inspect":
                if len(pos) < 2:
                    _emit(err, get_tools_help_text("cli"))
                    return 2
                info = inspect_cli_tool(pos[1], cwd=cwd, env=env, paths=paths)
                if as_json:
                    _emit_json(out, build_json_envelope("cli.inspect", data=info))
                else:
                    _emit(
                        out,
                        f"CLI: {info['name']} ({info['path']})\nVersion: {info.get('version') or 'unknown'}\n"
                        f"Cached: {info.get('cached')}\n\n{info.get('help_excerpt') or ''}",
                    )
                return 0
            clis = discover_cli_tools(cwd=cwd, include_scripts=True, env=env)
            if as_json:
                _emit_json(out, build_json_envelope("cli", items=clis))
            else:
                _emit(
                    out,
                    format_list_output(
                        clis,
                        lambda c: f"  [{c['kind']}] {c['name']} ({c.get('source')})",
                        show_all=flags["all"],
                        header="Local CLI Tools & Repo Scripts:",
                    ),
                )
            return 0

        if sub == "mcp":
            mcps = list_mcp_catalog(cwd=cwd, env=env, paths=paths)
            if as_json:
                _emit_json(out, build_json_envelope("mcp", items=mcps))
            else:
                _emit(
                    out,
                    format_list_output(
                        mcps,
                        lambda m: f"  [{m['tier']}] {m['name']} ({m['transport']}, creds={m['credential_status']})",
                        show_all=flags["all"],
                        header="MCP Servers:",
                    ),
                )
            return 0

        if sub == "inspect":
            if not pos:
                _emit(err, get_tools_help_text("inspect"))
                return 2
            srv_name = pos[0]
            tool_name = pos[1] if len(pos) >= 2 else None
            try:
                info = inspect_mcp_server(
                    srv_name,
                    tool_name=tool_name,
                    probe_live=flags["live"],
                    cwd=cwd,
                    env=env,
                    paths=paths,
                )
            except KeyError as exc:
                mcps = list_mcp_catalog(cwd=cwd, env=env, paths=paths)
                sugg = suggest_closest_names(srv_name, [m["name"] for m in mcps])
                msg = f"{exc}." + (f" Did you mean: {', '.join(sugg)}?" if sugg else "")
                if as_json:
                    _emit_json(err, {"ok": False, "error": msg, "suggestions": sugg})
                else:
                    _emit(err, msg)
                return 1
            if as_json:
                _emit_json(out, build_json_envelope("inspect", data=info))
            else:
                if info["level"] == 2:
                    t = info["tool"]
                    _emit(
                        out,
                        f"MCP Tool: {info['server']}.{t['name']}\n{t.get('description', '')}\n"
                        f"Input Schema:\n{json.dumps(t.get('inputSchema') or {}, indent=2)}",
                    )
                else:
                    lines = [
                        f"MCP Server: {info['server']} ({info['transport']}, {info['tier']}, creds={info['credential_status']})",
                        f"Tools ({len(info['tools'])}):",
                    ]
                    for t in info["tools"][:25]:
                        lines.append(f"  - {t['name']}: {t.get('description', '')[:80]}")
                    _emit(out, "\n".join(lines))
            return 0

        if sub == "info":
            if not pos:
                _emit(err, get_tools_help_text("info"))
                return 2
            name = pos[0]
            # Try MCP -> Skill -> CLI
            try:
                info = inspect_mcp_server(name, cwd=cwd, env=env, paths=paths)
                if as_json:
                    _emit_json(out, build_json_envelope("info", data={"kind": "mcp", **info}))
                else:
                    _emit(out, f"[mcp] {name} ({info['transport']}, {info['tier']}, creds={info['credential_status']})")
                return 0
            except KeyError:
                pass
            try:
                sk = read_skill(name, cwd=cwd, env=env)
                if as_json:
                    _emit_json(out, build_json_envelope("info", data={"kind": "skill", **sk}))
                else:
                    _emit(out, f"[skill:{sk['scope']}] {sk['name']} — {sk.get('description', '')}\nPath: {sk['skill_file']}")
                return 0
            except FileNotFoundError:
                pass
            cli_info = inspect_cli_tool(name, cwd=cwd, env=env, paths=paths)
            if as_json:
                _emit_json(out, build_json_envelope("info", data=cli_info))
            else:
                _emit(out, f"[cli] {cli_info['name']} ({cli_info['path']}) {cli_info.get('version') or ''}")
            return 0

        if sub == "enable":
            if not pos:
                _emit(err, get_tools_help_text("enable"))
                return 2
            doc = enable_mcp_in_turn_state(pos[0], env=env, paths=paths)
            if as_json:
                _emit_json(out, build_json_envelope("enable", data=doc))
            else:
                _emit(out, f"Enabled MCP server '{pos[0]}' in turn state.")
            return 0

        if sub == "disable":
            if not pos:
                _emit(err, get_tools_help_text("disable"))
                return 2
            doc = disable_mcp_in_turn_state(pos[0], env=env, paths=paths)
            if as_json:
                _emit_json(out, build_json_envelope("disable", data=doc))
            else:
                _emit(out, f"Disabled MCP server '{pos[0]}' in turn state.")
            return 0

        if sub == "call":
            if len(pos) < 2:
                _emit(err, get_tools_help_text("call"))
                return 2
            srv_name, tool_name = pos[0], pos[1]
            raw_json = pos[2] if len(pos) >= 3 else "{}"
            try:
                args_dict = json.loads(raw_json)
                if not isinstance(args_dict, dict):
                    raise ValueError("Tool arguments JSON must be an object")
            except Exception as exc:
                _emit(err, f"Invalid tool JSON arguments: {exc}")
                return 2
            res = probe_and_call_mcp(
                srv_name,
                tool_name,
                args_dict,
                cwd=cwd,
                timeout_sec=flags["timeout"],
                env=env,
                paths=paths,
            )
            if as_json:
                _emit_json(out, build_json_envelope("call", data=res))
            else:
                _emit(out, json.dumps(res["result"], indent=2))
            return 0

        if sub == "session":
            if not pos:
                _emit(err, get_tools_help_text("session"))
                return 2
            action = pos[0].lower()
            if action == "status":
                st = get_mcp_sessions_status(env=env, paths=paths)
                if as_json:
                    _emit_json(out, build_json_envelope("session.status", data=st))
                else:
                    _emit(
                        out,
                        format_list_output(
                            st["sessions"],
                            lambda s: f"  {s['server']} (pid={s['pid']}, alive={s['alive']}, sock={s['socket_path']})",
                            show_all=True,
                            header=f"Active MCP Sessions ({st['alive_count']}/{st['count']}):",
                        ),
                    )
                return 0
            if action == "start":
                if len(pos) < 2:
                    _emit(err, "Usage: platodoom afk tools session start <mcp-server>")
                    return 2
                meta = start_mcp_session(
                    pos[1],
                    cwd=cwd,
                    idle_timeout_ms=flags["idle_ms"],
                    timeout_sec=flags["timeout"],
                    env=env,
                    paths=paths,
                )
                if as_json:
                    _emit_json(out, build_json_envelope("session.start", data=meta))
                else:
                    _emit(out, f"Started MCP session '{pos[1]}' (pid={meta['pid']}, sock={meta['socket_path']}).")
                return 0
            if action == "stop":
                if len(pos) < 2:
                    _emit(err, "Usage: platodoom afk tools session stop <mcp-server>")
                    return 2
                res = stop_mcp_session(pos[1], env=env, paths=paths)
                if as_json:
                    _emit_json(out, build_json_envelope("session.stop", data=res))
                else:
                    _emit(out, f"Stopped MCP session '{pos[1]}'.")
                return 0
            if action == "teardown":
                res = teardown_turn_sessions(env=env, paths=paths)
                if as_json:
                    _emit_json(out, build_json_envelope("session.teardown", data=res))
                else:
                    _emit(out, f"Tore down {len(res['stopped_servers'])} MCP session(s).")
                return 0
            _emit(err, get_tools_help_text("session"))
            return 2

    except StatefulCapExceededError as exc:
        if as_json:
            _emit_json(
                err,
                {
                    "ok": False,
                    "code": exc.code,
                    "error": str(exc),
                    "active_stateful": exc.active_stateful,
                },
            )
        else:
            _emit(err, str(exc))
        return 1
    except Exception as exc:
        if as_json:
            _emit_json(err, {"ok": False, "error": redact_text(str(exc))})
        else:
            _emit(err, f"Error: {redact_text(str(exc))}")
        return 1

    return 0
