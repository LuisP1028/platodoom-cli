"""
Atomic Multi-GPU Ownership & Active-Lease Coordination Registry for platodoom.

Provides race-free, crash-safe per-endpoint lease tracking under `<platodoom_home>/leases/`
using `fcntl.flock(LOCK_EX)` and atomic temp-file replacement (`atomic_write_json`, `0o600`),
enforcing distinct owner vs. borrower roles, deterministic dead-PID stale pruning,
non-PID heartbeat TTL expiration (`<= 120 s`), atomic idle-GPU claim-for-switch, and
cross-session forced-offline status propagation.
"""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import contextmanager
from datetime import datetime, timezone
import errno
import fcntl
import hashlib
import inspect
import json
import logging
import math
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, FrozenSet, Iterator, List, Mapping, Optional, Sequence, Set, Tuple
import urllib.error
import urllib.parse
import urllib.request

from platodoom.config import atomic_write_json, resolve_platodoom_home, resolve_user_platodoom_home

logger = logging.getLogger("platodoom.leases")

LEASE_SCHEMA_VERSION = 1
DEFAULT_LEASE_TTL_SEC = 120.0
MAX_NON_PID_LEASE_TTL_SEC = 120.0
VALID_LEASE_ROLES: Tuple[str, ...] = ("owner", "borrower")
VALID_CONSUMER_TYPES: Tuple[str, ...] = (
    "cli",
    "repl",
    "oneshot",
    "films",
    "subagent",
    "pipeline",
    "standby",
)

_UNSET: Any = object()


def normalize_lease_endpoint_url(raw_url: str) -> str:
    """Normalizes any Colab/OpenAI serving URL into canonical `.../v1` form without importing `curation.api_client`."""
    cleaned = str(raw_url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    if cleaned.endswith("/v1/chat/completions"):
        cleaned = cleaned[: -len("/chat/completions")]
    elif cleaned.endswith("/chat/completions"):
        cleaned = cleaned[: -len("/chat/completions")]
        if not cleaned.endswith("/v1"):
            cleaned += "/v1"
    elif not cleaned.endswith("/v1"):
        cleaned += "/v1"
    return cleaned


def compute_endpoint_lease_key(endpoint_url: str) -> Tuple[str, str]:
    """Returns `(normalized_url, sha256_prefix_24)` for `endpoint_url`; raises `ValueError` if empty."""
    norm_url = normalize_lease_endpoint_url(endpoint_url)
    if not norm_url:
        raise ValueError("endpoint_url must be a non-empty URL.")
    key = hashlib.sha256(norm_url.encode("utf-8")).hexdigest()[:24]
    return norm_url, key


def resolve_leases_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    """Resolves user-global `<user_platodoom_home>/leases` (or isolated `PLATODOOM_HOME/leases`) with `0o700` perms."""
    eff_env = dict(env) if env is not None else None
    home_dir = resolve_user_platodoom_home(env=eff_env)
    leases_dir = home_dir / "leases"
    try:
        home_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(home_dir), 0o700)
        leases_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(leases_dir), 0o700)
    except OSError:
        pass
    return leases_dir


def _resolve_fallback_workspace_leases_dir(env: Optional[Mapping[str, str]] = None) -> Optional[Path]:
    """Returns `<workspace_home>/leases` when distinct from the primary user-global leases dir."""
    eff_env = dict(env) if env is not None else None
    primary = resolve_leases_dir(env=eff_env)
    ws_leases = resolve_platodoom_home(env=eff_env) / "leases"
    try:
        if ws_leases.resolve() != primary.resolve() and ws_leases.is_dir():
            return ws_leases
    except OSError:
        pass
    return None


def is_pid_alive(pid: Optional[int]) -> bool:
    """Checks deterministically whether a local OS process PID is alive and not a defunct zombie."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1:
        return False
    if pid == os.getpid():
        return True
    try:
        reaped_pid, _ = os.waitpid(pid, os.WNOHANG)
        if reaped_pid == pid:
            return False
    except (ChildProcessError, OSError):
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False

    proc_stat = Path(f"/proc/{pid}/stat")
    if proc_stat.is_file():
        try:
            stat_txt = proc_stat.read_text(encoding="utf-8", errors="ignore")
            rparen = stat_txt.rfind(")")
            if rparen != -1:
                state_tok = stat_txt[rparen + 1 :].strip().split(" ", 1)[0]
                if state_tok.upper().startswith("Z"):
                    return False
        except OSError:
            pass
    elif sys.platform == "darwin":
        try:
            ps_res = subprocess.run(
                ["ps", "-p", str(pid), "-o", "stat="],
                capture_output=True,
                text=True,
                timeout=1.0,
            )
            if ps_res.returncode == 0 and ps_res.stdout.strip().upper().startswith("Z"):
                return False
        except Exception:
            pass
    return True


def _validate_lease_record_schema(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if not isinstance(data.get("endpoint_url"), str) or not data["endpoint_url"].strip():
        return False
    if not isinstance(data.get("leases"), dict):
        return False
    return True


def _make_empty_record(
    norm_url: str,
    endpoint_key: str,
    *,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    now = float(now_epoch) if now_epoch is not None else time.time()
    return {
        "version": LEASE_SCHEMA_VERSION,
        "endpoint_url": norm_url,
        "endpoint_key": endpoint_key,
        "owner_session_slug": None,
        "owner_pid": None,
        "owner_daemon_pid": None,
        "daemon_session_slug": None,
        "owner_workspace_dir": None,
        "launch_mode": None,
        "gpu_tier": None,
        "active_model": None,
        "status": "active",
        "offline_reason": None,
        "forced_offline_by": None,
        "forced_offline_at_epoch": None,
        "created_at_epoch": now,
        "updated_at_epoch": now,
        "leases": {},
    }


@contextmanager
def _locked_endpoint_lease_file(
    endpoint_url: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Iterator[Tuple[str, str, Path]]:
    norm_url, endpoint_key = compute_endpoint_lease_key(endpoint_url)
    leases_dir = resolve_leases_dir(env=env)
    lock_path = leases_dir / f"{endpoint_key}.lock"
    json_path = leases_dir / f"{endpoint_key}.json"

    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield norm_url, endpoint_key, json_path
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass


def _read_record_unlocked(
    json_path: Path,
    *,
    quarantine_on_corrupt: bool = False,
) -> Tuple[Optional[Dict[str, Any]], bool, Optional[str], Optional[str]]:
    """
    Reads an endpoint lease JSON file while holding its `LOCK_EX` flock.
    Returns `(record, is_corrupt, corrupt_error, quarantined_path)`.
    """
    if not json_path.is_file():
        return None, False, None, None
    try:
        raw_text = json_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        if not _validate_lease_record_schema(data):
            raise ValueError("Invalid lease registry schema (missing endpoint_url or leases map).")
        return data, False, None, None
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        quarantined_path: Optional[str] = None
        if quarantine_on_corrupt:
            try:
                q_path = json_path.with_name(f"{json_path.name}.corrupt.{time.time_ns()}")
                os.replace(str(json_path), str(q_path))
                quarantined_path = str(q_path)
            except OSError:
                quarantined_path = None
        logger.warning("Corrupt lease metadata encountered at %s (%s)", json_path, err_msg)
        return None, True, err_msg, quarantined_path


def prune_stale_leases(
    record: Dict[str, Any],
    *,
    now_epoch: Optional[float] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Deterministically prunes dead local PID leases and expired non-PID heartbeat leases (`TTL <= 120 s`).
    Memoizes `pid_alive_fn` per unique PID in a single pass. Never guesses or terminates any PID.
    """
    now = float(now_epoch) if now_epoch is not None else time.time()
    updated = dict(record)
    raw_leases = record.get("leases")
    if not isinstance(raw_leases, dict):
        updated["leases"] = {}
        return updated, []

    kept: Dict[str, Dict[str, Any]] = {}
    pruned: List[Dict[str, Any]] = []
    pid_cache: Dict[int, bool] = {}

    def _check_pid(pid_val: int) -> bool:
        if pid_val not in pid_cache:
            pid_cache[pid_val] = bool(pid_alive_fn(pid_val))
        return pid_cache[pid_val]

    for lease_key, entry in raw_leases.items():
        if not isinstance(entry, dict):
            pruned.append({"lease_id": str(lease_key), "prune_reason": "malformed_entry"})
            continue

        raw_pid = entry.get("consumer_pid") if "consumer_pid" in entry else entry.get("pid")
        if raw_pid is not None:
            if not isinstance(raw_pid, int) or isinstance(raw_pid, bool) or raw_pid <= 1:
                pruned.append({**entry, "lease_id": str(lease_key), "prune_reason": "invalid_pid"})
                continue
            if not _check_pid(raw_pid):
                pruned.append({**entry, "lease_id": str(lease_key), "prune_reason": "dead_pid"})
                continue
            kept[str(lease_key)] = dict(entry)
        else:
            hb_epoch = float(entry.get("heartbeat_epoch") or entry.get("acquired_at_epoch") or 0.0)
            raw_ttl = entry.get("ttl_sec")
            ttl_val = DEFAULT_LEASE_TTL_SEC if raw_ttl is None else float(raw_ttl)
            eff_ttl = min(max(ttl_val, 0.0), MAX_NON_PID_LEASE_TTL_SEC)
            if (now - hb_epoch) > eff_ttl:
                pruned.append(
                    {
                        **entry,
                        "lease_id": str(lease_key),
                        "prune_reason": "heartbeat_ttl_expired",
                    }
                )
                continue
            kept[str(lease_key)] = dict(entry)

    updated["leases"] = kept
    if pruned:
        updated["updated_at_epoch"] = now
    return updated, pruned


def _build_inspection_summary(
    record: Optional[Dict[str, Any]],
    *,
    norm_url: str,
    endpoint_key: str,
    viewer_session_slug: Optional[str] = None,
    pruned_entries: Optional[List[Dict[str, Any]]] = None,
    corrupt: bool = False,
    corrupt_error: Optional[str] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
) -> Dict[str, Any]:
    pruned_list = list(pruned_entries or [])
    if record is None or corrupt:
        return {
            "ok": not corrupt,
            "exists": False,
            "corrupt": bool(corrupt),
            "corrupt_error": corrupt_error,
            "endpoint_url": norm_url,
            "endpoint_key": endpoint_key,
            "owner_session_slug": None,
            "owner_pid": None,
            "owner_daemon_pid": None,
            "daemon_session_slug": None,
            "owner_workspace_dir": None,
            "owner_alive": False,
            "launch_mode": None,
            "gpu_tier": None,
            "active_model": None,
            "status": "corrupt" if corrupt else "active",
            "offline_reason": corrupt_error if corrupt else None,
            "forced_offline_by": None,
            "forced_offline_at_epoch": None,
            "rotated_to_endpoint_url": None,
            "rotated_at_epoch": None,
            "active_leases": [],
            "other_active_leases": [],
            "active_borrowers": [],
            "active_lease_count": 0,
            "active_borrower_count": 0,
            "role_for_session": None,
            "pruned_count": len(pruned_list),
            "pruned_leases": pruned_list,
        }

    leases_map = record.get("leases") if isinstance(record.get("leases"), dict) else {}
    active_leases = sorted(
        [dict(v) for v in leases_map.values() if isinstance(v, dict)],
        key=lambda e: (float(e.get("acquired_at_epoch") or 0.0), str(e.get("session_slug") or "")),
    )

    owner_slug = str(record.get("owner_session_slug") or "").strip() or None
    raw_owner_pid = record.get("owner_pid")
    owner_pid = int(raw_owner_pid) if (isinstance(raw_owner_pid, int) and not isinstance(raw_owner_pid, bool)) else None
    raw_daemon_pid = record.get("owner_daemon_pid")
    owner_daemon_pid = (
        int(raw_daemon_pid) if (isinstance(raw_daemon_pid, int) and not isinstance(raw_daemon_pid, bool)) else None
    )
    daemon_slug = str(record.get("daemon_session_slug") or "").strip() or owner_slug

    if owner_pid is not None:
        owner_alive = bool(pid_alive_fn(owner_pid))
    elif owner_slug:
        owner_alive = owner_slug in leases_map
    else:
        owner_alive = False

    viewer = str(viewer_session_slug or "").strip() or None
    other_active_leases = (
        [e for e in active_leases if str(e.get("session_slug") or "") != viewer]
        if viewer
        else list(active_leases)
    )
    active_borrowers = [
        e
        for e in active_leases
        if str(e.get("role") or "") == "borrower"
        or (owner_slug is not None and str(e.get("session_slug") or "") != owner_slug)
    ]

    role_for_session: Optional[str] = None
    if viewer:
        if owner_slug and viewer == owner_slug:
            role_for_session = "owner"
        elif viewer in leases_map and isinstance(leases_map[viewer], dict):
            role_for_session = str(leases_map[viewer].get("role") or "borrower")

    return {
        "ok": True,
        "exists": True,
        "corrupt": False,
        "corrupt_error": None,
        "endpoint_url": norm_url,
        "endpoint_key": endpoint_key,
        "owner_session_slug": owner_slug,
        "owner_pid": owner_pid,
        "owner_daemon_pid": owner_daemon_pid,
        "daemon_session_slug": daemon_slug,
        "owner_workspace_dir": record.get("owner_workspace_dir"),
        "owner_alive": owner_alive,
        "launch_mode": record.get("launch_mode"),
        "gpu_tier": record.get("gpu_tier"),
        "active_model": record.get("active_model"),
        "status": str(record.get("status") or "active"),
        "offline_reason": record.get("offline_reason"),
        "forced_offline_by": record.get("forced_offline_by"),
        "forced_offline_at_epoch": record.get("forced_offline_at_epoch"),
        "rotated_to_endpoint_url": record.get("rotated_to_endpoint_url"),
        "rotated_at_epoch": record.get("rotated_at_epoch"),
        "active_leases": active_leases,
        "other_active_leases": other_active_leases,
        "active_borrowers": active_borrowers,
        "active_lease_count": len(active_leases),
        "active_borrower_count": len(active_borrowers),
        "role_for_session": role_for_session,
        "pruned_count": len(pruned_list),
        "pruned_leases": pruned_list,
    }


def acquire_lease(
    endpoint_url: str,
    *,
    session_slug: str,
    role: str = "borrower",
    consumer_type: str = "cli",
    consumer_pid: Any = _UNSET,
    model_alias: str = "",
    gpu_tier: Optional[str] = None,
    daemon_pid: Optional[int] = None,
    daemon_session_slug: Optional[str] = None,
    launch_mode: Optional[str] = None,
    workspace_dir: Optional[Path | str] = None,
    ttl_sec: float = DEFAULT_LEASE_TTL_SEC,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Atomically acquires or refreshes an owner or borrower lease on `endpoint_url`.
    Quarantines corrupt state deterministically without guessing PIDs to kill, prunes stale
    leases, rejects borrowers if the endpoint was marked forced-offline, and persists with `0o600`.
    """
    clean_slug = str(session_slug or "").strip()
    if not clean_slug:
        raise ValueError("session_slug must be a non-empty string.")
    clean_role = str(role or "").strip().lower()
    if clean_role not in VALID_LEASE_ROLES:
        raise ValueError(f"Invalid lease role {role!r}; expected one of {VALID_LEASE_ROLES}.")
    clean_ctype = str(consumer_type or "cli").strip().lower() or "cli"
    eff_pid: Optional[int] = os.getpid() if consumer_pid is _UNSET else consumer_pid
    if eff_pid is not None and (not isinstance(eff_pid, int) or isinstance(eff_pid, bool) or eff_pid <= 1):
        raise ValueError(f"consumer_pid must be a valid OS PID > 1 or None, got {eff_pid!r}.")
    eff_ttl = min(max(float(ttl_sec), 1.0), MAX_NON_PID_LEASE_TTL_SEC) if eff_pid is None else max(float(ttl_sec), 1.0)

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (norm_url, endpoint_key, json_path):
        now = time.time()
        record, was_corrupt, corrupt_err, quarantined_path = _read_record_unlocked(
            json_path, quarantine_on_corrupt=True
        )
        recovered_from_corrupt = bool(was_corrupt)
        if record is None:
            record = _make_empty_record(norm_url, endpoint_key, now_epoch=now)

        if str(record.get("status") or "active").lower() == "offline":
            if clean_role == "borrower":
                summary = _build_inspection_summary(
                    record,
                    norm_url=norm_url,
                    endpoint_key=endpoint_key,
                    viewer_session_slug=clean_slug,
                )
                return {
                    **summary,
                    "ok": False,
                    "acquired": False,
                    "error_code": "ENDPOINT_FORCED_OFFLINE",
                    "error": str(
                        record.get("offline_reason")
                        or f"Endpoint {norm_url} was marked offline by operator."
                    ),
                }
            # Fresh owner reusing an endpoint URL clears prior offline marker
            record["status"] = "active"
            record["offline_reason"] = None
            record["forced_offline_by"] = None
            record["forced_offline_at_epoch"] = None

        record, pruned = prune_stale_leases(record, now_epoch=now)

        if clean_role == "owner":
            record["owner_session_slug"] = clean_slug
            record["owner_pid"] = eff_pid
            clean_lm: Optional[str] = None
            if launch_mode is not None and str(launch_mode).strip():
                clean_lm = str(launch_mode).strip().lower()
                if clean_lm not in ("manual", "background", "external"):
                    raise ValueError(
                        f"Invalid lease launch_mode {launch_mode!r}; expected 'manual', 'background', or 'external'."
                    )
                record["launch_mode"] = clean_lm
            if clean_lm == "manual":
                record["owner_daemon_pid"] = None
            elif daemon_pid is not None and isinstance(daemon_pid, int) and not isinstance(daemon_pid, bool) and daemon_pid > 1:
                record["owner_daemon_pid"] = int(daemon_pid)
                if clean_lm is None:
                    record["launch_mode"] = "background"
            record["daemon_session_slug"] = str(daemon_session_slug or clean_slug).strip()
            if workspace_dir is not None and str(workspace_dir).strip():
                record["owner_workspace_dir"] = str(Path(workspace_dir).expanduser().resolve())
        else:
            # Borrower never overwrites existing owner metadata
            if daemon_pid is not None and record.get("owner_daemon_pid") is None and record.get("owner_session_slug") is None:
                # Preserve informational daemon_pid only if unclaimed
                pass

        if gpu_tier and str(gpu_tier).strip():
            record["gpu_tier"] = str(gpu_tier).strip()
        if model_alias and str(model_alias).strip():
            record["active_model"] = str(model_alias).strip()

        existing_entry = record["leases"].get(clean_slug) if isinstance(record.get("leases"), dict) else None
        acquired_at = (
            float(existing_entry.get("acquired_at_epoch"))
            if isinstance(existing_entry, dict) and existing_entry.get("acquired_at_epoch") is not None
            else now
        )
        record["leases"][clean_slug] = {
            "lease_id": clean_slug,
            "session_slug": clean_slug,
            "role": clean_role,
            "consumer_type": clean_ctype,
            "consumer_pid": eff_pid,
            "model_alias": str(model_alias or record.get("active_model") or "").strip(),
            "acquired_at_epoch": acquired_at,
            "heartbeat_epoch": now,
            "ttl_sec": eff_ttl,
        }
        record["updated_at_epoch"] = now
        atomic_write_json(json_path, record, mode=0o600)

        summary = _build_inspection_summary(
            record,
            norm_url=norm_url,
            endpoint_key=endpoint_key,
            viewer_session_slug=clean_slug,
            pruned_entries=pruned,
        )
        summary["acquired"] = True
        summary["recovered_from_corrupt"] = recovered_from_corrupt
        if quarantined_path:
            summary["quarantined_path"] = quarantined_path
        if corrupt_err:
            summary["corrupt_error"] = corrupt_err
        return summary


def try_claim_idle_gpu_for_switch(
    endpoint_url: str,
    *,
    claimant_session_slug: str,
    target_model: str,
    consumer_type: str = "cli",
    consumer_pid: Any = _UNSET,
    gpu_tier: Optional[str] = None,
    ttl_sec: float = DEFAULT_LEASE_TTL_SEC,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Atomic compare-and-acquire guard for simultaneous startup races against an idle warm GPU.
    Succeeds (`claimed=True`) iff the endpoint is not offline, not corrupt, and has ZERO
    other active live leases after deterministic stale-lease pruning.
    """
    clean_slug = str(claimant_session_slug or "").strip()
    if not clean_slug:
        raise ValueError("claimant_session_slug must be a non-empty string.")
    eff_pid: Optional[int] = os.getpid() if consumer_pid is _UNSET else consumer_pid
    eff_ttl = min(max(float(ttl_sec), 1.0), MAX_NON_PID_LEASE_TTL_SEC) if eff_pid is None else max(float(ttl_sec), 1.0)
    clean_ctype = str(consumer_type or "cli").strip().lower() or "cli"

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (norm_url, endpoint_key, json_path):
        now = time.time()
        record, was_corrupt, corrupt_err, _ = _read_record_unlocked(json_path, quarantine_on_corrupt=False)
        if was_corrupt:
            return {
                "ok": False,
                "claimed": False,
                "reason": "corrupt_lease_state",
                "corrupt": True,
                "error": corrupt_err,
                "endpoint_url": norm_url,
                "endpoint_key": endpoint_key,
            }

        if record is None:
            record = _make_empty_record(norm_url, endpoint_key, now_epoch=now)
            pruned: List[Dict[str, Any]] = []
        else:
            if str(record.get("status") or "active").lower() == "offline":
                return {
                    "ok": True,
                    "claimed": False,
                    "reason": "endpoint_offline",
                    "status": "offline",
                    "offline_reason": record.get("offline_reason"),
                    "endpoint_url": norm_url,
                    "endpoint_key": endpoint_key,
                }
            record, pruned = prune_stale_leases(record, now_epoch=now)

        other_leases = [
            dict(entry)
            for slug, entry in (record.get("leases") or {}).items()
            if slug != clean_slug and isinstance(entry, dict)
        ]
        if other_leases:
            if pruned:
                atomic_write_json(json_path, record, mode=0o600)
            return {
                "ok": True,
                "claimed": False,
                "reason": "active_leases_present",
                "active_leases": other_leases,
                "pruned_count": len(pruned),
                "endpoint_url": norm_url,
                "endpoint_key": endpoint_key,
                "owner_session_slug": record.get("owner_session_slug"),
            }

        # Zero other live leases -> winner atomically claims the idle GPU
        existing_owner = str(record.get("owner_session_slug") or "").strip() or None
        claim_role = "owner" if (existing_owner is None or existing_owner == clean_slug) else "borrower"
        if claim_role == "owner" and existing_owner is None:
            record["owner_session_slug"] = clean_slug
            record["owner_pid"] = eff_pid

        if gpu_tier and str(gpu_tier).strip():
            record["gpu_tier"] = str(gpu_tier).strip()
        if target_model and str(target_model).strip():
            record["active_model"] = str(target_model).strip()

        record["leases"][clean_slug] = {
            "lease_id": clean_slug,
            "session_slug": clean_slug,
            "role": claim_role,
            "consumer_type": clean_ctype,
            "consumer_pid": eff_pid,
            "model_alias": str(target_model or "").strip(),
            "acquired_at_epoch": now,
            "heartbeat_epoch": now,
            "ttl_sec": eff_ttl,
        }
        record["updated_at_epoch"] = now
        atomic_write_json(json_path, record, mode=0o600)
        return {
            "ok": True,
            "claimed": True,
            "reason": "claimed_idle_gpu",
            "role": claim_role,
            "owner_session_slug": record.get("owner_session_slug"),
            "pruned_count": len(pruned),
            "endpoint_url": norm_url,
            "endpoint_key": endpoint_key,
        }


def release_lease(
    endpoint_url: str,
    *,
    session_slug: str,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Removes ONLY `session_slug`'s lease from `endpoint_url`. Never terminates any daemon."""
    clean_slug = str(session_slug or "").strip()
    if not clean_slug:
        return {"ok": True, "released": False, "remaining_leases": []}
    norm_url, endpoint_key = compute_endpoint_lease_key(endpoint_url)
    leases_dir = resolve_leases_dir(env=env)
    json_path = leases_dir / f"{endpoint_key}.json"
    if not json_path.is_file():
        return {
            "ok": True,
            "released": False,
            "endpoint_url": norm_url,
            "endpoint_key": endpoint_key,
            "remaining_leases": [],
        }

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (n_url, e_key, j_path):
        now = time.time()
        record, was_corrupt, corrupt_err, _ = _read_record_unlocked(j_path, quarantine_on_corrupt=False)
        if was_corrupt:
            return {
                "ok": False,
                "released": False,
                "corrupt": True,
                "error": corrupt_err,
                "endpoint_url": n_url,
                "endpoint_key": e_key,
                "remaining_leases": [],
            }
        if record is None:
            return {
                "ok": True,
                "released": False,
                "endpoint_url": n_url,
                "endpoint_key": e_key,
                "remaining_leases": [],
            }
        record, pruned = prune_stale_leases(record, now_epoch=now)
        removed = record["leases"].pop(clean_slug, None)
        if removed is not None or pruned:
            record["updated_at_epoch"] = now
            atomic_write_json(j_path, record, mode=0o600)
        remaining = list(record["leases"].values())
        return {
            "ok": True,
            "released": removed is not None,
            "pruned_count": len(pruned),
            "endpoint_url": n_url,
            "endpoint_key": e_key,
            "remaining_leases": remaining,
        }


def heartbeat_lease(
    endpoint_url: str,
    *,
    session_slug: str,
    model_alias: Optional[str] = None,
    consumer_pid: Any = _UNSET,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Refreshes `heartbeat_epoch` (and optional `model_alias`/`consumer_pid`) for an active lease."""
    clean_slug = str(session_slug or "").strip()
    if not clean_slug or not str(endpoint_url or "").strip():
        return {"ok": False, "updated": False}

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (norm_url, endpoint_key, json_path):
        now = time.time()
        record, was_corrupt, corrupt_err, _ = _read_record_unlocked(json_path, quarantine_on_corrupt=False)
        if was_corrupt:
            return {"ok": False, "updated": False, "corrupt": True, "error": corrupt_err}
        if record is None:
            return {"ok": True, "updated": False, "endpoint_url": norm_url}

        record, pruned = prune_stale_leases(record, now_epoch=now)
        entry = record["leases"].get(clean_slug)
        if not isinstance(entry, dict):
            if pruned:
                atomic_write_json(json_path, record, mode=0o600)
            return {
                "ok": True,
                "updated": False,
                "status": record.get("status", "active"),
                "endpoint_url": norm_url,
                "pruned_count": len(pruned),
            }

        entry["heartbeat_epoch"] = now
        if model_alias and str(model_alias).strip():
            entry["model_alias"] = str(model_alias).strip()
            record["active_model"] = str(model_alias).strip()
        if consumer_pid is not _UNSET:
            entry["consumer_pid"] = consumer_pid
        record["updated_at_epoch"] = now
        atomic_write_json(json_path, record, mode=0o600)
        return {
            "ok": True,
            "updated": True,
            "status": record.get("status", "active"),
            "endpoint_url": norm_url,
            "heartbeat_epoch": now,
            "pruned_count": len(pruned),
        }


def rebind_session_lease(
    endpoint_url: str,
    *,
    old_session_slug: str,
    new_session_slug: str,
    consumer_pid: Any = _UNSET,
    model_alias: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Migrates an active lease (and owner_session_slug if matching) across `/new` or `/resume`
    slug transitions while preserving `owner_daemon_pid` and `daemon_session_slug`.
    """
    old_slug = str(old_session_slug or "").strip()
    new_slug = str(new_session_slug or "").strip()
    if not old_slug or not new_slug or old_slug == new_slug:
        return {"ok": True, "rebound": False}

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (norm_url, endpoint_key, json_path):
        now = time.time()
        record, was_corrupt, corrupt_err, _ = _read_record_unlocked(json_path, quarantine_on_corrupt=False)
        if was_corrupt:
            return {"ok": False, "rebound": False, "corrupt": True, "error": corrupt_err}
        if record is None:
            return {"ok": True, "rebound": False, "endpoint_url": norm_url}

        record, _ = prune_stale_leases(record, now_epoch=now)
        old_entry = record["leases"].pop(old_slug, None)
        was_owner = record.get("owner_session_slug") == old_slug
        if was_owner:
            # Preserve daemon_session_slug so terminate_directory_daemon targets original headless_<slug>
            if not record.get("daemon_session_slug"):
                record["daemon_session_slug"] = old_slug
            record["owner_session_slug"] = new_slug

        if isinstance(old_entry, dict) or was_owner:
            base = dict(old_entry) if isinstance(old_entry, dict) else {}
            eff_pid = (
                base.get("consumer_pid", os.getpid())
                if consumer_pid is _UNSET
                else consumer_pid
            )
            record["leases"][new_slug] = {
                "lease_id": new_slug,
                "session_slug": new_slug,
                "role": "owner" if was_owner else str(base.get("role") or "borrower"),
                "consumer_type": str(base.get("consumer_type") or "cli"),
                "consumer_pid": eff_pid,
                "model_alias": str(model_alias or base.get("model_alias") or record.get("active_model") or "").strip(),
                "acquired_at_epoch": float(base.get("acquired_at_epoch") or now),
                "heartbeat_epoch": now,
                "ttl_sec": float(base.get("ttl_sec") or DEFAULT_LEASE_TTL_SEC),
            }
            record["updated_at_epoch"] = now
            atomic_write_json(json_path, record, mode=0o600)
            return {
                "ok": True,
                "rebound": True,
                "was_owner": was_owner,
                "endpoint_url": norm_url,
                "old_session_slug": old_slug,
                "new_session_slug": new_slug,
                "daemon_session_slug": record.get("daemon_session_slug"),
            }

        return {"ok": True, "rebound": False, "endpoint_url": norm_url}


def inspect_endpoint_leases(
    endpoint_url: str,
    *,
    viewer_session_slug: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
) -> Dict[str, Any]:
    """
    Inspects ownership and active leases for `endpoint_url`, deterministically pruning dead
    PIDs and expired non-PID heartbeats under `LOCK_EX` (`< 25 ms`).
    """
    norm_url, endpoint_key = compute_endpoint_lease_key(endpoint_url)
    leases_dir = resolve_leases_dir(env=env)
    json_path = leases_dir / f"{endpoint_key}.json"
    if not json_path.is_file():
        fb_dir = _resolve_fallback_workspace_leases_dir(env=env)
        fb_path = (fb_dir / f"{endpoint_key}.json") if fb_dir is not None else None
        if fb_path is not None and fb_path.is_file():
            now = time.time()
            record, was_corrupt, corrupt_err, _ = _read_record_unlocked(fb_path, quarantine_on_corrupt=False)
            if was_corrupt:
                return _build_inspection_summary(
                    None,
                    norm_url=norm_url,
                    endpoint_key=endpoint_key,
                    viewer_session_slug=viewer_session_slug,
                    corrupt=True,
                    corrupt_error=corrupt_err,
                    pid_alive_fn=pid_alive_fn,
                )
            if record is not None:
                record, pruned = prune_stale_leases(record, now_epoch=now, pid_alive_fn=pid_alive_fn)
                return _build_inspection_summary(
                    record,
                    norm_url=norm_url,
                    endpoint_key=endpoint_key,
                    viewer_session_slug=viewer_session_slug,
                    pruned_entries=pruned,
                    pid_alive_fn=pid_alive_fn,
                )
        return _build_inspection_summary(
            None,
            norm_url=norm_url,
            endpoint_key=endpoint_key,
            viewer_session_slug=viewer_session_slug,
            pid_alive_fn=pid_alive_fn,
        )

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (n_url, e_key, j_path):
        now = time.time()
        record, was_corrupt, corrupt_err, _ = _read_record_unlocked(j_path, quarantine_on_corrupt=False)
        if was_corrupt:
            return _build_inspection_summary(
                None,
                norm_url=n_url,
                endpoint_key=e_key,
                viewer_session_slug=viewer_session_slug,
                corrupt=True,
                corrupt_error=corrupt_err,
                pid_alive_fn=pid_alive_fn,
            )
        if record is None:
            return _build_inspection_summary(
                None,
                norm_url=n_url,
                endpoint_key=e_key,
                viewer_session_slug=viewer_session_slug,
                pid_alive_fn=pid_alive_fn,
            )
        record, pruned = prune_stale_leases(record, now_epoch=now, pid_alive_fn=pid_alive_fn)
        if pruned:
            atomic_write_json(j_path, record, mode=0o600)
        return _build_inspection_summary(
            record,
            norm_url=n_url,
            endpoint_key=e_key,
            viewer_session_slug=viewer_session_slug,
            pruned_entries=pruned,
            pid_alive_fn=pid_alive_fn,
        )


def _propagate_offline_to_registries(
    norm_url: str,
    *,
    actor_session_slug: str,
    reason: str,
    now_epoch: float,
    env: Optional[Mapping[str, str]] = None,
) -> List[str]:
    """Propagates `status='Offline'` & `offline_reason` to local session/standby registries pointing at `norm_url`."""
    eff_env = dict(env) if env is not None else None
    home_dir = resolve_platodoom_home(env=eff_env)
    candidate_files: List[Path] = []
    sessions_root = home_dir / "sessions"
    if sessions_root.is_dir():
        for child in sorted(sessions_root.iterdir()):
            if not child.is_dir():
                continue
            for fname in ("endpoint.json", "colab_endpoint.json"):
                fp = child / fname
                if fp.is_file():
                    candidate_files.append(fp)
    standby_ep = home_dir / "standby" / "endpoint.json"
    if standby_ep.is_file():
        candidate_files.append(standby_ep)

    updated_paths: List[str] = []
    for fp in candidate_files:
        try:
            raw = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict):
            continue
        file_url = normalize_lease_endpoint_url(str(raw.get("endpoint_url") or ""))
        if not file_url or file_url != norm_url:
            continue
        updated = dict(raw)
        updated["status"] = "Offline"
        updated["offline_reason"] = reason
        updated["forced_offline_by"] = actor_session_slug
        updated["forced_offline_at_epoch"] = now_epoch
        updated["daemon_pid"] = None
        updated["owned_daemon_pid"] = None
        updated["updated_at_epoch"] = now_epoch
        try:
            atomic_write_json(fp, updated, mode=0o600)
            updated_paths.append(str(fp))
        except Exception:
            continue
    return updated_paths


def mark_endpoint_forced_offline(
    endpoint_url: str,
    *,
    actor_session_slug: str,
    reason: str,
    propagate_registries: bool = True,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Atomically marks `endpoint_url` offline in the lease registry, clears all active leases,
    and propagates Offline status + reason to referencing session/standby registries.
    """
    actor = str(actor_session_slug or "").strip() or "operator"
    clean_reason = str(reason or f"Endpoint shut down by {actor}.").strip()
    now = time.time()

    with _locked_endpoint_lease_file(endpoint_url, env=env) as (norm_url, endpoint_key, json_path):
        record, _, _, _ = _read_record_unlocked(json_path, quarantine_on_corrupt=True)
        if record is None:
            record = _make_empty_record(norm_url, endpoint_key, now_epoch=now)
        cleared_leases = list((record.get("leases") or {}).values()) if isinstance(record.get("leases"), dict) else []
        record["status"] = "offline"
        record["offline_reason"] = clean_reason
        record["forced_offline_by"] = actor
        record["forced_offline_at_epoch"] = now
        record["owner_daemon_pid"] = None
        record["leases"] = {}
        record["updated_at_epoch"] = now
        atomic_write_json(json_path, record, mode=0o600)

    propagated: List[str] = []
    if propagate_registries:
        propagated = _propagate_offline_to_registries(
            norm_url,
            actor_session_slug=actor,
            reason=clean_reason,
            now_epoch=now,
            env=env,
        )

    return {
        "ok": True,
        "status": "offline",
        "endpoint_url": norm_url,
        "endpoint_key": endpoint_key,
        "forced_offline_by": actor,
        "offline_reason": clean_reason,
        "cleared_lease_count": len(cleared_leases),
        "propagated_paths": propagated,
    }


def migrate_endpoint_leases(
    old_endpoint_url: str,
    new_endpoint_url: str,
    *,
    actor_session_slug: str = "keepalive",
    env: Optional[Mapping[str, str]] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
) -> Dict[str, Any]:
    """
    Atomically migrates live leases & owner metadata from `old_endpoint_url` to
    `new_endpoint_url` after a tunnel URL rotation, locking both lease files in
    sorted `endpoint_key` order to prevent deadlocks and writing a forwarding
    pointer (`rotated_to_endpoint_url`) into the old lease record.
    """
    old_norm, old_key = compute_endpoint_lease_key(old_endpoint_url)
    new_norm, new_key = compute_endpoint_lease_key(new_endpoint_url)
    actor = str(actor_session_slug or "keepalive").strip() or "keepalive"

    if old_norm == new_norm or old_key == new_key:
        return {
            "ok": True,
            "migrated": False,
            "migrated_count": 0,
            "old_endpoint_url": old_norm,
            "new_endpoint_url": new_norm,
        }

    if old_key < new_key:
        first_url, second_url = old_norm, new_norm
    else:
        first_url, second_url = new_norm, old_norm

    with _locked_endpoint_lease_file(first_url, env=env) as (f_norm, f_key, f_path):
        with _locked_endpoint_lease_file(second_url, env=env) as (s_norm, s_key, s_path):
            if f_key == old_key:
                old_path, new_path = f_path, s_path
            else:
                old_path, new_path = s_path, f_path

            now = time.time()
            old_rec, _, _, _ = _read_record_unlocked(old_path, quarantine_on_corrupt=True)
            new_rec, _, _, _ = _read_record_unlocked(new_path, quarantine_on_corrupt=True)

            if old_rec is None:
                old_rec = _make_empty_record(old_norm, old_key, now_epoch=now)
            if new_rec is None:
                new_rec = _make_empty_record(new_norm, new_key, now_epoch=now)

            old_rec, _ = prune_stale_leases(old_rec, now_epoch=now, pid_alive_fn=pid_alive_fn)
            new_rec, _ = prune_stale_leases(new_rec, now_epoch=now, pid_alive_fn=pid_alive_fn)

            for meta_key in (
                "owner_session_slug",
                "owner_pid",
                "owner_daemon_pid",
                "daemon_session_slug",
                "owner_workspace_dir",
                "launch_mode",
                "gpu_tier",
                "active_model",
            ):
                if old_rec.get(meta_key) is not None and not new_rec.get(meta_key):
                    new_rec[meta_key] = old_rec.get(meta_key)

            old_leases = old_rec.get("leases") if isinstance(old_rec.get("leases"), dict) else {}
            new_leases = dict(new_rec.get("leases") or {}) if isinstance(new_rec.get("leases"), dict) else {}

            migrated_count = 0
            for lease_key, entry in old_leases.items():
                if not isinstance(entry, dict):
                    continue
                copied = dict(entry)
                copied["heartbeat_epoch"] = max(float(copied.get("heartbeat_epoch") or 0.0), now)
                existing = new_leases.get(lease_key)
                if not isinstance(existing, dict) or float(existing.get("heartbeat_epoch") or 0.0) < copied["heartbeat_epoch"]:
                    new_leases[str(lease_key)] = copied
                migrated_count += 1

            new_rec["leases"] = new_leases
            new_rec["status"] = "active"
            new_rec["offline_reason"] = None
            new_rec["rotated_from_endpoint_url"] = old_norm
            new_rec["rotated_at_epoch"] = now
            new_rec["updated_at_epoch"] = now

            old_rec["status"] = "rotated"
            old_rec["rotated_to_endpoint_url"] = new_norm
            old_rec["rotated_at_epoch"] = now
            old_rec["rotated_by"] = actor
            old_rec["leases"] = {}
            old_rec["updated_at_epoch"] = now

            # Write target lease record first so readers following the forwarding link always see live leases.
            atomic_write_json(new_path, new_rec, mode=0o600)
            atomic_write_json(old_path, old_rec, mode=0o600)

    return {
        "ok": True,
        "migrated": True,
        "migrated_count": migrated_count,
        "old_endpoint_url": old_norm,
        "new_endpoint_url": new_norm,
        "rotated_at_epoch": now,
    }


def resolve_rotated_endpoint_url(
    endpoint_url: str,
    *,
    max_hops: int = 4,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[str]:
    """
    Follows `rotated_to_endpoint_url` forwarding links up to `max_hops` (cycle-safe)
    to resolve the current live endpoint URL after one or more tunnel rotations.
    Returns `None` if `endpoint_url` has not been rotated.
    """
    current = normalize_lease_endpoint_url(endpoint_url)
    if not current:
        return None
    leases_dir = resolve_leases_dir(env=env)
    visited = {current}
    resolved: Optional[str] = None
    hops = max(1, int(max_hops))

    for _ in range(hops):
        try:
            _, key = compute_endpoint_lease_key(current)
        except ValueError:
            break
        json_path = leases_dir / f"{key}.json"
        if not json_path.is_file():
            break
        with _locked_endpoint_lease_file(current, env=env) as (_, _, locked_path):
            rec, was_corrupt, _, _ = _read_record_unlocked(locked_path, quarantine_on_corrupt=False)
        if was_corrupt or not isinstance(rec, dict):
            break
        raw_next = rec.get("rotated_to_endpoint_url")
        if not isinstance(raw_next, str) or not raw_next.strip():
            break
        nxt = normalize_lease_endpoint_url(raw_next)
        if not nxt or nxt in visited:
            break
        visited.add(nxt)
        current = nxt
        resolved = nxt

    return resolved


def list_all_endpoint_leases(
    *,
    env: Optional[Mapping[str, str]] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
) -> Dict[str, Dict[str, Any]]:
    """Scans user-global and workspace-fallback `leases/*.json` returning `{normalized_endpoint_url: summary}`."""
    leases_dirs: List[Path] = [resolve_leases_dir(env=env)]
    fb_dir = _resolve_fallback_workspace_leases_dir(env=env)
    if fb_dir is not None:
        leases_dirs.append(fb_dir)
    out: Dict[str, Dict[str, Any]] = {}
    for leases_dir in leases_dirs:
        if not leases_dir.is_dir():
            continue
        for fp in sorted(leases_dir.glob("*.json")):
            if ".corrupt." in fp.name:
                continue
            try:
                raw = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(raw, dict):
                continue
            ep_url = str(raw.get("endpoint_url") or "").strip()
            if not ep_url:
                continue
            try:
                info = inspect_endpoint_leases(ep_url, env=env, pid_alive_fn=pid_alive_fn)
                norm = info["endpoint_url"]
                prev = out.get(norm)
                if prev is None or int(info.get("active_lease_count") or 0) > int(prev.get("active_lease_count") or 0):
                    out[norm] = info
            except Exception:
                continue
    return out


def register_vllm_endpoint_presence(
    endpoint_url: str,
    *,
    session_slug: str,
    model_alias: str = "",
    gpu_tier: Optional[str] = None,
    launch_mode: Optional[str] = None,
    daemon_pid: Optional[int] = None,
    workspace_dir: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Atomically ensures an active endpoint record exists in `<platodoom_home>/leases/`
    so Plane 3 (`_probe_plane3_vllm`) authoritatively tracks a booted vLLM server
    without fabricating a consumer lease (preserves any existing leases).
    """
    clean_slug = str(session_slug or "").strip() or "colab_vllm"
    with _locked_endpoint_lease_file(endpoint_url, env=env) as (norm_url, endpoint_key, json_path):
        now = time.time()
        record, _, _, _ = _read_record_unlocked(json_path, quarantine_on_corrupt=True)
        if record is None:
            record = _make_empty_record(norm_url, endpoint_key, now_epoch=now)
        record["status"] = "active"
        record["offline_reason"] = None
        record["forced_offline_by"] = None
        record["forced_offline_at_epoch"] = None
        if not record.get("owner_session_slug"):
            record["owner_session_slug"] = clean_slug
        if not record.get("daemon_session_slug"):
            record["daemon_session_slug"] = clean_slug
        if daemon_pid is not None and isinstance(daemon_pid, int) and not isinstance(daemon_pid, bool) and daemon_pid > 1:
            record["owner_daemon_pid"] = int(daemon_pid)
        elif daemon_pid is None and launch_mode in ("manual", "oneshot"):
            record["owner_daemon_pid"] = None
        if launch_mode and str(launch_mode).strip():
            record["launch_mode"] = str(launch_mode).strip().lower()
        if gpu_tier and str(gpu_tier).strip():
            record["gpu_tier"] = str(gpu_tier).strip()
        if model_alias and str(model_alias).strip():
            record["active_model"] = str(model_alias).strip()
        if workspace_dir is not None and str(workspace_dir).strip():
            record["owner_workspace_dir"] = str(Path(workspace_dir).expanduser().resolve())
        record["updated_at_epoch"] = now
        atomic_write_json(json_path, record, mode=0o600)
        return _build_inspection_summary(
            record,
            norm_url=norm_url,
            endpoint_key=endpoint_key,
            viewer_session_slug=clean_slug,
        )


# ---------------------------------------------------------------------------
# Cross-Process 4-Plane 1-GPU Exclusivity Lock (FS-050 §3.7.1, §3.7.2, B-09, EC-20)
# ---------------------------------------------------------------------------

COLAB_GPU_LOCK_SCHEMA_VERSION: int = 1
COLAB_GPU_BUSY_CODE: str = "COLAB_GPU_BUSY"
PLANE1_HEARTBEAT_STALE_SEC: float = 45.0
PLANE1_ACTIVE_JSON_PATHS: Tuple[Tuple[str, str], ...] = (
    ("image_studio", "image_studio/session/active.json"),
    ("voice_studio", "voice_studio/session/active.json"),
    ("direct_studio", "direct_studio/session/active.json"),
)
PLANE1_TERMINAL_STATES: FrozenSet[str] = frozenset(
    {"offline", "error", "completed", "cancelled", "stopped", "idle", "stale"}
)
PLANE3_HEALTH_TIMEOUT_SEC: float = 3.0
FOUR_PLANE_CHECK_BUDGET_SEC: float = 4.0
FOUR_PLANE_REMOTE_DEADLINE_SEC: float = 3.5
DEFAULT_OPEN_TAB_BOOT_GRACE_SEC: float = 120.0

_PLANE1_NOTEBOOK_DEFAULTS: Dict[str, str] = {
    "image_studio": "Qwen_Image_2_1_Studio.ipynb",
    "voice_studio": "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb",
    "direct_studio": "MiniMax_H3_Direct_Studio.ipynb",
}


class ColabGPUBusyError(RuntimeError):
    """Fail-fast HTTP 409 / CLI exit 4 error raised when any of the 4 GPU planes is occupied."""

    def __init__(
        self,
        message: str,
        *,
        blocking_plane: str,
        holder: Optional[Mapping[str, Any]] = None,
        remediation: str = "",
        stale_local_lock_preserved: bool = False,
        planes: Optional[Mapping[str, Any]] = None,
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self.code: str = COLAB_GPU_BUSY_CODE
        self.status_code: int = 409
        self.blocking_plane: str = str(blocking_plane or "plane4_local_lock")
        self.holder: Dict[str, Any] = dict(holder) if isinstance(holder, Mapping) else {}
        self.remediation: str = (
            str(remediation or "").strip()
            or "Wait for the active Colab GPU session to finish or stop it cleanly before starting another."
        )
        self.message: str = str(message or f"Colab GPU is busy on {self.blocking_plane}.")
        merged_details: Dict[str, Any] = {
            "blocking_plane": self.blocking_plane,
            "holder": dict(self.holder),
            "remediation": self.remediation,
            "stale_local_lock_preserved": bool(stale_local_lock_preserved),
        }
        if isinstance(planes, Mapping):
            merged_details["planes"] = dict(planes)
        if isinstance(details, Mapping):
            for k, v in details.items():
                merged_details.setdefault(str(k), v)
        self.details: Dict[str, Any] = merged_details
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": False,
            "error_code": self.code,
            "status_code": self.status_code,
            "blocking_plane": self.blocking_plane,
            "holder": dict(self.holder),
            "remediation": self.remediation,
            "message": self.message,
            "details": dict(self.details),
        }


def _utc_iso_now(epoch: Optional[float] = None) -> str:
    ts = float(epoch) if epoch is not None else time.time()
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _parse_utc_iso_epoch(raw: Any) -> Optional[float]:
    """Parses ISO-8601 UTC timestamps (`...Z` or `+00:00`) or finite numeric epochs into float seconds."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return val if math.isfinite(val) and val > 0.0 else None
    text = str(raw).strip()
    if not text:
        return None
    try:
        num = float(text)
        if math.isfinite(num) and num > 0.0:
            return num
    except ValueError:
        pass
    try:
        iso_text = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
        dt = datetime.fromisoformat(iso_text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        val = dt.timestamp()
        return val if math.isfinite(val) else None
    except Exception:
        return None


def endpoint_url_to_origin(raw_url: str) -> str:
    """Strips `/v1`, `/v1/chat/completions`, `/chat/completions`, or `/health` to get the HTTP origin base."""
    cleaned = str(raw_url or "").strip().rstrip("/")
    for suffix in ("/v1/chat/completions", "/chat/completions", "/v1/models", "/v1", "/health"):
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)].rstrip("/")
            break
    return cleaned


def resolve_colab_gpu_lock_paths(env: Optional[Mapping[str, str]] = None) -> Tuple[Path, Path]:
    """Resolves `<user_platodoom_home>/locks/colab_gpu_session.{lock,json}` ensuring `0o700` dir perms."""
    eff_env = dict(env) if env is not None else None
    home_dir = resolve_user_platodoom_home(env=eff_env)
    locks_dir = home_dir / "locks"
    try:
        home_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(home_dir), 0o700)
        locks_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(str(locks_dir), 0o700)
    except OSError:
        pass
    return locks_dir / "colab_gpu_session.lock", locks_dir / "colab_gpu_session.json"


@contextmanager
def _locked_colab_gpu_session_file(
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Iterator[Tuple[Path, Path]]:
    lock_path, json_path = resolve_colab_gpu_lock_paths(env=env)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)
        except (AttributeError, OSError):
            pass
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield lock_path, json_path
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _read_colab_gpu_lock_record_unlocked(json_path: Path) -> Optional[Dict[str, Any]]:
    if not json_path.is_file():
        return None
    try:
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("session_id"):
            return raw
    except Exception:
        return None
    return None


def _resolve_open_tab_boot_grace_sec(env: Optional[Mapping[str, str]] = None) -> float:
    src_env = env if env is not None else os.environ
    raw = str(src_env.get("PLATODOOM_OPEN_TAB_GRACE_SEC") or "").strip()
    if raw:
        try:
            val = float(raw)
            if math.isfinite(val) and val >= 0.0:
                return val
        except ValueError:
            pass
    return DEFAULT_OPEN_TAB_BOOT_GRACE_SEC


def _resolve_bearer_token_for_endpoint(
    norm_url: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[str]:
    """
    Looks up the Bearer token associated with `norm_url` from local session/standby
    registries or environment without ever logging or returning secrets in errors.
    """
    eff_env = dict(env) if env is not None else None
    src_env = eff_env if eff_env is not None else os.environ

    homes: List[Path] = []
    seen_homes: Set[str] = set()
    for candidate_home in (resolve_platodoom_home(env=eff_env), resolve_user_platodoom_home(env=eff_env)):
        try:
            key = str(candidate_home.resolve())
        except OSError:
            key = str(candidate_home)
        if key not in seen_homes:
            seen_homes.add(key)
            homes.append(candidate_home)

    candidate_files: List[Path] = []
    for home_dir in homes:
        sessions_root = home_dir / "sessions"
        if sessions_root.is_dir():
            for child in sorted(sessions_root.iterdir()):
                if not child.is_dir():
                    continue
                for fname in ("endpoint.json", "colab_endpoint.json"):
                    fp = child / fname
                    if fp.is_file():
                        candidate_files.append(fp)
        standby_ep = home_dir / "standby" / "endpoint.json"
        if standby_ep.is_file():
            candidate_files.append(standby_ep)

    for fp in candidate_files:
        try:
            raw = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict):
            continue
        file_url = normalize_lease_endpoint_url(str(raw.get("endpoint_url") or ""))
        if not file_url or file_url != norm_url:
            continue
        for tok_key in ("bearer_token", "tunnel_token", "api_key"):
            tok = str(raw.get(tok_key) or "").strip()
            if tok and tok.upper() != "EMPTY":
                return tok

    for env_key in ("PLATODOOM_TUNNEL_TOKEN", "SANDCASTLE_VLLM_API_KEY"):
        tok = str(src_env.get(env_key) or "").strip()
        if tok and tok.upper() != "EMPTY":
            return tok
    return None


def _probe_vllm_endpoint_health(
    endpoint_url: str,
    *,
    bearer_token: Optional[str] = None,
    timeout_sec: float = PLANE3_HEALTH_TIMEOUT_SEC,
) -> Dict[str, Any]:
    """
    Bounded `GET <origin>/health` probe (`<= 3.0 s`).
    Treats HTTP 401/403 from an active supervisor as LIVE (`auth_protected_live=True`)
    because `curation/colab_server.py` enforces Bearer auth before serving `/health`.
    """
    t0 = time.perf_counter()
    origin = endpoint_url_to_origin(endpoint_url)
    health_url = f"{origin}/health" if origin else ""
    if not health_url:
        return {
            "live": False,
            "http_status": 0,
            "auth_protected_live": False,
            "status": "invalid_url",
            "error": "empty endpoint_url",
            "latency_ms": 0.0,
            "health_url": health_url,
        }

    eff_timeout = min(max(0.2, float(timeout_sec)), PLANE3_HEALTH_TIMEOUT_SEC)
    headers: Dict[str, str] = {
        "Accept": "application/json",
        "ngrok-skip-browser-warning": "true",
        "User-Agent": "platodoom-4plane-lock/1.0",
    }
    if bearer_token and str(bearer_token).strip():
        headers["Authorization"] = f"Bearer {str(bearer_token).strip()}"

    req = urllib.request.Request(health_url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=eff_timeout) as resp:
            code = int(getattr(resp, "status", 200) or 200)
            raw_body = resp.read(65536).decode("utf-8", errors="replace")
        body: Dict[str, Any] = {}
        try:
            parsed = json.loads(raw_body)
            if isinstance(parsed, dict):
                body = parsed
        except Exception:
            body = {}
        status_str = str(body.get("status") or "ok").strip().lower()
        live = status_str not in ("offline", "shutting_down", "stopped")
        return {
            "live": live,
            "http_status": code,
            "auth_protected_live": False,
            "status": status_str or "ok",
            "error": None,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "health_url": health_url,
        }
    except urllib.error.HTTPError as http_err:
        code = int(getattr(http_err, "code", 0) or 0)
        raw_body = ""
        try:
            raw_body = http_err.read(65536).decode("utf-8", errors="replace")
        except Exception:
            pass
        body = {}
        try:
            parsed = json.loads(raw_body)
            if isinstance(parsed, dict):
                body = parsed
        except Exception:
            body = {}
        status_str = str(body.get("status") or "").strip().lower()
        if code in (401, 403):
            return {
                "live": True,
                "http_status": code,
                "auth_protected_live": True,
                "status": "auth_protected",
                "error": None,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "health_url": health_url,
            }
        if code == 503 and (
            status_str in ("switching", "warming", "loading")
            or int(body.get("inflight_requests") or 0) > 0
        ):
            return {
                "live": True,
                "http_status": code,
                "auth_protected_live": False,
                "status": status_str or "switching",
                "error": None,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "health_url": health_url,
            }
        return {
            "live": False,
            "http_status": code,
            "auth_protected_live": False,
            "status": status_str or f"http_{code}",
            "error": f"HTTP {code}",
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "health_url": health_url,
        }
    except Exception as exc:
        return {
            "live": False,
            "http_status": 0,
            "auth_protected_live": False,
            "status": "unreachable",
            "error": str(exc),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "health_url": health_url,
        }


def _invoke_health_probe_fn(
    probe_fn: Callable[..., Any],
    endpoint_url: str,
    *,
    bearer_token: Optional[str],
    timeout_sec: float,
) -> Dict[str, Any]:
    """Invokes default or caller-injected `health_probe_fn` with normalized dict output."""
    try:
        sig = inspect.signature(probe_fn)
        params = sig.parameters
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        kwargs: Dict[str, Any] = {}
        if has_var_kw or "bearer_token" in params:
            kwargs["bearer_token"] = bearer_token
        if has_var_kw or "timeout_sec" in params:
            kwargs["timeout_sec"] = timeout_sec
        res = probe_fn(endpoint_url, **kwargs)
    except Exception:
        res = probe_fn(endpoint_url)

    if isinstance(res, Mapping):
        out = dict(res)
        out.setdefault("live", bool(out.get("ok", False)))
        out.setdefault("http_status", 200 if out["live"] else 0)
        out.setdefault("auth_protected_live", False)
        out.setdefault("status", "ok" if out["live"] else "unreachable")
        return out
    live_bool = bool(res)
    return {
        "live": live_bool,
        "http_status": 200 if live_bool else 0,
        "auth_protected_live": False,
        "status": "ok" if live_bool else "unreachable",
        "error": None if live_bool else "unreachable",
    }


def _probe_local_flock_held(lock_path: Path) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """
    Non-destructively probes whether another process holds an OS `fcntl.flock` on `lock_path`.
    Never creates, truncates, or deletes `lock_path`.
    """
    if not lock_path.is_file():
        return False, None
    fd: Optional[int] = None
    try:
        fd = os.open(str(lock_path), os.O_RDWR)
    except OSError:
        try:
            fd = os.open(str(lock_path), os.O_RDONLY)
        except OSError:
            return False, None

    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK):
                holder: Dict[str, Any] = {"lock_path": str(lock_path)}
                try:
                    raw = lock_path.read_text(encoding="utf-8", errors="replace").strip()
                    if raw:
                        parsed = json.loads(raw)
                        if isinstance(parsed, dict):
                            holder.update(parsed)
                except Exception:
                    pass
                return True, holder
            return False, None
        else:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            return False, None
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass


def _probe_plane1_gcs_active(
    *,
    gcs: Any,
    now_epoch: float,
) -> Dict[str, Any]:
    """
    Plane 1: Parallel GCS inspection of `image_studio/session/active.json`,
    `voice_studio/session/active.json`, and `direct_studio/session/active.json`.
    Missing objects (`None`) are idle; live iff non-terminal state AND heartbeat age <= 45.0 s.
    """
    if gcs is None or not callable(getattr(gcs, "get_json", None)):
        return {
            "busy": False,
            "holder": None,
            "remediation": "",
            "records": {},
            "skipped": True,
        }

    records: Dict[str, Optional[Dict[str, Any]]] = {}

    def _read_one(path: str) -> Optional[Dict[str, Any]]:
        try:
            try:
                data = gcs.get_json(path, default=None)
            except TypeError:
                data = gcs.get_json(path)
            if isinstance(data, tuple) and len(data) >= 1:
                data = data[0]
            return dict(data) if isinstance(data, Mapping) else None
        except FileNotFoundError:
            return None
        except Exception as exc:
            logger.debug("Plane 1 GCS read error for %s: %s", path, exc)
            return None

    pool = ThreadPoolExecutor(max_workers=len(PLANE1_ACTIVE_JSON_PATHS))
    try:
        fut_map: Dict[str, Future[Optional[Dict[str, Any]]]] = {
            path: pool.submit(_read_one, path) for _, path in PLANE1_ACTIVE_JSON_PATHS
        }
        wait(list(fut_map.values()), timeout=min(PLANE3_HEALTH_TIMEOUT_SEC, FOUR_PLANE_REMOTE_DEADLINE_SEC))
        for _, path in PLANE1_ACTIVE_JSON_PATHS:
            fut = fut_map[path]
            if fut.done() and not fut.cancelled():
                try:
                    records[path] = fut.result()
                except Exception:
                    records[path] = None
            else:
                records[path] = None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    for studio_kind, path in PLANE1_ACTIVE_JSON_PATHS:
        rec = records.get(path)
        if not isinstance(rec, Mapping):
            continue
        state = str(rec.get("state") or rec.get("status") or "").strip().lower()
        if not state or state in PLANE1_TERMINAL_STATES:
            continue
        ts_raw = rec.get("updated_at") or rec.get("heartbeat_at") or rec.get("started_at")
        ts_epoch = _parse_utc_iso_epoch(ts_raw)
        if ts_epoch is None:
            continue
        age_sec = max(0.0, float(now_epoch) - ts_epoch)
        if age_sec <= PLANE1_HEARTBEAT_STALE_SEC:
            nb_name = str(rec.get("notebook_name") or _PLANE1_NOTEBOOK_DEFAULTS.get(studio_kind) or studio_kind)
            holder = {
                "plane": "plane1_gcs_active",
                "studio_kind": studio_kind,
                "notebook_name": nb_name,
                "remote_state_ref": path,
                "session_id": rec.get("session_id"),
                "state": state,
                "updated_at": ts_raw,
                "age_sec": round(age_sec, 2),
                "gpu_name": rec.get("gpu_name"),
            }
            remediation = (
                f"Active Colab studio '{studio_kind}' ({nb_name}, state='{state}', heartbeat {age_sec:.1f}s ago) "
                f"is live in GCS '{path}'. Wait for it to finish and run runtime.unassign() or stop it cleanly first."
            )
            return {
                "busy": True,
                "holder": holder,
                "remediation": remediation,
                "records": records,
                "skipped": False,
            }

    return {
        "busy": False,
        "holder": None,
        "remediation": "",
        "records": records,
        "skipped": False,
    }


def _probe_plane2_batch(
    *,
    gcs: Any,
    env: Optional[Mapping[str, str]],
    config: Optional[Mapping[str, Any]],
    now_epoch: float,
    ignore_local_lock_paths: Sequence[Any] = (),
) -> Dict[str, Any]:
    """
    Plane 2: Checks all 3 FIFO queue scopes (`queue/episodes/`, `queue/swap/`,
    `platodoomsocial/queue/`) via `inspect_queues_demand(..., queue_scope="all")`
    for unexpired `CLAIMED`/`RENDERING`/`POST_PROCESSING` leases AND non-blocking
    OS `fcntl.flock` probes on `batch_orchestrator.lock` and `batch_supervisor_{episodes,swap}.lock`.
    """
    eff_env = dict(env) if env is not None else None
    ignore_resolved: Set[str] = set()
    for p in ignore_local_lock_paths or ():
        if not p:
            continue
        try:
            ignore_resolved.add(str(Path(p).expanduser().resolve()))
        except OSError:
            ignore_resolved.add(str(Path(p).expanduser()))

    candidate_locks: List[Tuple[str, Path]] = []
    if isinstance(config, Mapping):
        batch_cfg = config.get("batch")
        if isinstance(batch_cfg, Mapping):
            raw_cron_lock = str(batch_cfg.get("cron_lock_path") or "").strip()
            if raw_cron_lock:
                candidate_locks.append(("batch_orchestrator", Path(raw_cron_lock).expanduser()))

    user_home = resolve_user_platodoom_home(env=eff_env)
    ws_home = resolve_platodoom_home(env=eff_env)
    for base_home in (user_home, ws_home):
        locks_dir = base_home / "locks"
        candidate_locks.append(("batch_orchestrator", locks_dir / "batch_orchestrator.lock"))
        candidate_locks.append(("batch_supervisor_episodes", locks_dir / "batch_supervisor_episodes.lock"))
        candidate_locks.append(("batch_supervisor_swap", locks_dir / "batch_supervisor_swap.lock"))

    seen_lock_paths: Set[str] = set()
    local_locks_status: Dict[str, Any] = {}
    held_lock_holder: Optional[Dict[str, Any]] = None
    held_lock_name: Optional[str] = None

    for label, lp in candidate_locks:
        try:
            resolved_str = str(lp.resolve())
        except OSError:
            resolved_str = str(lp)
        if resolved_str in seen_lock_paths or resolved_str in ignore_resolved:
            continue
        seen_lock_paths.add(resolved_str)
        is_held, meta = _probe_local_flock_held(lp)
        local_locks_status[resolved_str] = {"label": label, "held": is_held, "holder": meta}
        if is_held and held_lock_holder is None:
            held_lock_name = label
            held_lock_holder = dict(meta or {})
            held_lock_holder.setdefault("lock_label", label)
            held_lock_holder.setdefault("lock_path", resolved_str)

    demand: Optional[Dict[str, Any]] = None
    gcs_busy_holder: Optional[Dict[str, Any]] = None
    if gcs is not None and callable(getattr(gcs, "list_objects", None)):
        from platodoom.batch_queue import inspect_queues_demand

        demand = inspect_queues_demand(gcs, now_epoch=now_epoch, queue_scope="all")
        for qk in ("episodes", "swap"):
            qd = demand.get(qk) if isinstance(demand.get(qk), Mapping) else {}
            active_leased = int(qd.get("active_leased_count") or 0)
            if active_leased > 0:
                gcs_busy_holder = {
                    "plane": "plane2_batch_queue",
                    "source": "gcs_active_lease",
                    "queue_kind": qk,
                    "active_leased_count": active_leased,
                    "queued_count": int(qd.get("queued_count") or 0),
                    "notebook_name": (
                        "MiniMax_H3_Episode_Batch.ipynb"
                        if qk == "episodes"
                        else "MiniMax_H3_Character_Swap_Batch.ipynb"
                    ),
                    "remote_state_ref": f"queue/{qk}/",
                }
                break

    if gcs_busy_holder is not None:
        qk = gcs_busy_holder["queue_kind"]
        remediation = (
            f"FIFO batch queue '{qk}' has {gcs_busy_holder['active_leased_count']} unexpired active GPU lease(s) "
            f"(CLAIMED/RENDERING/POST_PROCESSING). Wait for the batch notebook to finish and release its lease."
        )
        return {
            "busy": True,
            "holder": gcs_busy_holder,
            "remediation": remediation,
            "demand": demand,
            "local_locks": local_locks_status,
        }

    if held_lock_holder is not None:
        remediation = (
            f"Local batch lock '{held_lock_name}' ({held_lock_holder.get('lock_path')}) is actively held "
            "by another batch orchestrator or supervisor process. Wait for that batch session to finish."
        )
        held_lock_holder["plane"] = "plane2_batch_queue"
        held_lock_holder["source"] = "local_flock"
        return {
            "busy": True,
            "holder": held_lock_holder,
            "remediation": remediation,
            "demand": demand,
            "local_locks": local_locks_status,
        }

    return {
        "busy": False,
        "holder": None,
        "remediation": "",
        "demand": demand,
        "local_locks": local_locks_status,
    }


def _probe_plane3_vllm(
    *,
    env: Optional[Mapping[str, str]],
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    ignore_vllm_endpoint_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Plane 3: Enumerates `<platodoom_home>/leases/` via `list_all_endpoint_leases()`,
    probes `GET <origin>/health` (`<= 3.0 s`) concurrently for all non-offline/non-rotated
    endpoints, marks unreachable `0`-lease (and dead-daemon) records offline via
    `mark_endpoint_forced_offline()`, and flags live or actively-leased endpoints as busy.
    """
    all_leases = list_all_endpoint_leases(env=env, pid_alive_fn=pid_alive_fn)
    ignore_norm = normalize_lease_endpoint_url(ignore_vllm_endpoint_url or "")

    candidates: List[Tuple[str, Dict[str, Any]]] = []
    for norm_url, info in sorted(all_leases.items()):
        if not isinstance(info, Mapping):
            continue
        status_low = str(info.get("status") or "").strip().lower()
        if status_low in ("offline", "rotated"):
            continue
        if ignore_norm and norm_url == ignore_norm:
            continue
        candidates.append((norm_url, dict(info)))

    if not candidates:
        return {
            "busy": False,
            "holder": None,
            "remediation": "",
            "checked": [],
            "marked_offline": [],
        }

    probe_callable = health_probe_fn or _probe_vllm_endpoint_health

    def _probe_candidate(norm_url: str, info: Dict[str, Any]) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
        tok = _resolve_bearer_token_for_endpoint(norm_url, env=env)
        probe_res = _invoke_health_probe_fn(
            probe_callable,
            norm_url,
            bearer_token=tok,
            timeout_sec=PLANE3_HEALTH_TIMEOUT_SEC,
        )
        return norm_url, info, probe_res

    results: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []
    if len(candidates) == 1:
        results.append(_probe_candidate(candidates[0][0], candidates[0][1]))
    else:
        pool = ThreadPoolExecutor(max_workers=min(8, len(candidates)))
        try:
            futs = [pool.submit(_probe_candidate, u, info) for u, info in candidates]
            wait(futs, timeout=min(PLANE3_HEALTH_TIMEOUT_SEC + 0.3, FOUR_PLANE_REMOTE_DEADLINE_SEC))
            for idx, fut in enumerate(futs):
                u, info = candidates[idx]
                if fut.done() and not fut.cancelled():
                    try:
                        results.append(fut.result())
                        continue
                    except Exception as exc:
                        results.append(
                            (u, info, {"live": False, "http_status": 0, "status": "probe_error", "error": str(exc)})
                        )
                        continue
                results.append((u, info, {"live": False, "http_status": 0, "status": "timeout", "error": "timeout"}))
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    checked: List[Dict[str, Any]] = []
    marked_offline: List[str] = []
    busy_holder: Optional[Dict[str, Any]] = None
    busy_remediation = ""

    for norm_url, info, probe_res in results:
        is_live = bool(probe_res.get("live"))
        active_lease_count = int(info.get("active_lease_count") or 0)
        daemon_pid = info.get("owner_daemon_pid")
        daemon_alive = bool(
            isinstance(daemon_pid, int) and not isinstance(daemon_pid, bool) and pid_alive_fn(daemon_pid)
        )
        checked.append(
            {
                "endpoint_url": norm_url,
                "live": is_live,
                "http_status": int(probe_res.get("http_status") or 0),
                "auth_protected_live": bool(probe_res.get("auth_protected_live")),
                "status": str(probe_res.get("status") or ""),
                "active_lease_count": active_lease_count,
                "owner_daemon_pid": daemon_pid,
                "daemon_alive": daemon_alive,
            }
        )

        if is_live:
            if busy_holder is None:
                busy_holder = {
                    "plane": "plane3_vllm_endpoint",
                    "endpoint_url": norm_url,
                    "notebook_name": "serve_sandcastle_vllm.ipynb",
                    "owner_session_slug": info.get("owner_session_slug"),
                    "owner_pid": info.get("owner_pid"),
                    "owner_daemon_pid": daemon_pid,
                    "active_model": info.get("active_model"),
                    "active_lease_count": active_lease_count,
                    "http_status": int(probe_res.get("http_status") or 0),
                    "auth_protected_live": bool(probe_res.get("auth_protected_live")),
                    "health_status": str(probe_res.get("status") or "ok"),
                }
                busy_remediation = (
                    f"Colab vLLM serving endpoint '{norm_url}' is live "
                    f"(HTTP {busy_holder['http_status']}, active_leases={active_lease_count}). "
                    "Shut it down cleanly via POST /v1/internal/shutdown (unassign_runtime=true) "
                    "or `provision_colab_serving.py --terminate` before starting another Colab GPU session."
                )
        elif active_lease_count == 0 and not daemon_alive:
            try:
                mark_endpoint_forced_offline(
                    norm_url,
                    actor_session_slug="colab_gpu_lock",
                    reason="Unreachable with 0 local leases during 4-plane check",
                    env=env,
                )
                marked_offline.append(norm_url)
            except Exception as exc:
                logger.warning("Failed to mark unreachable 0-lease endpoint %s offline: %s", norm_url, exc)
        else:
            if busy_holder is None:
                reason_tag = "keepalive_daemon_alive_recovering" if daemon_alive else "active_local_leases_present"
                busy_holder = {
                    "plane": "plane3_vllm_endpoint",
                    "endpoint_url": norm_url,
                    "notebook_name": "serve_sandcastle_vllm.ipynb",
                    "owner_session_slug": info.get("owner_session_slug"),
                    "owner_pid": info.get("owner_pid"),
                    "owner_daemon_pid": daemon_pid,
                    "active_model": info.get("active_model"),
                    "active_lease_count": active_lease_count,
                    "daemon_alive": daemon_alive,
                    "health_status": reason_tag,
                }
                busy_remediation = (
                    f"Colab vLLM serving endpoint '{norm_url}' still has "
                    f"{'a live keepalive daemon (PID ' + str(daemon_pid) + ')' if daemon_alive else str(active_lease_count) + ' active local lease(s)'}. "
                    "Terminate the vLLM session cleanly before booting another Colab GPU."
                )

    return {
        "busy": busy_holder is not None,
        "holder": busy_holder,
        "remediation": busy_remediation,
        "checked": checked,
        "marked_offline": marked_offline,
    }


def _run_remote_planes_concurrently(
    *,
    gcs: Optional[Any],
    env: Optional[Mapping[str, str]],
    config: Optional[Mapping[str, Any]],
    now_epoch: float,
    pid_alive_fn: Callable[[Optional[int]], bool],
    health_probe_fn: Optional[Callable[..., Any]],
    ignore_local_lock_paths: Sequence[Any],
    ignore_vllm_endpoint_url: Optional[str],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """
    Executes Planes 1, 2, and 3 concurrently within `FOUR_PLANE_REMOTE_DEADLINE_SEC` (`3.5 s`)
    so the total 4-plane check strictly respects the `<= 4.0 s` wall-clock budget.
    """
    pool = ThreadPoolExecutor(max_workers=3)
    try:
        f_p1 = pool.submit(_probe_plane1_gcs_active, gcs=gcs, now_epoch=now_epoch)
        f_p2 = pool.submit(
            _probe_plane2_batch,
            gcs=gcs,
            env=env,
            config=config,
            now_epoch=now_epoch,
            ignore_local_lock_paths=ignore_local_lock_paths,
        )
        f_p3 = pool.submit(
            _probe_plane3_vllm,
            env=env,
            pid_alive_fn=pid_alive_fn,
            health_probe_fn=health_probe_fn,
            ignore_vllm_endpoint_url=ignore_vllm_endpoint_url,
        )
        wait([f_p1, f_p2, f_p3], timeout=FOUR_PLANE_REMOTE_DEADLINE_SEC)

        def _collect(fut: Future[Dict[str, Any]], plane_name: str, default_busy_on_timeout: bool) -> Dict[str, Any]:
            if fut.done() and not fut.cancelled():
                try:
                    return fut.result()
                except Exception as exc:
                    logger.warning("4-plane %s probe raised: %s", plane_name, exc)
                    return {
                        "busy": default_busy_on_timeout,
                        "holder": {"plane": plane_name, "error": str(exc)} if default_busy_on_timeout else None,
                        "remediation": f"{plane_name} probe failed: {exc}" if default_busy_on_timeout else "",
                        "error": str(exc),
                    }
            return {
                "busy": default_busy_on_timeout,
                "holder": {"plane": plane_name, "error": "probe_deadline_exceeded"} if default_busy_on_timeout else None,
                "remediation": (
                    f"{plane_name} probe exceeded {FOUR_PLANE_REMOTE_DEADLINE_SEC:.1f}s deadline; "
                    "refusing to launch a potentially conflicting Colab GPU."
                    if default_busy_on_timeout
                    else ""
                ),
                "timed_out": True,
            }

        p1 = _collect(f_p1, "plane1_gcs_active", default_busy_on_timeout=False)
        p2 = _collect(f_p2, "plane2_batch_queue", default_busy_on_timeout=False)
        p3 = _collect(f_p3, "plane3_vllm_endpoint", default_busy_on_timeout=False)
        return p1, p2, p3
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _first_busy_remote_plane(
    p1: Mapping[str, Any],
    p2: Mapping[str, Any],
    p3: Mapping[str, Any],
) -> Optional[Tuple[str, Dict[str, Any], str]]:
    for plane_key, res in (
        ("plane1_gcs_active", p1),
        ("plane2_batch_queue", p2),
        ("plane3_vllm_endpoint", p3),
    ):
        if bool(res.get("busy")):
            holder = dict(res.get("holder") or {}) if isinstance(res.get("holder"), Mapping) else {}
            remediation = str(res.get("remediation") or "").strip()
            return plane_key, holder, remediation
    return None


def _open_tab_terminal_verified_in_plane1(
    local_rec: Mapping[str, Any],
    plane1_records: Mapping[str, Any],
) -> bool:
    """
    Checks whether `local_rec["remote_state_ref"]` in GCS already reflects a verified
    terminal state (`offline` / `completed` / `cancelled` / `error` / `stopped`) written
    at or after `local_rec["acquired_at"]` (or matching `session_id`).
    """
    ref = str(local_rec.get("remote_state_ref") or "").strip()
    if not ref:
        return False
    rec = plane1_records.get(ref)
    if not isinstance(rec, Mapping):
        return False
    state = str(rec.get("state") or rec.get("status") or "").strip().lower()
    if state not in PLANE1_TERMINAL_STATES:
        return False
    rec_sid = str(rec.get("session_id") or "").strip()
    loc_sid = str(local_rec.get("session_id") or "").strip()
    if rec_sid and loc_sid and rec_sid == loc_sid:
        return True
    rec_ts = _parse_utc_iso_epoch(rec.get("updated_at") or rec.get("heartbeat_at") or rec.get("ended_at"))
    acq_ts = _parse_utc_iso_epoch(local_rec.get("acquired_at"))
    if rec_ts is not None and acq_ts is not None and rec_ts >= acq_ts - 1.0:
        return True
    return False


def inspect_colab_gpu_lock(
    *,
    env: Optional[Mapping[str, str]] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
) -> Optional[Dict[str, Any]]:
    """Read-only snapshot of `~/.platodoom/locks/colab_gpu_session.json` enriched with `owner_pid_alive`."""
    _, json_path = resolve_colab_gpu_lock_paths(env=env)
    rec = _read_colab_gpu_lock_record_unlocked(json_path)
    if rec is None:
        return None
    out = dict(rec)
    raw_pid = out.get("owner_pid")
    owner_pid = int(raw_pid) if (isinstance(raw_pid, int) and not isinstance(raw_pid, bool)) else None
    out["owner_pid_alive"] = bool(owner_pid is not None and pid_alive_fn(owner_pid))
    return out


def probe_colab_gpu_planes(
    *,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    now_epoch: Optional[float] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    ignore_local_lock_paths: Sequence[Any] = (),
    ignore_vllm_endpoint_url: Optional[str] = None,
    ignore_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Runs Planes 1, 2, and 3 concurrently (`<= 3.5 s`) alongside Plane 4 inspection.
    Deterministic precedence: if any live remote Plane 1/2/3 is busy, reports that exact
    live remote `blocking_plane` (even when Plane 4 holds a dead `owner_pid`).
    """
    t0 = time.perf_counter()
    eff_now = float(now_epoch) if now_epoch is not None else time.time()
    local_rec = inspect_colab_gpu_lock(env=env, pid_alive_fn=pid_alive_fn)

    p1, p2, p3 = _run_remote_planes_concurrently(
        gcs=gcs,
        env=env,
        config=config,
        now_epoch=eff_now,
        pid_alive_fn=pid_alive_fn,
        health_probe_fn=health_probe_fn,
        ignore_local_lock_paths=ignore_local_lock_paths,
        ignore_vllm_endpoint_url=ignore_vllm_endpoint_url,
    )

    p4_busy = False
    stale_local = False
    p4_remediation = ""
    if local_rec is not None:
        loc_sid = str(local_rec.get("session_id") or "")
        if ignore_session_id and loc_sid == str(ignore_session_id):
            p4_busy = False
        else:
            launch_mode = str(local_rec.get("launch_mode") or "").strip().lower()
            pid_alive = bool(local_rec.get("owner_pid_alive"))
            if launch_mode == "open_tab":
                if _open_tab_terminal_verified_in_plane1(local_rec, p1.get("records") or {}):
                    stale_local = True
                else:
                    acq_ts = _parse_utc_iso_epoch(local_rec.get("acquired_at") or local_rec.get("heartbeat_at"))
                    grace_sec = _resolve_open_tab_boot_grace_sec(env=env)
                    age_sec = max(0.0, eff_now - acq_ts) if acq_ts is not None else grace_sec + 1.0
                    if age_sec < grace_sec:
                        p4_busy = True
                        p4_remediation = (
                            f"An open_tab Colab launch ({local_rec.get('notebook_name')}, session_id='{loc_sid}') "
                            f"was started {age_sec:.1f}s ago (grace window {grace_sec:.0f}s). "
                            "Wait for it to finish or verify it is offline before launching another GPU."
                        )
                    else:
                        stale_local = True
            else:
                if pid_alive:
                    p4_busy = True
                    p4_remediation = (
                        f"Local Colab GPU lock is held by live PID {local_rec.get('owner_pid')} "
                        f"({local_rec.get('owner_entrypoint')} / {local_rec.get('notebook_name')}, "
                        f"session_id='{loc_sid}'). Wait for it to finish or stop it cleanly first."
                    )
                else:
                    stale_local = True

    planes_summary = {
        "plane1": {
            "busy": bool(p1.get("busy")),
            "holder": p1.get("holder"),
            "skipped": bool(p1.get("skipped", False)),
        },
        "plane2": {
            "busy": bool(p2.get("busy")),
            "holder": p2.get("holder"),
            "local_locks": p2.get("local_locks") or {},
        },
        "plane3": {
            "busy": bool(p3.get("busy")),
            "holder": p3.get("holder"),
            "checked": p3.get("checked") or [],
            "marked_offline": p3.get("marked_offline") or [],
        },
        "plane4": {
            "busy": p4_busy,
            "stale_local_lock": stale_local,
            "holder": local_rec,
        },
    }

    remote_busy = _first_busy_remote_plane(p1, p2, p3)
    blocking_plane: Optional[str] = None
    holder: Optional[Dict[str, Any]] = None
    remediation: Optional[str] = None
    message = "All 4 Colab GPU exclusivity planes are clear."

    if remote_busy is not None:
        blocking_plane, holder, remediation = remote_busy
        message = f"COLAB_GPU_BUSY ({blocking_plane}): {remediation}"
    elif p4_busy and local_rec is not None:
        blocking_plane = "plane4_local_lock"
        holder = dict(local_rec)
        remediation = p4_remediation
        message = f"COLAB_GPU_BUSY (plane4_local_lock): {p4_remediation}"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "clear": blocking_plane is None,
        "blocking_plane": blocking_plane,
        "holder": holder,
        "remediation": remediation,
        "message": message,
        "stale_local_lock": stale_local,
        "local_record": local_rec,
        "demand": p2.get("demand"),
        "planes": planes_summary,
        "elapsed_ms": elapsed_ms,
    }


def acquire_colab_gpu_lock(
    *,
    owner_entrypoint: str,
    notebook_name: str,
    launch_mode: str,
    phase: str,
    channel_id: Optional[str] = None,
    target_id: Optional[str] = None,
    session_id: Optional[str] = None,
    remote_state_ref: Optional[str] = None,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    pid_alive_fn: Callable[[Optional[int]], bool] = is_pid_alive,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    ignore_local_lock_paths: Sequence[Any] = (),
    ignore_vllm_endpoint_url: Optional[str] = None,
    adopt_session_id: Optional[str] = None,
    select_target_fn: Optional[Callable[[Optional[Dict[str, Any]]], Optional[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    """
    Atomically verifies all 4 GPU exclusivity planes under `fcntl.flock(LOCK_EX)` on
    `~/.platodoom/locks/colab_gpu_session.lock` and writes the `0o600` 12-field
    `colab_gpu_session.json` lockfile.

    When `select_target_fn` is provided (used by `launch_conditional_batch_on_colab`),
    if all 4 planes are clear it invokes `select_target_fn(plane2_demand)`: returning
    `None` exits cleanly as `noop=True` without writing Plane 4; returning a dict overrides
    optional target metadata (`notebook_name`, `target_id`, `remote_state_ref`, `channel_id`)
    and writes Plane 4 atomically under the same `LOCK_EX`.
    """
    t0 = time.perf_counter()
    eff_now = time.time()

    with _locked_colab_gpu_session_file(env=env) as (_, json_path):
        rec = _read_colab_gpu_lock_record_unlocked(json_path)

        # 1. Fenced same-process or parent->daemon adoption (prevents nested self-deadlock)
        if adopt_session_id and rec is not None:
            rec_sid = str(rec.get("session_id") or "")
            raw_pid = rec.get("owner_pid")
            rec_pid = int(raw_pid) if (isinstance(raw_pid, int) and not isinstance(raw_pid, bool)) else -1
            cur_pid = os.getpid()
            parent_pid = os.getppid()
            if rec_sid == str(adopt_session_id) and rec_pid in (cur_pid, parent_pid):
                adopted_rec = dict(rec)
                adopted_rec["owner_pid"] = cur_pid
                adopted_rec["heartbeat_at"] = _utc_iso_now(eff_now)
                if remote_state_ref is not None and str(remote_state_ref).strip():
                    adopted_rec["remote_state_ref"] = str(remote_state_ref).strip()
                atomic_write_json(json_path, adopted_rec, mode=0o600)
                return {
                    "ok": True,
                    "acquired": True,
                    "noop": False,
                    "adopted": True,
                    "reclaimed_stale_lock": False,
                    "session_id": rec_sid,
                    "record": adopted_rec,
                    "demand": None,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

        # 2. Fast-path Plane 4 local live-PID rejection (< 15 ms) for non-open_tab locks
        rec_pid_alive = False
        rec_launch_mode = ""
        if rec is not None:
            rec_launch_mode = str(rec.get("launch_mode") or "").strip().lower()
            raw_pid = rec.get("owner_pid")
            rec_pid = int(raw_pid) if (isinstance(raw_pid, int) and not isinstance(raw_pid, bool)) else None
            rec_pid_alive = bool(rec_pid is not None and pid_alive_fn(rec_pid))
            if rec_launch_mode != "open_tab" and rec_pid_alive:
                remediation = (
                    f"Colab GPU lock is held by live local PID {rec_pid} "
                    f"({rec.get('owner_entrypoint')} / {rec.get('notebook_name')}, "
                    f"phase='{rec.get('phase')}', session_id='{rec.get('session_id')}'). "
                    "Wait for that session to finish or stop it cleanly before launching another."
                )
                raise ColabGPUBusyError(
                    f"COLAB_GPU_BUSY (plane4_local_lock): {remediation}",
                    blocking_plane="plane4_local_lock",
                    holder=rec,
                    remediation=remediation,
                    stale_local_lock_preserved=False,
                )

        # 3. Concurrent Planes 1, 2, and 3 probe (<= 3.5 s hard deadline)
        p1, p2, p3 = _run_remote_planes_concurrently(
            gcs=gcs,
            env=env,
            config=config,
            now_epoch=eff_now,
            pid_alive_fn=pid_alive_fn,
            health_probe_fn=health_probe_fn,
            ignore_local_lock_paths=ignore_local_lock_paths,
            ignore_vllm_endpoint_url=ignore_vllm_endpoint_url,
        )

        planes_summary = {
            "plane1": {"busy": bool(p1.get("busy")), "holder": p1.get("holder"), "skipped": bool(p1.get("skipped", False))},
            "plane2": {"busy": bool(p2.get("busy")), "holder": p2.get("holder")},
            "plane3": {
                "busy": bool(p3.get("busy")),
                "holder": p3.get("holder"),
                "marked_offline": p3.get("marked_offline") or [],
            },
            "plane4": {"holder": rec, "owner_pid_alive": rec_pid_alive},
        }

        remote_busy = _first_busy_remote_plane(p1, p2, p3)
        if remote_busy is not None:
            # EC-20 INVARIANT: NEVER delete or overwrite a dead-PID Plane 4 lockfile while ANY remote plane is live!
            b_plane, b_holder, b_rem = remote_busy
            stale_preserved = bool(rec is not None and not rec_pid_alive)
            raise ColabGPUBusyError(
                f"COLAB_GPU_BUSY ({b_plane}): {b_rem}",
                blocking_plane=b_plane,
                holder=b_holder,
                remediation=b_rem,
                stale_local_lock_preserved=stale_preserved,
                planes=planes_summary,
            )

        # 4. Plane 4 `open_tab` grace-window check (when all remote Planes 1-3 are clear)
        if rec is not None and rec_launch_mode == "open_tab":
            if not _open_tab_terminal_verified_in_plane1(rec, p1.get("records") or {}):
                acq_ts = _parse_utc_iso_epoch(rec.get("acquired_at") or rec.get("heartbeat_at"))
                grace_sec = _resolve_open_tab_boot_grace_sec(env=env)
                age_sec = max(0.0, eff_now - acq_ts) if acq_ts is not None else grace_sec + 1.0
                if age_sec < grace_sec:
                    remediation = (
                        f"Colab GPU lock is reserved by an open_tab launch "
                        f"({rec.get('owner_entrypoint')} / {rec.get('notebook_name')}, "
                        f"session_id='{rec.get('session_id')}', started {age_sec:.1f}s ago; "
                        f"grace window {grace_sec:.0f}s). Wait for the notebook to finish or report offline."
                    )
                    raise ColabGPUBusyError(
                        f"COLAB_GPU_BUSY (plane4_local_lock): {remediation}",
                        blocking_plane="plane4_local_lock",
                        holder=rec,
                        remediation=remediation,
                        stale_local_lock_preserved=False,
                        planes=planes_summary,
                    )

        # 5. Optional conditional target selection (e.g. batch empty-queue NOOP without writing Plane 4)
        selected_meta: Optional[Dict[str, Any]] = None
        if select_target_fn is not None:
            selected_meta = select_target_fn(p2.get("demand"))
            if not selected_meta:
                return {
                    "ok": True,
                    "acquired": False,
                    "noop": True,
                    "adopted": False,
                    "reclaimed_stale_lock": False,
                    "session_id": None,
                    "record": None,
                    "demand": p2.get("demand"),
                    "planes": planes_summary,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

        eff_notebook = str((selected_meta or {}).get("notebook_name") or notebook_name)
        eff_target_id = (selected_meta or {}).get("target_id", target_id)
        eff_channel_id = (selected_meta or {}).get("channel_id", channel_id)
        eff_remote_ref = (selected_meta or {}).get("remote_state_ref", remote_state_ref)
        eff_phase = str((selected_meta or {}).get("phase") or phase)

        now_iso = _utc_iso_now(eff_now)
        compact_ts = datetime.fromtimestamp(eff_now, tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        eff_sid = str(session_id or "").strip() or f"gpu_{compact_ts}_{secrets.token_hex(4)}"

        new_rec: Dict[str, Any] = {
            "schema_version": COLAB_GPU_LOCK_SCHEMA_VERSION,
            "session_id": eff_sid,
            "owner_pid": int(os.getpid()),
            "owner_entrypoint": str(owner_entrypoint),
            "notebook_name": eff_notebook,
            "launch_mode": str(launch_mode),
            "phase": eff_phase,
            "channel_id": str(eff_channel_id).strip() if eff_channel_id is not None and str(eff_channel_id).strip() else None,
            "target_id": str(eff_target_id).strip() if eff_target_id is not None and str(eff_target_id).strip() else None,
            "remote_state_ref": str(eff_remote_ref).strip() if eff_remote_ref is not None and str(eff_remote_ref).strip() else None,
            "acquired_at": now_iso,
            "heartbeat_at": now_iso,
        }
        atomic_write_json(json_path, new_rec, mode=0o600)
        return {
            "ok": True,
            "acquired": True,
            "noop": False,
            "adopted": False,
            "reclaimed_stale_lock": bool(rec is not None),
            "session_id": eff_sid,
            "record": new_rec,
            "demand": p2.get("demand"),
            "selected": selected_meta,
            "planes": planes_summary,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }


def heartbeat_colab_gpu_lock(
    session_id: str,
    *,
    remote_state_ref: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Updates `heartbeat_at` (and optionally `remote_state_ref`) strictly iff `session_id` matches."""
    target_sid = str(session_id or "").strip()
    if not target_sid:
        return {"ok": False, "updated": False, "reason": "empty_session_id", "record": None}
    with _locked_colab_gpu_session_file(env=env) as (_, json_path):
        rec = _read_colab_gpu_lock_record_unlocked(json_path)
        if rec is None or str(rec.get("session_id") or "") != target_sid:
            return {"ok": True, "updated": False, "reason": "session_id_mismatch", "record": rec}
        updated = dict(rec)
        updated["heartbeat_at"] = _utc_iso_now()
        if remote_state_ref is not None and str(remote_state_ref).strip():
            updated["remote_state_ref"] = str(remote_state_ref).strip()
        atomic_write_json(json_path, updated, mode=0o600)
        return {"ok": True, "updated": True, "record": updated}


def transfer_colab_gpu_lock_owner(
    session_id: str,
    *,
    expected_owner_pid: int,
    new_owner_pid: int,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Atomically transfers Plane 4 `owner_pid` from `expected_owner_pid` to `new_owner_pid`
    strictly iff `session_id` matches. Idempotent if child already adopted `new_owner_pid`.
    """
    target_sid = str(session_id or "").strip()
    if not target_sid:
        return {"ok": False, "transferred": False, "reason": "empty_session_id", "record": None}
    with _locked_colab_gpu_session_file(env=env) as (_, json_path):
        rec = _read_colab_gpu_lock_record_unlocked(json_path)
        if rec is None or str(rec.get("session_id") or "") != target_sid:
            return {"ok": False, "transferred": False, "reason": "session_id_mismatch", "record": rec}
        cur_pid = int(rec.get("owner_pid") or -1)
        if cur_pid == int(new_owner_pid):
            return {"ok": True, "transferred": True, "already_transferred": True, "record": rec}
        if cur_pid != int(expected_owner_pid):
            return {"ok": False, "transferred": False, "reason": "owner_pid_mismatch", "record": rec}
        updated = dict(rec)
        updated["owner_pid"] = int(new_owner_pid)
        updated["heartbeat_at"] = _utc_iso_now()
        atomic_write_json(json_path, updated, mode=0o600)
        return {"ok": True, "transferred": True, "already_transferred": False, "record": updated}


def release_colab_gpu_lock(
    session_id: str,
    *,
    pre_boot_abort: bool = False,
    terminal_verified: bool = False,
    reason: str = "",
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    ignore_local_lock_paths: Sequence[Any] = (),
) -> Dict[str, Any]:
    """
    Fenced Plane 4 lock release:
      - Rejects mismatched `session_id` (never deletes a foreign lockfile).
      - Unless `pre_boot_abort=True` or `terminal_verified=True`, probes Planes 1–3 first
        and refuses to delete `colab_gpu_session.json` if any remote GPU is still live.
    """
    target_sid = str(session_id or "").strip()
    if not target_sid:
        return {"ok": False, "released": False, "reason": "empty_session_id"}

    with _locked_colab_gpu_session_file(env=env) as (_, json_path):
        rec = _read_colab_gpu_lock_record_unlocked(json_path)
        if rec is None:
            return {"ok": True, "released": False, "reason": "not_present"}
        if str(rec.get("session_id") or "") != target_sid:
            return {
                "ok": False,
                "released": False,
                "reason": "session_id_mismatch",
                "current_session_id": rec.get("session_id"),
            }

        if not pre_boot_abort and not terminal_verified:
            p1, p2, p3 = _run_remote_planes_concurrently(
                gcs=gcs,
                env=env,
                config=config,
                now_epoch=time.time(),
                pid_alive_fn=is_pid_alive,
                health_probe_fn=health_probe_fn,
                ignore_local_lock_paths=ignore_local_lock_paths,
                ignore_vllm_endpoint_url=None,
            )
            remote_busy = _first_busy_remote_plane(p1, p2, p3)
            if remote_busy is not None:
                b_plane, b_holder, b_rem = remote_busy
                return {
                    "ok": False,
                    "released": False,
                    "reason": "remote_gpu_still_active",
                    "blocking_plane": b_plane,
                    "holder": b_holder,
                    "remediation": b_rem,
                }

        try:
            json_path.unlink(missing_ok=True)
        except OSError as exc:
            return {"ok": False, "released": False, "reason": f"unlink_error:{exc}"}
        return {
            "ok": True,
            "released": True,
            "session_id": target_sid,
            "reason": str(reason or "released"),
        }


def build_colab_gpu_lock_hooks(
    *,
    gcs: Optional[Any] = None,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    owner_entrypoint: str = "director_room",
    launch_mode: str = "autorun",
    channel_id: Optional[str] = None,
    target_id: Optional[str] = None,
    health_probe_fn: Optional[Callable[..., Any]] = None,
    ignore_local_lock_paths: Sequence[Any] = (),
) -> Any:
    """
    Constructs a `platodoom.world_deltas.GPULockHooks` bound directly to the 4-Plane
    1-GPU Exclusivity Lock (`probe_colab_gpu_planes`, `acquire_colab_gpu_lock`,
    `release_colab_gpu_lock`), tracking per-phase `session_id`s thread-safely for
    nested caller adoption via `hooks.get_active_session_id(phase)`.
    """
    from platodoom.world_deltas import GPULockHooks

    state_lock = threading.Lock()
    active_sessions: Dict[str, str] = {}

    phase_defaults: Dict[str, Tuple[str, Optional[str]]] = {
        "phase2_image": ("Qwen_Image_2_1_Studio.ipynb", "image_studio/session/active.json"),
        "phase3_video": ("MiniMax_H3_Episode_Batch.ipynb", "queue/episodes/"),
        "vllm_serving": ("serve_sandcastle_vllm.ipynb", None),
    }

    def _verify_clear() -> Dict[str, Any]:
        probe = probe_colab_gpu_planes(
            gcs=gcs,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
            ignore_local_lock_paths=ignore_local_lock_paths,
        )
        if not probe.get("clear"):
            raise ColabGPUBusyError(
                str(probe.get("message") or "Colab GPU is busy."),
                blocking_plane=str(probe.get("blocking_plane") or "plane4_local_lock"),
                holder=probe.get("holder"),
                remediation=str(probe.get("remediation") or ""),
                stale_local_lock_preserved=bool(probe.get("stale_local_lock")),
                planes=probe.get("planes"),
            )
        return probe

    def _acquire(phase: str, meta: Mapping[str, Any]) -> Dict[str, Any]:
        meta_map = dict(meta) if isinstance(meta, Mapping) else {}
        def_nb, def_ref = phase_defaults.get(phase, (f"{phase}.ipynb", None))
        nb_name = str(meta_map.get("notebook_name") or def_nb)
        rem_ref = meta_map.get("remote_state_ref") if meta_map.get("remote_state_ref") is not None else def_ref
        eff_ch = meta_map.get("channel_id") if meta_map.get("channel_id") is not None else channel_id
        eff_tgt = meta_map.get("episode_id") or meta_map.get("chapter_id") or meta_map.get("target_id") or target_id
        res = acquire_colab_gpu_lock(
            owner_entrypoint=owner_entrypoint,
            notebook_name=nb_name,
            launch_mode=launch_mode,
            phase=str(phase),
            channel_id=str(eff_ch) if eff_ch is not None else None,
            target_id=str(eff_tgt) if eff_tgt is not None else None,
            remote_state_ref=str(rem_ref) if rem_ref is not None else None,
            gcs=gcs,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
            ignore_local_lock_paths=ignore_local_lock_paths,
        )
        with state_lock:
            active_sessions[str(phase)] = str(res["session_id"])
        return res

    def _release(phase: str, meta: Mapping[str, Any]) -> None:
        with state_lock:
            sid = active_sessions.pop(str(phase), None)
        if not sid:
            return
        release_colab_gpu_lock(
            sid,
            pre_boot_abort=False,
            terminal_verified=False,
            reason=f"{owner_entrypoint}:{phase}:release",
            gcs=gcs,
            env=env,
            config=config,
            health_probe_fn=health_probe_fn,
            ignore_local_lock_paths=ignore_local_lock_paths,
        )

    class _BoundColabGPULockHooks(GPULockHooks):
        def get_active_session_id(self, phase: str) -> Optional[str]:
            with state_lock:
                return active_sessions.get(str(phase))

    return _BoundColabGPULockHooks(
        verify_clear=_verify_clear,
        acquire=_acquire,
        release=_release,
    )
