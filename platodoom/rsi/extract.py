"""Step 1 deterministic session discovery, Qwen coalescing, stratified selection, and `manifest.json` writer.

Discovers strictly the exact same Antigravity (`~/.gemini/antigravity-cli/`) and project Sandcastle
(`<project>/.sandcastle/logs/*.log`) sessions as `myCastle/bin/rsi`, while hard-excluding
`~/.platodoom/sessions/` and `<project>/.platodoom/sessions/`.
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
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, Union
from urllib.parse import unquote, urlparse

from .config import RSI_INTERNAL_PROMPT_MARKER, RsiPaths, resolve_rsi_paths
from .diff_gen import generate_session_diff
from .fs_utils import (
    ensure_dir_cached,
    file_exists,
    normalize_sqlite_timestamp,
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
    """Calls `platodoom.rsi.git_gh.get_harness_versions` when available, else runs read-only git checks."""
    try:
        from . import git_gh  # type: ignore[attr-defined]

        return git_gh.get_harness_versions(paths=paths)
    except ImportError:
        def _inspect_repo(repo_path: Path) -> Tuple[str, bool]:
            head = subprocess.run(
                ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=False,
            )
            if head.returncode != 0:
                raise RuntimeError(
                    f"Invalid git repository at {repo_path}: {head.stderr.strip() or 'git rev-parse HEAD failed'}"
                )
            st = subprocess.run(
                ["git", "-C", str(repo_path), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
            )
            if st.returncode != 0:
                raise RuntimeError(
                    f"Failed reading git status at {repo_path}: {st.stderr.strip() or 'git status failed'}"
                )
            return head.stdout.strip(), bool(st.stdout.strip())

        skills_sha, skills_dirty = _inspect_repo(paths.skills_repo)
        castle_sha, castle_dirty = _inspect_repo(paths.mycastle_repo)
        return {
            "agy_skills_sha": skills_sha,
            "agy_skills_dirty": skills_dirty,
            "mycastle_sha": castle_sha,
            "mycastle_dirty": castle_dirty,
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
) -> List[Dict[str, Any]]:
    """Discovers `.sandcastle/logs/*.log` up to depth 3 with `(st_dev, st_ino)` + `realpath` cycle tracking."""
    resolved_paths = paths or resolve_rsi_paths()
    current_ms = now_ms if now_ms is not None else time.time() * 1000.0

    sandcastle_log_dirs: Set[str] = set()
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

    raw_scan_roots = os.environ.get("RSI_SCAN_ROOTS", "").strip()
    if raw_scan_roots:
        scan_roots = [p.strip() for p in raw_scan_roots.split(os.pathsep) if p.strip()]
    else:
        home_dir = Path.home()
        scan_roots = [str(home_dir), str(home_dir / "Desktop")]

    for root in scan_roots:
        if file_exists(root):
            _walk_for_sandcastle_dirs(root, 0)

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
) -> Dict[str, Any]:
    """Executes Step 1 (`extract`): discovery, deduplication, Qwen coalescing, diffs, and `manifest.json`."""
    resolved_paths = paths or resolve_rsi_paths()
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
            f"Step 1 [extract]: mode={mode}, since='{since_sql_utc}', limit={limit_label}{sess_suffix}"
        )

    stats: Dict[str, int] = {
        "db_candidates": 0,
        "sandcastle_logs_scanned": 0,
        "deduplicated_sandcastle_gemini": 0,
        "qwen_logs_coalesced": 0,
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
            stats[key] += delta

    _check_cancelled(cancel_event)
    db_rows = query_brain_candidates(since_sql_utc, paths=resolved_paths)
    stats["db_candidates"] = len(db_rows)

    db_workspace_paths: List[str] = []
    db_workspace_seen: Set[str] = set()
    db_row_by_id: Dict[str, Dict[str, Any]] = {}
    for row in db_rows:
        cid = row["conversation_id"]
        db_row_by_id[cid] = row
        for wp in _parse_workspace_uris(row.get("workspace_uris")):
            if wp not in db_workspace_seen:
                db_workspace_seen.add(wp)
                db_workspace_paths.append(wp)

    # Stat()-first brain directory scan for sessions not yet indexed in SQLite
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

    sandcastle_candidates = discover_sandcastle_log_files(
        extra_workspace_paths=db_workspace_paths,
        since_ms=since_sandcastle_ms,
        now_ms=now_ms,
        paths=resolved_paths,
        cancel_event=cancel_event,
    )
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
        if (now_ms - tp_mtime_ms) < FIVE_MINUTES_MS:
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
        hints = session.get("_diff_hints") or {}
        diff_res = generate_session_diff(
            session_id=session["session_id"],
            workspace_path=session.get("workspace_path"),
            sandcastle_branch=session.get("sandcastle_branch"),
            sandcastle_log_path=session.get("sandcastle_log_path"),
            transcript_full_path=session.get("transcript_full_path") or session.get("transcript_path"),
            git_commit_shas=hints.get("git_commit_shas") or (),
            edit_tool_calls=hints.get("edit_tool_calls") or (),
            truncated_edit_step_indices=hints.get("truncated_edit_step_indices") or (),
            diffs_dir=diffs_dir,
        )
        public_session = {k: v for k, v in session.items() if k != "_diff_hints"}
        public_session["diff_path"] = diff_res.get("diff_path")
        public_session["diff_source"] = diff_res.get("diff_source")
        public_session["has_test_diff"] = bool(diff_res.get("has_test_diff"))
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
    write_atomic_json(manifest_path, manifest, fsync_dir=True)
    if logger is not None:
        logger.info(
            f"Step 1 [extract] complete in {extraction_seconds}s: "
            f"selected={len(finalized_sessions)}/{stats['eligible_total']} eligible sessions -> {manifest_path}"
        )

    return manifest
