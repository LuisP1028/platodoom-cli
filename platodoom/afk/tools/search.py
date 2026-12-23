"""Concurrent cross-catalog ranked search with strict resource-tier tie-breaking.

Resource tiers (lightest first):
  1: CLI / project_script
  2: Skill
  3: Stateless MCP
  4: Stateful RAM-heavy MCP
  5: Remote MCP registry (only when `include_remote=True`)
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.paths import AfkPaths
from platodoom.afk.tools.cli_discovery import discover_cli_tools
from platodoom.afk.tools.mcp_catalog import list_mcp_catalog
from platodoom.afk.tools.mcp_registry import search_remote_mcp_registry
from platodoom.afk.tools.skills import discover_skills


def _score_text(query_tokens: List[str], full_query: str, name: str, description: str) -> float:
    name_l = name.lower()
    desc_l = description.lower()
    if full_query == name_l:
        return 100.0
    if name_l.startswith(full_query):
        return 85.0
    if full_query in name_l:
        return 75.0

    score = 0.0
    for tok in query_tokens:
        if tok == name_l:
            score += 40.0
        elif tok in name_l:
            score += 22.0
        elif tok in desc_l:
            score += 10.0
    return score


def search_capabilities(
    query: str,
    *,
    cwd: Optional[Path | str] = None,
    include_builtin: bool = False,
    include_remote: bool = False,
    limit: int = 20,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Concurrently searches CLIs, skills, local MCPs, and optionally remote MCP registry."""
    clean_q = str(query or "").strip()
    if not clean_q:
        return {"query": "", "items": [], "warnings": ["Empty search query"]}

    q_lower = clean_q.lower()
    tokens = [t for t in re.split(r"[^a-z0-9_-]+", q_lower) if t]
    if not tokens:
        tokens = [q_lower]

    warnings: List[str] = []
    with ThreadPoolExecutor(max_workers=4 if include_remote else 3) as pool:
        f_cli = pool.submit(discover_cli_tools, cwd=cwd, include_scripts=True, env=env)
        f_skills = pool.submit(
            discover_skills,
            cwd=cwd,
            scope="all" if include_builtin else "default",
            include_builtin=include_builtin,
            env=env,
        )
        f_mcp = pool.submit(list_mcp_catalog, cwd=cwd, env=env, paths=paths)
        f_remote = (
            pool.submit(search_remote_mcp_registry, clean_q, limit=limit, env=env)
            if include_remote
            else None
        )

        cli_items = f_cli.result()
        skill_items = f_skills.result()
        mcp_items = f_mcp.result()
        remote_res = f_remote.result() if f_remote is not None else None

    ranked: List[Dict[str, Any]] = []

    for c in cli_items:
        sc = _score_text(tokens, q_lower, c["name"], str(c.get("command") or c.get("source") or ""))
        if sc > 0:
            ranked.append(
                {
                    "name": c["name"],
                    "kind": c["kind"],
                    "resource_tier": 1,
                    "score": sc,
                    "summary": str(c.get("command") or c.get("path") or ""),
                    "source": c.get("source"),
                }
            )

    for s in skill_items:
        sc = _score_text(tokens, q_lower, s["name"], str(s.get("description") or ""))
        if sc > 0:
            ranked.append(
                {
                    "name": s["name"],
                    "kind": "skill",
                    "resource_tier": 2,
                    "score": sc,
                    "summary": str(s.get("description") or "")[:160],
                    "scope": s.get("scope"),
                }
            )

    for m in mcp_items:
        sc = _score_text(tokens, q_lower, m["name"], f"{m.get('transport')} {m.get('tier')}")
        if sc > 0:
            tier_num = 4 if m.get("stateful") else 3
            ranked.append(
                {
                    "name": m["name"],
                    "kind": "mcp",
                    "tier": m.get("tier"),
                    "resource_tier": tier_num,
                    "score": sc,
                    "summary": f"{m.get('transport')} ({m.get('tier')}, creds={m.get('credential_status')})",
                    "credential_status": m.get("credential_status"),
                }
            )

    if remote_res is not None:
        if remote_res.get("error"):
            warnings.append(str(remote_res["error"]))
        for r in remote_res.get("items") or ():
            sc = max(10.0, _score_text(tokens, q_lower, r["name"], str(r.get("description") or "")))
            ranked.append(
                {
                    "name": r["name"],
                    "kind": "remote_mcp",
                    "tier": "remote_registry",
                    "resource_tier": 5,
                    "score": sc,
                    "summary": str(r.get("description") or "")[:160],
                }
            )

    # Sort primarily by resource-tier band when scores are equal or close, preserving exact match boost
    ranked.sort(key=lambda item: (-round(item["score"] / 5.0), item["resource_tier"], -item["score"], item["name"].lower()))
    cap = max(1, int(limit))
    return {
        "query": clean_q,
        "items": ranked[:cap],
        "total": len(ranked),
        "warnings": warnings,
    }
