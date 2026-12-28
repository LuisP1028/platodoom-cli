"""Cross-process locking, exclusive PID lock, atomic `afk-state.json`, and PGID ledger.

Every file persisted under `~/.platodoom/afk/state/` is written atomically with `0o600`
permissions under a single-file two-tier mutex (`threading.RLock` + POSIX `fcntl.flock`).
Nested cross-process locks across two state files are strictly avoided.
"""

from __future__ import annotations

import datetime as _dt
import fcntl
import hashlib
import json
import os
import re
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence, Tuple

from platodoom.afk.paths import resolve_afk_paths
from platodoom.leases import is_pid_alive
from platodoom.rsi.fs_utils import ensure_dir_cached, read_json_safe, write_atomic_json

MAX_FLAKE_LOG_ENTRIES = 200
MAX_VISITED_FINGERPRINTS = 32
MAX_SHIPPED_JUDGE_TURNS_PER_REPO = 50
MAX_PRESERVED_WORK_BRANCHES_PER_REPO = 5
MAX_HANDLED_WEBHOOK_DELIVERIES = 1_000
MAX_HANDLED_DEPLOYMENT_IDS_PER_REPO = 200

_RLOCK_REGISTRY_GUARD = threading.Lock()
_PATH_RLOCKS: Dict[str, threading.RLock] = {}

_RUN_ID_RE = re.compile(r"\b20\d{6}T\d{6}-\d{3}-[a-z0-9]{4}\b", re.IGNORECASE)
_ISO_TS_RE = re.compile(r"\b20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\b")
_AFK_WT_RE = re.compile(r"/worktrees/afk/[^\s:'\"]+")
_AFK_RUN_RE = re.compile(r"/\.platodoom/afk/runs/[^\s:'\"]+")
_LEGACY_RUN_RE = re.compile(r"/\.rsi/runs/[^\s:'\"]+")
_PID_RE = re.compile(r"\bpid=\d+\b", re.IGNORECASE)
_WS_RE = re.compile(r"\s+")
_SHA_LIKE_RE = re.compile(r"^[0-9a-f]{7,40}$", re.IGNORECASE)


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso_ms(raw: Any) -> Optional[float]:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return _dt.datetime.fromisoformat(s).timestamp() * 1000.0
    except ValueError:
        return None


def _get_path_rlock(lock_file: Path) -> threading.RLock:
    key = str(lock_file.resolve())
    with _RLOCK_REGISTRY_GUARD:
        lock = _PATH_RLOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _PATH_RLOCKS[key] = lock
        return lock


def _ensure_parent_0700(path: Path) -> None:
    parent = path.parent
    ensure_dir_cached(parent)
    try:
        os.chmod(parent, 0o700)
    except OSError:
        pass


@contextmanager
def with_cross_process_lock(target_path: Path | str) -> Iterator[None]:
    """Acquires per-file `threading.RLock` + sibling `.lock` POSIX `fcntl.flock(LOCK_EX)` (`0o600`)."""
    target = Path(target_path).expanduser().resolve()
    lock_file = target.parent / f".{target.name}.lock"
    rlock = _get_path_rlock(lock_file)
    with rlock:
        _ensure_parent_0700(lock_file)
        fh = open(lock_file, "a+", encoding="utf-8")
        try:
            try:
                os.chmod(lock_file, 0o600)
            except OSError:
                pass
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


class PidLockContentionError(RuntimeError):
    """Fail-fast error raised when another live AFK daemon holds the exclusive `afk.lock`."""

    def __init__(
        self,
        message: str,
        *,
        holder_pid: Optional[int] = None,
        lock_path: Optional[Path] = None,
        holder_meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.holder_pid = holder_pid
        self.lock_path = lock_path
        self.holder_meta = dict(holder_meta or {})


@dataclass
class PidLockHandle:
    lock_path: Path
    pid: int
    pgid: int
    mode: str
    started_at: str
    recovered_stale: bool
    stale_previous_pid: Optional[int]
    _fh: Any
    _released: bool = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        fh = self._fh
        self._fh = None
        if fh is None:
            return
        try:
            fh.seek(0)
            fh.truncate()
            fh.flush()
        except OSError:
            pass
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            fh.close()
        except OSError:
            pass

    def __enter__(self) -> "PidLockHandle":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


def _parse_lock_meta(raw_text: str) -> Dict[str, Any]:
    cleaned = str(raw_text or "").strip()
    if not cleaned:
        return {}
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    if cleaned.isdigit():
        return {"pid": int(cleaned)}
    return {"raw": cleaned[:200]}


def acquire_exclusive_pid_lock(
    lock_path: Optional[Path | str] = None,
    *,
    mode: str = "daemon",
    metadata: Optional[Mapping[str, Any]] = None,
    logger: Any = None,
) -> PidLockHandle:
    """Acquires non-blocking exclusive POSIX `flock` on `afk.lock` (`0o600`) with stale-lock recovery."""
    resolved_lock = Path(lock_path).expanduser().resolve() if lock_path else resolve_afk_paths().afk_lock_path
    _ensure_parent_0700(resolved_lock)

    fh = open(resolved_lock, "a+", encoding="utf-8")
    try:
        os.chmod(resolved_lock, 0o600)
    except OSError:
        pass

    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        try:
            fh.seek(0)
            holder_meta = _parse_lock_meta(fh.read())
        except OSError:
            holder_meta = {}
        finally:
            try:
                fh.close()
            except OSError:
                pass
        raw_pid = holder_meta.get("pid")
        holder_pid = int(raw_pid) if isinstance(raw_pid, int) and not isinstance(raw_pid, bool) else None
        pid_desc = f"PID {holder_pid}" if holder_pid is not None else "unknown PID"
        raise PidLockContentionError(
            f"Another PlatoDoom AFK Factory instance already holds {resolved_lock} ({pid_desc}).",
            holder_pid=holder_pid,
            lock_path=resolved_lock,
            holder_meta=holder_meta,
        ) from exc

    # Lock acquired! Check if prior lock contents represent a stale (dead) process.
    recovered_stale = False
    stale_previous_pid: Optional[int] = None
    try:
        fh.seek(0)
        prior_meta = _parse_lock_meta(fh.read())
        prior_pid = prior_meta.get("pid")
        if isinstance(prior_pid, int) and not isinstance(prior_pid, bool) and prior_pid != os.getpid():
            stale_previous_pid = prior_pid
            recovered_stale = True
            if logger is not None and hasattr(logger, "info"):
                logger.info(
                    f"[afk-lock] Recovered stale lock at {resolved_lock} from dead PID {prior_pid}."
                )
    except OSError:
        pass

    my_pid = os.getpid()
    try:
        my_pgid = os.getpgrp()
    except OSError:
        my_pgid = my_pid
    started_at = _utc_now_iso()
    payload: Dict[str, Any] = {
        "pid": my_pid,
        "pgid": my_pgid,
        "mode": str(mode or "daemon"),
        "started_at": started_at,
    }
    if isinstance(metadata, Mapping):
        for k, v in metadata.items():
            if k not in ("pid", "pgid", "started_at"):
                payload[str(k)] = v

    fh.seek(0)
    fh.truncate()
    fh.write(json.dumps(payload, indent=2) + "\n")
    fh.flush()
    try:
        os.fsync(fh.fileno())
    except OSError:
        pass

    return PidLockHandle(
        lock_path=resolved_lock,
        pid=my_pid,
        pgid=my_pgid,
        mode=str(mode or "daemon"),
        started_at=started_at,
        recovered_stale=recovered_stale,
        stale_previous_pid=stale_previous_pid,
        _fh=fh,
    )


def inspect_pid_lock(lock_path: Optional[Path | str] = None) -> Dict[str, Any]:
    """Non-destructively inspects `afk.lock` liveness via non-blocking flock probe + `is_pid_alive`."""
    resolved_lock = Path(lock_path).expanduser().resolve() if lock_path else resolve_afk_paths().afk_lock_path
    if not resolved_lock.is_file():
        return {
            "locked": False,
            "alive": False,
            "stale": False,
            "pid": None,
            "pgid": None,
            "mode": None,
            "started_at": None,
            "lock_path": str(resolved_lock),
        }

    meta: Dict[str, Any] = {}
    flock_held = False
    try:
        with open(resolved_lock, "r+", encoding="utf-8") as fh:
            meta = _parse_lock_meta(fh.read())
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                flock_held = False
            except BlockingIOError:
                flock_held = True
    except OSError:
        try:
            meta = _parse_lock_meta(resolved_lock.read_text(encoding="utf-8"))
        except OSError:
            meta = {}

    raw_pid = meta.get("pid")
    pid = int(raw_pid) if isinstance(raw_pid, int) and not isinstance(raw_pid, bool) else None
    raw_pgid = meta.get("pgid")
    pgid = int(raw_pgid) if isinstance(raw_pgid, int) and not isinstance(raw_pgid, bool) else None
    pid_alive = is_pid_alive(pid) if pid is not None else False
    alive = bool(flock_held or (pid is not None and pid_alive))
    stale = bool((pid is not None) and (not flock_held) and (not pid_alive))

    return {
        "locked": flock_held,
        "alive": alive,
        "stale": stale,
        "pid": pid,
        "pgid": pgid,
        "mode": meta.get("mode") if isinstance(meta.get("mode"), str) else None,
        "started_at": meta.get("started_at") if isinstance(meta.get("started_at"), str) else None,
        "lock_path": str(resolved_lock),
    }


def compute_failure_fingerprint(
    stage: str = "verify",
    error: str = "",
    failing_output: str = "",
    changed_files: Sequence[str] = (),
) -> str:
    """Produces a deterministic 16-hex SHA-256 normalizing volatile run IDs, timestamps, paths, and PIDs."""

    def _norm(raw: Any) -> str:
        s = str(raw or "")
        s = _RUN_ID_RE.sub("<RUN_ID>", s)
        s = _ISO_TS_RE.sub("<TS>", s)
        s = _AFK_WT_RE.sub("/worktrees/afk/<WT>", s)
        s = _AFK_RUN_RE.sub("/.platodoom/afk/runs/<RUN>", s)
        s = _LEGACY_RUN_RE.sub("/.platodoom/afk/runs/<RUN>", s)
        s = _PID_RE.sub("pid=<PID>", s)
        s = _WS_RE.sub(" ", s).strip()
        return s[-600:]

    files = sorted({str(f).strip() for f in (changed_files or ()) if isinstance(f, str) and f.strip()})
    payload = json.dumps(
        {
            "stage": str(stage or "verify").strip().lower(),
            "error": _norm(error),
            "failingOutput": _norm(failing_output),
            "changedFiles": files,
        },
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def default_afk_state() -> Dict[str, Any]:
    return {
        "version": 1,
        "round_robin_index": 0,
        "last_served_at_by_repo": {},
        "task_attempts": {},
        "completed_goals_by_repo": {},
        "completed_specs_by_repo": {},
        "skipped_specs_by_repo": {},
        "processed_queue_hashes_by_repo": {},
        "log_cursors": {},
        "etag_by_endpoint": {},
        "pages_cache_by_repo": {},
        "file_blob_sha_by_repo": {},
        "last_live_url_probe_by_repo": {},
        "handled_workflow_run_ids_by_repo": {},
        "handled_pr_events_by_repo": {},
        "exploratory_qa_last_run_by_repo": {},
        "run_timestamps_by_repo": {},
        "shipped_judge_turns_by_repo": {},
        "preserved_work_by_repo": {},
        "flake_log": [],
        "active_turn": None,
        "factory_paused": False,
        "paused_at": None,
        "paused_by": None,
        "handled_webhook_deliveries": [],
        "webhook_secret_fp_by_repo": {},
        "handled_deployment_status_ids_by_repo": {},
        "last_change_sha_by_repo": {},
        "chore_runs_by_repo": {},
        "tunnel_dns_route": None,
    }


def _dict_or_empty(val: Any) -> Dict[str, Any]:
    return dict(val) if isinstance(val, dict) else {}


def _normalize_afk_state(raw: Any) -> Dict[str, Any]:
    if raw is None:
        return default_afk_state()
    if not isinstance(raw, dict):
        raise ValueError("Corrupt afk-state.json: expected JSON object")
    rr = raw.get("round_robin_index")
    rr_idx = rr if isinstance(rr, int) and not isinstance(rr, bool) and rr >= 0 else 0
    ver = raw.get("version")
    version = ver if isinstance(ver, (int, float)) and not isinstance(ver, bool) else 1
    raw_deliveries = raw.get("handled_webhook_deliveries")
    deliveries = (
        [str(x).strip() for x in raw_deliveries if isinstance(x, str) and x.strip()]
        if isinstance(raw_deliveries, list)
        else []
    )
    return {
        "version": version,
        "round_robin_index": rr_idx,
        "last_served_at_by_repo": _dict_or_empty(raw.get("last_served_at_by_repo")),
        "task_attempts": _dict_or_empty(raw.get("task_attempts")),
        "completed_goals_by_repo": _dict_or_empty(raw.get("completed_goals_by_repo")),
        "completed_specs_by_repo": _dict_or_empty(raw.get("completed_specs_by_repo")),
        "skipped_specs_by_repo": _dict_or_empty(raw.get("skipped_specs_by_repo")),
        "processed_queue_hashes_by_repo": _dict_or_empty(raw.get("processed_queue_hashes_by_repo")),
        "log_cursors": _dict_or_empty(raw.get("log_cursors")),
        "etag_by_endpoint": _dict_or_empty(raw.get("etag_by_endpoint")),
        "pages_cache_by_repo": _dict_or_empty(raw.get("pages_cache_by_repo")),
        "file_blob_sha_by_repo": _dict_or_empty(raw.get("file_blob_sha_by_repo")),
        "last_live_url_probe_by_repo": _dict_or_empty(raw.get("last_live_url_probe_by_repo")),
        "handled_workflow_run_ids_by_repo": _dict_or_empty(raw.get("handled_workflow_run_ids_by_repo")),
        "handled_pr_events_by_repo": _dict_or_empty(raw.get("handled_pr_events_by_repo")),
        "exploratory_qa_last_run_by_repo": _dict_or_empty(raw.get("exploratory_qa_last_run_by_repo")),
        "run_timestamps_by_repo": _dict_or_empty(raw.get("run_timestamps_by_repo")),
        "shipped_judge_turns_by_repo": _dict_or_empty(raw.get("shipped_judge_turns_by_repo")),
        "preserved_work_by_repo": _dict_or_empty(raw.get("preserved_work_by_repo")),
        "flake_log": list(raw["flake_log"]) if isinstance(raw.get("flake_log"), list) else [],
        "active_turn": dict(raw["active_turn"]) if isinstance(raw.get("active_turn"), dict) else None,
        "factory_paused": bool(raw.get("factory_paused")),
        "paused_at": raw.get("paused_at") if isinstance(raw.get("paused_at"), str) else None,
        "paused_by": raw.get("paused_by") if isinstance(raw.get("paused_by"), str) else None,
        "handled_webhook_deliveries": deliveries,
        "webhook_secret_fp_by_repo": _dict_or_empty(raw.get("webhook_secret_fp_by_repo")),
        "handled_deployment_status_ids_by_repo": _dict_or_empty(
            raw.get("handled_deployment_status_ids_by_repo")
        ),
        "last_change_sha_by_repo": _dict_or_empty(raw.get("last_change_sha_by_repo")),
        "chore_runs_by_repo": _dict_or_empty(raw.get("chore_runs_by_repo")),
        "tunnel_dns_route": (
            dict(raw["tunnel_dns_route"]) if isinstance(raw.get("tunnel_dns_route"), dict) else None
        ),
    }


def _compact_afk_state(state: Dict[str, Any], window_hours: Optional[float] = None) -> Dict[str, Any]:
    if len(state["flake_log"]) > MAX_FLAKE_LOG_ENTRIES:
        state["flake_log"] = state["flake_log"][-MAX_FLAKE_LOG_ENTRIES:]

    retention_hours = (
        max(48.0, float(window_hours) * 2.0)
        if isinstance(window_hours, (int, float)) and not isinstance(window_hours, bool) and window_hours > 0
        else 168.0
    )
    cutoff_ms = (_dt.datetime.now(_dt.timezone.utc).timestamp() * 1000.0) - (retention_hours * 3_600_000.0)
    for repo_id, ts_list in list(state["run_timestamps_by_repo"].items()):
        if not isinstance(ts_list, list):
            state["run_timestamps_by_repo"][repo_id] = []
            continue
        state["run_timestamps_by_repo"][repo_id] = [
            ts for ts in ts_list if (ms := _parse_iso_ms(ts)) is not None and ms >= cutoff_ms
        ]

    for repo_id, turns in list(state["shipped_judge_turns_by_repo"].items()):
        if not isinstance(turns, list):
            state["shipped_judge_turns_by_repo"][repo_id] = []
            continue
        if len(turns) > MAX_SHIPPED_JUDGE_TURNS_PER_REPO:
            state["shipped_judge_turns_by_repo"][repo_id] = turns[-MAX_SHIPPED_JUDGE_TURNS_PER_REPO:]

    for repo_id, saved in list(state["preserved_work_by_repo"].items()):
        if not isinstance(saved, list):
            state["preserved_work_by_repo"][repo_id] = []
            continue
        valid_saved = [dict(e) for e in saved if isinstance(e, Mapping)]
        if len(valid_saved) > MAX_PRESERVED_WORK_BRANCHES_PER_REPO:
            valid_saved = valid_saved[-MAX_PRESERVED_WORK_BRANCHES_PER_REPO:]
        state["preserved_work_by_repo"][repo_id] = valid_saved

    if len(state["handled_webhook_deliveries"]) > MAX_HANDLED_WEBHOOK_DELIVERIES:
        state["handled_webhook_deliveries"] = state["handled_webhook_deliveries"][
            -MAX_HANDLED_WEBHOOK_DELIVERIES:
        ]

    for repo_id, dep_ids in list(state["handled_deployment_status_ids_by_repo"].items()):
        if not isinstance(dep_ids, list):
            state["handled_deployment_status_ids_by_repo"][repo_id] = []
            continue
        if len(dep_ids) > MAX_HANDLED_DEPLOYMENT_IDS_PER_REPO:
            state["handled_deployment_status_ids_by_repo"][repo_id] = dep_ids[
                -MAX_HANDLED_DEPLOYMENT_IDS_PER_REPO:
            ]

    return state


def load_afk_state(state_path: Optional[Path | str] = None) -> Dict[str, Any]:
    """Loads `afk-state.json`. Raises `ValueError`/`json.JSONDecodeError` on corrupt JSON."""
    target = Path(state_path).expanduser().resolve() if state_path else resolve_afk_paths().afk_state_path
    loaded = read_json_safe(target)
    return _normalize_afk_state(loaded)


def update_afk_state(
    mutator: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]],
    *,
    state_path: Optional[Path | str] = None,
    window_hours: Optional[float] = None,
) -> Dict[str, Any]:
    """Cross-process locked atomic read-modify-write for `afk-state.json` (`0o600`)."""
    if not callable(mutator):
        raise ValueError("update_afk_state requires a callable mutator")
    target = Path(state_path).expanduser().resolve() if state_path else resolve_afk_paths().afk_state_path
    with with_cross_process_lock(target):
        draft = _normalize_afk_state(read_json_safe(target))
        replaced = mutator(draft)
        final_state = _compact_afk_state(
            _normalize_afk_state(replaced) if isinstance(replaced, dict) else draft,
            window_hours=window_hours,
        )
        write_atomic_json(target, final_state, fsync_dir=True, mode=0o600)
        return final_state


def record_task_attempt(
    task_key: str,
    *,
    passed: bool,
    error: Optional[str] = None,
    fingerprint: Optional[str] = None,
    blocked: bool = False,
    blocked_reason: Optional[str] = None,
    max_attempts: Optional[int] = None,
    spec_path: Any = ...,
    spec_content_hash: Any = ...,
    preserved_branch: Any = ...,
    preserved_commit_sha: Any = ...,
    state_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """Tracks coding-failure state per task key with mathematical cycle detection."""
    clean_key = str(task_key or "").strip()
    if not clean_key:
        raise ValueError("record_task_attempt requires a non-empty task_key")
    if max_attempts is not None and (
        not isinstance(max_attempts, int) or isinstance(max_attempts, bool) or max_attempts < 1
    ):
        raise ValueError(f"max_attempts must be None or int >= 1; got {max_attempts!r}")

    clean_fp = str(fingerprint).strip() if isinstance(fingerprint, str) and fingerprint.strip() else None
    result: Dict[str, Any] = {
        "attempts": 0,
        "cycle_detected": False,
        "blocked": False,
        "blocked_reason": None,
        "status": "active",
        "visited_fingerprints": [],
        "preserved_branch": None,
        "preserved_commit_sha": None,
    }

    def _mutate(draft: Dict[str, Any]) -> None:
        nonlocal result
        now_iso = _utc_now_iso()
        prev = draft["task_attempts"].get(clean_key) or {
            "count": 0,
            "status": "active",
            "last_error": None,
            "blocked_at": None,
            "blocked_reason": None,
            "visited_fingerprints": [],
            "unblock_comment_id": None,
            "human_answers": [],
            "human_unblocked": False,
            "unblocked_via": None,
            "human_question_id": None,
            "spec_path": None,
            "spec_content_hash": None,
            "preserved_branch": None,
            "preserved_commit_sha": None,
        }
        preserved_answers = list(prev.get("human_answers") or [])
        eff_spec_path = prev.get("spec_path") if spec_path is ... else spec_path
        eff_spec_hash = prev.get("spec_content_hash") if spec_content_hash is ... else spec_content_hash

        if passed:
            draft["task_attempts"][clean_key] = {
                "count": 0,
                "status": "passed",
                "last_error": None,
                "blocked_at": None,
                "blocked_reason": None,
                "visited_fingerprints": [],
                "unblock_comment_id": prev.get("unblock_comment_id"),
                "human_answers": preserved_answers,
                "human_unblocked": False,
                "unblocked_via": prev.get("unblocked_via"),
                "human_question_id": prev.get("human_question_id"),
                "spec_path": eff_spec_path,
                "spec_content_hash": eff_spec_hash,
                "preserved_branch": None,
                "preserved_commit_sha": None,
                "updated_at": now_iso,
            }
            result = {
                "attempts": 0,
                "cycle_detected": False,
                "blocked": False,
                "blocked_reason": None,
                "status": "passed",
                "visited_fingerprints": [],
                "preserved_branch": None,
                "preserved_commit_sha": None,
            }
            return

        prev_fps = [
            x for x in (prev.get("visited_fingerprints") or []) if isinstance(x, str) and x
        ]
        cycle_detected = bool(clean_fp and clean_fp in prev_fps)
        next_fps = (
            (prev_fps + [clean_fp])[-MAX_VISITED_FINGERPRINTS:]
            if clean_fp and clean_fp not in prev_fps
            else prev_fps
        )
        prev_cnt = prev.get("count") if isinstance(prev.get("count"), int) else 0
        next_cnt = prev_cnt + 1
        cap_hit = max_attempts is not None and next_cnt >= max_attempts
        is_blocked = bool(blocked or cycle_detected or cap_hit)
        eff_reason = (
            blocked_reason
            or (
                f"cycle-detected ({clean_fp})"
                if cycle_detected
                else (
                    f"max-attempts ({next_cnt}/{max_attempts})"
                    if cap_hit
                    else "orchestrator-escalated"
                )
            )
            if is_blocked
            else None
        )
        eff_preserved_branch = prev.get("preserved_branch") if preserved_branch is ... else preserved_branch
        eff_preserved_sha = prev.get("preserved_commit_sha") if preserved_commit_sha is ... else preserved_commit_sha

        draft["task_attempts"][clean_key] = {
            "count": next_cnt,
            "status": "blocked-needs-human" if is_blocked else "retrying",
            "last_error": str(error)[:1000] if error else prev.get("last_error"),
            "blocked_at": (prev.get("blocked_at") or now_iso) if is_blocked else None,
            "blocked_reason": eff_reason,
            "visited_fingerprints": next_fps,
            "unblock_comment_id": prev.get("unblock_comment_id"),
            "human_answers": preserved_answers,
            "human_unblocked": False,
            "unblocked_via": prev.get("unblocked_via"),
            "human_question_id": prev.get("human_question_id"),
            "spec_path": eff_spec_path,
            "spec_content_hash": eff_spec_hash,
            "preserved_branch": eff_preserved_branch,
            "preserved_commit_sha": eff_preserved_sha,
            "updated_at": now_iso,
        }
        result = {
            "attempts": next_cnt,
            "cycle_detected": cycle_detected,
            "blocked": is_blocked,
            "blocked_reason": eff_reason,
            "status": draft["task_attempts"][clean_key]["status"],
            "visited_fingerprints": next_fps,
            "preserved_branch": eff_preserved_branch,
            "preserved_commit_sha": eff_preserved_sha,
        }

    update_afk_state(_mutate, state_path=state_path)
    return result


def unblock_task(
    task_key: str,
    comment_id: Optional[str] = None,
    *,
    state_path: Optional[Path | str] = None,
    human_answer: Optional[str] = None,
    question_id: Optional[str] = None,
    question_text: Optional[str] = None,
    unblocked_via: Optional[str] = None,
    reply_message_id: Optional[int] = None,
    spec_path: Any = ...,
    spec_content_hash: Any = ...,
) -> None:
    """Unblocks a blocked task, appending verbatim `human_answers[]` and setting `human_unblocked=True`."""
    clean_key = str(task_key or "").strip()
    if not clean_key:
        return

    def _mutate(draft: Dict[str, Any]) -> None:
        now_iso = _utc_now_iso()
        prev = draft["task_attempts"].get(clean_key) or {}
        existing_answers: List[Dict[str, Any]] = list(prev.get("human_answers") or [])
        trimmed = str(human_answer or "").strip()
        if trimmed:
            is_dup = any(
                isinstance(a, dict)
                and (
                    (reply_message_id is not None and a.get("reply_message_id") == reply_message_id)
                    or (
                        question_id is not None
                        and a.get("question_id") == question_id
                        and a.get("answer") == trimmed
                    )
                )
                for a in existing_answers
            )
            if not is_dup:
                existing_answers.append(
                    {
                        "question_id": question_id,
                        "question_text": (
                            str(question_text).strip()
                            if isinstance(question_text, str) and question_text.strip()
                            else None
                        ),
                        "answer": trimmed,
                        "answered_at": now_iso,
                        "source": unblocked_via or ("telegram" if reply_message_id is not None else "github"),
                        "reply_message_id": reply_message_id,
                        "comment_id": str(comment_id) if comment_id else None,
                    }
                )

        draft["task_attempts"][clean_key] = {
            "count": 0,
            "status": "active",
            "last_error": None,
            "blocked_at": None,
            "blocked_reason": None,
            "visited_fingerprints": [],
            "unblock_comment_id": str(comment_id) if comment_id else prev.get("unblock_comment_id"),
            "human_answers": existing_answers,
            "human_unblocked": True,
            "unblocked_via": (
                unblocked_via
                or ("telegram" if reply_message_id is not None else ("github" if comment_id else "manual"))
            ),
            "human_question_id": question_id if question_id is not None else prev.get("human_question_id"),
            "spec_path": prev.get("spec_path") if spec_path is ... else spec_path,
            "spec_content_hash": (
                prev.get("spec_content_hash") if spec_content_hash is ... else spec_content_hash
            ),
            "updated_at": now_iso,
        }

    update_afk_state(_mutate, state_path=state_path)


def mark_spec_completed(
    repo_id: str,
    spec_path: str,
    *,
    content_hash: str,
    turn_id: Optional[str] = None,
    outcome: str = "stacked",
    pr_url: Optional[str] = None,
    commit_sha: Optional[str] = None,
    state_path: Optional[Path | str] = None,
) -> None:
    clean_repo = str(repo_id or "").strip()
    clean_spec = str(spec_path or "").strip().replace("\\", "/")
    clean_hash = str(content_hash or "").strip()
    if not clean_repo or not clean_spec or not clean_hash:
        raise ValueError("mark_spec_completed requires non-empty repo_id, spec_path, and content_hash")

    def _mutate(draft: Dict[str, Any]) -> None:
        by_repo = dict(draft["completed_specs_by_repo"].get(clean_repo) or {})
        by_repo[clean_spec] = {
            "content_hash": clean_hash,
            "shipped_at": _utc_now_iso(),
            "turn_id": turn_id,
            "outcome": outcome or "stacked",
            "pr_url": pr_url,
            "commit_sha": commit_sha,
        }
        draft["completed_specs_by_repo"][clean_repo] = by_repo
        skipped_repo = draft["skipped_specs_by_repo"].get(clean_repo)
        if isinstance(skipped_repo, dict):
            prev_skip = skipped_repo.get(clean_spec)
            if isinstance(prev_skip, dict) and prev_skip.get("content_hash") == clean_hash:
                del skipped_repo[clean_spec]

    update_afk_state(_mutate, state_path=state_path)


def mark_task_skipped(
    task_key: str,
    *,
    repo_id: Optional[str] = None,
    spec_path: Optional[str] = None,
    content_hash: Optional[str] = None,
    question_id: Optional[str] = None,
    reason: str = "operator-skipped",
    state_path: Optional[Path | str] = None,
) -> None:
    clean_key = str(task_key or "").strip()
    if not clean_key:
        return

    def _mutate(draft: Dict[str, Any]) -> None:
        now_iso = _utc_now_iso()
        prev = draft["task_attempts"].get(clean_key) or {}
        eff_spec_path = spec_path if spec_path is not None else prev.get("spec_path")
        eff_hash = content_hash if content_hash is not None else prev.get("spec_content_hash")
        draft["task_attempts"][clean_key] = {
            **prev,
            "status": "skipped",
            "blocked_at": None,
            "blocked_reason": reason,
            "human_unblocked": False,
            "human_question_id": question_id if question_id is not None else prev.get("human_question_id"),
            "spec_path": eff_spec_path,
            "spec_content_hash": eff_hash,
            "updated_at": now_iso,
        }
        if repo_id and eff_spec_path:
            clean_repo = str(repo_id).strip()
            clean_spec = str(eff_spec_path).strip().replace("\\", "/")
            by_repo = dict(draft["skipped_specs_by_repo"].get(clean_repo) or {})
            by_repo[clean_spec] = {
                "content_hash": eff_hash,
                "skipped_at": now_iso,
                "question_id": question_id,
                "reason": reason,
            }
            draft["skipped_specs_by_repo"][clean_repo] = by_repo

    update_afk_state(_mutate, state_path=state_path)


def record_repo_served(
    repo_id: str,
    *,
    priority_tier: int = 1,
    active_repo_ids: Sequence[str] = (),
    window_hours: Optional[float] = None,
    state_path: Optional[Path | str] = None,
) -> None:
    clean_repo = str(repo_id or "").strip()
    if not clean_repo:
        return
    now_iso = _utc_now_iso()

    def _mutate(draft: Dict[str, Any]) -> None:
        draft["last_served_at_by_repo"][clean_repo] = now_iso
        ts_list = list(draft["run_timestamps_by_repo"].get(clean_repo) or [])
        ts_list.append(now_iso)
        draft["run_timestamps_by_repo"][clean_repo] = ts_list
        if priority_tier == 2 and active_repo_ids:
            ids = list(active_repo_ids)
            if clean_repo in ids:
                draft["round_robin_index"] = (ids.index(clean_repo) + 1) % len(ids)
            else:
                draft["round_robin_index"] = (draft["round_robin_index"] + 1) % len(ids)

    update_afk_state(_mutate, state_path=state_path, window_hours=window_hours)


def record_shipped_judge_turn(
    repo_id: str,
    record: Mapping[str, Any],
    *,
    state_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    clean_repo = str(repo_id or "").strip()
    if not clean_repo or not isinstance(record, Mapping):
        raise ValueError("record_shipped_judge_turn requires non-empty repo_id and mapping record")

    def _dedup(arr: Any) -> List[str]:
        if not isinstance(arr, (list, tuple)):
            return []
        seen = set()
        out = []
        for item in arr:
            if isinstance(item, str) and item.strip() and item.strip() not in seen:
                seen.add(item.strip())
                out.append(item.strip())
        return out

    normalized: Dict[str, Any] = {
        "turn_id": str(record["turn_id"]).strip() if isinstance(record.get("turn_id"), str) else None,
        "repo_id": clean_repo,
        "pr_number": (
            record["pr_number"]
            if isinstance(record.get("pr_number"), int) and not isinstance(record.get("pr_number"), bool)
            else None
        ),
        "pr_url": (
            str(record["pr_url"]).strip()
            if isinstance(record.get("pr_url"), str) and str(record.get("pr_url")).strip()
            else None
        ),
        "stacked_sha": (
            str(record["stacked_sha"]).strip()
            if isinstance(record.get("stacked_sha"), str) and str(record.get("stacked_sha")).strip()
            else None
        ),
        "winning_round": (
            record["winning_round"]
            if isinstance(record.get("winning_round"), int) and record["winning_round"] > 0
            else None
        ),
        "total_rounds": (
            record["total_rounds"]
            if isinstance(record.get("total_rounds"), int) and record["total_rounds"] > 0
            else None
        ),
        "judge_status": (
            str(record["judge_status"]).strip()
            if isinstance(record.get("judge_status"), str) and str(record.get("judge_status")).strip()
            else None
        ),
        "judge_verdict_path": (
            str(record["judge_verdict_path"]).strip()
            if isinstance(record.get("judge_verdict_path"), str)
            and str(record.get("judge_verdict_path")).strip()
            else None
        ),
        "judge_evidence_dir": (
            str(record["judge_evidence_dir"]).strip()
            if isinstance(record.get("judge_evidence_dir"), str)
            and str(record.get("judge_evidence_dir")).strip()
            else None
        ),
        "session_ids": _dedup(record.get("session_ids")),
        "judge_conversation_ids": _dedup(record.get("judge_conversation_ids")),
        "pairwise_conversation_ids": _dedup(record.get("pairwise_conversation_ids")),
        "vision_mode": (
            str(record["vision_mode"]).strip()
            if isinstance(record.get("vision_mode"), str) and str(record.get("vision_mode")).strip()
            else None
        ),
        "pixel_inspection_performed": (
            bool(record["pixel_inspection_performed"])
            if isinstance(record.get("pixel_inspection_performed"), bool)
            else None
        ),
        "live_model": (
            str(record["live_model"]).strip()
            if isinstance(record.get("live_model"), str) and str(record.get("live_model")).strip()
            else None
        ),
        "live_gpu": (
            str(record["live_gpu"]).strip()
            if isinstance(record.get("live_gpu"), str) and str(record.get("live_gpu")).strip()
            else None
        ),
        "shipped_at": (
            str(record["shipped_at"]).strip()
            if isinstance(record.get("shipped_at"), str) and str(record.get("shipped_at")).strip()
            else _utc_now_iso()
        ),
    }

    def _mutate(draft: Dict[str, Any]) -> None:
        existing = [
            e
            for e in (draft["shipped_judge_turns_by_repo"].get(clean_repo) or [])
            if isinstance(e, dict) and (not normalized["turn_id"] or e.get("turn_id") != normalized["turn_id"])
        ]
        existing.append(normalized)
        draft["shipped_judge_turns_by_repo"][clean_repo] = existing[-MAX_SHIPPED_JUDGE_TURNS_PER_REPO:]

    update_afk_state(_mutate, state_path=state_path)
    return normalized


def find_shipped_judge_turn(
    state: Optional[Mapping[str, Any]],
    *,
    repo_id: str,
    pr_number: Optional[int] = None,
    diff_ref: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    if not isinstance(state, Mapping) or not isinstance(repo_id, str) or not repo_id.strip():
        return None
    turns = (state.get("shipped_judge_turns_by_repo") or {}).get(repo_id.strip())
    if not isinstance(turns, list) or not turns:
        return None

    clean_ref = str(diff_ref or "").strip()
    if clean_ref and _SHA_LIKE_RE.match(clean_ref):
        lower_ref = clean_ref.lower()
        for rec in reversed(turns):
            sha = str(rec.get("stacked_sha") or "").lower() if isinstance(rec, dict) else ""
            if sha and (sha == lower_ref or sha.startswith(lower_ref) or lower_ref.startswith(sha)):
                return rec

    if isinstance(pr_number, int) and not isinstance(pr_number, bool):
        for rec in reversed(turns):
            if isinstance(rec, dict) and rec.get("pr_number") == pr_number:
                return rec

    if clean_ref:
        for rec in reversed(turns):
            if isinstance(rec, dict) and rec.get("pr_url") == clean_ref:
                return rec

    return None


def record_preserved_work_branch(
    repo_id: str,
    *,
    turn_id: str,
    branch: str,
    commit_sha: str,
    signal_id: Optional[str] = None,
    source_ref: Optional[str] = None,
    reason: Optional[str] = None,
    error_code: Optional[str] = None,
    pruned_branches: Sequence[str] = (),
    max_keep: int = MAX_PRESERVED_WORK_BRANCHES_PER_REPO,
    state_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """Atomically persists a preserved `afk-saved/<turn_id>` recovery branch entry in `afk-state.json` (bounded `<= max_keep`)."""
    clean_repo = str(repo_id or "").strip()
    clean_turn = str(turn_id or "").strip()
    clean_branch = str(branch or "").strip()
    clean_sha = str(commit_sha or "").strip()
    if not clean_repo or not clean_turn or not clean_branch or not clean_sha:
        raise ValueError(
            "record_preserved_work_branch requires non-empty repo_id, turn_id, branch, and commit_sha"
        )

    eff_keep = max(1, int(max_keep))
    pruned_set = {str(b).strip() for b in (pruned_branches or ()) if str(b or "").strip()}
    normalized: Dict[str, Any] = {
        "turn_id": clean_turn,
        "repo_id": clean_repo,
        "signal_id": str(signal_id).strip() if isinstance(signal_id, str) and signal_id.strip() else None,
        "preserved_branch": clean_branch,
        "preserved_commit_sha": clean_sha,
        "source_ref": str(source_ref).strip() if isinstance(source_ref, str) and source_ref.strip() else None,
        "reason": str(reason)[:1000] if reason is not None and str(reason).strip() else None,
        "error_code": str(error_code).strip() if isinstance(error_code, str) and error_code.strip() else None,
        "preserved_at": _utc_now_iso(),
    }

    def _mutate(draft: Dict[str, Any]) -> None:
        existing = [
            dict(e)
            for e in (draft["preserved_work_by_repo"].get(clean_repo) or [])
            if isinstance(e, Mapping)
            and str(e.get("turn_id") or "").strip() != clean_turn
            and str(e.get("preserved_branch") or "").strip() != clean_branch
            and str(e.get("preserved_branch") or "").strip() not in pruned_set
        ]
        existing.append(normalized)
        draft["preserved_work_by_repo"][clean_repo] = existing[-eff_keep:]

    update_afk_state(_mutate, state_path=state_path)
    return normalized


def set_factory_paused_state(
    paused: bool,
    *,
    by: str = "operator",
    state_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    next_paused = bool(paused)
    actor = str(by or "operator").strip() or "operator"
    now_iso = _utc_now_iso()

    def _mutate(draft: Dict[str, Any]) -> None:
        draft["factory_paused"] = next_paused
        draft["paused_at"] = now_iso if next_paused else None
        draft["paused_by"] = actor if next_paused else None

    return update_afk_state(_mutate, state_path=state_path)


def record_webhook_delivery_id(
    delivery_id: str,
    *,
    state_path: Optional[Path | str] = None,
) -> Dict[str, bool]:
    clean_id = str(delivery_id or "").strip()
    if not clean_id:
        return {"duplicate": False}
    is_dup = False

    def _mutate(draft: Dict[str, Any]) -> None:
        nonlocal is_dup
        items = list(draft.get("handled_webhook_deliveries") or [])
        if clean_id in items:
            is_dup = True
            return
        items.append(clean_id)
        draft["handled_webhook_deliveries"] = items[-MAX_HANDLED_WEBHOOK_DELIVERIES:]

    update_afk_state(_mutate, state_path=state_path)
    return {"duplicate": is_dup}


def consume_interrupted_active_turn(
    *,
    state_path: Optional[Path | str] = None,
) -> Optional[Dict[str, Any]]:
    interrupted: Optional[Dict[str, Any]] = None

    def _mutate(draft: Dict[str, Any]) -> None:
        nonlocal interrupted
        if isinstance(draft.get("active_turn"), dict):
            interrupted = dict(draft["active_turn"])
            draft["active_turn"] = None

    update_afk_state(_mutate, state_path=state_path)
    return interrupted


def record_chore_run(
    repo_id: str,
    chore_id: str,
    *,
    event_key: Optional[str] = None,
    slot_key: Optional[str] = None,
    status: str = "dispatched",
    commit_sha: Optional[str] = None,
    state_path: Optional[Path | str] = None,
) -> Optional[Dict[str, Any]]:
    clean_repo = str(repo_id or "").strip()
    clean_chore = str(chore_id or "").strip()
    if not clean_repo or not clean_chore:
        return None
    now_iso = _utc_now_iso()
    saved: Optional[Dict[str, Any]] = None

    def _mutate(draft: Dict[str, Any]) -> None:
        nonlocal saved
        by_repo = dict(draft["chore_runs_by_repo"].get(clean_repo) or {})
        prev = dict(by_repo.get(clean_chore) or {})
        saved = {
            "last_event_key": event_key if event_key is not None else prev.get("last_event_key"),
            "last_slot_key": slot_key if slot_key is not None else prev.get("last_slot_key"),
            "last_commit_sha": commit_sha if commit_sha is not None else prev.get("last_commit_sha"),
            "last_status": status or prev.get("last_status") or "dispatched",
            "last_run_at": now_iso,
        }
        by_repo[clean_chore] = saved
        draft["chore_runs_by_repo"][clean_repo] = by_repo

    update_afk_state(_mutate, state_path=state_path)
    return saved


# =========================================================================
# External Process-Group Ledger (`~/.platodoom/afk/state/afk-runtime-pids.json`)
# =========================================================================


def _normalize_runtime_pids_shape(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {"version": 1, "active": []}
    return {
        "version": raw.get("version") if isinstance(raw.get("version"), int) else 1,
        "active": [dict(x) for x in raw.get("active", []) if isinstance(x, Mapping)]
        if isinstance(raw.get("active"), list)
        else [],
    }


def resolve_runtime_owner_pid(
    explicit_owner_pid: Optional[int | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> int:
    def _parse_pos_int(val: Any) -> Optional[int]:
        if isinstance(val, int) and not isinstance(val, bool) and val > 0:
            return val
        if isinstance(val, str) and val.strip().isdigit():
            parsed = int(val.strip())
            if parsed > 0:
                return parsed
        return None

    eff_env = env if env is not None else os.environ
    return (
        _parse_pos_int(explicit_owner_pid)
        or _parse_pos_int(eff_env.get("AFK_TURN_OWNER_PID"))
        or os.getpid()
    )


def load_runtime_pgids(pids_path: Optional[Path | str] = None) -> List[Dict[str, Any]]:
    target = (
        Path(pids_path).expanduser().resolve()
        if pids_path
        else resolve_afk_paths().afk_runtime_pids_path
    )
    return _normalize_runtime_pids_shape(read_json_safe(target))["active"]


def register_runtime_pgid(
    entry: Mapping[str, Any],
    *,
    pids_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    if not isinstance(entry, Mapping):
        raise ValueError("register_runtime_pgid requires a mapping entry")
    pgid = entry.get("pgid")
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 0:
        raise ValueError("register_runtime_pgid requires positive integer 'pgid'")

    pid = entry.get("pid")
    port = entry.get("port")
    normalized: Dict[str, Any] = {
        "pgid": pgid,
        "pid": pid if isinstance(pid, int) and not isinstance(pid, bool) and pid > 0 else pgid,
        "port": port if isinstance(port, int) and not isinstance(port, bool) else None,
        "label": str(entry.get("label") or entry.get("role") or "managed-process"),
        "repo_id": entry.get("repo_id"),
        "turn_id": entry.get("turn_id"),
        "started_at": str(entry.get("started_at") or _utc_now_iso()),
        "kind": str(entry["kind"]).strip() if isinstance(entry.get("kind"), str) and entry["kind"].strip() else None,
        "server": (
            str(entry["server"]).strip()
            if isinstance(entry.get("server"), str) and entry["server"].strip()
            else None
        ),
        "stateful": bool(entry.get("stateful")),
        "socket_path": (
            str(entry["socket_path"])
            if isinstance(entry.get("socket_path"), str) and entry["socket_path"]
            else None
        ),
        "owner_pid": resolve_runtime_owner_pid(entry.get("owner_pid")),
    }

    target = (
        Path(pids_path).expanduser().resolve()
        if pids_path
        else resolve_afk_paths().afk_runtime_pids_path
    )
    with with_cross_process_lock(target):
        ledger = _normalize_runtime_pids_shape(read_json_safe(target))
        ledger["active"] = [x for x in ledger["active"] if x.get("pgid") != pgid]
        ledger["active"].append(normalized)
        write_atomic_json(target, ledger, fsync_dir=True, mode=0o600)
        return normalized


def unregister_runtime_pgid(
    pgid: int,
    *,
    pids_path: Optional[Path | str] = None,
) -> None:
    if not isinstance(pgid, int) or isinstance(pgid, bool) or pgid <= 0:
        return
    target = (
        Path(pids_path).expanduser().resolve()
        if pids_path
        else resolve_afk_paths().afk_runtime_pids_path
    )
    with with_cross_process_lock(target):
        ledger = _normalize_runtime_pids_shape(read_json_safe(target))
        next_active = [x for x in ledger["active"] if x.get("pgid") != pgid]
        if len(next_active) != len(ledger["active"]):
            ledger["active"] = next_active
            write_atomic_json(target, ledger, fsync_dir=True, mode=0o600)
