"""Live MCP server catalog discovery, stateful tier classification, and 2-level redacted inspect."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Mapping, Optional

from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.tools.redact import (
    inspect_credential_status,
    redact_mcp_server_config,
    redact_text,
)
from platodoom.config import resolve_user_platodoom_home
from platodoom.discovery import discover_workspace_capabilities

STATEFUL_MCP_SERVERS: FrozenSet[str] = frozenset(
    {
        "playwright",
        "chrome-devtools",
        "puppeteer",
        "browserbase",
        "blender",
        "blender-mcp",
        "google-colab",
    }
)


def classify_mcp_tier(
    server_name: str,
    raw_cfg: Optional[Mapping[str, Any]] = None,
) -> str:
    """Classifies an MCP server as `'stateful_ram_heavy'` or `'stateless'`."""
    low = str(server_name or "").strip().lower()
    if low in STATEFUL_MCP_SERVERS:
        return "stateful_ram_heavy"
    if any(tok in low for tok in ("playwright", "puppeteer", "chrome-devtools", "blender", "colab")):
        return "stateful_ram_heavy"
    if isinstance(raw_cfg, Mapping) and raw_cfg.get("stateful") is True:
        return "stateful_ram_heavy"
    return "stateless"


def detect_mcp_transport(raw_cfg: Optional[Mapping[str, Any]]) -> str:
    if not isinstance(raw_cfg, Mapping):
        return "unknown"
    t = str(raw_cfg.get("transport") or "").strip().lower()
    if t in ("stdio", "http", "sse", "streamable_http"):
        return "http" if t in ("http", "sse", "streamable_http") else "stdio"
    if raw_cfg.get("command"):
        return "stdio"
    if raw_cfg.get("url") or raw_cfg.get("serverUrl") or raw_cfg.get("httpUrl"):
        return "http"
    return "unknown"


def _load_mcp_json_servers(config_path: Path) -> Dict[str, Dict[str, Any]]:
    if not config_path.is_file():
        return {}
    try:
        parsed = json.loads(config_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(parsed, dict):
        return {}
    raw_servers = parsed.get("mcpServers") or parsed.get("mcp_servers") or parsed.get("servers")
    if not isinstance(raw_servers, dict):
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    for name, cfg in raw_servers.items():
        if isinstance(name, str) and name.strip() and isinstance(cfg, Mapping):
            entry = dict(cfg)
            entry.setdefault("source_path", str(config_path.resolve()))
            out[name.strip()] = entry
    return out


def read_raw_host_mcp_configs(
    *,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Collects raw host + workspace MCP server definitions (never returned unredacted to users)."""
    eff_env = env if env is not None else os.environ
    work_dir = Path(cwd).expanduser().resolve() if cwd else Path.cwd().resolve()
    home_raw = str(eff_env.get("HOME") or "").strip()
    home_dir = Path(home_raw).expanduser().resolve() if home_raw else Path.home().resolve()
    user_plato = resolve_user_platodoom_home(env=eff_env)

    merged: Dict[str, Dict[str, Any]] = {}

    # 1. Optional host Gemini config if present
    for global_cfg in (
        home_dir / ".gemini" / "config" / "mcp_config.json",
        user_plato / "mcp.json",
    ):
        for name, cfg in _load_mcp_json_servers(global_cfg).items():
            merged[name] = cfg

    # 2. Workspace capabilities via existing platodoom.discovery
    try:
        caps = discover_workspace_capabilities(
            work_dir,
            home_dir=home_dir,
            include_global=False,
        )
        ws_mcps = caps.get("mcp_servers") if isinstance(caps, Mapping) else None
        if isinstance(ws_mcps, Mapping):
            for name, cfg in ws_mcps.items():
                if isinstance(name, str) and isinstance(cfg, Mapping):
                    merged[name] = dict(cfg)
        elif isinstance(ws_mcps, list):
            for cfg in ws_mcps:
                if isinstance(cfg, Mapping) and isinstance(cfg.get("name"), str):
                    merged[cfg["name"]] = dict(cfg)
    except Exception:
        pass

    # 3. Direct project mcp.json files
    for proj_cfg in (
        work_dir / ".mcp.json",
        work_dir / ".platodoom" / "mcp.json",
    ):
        for name, cfg in _load_mcp_json_servers(proj_cfg).items():
            merged[name] = cfg

    # 4. Explicit override path (useful for isolated tests & custom host configs)
    explicit = str(eff_env.get("PLATODOOM_AFK_MCP_CONFIG_PATH") or "").strip()
    if explicit:
        for name, cfg in _load_mcp_json_servers(Path(explicit).expanduser().resolve()).items():
            merged[name] = cfg

    return merged


def list_live_host_mcp_server_names(
    *,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> List[str]:
    return sorted(read_raw_host_mcp_configs(cwd=cwd, env=env).keys())


def _load_cached_schema_tools(raw_cfg: Mapping[str, Any]) -> List[Dict[str, Any]]:
    schema_dir_raw = raw_cfg.get("schema_dir")
    if not isinstance(schema_dir_raw, str) or not schema_dir_raw.strip():
        return []
    schema_dir = Path(schema_dir_raw)
    if not schema_dir.is_dir():
        return []
    tools: List[Dict[str, Any]] = []
    for fp in sorted(schema_dir.glob("*.json")):
        try:
            doc = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                tools.append(
                    {
                        "name": str(doc.get("name") or fp.stem),
                        "description": redact_text(str(doc.get("description") or "")),
                        "inputSchema": doc.get("inputSchema") or doc.get("parameters") or {},
                    }
                )
        except Exception:
            continue
    return tools


def list_mcp_catalog(
    *,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> List[Dict[str, Any]]:
    """Returns redacted catalog entries for all discovered MCP servers."""
    raw_map = read_raw_host_mcp_configs(cwd=cwd, env=env)
    catalog: List[Dict[str, Any]] = []
    for name in sorted(raw_map.keys()):
        raw_cfg = raw_map[name]
        tier = classify_mcp_tier(name, raw_cfg)
        transport = detect_mcp_transport(raw_cfg)
        cred = inspect_credential_status(raw_cfg, env=env, paths=paths)
        cached_tools = _load_cached_schema_tools(raw_cfg)
        catalog.append(
            {
                "name": name,
                "kind": "mcp",
                "tier": tier,
                "stateful": tier == "stateful_ram_heavy",
                "transport": transport,
                "credential_status": cred["status"],
                "missing_vars": cred["missing_vars"],
                "cached_tool_count": len(cached_tools),
                "source_path": raw_cfg.get("source_path"),
                "config": redact_mcp_server_config(raw_cfg),
            }
        )
    return catalog


def inspect_mcp_server(
    name: str,
    *,
    tool_name: Optional[str] = None,
    probe_live: bool = False,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """2-level redacted MCP inspection: Level 1 server summary + tool names; Level 2 single tool schema."""
    raw_map = read_raw_host_mcp_configs(cwd=cwd, env=env)
    target = str(name or "").strip()
    if target not in raw_map:
        raise KeyError(f"MCP server '{target}' not found")

    raw_cfg = raw_map[target]
    tier = classify_mcp_tier(target, raw_cfg)
    transport = detect_mcp_transport(raw_cfg)
    cred = inspect_credential_status(raw_cfg, env=env, paths=paths)
    tools_list = _load_cached_schema_tools(raw_cfg)

    if (probe_live or not tools_list) and cred["status"] == "ok" and probe_live:
        from platodoom.afk.tools.mcp_client import list_mcp_server_tools_live

        live_tools = list_mcp_server_tools_live(raw_cfg, env=env, paths=paths)
        if live_tools:
            tools_list = live_tools

    redacted_cfg = redact_mcp_server_config(raw_cfg)

    if tool_name:
        clean_tool = str(tool_name).strip()
        matched = next((t for t in tools_list if str(t.get("name") or "") == clean_tool), None)
        if matched is None:
            raise KeyError(f"Tool '{clean_tool}' not found on MCP server '{target}'")
        return {
            "level": 2,
            "server": target,
            "tier": tier,
            "transport": transport,
            "credential_status": cred["status"],
            "missing_vars": cred["missing_vars"],
            "tool": {
                "name": matched.get("name"),
                "description": redact_text(matched.get("description") or ""),
                "inputSchema": matched.get("inputSchema") or {},
            },
        }

    return {
        "level": 1,
        "server": target,
        "tier": tier,
        "stateful": tier == "stateful_ram_heavy",
        "transport": transport,
        "credential_status": cred["status"],
        "missing_vars": cred["missing_vars"],
        "config": redacted_cfg,
        "tools": [
            {
                "name": t.get("name"),
                "description": redact_text(str(t.get("description") or ""))[:200],
            }
            for t in tools_list
        ],
    }
