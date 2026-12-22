"""FS-011 Local Zero-LLM Deterministic Chat & Blackboard Filter Engine + Standalone CLI.

Hard Invariants:
  - ZERO LLM calls, ZERO network imports/calls (pure local deterministic filter).
  - 100% read-only on all raw source transcripts, logs, and Blackboards.
  - 100% verbatim Chain of Thought (post-redaction) — NEVER trimmed, summarized, or middle-dropped.
  - Lazy `transcript_full.jsonl` hydration ONLY for steps where `truncated_fields` clips thinking/content.
  - Zero-false-positive pipe-masked shell error detection + 100% zero-thinking error preservation.
  - Deterministic retry collapsing (`>= 3` consecutive identical failing tool calls).
  - Coordinated cross-artifact secret scrubbing + fail-fast canary BEFORE atomic `0o600` persistence.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from .fs_utils import file_exists, stream_lines, write_atomic
from .secret_guard import SecretRedactionError, scrub_and_verify_pair

DEFAULT_RENDER_CAPS: Mapping[str, int] = MappingProxyType(
    {
        "user_max_chars": 1200,
        "reply_head_chars": 240,
        "reply_tail_chars": 100,
        "tool_summary_max_chars": 140,
        "error_snippet_max_chars": 200,
        "blackboard_max_file_claims": 25,
        "blackboard_max_entries": 80,
        "blackboard_max_events": 40,
        "blackboard_entry_max_chars": 240,
        "blackboard_event_max_chars": 180,
    }
)

TIGHT_RENDER_CAPS: Mapping[str, int] = MappingProxyType(
    {
        "user_max_chars": 200,
        "reply_head_chars": 60,
        "reply_tail_chars": 20,
        "tool_summary_max_chars": 100,
        "error_snippet_max_chars": 160,
        "blackboard_max_file_claims": 15,
        "blackboard_max_entries": 30,
        "blackboard_max_events": 15,
        "blackboard_entry_max_chars": 140,
        "blackboard_event_max_chars": 120,
    }
)

SHELL_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "run_command",
        "bash",
        "execute_command",
        "shell",
        "command_status",
        "exec",
        "terminal",
    }
)

PASSIVE_NON_SHELL_TOOLS: frozenset[str] = frozenset(
    {
        "read_file",
        "view_file",
        "view_file_outline",
        "view_code_item",
        "read",
        "grep",
        "grep_search",
        "ripgrep",
        "find_by_name",
        "glob",
        "find",
        "list_dir",
        "ls",
        "edit_file",
        "write_file",
        "write",
        "edit",
        "replace_file_content",
        "multi_replace_file_content",
        "write_to_file",
        "notebook_edit",
        "update_steps",
        "ask_question",
        "search_web",
        "read_url_content",
        "read_resource",
        "list_resources",
    }
)

EDIT_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "edit_file",
        "write_file",
        "write",
        "edit",
        "replace_file_content",
        "multi_replace_file_content",
        "write_to_file",
        "notebook_edit",
        "sed_file",
    }
)

READ_ONLY_BINARIES: frozenset[str] = frozenset(
    {
        "grep",
        "egrep",
        "fgrep",
        "rg",
        "ag",
        "ack",
        "cat",
        "head",
        "tail",
        "sed",
        "awk",
        "cut",
        "sort",
        "uniq",
        "wc",
        "ls",
        "find",
        "fd",
        "stat",
        "file",
        "du",
        "df",
        "pwd",
        "which",
        "type",
        "command",
        "echo",
        "printf",
        "true",
        "false",
        ":",
        "test",
        "[",
        "[[",
        "pgrep",
        "ps",
        "whoami",
        "uname",
        "date",
        "dirname",
        "basename",
        "realpath",
        "readlink",
        "env",
        "printenv",
        "nl",
        "tr",
        "diff",
        "comm",
        "cd",
    }
)

READ_ONLY_GIT_SUBCOMMANDS: frozenset[str] = frozenset(
    {
        "log",
        "show",
        "diff",
        "status",
        "branch",
        "tag",
        "rev-parse",
        "ls-files",
        "blame",
        "grep",
        "remote",
        "describe",
        "reflog",
        "for-each-ref",
        "shortlog",
        "merge-base",
        "cat-file",
        "ls-tree",
    }
)

MASKING_PIPE_BINARIES: frozenset[str] = frozenset(
    {
        "head",
        "tail",
        "sed",
        "awk",
        "grep",
        "egrep",
        "fgrep",
        "rg",
        "tee",
        "cut",
        "wc",
        "sort",
        "uniq",
        "tr",
        "cat",
        "less",
        "more",
    }
)

WRAPPER_BINARIES: frozenset[str] = frozenset(
    {
        "env",
        "timeout",
        "gtimeout",
        "time",
        "nice",
        "nohup",
        "command",
        "builtin",
    }
)

_ANSI_ESCAPE_RE = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]"
)
_BASE64_IMAGE_RE = re.compile(
    r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=\r\n]{32,}",
    re.IGNORECASE,
)
_SYSTEM_REMINDER_RE = re.compile(
    r"<system-reminder>[\s\S]*?</system-reminder>",
    re.IGNORECASE,
)
_WORKSPACE_COMPASS_RE = re.compile(
    r"<workspace_compass>[\s\S]*?</workspace_compass>",
    re.IGNORECASE,
)
_JINJA_CHAT_TEMPLATE_RE = re.compile(
    r"\{%-?\s*(?:for|if|set|macro)\b[\s\S]{180,}?-%?\}"
)

_NUMERIC_ARG_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_REDIR_ONLY_RE = re.compile(r"^(?:\d+)?>>?$")
_REDIR_PREFIX_RE = re.compile(r"^(?:\d+)?>>?(?!&)")
_ENV_ASSIGN_TOKEN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_GIT_MUTATING_BRANCH_RE = re.compile(r"^-[dDmMf]$|^--delete$|^--move$|^--copy$")
_GIT_MUTATING_TAG_RE = re.compile(r"^-[dafs]$|^--delete$")
_GIT_MUTATING_REMOTE_RE = re.compile(r"^(?:add|remove|rm|rename|set-url|prune)$")
_PY_EXCEPTION_LINE_RE = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning|Exit|Interrupt)\b(?::.*)?$"
)
_EXPLICIT_EXIT_CODE_RE = re.compile(
    r"(?:^|\n)(?:Command exited with code|Exit code:?)\s+(\d+)\.?",
    re.IGNORECASE,
)
_WRAPPER_META_LINE_RE = re.compile(
    r"^(?:Created At|Completed At|Command output|No output from the command):?",
    re.IGNORECASE,
)
_WRAPPER_EXIT_LINE_RE = re.compile(r"^Command exited with code \d+\.?$", re.IGNORECASE)
_DENIED_HINT_RE = re.compile(
    r"DENIED|REJECTED|PERMISSION DENIED|BLOCKED BY USER|SECRET_PATH_BLOCKED",
    re.IGNORECASE,
)
_TIMEOUT_HINT_RE = re.compile(r"TIMEOUT|TIMED OUT|DEADLINE_EXCEEDED", re.IGNORECASE)
_ABORTED_HINT_RE = re.compile(r"ABORTED|CANCELLED|CANCELED|INTERRUPTED", re.IGNORECASE)
_QWEN_EDIT_TARGET_RE = re.compile(r"^\[([^\]#\n]+)")
_STEP_INDEX_RE = re.compile(r'"step_index"\s*:\s*(\d+)')
_USER_REQUEST_TAG_RE = re.compile(r"</?USER_REQUEST>")
_RUN_STARTED_RE = re.compile(r"^---\s*Run started:\s*(.+?)\s*---$")
_AGENT_HEADER_RE = re.compile(r"^Agent:\s*(.+)$")
_WS_COLLAPSE_RE = re.compile(r"\s+")
_NEWLINE_SPLIT_RE = re.compile(r"\r?\n")

MAX_SHELL_INSPECT_SLICE = 12 * 1024  # 12 KiB head + 12 KiB tail = 24 KiB bounded inspection

PIPE_MASKED_ERROR_CATEGORIES: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("pep668", re.compile(r"externally-managed-environment|\bPEP\s*668\b", re.IGNORECASE)),
    (
        "ensurepip",
        re.compile(r"ensurepip is not available|No module named ['\"]?ensurepip['\"]?", re.IGNORECASE),
    ),
    (
        "python_traceback",
        re.compile(
            r"Traceback \(most recent call last\):|"
            r"^(?:SyntaxError|IndentationError|ImportError|ModuleNotFoundError|NameError|"
            r"TypeError|ValueError|AttributeError|KeyError|IndexError|RuntimeError|"
            r"FileNotFoundError|PermissionError|AssertionError|ZeroDivisionError|OSError): .+",
            re.MULTILINE,
        ),
    ),
    (
        "node_error",
        re.compile(
            r"^(?:SyntaxError|ReferenceError|TypeError|RangeError|URIError|EvalError|"
            r"Error \[ERR_[A-Z0-9_]+\]): .+|UnhandledPromiseRejection|"
            r"Cannot find module ['\"][^'\"]+['\"]|\bERR_MODULE_NOT_FOUND\b|\bERR_INVALID_ARG_TYPE\b",
            re.MULTILINE,
        ),
    ),
    (
        "npm_error",
        re.compile(
            r"\bnpm\s+(?:ERR!|error\s+code\s+[A-Z0-9_]+|error\s+)|\bELIFECYCLE\b|"
            r"\bERESOLVE\b|\bENOENT:\s+no such file or directory"
        ),
    ),
    (
        "test_failure",
        re.compile(
            r"^FAILED\s+\S+|={3,}\s+FAILURES\s+={3,}|\b[1-9]\d*\s+failed\b(?:,\s*\d+\s+passed|\s+in\s+\d)|"
            r"^not ok \d+\s+-|\bFAIL\s+\S+\.(?:test|spec)\.[a-z0-9]+|"
            r"Tests:\s+[1-9]\d*\s+failed|\bAssertionError(?:\s*\[[^\]]+\])?:",
            re.MULTILINE,
        ),
    ),
    (
        "http_429",
        re.compile(
            r"\bHTTP(?:/[12](?:\.\d)?)?\s+429\b|\b429\s+Too Many Requests\b|"
            r"rate[_ -]?limit[_ -]?exceeded|RESOURCE_EXHAUSTED",
            re.IGNORECASE,
        ),
    ),
    (
        "anti_bot",
        re.compile(
            r"cf-challenge|Attention Required!\s*\|\s*Cloudflare|verify you are human|"
            r"captcha required|Access Denied.*EdgeSuite",
            re.IGNORECASE,
        ),
    ),
    ("http_403", re.compile(r"\bHTTP(?:/[12](?:\.\d)?)?\s+403\b|\b403\s+Forbidden\b", re.IGNORECASE)),
    ("http_401", re.compile(r"\bHTTP(?:/[12](?:\.\d)?)?\s+401\b|\b401\s+Unauthorized\b", re.IGNORECASE)),
    (
        "http_5xx",
        re.compile(
            r"\bHTTP(?:/[12](?:\.\d)?)?\s+50[0234]\b|\b50[0234]\s+"
            r"(?:Internal Server Error|Bad Gateway|Service Unavailable|Gateway Time-?out)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "timeout",
        re.compile(
            r"\bCommand timed out\b|\bETIMEDOUT\b|\bESOCKETTIMEDOUT\b|"
            r"\bOperation timed out\b|\bDeadlineExceeded\b|\bTimeoutError:"
        ),
    ),
    (
        "jq_parse",
        re.compile(
            r"\bjq:\s*(?:parse\s+|compile\s+)?error(?:\s*\([^)]*\))?:|"
            r"parse error:\s*Invalid (?:numeric )?literal",
            re.IGNORECASE,
        ),
    ),
    (
        "shell_exec_error",
        re.compile(
            r"^(?:zsh|bash|sh): .*(?:command not found|syntax error|No such file or directory|permission denied)|"
            r"^fatal:\s+\S+|^error:\s+\S+",
            re.MULTILINE,
        ),
    ),
)


def _unwrap_arg_value(val: Any) -> Any:
    if not isinstance(val, str) or not val:
        return val
    trimmed = val.strip()
    if not trimmed:
        return val
    first = trimmed[0]
    last = trimmed[-1]
    if (
        (first == '"' and last == '"' and len(trimmed) >= 2)
        or (first == "[" and last == "]")
        or (first == "{" and last == "}")
        or trimmed in ("true", "false")
        or _NUMERIC_ARG_RE.match(trimmed)
    ):
        try:
            return json.loads(trimmed)
        except (ValueError, json.JSONDecodeError):
            return val
    return val


def _unwrap_args_object(raw_args: Any) -> Dict[str, Any]:
    if not isinstance(raw_args, Mapping):
        return {}
    return {str(k): _unwrap_arg_value(v) for k, v in raw_args.items()}


def strip_plumbing_noise(text: str) -> str:
    """Strips ANSI color codes, inline base64 images, repeated system reminders,
    workspace compass blocks, and long Jinja chat_template boilerplate.

    NEVER applied to Chain of Thought (`thinking` / `thought` / `reasoning_content`).
    """
    if not isinstance(text, str) or not text:
        return ""
    out = _ANSI_ESCAPE_RE.sub("", text)
    out = _BASE64_IMAGE_RE.sub("[omitted base64 image]", out)
    out = _SYSTEM_REMINDER_RE.sub("", out)
    out = _WORKSPACE_COMPASS_RE.sub("", out)
    out = _JINJA_CHAT_TEMPLATE_RE.sub("[omitted chat_template]", out)
    return out


def _collapse_whitespace(text: Any, max_chars: int = 200) -> str:
    clean = _WS_COLLAPSE_RE.sub(" ", strip_plumbing_noise(str(text if text is not None else ""))).strip()
    if len(clean) <= max_chars:
        return clean
    return f"{clean[: max(0, max_chars - 3)]}..."


def _extract_text_from_blocks(content: Any) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: List[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict):
            btype = block.get("type")
            if btype == "text" and isinstance(block.get("text"), str):
                parts.append(block["text"])
            elif btype in ("image", "image_url"):
                parts.append("[omitted image]")
    return "\n".join(parts)


def _split_shell_command_tokens(cmd: str) -> List[Dict[str, Any]]:
    segments: List[Dict[str, Any]] = []
    cur_tokens: List[str] = []
    cur_tok: List[str] = []
    in_single = False
    in_double = False
    escaped = False
    pending_op: Optional[str] = None

    def _push_token() -> None:
        if cur_tok:
            cur_tokens.append("".join(cur_tok))
            cur_tok.clear()

    def _push_segment(next_op: Optional[str]) -> None:
        nonlocal pending_op
        _push_token()
        if cur_tokens:
            segments.append({"tokens": list(cur_tokens), "prev_op": pending_op, "next_op": next_op})
            cur_tokens.clear()
        pending_op = next_op

    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if escaped:
            cur_tok.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            escaped = True
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            i += 1
            continue
        if not in_single and not in_double:
            nxt = cmd[i + 1] if i + 1 < n else ""
            if ch == "|" and nxt == "|":
                _push_segment("||")
                i += 2
                continue
            if ch == "&" and nxt == "&":
                _push_segment("&&")
                i += 2
                continue
            if ch == "|":
                _push_segment("|")
                i += 1
                continue
            if ch in (";", "\n"):
                _push_segment(";")
                i += 1
                continue
            if ch.isspace():
                _push_token()
                i += 1
                continue
        cur_tok.append(ch)
        i += 1

    _push_segment(None)
    return segments


def _has_mutating_redirection(tokens: Sequence[str]) -> bool:
    for idx, tok in enumerate(tokens):
        if _REDIR_ONLY_RE.match(tok):
            target = tokens[idx + 1] if idx + 1 < len(tokens) else ""
            if target != "/dev/null" and not target.startswith("&"):
                return True
        elif _REDIR_PREFIX_RE.match(tok):
            target = _REDIR_PREFIX_RE.sub("", tok)
            if target and target != "/dev/null":
                return True
    return False


def _analyze_single_segment(tokens: Sequence[str]) -> Dict[str, Any]:
    if not tokens:
        return {"binary": None, "is_read_only": True, "is_navigation_only": True, "is_exit_mask": False}
    if _has_mutating_redirection(tokens):
        return {"binary": tokens[0], "is_read_only": False, "is_navigation_only": False, "is_exit_mask": False}

    idx = 0
    n = len(tokens)
    while idx < n:
        t = tokens[idx]
        if _ENV_ASSIGN_TOKEN_RE.match(t):
            idx += 1
            continue
        base = os.path.basename(t)
        if base in WRAPPER_BINARIES:
            idx += 1
            if base in ("timeout", "gtimeout"):
                while idx < n and tokens[idx].startswith("-"):
                    if tokens[idx] in ("-s", "-k", "--signal", "--kill-after"):
                        idx += 2
                    else:
                        idx += 1
                if idx < n:
                    idx += 1
            elif base == "nice":
                if idx < n and tokens[idx].startswith("-"):
                    idx += 2 if tokens[idx] == "-n" else 1
            elif base == "env":
                while idx < n and (tokens[idx].startswith("-") or _ENV_ASSIGN_TOKEN_RE.match(tokens[idx])):
                    idx += 1
            elif base == "command":
                while idx < n and tokens[idx].startswith("-"):
                    idx += 1
            continue
        break

    if idx >= n:
        return {"binary": None, "is_read_only": True, "is_navigation_only": True, "is_exit_mask": False}

    binary = os.path.basename(tokens[idx])
    rest = list(tokens[idx + 1 :])

    if binary in ("cd", "pushd", "popd"):
        return {"binary": binary, "is_read_only": True, "is_navigation_only": True, "is_exit_mask": False}
    if binary in ("true", ":"):
        return {"binary": binary, "is_read_only": True, "is_navigation_only": False, "is_exit_mask": True}
    if binary == "sed":
        has_in_place = any(
            a == "-i" or a.startswith("-i") or a == "--in-place" or a.startswith("--in-place=")
            for a in rest
        )
        return {"binary": binary, "is_read_only": not has_in_place, "is_navigation_only": False, "is_exit_mask": False}
    if binary == "find":
        has_mut = any(a in ("-delete", "-exec", "-execdir", "-ok") for a in rest)
        return {"binary": binary, "is_read_only": not has_mut, "is_navigation_only": False, "is_exit_mask": False}
    if binary == "git":
        g_idx = 0
        while g_idx < len(rest) and rest[g_idx].startswith("-"):
            fl = rest[g_idx]
            if fl in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
                g_idx += 2
            else:
                g_idx += 1
        sub = rest[g_idx] if g_idx < len(rest) else ""
        sub_rest = rest[g_idx + 1 :]
        if sub in READ_ONLY_GIT_SUBCOMMANDS:
            if (
                (sub == "branch" and any(_GIT_MUTATING_BRANCH_RE.match(a) for a in sub_rest))
                or (sub == "tag" and any(_GIT_MUTATING_TAG_RE.match(a) for a in sub_rest))
                or (sub == "remote" and any(_GIT_MUTATING_REMOTE_RE.match(a) for a in sub_rest))
            ):
                return {"binary": f"git {sub}", "is_read_only": False, "is_navigation_only": False, "is_exit_mask": False}
            return {"binary": f"git {sub}", "is_read_only": True, "is_navigation_only": False, "is_exit_mask": False}
        if sub == "config":
            is_read = any(a in ("--get", "--get-all", "-l", "--list") for a in sub_rest)
            return {"binary": "git config", "is_read_only": is_read, "is_navigation_only": False, "is_exit_mask": False}
        return {
            "binary": f"git {sub}" if sub else "git",
            "is_read_only": False,
            "is_navigation_only": False,
            "is_exit_mask": False,
        }
    if binary in READ_ONLY_BINARIES:
        return {"binary": binary, "is_read_only": True, "is_navigation_only": False, "is_exit_mask": False}
    return {"binary": binary, "is_read_only": False, "is_navigation_only": False, "is_exit_mask": False}


def unwrap_and_analyze_shell_command(raw_cmd: Any) -> Dict[str, Any]:
    """Unwraps up to 3 layers of JSON-serialized/quoted shell command strings and classifies read-only vs masked pipe."""
    unwrapped = raw_cmd
    for _ in range(3):
        if not isinstance(unwrapped, str):
            break
        nxt = _unwrap_arg_value(unwrapped)
        if nxt == unwrapped:
            break
        unwrapped = nxt
    normalized_cmd = unwrapped.strip() if isinstance(unwrapped, str) else str(unwrapped or "").strip()
    if len(normalized_cmd) >= 2 and (
        (normalized_cmd[0] == '"' and normalized_cmd[-1] == '"')
        or (normalized_cmd[0] == "'" and normalized_cmd[-1] == "'")
    ):
        normalized_cmd = normalized_cmd[1:-1].strip()

    if not normalized_cmd:
        return {
            "normalized_cmd": "",
            "is_read_only": True,
            "has_downstream_pipe_or_mask": False,
            "primary_binary": None,
        }

    segments = _split_shell_command_tokens(normalized_cmd)
    if not segments:
        return {
            "normalized_cmd": normalized_cmd,
            "is_read_only": True,
            "has_downstream_pipe_or_mask": False,
            "primary_binary": None,
        }

    all_read_only = True
    has_downstream_pipe_or_mask = False
    primary_binary: Optional[str] = None

    for seg in segments:
        info = _analyze_single_segment(seg["tokens"])
        if not info["is_navigation_only"] and primary_binary is None and info["binary"]:
            primary_binary = info["binary"]
        if not info["is_read_only"]:
            all_read_only = False
        if seg["prev_op"] == "|" and info["binary"] and info["binary"] in MASKING_PIPE_BINARIES:
            has_downstream_pipe_or_mask = True
        if seg["prev_op"] in ("||", ";") and (
            info["is_exit_mask"] or info["binary"] in ("echo", "printf")
        ):
            has_downstream_pipe_or_mask = True

    if not all_read_only and any(s["prev_op"] == "|" for s in segments):
        has_downstream_pipe_or_mask = True

    return {
        "normalized_cmd": normalized_cmd,
        "is_read_only": all_read_only,
        "has_downstream_pipe_or_mask": has_downstream_pipe_or_mask,
        "primary_binary": primary_binary,
    }


def _get_bounded_inspection_slice(raw_text: Optional[str]) -> str:
    if not isinstance(raw_text, str) or not raw_text:
        return ""
    if len(raw_text) <= MAX_SHELL_INSPECT_SLICE * 2:
        return strip_plumbing_noise(raw_text)
    head = raw_text[:MAX_SHELL_INSPECT_SLICE]
    tail = raw_text[-MAX_SHELL_INSPECT_SLICE:]
    return f"{strip_plumbing_noise(head)}\n...\n{strip_plumbing_noise(tail)}"


def _extract_concise_error_line(
    text: str,
    match_index: int = 0,
    category: Optional[str] = None,
    max_chars: int = 200,
) -> Optional[str]:
    if not isinstance(text, str) or not text.strip():
        return None
    clean = strip_plumbing_noise(text)

    if category == "python_traceback":
        after_tb = clean[max(0, match_index) :]
        tb_lines = [ln.strip() for ln in _NEWLINE_SPLIT_RE.split(after_tb) if ln.strip()]
        for ln in reversed(tb_lines):
            if _PY_EXCEPTION_LINE_RE.match(ln):
                return _collapse_whitespace(ln, max_chars)

    pos = max(0, match_index)
    line_start = clean.rfind("\n", 0, pos)
    line_end = clean.find("\n", pos)
    target_line = clean[0 if line_start == -1 else line_start + 1 : len(clean) if line_end == -1 else line_end]
    collapsed = _collapse_whitespace(target_line, max_chars)
    if collapsed:
        return collapsed

    for ln in _NEWLINE_SPLIT_RE.split(clean):
        stripped = ln.strip()
        if stripped:
            return _collapse_whitespace(stripped, max_chars)
    return None


def _detect_explicit_exit_code_from_output(raw_output_text: Optional[str]) -> Optional[int]:
    if not isinstance(raw_output_text, str) or not raw_output_text:
        return None
    lead = raw_output_text[:512]
    m = _EXPLICIT_EXIT_CODE_RE.search(lead)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def _extract_shell_command_from_args(args: Any) -> Any:
    if not isinstance(args, Mapping):
        return ""
    for key in ("CommandLine", "command", "cmd", "script", "input"):
        val = args.get(key)
        if val is not None and val != "":
            return val
    return ""


def format_tool_one_line_summary(
    tool_name: str,
    args: Optional[Mapping[str, Any]] = None,
    max_chars: int = DEFAULT_RENDER_CAPS["tool_summary_max_chars"],
) -> str:
    """Formats every tool call into 1 clean anchor target capped cleanly at `max_chars`."""
    lower = str(tool_name or "").strip().lower()
    a = _unwrap_args_object(args or {})

    detail = ""
    if lower in SHELL_TOOL_NAMES:
        raw_cmd = _extract_shell_command_from_args(a)
        norm_cmd = unwrap_and_analyze_shell_command(raw_cmd)["normalized_cmd"]
        detail = json.dumps(_collapse_whitespace(norm_cmd, max(20, max_chars - 2)), ensure_ascii=False)
    elif lower in ("read_file", "view_file", "read", "view_file_outline"):
        target = next(
            (a.get(k) for k in ("Path", "TargetFile", "AbsolutePath", "file_path", "path") if a.get(k) is not None),
            "",
        )
        start = next((a.get(k) for k in ("StartLine", "Start", "offset", "line") if a.get(k) is not None), None)
        end = next((a.get(k) for k in ("EndLine", "End", "limit") if a.get(k) is not None), None)
        if target and start is not None and end is not None:
            detail = f"{target}:{start}-{end}"
        elif target and start is not None:
            detail = f"{target}:{start}"
        else:
            detail = str(target or "")
    elif lower in EDIT_TOOL_NAMES:
        target = next(
            (
                a.get(k)
                for k in ("Path", "TargetFile", "AbsolutePath", "file_path", "target_file", "path")
                if a.get(k) is not None
            ),
            "",
        )
        if not target and isinstance(a.get("input"), str):
            m = _QWEN_EDIT_TARGET_RE.match(a["input"].strip())
            detail = m.group(1) if m else _collapse_whitespace(a["input"], 80)
        else:
            detail = str(target or "")
    elif lower in ("grep", "grep_search", "ripgrep"):
        q = next((a.get(k) for k in ("Query", "pattern", "query") if a.get(k) is not None), "")
        p = next((a.get(k) for k in ("SearchPath", "path", "Path") if a.get(k) is not None), "")
        q_json = json.dumps(str(q), ensure_ascii=False)
        detail = f"{q_json} in {p}" if p else q_json
    elif lower in ("glob", "find_by_name", "find", "list_dir"):
        p = next((a.get(k) for k in ("SearchDirectory", "DirectoryPath", "path", "Path") if a.get(k) is not None), "")
        pat = next((a.get(k) for k in ("Pattern", "pattern") if a.get(k) is not None), "")
        detail = f"{pat} in {p}" if (pat and p) else str(pat or p or "")
    elif lower == "call_mcp_tool":
        srv = a.get("ServerName") or a.get("server") or ""
        tn = a.get("ToolName") or a.get("tool") or ""
        detail = f"{srv}/{tn}" if (srv and tn) else str(tn or srv or "")
    elif lower in ("search_web", "read_url_content"):
        detail = str(a.get("query") or a.get("Url") or a.get("url") or "")
    elif lower == "invoke_subagent":
        detail = f"{a.get('TypeName') or 'subagent'}:{a.get('Role') or ''}".rstrip(":")
    else:
        pairs: List[str] = []
        for k, v in a.items():
            if v is None:
                continue
            if isinstance(v, (str, int, float, bool)):
                pairs.append(f"{k}={_collapse_whitespace(str(v), 50)}")
                if len(pairs) >= 2:
                    break
        detail = ", ".join(pairs)

    return _collapse_whitespace(detail, max_chars)


def classify_tool_outcome(
    *,
    tool_name: str = "",
    args: Optional[Mapping[str, Any]] = None,
    is_explicit_error: bool = False,
    explicit_error_text: Optional[str] = None,
    raw_output_text: Optional[str] = None,
    status_str: Optional[str] = None,
    max_snippet_chars: int = DEFAULT_RENDER_CAPS["error_snippet_max_chars"],
) -> Dict[str, Any]:
    """Classifies tool outcome with ZERO false positives on passive tools & read-only shell commands
    while surfacing 100% of explicit and pipe-masked failures."""
    lower_tool = str(tool_name or "").strip().lower()
    norm_status = str(status_str or "").strip().upper()
    is_shell_tool = lower_tool in SHELL_TOOL_NAMES
    is_passive_tool = lower_tool in PASSIVE_NON_SHELL_TOOLS

    summary_key_target = format_tool_one_line_summary(tool_name, args or {}, 100)

    def _build_retry_key(status: str, masked_cat: Optional[str] = None) -> str:
        suffix = f"::{masked_cat}" if masked_cat else ""
        return f"{lower_tool}::{summary_key_target}::{status}{suffix}"

    explicit_exit_code = _detect_explicit_exit_code_from_output(raw_output_text) if is_shell_tool else None
    has_nonzero_exit = explicit_exit_code is not None and explicit_exit_code != 0

    if isinstance(explicit_error_text, Mapping):
        norm_explicit_err: Optional[str] = str(
            explicit_error_text.get("message")
            or explicit_error_text.get("error")
            or explicit_error_text.get("detail")
            or json.dumps(explicit_error_text, ensure_ascii=False)
        )
    elif explicit_error_text is not None and not isinstance(explicit_error_text, str):
        norm_explicit_err = str(explicit_error_text)
    else:
        norm_explicit_err = explicit_error_text

    combined_err_hint = " ".join(p for p in (norm_explicit_err, norm_status) if p)
    effective_explicit_error = (
        bool(is_explicit_error)
        or has_nonzero_exit
        or norm_status in ("ERROR", "FAILED", "DENIED", "REJECTED", "TIMEOUT", "ABORTED", "CANCELLED")
        or (isinstance(norm_explicit_err, str) and bool(norm_explicit_err.strip()))
    )

    if effective_explicit_error:
        status = "ERROR"
        if _DENIED_HINT_RE.search(combined_err_hint):
            status = "DENIED"
        elif _TIMEOUT_HINT_RE.search(combined_err_hint):
            status = "TIMEOUT"
        elif _ABORTED_HINT_RE.search(combined_err_hint):
            status = "ABORTED"

        snippet: Optional[str] = None
        if isinstance(norm_explicit_err, str) and norm_explicit_err.strip():
            snippet = _collapse_whitespace(norm_explicit_err, max_snippet_chars)
        elif isinstance(raw_output_text, str) and raw_output_text.strip():
            sl = _get_bounded_inspection_slice(raw_output_text)
            meaningful = [
                ln.strip()
                for ln in _NEWLINE_SPLIT_RE.split(sl)
                if ln.strip()
                and not _WRAPPER_META_LINE_RE.match(ln.strip())
                and not _WRAPPER_EXIT_LINE_RE.match(ln.strip())
            ]
            if meaningful:
                picked: Optional[str] = None
                for cat_name, cat_re in PIPE_MASKED_ERROR_CATEGORIES:
                    m = cat_re.search(sl)
                    if m:
                        picked = _extract_concise_error_line(sl, m.start(), cat_name, max_snippet_chars)
                        if picked:
                            break
                snippet = picked or _collapse_whitespace(meaningful[-1], max_snippet_chars)
            elif has_nonzero_exit:
                snippet = f"exit code {explicit_exit_code}"
        elif has_nonzero_exit:
            snippet = f"exit code {explicit_exit_code}"

        return {
            "status": status,
            "masked_category": None,
            "error_snippet": snippet or status.lower(),
            "retry_key": _build_retry_key(status),
        }

    if is_passive_tool or not is_shell_tool:
        return {"status": "ok", "masked_category": None, "error_snippet": None, "retry_key": None}

    raw_cmd = _extract_shell_command_from_args(args or {})
    shell_info = unwrap_and_analyze_shell_command(raw_cmd)
    if shell_info["is_read_only"]:
        return {"status": "ok", "masked_category": None, "error_snippet": None, "retry_key": None}

    if (
        shell_info["has_downstream_pipe_or_mask"]
        and isinstance(raw_output_text, str)
        and raw_output_text
    ):
        sl = _get_bounded_inspection_slice(raw_output_text)
        for cat_name, cat_re in PIPE_MASKED_ERROR_CATEGORIES:
            m = cat_re.search(sl)
            if m:
                snippet = _extract_concise_error_line(sl, m.start(), cat_name, max_snippet_chars)
                return {
                    "status": "MASKED_ERROR",
                    "masked_category": cat_name,
                    "error_snippet": snippet,
                    "retry_key": _build_retry_key("MASKED_ERROR", cat_name),
                }

    return {"status": "ok", "masked_category": None, "error_snippet": None, "retry_key": None}


def detect_input_format(primary_path: Union[Path, str], hint: Optional[str] = None) -> str:
    """Inspects filename and first <= 16 KiB / 40 lines read-only to classify transcript/log format."""
    if hint and hint != "auto":
        return str(hint)
    p = Path(primary_path)
    base = p.name.lower()
    parent_low = p.parent.name.lower()
    if (
        base.endswith("-blackboard.json")
        or base.endswith("-events.ndjson")
        or base == "blackboard.jsonl"
        or (parent_low == "blackboard" and base.endswith((".jsonl", ".json", ".ndjson")))
    ):
        return "sandcastle-blackboard"

    try:
        with open(p, "rb") as fh:
            sample = fh.read(16 * 1024).decode("utf-8", errors="replace")
    except OSError:
        sample = ""

    lines = _NEWLINE_SPLIT_RE.split(sample)[:40]
    saw_sandcastle_header = False
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("--- Run started:"):
            saw_sandcastle_header = True
            continue
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        if obj.get("runId") and (
            obj.get("participants") or obj.get("fileClaims") or isinstance(obj.get("entries"), list)
        ):
            return "sandcastle-blackboard"
        if (
            isinstance(obj.get("seq"), int)
            and isinstance(obj.get("agent"), str)
            and obj.get("type") in ("claim", "finding", "request", "answer", "done", "decision", "status")
        ):
            return "sandcastle-blackboard"
        if obj.get("type") == "sandcastle_header":
            return "sandcastle-qwen-log"
        if obj.get("type") in (
            "USER_INPUT",
            "PLANNER_RESPONSE",
            "GENERIC",
            "ERROR_MESSAGE",
            "SYSTEM_MESSAGE",
            "CHECKPOINT",
        ):
            return "agy-native"
        if (
            obj.get("type") in ("session", "model_change", "thinking_level_change", "custom", "custom_message")
            or (obj.get("type") == "message" and isinstance(obj.get("message"), dict))
            or (obj.get("type") == "title" and isinstance(obj.get("v"), (int, float)))
        ):
            return "platodoom-omp-jsonl"
        if obj.get("event") in (
            "user_message",
            "assistant_message",
            "tool_event",
            "turn_cancelled",
            "session_rename",
            "omp_orphan_lock_cleaned",
        ):
            return "platodoom-event-transcript"
        if obj.get("event") == "init" and (obj.get("conversation_id") or obj.get("init")):
            return "sandcastle-legacy-gemini-log"
        if obj.get("event") == "step_update" and isinstance(obj.get("step_update"), dict):
            if obj.get("conversation_id") or obj["step_update"].get("conversation_id"):
                return "sandcastle-legacy-gemini-log"
            return "sandcastle-qwen-log"
        if obj.get("role") in ("user", "assistant", "tool") and not obj.get("event"):
            return "platodoom-legacy-transcript"

    if saw_sandcastle_header or base.endswith(".log"):
        return "sandcastle-qwen-log"
    return "agy-native"


def hydrate_full_transcript_lines(
    full_path: Optional[Union[Path, str]],
    needed_steps: Set[int],
) -> Dict[int, Dict[str, Any]]:
    """Lazily streams `transcript_full.jsonl` ONLY when `needed_steps` is non-empty, stopping immediately when done."""
    hydrated: Dict[int, Dict[str, Any]] = {}
    if not needed_steps or not full_path or not file_exists(full_path):
        return hydrated

    remaining = set(needed_steps)
    for _line_no, line in stream_lines(full_path):
        if not line or not line.startswith("{"):
            continue
        m = _STEP_INDEX_RE.search(line)
        if not m:
            continue
        step_idx = int(m.group(1))
        if step_idx not in remaining:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            hydrated[step_idx] = {
                "thinking": obj.get("thinking") if isinstance(obj.get("thinking"), str) else None,
                "content": obj.get("content") if isinstance(obj.get("content"), str) else None,
                "tool_calls": obj.get("tool_calls") if isinstance(obj.get("tool_calls"), list) else None,
                "error": obj.get("error") if isinstance(obj.get("error"), str) else None,
            }
        remaining.discard(step_idx)
        if not remaining:
            break
    return hydrated


def _create_empty_ir(
    fmt: str,
    primary_path: Union[Path, str],
    full_path: Optional[Union[Path, str]] = None,
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    m = dict(meta or {})
    primary_str = str(primary_path)
    loaded = m.get("loaded_skills") or m.get("loadedSkills") or []
    return {
        "session_id": str(m.get("session_id") or m.get("sessionId") or os.path.basename(primary_str)),
        "source": str(m.get("source") or "unknown"),
        "transcript_format": fmt,
        "model_used": m.get("model_used") or m.get("modelUsed"),
        "workspace_path": m.get("workspace_path") or m.get("workspacePath"),
        "agent_role": m.get("agent_role") or m.get("agentRole"),
        "created_at": m.get("created_at") or m.get("createdAt"),
        "completed_at": m.get("completed_at") or m.get("completedAt"),
        "loaded_skills": list(loaded) if isinstance(loaded, (list, tuple)) else [],
        "primary_path": primary_str,
        "full_path": str(full_path) if full_path else None,
        "blackboard_paths": [str(p) for p in (m.get("blackboard_paths") or m.get("blackboardPaths") or []) if p],
        "events_paths": [str(p) for p in (m.get("events_paths") or m.get("eventsPaths") or []) if p],
        "omp_log_paths": [str(p) for p in (m.get("omp_log_paths") or m.get("ompLogPaths") or []) if p],
        "raw_bytes": 0,
        "turns": 0,
        "steps": 0,
        "tool_calls": 0,
        "file_edits": 0,
        "thinking_blocks": 0,
        "errors_count": 0,
        "masked_errors_count": 0,
        "collapsed_retry_groups": 0,
        "truncated_tail_detected": False,
        "events": [],
        "blackboard_summary": None,
    }


def _count_lines_exact(text: str) -> int:
    if not isinstance(text, str) or not text:
        return 0
    return len(_NEWLINE_SPLIT_RE.split(text))


def _safe_file_size(path: Union[Path, str]) -> int:
    try:
        return os.stat(path).st_size
    except OSError:
        return 0


def parse_agy_transcript(
    primary_path: Union[Path, str],
    full_path: Optional[Union[Path, str]] = None,
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Parses AGY native `transcript.jsonl` with lazy `transcript_full.jsonl` hydration."""
    primary_str = str(primary_path)
    full_str = str(full_path) if full_path else None
    ir = _create_empty_ir("agy-native", primary_str, full_str, meta)
    ir["raw_bytes"] = _safe_file_size(primary_str)

    turn_idx = 0
    step_seq_in_turn = 0
    pending_tool_queue: List[Dict[str, Any]] = []
    needed_hydration_steps: Set[int] = set()
    events_by_step: Dict[str, Dict[str, Any]] = {}

    total_lines = 0
    last_bad_line_no: Optional[int] = None
    last_valid_line_no = 0

    for line_no, raw_line in stream_lines(primary_str):
        total_lines = line_no
        trimmed = raw_line.strip()
        if not trimmed:
            continue
        try:
            obj = json.loads(trimmed)
        except json.JSONDecodeError:
            last_bad_line_no = line_no
            continue
        if not isinstance(obj, dict):
            continue
        last_valid_line_no = line_no

        created_at = obj.get("created_at")
        if isinstance(created_at, str) and created_at:
            if not ir["created_at"]:
                ir["created_at"] = created_at
            ir["completed_at"] = created_at
        if isinstance(obj.get("model"), str) and obj["model"]:
            ir["model_used"] = obj["model"]

        raw_step = obj.get("step_index")
        step_index = raw_step if isinstance(raw_step, int) and not isinstance(raw_step, bool) else line_no - 1
        if step_index + 1 > ir["steps"]:
            ir["steps"] = step_index + 1

        trunc_fields = obj.get("truncated_fields") if isinstance(obj.get("truncated_fields"), list) else []
        rec_type = obj.get("type")

        if rec_type == "USER_INPUT":
            pending_tool_queue.clear()
            turn_idx += 1
            step_seq_in_turn = 0
            ir["turns"] = turn_idx
            user_text = _USER_REQUEST_TAG_RE.sub("", strip_plumbing_noise(str(obj.get("content") or ""))).strip()
            ev = {
                "kind": "user",
                "turn": turn_idx,
                "line_start": line_no,
                "line_end": line_no,
                "source_path": primary_str,
                "step_index": step_index,
                "text": user_text,
            }
            ir["events"].append(ev)
            if "content" in trunc_fields and full_str:
                needed_hydration_steps.add(step_index)
                events_by_step[f"user:{step_index}"] = ev
            continue

        if rec_type == "PLANNER_RESPONSE":
            if turn_idx == 0:
                turn_idx = 1
                ir["turns"] = 1

            raw_thinking = obj.get("thinking")
            has_thinking = isinstance(raw_thinking, str) and len(raw_thinking) > 0
            thinking_trunc = "thinking" in trunc_fields
            if has_thinking or thinking_trunc:
                step_seq_in_turn += 1
                think_ev = {
                    "kind": "thinking",
                    "turn": turn_idx,
                    "step": step_seq_in_turn,
                    "step_index": step_index,
                    "line_start": line_no,
                    "line_end": line_no,
                    "source_path": primary_str,
                    "text": raw_thinking if isinstance(raw_thinking, str) else "",
                }
                ir["events"].append(think_ev)
                ir["thinking_blocks"] += 1
                if thinking_trunc and full_str:
                    needed_hydration_steps.add(step_index)
                    events_by_step[f"thinking:{step_index}"] = think_ev

            tool_calls = obj.get("tool_calls") if isinstance(obj.get("tool_calls"), list) else []
            for tc in tool_calls:
                if not isinstance(tc, dict):
                    continue
                step_seq_in_turn += 1
                ir["tool_calls"] += 1
                tool_name = str(tc.get("name") or "unknown_tool")
                if tool_name.lower() in EDIT_TOOL_NAMES:
                    ir["file_edits"] += 1
                args = _unwrap_args_object(tc.get("args"))
                tool_ev = {
                    "kind": "tool",
                    "turn": turn_idx,
                    "step": step_seq_in_turn,
                    "step_index": step_index,
                    "line_start": line_no,
                    "line_end": line_no,
                    "source_path": primary_str,
                    "tool_name": tool_name,
                    "args": args,
                    "summary": format_tool_one_line_summary(tool_name, args),
                    "status": "ok",
                    "masked_category": None,
                    "error_snippet": None,
                    "retry_key": None,
                }
                ir["events"].append(tool_ev)
                pending_tool_queue.append(
                    {"event_ref": tool_ev, "tool_name": tool_name, "args": args, "call_line": line_no}
                )

            raw_content = obj.get("content")
            has_content = isinstance(raw_content, str) and bool(raw_content.strip())
            content_trunc = "content" in trunc_fields
            if has_content or content_trunc:
                cleaned_reply = strip_plumbing_noise(raw_content if isinstance(raw_content, str) else "").strip()
                reply_ev = {
                    "kind": "assistant",
                    "turn": turn_idx,
                    "step_index": step_index,
                    "line_start": line_no,
                    "line_end": line_no,
                    "source_path": primary_str,
                    "text": cleaned_reply,
                    "char_count": len(cleaned_reply),
                    "line_count": _count_lines_exact(cleaned_reply),
                }
                ir["events"].append(reply_ev)
                if content_trunc and full_str:
                    needed_hydration_steps.add(step_index)
                    events_by_step[f"assistant:{step_index}"] = reply_ev

            if isinstance(obj.get("error"), str) and obj["error"].strip():
                ir["errors_count"] += 1
                ir["events"].append(
                    {
                        "kind": "error",
                        "turn": turn_idx,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": primary_str,
                        "message": _collapse_whitespace(obj["error"], 200),
                    }
                )
            continue

        if rec_type == "GENERIC":
            pending = pending_tool_queue.pop(0) if pending_tool_queue else None
            raw_content = obj.get("content") if isinstance(obj.get("content"), str) else ""
            explicit_err = obj.get("error") if isinstance(obj.get("error"), str) and obj["error"].strip() else None
            is_err = bool(explicit_err) or str(obj.get("status") or "").upper() == "ERROR"
            if pending is not None:
                pending["event_ref"]["line_end"] = line_no
                outcome = classify_tool_outcome(
                    tool_name=pending["tool_name"],
                    args=pending["args"],
                    is_explicit_error=is_err,
                    explicit_error_text=explicit_err,
                    raw_output_text=raw_content,
                    status_str=obj.get("status"),
                )
                pending["event_ref"]["status"] = outcome["status"]
                pending["event_ref"]["masked_category"] = outcome["masked_category"]
                pending["event_ref"]["error_snippet"] = outcome["error_snippet"]
                pending["event_ref"]["retry_key"] = outcome["retry_key"]
                if outcome["status"] == "MASKED_ERROR":
                    ir["masked_errors_count"] += 1
                    ir["errors_count"] += 1
                elif outcome["status"] != "ok":
                    ir["errors_count"] += 1
            elif is_err:
                ir["errors_count"] += 1
                ir["events"].append(
                    {
                        "kind": "error",
                        "turn": max(1, turn_idx),
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": primary_str,
                        "message": _collapse_whitespace(explicit_err or raw_content, 200),
                    }
                )
            continue

        if rec_type == "ERROR_MESSAGE":
            err_text = (
                (obj.get("error") if isinstance(obj.get("error"), str) and obj["error"].strip() else None)
                or (obj.get("content") if isinstance(obj.get("content"), str) and obj["content"].strip() else None)
                or "error"
            )
            ir["errors_count"] += 1
            ir["events"].append(
                {
                    "kind": "error",
                    "turn": max(1, turn_idx),
                    "line_start": line_no,
                    "line_end": line_no,
                    "source_path": primary_str,
                    "message": _collapse_whitespace(err_text, 200),
                }
            )

    if last_bad_line_no is not None and last_bad_line_no >= last_valid_line_no and last_bad_line_no <= total_lines:
        ir["truncated_tail_detected"] = True
        ir["events"].append(
            {"kind": "truncated_tail", "line_start": last_bad_line_no, "source_path": primary_str}
        )

    if needed_hydration_steps and full_str:
        hydrated = hydrate_full_transcript_lines(full_str, needed_hydration_steps)
        for step_idx, full_rec in hydrated.items():
            think_ev = events_by_step.get(f"thinking:{step_idx}")
            if think_ev and isinstance(full_rec.get("thinking"), str) and full_rec["thinking"]:
                think_ev["text"] = full_rec["thinking"]
            user_ev = events_by_step.get(f"user:{step_idx}")
            if user_ev and isinstance(full_rec.get("content"), str) and full_rec["content"]:
                user_ev["text"] = _USER_REQUEST_TAG_RE.sub(
                    "", strip_plumbing_noise(full_rec["content"])
                ).strip()
            asst_ev = events_by_step.get(f"assistant:{step_idx}")
            if asst_ev and isinstance(full_rec.get("content"), str) and full_rec["content"]:
                cleaned = strip_plumbing_noise(full_rec["content"]).strip()
                asst_ev["text"] = cleaned
                asst_ev["char_count"] = len(cleaned)
                asst_ev["line_count"] = _count_lines_exact(cleaned)

    return ir


def parse_platodoom_omp_jsonl(
    omp_paths: Sequence[Union[Path, str]] | Union[Path, str],
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Parses chronological `omp/*.jsonl` files under 1 parent session, dropping `toolResult.details` (~88% bloat)
    and plumbing records while preserving 100% verbatim CoT and 100% of zero-thinking errors."""
    if isinstance(omp_paths, (str, Path)):
        path_list = [str(omp_paths)]
    else:
        path_list = [str(p) for p in omp_paths if p]
    primary_str = path_list[0] if path_list else ""
    merged_meta: Dict[str, Any] = {"source": "platodoom-interactive"}
    if meta:
        merged_meta.update(meta)
    ir = _create_empty_ir("platodoom-omp-jsonl", primary_str, None, merged_meta)

    turn_idx = 0
    step_seq_in_turn = 0
    tool_event_by_call_id: Dict[str, Dict[str, Any]] = {}

    for fp in path_list:
        ir["raw_bytes"] += _safe_file_size(fp)
        total_lines = 0
        last_bad_line_no: Optional[int] = None
        last_valid_line_no = 0

        for line_no, raw_line in stream_lines(fp):
            total_lines = line_no
            trimmed = raw_line.strip()
            if not trimmed:
                continue
            try:
                obj = json.loads(trimmed)
            except json.JSONDecodeError:
                last_bad_line_no = line_no
                continue
            if not isinstance(obj, dict):
                continue
            last_valid_line_no = line_no

            ts = obj.get("timestamp")
            if isinstance(ts, str) and ts:
                if not ir["created_at"]:
                    ir["created_at"] = ts
                ir["completed_at"] = ts

            rec_type = obj.get("type")
            if rec_type == "session":
                if not ir["workspace_path"] and isinstance(obj.get("cwd"), str):
                    ir["workspace_path"] = obj["cwd"]
                continue
            if rec_type == "model_change" and isinstance(obj.get("model"), str):
                ir["model_used"] = obj["model"]
                continue
            if rec_type != "message" or not isinstance(obj.get("message"), dict):
                continue

            msg = obj["message"]
            role = msg.get("role")
            ir["steps"] += 1

            if role == "user":
                turn_idx += 1
                step_seq_in_turn = 0
                ir["turns"] = turn_idx
                user_text = strip_plumbing_noise(_extract_text_from_blocks(msg.get("content"))).strip()
                ir["events"].append(
                    {
                        "kind": "user",
                        "turn": turn_idx,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": fp,
                        "text": user_text,
                    }
                )
                continue

            if role == "assistant":
                if turn_idx == 0:
                    turn_idx = 1
                    ir["turns"] = 1
                if isinstance(msg.get("model"), str) and msg["model"]:
                    ir["model_used"] = msg["model"]

                content_val = msg.get("content")
                blocks = content_val if isinstance(content_val, list) else []
                text_parts: List[str] = []

                for block in blocks:
                    if not isinstance(block, dict):
                        continue
                    btype = block.get("type")
                    if btype == "thinking":
                        raw_thinking = (
                            block["thinking"]
                            if isinstance(block.get("thinking"), str)
                            else block["text"]
                            if isinstance(block.get("text"), str)
                            else ""
                        )
                        if raw_thinking:
                            step_seq_in_turn += 1
                            ir["thinking_blocks"] += 1
                            ir["events"].append(
                                {
                                    "kind": "thinking",
                                    "turn": turn_idx,
                                    "step": step_seq_in_turn,
                                    "line_start": line_no,
                                    "line_end": line_no,
                                    "source_path": fp,
                                    "text": raw_thinking,  # 100% verbatim CoT
                                }
                            )
                    elif btype == "toolCall":
                        step_seq_in_turn += 1
                        ir["tool_calls"] += 1
                        tool_name = str(block.get("name") or "unknown_tool")
                        if tool_name.lower() in EDIT_TOOL_NAMES:
                            ir["file_edits"] += 1
                        raw_args = block.get("arguments")
                        if raw_args is None:
                            raw_args = block.get("args") or {}
                        args = _unwrap_args_object(raw_args)
                        tool_ev = {
                            "kind": "tool",
                            "turn": turn_idx,
                            "step": step_seq_in_turn,
                            "line_start": line_no,
                            "line_end": line_no,
                            "source_path": fp,
                            "tool_name": tool_name,
                            "args": args,
                            "summary": format_tool_one_line_summary(tool_name, args),
                            "status": "ok",
                            "masked_category": None,
                            "error_snippet": None,
                            "retry_key": None,
                        }
                        ir["events"].append(tool_ev)
                        call_id = block.get("id")
                        if isinstance(call_id, str) and call_id:
                            tool_event_by_call_id[call_id] = tool_ev
                    elif btype == "text" and isinstance(block.get("text"), str):
                        text_parts.append(block["text"])

                if isinstance(content_val, str) and content_val.strip():
                    text_parts.append(content_val)

                combined_reply = strip_plumbing_noise("\n".join(text_parts)).strip()
                if combined_reply:
                    ir["events"].append(
                        {
                            "kind": "assistant",
                            "turn": turn_idx,
                            "line_start": line_no,
                            "line_end": line_no,
                            "source_path": fp,
                            "text": combined_reply,
                            "char_count": len(combined_reply),
                            "line_count": _count_lines_exact(combined_reply),
                        }
                    )

                stop_reason = msg.get("stopReason")
                if isinstance(stop_reason, str) and stop_reason not in (
                    "stop",
                    "toolUse",
                    "end_turn",
                    "tool_calls",
                ):
                    ir["events"].append(
                        {
                            "kind": "termination",
                            "turn": turn_idx,
                            "line_start": line_no,
                            "source_path": fp,
                            "reason": stop_reason,
                            "error": msg.get("errorMessage") or msg.get("error"),
                        }
                    )
                continue

            if role == "toolResult":
                # Deliberately ignore `msg["details"]` (~88% trace bloat)
                raw_out = _extract_text_from_blocks(msg.get("content"))
                call_id = msg.get("toolCallId") if isinstance(msg.get("toolCallId"), str) else None
                tool_ev = tool_event_by_call_id.get(call_id) if call_id else None
                tool_name = str(msg.get("toolName") or (tool_ev["tool_name"] if tool_ev else "tool"))
                args = tool_ev["args"] if tool_ev else {}
                is_err = bool(msg.get("isError"))
                outcome = classify_tool_outcome(
                    tool_name=tool_name,
                    args=args,
                    is_explicit_error=is_err,
                    explicit_error_text=raw_out[:500] if is_err else None,
                    raw_output_text=raw_out,
                )
                if tool_ev is not None:
                    tool_ev["line_end"] = line_no
                    tool_ev["status"] = outcome["status"]
                    tool_ev["masked_category"] = outcome["masked_category"]
                    tool_ev["error_snippet"] = outcome["error_snippet"]
                    tool_ev["retry_key"] = outcome["retry_key"]
                elif outcome["status"] != "ok":
                    step_seq_in_turn += 1
                    ir["events"].append(
                        {
                            "kind": "tool",
                            "turn": max(1, turn_idx),
                            "step": step_seq_in_turn,
                            "line_start": line_no,
                            "line_end": line_no,
                            "source_path": fp,
                            "tool_name": tool_name,
                            "args": args,
                            "summary": format_tool_one_line_summary(tool_name, args),
                            "status": outcome["status"],
                            "masked_category": outcome["masked_category"],
                            "error_snippet": outcome["error_snippet"],
                            "retry_key": outcome["retry_key"],
                        }
                    )

                if outcome["status"] == "MASKED_ERROR":
                    ir["masked_errors_count"] += 1
                    ir["errors_count"] += 1
                elif outcome["status"] != "ok":
                    ir["errors_count"] += 1

        if last_bad_line_no is not None and last_bad_line_no >= last_valid_line_no and last_bad_line_no <= total_lines:
            ir["truncated_tail_detected"] = True
            ir["events"].append(
                {"kind": "truncated_tail", "line_start": last_bad_line_no, "source_path": fp}
            )

    return ir


def parse_platodoom_transcript_jsonl(
    transcript_path: Union[Path, str],
    meta: Optional[Mapping[str, Any]] = None,
    detected_format: Optional[str] = None,
) -> Dict[str, Any]:
    """Parses Format B (event-stream) and Format C (legacy flat role) `transcript.jsonl`."""
    path_str = str(transcript_path)
    fmt = detected_format or detect_input_format(path_str)
    merged_meta: Dict[str, Any] = {"source": "platodoom-interactive"}
    if meta:
        merged_meta.update(meta)
    ir = _create_empty_ir(fmt, path_str, None, merged_meta)
    ir["raw_bytes"] = _safe_file_size(path_str)

    turn_idx = 0
    step_seq_in_turn = 0
    tool_event_by_call_id: Dict[str, Dict[str, Any]] = {}
    pending_legacy_tools: List[Dict[str, Any]] = []

    total_lines = 0
    last_bad_line_no: Optional[int] = None
    last_valid_line_no = 0

    for line_no, raw_line in stream_lines(path_str):
        total_lines = line_no
        trimmed = raw_line.strip()
        if not trimmed:
            continue
        try:
            obj = json.loads(trimmed)
        except json.JSONDecodeError:
            last_bad_line_no = line_no
            continue
        if not isinstance(obj, dict):
            continue
        last_valid_line_no = line_no

        ts = obj.get("timestamp") or obj.get("ts")
        if isinstance(ts, str) and ts:
            if not ir["created_at"]:
                ir["created_at"] = ts
            ir["completed_at"] = ts
        if not ir["model_used"]:
            mval = obj.get("active_model") or obj.get("model")
            if isinstance(mval, str) and mval:
                ir["model_used"] = mval

        ev_name = obj.get("event")
        if isinstance(ev_name, str):
            if ev_name == "user_message":
                turn_idx += 1
                step_seq_in_turn = 0
                ir["turns"] = turn_idx
                ir["steps"] += 1
                ir["events"].append(
                    {
                        "kind": "user",
                        "turn": turn_idx,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "text": strip_plumbing_noise(str(obj.get("content") or "")).strip(),
                    }
                )
            elif ev_name == "assistant_message":
                if turn_idx == 0:
                    turn_idx = 1
                    ir["turns"] = 1
                ir["steps"] += 1
                rc = obj.get("reasoning_content")
                if isinstance(rc, str) and rc:
                    step_seq_in_turn += 1
                    ir["thinking_blocks"] += 1
                    ir["events"].append(
                        {
                            "kind": "thinking",
                            "turn": turn_idx,
                            "step": step_seq_in_turn,
                            "line_start": line_no,
                            "line_end": line_no,
                            "source_path": path_str,
                            "text": rc,
                        }
                    )
                reply = strip_plumbing_noise(str(obj.get("content") or "")).strip()
                if reply:
                    ir["events"].append(
                        {
                            "kind": "assistant",
                            "turn": turn_idx,
                            "line_start": line_no,
                            "line_end": line_no,
                            "source_path": path_str,
                            "text": reply,
                            "char_count": len(reply),
                            "line_count": _count_lines_exact(reply),
                        }
                    )
            elif ev_name == "tool_event":
                if turn_idx == 0:
                    turn_idx = 1
                    ir["turns"] = 1
                ir["steps"] += 1
                step_seq_in_turn += 1
                ir["tool_calls"] += 1
                tool_name = str(obj.get("tool") or obj.get("name") or "tool")
                if tool_name.lower() in EDIT_TOOL_NAMES:
                    ir["file_edits"] += 1
                raw_args = obj.get("arguments")
                if raw_args is None:
                    raw_args = obj.get("args") or {}
                args = _unwrap_args_object(raw_args)
                raw_out = obj.get("output") if isinstance(obj.get("output"), str) else ""
                is_err = bool(obj.get("is_error"))
                outcome = classify_tool_outcome(
                    tool_name=tool_name,
                    args=args,
                    is_explicit_error=is_err,
                    explicit_error_text=raw_out[:500] if is_err else None,
                    raw_output_text=raw_out,
                )
                if outcome["status"] == "MASKED_ERROR":
                    ir["masked_errors_count"] += 1
                    ir["errors_count"] += 1
                elif outcome["status"] != "ok":
                    ir["errors_count"] += 1
                ir["events"].append(
                    {
                        "kind": "tool",
                        "turn": turn_idx,
                        "step": step_seq_in_turn,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "tool_name": tool_name,
                        "args": args,
                        "summary": format_tool_one_line_summary(tool_name, args),
                        "status": outcome["status"],
                        "masked_category": outcome["masked_category"],
                        "error_snippet": outcome["error_snippet"],
                        "retry_key": outcome["retry_key"],
                    }
                )
            elif ev_name == "turn_cancelled":
                if turn_idx == 0:
                    turn_idx = 1
                    ir["turns"] = 1
                rc = obj.get("reasoning_content")
                if isinstance(rc, str) and rc:
                    step_seq_in_turn += 1
                    ir["thinking_blocks"] += 1
                    ir["events"].append(
                        {
                            "kind": "thinking",
                            "turn": turn_idx,
                            "step": step_seq_in_turn,
                            "line_start": line_no,
                            "line_end": line_no,
                            "source_path": path_str,
                            "text": rc,
                        }
                    )
                ir["events"].append(
                    {
                        "kind": "termination",
                        "turn": turn_idx,
                        "line_start": line_no,
                        "source_path": path_str,
                        "reason": obj.get("cancel_reason") or "cancelled",
                        "error": obj.get("error"),
                    }
                )
            continue

        # Format C: legacy flat transcript
        role = obj.get("role") or obj.get("type")
        ir["steps"] += 1
        if role == "user":
            pending_legacy_tools.clear()
            turn_idx += 1
            step_seq_in_turn = 0
            ir["turns"] = turn_idx
            ir["events"].append(
                {
                    "kind": "user",
                    "turn": turn_idx,
                    "line_start": line_no,
                    "line_end": line_no,
                    "source_path": path_str,
                    "text": strip_plumbing_noise(_extract_text_from_blocks(obj.get("content"))).strip(),
                }
            )
        elif role == "assistant":
            if turn_idx == 0:
                turn_idx = 1
                ir["turns"] = 1
            rc = obj.get("reasoning_content")
            if isinstance(rc, str) and rc:
                step_seq_in_turn += 1
                ir["thinking_blocks"] += 1
                ir["events"].append(
                    {
                        "kind": "thinking",
                        "turn": turn_idx,
                        "step": step_seq_in_turn,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "text": rc,
                    }
                )
            tool_calls = obj.get("tool_calls") if isinstance(obj.get("tool_calls"), list) else []
            for tc in tool_calls:
                if not isinstance(tc, dict):
                    continue
                step_seq_in_turn += 1
                ir["tool_calls"] += 1
                fn = tc["function"] if isinstance(tc.get("function"), dict) else tc
                tool_name = str(fn.get("name") or tc.get("name") or "tool")
                if tool_name.lower() in EDIT_TOOL_NAMES:
                    ir["file_edits"] += 1
                raw_args = fn.get("arguments")
                if raw_args is None:
                    raw_args = tc.get("arguments") if tc.get("arguments") is not None else tc.get("args", {})
                if isinstance(raw_args, str):
                    try:
                        raw_args = json.loads(raw_args)
                    except json.JSONDecodeError:
                        raw_args = {"raw": raw_args}
                args = _unwrap_args_object(raw_args)
                tool_ev = {
                    "kind": "tool",
                    "turn": turn_idx,
                    "step": step_seq_in_turn,
                    "line_start": line_no,
                    "line_end": line_no,
                    "source_path": path_str,
                    "tool_name": tool_name,
                    "args": args,
                    "summary": format_tool_one_line_summary(tool_name, args),
                    "status": "ok",
                    "masked_category": None,
                    "error_snippet": None,
                    "retry_key": None,
                }
                ir["events"].append(tool_ev)
                if isinstance(tc.get("id"), str) and tc["id"]:
                    tool_event_by_call_id[tc["id"]] = tool_ev
                pending_legacy_tools.append(tool_ev)

            reply = strip_plumbing_noise(_extract_text_from_blocks(obj.get("content"))).strip()
            if reply:
                ir["events"].append(
                    {
                        "kind": "assistant",
                        "turn": turn_idx,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "text": reply,
                        "char_count": len(reply),
                        "line_count": _count_lines_exact(reply),
                    }
                )
        elif role == "tool":
            raw_out = _extract_text_from_blocks(obj.get("content"))
            call_id = obj.get("tool_call_id") if isinstance(obj.get("tool_call_id"), str) else None
            tool_ev = (
                tool_event_by_call_id.get(call_id)
                if call_id
                else (pending_legacy_tools.pop(0) if pending_legacy_tools else None)
            )
            tool_name = str(obj.get("name") or (tool_ev["tool_name"] if tool_ev else "tool"))
            args = tool_ev["args"] if tool_ev else {}
            is_err = bool(obj.get("is_error") or obj.get("error"))
            outcome = classify_tool_outcome(
                tool_name=tool_name,
                args=args,
                is_explicit_error=is_err,
                explicit_error_text=(
                    obj["error"]
                    if isinstance(obj.get("error"), str)
                    else (raw_out[:500] if is_err else None)
                ),
                raw_output_text=raw_out,
            )
            if tool_ev is not None:
                tool_ev["line_end"] = line_no
                tool_ev["status"] = outcome["status"]
                tool_ev["masked_category"] = outcome["masked_category"]
                tool_ev["error_snippet"] = outcome["error_snippet"]
                tool_ev["retry_key"] = outcome["retry_key"]
            if outcome["status"] == "MASKED_ERROR":
                ir["masked_errors_count"] += 1
                ir["errors_count"] += 1
            elif outcome["status"] != "ok":
                ir["errors_count"] += 1

    if last_bad_line_no is not None and last_bad_line_no >= last_valid_line_no and last_bad_line_no <= total_lines:
        ir["truncated_tail_detected"] = True
        ir["events"].append(
            {"kind": "truncated_tail", "line_start": last_bad_line_no, "source_path": path_str}
        )

    return ir


def parse_qwen_sandcastle_log(
    raw_or_coalesced_path: Union[Path, str],
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Parses Qwen Sandcastle raw `.log` or coalesced `.jsonl`, preserving 100% verbatim CoT and source line ranges."""
    path_str = str(raw_or_coalesced_path)
    merged_meta: Dict[str, Any] = {"source": "sandcastle-qwen", "model_used": "qwen-sandcastle"}
    if meta:
        merged_meta.update(meta)
    ir = _create_empty_ir("sandcastle-qwen-log", path_str, None, merged_meta)
    ir["raw_bytes"] = _safe_file_size(path_str)

    turn_idx = 1
    ir["turns"] = 1
    step_seq = 0
    src_path = str(merged_meta.get("raw_log_path") or merged_meta.get("rawLogPath") or path_str)

    pending_kind: Optional[str] = None
    pending_chunks: List[str] = []
    pending_line_start = 0
    pending_line_end = 0
    pending_tool_echo_names: List[str] = []

    def _flush_pending() -> None:
        nonlocal pending_kind, pending_line_start, pending_line_end, step_seq
        if pending_kind is None:
            return
        text = "".join(pending_chunks)
        if pending_kind == "thought" and text:
            step_seq += 1
            ir["thinking_blocks"] += 1
            ir["events"].append(
                {
                    "kind": "thinking",
                    "turn": turn_idx,
                    "step": step_seq,
                    "line_start": pending_line_start,
                    "line_end": pending_line_end,
                    "source_path": src_path,
                    "text": text,
                }
            )
        elif pending_kind == "text":
            cleaned = strip_plumbing_noise(text).strip()
            if cleaned:
                ir["events"].append(
                    {
                        "kind": "assistant",
                        "turn": turn_idx,
                        "line_start": pending_line_start,
                        "line_end": pending_line_end,
                        "source_path": src_path,
                        "text": cleaned,
                        "char_count": len(cleaned),
                        "line_count": _count_lines_exact(cleaned),
                    }
                )
        pending_kind = None
        pending_chunks.clear()
        pending_line_start = 0
        pending_line_end = 0

    for line_no, raw_line in stream_lines(path_str):
        trimmed = raw_line.strip()
        if not trimmed:
            continue
        if not trimmed.startswith("{"):
            m_run = _RUN_STARTED_RE.match(trimmed)
            if m_run and not ir["created_at"]:
                ir["created_at"] = m_run.group(1).strip()
                continue
            m_agent = _AGENT_HEADER_RE.match(trimmed)
            if m_agent and not ir["agent_role"]:
                ir["agent_role"] = m_agent.group(1).strip()
                continue
            if trimmed.startswith("[thought]"):
                continue
            if pending_tool_echo_names:
                matched_i = next(
                    (i for i, tn in enumerate(pending_tool_echo_names) if trimmed.startswith(f"{tn}(")),
                    -1,
                )
                if matched_i != -1:
                    pending_tool_echo_names.pop(matched_i)
                    continue
            continue

        try:
            obj = json.loads(trimmed)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue

        eff_start = (
            obj["source_line_start"]
            if isinstance(obj.get("source_line_start"), int) and not isinstance(obj.get("source_line_start"), bool)
            else obj["source_line"]
            if isinstance(obj.get("source_line"), int) and not isinstance(obj.get("source_line"), bool)
            else line_no
        )
        eff_end = (
            obj["source_line_end"]
            if isinstance(obj.get("source_line_end"), int) and not isinstance(obj.get("source_line_end"), bool)
            else eff_start
        )

        rec_type = obj.get("type")
        if rec_type == "sandcastle_header":
            if obj.get("run_started") and not ir["created_at"]:
                ir["created_at"] = obj["run_started"]
            if obj.get("agent") and not ir["agent_role"]:
                ir["agent_role"] = obj["agent"]
            continue

        if rec_type == "thought" and isinstance(obj.get("text"), str) and obj["text"]:
            _flush_pending()
            step_seq += 1
            ir["steps"] += 1
            ir["thinking_blocks"] += 1
            ir["events"].append(
                {
                    "kind": "thinking",
                    "turn": turn_idx,
                    "step": step_seq,
                    "line_start": eff_start,
                    "line_end": eff_end,
                    "source_path": src_path,
                    "text": obj["text"],
                }
            )
            continue

        if rec_type == "text" and isinstance(obj.get("text"), str):
            _flush_pending()
            ir["steps"] += 1
            cleaned = strip_plumbing_noise(obj["text"]).strip()
            if cleaned:
                ir["events"].append(
                    {
                        "kind": "assistant",
                        "turn": turn_idx,
                        "line_start": eff_start,
                        "line_end": eff_end,
                        "source_path": src_path,
                        "text": cleaned,
                        "char_count": len(cleaned),
                        "line_count": _count_lines_exact(cleaned),
                    }
                )
            continue

        if obj.get("event") == "step_update" and isinstance(obj.get("step_update"), dict):
            su = obj["step_update"]
            ir["steps"] += 1
            st = su.get("step_type")
            if st == "agent_response" and isinstance(su.get("thought"), str):
                pending_tool_echo_names.clear()
                if pending_kind != "thought":
                    _flush_pending()
                    pending_kind = "thought"
                    pending_line_start = eff_start
                    pending_line_end = eff_end
                else:
                    pending_line_end = eff_end
                pending_chunks.append(su["thought"])
                continue
            if st == "agent_response" and isinstance(su.get("text_delta"), str):
                pending_tool_echo_names.clear()
                if pending_kind != "text":
                    _flush_pending()
                    pending_kind = "text"
                    pending_line_start = eff_start
                    pending_line_end = eff_end
                else:
                    pending_line_end = eff_end
                pending_chunks.append(su["text_delta"])
                continue
            if st == "tool":
                _flush_pending()
                step_seq += 1
                ir["tool_calls"] += 1
                tool_name = str(su.get("tool_name") or "tool")
                if tool_name:
                    pending_tool_echo_names.append(tool_name)
                if tool_name.lower() in EDIT_TOOL_NAMES:
                    ir["file_edits"] += 1
                info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                args = _unwrap_args_object(info.get("parameters") if info.get("parameters") is not None else info)
                raw_out = info.get("output") if isinstance(info.get("output"), str) else ""
                is_err = bool(
                    info.get("error")
                    or info.get("is_error")
                    or su.get("error")
                    or str(su.get("state") or "").upper() == "ERROR"
                )
                outcome = classify_tool_outcome(
                    tool_name=tool_name,
                    args=args,
                    is_explicit_error=is_err,
                    explicit_error_text=info.get("error") or su.get("error"),
                    raw_output_text=raw_out,
                    status_str=su.get("state"),
                )
                if outcome["status"] == "MASKED_ERROR":
                    ir["masked_errors_count"] += 1
                    ir["errors_count"] += 1
                elif outcome["status"] != "ok":
                    ir["errors_count"] += 1
                ir["events"].append(
                    {
                        "kind": "tool",
                        "turn": turn_idx,
                        "step": step_seq,
                        "line_start": eff_start,
                        "line_end": eff_end,
                        "source_path": src_path,
                        "tool_name": tool_name,
                        "args": args,
                        "summary": format_tool_one_line_summary(tool_name, args),
                        "status": outcome["status"],
                        "masked_category": outcome["masked_category"],
                        "error_snippet": outcome["error_snippet"],
                        "retry_key": outcome["retry_key"],
                    }
                )
            continue

        if obj.get("event") == "result":
            _flush_pending()
            if isinstance(obj.get("timestamp"), str):
                ir["completed_at"] = obj["timestamp"]

    _flush_pending()
    return ir


def parse_legacy_gemini_sandcastle_log(
    log_path: Union[Path, str],
    meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Fallback parser ONLY for unlinked legacy Gemini `.log` files lacking a primary brain transcript."""
    path_str = str(log_path)
    merged_meta: Dict[str, Any] = {"source": "sandcastle"}
    if meta:
        merged_meta.update(meta)
    ir = _create_empty_ir("sandcastle-legacy-gemini-log", path_str, None, merged_meta)
    ir["raw_bytes"] = _safe_file_size(path_str)

    turn_idx = 1
    ir["turns"] = 1
    step_seq = 0
    active_tool_by_step: Dict[Any, Dict[str, Any]] = {}

    for line_no, raw_line in stream_lines(path_str):
        trimmed = raw_line.strip()
        if not trimmed:
            continue
        if not trimmed.startswith("{"):
            m_run = _RUN_STARTED_RE.match(trimmed)
            if m_run and not ir["created_at"]:
                ir["created_at"] = m_run.group(1).strip()
            m_agent = _AGENT_HEADER_RE.match(trimmed)
            if m_agent and not ir["agent_role"]:
                ir["agent_role"] = m_agent.group(1).strip()
            continue

        try:
            ev = json.loads(trimmed)
        except json.JSONDecodeError:
            continue
        if not isinstance(ev, dict):
            continue

        if ev.get("event") == "init" and isinstance(ev.get("init"), dict):
            m = ev["init"].get("model")
            if isinstance(m, str) and m:
                ir["model_used"] = m
            continue

        if ev.get("event") == "step_update" and isinstance(ev.get("step_update"), dict):
            su = ev["step_update"]
            ir["steps"] += 1
            if isinstance(su.get("thought"), str) and su["thought"]:
                step_seq += 1
                ir["thinking_blocks"] += 1
                ir["events"].append(
                    {
                        "kind": "thinking",
                        "turn": turn_idx,
                        "step": step_seq,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "text": su["thought"],
                    }
                )
            if su.get("step_type") == "tool":
                step_key = su.get("step_index") if su.get("step_index") is not None else line_no
                info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                tool_name = str(su.get("tool_name") or info.get("name") or "tool")
                params = _unwrap_args_object(info.get("parameters") or {})
                if su.get("state") == "ACTIVE" or step_key not in active_tool_by_step:
                    step_seq += 1
                    ir["tool_calls"] += 1
                    if tool_name.lower() in EDIT_TOOL_NAMES:
                        ir["file_edits"] += 1
                    tool_ev = {
                        "kind": "tool",
                        "turn": turn_idx,
                        "step": step_seq,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "tool_name": tool_name,
                        "args": params,
                        "summary": format_tool_one_line_summary(tool_name, params),
                        "status": "ok",
                        "masked_category": None,
                        "error_snippet": None,
                        "retry_key": None,
                    }
                    ir["events"].append(tool_ev)
                    active_tool_by_step[step_key] = tool_ev

                if su.get("state") in ("DONE", "ERROR") or "output" in info:
                    tool_ev = active_tool_by_step.get(step_key)
                    raw_out = info.get("output") if isinstance(info.get("output"), str) else ""
                    explicit_err = info.get("error") or su.get("error")
                    is_err = bool(explicit_err) or su.get("state") == "ERROR"
                    outcome = classify_tool_outcome(
                        tool_name=tool_name,
                        args=tool_ev["args"] if tool_ev else params,
                        is_explicit_error=is_err,
                        explicit_error_text=explicit_err,
                        raw_output_text=raw_out,
                        status_str=su.get("state"),
                    )
                    if tool_ev is not None:
                        tool_ev["line_end"] = line_no
                        tool_ev["status"] = outcome["status"]
                        tool_ev["masked_category"] = outcome["masked_category"]
                        tool_ev["error_snippet"] = outcome["error_snippet"]
                        tool_ev["retry_key"] = outcome["retry_key"]
                    if outcome["status"] == "MASKED_ERROR":
                        ir["masked_errors_count"] += 1
                        ir["errors_count"] += 1
                    elif outcome["status"] != "ok":
                        ir["errors_count"] += 1
            elif isinstance(su.get("text"), str) and su["text"].strip():
                cleaned = strip_plumbing_noise(su["text"]).strip()
                ir["events"].append(
                    {
                        "kind": "assistant",
                        "turn": turn_idx,
                        "line_start": line_no,
                        "line_end": line_no,
                        "source_path": path_str,
                        "text": cleaned,
                        "char_count": len(cleaned),
                        "line_count": _count_lines_exact(cleaned),
                    }
                )

    return ir


def parse_sandcastle_blackboards(
    blackboard_paths: Sequence[Union[Path, str]] = (),
    events_paths: Sequence[Union[Path, str]] = (),
) -> Optional[Dict[str, Any]]:
    """Distills `*-blackboard.json`, `blackboard.jsonl`, and `*-events.ndjson` into structured
    participants, file_claims, bounded entries, and key_events without concatenating raw logs."""
    bb_list = list(dict.fromkeys(str(p) for p in blackboard_paths if p))
    ev_list = list(dict.fromkeys(str(p) for p in events_paths if p))
    if not bb_list and not ev_list:
        return None

    run_ids: List[str] = []
    run_id_seen: Set[str] = set()
    participants: Dict[str, str] = {}
    file_claims: Dict[str, str] = {}
    entries: List[Dict[str, Any]] = []
    key_events: List[Dict[str, Any]] = []
    seen_entry_keys: Set[str] = set()
    seen_event_keys: Set[str] = set()

    def _add_run_id(rid: Any) -> None:
        if isinstance(rid, str) and rid and rid not in run_id_seen:
            run_id_seen.add(rid)
            run_ids.append(rid)

    def _push_entry(e: Any, source_path: str) -> None:
        if not isinstance(e, dict):
            return
        seq = e.get("seq") if e.get("seq") is not None else e.get("id", len(entries) + 1)
        sender = str(e.get("sender") or e.get("agent") or "unknown")
        target = str(e.get("target") or "all")
        etype = str(e.get("type") or e.get("kind") or "note")
        status = e.get("status")
        raw_content = next(
            (e.get(k) for k in ("content", "detail", "message", "text", "body", "summary") if e.get(k) is not None),
            "",
        )
        content = strip_plumbing_noise(str(raw_content or "")).strip()
        dedup_key = f"{seq}::{sender}::{etype}::{content[:80]}"
        if dedup_key in seen_entry_keys:
            return
        seen_entry_keys.add(dedup_key)
        entries.append(
            {
                "seq": seq,
                "sender": sender,
                "target": target,
                "type": etype,
                "status": status,
                "timestamp": e.get("timestamp"),
                "content": content,
                "source_path": source_path,
            }
        )

    def _push_key_event(ev: Any, source_path: str) -> None:
        if not isinstance(ev, dict):
            return
        kind = str(ev.get("kind") or ev.get("type") or "event")
        raw_detail = ev.get("detail") if ev.get("detail") is not None else ev.get("content", "")
        detail = strip_plumbing_noise(str(raw_detail or "")).strip()
        ts = str(ev.get("timestamp") or "")
        dedup_key = f"{ts}::{kind}::{detail[:80]}"
        if dedup_key in seen_event_keys:
            return
        seen_event_keys.add(dedup_key)
        key_events.append({"timestamp": ts, "kind": kind, "detail": detail, "source_path": source_path})

    for bb_path in bb_list:
        if not file_exists(bb_path):
            continue
        lower = os.path.basename(bb_path).lower()
        if lower.endswith(".json") and not lower.endswith(".jsonl") and not lower.endswith(".ndjson"):
            try:
                raw = Path(bb_path).read_text(encoding="utf-8", errors="replace")
                parsed = json.loads(raw)
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(parsed, dict):
                continue
            _add_run_id(parsed.get("runId") or parsed.get("run_id"))
            parts_obj = parsed.get("participants")
            if isinstance(parts_obj, dict):
                for ag, info in parts_obj.items():
                    st = info.get("status", "unknown") if isinstance(info, dict) else str(info)
                    participants[str(ag)] = str(st)
            claims_obj = parsed.get("fileClaims") or parsed.get("file_claims")
            if isinstance(claims_obj, dict):
                for fpath, owner in claims_obj.items():
                    file_claims[str(fpath)] = str(owner)
            if isinstance(parsed.get("entries"), list):
                for entry in parsed["entries"]:
                    _push_entry(entry, bb_path)
            if isinstance(parsed.get("events"), list):
                for ev in parsed["events"]:
                    if isinstance(ev, dict) and ev.get("kind") != "server_started":
                        _push_key_event(ev, bb_path)
        else:
            for _ln, line in stream_lines(bb_path):
                trimmed = line.strip()
                if not trimmed.startswith("{"):
                    continue
                try:
                    obj = json.loads(trimmed)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                _add_run_id(obj.get("runId") or obj.get("run_id"))
                if obj.get("type") == "entry" and isinstance(obj.get("entry"), dict):
                    _push_entry(obj["entry"], bb_path)
                elif obj.get("type") == "event":
                    if obj.get("kind") == "participant_status" and isinstance(obj.get("detail"), str):
                        if "=" in obj["detail"]:
                            ag, st = obj["detail"].split("=", 1)
                            if ag.strip() and st.strip():
                                participants[ag.strip()] = st.strip()
                    if obj.get("kind") != "server_started":
                        _push_key_event(obj, bb_path)
                else:
                    if obj.get("agent") and obj.get("status"):
                        participants[str(obj["agent"])] = str(obj["status"])
                    if isinstance(obj.get("files_claimed"), list):
                        owner = str(obj.get("agent") or obj.get("sender") or "agent")
                        for f in obj["files_claimed"]:
                            file_claims[str(f)] = owner
                    _push_entry(obj, bb_path)

    for ev_path in ev_list:
        if not file_exists(ev_path):
            continue
        for _ln, line in stream_lines(ev_path):
            trimmed = line.strip()
            if not trimmed.startswith("{"):
                continue
            try:
                obj = json.loads(trimmed)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            _add_run_id(obj.get("runId") or obj.get("run_id"))
            if obj.get("type") == "entry" and isinstance(obj.get("entry"), dict):
                _push_entry(obj["entry"], ev_path)
            elif obj.get("type") == "event" or obj.get("kind"):
                if obj.get("kind") == "participant_status" and isinstance(obj.get("detail"), str):
                    if "=" in obj["detail"]:
                        ag, st = obj["detail"].split("=", 1)
                        if ag.strip() and st.strip():
                            participants[ag.strip()] = st.strip()
                if obj.get("kind") != "server_started":
                    _push_key_event(obj, ev_path)

    if not participants and not file_claims and not entries and not key_events:
        return None

    return {
        "run_ids": run_ids,
        "participants": participants,
        "file_claims": file_claims,
        "entries": entries,
        "key_events": key_events,
        "source_paths": [*bb_list, *ev_list],
    }


def collapse_consecutive_retries(
    events: Sequence[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], int]:
    """Deterministically collapses `>= 3` consecutive identical failing tool calls (with no intervening
    user, thinking, assistant, or termination event) into `[first, retry_summary, last]`."""
    if not events:
        return [], 0

    out: List[Dict[str, Any]] = []
    collapsed_groups = 0
    i = 0
    n = len(events)

    while i < n:
        ev = events[i]
        if (
            isinstance(ev, dict)
            and ev.get("kind") == "tool"
            and ev.get("status") != "ok"
            and ev.get("retry_key")
        ):
            j = i + 1
            while (
                j < n
                and isinstance(events[j], dict)
                and events[j].get("kind") == "tool"
                and events[j].get("status") != "ok"
                and events[j].get("retry_key") == ev["retry_key"]
            ):
                j += 1
            run_len = j - i
            if run_len >= 3:
                first = events[i]
                second = events[i + 1]
                second_last = events[j - 2]
                last = events[j - 1]
                status_label = (
                    f"{first['status']}[{first['masked_category']}]"
                    if first.get("masked_category")
                    else str(first["status"])
                )
                out.append(first)
                out.append(
                    {
                        "kind": "retry_summary",
                        "repeat_count": run_len - 2,
                        "total_count": run_len,
                        "tool_name": first["tool_name"],
                        "status_label": status_label,
                        "line_start": second["line_start"],
                        "line_end": second_last.get("line_end") or second_last["line_start"],
                        "source_path": first["source_path"],
                    }
                )
                out.append(last)
                collapsed_groups += 1
                i = j
                continue
        out.append(ev)
        i += 1

    return out, collapsed_groups


def _format_line_ref(line_start: Any, line_end: Any) -> str:
    if not line_start:
        return "L?"
    if line_end and line_end != line_start:
        return f"L{line_start}->L{line_end}"
    return f"L{line_start}"


def _format_range_ref(line_start: Any, line_end: Any) -> str:
    if not line_start:
        return "L?"
    if line_end and line_end != line_start:
        return f"L{line_start}-L{line_end}"
    return f"L{line_start}"


def _cap_non_cot_text(text: str, max_chars: int, raw_ref_path: str, line_no: Any) -> str:
    if not isinstance(text, str):
        return ""
    if len(text) <= max_chars:
        return text
    kept = text[:max_chars]
    omitted = len(text) - max_chars
    return f"{kept}\n[... truncated {omitted} chars; raw: {raw_ref_path}:L{line_no}]"


def _render_reply_preview(
    text: str,
    char_count: int,
    line_count: int,
    caps: Mapping[str, int],
    raw_ref_path: str,
    line_no: Any,
) -> str:
    head_cap = caps["reply_head_chars"]
    tail_cap = caps["reply_tail_chars"]
    if len(text) <= head_cap + tail_cap + 32:
        return text
    head = text[:head_cap].rstrip()
    tail = text[-tail_cap:].lstrip()
    omitted = max(0, len(text) - len(head) - len(tail))
    return (
        f"{head}\n"
        f"[... omitted {omitted} chars (total chars={char_count}, lines={line_count}); raw: {raw_ref_path}:L{line_no}]\n"
        f"{tail}"
    )


def render_filtered_markdown(
    ir: Mapping[str, Any],
    render_caps: Optional[Mapping[str, int]] = None,
    extra_stats: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministically renders the canonical 1-file-per-session Markdown trace.

    Hard Invariant: Chain of Thought (`kind == "thinking"`) is NEVER capped, trimmed,
    summarized, or dropped regardless of `render_caps`.
    """
    caps: Dict[str, int] = dict(DEFAULT_RENDER_CAPS)
    if render_caps:
        caps.update({str(k): int(v) for k, v in render_caps.items()})
    secrets_redacted = int((extra_stats or {}).get("secrets_redacted", 0))

    loaded_skills = ir.get("loaded_skills") or []
    header_lines = [
        "# Filtered Session Trace (FS-011)",
        f"- session_id: {ir['session_id']}",
        f"- source: {ir['source']}",
        f"- transcript_format: {ir['transcript_format']}",
        f"- model_used: {ir.get('model_used') or 'unknown'}",
        f"- workspace_path: {ir.get('workspace_path') or 'none'}",
        f"- agent_role: {ir.get('agent_role') or 'none'}",
        f"- timestamps: {ir.get('created_at') or 'unknown'} -> {ir.get('completed_at') or 'unknown'}",
        f"- loaded_skills: {', '.join(loaded_skills) if loaded_skills else 'none'}",
        (
            f"- raw_sources: primary={ir.get('primary_path') or 'none'} | "
            f"full={ir.get('full_path') or 'none'} | "
            f"blackboards={len(ir.get('blackboard_paths') or ())} | "
            f"omp_logs={len(ir.get('omp_log_paths') or ())}"
        ),
        (
            f"- stats: turns={ir['turns']} steps={ir['steps']} tools={ir['tool_calls']} "
            f"edits={ir['file_edits']} thinking_blocks={ir['thinking_blocks']} "
            f"errors={ir['errors_count']} masked_errors={ir['masked_errors_count']} "
            f"collapsed_retries={ir['collapsed_retry_groups']} secrets_redacted={secrets_redacted}"
        ),
        "",
        "## Session Timeline",
    ]

    cot_bytes = 0
    timeline_lines: List[str] = []

    for ev in ir.get("events") or ():
        if not isinstance(ev, dict):
            continue
        kind = ev.get("kind")
        if kind == "user":
            capped = _cap_non_cot_text(
                ev.get("text", ""),
                caps["user_max_chars"],
                ev.get("source_path") or ir.get("primary_path") or "raw-log",
                ev.get("line_start"),
            )
            timeline_lines.append(f"[T{ev['turn']} | L{ev['line_start']}] USER:")
            timeline_lines.append(capped or "(empty)")
            timeline_lines.append("")
        elif kind == "thinking":
            # 100% VERBATIM Chain of Thought — ZERO caps or truncation permitted
            tag = f"[T{ev['turn']}.S{ev['step']} | {_format_range_ref(ev['line_start'], ev.get('line_end'))}] THINKING:"
            cot_text = str(ev.get("text") or "")
            cot_bytes += len(cot_text.encode("utf-8"))
            timeline_lines.append(tag)
            timeline_lines.append(cot_text)
            timeline_lines.append("")
        elif kind == "tool":
            ref = _format_line_ref(ev.get("line_start"), ev.get("line_end"))
            summary = _collapse_whitespace(ev.get("summary") or "", caps["tool_summary_max_chars"])
            status = str(ev.get("status") or "ok")
            outcome_str = (
                f"MASKED_ERROR[{ev.get('masked_category') or 'shell_error'}]"
                if status == "MASKED_ERROR"
                else status
            )
            if status != "ok" and ev.get("error_snippet"):
                snippet = _collapse_whitespace(ev["error_snippet"], caps["error_snippet_max_chars"])
                outcome_str = f"{outcome_str}: {snippet}"
            timeline_lines.append(
                f"[T{ev['turn']}.S{ev['step']} | {ref}] TOOL {ev['tool_name']}({summary}) -> {outcome_str}"
            )
        elif kind == "retry_summary":
            timeline_lines.append(
                f"[REPEATED {ev['repeat_count']}x ({ev['total_count']} total): "
                f"{ev['tool_name']} -> {ev['status_label']}, raw {_format_range_ref(ev['line_start'], ev.get('line_end'))}]"
            )
        elif kind == "assistant":
            preview = _render_reply_preview(
                ev.get("text", ""),
                int(ev.get("char_count", 0)),
                int(ev.get("line_count", 0)),
                caps,
                ev.get("source_path") or ir.get("primary_path") or "raw-log",
                ev.get("line_start"),
            )
            timeline_lines.append(
                f"[T{ev['turn']} | L{ev['line_start']}] ASSISTANT "
                f"(chars={ev['char_count']}, lines={ev['line_count']}):"
            )
            timeline_lines.append(preview)
            timeline_lines.append("")
        elif kind == "error":
            timeline_lines.append(
                f"[T{ev['turn']} | L{ev['line_start']}] ERROR: "
                f"{_collapse_whitespace(ev.get('message', ''), caps['error_snippet_max_chars'])}"
            )
        elif kind == "termination":
            err_suffix = (
                f" error={json.dumps(_collapse_whitespace(ev['error'], 140), ensure_ascii=False)}"
                if ev.get("error")
                else ""
            )
            timeline_lines.append(
                f"[T{ev['turn']} | L{ev['line_start']}] TURN_TERMINATED: "
                f"stopReason={ev.get('reason')}{err_suffix}"
            )
        elif kind == "truncated_tail":
            timeline_lines.append(
                f"[TRUNCATED_JSONL_TAIL at L{ev['line_start']}; "
                f"raw: {ev.get('source_path') or ir.get('primary_path')}]"
            )

    bb_lines: List[str] = []
    bb = ir.get("blackboard_summary")
    if isinstance(bb, dict):
        part_str = ", ".join(f"{ag}={st}" for ag, st in (bb.get("participants") or {}).items())
        bb_lines.extend(
            [
                "",
                "## Sandcastle Blackboard Summary",
                f"- run_id: {', '.join(bb.get('run_ids') or ()) or 'unknown'} | participants: {part_str or 'none'}",
            ]
        )
        claim_items = list((bb.get("file_claims") or {}).items())
        shown_claims = claim_items[: caps["blackboard_max_file_claims"]]
        if shown_claims:
            bb_lines.append(f"- file_claims ({len(claim_items)}):")
            for fpath, owner in shown_claims:
                bb_lines.append(f"  - {fpath} -> {owner}")
            if len(claim_items) > len(shown_claims):
                bb_lines.append(f"  - [... {len(claim_items) - len(shown_claims)} more file claim(s) omitted]")

        all_entries = list(bb.get("entries") or ())
        shown_entries = all_entries[: caps["blackboard_max_entries"]]
        if shown_entries:
            bb_lines.append(f"- entries ({len(all_entries)}):")
            for e in shown_entries:
                status_part = f" | status={e['status']}" if e.get("status") else ""
                body = _collapse_whitespace(e.get("content", ""), caps["blackboard_entry_max_chars"])
                bb_lines.append(
                    f"  - [seq={e['seq']} {e['type']} {e['sender']}->{e['target']}{status_part}]: {body}"
                )
            if len(all_entries) > len(shown_entries):
                bb_lines.append(f"  - [... {len(all_entries) - len(shown_entries)} more blackboard entries omitted]")

        all_events = list(bb.get("key_events") or ())
        shown_events = all_events[: caps["blackboard_max_events"]]
        if shown_events:
            bb_lines.append(f"- key_events ({len(all_events)}):")
            for ev in shown_events:
                detail = _collapse_whitespace(ev.get("detail", ""), caps["blackboard_event_max_chars"])
                bb_lines.append(f"  - [{ev.get('timestamp') or 'ts'} {ev.get('kind')}]: {detail}")
            if len(all_events) > len(shown_events):
                bb_lines.append(f"  - [... {len(all_events) - len(shown_events)} more events omitted]")

    markdown = "\n".join([*header_lines, *timeline_lines, *bb_lines]).rstrip() + "\n"
    total_bytes = len(markdown.encode("utf-8"))
    non_cot_bytes = max(0, total_bytes - cot_bytes)

    return {
        "markdown": markdown,
        "metrics": {
            "total_bytes": total_bytes,
            "cot_bytes": cot_bytes,
            "non_cot_bytes": non_cot_bytes,
        },
    }


def filter_session_to_ir(input_spec: Mapping[str, Any]) -> Dict[str, Any]:
    """Pure read-only parser + retry collapser returning canonical `SessionIR`."""
    omp_paths = [str(p) for p in (input_spec.get("omp_transcript_paths") or input_spec.get("ompTranscriptPaths") or []) if p]
    bb_paths = [str(p) for p in (input_spec.get("blackboard_paths") or input_spec.get("blackboardPaths") or []) if p]
    ev_paths = [str(p) for p in (input_spec.get("events_paths") or input_spec.get("eventsPaths") or []) if p]
    primary = input_spec.get("primary_path") or input_spec.get("primaryPath")
    effective_primary = str(primary) if primary else (omp_paths[0] if omp_paths else (bb_paths[0] if bb_paths else None))
    if not effective_primary:
        raise ValueError("filter_session_to_ir requires primary_path, omp_transcript_paths, or blackboard_paths")

    full_path = input_spec.get("full_path") or input_spec.get("fullPath")
    meta = dict(input_spec.get("metadata") or {})
    meta.setdefault(
        "session_id",
        input_spec.get("session_id") or input_spec.get("sessionId") or os.path.basename(effective_primary),
    )
    meta["blackboard_paths"] = bb_paths
    meta["events_paths"] = ev_paths

    fmt_hint = str(input_spec.get("format_hint") or input_spec.get("formatHint") or "auto")
    fmt = fmt_hint if fmt_hint != "auto" else (
        "platodoom-omp-jsonl" if omp_paths else detect_input_format(effective_primary, fmt_hint)
    )

    if fmt == "sandcastle-blackboard":
        ir = _create_empty_ir("sandcastle-blackboard", effective_primary, None, {"source": "sandcastle", **meta})
        ir["raw_bytes"] = _safe_file_size(effective_primary)
        merged_bb = list(dict.fromkeys([effective_primary, *bb_paths]))
        ir["blackboard_paths"] = merged_bb
        ir["blackboard_summary"] = parse_sandcastle_blackboards(merged_bb, ev_paths)
    elif fmt == "platodoom-omp-jsonl":
        paths_to_read = omp_paths if omp_paths else [effective_primary]
        ir = parse_platodoom_omp_jsonl(paths_to_read, meta)
    elif fmt in ("platodoom-event-transcript", "platodoom-legacy-transcript"):
        ir = parse_platodoom_transcript_jsonl(effective_primary, meta, fmt)
    elif fmt == "sandcastle-qwen-log":
        ir = parse_qwen_sandcastle_log(effective_primary, meta)
    elif fmt == "sandcastle-legacy-gemini-log":
        ir = parse_legacy_gemini_sandcastle_log(effective_primary, meta)
    else:
        ir = parse_agy_transcript(effective_primary, full_path, meta)

    if fmt != "sandcastle-blackboard" and (bb_paths or ev_paths):
        ir["blackboard_summary"] = parse_sandcastle_blackboards(bb_paths, ev_paths)
        for bp in [*bb_paths, *ev_paths]:
            ir["raw_bytes"] += _safe_file_size(bp)

    collapsed_events, collapsed_groups = collapse_consecutive_retries(ir["events"])
    ir["events"] = collapsed_events
    ir["collapsed_retry_groups"] = collapsed_groups
    return ir


def filter_and_persist_session(
    input_spec: Mapping[str, Any],
    *,
    filtered_out_path: Union[Path, str],
    raw_diff_text: Optional[str] = None,
    diff_out_path: Optional[Union[Path, str]] = None,
    render_caps: Optional[Mapping[str, int]] = None,
    post_redact_hook: Optional[
        Callable[[Dict[str, Optional[str]]], Optional[Dict[str, Optional[str]]]]
    ] = None,
) -> Dict[str, Any]:
    """End-to-end local zero-LLM filter + 3-pass secret scrubbing & canary + atomic `0o600` persistence.

    Invariant: If `SecretRedactionError` is raised by the canary gate, ZERO files are written.
    """
    if not filtered_out_path:
        raise ValueError("filter_and_persist_session requires filtered_out_path")

    started = time.perf_counter()
    ir = filter_session_to_ir(input_spec)
    rendered = render_filtered_markdown(ir, render_caps or DEFAULT_RENDER_CAPS)

    scrubbed = scrub_and_verify_pair(
        chat_text=rendered["markdown"],
        diff_text=raw_diff_text,
        chat_label=f"filtered_chat:{ir['session_id']}",
        diff_label=f"code_diff:{ir['session_id']}",
        post_redact_hook=post_redact_hook,
    )

    final_chat = scrubbed.chat_text
    if scrubbed.chat_redactions > 0:
        final_chat = re.sub(r"secrets_redacted=0\b", f"secrets_redacted={scrubbed.chat_redactions}", final_chat, count=1)

    out_chat_str = str(filtered_out_path)
    write_atomic(out_chat_str, final_chat, fsync_dir=False, mode=0o600)

    persisted_diff_path: Optional[str] = None
    if diff_out_path and isinstance(scrubbed.diff_text, str) and scrubbed.diff_text:
        out_diff_str = str(diff_out_path)
        write_atomic(out_diff_str, scrubbed.diff_text, fsync_dir=False, mode=0o600)
        persisted_diff_path = out_diff_str

    filter_ms = max(1, int(round((time.perf_counter() - started) * 1000.0)))
    filtered_bytes = len(final_chat.encode("utf-8"))
    raw_bytes = int(ir.get("raw_bytes") or 0)
    reduction_pct = round(((raw_bytes - filtered_bytes) / raw_bytes) * 100.0, 2) if raw_bytes > 0 else 0.0

    return {
        "ir": ir,
        "filtered_path": out_chat_str,
        "diff_path": persisted_diff_path,
        "filtered_text": final_chat,
        "redacted_diff_text": scrubbed.diff_text,
        "truncated_tail_detected": bool(ir["truncated_tail_detected"]),
        "transcript_format": ir["transcript_format"],
        "compression_stats": {
            "raw_bytes": raw_bytes,
            "filtered_bytes": filtered_bytes,
            "reduction_pct": reduction_pct,
            "filter_ms": filter_ms,
            "thinking_blocks": int(ir["thinking_blocks"]),
            "thinking_bytes": int(rendered["metrics"]["cot_bytes"]),
            "tool_calls": int(ir["tool_calls"]),
            "errors_count": int(ir["errors_count"]),
            "masked_errors_count": int(ir["masked_errors_count"]),
            "collapsed_retry_groups": int(ir["collapsed_retry_groups"]),
            "secrets_redacted_chat": int(scrubbed.chat_redactions),
            "secrets_redacted_diff": int(scrubbed.diff_redactions),
        },
    }


def get_filter_cli_help_text() -> str:
    return "\n".join(
        [
            "Usage: platodoom rsi filter <input_path> --out <filtered.md> [options]",
            "",
            "Zero-LLM, zero-network local deterministic chat & Blackboard filter (FS-011).",
            "",
            "Options:",
            "  --out <path>           Output path for 0600 filtered Markdown trace (required)",
            "  --full <path>          Optional AGY transcript_full.jsonl for lazy CoT hydration",
            "  --blackboard <path>    Optional Sandcastle *-blackboard.json or blackboard.jsonl (repeatable)",
            "  --events <path>        Optional Sandcastle *-events.ndjson (repeatable)",
            "  --diff <path>          Optional raw diff/patch file to scrub jointly with chat",
            "  --diff-out <path>      Output path for 0600 redacted diff (required when --diff is set)",
            "  --session-id <id>      Override session ID label in header",
            "  --format <fmt>         Input format hint (default: auto)",
            "  -h, --help             Show this help message",
        ]
    )


def run_filter_cli(
    argv: Sequence[str],
    *,
    output_fn: Optional[Callable[[str], None]] = None,
    error_fn: Optional[Callable[[str], None]] = None,
) -> int:
    """Standalone CLI entry point for `platodoom rsi filter`.

    Exit codes: 0 = ok, 2 = secret canary breach (never echoing secret value), 1 = argument/I/O error.
    """
    emit_out = output_fn or (lambda s: sys.stdout.write(s + "\n"))
    emit_err = error_fn or (lambda s: sys.stderr.write(s + "\n"))

    parser = argparse.ArgumentParser(
        prog="platodoom rsi filter",
        add_help=False,
        allow_abbrev=False,
    )
    parser.add_argument("input_path", nargs="?")
    parser.add_argument("--out", dest="out")
    parser.add_argument("--full", dest="full")
    parser.add_argument("--blackboard", action="append", default=[])
    parser.add_argument("--events", action="append", default=[])
    parser.add_argument("--diff", dest="diff")
    parser.add_argument("--diff-out", dest="diff_out")
    parser.add_argument("--session-id", dest="session_id")
    parser.add_argument("--format", dest="format_hint", default="auto")
    parser.add_argument("-h", "--help", action="store_true", default=False)

    try:
        ns = parser.parse_args(list(argv))
    except SystemExit:
        emit_err(f"[rsi filter] Invalid arguments.\n\n{get_filter_cli_help_text()}")
        return 1

    if ns.help:
        emit_out(get_filter_cli_help_text())
        return 0

    if not ns.input_path or not ns.out:
        emit_err(
            f"[rsi filter] Missing required <input_path> and/or --out <filtered.md>.\n\n{get_filter_cli_help_text()}"
        )
        return 1

    if ns.diff and not ns.diff_out:
        emit_err("[rsi filter] --diff-out is required when --diff is provided.")
        return 1

    input_path = Path(ns.input_path).expanduser().resolve()
    out_path = Path(ns.out).expanduser().resolve()
    diff_out_path = Path(ns.diff_out).expanduser().resolve() if ns.diff_out else None

    try:
        raw_diff_text = (
            Path(ns.diff).expanduser().resolve().read_text(encoding="utf-8", errors="replace")
            if ns.diff
            else None
        )
        res = filter_and_persist_session(
            {
                "session_id": ns.session_id or input_path.name,
                "primary_path": str(input_path),
                "full_path": str(Path(ns.full).expanduser().resolve()) if ns.full else None,
                "blackboard_paths": [str(Path(p).expanduser().resolve()) for p in ns.blackboard],
                "events_paths": [str(Path(p).expanduser().resolve()) for p in ns.events],
                "format_hint": ns.format_hint or "auto",
            },
            filtered_out_path=out_path,
            raw_diff_text=raw_diff_text,
            diff_out_path=diff_out_path,
        )
        summary = {
            "ok": True,
            "filtered_path": res["filtered_path"],
            "diff_path": res["diff_path"],
            "transcript_format": res["transcript_format"],
            "truncated_tail_detected": res["truncated_tail_detected"],
            "compression_stats": res["compression_stats"],
        }
        emit_out(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0
    except SecretRedactionError as exc:
        emit_err(f"[rsi filter] ABORT: {exc}")
        return 2
    except Exception as exc:
        emit_err(f"[rsi filter] Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(run_filter_cli(sys.argv[1:]))
