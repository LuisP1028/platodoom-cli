"""Detached POSIX process-group lifecycle and port probe primitives.

Extracted at Layer 1 so Part 1 (`tunnel.py`, `tools/mcp_client.py`, `tools/mcp_session.py`)
and Part 2 (`gui_runtime.py`, daemon) share identical PGID management with zero circular imports.
"""

from __future__ import annotations

import errno
import os
import signal
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence, Union

from platodoom.afk.paths import resolve_afk_paths
from platodoom.afk.state import register_runtime_pgid, unregister_runtime_pgid


@dataclass
class ManagedProcessGroup:
    proc: subprocess.Popen[Any]
    pid: int
    pgid: int
    label: str
    kind: Optional[str]
    port: Optional[int]
    repo_id: Optional[str]
    turn_id: Optional[str]
    pids_path: Path


def _reap_child_pgid_nonblocking(pgid: int) -> None:
    """Reaps any exited direct zombie child processes in `pgid` without blocking."""
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 1:
        return
    for target in (-pgid, pgid):
        for _ in range(16):
            try:
                reaped_pid, _ = os.waitpid(target, os.WNOHANG)
                if reaped_pid <= 0:
                    break
            except (ChildProcessError, OSError):
                break


def is_process_group_alive(pgid: int) -> bool:
    """Returns True if any non-zombie process in `pgid` still exists."""
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 1:
        return False
    _reap_child_pgid_nonblocking(pgid)
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return False
    except OSError as exc:
        if exc.errno == errno.ESRCH:
            return False
        if exc.errno == errno.EPERM:
            return False
        return False


def send_signal_to_group(pgid: int, sig: int) -> bool:
    """Sends `sig` strictly to detached process group `pgid` (never self PGID or `<= 1`)."""
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 1:
        return False
    try:
        if pgid == os.getpgrp():
            return False
    except OSError:
        pass
    _reap_child_pgid_nonblocking(pgid)
    try:
        os.killpg(pgid, sig)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        # On macOS, signaling a zombie session leader returns EPERM; reap and treat as gone.
        _reap_child_pgid_nonblocking(pgid)
        return False
    except OSError as exc:
        if exc.errno in (errno.ESRCH, errno.EPERM):
            _reap_child_pgid_nonblocking(pgid)
            return False
        raise


def check_port_availability(port: int, host: str = "127.0.0.1") -> bool:
    """Returns True iff `(host, port)` can be bound cleanly right now."""
    if not isinstance(port, int) or isinstance(port, bool) or port < 0 or port > 65535:
        return False
    family = socket.AF_INET6 if ":" in str(host) else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        try:
            sock.close()
        except OSError:
            pass


def spawn_detached_process_group(
    cmd: Sequence[str],
    *,
    cwd: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    stdin: Any = subprocess.DEVNULL,
    stdout: Any = subprocess.PIPE,
    stderr: Any = subprocess.PIPE,
    label: str = "managed-process",
    kind: Optional[str] = None,
    port: Optional[int] = None,
    repo_id: Optional[str] = None,
    turn_id: Optional[str] = None,
    server: Optional[str] = None,
    stateful: bool = False,
    socket_path: Optional[str] = None,
    owner_pid: Optional[int] = None,
    pids_path: Optional[Path | str] = None,
) -> ManagedProcessGroup:
    """Spawns `cmd` in its own POSIX session (`start_new_session=True`, `pgid == proc.pid`)
    and immediately records its PGID in `afk-runtime-pids.json` (`0o600`).
    """
    argv = [str(part) for part in cmd]
    if not argv:
        raise ValueError("spawn_detached_process_group requires a non-empty command")

    resolved_pids = (
        Path(pids_path).expanduser().resolve()
        if pids_path
        else resolve_afk_paths(env=env).afk_runtime_pids_path
    )

    proc = subprocess.Popen(
        argv,
        cwd=str(cwd) if cwd is not None else None,
        env=dict(env) if env is not None else None,
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
        start_new_session=True,
    )
    pid = int(proc.pid)
    try:
        pgid = os.getpgid(pid)
    except OSError:
        pgid = pid

    try:
        register_runtime_pgid(
            {
                "pgid": pgid,
                "pid": pid,
                "port": port,
                "label": label,
                "kind": kind,
                "repo_id": repo_id,
                "turn_id": turn_id,
                "server": server,
                "stateful": stateful,
                "socket_path": socket_path,
                "owner_pid": owner_pid,
            },
            pids_path=resolved_pids,
        )
    except Exception:
        # Ensure we do not leak an untracked child if ledger write fails
        try:
            send_signal_to_group(pgid, signal.SIGKILL)
        except OSError:
            pass
        raise

    return ManagedProcessGroup(
        proc=proc,
        pid=pid,
        pgid=pgid,
        label=label,
        kind=kind,
        port=port,
        repo_id=repo_id,
        turn_id=turn_id,
        pids_path=resolved_pids,
    )


def teardown_process_group(
    handle_or_pgid: Union[ManagedProcessGroup, int],
    *,
    grace_sec: float = 5.0,
    pids_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """Terminates ONLY the target detached process group (`SIGTERM` -> grace -> `SIGKILL` `-pgid`),
    reaps any owned `Popen`, and unregisters from `afk-runtime-pids.json`.
    """
    t0 = time.monotonic()
    if isinstance(handle_or_pgid, ManagedProcessGroup):
        handle: Optional[ManagedProcessGroup] = handle_or_pgid
        pgid = handle.pgid
        resolved_pids = Path(pids_path).expanduser().resolve() if pids_path else handle.pids_path
    else:
        handle = None
        pgid = int(handle_or_pgid)
        resolved_pids = (
            Path(pids_path).expanduser().resolve()
            if pids_path
            else resolve_afk_paths().afk_runtime_pids_path
        )

    if pgid <= 1:
        return {
            "pgid": pgid,
            "terminated": False,
            "escalated_sigkill": False,
            "elapsed_ms": 0,
        }

    escalated = False
    try:
        if handle is not None and handle.proc.poll() is not None and not is_process_group_alive(pgid):
            return {
                "pgid": pgid,
                "terminated": True,
                "escalated_sigkill": False,
                "elapsed_ms": int((time.monotonic() - t0) * 1000),
            }

        send_signal_to_group(pgid, signal.SIGTERM)
        deadline = time.monotonic() + max(0.05, float(grace_sec))
        while time.monotonic() < deadline:
            if handle is not None:
                try:
                    handle.proc.poll()
                except OSError:
                    pass
            if not is_process_group_alive(pgid):
                break
            time.sleep(0.05)

        if is_process_group_alive(pgid):
            escalated = True
            send_signal_to_group(pgid, signal.SIGKILL)
            kill_deadline = time.monotonic() + 2.0
            while time.monotonic() < kill_deadline and is_process_group_alive(pgid):
                if handle is not None:
                    try:
                        handle.proc.poll()
                    except OSError:
                        pass
                time.sleep(0.05)

        if handle is not None:
            try:
                handle.proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                try:
                    handle.proc.kill()
                    handle.proc.wait(timeout=1.0)
                except OSError:
                    pass
            except OSError:
                pass
            for stream in (handle.proc.stdin, handle.proc.stdout, handle.proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
    finally:
        try:
            unregister_runtime_pgid(pgid, pids_path=resolved_pids)
        except Exception:
            pass

    return {
        "pgid": pgid,
        "terminated": not is_process_group_alive(pgid),
        "escalated_sigkill": escalated,
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
    }
