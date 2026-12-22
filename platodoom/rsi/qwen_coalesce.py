"""Lossless O(1)-memory streaming delta coalescer for standalone Qwen Sandcastle `.log` files.

Strictly applied ONLY to `source == "sandcastle-qwen"` `.log` files. Never invoked on
Antigravity `transcript.jsonl` files.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

from .config import RsiPaths, resolve_rsi_paths
from .fs_utils import ensure_dir_cached, stream_lines

EDIT_TOOL_NAMES: Set[str] = {
    "write",
    "edit",
    "write_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write_to_file",
}

READ_TOOL_NAMES: Set[str] = {
    "read",
    "read_file",
    "view_file",
}

_LINE_SELECTOR_RE = re.compile(r":\d+(?:-\d+)?$")
_SKILL_FILE_RE = re.compile(r"(?:^|/)skills/[^/]+/skill\.md$", re.IGNORECASE)
_QWEN_FILE_RE = re.compile(r"(?:^|/)qwen/[^/]+\.md$", re.IGNORECASE)
_MD_PATH_TOKEN_RE = re.compile(r"(?:~/|/|[A-Za-z0-9_.-]+/)[A-Za-z0-9_./-]*\.md\b")
_GIT_COMMIT_CMD_RE = re.compile(r"\bgit\b[\s\S]*?\bcommit\b")
_GIT_COMMIT_SHA_RE = re.compile(
    r"\[[^\r\n\]]+?\s+(?:\(root-commit\)\s+)?([0-9a-f]{7,40})\]",
    re.IGNORECASE,
)
_RUN_STARTED_RE = re.compile(r"^---\s*Run started:\s*(.+?)\s*---$")
_AGENT_HEADER_RE = re.compile(r"^\s*Agent:\s*(.+)$")
_BRANCH_HEADER_RE = re.compile(r"^\s*Branch:\s*(.+)$")
_SANDBOX_HEADER_RE = re.compile(r"^\s*Sandbox:\s*(.+)$")
_MAX_ITER_HEADER_RE = re.compile(r"^\s*Max iterations:\s*(\d+)")


def _strip_line_selector(raw_path: str) -> str:
    if not isinstance(raw_path, str):
        return ""
    trimmed = raw_path.strip()
    if not trimmed:
        return ""
    return _LINE_SELECTOR_RE.sub("", trimmed)


def _normalize_candidate_path(
    raw_path: str,
    workspace_hint: str,
    paths: RsiPaths,
) -> str:
    cleaned = _strip_line_selector(raw_path)
    if not cleaned:
        return ""
    if cleaned.startswith("file://"):
        from urllib.parse import unquote, urlparse

        try:
            cleaned = unquote(urlparse(cleaned).path)
        except ValueError:
            return ""
    elif cleaned == "~":
        cleaned = str(Path.home())
    elif cleaned.startswith("~/"):
        cleaned = str(Path.home() / cleaned[2:])

    p = Path(cleaned)
    if not p.is_absolute():
        base = Path(workspace_hint) if workspace_hint else paths.mycastle_repo
        return str((base / p).resolve())
    return str(p.resolve())


def _classify_loaded_skill_path(abs_path: str, paths: RsiPaths) -> Optional[str]:
    if (
        not abs_path
        or "/.sandcastle/worktrees/" in abs_path
        or "/.rsi/worktrees/" in abs_path
    ):
        return None
    if _SKILL_FILE_RE.search(abs_path):
        return abs_path
    if _QWEN_FILE_RE.search(abs_path) and not abs_path.lower().endswith("/qwen/readme.md"):
        return abs_path
    if abs_path.endswith("/GEMINI.md") or abs_path == "GEMINI.md":
        return abs_path

    castle_root = str(paths.mycastle_repo.resolve())
    parent_dir = str(Path(abs_path).parent)
    same_dir = (
        parent_dir.lower() == castle_root.lower()
        if os.name == "posix" and os.uname().sysname == "Darwin"
        else parent_dir == castle_root
    )
    if same_dir and abs_path.endswith(".md"):
        base = Path(abs_path).name.lower()
        if (
            base != "readme.md"
            and base != "language.md"
            and not base.startswith("functional_specification")
        ):
            return abs_path
    return None


def _derive_workspace_from_log_path(raw_log_path: Union[Path, str]) -> str:
    resolved = str(Path(raw_log_path).resolve())
    marker = "/.sandcastle/logs/"
    idx = resolved.find(marker)
    if idx > 0:
        return resolved[:idx]
    return str(Path(resolved).parent)


def coalesce_qwen_log(
    raw_log_path: Union[Path, str],
    dest_jsonl_path: Union[Path, str],
    paths: Optional[RsiPaths] = None,
) -> Dict[str, Any]:
    """Streams `raw_log_path` in O(1) memory, coalesces thought/text_delta chunks, and writes atomically."""
    raw_str = str(raw_log_path) if raw_log_path else ""
    dest_str = str(dest_jsonl_path) if dest_jsonl_path else ""
    if not raw_str:
        raise ValueError("coalesce_qwen_log requires a non-empty raw_log_path")
    if not dest_str:
        raise ValueError("coalesce_qwen_log requires a non-empty dest_jsonl_path")

    resolved_paths = paths or resolve_rsi_paths()
    workspace_hint = _derive_workspace_from_log_path(raw_str)
    dest_path = Path(dest_str)
    ensure_dir_cached(dest_path.parent)
    tmp_path = dest_path.parent / f".tmp-{os.getpid()}-{uuid.uuid4()}"

    output_lines = 0
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    agent_name: Optional[str] = None
    branch_name: Optional[str] = None
    sandbox: Optional[str] = None
    max_iterations: Optional[int] = None
    step_count = 0
    tool_call_count = 0
    file_edit_count = 0
    loaded_skills: List[str] = []
    loaded_skills_seen: Set[str] = set()
    edit_tool_calls: List[Dict[str, Any]] = []
    git_commit_shas: List[str] = []

    in_header = True
    header_flushed = False
    header_lines: List[str] = []

    pending_kind: Optional[str] = None
    pending_start_step = 0
    pending_end_step = 0
    pending_line_start = 0
    pending_line_end = 0
    pending_chunks: List[str] = []
    pending_tool_echo_names: List[str] = []

    def _record_skill(candidate: str) -> None:
        abs_p = _normalize_candidate_path(candidate, workspace_hint, resolved_paths)
        matched = _classify_loaded_skill_path(abs_p, resolved_paths)
        if matched and matched not in loaded_skills_seen:
            loaded_skills_seen.add(matched)
            loaded_skills.append(matched)

    def _inspect_tool_call(tool_name: str, tool_info: Any, step_idx: int) -> None:
        nonlocal file_edit_count
        if tool_name in EDIT_TOOL_NAMES:
            file_edit_count += 1
            if isinstance(tool_info, dict):
                edit_tool_calls.append(
                    {
                        "stepIndex": step_idx,
                        "step_index": step_idx,
                        "name": tool_name,
                        "args": tool_info,
                        "truncated": False,
                    }
                )
        if not isinstance(tool_info, dict):
            return
        if tool_name in READ_TOOL_NAMES:
            target = (
                tool_info.get("path")
                or tool_info.get("Path")
                or tool_info.get("TargetFile")
                or tool_info.get("file_path")
            )
            if isinstance(target, str):
                _record_skill(target)
        elif tool_name == "bash":
            cmd = tool_info.get("command")
            if isinstance(cmd, str):
                for m in _MD_PATH_TOKEN_RE.findall(cmd):
                    _record_skill(m)
            out = tool_info.get("output")
            if isinstance(out, str) and _GIT_COMMIT_CMD_RE.search(str(cmd or "")):
                for m in _GIT_COMMIT_SHA_RE.finditer(out):
                    git_commit_shas.append(m.group(1))

    try:
        with open(
            tmp_path,
            "w",
            encoding="utf-8",
            buffering=64 * 1024,
            newline="\n",
        ) as out_fh:

            def _write_json_line(raw_line: str) -> None:
                nonlocal output_lines
                output_lines += 1
                out_fh.write(raw_line + "\n")

            def _flush_header_if_needed() -> None:
                nonlocal header_flushed, in_header
                if header_flushed:
                    return
                header_flushed = True
                in_header = False
                _write_json_line(
                    json.dumps(
                        {
                            "type": "sandcastle_header",
                            "run_started": created_at,
                            "agent": agent_name,
                            "branch": branch_name,
                            "sandbox": sandbox,
                            "max_iterations": max_iterations,
                            "raw_header": "\n".join(header_lines),
                        },
                        ensure_ascii=False,
                    )
                )

            def _flush_pending_block() -> None:
                nonlocal pending_kind, pending_start_step, pending_end_step, pending_line_start, pending_line_end
                if pending_kind is None:
                    return
                step_range = f"{pending_start_step}-{pending_end_step}"
                text = "".join(pending_chunks)
                kind = pending_kind
                ls = pending_line_start
                le = pending_line_end
                pending_kind = None
                pending_start_step = 0
                pending_end_step = 0
                pending_line_start = 0
                pending_line_end = 0
                pending_chunks.clear()
                _write_json_line(
                    json.dumps(
                        {
                            "step_range": step_range,
                            "type": kind,
                            "text": text,
                            "source_line_start": ls,
                            "source_line_end": le,
                        },
                        ensure_ascii=False,
                    )
                )

            for line_no, line in stream_lines(raw_str):
                if in_header:
                    run_match = _RUN_STARTED_RE.match(line)
                    if run_match:
                        created_at = run_match.group(1).strip()
                        header_lines.append(line)
                        continue
                    agent_match = _AGENT_HEADER_RE.match(line)
                    if agent_match:
                        agent_name = agent_match.group(1).strip()
                        header_lines.append(line)
                        continue
                    branch_match = _BRANCH_HEADER_RE.match(line)
                    if branch_match:
                        branch_name = branch_match.group(1).strip()
                        header_lines.append(line)
                        continue
                    sandbox_match = _SANDBOX_HEADER_RE.match(line)
                    if sandbox_match:
                        sandbox = sandbox_match.group(1).strip()
                        header_lines.append(line)
                        continue
                    max_iter_match = _MAX_ITER_HEADER_RE.match(line)
                    if max_iter_match:
                        max_iterations = int(max_iter_match.group(1))
                        header_lines.append(line)
                        continue
                    if line == "Agent started":
                        header_lines.append(line)
                        _flush_header_if_needed()
                        continue
                    if not line.startswith("{"):
                        header_lines.append(line)
                        continue
                    _flush_header_if_needed()

                if line.startswith("{"):
                    try:
                        parsed = json.loads(line)
                    except json.JSONDecodeError:
                        parsed = None

                    if isinstance(parsed, dict):
                        su_maybe = parsed.get("step_update")
                        ts = (
                            parsed.get("timestamp")
                            or parsed.get("created_at")
                            or (su_maybe.get("timestamp") if isinstance(su_maybe, dict) else None)
                        )
                        if isinstance(ts, str) and ts:
                            completed_at = ts

                        if parsed.get("event") == "step_update" and isinstance(su_maybe, dict):
                            su = su_maybe
                            raw_step_idx = su.get("step_index")
                            step_idx = (
                                raw_step_idx
                                if isinstance(raw_step_idx, int) and not isinstance(raw_step_idx, bool)
                                else step_count + 1
                            )
                            if step_idx > step_count:
                                step_count = step_idx

                            step_type = su.get("step_type")
                            if step_type == "agent_response" and isinstance(su.get("thought"), str):
                                pending_tool_echo_names.clear()
                                if pending_kind != "thought":
                                    _flush_pending_block()
                                    pending_kind = "thought"
                                    pending_start_step = step_idx
                                    pending_end_step = step_idx
                                    pending_line_start = line_no
                                    pending_line_end = line_no
                                else:
                                    pending_end_step = step_idx
                                    pending_line_end = line_no
                                pending_chunks.append(su["thought"])
                                continue

                            if step_type == "agent_response" and isinstance(su.get("text_delta"), str):
                                pending_tool_echo_names.clear()
                                if pending_kind != "text":
                                    _flush_pending_block()
                                    pending_kind = "text"
                                    pending_start_step = step_idx
                                    pending_end_step = step_idx
                                    pending_line_start = line_no
                                    pending_line_end = line_no
                                else:
                                    pending_end_step = step_idx
                                    pending_line_end = line_no
                                pending_chunks.append(su["text_delta"])
                                continue

                            if step_type == "tool":
                                _flush_pending_block()
                                raw_tn = su.get("tool_name")
                                tool_name = raw_tn if isinstance(raw_tn, str) else ""
                                tool_call_count += 1
                                if tool_name:
                                    pending_tool_echo_names.append(tool_name)
                                _inspect_tool_call(tool_name, su.get("tool_info"), step_idx)
                                parsed["source_line_start"] = line_no
                                parsed["source_line_end"] = line_no
                                _write_json_line(json.dumps(parsed, ensure_ascii=False))
                                continue

                        if parsed.get("event") == "result":
                            pending_tool_echo_names.clear()
                            _flush_pending_block()
                            _write_json_line(line)
                            continue

                        pending_tool_echo_names.clear()
                        _flush_pending_block()
                        _write_json_line(line)
                        continue

                if line.startswith("[thought]"):
                    continue

                if pending_tool_echo_names:
                    matched_idx = -1
                    for idx, tn in enumerate(pending_tool_echo_names):
                        if line.startswith(f"{tn}("):
                            matched_idx = idx
                            break
                    if matched_idx != -1:
                        pending_tool_echo_names.pop(matched_idx)
                        continue

                if pending_kind is not None:
                    continue

                if not line.strip():
                    continue

                _write_json_line(
                    json.dumps(
                        {
                            "type": "log_line",
                            "text": line,
                        },
                        ensure_ascii=False,
                    )
                )

            if not header_flushed and header_lines:
                _flush_header_if_needed()
            _flush_pending_block()
            out_fh.flush()
            os.fsync(out_fh.fileno())
            try:
                os.fchmod(out_fh.fileno(), 0o600)
            except (AttributeError, OSError):
                pass

        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        os.replace(tmp_path, dest_path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    if not completed_at:
        st = os.stat(raw_str)
        dt = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
        completed_at = f"{dt.strftime('%Y-%m-%dT%H:%M:%S')}.{dt.microsecond // 1000:03d}Z"

    return {
        "created_at": created_at,
        "completed_at": completed_at,
        "agent_name": agent_name,
        "branch_name": branch_name,
        "step_count": step_count,
        "tool_call_count": tool_call_count,
        "file_edit_count": file_edit_count,
        "loaded_skills": loaded_skills,
        "edit_tool_calls": edit_tool_calls,
        "git_commit_shas": git_commit_shas,
        "output_lines": output_lines,
    }
