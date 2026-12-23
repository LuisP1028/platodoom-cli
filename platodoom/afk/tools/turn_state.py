"""Git-excluded per-turn MCP allowlist & atomic `<= 2` stateful server RAM cap state."""

from __future__ import annotations

import datetime as _dt
import os
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set

from platodoom.afk.paths import AfkPaths, resolve_afk_paths
from platodoom.afk.process_groups import is_process_group_alive
from platodoom.afk.state import load_runtime_pgids, with_cross_process_lock
from platodoom.afk.tools.mcp_catalog import classify_mcp_tier
from platodoom.rsi.fs_utils import read_json_safe, write_atomic_json

MAX_STATEFUL_SERVERS_PER_TURN = 2


class StatefulCapExceededError(RuntimeError):
    """Fail-fast error raised when enabling/starting > 2 concurrent stateful RAM-heavy MCP servers."""

    def __init__(
        self,
        message: str,
        *,
        active_stateful: Sequence[str] = (),
        remediation: str = "Disable or stop an existing stateful MCP server (`platodoom afk tools disable <name>` or `session stop <name>`) before activating another.",
    ) -> None:
        super().__init__(f"{message} {remediation}")
        self.code = "STATEFUL_CAP_EXCEEDED"
        self.active_stateful: List[str] = list(active_stateful)
        self.remediation = remediation


def _utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def resolve_turn_state_path(
    *,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Path:
    """Resolves git-excluded `tools-turn-state.json` path."""
    if turn_state_path is not None and str(turn_state_path).strip():
        return Path(turn_state_path).expanduser().resolve()
    eff_env = env if env is not None else os.environ
    explicit = str(eff_env.get("AFK_TURN_STATE_PATH") or "").strip()
    if explicit:
        return Path(explicit).expanduser().resolve()
    run_dir = str(eff_env.get("AFK_RUN_DIR") or "").strip()
    if run_dir:
        return (Path(run_dir).expanduser().resolve() / "tools-turn-state.json")
    resolved = paths or resolve_afk_paths(env=eff_env)
    sc_run_id = str(eff_env.get("SANDCASTLE_RUN_ID") or "").strip()
    if sc_run_id:
        return resolved.runs_dir / sc_run_id / "tools-turn-state.json"
    return resolved.tools_turn_state_fallback_path


def _normalize_turn_state(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "version": 1,
            "enabled_mcp_servers": [],
            "disabled_mcp_servers": [],
            "sessions": {},
            "updated_at": None,
        }
    enabled = [
        str(s).strip()
        for s in (raw.get("enabled_mcp_servers") or [])
        if isinstance(s, str) and s.strip()
    ]
    disabled = [
        str(s).strip()
        for s in (raw.get("disabled_mcp_servers") or [])
        if isinstance(s, str) and s.strip()
    ]
    sessions = (
        {str(k): dict(v) for k, v in raw["sessions"].items() if isinstance(v, Mapping)}
        if isinstance(raw.get("sessions"), Mapping)
        else {}
    )
    return {
        "version": 1,
        "enabled_mcp_servers": sorted(set(enabled)),
        "disabled_mcp_servers": sorted(set(disabled)),
        "sessions": sessions,
        "updated_at": raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None,
    }


def read_turn_state(
    *,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    target = resolve_turn_state_path(turn_state_path=turn_state_path, env=env, paths=paths)
    return _normalize_turn_state(read_json_safe(target))


def _active_stateful_servers(
    doc: Mapping[str, Any],
    *,
    pids_path: Optional[Path | str] = None,
) -> Set[str]:
    active: Set[str] = set()
    for srv in doc.get("enabled_mcp_servers") or ():
        if classify_mcp_tier(srv) == "stateful_ram_heavy":
            active.add(str(srv))
    for srv, meta in (doc.get("sessions") or {}).items():
        if classify_mcp_tier(srv) != "stateful_ram_heavy":
            continue
        pgid = meta.get("pgid") if isinstance(meta, Mapping) else None
        status = meta.get("status") if isinstance(meta, Mapping) else None
        if status == "reserved" or (isinstance(pgid, int) and is_process_group_alive(pgid)):
            active.add(str(srv))
    try:
        for entry in load_runtime_pgids(pids_path):
            if (
                isinstance(entry, Mapping)
                and entry.get("kind") == "mcp-session"
                and entry.get("stateful") is True
                and isinstance(entry.get("pgid"), int)
                and is_process_group_alive(int(entry["pgid"]))
                and entry.get("server")
            ):
                active.add(str(entry["server"]))
    except Exception:
        pass
    return active


def enable_mcp_in_turn_state(
    server_name: str,
    *,
    raw_cfg: Optional[Mapping[str, Any]] = None,
    turn_state_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    clean = str(server_name or "").strip()
    if not clean:
        raise ValueError("server_name must be non-empty")
    target = resolve_turn_state_path(turn_state_path=turn_state_path, env=env, paths=paths)
    is_stateful = classify_mcp_tier(clean, raw_cfg) == "stateful_ram_heavy"

    with with_cross_process_lock(target):
        doc = _normalize_turn_state(read_json_safe(target))
        if is_stateful:
            active_sf = _active_stateful_servers(doc, pids_path=pids_path)
            if clean not in active_sf and len(active_sf) >= MAX_STATEFUL_SERVERS_PER_TURN:
                raise StatefulCapExceededError(
                    f"Cannot enable stateful MCP server '{clean}': cap of {MAX_STATEFUL_SERVERS_PER_TURN} reached "
                    f"(active: {', '.join(sorted(active_sf))}).",
                    active_stateful=sorted(active_sf),
                )
        if clean not in doc["enabled_mcp_servers"]:
            doc["enabled_mcp_servers"] = sorted(set(doc["enabled_mcp_servers"]) | {clean})
        if clean in doc["disabled_mcp_servers"]:
            doc["disabled_mcp_servers"] = [s for s in doc["disabled_mcp_servers"] if s != clean]
        doc["updated_at"] = _utc_now_iso()
        write_atomic_json(target, doc, fsync_dir=True, mode=0o600)
        return doc


def disable_mcp_in_turn_state(
    server_name: str,
    *,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    clean = str(server_name or "").strip()
    if not clean:
        raise ValueError("server_name must be non-empty")
    target = resolve_turn_state_path(turn_state_path=turn_state_path, env=env, paths=paths)
    with with_cross_process_lock(target):
        doc = _normalize_turn_state(read_json_safe(target))
        doc["enabled_mcp_servers"] = [s for s in doc["enabled_mcp_servers"] if s != clean]
        if clean not in doc["disabled_mcp_servers"]:
            doc["disabled_mcp_servers"] = sorted(set(doc["disabled_mcp_servers"]) | {clean})
        doc["updated_at"] = _utc_now_iso()
        write_atomic_json(target, doc, fsync_dir=True, mode=0o600)
        return doc


def reserve_session_slot_in_turn_state(
    server_name: str,
    *,
    raw_cfg: Optional[Mapping[str, Any]] = None,
    turn_state_path: Optional[Path | str] = None,
    pids_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    """Atomically reserves a session slot under `flock`, enforcing `<= 2` stateful RAM cap."""
    clean = str(server_name or "").strip()
    if not clean:
        raise ValueError("server_name must be non-empty")
    target = resolve_turn_state_path(turn_state_path=turn_state_path, env=env, paths=paths)
    is_stateful = classify_mcp_tier(clean, raw_cfg) == "stateful_ram_heavy"

    with with_cross_process_lock(target):
        doc = _normalize_turn_state(read_json_safe(target))
        if is_stateful:
            active_sf = _active_stateful_servers(doc, pids_path=pids_path)
            if clean not in active_sf and len(active_sf) >= MAX_STATEFUL_SERVERS_PER_TURN:
                raise StatefulCapExceededError(
                    f"Cannot start stateful MCP session '{clean}': cap of {MAX_STATEFUL_SERVERS_PER_TURN} reached "
                    f"(active: {', '.join(sorted(active_sf))}).",
                    active_stateful=sorted(active_sf),
                )
        doc["sessions"][clean] = {
            **dict(doc["sessions"].get(clean) or {}),
            "server": clean,
            "stateful": is_stateful,
            "status": "reserved",
            "reserved_at": _utc_now_iso(),
        }
        doc["updated_at"] = _utc_now_iso()
        write_atomic_json(target, doc, fsync_dir=True, mode=0o600)
        return doc["sessions"][clean]


def upsert_session_in_turn_state(
    server_name: str,
    session_meta: Mapping[str, Any],
    *,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> Dict[str, Any]:
    clean = str(server_name or "").strip()
    target = resolve_turn_state_path(turn_state_path=turn_state_path, env=env, paths=paths)
    with with_cross_process_lock(target):
        doc = _normalize_turn_state(read_json_safe(target))
        doc["sessions"][clean] = {
            **dict(doc["sessions"].get(clean) or {}),
            **dict(session_meta),
            "server": clean,
        }
        doc["updated_at"] = _utc_now_iso()
        write_atomic_json(target, doc, fsync_dir=True, mode=0o600)
        return doc["sessions"][clean]


def remove_session_from_turn_state(
    server_name: str,
    *,
    turn_state_path: Optional[Path | str] = None,
    env: Optional[Mapping[str, str]] = None,
    paths: Optional[AfkPaths] = None,
) -> bool:
    clean = str(server_name or "").strip()
    target = resolve_turn_state_path(turn_state_path=turn_state_path, env=env, paths=paths)
    with with_cross_process_lock(target):
        doc = _normalize_turn_state(read_json_safe(target))
        existed = clean in doc["sessions"]
        if existed:
            del doc["sessions"][clean]
            doc["updated_at"] = _utc_now_iso()
            write_atomic_json(target, doc, fsync_dir=True, mode=0o600)
        return existed


def merge_effective_allowed_mcp_servers(
    static_allowed: Sequence[str],
    turn_state: Optional[Mapping[str, Any]] = None,
) -> List[str]:
    """Part 2 Sandcastle allowlist hook: merges static stage allowlist with turn-scoped enables/disables."""
    base = {str(s).strip() for s in (static_allowed or ()) if isinstance(s, str) and s.strip()}
    if not isinstance(turn_state, Mapping):
        return sorted(base)
    enabled = {
        str(s).strip()
        for s in (turn_state.get("enabled_mcp_servers") or ())
        if isinstance(s, str) and s.strip()
    }
    disabled = {
        str(s).strip()
        for s in (turn_state.get("disabled_mcp_servers") or ())
        if isinstance(s, str) and s.strip()
    }
    return sorted((base | enabled) - disabled)
