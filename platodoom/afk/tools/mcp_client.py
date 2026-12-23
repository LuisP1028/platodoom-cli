"""One-shot detached stdio & Streamable-HTTP/SSE JSON-RPC 2.0 MCP client.

Reuses `platodoom.mcp_bridge._validate_mcp_http_url` for SSRF defense and
`platodoom.afk.process_groups` so every one-shot stdio server is unconditionally
torn down in its own process group.
"""

from __future__ import annotations

import json
import os
import re
import selectors
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.paths import AfkPaths, parse_dotenv_file, resolve_afk_paths
from platodoom.afk.process_groups import spawn_detached_process_group, teardown_process_group
from platodoom.afk.tools.mcp_catalog import detect_mcp_transport, read_raw_host_mcp_configs
from platodoom.afk.tools.redact import inspect_credential_status, redact_text
from platodoom.afk.tools.turn_state import read_turn_state
from platodoom.mcp_bridge import _validate_mcp_http_url

_ENV_VAR_SUB_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")
_PROTOCOL_VERSION = "2024-11-05"


def _expand_placeholders(
    val: Any,
    *,
    env_lookup: Mapping[str, str],
) -> Any:
    if isinstance(val, str):
        def _repl(m: re.Match[str]) -> str:
            var = m.group(1) or m.group(2)
            return env_lookup.get(var, m.group(0))

        return _ENV_VAR_SUB_RE.sub(_repl, val)
    if isinstance(val, list):
        return [_expand_placeholders(x, env_lookup=env_lookup) for x in val]
    if isinstance(val, Mapping):
        return {str(k): _expand_placeholders(v, env_lookup=env_lookup) for k, v in val.items()}
    return val


def _build_secret_lookup(
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, str]:
    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved = paths or resolve_afk_paths(env=eff_env)
    merged = dict(parse_dotenv_file(resolved.env_file))
    merged.update(eff_env)
    return merged


def _read_jsonrpc_response(
    stdout_pipe: Any,
    expected_id: int,
    deadline: float,
) -> Dict[str, Any]:
    sel = selectors.DefaultSelector()
    sel.register(stdout_pipe, selectors.EVENT_READ)
    buf = b""
    try:
        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            events = sel.select(timeout=min(0.25, remaining))
            if not events:
                continue
            chunk = os.read(stdout_pipe.fileno(), 65536)
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line_bytes, buf = buf.split(b"\n", 1)
                line = line_bytes.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(msg, dict) and msg.get("id") == expected_id:
                    return msg
    finally:
        sel.close()
    raise TimeoutError(f"Timed out waiting for stdio MCP JSON-RPC response id={expected_id}")


def call_stdio_mcp_oneshot(
    raw_cfg: Mapping[str, Any],
    method: str,
    params: Optional[Mapping[str, Any]] = None,
    *,
    timeout_sec: float = 15.0,
    env: Optional[Mapping[str, str]] = None,
    pids_path: Optional[Path | str] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Executes JSON-RPC 2.0 `initialize` -> `notifications/initialized` -> `method` on a detached stdio MCP process."""
    lookup = _build_secret_lookup(env=env, paths=paths)
    command = str(_expand_placeholders(raw_cfg.get("command") or "", env_lookup=lookup)).strip()
    if not command:
        raise ValueError("stdio MCP config missing 'command'")
    raw_args = raw_cfg.get("args") if isinstance(raw_cfg.get("args"), list) else []
    args = [str(_expand_placeholders(a, env_lookup=lookup)) for a in raw_args]

    child_env = dict(env) if env is not None else dict(os.environ)
    if isinstance(raw_cfg.get("env"), Mapping):
        for k, v in raw_cfg["env"].items():
            child_env[str(k)] = str(_expand_placeholders(v, env_lookup=lookup))

    handle = spawn_detached_process_group(
        [command, *args],
        env=child_env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        label=f"mcp-oneshot:{Path(command).name}",
        kind="mcp-oneshot",
        pids_path=pids_path,
    )
    deadline = time.monotonic() + max(1.0, float(timeout_sec))
    try:
        assert handle.proc.stdin is not None and handle.proc.stdout is not None
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": _PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "platodoom-afk-tools", "version": "1.0"},
            },
        }
        handle.proc.stdin.write((json.dumps(init_req) + "\n").encode("utf-8"))
        handle.proc.stdin.flush()
        init_resp = _read_jsonrpc_response(handle.proc.stdout, 1, deadline)
        if "error" in init_resp:
            raise RuntimeError(redact_text(f"MCP initialize failed: {init_resp['error']}"))

        notif = {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        handle.proc.stdin.write((json.dumps(notif) + "\n").encode("utf-8"))
        handle.proc.stdin.flush()

        call_req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": method,
            "params": dict(params or {}),
        }
        handle.proc.stdin.write((json.dumps(call_req) + "\n").encode("utf-8"))
        handle.proc.stdin.flush()
        resp = _read_jsonrpc_response(handle.proc.stdout, 2, deadline)
        if "error" in resp:
            raise RuntimeError(redact_text(f"MCP {method} error: {resp['error']}"))
        return dict(resp.get("result") or {}) if isinstance(resp.get("result"), Mapping) else {"result": resp.get("result")}
    finally:
        teardown_process_group(handle, grace_sec=2.0, pids_path=pids_path)


def _parse_http_or_sse_response(resp: Any, expected_id: int) -> Dict[str, Any]:
    ctype = str(resp.headers.get("Content-Type") or "").lower()
    if "text/event-stream" in ctype:
        data_lines: List[str] = []
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
            if line.startswith("data:"):
                data_lines.append(line[5:].strip())
            elif line == "" and data_lines:
                payload_str = "\n".join(data_lines)
                data_lines = []
                try:
                    msg = json.loads(payload_str)
                    if isinstance(msg, dict) and msg.get("id") == expected_id:
                        return msg
                except json.JSONDecodeError:
                    continue
        if data_lines:
            msg = json.loads("\n".join(data_lines))
            if isinstance(msg, dict):
                return msg
        raise RuntimeError(f"SSE stream ended without matching JSON-RPC id={expected_id}")

    raw_text = resp.read().decode("utf-8", errors="replace").strip()
    if not raw_text:
        return {}
    parsed = json.loads(raw_text)
    return parsed if isinstance(parsed, dict) else {"result": parsed}


def call_http_mcp_oneshot(
    raw_cfg: Mapping[str, Any],
    method: str,
    params: Optional[Mapping[str, Any]] = None,
    *,
    timeout_sec: float = 15.0,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Executes Streamable HTTP JSON or SSE MCP JSON-RPC with SSRF protection & `Mcp-Session-Id` propagation."""
    lookup = _build_secret_lookup(env=env, paths=paths)
    raw_url = str(
        _expand_placeholders(
            raw_cfg.get("url") or raw_cfg.get("serverUrl") or raw_cfg.get("httpUrl") or "",
            env_lookup=lookup,
        )
    ).strip()
    ssrf_err = _validate_mcp_http_url(raw_url)
    if ssrf_err:
        raise ValueError(ssrf_err)

    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if isinstance(raw_cfg.get("headers"), Mapping):
        for k, v in raw_cfg["headers"].items():
            headers[str(k)] = str(_expand_placeholders(v, env_lookup=lookup))

    def _post(body_obj: Mapping[str, Any], req_id: Optional[int], session_id: Optional[str]) -> tuple[Dict[str, Any], Optional[str]]:
        hdrs = dict(headers)
        if session_id:
            hdrs["Mcp-Session-Id"] = session_id
        req = urllib.request.Request(
            raw_url,
            data=json.dumps(body_obj).encode("utf-8"),
            method="POST",
            headers=hdrs,
        )
        with urllib.request.urlopen(req, timeout=max(1.0, float(timeout_sec))) as resp:
            next_sid = resp.headers.get("Mcp-Session-Id") or session_id
            if req_id is None:
                resp.read()
                return {}, next_sid
            return _parse_http_or_sse_response(resp, req_id), next_sid

    init_resp, sid = _post(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": _PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "platodoom-afk-tools", "version": "1.0"},
            },
        },
        1,
        None,
    )
    if "error" in init_resp:
        raise RuntimeError(redact_text(f"HTTP MCP initialize error: {init_resp['error']}"))

    try:
        _post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}, None, sid)
    except Exception:
        pass

    call_resp, _ = _post(
        {"jsonrpc": "2.0", "id": 2, "method": method, "params": dict(params or {})},
        2,
        sid,
    )
    if "error" in call_resp:
        raise RuntimeError(redact_text(f"HTTP MCP {method} error: {call_resp['error']}"))
    res = call_resp.get("result")
    return dict(res) if isinstance(res, Mapping) else {"result": res}


def list_mcp_server_tools_live(
    raw_cfg: Mapping[str, Any],
    *,
    timeout_sec: float = 12.0,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> List[Dict[str, Any]]:
    transport = detect_mcp_transport(raw_cfg)
    if transport == "stdio":
        res = call_stdio_mcp_oneshot(raw_cfg, "tools/list", {}, timeout_sec=timeout_sec, env=env, paths=paths)
    elif transport == "http":
        res = call_http_mcp_oneshot(raw_cfg, "tools/list", {}, timeout_sec=timeout_sec, env=env, paths=paths)
    else:
        return []
    raw_tools = res.get("tools")
    return [dict(t) for t in raw_tools if isinstance(t, Mapping)] if isinstance(raw_tools, list) else []


def _redact_recursive(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, list):
        return [_redact_recursive(x) for x in obj]
    if isinstance(obj, Mapping):
        return {str(k): _redact_recursive(v) for k, v in obj.items()}
    return obj


def probe_and_call_mcp(
    server_name: str,
    tool_name: str,
    arguments: Optional[Mapping[str, Any]] = None,
    *,
    cwd: Optional[Path | str] = None,
    timeout_sec: float = 15.0,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Enforces presence-only credential gate, reuses live session if active, else one-shot calls & redacts output."""
    clean_srv = str(server_name or "").strip()
    clean_tool = str(tool_name or "").strip()
    if not clean_srv or not clean_tool:
        raise ValueError("probe_and_call_mcp requires non-empty server_name and tool_name")

    raw_map = read_raw_host_mcp_configs(cwd=cwd, env=env)
    if clean_srv not in raw_map:
        raise KeyError(f"MCP server '{clean_srv}' not found")
    raw_cfg = raw_map[clean_srv]

    cred = inspect_credential_status(raw_cfg, env=env, paths=paths)
    if cred["status"] != "ok":
        raise PermissionError(
            f"MCP server '{clean_srv}' is missing required credentials: {', '.join(cred['missing_vars'])}"
        )

    # Reuse live turn session if running
    ts = read_turn_state(turn_state_path=turn_state_path, env=env, paths=paths)
    sess_meta = (ts.get("sessions") or {}).get(clean_srv)
    if isinstance(sess_meta, Mapping) and sess_meta.get("socket_path"):
        from platodoom.afk.tools.mcp_session import call_mcp_session

        try:
            sess_res = call_mcp_session(
                clean_srv,
                clean_tool,
                arguments or {},
                timeout_sec=timeout_sec,
                turn_state_path=turn_state_path,
                env=env,
            )
            return {
                "ok": True,
                "server": clean_srv,
                "tool": clean_tool,
                "via": "session",
                "result": _redact_recursive(sess_res),
            }
        except Exception:
            pass

    transport = detect_mcp_transport(raw_cfg)
    params = {"name": clean_tool, "arguments": dict(arguments or {})}
    if transport == "stdio":
        result = call_stdio_mcp_oneshot(
            raw_cfg,
            "tools/call",
            params,
            timeout_sec=timeout_sec,
            env=env,
            paths=paths,
        )
    elif transport == "http":
        result = call_http_mcp_oneshot(
            raw_cfg,
            "tools/call",
            params,
            timeout_sec=timeout_sec,
            env=env,
            paths=paths,
        )
    else:
        raise RuntimeError(f"Unsupported transport '{transport}' for MCP server '{clean_srv}'")

    return {
        "ok": True,
        "server": clean_srv,
        "tool": clean_tool,
        "via": f"oneshot-{transport}",
        "result": _redact_recursive(result),
    }
