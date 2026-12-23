"""Standalone `0600` Unix-domain-socket stdio MCP session daemon.

Executed via `python3 -m platodoom.afk.tools.mcp_session_daemon`:
1. Reads ONE JSON bootstrap line from stdin (so secrets NEVER appear in `argv`/`ps`).
2. Sets `os.umask(0o077)`, binds `AF_UNIX` stream socket, enforces `0o600` mode.
3. Launches stdio MCP child, executes JSON-RPC 2.0 `initialize` + `notifications/initialized`.
4. Writes ready JSON line to stdout and serves newline-JSON RPC (`ping`, `list_tools`, `call_tool`, `shutdown`).
5. Watches `idle_timeout_ms` and `is_pid_alive(owner_pid)` every 1.0s; terminates child & unlinks socket cleanly.
"""

from __future__ import annotations

import json
import os
import selectors
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from platodoom.leases import is_pid_alive

_PROTOCOL_VERSION = "2024-11-05"


class _StdioMcpBridge:
    def __init__(self, command: str, args: list[str], env: Dict[str, str]) -> None:
        self._proc = subprocess.Popen(
            [command, *args],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self._lock = threading.Lock()
        self._next_id = 1

    def _read_until_id(self, expected_id: int, timeout_sec: float) -> Dict[str, Any]:
        assert self._proc.stdout is not None
        deadline = time.monotonic() + max(0.5, timeout_sec)
        sel = selectors.DefaultSelector()
        sel.register(self._proc.stdout, selectors.EVENT_READ)
        buf = b""
        try:
            while time.monotonic() < deadline:
                remaining = max(0.05, deadline - time.monotonic())
                events = sel.select(timeout=min(0.2, remaining))
                if not events:
                    if self._proc.poll() is not None:
                        raise RuntimeError(f"MCP child exited early (code={self._proc.returncode})")
                    continue
                chunk = os.read(self._proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line_b, buf = buf.split(b"\n", 1)
                    text = line_b.decode("utf-8", errors="replace").strip()
                    if not text:
                        continue
                    try:
                        msg = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(msg, dict) and msg.get("id") == expected_id:
                        return msg
        finally:
            sel.close()
        raise TimeoutError(f"Timed out waiting for MCP child response id={expected_id}")

    def request(self, method: str, params: Optional[Dict[str, Any]] = None, timeout_sec: float = 15.0) -> Dict[str, Any]:
        with self._lock:
            assert self._proc.stdin is not None
            req_id = self._next_id
            self._next_id += 1
            payload = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
            self._proc.stdin.write((json.dumps(payload) + "\n").encode("utf-8"))
            self._proc.stdin.flush()
            resp = self._read_until_id(req_id, timeout_sec)
            if "error" in resp:
                raise RuntimeError(f"MCP error: {resp['error']}")
            res = resp.get("result")
            return dict(res) if isinstance(res, dict) else {"result": res}

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        with self._lock:
            assert self._proc.stdin is not None
            payload = {"jsonrpc": "2.0", "method": method, "params": params or {}}
            self._proc.stdin.write((json.dumps(payload) + "\n").encode("utf-8"))
            self._proc.stdin.flush()

    def is_alive(self) -> bool:
        return self._proc.poll() is None

    def close(self) -> None:
        if self._proc.poll() is None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2.0)
            except Exception:
                try:
                    self._proc.kill()
                    self._proc.wait(timeout=1.0)
                except Exception:
                    pass
        for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass


def main() -> int:
    raw_line = sys.stdin.readline()
    if not raw_line or not raw_line.strip():
        sys.stderr.write("Missing JSON bootstrap line on stdin\n")
        return 2
    cfg = json.loads(raw_line)
    socket_path = str(cfg["socket_path"])
    server_name = str(cfg.get("server_name") or "mcp")
    command = str(cfg["command"])
    args = [str(a) for a in (cfg.get("args") or [])]
    child_env = {str(k): str(v) for k, v in (cfg.get("env") or os.environ).items()}
    idle_timeout_ms = max(5_000, int(cfg.get("idle_timeout_ms") or 120_000))
    owner_pid = cfg.get("owner_pid")
    owner_pid_int = int(owner_pid) if isinstance(owner_pid, int) and owner_pid > 1 else None

    os.umask(0o077)
    sock_p = Path(socket_path)
    sock_p.parent.mkdir(parents=True, exist_ok=True)
    if sock_p.exists():
        try:
            sock_p.unlink()
        except OSError:
            pass

    srv_sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    bridge: Optional[_StdioMcpBridge] = None
    stop_event = threading.Event()
    last_activity = [time.monotonic()]

    def _handle_sig(signum: int, frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_sig)
    signal.signal(signal.SIGINT, _handle_sig)

    try:
        srv_sock.bind(socket_path)
        os.chmod(socket_path, 0o600)
        srv_sock.listen(16)
        srv_sock.settimeout(0.5)

        bridge = _StdioMcpBridge(command, args, child_env)
        bridge.request(
            "initialize",
            {
                "protocolVersion": _PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "platodoom-afk-mcp-session", "version": "1.0"},
            },
            timeout_sec=15.0,
        )
        bridge.notify("notifications/initialized", {})

        ready_msg = {
            "ready": True,
            "server": server_name,
            "pid": os.getpid(),
            "pgid": os.getpgrp(),
            "socket_path": socket_path,
        }
        sys.stdout.write(json.dumps(ready_msg) + "\n")
        sys.stdout.flush()

        def _watchdog() -> None:
            while not stop_event.wait(1.0):
                if (time.monotonic() - last_activity[0]) * 1000.0 >= idle_timeout_ms:
                    stop_event.set()
                    return
                if owner_pid_int is not None and not is_pid_alive(owner_pid_int):
                    stop_event.set()
                    return
                if bridge is not None and not bridge.is_alive():
                    stop_event.set()
                    return

        wd = threading.Thread(target=_watchdog, daemon=True)
        wd.start()

        def _serve_client(conn: socket.socket) -> None:
            try:
                conn.settimeout(20.0)
                data = b""
                while b"\n" not in data:
                    chunk = conn.recv(65536)
                    if not chunk:
                        break
                    data += chunk
                if not data.strip():
                    return
                req = json.loads(data.decode("utf-8", errors="replace").strip())
                last_activity[0] = time.monotonic()
                op = str(req.get("op") or "")
                if op == "ping":
                    resp = {"ok": True, "server": server_name, "pid": os.getpid()}
                elif op == "list_tools":
                    assert bridge is not None
                    res = bridge.request("tools/list", {}, timeout_sec=float(req.get("timeout_sec") or 15.0))
                    resp = {"ok": True, "result": res}
                elif op == "call_tool":
                    assert bridge is not None
                    res = bridge.request(
                        "tools/call",
                        {"name": req.get("tool_name"), "arguments": req.get("arguments") or {}},
                        timeout_sec=float(req.get("timeout_sec") or 15.0),
                    )
                    resp = {"ok": True, "result": res}
                elif op == "shutdown":
                    resp = {"ok": True, "shutting_down": True}
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                    stop_event.set()
                    return
                else:
                    resp = {"ok": False, "error": f"Unknown op '{op}'"}
                conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
            except Exception as exc:
                try:
                    conn.sendall((json.dumps({"ok": False, "error": str(exc)}) + "\n").encode("utf-8"))
                except OSError:
                    pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass

        while not stop_event.is_set():
            try:
                conn, _ = srv_sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=_serve_client, args=(conn,), daemon=True).start()
        return 0
    finally:
        stop_event.set()
        if bridge is not None:
            bridge.close()
        try:
            srv_sock.close()
        except OSError:
            pass
        try:
            if sock_p.exists():
                sock_p.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
