"""Bounded Official MCP Registry HTTP search client (`>= 3` chars, `<= 3s`, `<= 256 KiB`)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.tools.redact import redact_text

DEFAULT_MCP_REGISTRY_URL = "https://registry.modelcontextprotocol.io/v0/servers"
MAX_REGISTRY_BODY_BYTES = 256 * 1024


def search_remote_mcp_registry(
    query: str,
    *,
    limit: int = 10,
    timeout_sec: float = 3.0,
    base_url: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Queries the Official MCP Registry with strict query-length, timeout, and 256 KiB body caps."""
    clean_q = str(query or "").strip()
    if len(clean_q) < 3:
        return {
            "ok": False,
            "items": [],
            "error": "Remote MCP registry search requires a query of at least 3 characters.",
        }

    eff_env = env if env is not None else os.environ
    endpoint = str(
        base_url
        or eff_env.get("PLATODOOM_AFK_MCP_REGISTRY_URL")
        or DEFAULT_MCP_REGISTRY_URL
    ).strip()
    params = urllib.parse.urlencode({"search": clean_q, "limit": max(1, min(50, int(limit)))})
    sep = "&" if "?" in endpoint else "?"
    url = f"{endpoint}{sep}{params}"

    req = urllib.request.Request(
        url,
        method="GET",
        headers={"Accept": "application/json", "User-Agent": "platodoom-afk-tools/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=min(3.0, max(0.3, float(timeout_sec)))) as resp:
            raw_bytes = resp.read(MAX_REGISTRY_BODY_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {
            "ok": False,
            "items": [],
            "error": redact_text(f"Remote MCP registry unavailable: {exc}"),
        }

    if len(raw_bytes) > MAX_REGISTRY_BODY_BYTES:
        return {
            "ok": False,
            "items": [],
            "error": f"Remote MCP registry response exceeded {MAX_REGISTRY_BODY_BYTES} byte cap.",
        }

    try:
        parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        return {"ok": False, "items": [], "error": f"Invalid registry JSON: {exc}"}

    raw_items = (
        parsed.get("servers")
        if isinstance(parsed, dict) and isinstance(parsed.get("servers"), list)
        else (parsed if isinstance(parsed, list) else [])
    )

    items: List[Dict[str, Any]] = []
    for entry in raw_items[: max(1, int(limit))]:
        if not isinstance(entry, Mapping):
            continue
        srv = entry.get("server") if isinstance(entry.get("server"), Mapping) else entry
        name = str(srv.get("name") or srv.get("id") or "").strip()
        if not name:
            continue
        items.append(
            {
                "name": name,
                "kind": "remote_mcp",
                "tier": "remote_registry",
                "description": redact_text(str(srv.get("description") or ""))[:240],
                "version": srv.get("version"),
                "repository": srv.get("repository"),
            }
        )

    return {"ok": True, "items": items, "error": None}
