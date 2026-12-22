#!/usr/bin/env python3
"""Thin transport & telemetry adapter running the native `omp` harness against Colab/platodoom OpenAI endpoints.

Governing Spec: platodoom specification (Spec 873), LANGUAGE.md, RULE[user_global]
"""

from __future__ import annotations

import argparse
import atexit
from collections import deque
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import math
import os
import queue
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import weakref
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation.api_client import (
    normalize_colab_endpoint_url,
    probe_colab_qwen_endpoint,
    resolve_expected_model_identifiers,
    resolve_serving_bearer_token,
)
from platodoom.catalog import (
    OMP_COMPACT_CODING_TOOLS,
    get_model_catalog,
    introspect_model_protocol,
    resolve_model_context_profile,
    resolve_model_profile,
    resolve_omp_model_compat,
)
from platodoom.config import atomic_write_json, resolve_platodoom_config, resolve_platodoom_home
from platodoom.mcp_bridge import (
    _SENSITIVE_MCP_ENV_KEYS,
    build_bridged_mcp_config,
)
from scripts.provision_colab_serving import compute_dir_slug, resolve_project_root

MAX_ARGV_PROMPT_BYTES = 65536
OMP_READ_ONLY_AUDIT_TOOLS: Tuple[str, ...] = (
    "read",
    "grep",
    "glob",
)
OMP_WORKTREE_CODING_TOOLS: Tuple[str, ...] = (
    "read",
    "edit",
    "write",
    "bash",
    "grep",
    "glob",
)
OMP_DEFAULT_BUILTIN_TOOLS: Tuple[str, ...] = (
    "read",
    "edit",
    "write",
    "bash",
    "grep",
    "glob",
    "eval",
    "task",
    "wait",
    "todo",
    "web_search",
    "lsp",
    "ast_edit",
    "debug",
)
OMP_JUDGE_GATED_TOOLS: frozenset[str] = frozenset({"find"})
OMP_INTERACTIVE_ONLY_TOOLS: frozenset[str] = frozenset({"ask"})
OMP_LSP_GATED_TOOLS: frozenset[str] = frozenset({"lsp"})
OMP_OPTIONAL_DISABLED_TOOLS: frozenset[str] = frozenset(
    {
        "ast_grep",
        "github",
        "checkpoint",
        "rewind",
        "context_notes",
        "new_context",
        "retain",
        "recall",
        "reflect",
        "memory_edit",
        "learn",
        "manage_skill",
        "security_scan",
    }
)
OMP_ALL_KNOWN_BUILTIN_TOOLS: frozenset[str] = (
    frozenset(OMP_DEFAULT_BUILTIN_TOOLS)
    | OMP_JUDGE_GATED_TOOLS
    | OMP_INTERACTIVE_ONLY_TOOLS
    | OMP_OPTIONAL_DISABLED_TOOLS
)

_OMP_HELP_TOOL_LINE_RE = re.compile(r"^\s{2,}([a-z][a-z0-9_]*)\s+-\s+(.*)$")


def parse_omp_help_builtin_tools(help_text: str) -> Dict[str, Any]:
    """
    Parses the `Built-in Tools (names accepted by --tools):` section from `omp --help`
    to discover the installed `omp` binary's live built-in tool catalog and session gates.
    Falls back to the empirically verified static catalog when `help_text` lacks that section.
    """
    default_enabled: set[str] = set()
    optional_disabled: set[str] = set()
    judge_gated: set[str] = set(OMP_JUDGE_GATED_TOOLS)
    interactive_only: set[str] = set(OMP_INTERACTIVE_ONLY_TOOLS)
    lsp_gated: set[str] = set(OMP_LSP_GATED_TOOLS)

    in_builtin_section = False
    section_mode = "default"
    for raw_line in str(help_text or "").splitlines():
        stripped = raw_line.strip()
        if not in_builtin_section:
            if stripped.lower().startswith("built-in tools"):
                in_builtin_section = True
                section_mode = "default"
            continue

        # A non-indented non-empty line marks the start of the next top-level help section.
        if stripped and not raw_line[0].isspace():
            break
        if not stripped:
            continue
        if stripped.startswith("#"):
            low_hdr = stripped.lower()
            if "optional" in low_hdr or "off by default" in low_hdr:
                section_mode = "optional"
            elif "enabled by default" in low_hdr:
                section_mode = "default"
            continue

        match = _OMP_HELP_TOOL_LINE_RE.match(raw_line)
        if not match:
            continue
        tool_name = match.group(1).strip()
        desc_low = match.group(2).strip().lower()
        if section_mode == "optional":
            optional_disabled.add(tool_name)
        else:
            default_enabled.add(tool_name)
        if "native judge" in desc_low or "judge model" in desc_low:
            judge_gated.add(tool_name)
        if "interactive mode only" in desc_low:
            interactive_only.add(tool_name)
        if tool_name == "lsp":
            lsp_gated.add(tool_name)

    parsed_from_help = bool(default_enabled or optional_disabled)
    if not parsed_from_help:
        default_enabled = set(OMP_DEFAULT_BUILTIN_TOOLS) | set(OMP_JUDGE_GATED_TOOLS) | set(OMP_INTERACTIVE_ONLY_TOOLS)
        optional_disabled = set(OMP_OPTIONAL_DISABLED_TOOLS)

    all_builtins = frozenset(default_enabled | optional_disabled)
    return {
        "parsed_from_help": parsed_from_help,
        "default_enabled": frozenset(default_enabled),
        "optional_disabled": frozenset(optional_disabled),
        "judge_gated": frozenset(judge_gated),
        "interactive_only": frozenset(interactive_only),
        "lsp_gated": frozenset(lsp_gated),
        "all_builtins": all_builtins,
    }


def validate_omp_session_tools(
    tools: Optional[Sequence[str]],
    *,
    headless: bool = True,
    no_judge: bool = True,
    no_lsp: bool = False,
    no_extensions: bool = False,
    allow_optional: bool = False,
    capabilities: Optional[Mapping[str, Any]] = None,
) -> Tuple[List[str], List[str]]:
    """
    Validates and deduplicates an `omp --tools` list against active session flags and the
    installed `omp` built-in capability contract. Never silently drops incompatible tools;
    returns `(deduped_tools, validation_errors)` so callers can fail fast deterministically.
    """
    if tools is None:
        return [], []

    caps = dict(capabilities) if isinstance(capabilities, Mapping) else parse_omp_help_builtin_tools("")
    all_builtins = set(caps.get("all_builtins") or OMP_ALL_KNOWN_BUILTIN_TOOLS)
    optional_disabled = set(caps.get("optional_disabled") or OMP_OPTIONAL_DISABLED_TOOLS)
    judge_gated = set(caps.get("judge_gated") or OMP_JUDGE_GATED_TOOLS)
    interactive_only = set(caps.get("interactive_only") or OMP_INTERACTIVE_ONLY_TOOLS)
    lsp_gated = set(caps.get("lsp_gated") or OMP_LSP_GATED_TOOLS)
    parsed_from_help = bool(caps.get("parsed_from_help", False))

    deduped: List[str] = []
    seen: set[str] = set()
    errors: List[str] = []

    for raw in tools:
        t = str(raw or "").strip()
        if not t or t in seen:
            continue
        seen.add(t)
        deduped.append(t)

        if t.startswith("mcp__"):
            if no_extensions:
                errors.append(
                    f"MCP tool '{t}' cannot be enabled when --no-extensions is set."
                )
            continue

        if headless and t in interactive_only:
            errors.append(
                f"Built-in omp tool '{t}' is interactive-only and unavailable in headless (-p) sessions."
            )
            continue

        if no_judge and t in judge_gated:
            hint = " (use 'glob' for file patterns and 'grep' for content search)" if t == "find" else ""
            errors.append(
                f"Built-in omp tool '{t}' requires a native judge model and is unavailable under --no-judge{hint}."
            )
            continue

        if no_lsp and t in lsp_gated:
            errors.append(
                f"Built-in omp tool '{t}' is unavailable when --no-lsp is set."
            )
            continue

        if not allow_optional and t in optional_disabled:
            errors.append(
                f"Built-in omp tool '{t}' is an optional omp tool disabled by default in isolated sessions."
            )
            continue

        if t not in all_builtins:
            src_label = "installed `omp --help`" if parsed_from_help else "supported omp built-ins"
            errors.append(
                f"Unknown or unavailable omp tool '{t}' (not present in {src_label})."
            )

    return deduped, errors


def _sanitize_omp_mcp_part(value: str, fallback: str) -> str:
    sanitized = re.sub(r"[^a-z0-9_]+", "_", str(value or "").lower())
    sanitized = re.sub(r"_+", "_", sanitized).strip("_")
    return sanitized if sanitized else fallback


def format_omp_mcp_tool_name(server_name: str, tool_name: str) -> str:
    """Mints the exact `mcp__<sanitized_server>_<normalized_tool>` key used by `omp`'s `createMCPToolName`."""
    raw_tool = str(tool_name or "").strip()
    if raw_tool.startswith("mcp__"):
        return raw_tool
    s_srv = _sanitize_omp_mcp_part(server_name, "server")
    s_tool = _sanitize_omp_mcp_part(raw_tool, "tool")
    prefix = f"{s_srv}_"
    if s_tool.startswith(prefix):
        s_tool = s_tool[len(prefix) :]
    minted = f"mcp__{s_srv}_{s_tool}"
    return minted[:64]


def _parse_csv_or_seq(val: Optional[str | Sequence[str]]) -> List[str]:
    if val is None:
        return []
    if isinstance(val, str):
        items = [x.strip() for x in val.split(",") if x.strip()]
    else:
        items = [str(x).strip() for x in val if str(x).strip()]
    deduped: List[str] = []
    for item in items:
        if item not in deduped:
            deduped.append(item)
    return deduped


def resolve_scoped_mcp_allowlist(
    work_dir: Path,
    *,
    agent_name: Optional[str] = None,
    explicit_builtin_tools: Optional[str | Sequence[str]] = None,
    explicit_servers: Optional[str | Sequence[str]] = None,
    explicit_pinned_tools: Optional[str | Sequence[str]] = None,
    explicit_vision: Optional[bool] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Resolves per-agent scoped built-in tools, MCP servers, pinned top-level tools, and vision flag from CLI, env, or wayfinder/<runId>/mcp-allowlist.json."""
    eff_env = env if env is not None else os.environ
    builtin_tools = _parse_csv_or_seq(explicit_builtin_tools) or _parse_csv_or_seq(
        eff_env.get("SANDCASTLE_OMP_BUILTIN_TOOLS")
    )
    servers = _parse_csv_or_seq(explicit_servers) or _parse_csv_or_seq(eff_env.get("SANDCASTLE_MCP_SERVERS"))
    raw_pinned = _parse_csv_or_seq(explicit_pinned_tools) or _parse_csv_or_seq(
        eff_env.get("SANDCASTLE_MCP_PINNED_TOOLS")
    )
    eff_agent = str(agent_name or eff_env.get("SANDCASTLE_AGENT_NAME") or "").strip()
    run_id = str(eff_env.get("SANDCASTLE_RUN_ID") or "").strip()

    vision: Optional[bool] = None
    env_vis = str(eff_env.get("SANDCASTLE_OMP_ENABLE_VISION") or "").strip().lower()
    if explicit_vision is not None:
        vision = bool(explicit_vision)
    elif env_vis in ("1", "true", "yes"):
        vision = True
    elif env_vis in ("0", "false", "no"):
        vision = False

    if (not builtin_tools or not servers and not raw_pinned or vision is None) and run_id:
        allowlist_path = work_dir / "wayfinder" / run_id / "mcp-allowlist.json"
        if allowlist_path.is_file():
            try:
                raw_json = json.loads(allowlist_path.read_text(encoding="utf-8"))
                if isinstance(raw_json, Mapping):
                    agent_entry = raw_json.get(eff_agent) if eff_agent else None
                    if not isinstance(agent_entry, Mapping) and isinstance(raw_json.get("agents"), Mapping):
                        agent_entry = raw_json["agents"].get(eff_agent)
                    if isinstance(agent_entry, Mapping):
                        if not builtin_tools:
                            builtin_tools = _parse_csv_or_seq(
                                agent_entry.get("builtinTools") or agent_entry.get("builtin_tools")
                            )
                        if not servers:
                            servers = _parse_csv_or_seq(agent_entry.get("servers") or agent_entry.get("mcp_servers"))
                        if not raw_pinned:
                            raw_pinned = _parse_csv_or_seq(
                                agent_entry.get("pinnedTools")
                                or agent_entry.get("pinned_tools")
                                or agent_entry.get("tools")
                            )
                        if vision is None and isinstance(agent_entry.get("vision"), bool):
                            vision = bool(agent_entry["vision"])
            except Exception:
                pass

    pinned_omp_names: List[str] = []
    default_srv = servers[0] if len(servers) == 1 else ""
    for item in raw_pinned:
        if item.startswith("mcp__"):
            minted = item
        elif ":" in item:
            srv_part, tool_part = item.split(":", 1)
            minted = format_omp_mcp_tool_name(srv_part, tool_part)
            if srv_part.strip() and srv_part.strip() not in servers:
                servers.append(srv_part.strip())
        elif "/" in item:
            srv_part, tool_part = item.split("/", 1)
            minted = format_omp_mcp_tool_name(srv_part, tool_part)
            if srv_part.strip() and srv_part.strip() not in servers:
                servers.append(srv_part.strip())
        elif default_srv:
            minted = format_omp_mcp_tool_name(default_srv, item)
        else:
            minted = item
        if minted and minted not in pinned_omp_names:
            pinned_omp_names.append(minted)

    return {
        "agent_name": eff_agent or None,
        "builtin_tools": builtin_tools,
        "servers": servers,
        "pinned_tools": pinned_omp_names,
        "vision": vision,
    }


def _discover_host_mcp_server_definitions(work_dir: Path) -> Dict[str, Dict[str, Any]]:
    """Delegates MCP discovery + sanitization to the single source of truth `platodoom.mcp_bridge.build_bridged_mcp_config`."""
    bridged = build_bridged_mcp_config(work_dir, include_global=True)
    return dict(bridged.get("mcpServers") or {})


_BROWSER_MCP_NAME_TOKENS: Tuple[str, ...] = ("playwright", "puppeteer", "browser", "chrome")
_EXTRA_OMP_SCRUB_ENV_KEYS = frozenset(
    {
        "PLATODOOM_SERVING_TOKEN",
        "SANDCASTLE_SERVING_BEARER_TOKEN",
        "COLAB_SERVING_TOKEN",
    }
)


_NO_INTERACTIVE_UI_APPROVAL_RE = re.compile(
    r"requires approval but no interactive UI (?:is )?available",
    re.IGNORECASE,
)

_MASKED_ERROR_PASSIVE_TOOLS: frozenset[str] = frozenset(
    {
        "read",
        "read_file",
        "view_file",
        "view_file_outline",
        "view_code_item",
        "grep",
        "grep_search",
        "glob",
        "find_by_name",
        "list_dir",
        "edit",
        "edit_file",
        "write",
        "write_file",
        "write_to_file",
        "replace_file_content",
        "multi_replace_file_content",
        "update_steps",
        "notify_user",
    }
)

_MASKED_ERROR_BENIGN_PROBE_RE = re.compile(
    r"^\s*(?:which|command\s+-v|type|test|\[|pgrep|ls|grep|rg|egrep|fgrep)\b",
    re.IGNORECASE,
)

_MASKED_ERROR_RULES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "pep668",
        re.compile(r"(?:externally-managed-environment|peps\.python\.org/pep-0668)", re.IGNORECASE),
    ),
    (
        "ensurepip",
        re.compile(r"ensurepip[^\r\n]{0,140}(?:non-zero exit|error|failed|status\s+1)", re.IGNORECASE),
    ),
    (
        "python_traceback",
        re.compile(r"Traceback \(most recent call last\):"),
    ),
    (
        "http_429",
        re.compile(
            r"(?:\bHTTP/[0-9.]+\s+429\b|\b429\s+Too Many Requests\b|\bstatus(?:_code)?\s*[:=]\s*429\b|rate limit exceeded|search usage limit reached|too many requests)",
            re.IGNORECASE,
        ),
    ),
    (
        "anti_bot",
        re.compile(
            r"(?:title:\s*Client Challenge|Just a moment\.\.\.|verify you are human|cf-chl-|captcha required|access denied[^\r\n]{0,60}cloudflare|bot detection)",
            re.IGNORECASE,
        ),
    ),
    (
        "http_403",
        re.compile(
            r"(?:\bHTTP/[0-9.]+\s+403\b|\b403\s+Forbidden\b|\bstatus(?:_code)?\s*[:=]\s*403\b|access forbidden|upgrade your plan|membership[^\r\n]{0,40}required)",
            re.IGNORECASE,
        ),
    ),
    (
        "http_401",
        re.compile(
            r"(?:\bHTTP/[0-9.]+\s+401\b|\b401\s+Unauthorized\b|\bstatus(?:_code)?\s*[:=]\s*401\b|invalid api key|authentication failed)",
            re.IGNORECASE,
        ),
    ),
    (
        "http_5xx",
        re.compile(
            r"(?:\bHTTP/[0-9.]+\s+50[0234]\b|\b50[0234]\s+(?:Internal Server Error|Bad Gateway|Service Unavailable|Gateway Timeout)\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "bg_job_missing",
        re.compile(r"(?:Nothing to wait for:\s*no background job|Yield queue entry became stale)", re.IGNORECASE),
    ),
    (
        "timeout",
        re.compile(r"(?:Command timed out|timed out after\s+\d|ETIMEDOUT|TimeoutError\b|ReadTimeout\b)", re.IGNORECASE),
    ),
    (
        "jq_parse",
        re.compile(r"jq:\s*(?:parse error|compile error):", re.IGNORECASE),
    ),
    (
        "cli_usage",
        re.compile(
            r"(?:Unexpected value:|unrecognized option|invalid option\s+--|unknown flag:|Command exited with code (?:64|2)\b)",
            re.IGNORECASE,
        ),
    ),
)

_MASKED_ERROR_CUE_RE = re.compile(
    r"(?:error:|exception:|failed|validation failed|denied|rejected|aborted|timed out|"
    r"unexpected value|unrecognized option|invalid option|unknown flag|externally-managed|"
    r"pep-0668|429|403|401|50[0234]|rate limit|client challenge|jq:\s*parse|nothing to wait|"
    r"command exited with code|requires approval|runtimeerror|valueerror|typeerror|syntaxerror)",
    re.IGNORECASE,
)


def _extract_tool_cmd_string(tool_args: Any) -> str:
    if isinstance(tool_args, Mapping):
        for key in ("command", "CommandLine", "cmd", "script"):
            val = tool_args.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    elif isinstance(tool_args, str):
        return tool_args.strip()
    return ""


def _extract_concise_masked_error_excerpt(output_text: str, category: str, max_len: int = 180) -> str:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in output_text.splitlines() if ln.strip()]
    if not lines:
        return category
    if category == "python_traceback":
        for ln in reversed(lines):
            if re.match(r"^[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning|Interrupt)\b", ln):
                return ln[:max_len]
    if category == "pep668":
        for ln in lines:
            low = ln.lower()
            if "externally-managed-environment" in low or "pep-0668" in low:
                return ln[:max_len]
    for ln in lines:
        if _MASKED_ERROR_CUE_RE.search(ln):
            return ln[:max_len]
    return lines[0][:max_len]


def _detect_masked_error_safe(
    tool_name: str,
    tool_args: Any,
    output_text: str,
    is_error: bool,
) -> Optional[Tuple[str, str]]:
    """Detects genuine tool failures masked behind `is_error=False` (e.g. `cmd 2>&1 | tail -5`).

    Self-contained runtime detector covering all 12 masked-error categories while whitelisting
    passive file/search tools and benign existence probes (`which`, `grep`, `ls`, `test`, `pgrep`).
    """
    if is_error or not isinstance(output_text, str) or not output_text.strip():
        return None
    low_tool = str(tool_name or "").strip().lower()
    if low_tool in _MASKED_ERROR_PASSIVE_TOOLS:
        return None
    cmd = _extract_tool_cmd_string(tool_args)
    is_benign_probe = bool(
        cmd
        and _MASKED_ERROR_BENIGN_PROBE_RE.match(cmd)
        and "|" not in cmd
        and "&&" not in cmd
        and ";" not in cmd
    )
    sample = output_text if len(output_text) <= 24_000 else (output_text[:12_000] + "\n" + output_text[-12_000:])
    for category, pattern in _MASKED_ERROR_RULES:
        if is_benign_probe and category == "cli_usage":
            continue
        if pattern.search(sample):
            return category, _extract_concise_masked_error_excerpt(sample, category)
    return None


def _build_sanitized_omp_subprocess_env(
    base_env: Mapping[str, str],
    *,
    api_key: str,
    inject_api_key_env: bool = False,
) -> Dict[str, str]:
    """Scrubs host cloud/serving secrets (including `SANDCASTLE_VLLM_API_KEY` by default) from `omp`'s subprocess env.

    When `inject_api_key_env=False` (default for real tokens), `omp` authenticates via an ephemeral `0o600`
    `!cat <token_file>` directive in `models.yml`, leaving `SANDCASTLE_VLLM_API_KEY` completely unset in
    `bash`, Python `eval`, and JS `eval` child processes (`ERR-11`).
    """
    scrub_keys = set(_SENSITIVE_MCP_ENV_KEYS | _EXTRA_OMP_SCRUB_ENV_KEYS | {"SANDCASTLE_VLLM_API_KEY"})
    if inject_api_key_env:
        scrub_keys.discard("SANDCASTLE_VLLM_API_KEY")
    sanitized = {
        k: v
        for k, v in dict(base_env).items()
        if str(k).strip().upper() not in scrub_keys
    }
    if inject_api_key_env:
        sanitized["SANDCASTLE_VLLM_API_KEY"] = api_key or "EMPTY"
    return sanitized


def _materialize_isolated_agent_mcp_json(
    agent_dir: Path,
    work_dir: Path,
    *,
    disable_mcp: bool,
    allowed_servers: Optional[Sequence[str]] = None,
    require_project_trust: bool = False,
    interactive_confirm_fn: Optional[Callable[[str], bool]] = None,
    home_dir: Optional[Path | str] = None,
    allow_remove_existing: bool = True,
) -> Dict[str, Any]:
    """
    Materializes bridged project + host-global MCP servers into `<agent_dir>/mcp.json` (`0o600`)
    using `platodoom.mcp_bridge.build_bridged_mcp_config`. NEVER touches `<work_dir>/.mcp.json`
    or `<work_dir>/.omp/mcp.json`.
    """
    resolved_agent = Path(agent_dir).expanduser().resolve()
    mcp_path = resolved_agent / "mcp.json"

    if disable_mcp:
        if allow_remove_existing and mcp_path.is_file():
            try:
                mcp_path.unlink()
            except OSError:
                pass
        return {
            "mcp_json_path": None,
            "server_names": [],
            "rejected_servers": {},
            "has_browser_mcp": False,
        }

    bridged = build_bridged_mcp_config(
        work_dir,
        home_dir=home_dir,
        include_global=True,
        allowed_servers=allowed_servers,
        require_project_trust=require_project_trust,
        interactive_confirm_fn=interactive_confirm_fn,
    )
    servers_map = dict(bridged.get("mcpServers") or {})
    server_names = list(bridged.get("server_names") or [])
    rejected_servers = dict(bridged.get("rejected_servers") or {})
    has_browser_mcp = any(
        tok in srv.lower()
        for srv in server_names
        for tok in _BROWSER_MCP_NAME_TOKENS
    )

    resolved_agent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(resolved_agent), 0o700)
    except OSError:
        pass
    atomic_write_json(mcp_path, {"mcpServers": servers_map}, mode=0o600)
    return {
        "mcp_json_path": mcp_path,
        "server_names": server_names,
        "rejected_servers": rejected_servers,
        "has_browser_mcp": has_browser_mcp,
    }


def _resolve_mcp_startup_timeout_ms(
    *,
    config: Optional[Mapping[str, Any]] = None,
    base_env: Optional[Mapping[str, str]] = None,
    default_ms: int = 4000,
) -> int:
    """Resolves bounded `mcp.startupTimeoutMs` (default 4000 ms) so healthy MCPs finish discovery before turn 1."""
    eff_env = base_env if base_env is not None else os.environ
    raw_env = str(eff_env.get("OMP_MCP_STARTUP_TIMEOUT_MS") or "").strip()
    if raw_env:
        try:
            val = int(float(raw_env))
            if val > 0:
                return val
        except (TypeError, ValueError):
            pass
    if isinstance(config, Mapping):
        mcp_cfg = config.get("mcp")
        if isinstance(mcp_cfg, Mapping):
            raw_cfg = mcp_cfg.get("startup_timeout_ms") or mcp_cfg.get("startupTimeoutMs")
            if raw_cfg is not None:
                try:
                    val = int(float(raw_cfg))
                    if val > 0:
                        return val
                except (TypeError, ValueError):
                    pass
    return max(250, int(default_ms))


def _format_preflight_endpoint_error(
    endpoint_url: str,
    requested_model: str,
    probe: Mapping[str, Any],
) -> str:
    """Formats truthful pre-flight endpoint diagnostics; NEVER reports `Model mismatch` against an empty `[]` list."""
    ep_state = str(probe.get("endpoint_state") or "").strip().lower()
    served = list(probe.get("served_models") or probe.get("models") or [])
    diag = str(probe.get("diagnostic_excerpt") or probe.get("error") or "").strip()

    if ep_state == "unauthorized" or probe.get("auth_error"):
        return f"Unauthorized (HTTP 401) at {endpoint_url}: verify serving bearer token."
    if ep_state == "engine_crashed":
        return (
            f"Backing inference engine crashed at {endpoint_url}: {diag}"
            if diag
            else f"Backing inference engine crashed at {endpoint_url} (0 resident models)."
        )
    if ep_state == "engine_unloaded":
        return (
            f"Colab supervisor at {endpoint_url} is alive with 0 resident models loaded: {diag}"
            if diag
            else f"Colab supervisor at {endpoint_url} is alive with 0 resident models loaded."
        )
    if ep_state == "switching":
        return (
            f"Endpoint at {endpoint_url} is currently switching models: {diag}"
            if diag
            else f"Endpoint at {endpoint_url} is currently switching models."
        )
    if probe.get("model_mismatch") and len(served) > 0:
        return (
            f"Model mismatch at {endpoint_url}: requested '{requested_model}', "
            f"but endpoint serves {served}"
        )
    if ep_state == "tunnel_unreachable":
        return f"Endpoint tunnel unreachable at {endpoint_url}: {diag or 'unreachable'}"
    return f"Endpoint pre-flight check failed for {endpoint_url}: {diag or 'unreachable'}"


def _load_workspace_platodoom_mcp_servers(work_dir: Path) -> Dict[str, Dict[str, Any]]:
    """Loads valid `mcpServers` entries defined in `<work_dir>/.platodoom/mcp.json`."""
    cfg_path = Path(work_dir).resolve() / ".platodoom" / "mcp.json"
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return {}
    if not isinstance(data, Mapping):
        return {}
    block = data.get("mcpServers") or data.get("mcp_servers") or data.get("servers")
    if not isinstance(block, Mapping):
        return {}
    servers: Dict[str, Dict[str, Any]] = {}
    for srv_name, srv_cfg in block.items():
        name_s = str(srv_name).strip()
        if not name_s or not isinstance(srv_cfg, Mapping):
            continue
        entry: Dict[str, Any] = {}
        if srv_cfg.get("command"):
            entry["command"] = str(srv_cfg["command"])
            if isinstance(srv_cfg.get("args"), list):
                entry["args"] = [str(a) for a in srv_cfg["args"]]
            if isinstance(srv_cfg.get("env"), Mapping):
                entry["env"] = {str(k): str(v) for k, v in srv_cfg["env"].items()}
        elif srv_cfg.get("url") or srv_cfg.get("serverUrl") or srv_cfg.get("httpUrl"):
            entry["url"] = str(srv_cfg.get("url") or srv_cfg.get("serverUrl") or srv_cfg.get("httpUrl"))
            if isinstance(srv_cfg.get("headers"), Mapping):
                entry["headers"] = {str(k): str(v) for k, v in srv_cfg["headers"].items()}
        if entry:
            servers[name_s] = entry
    return servers


def _materialize_platodoom_workspace_mcp(
    work_dir: Path,
) -> Tuple[Optional[Path], bool, bool, List[str], bool]:
    """
    Exposes `<work_dir>/.platodoom/mcp.json` servers to `omp` during Build/Workspace-Write/Full-Access turns
    without clobbering any preexisting `<work_dir>/.mcp.json` or `<work_dir>/.omp/mcp.json`.

    Returns `(created_path, cleanup_file, cleanup_omp_dir, bridged_server_names, has_any_workspace_mcp)`.
    """
    resolved_dir = Path(work_dir).resolve()
    root_mcp = resolved_dir / ".mcp.json"
    omp_dir = resolved_dir / ".omp"
    omp_mcp = omp_dir / "mcp.json"
    has_existing_mcp = root_mcp.is_file() or omp_mcp.is_file()
    plato_servers = _load_workspace_platodoom_mcp_servers(resolved_dir)
    if not plato_servers:
        return None, False, False, [], has_existing_mcp

    if not root_mcp.exists():
        root_mcp.write_text(json.dumps({"mcpServers": plato_servers}, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(root_mcp, 0o600)
        except OSError:
            pass
        return root_mcp, True, False, list(plato_servers.keys()), True

    existing_names: set[str] = set()
    try:
        raw_existing = json.loads(root_mcp.read_text(encoding="utf-8", errors="replace"))
        if isinstance(raw_existing, Mapping) and isinstance(raw_existing.get("mcpServers"), Mapping):
            existing_names = {str(k).strip() for k in raw_existing["mcpServers"].keys() if str(k).strip()}
    except Exception:
        existing_names = set()
    delta = {k: v for k, v in plato_servers.items() if k not in existing_names}
    if delta and not omp_mcp.exists():
        created_dir = not omp_dir.exists()
        omp_dir.mkdir(parents=True, exist_ok=True)
        omp_mcp.write_text(json.dumps({"mcpServers": delta}, indent=2) + "\n", encoding="utf-8")
        try:
            os.chmod(omp_mcp, 0o600)
        except OSError:
            pass
        return omp_mcp, True, created_dir, list(delta.keys()), True

    return None, False, False, [], True


def materialize_worktree_mcp_json(
    work_dir: Path,
    allowed_servers: Sequence[str],
) -> Tuple[Optional[Path], bool, List[str]]:
    """Writes a scoped `<work_dir>/.mcp.json` containing only `allowed_servers`."""
    requested = [str(s).strip() for s in allowed_servers if str(s).strip()]
    if not requested:
        return None, False, []
    mcp_json_path = Path(work_dir).resolve() / ".mcp.json"
    preexisting = mcp_json_path.exists()
    host_defs = _discover_host_mcp_server_definitions(Path(work_dir).resolve())
    selected: Dict[str, Any] = {}
    for srv in requested:
        if srv in host_defs:
            selected[srv] = host_defs[srv]
    if not selected:
        return None, False, []
    payload = {"mcpServers": selected}
    mcp_json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return mcp_json_path, not preexisting, list(selected.keys())

DEFAULT_VERIFY_TIMEOUT_SEC = 5.0
OMP_MODEL_YML_ALLOWED_KEYS = frozenset(
    {
        "id",
        "name",
        "api",
        "kind",
        "baseUrl",
        "reasoning",
        "thinking",
        "input",
        "imageInputDecoder",
        "imageCountBudget",
        "tokenizer",
        "supportsTools",
        "cost",
        "promptCache",
        "premiumMultiplier",
        "contextWindow",
        "maxContextWindow",
        "maxTokens",
        "omitMaxOutputTokens",
        "preferWebsockets",
        "headers",
        "compat",
    }
)


def _strip_precision_suffix(model_id: str) -> str:
    raw = str(model_id or "").strip()
    if "@" in raw and not Path(raw).expanduser().exists():
        return raw.split("@", 1)[0].strip()
    return raw


def resolve_omp_runtime_env(
    base_env: Optional[Mapping[str, str]] = None,
) -> Tuple[str, str, Dict[str, str]]:
    """Deterministically locates `omp` and `bun` on PATH and fails fast if either is absent."""
    env = dict(base_env) if base_env is not None else os.environ.copy()
    has_explicit_path = "PATH" in env
    candidates: List[str] = []
    bun_install = str(env.get("BUN_INSTALL") or "").strip()
    if bun_install:
        candidates.append(str(Path(bun_install).expanduser() / "bin"))
    if has_explicit_path:
        existing_path = str(env.get("PATH") or "")
        for part in existing_path.split(os.pathsep):
            if part and part not in candidates:
                candidates.append(part)
    else:
        home = Path.home()
        candidates.extend(
            [
                str(home / ".bun" / "bin"),
                "/opt/homebrew/bin",
                "/usr/local/bin",
                str(home / ".local" / "bin"),
                "/usr/bin",
                "/bin",
            ]
        )
    deduped_dirs: List[str] = []
    for d in candidates:
        if d and d not in deduped_dirs:
            deduped_dirs.append(d)
    search_path = os.pathsep.join(deduped_dirs)

    omp_bin = shutil.which("omp", path=search_path) if search_path else None
    if not omp_bin:
        raise FileNotFoundError(
            f"Missing required binary 'omp' for omp harness; searched PATH directories: {deduped_dirs}"
        )
    bun_bin = shutil.which("bun", path=search_path) if search_path else None
    if not bun_bin:
        raise FileNotFoundError(
            f"Missing required binary 'bun' (required by omp shebang) for omp harness; searched PATH directories: {deduped_dirs}"
        )

    final_dirs: List[str] = []
    for d in [str(Path(bun_bin).parent), str(Path(omp_bin).parent), *deduped_dirs]:
        if d and d not in final_dirs:
            final_dirs.append(d)
    env["PATH"] = os.pathsep.join(final_dirs)
    return omp_bin, bun_bin, env


def resolve_omp_agent_dir(
    explicit_agent_dir: Optional[Path | str] = None,
    *,
    base_env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Resolves the active `omp` agent directory without clobbering user state when unrequested."""
    if explicit_agent_dir is not None and str(explicit_agent_dir).strip():
        return Path(explicit_agent_dir).expanduser().resolve()
    eff_env = base_env if base_env is not None else os.environ
    env_dir = str(eff_env.get("PI_CODING_AGENT_DIR") or "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".omp" / "agent").resolve()


def _parse_models_yml_text(raw_text: str, models_path: Path, bun_bin: Optional[str] = None) -> Dict[str, Any]:
    """Parses `models.yml` with PyYAML when available, or Bun's built-in YAML/JSON parser as a zero-dep fallback."""
    if not raw_text.strip():
        return {}
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(raw_text)
        if loaded is None:
            return {}
        if not isinstance(loaded, dict):
            raise RuntimeError(f"Expected top-level mapping in {models_path}, got {type(loaded).__name__}")
        return loaded
    except ImportError:
        pass
    except Exception as exc:
        raise RuntimeError(f"Failed to parse {models_path}: {exc}") from exc

    try:
        loaded_json = json.loads(raw_text)
        if isinstance(loaded_json, dict):
            return loaded_json
    except Exception:
        pass

    eff_bun = bun_bin or shutil.which("bun", path=os.pathsep.join([str(Path.home() / ".bun" / "bin"), "/opt/homebrew/bin", "/usr/local/bin", os.environ.get("PATH", "")]))
    if eff_bun:
        proc = subprocess.run(
            [
                eff_bun,
                "-e",
                (
                    "import fs from 'node:fs'; "
                    "const raw = fs.readFileSync(process.argv[1], 'utf8'); "
                    "const parsed = Bun.YAML.parse(raw); "
                    "process.stdout.write(JSON.stringify(parsed ?? {}));"
                ),
                str(models_path),
            ],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode == 0:
            parsed = json.loads(proc.stdout or "{}")
            if isinstance(parsed, dict):
                return parsed
            raise RuntimeError(f"Expected top-level mapping in {models_path}, got {type(parsed).__name__}")
        raise RuntimeError(f"Failed to parse {models_path} via bun YAML parser: {proc.stderr.strip()}")
    raise RuntimeError(f"Unable to parse {models_path}: PyYAML not installed and bun binary unavailable")


def _dump_yaml_scalar(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    return json.dumps(str(val), ensure_ascii=False)


def _dump_yaml_value(val: Any, indent: int = 0) -> List[str]:
    prefix = "  " * indent
    if isinstance(val, Mapping):
        if not val:
            return [f"{prefix}{{}}"]
        lines: List[str] = []
        for k, v in val.items():
            key_s = str(k)
            if isinstance(v, Mapping):
                if not v:
                    lines.append(f"{prefix}{key_s}: {{}}")
                else:
                    lines.append(f"{prefix}{key_s}:")
                    lines.extend(_dump_yaml_value(v, indent + 1))
            elif isinstance(v, list):
                if not v:
                    lines.append(f"{prefix}{key_s}: []")
                else:
                    lines.append(f"{prefix}{key_s}:")
                    lines.extend(_dump_yaml_value(v, indent + 1))
            else:
                lines.append(f"{prefix}{key_s}: {_dump_yaml_scalar(v)}")
        return lines
    if isinstance(val, list):
        if not val:
            return [f"{prefix}[]"]
        lines = []
        for item in val:
            if isinstance(item, Mapping):
                if not item:
                    lines.append(f"{prefix}- {{}}")
                else:
                    items = list(item.items())
                    first_k, first_v = items[0]
                    if isinstance(first_v, (Mapping, list)) and first_v:
                        lines.append(f"{prefix}- {first_k}:")
                        lines.extend(_dump_yaml_value(first_v, indent + 2))
                    else:
                        lines.append(f"{prefix}- {first_k}: {_dump_yaml_scalar(first_v)}")
                    for rem_k, rem_v in items[1:]:
                        if isinstance(rem_v, Mapping):
                            if not rem_v:
                                lines.append(f"{prefix}  {rem_k}: {{}}")
                            else:
                                lines.append(f"{prefix}  {rem_k}:")
                                lines.extend(_dump_yaml_value(rem_v, indent + 2))
                        elif isinstance(rem_v, list):
                            if not rem_v:
                                lines.append(f"{prefix}  {rem_k}: []")
                            else:
                                lines.append(f"{prefix}  {rem_k}:")
                                lines.extend(_dump_yaml_value(rem_v, indent + 2))
                        else:
                            lines.append(f"{prefix}  {rem_k}: {_dump_yaml_scalar(rem_v)}")
            elif isinstance(item, list):
                lines.append(f"{prefix}-")
                lines.extend(_dump_yaml_value(item, indent + 1))
            else:
                lines.append(f"{prefix}- {_dump_yaml_scalar(item)}")
        return lines
    return [f"{prefix}{_dump_yaml_scalar(val)}"]


def _serialize_models_yml(data: Mapping[str, Any]) -> str:
    try:
        import yaml  # type: ignore

        return yaml.safe_dump(dict(data), sort_keys=False, allow_unicode=True, default_flow_style=False)
    except ImportError:
        return "\n".join(_dump_yaml_value(data)) + "\n"


def _read_json_file_strict(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not path.is_file():
        return None, None
    try:
        raw = path.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return None, f"{path} does not contain a JSON object"
        return parsed, None
    except Exception as exc:
        return None, f"Failed to parse {path}: {exc}"


def find_platodoom_cli_selection(
    project_root: Optional[Path | str] = None,
    *,
    allow_global: bool = False,
) -> Dict[str, Any]:
    """Reads the latest platodoom CLI/session selection scoped to the active directory unless `allow_global=True`."""
    home = resolve_platodoom_home()
    target_slug = compute_dir_slug(resolve_project_root(project_root)) if project_root is not None else None
    last_sel = home / "last_cli_selection.json"
    data, err = _read_json_file_strict(last_sel)
    if err:
        raise RuntimeError(err)
    if data and (data.get("active_model") or data.get("model") or data.get("endpoint_url")):
        status = str(data.get("status") or "").strip().lower()
        rec_slug = str(data.get("dir_slug") or "").strip()
        if status != "offline" and (allow_global or target_slug is None or not rec_slug or rec_slug == target_slug):
            return data

    sessions_dir = home / "sessions"
    if sessions_dir.is_dir():
        candidates: List[Tuple[float, Path]] = []
        try:
            for child in sessions_dir.iterdir():
                if not child.is_dir() or not child.name.startswith("platodoom-chat-"):
                    continue
                ep = child / "endpoint.json"
                if not ep.is_file():
                    ep = child / "session.json"
                if ep.is_file():
                    candidates.append((ep.stat().st_mtime, ep))
        except OSError:
            pass
        candidates.sort(key=lambda x: x[0], reverse=True)
        for _, ep_path in candidates:
            s_data, s_err = _read_json_file_strict(ep_path)
            if s_err or not s_data:
                continue
            status = str(s_data.get("status") or "").strip().lower()
            rec_slug = str(s_data.get("dir_slug") or "").strip()
            if status == "offline":
                continue
            if allow_global or target_slug is None or (rec_slug and rec_slug == target_slug):
                if s_data.get("active_model") or s_data.get("model") or s_data.get("endpoint_url"):
                    return s_data
    return {}


def _is_qwen4_omp_metadata(
    model_id: str,
    profile: Optional[Mapping[str, Any]] = None,
    live_model_record: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Returns True when model ID, catalog profile, or live `/v1/models` metadata identifies a `qwen4_moe` model."""
    prof = profile or {}
    live = live_model_record or {}
    if str(prof.get("model_type") or "").strip().lower() in ("qwen4_moe", "qwen4_moe_text", "qwen4"):
        return True
    if str(prof.get("architecture") or "").strip() == "Qwen4MoeForConditionalGeneration":
        return True
    if str(live.get("model_type") or "").strip().lower() in ("qwen4_moe", "qwen4_moe_text", "qwen4"):
        return True
    live_archs = live.get("architectures") if isinstance(live.get("architectures"), (list, tuple)) else []
    if any(str(a).strip() == "Qwen4MoeForConditionalGeneration" for a in live_archs):
        return True
    if str(live.get("architecture") or "").strip() == "Qwen4MoeForConditionalGeneration":
        return True
    candidates = " ".join(
        str(x or "").lower()
        for x in (
            model_id,
            prof.get("alias"),
            prof.get("hf_repo_id"),
            live.get("id"),
            live.get("root"),
        )
    )
    return any(
        tok in candidates
        for tok in (
            "qwen4",
            "qwen4-35b",
            "qwen4_35b",
            "cyber-frost-35b",
            "cyberfrost-35b",
            "obliteratus/qwen4",
        )
    )


def resolve_omp_model_registration(
    model_id: str,
    *,
    base_url: str,
    live_model_record: Optional[Mapping[str, Any]] = None,
    registry_record: Optional[Mapping[str, Any]] = None,
    gpu_tier: Optional[str] = None,
    context_window_override: Optional[int] = None,
    max_tokens_override: Optional[int] = None,
    active_tools: Optional[Sequence[str]] = None,
    compact_tools: bool = False,
    vision_override: Optional[bool] = None,
    image_count_budget: Optional[int] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Derives dynamic `omp` `models.yml` registration metadata from `platodoom/catalog.py` and live `/v1/models`."""
    raw_id = str(model_id or "").strip()
    if not raw_id:
        raise ValueError("Cannot build omp model registration for an empty model_id")
    clean_id = _strip_precision_suffix(raw_id)
    norm_base = normalize_colab_endpoint_url(base_url)

    profile: Dict[str, Any] = {}
    canonical_alias = clean_id
    try:
        profile = resolve_model_profile(clean_id, config=config)
        canonical_alias = str(profile.get("alias") or profile.get("model_alias") or clean_id)
    except ValueError:
        profile = {}

    compat_info = resolve_omp_model_compat(canonical_alias)
    is_qwen4_meta = _is_qwen4_omp_metadata(clean_id, profile=profile, live_model_record=live_model_record)
    if is_qwen4_meta:
        compat_info = dict(compat_info)
        compat_dict = dict(compat_info.get("compat") or {})
        compat_dict.pop("supportsReasoningParams", None)
        compat_dict.setdefault("supportsStore", False)
        compat_dict.setdefault("supportsDeveloperRole", False)
        compat_dict.setdefault("maxTokensField", "max_tokens")
        compat_dict.setdefault("reasoningContentField", "reasoning_content")
        compat_dict["streamMarkupHealingPattern"] = "qwen"
        compat_dict["thinkingFormat"] = "qwen-chat-template"
        compat_info["family"] = "qwen4_moe"
        compat_info["reasoning"] = True
        compat_info["compat"] = compat_dict

    reasoning_flag = bool(compat_info.get("reasoning", False))
    if not profile and isinstance(live_model_record, Mapping) and isinstance(live_model_record.get("reasoning"), bool):
        reasoning_flag = bool(live_model_record.get("reasoning"))
        if reasoning_flag:
            compat_info["compat"].pop("supportsReasoningParams", None)
            compat_info["compat"].setdefault("thinkingFormat", "openai")

    resolved_ctx: Optional[int] = None
    ctx_source = "fallback"
    if isinstance(live_model_record, Mapping):
        for k in ("active_context_length", "max_model_len", "context_length", "contextWindow"):
            v = live_model_record.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and int(v) > 0:
                resolved_ctx = int(v)
                ctx_source = f"live:{k}"
                break
    if resolved_ctx is None and isinstance(context_window_override, (int, float)) and int(context_window_override) > 0:
        resolved_ctx = int(context_window_override)
        ctx_source = "override"
    if resolved_ctx is None and isinstance(registry_record, Mapping):
        reg_ctx = registry_record.get("max_model_len")
        if isinstance(reg_ctx, (int, float)) and not isinstance(reg_ctx, bool) and int(reg_ctx) > 0:
            resolved_ctx = int(reg_ctx)
            ctx_source = "registry"
    if resolved_ctx is None:
        eff_tier = str(
            gpu_tier
            or (registry_record or {}).get("gpu_tier")
            or (registry_record or {}).get("gpu_type")
            or ""
        ).strip().upper()
        if eff_tier in ("A100", "A100-80GB", "H100", "G4") and profile.get("max_model_len_a100") and not (
            is_qwen4_meta
            and int(profile["max_model_len_a100"]) <= 32768
            and str(profile.get("model_type") or "").lower() != "qwen4_moe"
        ):
            resolved_ctx = int(profile["max_model_len_a100"])
            ctx_source = "catalog_a100"
        elif profile.get("max_model_len") and not (
            is_qwen4_meta
            and int(profile["max_model_len"]) <= 32768
            and str(profile.get("model_type") or "").lower() != "qwen4_moe"
        ):
            resolved_ctx = int(profile["max_model_len"])
            ctx_source = "catalog"
    if resolved_ctx is None and is_qwen4_meta:
        resolved_ctx = 1048576
        ctx_source = "qwen4_default"
    if resolved_ctx is None or resolved_ctx <= 0:
        resolved_ctx = 16384
        ctx_source = "conservative_fallback"
        if isinstance(live_model_record, Mapping):
            print(
                f"[omp-context warning] Live /v1/models omitted max_model_len for unknown model '{clean_id}'; "
                "falling back conservatively to 16384 tokens.",
                file=sys.stderr,
                flush=True,
            )
    resolved_ctx = max(4096, resolved_ctx)

    live_max_tokens: Optional[int] = None
    if isinstance(live_model_record, Mapping):
        limits = live_model_record.get("limits") if isinstance(live_model_record.get("limits"), Mapping) else {}
        for v in (
            live_model_record.get("max_output_tokens"),
            limits.get("max_output_tokens"),
            live_model_record.get("max_completion_tokens"),
            live_model_record.get("max_tokens"),
        ):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and int(v) > 0:
                live_max_tokens = int(v)
                break

    requested_out: Optional[int] = None
    if isinstance(max_tokens_override, (int, float)) and not isinstance(max_tokens_override, bool) and int(max_tokens_override) > 0:
        requested_out = int(max_tokens_override)
    elif live_max_tokens is not None:
        requested_out = live_max_tokens
    elif profile.get("max_output_tokens"):
        requested_out = int(profile["max_output_tokens"])

    ctx_profile = resolve_model_context_profile(
        canonical_alias or clean_id,
        context_window=resolved_ctx,
        active_tools=active_tools,
        compact_tools=compact_tools,
        requested_max_tokens=requested_out,
        config=config,
    )

    if isinstance(max_tokens_override, (int, float)) and not isinstance(max_tokens_override, bool) and int(max_tokens_override) > 0:
        resolved_max_tokens = int(max_tokens_override)
    else:
        resolved_max_tokens = int(ctx_profile["output_reserve_tokens"])
    resolved_max_tokens = min(max(1024, resolved_max_tokens), max(1024, resolved_ctx // 2))

    served_id = str((live_model_record or {}).get("id") or clean_id).strip() or clean_id
    display_name = str(profile.get("display_name") or canonical_alias or served_id)

    server_vision_known: Optional[bool] = None
    if isinstance(live_model_record, Mapping):
        if isinstance(live_model_record.get("vision"), bool):
            server_vision_known = bool(live_model_record["vision"])
        else:
            in_mods = live_model_record.get("input_modalities") or live_model_record.get("input")
            if isinstance(in_mods, (list, tuple)) and len(in_mods) > 0:
                server_vision_known = "image" in [str(x).lower() for x in in_mods]
            elif str(live_model_record.get("modality") or "").lower() in ("multimodal", "vision", "vlm"):
                server_vision_known = True

    live_vision = False
    env_vision = str(os.environ.get("SANDCASTLE_OMP_ENABLE_VISION") or "").strip().lower()
    explicit_agent_vision: Optional[bool] = None
    if vision_override is not None:
        explicit_agent_vision = bool(vision_override)
    elif env_vision in ("0", "false", "no"):
        explicit_agent_vision = False
    elif env_vision in ("1", "true", "yes"):
        explicit_agent_vision = True

    if explicit_agent_vision is True:
        if server_vision_known is False:
            raise RuntimeError(
                f"Agent requires Vision mode (vision=true), but live endpoint '{norm_base}' "
                f"reports vision=false (input_modalities={live_model_record.get('input_modalities') if isinstance(live_model_record, Mapping) else None}) "
                f"for model '{served_id}'. Toggle Vision ON via "
                f"`python scripts/provision_colab_serving.py --switch-model --model-alias={served_id} --vision --repo-dir=.` "
                f"or restart Colab with a `--vision` notebook."
            )
        live_vision = True
    elif explicit_agent_vision is False:
        live_vision = False
    elif server_vision_known is not None:
        live_vision = bool(server_vision_known)
    else:
        live_vision = False

    input_modalities = ["text", "image"] if live_vision else ["text"]

    compat_out = dict(compat_info["compat"])
    compat_out.setdefault("supportsStore", False)
    compat_out.setdefault("supportsDeveloperRole", False)
    compat_out.setdefault("maxTokensField", "max_tokens")
    live_engine_name = str(
        (live_model_record or {}).get("engine")
        or (live_model_record or {}).get("backend")
        or ""
    ).strip().lower()
    if live_engine_name == "llama.cpp":
        compat_out["supportsDeveloperRole"] = False
        if reasoning_flag:
            compat_out.setdefault("reasoningContentField", "reasoning_content")
    # Disable omp's default 300s remote stream cutoff so legitimate long remote prefills
    # and multi-step agent turns are not arbitrarily killed (Spec 009 §2, §3.5).
    compat_out.setdefault("streamFirstEventTimeoutMs", 0)
    compat_out.setdefault("streamIdleTimeoutMs", 0)

    reg_out: Dict[str, Any] = {
        "id": served_id,
        "name": display_name,
        "canonical_alias": canonical_alias,
        "family": compat_info.get("family"),
        "api": "openai-completions",
        "baseUrl": norm_base,
        "reasoning": reasoning_flag,
        "input": input_modalities,
        "supportsTools": True,
        "contextWindow": resolved_ctx,
        "maxTokens": resolved_max_tokens,
        "headers": {"ngrok-skip-browser-warning": "true"},
        "compat": compat_out,
        "context_window_source": ctx_source,
        "engine": (live_model_record or {}).get("engine") or (live_model_record or {}).get("backend"),
        "memory_placement": (live_model_record or {}).get("memory_placement"),
    }
    if live_vision:
        eff_img_budget = (
            int(image_count_budget)
            if (image_count_budget is not None and not isinstance(image_count_budget, bool) and int(image_count_budget) > 0)
            else 4
        )
        reg_out["imageCountBudget"] = eff_img_budget
    return reg_out


def sync_omp_models_yml(
    agent_dir: Path,
    base_url: str,
    model_reg: Mapping[str, Any],
    provider_name: str = "sandcastle",
    *,
    bun_bin: Optional[str] = None,
    api_key_expr: str = "SANDCASTLE_VLLM_API_KEY",
) -> Path:
    """Thread/multiprocess-safely upserts `providers[provider_name]` into `<agent_dir>/models.yml` under `fcntl.flock`."""
    target_dir = Path(agent_dir).expanduser().resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    models_path = target_dir / "models.yml"
    lock_path = target_dir / "models.yml.lock"
    norm_base = normalize_colab_endpoint_url(base_url)

    sanitized_model = {k: v for k, v in model_reg.items() if k in OMP_MODEL_YML_ALLOWED_KEYS}
    if not sanitized_model.get("id"):
        raise ValueError("model_reg must include a non-empty 'id'")
    sanitized_model["baseUrl"] = norm_base

    lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        existing_data: Dict[str, Any] = {}
        if models_path.is_file():
            existing_raw = models_path.read_text(encoding="utf-8")
            existing_data = _parse_models_yml_text(existing_raw, models_path, bun_bin=bun_bin)

        next_data = dict(existing_data)
        providers_raw = existing_data.get("providers")
        providers: Dict[str, Any] = dict(providers_raw) if isinstance(providers_raw, Mapping) else {}
        existing_prov_raw = providers.get(provider_name)
        prov: Dict[str, Any] = dict(existing_prov_raw) if isinstance(existing_prov_raw, Mapping) else {}
        prov["baseUrl"] = norm_base
        prov["apiKey"] = str(api_key_expr or "SANDCASTLE_VLLM_API_KEY")
        prov["api"] = "openai-completions"
        prov_headers = dict(prov.get("headers") or {}) if isinstance(prov.get("headers"), Mapping) else {}
        prov_headers["ngrok-skip-browser-warning"] = "true"
        prov["headers"] = prov_headers

        existing_models = list(prov.get("models") or []) if isinstance(prov.get("models"), list) else []
        new_models: List[Dict[str, Any]] = []
        replaced = False
        target_id = str(sanitized_model["id"])
        for entry in existing_models:
            if not isinstance(entry, Mapping):
                continue
            if str(entry.get("id") or "") == target_id:
                new_models.append(dict(sanitized_model))
                replaced = True
            else:
                new_models.append(dict(entry))
        if not replaced:
            new_models.append(dict(sanitized_model))
        prov["models"] = new_models
        providers[provider_name] = prov
        next_data["providers"] = providers

        if models_path.is_file() and next_data == existing_data:
            return models_path

        rendered = _serialize_models_yml(next_data)
        fd, tmp_name = tempfile.mkstemp(dir=str(target_dir), prefix=".models.yml.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_fh:
                tmp_fh.write(rendered)
                tmp_fh.flush()
                os.fsync(tmp_fh.fileno())
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, str(models_path))
        except Exception:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return models_path
    finally:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)


def _select_served_model_id(
    requested_model: str,
    served_models: Sequence[str],
    model_details: Mapping[str, Mapping[str, Any]],
) -> str:
    clean_req = _strip_precision_suffix(requested_model)
    for sm in served_models:
        if sm == clean_req:
            return sm
    accepted = resolve_expected_model_identifiers(clean_req)
    for sm in served_models:
        if sm.lower() in accepted:
            return sm
        root_val = str((model_details.get(sm) or {}).get("root") or "").strip().lower()
        if root_val and root_val in accepted:
            return sm
    return clean_req


def resolve_and_verify_omp_endpoint(
    cwd: Path | str,
    *,
    explicit_endpoint: str = "",
    explicit_model: str = "",
    explicit_api_key: str = "",
    verify_live: bool = True,
    verify_timeout_sec: float = DEFAULT_VERIFY_TIMEOUT_SEC,
) -> Dict[str, Any]:
    """Resolves endpoint URL, credentials, and model identity with strict precedence and bounded `/v1/models` check."""
    work_dir = Path(cwd).resolve()
    project_root = resolve_project_root(work_dir)
    dir_slug = compute_dir_slug(project_root)
    platodoom_home = resolve_platodoom_home()

    checked_sources: List[str] = []
    endpoint_url = ""
    registry_record: Dict[str, Any] = {}
    registry_tok = ""
    registry_model = ""
    gpu_tier = ""

    def _inspect_registry(reg_path: Path, label: str, *, require_slug_match: bool = False) -> Optional[Dict[str, Any]]:
        data, err = _read_json_file_strict(reg_path)
        if err:
            raise RuntimeError(err)
        if not data:
            checked_sources.append(f"{label} (missing)")
            return None
        status = str(data.get("status") or "").strip().lower()
        raw_url = str(data.get("endpoint_url") or "").strip()
        rec_slug = str(data.get("dir_slug") or "").strip()
        if require_slug_match and rec_slug and rec_slug != dir_slug and os.environ.get("PLATODOOM_ALLOW_GLOBAL_ENDPOINT") != "1":
            checked_sources.append(f"{label} (dir_slug mismatch: {rec_slug} != {dir_slug})")
            return None
        if status == "offline":
            checked_sources.append(f"{label} (status=Offline)")
            return None
        if not raw_url:
            checked_sources.append(f"{label} (empty endpoint_url)")
            return None
        checked_sources.append(f"{label} (selected)")
        return data

    # 1. Explicit argument
    if str(explicit_endpoint or "").strip():
        endpoint_url = normalize_colab_endpoint_url(str(explicit_endpoint).strip())
        checked_sources.append("--endpoint argument (selected)")
    else:
        checked_sources.append("--endpoint argument (unset)")

    # 2. Environment variables
    if not endpoint_url:
        for env_key in ("SANDCASTLE_VLLM_URL", "PLATODOOM_ENDPOINT_URL", "VLLM_API_BASE"):
            val = str(os.environ.get(env_key) or "").strip()
            if val:
                endpoint_url = normalize_colab_endpoint_url(val)
                checked_sources.append(f"env:{env_key} (selected)")
                break
            checked_sources.append(f"env:{env_key} (unset)")

    # 2b. Active PlatoDoom session directory pointer (non-secret env pointer -> local 0600 endpoint.json)
    active_session_dir_raw = str(os.environ.get("PLATODOOM_ACTIVE_SESSION_DIR") or "").strip()
    if active_session_dir_raw:
        active_ep_path = Path(active_session_dir_raw).expanduser().resolve() / "endpoint.json"
        if not endpoint_url:
            sel_active = _inspect_registry(active_ep_path, str(active_ep_path))
            if sel_active:
                registry_record = sel_active
                endpoint_url = normalize_colab_endpoint_url(str(sel_active["endpoint_url"]))
        elif not registry_record:
            active_data, active_err = _read_json_file_strict(active_ep_path)
            if not active_err and active_data and str(active_data.get("status") or "").strip().lower() != "offline":
                if normalize_colab_endpoint_url(str(active_data.get("endpoint_url") or "")) == endpoint_url:
                    registry_record = active_data

    # Read project registry even if URL came from env, for token / context / gpu_tier metadata when matching
    proj_reg_path = project_root / ".sandcastle" / "colab_qwen_endpoint.json"
    proj_data, proj_err = _read_json_file_strict(proj_reg_path)
    if proj_err:
        raise RuntimeError(proj_err)
    if not endpoint_url:
        sel_proj = _inspect_registry(proj_reg_path, str(proj_reg_path))
        if sel_proj:
            registry_record = sel_proj
            endpoint_url = normalize_colab_endpoint_url(str(sel_proj["endpoint_url"]))
    elif proj_data and str(proj_data.get("status") or "").strip().lower() != "offline":
        proj_url_norm = normalize_colab_endpoint_url(str(proj_data.get("endpoint_url") or ""))
        if proj_url_norm and proj_url_norm == endpoint_url:
            registry_record = proj_data

    # 3. Scoped platodoom last_cli_selection & standby state
    last_sel_path = platodoom_home / "last_cli_selection.json"
    standby_path = platodoom_home / "standby" / "endpoint.json"
    if not endpoint_url:
        sel_cli = _inspect_registry(last_sel_path, str(last_sel_path), require_slug_match=True)
        if sel_cli:
            registry_record = sel_cli
            endpoint_url = normalize_colab_endpoint_url(str(sel_cli["endpoint_url"]))
    elif not registry_record:
        last_cli_data, last_cli_err = _read_json_file_strict(last_sel_path)
        if not last_cli_err and last_cli_data and str(last_cli_data.get("status") or "").strip().lower() != "offline":
            rec_slug = str(last_cli_data.get("dir_slug") or "").strip()
            if (not rec_slug or rec_slug == dir_slug or os.environ.get("PLATODOOM_ALLOW_GLOBAL_ENDPOINT") == "1"):
                if normalize_colab_endpoint_url(str(last_cli_data.get("endpoint_url") or "")) == endpoint_url:
                    registry_record = last_cli_data

    if not endpoint_url:
        sel_standby = _inspect_registry(standby_path, str(standby_path))
        if sel_standby:
            registry_record = sel_standby
            endpoint_url = normalize_colab_endpoint_url(str(sel_standby["endpoint_url"]))
    elif not registry_record:
        standby_data, standby_err = _read_json_file_strict(standby_path)
        if not standby_err and standby_data and str(standby_data.get("status") or "").strip().lower() != "offline":
            if normalize_colab_endpoint_url(str(standby_data.get("endpoint_url") or "")) == endpoint_url:
                registry_record = standby_data

    if not endpoint_url:
        raise RuntimeError(
            "No active Colab/platodoom OpenAI endpoint found. Checked sources: " + "; ".join(checked_sources)
        )

    if registry_record:
        registry_model = str(registry_record.get("active_model") or registry_record.get("model") or "").strip()
        gpu_tier = str(registry_record.get("gpu_tier") or registry_record.get("gpu_type") or "").strip()

    # Model identity resolution (NO static fallback to qwen-27b / qwen3.8-27b!)
    platodoom_cfg_model = ""
    proj_cfg_path = project_root / ".platodoom.json"
    proj_cfg, proj_cfg_err = _read_json_file_strict(proj_cfg_path)
    if proj_cfg_err:
        raise RuntimeError(proj_cfg_err)
    if proj_cfg:
        platodoom_cfg_model = str(proj_cfg.get("model") or proj_cfg.get("default_model") or "").strip()

    def _normalize_selected_model_token(val: str) -> str:
        s = str(val or "").strip()
        if not s:
            return ""
        low = s.lower()
        if low == "selected":
            return ""
        if low.startswith("selected:"):
            return s.split(":", 1)[1].strip()
        return s

    raw_model = (
        _normalize_selected_model_token(explicit_model)
        or _normalize_selected_model_token(str(os.environ.get("PLATODOOM_MODEL") or ""))
        or _normalize_selected_model_token(str(os.environ.get("PLATODOOM_ACTIVE_MODEL") or ""))
        or _normalize_selected_model_token(registry_model)
        or _normalize_selected_model_token(platodoom_cfg_model)
    )
    if not raw_model:
        raise RuntimeError(
            "No model specified via --model, PLATODOOM_MODEL, .platodoom.json, or active project endpoint registry."
        )
    requested_model = _strip_precision_suffix(raw_model)

    # Validate catalog recognition (allow custom HF repo ids / catalog custom models if present)
    plato_cfg = resolve_platodoom_config(cwd=project_root)
    catalog = get_model_catalog(config=plato_cfg)
    is_known_catalog = False
    try:
        resolve_model_profile(requested_model, config=plato_cfg)
        is_known_catalog = True
    except ValueError:
        is_known_catalog = requested_model in catalog

    if not is_known_catalog and "/" not in requested_model and not verify_live:
        raise RuntimeError(
            f"Unrecognized model '{requested_model}' (not in platodoom catalog and not an HF repo identifier)."
        )

    api_key = resolve_serving_bearer_token(
        bearer_token=explicit_api_key or None,
        record=registry_record or None,
    )

    served_model_id = requested_model
    live_model_record: Optional[Dict[str, Any]] = None
    if verify_live:
        probe = probe_colab_qwen_endpoint(
            endpoint_url,
            api_key=None if api_key == "EMPTY" else api_key,
            bearer_token=None if api_key == "EMPTY" else api_key,
            expected_model=requested_model,
            timeout_sec=min(max(float(verify_timeout_sec), 0.2), 5.0),
            verify_inference=False,
        )
        if not probe.get("ok"):
            raise RuntimeError(_format_preflight_endpoint_error(endpoint_url, requested_model, probe))
        served_list = list(probe.get("served_models") or probe.get("models") or [])
        model_details = dict(probe.get("model_details") or {})
        served_model_id = _select_served_model_id(requested_model, served_list, model_details)
        live_model_record = model_details.get(served_model_id)
        if isinstance(live_model_record, Mapping) and live_model_record.get("gpu_tier"):
            gpu_tier = str(live_model_record.get("gpu_tier")).strip()

    return {
        "endpoint_url": endpoint_url,
        "api_key": api_key,
        "requested_model": requested_model,
        "served_model_id": served_model_id,
        "registry_record": registry_record,
        "live_model_record": live_model_record,
        "engine": (live_model_record or {}).get("engine") or (live_model_record or {}).get("backend"),
        "memory_placement": (live_model_record or {}).get("memory_placement"),
        "gpu_tier": gpu_tier,
        "checked_sources": checked_sources,
    }


def _emit(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def _format_tool_result_text(result: Any) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, Mapping):
        content = result.get("content")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, Mapping) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            if parts:
                return "\n".join(parts)
        return json.dumps(result, ensure_ascii=False)
    if result is None:
        return ""
    return str(result)


_HASHLINE_PATH_RE = re.compile(r"^\s*\[([^\]#\n]+?)#[0-9A-Fa-f]{4}\]", re.MULTILINE)


def _extract_modified_path(tool_name: str, args: Any) -> Optional[str]:
    paths = _extract_modified_paths(tool_name, args)
    return paths[0] if paths else None


def _extract_modified_paths(tool_name: str, args: Any, result: Any = None) -> List[str]:
    if tool_name not in ("write", "edit", "ast_edit", "write_file", "edit_file"):
        return []
    found: List[str] = []

    def _add(p: Any) -> None:
        if isinstance(p, str):
            cleaned = p.strip()
            if cleaned and cleaned not in found:
                found.append(cleaned)

    if isinstance(args, Mapping):
        for key in ("path", "file_path", "Path", "target"):
            _add(args.get(key))
        raw_input = args.get("input")
        if isinstance(raw_input, str) and raw_input:
            for m in _HASHLINE_PATH_RE.finditer(raw_input):
                _add(m.group(1))
    if isinstance(result, Mapping):
        details = result.get("details")
        if isinstance(details, Mapping):
            for key in ("path", "resolvedPath", "filePath"):
                _add(details.get(key))
            for key in ("paths", "files"):
                vals = details.get(key)
                if isinstance(vals, (list, tuple)):
                    for item in vals:
                        if isinstance(item, str):
                            _add(item)
                        elif isinstance(item, Mapping):
                            _add(item.get("path") or item.get("resolvedPath"))
    return found


def _extract_assistant_error(msg: Mapping[str, Any]) -> Optional[str]:
    stop_reason = str(msg.get("stopReason") or "").strip().lower()
    err_msg = str(msg.get("errorMessage") or "").strip()
    err_status = msg.get("errorStatus")
    if stop_reason == "error" or err_msg:
        base = err_msg or "omp assistant turn ended with stopReason=error"
        return f"HTTP {err_status}: {base}" if err_status else base
    return None


def _extract_assistant_text_and_thinking(msg: Mapping[str, Any]) -> Tuple[str, str]:
    text_parts: List[str] = []
    think_parts: List[str] = []
    for block in msg.get("content") or []:
        if not isinstance(block, Mapping):
            continue
        b_type = block.get("type")
        if b_type == "text" and isinstance(block.get("text"), str):
            text_parts.append(block["text"])
        elif b_type == "thinking" and isinstance(block.get("thinking"), str):
            think_parts.append(block["thinking"])
    return "".join(text_parts).strip(), "".join(think_parts)


_MD_FENCE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
_MD_HEADING_RE = re.compile(r"^[ ]{0,3}(#{1,6})\s+(.*?)(?:\s+#+\s*)?$")
_REF_PATH_RE = re.compile(
    r"(?:wayfinder/[A-Za-z0-9_.\-/]+|handoff/[A-Za-z0-9_.\-/]+|\.sandcastle/[A-Za-z0-9_.\-/]+)"
)
_VLLM_MAX_LEN_RE = re.compile(r"maximum context length (?:is|of)\s+(\d+)\s+tokens", re.IGNORECASE)
_VLLM_INPUT_TOK_RE = re.compile(
    r"(?:contains(?:\s+at\s+least)?\s+(\d+)\s+(?:input\s+)?tokens|requested\s+(\d+)\s+tokens|(\d+)\s+input\s+tokens)",
    re.IGNORECASE,
)
_LLAMACPP_CTX_OVERFLOW_RE = re.compile(
    r"request\s*\((\d+)\s+tokens\)\s+exceeds\s+the\s+available\s+context\s+size\s*\((\d+)\s+tokens\)",
    re.IGNORECASE,
)
_LLAMACPP_N_CTX_RE = re.compile(r'"n_ctx"\s*:\s*(\d+)', re.IGNORECASE)
_LLAMACPP_N_PROMPT_RE = re.compile(r'"n_prompt_tokens"\s*:\s*(\d+)', re.IGNORECASE)

_EPHEMERAL_OVERLAY_PATHS: set[str] = set()
_EPHEMERAL_OVERLAY_LOCK = threading.Lock()
_ACTIVE_OMP_SUBPROCS: set[Tuple[Any, bool]] = set()
_ACTIVE_OMP_SUBPROCS_LOCK = threading.Lock()
_PID_TOK_FILE_RE = re.compile(r"^platodoom-SANDCASTLE_VLLM_API_KEY-(\d+)-.*\.tok$")
_PID_OVERLAY_FILE_RE = re.compile(r"^omp-overlay-(\d+)-.*\.yml$")


def _is_local_pid_alive_omp(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _secure_unlink_file(path_str: str) -> bool:
    """Overwrites the full byte length of `.tok` files with NULs before unlinking (`ERR-20-06`)."""
    if not path_str:
        return False
    if path_str.endswith(".tok"):
        try:
            st = os.stat(path_str)
            if os.path.isfile(path_str):
                wipe_len = max(int(st.st_size), 64)
                with open(path_str, "r+b") as fh:
                    fh.seek(0)
                    fh.write(b"\x00" * wipe_len)
                    fh.flush()
        except OSError:
            pass
    try:
        os.unlink(path_str)
        return True
    except OSError:
        return False


def sweep_orphaned_ephemeral_token_files(
    tmp_dir: Optional[Path | str] = None,
    *,
    legacy_max_age_sec: float = 300.0,
) -> int:
    """
    Reclaims dead-PID `platodoom-SANDCASTLE_VLLM_API_KEY-<pid>-*.tok` and `omp-overlay-<pid>-*.yml`
    files immediately, plus legacy PID-less `.tok` files older than `legacy_max_age_sec` (`ERR-20-06`).
    """
    base_dir = Path(tmp_dir).expanduser() if tmp_dir is not None else Path(tempfile.gettempdir())
    if not base_dir.is_dir():
        return 0
    now = time.time()
    my_pid = os.getpid()
    cleaned = 0
    try:
        entries = list(base_dir.iterdir())
    except OSError:
        return 0
    for entry in entries:
        name = entry.name
        try:
            m_tok = _PID_TOK_FILE_RE.match(name)
            if m_tok:
                owner_pid = int(m_tok.group(1))
                if owner_pid != my_pid and not _is_local_pid_alive_omp(owner_pid):
                    if _secure_unlink_file(str(entry)):
                        cleaned += 1
                continue
            m_ov = _PID_OVERLAY_FILE_RE.match(name)
            if m_ov:
                owner_pid = int(m_ov.group(1))
                if owner_pid != my_pid and not _is_local_pid_alive_omp(owner_pid):
                    if _secure_unlink_file(str(entry)):
                        cleaned += 1
                continue
            if name.startswith("platodoom-SANDCASTLE_VLLM_API_KEY-") and name.endswith(".tok"):
                st = entry.stat()
                if (now - float(st.st_mtime)) >= max(0.0, float(legacy_max_age_sec)):
                    if _secure_unlink_file(str(entry)):
                        cleaned += 1
        except OSError:
            continue
    return cleaned


def _cleanup_registered_overlays() -> None:
    with _EPHEMERAL_OVERLAY_LOCK:
        paths = list(_EPHEMERAL_OVERLAY_PATHS)
        _EPHEMERAL_OVERLAY_PATHS.clear()
    for p in paths:
        _secure_unlink_file(p)


atexit.register(_cleanup_registered_overlays)


def estimate_prompt_tokens(text: str, *, chars_per_token: float = 3.0) -> int:
    """Conservative upper-bound token count for mixed Markdown/code/JSON prompts."""
    if not text:
        return 0
    by_chars = math.ceil(len(text) / max(1.0, float(chars_per_token)))
    by_bytes = math.ceil(len(text.encode("utf-8", errors="replace")) / 3.2)
    return max(by_chars, by_bytes)


def extract_markdown_section_toc(text: str, *, max_depth: int = 3) -> List[Dict[str, Any]]:
    """Extracts fenced-code-block-safe Markdown headings with 1-indexed `[start_line, end_line]` ranges."""
    lines = text.splitlines()
    total_lines = len(lines)
    if total_lines == 0:
        return []

    start_idx = 0
    if lines[0].strip() == "---":
        for idx in range(1, total_lines):
            if lines[idx].strip() in ("---", "..."):
                start_idx = idx + 1
                break

    headings: List[Dict[str, Any]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for idx in range(start_idx, total_lines):
        line = lines[idx]
        m_fence = _MD_FENCE_RE.match(line)
        if m_fence:
            marker = m_fence.group(1)
            trailing = m_fence.group(2).strip()
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                continue
            elif marker[0] == fence_char and len(marker) >= fence_len and not trailing:
                in_fence = False
                fence_char = ""
                fence_len = 0
                continue
        if in_fence:
            continue

        m_head = _MD_HEADING_RE.match(line)
        if m_head:
            level = len(m_head.group(1))
            if level <= max_depth:
                title = m_head.group(2).strip()
                if title:
                    headings.append(
                        {
                            "level": level,
                            "title": title,
                            "start_line": idx + 1,
                            "end_line": total_lines,
                        }
                    )

    for i, item in enumerate(headings):
        end_line = total_lines
        for nxt in headings[i + 1 :]:
            if nxt["level"] <= item["level"]:
                end_line = max(item["start_line"], nxt["start_line"] - 1)
                break
        item["end_line"] = end_line
        item["est_tokens"] = estimate_prompt_tokens("\n".join(lines[item["start_line"] - 1 : end_line]))

    return headings


def extract_referenced_paths(text: str, *, limit: int = 24) -> List[str]:
    """Extracts unique Sandcastle/wayfinder/handoff/spec file paths referenced in a prompt."""
    seen: set[str] = set()
    out: List[str] = []
    for match in _REF_PATH_RE.finditer(text):
        p = match.group(0).rstrip(".,;:)`'\"")
        if not p or p in seen or "{{" in p or "*" in p:
            continue
        seen.add(p)
        out.append(p)
        if len(out) >= limit:
            break
    return out


def parse_vllm_context_overflow_error(error_text: str) -> Optional[Dict[str, int]]:
    """Parses upstream vLLM or llama.cpp (`exceed_context_size_error`) HTTP 400 maximum-context-length errors."""
    raw = str(error_text or "")
    m_max = _VLLM_MAX_LEN_RE.search(raw)
    if m_max:
        max_len = int(m_max.group(1))
        m_in = _VLLM_INPUT_TOK_RE.search(raw)
        if m_in:
            in_tok = int(next(g for g in m_in.groups() if g is not None))
        else:
            in_tok = max_len + 1
        return {"max_model_len": max_len, "input_tokens": in_tok}

    m_llama = _LLAMACPP_CTX_OVERFLOW_RE.search(raw)
    if m_llama:
        return {"max_model_len": int(m_llama.group(2)), "input_tokens": int(m_llama.group(1))}

    if "exceed_context_size_error" in raw.lower() or ("n_ctx" in raw and "n_prompt_tokens" in raw):
        m_nctx = _LLAMACPP_N_CTX_RE.search(raw)
        m_nprompt = _LLAMACPP_N_PROMPT_RE.search(raw)
        if m_nctx:
            max_len = int(m_nctx.group(1))
            in_tok = int(m_nprompt.group(1)) if m_nprompt else max_len + 1
            return {"max_model_len": max_len, "input_tokens": in_tok}
    return None


def write_ephemeral_omp_config_overlay(
    compaction_cfg: Mapping[str, Any],
    *,
    extra_sections: Optional[Mapping[str, Any]] = None,
) -> Path:
    """Writes a unique per-invocation `omp --config` YAML overlay without touching `~/.omp/agent/config.yml`."""
    payload: Dict[str, Any] = {"compaction": dict(compaction_cfg)}
    if extra_sections:
        for k, v in extra_sections.items():
            if isinstance(v, Mapping):
                payload[str(k)] = dict(v)
            else:
                payload[str(k)] = v
    rendered = _serialize_models_yml(payload)
    tmp_fh = tempfile.NamedTemporaryFile(
        mode="w",
        prefix=f"omp-overlay-{os.getpid()}-",
        suffix=".yml",
        delete=False,
        encoding="utf-8",
    )
    try:
        tmp_fh.write(rendered)
        tmp_fh.flush()
        tmp_path = Path(tmp_fh.name)
    finally:
        tmp_fh.close()
    try:
        os.chmod(tmp_path, 0o600)
    except OSError:
        pass
    with _EPHEMERAL_OVERLAY_LOCK:
        _EPHEMERAL_OVERLAY_PATHS.add(str(tmp_path))
    return tmp_path


def _unlink_ephemeral_overlay(overlay_path: Optional[Path]) -> None:
    if overlay_path is None:
        return
    p_str = str(overlay_path)
    with _EPHEMERAL_OVERLAY_LOCK:
        _EPHEMERAL_OVERLAY_PATHS.discard(p_str)
    try:
        os.unlink(p_str)
    except OSError:
        pass


def _write_ephemeral_api_key_file(api_key: str) -> Path:
    """Writes a `0o600` PID-tagged ephemeral token file outside workspace/agent_dir for `omp` `!cat` auth (`ERR-11`, `ERR-20-06`).

    Filename prefix embeds `SANDCASTLE_VLLM_API_KEY` + current PID (zero raw secret in path or `models.yml`).
    """
    try:
        sweep_orphaned_ephemeral_token_files()
    except Exception:
        pass
    tmp_fh = tempfile.NamedTemporaryFile(
        mode="w",
        prefix=f"platodoom-SANDCASTLE_VLLM_API_KEY-{os.getpid()}-",
        suffix=".tok",
        delete=False,
        encoding="utf-8",
    )
    try:
        tmp_fh.write(str(api_key))
        tmp_fh.flush()
        tok_path = Path(tmp_fh.name)
    finally:
        tmp_fh.close()
    try:
        os.chmod(tok_path, 0o600)
    except OSError:
        pass
    with _EPHEMERAL_OVERLAY_LOCK:
        _EPHEMERAL_OVERLAY_PATHS.add(str(tok_path))
    return tok_path


def _unlink_ephemeral_api_key_file(token_path: Optional[Path]) -> None:
    if token_path is None:
        return
    p_str = str(token_path)
    with _EPHEMERAL_OVERLAY_LOCK:
        _EPHEMERAL_OVERLAY_PATHS.discard(p_str)
    _secure_unlink_file(p_str)


def _prepare_omp_api_key_auth(api_key: str) -> Tuple[str, Optional[Path], bool]:
    """Returns `(api_key_expr, ephemeral_token_path, inject_api_key_env)`.

    For real non-empty bearer secrets, creates a `0o600` ephemeral token file so `omp` reads it once
    via `!cat <path>` while `SANDCASTLE_VLLM_API_KEY` stays completely unset in `omp`/bash/eval env.
    """
    clean = str(api_key or "").strip()
    if not clean or clean == "EMPTY":
        return "SANDCASTLE_VLLM_API_KEY", None, True
    tok_path = _write_ephemeral_api_key_file(clean)
    return f"!cat {shlex.quote(str(tok_path))}", tok_path, False


class _StepReasoningAccumulator:
    """Preserves unambiguous step boundaries across multi-step tool reasoning (`ERR-11`)."""

    def __init__(self) -> None:
        self.steps: List[str] = []
        self._current_chunks: List[str] = []

    def add_delta(self, delta: str) -> None:
        if isinstance(delta, str) and delta:
            self._current_chunks.append(delta)

    def flush_step(self) -> None:
        if not self._current_chunks:
            return
        text = "".join(self._current_chunks).strip()
        self._current_chunks.clear()
        if text:
            if not self.steps or self.steps[-1] != text:
                self.steps.append(text)

    def merge_message_thinking(self, joined_think: str) -> None:
        if self._current_chunks:
            self.flush_step()
            return
        clean = str(joined_think or "").strip()
        if not clean:
            return
        if not self.steps or self.steps[-1] != clean:
            self.steps.append(clean)

    def joined_text(self) -> Optional[str]:
        self.flush_step()
        if not self.steps:
            return None
        return "\n\n---\n\n".join(self.steps)


_OMP_SANDCASTLE_DISABLED_PROVIDERS: Tuple[str, ...] = (
    "ollama",
    "lm-studio",
    "llama.cpp",
    "google-antigravity",
    "google-gemini-cli",
    "openai-codex",
    "abliteration",
    "aiand",
    "aimlapi",
    "alibaba-coding-plan",
    "alibaba-token-plan",
    "amazon-bedrock",
    "anthropic",
    "apple",
    "azure",
    "azure-openai-responses",
    "baseten",
    "bedrock-mantle",
    "bifrost",
    "cerebras",
    "charm-hyper",
    "chutes",
    "cline-pass",
    "cloudflare-ai-gateway",
    "cloudflare-workers-ai",
    "commandcode",
    "coralbricks",
    "coreweave",
    "cursor",
    "deepinfra",
    "deepseek",
    "devin",
    "factory-droid",
    "firepass",
    "fireworks",
    "fireworks-ai",
    "github-copilot",
    "gitlab-duo-agent",
    "gmi-cloud",
    "google",
    "google-vertex",
    "groq",
    "helmcode",
    "huggingface",
    "inception",
    "kilo",
    "kimi-code",
    "liquid",
    "litellm",
    "local",
    "meta",
    "minimax",
    "minimax-cn",
    "minimax-cn-coding-plan",
    "minimax-code",
    "minimax-code-cn",
    "minimax-coding-plan",
    "mistral",
    "modal",
    "modular",
    "moonshot",
    "moonshotai",
    "muse-code",
    "nace",
    "nano-gpt",
    "nanogpt",
    "novita",
    "nvidia",
    "ollama-cloud",
    "openai",
    "opencode",
    "opencode-go",
    "opencode-zen",
    "openrouter",
    "otari",
    "qianfan",
    "qwen-portal",
    "sakana",
    "sambanova",
    "scaleway",
    "siliconflow",
    "siliconflow-cn",
    "singularityapi-dev",
    "singularityapi-tech",
    "stepfun",
    "synthetic",
    "together",
    "togetherai",
    "typesafe",
    "umans",
    "umans-ai",
    "venice",
    "vercel-ai-gateway",
    "vllm",
    "wafer-serverless",
    "wandb",
    "web",
    "xai",
    "xai-oauth",
    "xiaomi",
    "xiaomi-token-plan-ams",
    "xiaomi-token-plan-cn",
    "xiaomi-token-plan-sgp",
    "yolo-auto",
    "zai",
    "zenmux",
    "zhipu-coding-plan",
    "zhipuai-coding-plan",
)


def _build_omp_overlay_sections(
    *,
    provider_name: str,
    disable_mcp: bool,
    want_host_mcp_bridge: bool,
    has_browser_mcp: bool,
    mcp_startup_ms: int,
    auto_approve: bool,
    session_approved_tools: Optional[Sequence[str]],
    persistent_rpc: bool,
) -> Dict[str, Any]:
    """Builds shared `omp --config` overlay sections covering `ERR-01`, `ERR-02`, `ERR-03`, `ERR-09`, and `ERR-20-05`."""
    overlay_extra: Dict[str, Any] = {}

    # ERR-09 & ERR-20-05: Eliminate localhost ECONNREFUSED probes AND 9 MB / 38-provider cache churn on sandcastle
    if provider_name == "sandcastle":
        overlay_extra["disabledProviders"] = list(_OMP_SANDCASTLE_DISABLED_PROVIDERS)

    # ERR-03: In one-shot non-persistent turns, force synchronous execution so bg_* jobs are never orphaned
    if not persistent_rpc:
        overlay_extra["async"] = {"enabled": False}
        overlay_extra["bash"] = {"autoBackground": {"enabled": False}}

    if disable_mcp:
        overlay_extra["mcp"] = {"enableProjectConfig": False}
    elif want_host_mcp_bridge:
        overlay_extra["mcp"] = {"startupTimeoutMs": int(mcp_startup_ms)}
        if has_browser_mcp:
            # Prevent omp's built-in eval browser prelude from filtering out bridged playwright/puppeteer MCPs.
            overlay_extra["browser"] = {"enabled": False}

    # ERR-01: Built-in eval browser prelude approval policy
    approval_overrides: Dict[str, str] = {}
    if not disable_mcp and not has_browser_mcp and auto_approve:
        approval_overrides["browser"] = "allow"
    if session_approved_tools and not auto_approve and not disable_mcp:
        for t in session_approved_tools:
            clean_t = str(t).strip()
            if clean_t:
                approval_overrides[clean_t] = "allow"
    if approval_overrides:
        overlay_extra.setdefault("tools", {})["approval"] = approval_overrides

    return overlay_extra


def _extract_preserved_header_and_workflow(
    prompt_text: str,
    toc: Sequence[Mapping[str, Any]],
) -> Tuple[str, str, str]:
    """Extracts (opening role header, workflow/completion instructions, closing tail snippet) for pointer prompts."""
    lines = prompt_text.splitlines()
    total_lines = len(lines)
    header_end = 0
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < total_lines and lines[idx].strip() not in ("---", "..."):
            idx += 1
        if idx < total_lines:
            idx += 1
        header_end = idx

    # Capture role heading / brief lines until first `## Input Context` or blank-bounded summary
    extra_lines: List[str] = []
    for j in range(header_end, min(total_lines, header_end + 12)):
        ln = lines[j]
        if re.match(r"^[ ]{0,3}##\s+Input\s+Context\b", ln, re.IGNORECASE):
            extra_lines.append(ln)
            break
        if len(ln) > 220:
            break
        extra_lines.append(ln)
    header_block = "\n".join(lines[:header_end] + extra_lines).strip()
    if len(header_block) > 700:
        header_block = header_block[:700].rstrip()

    # Preserve verbatim Workflow / Handoff / Deliverables section if present
    workflow_chunks: List[str] = []
    for item in toc:
        title_low = str(item.get("title") or "").strip().lower()
        if any(kw in title_low for kw in ("workflow", "handoff", "deliverable", "completion", "instructions")):
            if int(item.get("level", 2)) <= 2:
                s_l = max(1, int(item["start_line"]))
                e_l = min(total_lines, int(item["end_line"]))
                chunk = "\n".join(lines[s_l - 1 : e_l]).strip()
                if chunk and chunk not in workflow_chunks:
                    workflow_chunks.append(chunk)
    workflow_block = "\n\n".join(workflow_chunks).strip()

    # Capture compact closing tail snippet (preserves trailing user directives / markers)
    non_empty_tail = [ln.strip() for ln in lines[-6:] if ln.strip()]
    tail_block = ""
    if non_empty_tail:
        candidate_tail = "\n".join(non_empty_tail[-3:])
        if len(candidate_tail) > 260:
            candidate_tail = candidate_tail[-260:].lstrip()
        if candidate_tail and candidate_tail not in workflow_block and candidate_tail not in header_block:
            tail_block = candidate_tail

    return header_block, workflow_block, tail_block


def prepare_preflight_prompt(
    prompt_text: str,
    work_dir: Path,
    context_profile: Mapping[str, Any],
    *,
    budget_override_tokens: Optional[int] = None,
) -> Dict[str, Any]:
    """Measures Turn-0 prompt tokens against `B_turn0` and deterministically offloads oversized context in <= 50ms."""
    t0 = time.perf_counter()
    chars_per_token = float(context_profile.get("chars_per_token") or 3.0)
    eff_budget = (
        int(budget_override_tokens)
        if (budget_override_tokens is not None and int(budget_override_tokens) > 0)
        else int(context_profile.get("max_turn0_prompt_tokens") or 2048)
    )
    est_tokens = estimate_prompt_tokens(prompt_text, chars_per_token=chars_per_token)
    if est_tokens <= eff_budget:
        return {
            "offloaded": False,
            "effective_prompt": prompt_text,
            "estimated_tokens": est_tokens,
            "turn0_budget_tokens": eff_budget,
            "compacted_tokens": est_tokens,
            "dossier_path": None,
            "dossier_rel_path": None,
            "section_count": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    # Deterministically offload verbatim prompt into worktree-local gitignored transient dossier
    base_dir = Path(work_dir).resolve()
    tmp_dir = base_dir / ".sandcastle" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    dossier_name = f"omp-context-{os.getpid()}-{uuid.uuid4().hex[:8]}.md"
    dossier_path = tmp_dir / dossier_name
    dossier_rel_path = f".sandcastle/tmp/{dossier_name}"

    fd, stage_name = tempfile.mkstemp(dir=str(tmp_dir), prefix=".omp-context-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(prompt_text)
        os.replace(stage_name, str(dossier_path))
    except Exception:
        try:
            if os.path.exists(stage_name):
                os.unlink(stage_name)
        except OSError:
            pass
        raise

    total_lines = len(prompt_text.splitlines())
    toc = extract_markdown_section_toc(prompt_text, max_depth=3)
    ref_paths = extract_referenced_paths(prompt_text, limit=18)
    header_block, workflow_block, tail_block = _extract_preserved_header_and_workflow(prompt_text, toc)

    target_cap = max(384, int(math.floor(eff_budget * 0.85)))
    live_ctx = int(context_profile.get("context_window") or 16384)

    def _render_pointer(max_toc: int, max_wf_chars: int, max_refs: int) -> str:
        parts: List[str] = []
        if header_block:
            parts.append(header_block)
        parts.append(
            "## Pre-Flight Offloaded Context Dossier\n"
            f"The full expanded Turn-0 prompt (~{est_tokens} est. tokens, {total_lines} lines) exceeded the safe "
            f"Turn-0 input budget ({eff_budget} tokens for live `max_model_len={live_ctx}`). "
            f"The complete verbatim context has been saved to `{dossier_rel_path}` (gitignored; do NOT commit it).\n"
            f"Read only the needed line ranges via inline path selectors `read(path=\"{dossier_rel_path}:<start>-<end>\")` "
            "or directly inspect referenced workspace files with `grep` / ranged `read`."
        )
        if toc and max_toc > 0:
            toc_lines = ["### Dossier Section Index", "| Section | Lines | Est. Tokens |", "| :--- | :--- | ---: |"]
            for h in toc[:max_toc]:
                indent = "  " * max(0, int(h["level"]) - 1)
                title_clean = str(h["title"]).replace("|", "\\|").replace("\n", " ").strip()[:84]
                toc_lines.append(
                    f"| {indent}H{h['level']} {title_clean} | `[L{h['start_line']}-L{h['end_line']}]` | ~{h['est_tokens']} |"
                )
            if len(toc) > max_toc:
                toc_lines.append(f"_+{len(toc) - max_toc} more sections in `{dossier_rel_path}`._")
            parts.append("\n".join(toc_lines))
        if ref_paths and max_refs > 0:
            parts.append(
                "### Referenced Workspace Files\n"
                + "\n".join(f"- `{p}`" for p in ref_paths[:max_refs])
            )
        if workflow_block and max_wf_chars > 0:
            wf_txt = workflow_block if len(workflow_block) <= max_wf_chars else (workflow_block[:max_wf_chars].rstrip() + "\n...(read full workflow from dossier)")
            parts.append(wf_txt)
        if tail_block:
            parts.append(f"### Closing Directive\n{tail_block}")
        return "\n\n".join(parts).strip() + "\n"

    pointer_prompt = _render_pointer(20, 2200, 14)
    if estimate_prompt_tokens(pointer_prompt, chars_per_token=chars_per_token) > target_cap:
        for toc_lim, wf_lim, ref_lim in (
            (12, 1400, 10),
            (8, 900, 8),
            (5, 500, 6),
            (3, 250, 4),
            (0, 0, 0),
        ):
            cand = _render_pointer(toc_lim, wf_lim, ref_lim)
            pointer_prompt = cand
            if estimate_prompt_tokens(cand, chars_per_token=chars_per_token) <= target_cap:
                break

    if estimate_prompt_tokens(pointer_prompt, chars_per_token=chars_per_token) > target_cap:
        max_chars = max(512, int(target_cap * chars_per_token) - 240)
        suffix = f"\n\n### Closing Directive\n{tail_block}\n" if tail_block else "\n"
        pointer_prompt = pointer_prompt[: max(256, max_chars - len(suffix))].rstrip() + suffix
        # Guard against dense multi-byte UTF-8 (e.g. CJK/emoji) where UTF-8 byte tokens exceed char ratio
        for _ in range(8):
            cur_tok = estimate_prompt_tokens(pointer_prompt, chars_per_token=chars_per_token)
            if cur_tok <= target_cap or len(pointer_prompt) <= 128:
                break
            ratio = (target_cap * 0.92) / float(max(1, cur_tok))
            next_len = max(128, int(len(pointer_prompt) * ratio))
            pointer_prompt = pointer_prompt[:next_len].rstrip() + "\n"

    compacted_tokens = estimate_prompt_tokens(pointer_prompt, chars_per_token=chars_per_token)
    return {
        "offloaded": True,
        "effective_prompt": pointer_prompt,
        "estimated_tokens": est_tokens,
        "turn0_budget_tokens": eff_budget,
        "compacted_tokens": compacted_tokens,
        "dossier_path": str(dossier_path),
        "dossier_rel_path": dossier_rel_path,
        "section_count": len(toc),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


SANDCASTLE_PROMISE_COMPLETE = "<promise>COMPLETE</promise>"
_YAML_FRONTMATTER_NAME_RE = re.compile(r"^---\s*\n[\s\S]*?^name:\s*([A-Za-z0-9_.-]+)\s*$", re.MULTILINE)
_PROMPT_RUN_ID_RE = re.compile(r"\bRun:\s*`?([A-Za-z0-9_-]+)`?")
_PROMPT_BRANCH_RE = re.compile(r"\bBranch:\s*`?([^`,\s\)]+)`?")
_WRITE_HANDOFF_PATH_RE = re.compile(
    r"(?:\bwrite\b|\band\b)\s+`?(handoff/[A-Za-z0-9_./-]+\.txt)`?",
    re.IGNORECASE,
)


def extract_sandcastle_completion_contract(
    prompt_text: str,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Extracts the Sandcastle handoff manifest & `<promise>COMPLETE</promise>` completion contract from a prompt.

    Returns `None` for non-Sandcastle interactive/ad-hoc prompts so ordinary `omp`/`platodoom` turns are untouched.
    """
    raw = str(prompt_text or "")
    eff_env = env if env is not None else os.environ

    # Explicit non-Sandcastle internal RSI prompts must never be hijacked by Sandcastle close-out rules.
    if "<!-- RSI_INTERNAL_AGENT:" in raw[:500] and not str(eff_env.get("SANDCASTLE_AGENT_ID") or "").strip():
        return None

    has_promise_directive = SANDCASTLE_PROMISE_COMPLETE in raw

    agent_id = ""
    m_name = _YAML_FRONTMATTER_NAME_RE.search(raw[:1200])
    if m_name:
        agent_id = m_name.group(1).strip()
    if not agent_id:
        agent_id = str(eff_env.get("SANDCASTLE_AGENT_ID") or "").strip()

    run_id = ""
    m_run = _PROMPT_RUN_ID_RE.search(raw[:2400])
    if m_run:
        run_id = m_run.group(1).strip()
    if not run_id:
        run_id = str(eff_env.get("SANDCASTLE_RUN_ID") or "").strip()

    branch = ""
    m_branch = _PROMPT_BRANCH_RE.search(raw[:2400])
    if m_branch:
        branch = m_branch.group(1).strip()

    handoff_paths: List[str] = []
    seen_handoffs: set[str] = set()
    closing_lines: List[str] = []
    for line in raw.splitlines():
        low = line.lower()
        if "handoff/" in low or "complete</promise>" in low or "blackboard done" in low:
            closing_lines.append(line)
        if "write" not in low or "handoff/" not in low:
            continue
        for m_h in _WRITE_HANDOFF_PATH_RE.finditer(line):
            rel = m_h.group(1).strip().rstrip(".,;:)`'\"")
            if not rel or "prior-iteration/" in rel or "{{" in rel or "*" in rel:
                continue
            if rel not in seen_handoffs:
                seen_handoffs.add(rel)
                handoff_paths.append(rel)

    has_sandcastle_identity = bool(
        agent_id
        or run_id
        or branch
        or str(eff_env.get("SANDCASTLE_BLACKBOARD_URL") or "").strip()
    )
    if not has_sandcastle_identity:
        return None

    if not has_promise_directive and not (agent_id and run_id and handoff_paths):
        return None

    closing_blob = "\n".join(closing_lines)
    requires_blackboard_done = (
        ("blackboard done" in closing_blob.lower())
        and agent_id not in ("branch-merger", "merger")
        and (bool(str(eff_env.get("SANDCASTLE_BLACKBOARD_URL") or "").strip()) or "blackboard done" in raw.lower())
    )
    requires_commit = bool(re.search(r"\bcommit\b", closing_blob, re.IGNORECASE))

    return {
        "agent_id": agent_id or "sandcastle-agent",
        "run_id": run_id or None,
        "branch": branch or None,
        "handoff_paths": handoff_paths,
        "requires_blackboard_done": requires_blackboard_done,
        "requires_commit": requires_commit,
        "promise_token": SANDCASTLE_PROMISE_COMPLETE,
    }


def build_pinned_completion_system_addendum(contract: Mapping[str, Any]) -> str:
    """Builds a concise, compaction-proof `--append-system-prompt` completion contract for Sandcastle turns."""
    agent_id = str(contract.get("agent_id") or "sandcastle-agent")
    run_id = str(contract.get("run_id") or "").strip()
    handoff_paths = [str(p) for p in (contract.get("handoff_paths") or []) if str(p).strip()]
    promise_tok = str(contract.get("promise_token") or SANDCASTLE_PROMISE_COMPLETE)

    lines: List[str] = [
        "SANDCASTLE COMPLETION CONTRACT (PINNED — SURVIVES COMPACTION):",
        f"- Role: {agent_id}" + (f" | Run: {run_id}" if run_id else ""),
    ]
    if handoff_paths:
        paths_str = ", ".join(f"`{p}`" for p in handoff_paths)
        lines.append(f"- Required handoff file(s): {paths_str} (EXACT path; never use `HANDOFF.md`).")
    close_steps: List[str] = []
    if contract.get("requires_blackboard_done"):
        close_steps.append("`blackboard done`")
    if contract.get("requires_commit"):
        close_steps.append("`git add` + `git commit`")
    close_steps.append(f"end final reply with `{promise_tok}`")
    lines.append("- Close-out: " + ", ".join(close_steps) + ".")
    lines.append(
        f"- COMPACTION & ANTI-THRASH RULE: Keep goal, modified files, exact handoff path(s), and `{promise_tok}` in every summary. Once verified, stop rebuilding and close out immediately."
    )
    return "\n".join(lines)


def _check_worktree_uncommitted_changes(work_dir: Path) -> bool:
    """Returns True if `work_dir` is a git worktree with non-transient uncommitted changes."""
    if not (work_dir / ".git").exists():
        return False
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode != 0:
            return False
        for raw_line in proc.stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            path_part = re.sub(r"^[MADRCU?!]{1,2}\s+", "", line).strip()
            if path_part.startswith(".sandcastle/tmp/") or path_part == ".sandcastle/tmp" or path_part.startswith("logs/"):
                continue
            return True
    except Exception:
        return False
    return False


def evaluate_sandcastle_completion(
    work_dir: Path,
    response_text: str,
    contract: Mapping[str, Any],
) -> Dict[str, Any]:
    """Objectively evaluates whether the agent satisfied the Sandcastle handoff manifest & promise completion contract."""
    promise_tok = str(contract.get("promise_token") or SANDCASTLE_PROMISE_COMPLETE)
    has_promise = promise_tok in str(response_text or "")
    missing_handoffs: List[str] = []
    for rel in contract.get("handoff_paths") or []:
        rel_s = str(rel).strip()
        if not rel_s:
            continue
        fp = (work_dir / rel_s).resolve()
        if not fp.is_file() or fp.stat().st_size == 0:
            missing_handoffs.append(rel_s)
    uncommitted = bool(contract.get("requires_commit")) and _check_worktree_uncommitted_changes(work_dir)
    satisfied = has_promise and len(missing_handoffs) == 0
    return {
        "satisfied": satisfied,
        "has_promise": has_promise,
        "missing_handoffs": missing_handoffs,
        "uncommitted_changes": uncommitted,
    }


def build_completion_closeout_prompt(
    contract: Mapping[str, Any],
    evaluation: Mapping[str, Any],
) -> str:
    """Builds a targeted, bounded close-out checklist prompt for the single `--resume`/`--continue` recovery turn."""
    promise_tok = str(contract.get("promise_token") or SANDCASTLE_PROMISE_COMPLETE)
    missing_handoffs = [str(p) for p in (evaluation.get("missing_handoffs") or []) if str(p).strip()]
    steps: List[str] = []
    step_num = 1
    if missing_handoffs:
        paths_str = ", ".join(f"`{p}`" for p in missing_handoffs)
        steps.append(
            f"{step_num}. Write the required handoff manifest file(s): {paths_str} listing every created/modified file (one path per line). Do NOT write `HANDOFF.md` instead."
        )
        step_num += 1
    if contract.get("requires_blackboard_done"):
        steps.append(f"{step_num}. Run `blackboard done` (ignore only if no Blackboard server is active).")
        step_num += 1
    if evaluation.get("uncommitted_changes") or (contract.get("requires_commit") and missing_handoffs):
        steps.append(f"{step_num}. Stage and commit your work (including the handoff file) with `git add` and `git commit`.")
        step_num += 1
    steps.append(f"{step_num}. End your final reply with the exact literal tag `{promise_tok}`.")
    return (
        "CLOSE-OUT CHECKLIST (YOUR IMPLEMENTATION/PLANNING WORK IS ALREADY COMPLETE — DO NOT RE-IMPLEMENT OR RE-VERIFY PASSING CODE):\n"
        "You stopped without completing the mandatory Sandcastle close-out contract.\n"
        "Execute ONLY these remaining steps right now:\n"
        + "\n".join(steps)
    )


_NON_BLOCKING_RPC_UI_METHODS: frozenset[str] = frozenset(
    {
        "notify",
        "setStatus",
        "setWidget",
        "setTitle",
        "set_editor_text",
        "setEditorText",
        "cancel",
        "open_url",
    }
)
_SESSION_APPROVAL_OPTION_RE = re.compile(r"^Approve\s+(.+?)\s+for\s+this\s+session$", re.IGNORECASE)


def classify_omp_select_options(options: Sequence[str]) -> Dict[str, Optional[str]]:
    """Extracts approve-once, approve-session, and deny option labels from an omp RPC `select` request."""
    opts = [str(o) for o in options if str(o).strip()]
    approve_once: Optional[str] = None
    approve_session: Optional[str] = None
    deny_opt: Optional[str] = None

    for opt in opts:
        low = opt.strip().lower()
        if low in ("deny", "reject", "no", "cancel"):
            deny_opt = opt
        elif "for this session" in low:
            if approve_session is None:
                approve_session = opt
        elif low in ("approve", "approve once", "allow", "allow once", "yes"):
            if approve_once is None:
                approve_once = opt

    if approve_once is None:
        for opt in opts:
            if opt not in (approve_session, deny_opt):
                approve_once = opt
                break

    return {
        "approve_once": approve_once,
        "approve_session": approve_session,
        "deny": deny_opt,
    }


def extract_session_approved_tool_from_option(option_label: str) -> Optional[str]:
    """Returns the tool/subject name when `option_label` is an omp session-scope approval choice."""
    m = _SESSION_APPROVAL_OPTION_RE.match(str(option_label or "").strip())
    if not m:
        return None
    subj = m.group(1).strip()
    return subj or None


def adapt_confirm_fn_to_omp_approval_handler(
    confirm_fn: Callable[..., Any],
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """Adapts a simple `confirm_fn(prompt_msg) -> bool | str` callback into an omp RPC UI approval handler."""

    def _handler(req: Dict[str, Any]) -> Dict[str, Any]:
        method = str(req.get("method") or "")
        if method == "select":
            title = str(req.get("title") or "Approve tool call")
            options = [str(o) for o in (req.get("options") or [])]
            classified = classify_omp_select_options(options)
            try:
                raw_ans = confirm_fn(title)
            except EOFError:
                return {"value": classified["deny"]} if classified["deny"] else {"cancelled": True}

            if isinstance(raw_ans, bool):
                if raw_ans and classified["approve_once"]:
                    return {"value": classified["approve_once"]}
                return {"value": classified["deny"]} if classified["deny"] else {"cancelled": True}

            if isinstance(raw_ans, str):
                cleaned = raw_ans.strip()
                low = cleaned.lower()
                if cleaned in options:
                    return {"value": cleaned}
                if low in ("a", "always"):
                    chosen = classified["approve_session"] or classified["approve_once"]
                    if chosen:
                        return {"value": chosen}
                if low in ("y", "yes", "approve"):
                    if classified["approve_once"]:
                        return {"value": classified["approve_once"]}
                return {"value": classified["deny"]} if classified["deny"] else {"cancelled": True}

            return {"value": classified["deny"]} if classified["deny"] else {"cancelled": True}

        if method == "confirm":
            title = str(req.get("title") or "").strip()
            msg = str(req.get("message") or "").strip()
            prompt_text = f"{title}\n{msg}".strip() if (title and msg) else (title or msg or "Confirm action")
            try:
                raw_ans = confirm_fn(prompt_text)
            except EOFError:
                return {"confirmed": False}
            if isinstance(raw_ans, str):
                confirmed = raw_ans.strip().lower() in ("y", "yes", "true", "1")
            else:
                confirmed = bool(raw_ans)
            return {"confirmed": confirmed}

        return {"cancelled": True}

    return _handler


def _wait_proc_safe(proc: Any, timeout: Optional[float] = None) -> int:
    if timeout is None:
        return int(proc.wait())
    try:
        return int(proc.wait(timeout=timeout))
    except TypeError:
        return int(proc.wait())


_ALLOW_TOOL_TITLE_RE = re.compile(r"^\s*Allow\s+tool\s*:\s*([A-Za-z0-9_.:-]+)\s*$", re.IGNORECASE)
_APPROVAL_URL_RE = re.compile(r"https?://[^\s'\"`<>)\]]+", re.IGNORECASE)
_BROWSER_OP_RE = re.compile(
    r"\b(?:browser\.(?:open|close|newTab|tabs)|(?:tab|page)\.(?:goto|evaluate|title|click|type|fill|screenshot|close|waitFor|content|text|querySelector|url))\b"
)


def _enrich_omp_approval_request(
    ev: Mapping[str, Any],
    pending_tool_calls: Mapping[str, Tuple[str, Any]],
) -> Tuple[Dict[str, Any], Optional[str], Optional[str], Optional[str]]:
    """
    Enriches opaque single-line `Allow tool: <name>` (especially `browser`) approval prompts with
    target URLs, browser actions, concise eval code excerpt, and a session-approval option (`ERR-20-03C`).

    Returns `(enriched_req, subject_tool_name, orig_approve_once_label, synthetic_session_option_label)`.
    """
    enriched: Dict[str, Any] = dict(ev)
    method = str(ev.get("method") or "")
    raw_title = str(ev.get("title") or "").strip()
    first_line = raw_title.splitlines()[0].strip() if raw_title else ""
    m_tool = _ALLOW_TOOL_TITLE_RE.match(first_line)
    subject_tool: Optional[str] = m_tool.group(1).strip() if m_tool else None

    raw_options = [str(o) for o in (ev.get("options") or [])]
    classified = classify_omp_select_options(raw_options)
    orig_approve_once = classified.get("approve_once")
    synthetic_session_option: Optional[str] = None

    if method != "select" or not subject_tool:
        return enriched, subject_tool, orig_approve_once, None

    new_options = list(raw_options)
    if classified.get("approve_session") is None and orig_approve_once:
        synthetic_session_option = f"Approve {subject_tool} for this session"
        deny_opt = classified.get("deny")
        if deny_opt and deny_opt in new_options:
            insert_idx = new_options.index(deny_opt)
            new_options.insert(insert_idx, synthetic_session_option)
        else:
            new_options.append(synthetic_session_option)
        enriched["options"] = new_options

    # Enrich opaque browser (or single-line) prompts using active pending eval/tool call arguments
    if subject_tool.lower() == "browser" or ("\n" not in raw_title and pending_tool_calls):
        code_snippets: List[str] = []
        for p_name, p_args in pending_tool_calls.values():
            p_low = str(p_name or "").strip().lower()
            if subject_tool.lower() == "browser" and p_low not in ("eval", "javascript", "js", "python", "browser"):
                continue
            if isinstance(p_args, Mapping):
                for key in ("code", "script", "expression", "command", "url"):
                    val = p_args.get(key)
                    if isinstance(val, str) and val.strip():
                        code_snippets.append(val.strip())
            elif isinstance(p_args, str) and p_args.strip():
                code_snippets.append(p_args.strip())

        if code_snippets:
            joined = "\n".join(code_snippets)
            urls: List[str] = []
            for u in _APPROVAL_URL_RE.findall(joined):
                clean_u = u.rstrip(".,;:")
                if clean_u and clean_u not in urls:
                    urls.append(clean_u)
            ops: List[str] = []
            for op in _BROWSER_OP_RE.findall(joined):
                if op not in ops:
                    ops.append(op)
            preview = " ".join(code_snippets[-1].split())
            if len(preview) > 240:
                preview = preview[:237].rstrip() + "..."
            detail_lines: List[str] = [raw_title]
            if urls:
                detail_lines.append(f"  Target URL(s): {', '.join(urls[:4])}")
            if ops:
                detail_lines.append(f"  Action(s): {', '.join(ops[:6])}")
            if preview:
                detail_lines.append(f"  Eval preview: {preview}")
            if len(detail_lines) > 1:
                enriched["title"] = "\n".join(detail_lines)

    return enriched, subject_tool, orig_approve_once, synthetic_session_option


def _extract_eval_subcall_errors(tool_name: str, result: Any) -> List[Dict[str, str]]:
    """
    Inspects `omp` tool execution `result["details"]` (`cells[*].statusEvents`, `displayOutputs`,
    and top-level error flags) to catch failed nested MCP/tool calls inside Python/JS `eval`
    that otherwise return `isError: false` (`ERR-20-07A`).
    """
    if not isinstance(result, Mapping):
        return []
    details = result.get("details")
    if not isinstance(details, Mapping):
        return []

    found: List[Dict[str, str]] = []
    seen: set[Tuple[str, str]] = set()

    def _add(op_val: Any, err_val: Any) -> None:
        op_s = str(op_val or tool_name or "eval_subcall").strip()
        err_s = str(err_val or "subcall failed").strip()
        key = (op_s, err_s)
        if key not in seen:
            seen.add(key)
            found.append({"op": op_s, "error": err_s})

    def _scan_items(items: Any, default_op: str) -> None:
        if not isinstance(items, list):
            return
        for item in items:
            if not isinstance(item, Mapping):
                continue
            if item.get("hasError") is True or item.get("isError") is True:
                op = item.get("op") or item.get("tool") or item.get("name") or default_op
                err = item.get("error") or item.get("message") or item.get("text") or "nested eval call failed"
                _add(op, err)

    cells = details.get("cells")
    if isinstance(cells, list):
        for cell in cells:
            if not isinstance(cell, Mapping):
                continue
            before_cnt = len(found)
            _scan_items(cell.get("statusEvents"), "eval_status_event")
            _scan_items(cell.get("displayOutputs"), "eval_display_output")
            exit_code = cell.get("exitCode")
            if len(found) == before_cnt and (
                cell.get("hasError") is True
                or cell.get("isError") is True
                or (isinstance(exit_code, int) and not isinstance(exit_code, bool) and exit_code != 0)
            ):
                _add(
                    "eval_cell",
                    cell.get("error")
                    or cell.get("stderr")
                    or f"eval cell exited with code {exit_code}",
                )

    _scan_items(details.get("statusEvents"), "eval_status_event")
    _scan_items(details.get("displayOutputs"), "eval_display_output")

    if not found and (details.get("hasError") is True or details.get("isError") is True):
        _add(
            details.get("op") or tool_name or "eval",
            details.get("error") or details.get("message") or "nested eval failure",
        )

    return found


def _reap_process_group_orphans(pgid: Optional[int], *, grace_sec: float = 0.5) -> bool:
    """
    Ensures zero grandchild MCP/helper processes remain alive inside `pgid` after `omp` exits (`ERR-20-02`).
    Returns True if any surviving process group members were signaled/reaped.
    """
    if os.name != "posix" or not hasattr(os, "killpg") or not isinstance(pgid, int) or pgid <= 1:
        return False
    try:
        if pgid == os.getpgrp():
            return False
    except OSError:
        return False

    try:
        os.killpg(pgid, 0)
    except (ProcessLookupError, PermissionError, OSError):
        return False

    try:
        os.killpg(pgid, signal.SIGTERM)
    except OSError:
        return False

    deadline = time.monotonic() + max(0.05, float(grace_sec))
    while time.monotonic() < deadline:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        except OSError:
            return True
        time.sleep(0.03)

    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass
    return True


def _terminate_process_tree(proc: Any, *, grace_sec: float = 2.0, started_new_session: bool = False) -> int:
    """Deterministically terminates `proc` (and its process group when isolated) within `<= grace_sec + 1.0s`."""
    poll_fn = getattr(proc, "poll", None)
    is_running = (lambda: poll_fn() is None) if callable(poll_fn) else (lambda: False)
    pid = getattr(proc, "pid", None)

    if is_running():
        try:
            if started_new_session and isinstance(pid, int) and pid > 0 and hasattr(os, "killpg"):
                os.killpg(pid, signal.SIGTERM)
            else:
                proc.terminate()
        except OSError:
            pass

        deadline = time.monotonic() + max(0.1, float(grace_sec))
        while time.monotonic() < deadline:
            if not is_running():
                break
            time.sleep(0.03)

        if is_running():
            try:
                if started_new_session and isinstance(pid, int) and pid > 0 and hasattr(os, "killpg"):
                    os.killpg(pid, signal.SIGKILL)
                else:
                    proc.kill()
            except OSError:
                pass

    try:
        return _wait_proc_safe(proc, timeout=1.0)
    except Exception:
        try:
            if callable(poll_fn):
                rc = poll_fn()
                if rc is not None:
                    return int(rc)
        except Exception:
            pass
        return -15


def _discover_latest_omp_session_id(session_dir: Optional[Path | str]) -> Optional[str]:
    """Extracts the most recent `omp` session ID from `<session_dir>/*.jsonl` when stdout did not emit a `session` frame."""
    if not session_dir:
        return None
    s_dir = Path(session_dir).expanduser()
    if not s_dir.is_dir():
        return None
    try:
        jsonl_files = sorted(
            (p for p in s_dir.glob("**/*.jsonl") if p.is_file()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return None
    for fp in jsonl_files:
        try:
            with fp.open("r", encoding="utf-8", errors="replace") as fh:
                first_line = fh.readline().strip()
            if first_line:
                parsed = json.loads(first_line)
                if isinstance(parsed, Mapping) and parsed.get("id"):
                    return str(parsed["id"]).strip()
        except Exception:
            pass
        stem = fp.stem
        if "_" in stem:
            return stem.split("_", 1)[1].strip() or stem
        return stem
    return None


def _extract_jsonl_entry_user_text(entry: Mapping[str, Any]) -> str:
    msg = entry.get("message")
    if not isinstance(msg, Mapping):
        return ""
    content = msg.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [
            str(b.get("text") or "")
            for b in content
            if isinstance(b, Mapping) and b.get("type") == "text" and isinstance(b.get("text"), str)
        ]
        return "\n".join(parts).strip()
    return ""


def _is_completed_final_assistant_entry(entry: Mapping[str, Any]) -> bool:
    if str(entry.get("type") or "") != "message":
        return False
    msg = entry.get("message")
    if not isinstance(msg, Mapping) or str(msg.get("role") or "") != "assistant":
        return False
    stop_reason = str(msg.get("stopReason") or "").strip().lower()
    if stop_reason != "stop":
        return False
    if msg.get("tool_calls"):
        return False
    content = msg.get("content")
    if isinstance(content, list):
        for block in content:
            if isinstance(block, Mapping) and block.get("type") in ("toolCall", "tool_call"):
                return False
    txt, _ = _extract_assistant_text_and_thinking(msg)
    return bool(txt.strip())


def _clip_interrupted_reasoning_excerpt(reasoning: str, max_chars: int = 2400) -> str:
    """Returns a bounded head+tail excerpt of interrupted reasoning on clean word/line boundaries."""
    cleaned = str(reasoning or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= max_chars:
        return cleaned
    head_len = min(900, max(200, max_chars // 3))
    sep = "\n...\n"
    tail_len = max(200, max_chars - head_len - len(sep))

    head = cleaned[:head_len]
    # Trim head back to a word/line boundary if possible
    h_break = max(head.rfind("\n"), head.rfind(" "))
    if h_break >= int(head_len * 0.6):
        head = head[:h_break]
    head = head.rstrip()

    tail = cleaned[-tail_len:]
    t_break = tail.find("\n")
    if t_break == -1 or t_break > int(tail_len * 0.4):
        t_space = tail.find(" ")
        if 0 <= t_space <= int(tail_len * 0.4):
            t_break = t_space
        else:
            t_break = -1
    if t_break >= 0:
        tail = tail[t_break + 1 :]
    tail = tail.lstrip()

    return f"{head}{sep}{tail}"


def _build_interrupted_assistant_content(
    existing_content: Any,
    *,
    partial_text: Optional[str],
    partial_reasoning: Optional[str],
    cancel_reason: str,
    had_closed_tool_calls: bool,
) -> List[Dict[str, Any]]:
    """Builds omp-compliant content blocks for an interrupted assistant turn.

    Satisfies all verified omp `--continue` invariants:
    - Preserves full verbatim `thinking` block for downstream RSI extractors.
    - Guarantees a non-empty `text` block (preventing omp `SDe(e)` empty-aborted drop and surviving
      OpenAI-compatible `stripThinkingHistory` stripping across turns).
    - Preserves any non-thinking/non-text structured blocks (excluding unclosed toolCalls).
    """
    existing_texts: List[str] = []
    existing_thinkings: List[str] = []
    preserved_other: List[Dict[str, Any]] = []

    if isinstance(existing_content, str):
        if existing_content.strip():
            existing_texts.append(existing_content.strip())
    elif isinstance(existing_content, list):
        for blk in existing_content:
            if not isinstance(blk, Mapping):
                continue
            btype = str(blk.get("type") or "")
            if btype == "text":
                tval = str(blk.get("text") or "").strip()
                if tval:
                    existing_texts.append(tval)
            elif btype in ("thinking", "reasoning"):
                rval = str(blk.get("thinking") or blk.get("text") or "").strip()
                if rval:
                    existing_thinkings.append(rval)
            elif btype in ("toolCall", "tool_call"):
                preserved_other.append(dict(blk))
            else:
                preserved_other.append(dict(blk))

    existing_text_joined = "\n".join(existing_texts).strip()
    existing_reasoning_joined = "\n".join(existing_thinkings).strip()

    pt = str(partial_text or "").strip()
    pr = str(partial_reasoning or "").strip()

    # Prefer the richer text/reasoning source (avoiding losing streamed deltas not yet flushed to disk)
    best_text = pt if len(pt) >= len(existing_text_joined) else existing_text_joined
    best_reasoning = pr if len(pr) >= len(existing_reasoning_joined) else existing_reasoning_joined

    reason_clean = str(cancel_reason or "esc").strip().lower()
    reason_label = "Esc" if reason_clean == "esc" else ("Ctrl+C" if reason_clean in ("ctrl_c", "ctrl-c") else reason_clean)
    marker = f"[Response interrupted by user ({reason_label})]"

    if best_text:
        if "[Response interrupted by user" in best_text or "[Tool execution interrupted by user" in best_text:
            final_text_block = best_text
        else:
            final_text_block = f"{best_text}\n\n{marker}"
    elif best_reasoning:
        excerpt = _clip_interrupted_reasoning_excerpt(best_reasoning, max_chars=2400)
        final_text_block = (
            f"[Response interrupted by user ({reason_label}) during reasoning. "
            f"Partial analysis before interruption:\n{excerpt}\n]"
        )
    elif had_closed_tool_calls:
        final_text_block = f"[Tool execution interrupted by user ({reason_label}) before completing the response.]"
    else:
        final_text_block = f"[Response interrupted by user ({reason_label}) before generating text.]"

    blocks: List[Dict[str, Any]] = []
    if best_reasoning:
        blocks.append({"type": "thinking", "thinking": best_reasoning})
    blocks.append({"type": "text", "text": final_text_block})
    blocks.extend(preserved_other)
    return blocks


def _synthetic_zero_usage() -> Dict[str, Any]:
    return {
        "input": 0,
        "output": 0,
        "cacheRead": 0,
        "cacheWrite": 0,
        "totalTokens": 0,
        "cost": {
            "input": 0,
            "output": 0,
            "cacheRead": 0,
            "cacheWrite": 0,
            "total": 0,
        },
    }


def _sanitize_omp_session_jsonl_after_cancel(
    session_dir: Optional[Path | str],
    *,
    cancelled_prompt: Optional[str] = None,
    partial_text: Optional[str] = None,
    partial_reasoning: Optional[str] = None,
    cancel_reason: str = "esc",
    prune_aborted_turn: bool = False,
) -> Optional[Path]:
    """
    Repairs the newest `omp` session `.jsonl` under `session_dir` after mid-turn cancellation (FS-024 Issue #1):
    - strips any truncated/malformed trailing JSON lines left by SIGKILL,
    - by default (`prune_aborted_turn=False`), preserves the interrupted user turn (synthesizing it if `omp`
      was killed before flushing it), closes every orphaned assistant `toolCall` ID with a synthetic cancelled
      `toolResult` chained via `parentId`, and writes/updates a protocol-valid closing `assistant` entry
      (`model="<synthetic>"`, `stopReason="stop"`, verbatim `thinking` block + guaranteed non-empty `text` block)
      so Turn N+1 `--continue` retains full conversational context without auto-re-executing aborted tools/prompts.
    - optionally rolls back the trailing aborted turn when `prune_aborted_turn=True`.
    """
    if not session_dir:
        return None
    s_dir = Path(session_dir).expanduser()
    if not s_dir.is_dir():
        return None
    try:
        jsonl_files = sorted(
            (p for p in s_dir.glob("**/*.jsonl") if p.is_file()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return None
    if not jsonl_files:
        return None

    target_fp = jsonl_files[0]
    try:
        raw_lines = target_fp.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None

    parsed_entries: List[Dict[str, Any]] = []
    stripped_corrupt = False

    for raw_ln in raw_lines:
        s_ln = raw_ln.strip()
        if not s_ln:
            continue
        try:
            obj = json.loads(s_ln)
        except json.JSONDecodeError:
            stripped_corrupt = True
            continue
        if isinstance(obj, dict):
            parsed_entries.append(obj)
        else:
            stripped_corrupt = True

    if not parsed_entries:
        return None

    modified = stripped_corrupt
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    now_ms = int(time.time() * 1000)

    def _find_last_user_idx(entries: Sequence[Mapping[str, Any]]) -> Optional[int]:
        found: Optional[int] = None
        for i, ent in enumerate(entries):
            if str(ent.get("type") or "") != "message":
                continue
            m = ent.get("message")
            if isinstance(m, Mapping) and str(m.get("role") or "") == "user":
                found = i
        return found

    def _compute_leaf_and_pending_tools(entries: Sequence[Mapping[str, Any]]) -> Tuple[Optional[str], Dict[str, str]]:
        leaf_id: Optional[str] = None
        pending: Dict[str, str] = {}
        for ent in entries:
            etype = str(ent.get("type") or "")
            if etype != "session" and ent.get("id"):
                leaf_id = str(ent["id"])
            if etype != "message":
                continue
            m = ent.get("message")
            if not isinstance(m, Mapping):
                continue
            role = str(m.get("role") or "")
            if role == "assistant":
                content = m.get("content")
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, Mapping) and block.get("type") in ("toolCall", "tool_call"):
                            tc_id = str(block.get("id") or "").strip()
                            tc_name = str(block.get("name") or "tool").strip()
                            if tc_id:
                                pending[tc_id] = tc_name
                tcs = m.get("tool_calls")
                if isinstance(tcs, list):
                    for tc in tcs:
                        if isinstance(tc, Mapping):
                            tc_id = str(tc.get("id") or "").strip()
                            fn = tc.get("function") if isinstance(tc.get("function"), Mapping) else {}
                            tc_name = str(fn.get("name") or tc.get("name") or "tool").strip()
                            if tc_id:
                                pending[tc_id] = tc_name
            elif role in ("toolResult", "tool"):
                tc_id = str(m.get("toolCallId") or m.get("tool_call_id") or "").strip()
                if tc_id:
                    pending.pop(tc_id, None)
        return leaf_id, pending

    if prune_aborted_turn:
        last_user_idx = _find_last_user_idx(parsed_entries)
        if last_user_idx is not None:
            trailing = parsed_entries[last_user_idx + 1 :]
            has_completed_reply = any(_is_completed_final_assistant_entry(e) for e in trailing)
            prompt_matches = False
            if cancelled_prompt is not None and str(cancelled_prompt).strip():
                cand_txt = _extract_jsonl_entry_user_text(parsed_entries[last_user_idx])
                cp_clean = str(cancelled_prompt).strip()
                if cand_txt and (cand_txt == cp_clean or cp_clean in cand_txt or cand_txt in cp_clean):
                    prompt_matches = True
            if (not has_completed_reply) or prompt_matches:
                parsed_entries = parsed_entries[:last_user_idx]
                modified = True

        last_entry_id, pending_tool_calls = _compute_leaf_and_pending_tools(parsed_entries)
        if pending_tool_calls:
            for tc_id, tc_name in list(pending_tool_calls.items()):
                synth_id = f"cancel-{uuid.uuid4().hex[:10]}"
                synth_entry: Dict[str, Any] = {
                    "type": "message",
                    "id": synth_id,
                    "parentId": last_entry_id,
                    "timestamp": now_iso,
                    "message": {
                        "role": "toolResult",
                        "toolCallId": tc_id,
                        "toolName": tc_name or "tool",
                        "content": [{"type": "text", "text": "[Tool execution interrupted by user (Esc)]"}],
                        "isError": True,
                        "timestamp": now_ms,
                    },
                }
                parsed_entries.append(synth_entry)
                last_entry_id = synth_id
                modified = True
    else:
        # Context-preserving repair (FS-024 Issue #1):
        # 1. Close any orphaned tool calls first (preserving valid assistant->toolResult pairs)
        last_entry_id, pending_tool_calls = _compute_leaf_and_pending_tools(parsed_entries)
        had_closed_tool_calls = False
        if pending_tool_calls:
            reason_clean = str(cancel_reason or "esc").strip().lower()
            reason_label = "Esc" if reason_clean == "esc" else ("Ctrl+C" if reason_clean in ("ctrl_c", "ctrl-c") else reason_clean)
            for tc_id, tc_name in list(pending_tool_calls.items()):
                synth_id = f"cancel-tr-{uuid.uuid4().hex[:10]}"
                synth_entry = {
                    "type": "message",
                    "id": synth_id,
                    "parentId": last_entry_id,
                    "timestamp": now_iso,
                    "message": {
                        "role": "toolResult",
                        "toolCallId": tc_id,
                        "toolName": tc_name or "tool",
                        "content": [{"type": "text", "text": f"[Tool execution interrupted by user ({reason_label})]"}],
                        "isError": True,
                        "timestamp": now_ms,
                    },
                }
                parsed_entries.append(synth_entry)
                last_entry_id = synth_id
                had_closed_tool_calls = True
                modified = True

        # 2. Ensure the interrupted user prompt exists in the tree (omp may die before flushing Turn N's user entry)
        last_user_idx = _find_last_user_idx(parsed_entries)
        cp_clean = str(cancelled_prompt or "").strip()
        need_synth_user = False
        if cp_clean:
            if last_user_idx is None:
                need_synth_user = True
            else:
                trailing_after_u = parsed_entries[last_user_idx + 1 :]
                last_u_completed = any(_is_completed_final_assistant_entry(e) for e in trailing_after_u)
                cand_txt = _extract_jsonl_entry_user_text(parsed_entries[last_user_idx])
                same_prompt = bool(cand_txt and (cand_txt == cp_clean or cp_clean in cand_txt or cand_txt in cp_clean))
                if last_u_completed and not same_prompt:
                    need_synth_user = True

        if need_synth_user:
            synth_u_id = f"cancel-u-{uuid.uuid4().hex[:10]}"
            synth_u_entry: Dict[str, Any] = {
                "type": "message",
                "id": synth_u_id,
                "parentId": last_entry_id,
                "timestamp": now_iso,
                "message": {
                    "role": "user",
                    "content": [{"type": "text", "text": cp_clean}],
                    "timestamp": now_ms,
                },
            }
            parsed_entries.append(synth_u_entry)
            last_entry_id = synth_u_id
            last_user_idx = len(parsed_entries) - 1
            modified = True

        # 3. Ensure the interrupted turn ends with a protocol-valid closing assistant entry
        if last_user_idx is not None:
            trailing = parsed_entries[last_user_idx + 1 :]
            last_msg_entry = trailing[-1] if trailing else None
            last_msg_obj = (
                last_msg_entry.get("message")
                if isinstance(last_msg_entry, dict) and str(last_msg_entry.get("type") or "") == "message"
                else None
            )
            last_role = str(last_msg_obj.get("role") or "") if isinstance(last_msg_obj, dict) else ""

            def _has_tool_calls(m: Mapping[str, Any]) -> bool:
                if m.get("tool_calls"):
                    return True
                c = m.get("content")
                if isinstance(c, list):
                    return any(isinstance(b, Mapping) and b.get("type") in ("toolCall", "tool_call") for b in c)
                return False

            # Update trailing assistant entry in place when it has no toolCalls (e.g. aborted CoT/partial text)
            if (
                isinstance(last_msg_entry, dict)
                and isinstance(last_msg_obj, dict)
                and last_role == "assistant"
                and not _has_tool_calls(last_msg_obj)
                and not had_closed_tool_calls
            ):
                new_content = _build_interrupted_assistant_content(
                    last_msg_obj.get("content"),
                    partial_text=partial_text,
                    partial_reasoning=partial_reasoning,
                    cancel_reason=cancel_reason,
                    had_closed_tool_calls=False,
                )
                last_msg_obj["content"] = new_content
                last_msg_obj["stopReason"] = "stop"
                if not last_msg_obj.get("model"):
                    last_msg_obj["model"] = "<synthetic>"
                if not last_msg_obj.get("provider"):
                    last_msg_obj["provider"] = "platodoom"
                if not last_msg_obj.get("api"):
                    last_msg_obj["api"] = "openai-completions"
                if not isinstance(last_msg_obj.get("usage"), Mapping):
                    last_msg_obj["usage"] = _synthetic_zero_usage()
                if not last_msg_obj.get("timestamp"):
                    last_msg_obj["timestamp"] = now_ms
                modified = True
            else:
                # Trailing entry is user or toolResult (or assistant with toolCalls): append synthetic closing assistant
                synth_a_id = f"cancel-a-{uuid.uuid4().hex[:10]}"
                new_content = _build_interrupted_assistant_content(
                    None,
                    partial_text=partial_text,
                    partial_reasoning=partial_reasoning,
                    cancel_reason=cancel_reason,
                    had_closed_tool_calls=had_closed_tool_calls,
                )
                synth_a_entry: Dict[str, Any] = {
                    "type": "message",
                    "id": synth_a_id,
                    "parentId": last_entry_id,
                    "timestamp": now_iso,
                    "message": {
                        "role": "assistant",
                        "content": new_content,
                        "api": "openai-completions",
                        "provider": "platodoom",
                        "model": "<synthetic>",
                        "usage": _synthetic_zero_usage(),
                        "stopReason": "stop",
                        "timestamp": now_ms,
                    },
                }
                parsed_entries.append(synth_a_entry)
                last_entry_id = synth_a_id
                modified = True

    if modified:
        valid_raw_lines = [json.dumps(e, ensure_ascii=False) for e in parsed_entries]
        tmp_fd, tmp_name = tempfile.mkstemp(
            prefix=f".{target_fp.name}.",
            suffix=".tmp",
            dir=str(target_fp.parent),
        )
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as tf:
                if valid_raw_lines:
                    tf.write("\n".join(valid_raw_lines) + "\n")
                tf.flush()
                os.fsync(tf.fileno())
            try:
                os.chmod(tmp_name, 0o600)
            except OSError:
                pass
            os.replace(tmp_name, str(target_fp))
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            return None

    return target_fp


_ACTIVE_OMP_RPC_SESSIONS: "weakref.WeakSet[OmpRpcSession]" = weakref.WeakSet()


def _close_all_active_omp_rpc_sessions() -> None:
    for sess in list(_ACTIVE_OMP_RPC_SESSIONS):
        try:
            sess.close(grace_sec=0.5)
        except Exception:
            pass


def cleanup_ephemeral_runtime_artifacts() -> None:
    """
    Unified signal/exit teardown hook (`ERR-20-02`, `ERR-20-06`):
    terminates tracked active one-shot `omp` subprocess trees + PGID orphans,
    closes active persistent `OmpRpcSession` workers, and NUL-wipes/unlinks all registered
    ephemeral `.tok` and overlay `.yml` files.
    """
    with _ACTIVE_OMP_SUBPROCS_LOCK:
        tracked = list(_ACTIVE_OMP_SUBPROCS)
        _ACTIVE_OMP_SUBPROCS.clear()
    for proc, started_ns in tracked:
        pid = getattr(proc, "pid", None)
        try:
            _terminate_process_tree(proc, grace_sec=0.3, started_new_session=started_ns)
        except Exception:
            pass
        if started_ns:
            try:
                _reap_process_group_orphans(pid, grace_sec=0.3)
            except Exception:
                pass
    for sess in list(_ACTIVE_OMP_RPC_SESSIONS):
        try:
            sess.close(grace_sec=0.3)
        except Exception:
            pass
    _cleanup_registered_overlays()


atexit.register(_close_all_active_omp_rpc_sessions)


def _process_omp_tool_execution_end(
    ev: Mapping[str, Any],
    *,
    pending_tool_calls: Dict[str, Tuple[str, Any]],
    tool_events: List[Dict[str, Any]],
    files_modified: List[str],
    eff_approval_handler: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]],
    auto_approve: bool,
    consecutive_rate_limit_hits: List[int],
    is_cancelled: bool,
    event_callback: Optional[Callable[[Dict[str, Any]], None]],
    step_index: int,
    consecutive_non_interactive_denials: Optional[List[int]] = None,
) -> Optional[str]:
    t_call_id = str(ev.get("toolCallId") or "")
    started_name, started_args = pending_tool_calls.pop(t_call_id, (None, None))
    t_name = str(ev.get("toolName") or started_name or "tool")
    t_out = _format_tool_result_text(ev.get("result"))
    is_err = bool(ev.get("isError", False))

    # ERR-20-07A: Surface failed nested MCP/tool calls inside Python/JS eval `result.details`
    eval_subcall_errors = _extract_eval_subcall_errors(t_name, ev.get("result"))
    eval_masked_cat: Optional[str] = None
    if eval_subcall_errors:
        is_err = True
        has_mcp_err = any(
            "mcp" in str(item.get("op") or "").lower() or "mcp" in str(item.get("error") or "").lower()
            for item in eval_subcall_errors
        )
        eval_masked_cat = "eval_mcp_error" if has_mcp_err else "eval_subcall_error"
        summary_parts = [f"{item['op']}: {item['error']}" for item in eval_subcall_errors[:4]]
        err_banner = "[platodoom error] Nested eval tool call(s) failed: " + " | ".join(summary_parts)
        t_out = f"{t_out}\n{err_banner}".strip() if t_out else err_banner

    is_non_interactive_denial = bool(
        is_err
        and (
            bool(_NO_INTERACTIVE_UI_APPROVAL_RE.search(t_out))
            or (eff_approval_handler is None and not auto_approve and "denied by user" in t_out.lower())
        )
    )
    if is_non_interactive_denial:
        t_out = (
            f"{t_out}\n[platodoom] Non-interactive stdin cannot prompt for tool approval. "
            "Re-run with `--yolo` (`--access full-access`) or in an interactive terminal."
        )
        if consecutive_non_interactive_denials is not None:
            consecutive_non_interactive_denials[0] += 1
    elif consecutive_non_interactive_denials is not None:
        consecutive_non_interactive_denials[0] = 0

    masked_hit = _detect_masked_error_safe(t_name, started_args, t_out, is_err)
    effective_masked_error = bool(masked_hit is not None or eval_subcall_errors)
    effective_masked_cat: Optional[str] = (
        masked_hit[0] if masked_hit is not None else eval_masked_cat
    )
    # ERR-20-07B: Promote masked tool failures to explicit `is_error = True`
    if masked_hit is not None:
        is_err = True

    err_cat: Optional[str] = effective_masked_cat
    if is_err and err_cat is None:
        cat_probe = _detect_masked_error_safe(t_name, started_args, t_out, False)
        if cat_probe is not None:
            err_cat = cat_probe[0]

    retry_loop_warning = False
    if err_cat in ("http_429", "http_403", "anti_bot"):
        consecutive_rate_limit_hits[0] += 1
        if consecutive_rate_limit_hits[0] >= 3:
            retry_loop_warning = True
    else:
        consecutive_rate_limit_hits[0] = 0

    if not is_err:
        for mod_path in _extract_modified_paths(t_name, started_args, ev.get("result")):
            if mod_path not in files_modified:
                files_modified.append(mod_path)

    for te in reversed(tool_events):
        if (t_call_id and te.get("id") == t_call_id) or (
            not t_call_id and te.get("tool") == t_name and "output" not in te
        ):
            te["output"] = t_out
            te["is_error"] = is_err
            if effective_masked_error:
                te["masked_error"] = True
                if effective_masked_cat:
                    te["masked_error_category"] = effective_masked_cat
            if eval_subcall_errors:
                te["failed_subcalls"] = list(eval_subcall_errors)
            if retry_loop_warning:
                te["retry_loop_warning"] = True
            break

    if not is_cancelled and event_callback is not None:
        cb_payload: Dict[str, Any] = {
            "type": "tool_result",
            "step": step_index,
            "name": t_name,
            "output": t_out,
            "is_error": is_err,
        }
        if effective_masked_error:
            cb_payload["masked_error"] = True
            if effective_masked_cat:
                cb_payload["masked_error_category"] = effective_masked_cat
        if eval_subcall_errors:
            cb_payload["failed_subcalls"] = list(eval_subcall_errors)
        if retry_loop_warning:
            cb_payload["retry_loop_warning"] = True
            cb_payload["telemetry_note"] = (
                f"[platodoom guardrail] {consecutive_rate_limit_hits[0]} consecutive {err_cat} "
                "external blocks detected; consider failing fast instead of retrying."
            )
        event_callback(cb_payload)

    if consecutive_non_interactive_denials is not None and consecutive_non_interactive_denials[0] >= 2:
        return "non_interactive_approval_loop"
    return None


class OmpRpcSession:
    """Persistent multi-turn `omp --mode rpc-ui` worker owned by an interactive `PlatoSession` (`ERR-01`..`ERR-03`, `ERR-09`, `ERR-11`).

    Keeps one live `omp` process warm across sequential REPL turns so bridged MCP servers launch
    at most once per session (`<= 1x` instead of `16x`), background jobs (`bg_*` + `wait`) persist
    truthfully across turns, idle async completion wakeups are drained cleanly without polluting
    subsequent turns, and `SANDCASTLE_VLLM_API_KEY` stays unset inside `bash` and `eval`.
    """

    def __init__(self) -> None:
        self._turn_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._stdin_lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._fingerprint: Optional[Tuple[Any, ...]] = None
        self._approved_tools_known_by_worker: Set[str] = set()
        self._client_session_approved_tools: Set[str] = set()
        self._closing_or_aborting: bool = False
        self._stdout_thread: Optional[threading.Thread] = None
        self._stderr_thread: Optional[threading.Thread] = None
        self._stderr_ring: deque[str] = deque(maxlen=200)
        self._ready_event = threading.Event()
        self._mcp_expected_prefixes: Set[str] = set()
        self._mcp_mounted_prefixes: Set[str] = set()
        self._mcp_last_mount_at: float = 0.0
        self._mcp_discovery_done_event = threading.Event()
        self._active_turn_queue: Optional[queue.Queue[Optional[Dict[str, Any]]]] = None
        self._idle_async_notifications: deque[Dict[str, Any]] = deque(maxlen=32)
        self._overlay_path: Optional[Path] = None
        self._api_key_file: Optional[Path] = None
        self._temp_isolated_agent_dir: Optional[Path] = None
        self._vision_proxy: Optional[Any] = None
        self._omp_session_id: Optional[str] = None
        self._started_new_session: bool = os.name == "posix"
        self._worker_pid: Optional[int] = None
        _ACTIVE_OMP_RPC_SESSIONS.add(self)

    def is_alive(self) -> bool:
        with self._state_lock:
            return self._proc is not None and self._proc.poll() is None

    @property
    def pid(self) -> Optional[int]:
        with self._state_lock:
            return self._proc.pid if (self._proc is not None and self._proc.poll() is None) else None

    @staticmethod
    def compute_fingerprint(params: Mapping[str, Any]) -> Tuple[Any, ...]:
        api_key_raw = str(params.get("api_key") or "")
        api_key_hash = hashlib.sha256(api_key_raw.encode("utf-8", errors="replace")).hexdigest()
        return (
            str(params.get("endpoint_url") or ""),
            api_key_hash,
            str(params.get("served_model_id") or ""),
            int(params.get("context_window") or 0),
            str(params.get("work_dir") or ""),
            str(params.get("session_dir") or ""),
            str(params.get("agent_dir") or ""),
            tuple(params.get("tools") or ()),
            str(params.get("thinking") or ""),
            bool(params.get("auto_approve", False)),
            str(params.get("approval_mode") or ""),
            bool(params.get("disable_mcp", False)),
            bool(params.get("no_extensions", False)),
            bool(params.get("no_skills", False)),
            bool(params.get("no_rules", False)),
            bool(params.get("no_context_files", False)),
            bool(params.get("no_lsp", False)),
            bool(params.get("no_session", False)),
            tuple(params.get("add_dirs") or ()),
            str(params.get("append_system_prompt") or ""),
            tuple(params.get("mcp_servers") or ()),
            tuple(params.get("mcp_pinned_tools") or ()),
            bool(params.get("has_approval_handler", True)),
            bool(params.get("vision", False)),
            int(params.get("active_image_budget") or 4),
        )

    def update_vision_policy(
        self,
        *,
        vision_enabled: Optional[bool] = None,
        detail_tier: Optional[str] = None,
        active_image_budget: Optional[int] = None,
        engine: Optional[str] = None,
        image_ledger: Optional[Any] = None,
    ) -> None:
        """Pushes live detail-tier / active-budget changes to the active LocalVisionTransportProxy in 0 ms."""
        with self._state_lock:
            proxy = self._vision_proxy
        if proxy is not None:
            proxy.update_policy(
                vision_enabled=vision_enabled,
                detail_tier=detail_tier,
                active_image_budget=active_image_budget,
                engine=engine,
                image_ledger=image_ledger,
            )

    def _send_rpc_frame(self, payload_obj: Mapping[str, Any]) -> bool:
        with self._stdin_lock:
            proc = self._proc
            if proc is None or proc.stdin is None or getattr(proc.stdin, "closed", False):
                return False
            try:
                proc.stdin.write(json.dumps(payload_obj, ensure_ascii=False) + "\n")
                proc.stdin.flush()
                return True
            except OSError:
                return False

    def _close_stdin_safe(self) -> None:
        with self._stdin_lock:
            proc = self._proc
            if proc is not None and proc.stdin is not None and not getattr(proc.stdin, "closed", False):
                try:
                    proc.stdin.close()
                except OSError:
                    pass

    def _stdout_reader_loop(self, proc: subprocess.Popen[str]) -> None:
        assert proc.stdout is not None
        try:
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    ev = {"_non_json": line}
                if not isinstance(ev, dict):
                    continue

                ev_type = ev.get("type")
                if ev_type == "ready":
                    self._ready_event.set()
                elif ev_type == "session" and ev.get("id"):
                    self._omp_session_id = str(ev["id"])
                elif ev_type == "notice":
                    notice_msg = str(ev.get("message") or "")
                    if "xd://: mounted mcp__" in notice_msg:
                        low_notice = notice_msg.lower()
                        with self._state_lock:
                            self._mcp_last_mount_at = time.monotonic()
                            for pref in self._mcp_expected_prefixes:
                                if f"mcp__{pref}_" in low_notice:
                                    self._mcp_mounted_prefixes.add(pref)
                            if self._mcp_expected_prefixes and self._mcp_expected_prefixes.issubset(
                                self._mcp_mounted_prefixes
                            ):
                                self._mcp_discovery_done_event.set()

                with self._state_lock:
                    q = self._active_turn_queue
                    closing_or_aborting = self._closing_or_aborting
                if q is not None:
                    q.put(ev)
                else:
                    # Idle between turns: drain unsolicited async bg_* completion wakeups cleanly
                    if ev_type == "extension_ui_request":
                        req_id = str(ev.get("id") or "")
                        method = str(ev.get("method") or "")
                        if req_id and method not in _NON_BLOCKING_RPC_UI_METHODS:
                            self._send_rpc_frame(
                                {"type": "extension_ui_response", "id": req_id, "cancelled": True}
                            )
                    elif ev_type == "agent_end" and not closing_or_aborting:
                        if ev.get("aborted") is True or ev.get("cancelled") is True:
                            continue
                        msg_texts: List[str] = []
                        for m in ev.get("messages") or []:
                            if isinstance(m, Mapping) and m.get("role") == "assistant":
                                sr = str(m.get("stopReason") or "").strip().lower()
                                if sr in ("aborted", "cancelled", "error"):
                                    continue
                                jt, _ = _extract_assistant_text_and_thinking(m)
                                if jt:
                                    msg_texts.append(jt)
                        if msg_texts:
                            with self._state_lock:
                                if not self._closing_or_aborting:
                                    self._idle_async_notifications.append(
                                        {
                                            "type": "async_wakeup",
                                            "timestamp": datetime.now(timezone.utc).isoformat(),
                                            "text": "\n".join(msg_texts).strip(),
                                        }
                                    )
        except OSError:
            pass
        finally:
            self._ready_event.set()
            with self._state_lock:
                q = self._active_turn_queue
            if q is not None:
                q.put(None)

    def _stderr_reader_loop(self, proc: subprocess.Popen[str]) -> None:
        if proc.stderr is None:
            return
        try:
            for s_line in proc.stderr:
                self._stderr_ring.append(s_line)
        except OSError:
            pass

    def _close_locked(self, *, grace_sec: float = 1.5) -> None:
        with self._state_lock:
            self._closing_or_aborting = True
            proc = self._proc
            worker_pid = self._worker_pid or (proc.pid if proc is not None else None)
            stdout_t = self._stdout_thread
            stderr_t = self._stderr_thread
            overlay_p = self._overlay_path
            api_key_p = self._api_key_file
            temp_agent_d = self._temp_isolated_agent_dir
            vision_proxy = self._vision_proxy
            started_ns = self._started_new_session

        self._close_stdin_safe()
        with self._state_lock:
            self._proc = None
            self._fingerprint = None
            self._approved_tools_known_by_worker.clear()
            self._client_session_approved_tools.clear()
            self._idle_async_notifications.clear()
            self._stdout_thread = None
            self._stderr_thread = None
            self._active_turn_queue = None
            self._overlay_path = None
            self._api_key_file = None
            self._temp_isolated_agent_dir = None
            self._vision_proxy = None
            self._worker_pid = None
            self._ready_event.clear()
            self._mcp_expected_prefixes.clear()
            self._mcp_mounted_prefixes.clear()
            self._mcp_last_mount_at = 0.0
            self._mcp_discovery_done_event.clear()

        if proc is not None:
            try:
                if proc.poll() is None:
                    try:
                        proc.wait(timeout=max(0.1, float(grace_sec)))
                    except subprocess.TimeoutExpired:
                        _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_ns)
            except Exception:
                try:
                    _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_ns)
                except Exception:
                    pass
        if started_ns and worker_pid:
            _reap_process_group_orphans(worker_pid, grace_sec=0.5)

        if stdout_t is not None and stdout_t.is_alive() and stdout_t is not threading.current_thread():
            stdout_t.join(timeout=0.5)
        if stderr_t is not None and stderr_t.is_alive() and stderr_t is not threading.current_thread():
            stderr_t.join(timeout=0.5)

        _unlink_ephemeral_overlay(overlay_p)
        _unlink_ephemeral_api_key_file(api_key_p)
        if vision_proxy is not None:
            try:
                vision_proxy.close()
            except Exception:
                pass
        if temp_agent_d is not None:
            try:
                shutil.rmtree(str(temp_agent_d), ignore_errors=True)
            except OSError:
                pass

    def close(self, *, grace_sec: float = 1.5) -> None:
        """Idempotently shuts down the persistent `omp --mode rpc-ui` process and cleans up temp artifacts."""
        acquired = self._turn_lock.acquire(timeout=max(0.2, float(grace_sec)))
        try:
            self._close_locked(grace_sec=grace_sec)
        finally:
            if acquired:
                self._turn_lock.release()

    def run_turn(self, **kwargs: Any) -> Dict[str, Any]:
        """Executes one interactive turn over the persistent `omp --mode rpc-ui` worker."""
        with self._turn_lock:
            return self._run_turn_locked(**kwargs)

    def _run_turn_locked(
        self,
        prompt: str,
        cwd: Path | str,
        endpoint_url: str,
        api_key: str,
        model_id: str,
        context_window: Optional[int] = None,
        max_tokens: Optional[int] = None,
        emit_ndjson: bool = False,
        stream_callback: Optional[Callable[[Any], None]] = None,
        reasoning_callback: Optional[Callable[[str], None]] = None,
        event_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        *,
        no_session: bool = False,
        session_dir: Optional[Path | str] = None,
        continue_session: bool = False,
        resume_session: Optional[str] = None,
        tools: Optional[Sequence[str] | str] = None,
        thinking: Optional[str] = None,
        auto_approve: bool = False,
        approval_mode: Optional[str] = None,
        approval_handler: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
        interactive_confirm_fn: Optional[Callable[..., Any]] = None,
        session_approved_tools: Optional[Sequence[str]] = None,
        disable_mcp: bool = False,
        agent_dir: Optional[Path | str] = None,
        provider_name: str = "sandcastle",
        verify_endpoint: bool = True,
        verify_timeout_sec: float = DEFAULT_VERIFY_TIMEOUT_SEC,
        gpu_tier: Optional[str] = None,
        live_model_record: Optional[Mapping[str, Any]] = None,
        registry_record: Optional[Mapping[str, Any]] = None,
        config: Optional[Dict[str, Any]] = None,
        compact_tools: bool = False,
        builtin_tools: Optional[Sequence[str] | str] = None,
        mcp_servers: Optional[Sequence[str] | str] = None,
        mcp_pinned_tools: Optional[Sequence[str] | str] = None,
        vision: Optional[bool] = None,
        images: Optional[Sequence[Mapping[str, Any]]] = None,
        image_metadata: Optional[Sequence[Mapping[str, Any]]] = None,
        vision_detail_tier: Optional[str] = None,
        active_image_budget: Optional[int] = None,
        image_ledger: Optional[Any] = None,
        active_engine: Optional[str] = None,
        enable_preflight_offload: bool = True,
        enable_completion_closeout: bool = True,
        add_dirs: Optional[Sequence[Path | str] | Path | str] = None,
        no_skills: bool = False,
        no_rules: bool = False,
        no_context_files: bool = False,
        no_extensions: bool = False,
        no_lsp: bool = False,
        max_time_sec: Optional[float] = None,
        cancel_event: Optional[threading.Event] = None,
        base_env: Optional[Mapping[str, str]] = None,
        append_system_prompt: Optional[str] = None,
        persistent_rpc: bool = True,
        rpc_session: Optional["OmpRpcSession"] = None,
    ) -> Dict[str, Any]:
        del persistent_rpc, rpc_session
        norm_url = normalize_colab_endpoint_url(endpoint_url)
        if not norm_url:
            return {"ok": False, "exit_code": 1, "error": "Empty endpoint_url provided to OmpRpcSession.run_turn", "response": "", "tool_events": [], "files_modified": []}
        raw_model = str(model_id or "").strip()
        if not raw_model:
            return {"ok": False, "exit_code": 1, "error": "Empty model_id provided to OmpRpcSession.run_turn", "response": "", "tool_events": [], "files_modified": []}
        prompt_text = str(prompt or "")
        if not prompt_text.strip() and not continue_session and not resume_session:
            return {"ok": False, "exit_code": 2, "error": "Empty prompt provided to OmpRpcSession.run_turn", "response": "", "tool_events": [], "files_modified": []}

        clean_model_id = _strip_precision_suffix(raw_model)
        try:
            omp_bin, bun_bin, env = resolve_omp_runtime_env(base_env=base_env)
        except FileNotFoundError as exc:
            return {"ok": False, "exit_code": 127, "error": str(exc), "response": "", "tool_events": [], "files_modified": []}

        eff_agent_dir = resolve_omp_agent_dir(agent_dir, base_env=base_env)
        if agent_dir is not None or (base_env is not None and base_env.get("PI_CODING_AGENT_DIR")):
            env["PI_CODING_AGENT_DIR"] = str(eff_agent_dir)

        eff_approval_handler = approval_handler
        if eff_approval_handler is None and interactive_confirm_fn is not None:
            eff_approval_handler = adapt_confirm_fn_to_omp_approval_handler(interactive_confirm_fn)
        eff_no_extensions = bool(no_extensions or disable_mcp)

        eff_live_record = dict(live_model_record) if isinstance(live_model_record, Mapping) else None
        served_model_id = clean_model_id
        if verify_endpoint:
            probe = probe_colab_qwen_endpoint(
                norm_url,
                api_key=None if api_key in ("", "EMPTY") else api_key,
                bearer_token=None if api_key in ("", "EMPTY") else api_key,
                expected_model=clean_model_id,
                timeout_sec=min(max(float(verify_timeout_sec), 0.2), 5.0),
                verify_inference=False,
            )
            if not probe.get("ok"):
                err = _format_preflight_endpoint_error(norm_url, clean_model_id, probe)
                return {
                    "ok": False,
                    "exit_code": 1,
                    "error": err,
                    "endpoint_state": probe.get("endpoint_state"),
                    "diagnostic_excerpt": probe.get("diagnostic_excerpt"),
                    "response": "",
                    "tool_events": [],
                    "files_modified": [],
                }
            served_list = list(probe.get("served_models") or probe.get("models") or [])
            details_map = dict(probe.get("model_details") or {})
            served_model_id = _select_served_model_id(clean_model_id, served_list, details_map)
            if eff_live_record is None:
                eff_live_record = details_map.get(served_model_id)

        eff_compact_tools = bool(compact_tools or os.environ.get("SANDCASTLE_OMP_COMPACT_TOOLS") == "1")
        eff_tools_list: Optional[List[str]] = None
        if tools is not None:
            if isinstance(tools, str):
                parsed_t = [t.strip() for t in tools.split(",") if t.strip()]
            else:
                parsed_t = [str(t).strip() for t in tools if str(t).strip()]
            if parsed_t:
                eff_tools_list = parsed_t
        elif eff_compact_tools:
            eff_tools_list = list(OMP_COMPACT_CODING_TOOLS)

        work_dir = Path(cwd).resolve()
        if disable_mcp or (eff_no_extensions and builtin_tools is None and mcp_servers is None and mcp_pinned_tools is None):
            mcp_allowlist: Dict[str, Any] = {
                "agent_name": None,
                "builtin_tools": [],
                "servers": [],
                "pinned_tools": [],
                "vision": vision,
            }
        else:
            mcp_allowlist = resolve_scoped_mcp_allowlist(
                work_dir,
                explicit_builtin_tools=builtin_tools,
                explicit_servers=mcp_servers,
                explicit_pinned_tools=mcp_pinned_tools,
                explicit_vision=vision,
                env=os.environ,
            )
        if eff_tools_list is None and mcp_allowlist["builtin_tools"]:
            eff_tools_list = list(mcp_allowlist["builtin_tools"])
        if mcp_allowlist["pinned_tools"]:
            default_builtins = [
                t for t in OMP_DEFAULT_BUILTIN_TOOLS if not (no_lsp and t in OMP_LSP_GATED_TOOLS)
            ]
            base_tools = (
                list(eff_tools_list)
                if eff_tools_list is not None
                else (list(OMP_COMPACT_CODING_TOOLS) if eff_compact_tools else default_builtins)
            )
            for pt in mcp_allowlist["pinned_tools"]:
                if pt not in base_tools:
                    base_tools.append(pt)
            eff_tools_list = base_tools

        if eff_tools_list is not None:
            eff_no_lsp_check = bool(no_lsp or ("lsp" not in eff_tools_list))
            eff_tools_list, tool_validation_errors = validate_omp_session_tools(
                eff_tools_list,
                headless=False,
                no_judge=True,
                no_lsp=eff_no_lsp_check,
                no_extensions=eff_no_extensions,
            )
            if tool_validation_errors:
                return {
                    "ok": False,
                    "exit_code": 2,
                    "error": "Invalid omp --tools configuration for omp session: " + " ; ".join(tool_validation_errors),
                    "response": "",
                    "tool_events": [],
                    "files_modified": [],
                }

        eff_config = config if config is not None else resolve_platodoom_config(cwd=resolve_project_root(work_dir))
        eff_img_budget = max(1, int(active_image_budget or 4))
        eff_detail_tier = str(vision_detail_tier or "medium").strip().lower() or "medium"
        try:
            active_reg = resolve_omp_model_registration(
                served_model_id,
                base_url=norm_url,
                live_model_record=eff_live_record,
                registry_record=registry_record,
                gpu_tier=gpu_tier,
                context_window_override=context_window,
                max_tokens_override=max_tokens,
                active_tools=eff_tools_list,
                compact_tools=eff_compact_tools,
                vision_override=mcp_allowlist.get("vision"),
                image_count_budget=eff_img_budget,
                config=eff_config,
            )
            active_profile = resolve_model_context_profile(
                active_reg.get("canonical_alias") or served_model_id,
                context_window=int(active_reg["contextWindow"]),
                active_tools=eff_tools_list,
                compact_tools=eff_compact_tools,
                requested_max_tokens=int(active_reg["maxTokens"]),
                config=eff_config,
            )
            if active_reg.get("family") == "qwen4_moe" and not active_profile.get("reasoning"):
                active_profile = dict(active_profile)
                active_profile["reasoning"] = True
                if int(active_reg["contextWindow"]) >= 24576:
                    active_profile["profile_class"] = "class_c_large_reasoning"
        except RuntimeError as reg_err:
            return {"ok": False, "exit_code": 1, "error": str(reg_err), "response": "", "tool_events": [], "files_modified": []}

        if not active_profile.get("feasible", True):
            return {
                "ok": False,
                "exit_code": 1,
                "error": str(active_profile.get("budget_warning") or f"Unfeasible context budget for {served_model_id}"),
                "response": "",
                "tool_events": [],
                "files_modified": [],
                "context_profile": active_profile,
            }

        if enable_preflight_offload and prompt_text.strip():
            active_preflight = prepare_preflight_prompt(prompt_text, work_dir, active_profile)
        else:
            est = estimate_prompt_tokens(prompt_text)
            active_preflight = {
                "offloaded": False,
                "effective_prompt": prompt_text,
                "estimated_tokens": est,
                "turn0_budget_tokens": int(active_profile.get("max_turn0_prompt_tokens") or 2048),
                "compacted_tokens": est,
                "dossier_path": None,
                "dossier_rel_path": None,
                "section_count": 0,
                "elapsed_ms": 0.0,
            }
        eff_prompt = str(active_preflight["effective_prompt"])
        preflight_meta = {k: v for k, v in active_preflight.items() if k != "effective_prompt"}

        resolved_add_dirs: List[str] = []
        if add_dirs:
            raw_add_dirs: Sequence[Path | str] = [add_dirs] if isinstance(add_dirs, (str, Path)) else add_dirs
            seen_ad: Set[str] = set()
            for raw_dir in raw_add_dirs:
                rs = str(raw_dir or "").strip()
                if not rs:
                    continue
                rd = Path(rs).expanduser().resolve()
                if rd.is_dir():
                    ds = str(rd)
                    if ds not in seen_ad:
                        seen_ad.add(ds)
                        resolved_add_dirs.append(ds)

        addendum_parts: List[str] = []
        base_addendum = active_profile.get("append_system_prompt")
        if isinstance(base_addendum, str) and base_addendum.strip():
            addendum_parts.append(base_addendum.strip())
        if isinstance(append_system_prompt, str) and append_system_prompt.strip():
            addendum_parts.append(append_system_prompt.strip())
        combined_addendum = "\n\n".join(addendum_parts)

        fp = self.compute_fingerprint(
            {
                "endpoint_url": norm_url,
                "api_key": api_key,
                "served_model_id": active_reg["id"],
                "context_window": active_reg["contextWindow"],
                "work_dir": str(work_dir),
                "session_dir": str(Path(session_dir).expanduser().resolve()) if session_dir else "",
                "agent_dir": str(eff_agent_dir),
                "tools": eff_tools_list or [],
                "thinking": thinking or "",
                "auto_approve": auto_approve,
                "approval_mode": approval_mode or "",
                "disable_mcp": disable_mcp,
                "no_extensions": eff_no_extensions,
                "no_skills": no_skills,
                "no_rules": no_rules,
                "no_context_files": no_context_files,
                "no_lsp": no_lsp,
                "no_session": no_session,
                "add_dirs": sorted(resolved_add_dirs),
                "append_system_prompt": combined_addendum,
                "mcp_servers": mcp_allowlist["servers"],
                "mcp_pinned_tools": mcp_allowlist["pinned_tools"],
                "has_approval_handler": bool(eff_approval_handler is not None and not auto_approve),
                "vision": bool("image" in (active_reg.get("input") or ())),
                "active_image_budget": eff_img_budget,
            }
        )

        current_approved_set = {
            str(t).strip() for t in (session_approved_tools or ()) if str(t).strip()
        }
        approvals_revoked = bool(self._approved_tools_known_by_worker - current_approved_set)

        if cancel_event is not None and cancel_event.is_set():
            early_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")
            return {
                "ok": False,
                "cancelled": True,
                "cancel_reason": early_reason,
                "exit_code": -15,
                "error": f"omp turn aborted by cancel signal ({early_reason})",
                "response": "",
                "partial_text": "",
                "reasoning": None,
                "reasoning_steps": [],
                "tool_events": [],
                "files_modified": [],
                "steps": 0,
                "session_id": self._omp_session_id,
                "session_approved_tools": [],
                "async_notifications": [],
                "rpc_worker_reused": False,
                "rpc_worker_pid": self.pid,
            }

        rpc_worker_reused = False
        need_spawn = (
            not self.is_alive()
            or self._fingerprint != fp
            or approvals_revoked
            or bool(resume_session)
        )

        if need_spawn:
            self._close_locked(grace_sec=1.0)
            default_global_agent_dir = (Path.home() / ".omp" / "agent").resolve()
            is_global_agent_dir = eff_agent_dir.resolve() == default_global_agent_dir
            run_agent_dir = eff_agent_dir
            temp_isolated_agent_dir: Optional[Path] = None

            api_key_expr, tok_file, inject_key_env = _prepare_omp_api_key_auth(api_key)
            attempt_env = _build_sanitized_omp_subprocess_env(
                env,
                api_key=api_key or "EMPTY",
                inject_api_key_env=inject_key_env,
            )
            qualified_model = f"{provider_name}/{active_reg['id']}"
            attempt_env.setdefault("PI_SMOL_MODEL", qualified_model)
            attempt_env.setdefault("PI_SLOW_MODEL", qualified_model)
            attempt_env.setdefault("PI_PLAN_MODEL", qualified_model)
            attempt_env.setdefault("PI_OPENAI_STREAM_FIRST_EVENT_TIMEOUT_MS", "0")
            attempt_env.setdefault("PI_OPENAI_STREAM_IDLE_TIMEOUT_MS", "0")
            attempt_env.setdefault("PI_STREAM_FIRST_EVENT_TIMEOUT_MS", "0")
            attempt_env.setdefault("PI_STREAM_IDLE_TIMEOUT_MS", "0")
            attempt_env.setdefault("PI_SHELL_PREFIX", "set -o pipefail;")

            want_host_mcp_bridge = bool(not disable_mcp and (not eff_no_extensions or mcp_allowlist["servers"]))
            if want_host_mcp_bridge and is_global_agent_dir and agent_dir is None:
                temp_isolated_agent_dir = Path(tempfile.mkdtemp(prefix="platodoom-omp-agent-"))
                try:
                    os.chmod(str(temp_isolated_agent_dir), 0o700)
                except OSError:
                    pass
                run_agent_dir = temp_isolated_agent_dir
                attempt_env["PI_CODING_AGENT_DIR"] = str(run_agent_dir)

            live_vision_active = "image" in (active_reg.get("input") or ())
            sync_target_url = norm_url
            reg_for_yml: Dict[str, Any] = dict(active_reg)
            started_vision_proxy: Optional[Any] = None
            if live_vision_active:
                from platodoom.vision import LocalVisionTransportProxy

                started_vision_proxy = LocalVisionTransportProxy(
                    norm_url,
                    api_key=api_key,
                    vision_enabled=True,
                    detail_tier=eff_detail_tier,
                    active_image_budget=eff_img_budget,
                    image_ledger=image_ledger,
                    engine=str(active_engine or active_reg.get("engine") or "auto"),
                )
                sync_target_url = started_vision_proxy.start()
                reg_for_yml["imageCountBudget"] = max(32, eff_img_budget * 4)

            sync_omp_models_yml(
                run_agent_dir,
                sync_target_url,
                reg_for_yml,
                provider_name=provider_name,
                bun_bin=bun_bin,
                api_key_expr=api_key_expr,
            )

            use_rpc_ui = bool(eff_approval_handler is not None and not auto_approve)
            eff_startup_ms = _resolve_mcp_startup_timeout_ms(
                config=config,
                base_env=base_env if base_env is not None else os.environ,
                default_ms=2500 if use_rpc_ui else 4000,
            )
            has_browser_mcp = False
            bridged_server_names: List[str] = []
            startup_ms = eff_startup_ms
            if disable_mcp or not want_host_mcp_bridge:
                if not is_global_agent_dir:
                    _materialize_isolated_agent_mcp_json(
                        run_agent_dir,
                        work_dir,
                        disable_mcp=True,
                        allow_remove_existing=True,
                    )
            else:
                req_project_trust = bool(
                    isinstance(config, Mapping)
                    and isinstance(config.get("mcp"), Mapping)
                    and config["mcp"].get("require_project_trust", False)
                )
                eff_home_dir = (
                    base_env.get("HOME")
                    if isinstance(base_env, Mapping) and base_env.get("HOME")
                    else None
                )
                bridged_info = _materialize_isolated_agent_mcp_json(
                    run_agent_dir,
                    work_dir,
                    disable_mcp=False,
                    allowed_servers=mcp_allowlist["servers"] if mcp_allowlist["servers"] else None,
                    require_project_trust=req_project_trust,
                    interactive_confirm_fn=interactive_confirm_fn,
                    home_dir=eff_home_dir,
                )
                startup_ms = max(eff_startup_ms, 5000) if mcp_allowlist["pinned_tools"] else eff_startup_ms
                attempt_env["OMP_MCP_STARTUP_TIMEOUT_MS"] = str(startup_ms)
                has_browser_mcp = bool(bridged_info.get("has_browser_mcp"))
                bridged_server_names = [str(s) for s in (bridged_info.get("server_names") or []) if str(s).strip()]

            overlay_extra = _build_omp_overlay_sections(
                provider_name=provider_name,
                disable_mcp=disable_mcp,
                want_host_mcp_bridge=want_host_mcp_bridge,
                has_browser_mcp=has_browser_mcp,
                mcp_startup_ms=startup_ms,
                auto_approve=auto_approve,
                session_approved_tools=session_approved_tools,
                persistent_rpc=True,
            )
            overlay_path = write_ephemeral_omp_config_overlay(
                active_profile["compaction_overlay"],
                extra_sections=overlay_extra or None,
            )

            cmd: List[str] = [
                omp_bin,
                "--mode",
                "rpc-ui" if use_rpc_ui else "rpc",
                *([] if use_rpc_ui else ["--no-ui"]),
                "--model",
                qualified_model,
                "--cwd",
                str(work_dir),
                "--config",
                str(overlay_path),
                "--no-judge",
                "--no-spotlight",
            ]
            for ad in resolved_add_dirs:
                cmd.extend(["--add-dir", ad])
            if combined_addendum:
                cmd.extend(["--append-system-prompt", combined_addendum])
            if no_session:
                cmd.extend(["--no-session", "--no-title"])
            if session_dir is not None and str(session_dir).strip():
                s_dir = Path(session_dir).expanduser().resolve()
                s_dir.mkdir(parents=True, exist_ok=True)
                try:
                    os.chmod(str(s_dir), 0o700)
                except OSError:
                    pass
                cmd.extend(["--session-dir", str(s_dir)])
            if resume_session:
                cmd.extend(["--resume", str(resume_session)])
            elif continue_session:
                cmd.append("--continue")
            if no_skills:
                cmd.append("--no-skills")
            if no_rules:
                cmd.append("--no-rules")
            if no_context_files:
                cmd.append("--no-context-files")
            if eff_no_extensions:
                cmd.append("--no-extensions")
            if eff_tools_list is not None:
                cmd.extend(["--tools", ",".join(eff_tools_list)])
                if "lsp" not in eff_tools_list:
                    cmd.append("--no-lsp")
            if no_lsp and "--no-lsp" not in cmd:
                cmd.append("--no-lsp")
            if thinking:
                cmd.extend(["--thinking", str(thinking).strip()])
            if auto_approve:
                cmd.append("--auto-approve")
            if approval_mode:
                cmd.extend(["--approval-mode", str(approval_mode).strip()])

            popen_kwargs: Dict[str, Any] = {
                "cwd": str(work_dir),
                "env": attempt_env,
                "stdin": subprocess.PIPE,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.PIPE,
                "text": True,
                "bufsize": 1,
            }
            if self._started_new_session:
                popen_kwargs["start_new_session"] = True
            proc = subprocess.Popen(cmd, **popen_kwargs)

            with self._state_lock:
                self._closing_or_aborting = False
                self._proc = proc
                self._fingerprint = fp
                self._approved_tools_known_by_worker = set(current_approved_set)
                self._client_session_approved_tools = {t.lower() for t in current_approved_set}
                self._overlay_path = overlay_path
                self._api_key_file = tok_file
                self._temp_isolated_agent_dir = temp_isolated_agent_dir
                self._vision_proxy = started_vision_proxy
                self._worker_pid = proc.pid
                self._ready_event.clear()
                self._mcp_expected_prefixes = {
                    re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
                    for s in bridged_server_names
                    if s
                }
                self._mcp_mounted_prefixes.clear()
                self._mcp_last_mount_at = 0.0
                self._mcp_discovery_done_event.clear()
                self._stderr_ring.clear()

            stdout_t = threading.Thread(
                target=self._stdout_reader_loop, args=(proc,), daemon=True, name=f"omp-rpc-stdout-{proc.pid}"
            )
            stderr_t = threading.Thread(
                target=self._stderr_reader_loop, args=(proc,), daemon=True, name=f"omp-rpc-stderr-{proc.pid}"
            )
            with self._state_lock:
                self._stdout_thread = stdout_t
                self._stderr_thread = stderr_t
            stdout_t.start()
            stderr_t.start()

            # Wait up to 20s for `ready` frame while remaining responsive to cancel_event
            ready_deadline = time.monotonic() + 20.0
            while not self._ready_event.is_set():
                if cancel_event is not None and cancel_event.is_set():
                    self._close_locked(grace_sec=0.3)
                    reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")
                    return {
                        "ok": False,
                        "cancelled": True,
                        "cancel_reason": reason,
                        "exit_code": -15,
                        "error": f"omp turn cancelled during worker startup ({reason})",
                        "response": "",
                        "partial_text": "",
                        "reasoning": None,
                        "reasoning_steps": [],
                        "tool_events": [],
                        "files_modified": [],
                        "steps": 0,
                        "session_id": self._omp_session_id,
                        "session_approved_tools": [],
                        "async_notifications": [],
                        "rpc_worker_reused": False,
                        "rpc_worker_pid": None,
                    }
                if time.monotonic() >= ready_deadline or proc.poll() is not None:
                    break
                self._ready_event.wait(timeout=0.03)

            if proc.poll() is not None:
                stderr_tail = "".join(self._stderr_ring).strip()
                rc_dead = proc.returncode if proc.returncode is not None else 1
                self._close_locked(grace_sec=0.2)
                return {
                    "ok": False,
                    "cancelled": False,
                    "exit_code": rc_dead or 1,
                    "error": stderr_tail or f"Persistent omp --mode rpc-ui exited during startup (code {rc_dead})",
                    "response": "",
                    "reasoning": None,
                    "reasoning_steps": [],
                    "tool_events": [],
                    "files_modified": [],
                    "steps": 0,
                    "session_id": self._omp_session_id,
                    "session_approved_tools": [],
                    "async_notifications": [],
                    "rpc_worker_reused": False,
                    "rpc_worker_pid": None,
                }

            # In rpc-ui mode (hasUI=true), omp emits `ready` while background `rn` runs
            # `discoverAndConnect(startupTimeoutMs)` followed by `waitForStartup(KJe=1500ms)`.
            # On `prompt`, omp awaits `rn` for `KJe=1500ms`, so sending `prompt` either once
            # all expected bridged servers mount (`_mcp_discovery_done_event`) OR once
            # `startupTimeoutMs + 0.35s` has elapsed guarantees `rn` settles within `KJe`
            # (`0` `Turn started before MCP discovery finished` races, `ERR-20-05`).
            if use_rpc_ui and bridged_server_names:
                mcp_wait_cap = min(max((float(startup_ms) / 1000.0) + 0.35, 1.5), 5.5)
                mcp_deadline = time.monotonic() + mcp_wait_cap
                while not self._mcp_discovery_done_event.is_set():
                    if cancel_event is not None and cancel_event.is_set():
                        break
                    if proc.poll() is not None or time.monotonic() >= mcp_deadline:
                        break
                    self._mcp_discovery_done_event.wait(timeout=0.05)
        else:
            rpc_worker_reused = True
            self.update_vision_policy(
                vision_enabled=bool("image" in (active_reg.get("input") or ())),
                detail_tier=eff_detail_tier,
                active_image_budget=eff_img_budget,
                engine=str(active_engine or active_reg.get("engine") or "auto"),
                image_ledger=image_ledger,
            )

        # Drain any unsolicited idle async wakeup notifications accumulated between turns
        drained_notifications: List[Dict[str, Any]] = []
        with self._state_lock:
            while self._idle_async_notifications:
                drained_notifications.append(self._idle_async_notifications.popleft())
            turn_queue: queue.Queue[Optional[Dict[str, Any]]] = queue.Queue()
            self._active_turn_queue = turn_queue

        rpc_prompt_req_id = f"prompt-{uuid.uuid4().hex[:8]}"
        step_index = 0
        streamed_text_chunks: List[str] = []
        final_text = ""
        reasoning_acc = _StepReasoningAccumulator()
        tool_events: List[Dict[str, Any]] = []
        pending_tool_calls: Dict[str, Tuple[str, Any]] = {}
        files_modified: List[str] = []
        stream_error_msg: Optional[str] = None
        non_json_stdout: List[str] = []
        newly_approved_session_tools: List[str] = []
        runtime_session_approved_tools: Set[str] = {
            t.lower() for t in current_approved_set
        } | set(self._client_session_approved_tools)
        consecutive_rate_limit_hits = [0]
        consecutive_non_interactive_denials = [0]
        cancelled_by_user = False
        cancelled_by_signal = False
        cancel_reason: Optional[str] = None
        rpc_completed = False
        worker_crashed = False
        turn_deadline = (
            (time.monotonic() + float(max_time_sec))
            if (max_time_sec is not None and not isinstance(max_time_sec, bool) and float(max_time_sec) > 0)
            else None
        )

        def _is_cancelled() -> bool:
            return bool(
                cancelled_by_user
                or cancelled_by_signal
                or (cancel_event is not None and cancel_event.is_set())
            )

        try:
            rpc_prompt_frame: Dict[str, Any] = {
                "id": rpc_prompt_req_id,
                "type": "prompt",
                "message": eff_prompt,
            }
            if images:
                rpc_prompt_frame["images"] = [dict(im) for im in images]
            sent_ok = self._send_rpc_frame(rpc_prompt_frame)
            if not sent_ok:
                worker_crashed = True
                stream_error_msg = "Failed writing prompt frame to persistent omp RPC worker stdin"
            else:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled_by_signal = True
                        if cancel_reason is None:
                            cancel_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")
                        break
                    if turn_deadline is not None and time.monotonic() >= turn_deadline:
                        stream_error_msg = f"omp RPC turn timed out after {max_time_sec}s"
                        worker_crashed = True
                        break
                    try:
                        ev = turn_queue.get(timeout=0.03)
                    except queue.Empty:
                        if not self.is_alive():
                            worker_crashed = True
                            break
                        continue

                    if ev is None:
                        worker_crashed = True
                        break
                    if "_non_json" in ev:
                        non_json_stdout.append(str(ev["_non_json"]))
                        continue

                    ev_type = ev.get("type")
                    if ev_type == "response":
                        if ev.get("id") == rpc_prompt_req_id and ev.get("command") == "prompt":
                            if ev.get("success") is False:
                                err_r = str(ev.get("error") or "omp RPC prompt command failed").strip()
                                if err_r and not stream_error_msg:
                                    stream_error_msg = err_r
                                break
                        continue

                    if ev_type == "extension_ui_request":
                        req_id = str(ev.get("id") or "")
                        method = str(ev.get("method") or "")
                        if method in _NON_BLOCKING_RPC_UI_METHODS or not req_id:
                            continue
                        enriched_ev, subject_tool, orig_approve_once, synthetic_session_opt = (
                            _enrich_omp_approval_request(ev, pending_tool_calls)
                        )
                        if (
                            method == "select"
                            and subject_tool
                            and subject_tool.lower() in runtime_session_approved_tools
                            and orig_approve_once
                        ):
                            self._send_rpc_frame(
                                {"type": "extension_ui_response", "id": req_id, "value": orig_approve_once}
                            )
                            continue
                        if method in ("select", "confirm") and eff_approval_handler is not None:
                            try:
                                decision = eff_approval_handler(enriched_ev)
                            except KeyboardInterrupt:
                                cancelled_by_user = True
                                cancel_reason = "ctrl_c"
                                self._send_rpc_frame(
                                    {"type": "extension_ui_response", "id": req_id, "cancelled": True}
                                )
                                break
                            except Exception:
                                decision = {"cancelled": True}

                            if not isinstance(decision, Mapping):
                                decision = {"cancelled": True}
                            if decision.get("abort"):
                                cancelled_by_user = True
                                cancel_reason = str(decision.get("cancel_reason") or "esc")
                                self._send_rpc_frame(
                                    {"type": "extension_ui_response", "id": req_id, "cancelled": True}
                                )
                                break

                            rpc_resp: Dict[str, Any] = {"type": "extension_ui_response", "id": req_id}
                            if method == "select":
                                if decision.get("cancelled"):
                                    rpc_resp["cancelled"] = True
                                elif "value" in decision and decision["value"] is not None:
                                    chosen_val = str(decision["value"])
                                    granted_tool = extract_session_approved_tool_from_option(chosen_val)
                                    if granted_tool:
                                        if granted_tool not in newly_approved_session_tools:
                                            newly_approved_session_tools.append(granted_tool)
                                        runtime_session_approved_tools.add(granted_tool.lower())
                                        self._client_session_approved_tools.add(granted_tool.lower())
                                    if (
                                        synthetic_session_opt is not None
                                        and chosen_val == synthetic_session_opt
                                        and orig_approve_once
                                    ):
                                        rpc_resp["value"] = orig_approve_once
                                    else:
                                        rpc_resp["value"] = chosen_val
                                else:
                                    rpc_resp["cancelled"] = True
                            else:
                                if decision.get("cancelled"):
                                    rpc_resp["cancelled"] = True
                                else:
                                    rpc_resp["confirmed"] = bool(decision.get("confirmed", False))
                            self._send_rpc_frame(rpc_resp)
                        else:
                            self._send_rpc_frame(
                                {"type": "extension_ui_response", "id": req_id, "cancelled": True}
                            )
                        continue

                    if ev_type == "session" and ev.get("id"):
                        self._omp_session_id = str(ev["id"])
                    elif ev_type == "message_update":
                        ame = ev.get("assistantMessageEvent") or {}
                        atype = ame.get("type")
                        delta = ame.get("delta")
                        if atype == "thinking_delta" and isinstance(delta, str) and delta:
                            reasoning_acc.add_delta(delta)
                            if not _is_cancelled():
                                if reasoning_callback is not None:
                                    reasoning_callback(delta)
                                if event_callback is not None:
                                    event_callback(
                                        {
                                            "type": "reasoning_delta",
                                            "step": step_index,
                                            "delta": delta,
                                            "content": delta,
                                        }
                                    )
                                if emit_ndjson:
                                    step_index += 1
                                    _emit(
                                        {
                                            "event": "step_update",
                                            "step_update": {
                                                "step_index": step_index,
                                                "state": "ACTIVE",
                                                "step_type": "agent_response",
                                                "thought": delta,
                                            },
                                        }
                                    )
                        elif atype == "text_delta" and isinstance(delta, str) and delta:
                            streamed_text_chunks.append(delta)
                            if not _is_cancelled():
                                if stream_callback is not None:
                                    stream_callback(delta)
                                if event_callback is not None:
                                    event_callback(
                                        {
                                            "type": "token_delta",
                                            "step": step_index,
                                            "delta": delta,
                                            "content": delta,
                                        }
                                    )
                                if emit_ndjson:
                                    step_index += 1
                                    _emit(
                                        {
                                            "event": "step_update",
                                            "step_update": {
                                                "step_index": step_index,
                                                "state": "ACTIVE",
                                                "step_type": "agent_response",
                                                "text_delta": delta,
                                            },
                                        }
                                    )
                        elif atype == "error":
                            err_obj = ame.get("error") or ame.get("reason") or ame.get("message")
                            err_msg_val = (
                                str(err_obj.get("errorMessage") or err_obj.get("message") or "").strip()
                                if isinstance(err_obj, Mapping)
                                else str(err_obj or "").strip()
                            )
                            if err_msg_val and not stream_error_msg:
                                stream_error_msg = err_msg_val
                    elif ev_type == "error":
                        err_raw = ev.get("error") or ev.get("message")
                        err_txt = (
                            str(err_raw.get("message") or err_raw.get("errorMessage") or "").strip()
                            if isinstance(err_raw, Mapping)
                            else str(err_raw or "").strip()
                        )
                        if err_txt and not stream_error_msg:
                            stream_error_msg = err_txt
                    elif ev_type == "tool_execution_start":
                        reasoning_acc.flush_step()
                        t_name = str(ev.get("toolName") or "tool")
                        t_args = ev.get("args") or {}
                        t_call_id = str(ev.get("toolCallId") or f"tc-{len(tool_events)}")
                        pending_tool_calls[t_call_id] = (t_name, t_args)
                        tool_events.append({"id": t_call_id, "tool": t_name, "name": t_name, "arguments": t_args})
                        if not _is_cancelled():
                            if event_callback is not None:
                                event_callback(
                                    {
                                        "type": "tool_call",
                                        "step": step_index,
                                        "name": t_name,
                                        "arguments": t_args,
                                    }
                                )
                            if emit_ndjson:
                                step_index += 1
                                _emit(
                                    {
                                        "event": "step_update",
                                        "step_update": {
                                            "step_index": step_index,
                                            "state": "ACTIVE",
                                            "step_type": "tool",
                                            "tool_name": t_name,
                                            "tool_info": t_args,
                                        },
                                    }
                                )
                    elif ev_type == "tool_execution_end":
                        loop_guard = _process_omp_tool_execution_end(
                            ev,
                            pending_tool_calls=pending_tool_calls,
                            tool_events=tool_events,
                            files_modified=files_modified,
                            eff_approval_handler=eff_approval_handler,
                            auto_approve=auto_approve,
                            consecutive_rate_limit_hits=consecutive_rate_limit_hits,
                            is_cancelled=_is_cancelled(),
                            event_callback=event_callback,
                            step_index=step_index,
                            consecutive_non_interactive_denials=consecutive_non_interactive_denials,
                        )
                        if loop_guard == "non_interactive_approval_loop":
                            stream_error_msg = (
                                "Tool requires approval but no interactive UI available; "
                                "halting repeated non-interactive retries. Re-run with `--yolo` or in an interactive terminal."
                            )
                            worker_crashed = True
                            break
                    elif ev_type in ("message_end", "turn_end"):
                        reasoning_acc.flush_step()
                        msg = ev.get("message") or {}
                        if isinstance(msg, Mapping) and msg.get("role") == "assistant":
                            msg_err = _extract_assistant_error(msg)
                            if msg_err:
                                stream_error_msg = msg_err
                            joined_txt, joined_think = _extract_assistant_text_and_thinking(msg)
                            if joined_txt:
                                final_text = joined_txt
                            if joined_think:
                                reasoning_acc.merge_message_thinking(joined_think)
                    elif ev_type == "agent_end":
                        reasoning_acc.flush_step()
                        had_streamed_reasoning = bool(reasoning_acc.steps)
                        for msg in ev.get("messages") or []:
                            if isinstance(msg, Mapping) and msg.get("role") == "assistant":
                                msg_err = _extract_assistant_error(msg)
                                if msg_err and not stream_error_msg:
                                    stream_error_msg = msg_err
                                joined_txt, joined_think = _extract_assistant_text_and_thinking(msg)
                                if joined_txt:
                                    final_text = joined_txt
                                if joined_think and not had_streamed_reasoning:
                                    reasoning_acc.merge_message_thinking(joined_think)
                    elif ev_type == "prompt_result":
                        if ev.get("id") in (None, rpc_prompt_req_id):
                            reasoning_acc.flush_step()
                            pr_status = str(ev.get("status") or "").strip().lower()
                            pr_err = ev.get("error")
                            if pr_err and not stream_error_msg:
                                stream_error_msg = (
                                    str(pr_err.get("message") or pr_err.get("error") or pr_err).strip()
                                    if isinstance(pr_err, Mapping)
                                    else str(pr_err).strip()
                                )
                            elif pr_status in ("error", "failed") and not stream_error_msg:
                                stream_error_msg = f"omp RPC prompt ended with status={pr_status}"
                            rpc_completed = True
                            break
        except KeyboardInterrupt:
            cancelled_by_user = True
            cancel_reason = "ctrl_c"
        finally:
            _abort_flag = bool(
                cancelled_by_user
                or cancelled_by_signal
                or worker_crashed
                or (cancel_event is not None and cancel_event.is_set())
            )
            with self._state_lock:
                if _abort_flag:
                    self._closing_or_aborting = True
                self._active_turn_queue = None

        if cancel_event is not None and cancel_event.is_set() and not cancelled_by_user:
            cancelled_by_signal = True
            if cancel_reason is None:
                cancel_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")

        partial_text = final_text if final_text else "".join(streamed_text_chunks)
        if not final_text and streamed_text_chunks:
            final_text = "".join(streamed_text_chunks).strip()
        joined_reasoning = reasoning_acc.joined_text()
        reasoning_steps = list(reasoning_acc.steps)

        if cancelled_by_user or cancelled_by_signal or worker_crashed:
            with self._state_lock:
                self._closing_or_aborting = True
            self._send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
            self._close_locked(grace_sec=0.3)
            if (cancelled_by_user or cancelled_by_signal) and session_dir is not None and not no_session:
                eff_reason = cancel_reason or ("ctrl_c" if cancelled_by_user else "esc")
                _sanitize_omp_session_jsonl_after_cancel(
                    session_dir,
                    cancelled_prompt=eff_prompt,
                    partial_text=partial_text,
                    partial_reasoning=joined_reasoning,
                    cancel_reason=eff_reason,
                )
        else:
            self._approved_tools_known_by_worker.update(newly_approved_session_tools)

        omp_session_id = self._omp_session_id
        if not omp_session_id and session_dir is not None and not no_session:
            omp_session_id = _discover_latest_omp_session_id(session_dir)
            self._omp_session_id = omp_session_id

        if cancelled_by_user or cancelled_by_signal:
            eff_reason = cancel_reason or ("ctrl_c" if cancelled_by_user else "esc")
            return {
                "ok": False,
                "cancelled": True,
                "cancel_reason": eff_reason,
                "exit_code": 130 if cancelled_by_user else -15,
                "error": (
                    "omp turn cancelled by operator (Esc)"
                    if eff_reason == "esc"
                    else (
                        "omp turn cancelled by operator (Ctrl-C)"
                        if cancelled_by_user
                        else f"omp turn aborted by cancel signal ({eff_reason})"
                    )
                ),
                "response": final_text,
                "partial_text": partial_text,
                "reasoning": joined_reasoning,
                "reasoning_steps": reasoning_steps,
                "tool_events": tool_events,
                "files_modified": files_modified,
                "steps": step_index,
                "model_id": clean_model_id,
                "served_model_id": active_reg["id"],
                "context_window": active_reg["contextWindow"],
                "max_tokens": active_reg["maxTokens"],
                "session_id": omp_session_id,
                "session_approved_tools": newly_approved_session_tools,
                "preflight": preflight_meta,
                "compaction_overlay": dict(active_profile["compaction_overlay"]),
                "async_notifications": drained_notifications,
                "rpc_worker_reused": rpc_worker_reused,
                "rpc_worker_pid": self.pid,
            }

        empty_without_tools = not final_text.strip() and not tool_events
        failed = worker_crashed or bool(stream_error_msg) or empty_without_tools
        if failed:
            diag_parts = []
            if stream_error_msg:
                diag_parts.append(stream_error_msg)
            stderr_tail = "".join(self._stderr_ring).strip()
            if stderr_tail:
                diag_parts.append(stderr_tail)
            if non_json_stdout:
                diag_parts.append("stdout: " + " | ".join(non_json_stdout[-5:]))
            if not diag_parts and empty_without_tools:
                diag_parts.append("Persistent omp RPC turn completed with empty assistant response and no tool calls")
            err_msg = " | ".join(diag_parts) if diag_parts else "Persistent omp RPC turn failed"
            return {
                "ok": False,
                "cancelled": False,
                "exit_code": 1,
                "error": err_msg,
                "response": final_text,
                "partial_text": partial_text,
                "reasoning": joined_reasoning,
                "reasoning_steps": reasoning_steps,
                "tool_events": tool_events,
                "files_modified": files_modified,
                "steps": step_index,
                "model_id": clean_model_id,
                "served_model_id": active_reg["id"],
                "context_window": active_reg["contextWindow"],
                "max_tokens": active_reg["maxTokens"],
                "session_id": omp_session_id,
                "session_approved_tools": newly_approved_session_tools,
                "preflight": preflight_meta,
                "compaction_overlay": dict(active_profile["compaction_overlay"]),
                "async_notifications": drained_notifications,
                "rpc_worker_reused": rpc_worker_reused,
                "rpc_worker_pid": self.pid,
            }

        return {
            "ok": True,
            "cancelled": False,
            "exit_code": 0,
            "response": final_text,
            "reasoning": joined_reasoning,
            "reasoning_steps": reasoning_steps,
            "error": None,
            "tool_events": tool_events,
            "files_modified": files_modified,
            "steps": step_index,
            "model_id": clean_model_id,
            "served_model_id": active_reg["id"],
            "context_window": active_reg["contextWindow"],
            "max_tokens": active_reg["maxTokens"],
            "session_id": omp_session_id,
            "session_approved_tools": newly_approved_session_tools,
            "preflight": preflight_meta,
            "compaction_overlay": dict(active_profile["compaction_overlay"]),
            "recovery_attempted": False,
            "completion_contract": None,
            "completion_closeout": None,
            "async_notifications": drained_notifications,
            "rpc_worker_reused": rpc_worker_reused,
            "rpc_worker_pid": self.pid,
        }


def run_omp_turn(
    prompt: str,
    cwd: Path | str,
    endpoint_url: str,
    api_key: str,
    model_id: str,
    context_window: Optional[int] = None,
    max_tokens: Optional[int] = None,
    emit_ndjson: bool = False,
    stream_callback: Optional[Callable[[Any], None]] = None,
    reasoning_callback: Optional[Callable[[str], None]] = None,
    event_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    *,
    no_session: bool = False,
    session_dir: Optional[Path | str] = None,
    continue_session: bool = False,
    resume_session: Optional[str] = None,
    tools: Optional[Sequence[str] | str] = None,
    thinking: Optional[str] = None,
    auto_approve: bool = False,
    approval_mode: Optional[str] = None,
    approval_handler: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
    interactive_confirm_fn: Optional[Callable[..., Any]] = None,
    session_approved_tools: Optional[Sequence[str]] = None,
    disable_mcp: bool = False,
    agent_dir: Optional[Path | str] = None,
    provider_name: str = "sandcastle",
    verify_endpoint: bool = True,
    verify_timeout_sec: float = DEFAULT_VERIFY_TIMEOUT_SEC,
    gpu_tier: Optional[str] = None,
    live_model_record: Optional[Mapping[str, Any]] = None,
    registry_record: Optional[Mapping[str, Any]] = None,
    config: Optional[Dict[str, Any]] = None,
    compact_tools: bool = False,
    builtin_tools: Optional[Sequence[str] | str] = None,
    mcp_servers: Optional[Sequence[str] | str] = None,
    mcp_pinned_tools: Optional[Sequence[str] | str] = None,
    vision: Optional[bool] = None,
    images: Optional[Sequence[Mapping[str, Any]]] = None,
    image_metadata: Optional[Sequence[Mapping[str, Any]]] = None,
    vision_detail_tier: Optional[str] = None,
    active_image_budget: Optional[int] = None,
    image_ledger: Optional[Any] = None,
    active_engine: Optional[str] = None,
    enable_preflight_offload: bool = True,
    enable_completion_closeout: bool = True,
    add_dirs: Optional[Sequence[Path | str] | Path | str] = None,
    no_skills: bool = False,
    no_rules: bool = False,
    no_context_files: bool = False,
    no_extensions: bool = False,
    no_lsp: bool = False,
    max_time_sec: Optional[float] = None,
    cancel_event: Optional[threading.Event] = None,
    base_env: Optional[Mapping[str, str]] = None,
    append_system_prompt: Optional[str] = None,
    persistent_rpc: bool = False,
    rpc_session: Optional[OmpRpcSession] = None,
) -> Dict[str, Any]:
    """Executes one agent turn through the native `omp` harness (delegates to persistent `OmpRpcSession` when supplied)."""
    if rpc_session is not None:
        return rpc_session.run_turn(
            prompt=prompt,
            cwd=cwd,
            endpoint_url=endpoint_url,
            api_key=api_key,
            model_id=model_id,
            context_window=context_window,
            max_tokens=max_tokens,
            emit_ndjson=emit_ndjson,
            stream_callback=stream_callback,
            reasoning_callback=reasoning_callback,
            event_callback=event_callback,
            no_session=no_session,
            session_dir=session_dir,
            continue_session=continue_session,
            resume_session=resume_session,
            tools=tools,
            thinking=thinking,
            auto_approve=auto_approve,
            approval_mode=approval_mode,
            approval_handler=approval_handler,
            interactive_confirm_fn=interactive_confirm_fn,
            session_approved_tools=session_approved_tools,
            disable_mcp=disable_mcp,
            agent_dir=agent_dir,
            provider_name=provider_name,
            verify_endpoint=verify_endpoint,
            verify_timeout_sec=verify_timeout_sec,
            gpu_tier=gpu_tier,
            live_model_record=live_model_record,
            registry_record=registry_record,
            config=config,
            compact_tools=compact_tools,
            builtin_tools=builtin_tools,
            mcp_servers=mcp_servers,
            mcp_pinned_tools=mcp_pinned_tools,
            vision=vision,
            images=images,
            image_metadata=image_metadata,
            vision_detail_tier=vision_detail_tier,
            active_image_budget=active_image_budget,
            image_ledger=image_ledger,
            active_engine=active_engine,
            enable_preflight_offload=enable_preflight_offload,
            enable_completion_closeout=enable_completion_closeout,
            add_dirs=add_dirs,
            no_skills=no_skills,
            no_rules=no_rules,
            no_context_files=no_context_files,
            no_extensions=no_extensions,
            no_lsp=no_lsp,
            max_time_sec=max_time_sec,
            cancel_event=cancel_event,
            base_env=base_env,
            append_system_prompt=append_system_prompt,
            persistent_rpc=True,
        )
    norm_url = normalize_colab_endpoint_url(endpoint_url)
    if not norm_url:
        err = "Empty endpoint_url provided to run_omp_turn"
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        return {"ok": False, "exit_code": 1, "error": err, "response": "", "tool_events": [], "files_modified": []}

    raw_model = str(model_id or "").strip()
    if not raw_model:
        err = "Empty model_id provided to run_omp_turn"
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        return {"ok": False, "exit_code": 1, "error": err, "response": "", "tool_events": [], "files_modified": []}

    prompt_text = str(prompt or "")
    if not prompt_text.strip() and not continue_session and not resume_session:
        err = "Empty prompt provided to run_omp_turn"
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        return {"ok": False, "exit_code": 2, "error": err, "response": "", "tool_events": [], "files_modified": []}

    clean_model_id = _strip_precision_suffix(raw_model)

    try:
        omp_bin, bun_bin, env = resolve_omp_runtime_env(base_env=base_env)
    except FileNotFoundError as exc:
        err = str(exc)
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        return {"ok": False, "exit_code": 127, "error": err, "response": "", "tool_events": [], "files_modified": []}

    eff_agent_dir = resolve_omp_agent_dir(agent_dir, base_env=base_env)
    if agent_dir is not None or (base_env is not None and base_env.get("PI_CODING_AGENT_DIR")):
        env["PI_CODING_AGENT_DIR"] = str(eff_agent_dir)

    eff_approval_handler = approval_handler
    if eff_approval_handler is None and interactive_confirm_fn is not None:
        eff_approval_handler = adapt_confirm_fn_to_omp_approval_handler(interactive_confirm_fn)
    use_rpc_mode = bool(eff_approval_handler is not None)
    eff_no_extensions = bool(no_extensions or disable_mcp)

    eff_live_record = dict(live_model_record) if isinstance(live_model_record, Mapping) else None
    served_model_id = clean_model_id
    if verify_endpoint:
        probe = probe_colab_qwen_endpoint(
            norm_url,
            api_key=None if api_key in ("", "EMPTY") else api_key,
            bearer_token=None if api_key in ("", "EMPTY") else api_key,
            expected_model=clean_model_id,
            timeout_sec=min(max(float(verify_timeout_sec), 0.2), 5.0),
            verify_inference=False,
        )
        if not probe.get("ok"):
            err = _format_preflight_endpoint_error(norm_url, clean_model_id, probe)
            if emit_ndjson:
                _emit({"event": "result", "result": {"error": err}})
            return {
                "ok": False,
                "exit_code": 1,
                "error": err,
                "endpoint_state": probe.get("endpoint_state"),
                "diagnostic_excerpt": probe.get("diagnostic_excerpt"),
                "response": "",
                "tool_events": [],
                "files_modified": [],
            }
        served_list = list(probe.get("served_models") or probe.get("models") or [])
        details_map = dict(probe.get("model_details") or {})
        served_model_id = _select_served_model_id(clean_model_id, served_list, details_map)
        if eff_live_record is None:
            eff_live_record = details_map.get(served_model_id)

    # Resolve explicit tool selection without silently stripping native omp agency (Spec 873 §3.2 & Spec 874 §4.4.3)
    eff_compact_tools = bool(compact_tools or os.environ.get("SANDCASTLE_OMP_COMPACT_TOOLS") == "1")
    eff_tools_list: Optional[List[str]] = None
    if tools is not None:
        if isinstance(tools, str):
            parsed_t = [t.strip() for t in tools.split(",") if t.strip()]
        else:
            parsed_t = [str(t).strip() for t in tools if str(t).strip()]
        if parsed_t:
            eff_tools_list = parsed_t
    elif eff_compact_tools:
        eff_tools_list = list(OMP_COMPACT_CODING_TOOLS)
        print(
            f"[omp-context] Explicit compact_tools profile active: {','.join(eff_tools_list)}",
            file=sys.stderr,
            flush=True,
        )

    work_dir = Path(cwd).resolve()
    if disable_mcp or (eff_no_extensions and builtin_tools is None and mcp_servers is None and mcp_pinned_tools is None):
        mcp_allowlist: Dict[str, Any] = {
            "agent_name": None,
            "builtin_tools": [],
            "servers": [],
            "pinned_tools": [],
            "vision": vision,
        }
    else:
        mcp_allowlist = resolve_scoped_mcp_allowlist(
            work_dir,
            explicit_builtin_tools=builtin_tools,
            explicit_servers=mcp_servers,
            explicit_pinned_tools=mcp_pinned_tools,
            explicit_vision=vision,
            env=os.environ,
        )
    if eff_tools_list is None and mcp_allowlist["builtin_tools"]:
        eff_tools_list = list(mcp_allowlist["builtin_tools"])
        print(
            f"[omp-tools] Scoped built-in tool allowlist active: {','.join(eff_tools_list)}",
            file=sys.stderr,
            flush=True,
        )
    if mcp_allowlist["pinned_tools"]:
        default_builtins = [
            t for t in OMP_DEFAULT_BUILTIN_TOOLS if not (no_lsp and t in OMP_LSP_GATED_TOOLS)
        ]
        base_tools = (
            list(eff_tools_list)
            if eff_tools_list is not None
            else (
                list(mcp_allowlist["builtin_tools"])
                if mcp_allowlist.get("builtin_tools")
                else (list(OMP_COMPACT_CODING_TOOLS) if eff_compact_tools else default_builtins)
            )
        )
        for pt in mcp_allowlist["pinned_tools"]:
            if pt not in base_tools:
                base_tools.append(pt)
        eff_tools_list = base_tools
        print(
            f"[omp-mcp] Scoped MCP allowlist active (servers={','.join(mcp_allowlist['servers'])}, "
            f"pinned={','.join(mcp_allowlist['pinned_tools'])})",
            file=sys.stderr,
            flush=True,
        )
    elif mcp_allowlist["servers"]:
        print(
            f"[omp-mcp] Scoped MCP servers active (xd:// lazy mode): {','.join(mcp_allowlist['servers'])}",
            file=sys.stderr,
            flush=True,
        )
    if eff_tools_list is not None:
        eff_no_lsp_check = bool(no_lsp or ("lsp" not in eff_tools_list))
        eff_tools_list, tool_validation_errors = validate_omp_session_tools(
            eff_tools_list,
            headless=not use_rpc_mode,
            no_judge=True,
            no_lsp=eff_no_lsp_check,
            no_extensions=eff_no_extensions,
        )
        if tool_validation_errors:
            err = "Invalid omp --tools configuration for omp session: " + " ; ".join(tool_validation_errors)
            if emit_ndjson:
                _emit({"event": "result", "result": {"error": err}})
            return {
                "ok": False,
                "exit_code": 2,
                "error": err,
                "response": "",
                "tool_events": [],
                "files_modified": [],
            }
    eff_config = config if config is not None else resolve_platodoom_config(cwd=resolve_project_root(work_dir))

    eff_img_budget = max(1, int(active_image_budget or 4))
    eff_detail_tier = str(vision_detail_tier or "medium").strip().lower() or "medium"

    def _build_reg_and_profile(
        *,
        ctx_override: Optional[int],
        live_rec: Optional[Mapping[str, Any]],
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        reg = resolve_omp_model_registration(
            served_model_id,
            base_url=norm_url,
            live_model_record=live_rec,
            registry_record=registry_record,
            gpu_tier=gpu_tier,
            context_window_override=ctx_override,
            max_tokens_override=max_tokens,
            active_tools=eff_tools_list,
            compact_tools=eff_compact_tools,
            vision_override=mcp_allowlist.get("vision"),
            image_count_budget=eff_img_budget,
            config=eff_config,
        )
        prof = resolve_model_context_profile(
            reg.get("canonical_alias") or served_model_id,
            context_window=int(reg["contextWindow"]),
            active_tools=eff_tools_list,
            compact_tools=eff_compact_tools,
            requested_max_tokens=int(reg["maxTokens"]),
            config=eff_config,
        )
        if reg.get("family") == "qwen4_moe" and not prof.get("reasoning"):
            prof = dict(prof)
            prof["reasoning"] = True
            if int(reg["contextWindow"]) >= 24576:
                prof["profile_class"] = "class_c_large_reasoning"
        return reg, prof

    try:
        model_reg, context_profile = _build_reg_and_profile(ctx_override=context_window, live_rec=eff_live_record)
    except RuntimeError as reg_err:
        err = str(reg_err)
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        return {
            "ok": False,
            "exit_code": 1,
            "error": err,
            "response": "",
            "tool_events": [],
            "files_modified": [],
        }

    if not context_profile.get("feasible", True):
        err = str(context_profile.get("budget_warning") or f"Unfeasible context budget for {served_model_id}")
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        return {
            "ok": False,
            "exit_code": 1,
            "error": err,
            "response": "",
            "tool_events": [],
            "files_modified": [],
            "context_profile": context_profile,
        }

    if context_profile.get("budget_warning"):
        warn_msg = str(context_profile["budget_warning"])
        print(f"[omp-context warning] {warn_msg}", file=sys.stderr, flush=True)
        if event_callback is not None:
            event_callback({"type": "context_budget_warning", "message": warn_msg, "context_profile": context_profile})

    def _run_preflight(
        active_profile: Mapping[str, Any],
        *,
        budget_override: Optional[int] = None,
    ) -> Dict[str, Any]:
        if not enable_preflight_offload or not prompt_text.strip():
            est = estimate_prompt_tokens(prompt_text)
            return {
                "offloaded": False,
                "effective_prompt": prompt_text,
                "estimated_tokens": est,
                "turn0_budget_tokens": int(active_profile.get("max_turn0_prompt_tokens") or 2048),
                "compacted_tokens": est,
                "dossier_path": None,
                "dossier_rel_path": None,
                "section_count": 0,
                "elapsed_ms": 0.0,
            }
        pf = prepare_preflight_prompt(prompt_text, work_dir, active_profile, budget_override_tokens=budget_override)
        if pf["offloaded"]:
            pf_summary = (
                f"[omp-context preflight] Offloaded Turn-0 prompt ({pf['estimated_tokens']} est. tok > "
                f"budget {pf['turn0_budget_tokens']} tok for live max_model_len={active_profile['context_window']}) "
                f"to {pf['dossier_rel_path']} -> pointer prompt {pf['compacted_tokens']} est. tok ({pf['elapsed_ms']}ms)"
            )
            print(pf_summary, file=sys.stderr, flush=True)
            if event_callback is not None:
                event_callback({"type": "context_preflight", **{k: v for k, v in pf.items() if k != "effective_prompt"}})
            if emit_ndjson:
                _emit(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 0,
                            "state": "ACTIVE",
                            "step_type": "context_preflight",
                            "thought": pf_summary,
                            "preflight": {k: v for k, v in pf.items() if k != "effective_prompt"},
                        },
                    }
                )
        return pf

    preflight_info = _run_preflight(context_profile)
    completion_contract = (
        extract_sandcastle_completion_contract(prompt_text, env=env)
        if enable_completion_closeout
        else None
    )
    pinned_completion_addendum = (
        build_pinned_completion_system_addendum(completion_contract)
        if completion_contract is not None
        else None
    )

    def _execute_omp_attempt(
        eff_prompt: str,
        active_reg: Mapping[str, Any],
        active_profile: Mapping[str, Any],
        *,
        resume_session_override: Optional[str] = None,
        continue_session_override: bool = False,
        step_index_offset: int = 0,
    ) -> Dict[str, Any]:
        default_global_agent_dir = (Path.home() / ".omp" / "agent").resolve()
        is_global_agent_dir = eff_agent_dir.resolve() == default_global_agent_dir
        temp_isolated_agent_dir: Optional[Path] = None
        run_agent_dir = eff_agent_dir
        api_key_file: Optional[Path] = None

        api_key_expr, api_key_file, inject_key_env = _prepare_omp_api_key_auth(api_key)
        attempt_env = _build_sanitized_omp_subprocess_env(
            env,
            api_key=api_key or "EMPTY",
            inject_api_key_env=inject_key_env,
        )
        qualified_model = f"{provider_name}/{active_reg['id']}"
        attempt_env.setdefault("PI_SMOL_MODEL", qualified_model)
        attempt_env.setdefault("PI_SLOW_MODEL", qualified_model)
        attempt_env.setdefault("PI_PLAN_MODEL", qualified_model)
        # Prevent omp's default 300s remote stream timeout from killing long remote prefills/turns
        attempt_env.setdefault("PI_OPENAI_STREAM_FIRST_EVENT_TIMEOUT_MS", "0")
        attempt_env.setdefault("PI_OPENAI_STREAM_IDLE_TIMEOUT_MS", "0")
        attempt_env.setdefault("PI_STREAM_FIRST_EVENT_TIMEOUT_MS", "0")
        attempt_env.setdefault("PI_STREAM_IDLE_TIMEOUT_MS", "0")
        attempt_env.setdefault("PI_SHELL_PREFIX", "set -o pipefail;")

        overlay_path: Optional[Path] = None
        attempt_vision_proxy: Optional[Any] = None
        done_event = threading.Event()
        cancel_watchdog_thread: Optional[threading.Thread] = None
        cancelled_by_signal = False
        cancelled_by_user = False
        cancel_reason: Optional[str] = None
        newly_approved_session_tools: List[str] = []
        proc: Any = None
        started_new_session = os.name == "posix"
        try:
            if cancel_event is not None and cancel_event.is_set():
                early_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")
                return {
                    "failed": True,
                    "cancelled": True,
                    "cancel_reason": early_reason,
                    "rc": -15,
                    "error": f"omp turn aborted by cancel signal ({early_reason})",
                    "response": "",
                    "partial_text": "",
                    "reasoning": None,
                    "tool_events": [],
                    "files_modified": [],
                    "steps": int(step_index_offset),
                    "session_id": None,
                    "session_approved_tools": [],
                }

            want_host_mcp_bridge = bool(not disable_mcp and (not eff_no_extensions or mcp_allowlist["servers"]))
            attempt_use_rpc = bool(use_rpc_mode or bool(images))
            if want_host_mcp_bridge and is_global_agent_dir and agent_dir is None:
                # Isolate PI_CODING_AGENT_DIR per invocation so we never mutate ~/.omp/agent/mcp.json or work_dir/.mcp.json.
                temp_isolated_agent_dir = Path(tempfile.mkdtemp(prefix="platodoom-omp-agent-"))
                try:
                    os.chmod(str(temp_isolated_agent_dir), 0o700)
                except OSError:
                    pass
                run_agent_dir = temp_isolated_agent_dir
                attempt_env["PI_CODING_AGENT_DIR"] = str(run_agent_dir)

            sync_target_url = norm_url
            reg_for_yml: Dict[str, Any] = dict(active_reg)
            if "image" in (active_reg.get("input") or ()):
                from platodoom.vision import LocalVisionTransportProxy

                attempt_vision_proxy = LocalVisionTransportProxy(
                    norm_url,
                    api_key=api_key,
                    vision_enabled=True,
                    detail_tier=eff_detail_tier,
                    active_image_budget=eff_img_budget,
                    image_ledger=image_ledger,
                    engine=str(active_engine or active_reg.get("engine") or "auto"),
                )
                sync_target_url = attempt_vision_proxy.start()
                reg_for_yml["imageCountBudget"] = max(32, eff_img_budget * 4)

            sync_omp_models_yml(
                run_agent_dir,
                sync_target_url,
                reg_for_yml,
                provider_name=provider_name,
                bun_bin=bun_bin,
                api_key_expr=api_key_expr,
            )

            eff_startup_ms = _resolve_mcp_startup_timeout_ms(
                config=config,
                base_env=base_env if base_env is not None else os.environ,
                default_ms=5000 if persistent_rpc else 4000,
            )
            has_browser_mcp = False
            startup_ms = eff_startup_ms

            if disable_mcp:
                if not is_global_agent_dir:
                    _materialize_isolated_agent_mcp_json(
                        run_agent_dir,
                        work_dir,
                        disable_mcp=True,
                        allow_remove_existing=True,
                    )
            elif not want_host_mcp_bridge:
                # Preserve RSI / no_extensions isolation: never inject host MCP servers when no_extensions=True.
                if not is_global_agent_dir:
                    _materialize_isolated_agent_mcp_json(
                        run_agent_dir,
                        work_dir,
                        disable_mcp=True,
                        allow_remove_existing=True,
                    )
            else:
                req_project_trust = bool(
                    isinstance(config, Mapping)
                    and isinstance(config.get("mcp"), Mapping)
                    and config["mcp"].get("require_project_trust", False)
                )
                eff_home_dir = (base_env.get("HOME") if isinstance(base_env, Mapping) and base_env.get("HOME") else None)
                bridged_info = _materialize_isolated_agent_mcp_json(
                    run_agent_dir,
                    work_dir,
                    disable_mcp=False,
                    allowed_servers=mcp_allowlist["servers"] if mcp_allowlist["servers"] else None,
                    require_project_trust=req_project_trust,
                    interactive_confirm_fn=interactive_confirm_fn,
                    home_dir=eff_home_dir,
                )
                startup_ms = max(eff_startup_ms, 5000) if mcp_allowlist["pinned_tools"] else eff_startup_ms
                attempt_env["OMP_MCP_STARTUP_TIMEOUT_MS"] = str(startup_ms)
                has_browser_mcp = bool(bridged_info.get("has_browser_mcp"))
                if bridged_info.get("server_names"):
                    attempt_use_rpc = True

            overlay_extra = _build_omp_overlay_sections(
                provider_name=provider_name,
                disable_mcp=disable_mcp,
                want_host_mcp_bridge=want_host_mcp_bridge,
                has_browser_mcp=has_browser_mcp,
                mcp_startup_ms=startup_ms,
                auto_approve=auto_approve,
                session_approved_tools=session_approved_tools,
                persistent_rpc=bool(persistent_rpc),
            )

            overlay_path = write_ephemeral_omp_config_overlay(
                active_profile["compaction_overlay"],
                extra_sections=overlay_extra or None,
            )
            if attempt_use_rpc:
                use_oneshot_rpc_ui = bool(eff_approval_handler is not None and not auto_approve)
                cmd: List[str] = [
                    omp_bin,
                    "--mode",
                    "rpc-ui" if use_oneshot_rpc_ui else "rpc",
                    *([] if use_oneshot_rpc_ui else ["--no-ui"]),
                    "--model",
                    qualified_model,
                    "--cwd",
                    str(work_dir),
                    "--config",
                    str(overlay_path),
                    "--no-judge",
                    "--no-spotlight",
                ]
            else:
                cmd = [
                    omp_bin,
                    "-p",
                    "--mode",
                    "json",
                    "--model",
                    qualified_model,
                    "--cwd",
                    str(work_dir),
                    "--config",
                    str(overlay_path),
                    "--no-judge",
                    "--no-spotlight",
                ]
            if add_dirs:
                raw_add_dirs: Sequence[Path | str] = (
                    [add_dirs] if isinstance(add_dirs, (str, Path)) else add_dirs
                )
                seen_add_dirs: set[str] = set()
                for raw_dir in raw_add_dirs:
                    raw_s = str(raw_dir or "").strip()
                    if not raw_s:
                        continue
                    resolved_dir = Path(raw_s).expanduser().resolve()
                    if not resolved_dir.is_dir():
                        continue
                    dir_str = str(resolved_dir)
                    if dir_str not in seen_add_dirs:
                        seen_add_dirs.add(dir_str)
                        cmd.extend(["--add-dir", dir_str])
            addendum_parts: List[str] = []
            base_addendum = active_profile.get("append_system_prompt")
            if isinstance(base_addendum, str) and base_addendum.strip():
                addendum_parts.append(base_addendum.strip())
            if isinstance(append_system_prompt, str) and append_system_prompt.strip():
                addendum_parts.append(append_system_prompt.strip())
            if pinned_completion_addendum:
                addendum_parts.append(pinned_completion_addendum)
            if addendum_parts:
                cmd.extend(["--append-system-prompt", "\n\n".join(addendum_parts)])
            eff_resume = resume_session_override if resume_session_override is not None else resume_session
            eff_continue = bool(continue_session_override or continue_session)
            if no_session:
                cmd.extend(["--no-session", "--no-title"])
            if session_dir is not None and str(session_dir).strip():
                s_dir = Path(session_dir).expanduser().resolve()
                s_dir.mkdir(parents=True, exist_ok=True)
                try:
                    os.chmod(str(s_dir), 0o700)
                except OSError:
                    pass
                cmd.extend(["--session-dir", str(s_dir)])
            if eff_resume:
                cmd.extend(["--resume", str(eff_resume)])
            elif eff_continue:
                cmd.append("--continue")
            if no_skills:
                cmd.append("--no-skills")
            if no_rules:
                cmd.append("--no-rules")
            if no_context_files:
                cmd.append("--no-context-files")
            if eff_no_extensions:
                cmd.append("--no-extensions")
            if eff_tools_list is not None:
                cmd.extend(["--tools", ",".join(eff_tools_list)])
                if "lsp" not in eff_tools_list:
                    cmd.append("--no-lsp")
            if no_lsp and "--no-lsp" not in cmd:
                cmd.append("--no-lsp")
            if thinking:
                cmd.extend(["--thinking", str(thinking).strip()])
            if auto_approve:
                cmd.append("--auto-approve")
            if approval_mode:
                cmd.extend(["--approval-mode", str(approval_mode).strip()])
            if max_time_sec is not None and not isinstance(max_time_sec, bool):
                eff_max_time = float(max_time_sec)
                if eff_max_time > 0:
                    fmt_max_time = str(int(eff_max_time)) if eff_max_time.is_integer() else str(eff_max_time)
                    cmd.extend(["--max-time", fmt_max_time])

            popen_kwargs: Dict[str, Any] = {
                "cwd": str(work_dir),
                "env": attempt_env,
                "stdin": subprocess.PIPE,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.PIPE,
                "text": True,
                "bufsize": 1,
            }
            if started_new_session:
                popen_kwargs["start_new_session"] = True
            proc = subprocess.Popen(cmd, **popen_kwargs)
            with _ACTIVE_OMP_SUBPROCS_LOCK:
                _ACTIVE_OMP_SUBPROCS.add((proc, started_new_session))

            stdin_lock = threading.Lock()
            rpc_prompt_req_id = f"prompt-{uuid.uuid4().hex[:8]}"
            rpc_prompt_sent = False

            def _send_rpc_frame(payload_obj: Mapping[str, Any]) -> bool:
                with stdin_lock:
                    if proc.stdin is None or getattr(proc.stdin, "closed", False):
                        return False
                    try:
                        proc.stdin.write(json.dumps(payload_obj, ensure_ascii=False) + "\n")
                        proc.stdin.flush()
                        return True
                    except OSError:
                        return False

            def _close_stdin_safe() -> None:
                with stdin_lock:
                    if proc.stdin is not None and not getattr(proc.stdin, "closed", False):
                        try:
                            proc.stdin.close()
                        except OSError:
                            pass

            if not attempt_use_rpc and proc.stdin is not None:
                def _feed_stdin() -> None:
                    try:
                        assert proc.stdin is not None
                        proc.stdin.write(eff_prompt)
                        proc.stdin.close()
                    except OSError:
                        pass

                threading.Thread(target=_feed_stdin, daemon=True).start()

            stderr_chunks: List[str] = []

            def _drain_stderr() -> None:
                if proc.stderr is None:
                    return
                try:
                    for s_line in proc.stderr:
                        stderr_chunks.append(s_line)
                except OSError:
                    pass

            stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
            stderr_thread.start()

            if cancel_event is not None:
                def _cancel_watchdog() -> None:
                    nonlocal cancelled_by_signal, cancel_reason
                    while not done_event.is_set():
                        if cancel_event.is_set():
                            cancelled_by_signal = True
                            if cancel_reason is None:
                                cancel_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")
                            if attempt_use_rpc:
                                _send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
                                _close_stdin_safe()
                            _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)
                            return
                        done_event.wait(timeout=0.02)

                cancel_watchdog_thread = threading.Thread(target=_cancel_watchdog, daemon=True)
                cancel_watchdog_thread.start()

            def _is_cancelled() -> bool:
                return bool(
                    cancelled_by_user
                    or cancelled_by_signal
                    or (cancel_event is not None and cancel_event.is_set())
                )

            step_index = int(step_index_offset)
            omp_session_id: Optional[str] = None
            streamed_text_chunks: List[str] = []
            final_text = ""
            reasoning_acc = _StepReasoningAccumulator()
            tool_events: List[Dict[str, Any]] = []
            pending_tool_calls: Dict[str, Tuple[str, Any]] = {}
            files_modified: List[str] = []
            consecutive_rate_limit_hits = [0]
            consecutive_non_interactive_denials = [0]
            runtime_session_approved_tools: Set[str] = {
                str(t).strip().lower() for t in (session_approved_tools or ()) if str(t).strip()
            }
            stream_error_msg: Optional[str] = None
            non_json_stdout: List[str] = []
            rpc_completed = False
            agent_end_seen_at: Optional[float] = None

            assert proc.stdout is not None
            stdout_queue: queue.Queue[Optional[str]] = queue.Queue()

            def _drain_stdout() -> None:
                try:
                    assert proc.stdout is not None
                    for ln in proc.stdout:
                        stdout_queue.put(ln)
                except OSError:
                    pass
                finally:
                    stdout_queue.put(None)

            stdout_thread = threading.Thread(target=_drain_stdout, daemon=True)
            stdout_thread.start()

            try:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        cancelled_by_signal = True
                        if cancel_reason is None:
                            cancel_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")
                        break
                    try:
                        raw_line = stdout_queue.get(timeout=0.03)
                    except queue.Empty:
                        if (
                            attempt_use_rpc
                            and agent_end_seen_at is not None
                            and (time.monotonic() - agent_end_seen_at) >= 2.0
                        ):
                            rpc_completed = True
                            _close_stdin_safe()
                            break
                        continue
                    if raw_line is None:
                        break
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        non_json_stdout.append(line)
                        continue
                    if not isinstance(ev, dict):
                        continue

                    ev_type = ev.get("type")
                    if attempt_use_rpc and ev_type == "ready":
                        if not rpc_prompt_sent:
                            prompt_frame: Dict[str, Any] = {
                                "id": rpc_prompt_req_id,
                                "type": "prompt",
                                "message": eff_prompt,
                            }
                            if images:
                                prompt_frame["images"] = [dict(im) for im in images]
                            rpc_prompt_sent = _send_rpc_frame(prompt_frame)
                        continue

                    if attempt_use_rpc and ev_type == "response":
                        if ev.get("id") == rpc_prompt_req_id and ev.get("command") == "prompt":
                            if ev.get("success") is False:
                                err_r = str(ev.get("error") or "omp RPC prompt command failed").strip()
                                if err_r and not stream_error_msg:
                                    stream_error_msg = err_r
                                _close_stdin_safe()
                                break
                        continue

                    if attempt_use_rpc and ev_type == "extension_ui_request":
                        req_id = str(ev.get("id") or "")
                        method = str(ev.get("method") or "")
                        if method in _NON_BLOCKING_RPC_UI_METHODS:
                            continue
                        if not req_id:
                            continue
                        enriched_ev, subject_tool, orig_approve_once, synthetic_session_opt = (
                            _enrich_omp_approval_request(ev, pending_tool_calls)
                        )
                        if (
                            method == "select"
                            and subject_tool
                            and subject_tool.lower() in runtime_session_approved_tools
                            and orig_approve_once
                        ):
                            _send_rpc_frame(
                                {"type": "extension_ui_response", "id": req_id, "value": orig_approve_once}
                            )
                            continue
                        if method in ("select", "confirm") and eff_approval_handler is not None:
                            try:
                                decision = eff_approval_handler(enriched_ev)
                            except KeyboardInterrupt:
                                cancelled_by_user = True
                                cancel_reason = "ctrl_c"
                                _send_rpc_frame(
                                    {
                                        "type": "extension_ui_response",
                                        "id": req_id,
                                        "cancelled": True,
                                    }
                                )
                                _send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
                                _close_stdin_safe()
                                _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)
                                break
                            except Exception:
                                decision = {"cancelled": True}

                            if not isinstance(decision, Mapping):
                                decision = {"cancelled": True}
                            if decision.get("abort"):
                                cancelled_by_user = True
                                cancel_reason = str(decision.get("cancel_reason") or "esc")
                                _send_rpc_frame(
                                    {
                                        "type": "extension_ui_response",
                                        "id": req_id,
                                        "cancelled": True,
                                    }
                                )
                                _send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
                                _close_stdin_safe()
                                _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)
                                break

                            rpc_resp: Dict[str, Any] = {"type": "extension_ui_response", "id": req_id}
                            if method == "select":
                                if decision.get("cancelled"):
                                    rpc_resp["cancelled"] = True
                                elif "value" in decision and decision["value"] is not None:
                                    chosen_val = str(decision["value"])
                                    granted_tool = extract_session_approved_tool_from_option(chosen_val)
                                    if granted_tool:
                                        if granted_tool not in newly_approved_session_tools:
                                            newly_approved_session_tools.append(granted_tool)
                                        runtime_session_approved_tools.add(granted_tool.lower())
                                    if (
                                        synthetic_session_opt is not None
                                        and chosen_val == synthetic_session_opt
                                        and orig_approve_once
                                    ):
                                        rpc_resp["value"] = orig_approve_once
                                    else:
                                        rpc_resp["value"] = chosen_val
                                else:
                                    rpc_resp["cancelled"] = True
                            else:
                                if decision.get("cancelled"):
                                    rpc_resp["cancelled"] = True
                                else:
                                    rpc_resp["confirmed"] = bool(decision.get("confirmed", False))
                            _send_rpc_frame(rpc_resp)
                        else:
                            # Immediately cancel unsupported blocking UI requests (`input`, `editor`, `ask`, etc.)
                            # so the RPC event loop can never deadlock waiting for a response.
                            _send_rpc_frame(
                                {
                                    "type": "extension_ui_response",
                                    "id": req_id,
                                    "cancelled": True,
                                }
                            )
                        continue

                    if ev_type == "session":
                        if ev.get("id"):
                            omp_session_id = str(ev["id"])
                    elif ev_type == "message_update":
                        ame = ev.get("assistantMessageEvent") or {}
                        atype = ame.get("type")
                        delta = ame.get("delta")
                        if atype == "thinking_delta" and isinstance(delta, str) and delta:
                            reasoning_acc.add_delta(delta)
                            if not _is_cancelled():
                                if reasoning_callback is not None:
                                    reasoning_callback(delta)
                                if event_callback is not None:
                                    event_callback(
                                        {
                                            "type": "reasoning_delta",
                                            "step": step_index,
                                            "delta": delta,
                                            "content": delta,
                                        }
                                    )
                                if emit_ndjson:
                                    step_index += 1
                                    _emit(
                                        {
                                            "event": "step_update",
                                            "step_update": {
                                                "step_index": step_index,
                                                "state": "ACTIVE",
                                                "step_type": "agent_response",
                                                "thought": delta,
                                            },
                                        }
                                    )
                        elif atype == "text_delta" and isinstance(delta, str) and delta:
                            streamed_text_chunks.append(delta)
                            if not _is_cancelled():
                                if stream_callback is not None:
                                    stream_callback(delta)
                                if event_callback is not None:
                                    event_callback(
                                        {
                                            "type": "token_delta",
                                            "step": step_index,
                                            "delta": delta,
                                            "content": delta,
                                        }
                                    )
                                if emit_ndjson:
                                    step_index += 1
                                    _emit(
                                        {
                                            "event": "step_update",
                                            "step_update": {
                                                "step_index": step_index,
                                                "state": "ACTIVE",
                                                "step_type": "agent_response",
                                                "text_delta": delta,
                                            },
                                        }
                                    )
                        elif atype == "error":
                            err_obj = ame.get("error") or ame.get("reason") or ame.get("message")
                            if isinstance(err_obj, Mapping):
                                err_msg_val = str(err_obj.get("errorMessage") or err_obj.get("message") or "").strip()
                            else:
                                err_msg_val = str(err_obj or "").strip()
                            if err_msg_val and not stream_error_msg:
                                stream_error_msg = err_msg_val
                    elif ev_type == "error":
                        err_raw = ev.get("error") or ev.get("message")
                        if isinstance(err_raw, Mapping):
                            err_txt = str(err_raw.get("message") or err_raw.get("errorMessage") or "").strip()
                        else:
                            err_txt = str(err_raw or "").strip()
                        if err_txt and not stream_error_msg:
                            stream_error_msg = err_txt
                    elif ev_type == "tool_execution_start":
                        reasoning_acc.flush_step()
                        t_name = str(ev.get("toolName") or "tool")
                        t_args = ev.get("args") or {}
                        t_call_id = str(ev.get("toolCallId") or f"tc-{len(tool_events)}")
                        pending_tool_calls[t_call_id] = (t_name, t_args)
                        tool_events.append({"id": t_call_id, "tool": t_name, "name": t_name, "arguments": t_args})
                        if not _is_cancelled():
                            if event_callback is not None:
                                event_callback(
                                    {
                                        "type": "tool_call",
                                        "step": step_index,
                                        "name": t_name,
                                        "arguments": t_args,
                                    }
                                )
                            if emit_ndjson:
                                step_index += 1
                                _emit(
                                    {
                                        "event": "step_update",
                                        "step_update": {
                                            "step_index": step_index,
                                            "state": "ACTIVE",
                                            "step_type": "tool",
                                            "tool_name": t_name,
                                            "tool_info": t_args,
                                        },
                                    }
                                )
                    elif ev_type == "tool_execution_end":
                        loop_guard = _process_omp_tool_execution_end(
                            ev,
                            pending_tool_calls=pending_tool_calls,
                            tool_events=tool_events,
                            files_modified=files_modified,
                            eff_approval_handler=eff_approval_handler,
                            auto_approve=auto_approve,
                            consecutive_rate_limit_hits=consecutive_rate_limit_hits,
                            is_cancelled=_is_cancelled(),
                            event_callback=event_callback,
                            step_index=step_index,
                            consecutive_non_interactive_denials=consecutive_non_interactive_denials,
                        )
                        if loop_guard == "non_interactive_approval_loop":
                            stream_error_msg = (
                                "Tool requires approval but no interactive UI available; "
                                "halting repeated non-interactive retries. Re-run with `--yolo` or in an interactive terminal."
                            )
                            if attempt_use_rpc:
                                _send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
                                _close_stdin_safe()
                            _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)
                            break
                    elif ev_type in ("message_end", "turn_end"):
                        reasoning_acc.flush_step()
                        msg = ev.get("message") or {}
                        if isinstance(msg, Mapping) and msg.get("role") == "assistant":
                            msg_err = _extract_assistant_error(msg)
                            if msg_err:
                                stream_error_msg = msg_err
                            joined_txt, joined_think = _extract_assistant_text_and_thinking(msg)
                            if joined_txt:
                                final_text = joined_txt
                            if joined_think:
                                reasoning_acc.merge_message_thinking(joined_think)
                    elif ev_type == "agent_end":
                        reasoning_acc.flush_step()
                        had_streamed_reasoning = bool(reasoning_acc.steps)
                        for msg in ev.get("messages") or []:
                            if isinstance(msg, Mapping) and msg.get("role") == "assistant":
                                msg_err = _extract_assistant_error(msg)
                                if msg_err and not stream_error_msg:
                                    stream_error_msg = msg_err
                                joined_txt, joined_think = _extract_assistant_text_and_thinking(msg)
                                if joined_txt:
                                    final_text = joined_txt
                                if joined_think and not had_streamed_reasoning:
                                    reasoning_acc.merge_message_thinking(joined_think)
                        if attempt_use_rpc and not pending_tool_calls and agent_end_seen_at is None:
                            agent_end_seen_at = time.monotonic()
                    elif attempt_use_rpc and ev_type == "prompt_result":
                        if ev.get("id") in (None, rpc_prompt_req_id):
                            reasoning_acc.flush_step()
                            pr_status = str(ev.get("status") or "").strip().lower()
                            pr_err = ev.get("error")
                            if pr_err and not stream_error_msg:
                                if isinstance(pr_err, Mapping):
                                    stream_error_msg = str(pr_err.get("message") or pr_err.get("error") or pr_err).strip()
                                else:
                                    stream_error_msg = str(pr_err).strip()
                            elif pr_status in ("error", "failed") and not stream_error_msg:
                                stream_error_msg = f"omp RPC prompt ended with status={pr_status}"
                            rpc_completed = True
                            _close_stdin_safe()
                            break
            except KeyboardInterrupt:
                cancelled_by_user = True
                cancel_reason = "ctrl_c"
                if attempt_use_rpc:
                    _send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
                    _close_stdin_safe()
                _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)

            if cancel_event is not None and cancel_event.is_set() and not cancelled_by_user:
                cancelled_by_signal = True
                if cancel_reason is None:
                    cancel_reason = str(getattr(cancel_event, "cancel_reason", None) or "esc")

            _close_stdin_safe()
            if attempt_use_rpc and rpc_completed:
                try:
                    rc = _wait_proc_safe(proc, timeout=1.5)
                except subprocess.TimeoutExpired:
                    _terminate_process_tree(proc, grace_sec=0.5, started_new_session=started_new_session)
                    rc = 0
            elif cancelled_by_user or cancelled_by_signal:
                poll_fn = getattr(proc, "poll", None)
                existing_rc = poll_fn() if callable(poll_fn) else None
                if existing_rc is None:
                    if attempt_use_rpc:
                        _send_rpc_frame({"id": f"abort-{rpc_prompt_req_id}", "type": "abort"})
                        _close_stdin_safe()
                    rc = _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)
                else:
                    rc = int(existing_rc)
            else:
                try:
                    rc = _wait_proc_safe(proc, timeout=2.0)
                except subprocess.TimeoutExpired:
                    rc = _terminate_process_tree(proc, grace_sec=0.5, started_new_session=started_new_session)

            if started_new_session:
                _reap_process_group_orphans(getattr(proc, "pid", None), grace_sec=0.5)

            done_event.set()
            if cancel_watchdog_thread is not None:
                cancel_watchdog_thread.join(timeout=0.4)
            stdout_thread.join(timeout=0.5)
            stderr_thread.join(timeout=0.2 if (cancelled_by_user or cancelled_by_signal) else 0.5)
            stderr_txt = "".join(stderr_chunks).strip()

            partial_text = final_text if final_text else "".join(streamed_text_chunks)
            if not final_text and streamed_text_chunks:
                final_text = "".join(streamed_text_chunks).strip()
            joined_reasoning = reasoning_acc.joined_text()
            reasoning_steps = list(reasoning_acc.steps)

            if (cancelled_by_user or cancelled_by_signal) and session_dir is not None and not no_session:
                eff_reason = cancel_reason or ("ctrl_c" if cancelled_by_user else "esc")
                _sanitize_omp_session_jsonl_after_cancel(
                    session_dir,
                    cancelled_prompt=eff_prompt,
                    partial_text=partial_text,
                    partial_reasoning=joined_reasoning,
                    cancel_reason=eff_reason,
                )

            if not omp_session_id and session_dir is not None and not no_session:
                omp_session_id = _discover_latest_omp_session_id(session_dir)

            if cancelled_by_user or cancelled_by_signal:
                eff_reason = cancel_reason or ("ctrl_c" if cancelled_by_user else "esc")
                return {
                    "failed": True,
                    "cancelled": True,
                    "cancel_reason": eff_reason,
                    "rc": 130 if cancelled_by_user else (rc if rc != 0 else -15),
                    "error": (
                        "omp turn cancelled by operator (Esc)"
                        if eff_reason == "esc"
                        else (
                            "omp turn cancelled by operator (Ctrl-C)"
                            if cancelled_by_user
                            else f"omp turn aborted by cancel signal ({eff_reason})"
                        )
                    ),
                    "response": final_text,
                    "partial_text": partial_text,
                    "reasoning": joined_reasoning,
                    "reasoning_steps": reasoning_steps,
                    "tool_events": tool_events,
                    "files_modified": files_modified,
                    "steps": step_index,
                    "session_id": omp_session_id,
                    "session_approved_tools": newly_approved_session_tools,
                }

            empty_without_tools = not final_text.strip() and not tool_events
            failed = (rc != 0) or bool(stream_error_msg) or empty_without_tools
            diag_parts = []
            if stream_error_msg:
                diag_parts.append(stream_error_msg)
            if stderr_txt:
                diag_parts.append(stderr_txt)
            if non_json_stdout:
                diag_parts.append("stdout: " + " | ".join(non_json_stdout[-5:]))
            if failed and not diag_parts:
                diag_parts.append(
                    f"omp exited with code {rc}" if rc != 0 else "omp completed with empty assistant response and no tool calls"
                )
            return {
                "failed": failed,
                "cancelled": False,
                "rc": rc,
                "error": " | ".join(diag_parts) if failed else None,
                "response": final_text,
                "reasoning": joined_reasoning,
                "reasoning_steps": reasoning_steps,
                "tool_events": tool_events,
                "files_modified": files_modified,
                "steps": step_index,
                "session_id": omp_session_id,
                "session_approved_tools": newly_approved_session_tools,
            }
        finally:
            done_event.set()
            if proc is not None:
                with _ACTIVE_OMP_SUBPROCS_LOCK:
                    _ACTIVE_OMP_SUBPROCS.discard((proc, started_new_session))
                if callable(getattr(proc, "poll", None)) and proc.poll() is None:
                    _terminate_process_tree(proc, grace_sec=0.25, started_new_session=started_new_session)
                if started_new_session:
                    _reap_process_group_orphans(getattr(proc, "pid", None), grace_sec=0.5)
            if cancel_watchdog_thread is not None and cancel_watchdog_thread.is_alive():
                cancel_watchdog_thread.join(timeout=0.4)
            _unlink_ephemeral_overlay(overlay_path)
            _unlink_ephemeral_api_key_file(api_key_file)
            if attempt_vision_proxy is not None:
                try:
                    attempt_vision_proxy.close()
                except Exception:
                    pass
            if temp_isolated_agent_dir is not None:
                try:
                    shutil.rmtree(str(temp_isolated_agent_dir), ignore_errors=True)
                except OSError:
                    pass

    active_reg = model_reg
    active_profile = context_profile
    active_preflight = preflight_info
    recovery_attempted = False

    attempt_res = _execute_omp_attempt(active_preflight["effective_prompt"], active_reg, active_profile)

    # Strictly bounded Turn-0 recovery retry (max 1) when zero tool calls executed and server reports exact max_model_len
    if (
        attempt_res["failed"]
        and not attempt_res.get("cancelled")
        and not attempt_res["tool_events"]
        and enable_preflight_offload
        and not (cancel_event is not None and cancel_event.is_set())
    ):
        overflow = parse_vllm_context_overflow_error(str(attempt_res["error"] or ""))
        if overflow is not None and overflow["max_model_len"] > 0:
            server_w = int(overflow["max_model_len"])
            reported_in = int(overflow["input_tokens"])
            updated_live = dict(eff_live_record or {})
            updated_live["max_model_len"] = server_w
            retry_reg, retry_profile = _build_reg_and_profile(ctx_override=server_w, live_rec=updated_live)
            if retry_profile.get("feasible", False):
                prev_prompt_tok = int(active_preflight.get("compacted_tokens") or estimate_prompt_tokens(active_preflight["effective_prompt"]))
                excess = max(512, reported_in - server_w + 512)
                tight_budget = max(
                    512,
                    min(int(retry_profile["max_turn0_prompt_tokens"]), max(512, prev_prompt_tok - excess)),
                )
                recovery_attempted = True
                rec_msg = (
                    f"[omp-context recovery] Turn-0 overflow detected (reported_input={reported_in} > "
                    f"server_max_model_len={server_w}); performing bounded retry (1/1) with tight budget={tight_budget} tok."
                )
                print(rec_msg, file=sys.stderr, flush=True)
                if event_callback is not None:
                    event_callback(
                        {
                            "type": "context_turn0_recovery",
                            "server_max_model_len": server_w,
                            "reported_input_tokens": reported_in,
                            "tight_budget_tokens": tight_budget,
                        }
                    )
                active_reg = retry_reg
                active_profile = retry_profile
                active_preflight = _run_preflight(active_profile, budget_override=tight_budget)
                attempt_res = _execute_omp_attempt(active_preflight["effective_prompt"], active_reg, active_profile)

    preflight_meta = {k: v for k, v in active_preflight.items() if k != "effective_prompt"}

    # Layer 2: Single bounded close-out recovery turn when a Sandcastle agent finishes work cleanly
    # but misses its required handoff manifest or `<promise>COMPLETE</promise>` (e.g. after compaction).
    completion_closeout_meta: Optional[Dict[str, Any]] = None
    if (
        not attempt_res["failed"]
        and not attempt_res.get("cancelled")
        and completion_contract is not None
        and enable_completion_closeout
        and not (cancel_event is not None and cancel_event.is_set())
    ):
        eval_before = evaluate_sandcastle_completion(work_dir, attempt_res["response"], completion_contract)
        if not eval_before["satisfied"]:
            closeout_prompt = build_completion_closeout_prompt(completion_contract, eval_before)
            closeout_msg = (
                f"[omp-context closeout] Sandcastle agent '{completion_contract['agent_id']}' exited cleanly without "
                f"completing close-out contract (has_promise={eval_before['has_promise']}, "
                f"missing_handoffs={eval_before['missing_handoffs']}); executing single bounded close-out turn (1/1)."
            )
            print(closeout_msg, file=sys.stderr, flush=True)
            if event_callback is not None:
                event_callback(
                    {
                        "type": "context_completion_closeout",
                        "agent_id": completion_contract["agent_id"],
                        "has_promise_before": eval_before["has_promise"],
                        "missing_handoffs_before": list(eval_before["missing_handoffs"]),
                        "session_id": attempt_res.get("session_id"),
                    }
                )
            if emit_ndjson:
                _emit(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": int(attempt_res["steps"]) + 1,
                            "state": "ACTIVE",
                            "step_type": "context_completion_closeout",
                            "thought": closeout_msg,
                        },
                    }
                )
            use_resume = (not no_session) and bool(attempt_res.get("session_id"))
            use_continue = (not no_session) and not use_resume
            closeout_res = _execute_omp_attempt(
                closeout_prompt,
                active_reg,
                active_profile,
                resume_session_override=str(attempt_res["session_id"]) if use_resume else None,
                continue_session_override=use_continue,
                step_index_offset=int(attempt_res["steps"]) + 1,
            )
            # If session-ID resume failed immediately with zero tool calls (e.g. session not persisted),
            # fall back once to a stateless close-out turn in the same worktree without forging completion.
            if closeout_res["failed"] and use_resume and not closeout_res["tool_events"]:
                print(
                    f"[omp-context closeout] Session resume '{attempt_res.get('session_id')}' failed "
                    f"({closeout_res.get('error')}); retrying close-out turn statelessly in {work_dir}.",
                    file=sys.stderr,
                    flush=True,
                )
                closeout_res = _execute_omp_attempt(
                    closeout_prompt,
                    active_reg,
                    active_profile,
                    resume_session_override=None,
                    continue_session_override=False,
                    step_index_offset=int(attempt_res["steps"]) + 1,
                )

            merged_tools = list(attempt_res["tool_events"]) + list(closeout_res["tool_events"])
            merged_files = list(attempt_res["files_modified"])
            for fp in closeout_res["files_modified"]:
                if fp not in merged_files:
                    merged_files.append(fp)
            combined_response = (
                (attempt_res["response"].rstrip() + "\n\n" + closeout_res["response"].strip()).strip()
                if (attempt_res["response"].strip() and closeout_res["response"].strip())
                else (closeout_res["response"] or attempt_res["response"])
            )
            eval_after = evaluate_sandcastle_completion(work_dir, combined_response, completion_contract)
            completion_closeout_meta = {
                "attempted": True,
                "used_session_resume": use_resume,
                "has_promise_before": eval_before["has_promise"],
                "missing_handoffs_before": list(eval_before["missing_handoffs"]),
                "has_promise_after": eval_after["has_promise"],
                "missing_handoffs_after": list(eval_after["missing_handoffs"]),
                "satisfied_after": eval_after["satisfied"],
                "closeout_failed": bool(closeout_res["failed"]),
                "closeout_error": closeout_res.get("error"),
            }
            attempt_res = {
                **attempt_res,
                "failed": bool(closeout_res["failed"]),
                "rc": closeout_res["rc"] if closeout_res["failed"] else 0,
                "error": closeout_res["error"] if closeout_res["failed"] else None,
                "response": combined_response,
                "reasoning": closeout_res["reasoning"] or attempt_res["reasoning"],
                "tool_events": merged_tools,
                "files_modified": merged_files,
                "steps": max(int(attempt_res["steps"]), int(closeout_res["steps"])),
                "session_id": closeout_res["session_id"] or attempt_res["session_id"],
            }
        else:
            completion_closeout_meta = {
                "attempted": False,
                "has_promise_before": True,
                "missing_handoffs_before": [],
                "has_promise_after": True,
                "missing_handoffs_after": [],
                "satisfied_after": True,
                "closeout_failed": False,
                "closeout_error": None,
            }

    if attempt_res["failed"]:
        err_msg = str(attempt_res["error"] or "omp execution failed")
        parsed_ov = parse_vllm_context_overflow_error(err_msg)
        context_diag = {
            "server_max_model_len": parsed_ov["max_model_len"] if parsed_ov else active_reg["contextWindow"],
            "reported_input_tokens": parsed_ov["input_tokens"] if parsed_ov else None,
            "compaction_overlay": dict(active_profile["compaction_overlay"]),
            "session_id": attempt_res["session_id"],
            "dossier_path": active_preflight.get("dossier_path"),
            "recovery_attempted": recovery_attempted,
            "tool_turns_before_failure": len(attempt_res["tool_events"]),
        }
        if parsed_ov is not None:
            err_msg = (
                f"{err_msg} [context_diagnostics: server_max_model_len={context_diag['server_max_model_len']}, "
                f"reported_input_tokens={context_diag['reported_input_tokens']}, "
                f"compaction={json.dumps(context_diag['compaction_overlay'], separators=(',', ':'))}, "
                f"session_id={context_diag['session_id']}, recovery_attempted={recovery_attempted}]"
            )
        exit_code = int(attempt_res["rc"]) if int(attempt_res["rc"]) != 0 else 1
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err_msg}})
        return {
            "ok": False,
            "cancelled": bool(attempt_res.get("cancelled", False)),
            "cancel_reason": attempt_res.get("cancel_reason"),
            "exit_code": exit_code,
            "error": err_msg,
            "response": attempt_res["response"],
            "partial_text": attempt_res.get("partial_text", attempt_res["response"]),
            "reasoning": attempt_res["reasoning"],
            "reasoning_steps": list(attempt_res.get("reasoning_steps") or []),
            "tool_events": attempt_res["tool_events"],
            "files_modified": attempt_res["files_modified"],
            "steps": attempt_res["steps"],
            "model_id": clean_model_id,
            "served_model_id": active_reg["id"],
            "context_window": active_reg["contextWindow"],
            "max_tokens": active_reg["maxTokens"],
            "session_id": attempt_res["session_id"],
            "session_approved_tools": list(attempt_res.get("session_approved_tools") or []),
            "preflight": preflight_meta,
            "compaction_overlay": dict(active_profile["compaction_overlay"]),
            "context_diagnostics": context_diag,
            "recovery_attempted": recovery_attempted,
            "completion_contract": completion_contract,
            "completion_closeout": completion_closeout_meta,
        }

    if emit_ndjson:
        _emit({"event": "result", "result": {"response": attempt_res["response"]}})
    return {
        "ok": True,
        "cancelled": False,
        "exit_code": 0,
        "response": attempt_res["response"],
        "reasoning": attempt_res["reasoning"],
        "error": None,
        "tool_events": attempt_res["tool_events"],
        "files_modified": attempt_res["files_modified"],
        "steps": attempt_res["steps"],
        "model_id": clean_model_id,
        "served_model_id": active_reg["id"],
        "context_window": active_reg["contextWindow"],
        "max_tokens": active_reg["maxTokens"],
        "session_id": attempt_res["session_id"],
        "session_approved_tools": list(attempt_res.get("session_approved_tools") or []),
        "preflight": preflight_meta,
        "compaction_overlay": dict(active_profile["compaction_overlay"]),
        "recovery_attempted": recovery_attempted,
        "completion_contract": completion_contract,
        "completion_closeout": completion_closeout_meta,
    }


class _StrictOmpArgParser(argparse.ArgumentParser):
    """ArgumentParser that emits structured NDJSON errors when invoked in stream-json mode."""

    def __init__(self, *args: Any, emit_ndjson_on_error: bool = True, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._emit_ndjson_on_error = emit_ndjson_on_error

    def error(self, message: str) -> None:
        if self._emit_ndjson_on_error:
            _emit({"event": "result", "result": {"error": f"[omp-adapter fatal] {message}"}})
        print(f"[omp-adapter fatal] {message}", file=sys.stderr, flush=True)
        raise SystemExit(2)


def _preprocess_prompt_flag_argv(argv: Sequence[str]) -> List[str]:
    """Converts `-p <val>` / `--prompt <val>` to `--prompt=<val>` before `argparse` so dash-prefixed values (e.g., `-x`, `--help`, `---`) are never misparsed as flags."""
    out: List[str] = []
    i = 0
    items = list(argv)
    while i < len(items):
        tok = items[i]
        if tok == "--":
            out.extend(items[i:])
            break
        if tok in ("-p", "--prompt") and i + 1 < len(items):
            out.append(f"--prompt={items[i + 1]}")
            i += 2
            continue
        out.append(tok)
        i += 1
    return out


def main(argv: Optional[List[str]] = None) -> int:
    def _signal_cleanup_handler(signum: int, _frame: Any) -> None:
        _cleanup_registered_overlays()
        raise SystemExit(128 + signum)

    for _sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(_sig, _signal_cleanup_handler)
        except (ValueError, OSError):
            pass

    raw_argv = list(argv if argv is not None else sys.argv[1:])
    norm_argv = _preprocess_prompt_flag_argv(raw_argv)
    text_mode_requested = "--output-format=text" in norm_argv or (
        "--output-format" in norm_argv
        and norm_argv.index("--output-format") + 1 < len(norm_argv)
        and norm_argv[norm_argv.index("--output-format") + 1] == "text"
    )
    parser = _StrictOmpArgParser(
        description="Sandcastle native omp adapter",
        emit_ndjson_on_error=not text_mode_requested,
    )
    parser.add_argument("-p", "--prompt", default=None, help="Prompt text for omp")
    parser.add_argument("--prompt-file", default="", help="Path to UTF-8 file containing prompt text")
    parser.add_argument("--model", default="", help="Target model alias or ID")
    parser.add_argument("--endpoint", default="", help="Explicit OpenAI-compatible /v1 endpoint URL")
    parser.add_argument("--worktree", default="", help="Working directory override")
    parser.add_argument("--cwd", default="", help="Alias for --worktree")
    parser.add_argument("--output-format", default="stream-json", choices=["stream-json", "json", "text"])
    parser.add_argument("--max-turns", type=int, default=0, help="Compatibility argument")
    parser.add_argument("--tools", default="", help="Optional comma-separated omp tool override")
    parser.add_argument("--compact-tools", action="store_true", help="Explicitly enable lean coding tool subset for tight 16K runs")
    parser.add_argument("--mcp-servers", default="", help="Comma-separated scoped MCP servers to mount in <worktree>/.mcp.json")
    parser.add_argument("--mcp-pinned-tools", default="", help="Comma-separated MCP tool names to pin as top-level omp tools")
    parser.add_argument("--thinking", default="", help="Optional omp thinking level")
    parser.add_argument("--no-session", action="store_true", help="Run omp ephemerally without saving session")
    parser.add_argument("--no-skills", action="store_true", help="Disable native omp multi-ecosystem skill discovery")
    parser.add_argument("--append-system-prompt", default="", help="Additional system prompt instructions appended to omp")
    parser.add_argument("--session-dir", default="", help="Custom omp session directory")
    parser.add_argument("-c", "--continue", dest="continue_session", action="store_true", help="Continue omp session")
    parser.add_argument("-r", "--resume", default="", help="Resume omp session ID/path")
    parser.add_argument("--auto-approve", action="store_true", help="Auto-approve omp tool calls")
    parser.add_argument("--approval-mode", default="", help="Override omp tools.approvalMode")
    parser.add_argument("--dangerously-skip-permissions", action="store_true", help="Maps to --auto-approve")
    parser.add_argument("--verify-timeout", type=float, default=DEFAULT_VERIFY_TIMEOUT_SEC, help="Endpoint probe timeout (<= 5s)")
    parser.add_argument("positional_prompt", nargs="*", help="Positional prompt tokens (optionally after --)")
    args = parser.parse_args(norm_argv)

    emit_ndjson = args.output_format in ("stream-json", "json")

    prompt_text = ""
    if args.prompt_file:
        p_file = Path(args.prompt_file).expanduser()
        if not p_file.is_file():
            err = f"--prompt-file does not exist: {p_file}"
            if emit_ndjson:
                _emit({"event": "result", "result": {"error": err}})
            print(err, file=sys.stderr, flush=True)
            return 2
        prompt_text = p_file.read_text(encoding="utf-8")
    elif args.prompt is not None:
        prompt_text = str(args.prompt)
    elif args.positional_prompt:
        prompt_text = " ".join(args.positional_prompt)
    elif not sys.stdin.isatty():
        prompt_text = sys.stdin.read()

    if not prompt_text.strip():
        err = "No prompt supplied via -p/--prompt, --prompt-file, positional arguments, or stdin"
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        print(err, file=sys.stderr, flush=True)
        return 2

    raw_cwd = args.worktree or args.cwd
    cwd = Path(raw_cwd).expanduser().resolve() if raw_cwd else Path.cwd().resolve()

    try:
        resolved = resolve_and_verify_omp_endpoint(
            cwd,
            explicit_endpoint=str(args.endpoint or "").strip(),
            explicit_model=str(args.model or "").strip(),
            verify_live=True,
            verify_timeout_sec=float(args.verify_timeout),
        )
    except Exception as exc:
        err = f"[omp-adapter fatal] {exc}"
        if emit_ndjson:
            _emit({"event": "result", "result": {"error": err}})
        print(err, file=sys.stderr, flush=True)
        return 1

    streamed_chars = [0]

    def _text_stream_cb(tok: str) -> None:
        if tok:
            streamed_chars[0] += len(tok)
            sys.stdout.write(tok)
            sys.stdout.flush()

    res = run_omp_turn(
        prompt=prompt_text,
        cwd=cwd,
        endpoint_url=resolved["endpoint_url"],
        api_key=resolved["api_key"],
        model_id=resolved["served_model_id"],
        emit_ndjson=emit_ndjson,
        stream_callback=_text_stream_cb if not emit_ndjson else None,
        no_session=bool(args.no_session),
        no_skills=bool(args.no_skills),
        append_system_prompt=(str(args.append_system_prompt).strip() or None),
        session_dir=args.session_dir or None,
        continue_session=bool(args.continue_session),
        resume_session=args.resume or None,
        tools=args.tools or None,
        compact_tools=bool(args.compact_tools),
        mcp_servers=args.mcp_servers or None,
        mcp_pinned_tools=args.mcp_pinned_tools or None,
        thinking=args.thinking or None,
        auto_approve=bool(args.auto_approve or args.dangerously_skip_permissions),
        approval_mode=args.approval_mode or None,
        verify_endpoint=False,
        gpu_tier=resolved.get("gpu_tier") or None,
        live_model_record=resolved.get("live_model_record"),
        registry_record=resolved.get("registry_record"),
    )
    if not emit_ndjson and res.get("ok"):
        if res.get("response"):
            if streamed_chars[0] == 0:
                sys.stdout.write(str(res["response"]))
            sys.stdout.write("\n")
            sys.stdout.flush()
    if not res.get("ok") and res.get("error"):
        print(res["error"], file=sys.stderr, flush=True)
    return int(res.get("exit_code", 0 if res.get("ok") else 1))


if __name__ == "__main__":
    raise SystemExit(main())
