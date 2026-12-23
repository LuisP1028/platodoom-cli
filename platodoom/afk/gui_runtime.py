"""Live app/preview lifecycle, 1-browser mutex, Stage A fast commands, CLI live probes & flake quarantine.

Reuses `platodoom/afk/process_groups.py` for detached `-pgid` spawn/teardown so `0` stray
app servers, preview servers, or browser processes survive completion, failure, or cancellation.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence

from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.process_groups import (
    ManagedProcessGroup,
    check_port_availability as _pg_check_port,
    is_process_group_alive,
    spawn_detached_process_group,
    teardown_process_group,
)
from platodoom.afk.sleep_wake import throw_if_operational_interruption
from platodoom.afk.state import is_pid_alive, load_runtime_pgids, unregister_runtime_pgid
from platodoom.rsi.fs_utils import ensure_dir_cached, write_atomic, write_atomic_json

_BROWSER_MUTEX = threading.RLock()


class PortCollisionError(RuntimeError):
    def __init__(self, message: str, *, port: Optional[int] = None, holder_info: Any = None) -> None:
        super().__init__(message)
        self.port = port
        self.holder_info = holder_info


class AppStartupError(RuntimeError):
    def __init__(self, message: str, *, port: Optional[int] = None, log_path: Optional[str] = None) -> None:
        super().__init__(message)
        self.port = port
        self.log_path = log_path


@contextmanager
def with_browser_mutex() -> Iterator[None]:
    """Reentrant concurrency-1 lock ensuring `<= 1` headless browser runs at a time (8 GiB RAM discipline)."""
    with _BROWSER_MUTEX:
        yield


def check_port_availability(port: int) -> Dict[str, Any]:
    """Probes IPv4 `127.0.0.1` and IPv6 `::1` bindability and reports any existing holder."""
    v4_ok = _pg_check_port(port, "127.0.0.1")
    v6_ok = True
    try:
        v6_ok = _pg_check_port(port, "::1")
    except OSError:
        v6_ok = True
    avail = bool(v4_ok and v6_ok)
    holder: Optional[str] = None
    if not avail and shutil.which("lsof"):
        try:
            res = subprocess.run(
                ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )
            if res.stdout.strip():
                holder = res.stdout.strip()[:400]
        except Exception:
            holder = None
    return {"available": avail, "port": int(port), "holder": holder}


def allocate_ephemeral_port(host: str = "127.0.0.1") -> int:
    """Allocates an unused loopback TCP port cleanly."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, 0))
        return int(s.getsockname()[1])


def cleanup_orphaned_processes(
    *,
    only_dead_owners: bool = True,
    paths: Optional[AfkPaths] = None,
    pids_path: Optional[Path | str] = None,
    grace_sec: float = 3.0,
) -> Dict[str, Any]:
    """Sweeps factory-tracked PGIDs in `afk-runtime-pids.json` without ever touching unrelated host processes."""
    eff_pids = Path(pids_path).expanduser().resolve() if pids_path else (paths or resolve_afk_paths()).afk_runtime_pids_path
    records = load_runtime_pgids(eff_pids)
    reaped: List[int] = []
    skipped: List[int] = []
    for rec in records:
        if not isinstance(rec, Mapping):
            continue
        pgid = rec.get("pgid")
        if not isinstance(pgid, int) or pgid <= 1:
            continue
        owner_pid = rec.get("owner_pid")
        if only_dead_owners and isinstance(owner_pid, int) and owner_pid > 1 and is_pid_alive(owner_pid):
            skipped.append(pgid)
            continue
        if is_process_group_alive(pgid):
            teardown_process_group(pgid, grace_sec=grace_sec, pids_path=eff_pids)
            reaped.append(pgid)
        else:
            unregister_runtime_pgid(pgid, pids_path=eff_pids)
    return {"reaped_pgids": reaped, "skipped_pgids": skipped}


def cleanup_turn_runtime_processes(
    turn_id: str,
    *,
    paths: Optional[AfkPaths] = None,
    pids_path: Optional[Path | str] = None,
    grace_sec: float = 3.0,
) -> Dict[str, Any]:
    """Terminates every factory PGID associated with `turn_id` (`0` stray processes)."""
    eff_pids = Path(pids_path).expanduser().resolve() if pids_path else (paths or resolve_afk_paths()).afk_runtime_pids_path
    records = load_runtime_pgids(eff_pids)
    reaped: List[int] = []
    for rec in records:
        if not isinstance(rec, Mapping) or rec.get("turn_id") != turn_id:
            continue
        pgid = rec.get("pgid")
        if isinstance(pgid, int) and pgid > 1:
            teardown_process_group(pgid, grace_sec=grace_sec, pids_path=eff_pids)
            reaped.append(pgid)
    return {"turn_id": turn_id, "reaped_pgids": reaped}


def sample_process_rss_mib_by_pids(pids: Sequence[int]) -> float:
    """Samples total resident memory (MiB) across live PIDs using macOS/POSIX `ps`."""
    valid = [int(p) for p in pids if isinstance(p, int) and p > 0]
    if not valid:
        return 0.0
    try:
        res = subprocess.run(
            ["ps", "-o", "rss=", "-p", ",".join(str(p) for p in valid)],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if res.returncode != 0:
            return 0.0
        total_kib = sum(int(tok) for tok in res.stdout.split() if tok.isdigit())
        return round(total_kib / 1024.0, 1)
    except Exception:
        return 0.0


def discover_bootstrap_runtime(
    repo: Mapping[str, Any],
    worktree_path: Path | str,
) -> Dict[str, Any]:
    """Non-mutating auto-discovery for build/test/start/preview/CLI commands inside `worktree_path`."""
    wt = Path(worktree_path).expanduser().resolve()
    rt = repo.get("runtime") if isinstance(repo.get("runtime"), Mapping) else {}
    iface = str(repo.get("interface_type") or "cli").strip().lower()

    verify_cmds: List[str] = [str(c).strip() for c in (rt.get("verify_commands") or ()) if str(c).strip()]
    test_cmd: Optional[str] = str(rt.get("test_command") or "").strip() or None
    start_cmd: Optional[str] = str(rt.get("start_command") or "").strip() or None
    readiness_url: Optional[str] = str(rt.get("readiness_url") or "").strip() or None
    port: Optional[int] = int(rt["port"]) if isinstance(rt.get("port"), int) else None
    supports_ephemeral = bool(rt.get("supports_ephemeral_port", True))
    is_static_preview = False
    cli_entrypoint: Optional[str] = None

    pkg_json = wt / "package.json"
    if pkg_json.is_file():
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8"))
        except Exception:
            pkg = {}
        scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), Mapping) else {}
        if not verify_cmds:
            for sk in ("typecheck", "lint", "build"):
                if isinstance(scripts.get(sk), str) and scripts[sk].strip():
                    verify_cmds.append(f"npm run {sk}")
        if not test_cmd and isinstance(scripts.get("test"), str) and "no test specified" not in scripts["test"].lower():
            test_cmd = "npm test"
        if iface == "gui" and not start_cmd:
            for sk in ("preview", "dev", "start"):
                if isinstance(scripts.get(sk), str) and scripts[sk].strip():
                    start_cmd = f"npm run {sk}"
                    break

    # Python project auto-discovery
    if not test_cmd and ((wt / "tests").is_dir() or (wt / "pyproject.toml").is_file() or any(wt.glob("test_*.py"))):
        py = sys.executable or "python3"
        if shutil.which("pytest"):
            test_cmd = f"{py} -m pytest -q" if _python_has_module(py, "pytest") else "pytest -q"
        else:
            test_cmd = f"{py} -m unittest discover -q"

    # Static HTML preview fallback for GUI repos with no bundler server
    if iface == "gui" and not start_cmd:
        static_root: Optional[Path] = None
        for cand in (wt / "dist", wt / "build", wt / "public", wt):
            if (cand / "index.html").is_file():
                static_root = cand
                break
        if static_root is not None:
            py = sys.executable or "python3"
            start_cmd = f"\"{py}\" -m platodoom.afk.static_preview_server --root \"{static_root}\" --host 127.0.0.1 --port $PORT"
            supports_ephemeral = True
            is_static_preview = True

    if iface == "cli":
        for cand_cli in ("cli.py", "main.py", "app.py", "bin/cli.js", "index.js"):
            if (wt / cand_cli).is_file():
                cli_entrypoint = cand_cli
                break

    return {
        "verify_commands": verify_cmds,
        "test_command": test_cmd,
        "start_command": start_cmd,
        "readiness_url": readiness_url,
        "port": port,
        "supports_ephemeral_port": supports_ephemeral,
        "is_static_preview": is_static_preview,
        "cli_entrypoint": cli_entrypoint,
    }


def _python_has_module(py_exe: str, mod_name: str) -> bool:
    try:
        r = subprocess.run([py_exe, "-c", f"import {mod_name}"], capture_output=True, timeout=3.0, check=False)
        return r.returncode == 0
    except Exception:
        return False


def start_and_wait_for_app(
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    run_dir: Path | str,
    *,
    cancel_event: Optional[threading.Event] = None,
    turn_id: Optional[str] = None,
    runtime_override: Optional[Mapping[str, Any]] = None,
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Starts the repo's live app/preview server inside a tracked detached PGID and waits for HTTP 2xx/3xx."""
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths()
    wt = Path(worktree_path).expanduser().resolve()
    eff_run_dir = Path(run_dir).expanduser().resolve()
    ensure_dir_cached(eff_run_dir)

    discovered = discover_bootstrap_runtime(repo, wt)
    if runtime_override:
        discovered.update({k: v for k, v in runtime_override.items() if v is not None})

    start_cmd = discovered.get("start_command")
    if not start_cmd:
        raise AppStartupError(
            f"Repo '{repo.get('id')}' has no configured or auto-discovered GUI start_command or index.html"
        )

    rt_cfg = repo.get("runtime") if isinstance(repo.get("runtime"), Mapping) else {}
    supports_eph = bool(discovered.get("supports_ephemeral_port", True))
    ephemeral_env_var = str(rt_cfg.get("ephemeral_port_env") or "PORT").strip() or "PORT"
    readiness_timeout = float(rt_cfg.get("readiness_timeout_seconds") or 45.0)

    if supports_eph:
        port = allocate_ephemeral_port()
    else:
        port = int(discovered.get("port") or 3000)
        avail = check_port_availability(port)
        if not avail["available"]:
            raise PortCollisionError(
                f"Configured port {port} for repo '{repo.get('id')}' is already in use",
                port=port,
                holder_info=avail.get("holder"),
            )

    raw_url = str(discovered.get("readiness_url") or f"http://127.0.0.1:{port}/")
    url = raw_url.replace("{port}", str(port)).replace("$PORT", str(port))
    if supports_eph and discovered.get("port") and f":{discovered['port']}" in url:
        url = url.replace(f":{discovered['port']}", f":{port}")

    child_env = dict(os.environ)
    child_env["PORT"] = str(port)
    child_env[ephemeral_env_var] = str(port)
    child_env["HOST"] = "127.0.0.1"
    # Ensure PYTHONPATH includes this package so static_preview_server works in isolated envs
    pkg_root = str(Path(__file__).resolve().parents[2])
    child_env["PYTHONPATH"] = f"{pkg_root}{os.pathsep}{child_env.get('PYTHONPATH', '')}".rstrip(os.pathsep)

    log_path = eff_run_dir / "app-server.log"
    log_fh = open(log_path, "wb")
    t0 = time.monotonic()

    handle = spawn_detached_process_group(
        ["/bin/sh", "-c", str(start_cmd)],
        cwd=wt,
        env=child_env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
        label=f"afk-app:{repo.get('id', 'repo')}",
        kind="app_server",
        port=port,
        repo_id=str(repo.get("id") or ""),
        turn_id=turn_id,
        pids_path=eff_paths.afk_runtime_pids_path,
    )
    try:
        log_fh.close()
    except OSError:
        pass

    deadline = t0 + max(3.0, readiness_timeout)
    ready = False
    last_err: str = ""
    try:
        while time.monotonic() < deadline:
            throw_if_operational_interruption(cancel_event)
            rc = handle.proc.poll()
            if rc is not None:
                tail = ""
                try:
                    tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
                except OSError:
                    pass
                raise AppStartupError(
                    f"App server exited prematurely with code {rc} before becoming ready at {url}:\n{tail}",
                    port=port,
                    log_path=str(log_path),
                )
            try:
                req = urllib.request.Request(url, method="GET")
                with urllib.request.urlopen(req, timeout=2.0) as resp:
                    if 200 <= int(resp.status) < 400:
                        ready = True
                        break
            except urllib.error.HTTPError as he:
                if 200 <= int(he.code) < 400:
                    ready = True
                    break
                last_err = f"HTTP {he.code}"
            except Exception as exc:
                last_err = str(exc)
            time.sleep(0.15)

        if not ready:
            tail = ""
            try:
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:]
            except OSError:
                pass
            raise AppStartupError(
                f"App server did not become ready at {url} within {readiness_timeout:.0f}s (last={last_err}):\n{tail}",
                port=port,
                log_path=str(log_path),
            )
    except BaseException:
        teardown_process_group(handle, grace_sec=3.0, pids_path=eff_paths.afk_runtime_pids_path)
        raise

    startup_ms = int((time.monotonic() - t0) * 1000)
    if logger is not None and hasattr(logger, "info"):
        logger.info(f"[gui_runtime] App server ready at {url} in {startup_ms} ms (pgid={handle.pgid})")
    return {
        "handle": handle,
        "url": url,
        "port": port,
        "log_path": str(log_path),
        "startup_ms": startup_ms,
    }


def _run_shell_command_in_pgid(
    command: str,
    *,
    cwd: Path,
    timeout_sec: float = 180.0,
    turn_id: Optional[str] = None,
    repo_id: Optional[str] = None,
    label: str = "stage-a-cmd",
    cancel_event: Optional[threading.Event] = None,
    stdin_text: Optional[str] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    throw_if_operational_interruption(cancel_event)
    eff_paths = paths or resolve_afk_paths()
    t0 = time.monotonic()

    handle = spawn_detached_process_group(
        ["/bin/sh", "-c", command],
        cwd=cwd,
        env=dict(os.environ),
        stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        label=label,
        kind="stage_command",
        repo_id=repo_id,
        turn_id=turn_id,
        pids_path=eff_paths.afk_runtime_pids_path,
    )
    out_buf: List[str] = []
    err_buf: List[str] = []

    def _drain(stream: Any, target: List[str]) -> None:
        if stream is None:
            return
        try:
            data = stream.read()
            if isinstance(data, bytes):
                target.append(data.decode("utf-8", errors="replace"))
            elif isinstance(data, str):
                target.append(data)
        except OSError:
            pass

    if stdin_text is not None and handle.proc.stdin is not None:
        try:
            handle.proc.stdin.write(stdin_text.encode("utf-8"))
            handle.proc.stdin.close()
        except OSError:
            pass

    t_out = threading.Thread(target=_drain, args=(handle.proc.stdout, out_buf), daemon=True)
    t_err = threading.Thread(target=_drain, args=(handle.proc.stderr, err_buf), daemon=True)
    t_out.start()
    t_err.start()

    timed_out = False
    deadline = t0 + max(1.0, float(timeout_sec))
    try:
        while handle.proc.poll() is None:
            throw_if_operational_interruption(cancel_event)
            if time.monotonic() >= deadline:
                timed_out = True
                break
            time.sleep(0.05)
    finally:
        if handle.proc.poll() is None or is_process_group_alive(handle.pgid):
            teardown_process_group(handle, grace_sec=2.0, pids_path=eff_paths.afk_runtime_pids_path)
        else:
            unregister_runtime_pgid(handle.pgid, pids_path=eff_paths.afk_runtime_pids_path)
        t_out.join(timeout=2.0)
        t_err.join(timeout=2.0)

    rc = 124 if timed_out else int(handle.proc.returncode if handle.proc.returncode is not None else 1)
    return {
        "command": command,
        "exit_code": rc,
        "ok": rc == 0 and not timed_out,
        "timed_out": timed_out,
        "stdout": "".join(out_buf)[-16000:],
        "stderr": "".join(err_buf)[-16000:],
        "duration_ms": int((time.monotonic() - t0) * 1000),
    }


def run_stage_a_fast_commands(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    quality_contract: Optional[Mapping[str, Any]] = None,
    run_dir: Path | str,
    turn_id: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Runs Stage A build/check/lint/unit commands sequentially (`0` browsers, `0` LLM)."""
    wt = Path(worktree_path).expanduser().resolve()
    eff_run_dir = Path(run_dir).expanduser().resolve()
    ensure_dir_cached(eff_run_dir)

    discovered = discover_bootstrap_runtime(repo, wt)
    qc_cmds = ((quality_contract or {}).get("parsed") or {}).get("verify_commands") or {}

    commands: List[Tuple[str, str]] = []
    if qc_cmds.get("build_check"):
        commands.append(("quality_build_check", str(qc_cmds["build_check"])))
    for idx, vc in enumerate(discovered.get("verify_commands") or ()):
        if vc not in [c for _, c in commands]:
            commands.append((f"verify_{idx + 1}", vc))
    if qc_cmds.get("tests") and str(qc_cmds["tests"]) not in [c for _, c in commands]:
        commands.append(("quality_tests", str(qc_cmds["tests"])))
    elif discovered.get("test_command") and str(discovered["test_command"]) not in [c for _, c in commands]:
        commands.append(("tests", str(discovered["test_command"])))

    executed: List[Dict[str, Any]] = []
    for stage_lbl, cmd in commands:
        res = _run_shell_command_in_pgid(
            cmd,
            cwd=wt,
            timeout_sec=180.0,
            turn_id=turn_id,
            repo_id=str(repo.get("id") or ""),
            label=f"stage-a:{stage_lbl}",
            cancel_event=cancel_event,
            paths=paths,
        )
        res["stage"] = stage_lbl
        executed.append(res)
        if not res["ok"]:
            combined = f"{res['stdout']}\n{res['stderr']}".strip()[-4000:]
            if logger is not None and hasattr(logger, "warn"):
                logger.warn(f"[stage-a] Command '{cmd}' failed (exit={res['exit_code']})")
            return {
                "passed": False,
                "commands_run": executed,
                "failure_stage": stage_lbl,
                "failure_reason": f"Stage A command '{cmd}' failed with exit code {res['exit_code']}",
                "failing_output": combined,
                "build_completed_at_ms": int(time.time() * 1000),
            }

    return {
        "passed": True,
        "commands_run": executed,
        "failure_stage": None,
        "failure_reason": None,
        "failing_output": None,
        "build_completed_at_ms": int(time.time() * 1000),
    }


def run_cli_verification(
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    *,
    turn_id: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Quick CLI smoke & `--help` surface discovery."""
    wt = Path(worktree_path).expanduser().resolve()
    disc = discover_bootstrap_runtime(repo, wt)
    cli_entry = disc.get("cli_entrypoint")
    help_output = ""
    if cli_entry:
        runner = f"{sys.executable} {cli_entry} --help" if cli_entry.endswith(".py") else f"node {cli_entry} --help"
        r = _run_shell_command_in_pgid(
            runner, cwd=wt, timeout_sec=15.0, turn_id=turn_id, repo_id=str(repo.get("id") or ""), cancel_event=cancel_event, paths=paths
        )
        help_output = f"{r['stdout']}\n{r['stderr']}".strip()[:8000]
    return {"ok": True, "cli_entrypoint": cli_entry, "cli_help_output": help_output}


def run_cli_live_probes(
    *,
    repo: Mapping[str, Any],
    worktree_path: Path | str,
    holdout_scenarios: Sequence[Mapping[str, Any]],
    round_dir: Path | str,
    turn_id: Optional[str] = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[AfkPaths] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Executes CLI holdout `cli_commands` (with `isolated_tmp_cwd`, `repeat_count`, exit & regex checks)."""
    wt = Path(worktree_path).expanduser().resolve()
    eff_round_dir = Path(round_dir).expanduser().resolve()
    ensure_dir_cached(eff_round_dir)

    smoke = run_cli_verification(repo, wt, turn_id=turn_id, cancel_event=cancel_event, paths=paths)
    results: List[Dict[str, Any]] = []
    unmatched: List[Dict[str, Any]] = []
    all_ok = True

    for sc in holdout_scenarios or ():
        if not isinstance(sc, Mapping):
            continue
        hid = str(sc.get("id") or "")
        probe = sc.get("probe") if isinstance(sc.get("probe"), Mapping) else {}
        cli_cmds = probe.get("cli_commands") if isinstance(probe.get("cli_commands"), list) else []
        if probe.get("kind") != "cli_commands" or not cli_cmds:
            if "cli" in (sc.get("applicable_surfaces") or ()):
                unmatched.append(dict(sc))
            continue

        sc_passed = True
        cmd_outcomes: List[Dict[str, Any]] = []
        for cspec in cli_cmds:
            argv = [str(a) for a in (cspec.get("argv") or ())]
            if not argv:
                continue
            repeat = max(1, min(5, int(cspec.get("repeat_count") or 1)))
            iso_tmp = bool(cspec.get("isolated_tmp_cwd"))
            expect_exit = str(cspec.get("expect_exit") or "zero")
            out_re = re.compile(cspec["expect_stdout_regex"]) if cspec.get("expect_stdout_regex") else None
            err_re = re.compile(cspec["expect_stderr_regex"]) if cspec.get("expect_stderr_regex") else None

            # Expand `{worktree}` convenience token and quote safely
            expanded = [a.replace("{worktree}", str(wt)).replace("$WORKTREE", str(wt)) for a in argv]
            import shlex

            cmd_str = " ".join(shlex.quote(tok) for tok in expanded)

            for rep_idx in range(1, repeat + 1):
                if iso_tmp:
                    tmp_ctx = tempfile.TemporaryDirectory(prefix=f"afk-cli-{hid}-")
                    run_cwd = Path(tmp_ctx.name)
                else:
                    tmp_ctx = None
                    run_cwd = wt
                try:
                    exec_res = _run_shell_command_in_pgid(
                        cmd_str,
                        cwd=run_cwd,
                        timeout_sec=30.0,
                        turn_id=turn_id,
                        repo_id=str(repo.get("id") or ""),
                        label=f"cli-probe:{hid}:{rep_idx}",
                        cancel_event=cancel_event,
                        stdin_text=cspec.get("stdin"),
                        paths=paths,
                    )
                finally:
                    if tmp_ctx is not None:
                        tmp_ctx.cleanup()

                exit_ok = (
                    True
                    if expect_exit == "any"
                    else (exec_res["exit_code"] == 0 if expect_exit == "zero" else exec_res["exit_code"] != 0)
                )
                stdout_ok = bool(out_re.search(exec_res["stdout"])) if out_re else True
                stderr_ok = bool(err_re.search(exec_res["stderr"])) if err_re else True
                step_ok = bool(exit_ok and stdout_ok and stderr_ok and not exec_res["timed_out"])
                if not step_ok:
                    sc_passed = False
                    all_ok = False
                cmd_outcomes.append(
                    {
                        "argv": argv,
                        "repeat_index": rep_idx,
                        "isolated_tmp_cwd": iso_tmp,
                        "exit_code": exec_res["exit_code"],
                        "expect_exit": expect_exit,
                        "stdout_ok": stdout_ok,
                        "stderr_ok": stderr_ok,
                        "passed": step_ok,
                        "stdout_excerpt": exec_res["stdout"][:1200],
                        "stderr_excerpt": exec_res["stderr"][:1200],
                    }
                )

        results.append(
            {
                "holdout_id": hid,
                "title": sc.get("title"),
                "passed": sc_passed,
                "status": "PASS" if sc_passed else "FAIL",
                "commands": cmd_outcomes,
            }
        )

    evidence_path = eff_round_dir / "cli-probes.json"
    write_atomic_json(
        evidence_path,
        {
            "passed": all_ok,
            "cli_entrypoint": smoke.get("cli_entrypoint"),
            "cli_help_output": smoke.get("cli_help_output"),
            "results": results,
            "unmatched_count": len(unmatched),
        },
        fsync_dir=False,
        mode=0o600,
    )
    if logger is not None and hasattr(logger, "info"):
        logger.info(
            f"[gui_runtime] Executed {len(results)} CLI holdout probe(s) (passed={all_ok}, unmatched={len(unmatched)})"
        )
    return {
        "passed": all_ok,
        "results": results,
        "unmatched_scenarios": unmatched,
        "evidence_path": str(evidence_path),
        "cli_help_output": smoke.get("cli_help_output") or "",
    }


def run_playwright_click_through_suite(
    url: str,
    evidence_dir: Path | str,
    *,
    cancel_event: Optional[threading.Event] = None,
    logger: Any = None,
) -> Dict[str, Any]:
    """Smoke-clicks visible non-destructive interactive controls under `with_browser_mutex`."""
    throw_if_operational_interruption(cancel_event)
    eff_dir = Path(evidence_dir).expanduser().resolve()
    ensure_dir_cached(eff_dir)

    with with_browser_mutex():
        try:
            from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
        except ImportError:
            return {
                "ok": False,
                "interactions_tested": 0,
                "console_errors": [],
                "page_errors": ["Playwright python driver is not installed"],
                "failed_requests": [],
            }

        console_errors: List[str] = []
        page_errors: List[str] = []
        failed_requests: List[str] = []
        tested = 0
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 720})
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on("requestfailed", lambda req: failed_requests.append(f"{req.method} {req.url}"))
                page.goto(url, wait_until="networkidle", timeout=20000)
                buttons = page.locator("button:visible, a:visible")
                count = min(buttons.count(), 8)
                for idx in range(count):
                    throw_if_operational_interruption(cancel_event)
                    el = buttons.nth(idx)
                    label = (el.inner_text() or "").strip().lower()
                    if any(danger in label for danger in ("delete", "remove", "destroy", "reset all", "logout")):
                        continue
                    try:
                        el.click(timeout=3000)
                        page.wait_for_timeout(150)
                        tested += 1
                    except Exception:
                        continue
            finally:
                browser.close()

        ok = len(console_errors) == 0 and len(page_errors) == 0 and len(failed_requests) == 0
        if logger is not None and hasattr(logger, "info"):
            logger.info(f"[gui_runtime] Click-through tested {tested} control(s) (ok={ok})")
        return {
            "ok": ok,
            "interactions_tested": tested,
            "console_errors": console_errors,
            "page_errors": page_errors,
            "failed_requests": failed_requests,
        }


def run_with_flake_quarantine(run_once_fn: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    """Runs once; if it fails, immediately retries once to separate `1/2` flake from `2/2` confirmed defect."""
    first = dict(run_once_fn() or {})
    if first.get("ok"):
        return {"confirmed_defect": False, "flaky": False, "attempts": [first]}
    second = dict(run_once_fn() or {})
    if second.get("ok"):
        return {"confirmed_defect": False, "flaky": True, "attempts": [first, second]}
    return {"confirmed_defect": True, "flaky": False, "attempts": [first, second]}
