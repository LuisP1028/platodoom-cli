"""Persistent `0600` Unix-domain-socket MCP session manager with `< 100` B `sun_path` allocator."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import selectors
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from platodoom.afk.paths import AfkPaths, parse_dotenv_file, resolve_afk_paths
from platodoom.afk.process_groups import (
    is_process_group_alive,
    spawn_detached_process_group,
    teardown_process_group,
)
from platodoom.afk.state import load_runtime_pgids, resolve_runtime_owner_pid
from platodoom.afk.tools.mcp_catalog import (
    classify_mcp_tier,
    detect_mcp_transport,
    read_raw_host_mcp_configs,
)
from platodoom.afk.tools.mcp_client import _expand_placeholders
from platodoom.afk.tools.redact import inspect_credential_status, redact_text
from platodoom.afk.tools.turn_state import (
    read_turn_state,
    remove_session_from_turn_state,
    reserve_session_slot_in_turn_state,
    upsert_session_in_turn_state,
)

MAX_SUN_PATH_BYTES = 100


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def allocate_session_socket_path(
    server_name: str,
    *,
    run_dir: Optional[Path | str] = None,
    turn_id: Optional[str] = None,
    tmp_dir: Optional[Path | str] = None,
) -> str:
    """3-tier cascade guaranteeing UTF-8 byte length strictly `< 100` bytes for macOS `AF_UNIX`."""
    safe_srv = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(server_name or "mcp")).strip("-")[:16] or "mcp"
    digest = hashlib.sha256(f"{server_name}|{turn_id or ''}|{os.getpid()}|{time.time_ns()}".encode("utf-8")).hexdigest()[:10]
    short_name = f"m-{safe_srv[:8]}-{digest[:8]}.sock"

    candidates: List[Path] = []
    if run_dir:
        candidates.append(Path(run_dir).expanduser().resolve() / short_name)
    base_tmp = Path(tmp_dir).expanduser().resolve() if tmp_dir else Path(tempfile.gettempdir()).resolve()
    candidates.append(base_tmp / f"pd-afk-{os.getuid()}" / short_name)
    candidates.append(Path("/tmp") / f"pd-{os.getuid()}-{digest[:10]}.sock")

    for cand in candidates:
        s = str(cand)
        if len(s.encode("utf-8")) < MAX_SUN_PATH_BYTES:
            cand.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(cand.parent, 0o700)
            except OSError:
                pass
            return s

    fallback = f"/tmp/p{digest[:10]}.s"
    return fallback


def resolve_session_owner_pid(
    *,
    owner_pid: Optional[int] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    return resolve_runtime_owner_pid(owner_pid, env=env)


def _send_socket_rpc(socket_path: str, payload: Mapping[str, Any], timeout_sec: float = 15.0) -> Dict[str, Any]:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(max(1.0, float(timeout_sec)))
    try:
        sock.connect(socket_path)
        sock.sendall((json.dumps(dict(payload)) + "\n").encode("utf-8"))
        chunks: List[bytes] = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
            if b"\n" in chunk:
                break
        raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
        return json.loads(raw) if raw else {"ok": False, "error": "empty_response"}
    finally:
        try:
            sock.close()
        except OSError:
            pass


def start_mcp_session(
    server_name: str,
    *,
    cwd: Optional[Path | str] = None,
    idle_timeout_ms: int = 120_000,
    timeout_sec: float = 15.0,
    turn_state_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    owner_pid: Optional[int] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Starts a persistent `0600` Unix-socket MCP session daemon (enforcing credential & `<= 2` stateful caps)."""
    clean_srv = str(server_name or "").strip()
    if not clean_srv:
        raise ValueError("server_name must be non-empty")

    eff_env = dict(env) if env is not None else dict(os.environ)
    resolved_paths = paths or resolve_afk_paths(env=eff_env)
    eff_pids = Path(pids_path).expanduser().resolve() if pids_path else resolved_paths.afk_runtime_pids_path

    raw_map = read_raw_host_mcp_configs(cwd=cwd, env=eff_env)
    if clean_srv not in raw_map:
        raise KeyError(f"MCP server '{clean_srv}' not found")
    raw_cfg = raw_map[clean_srv]
    if detect_mcp_transport(raw_cfg) != "stdio":
        raise ValueError(f"Persistent sessions require stdio MCP transport; '{clean_srv}' is not stdio")

    cred = inspect_credential_status(raw_cfg, env=eff_env, paths=resolved_paths)
    if cred["status"] != "ok":
        raise PermissionError(
            f"MCP server '{clean_srv}' is missing required credentials: {', '.join(cred['missing_vars'])}"
        )

    # Check if already running and healthy
    existing_ts = read_turn_state(turn_state_path=turn_state_path, env=eff_env, paths=resolved_paths)
    prev = (existing_ts.get("sessions") or {}).get(clean_srv)
    if isinstance(prev, Mapping) and prev.get("socket_path") and Path(str(prev["socket_path"])).exists():
        try:
            ping = _send_socket_rpc(str(prev["socket_path"]), {"op": "ping"}, timeout_sec=2.0)
            if ping.get("ok"):
                return {**dict(prev), "reused": True}
        except Exception:
            pass

    # Atomically reserve stateful slot before spawning!
    reserve_session_slot_in_turn_state(
        clean_srv,
        raw_cfg=raw_cfg,
        turn_state_path=turn_state_path,
        pids_path=eff_pids,
        env=eff_env,
        paths=resolved_paths,
    )

    stateful = classify_mcp_tier(clean_srv, raw_cfg) == "stateful_ram_heavy"
    turn_id = eff_env.get("AFK_TURN_ID")
    run_dir = eff_env.get("AFK_RUN_DIR")
    sock_path = allocate_session_socket_path(clean_srv, run_dir=run_dir, turn_id=turn_id)
    eff_owner = resolve_session_owner_pid(owner_pid=owner_pid, env=eff_env)

    # Build expanded command/env passed strictly over stdin (never argv!)
    secret_lookup = dict(parse_dotenv_file(resolved_paths.env_file))
    secret_lookup.update(eff_env)
    command = str(_expand_placeholders(raw_cfg.get("command") or "", env_lookup=secret_lookup)).strip()
    args = [str(_expand_placeholders(a, env_lookup=secret_lookup)) for a in (raw_cfg.get("args") or [])]
    child_env = dict(eff_env)
    if isinstance(raw_cfg.get("env"), Mapping):
        for k, v in raw_cfg["env"].items():
            child_env[str(k)] = str(_expand_placeholders(v, env_lookup=secret_lookup))

    # Ensure python can import platodoom inside the daemon
    daemon_env = dict(eff_env)
    repo_root = str(Path(__file__).resolve().parents[3])
    cur_pp = daemon_env.get("PYTHONPATH", "")
    daemon_env["PYTHONPATH"] = f"{repo_root}{os.pathsep}{cur_pp}" if cur_pp else repo_root

    handle = None
    try:
        handle = spawn_detached_process_group(
            [sys.executable, "-m", "platodoom.afk.tools.mcp_session_daemon"],
            env=daemon_env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            label=f"mcp-session:{clean_srv}",
            kind="mcp-session",
            turn_id=turn_id,
            server=clean_srv,
            stateful=stateful,
            socket_path=sock_path,
            owner_pid=eff_owner,
            pids_path=eff_pids,
        )
        assert handle.proc.stdin is not None and handle.proc.stdout is not None
        bootstrap = {
            "socket_path": sock_path,
            "server_name": clean_srv,
            "command": command,
            "args": args,
            "env": child_env,
            "idle_timeout_ms": int(idle_timeout_ms),
            "owner_pid": eff_owner,
        }
        handle.proc.stdin.write((json.dumps(bootstrap) + "\n").encode("utf-8"))
        handle.proc.stdin.flush()
        handle.proc.stdin.close()

        # Wait for single ready JSON line on stdout
        deadline = time.monotonic() + max(1.0, float(timeout_sec))
        sel = selectors.DefaultSelector()
        sel.register(handle.proc.stdout, selectors.EVENT_READ)
        buf = b""
        ready_obj: Optional[Dict[str, Any]] = None
        try:
            while time.monotonic() < deadline:
                events = sel.select(timeout=0.2)
                if not events:
                    if handle.proc.poll() is not None:
                        err_tail = handle.proc.stderr.read().decode("utf-8", errors="replace") if handle.proc.stderr else ""
                        raise RuntimeError(
                            redact_text(f"MCP session daemon exited early (code={handle.proc.returncode}): {err_tail[:300]}")
                        )
                    continue
                chunk = os.read(handle.proc.stdout.fileno(), 8192)
                if not chunk:
                    break
                buf += chunk
                if b"\n" in buf:
                    line = buf.split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
                    ready_obj = json.loads(line)
                    break
        finally:
            sel.close()

        if not isinstance(ready_obj, dict) or ready_obj.get("ready") is not True:
            raise TimeoutError(f"MCP session daemon for '{clean_srv}' failed to become ready within {timeout_sec}s")

        # Close parent pipe fds so daemon runs independently
        for pipe in (handle.proc.stdout, handle.proc.stderr):
            if pipe is not None:
                try:
                    pipe.close()
                except OSError:
                    pass

        meta = {
            "server": clean_srv,
            "pid": handle.pid,
            "pgid": handle.pgid,
            "socket_path": sock_path,
            "stateful": stateful,
            "status": "running",
            "owner_pid": eff_owner,
            "turn_id": turn_id,
            "started_at": _utc_now_iso(),
            "reused": False,
        }
        upsert_session_in_turn_state(
            clean_srv,
            meta,
            turn_state_path=turn_state_path,
            env=eff_env,
            paths=resolved_paths,
        )
        return meta
    except Exception:
        if handle is not None:
            teardown_process_group(handle, grace_sec=2.0, pids_path=eff_pids)
        remove_session_from_turn_state(
            clean_srv,
            turn_state_path=turn_state_path,
            env=eff_env,
            paths=resolved_paths,
        )
        try:
            if Path(sock_path).exists():
                Path(sock_path).unlink()
        except OSError:
            pass
        raise


def call_mcp_session(
    server_name: str,
    tool_name: str,
    arguments: Optional[Mapping[str, Any]] = None,
    *,
    timeout_sec: float = 15.0,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    ts = read_turn_state(turn_state_path=turn_state_path, env=env, paths=paths)
    meta = (ts.get("sessions") or {}).get(str(server_name).strip())
    if not isinstance(meta, Mapping) or not meta.get("socket_path"):
        raise RuntimeError(f"No active MCP session for '{server_name}'")
    resp = _send_socket_rpc(
        str(meta["socket_path"]),
        {
            "op": "call_tool",
            "tool_name": tool_name,
            "arguments": dict(arguments or {}),
            "timeout_sec": float(timeout_sec),
        },
        timeout_sec=float(timeout_sec) + 2.0,
    )
    if not resp.get("ok"):
        raise RuntimeError(redact_text(str(resp.get("error") or "MCP session call failed")))
    res = resp.get("result")
    return dict(res) if isinstance(res, Mapping) else {"result": res}


def stop_mcp_session(
    server_name: str,
    *,
    turn_state_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    clean_srv = str(server_name or "").strip()
    eff_env = env if env is not None else os.environ
    resolved = paths or resolve_afk_paths(env=eff_env)
    eff_pids = Path(pids_path).expanduser().resolve() if pids_path else resolved.afk_runtime_pids_path

    ts = read_turn_state(turn_state_path=turn_state_path, env=eff_env, paths=resolved)
    meta = (ts.get("sessions") or {}).get(clean_srv)
    pgid = meta.get("pgid") if isinstance(meta, Mapping) else None
    sock_path = meta.get("socket_path") if isinstance(meta, Mapping) else None

    if isinstance(sock_path, str) and Path(sock_path).exists():
        try:
            _send_socket_rpc(sock_path, {"op": "shutdown"}, timeout_sec=2.0)
        except Exception:
            pass

    terminated = True
    if isinstance(pgid, int) and pgid > 1:
        td = teardown_process_group(pgid, grace_sec=3.0, pids_path=eff_pids)
        terminated = bool(td["terminated"])

    if isinstance(sock_path, str):
        try:
            if Path(sock_path).exists():
                Path(sock_path).unlink()
        except OSError:
            pass

    remove_session_from_turn_state(
        clean_srv,
        turn_state_path=turn_state_path,
        env=eff_env,
        paths=resolved,
    )
    return {"ok": True, "server": clean_srv, "stopped": terminated, "pgid": pgid}


def get_mcp_sessions_status(
    *,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    ts = read_turn_state(turn_state_path=turn_state_path, env=env, paths=paths)
    items: List[Dict[str, Any]] = []
    for name, meta in sorted((ts.get("sessions") or {}).items()):
        pgid = meta.get("pgid") if isinstance(meta, Mapping) else None
        sock_path = meta.get("socket_path") if isinstance(meta, Mapping) else None
        alive = isinstance(pgid, int) and is_process_group_alive(pgid)
        sock_exists = isinstance(sock_path, str) and Path(sock_path).exists()
        items.append(
            {
                "server": name,
                "pid": meta.get("pid"),
                "pgid": pgid,
                "stateful": bool(meta.get("stateful")),
                "socket_path": sock_path,
                "socket_exists": sock_exists,
                "alive": alive,
                "started_at": meta.get("started_at"),
            }
        )
    return {
        "count": len(items),
        "alive_count": sum(1 for x in items if x["alive"]),
        "sessions": items,
    }


def teardown_turn_sessions(
    turn_id: Optional[str] = None,
    *,
    turn_state_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Part 2 turn cleanup hook: stops all sessions in `turn_state` & matching `turn_id` PGIDs."""
    eff_env = env if env is not None else os.environ
    resolved = paths or resolve_afk_paths(env=eff_env)
    eff_pids = Path(pids_path).expanduser().resolve() if pids_path else resolved.afk_runtime_pids_path

    stopped_servers: List[str] = []
    ts = read_turn_state(turn_state_path=turn_state_path, env=eff_env, paths=resolved)
    for srv_name in list((ts.get("sessions") or {}).keys()):
        stop_mcp_session(
            srv_name,
            turn_state_path=turn_state_path,
            pids_path=eff_pids,
            env=eff_env,
            paths=resolved,
        )
        stopped_servers.append(srv_name)

    stopped_pgids: List[int] = []
    for entry in load_runtime_pgids(eff_pids):
        if not isinstance(entry, Mapping) or entry.get("kind") != "mcp-session":
            continue
        if turn_id is not None and entry.get("turn_id") != turn_id:
            continue
        pgid = entry.get("pgid")
        if isinstance(pgid, int) and pgid > 1:
            teardown_process_group(pgid, grace_sec=3.0, pids_path=eff_pids)
            stopped_pgids.append(pgid)
        sp = entry.get("socket_path")
        if isinstance(sp, str) and Path(sp).exists():
            try:
                Path(sp).unlink()
            except OSError:
                pass

    return {
        "ok": True,
        "stopped_servers": stopped_servers,
        "stopped_pgids": stopped_pgids,
    }
