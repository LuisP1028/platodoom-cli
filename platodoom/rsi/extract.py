"""Step 1 deterministic session discovery, FS-011 zero-LLM filtering, Qwen coalescing,
cross-artifact secret scrubbing, and `0o600` `manifest.json` writer.

Authoritatively discovers `platodoom` terminal chats (`<ws>/.platodoom/sessions/` primary,
`~/.platodoom/sessions/` secondary) with `(st_dev, st_ino)` deduplication, attaches linked
Sandcastle Blackboards while suppressing duplicate raw `.sandcastle/logs/*.log` files,
and optionally scans standalone Sandcastle logs and AGY transcripts when requested.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union
from urllib.parse import unquote, urlparse

from platodoom.leases import is_pid_alive

from .config import RSI_INTERNAL_PROMPT_MARKER, RsiPaths, resolve_rsi_paths
from .diff_gen import generate_session_diff
from .filter import filter_and_persist_session
from .fs_utils import (
    ensure_dir_cached,
    file_exists,
    normalize_sqlite_timestamp,
    read_json_safe,
    stream_lines,
    write_atomic_json,
)
from .qwen_coalesce import coalesce_qwen_log
from .state import load_watermark, register_rsi_internal_id

PRUNED_DIR_NAMES: Set[str] = {
    "Library",
    ".Trash",
    "node_modules",
    ".git",
    ".cache",
    "Applications",
    ".rsi",
    ".platodoom",
    "dist",
    "build",
    ".venv",
    "venv",
    ".npm",
    ".cargo",
    ".rustup",
    ".gradle",
    "Pictures",
    "Music",
    "Movies",
    "Public",
    "Downloads",
}

EDIT_TOOL_NAMES: Set[str] = {
    "edit_file",
    "write_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_to_file",
    "notebook_edit",
    "sed_file",
}

READ_TOOL_NAMES: Set[str] = {
    "read_file",
    "view_file",
    "view_file_outline",
    "view_code_item",
}

COMMAND_TOOL_NAMES: Set[str] = {
    "run_command",
    "bash",
    "execute_command",
    "shell",
}

FIVE_MINUTES_MS = 5 * 60_000
SEED_DEFAULT_BRAIN_SINCE = "2026-11-09 00:00:00"
SEED_DEFAULT_SANDCASTLE_SINCE_MS = 1792454400000.0  # 2026-10-20T00:00:00.000Z
_SEED_DEFAULT_BRAIN_SINCE_MS = 1794182400000.0  # 2026-11-09T00:00:00.000Z
EXCLUDED_UTILITY_SUBAGENTS: Set[str] = {"image-generator"}

_NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_LINE_SELECTOR_RE = re.compile(r":\d+(?:-\d+)?$")
_SKILL_FILE_RE = re.compile(r"/skills/[^/]+/(?:skill|SKILL)\.md$")
_QWEN_FILE_RE = re.compile(r"/qwen/[^/]+\.md$")
_LOG_FILENAME_RE = re.compile(r"^(\d{8}T\d{6}-\d+-[A-Za-z0-9]+)-(.+)$")
_RUN_STARTED_RE = re.compile(r"^---\s*Run started:\s*(.+?)\s*---$")
_AGENT_HEADER_RE = re.compile(r"^Agent:\s*(.+)$")
_BRANCH_HEADER_RE = re.compile(r"^Branch:\s*(.+)$")
_GIT_COMMIT_CMD_RE = re.compile(r"\bgit\b[\s\S]*?\bcommit\b")
_GIT_COMMIT_SHA_RE = re.compile(
    r"\[[^\r\n\]]+?\s+(?:\(root-commit\)\s+)?([0-9a-f]{7,40})\]",
    re.IGNORECASE,
)
_SYNTHETIC_EXACT_SLUGS = frozenset(
    {
        "films_colab",
        "platodoom-standby",
        "standby",
        "leases",
        "cache",
        "runtime",
    }
)
_SYNTHETIC_SLUG_RE = re.compile(
    r"^(?:platodoom-rsi-|fs\d+-|test-|swarm-project-|agent-|films[_-]|diag-|benchmark-|"
    r"platodoom-chat-(?:owner|borrower|fatal|test|verify|mock|stub))|"
    r"-(?:verify|verification)$",
    re.IGNORECASE,
)
_NON_CHAT_SESSION_TYPES = frozenset({"rsi", "films", "batch", "standby", "subagent"})
_OMP_SESSION_ID_LOG_RE = re.compile(r'"sessionId"\s*:\s*"([^"]+)"')
_PLATODOOM_EDIT_TOOLS = frozenset(
    {
        "edit_file",
        "write_file",
        "edit",
        "write",
        "replace_file_content",
        "multi_replace_file_content",
        "write_to_file",
        "notebook_edit",
        "sed_file",
    }
)
_PLATODOOM_READ_TOOLS = frozenset({"read_file", "read", "view_file", "view_file_outline", "view_code_item"})
_PLATODOOM_CMD_TOOLS = frozenset({"run_command", "bash", "execute_command", "shell", "terminal"})
_SKILL_MD_PATH_RE = re.compile(r"(?:/\.platodoom/skills/|/skills/)[^/\s]+/.*\.md$", re.IGNORECASE)


def _check_cancelled(cancel_event: Optional[threading.Event]) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("RSI extract cancelled")


def _is_platodoom_sessions_path(raw_path: Union[Path, str]) -> bool:
    norm = str(raw_path).replace("\\", "/").rstrip("/")
    return (
        norm.endswith("/.platodoom/sessions")
        or "/.platodoom/sessions/" in norm
    )


def _ms_from_sqlite_utc(sqlite_ts: str) -> float:
    dt = datetime.strptime(sqlite_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return dt.timestamp() * 1000.0


def _iso_from_ms(ms: float) -> str:
    dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    return f"{dt.strftime('%Y-%m-%dT%H:%M:%S')}.{dt.microsecond // 1000:03d}Z"


def _parse_iso_ms(raw: Optional[str]) -> float:
    if not isinstance(raw, str) or not raw:
        return 0.0
    candidate = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        dt = datetime.fromisoformat(candidate)
    except ValueError:
        return 0.0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp() * 1000.0


def _get_harness_versions_safe(paths: RsiPaths) -> Dict[str, Any]:
    """Calls `platodoom.rsi.git_gh.get_harness_versions`, degrading cleanly when optional external repos are absent."""
    try:
        from . import git_gh  # type: ignore[attr-defined]

        return git_gh.get_harness_versions(paths=paths)
    except Exception:
        def _inspect_repo_opt(repo_path: Path) -> Tuple[str, bool]:
            if not file_exists(repo_path) or not file_exists(repo_path / ".git"):
                return ("unavailable", False)
            try:
                head = subprocess.run(
                    ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if head.returncode != 0:
                    return ("unavailable", False)
                st = subprocess.run(
                    ["git", "-C", str(repo_path), "status", "--porcelain"],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                return head.stdout.strip() or "unavailable", bool(st.stdout.strip()) if st.returncode == 0 else False
            except OSError:
                return ("unavailable", False)

        plato_sha, plato_dirty = _inspect_repo_opt(Path(__file__).resolve().parents[2])
        skills_sha, skills_dirty = _inspect_repo_opt(paths.skills_repo)
        castle_sha, castle_dirty = _inspect_repo_opt(paths.mycastle_repo)
        return {
            "platodoom_cli_sha": plato_sha,
            "platodoom_cli_dirty": plato_dirty,
            "agy_skills_sha": skills_sha,
            "agy_skills_dirty": skills_dirty,
            "mycastle_sha": castle_sha,
            "mycastle_dirty": castle_dirty,
        }


def _is_synthetic_or_non_chat_slug(slug: str, session_type: Optional[str] = None) -> bool:
    """Fast regex pre-filter excluding synthetic test, standby, films, verification, and RSI self-run slugs."""
    if isinstance(session_type, str) and session_type.strip().lower() in _NON_CHAT_SESSION_TYPES:
        return True
    clean = str(slug or "").strip()
    if not clean:
        return True
    low = clean.lower()
    if low in _SYNTHETIC_EXACT_SLUGS:
        return True
    if _SYNTHETIC_SLUG_RE.search(clean):
        return True
    return False


def _is_ephemeral_external_workspace(
    workspace_dir: Optional[str],
    allowed_scan_roots: Sequence[Path],
) -> bool:
    """Excludes `/tmp/`, `/private/tmp/`, `/var/folders/`, and `pytest-of-` workspaces unless explicitly
    located inside one of the caller's `allowed_scan_roots`."""
    if not isinstance(workspace_dir, str) or not workspace_dir.strip():
        return False
    raw = workspace_dir.strip()
    try:
        resolved_ws = Path(raw).expanduser().resolve()
    except OSError:
        resolved_ws = Path(raw)

    for root in allowed_scan_roots:
        try:
            r_root = root.expanduser().resolve()
            if resolved_ws == r_root or r_root in resolved_ws.parents:
                return False
        except OSError:
            continue

    norm_str = str(resolved_ws).replace("\\", "/")
    raw_norm = raw.replace("\\", "/")
    for s in (norm_str, raw_norm):
        if (
            s.startswith("/tmp/")
            or s == "/tmp"
            or s.startswith("/private/tmp/")
            or s == "/private/tmp"
            or s.startswith("/var/folders/")
            or s.startswith("/private/var/folders/")
            or "pytest-of-" in s
        ):
            return True
    return False


def _load_active_leased_session_slugs(
    workspace_roots: Sequence[Path],
    platodoom_user_home: Path,
    env: Optional[Mapping[str, str]] = None,
) -> Set[str]:
    """Strictly read-only scan of `<ws>/.platodoom/leases/*.json` and `<user_home>/leases/*.json`
    returning all session slugs holding live non-expired GPU leases."""
    active_slugs: Set[str] = set()
    now_epoch = time.time()
    lease_dirs: List[Path] = []
    seen_dir_inodes: Set[Tuple[int, int]] = set()

    def _add_lease_dir(d: Path) -> None:
        try:
            if not d.is_dir():
                return
            st = os.stat(d)
            key = (st.st_dev, st.st_ino)
            if key not in seen_dir_inodes:
                seen_dir_inodes.add(key)
                lease_dirs.append(d)
        except OSError:
            pass

    for ws in workspace_roots:
        _add_lease_dir(ws / ".platodoom" / "leases")
    _add_lease_dir(platodoom_user_home / "leases")

    for ldir in lease_dirs:
        try:
            with os.scandir(ldir) as it:
                for ent in it:
                    if not ent.name.endswith(".json") or not ent.is_file():
                        continue
                    try:
                        data = read_json_safe(ent.path)
                    except (ValueError, OSError):
                        continue
                    if not isinstance(data, dict):
                        continue
                    if str(data.get("status") or "active").strip().lower() == "offline":
                        continue
                    leases_map = data.get("leases")
                    if isinstance(leases_map, dict):
                        items_to_check = list(leases_map.items())
                    elif isinstance(data.get("session_slug"), str) and data.get("session_slug"):
                        items_to_check = [(str(data["session_slug"]), data)]
                    else:
                        continue
                    for slug_key, entry in items_to_check:
                        if not isinstance(entry, dict):
                            continue
                        pid = entry.get("consumer_pid") if "consumer_pid" in entry else entry.get("pid")
                        if isinstance(pid, int) and not isinstance(pid, bool) and pid > 0:
                            if not is_pid_alive(pid):
                                continue
                        hb = entry.get("heartbeat_epoch") or entry.get("acquired_at_epoch")
                        ttl = entry.get("ttl_sec")
                        if isinstance(hb, (int, float)) and isinstance(ttl, (int, float)) and ttl > 0:
                            if (now_epoch - float(hb)) > max(float(ttl), 30.0):
                                continue
                        s_clean = str(entry.get("session_slug") or slug_key or "").strip()
                        if s_clean:
                            active_slugs.add(s_clean)
        except OSError:
            continue

    return active_slugs


def _index_omp_diagnostic_logs(home_dir: Path) -> Dict[str, List[str]]:
    """Single O(M) pass over `~/.omp/logs/omp.*.log` indexing `"sessionId"` -> paths (supporting context ONLY)."""
    index: Dict[str, List[str]] = {}
    omp_logs_dir = home_dir / ".omp" / "logs"
    if not omp_logs_dir.is_dir():
        return index
    try:
        with os.scandir(omp_logs_dir) as it:
            entries = [e for e in it if e.is_file() and e.name.startswith("omp.") and e.name.endswith(".log")]
    except OSError:
        return index

    for ent in entries[:64]:
        try:
            with open(ent.path, "r", encoding="utf-8", errors="replace") as fh:
                chunk = fh.read(32 * 1024)
        except OSError:
            continue
        for sid in set(_OMP_SESSION_ID_LOG_RE.findall(chunk)):
            if sid:
                index.setdefault(sid, []).append(ent.path)
    return index


def _discover_linked_blackboards(
    workspace_path: Optional[Union[Path, str]],
    seen_inodes: Optional[Set[Tuple[int, int]]] = None,
) -> Dict[str, List[str]]:
    """Locates Sandcastle Blackboards (`blackboard.jsonl`, `*-blackboard.json`, `*-events.ndjson`)
    under `<ws>/.sandcastle/` and tracks sibling raw `.sandcastle/logs/*.log` files for duplicate suppression."""
    bb_paths: List[str] = []
    ev_paths: List[str] = []
    linked_raw_logs: List[str] = []
    if not workspace_path:
        return {"blackboard_paths": bb_paths, "events_paths": ev_paths, "linked_raw_log_paths": linked_raw_logs}

    ws = Path(workspace_path)
    sc_dir = ws / ".sandcastle"
    if not sc_dir.is_dir():
        return {"blackboard_paths": bb_paths, "events_paths": ev_paths, "linked_raw_log_paths": linked_raw_logs}

    inode_set = seen_inodes if seen_inodes is not None else set()

    def _record_if_new(fp: Path, dest: List[str]) -> bool:
        try:
            st = os.stat(fp)
            key = (st.st_dev, st.st_ino)
            if key in inode_set:
                return False
            inode_set.add(key)
            dest.append(os.path.realpath(fp))
            return True
        except OSError:
            return False

    bb_dir = sc_dir / "blackboard"
    if bb_dir.is_dir():
        try:
            with os.scandir(bb_dir) as it:
                for ent in it:
                    if not ent.is_file():
                        continue
                    low = ent.name.lower()
                    if low.endswith((".jsonl", ".json", ".ndjson")):
                        _record_if_new(Path(ent.path), bb_paths)
        except OSError:
            pass

    runs_dir = sc_dir / "runs"
    if runs_dir.is_dir():
        try:
            with os.scandir(runs_dir) as it:
                for ent in it:
                    if not ent.is_dir():
                        continue
                    bb_file = Path(ent.path) / "blackboard.jsonl"
                    if bb_file.is_file():
                        _record_if_new(bb_file, bb_paths)
        except OSError:
            pass

    logs_dir = sc_dir / "logs"
    if logs_dir.is_dir():
        try:
            with os.scandir(logs_dir) as it:
                for ent in it:
                    if not ent.is_file():
                        continue
                    low = ent.name.lower()
                    fp = Path(ent.path)
                    if low.endswith("-blackboard.json"):
                        _record_if_new(fp, bb_paths)
                    elif low.endswith("-events.ndjson"):
                        _record_if_new(fp, ev_paths)
                    elif low.endswith(".log") and not low.endswith("-cli.log"):
                        try:
                            linked_raw_logs.append(os.path.realpath(fp))
                        except OSError:
                            linked_raw_logs.append(str(fp))
        except OSError:
            pass

    bb_paths.sort()
    ev_paths.sort()
    linked_raw_logs.sort()
    return {
        "blackboard_paths": bb_paths,
        "events_paths": ev_paths,
        "linked_raw_log_paths": linked_raw_logs,
    }


def _extract_text_blocks_fast(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for blk in content:
            if isinstance(blk, str):
                parts.append(blk)
            elif isinstance(blk, dict) and blk.get("type") == "text" and isinstance(blk.get("text"), str):
                parts.append(blk["text"])
        return "\n".join(parts)
    return ""


def _inspect_platodoom_session_files(
    omp_paths: Sequence[Path],
    transcript_path: Optional[Path],
    paths: RsiPaths,
) -> Dict[str, Any]:
    """Streams `omp/*.jsonl` (preferred) or fallback `transcript.jsonl` to count real user turns,
    tool calls, file edits, git commits, loaded skills, and RSI internal markers."""
    user_turn_count = 0
    step_count = 0
    tool_call_count = 0
    file_edit_count = 0
    is_rsi_internal = False
    first_user_prompt: Optional[str] = None
    model_used: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    workspace_hint: Optional[str] = None
    loaded_skills: List[str] = []
    loaded_seen: Set[str] = set()
    edit_tool_calls: List[Dict[str, Any]] = []
    git_commit_shas: List[str] = []
    git_sha_seen: Set[str] = set()
    omp_session_ids: Set[str] = set()

    def _record_skill(cand: Any) -> None:
        if not isinstance(cand, str) or not cand:
            return
        clean = _strip_line_selector(cand)
        matched = _classify_loaded_skill_or_agent_path(clean, paths)
        if not matched and _SKILL_MD_PATH_RE.search(clean) and "/skills/anatomy/" not in clean.lower():
            matched = clean
        if matched and matched not in loaded_seen:
            loaded_seen.add(matched)
            loaded_skills.append(matched)

    def _check_commit_shas(text: Any) -> None:
        if not isinstance(text, str) or not text:
            return
        for m in _GIT_COMMIT_SHA_RE.finditer(text):
            sha = m.group(1)
            if sha not in git_sha_seen:
                git_sha_seen.add(sha)
                git_commit_shas.append(sha)

    if omp_paths:
        tool_cmd_by_id: Dict[str, str] = {}
        for fp in omp_paths:
            for _ln, raw_line in stream_lines(fp):
                trimmed = raw_line.strip()
                if not trimmed.startswith("{"):
                    continue
                if RSI_INTERNAL_PROMPT_MARKER in trimmed:
                    is_rsi_internal = True
                try:
                    obj = json.loads(trimmed)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                ts = obj.get("timestamp")
                if isinstance(ts, str) and ts:
                    if not created_at:
                        created_at = ts
                    completed_at = ts
                rtype = obj.get("type")
                if rtype == "session":
                    if isinstance(obj.get("cwd"), str) and obj["cwd"] and not workspace_hint:
                        workspace_hint = obj["cwd"]
                    if isinstance(obj.get("id"), str) and obj["id"]:
                        omp_session_ids.add(obj["id"])
                    continue
                if rtype == "model_change" and isinstance(obj.get("model"), str) and obj["model"]:
                    model_used = obj["model"]
                    continue
                if rtype != "message" or not isinstance(obj.get("message"), dict):
                    continue

                msg = obj["message"]
                role = msg.get("role")
                step_count += 1
                if role == "user":
                    utext = _extract_text_blocks_fast(msg.get("content")).strip()
                    if RSI_INTERNAL_PROMPT_MARKER in utext:
                        is_rsi_internal = True
                    if utext:
                        user_turn_count += 1
                        if first_user_prompt is None:
                            first_user_prompt = utext.splitlines()[0][:120].strip()
                elif role == "assistant":
                    if isinstance(msg.get("model"), str) and msg["model"]:
                        model_used = msg["model"]
                    blocks = msg.get("content") if isinstance(msg.get("content"), list) else []
                    for blk in blocks:
                        if not isinstance(blk, dict):
                            continue
                        if blk.get("type") == "toolCall":
                            tool_call_count += 1
                            tname = str(blk.get("name") or "")
                            tlow = tname.lower()
                            raw_args = blk.get("arguments")
                            if raw_args is None:
                                raw_args = blk.get("args") or {}
                            args = unwrap_transcript_args(raw_args) if isinstance(raw_args, dict) else {}
                            if tlow in _PLATODOOM_EDIT_TOOLS:
                                file_edit_count += 1
                                edit_tool_calls.append(
                                    {"stepIndex": step_count, "step_index": step_count, "name": tname, "args": args}
                                )
                            elif tlow in _PLATODOOM_READ_TOOLS:
                                _record_skill(
                                    args.get("Path") or args.get("path") or args.get("TargetFile") or args.get("file_path")
                                )
                            elif tlow in _PLATODOOM_CMD_TOOLS:
                                cmd_str = str(args.get("CommandLine") or args.get("command") or args.get("cmd") or "")
                                cid = blk.get("id")
                                if isinstance(cid, str) and cid and cmd_str:
                                    tool_cmd_by_id[cid] = cmd_str
                elif role == "toolResult":
                    cid = msg.get("toolCallId") if isinstance(msg.get("toolCallId"), str) else None
                    if cid and cid in tool_cmd_by_id and _GIT_COMMIT_CMD_RE.search(tool_cmd_by_id[cid]):
                        _check_commit_shas(_extract_text_blocks_fast(msg.get("content")))
    elif transcript_path is not None:
        for _ln, raw_line in stream_lines(transcript_path):
            trimmed = raw_line.strip()
            if not trimmed.startswith("{"):
                continue
            if RSI_INTERNAL_PROMPT_MARKER in trimmed:
                is_rsi_internal = True
            try:
                obj = json.loads(trimmed)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            ts = obj.get("timestamp") or obj.get("ts")
            if isinstance(ts, str) and ts:
                if not created_at:
                    created_at = ts
                completed_at = ts
            if not model_used:
                mv = obj.get("active_model") or obj.get("model")
                if isinstance(mv, str) and mv:
                    model_used = mv
            ev = obj.get("event")
            if isinstance(ev, str):
                step_count += 1
                if ev == "user_message":
                    utext = str(obj.get("content") or "").strip()
                    if RSI_INTERNAL_PROMPT_MARKER in utext:
                        is_rsi_internal = True
                    if utext:
                        user_turn_count += 1
                        if first_user_prompt is None:
                            first_user_prompt = utext.splitlines()[0][:120].strip()
                elif ev == "tool_event":
                    tool_call_count += 1
                    tname = str(obj.get("tool") or obj.get("name") or "")
                    tlow = tname.lower()
                    raw_args = obj.get("arguments") if obj.get("arguments") is not None else obj.get("args") or {}
                    args = unwrap_transcript_args(raw_args) if isinstance(raw_args, dict) else {}
                    if tlow in _PLATODOOM_EDIT_TOOLS:
                        file_edit_count += 1
                        edit_tool_calls.append(
                            {"stepIndex": step_count, "step_index": step_count, "name": tname, "args": args}
                        )
                    elif tlow in _PLATODOOM_READ_TOOLS:
                        _record_skill(
                            args.get("Path") or args.get("path") or args.get("TargetFile") or args.get("file_path")
                        )
                    elif tlow in _PLATODOOM_CMD_TOOLS:
                        cmd_str = str(args.get("CommandLine") or args.get("command") or args.get("cmd") or "")
                        if _GIT_COMMIT_CMD_RE.search(cmd_str):
                            _check_commit_shas(obj.get("output"))
            else:
                role = obj.get("role") or obj.get("type")
                step_count += 1
                if role == "user":
                    utext = _extract_text_blocks_fast(obj.get("content")).strip()
                    if RSI_INTERNAL_PROMPT_MARKER in utext:
                        is_rsi_internal = True
                    if utext:
                        user_turn_count += 1
                        if first_user_prompt is None:
                            first_user_prompt = utext.splitlines()[0][:120].strip()
                elif role == "assistant":
                    for tc in (obj.get("tool_calls") or ()):
                        if not isinstance(tc, dict):
                            continue
                        tool_call_count += 1
                        fn = tc["function"] if isinstance(tc.get("function"), dict) else tc
                        tname = str(fn.get("name") or tc.get("name") or "")
                        raw_args = fn.get("arguments") if fn.get("arguments") is not None else tc.get("args") or {}
                        if isinstance(raw_args, str):
                            try:
                                raw_args = json.loads(raw_args)
                            except json.JSONDecodeError:
                                raw_args = {}
                        args = unwrap_transcript_args(raw_args) if isinstance(raw_args, dict) else {}
                        if tname.lower() in _PLATODOOM_EDIT_TOOLS:
                            file_edit_count += 1
                            edit_tool_calls.append(
                                {"stepIndex": step_count, "step_index": step_count, "name": tname, "args": args}
                            )
                        elif tname.lower() in _PLATODOOM_READ_TOOLS:
                            _record_skill(
                                args.get("Path") or args.get("path") or args.get("TargetFile") or args.get("file_path")
                            )

    return {
        "user_turn_count": user_turn_count,
        "step_count": step_count,
        "tool_call_count": tool_call_count,
        "file_edit_count": file_edit_count,
        "is_rsi_internal": is_rsi_internal,
        "first_user_prompt": first_user_prompt,
        "model_used": model_used,
        "created_at": created_at,
        "completed_at": completed_at,
        "workspace_hint": workspace_hint,
        "loaded_skills": loaded_skills,
        "edit_tool_calls": edit_tool_calls,
        "git_commit_shas": git_commit_shas,
        "omp_session_ids": omp_session_ids,
    }


def discover_platodoom_sessions(
    *,
    scan_roots: Sequence[Union[Path, str]] = (),
    extra_workspace_paths: Sequence[Union[Path, str]] = (),
    since_ms: float = 0.0,
    now_ms: Optional[float] = None,
    include_recent: bool = False,
    paths: Optional[RsiPaths] = None,
    env: Optional[Mapping[str, str]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    """Authoritatively discovers genuine completed `platodoom` terminal chats (`<= 1.0 s` across `200+` mixed dirs).

    Priority 1: `<workspace>/.platodoom/sessions/`
    Priority 2: `<platodoom_user_home>/sessions/` (`~/.platodoom/sessions/`)
    Deduplicates macOS case-variant paths strictly by `(st.st_dev, st.st_ino)`.
    """
    eff_env = os.environ if env is None else env
    resolved_paths = paths or resolve_rsi_paths(env=eff_env)
    current_ms = now_ms if now_ms is not None else time.time() * 1000.0

    home_override = str(eff_env.get("HOME") or "").strip()
    home_dir = Path(home_override).expanduser() if home_override else Path.home()

    explicit_roots: List[Path] = [Path(r).expanduser() for r in scan_roots if r]
    raw_env_roots = str(eff_env.get("RSI_SCAN_ROOTS") or "").strip()
    if not explicit_roots and raw_env_roots:
        explicit_roots = [Path(p.strip()).expanduser() for p in raw_env_roots.split(os.pathsep) if p.strip()]

    allowed_scan_roots: List[Path] = list(explicit_roots)
    if not explicit_roots:
        default_roots = [Path.cwd(), home_dir / "Desktop"]
        scan_list = [r for r in default_roots if file_exists(r)]
    else:
        scan_list = [r for r in explicit_roots if file_exists(r)]

    # Discover workspace directories containing `.platodoom/sessions` (depth <= 2 for <=1s scan)
    workspace_roots: List[Path] = []
    seen_ws_inodes: Set[Tuple[int, int]] = set()
    sessions_roots: List[Tuple[int, Path, Optional[Path]]] = []  # (priority, sessions_dir, workspace_dir)
    seen_sess_root_inodes: Set[Tuple[int, int]] = set()

    def _register_workspace(ws_dir: Path) -> None:
        try:
            st = os.stat(ws_dir)
        except OSError:
            return
        wkey = (st.st_dev, st.st_ino)
        if wkey in seen_ws_inodes:
            return
        seen_ws_inodes.add(wkey)
        workspace_roots.append(ws_dir)
        sdir = ws_dir / ".platodoom" / "sessions"
        try:
            if sdir.is_dir():
                sst = os.stat(sdir)
                skey = (sst.st_dev, sst.st_ino)
                if skey not in seen_sess_root_inodes:
                    seen_sess_root_inodes.add(skey)
                    sessions_roots.append((1, Path(os.path.realpath(sdir)), Path(os.path.realpath(ws_dir))))
        except OSError:
            pass

    def _walk_ws(root_dir: Path, depth: int) -> None:
        _check_cancelled(cancel_event)
        if depth > 2:
            return
        _register_workspace(root_dir)
        if depth == 2:
            return
        try:
            with os.scandir(root_dir) as it:
                entries = list(it)
        except OSError:
            return
        for ent in entries:
            try:
                if not ent.is_dir(follow_symlinks=True):
                    continue
            except OSError:
                continue
            name = ent.name
            if name.startswith(".") or name in PRUNED_DIR_NAMES:
                continue
            _walk_ws(Path(ent.path), depth + 1)

    for sr in scan_list:
        _walk_ws(sr, 0)
    for extra_ws in extra_workspace_paths:
        if extra_ws:
            p_ex = Path(extra_ws).expanduser()
            allowed_scan_roots.append(p_ex)
            if p_ex.is_dir():
                _register_workspace(p_ex)

    # Priority 2: user-global `~/.platodoom/sessions/`
    user_sessions_dir = resolved_paths.platodoom_user_home / "sessions"
    try:
        if user_sessions_dir.is_dir():
            ust = os.stat(user_sessions_dir)
            ukey = (ust.st_dev, ust.st_ino)
            if ukey not in seen_sess_root_inodes:
                seen_sess_root_inodes.add(ukey)
                sessions_roots.append((2, Path(os.path.realpath(user_sessions_dir)), None))
    except OSError:
        pass

    sessions_roots.sort(key=lambda item: item[0])

    # Load active GPU leases (read-only) and optional ~/.omp/logs index
    active_leased_slugs = _load_active_leased_session_slugs(
        workspace_roots,
        resolved_paths.platodoom_user_home,
        env=eff_env,
    )
    omp_diag_index = _index_omp_diagnostic_logs(home_dir)

    stats: Dict[str, int] = {
        "platodoom_dirs_scanned": 0,
        "excluded_synthetic": 0,
        "excluded_zero_turn_stub": 0,
        "excluded_active_or_recent": 0,
        "excluded_rsi_internal": 0,
        "excluded_missing_transcript": 0,
        "deduplicated_inodes": 0,
    }
    stats_lock = threading.Lock()

    def _inc(k: str, delta: int = 1) -> None:
        with stats_lock:
            stats[k] += delta

    # Collect unique candidate session dirs (inode-deduped, synthetic slugs pre-filtered BEFORE opening files)
    seen_session_inodes: Set[Tuple[int, int]] = set()
    seen_session_slugs: Set[str] = set()
    candidates: List[Tuple[Path, Optional[Path], float]] = []

    for _prio, sroot, ws_hint in sessions_roots:
        _check_cancelled(cancel_event)
        try:
            with os.scandir(sroot) as it:
                entries = list(it)
        except OSError:
            continue
        for ent in entries:
            try:
                if not ent.is_dir(follow_symlinks=True):
                    continue
                st = ent.stat(follow_symlinks=True)
            except OSError:
                continue
            stats["platodoom_dirs_scanned"] += 1
            ikey = (st.st_dev, st.st_ino)
            if ikey in seen_session_inodes:
                stats["deduplicated_inodes"] += 1
                continue
            seen_session_inodes.add(ikey)

            slug = ent.name
            if slug in seen_session_slugs:
                stats["deduplicated_inodes"] += 1
                continue
            if _is_synthetic_or_non_chat_slug(slug):
                stats["excluded_synthetic"] += 1
                continue
            seen_session_slugs.add(slug)
            candidates.append((Path(os.path.realpath(ent.path)), ws_hint, st.st_mtime * 1000.0))

    bb_cache_lock = threading.Lock()
    bb_by_ws_inode: Dict[Tuple[int, int], Dict[str, List[str]]] = {}
    suppressed_raw_logs: Set[str] = set()

    def _get_workspace_blackboards(ws_str: Optional[str]) -> Dict[str, List[str]]:
        if not ws_str:
            return {"blackboard_paths": [], "events_paths": [], "linked_raw_log_paths": []}
        try:
            st = os.stat(ws_str)
            wkey = (st.st_dev, st.st_ino)
        except OSError:
            return {"blackboard_paths": [], "events_paths": [], "linked_raw_log_paths": []}
        with bb_cache_lock:
            cached = bb_by_ws_inode.get(wkey)
            if cached is not None:
                return cached
        res = _discover_linked_blackboards(ws_str)
        with bb_cache_lock:
            bb_by_ws_inode[wkey] = res
            for lp in res.get("linked_raw_log_paths") or ():
                suppressed_raw_logs.add(lp)
        return res

    def _inspect_one_candidate(item: Tuple[Path, Optional[Path], float]) -> Optional[Dict[str, Any]]:
        _check_cancelled(cancel_event)
        sdir, ws_hint, dir_mtime_ms = item
        slug = sdir.name

        if slug in active_leased_slugs:
            _inc("excluded_active_or_recent")
            return None

        meta_json: Dict[str, Any] = {}
        sess_json_path = sdir / "session.json"
        if sess_json_path.is_file():
            try:
                loaded_meta = read_json_safe(sess_json_path)
                if isinstance(loaded_meta, dict):
                    meta_json = loaded_meta
            except (ValueError, OSError):
                meta_json = {}

        session_id = str(meta_json.get("session_slug") or meta_json.get("session_id") or slug).strip() or slug
        session_type = meta_json.get("session_type")
        if _is_synthetic_or_non_chat_slug(session_id, session_type=str(session_type) if session_type else None):
            _inc("excluded_synthetic")
            return None
        if session_id in active_leased_slugs:
            _inc("excluded_active_or_recent")
            return None

        # Prefer chronological omp/*.jsonl; fall back to transcript.jsonl
        omp_dir = sdir / "omp"
        omp_paths: List[Path] = []
        if omp_dir.is_dir():
            try:
                omp_paths = sorted(
                    (Path(e.path) for e in os.scandir(omp_dir) if e.is_file() and e.name.endswith(".jsonl")),
                    key=lambda p: p.name,
                )
            except OSError:
                omp_paths = []
        fallback_tp = sdir / "transcript.jsonl"
        has_fallback_tp = fallback_tp.is_file()

        if not omp_paths and not has_fallback_tp:
            _inc("excluded_missing_transcript")
            return None

        latest_mtime_ms = dir_mtime_ms
        for fp in (omp_paths if omp_paths else [fallback_tp]):
            try:
                mt = os.stat(fp).st_mtime * 1000.0
                if mt > latest_mtime_ms:
                    latest_mtime_ms = mt
            except OSError:
                pass
        if isinstance(meta_json.get("updated_at_epoch"), (int, float)):
            latest_mtime_ms = max(latest_mtime_ms, float(meta_json["updated_at_epoch"]) * 1000.0)

        if latest_mtime_ms < since_ms:
            return None
        if not include_recent and (current_ms - latest_mtime_ms) < FIVE_MINUTES_MS:
            _inc("excluded_active_or_recent")
            return None

        scan = _inspect_platodoom_session_files(
            omp_paths=omp_paths,
            transcript_path=fallback_tp if (not omp_paths and has_fallback_tp) else None,
            paths=resolved_paths,
        )
        if scan["is_rsi_internal"]:
            _inc("excluded_rsi_internal")
            register_rsi_internal_id(session_id, paths=resolved_paths)
            return None
        if scan["user_turn_count"] < 1:
            _inc("excluded_zero_turn_stub")
            return None

        raw_ws = (
            str(meta_json.get("workspace_dir") or "").strip()
            or str(scan.get("workspace_hint") or "").strip()
            or (str(ws_hint) if ws_hint else "")
        )
        workspace_path = _strip_worktree_path_to_project_root(raw_ws) if raw_ws else None
        if _is_ephemeral_external_workspace(workspace_path, allowed_scan_roots):
            _inc("excluded_synthetic")
            return None

        bb_info = _get_workspace_blackboards(workspace_path)
        omp_diag_paths: List[str] = []
        for oid in scan["omp_session_ids"]:
            omp_diag_paths.extend(omp_diag_index.get(oid, ()))
        if session_id in omp_diag_index:
            omp_diag_paths.extend(omp_diag_index[session_id])
        omp_diag_paths = list(dict.fromkeys(omp_diag_paths))

        primary_path = str(omp_paths[0]) if omp_paths else str(fallback_tp)
        title = (
            str(meta_json.get("title") or "").strip()
            or scan.get("first_user_prompt")
            or session_id
        )
        return {
            "session_id": session_id,
            "source": "platodoom-interactive",
            "title": title,
            "created_at": str(meta_json.get("created_at") or scan.get("created_at") or _iso_from_ms(latest_mtime_ms)),
            "completed_at": str(meta_json.get("updated_at") or scan.get("completed_at") or _iso_from_ms(latest_mtime_ms)),
            "workspace_path": workspace_path,
            "model_used": str(meta_json.get("active_model") or scan.get("model_used") or "unknown"),
            "agent_role": None,
            "step_count": scan["step_count"],
            "user_turn_count": scan["user_turn_count"],
            "tool_call_count": scan["tool_call_count"],
            "file_edit_count": scan["file_edit_count"],
            "total_input_tokens": int(meta_json.get("total_prompt_tokens") or 0),
            "total_output_tokens": int(meta_json.get("total_completion_tokens") or 0),
            "transcript_path": primary_path,
            "transcript_full_path": None,
            "sandcastle_log_path": None,
            "sandcastle_agent_file": None,
            "sandcastle_branch": None,
            "loaded_skills": scan["loaded_skills"],
            "blackboard_paths": bb_info["blackboard_paths"],
            "events_paths": bb_info["events_paths"],
            "omp_log_paths": omp_diag_paths,
            "_omp_transcript_paths": [str(p) for p in omp_paths],
            "_session_dir": str(sdir),
            "_diff_hints": {
                "git_commit_shas": scan["git_commit_shas"],
                "edit_tool_calls": scan["edit_tool_calls"],
                "truncated_edit_step_indices": set(),
            },
        }

    discovered: List[Dict[str, Any]] = []
    if candidates:
        with ThreadPoolExecutor(max_workers=min(8, len(candidates))) as pool:
            for item in pool.map(_inspect_one_candidate, candidates):
                if item is not None:
                    discovered.append(item)

    return {
        "sessions": discovered,
        "stats": stats,
        "suppressed_sandcastle_log_paths": suppressed_raw_logs,
    }


def unwrap_transcript_arg_value(val: Any) -> Any:
    if not isinstance(val, str) or not val:
        return val
    first = val[0]
    last = val[-1]
    if (
        (first == '"' and last == '"' and len(val) >= 2)
        or (first == "[" and last == "]")
        or (first == "{" and last == "}")
        or val in ("true", "false")
        or _NUM_RE.match(val)
    ):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val
    return val


def unwrap_transcript_args(raw_args: Any) -> Dict[str, Any]:
    if not isinstance(raw_args, dict):
        return {}
    return {k: unwrap_transcript_arg_value(v) for k, v in raw_args.items()}


def _strip_worktree_path_to_project_root(raw_path: Optional[str]) -> Optional[str]:
    if not isinstance(raw_path, str) or not raw_path:
        return None
    marker = "/.sandcastle/worktrees/"
    idx = raw_path.find(marker)
    if idx > 0:
        return raw_path[:idx]
    return raw_path


def _parse_workspace_uris(workspace_uris_json: Optional[str]) -> List[str]:
    if not isinstance(workspace_uris_json, str) or not workspace_uris_json.strip():
        return []
    try:
        arr = json.loads(workspace_uris_json)
    except json.JSONDecodeError:
        return []
    if not isinstance(arr, list):
        return []
    out: List[str] = []
    for uri in arr:
        if not isinstance(uri, str):
            continue
        if uri.startswith("file://"):
            try:
                out.append(unquote(urlparse(uri).path))
            except ValueError:
                out.append(unquote(uri[len("file://") :]))
        elif uri.startswith("/"):
            out.append(uri)
    return out


def _strip_line_selector(file_path: str) -> str:
    if not isinstance(file_path, str):
        return ""
    return _LINE_SELECTOR_RE.sub("", file_path.strip())


def _classify_loaded_skill_or_agent_path(raw_path: Any, paths: RsiPaths) -> Optional[str]:
    if not isinstance(raw_path, str) or not raw_path:
        return None
    clean = _strip_line_selector(raw_path)
    if not clean.endswith(".md") and not clean.endswith("SKILL.md"):
        return None
    if "/.sandcastle/worktrees/" in clean or "/skills/anatomy/" in clean:
        return None

    if _SKILL_FILE_RE.search(clean):
        return clean
    if _QWEN_FILE_RE.search(clean) and not clean.endswith("/qwen/README.md"):
        return clean
    if clean.endswith("/GEMINI.md"):
        return clean

    castle_root = str(paths.mycastle_repo)
    parent_dir = str(Path(clean).parent)
    in_castle_root = (
        parent_dir.lower() == castle_root.lower()
        if os.name == "posix" and os.uname().sysname == "Darwin"
        else parent_dir == castle_root
    )
    if in_castle_root:
        base = Path(clean).name.lower()
        if (
            base != "readme.md"
            and base != "language.md"
            and not base.startswith("functional_specification")
        ):
            return clean
    return None


def _parse_sandcastle_log_filename(file_name: str) -> Dict[str, Optional[str]]:
    stem = file_name[:-4] if file_name.endswith(".log") else file_name
    m = _LOG_FILENAME_RE.match(stem)
    if m:
        return {"session_id": stem, "run_id": m.group(1), "agent_name": m.group(2)}
    return {"session_id": stem, "run_id": None, "agent_name": None}


def _probe_sandcastle_log_header(log_path: str) -> Dict[str, Any]:
    parsed_name = _parse_sandcastle_log_filename(Path(log_path).name)
    workspace_path = str(Path(log_path).resolve().parents[2])
    created_at: Optional[str] = None
    agent_name = parsed_name["agent_name"]
    branch_name: Optional[str] = None
    kind = "empty"
    conversation_id: Optional[str] = None
    init_model: Optional[str] = None

    for line_no, line in stream_lines(log_path):
        trimmed = line.strip()
        if not trimmed:
            continue
        if not trimmed.startswith("{"):
            rm = _RUN_STARTED_RE.match(trimmed)
            if rm:
                created_at = rm.group(1).strip()
                continue
            am = _AGENT_HEADER_RE.match(trimmed)
            if am:
                agent_name = am.group(1).strip()
                continue
            bm = _BRANCH_HEADER_RE.match(trimmed)
            if bm:
                branch_name = bm.group(1).strip()
                continue
            if line_no >= 90:
                break
            continue

        try:
            ev = json.loads(trimmed)
        except json.JSONDecodeError:
            if line_no >= 90:
                break
            continue

        if isinstance(ev, dict):
            su = ev.get("step_update")
            cid = (
                ev.get("conversation_id")
                if isinstance(ev.get("conversation_id"), str)
                else su.get("conversation_id")
                if isinstance(su, dict) and isinstance(su.get("conversation_id"), str)
                else None
            )
            if cid:
                kind = "gemini"
                conversation_id = cid
                init_obj = ev.get("init")
                init_model = (
                    init_obj.get("model")
                    if isinstance(init_obj, dict) and isinstance(init_obj.get("model"), str)
                    else None
                )
                break
            if ev.get("event") in ("step_update", "result"):
                kind = "qwen"
                break

        if line_no >= 90:
            break

    return {
        "log_path": log_path,
        "session_id_from_log": parsed_name["session_id"],
        "run_id": parsed_name["run_id"],
        "agent_name": agent_name,
        "branch_name": branch_name,
        "created_at": created_at,
        "workspace_path": workspace_path,
        "kind": kind,
        "conversation_id": conversation_id,
        "init_model": init_model,
    }


def discover_sandcastle_log_files(
    extra_workspace_paths: Sequence[str] = (),
    since_ms: float = 0.0,
    now_ms: Optional[float] = None,
    paths: Optional[RsiPaths] = None,
    cancel_event: Optional[threading.Event] = None,
    *,
    scan_roots: Optional[Sequence[Union[Path, str]]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Discovers `.sandcastle/logs/*.log` up to depth 3 with `(st_dev, st_ino)` + `realpath` cycle tracking."""
    resolved_paths = paths or resolve_rsi_paths()
    current_ms = now_ms if now_ms is not None else time.time() * 1000.0

    sandcastle_log_dirs: Set[str] = set()
    sandcastle_log_dir_inodes: Set[Tuple[int, int]] = set()
    visited_real_dirs: Set[str] = set()
    visited_inodes: Set[Tuple[int, int]] = set()

    def _add_log_dir_if_present(project_dir: Optional[Union[Path, str]]) -> None:
        if not project_dir:
            return
        root_project = _strip_worktree_path_to_project_root(str(project_dir))
        if not root_project or _is_platodoom_sessions_path(root_project):
            return
        candidate_logs_dir = Path(root_project) / ".sandcastle" / "logs"
        if not candidate_logs_dir.is_dir():
            return
        try:
            st = os.stat(candidate_logs_dir)
            ikey = (st.st_dev, st.st_ino)
            if ikey in sandcastle_log_dir_inodes:
                return
            sandcastle_log_dir_inodes.add(ikey)
            rp = os.path.realpath(candidate_logs_dir)
        except OSError:
            rp = str(candidate_logs_dir.resolve())
        if not _is_platodoom_sessions_path(rp):
            sandcastle_log_dirs.add(rp)

    def _walk_for_sandcastle_dirs(dir_path: Union[Path, str], depth: int) -> None:
        _check_cancelled(cancel_event)
        if depth > 3 or _is_platodoom_sessions_path(dir_path):
            return
        try:
            st = os.stat(dir_path)
            rp = os.path.realpath(dir_path)
        except OSError:
            return
        inode_key = (st.st_dev, st.st_ino)
        if rp in visited_real_dirs or inode_key in visited_inodes:
            return
        visited_real_dirs.add(rp)
        visited_inodes.add(inode_key)

        _add_log_dir_if_present(rp)
        if depth == 3:
            return

        try:
            with os.scandir(rp) as it:
                entries = list(it)
        except OSError:
            return

        for ent in entries:
            try:
                if not ent.is_dir(follow_symlinks=True):
                    continue
            except OSError:
                continue
            name = ent.name
            if name.startswith(".") and name != ".sandcastle":
                continue
            if name == ".sandcastle" or name in PRUNED_DIR_NAMES:
                continue
            _walk_for_sandcastle_dirs(ent.path, depth + 1)

    eff_env = os.environ if env is None else env
    if scan_roots:
        eff_scan_roots = [str(Path(p).expanduser()) for p in scan_roots if str(p).strip()]
    else:
        raw_scan_roots = str(eff_env.get("RSI_SCAN_ROOTS") or "").strip()
        if raw_scan_roots:
            eff_scan_roots = [p.strip() for p in raw_scan_roots.split(os.pathsep) if p.strip()]
        else:
            home_dir = Path(str(eff_env.get("HOME") or Path.home())).expanduser()
            eff_scan_roots = [str(home_dir), str(home_dir / "Desktop")]

    for root in eff_scan_roots:
        if file_exists(root):
            _walk_for_sandcastle_dirs(root, 0)

    if not scan_roots:
        _add_log_dir_if_present(resolved_paths.mycastle_repo)
    for extra in extra_workspace_paths:
        _add_log_dir_if_present(extra)

    log_files: List[Dict[str, Any]] = []
    for logs_dir in sorted(sandcastle_log_dirs):
        if _is_platodoom_sessions_path(logs_dir):
            continue
        try:
            with os.scandir(logs_dir) as it:
                entries = list(it)
        except OSError:
            continue
        for ent in entries:
            try:
                if not ent.is_file(follow_symlinks=True):
                    continue
            except OSError:
                continue
            name = ent.name
            if not name.endswith(".log"):
                continue
            if name.endswith("-cli.log") or name.endswith("-blackboard.json"):
                continue
            try:
                st = ent.stat(follow_symlinks=True)
            except OSError:
                continue
            mtime_ms = st.st_mtime * 1000.0
            if mtime_ms < since_ms:
                continue
            log_files.append(
                {
                    "log_path": ent.path,
                    "mtime_ms": mtime_ms,
                    "size": st.st_size,
                    "is_recent_or_active": (current_ms - mtime_ms) < FIVE_MINUTES_MS,
                }
            )

    def _probe_item(item: Dict[str, Any]) -> Dict[str, Any]:
        _check_cancelled(cancel_event)
        if item["is_recent_or_active"]:
            return {**item, "kind": "active"}
        header = _probe_sandcastle_log_header(item["log_path"])
        return {**item, **header}

    if not log_files:
        return []
    with ThreadPoolExecutor(max_workers=min(8, len(log_files))) as pool:
        return list(pool.map(_probe_item, log_files))


def query_brain_candidates(
    since_sql_utc: str,
    paths: Optional[RsiPaths] = None,
) -> List[Dict[str, Any]]:
    """Queries `conversation_summaries.db` strictly read-only (`?mode=ro` + `PRAGMA query_only=ON`)."""
    resolved_paths = paths or resolve_rsi_paths()
    db_path = resolved_paths.summary_db_path
    if not file_exists(db_path):
        return []

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON;")
        cursor = conn.execute(
            """
            SELECT conversation_id, title, step_count, last_modified_time,
                   workspace_uris, status, agent_name,
                   parent_conversation_id, nesting_depth, not_fully_idle, killed, app_data_dir
            FROM conversation_summaries
            WHERE last_modified_time >= ?
            ORDER BY last_modified_time DESC
            """,
            (since_sql_utc,),
        )
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def inspect_native_transcript(
    transcript_path: Union[Path, str],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Streams compact Antigravity `transcript.jsonl` in O(1) memory, stopping immediately on RSI internal marker."""
    resolved_paths = paths or resolve_rsi_paths()
    is_rsi_internal = False
    first_user_prompt_title = ""
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    model_used: Optional[str] = None
    max_step_index = -1
    line_count = 0
    tool_call_count = 0
    file_edit_count = 0
    total_input_tokens = 0
    total_output_tokens = 0
    loaded_skills: List[str] = []
    loaded_skills_seen: Set[str] = set()
    git_commit_shas: List[str] = []
    edit_tool_calls: List[Dict[str, Any]] = []
    truncated_edit_step_indices: Set[int] = set()
    awaiting_git_commit_output = False

    for _line_no, line in stream_lines(transcript_path):
        trimmed = line.strip()
        if not trimmed.startswith("{"):
            continue
        line_count += 1
        try:
            obj = json.loads(trimmed)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        raw_si = obj.get("step_index")
        if isinstance(raw_si, int) and not isinstance(raw_si, bool) and raw_si > max_step_index:
            max_step_index = raw_si
        if isinstance(obj.get("created_at"), str):
            if not created_at:
                created_at = obj["created_at"]
            completed_at = obj["created_at"]
        if isinstance(obj.get("model"), str) and obj["model"]:
            model_used = obj["model"]
        if isinstance(obj.get("input_tokens"), (int, float)) and not isinstance(obj.get("input_tokens"), bool):
            total_input_tokens += int(obj["input_tokens"])
        if isinstance(obj.get("output_tokens"), (int, float)) and not isinstance(obj.get("output_tokens"), bool):
            total_output_tokens += int(obj["output_tokens"])

        msg_type = obj.get("type")
        step_for_generic = raw_si if isinstance(raw_si, int) and not isinstance(raw_si, bool) else 99
        if (
            (msg_type == "USER_INPUT" or (msg_type == "GENERIC" and step_for_generic <= 1))
            and isinstance(obj.get("content"), str)
        ):
            content_str = obj["content"]
            if RSI_INTERNAL_PROMPT_MARKER in content_str:
                is_rsi_internal = True
                break
            if not first_user_prompt_title and msg_type == "USER_INPUT":
                cleaned = re.sub(r"</?USER_REQUEST>", "", content_str).strip()
                for ln in cleaned.splitlines():
                    stripped_ln = ln.strip()
                    if stripped_ln and not stripped_ln.startswith("---"):
                        first_user_prompt_title = stripped_ln[:120]
                        break

        if awaiting_git_commit_output and msg_type == "GENERIC" and isinstance(obj.get("content"), str):
            for m in _GIT_COMMIT_SHA_RE.finditer(obj["content"]):
                git_commit_shas.append(m.group(1))

        tool_calls = obj.get("tool_calls")
        if isinstance(tool_calls, list) and tool_calls:
            awaiting_git_commit_output = False
            trunc_fields = obj.get("truncated_fields")
            is_truncated = isinstance(trunc_fields, list) and "tool_calls" in trunc_fields
            tool_call_count += len(tool_calls)
            for tc in tool_calls:
                if not isinstance(tc, dict):
                    continue
                tool_name = str(tc.get("name") or "")
                args = unwrap_transcript_args(tc.get("args"))

                if tool_name in READ_TOOL_NAMES:
                    read_target = (
                        args.get("Path")
                        or args.get("TargetFile")
                        or args.get("AbsolutePath")
                        or args.get("file_path")
                        or args.get("path")
                    )
                    classified = _classify_loaded_skill_or_agent_path(read_target, resolved_paths)
                    if classified and classified not in loaded_skills_seen:
                        loaded_skills_seen.add(classified)
                        loaded_skills.append(classified)
                elif tool_name in EDIT_TOOL_NAMES:
                    file_edit_count += 1
                    step_idx = (
                        raw_si
                        if isinstance(raw_si, int) and not isinstance(raw_si, bool)
                        else line_count - 1
                    )
                    edit_tool_calls.append(
                        {
                            "stepIndex": step_idx,
                            "step_index": step_idx,
                            "name": tool_name,
                            "args": args,
                            "truncated": is_truncated,
                        }
                    )
                    if is_truncated:
                        truncated_edit_step_indices.add(step_idx)
                elif tool_name in COMMAND_TOOL_NAMES:
                    cmd_str = str(args.get("CommandLine") or args.get("command") or args.get("cmd") or "")
                    if _GIT_COMMIT_CMD_RE.search(cmd_str):
                        awaiting_git_commit_output = True

    return {
        "is_rsi_internal": is_rsi_internal,
        "first_user_prompt_title": first_user_prompt_title,
        "created_at": created_at,
        "completed_at": completed_at,
        "model_used": model_used,
        "step_count": max_step_index + 1 if max_step_index >= 0 else line_count,
        "tool_call_count": tool_call_count,
        "file_edit_count": file_edit_count,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "loaded_skills": loaded_skills,
        "git_commit_shas": git_commit_shas,
        "edit_tool_calls": edit_tool_calls,
        "truncated_edit_step_indices": truncated_edit_step_indices,
    }


def _inspect_legacy_gemini_sandcastle_log(
    log_path: Union[Path, str],
    paths: RsiPaths,
) -> Dict[str, Any]:
    is_rsi_internal = False
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    model_used: Optional[str] = None
    max_step_index = 0
    tool_call_count = 0
    file_edit_count = 0
    total_input_tokens = 0
    total_output_tokens = 0
    loaded_skills: List[str] = []
    loaded_skills_seen: Set[str] = set()
    git_commit_shas: List[str] = []
    edit_tool_calls: List[Dict[str, Any]] = []

    for _line_no, line in stream_lines(log_path):
        trimmed = line.strip()
        if not trimmed:
            continue
        if not trimmed.startswith("{"):
            rm = _RUN_STARTED_RE.match(trimmed)
            if rm and not created_at:
                created_at = rm.group(1).strip()
            if RSI_INTERNAL_PROMPT_MARKER in trimmed:
                is_rsi_internal = True
                break
            continue

        try:
            ev = json.loads(trimmed)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue

        ev_type = ev.get("event")
        if ev_type == "init":
            init_obj = ev.get("init")
            if isinstance(init_obj, dict) and isinstance(init_obj.get("model"), str):
                model_used = init_obj["model"]
        elif ev_type == "step_update" and isinstance(ev.get("step_update"), dict):
            su = ev["step_update"]
            raw_si = su.get("step_index")
            if isinstance(raw_si, int) and not isinstance(raw_si, bool) and raw_si > max_step_index:
                max_step_index = raw_si
            if su.get("state") == "DONE" and isinstance(su.get("usage"), dict):
                usage = su["usage"]
                if isinstance(usage.get("input_tokens"), (int, float)):
                    total_input_tokens += int(usage["input_tokens"])
                if isinstance(usage.get("output_tokens"), (int, float)):
                    total_output_tokens += int(usage["output_tokens"])
            tool_info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
            if su.get("step_type") == "tool" and su.get("state") == "ACTIVE":
                tool_call_count += 1
                tool_name = str(su.get("tool_name") or tool_info.get("name") or "")
                params = tool_info.get("parameters") if isinstance(tool_info.get("parameters"), dict) else {}
                if tool_name in READ_TOOL_NAMES:
                    classified = _classify_loaded_skill_or_agent_path(
                        params.get("Path")
                        or params.get("TargetFile")
                        or params.get("file_path")
                        or params.get("path"),
                        paths,
                    )
                    if classified and classified not in loaded_skills_seen:
                        loaded_skills_seen.add(classified)
                        loaded_skills.append(classified)
                elif tool_name in EDIT_TOOL_NAMES:
                    file_edit_count += 1
                    step_idx = raw_si if isinstance(raw_si, int) and not isinstance(raw_si, bool) else tool_call_count
                    edit_tool_calls.append(
                        {
                            "stepIndex": step_idx,
                            "step_index": step_idx,
                            "name": tool_name,
                            "args": params,
                            "truncated": False,
                        }
                    )
            elif (
                su.get("step_type") == "tool"
                and su.get("state") == "DONE"
                and isinstance(tool_info.get("output"), str)
            ):
                params = tool_info.get("parameters") if isinstance(tool_info.get("parameters"), dict) else {}
                cmd = str(params.get("CommandLine") or "")
                if _GIT_COMMIT_CMD_RE.search(cmd):
                    for m in _GIT_COMMIT_SHA_RE.finditer(tool_info["output"]):
                        git_commit_shas.append(m.group(1))
        elif ev_type == "result":
            res_obj = ev.get("result")
            if isinstance(res_obj, dict) and isinstance(res_obj.get("usage"), dict):
                usage = res_obj["usage"]
                if total_input_tokens == 0 and isinstance(usage.get("input_tokens"), (int, float)):
                    total_input_tokens = int(usage["input_tokens"])
                if total_output_tokens == 0 and isinstance(usage.get("output_tokens"), (int, float)):
                    total_output_tokens = int(usage["output_tokens"])

    return {
        "is_rsi_internal": is_rsi_internal,
        "created_at": created_at,
        "completed_at": completed_at or created_at,
        "model_used": model_used,
        "step_count": max_step_index + 1,
        "tool_call_count": tool_call_count,
        "file_edit_count": file_edit_count,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "loaded_skills": loaded_skills,
        "git_commit_shas": git_commit_shas,
        "edit_tool_calls": edit_tool_calls,
        "truncated_edit_step_indices": set(),
    }


def _resolve_sandcastle_agent_file(
    source: str,
    agent_name: Optional[str],
    paths: RsiPaths,
) -> Optional[str]:
    if not agent_name:
        return None
    if source == "sandcastle-qwen":
        qwen_cand = paths.skills_repo / "qwen" / f"{agent_name}.md"
        if qwen_cand.exists():
            return str(qwen_cand)
        castle_fallback = paths.mycastle_repo / f"{agent_name}.md"
        if castle_fallback.exists():
            return str(castle_fallback)
        return None
    castle_cand = paths.mycastle_repo / f"{agent_name}.md"
    if castle_cand.exists():
        return str(castle_cand)
    return None


def _score_session_signal(s: Dict[str, Any]) -> float:
    skill_boost = len(s.get("loaded_skills") or ()) * 25
    edit_boost = min(int(s.get("file_edit_count") or 0), 20) * 8
    tool_boost = min(int(s.get("tool_call_count") or 0), 80) * 2
    ts_boost = _parse_iso_ms(s.get("completed_at")) / 1e12
    return skill_boost + edit_boost + tool_boost + ts_boost


def rank_and_cap_sessions(
    eligible: Sequence[Dict[str, Any]],
    mode: str,
    limit: Optional[int],
) -> List[Dict[str, Any]]:
    """Applies stratified high-signal diversity selection in `seed` mode or recency sort otherwise."""
    items = list(eligible or ())
    if limit is None or limit <= 0 or len(items) <= limit:
        return sorted(
            items,
            key=lambda s: str(s.get("completed_at") or s.get("created_at") or ""),
            reverse=True,
        )

    if mode != "seed":
        return sorted(
            items,
            key=lambda s: str(s.get("completed_at") or s.get("created_at") or ""),
            reverse=True,
        )[:limit]

    import math

    buckets: Dict[str, List[Dict[str, Any]]] = {
        "qwen": [],
        "sandcastle": [],
        "skillInteractive": [],
        "noEditEligible": [],
        "coding": [],
    }
    for s in items:
        src = s.get("source")
        if src == "sandcastle-qwen":
            buckets["qwen"].append(s)
        elif src == "sandcastle":
            buckets["sandcastle"].append(s)
        elif (s.get("file_edit_count") or 0) == 0 and not s.get("sandcastle_branch"):
            buckets["noEditEligible"].append(s)
        elif len(s.get("loaded_skills") or ()) > 0:
            buckets["skillInteractive"].append(s)
        else:
            buckets["coding"].append(s)

    for lst in buckets.values():
        lst.sort(key=_score_session_signal, reverse=True)

    picked: List[Dict[str, Any]] = []
    picked_ids: Set[str] = set()

    def _take_from(arr: List[Dict[str, Any]], max_count: int) -> None:
        taken = 0
        while arr and taken < max_count and len(picked) < limit:
            item = arr.pop(0)
            sid = item["session_id"]
            if sid not in picked_ids:
                picked_ids.add(sid)
                picked.append(item)
                taken += 1

    _take_from(buckets["qwen"], 1 if limit <= 10 else min(12, math.ceil(limit * 0.16)))
    _take_from(buckets["sandcastle"], 1 if limit <= 10 else math.ceil(limit * 0.28))
    _take_from(buckets["skillInteractive"], 1 if limit <= 10 else math.ceil(limit * 0.25))
    _take_from(buckets["noEditEligible"], 1 if limit <= 10 else max(2, math.floor(limit * 0.08)))
    _take_from(buckets["coding"], 1 if limit <= 10 else math.ceil(limit * 0.25))

    cycle_order = (
        buckets["skillInteractive"],
        buckets["coding"],
        buckets["sandcastle"],
        buckets["qwen"],
        buckets["noEditEligible"],
    )
    while len(picked) < limit:
        progress = False
        for bucket in cycle_order:
            if len(picked) >= limit:
                break
            while bucket:
                nxt = bucket.pop(0)
                sid = nxt["session_id"]
                if sid not in picked_ids:
                    picked_ids.add(sid)
                    picked.append(nxt)
                    progress = True
                    break
        if not progress:
            break

    return picked


def _parse_sources_set(sources: Optional[str]) -> Set[str]:
    raw = str(sources or "platodoom,sandcastle").strip().lower()
    if not raw or raw == "all":
        return {"platodoom", "sandcastle", "agy"}
    out: Set[str] = set()
    for part in raw.split(","):
        tok = part.strip()
        if tok in ("all", "*"):
            return {"platodoom", "sandcastle", "agy"}
        if tok in ("platodoom", "sandcastle", "agy"):
            out.add(tok)
    return out or {"platodoom", "sandcastle"}


def _build_explicit_extract_candidates(
    *,
    explicit_session_ids: Sequence[str],
    explicit_log_paths: Sequence[str],
    explicit_blackboard_paths: Sequence[str],
    explicit_platodoom_session_dirs: Sequence[str],
    extra_session_meta_by_id: Optional[Mapping[str, Mapping[str, Any]]],
    scored_set: Set[str],
    internal_set: Set[str],
    force_rescore: bool,
    now_ms: float,
    resolved_paths: RsiPaths,
    stats: Dict[str, int],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Set[str]]:
    """O(k) targeted candidate discovery for post-turn AFK outer-loop RSI (skips home scans)."""
    platodoom_out: List[Dict[str, Any]] = []
    bb_out: List[Dict[str, Any]] = []
    sc_log_cands: List[Dict[str, Any]] = []
    suppressed_logs: Set[str] = set()
    seen_sids: Set[str] = set()

    extra_bb_paths: List[str] = []
    extra_events_paths: List[str] = []
    for raw_bb in explicit_blackboard_paths or ():
        p = Path(str(raw_bb)).expanduser()
        if not p.is_file():
            continue
        rp = os.path.realpath(p)
        if rp.endswith("-events.ndjson") or rp.endswith("events.ndjson"):
            extra_events_paths.append(rp)
        else:
            extra_bb_paths.append(rp)
            cand_ev = p.parent / p.name.replace("-blackboard.json", "-events.ndjson")
            if cand_ev.is_file():
                extra_events_paths.append(os.path.realpath(cand_ev))
            # Suppress raw .sandcastle/logs/*.log in the same dir when Blackboard covers the run
            try:
                for ent in os.scandir(p.parent):
                    if ent.is_file() and ent.name.endswith(".log"):
                        suppressed_logs.add(os.path.realpath(ent.path))
            except OSError:
                pass

    # 1. Explicit platodoom session directories (each has session.json + omp/*.jsonl or transcript.jsonl)
    for raw_dir in explicit_platodoom_session_dirs or ():
        sdir = Path(str(raw_dir)).expanduser()
        if not sdir.is_dir():
            continue
        stats["platodoom_dirs_scanned"] += 1
        meta_json: Dict[str, Any] = {}
        sess_json_path = sdir / "session.json"
        if sess_json_path.is_file():
            loaded = read_json_safe(sess_json_path)
            if isinstance(loaded, dict):
                meta_json = loaded
        slug = sdir.name
        sid = str(meta_json.get("session_slug") or meta_json.get("session_id") or slug).strip() or slug
        if sid in seen_sids:
            continue
        if sid in internal_set:
            stats["excluded_rsi_internal"] += 1
            continue
        if not force_rescore and sid in scored_set:
            stats["excluded_watermark"] += 1
            continue

        omp_dir = sdir / "omp"
        omp_paths: List[Path] = []
        if omp_dir.is_dir():
            try:
                omp_paths = sorted(
                    (Path(e.path) for e in os.scandir(omp_dir) if e.is_file() and e.name.endswith(".jsonl")),
                    key=lambda p: p.name,
                )
            except OSError:
                omp_paths = []
        fallback_tp = sdir / "transcript.jsonl"
        has_fallback_tp = fallback_tp.is_file()
        if not omp_paths and not has_fallback_tp:
            stats["excluded_missing_transcript"] += 1
            continue

        scan = _inspect_platodoom_session_files(
            omp_paths=omp_paths,
            transcript_path=fallback_tp if (not omp_paths and has_fallback_tp) else None,
            paths=resolved_paths,
        )
        if scan["is_rsi_internal"]:
            stats["excluded_rsi_internal"] += 1
            register_rsi_internal_id(sid, paths=resolved_paths)
            continue

        primary_path = str(omp_paths[0]) if omp_paths else str(fallback_tp)
        extra_meta = dict((extra_session_meta_by_id or {}).get(sid) or {})
        ws = _strip_worktree_path_to_project_root(
            str(extra_meta.get("workspace_path") or meta_json.get("workspace_dir") or scan.get("workspace_hint") or "")
        )
        # If any explicit sandcastle log belongs to the same session slug, suppress the raw duplicate log
        if extra_meta.get("raw_log_path"):
            try:
                suppressed_logs.add(os.path.realpath(str(extra_meta["raw_log_path"])))
            except OSError:
                pass

        rec: Dict[str, Any] = {
            "session_id": sid,
            "source": str(extra_meta.get("source") or meta_json.get("source") or "platodoom-afk"),
            "title": str(extra_meta.get("title") or meta_json.get("title") or scan.get("first_user_prompt") or sid),
            "created_at": str(meta_json.get("created_at") or scan.get("created_at") or _iso_from_ms(now_ms)),
            "completed_at": str(meta_json.get("updated_at") or scan.get("completed_at") or _iso_from_ms(now_ms)),
            "workspace_path": ws,
            "model_used": str(extra_meta.get("model_used") or meta_json.get("active_model") or scan.get("model_used") or "unknown"),
            "agent_role": extra_meta.get("agent_role") or meta_json.get("agent_role"),
            "step_count": max(1, int(scan.get("step_count") or 0)),
            "user_turn_count": max(1, int(scan.get("user_turn_count") or 0)),
            "tool_call_count": int(scan.get("tool_call_count") or 0),
            "file_edit_count": int(scan.get("file_edit_count") or 0),
            "total_input_tokens": int(meta_json.get("total_prompt_tokens") or 0),
            "total_output_tokens": int(meta_json.get("total_completion_tokens") or 0),
            "transcript_path": primary_path,
            "transcript_full_path": None,
            "sandcastle_log_path": None,
            "sandcastle_agent_file": extra_meta.get("sandcastle_agent_file"),
            "sandcastle_branch": extra_meta.get("sandcastle_branch") or meta_json.get("branch"),
            "loaded_skills": list(scan.get("loaded_skills") or ()),
            "blackboard_paths": list(dict.fromkeys([*(extra_meta.get("blackboard_paths") or ()), *extra_bb_paths])),
            "events_paths": list(dict.fromkeys([*(extra_meta.get("events_paths") or ()), *extra_events_paths])),
            "omp_log_paths": [],
            "_omp_transcript_paths": [str(p) for p in omp_paths],
            "_session_dir": str(sdir),
            "_diff_hints": {
                "git_commit_shas": list(scan.get("git_commit_shas") or ()),
                "edit_tool_calls": list(scan.get("edit_tool_calls") or ()),
                "truncated_edit_step_indices": set(),
            },
        }
        for mk, mv in extra_meta.items():
            if mk not in rec or rec[mk] in (None, "", []):
                rec[mk] = mv
        seen_sids.add(sid)
        platodoom_out.append(rec)

    # 2. Explicit Blackboard files (as standalone session when no platodoom session already carries them)
    for bb_fp in extra_bb_paths:
        bb_p = Path(bb_fp)
        bb_sid = (
            bb_p.parent.name
            if bb_p.name.lower() == "blackboard.jsonl"
            else re.sub(r"-blackboard\.json$", "", bb_p.stem, flags=re.IGNORECASE)
        )
        if bb_sid in seen_sids or bb_sid in internal_set:
            continue
        if not force_rescore and bb_sid in scored_set:
            stats["excluded_watermark"] += 1
            continue
        try:
            mtime_ms = os.stat(bb_fp).st_mtime * 1000.0
        except OSError:
            mtime_ms = now_ms
        extra_meta = dict((extra_session_meta_by_id or {}).get(bb_sid) or {})
        bb_rec: Dict[str, Any] = {
            "session_id": bb_sid,
            "source": "sandcastle-blackboard",
            "title": str(extra_meta.get("title") or f"Sandcastle Blackboard ({bb_sid})"),
            "created_at": _iso_from_ms(mtime_ms),
            "completed_at": _iso_from_ms(mtime_ms),
            "workspace_path": _strip_worktree_path_to_project_root(extra_meta.get("workspace_path")),
            "model_used": str(extra_meta.get("model_used") or "sandcastle-swarm"),
            "agent_role": str(extra_meta.get("agent_role") or "coordinator"),
            "step_count": 1,
            "tool_call_count": 0,
            "file_edit_count": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "transcript_path": bb_fp,
            "transcript_full_path": None,
            "sandcastle_log_path": None,
            "sandcastle_agent_file": None,
            "sandcastle_branch": extra_meta.get("sandcastle_branch"),
            "blackboard_paths": [bb_fp],
            "events_paths": list(extra_events_paths),
            "loaded_skills": [],
            "_diff_hints": {},
        }
        seen_sids.add(bb_sid)
        bb_out.append(bb_rec)

    # 3. Explicit raw Sandcastle logs (suppressed automatically if already linked/covered above)
    for raw_lp in explicit_log_paths or ():
        lp = Path(str(raw_lp)).expanduser()
        if not lp.is_file():
            continue
        rp_log = os.path.realpath(lp)
        if rp_log in suppressed_logs:
            stats["suppressed_duplicate_sandcastle_logs"] += 1
            continue
        try:
            st = os.stat(rp_log)
        except OSError:
            continue
        probed = _probe_sandcastle_log_header(rp_log)
        probed["mtime_ms"] = st.st_mtime * 1000.0
        sc_log_cands.append(probed)

    # 4. Explicit AGY brain conversation IDs
    explicit_brain_rows: Dict[str, Dict[str, Any]] = {}
    for cid in explicit_session_ids or ():
        clean_cid = str(cid or "").strip()
        if not clean_cid or clean_cid in seen_sids:
            continue
        tp = resolved_paths.brain_dir / clean_cid / ".system_generated" / "logs" / "transcript.jsonl"
        if tp.is_file():
            try:
                mtime_ms = os.stat(tp).st_mtime * 1000.0
            except OSError:
                mtime_ms = now_ms
            extra_meta = dict((extra_session_meta_by_id or {}).get(clean_cid) or {})
            ws = extra_meta.get("workspace_path")
            explicit_brain_rows[clean_cid] = {
                "conversation_id": clean_cid,
                "title": str(extra_meta.get("title") or clean_cid),
                "step_count": 0,
                "last_modified_time": _iso_from_ms(mtime_ms),
                "workspace_uris": json.dumps([f"file://{ws}"] if ws else []),
                "status": "CASCADE_RUN_STATUS_IDLE",
                "agent_name": str(extra_meta.get("agent_role") or ""),
                "parent_conversation_id": "",
                "nesting_depth": 0,
                "not_fully_idle": 0,
                "killed": 0,
                "app_data_dir": "antigravity-cli",
            }

    stats["platodoom_sessions_found"] = len(platodoom_out)
    stats["sandcastle_logs_scanned"] = len(sc_log_cands)
    return platodoom_out, bb_out, sc_log_cands, suppressed_logs, explicit_brain_rows  # type: ignore[return-value]


def run_extract_stage(
    run_id: str,
    mode: str = "weekly",
    since: Optional[str] = None,
    limit: Optional[int] = None,
    session_filter: Optional[str] = None,
    force_rescore: bool = False,
    no_watermark: bool = False,
    logger: Optional[Any] = None,
    cancel_event: Optional[threading.Event] = None,
    paths: Optional[RsiPaths] = None,
    *,
    sources: str = "platodoom,sandcastle,agy",
    include_recent: bool = False,
    scan_roots: Optional[Sequence[Union[Path, str]]] = None,
    env: Optional[Mapping[str, str]] = None,
    explicit_session_ids: Optional[Sequence[str]] = None,
    explicit_log_paths: Optional[Sequence[str]] = None,
    explicit_blackboard_paths: Optional[Sequence[str]] = None,
    explicit_platodoom_session_dirs: Optional[Sequence[str]] = None,
    extra_session_meta_by_id: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Executes Step 1 (`extract`): discovery, deduplication, Qwen coalescing, FS-011 zero-LLM filtering,
    3-pass joint secret scrubbing, `0o600` filtered traces & redacted diffs, and `manifest.json`."""
    eff_env = os.environ if env is None else env
    resolved_paths = paths or resolve_rsi_paths(env=eff_env)
    enabled_sources = _parse_sources_set(sources)
    started_monotonic = time.monotonic()
    now_ms = time.time() * 1000.0

    effective_limit: Optional[int]
    if limit == 0:
        effective_limit = None
    elif isinstance(limit, int) and not isinstance(limit, bool) and limit > 0:
        effective_limit = limit
    elif mode == "seed":
        effective_limit = 75
    else:
        effective_limit = None

    run_dir = resolved_paths.runs_dir / run_id
    filtered_dir = run_dir / "filtered"
    qwen_logs_dir = run_dir / "qwen-logs"
    diffs_dir = run_dir / "diffs"
    ensure_dir_cached(run_dir)

    with ThreadPoolExecutor(max_workers=2) as init_pool:
        wm_fut = init_pool.submit(load_watermark, resolved_paths)
        hv_fut = init_pool.submit(_get_harness_versions_safe, resolved_paths)
        wm_bundle = wm_fut.result()
        harness_versions = hv_fut.result()

    scored_set: Set[str] = wm_bundle["scored_set"]
    internal_set: Set[str] = wm_bundle["internal_set"]
    watermark_raw: Dict[str, Any] = wm_bundle["raw"]

    if since:
        since_sql_utc = normalize_sqlite_timestamp(since)
        since_brain_ms = _ms_from_sqlite_utc(since_sql_utc)
        since_sandcastle_ms = since_brain_ms
    elif mode == "seed":
        since_sql_utc = SEED_DEFAULT_BRAIN_SINCE
        since_brain_ms = _SEED_DEFAULT_BRAIN_SINCE_MS
        since_sandcastle_ms = SEED_DEFAULT_SANDCASTLE_SINCE_MS
    elif watermark_raw.get("last_run_at"):
        since_sql_utc = normalize_sqlite_timestamp(watermark_raw["last_run_at"])
        since_brain_ms = _ms_from_sqlite_utc(since_sql_utc)
        since_sandcastle_ms = since_brain_ms
    else:
        seven_days_ago_ms = now_ms - 7 * 24 * 3_600_000.0
        since_sql_utc = normalize_sqlite_timestamp(_iso_from_ms(seven_days_ago_ms))
        since_brain_ms = seven_days_ago_ms
        since_sandcastle_ms = seven_days_ago_ms

    if logger is not None:
        limit_label = effective_limit if effective_limit is not None else "unlimited"
        sess_suffix = f", session={session_filter}" if session_filter else ""
        logger.info(
            f"Step 1 [extract]: mode={mode}, sources={','.join(sorted(enabled_sources))}, "
            f"since='{since_sql_utc}', limit={limit_label}{sess_suffix}"
        )

    stats: Dict[str, int] = {
        "platodoom_dirs_scanned": 0,
        "platodoom_sessions_found": 0,
        "db_candidates": 0,
        "sandcastle_logs_scanned": 0,
        "suppressed_duplicate_sandcastle_logs": 0,
        "deduplicated_sandcastle_gemini": 0,
        "deduplicated_inodes": 0,
        "qwen_logs_coalesced": 0,
        "excluded_synthetic": 0,
        "excluded_zero_turn_stub": 0,
        "excluded_watermark": 0,
        "excluded_rsi_internal": 0,
        "excluded_active_or_recent": 0,
        "excluded_subagent": 0,
        "excluded_missing_transcript": 0,
        "excluded_trivial_qa": 0,
        "eligible_total": 0,
        "selected_count": 0,
    }
    stats_lock = threading.Lock()

    def _inc_stat(key: str, delta: int = 1) -> None:
        with stats_lock:
            stats[key] = stats.get(key, 0) + delta

    _check_cancelled(cancel_event)

    explicit_mode = any(
        x is not None and len(x) > 0
        for x in (
            explicit_session_ids,
            explicit_log_paths,
            explicit_blackboard_paths,
            explicit_platodoom_session_dirs,
        )
    )

    platodoom_eligible: List[Dict[str, Any]] = []
    suppressed_sandcastle_log_paths: Set[str] = set()
    db_rows: List[Dict[str, Any]] = []
    db_workspace_paths: List[str] = []
    db_workspace_seen: Set[str] = set()
    db_row_by_id: Dict[str, Dict[str, Any]] = {}
    sandcastle_candidates: List[Dict[str, Any]] = []
    standalone_blackboard_eligible: List[Dict[str, Any]] = []

    if explicit_mode:
        (
            platodoom_eligible,
            standalone_blackboard_eligible,
            sandcastle_candidates,
            suppressed_sandcastle_log_paths,
            explicit_brain_rows,
        ) = _build_explicit_extract_candidates(
            explicit_session_ids=explicit_session_ids or (),
            explicit_log_paths=explicit_log_paths or (),
            explicit_blackboard_paths=explicit_blackboard_paths or (),
            explicit_platodoom_session_dirs=explicit_platodoom_session_dirs or (),
            extra_session_meta_by_id=extra_session_meta_by_id,
            scored_set=scored_set,
            internal_set=internal_set,
            force_rescore=force_rescore,
            now_ms=now_ms,
            resolved_paths=resolved_paths,
            stats=stats,
        )
        db_row_by_id.update(explicit_brain_rows)
        include_recent = True
    else:
        # 1. Authoritative `platodoom` terminal chat discovery
        if "platodoom" in enabled_sources:
            plato_res = discover_platodoom_sessions(
                scan_roots=scan_roots or (),
                since_ms=since_sandcastle_ms,
                now_ms=now_ms,
                include_recent=include_recent,
                paths=resolved_paths,
                env=eff_env,
                cancel_event=cancel_event,
            )
            p_stats = plato_res["stats"]
            for k in (
                "platodoom_dirs_scanned",
                "excluded_synthetic",
                "excluded_zero_turn_stub",
                "excluded_active_or_recent",
                "excluded_rsi_internal",
                "excluded_missing_transcript",
                "deduplicated_inodes",
            ):
                stats[k] += int(p_stats.get(k, 0))
            suppressed_sandcastle_log_paths.update(plato_res.get("suppressed_sandcastle_log_paths") or ())
            for ps in plato_res["sessions"]:
                sid = ps["session_id"]
                if session_filter and sid != session_filter:
                    continue
                if sid in internal_set:
                    stats["excluded_rsi_internal"] += 1
                    continue
                if not force_rescore and sid in scored_set:
                    stats["excluded_watermark"] += 1
                    continue
                platodoom_eligible.append(ps)
            stats["platodoom_sessions_found"] = len(platodoom_eligible)

        # 2. Optional AGY brain discovery
        if "agy" in enabled_sources:
            db_rows = query_brain_candidates(since_sql_utc, paths=resolved_paths)
            stats["db_candidates"] = len(db_rows)
            for row in db_rows:
                cid = row["conversation_id"]
                db_row_by_id[cid] = row
                for wp in _parse_workspace_uris(row.get("workspace_uris")):
                    if wp not in db_workspace_seen:
                        db_workspace_seen.add(wp)
                        db_workspace_paths.append(wp)

            if resolved_paths.brain_dir.is_dir():
                try:
                    with os.scandir(resolved_paths.brain_dir) as it:
                        for ent in it:
                            _check_cancelled(cancel_event)
                            try:
                                if not ent.is_dir(follow_symlinks=True) or ent.name in db_row_by_id:
                                    continue
                            except OSError:
                                continue
                            tp = Path(ent.path) / ".system_generated" / "logs" / "transcript.jsonl"
                            try:
                                st = os.stat(tp)
                            except OSError:
                                continue
                            mtime_ms = st.st_mtime * 1000.0
                            if mtime_ms >= since_brain_ms:
                                db_row_by_id[ent.name] = {
                                    "conversation_id": ent.name,
                                    "title": "",
                                    "step_count": 0,
                                    "last_modified_time": _iso_from_ms(mtime_ms),
                                    "workspace_uris": "[]",
                                    "status": "CASCADE_RUN_STATUS_IDLE",
                                    "agent_name": "",
                                    "parent_conversation_id": "",
                                    "nesting_depth": 0,
                                    "not_fully_idle": 0,
                                    "killed": 0,
                                    "app_data_dir": "antigravity-cli",
                                }
                except OSError:
                    pass

        # 3. Sandcastle Blackboard & log discovery
        if "sandcastle" in enabled_sources:
            extra_ws_for_sc = list(db_workspace_paths)
            if scan_roots:
                for r in scan_roots:
                    extra_ws_for_sc.append(str(r))

            seen_bb_inodes: Set[Tuple[int, int]] = set()
            for ws_raw in list(dict.fromkeys(extra_ws_for_sc)):
                ws_bb = _discover_linked_blackboards(ws_raw, seen_inodes=seen_bb_inodes)
                if not ws_bb["blackboard_paths"]:
                    continue
                for bb_fp in ws_bb["blackboard_paths"]:
                    try:
                        bb_st = os.stat(bb_fp)
                    except OSError:
                        continue
                    bb_mtime_ms = bb_st.st_mtime * 1000.0
                    if not include_recent and (now_ms - bb_mtime_ms) < FIVE_MINUTES_MS:
                        stats["excluded_active_or_recent"] += 1
                        continue
                    if since_sandcastle_ms > 0 and bb_mtime_ms < since_sandcastle_ms:
                        continue
                    bb_p = Path(bb_fp)
                    bb_sid = (
                        bb_p.parent.name
                        if bb_p.name.lower() == "blackboard.jsonl"
                        else re.sub(r"-blackboard\.json$", "", bb_p.stem, flags=re.IGNORECASE)
                    )
                    if session_filter and bb_sid != session_filter:
                        continue
                    if bb_sid in internal_set:
                        stats["excluded_rsi_internal"] += 1
                        continue
                    if not force_rescore and bb_sid in scored_set:
                        stats["excluded_watermark"] += 1
                        continue
                    standalone_blackboard_eligible.append(
                        {
                            "session_id": bb_sid,
                            "source": "sandcastle-blackboard",
                            "title": f"Sandcastle Blackboard ({bb_sid})",
                            "created_at": _iso_from_ms(bb_mtime_ms),
                            "completed_at": _iso_from_ms(bb_mtime_ms),
                            "workspace_path": _strip_worktree_path_to_project_root(ws_raw),
                            "model_used": "sandcastle-swarm",
                            "agent_role": "coordinator",
                            "step_count": 1,
                            "tool_call_count": 0,
                            "file_edit_count": 0,
                            "total_input_tokens": 0,
                            "total_output_tokens": 0,
                            "transcript_path": bb_fp,
                            "transcript_full_path": None,
                            "sandcastle_log_path": None,
                            "sandcastle_agent_file": None,
                            "sandcastle_branch": None,
                            "blackboard_paths": [bb_fp],
                            "events_paths": list(ws_bb["events_paths"]),
                            "loaded_skills": [],
                            "_diff_hints": {},
                        }
                    )
                for lrp in ws_bb["linked_raw_log_paths"]:
                    suppressed_sandcastle_log_paths.add(lrp)

            raw_sc_cands = discover_sandcastle_log_files(
                extra_workspace_paths=extra_ws_for_sc,
                since_ms=since_sandcastle_ms,
                now_ms=now_ms,
                paths=resolved_paths,
                cancel_event=cancel_event,
                scan_roots=scan_roots,
                env=eff_env,
            )
            for sc_item in raw_sc_cands:
                try:
                    rp_log = os.path.realpath(sc_item["log_path"])
                except OSError:
                    rp_log = str(sc_item["log_path"])
                if rp_log in suppressed_sandcastle_log_paths:
                    stats["suppressed_duplicate_sandcastle_logs"] += 1
                    continue
                sandcastle_candidates.append(sc_item)
            stats["sandcastle_logs_scanned"] = len(sandcastle_candidates)

    gemini_log_by_conv_id: Dict[str, Dict[str, Any]] = {}
    standalone_qwen_logs: List[Dict[str, Any]] = []
    legacy_gemini_logs: List[Dict[str, Any]] = []

    for sc in sandcastle_candidates:
        kind = sc.get("kind")
        if kind == "active":
            stats["excluded_active_or_recent"] += 1
            continue
        if kind == "gemini" and sc.get("conversation_id"):
            cid = sc["conversation_id"]
            gemini_log_by_conv_id[cid] = sc
            if cid not in db_row_by_id:
                brain_tp = resolved_paths.brain_dir / cid / ".system_generated" / "logs" / "transcript.jsonl"
                if file_exists(brain_tp):
                    db_row_by_id[cid] = {
                        "conversation_id": cid,
                        "title": f"{sc.get('agent_name') or 'sandcastle'} ({sc.get('run_id') or 'run'})",
                        "step_count": 0,
                        "last_modified_time": sc.get("created_at") or _iso_from_ms(sc["mtime_ms"]),
                        "workspace_uris": json.dumps(
                            [f"file://{sc['workspace_path']}"] if sc.get("workspace_path") else []
                        ),
                        "status": "CASCADE_RUN_STATUS_IDLE",
                        "agent_name": sc.get("agent_name") or "",
                        "parent_conversation_id": "",
                        "nesting_depth": 0,
                        "not_fully_idle": 0,
                        "killed": 0,
                        "app_data_dir": "antigravity-cli",
                    }
                else:
                    legacy_gemini_logs.append(sc)
        elif kind == "qwen":
            standalone_qwen_logs.append(sc)

    active_env_conv_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    brain_work_items: List[Tuple[str, Dict[str, Any], Optional[Dict[str, Any]]]] = []

    for conv_id, row in db_row_by_id.items():
        joined_sc = gemini_log_by_conv_id.get(conv_id)
        if joined_sc is not None:
            stats["deduplicated_sandcastle_gemini"] += 1

        if (
            session_filter
            and conv_id != session_filter
            and (joined_sc is None or joined_sc.get("session_id_from_log") != session_filter)
        ):
            continue

        if conv_id in internal_set:
            stats["excluded_rsi_internal"] += 1
            continue
        if active_env_conv_id and conv_id == active_env_conv_id:
            stats["excluded_active_or_recent"] += 1
            continue
        if not force_rescore and conv_id in scored_set:
            stats["excluded_watermark"] += 1
            continue
        if row.get("status") == "CASCADE_RUN_STATUS_RUNNING" or int(row.get("not_fully_idle") or 0) != 0:
            stats["excluded_active_or_recent"] += 1
            continue

        parent_cid = row.get("parent_conversation_id")
        is_subagent = (
            (isinstance(parent_cid, str) and len(parent_cid) > 0)
            or int(row.get("nesting_depth") or 0) > 0
        )
        subagent_name = str(row.get("agent_name") or "").strip().lower()
        if is_subagent and joined_sc is None and subagent_name in EXCLUDED_UTILITY_SUBAGENTS:
            stats["excluded_subagent"] += 1
            continue

        brain_work_items.append((conv_id, row, joined_sc))

    def _inspect_brain_item(item: Tuple[str, Dict[str, Any], Optional[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
        _check_cancelled(cancel_event)
        conv_id, row, joined_sc = item
        logs_base = resolved_paths.brain_dir / conv_id / ".system_generated" / "logs"
        transcript_path = logs_base / "transcript.jsonl"
        try:
            tp_stat = os.stat(transcript_path)
        except OSError:
            _inc_stat("excluded_missing_transcript")
            return None

        tp_mtime_ms = tp_stat.st_mtime * 1000.0
        if not include_recent and (now_ms - tp_mtime_ms) < FIVE_MINUTES_MS:
            _inc_stat("excluded_active_or_recent")
            return None

        transcript_full_cand = logs_base / "transcript_full.jsonl"
        has_full = file_exists(transcript_full_cand)

        scan = inspect_native_transcript(transcript_path, paths=resolved_paths)
        if scan["is_rsi_internal"]:
            _inc_stat("excluded_rsi_internal")
            register_rsi_internal_id(conv_id, paths=resolved_paths)
            return None

        source = "sandcastle" if joined_sc is not None else "antigravity-cli"
        sandcastle_agent_file = (
            _resolve_sandcastle_agent_file("sandcastle", joined_sc.get("agent_name"), resolved_paths)
            if joined_sc is not None
            else None
        )

        if (
            scan["file_edit_count"] == 0
            and not scan["loaded_skills"]
            and not sandcastle_agent_file
            and scan["tool_call_count"] < 3
        ):
            _inc_stat("excluded_trivial_qa")
            return None

        raw_workspaces = _parse_workspace_uris(row.get("workspace_uris"))
        raw_workspace = (
            joined_sc.get("workspace_path")
            if joined_sc is not None and joined_sc.get("workspace_path")
            else (raw_workspaces[0] if raw_workspaces else None)
        )
        workspace_path = _strip_worktree_path_to_project_root(raw_workspace)

        row_title = row.get("title")
        if isinstance(row_title, str) and row_title.strip():
            title = row_title.strip()
        elif joined_sc is not None:
            agent_lbl = joined_sc.get("agent_name") or "agent"
            run_lbl = joined_sc.get("run_id") or conv_id[:8]
            title = f"Sandcastle {agent_lbl} ({run_lbl})"
        else:
            title = scan["first_user_prompt_title"] or conv_id

        return {
            "session_id": conv_id,
            "source": source,
            "title": title,
            "created_at": scan["created_at"] or (joined_sc.get("created_at") if joined_sc else None),
            "completed_at": scan["completed_at"] or _iso_from_ms(tp_mtime_ms),
            "workspace_path": workspace_path,
            "model_used": scan["model_used"] or (joined_sc.get("init_model") if joined_sc else None) or "unknown",
            "agent_role": joined_sc.get("agent_name") if joined_sc else None,
            "step_count": scan["step_count"] or int(row.get("step_count") or 0),
            "tool_call_count": scan["tool_call_count"],
            "file_edit_count": scan["file_edit_count"],
            "total_input_tokens": scan["total_input_tokens"],
            "total_output_tokens": scan["total_output_tokens"],
            "transcript_path": str(transcript_path),
            "transcript_full_path": str(transcript_full_cand) if has_full else None,
            "sandcastle_log_path": joined_sc["log_path"] if joined_sc else None,
            "sandcastle_agent_file": sandcastle_agent_file,
            "sandcastle_branch": joined_sc.get("branch_name") if joined_sc else None,
            "loaded_skills": scan["loaded_skills"],
            "_diff_hints": {
                "git_commit_shas": scan["git_commit_shas"],
                "edit_tool_calls": scan["edit_tool_calls"],
                "truncated_edit_step_indices": scan["truncated_edit_step_indices"],
            },
        }

    inspected_brain: List[Optional[Dict[str, Any]]] = []
    if brain_work_items:
        with ThreadPoolExecutor(max_workers=min(8, len(brain_work_items))) as pool:
            inspected_brain = list(pool.map(_inspect_brain_item, brain_work_items))

    # Legacy Gemini Sandcastle logs lacking brain transcript.jsonl
    filtered_legacy_gemini: List[Dict[str, Any]] = []
    for sc in legacy_gemini_logs:
        sid = sc["session_id_from_log"]
        cid = sc.get("conversation_id")
        if session_filter and sid != session_filter and cid != session_filter:
            continue
        if sid in internal_set or (cid and cid in internal_set):
            stats["excluded_rsi_internal"] += 1
            continue
        if not force_rescore and (sid in scored_set or (cid and cid in scored_set)):
            stats["excluded_watermark"] += 1
            continue
        filtered_legacy_gemini.append(sc)

    def _inspect_legacy_item(sc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        _check_cancelled(cancel_event)
        scan = _inspect_legacy_gemini_sandcastle_log(sc["log_path"], resolved_paths)
        if scan["is_rsi_internal"]:
            _inc_stat("excluded_rsi_internal")
            return None
        agent_file = _resolve_sandcastle_agent_file("sandcastle", sc.get("agent_name"), resolved_paths)
        if (
            scan["file_edit_count"] == 0
            and not scan["loaded_skills"]
            and not agent_file
            and scan["tool_call_count"] < 3
        ):
            _inc_stat("excluded_trivial_qa")
            return None
        sid = sc["session_id_from_log"]
        return {
            "session_id": sid,
            "source": "sandcastle",
            "title": f"Sandcastle {sc.get('agent_name') or 'agent'} ({sc.get('run_id') or sid})",
            "created_at": scan["created_at"] or sc.get("created_at") or None,
            "completed_at": _iso_from_ms(sc["mtime_ms"]),
            "workspace_path": _strip_worktree_path_to_project_root(sc.get("workspace_path")),
            "model_used": scan["model_used"] or sc.get("init_model") or "gemini-sandcastle",
            "agent_role": sc.get("agent_name") or None,
            "step_count": scan["step_count"],
            "tool_call_count": scan["tool_call_count"],
            "file_edit_count": scan["file_edit_count"],
            "total_input_tokens": scan["total_input_tokens"],
            "total_output_tokens": scan["total_output_tokens"],
            "transcript_path": None,
            "transcript_full_path": None,
            "sandcastle_log_path": sc["log_path"],
            "sandcastle_agent_file": agent_file,
            "sandcastle_branch": sc.get("branch_name") or None,
            "loaded_skills": scan["loaded_skills"],
            "_diff_hints": {
                "git_commit_shas": scan["git_commit_shas"],
                "edit_tool_calls": scan["edit_tool_calls"],
                "truncated_edit_step_indices": scan["truncated_edit_step_indices"],
            },
        }

    inspected_legacy_gemini: List[Optional[Dict[str, Any]]] = []
    if filtered_legacy_gemini:
        with ThreadPoolExecutor(max_workers=min(4, len(filtered_legacy_gemini))) as pool:
            inspected_legacy_gemini = list(pool.map(_inspect_legacy_item, filtered_legacy_gemini))

    # Standalone Qwen Sandcastle logs
    filtered_qwen_logs: List[Dict[str, Any]] = []
    for sc in standalone_qwen_logs:
        sid = sc["session_id_from_log"]
        if session_filter and sid != session_filter:
            continue
        if sid in internal_set:
            stats["excluded_rsi_internal"] += 1
            continue
        if not force_rescore and sid in scored_set:
            stats["excluded_watermark"] += 1
            continue
        filtered_qwen_logs.append(sc)

    coalesced_qwen_paths: Dict[str, Path] = {}
    qwen_paths_lock = threading.Lock()

    def _inspect_qwen_item(sc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        _check_cancelled(cancel_event)
        sid = sc["session_id_from_log"]
        dest_jsonl_path = qwen_logs_dir / f"{sid}.jsonl"
        meta = coalesce_qwen_log(sc["log_path"], dest_jsonl_path, paths=resolved_paths)
        with qwen_paths_lock:
            coalesced_qwen_paths[sid] = dest_jsonl_path
        _inc_stat("qwen_logs_coalesced")

        agent_name = meta.get("agent_name") or sc.get("agent_name")
        sandcastle_agent_file = _resolve_sandcastle_agent_file("sandcastle-qwen", agent_name, resolved_paths)

        if (
            (meta.get("file_edit_count") or 0) == 0
            and not meta.get("loaded_skills")
            and not sandcastle_agent_file
            and (meta.get("tool_call_count") or 0) < 3
        ):
            _inc_stat("excluded_trivial_qa")
            try:
                dest_jsonl_path.unlink(missing_ok=True)
            except OSError:
                pass
            with qwen_paths_lock:
                coalesced_qwen_paths.pop(sid, None)
            return None

        raw_loaded = meta.get("loaded_skills") or []
        norm_loaded: List[str] = []
        norm_seen: Set[str] = set()
        for p in raw_loaded:
            classified = _classify_loaded_skill_or_agent_path(p, resolved_paths) or p
            if isinstance(classified, str) and "/.sandcastle/worktrees/" not in classified:
                if classified not in norm_seen:
                    norm_seen.add(classified)
                    norm_loaded.append(classified)

        return {
            "session_id": sid,
            "source": "sandcastle-qwen",
            "title": f"Qwen Sandcastle {agent_name or 'agent'} ({sc.get('run_id') or sid})",
            "created_at": meta.get("created_at") or sc.get("created_at") or None,
            "completed_at": meta.get("completed_at") or _iso_from_ms(sc["mtime_ms"]),
            "workspace_path": _strip_worktree_path_to_project_root(sc.get("workspace_path")),
            "model_used": "qwen-sandcastle",
            "agent_role": agent_name or None,
            "step_count": meta.get("step_count") or 0,
            "tool_call_count": meta.get("tool_call_count") or 0,
            "file_edit_count": meta.get("file_edit_count") or 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "transcript_path": str(dest_jsonl_path),
            "transcript_full_path": None,
            "sandcastle_log_path": sc["log_path"],
            "sandcastle_agent_file": sandcastle_agent_file,
            "sandcastle_branch": meta.get("branch_name") or sc.get("branch_name") or None,
            "loaded_skills": norm_loaded,
            "_diff_hints": {
                "git_commit_shas": list(meta.get("git_commit_shas") or ()),
                "edit_tool_calls": list(meta.get("edit_tool_calls") or ()),
                "truncated_edit_step_indices": set(),
            },
        }

    inspected_qwen: List[Optional[Dict[str, Any]]] = []
    if filtered_qwen_logs:
        with ThreadPoolExecutor(max_workers=min(4, len(filtered_qwen_logs))) as pool:
            inspected_qwen = list(pool.map(_inspect_qwen_item, filtered_qwen_logs))

    all_eligible = [
        *platodoom_eligible,
        *standalone_blackboard_eligible,
        *[s for s in inspected_brain if s is not None],
        *[s for s in inspected_legacy_gemini if s is not None],
        *[s for s in inspected_qwen if s is not None],
    ]
    stats["eligible_total"] = len(all_eligible)

    if session_filter:
        selected = [s for s in all_eligible if s["session_id"] == session_filter]
    else:
        selected = rank_and_cap_sessions(all_eligible, mode, effective_limit)
    stats["selected_count"] = len(selected)

    selected_ids = {s["session_id"] for s in selected}
    for sid, qwen_file in coalesced_qwen_paths.items():
        if sid not in selected_ids:
            try:
                qwen_file.unlink(missing_ok=True)
            except OSError:
                pass

    def _finalize_session(session: Dict[str, Any]) -> Dict[str, Any]:
        _check_cancelled(cancel_event)
        sid = session["session_id"]
        hints = session.get("_diff_hints") or {}
        diff_res = generate_session_diff(
            session_id=sid,
            workspace_path=session.get("workspace_path"),
            sandcastle_branch=session.get("sandcastle_branch"),
            sandcastle_log_path=session.get("sandcastle_log_path"),
            transcript_full_path=session.get("transcript_full_path") or session.get("transcript_path"),
            git_commit_shas=hints.get("git_commit_shas") or (),
            edit_tool_calls=hints.get("edit_tool_calls") or (),
            truncated_edit_step_indices=hints.get("truncated_edit_step_indices") or (),
            diffs_dir=diffs_dir,
            return_raw_text_only=True,
            session_dir=session.get("_session_dir"),
        )
        raw_diff_text = diff_res.get("raw_diff_text")

        bb_paths = list(session.get("blackboard_paths") or ())
        ev_paths = list(session.get("events_paths") or ())
        if not bb_paths and session.get("source") in ("sandcastle", "sandcastle-qwen") and session.get("workspace_path"):
            ws_bb = _discover_linked_blackboards(session.get("workspace_path"))
            bb_paths = ws_bb["blackboard_paths"]
            ev_paths = ws_bb["events_paths"]

        omp_paths = list(session.get("_omp_transcript_paths") or ())
        primary_path = session.get("transcript_path") or session.get("sandcastle_log_path")
        input_spec: Dict[str, Any] = {
            "session_id": sid,
            "primary_path": primary_path,
            "full_path": session.get("transcript_full_path"),
            "omp_transcript_paths": omp_paths,
            "blackboard_paths": bb_paths,
            "events_paths": ev_paths,
            "metadata": {
                "session_id": sid,
                "source": session.get("source"),
                "model_used": session.get("model_used"),
                "workspace_path": session.get("workspace_path"),
                "agent_role": session.get("agent_role"),
                "created_at": session.get("created_at"),
                "completed_at": session.get("completed_at"),
                "loaded_skills": session.get("loaded_skills") or [],
                "omp_log_paths": session.get("omp_log_paths") or [],
                "raw_log_path": session.get("sandcastle_log_path"),
            },
        }
        filtered_out = filtered_dir / f"{sid}.md"
        diff_out = (diffs_dir / f"{sid}.patch") if raw_diff_text else None
        filter_res = filter_and_persist_session(
            input_spec,
            filtered_out_path=filtered_out,
            raw_diff_text=raw_diff_text,
            diff_out_path=diff_out,
        )

        public_session = {k: v for k, v in session.items() if not k.startswith("_")}
        public_session["filtered_path"] = filter_res["filtered_path"]
        public_session["diff_path"] = filter_res["diff_path"]
        public_session["diff_source"] = diff_res.get("diff_source")
        public_session["has_test_diff"] = bool(diff_res.get("has_test_diff"))
        public_session["transcript_format"] = filter_res["transcript_format"]
        public_session["truncated_tail_detected"] = bool(filter_res["truncated_tail_detected"])
        public_session["compression_stats"] = filter_res["compression_stats"]
        public_session["blackboard_paths"] = bb_paths
        public_session["events_paths"] = ev_paths
        public_session["raw_sources"] = {
            "primary_path": primary_path,
            "full_path": session.get("transcript_full_path"),
            "omp_transcript_paths": omp_paths,
            "sandcastle_log_path": session.get("sandcastle_log_path"),
            "blackboard_paths": bb_paths,
            "events_paths": ev_paths,
            "omp_log_paths": list(session.get("omp_log_paths") or ()),
        }
        if extra_session_meta_by_id and sid in extra_session_meta_by_id:
            for mk, mv in extra_session_meta_by_id[sid].items():
                if not mk.startswith("_") and (mk not in public_session or public_session[mk] in (None, "", [])):
                    public_session[mk] = mv
        return public_session

    finalized_sessions: List[Dict[str, Any]] = []
    if selected:
        with ThreadPoolExecutor(max_workers=min(8, len(selected))) as pool:
            finalized_sessions = list(pool.map(_finalize_session, selected))

    extraction_seconds = round(time.monotonic() - started_monotonic, 2)
    created_dt = datetime.now(timezone.utc)
    manifest: Dict[str, Any] = {
        "run_id": run_id,
        "mode": mode,
        "since": since_sql_utc,
        "limit": effective_limit,
        "no_watermark": bool(no_watermark),
        "created_at": f"{created_dt.strftime('%Y-%m-%dT%H:%M:%S')}.{created_dt.microsecond // 1000:03d}Z",
        "extraction_seconds": extraction_seconds,
        "harness_versions": harness_versions,
        "stats": stats,
        "sessions": finalized_sessions,
    }

    manifest_path = run_dir / "manifest.json"
    write_atomic_json(manifest_path, manifest, fsync_dir=True, mode=0o600)
    if logger is not None:
        logger.info(
            f"Step 1 [extract] complete in {extraction_seconds}s: "
            f"selected={len(finalized_sessions)}/{stats['eligible_total']} eligible sessions -> {manifest_path}"
        )

    return manifest
