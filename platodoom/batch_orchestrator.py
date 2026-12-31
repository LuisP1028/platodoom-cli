"""
SSH Server Mac Cron Orchestrator & CLI Engine for PLATODOOM // FILMS Batch Rendering.

Implements the deterministic 3-stage off-GPU control plane (FS-050 §3.6.3, §3.7.1, B-08, EC-19):
  1. Overlap Guard: Non-blocking POSIX `fcntl.flock` mutual exclusion so overlapping cron ticks
     never spawn duplicate Colab sessions.
  2. Smart Conditional Queue Pre-Check (`<= 3 s`): Inspects `queue/episodes/`, `queue/swap/`,
     and `platodoomsocial/queue/` via GCS covering metadata (`0` `get_json` calls, `0` GPU units
     when empty, `0` website compile sweeps — `platodoom/web_api.py` is the sole website compile
     owner and `batch_orchestrator.py` requires zero LLM credentials).
  3. 4-Plane 1-GPU Exclusivity Lock & Strictly Sequential FIFO Colab Execution: Enforces
     `colab.max_concurrent_sessions = 1` across all 4 planes (`platodoom/leases.py`), drains
     waiting `{FIFO Batch Notebook}` queues strictly sequentially FIFO with bounded `30–60 s`
     cooldowns + post-cooldown 4-Plane Lock re-verification + `3`-strike circuit breaker, records
     `0o600` run receipts, and guarantees clean WebDriver teardown.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import errno
import fcntl
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from platodoom.config import atomic_write_json, resolve_platodoom_config

_TRIGGER_SPAWN_LOCK = threading.Lock()
_LAST_TRIGGER_PROC: Optional[Any] = None
_LAST_TRIGGER_TS: float = 0.0

MAX_ORCHESTRATOR_JSONL_BYTES: int = 10 * 1024 * 1024
MAX_ORCHESTRATOR_JSONL_ROTATIONS: int = 5
MIN_AUTOCONTINUE_COOLDOWN_SEC: float = 30.0
MAX_AUTOCONTINUE_COOLDOWN_SEC: float = 60.0
DEFAULT_AUTOCONTINUE_COOLDOWN_SEC: float = 45.0
DEFAULT_AUTOCONTINUE_MAX_ZERO_PROGRESS: int = 3
BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE: str = "BATCH_AUTOCONTINUE_CIRCUIT_OPEN"

DEFAULT_BATCH_ORCHESTRATOR_SETTINGS: Dict[str, Any] = {
    "lease_ttl_sec": 900,
    "heartbeat_interval_sec": 60,
    "max_transient_retries": 2,
    "session_soft_limit_sec": 36000,
    "nvme_min_free_gb": 15.0,
    "archive_completed_after_hours": 48.0,
    "cron_headless": True,
    "cron_lock_path": "~/.platodoom/locks/batch_orchestrator.lock",
    "cron_log_dir": "~/.platodoom/logs/batch_runs",
    "max_concurrent_sessions": 1,
    "keepalive_interval_sec": 20.0,
    "auto_continue_cooldown_sec": DEFAULT_AUTOCONTINUE_COOLDOWN_SEC,
    "auto_continue_max_zero_progress_sessions": DEFAULT_AUTOCONTINUE_MAX_ZERO_PROGRESS,
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _parse_bool_env(raw: Optional[str], default: bool) -> bool:
    if raw is None or not str(raw).strip():
        return default
    norm = str(raw).strip().lower()
    if norm in ("1", "true", "yes", "on"):
        return True
    if norm in ("0", "false", "no", "off"):
        return False
    return default


def resolve_batch_orchestrator_config(
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Resolves `batch` and `colab` runtime parameters with environment variable overrides."""
    eff_env = env if env is not None else os.environ
    base_cfg: Mapping[str, Any]
    if isinstance(config, Mapping):
        base_cfg = config
    else:
        try:
            base_cfg = resolve_platodoom_config(env=eff_env)
        except Exception:
            base_cfg = {}

    colab_cfg = base_cfg.get("colab") if isinstance(base_cfg.get("colab"), Mapping) else {}
    batch_cfg = base_cfg.get("batch") if isinstance(base_cfg.get("batch"), Mapping) else {}

    def _int_val(env_key: str, cfg_val: Any, default: int, minimum: int = 1) -> int:
        raw = str(eff_env.get(env_key) or "").strip()
        cand = raw if raw else cfg_val
        try:
            return max(minimum, int(cand))
        except (TypeError, ValueError):
            return default

    def _float_val(env_key: str, cfg_val: Any, default: float, minimum: float = 0.5) -> float:
        raw = str(eff_env.get(env_key) or "").strip()
        cand = raw if raw else cfg_val
        try:
            return max(minimum, float(cand))
        except (TypeError, ValueError):
            return default

    raw_lock = (
        str(eff_env.get("PLATODOOM_BATCH_CRON_LOCK_PATH") or "").strip()
        or str(batch_cfg.get("cron_lock_path") or DEFAULT_BATCH_ORCHESTRATOR_SETTINGS["cron_lock_path"])
    )
    raw_log_dir = (
        str(eff_env.get("PLATODOOM_BATCH_CRON_LOG_DIR") or "").strip()
        or str(batch_cfg.get("cron_log_dir") or DEFAULT_BATCH_ORCHESTRATOR_SETTINGS["cron_log_dir"])
    )
    lock_path = Path(raw_lock).expanduser().resolve()
    log_dir = Path(raw_log_dir).expanduser().resolve()
    sessions_path = lock_path.parent / "batch_sessions.json"

    default_headless = bool(batch_cfg.get("cron_headless", True))
    cron_headless = _parse_bool_env(eff_env.get("PLATODOOM_BATCH_HEADLESS"), default_headless)

    return {
        "lease_ttl_sec": _int_val(
            "PLATODOOM_BATCH_LEASE_TTL_SEC",
            batch_cfg.get("lease_ttl_sec", batch_cfg.get("stale_lease_sec", 900)),
            900,
            minimum=60,
        ),
        "heartbeat_interval_sec": _int_val(
            "PLATODOOM_BATCH_HEARTBEAT_INTERVAL_SEC",
            batch_cfg.get("heartbeat_interval_sec", 60),
            60,
            minimum=5,
        ),
        "max_transient_retries": _int_val(
            "PLATODOOM_BATCH_MAX_RETRIES",
            batch_cfg.get("max_transient_retries", 2),
            2,
            minimum=0,
        ),
        "session_soft_limit_sec": _int_val(
            "PLATODOOM_BATCH_SESSION_SOFT_LIMIT_SEC",
            batch_cfg.get("session_soft_limit_sec", 36000),
            36000,
            minimum=60,
        ),
        "nvme_min_free_gb": _float_val(
            "PLATODOOM_BATCH_NVME_MIN_FREE_GB",
            batch_cfg.get("nvme_min_free_gb", 15.0),
            15.0,
            minimum=1.0,
        ),
        "archive_completed_after_hours": _float_val(
            "PLATODOOM_BATCH_ARCHIVE_HOURS",
            batch_cfg.get("archive_completed_after_hours", 48.0),
            48.0,
            minimum=1.0,
        ),
        "cron_headless": cron_headless,
        "cron_lock_path": str(lock_path),
        "cron_log_dir": str(log_dir),
        "cron_sessions_path": str(sessions_path),
        "max_concurrent_sessions": 1,
        "keepalive_interval_sec": _float_val(
            "PLATODOOM_COLAB_KEEPALIVE_SEC",
            colab_cfg.get("keepalive_interval_sec", 20.0),
            20.0,
            minimum=5.0,
        ),
        "auto_continue_cooldown_sec": round(
            min(
                MAX_AUTOCONTINUE_COOLDOWN_SEC,
                max(
                    MIN_AUTOCONTINUE_COOLDOWN_SEC,
                    _float_val(
                        "PLATODOOM_BATCH_AUTOCONTINUE_COOLDOWN_SEC",
                        batch_cfg.get("auto_continue_cooldown_sec", DEFAULT_AUTOCONTINUE_COOLDOWN_SEC),
                        DEFAULT_AUTOCONTINUE_COOLDOWN_SEC,
                        minimum=MIN_AUTOCONTINUE_COOLDOWN_SEC,
                    ),
                ),
            ),
            3,
        ),
        "auto_continue_max_zero_progress_sessions": _int_val(
            "PLATODOOM_BATCH_MAX_ZERO_PROGRESS_SESSIONS",
            batch_cfg.get("auto_continue_max_zero_progress_sessions", DEFAULT_AUTOCONTINUE_MAX_ZERO_PROGRESS),
            DEFAULT_AUTOCONTINUE_MAX_ZERO_PROGRESS,
            minimum=1,
        ),
        "effective_config": dict(base_cfg) if isinstance(base_cfg, Mapping) else {},
    }


def acquire_orchestrator_lock(lock_path: Path | str) -> Optional[int]:
    """
    Acquires a non-blocking exclusive POSIX `fcntl.flock` on `lock_path` (`0o600`).
    Returns the open file descriptor `fd` if acquired, or `None` immediately if locked.
    """
    resolved = Path(lock_path).expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(resolved.parent), 0o700)
    except OSError:
        pass

    fd = os.open(str(resolved), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, OSError) as exc:
        err_no = getattr(exc, "errno", None)
        try:
            os.close(fd)
        except OSError:
            pass
        if isinstance(exc, BlockingIOError) or err_no in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
            return None
        raise

    payload = json.dumps({"pid": os.getpid(), "started_at": _utc_now_iso()}, ensure_ascii=False) + "\n"
    try:
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, payload.encode("utf-8"))
        os.fsync(fd)
    except OSError:
        pass
    return fd


def release_orchestrator_lock(fd: Optional[int]) -> None:
    """Releases and closes an `acquire_orchestrator_lock` file descriptor."""
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def is_orchestrator_locked(lock_path: Path | str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """Non-destructively probes whether another process currently holds `lock_path`."""
    resolved = Path(lock_path).expanduser().resolve()
    if not resolved.exists():
        return False, None
    fd = acquire_orchestrator_lock(resolved)
    if fd is not None:
        release_orchestrator_lock(fd)
        return False, None
    holder: Optional[Dict[str, Any]] = None
    try:
        raw = resolved.read_text(encoding="utf-8").strip()
        if raw:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                holder = parsed
    except Exception:
        holder = None
    return True, holder


def _write_sessions_ledger(sessions_path: Path, active_entries: List[Dict[str, Any]]) -> None:
    sessions_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(sessions_path.parent), 0o700)
    except OSError:
        pass
    atomic_write_json(
        sessions_path,
        {
            "pid": os.getpid(),
            "updated_at": _utc_now_iso(),
            "active_count": len(active_entries),
            "sessions": active_entries,
        },
        mode=0o600,
    )


def _rotate_jsonl_if_needed(jsonl_path: Path) -> None:
    try:
        if not jsonl_path.is_file() or jsonl_path.stat().st_size < MAX_ORCHESTRATOR_JSONL_BYTES:
            return
        oldest = jsonl_path.with_name(f"{jsonl_path.name}.{MAX_ORCHESTRATOR_JSONL_ROTATIONS}")
        if oldest.exists():
            oldest.unlink()
        for idx in range(MAX_ORCHESTRATOR_JSONL_ROTATIONS - 1, 0, -1):
            src = jsonl_path.with_name(f"{jsonl_path.name}.{idx}")
            dst = jsonl_path.with_name(f"{jsonl_path.name}.{idx + 1}")
            if src.exists():
                os.replace(str(src), str(dst))
        os.replace(str(jsonl_path), str(jsonl_path.with_name(f"{jsonl_path.name}.1")))
    except OSError:
        pass


def _persist_run_receipt(log_dir: Path, receipt: Mapping[str, Any]) -> str:
    log_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(log_dir), 0o700)
    except OSError:
        pass

    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = str(receipt.get("orchestrator_run_id") or secrets.token_hex(4))
    short_id = run_id.split("_")[-1][:8]
    run_file = log_dir / f"batch_run_{ts_slug}_{short_id}.json"
    atomic_write_json(run_file, dict(receipt), mode=0o600)

    jsonl_path = log_dir / "batch_runs.jsonl"
    _rotate_jsonl_if_needed(jsonl_path)
    summary_line = {
        "orchestrator_run_id": receipt.get("orchestrator_run_id"),
        "started_at": receipt.get("started_at"),
        "finished_at": receipt.get("finished_at"),
        "elapsed_sec": receipt.get("elapsed_sec"),
        "ok": receipt.get("ok"),
        "status": receipt.get("status"),
        "noop": receipt.get("noop"),
        "exit_code": receipt.get("exit_code"),
        "colab_sessions_launched": receipt.get("colab_sessions_launched"),
        "launched_queues": receipt.get("launched_queues"),
        "compiled_count": (receipt.get("compile_sweep") or {}).get("compiled_count", 0)
        if isinstance(receipt.get("compile_sweep"), Mapping)
        else 0,
        "compile_error": receipt.get("compile_error"),
        "message": receipt.get("message"),
        "receipt_path": str(run_file),
    }
    encoded = (json.dumps(summary_line, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(jsonl_path), os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        os.write(fd, encoded)
        os.fsync(fd)
    finally:
        os.close(fd)

    return str(run_file)


def get_last_orchestrator_receipt(
    *,
    log_dir: Optional[Path | str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[Dict[str, Any]]:
    """Returns the most recent orchestrator run summary/receipt from `<cron_log_dir>`."""
    if log_dir is not None:
        resolved_dir = Path(log_dir).expanduser().resolve()
    else:
        cfg = resolve_batch_orchestrator_config(config=config, env=env)
        resolved_dir = Path(cfg["cron_log_dir"])

    jsonl_path = resolved_dir / "batch_runs.jsonl"
    if jsonl_path.is_file():
        try:
            lines = [ln.strip() for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for raw in reversed(lines):
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    full_p = parsed.get("receipt_path")
                    if full_p and Path(str(full_p)).is_file():
                        try:
                            full_doc = json.loads(Path(str(full_p)).read_text(encoding="utf-8"))
                            if isinstance(full_doc, dict):
                                return full_doc
                        except Exception:
                            pass
                    return parsed
        except Exception:
            pass
    return None


def _build_channel_store(
    *,
    store: Optional[Any] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Any:
    if store is not None:
        return store
    from platodoom.channels import ChannelGCSStore
    from platodoom.gcs_storage import FilmsGCSStore

    storage_cfg = (
        config.get("storage")
        if isinstance(config, Mapping) and isinstance(config.get("storage"), Mapping)
        else {}
    )
    bucket = str(storage_cfg.get("gcs_bucket") or "").strip() or None
    project_id = str(storage_cfg.get("gcs_project_id") or "").strip() or None
    credentials_path = str(storage_cfg.get("gcs_credentials_path") or "").strip() or None
    gcs = FilmsGCSStore(
        bucket=bucket,
        project_id=project_id,
        credentials_path=credentials_path,
        env=env,
    )
    return ChannelGCSStore(gcs_store=gcs, env=env)


def _select_next_fifo_target(targets: List[Tuple[str, Mapping[str, Any]]]) -> Tuple[str, Mapping[str, Any]]:
    """Selects 1 target queue by earliest FIFO `earliest_queued_at` (tie-break: `episodes` first)."""
    if len(targets) == 1:
        return targets[0]

    def _sort_key(item: Tuple[str, Mapping[str, Any]]) -> Tuple[str, int]:
        qk, q_info = item
        ts = str(q_info.get("earliest_queued_at") or "").strip() or "9999-12-31T23:59:59.999999Z"
        tie = 0 if qk == "episodes" else 1
        return (ts, tie)

    return min(targets, key=_sort_key)


def trigger_ondemand_orchestrator(
    *,
    queue_kind: Optional[str] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    repo_dir: Optional[Path | str] = None,
    spawn_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Non-blocking on-demand wake-up invoked by `platodoom/web_api.py` immediately after a
    Platodoom Social submission enters `platodoomsocial/queue/` (`<= 2.0 s` budget):
      1. Probes POSIX `fcntl.flock` (`< 5 ms`). If an active orchestrator/Colab session already
         holds the lock, skips spawning (`0` extra notebooks; the warm notebook drains FIFO).
      2. Debounces rapid concurrent spawns within a 2.0s in-flight window.
      3. Spawns a detached `scripts/batch_cron_orchestrator.py --social-safety-check --headless --json`
         process with daemon reaping (`0` `<defunct>` zombies) and returns immediately.
    """
    global _LAST_TRIGGER_PROC, _LAST_TRIGGER_TS

    t0 = time.perf_counter()
    eff_env = dict(env) if env is not None else dict(os.environ)
    settings = resolve_batch_orchestrator_config(config=config, env=eff_env)
    lock_path = Path(settings["cron_lock_path"])
    log_dir = Path(settings["cron_log_dir"])

    locked, holder = is_orchestrator_locked(lock_path)
    if locked:
        return {
            "ok": True,
            "triggered": False,
            "reason": "already_running",
            "queue_kind": queue_kind,
            "lock_holder": holder,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    with _TRIGGER_SPAWN_LOCK:
        locked2, holder2 = is_orchestrator_locked(lock_path)
        if locked2:
            return {
                "ok": True,
                "triggered": False,
                "reason": "already_running",
                "queue_kind": queue_kind,
                "lock_holder": holder2,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        now_mono = time.monotonic()
        if (
            _LAST_TRIGGER_PROC is not None
            and hasattr(_LAST_TRIGGER_PROC, "poll")
            and _LAST_TRIGGER_PROC.poll() is None
            and (now_mono - _LAST_TRIGGER_TS) < 2.0
        ):
            return {
                "ok": True,
                "triggered": False,
                "reason": "spawn_in_progress",
                "pid": getattr(_LAST_TRIGGER_PROC, "pid", None),
                "queue_kind": queue_kind,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        repo_root = (
            Path(repo_dir).expanduser().resolve()
            if repo_dir is not None
            else Path(__file__).resolve().parent.parent
        )
        script_path = repo_root / "scripts" / "batch_cron_orchestrator.py"
        cmd = [sys.executable, str(script_path), "--social-safety-check", "--headless", "--json"]

        if spawn_fn is not None:
            proc = spawn_fn(cmd, env=eff_env, cwd=str(repo_root))
        else:
            log_dir.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(str(log_dir), 0o700)
            except OSError:
                pass
            trigger_log = log_dir / "ondemand_trigger.log"
            log_fh = open(str(trigger_log), "ab")
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                    cwd=str(repo_root),
                    env=eff_env,
                    start_new_session=True,
                    close_fds=True,
                )
            finally:
                try:
                    log_fh.close()
                except Exception:
                    pass

            def _reap_child(p: subprocess.Popen[Any]) -> None:
                try:
                    p.wait()
                except Exception:
                    pass

            threading.Thread(target=_reap_child, args=(proc,), name="platodoom-ondemand-reaper", daemon=True).start()

        _LAST_TRIGGER_PROC = proc
        _LAST_TRIGGER_TS = time.monotonic()

    return {
        "ok": True,
        "triggered": True,
        "reason": "spawned",
        "pid": getattr(proc, "pid", None),
        "queue_kind": queue_kind,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def run_batch_orchestrator_tick(
    *,
    queue_filter: Optional[str] = None,
    compile_only: bool = False,
    dry_run: bool = False,
    headless: Optional[bool] = None,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    repo_dir: Optional[Path | str] = None,
    store: Optional[Any] = None,
    batch_worker_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    compile_sweep_fn: Optional[Callable[..., Dict[str, Any]]] = None,
    max_concurrent_sessions_override: Optional[int] = None,
    recheck_after_exit: bool = False,
    max_recheck_rounds: int = 8,
    queue_scope: str = "all",
    auto_continue: bool = False,
    cooldown_sec: Optional[float] = None,
    max_zero_progress_sessions: Optional[int] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Executes a deterministic SSH Server Mac batch orchestrator tick (FS-050 §3.6.3, §3.7.1):
      - Retired `compile_only=True`: fails fast (`SINGLE_OWNER_WEB_COMPILE`, exit 2) — website
        prompt compilation is owned exclusively by `platodoom/web_api.py`.
      - Step 1: Non-blocking `fcntl.flock` overlap guard (`SKIPPED_OVERLAP`).
      - Step 2: `<= 3 s` GCS covering-metadata demand pre-check (`0` browser/GPU launches when empty).
      - Step 3: Cross-Process 4-Plane 1-GPU Exclusivity Lock (`COLAB_GPU_BUSY`, exit 4) +
                strictly sequential FIFO Colab execution (`max_concurrent_sessions = 1`),
                with bounded `30–60 s` cooldowns, release/re-acquire across cooldowns, and
                the `3`-strike `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` circuit breaker.
    """
    _ = (compile_sweep_fn, max_concurrent_sessions_override)
    t0 = time.perf_counter()
    started_at = _utc_now_iso()
    orch_run_id = f"orch_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{secrets.token_hex(4)}"

    qfilter = str(queue_filter or "all").strip().lower()
    if qfilter in ("", "both"):
        qfilter = "all"
    if qfilter not in ("all", "episodes", "swap"):
        raise ValueError(f"Unsupported queue_filter '{queue_filter}'. Expected 'all', 'episodes', or 'swap'.")

    eff_env = dict(env) if env is not None else dict(os.environ)
    settings = resolve_batch_orchestrator_config(config=config, env=eff_env)

    if cooldown_sec is not None:
        try:
            eff_cooldown_sec = float(cooldown_sec)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid cooldown_sec {cooldown_sec!r}; expected a number between 30 and 60 seconds."
            ) from exc
        if eff_cooldown_sec < MIN_AUTOCONTINUE_COOLDOWN_SEC or eff_cooldown_sec > MAX_AUTOCONTINUE_COOLDOWN_SEC:
            raise ValueError(
                f"cooldown_sec must be between {MIN_AUTOCONTINUE_COOLDOWN_SEC:.0f} and "
                f"{MAX_AUTOCONTINUE_COOLDOWN_SEC:.0f} seconds; got {eff_cooldown_sec}."
            )
    else:
        eff_cooldown_sec = float(settings["auto_continue_cooldown_sec"])

    eff_max_zero = (
        max(1, int(max_zero_progress_sessions))
        if max_zero_progress_sessions is not None
        else int(settings["auto_continue_max_zero_progress_sessions"])
    )
    eff_cfg = config if isinstance(config, Mapping) else settings["effective_config"]
    eff_headless = bool(settings["cron_headless"] if headless is None else headless)
    lock_path = Path(settings["cron_lock_path"])
    log_dir = Path(settings["cron_log_dir"])
    sessions_path = Path(settings["cron_sessions_path"])

    # Retired `compile_only=True` Guard: Single-Owner Website Compilation (`platodoom/web_api.py` only)
    if compile_only:
        retired_receipt: Dict[str, Any] = {
            "ok": False,
            "orchestrator_run_id": orch_run_id,
            "status": "RETIRED_COMPILE_SWEEP",
            "error_code": "SINGLE_OWNER_WEB_COMPILE",
            "noop": False,
            "exit_code": 2,
            "queue_filter": qfilter,
            "compile_only": True,
            "dry_run": bool(dry_run),
            "headless": eff_headless,
            "lock_path": str(lock_path),
            "compile_sweep": None,
            "compile_error": None,
            "demand": None,
            "launched_queues": [],
            "colab_sessions_launched": 0,
            "workers": {},
            "archived_count": 0,
            "started_at": started_at,
            "finished_at": _utc_now_iso(),
            "elapsed_sec": round(time.perf_counter() - t0, 4),
            "message": (
                "Website prompt compilation is owned exclusively by platodoom/web_api.py "
                "(batch_orchestrator.py runs zero compile sweeps)."
            ),
        }
        retired_receipt["receipt_path"] = _persist_run_receipt(log_dir, retired_receipt)
        return retired_receipt

    # Step 1: Overlap Guard (< 5 ms)
    lock_fd = acquire_orchestrator_lock(lock_path)
    if lock_fd is None:
        _, holder = is_orchestrator_locked(lock_path)
        overlap_receipt: Dict[str, Any] = {
            "ok": True,
            "orchestrator_run_id": orch_run_id,
            "status": "SKIPPED_OVERLAP",
            "noop": True,
            "exit_code": 0,
            "queue_filter": qfilter,
            "compile_only": False,
            "dry_run": bool(dry_run),
            "headless": eff_headless,
            "lock_path": str(lock_path),
            "lock_holder": holder,
            "compile_sweep": None,
            "compile_error": None,
            "demand": None,
            "launched_queues": [],
            "colab_sessions_launched": 0,
            "workers": {},
            "archived_count": 0,
            "started_at": started_at,
            "finished_at": _utc_now_iso(),
            "elapsed_sec": round(time.perf_counter() - t0, 4),
            "message": f"Skipped overlapping cron tick: lock busy at {lock_path}.",
        }
        overlap_receipt["receipt_path"] = _persist_run_receipt(log_dir, overlap_receipt)
        return overlap_receipt

    sessions_written = False
    try:
        ch_store = _build_channel_store(store=store, config=eff_cfg, env=eff_env)
        gcs = ch_store._gcs()
        gcs.require_bucket()

        # Step 2: Smart Conditional Queue Pre-Check (`<= 3 s`) + Server-Side Stale-Lease Reclamation
        from platodoom.batch_queue import (
            archive_expired_terminal_jobs,
            compute_progress_delta,
            inspect_queues_demand,
            reclaim_jobs_for_dead_worker,
            reclaim_or_fail_expired_leases,
            snapshot_queue_progress,
        )
        from platodoom.films_colab import (
            CHARACTER_SWAP_BATCH_NOTEBOOK_NAME,
            EPISODE_BATCH_NOTEBOOK_NAME,
            _preflight_autorun_environment,
            _queue_requires_turbo_preload,
            run_selenium_colab_batch_worker,
            stage_batch_colab_notebook,
        )
        from platodoom.leases import (
            ColabGPUBusyError,
            acquire_colab_gpu_lock,
            release_colab_gpu_lock,
        )

        demand = inspect_queues_demand(gcs, queue_scope=queue_scope)
        stale_reclaim_summary: Optional[Dict[str, Any]] = None
        total_stale = int((demand.get("episodes") or {}).get("stale_reclaimable_count") or 0) + int(
            (demand.get("swap") or {}).get("stale_reclaimable_count") or 0
        )
        if not dry_run and total_stale > 0:
            stale_reclaim_summary = reclaim_or_fail_expired_leases(gcs, queue_scope=queue_scope)
            demand = inspect_queues_demand(gcs, queue_scope=queue_scope)

        candidate_kinds: Tuple[str, ...] = ("episodes", "swap") if qfilter == "all" else (qfilter,)
        targets: List[Tuple[str, Mapping[str, Any]]] = []
        for qk in candidate_kinds:
            q_info = demand.get(qk) if isinstance(demand.get(qk), Mapping) else {}
            if int(q_info.get("eligible_gpu_count") or 0) > 0:
                targets.append((qk, q_info))

        if not targets:
            archived_count = 0
            if not dry_run:
                try:
                    archived_count = int(
                        archive_expired_terminal_jobs(
                            gcs,
                            older_than_hours=float(settings["archive_completed_after_hours"]),
                            queue_scope=queue_scope,
                        )
                    )
                except Exception:
                    archived_count = 0

            empty_msg = (
                "Both batch queues are empty — no Colab GPU launched"
                if qfilter == "all"
                else f"Batch queue '{qfilter}' is empty — no Colab GPU launched"
            )
            noop_receipt: Dict[str, Any] = {
                "ok": True,
                "orchestrator_run_id": orch_run_id,
                "status": "NOOP_EMPTY_QUEUES",
                "noop": True,
                "exit_code": 0,
                "queue_filter": qfilter,
                "queue_scope": queue_scope,
                "compile_only": False,
                "dry_run": bool(dry_run),
                "headless": eff_headless,
                "lock_path": str(lock_path),
                "compile_sweep": None,
                "compile_error": None,
                "stale_reclaim": stale_reclaim_summary,
                "demand": demand,
                "launched_queues": [],
                "colab_sessions_launched": 0,
                "workers": {},
                "archived_count": archived_count,
                "started_at": started_at,
                "finished_at": _utc_now_iso(),
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "message": empty_msg,
            }
            noop_receipt["receipt_path"] = _persist_run_receipt(log_dir, noop_receipt)
            return noop_receipt

        # Strictly enforce 1-GPU exclusivity (`max_concurrent_sessions = 1`)
        max_sessions = 1
        target_kinds = [qk for qk, _ in targets]
        execution_plan = (
            "auto_continue"
            if auto_continue
            else ("sequential" if (len(targets) >= 2 or recheck_after_exit) else "single")
        )

        if dry_run:
            preload_map = {qk: _queue_requires_turbo_preload(qk, q_info) for qk, q_info in targets}
            dry_receipt: Dict[str, Any] = {
                "ok": True,
                "orchestrator_run_id": orch_run_id,
                "status": "DRY_RUN_READY",
                "noop": False,
                "exit_code": 0,
                "queue_filter": qfilter,
                "compile_only": False,
                "dry_run": True,
                "headless": eff_headless,
                "execution_plan": execution_plan,
                "max_concurrent_sessions": max_sessions,
                "preload_turbo_by_queue": preload_map,
                "lock_path": str(lock_path),
                "compile_sweep": None,
                "compile_error": None,
                "demand": demand,
                "launched_queues": target_kinds,
                "colab_sessions_launched": 0,
                "workers": {},
                "archived_count": 0,
                "started_at": started_at,
                "finished_at": _utc_now_iso(),
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "message": f"Dry-run verified GPU demand for {target_kinds} (plan={execution_plan}, max_concurrent_sessions=1).",
            }
            dry_receipt["receipt_path"] = _persist_run_receipt(log_dir, dry_receipt)
            return dry_receipt

        # Step 3: 4-Plane 1-GPU Exclusivity Lock + Strictly Sequential FIFO Colab Execution
        runner_fn = batch_worker_fn if batch_worker_fn is not None else run_selenium_colab_batch_worker
        max_runtime_sec = float(settings["session_soft_limit_sec"]) + 3600.0
        keepalive_sec = float(settings["keepalive_interval_sec"])

        staged_by_kind: Dict[str, Dict[str, Any]] = {}
        worker_results: Dict[str, Dict[str, Any]] = {}
        rounds_history: List[Dict[str, Any]] = []
        launched_queues_seq: List[str] = []
        sessions_launched_total = 0
        sessions_written = True
        preflight_done = False
        ac_circuit_open = False
        ac_circuit_reason: Optional[str] = None
        ac_supervisor_state: Optional[str] = None
        ac_zero_progress_streak = 0
        ac_last_failures: List[Dict[str, Any]] = []
        ac_cumulative_eps = 0
        ac_cumulative_clips = 0

        def _notebook_name_for_queue(qk: str) -> str:
            return EPISODE_BATCH_NOTEBOOK_NAME if qk == "episodes" else CHARACTER_SWAP_BATCH_NOTEBOOK_NAME

        def _acquire_orch_gpu_lock(target_qk: str, notebook_name: str, *, suffix: str = "") -> str:
            res_lock = acquire_colab_gpu_lock(
                owner_entrypoint="batch_orchestrator",
                notebook_name=notebook_name,
                launch_mode="autorun",
                phase="phase3_video",
                target_id=f"{orch_run_id}_{target_qk}{suffix}",
                remote_state_ref=f"queue/{target_qk}/",
                gcs=gcs,
                env=eff_env,
                config=eff_cfg,
                ignore_local_lock_paths=(lock_path,),
                health_probe_fn=health_probe_fn,
            )
            return str(res_lock["session_id"])

        def _release_orch_gpu_lock(
            gpu_sid: Optional[str],
            *,
            pre_boot_abort: bool = False,
            terminal_verified: bool = False,
            reason: str = "",
        ) -> None:
            if not gpu_sid:
                return
            try:
                release_colab_gpu_lock(
                    gpu_sid,
                    pre_boot_abort=pre_boot_abort,
                    terminal_verified=terminal_verified,
                    reason=reason,
                    gcs=gcs,
                    env=eff_env,
                    config=eff_cfg,
                    health_probe_fn=health_probe_fn,
                    ignore_local_lock_paths=(lock_path,),
                )
            except Exception:
                pass

        def _persist_gpu_busy_receipt(exc: ColabGPUBusyError) -> Dict[str, Any]:
            busy_receipt: Dict[str, Any] = {
                "ok": False,
                "orchestrator_run_id": orch_run_id,
                "status": "COLAB_GPU_BUSY",
                "error_code": "COLAB_GPU_BUSY",
                "blocking_plane": exc.blocking_plane,
                "holder": exc.holder,
                "remediation": exc.remediation,
                "details": exc.details,
                "noop": False,
                "exit_code": 4,
                "queue_filter": qfilter,
                "queue_scope": queue_scope,
                "compile_only": False,
                "dry_run": False,
                "headless": eff_headless,
                "execution_plan": execution_plan,
                "max_concurrent_sessions": max_sessions,
                "lock_path": str(lock_path),
                "compile_sweep": None,
                "compile_error": None,
                "stale_reclaim": stale_reclaim_summary,
                "demand": demand,
                "launched_queues": list(launched_queues_seq),
                "colab_sessions_launched": sessions_launched_total,
                "rounds": rounds_history,
                "workers": worker_results,
                "archived_count": 0,
                "started_at": started_at,
                "finished_at": _utc_now_iso(),
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "message": str(exc),
            }
            busy_receipt["receipt_path"] = _persist_run_receipt(log_dir, busy_receipt)
            return busy_receipt

        def _ensure_preflight_under_lock(gpu_sid: str) -> Optional[Dict[str, Any]]:
            nonlocal preflight_done
            if preflight_done or batch_worker_fn is not None:
                return None
            try:
                _preflight_autorun_environment()
                preflight_done = True
                return None
            except Exception as exc:
                _release_orch_gpu_lock(gpu_sid, pre_boot_abort=True, reason="preflight_failed")
                err_code = getattr(exc, "code", None) or "PREFLIGHT_FAILED"
                pf_receipt: Dict[str, Any] = {
                    "ok": False,
                    "orchestrator_run_id": orch_run_id,
                    "status": "COLAB_PREFLIGHT_FAILED",
                    "noop": False,
                    "exit_code": 1,
                    "queue_filter": qfilter,
                    "compile_only": False,
                    "dry_run": False,
                    "headless": eff_headless,
                    "lock_path": str(lock_path),
                    "compile_sweep": None,
                    "compile_error": None,
                    "demand": demand,
                    "launched_queues": list(launched_queues_seq),
                    "colab_sessions_launched": sessions_launched_total,
                    "workers": worker_results,
                    "preflight_error": {"code": str(err_code), "message": str(exc)},
                    "archived_count": 0,
                    "started_at": started_at,
                    "finished_at": _utc_now_iso(),
                    "elapsed_sec": round(time.perf_counter() - t0, 4),
                    "message": f"Colab preflight failed ({err_code}): {exc}",
                }
                pf_receipt["receipt_path"] = _persist_run_receipt(log_dir, pf_receipt)
                return pf_receipt

        def _stage_one(qk: str, q_info: Mapping[str, Any], *, gpu_sid: Optional[str] = None) -> Dict[str, Any]:
            preload_turbo = _queue_requires_turbo_preload(qk, q_info)
            st = stage_batch_colab_notebook(
                ch_store,
                qk,
                preload_turbo_lora=preload_turbo,
                lease_ttl_sec=int(settings["lease_ttl_sec"]),
                heartbeat_interval_sec=int(settings["heartbeat_interval_sec"]),
                session_soft_limit_sec=int(settings["session_soft_limit_sec"]),
                nvme_min_free_gb=float(settings["nvme_min_free_gb"]),
                config=eff_cfg,
                repo_dir=repo_dir,
                env=eff_env,
            )
            if gpu_sid:
                st["gpu_lock_session_id"] = gpu_sid
            return st

        def _execute_staged(qk: str, st_obj: Dict[str, Any], *, run_suffix: str = "") -> Dict[str, Any]:
            r_id = f"{orch_run_id}_{qk}{run_suffix}"
            cancel_ev = threading.Event()
            return dict(
                runner_fn(
                    r_id,
                    cancel_ev,
                    st_obj,
                    headless=eff_headless,
                    repo_dir=repo_dir,
                    max_runtime_sec=max_runtime_sec,
                    keepalive_interval_sec=keepalive_sec,
                )
            )

        if auto_continue:
            # Continuous multi-session Auto-Continue draining loop under held POSIX flock:
            # Releases Plane 4 BEFORE 30-60s cooldown and re-verifies + re-acquires Plane 4
            # AFTER cooldown before staging Session N+1!
            cur_targets = list(targets)
            sleeper = sleep_fn if callable(sleep_fn) else time.sleep
            session_num = 0
            while cur_targets:
                session_num += 1
                target_qk, target_q_info = _select_next_fifo_target(cur_targets)
                try:
                    gpu_sid = _acquire_orch_gpu_lock(
                        target_qk,
                        _notebook_name_for_queue(target_qk),
                        suffix=f"_s{session_num}",
                    )
                except ColabGPUBusyError as busy_exc:
                    return _persist_gpu_busy_receipt(busy_exc)

                pf_fail = _ensure_preflight_under_lock(gpu_sid)
                if pf_fail is not None:
                    return pf_fail

                before_snap = snapshot_queue_progress(gcs, target_qk, queue_scope=queue_scope)
                try:
                    st_obj = _stage_one(target_qk, target_q_info, gpu_sid=gpu_sid)
                except Exception:
                    _release_orch_gpu_lock(gpu_sid, pre_boot_abort=True, reason="staging_failed")
                    raise
                staged_by_kind[target_qk] = st_obj

                _write_sessions_ledger(
                    sessions_path,
                    [
                        {
                            "queue_kind": target_qk,
                            "worker_id": st_obj["worker_id"],
                            "notebook_name": st_obj["notebook_name"],
                            "session_number": session_num,
                            "auto_continue": True,
                            "started_at": _utc_now_iso(),
                        }
                    ],
                )
                try:
                    w_res = _execute_staged(target_qk, st_obj, run_suffix=f"_s{session_num}")
                except Exception as worker_exc:
                    w_res = {
                        "ok": False,
                        "queue_kind": target_qk,
                        "state": "failed",
                        "error_code": str(getattr(worker_exc, "code", None) or "COLAB_WORKER_EXCEPTION"),
                        "error": str(worker_exc),
                        "receipt": None,
                    }

                w_ok = bool(w_res.get("ok"))
                w_receipt = w_res.get("receipt") if isinstance(w_res.get("receipt"), Mapping) else None
                term_ok = bool(isinstance(w_receipt, Mapping) and w_receipt.get("unassign_invoked") is True)
                pre_abort = bool(w_res.get("pre_boot_abort", False))
                # Release Plane 4 BEFORE cooldown / next session!
                _release_orch_gpu_lock(
                    gpu_sid,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason=f"auto_continue_s{session_num}_done",
                )

                sessions_launched_total += 1
                launched_queues_seq.append(target_qk)
                worker_results[target_qk] = w_res

                if (not w_ok) or (w_receipt is None):
                    try:
                        reclaim_jobs_for_dead_worker(
                            gcs,
                            str(st_obj.get("worker_id") or ""),
                            queue_kind=target_qk,
                            queue_scope=queue_scope,
                        )
                    except Exception:
                        pass

                try:
                    stale_reclaim_summary = reclaim_or_fail_expired_leases(gcs, queue_scope=queue_scope)
                except Exception:
                    pass

                after_snap = snapshot_queue_progress(gcs, target_qk, queue_scope=queue_scope)
                demand = inspect_queues_demand(gcs, queue_scope=queue_scope)
                delta = compute_progress_delta(before_snap, after_snap, receipt=w_receipt)
                ac_cumulative_eps += int(delta["episodes_completed_delta"])
                ac_cumulative_clips += int(delta["clip_checkpoints_advanced_delta"])

                rounds_history.append(
                    {
                        "round": session_num,
                        "session_number": session_num,
                        "queue_kind": target_qk,
                        "worker_id": st_obj["worker_id"],
                        "ok": w_ok,
                        "made_progress": bool(delta["made_progress"]),
                        "episodes_completed_delta": int(delta["episodes_completed_delta"]),
                        "clip_checkpoints_advanced_delta": int(delta["clip_checkpoints_advanced_delta"]),
                        "result": w_res,
                    }
                )

                next_targets: List[Tuple[str, Mapping[str, Any]]] = []
                for qk in candidate_kinds:
                    q_info = demand.get(qk) if isinstance(demand.get(qk), Mapping) else {}
                    if int(q_info.get("eligible_gpu_count") or 0) > 0:
                        next_targets.append((qk, q_info))

                if not next_targets:
                    if w_ok or delta["made_progress"]:
                        ac_zero_progress_streak = 0
                    ac_supervisor_state = "COMPLETED_EMPTY"
                    break

                if delta["made_progress"]:
                    ac_zero_progress_streak = 0
                else:
                    ac_zero_progress_streak += 1
                    err_code = str(w_res.get("error_code") or "").strip() or "ZERO_PROGRESS_SESSION"
                    stop_r = (
                        str(w_receipt.get("stop_reason") or "").strip()
                        if isinstance(w_receipt, Mapping)
                        else str(w_res.get("stop_reason") or "").strip()
                    )
                    err_msg = (
                        str(w_res.get("error") or "").strip()
                        or f"Session #{session_num} exited with 0 episodes completed and 0 clip checkpoints advanced."
                    )
                    ac_last_failures = (
                        ac_last_failures
                        + [
                            {
                                "session_number": session_num,
                                "queue_kind": target_qk,
                                "worker_id": str(st_obj.get("worker_id") or ""),
                                "error_code": err_code,
                                "error": err_msg[:400],
                                "stop_reason": stop_r,
                                "finished_at": _utc_now_iso(),
                            }
                        ]
                    )[-3:]
                    if ac_zero_progress_streak >= eff_max_zero:
                        ac_circuit_open = True
                        ac_supervisor_state = "HALTED_CIRCUIT_OPEN"
                        causes_str = "; ".join(
                            f"Session #{f['session_number']} ({f['error_code']}): {f['error']}"
                            for f in ac_last_failures
                        )
                        ac_circuit_reason = (
                            f"{BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE}: Halted after {ac_zero_progress_streak} "
                            f"consecutive zero-progress sessions — {causes_str}"
                        )
                        break

                sleeper(eff_cooldown_sec)

                # Post-cooldown demand check (0 wasted boots if queue emptied during cooldown)
                try:
                    reclaim_or_fail_expired_leases(gcs, queue_scope=queue_scope)
                except Exception:
                    pass
                demand = inspect_queues_demand(gcs, queue_scope=queue_scope)
                cur_targets = []
                for qk in candidate_kinds:
                    q_info = demand.get(qk) if isinstance(demand.get(qk), Mapping) else {}
                    if int(q_info.get("eligible_gpu_count") or 0) > 0:
                        cur_targets.append((qk, q_info))
                if not cur_targets:
                    ac_supervisor_state = "COMPLETED_EMPTY"
                    break
        elif recheck_after_exit:
            # Single-session on-demand / safety-check drain loop with post-exit re-check
            cur_targets = list(targets)
            max_rounds = max(1, int(max_recheck_rounds))
            for round_idx in range(max_rounds):
                if not cur_targets:
                    break
                target_qk, target_q_info = _select_next_fifo_target(cur_targets)
                pre_sig = frozenset(tuple(x) for x in (target_q_info.get("eligible_signatures") or []))
                try:
                    gpu_sid = _acquire_orch_gpu_lock(
                        target_qk,
                        _notebook_name_for_queue(target_qk),
                        suffix=f"_r{round_idx + 1}",
                    )
                except ColabGPUBusyError as busy_exc:
                    return _persist_gpu_busy_receipt(busy_exc)

                pf_fail = _ensure_preflight_under_lock(gpu_sid)
                if pf_fail is not None:
                    return pf_fail

                try:
                    st_obj = _stage_one(target_qk, target_q_info, gpu_sid=gpu_sid)
                except Exception:
                    _release_orch_gpu_lock(gpu_sid, pre_boot_abort=True, reason="staging_failed")
                    raise
                staged_by_kind[target_qk] = st_obj

                _write_sessions_ledger(
                    sessions_path,
                    [
                        {
                            "queue_kind": target_qk,
                            "worker_id": st_obj["worker_id"],
                            "notebook_name": st_obj["notebook_name"],
                            "round": round_idx + 1,
                            "started_at": _utc_now_iso(),
                        }
                    ],
                )
                try:
                    w_res = _execute_staged(target_qk, st_obj, run_suffix=f"_r{round_idx + 1}")
                except Exception:
                    _release_orch_gpu_lock(gpu_sid, pre_boot_abort=False, terminal_verified=False, reason="worker_exception")
                    raise
                w_receipt = w_res.get("receipt") if isinstance(w_res.get("receipt"), Mapping) else None
                term_ok = bool(isinstance(w_receipt, Mapping) and w_receipt.get("unassign_invoked") is True)
                pre_abort = bool(w_res.get("pre_boot_abort", False))
                _release_orch_gpu_lock(
                    gpu_sid,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason=f"recheck_r{round_idx + 1}_done",
                )

                sessions_launched_total += 1
                launched_queues_seq.append(target_qk)
                worker_results[target_qk] = w_res
                rounds_history.append(
                    {
                        "round": round_idx + 1,
                        "queue_kind": target_qk,
                        "worker_id": st_obj["worker_id"],
                        "ok": bool(w_res.get("ok")),
                        "result": w_res,
                    }
                )
                if not w_res.get("ok"):
                    break

                demand = inspect_queues_demand(gcs, queue_scope=queue_scope)
                post_stale = int((demand.get("episodes") or {}).get("stale_reclaimable_count") or 0) + int(
                    (demand.get("swap") or {}).get("stale_reclaimable_count") or 0
                )
                if post_stale > 0:
                    stale_reclaim_summary = reclaim_or_fail_expired_leases(gcs, queue_scope=queue_scope)
                    demand = inspect_queues_demand(gcs, queue_scope=queue_scope)

                next_targets: List[Tuple[str, Mapping[str, Any]]] = []
                for qk in candidate_kinds:
                    q_info = demand.get(qk) if isinstance(demand.get(qk), Mapping) else {}
                    if int(q_info.get("eligible_gpu_count") or 0) > 0:
                        next_targets.append((qk, q_info))
                if not next_targets:
                    break

                next_qk, next_q_info = _select_next_fifo_target(next_targets)
                post_sig = frozenset(tuple(x) for x in (next_q_info.get("eligible_signatures") or []))
                if next_qk == target_qk and pre_sig and post_sig == pre_sig:
                    break
                cur_targets = next_targets
        else:
            # Strict 1-GPU Exclusivity (`max_concurrent_sessions = 1`): drain waiting queues strictly sequentially FIFO
            remaining = list(targets)
            ordered_targets: List[Tuple[str, Mapping[str, Any]]] = []
            while remaining:
                nxt = _select_next_fifo_target(remaining)
                ordered_targets.append(nxt)
                remaining.remove(nxt)

            for seq_idx, (qk, q_info) in enumerate(ordered_targets, start=1):
                try:
                    gpu_sid = _acquire_orch_gpu_lock(
                        qk,
                        _notebook_name_for_queue(qk),
                        suffix=f"_q{seq_idx}",
                    )
                except ColabGPUBusyError as busy_exc:
                    return _persist_gpu_busy_receipt(busy_exc)

                pf_fail = _ensure_preflight_under_lock(gpu_sid)
                if pf_fail is not None:
                    return pf_fail

                try:
                    st_obj = _stage_one(qk, q_info, gpu_sid=gpu_sid)
                except Exception:
                    _release_orch_gpu_lock(gpu_sid, pre_boot_abort=True, reason="staging_failed")
                    raise
                staged_by_kind[qk] = st_obj

                _write_sessions_ledger(
                    sessions_path,
                    [
                        {
                            "queue_kind": qk,
                            "worker_id": st_obj["worker_id"],
                            "notebook_name": st_obj["notebook_name"],
                            "started_at": _utc_now_iso(),
                        }
                    ],
                )
                try:
                    w_res = _execute_staged(qk, st_obj)
                except Exception:
                    _release_orch_gpu_lock(gpu_sid, pre_boot_abort=False, terminal_verified=False, reason="worker_exception")
                    raise
                w_receipt = w_res.get("receipt") if isinstance(w_res.get("receipt"), Mapping) else None
                term_ok = bool(isinstance(w_receipt, Mapping) and w_receipt.get("unassign_invoked") is True)
                pre_abort = bool(w_res.get("pre_boot_abort", False))
                _release_orch_gpu_lock(
                    gpu_sid,
                    pre_boot_abort=pre_abort,
                    terminal_verified=term_ok,
                    reason=f"sequential_{qk}_done",
                )

                worker_results[qk] = w_res
                launched_queues_seq.append(qk)
                sessions_launched_total += 1

        archived_count = 0
        try:
            archived_count = int(
                archive_expired_terminal_jobs(
                    gcs,
                    older_than_hours=float(settings["archive_completed_after_hours"]),
                    queue_scope=queue_scope,
                )
            )
        except Exception:
            archived_count = 0

        if auto_continue:
            if ac_circuit_open:
                overall_ok = False
                status_str = "HALTED_CIRCUIT_OPEN"
                exit_code = 1
                final_msg = ac_circuit_reason or BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE
            else:
                overall_ok = True
                status_str = "COMPLETED"
                exit_code = 0
                final_msg = (
                    f"Auto-Continue batch run drained backlog ({status_str}) across {sessions_launched_total} "
                    f"session(s) ({ac_cumulative_eps} episode(s), {ac_cumulative_clips} clip checkpoint(s)) "
                    f"in {round(time.perf_counter() - t0, 1)}s."
                )
        else:
            workers_ok = (
                all(bool(r.get("ok")) for r in rounds_history)
                if rounds_history
                else all(bool(w.get("ok")) for w in worker_results.values())
            )
            overall_ok = workers_ok
            status_str = "COMPLETED" if overall_ok else "WORKER_ERROR"
            exit_code = 0 if overall_ok else 1
            final_msg = (
                f"Batch run finished ({status_str}) across {launched_queues_seq} in {round(time.perf_counter() - t0, 1)}s."
            )

        final_receipt: Dict[str, Any] = {
            "ok": overall_ok,
            "orchestrator_run_id": orch_run_id,
            "status": status_str,
            "supervisor_state": ac_supervisor_state or ("COMPLETED_EMPTY" if overall_ok else status_str),
            "auto_continue": bool(auto_continue),
            "cooldown_sec": eff_cooldown_sec,
            "circuit_open": bool(ac_circuit_open),
            "circuit_breaker_open": bool(ac_circuit_open),
            "error_code": (BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE if ac_circuit_open else None),
            "circuit_reason": ac_circuit_reason,
            "consecutive_zero_progress": ac_zero_progress_streak,
            "last_failures": list(ac_last_failures),
            "last_failure_causes": list(ac_last_failures),
            "episodes_completed_this_run": ac_cumulative_eps,
            "clips_rendered_this_run": ac_cumulative_clips,
            "noop": False,
            "exit_code": exit_code,
            "queue_filter": qfilter,
            "queue_scope": queue_scope,
            "compile_only": False,
            "dry_run": False,
            "headless": eff_headless,
            "execution_plan": execution_plan,
            "max_concurrent_sessions": max_sessions,
            "lock_path": str(lock_path),
            "compile_sweep": None,
            "compile_error": None,
            "stale_reclaim": stale_reclaim_summary,
            "demand": demand,
            "launched_queues": launched_queues_seq,
            "colab_sessions_launched": sessions_launched_total,
            "rounds": rounds_history,
            "staged_notebooks": {
                qk: {
                    "worker_id": st["worker_id"],
                    "notebook_name": st["notebook_name"],
                    "preload_turbo_lora": st["preload_turbo_lora"],
                    "gcs_notebook_uri": st["gcs_notebook_uri"],
                }
                for qk, st in staged_by_kind.items()
            },
            "workers": worker_results,
            "archived_count": archived_count,
            "started_at": started_at,
            "finished_at": _utc_now_iso(),
            "elapsed_sec": round(time.perf_counter() - t0, 4),
            "message": final_msg,
        }
        final_receipt["receipt_path"] = _persist_run_receipt(log_dir, final_receipt)
        return final_receipt

    finally:
        if sessions_written:
            try:
                _write_sessions_ledger(sessions_path, [])
            except Exception:
                pass
        release_orchestrator_lock(lock_fd)


def get_batch_orchestrator_status(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    store: Optional[Any] = None,
) -> Dict[str, Any]:
    """Returns live `<= 3 s` GCS FIFO queue demand, top jobs, lock state, and last run receipt."""
    from platodoom.batch_queue import inspect_queues_demand, list_batch_queue_jobs

    eff_env = dict(env) if env is not None else dict(os.environ)
    settings = resolve_batch_orchestrator_config(config=config, env=eff_env)
    eff_cfg = config if isinstance(config, Mapping) else settings["effective_config"]
    locked, holder = is_orchestrator_locked(settings["cron_lock_path"])
    last_receipt = get_last_orchestrator_receipt(log_dir=settings["cron_log_dir"], config=eff_cfg, env=eff_env)

    ch_store = _build_channel_store(store=store, config=eff_cfg, env=eff_env)
    gcs = ch_store._gcs()
    bucket = gcs.bucket
    if not bucket:
        return {
            "ok": True,
            "gcs_configured": False,
            "gcs_bucket": None,
            "orchestrator_locked": locked,
            "lock_holder": holder,
            "demand": None,
            "queues": {"episodes": [], "swap": []},
            "last_run": last_receipt,
        }

    demand = inspect_queues_demand(gcs)
    listing = list_batch_queue_jobs(gcs, include_completed=True, limit=50)
    return {
        "ok": True,
        "gcs_configured": True,
        "gcs_bucket": bucket,
        "orchestrator_locked": locked,
        "lock_holder": holder,
        "demand": demand,
        "counts": listing.get("counts"),
        "queues": {
            "episodes": listing.get("episodes") or [],
            "swap": listing.get("swap") or [],
        },
        "last_run": last_receipt,
    }


def _format_human_status(status: Mapping[str, Any]) -> str:
    lines = ["PLATODOOM // FILMS — FIFO Batch Queue & Orchestrator Status"]
    if not status.get("gcs_configured"):
        lines.append("  GCS Bucket: <not configured>")
        return "\n".join(lines)
    lines.append(f"  GCS Bucket: gs://{status.get('gcs_bucket')}")
    lines.append(
        f"  Orchestrator Lock: {'ACTIVE (' + json.dumps(status.get('lock_holder')) + ')' if status.get('orchestrator_locked') else 'idle'}"
    )
    demand = status.get("demand") or {}
    for qk, label in (("episodes", "Episodes Queue"), ("swap", "Character Swap Queue")):
        qd = demand.get(qk) or {}
        lines.append(
            f"  {label}: eligible_gpu={qd.get('eligible_gpu_count', 0)} "
            f"(queued={qd.get('queued_count', 0)}, stale_reclaim={qd.get('stale_reclaimable_count', 0)}, "
            f"active={qd.get('active_leased_count', 0)}, pending_compile={qd.get('pending_compile_count', 0)}, "
            f"failed={qd.get('failed_count', 0)})"
        )
    last_run = status.get("last_run")
    if isinstance(last_run, Mapping):
        lines.append(
            f"  Last Run: {last_run.get('status')} at {last_run.get('finished_at')} — {last_run.get('message')}"
        )
    return "\n".join(lines)


def build_batch_cli_parser(prog: str = "platodoom batch") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog,
        description="PLATODOOM // FILMS Automated FIFO Batch Queue & SSH Server Mac Orchestrator",
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="status",
        choices=("run", "compile", "status"),
        help="Batch command: 'run' (compile sweep + conditional Colab drain), 'compile' (Gemini sweep only), or 'status'",
    )
    parser.add_argument(
        "--queue",
        dest="queue",
        default="all",
        choices=("all", "episodes", "swap"),
        help="Target FIFO queue filter (default: all)",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--headless", dest="headless", action="store_true", default=None, help="Run Chromium/Brave headlessly")
    mode_group.add_argument("--headed", dest="headless", action="store_false", help="Run Chromium/Brave with visible window")
    parser.add_argument("--dry-run", action="store_true", help="Inspect queues and compute execution plan without booting Colab")
    parser.add_argument(
        "--auto-continue",
        action="store_true",
        help="Automatically continue launching bounded Colab batch sessions until backlog is empty (3-strike circuit breaker)",
    )
    parser.add_argument(
        "--cooldown-sec",
        type=float,
        default=None,
        help="Inter-session cooldown in seconds for --auto-continue (strictly bounded 30-60s, default: 45s)",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")
    return parser


def run_batch_cli(
    argv: Optional[List[str]] = None,
    *,
    prog: str = "platodoom batch",
    env: Optional[Mapping[str, str]] = None,
) -> int:
    parser = build_batch_cli_parser(prog=prog)
    args = parser.parse_args(list(argv or []))

    if args.cooldown_sec is not None and not (
        MIN_AUTOCONTINUE_COOLDOWN_SEC <= float(args.cooldown_sec) <= MAX_AUTOCONTINUE_COOLDOWN_SEC
    ):
        parser.error(
            f"--cooldown-sec must be between {MIN_AUTOCONTINUE_COOLDOWN_SEC:.0f} and "
            f"{MAX_AUTOCONTINUE_COOLDOWN_SEC:.0f} seconds; got {args.cooldown_sec}."
        )

    if args.action == "status":
        st = get_batch_orchestrator_status(env=env)
        if args.json:
            print(json.dumps(st, indent=2, ensure_ascii=False))
        else:
            print(_format_human_status(st))
        return 0

    res = run_batch_orchestrator_tick(
        queue_filter=args.queue,
        compile_only=(args.action == "compile"),
        dry_run=bool(args.dry_run),
        headless=args.headless,
        env=env,
        auto_continue=bool(args.auto_continue),
        cooldown_sec=args.cooldown_sec,
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[platodoom batch] {res.get('status')}: {res.get('message')} ({res.get('elapsed_sec')}s)")
    return int(res.get("exit_code") or 0)
