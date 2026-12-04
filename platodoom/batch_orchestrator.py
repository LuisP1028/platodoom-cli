"""
SSH Server Mac Cron Orchestrator & CLI Engine for PLATODOOM // FILMS Batch Rendering.

Implements the deterministic 4-stage off-GPU control plane (`functional_specification_004.md` §3.2):
  1. Overlap Guard: Non-blocking POSIX `fcntl.flock` mutual exclusion so overlapping cron ticks
     never spawn duplicate Colab sessions for the same queue.
  2. Gemini Prompt Compile Sweep: Compiles stranded `PENDING_COMPILE` website submissions into
     validated `QUEUED` manifests on the SSH Server Mac (zero `agy` CLI, zero `craft-lookup`).
     Fatal Gemini auth/billing errors (`401`/`402`/`403`) fail fast without blocking already-`QUEUED`
     jobs from rendering on Google Colab Pro+.
  3. Smart Conditional Queue Pre-Check (`<= 3 s`): Inspects `queue/episodes/` and `queue/swap/`
     via GCS covering metadata (`0` `get_json` calls, `0` GPU units when empty).
  4. Conditional Colab Pro+ Execution: Launches ONLY the `{FIFO Batch Notebook}`(s) with waiting
     jobs within `colab.max_concurrent_sessions` (concurrently with isolated browser profiles
     when `>= 2`, sequentially when `1`), records `0o600` run receipts, and guarantees clean
     WebDriver teardown.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import errno
import fcntl
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from platodoom.config import atomic_write_json, resolve_platodoom_config

MAX_ORCHESTRATOR_JSONL_BYTES: int = 10 * 1024 * 1024
MAX_ORCHESTRATOR_JSONL_ROTATIONS: int = 5

DEFAULT_BATCH_ORCHESTRATOR_SETTINGS: Dict[str, Any] = {
    "lease_ttl_sec": 900,
    "heartbeat_interval_sec": 60,
    "max_transient_retries": 2,
    "session_soft_limit_sec": 36000,
    "nvme_min_free_gb": 15.0,
    "compile_timeout_sec": 45.0,
    "gemini_compiler_model": "gemini-2.5-flash",
    "archive_completed_after_hours": 48.0,
    "cron_headless": True,
    "cron_lock_path": "~/.platodoom/locks/batch_orchestrator.lock",
    "cron_log_dir": "~/.platodoom/logs/batch_runs",
    "max_concurrent_sessions": 3,
    "keepalive_interval_sec": 20.0,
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
        "compile_timeout_sec": min(
            45.0,
            _float_val(
                "PLATODOOM_BATCH_COMPILE_TIMEOUT_SEC",
                batch_cfg.get("compile_timeout_sec", 45.0),
                45.0,
                minimum=1.0,
            ),
        ),
        "gemini_compiler_model": str(
            eff_env.get("PLATODOOM_GEMINI_COMPILER_MODEL")
            or batch_cfg.get("gemini_compiler_model")
            or "gemini-2.5-flash"
        ).strip(),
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
        "max_concurrent_sessions": _int_val(
            "PLATODOOM_COLAB_MAX_SESSIONS",
            colab_cfg.get("max_concurrent_sessions", 3),
            3,
            minimum=1,
        ),
        "keepalive_interval_sec": _float_val(
            "PLATODOOM_COLAB_KEEPALIVE_SEC",
            colab_cfg.get("keepalive_interval_sec", 20.0),
            20.0,
            minimum=5.0,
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

    gcs = FilmsGCSStore(config=dict(config) if isinstance(config, Mapping) else None, env=env)
    return ChannelGCSStore(gcs_store=gcs, env=env)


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
) -> Dict[str, Any]:
    """
    Executes a single deterministic SSH Server Mac batch orchestrator tick:
      Step 1: Non-blocking `fcntl.flock` overlap guard.
      Step 2: Gemini API `PENDING_COMPILE -> QUEUED` sweep (isolated so 401/402/403 never stalls `QUEUED` GPU jobs).
      Step 3: `<= 3 s` GCS covering-metadata demand pre-check (`0` browser/GPU launches when empty).
      Step 4: Conditional Colab Pro+ execution within `colab.max_concurrent_sessions`.
    """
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
    eff_cfg = config if isinstance(config, Mapping) else settings["effective_config"]
    eff_headless = bool(settings["cron_headless"] if headless is None else headless)
    lock_path = Path(settings["cron_lock_path"])
    log_dir = Path(settings["cron_log_dir"])
    sessions_path = Path(settings["cron_sessions_path"])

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
            "compile_only": bool(compile_only),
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

        # Step 2: Gemini Prompt Compile Sweep (`PENDING_COMPILE -> QUEUED`)
        compile_sweep: Optional[Dict[str, Any]] = None
        compile_error: Optional[Dict[str, Any]] = None

        try:
            if compile_sweep_fn is not None:
                compile_sweep = dict(
                    compile_sweep_fn(
                        ch_store,
                        lock_dir=lock_path.parent,
                        timeout_per_job_sec=float(settings["compile_timeout_sec"]),
                        config=eff_cfg,
                        env=eff_env,
                    )
                )
            else:
                from platodoom.gemini_compiler import sweep_pending_compile_jobs

                compile_sweep = dict(
                    sweep_pending_compile_jobs(
                        ch_store,
                        lock_dir=lock_path.parent,
                        timeout_per_job_sec=float(settings["compile_timeout_sec"]),
                        config=eff_cfg,
                        env=eff_env,
                    )
                )
            if isinstance(compile_sweep.get("fatal_gemini_error"), Mapping):
                compile_error = dict(compile_sweep["fatal_gemini_error"])
        except Exception as exc:
            err_code = getattr(exc, "code", None) or getattr(exc, "error_code", None) or type(exc).__name__
            status_code = getattr(exc, "status_code", None)
            compile_error = {
                "code": str(err_code),
                "status_code": status_code,
                "message": str(exc),
            }
            compile_sweep = {
                "ok": False,
                "compiled_count": 0,
                "failed_count": 0,
                "fatal_gemini_error": compile_error,
            }

        if compile_only:
            ok_compile = compile_error is None and bool((compile_sweep or {}).get("ok", True))
            comp_receipt: Dict[str, Any] = {
                "ok": ok_compile,
                "orchestrator_run_id": orch_run_id,
                "status": "COMPILE_ONLY_COMPLETED" if ok_compile else "COMPILE_SWEEP_ERROR",
                "noop": False,
                "exit_code": 0 if ok_compile else 2,
                "queue_filter": qfilter,
                "compile_only": True,
                "dry_run": bool(dry_run),
                "headless": eff_headless,
                "lock_path": str(lock_path),
                "compile_sweep": compile_sweep,
                "compile_error": compile_error,
                "demand": None,
                "launched_queues": [],
                "colab_sessions_launched": 0,
                "workers": {},
                "archived_count": 0,
                "started_at": started_at,
                "finished_at": _utc_now_iso(),
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "message": (
                    f"Compiled {(compile_sweep or {}).get('compiled_count', 0)} website submission(s)."
                    if ok_compile
                    else f"Gemini compile sweep failed fast: {(compile_error or {}).get('message', 'error')}"
                ),
            }
            comp_receipt["receipt_path"] = _persist_run_receipt(log_dir, comp_receipt)
            return comp_receipt

        # Step 3: Smart Conditional Queue Pre-Check (`<= 3 s`)
        from platodoom.batch_queue import archive_expired_terminal_jobs, inspect_queues_demand
        from platodoom.films_colab import (
            _preflight_autorun_environment,
            _queue_requires_turbo_preload,
            run_selenium_colab_batch_worker,
            stage_batch_colab_notebook,
        )

        demand = inspect_queues_demand(gcs)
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
                        )
                    )
                except Exception:
                    archived_count = 0

            empty_msg = (
                "Both batch queues are empty — no Colab GPU launched"
                if qfilter == "all"
                else f"Batch queue '{qfilter}' is empty — no Colab GPU launched"
            )
            if compile_error is not None:
                empty_msg = f"{empty_msg} (compile_error: {compile_error.get('code')}: {compile_error.get('message')})"

            noop_receipt: Dict[str, Any] = {
                "ok": compile_error is None,
                "orchestrator_run_id": orch_run_id,
                "status": "NOOP_EMPTY_QUEUES" if compile_error is None else "NOOP_EMPTY_QUEUES_WITH_COMPILE_ERROR",
                "noop": True,
                "exit_code": 0 if compile_error is None else 2,
                "queue_filter": qfilter,
                "compile_only": False,
                "dry_run": bool(dry_run),
                "headless": eff_headless,
                "lock_path": str(lock_path),
                "compile_sweep": compile_sweep,
                "compile_error": compile_error,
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

        max_sessions = max(1, int(settings["max_concurrent_sessions"]))
        target_kinds = [qk for qk, _ in targets]
        execution_plan = (
            "parallel" if (len(targets) == 2 and max_sessions >= 2) else ("sequential" if len(targets) == 2 else "single")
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
                "compile_sweep": compile_sweep,
                "compile_error": compile_error,
                "demand": demand,
                "launched_queues": target_kinds,
                "colab_sessions_launched": 0,
                "workers": {},
                "archived_count": 0,
                "started_at": started_at,
                "finished_at": _utc_now_iso(),
                "elapsed_sec": round(time.perf_counter() - t0, 4),
                "message": f"Dry-run verified GPU demand for {target_kinds} (plan={execution_plan}).",
            }
            dry_receipt["receipt_path"] = _persist_run_receipt(log_dir, dry_receipt)
            return dry_receipt

        # Step 4: Conditional Colab Pro+ Execution within `colab.max_concurrent_sessions`
        if batch_worker_fn is None:
            try:
                _preflight_autorun_environment()
            except Exception as exc:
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
                    "compile_sweep": compile_sweep,
                    "compile_error": compile_error,
                    "demand": demand,
                    "launched_queues": [],
                    "colab_sessions_launched": 0,
                    "workers": {},
                    "preflight_error": {"code": str(err_code), "message": str(exc)},
                    "archived_count": 0,
                    "started_at": started_at,
                    "finished_at": _utc_now_iso(),
                    "elapsed_sec": round(time.perf_counter() - t0, 4),
                    "message": f"Colab preflight failed ({err_code}): {exc}",
                }
                pf_receipt["receipt_path"] = _persist_run_receipt(log_dir, pf_receipt)
                return pf_receipt

        staged_by_kind: Dict[str, Dict[str, Any]] = {}
        for qk, q_info in targets:
            preload_turbo = _queue_requires_turbo_preload(qk, q_info)
            staged_by_kind[qk] = stage_batch_colab_notebook(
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

        runner_fn = batch_worker_fn if batch_worker_fn is not None else run_selenium_colab_batch_worker
        max_runtime_sec = float(settings["session_soft_limit_sec"]) + 3600.0
        keepalive_sec = float(settings["keepalive_interval_sec"])

        def _execute_one_queue(qk: str) -> Dict[str, Any]:
            st_obj = staged_by_kind[qk]
            r_id = f"{orch_run_id}_{qk}"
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

        worker_results: Dict[str, Dict[str, Any]] = {}
        sessions_written = True

        if len(targets) == 2 and max_sessions >= 2:
            _write_sessions_ledger(
                sessions_path,
                [
                    {
                        "queue_kind": qk,
                        "worker_id": staged_by_kind[qk]["worker_id"],
                        "notebook_name": staged_by_kind[qk]["notebook_name"],
                        "started_at": _utc_now_iso(),
                    }
                    for qk in target_kinds
                ],
            )
            with ThreadPoolExecutor(max_workers=2, thread_name_prefix="platodoom-orch") as pool:
                fut_map = {qk: pool.submit(_execute_one_queue, qk) for qk in target_kinds}
                for qk, fut in fut_map.items():
                    worker_results[qk] = fut.result()
        else:
            for qk in target_kinds:
                _write_sessions_ledger(
                    sessions_path,
                    [
                        {
                            "queue_kind": qk,
                            "worker_id": staged_by_kind[qk]["worker_id"],
                            "notebook_name": staged_by_kind[qk]["notebook_name"],
                            "started_at": _utc_now_iso(),
                        }
                    ],
                )
                worker_results[qk] = _execute_one_queue(qk)

        archived_count = 0
        try:
            archived_count = int(
                archive_expired_terminal_jobs(
                    gcs,
                    older_than_hours=float(settings["archive_completed_after_hours"]),
                )
            )
        except Exception:
            archived_count = 0

        workers_ok = all(bool(w.get("ok")) for w in worker_results.values())
        overall_ok = workers_ok and (compile_error is None)
        status_str = (
            "COMPLETED"
            if overall_ok
            else ("COMPLETED_WITH_COMPILE_ERROR" if workers_ok else "WORKER_ERROR")
        )
        exit_code = 0 if overall_ok else (2 if workers_ok else 1)

        final_receipt: Dict[str, Any] = {
            "ok": overall_ok,
            "orchestrator_run_id": orch_run_id,
            "status": status_str,
            "noop": False,
            "exit_code": exit_code,
            "queue_filter": qfilter,
            "compile_only": False,
            "dry_run": False,
            "headless": eff_headless,
            "execution_plan": execution_plan,
            "max_concurrent_sessions": max_sessions,
            "lock_path": str(lock_path),
            "compile_sweep": compile_sweep,
            "compile_error": compile_error,
            "demand": demand,
            "launched_queues": target_kinds,
            "colab_sessions_launched": len(worker_results),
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
            "message": (
                f"Batch run finished ({status_str}) across {target_kinds} in {round(time.perf_counter() - t0, 1)}s."
            ),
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
    )
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[platodoom batch] {res.get('status')}: {res.get('message')} ({res.get('elapsed_sec')}s)")
    return int(res.get("exit_code") or 0)
