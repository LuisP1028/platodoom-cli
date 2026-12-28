"""Atomic I/O (`sort_keys=False` + `fsync` + `os.replace`), O(1) streaming, YAML frontmatter,
timestamps, and thread-safe logging for `platodoom rsi`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional, Set, TextIO, Tuple, Union

_DIR_CACHE_LOCK = threading.Lock()
_ENSURED_DIRS: Set[Path] = set()

_PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")
_SHELL_INJECTION_RE = re.compile(r"!`[^`\r\n]+`")
_COMPLETE_PROMISE_RE = re.compile(r"<promise>COMPLETE</promise>")
_DURATION_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(ms|s|m|h)?$", re.IGNORECASE)
_YAML_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$")
_ISO_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SQLITE_SPACE_TS_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})(?:\.\d+)?(?:\+00:00|Z)?$"
)


def ensure_dir_cached(dir_path: Union[Path, str]) -> Path:
    """Creates `dir_path` (with parents) and verifies physical disk existence on every cache hit."""
    target = Path(dir_path)
    with _DIR_CACHE_LOCK:
        cached = target in _ENSURED_DIRS
    if cached:
        if target.is_dir():
            return target
        with _DIR_CACHE_LOCK:
            _ENSURED_DIRS.discard(target)
    target.mkdir(parents=True, exist_ok=True)
    if not target.is_dir():
        raise NotADirectoryError(f"Expected directory at {target}, found non-directory")
    with _DIR_CACHE_LOCK:
        _ENSURED_DIRS.add(target)
    return target


def clear_dir_cache() -> None:
    """Clears the ensured-directory cache (useful in tests after deleting temp directories)."""
    with _DIR_CACHE_LOCK:
        _ENSURED_DIRS.clear()


def _fsync_parent_dir_best_effort(dir_path: Path) -> None:
    """Best-effort fsync on the parent directory fd after atomic rename."""
    try:
        dir_fd = os.open(str(dir_path), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dir_fd)
    except OSError:
        # Some filesystems / sandboxed mounts disallow directory fsync (EINVAL/EBADF).
        pass
    finally:
        try:
            os.close(dir_fd)
        except OSError:
            pass


def write_atomic(
    target_path: Union[Path, str],
    content: str,
    *,
    fsync_dir: bool = False,
    mode: Optional[int] = None,
) -> Path:
    """Atomically writes text content via same-filesystem `.tmp-<pid>-<uuid4>`, optional `fchmod(mode)`, `os.fsync`, and `os.replace`."""
    target = Path(target_path)
    parent = target.parent
    ensure_dir_cached(parent)
    tmp_path = parent / f".tmp-{os.getpid()}-{uuid.uuid4()}"
    try:
        try:
            fh = open(tmp_path, "w", encoding="utf-8", newline="\n")
        except FileNotFoundError:
            if not parent.is_dir():
                ensure_dir_cached(parent)
                fh = open(tmp_path, "w", encoding="utf-8", newline="\n")
            else:
                raise
        with fh:
            if mode is not None:
                try:
                    os.fchmod(fh.fileno(), int(mode))
                except (AttributeError, OSError):
                    os.chmod(tmp_path, int(mode))
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            try:
                os.chmod(tmp_path, int(mode))
            except OSError:
                pass
        os.replace(tmp_path, target)
        if fsync_dir:
            _fsync_parent_dir_best_effort(parent)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return target


def write_atomic_json(
    target_path: Union[Path, str],
    data: Any,
    *,
    fsync_dir: bool = True,
    mode: Optional[int] = None,
) -> Path:
    """Atomically writes pretty JSON preserving insertion key order (`sort_keys=False`) for `myCastle` byte parity."""
    serialized = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    return write_atomic(target_path, serialized, fsync_dir=fsync_dir, mode=mode)


def read_json_safe(file_path: Union[Path, str]) -> Optional[Any]:
    """Reads and parses JSON, returning `None` if missing and raising `ValueError` on malformed JSON."""
    target = Path(file_path)
    try:
        raw = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {target}: {exc}") from exc


def file_exists(file_path: Optional[Union[Path, str]]) -> bool:
    """Returns True if `file_path` is a non-empty path that exists on disk."""
    if file_path is None:
        return False
    if isinstance(file_path, str) and not file_path:
        return False
    try:
        return Path(file_path).exists()
    except OSError:
        return False


def stream_lines(file_path: Union[Path, str]) -> Iterator[Tuple[int, str]]:
    """Streams `(1_based_line_no, line_without_trailing_newline)` in O(1) memory with 64 KiB buffering."""
    with open(
        file_path,
        "r",
        encoding="utf-8",
        errors="replace",
        buffering=64 * 1024,
        newline=None,
    ) as fh:
        for line_no, line in enumerate(fh, start=1):
            yield line_no, line.rstrip("\n")


def _unquote_yaml_scalar(raw: str) -> str:
    trimmed = raw.strip()
    if len(trimmed) >= 2 and (
        (trimmed.startswith('"') and trimmed.endswith('"'))
        or (trimmed.startswith("'") and trimmed.endswith("'"))
    ):
        inner = trimmed[1:-1]
        if trimmed.startswith('"'):
            return inner.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")
        return inner.replace("''", "'")
    return trimmed


def parse_frontmatter(markdown: str) -> Dict[str, Any]:
    """Parses YAML frontmatter identically to `myCastle/rsi/fs-utils.mjs`, supporting multiline scalars."""
    if not isinstance(markdown, str) or not markdown:
        return {"valid": False, "fields": {}, "body": "", "error": "Empty markdown content"}

    normalized = markdown[1:] if markdown.startswith("\ufeff") else markdown
    lines = normalized.splitlines()
    if not lines or lines[0].strip() != "---":
        return {
            "valid": False,
            "fields": {},
            "body": normalized,
            "error": "Missing opening YAML frontmatter delimiter '---' on line 1",
        }

    close_idx = -1
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            close_idx = idx
            break
    if close_idx == -1:
        return {
            "valid": False,
            "fields": {},
            "body": normalized,
            "error": "Missing closing YAML frontmatter delimiter '---'",
        }

    fm_lines = lines[1:close_idx]
    body = "\n".join(lines[close_idx + 1 :])
    fields: Dict[str, str] = {}
    i = 0

    while i < len(fm_lines):
        line = fm_lines[i]
        trimmed = line.strip()
        if trimmed == "" or trimmed.startswith("#"):
            i += 1
            continue
        key_match = _YAML_KEY_RE.match(line)
        if not key_match:
            return {
                "valid": False,
                "fields": fields,
                "body": body,
                "error": f"Malformed YAML frontmatter line: '{line}'",
            }
        key = key_match.group(1)
        rest = key_match.group(2).strip()

        if rest in ("|", ">", "|-", ">-", ""):
            block_parts = []
            i += 1
            while i < len(fm_lines):
                next_line = fm_lines[i]
                if next_line.strip() == "":
                    block_parts.append("")
                    i += 1
                    continue
                if next_line[0] in (" ", "\t"):
                    block_parts.append(next_line.strip())
                    i += 1
                    continue
                break
            joiner = "\n" if rest.startswith("|") else " "
            fields[key] = joiner.join(block_parts).strip()
        else:
            cont_parts = [_unquote_yaml_scalar(rest)]
            i += 1
            while i < len(fm_lines) and fm_lines[i] and fm_lines[i][0] in (" ", "\t") and fm_lines[i].strip():
                cont_parts.append(fm_lines[i].strip())
                i += 1
            fields[key] = " ".join(cont_parts).strip()

    return {
        "valid": True,
        "fields": fields,
        "body": body,
        "error": None,
    }


def extract_sandcastle_plumbing_tokens(markdown: str) -> Dict[str, Any]:
    """Detects `{{PLACEHOLDER}}`, ``!`cmd` ``, and `<promise>COMPLETE</promise>` tokens."""
    placeholders: Set[str] = set()
    shell_injections: Set[str] = set()
    complete_promise_count = 0

    if isinstance(markdown, str) and markdown:
        placeholders.update(_PLACEHOLDER_RE.findall(markdown))
        shell_injections.update(_SHELL_INJECTION_RE.findall(markdown))
        complete_promise_count = len(_COMPLETE_PROMISE_RE.findall(markdown))

    return {
        "placeholders": placeholders,
        "shell_injections": shell_injections,
        "complete_promise_count": complete_promise_count,
        "has_complete_promise": complete_promise_count > 0,
    }


def parse_duration_sec(
    raw: Optional[Union[str, int, float]],
    fallback_sec: Optional[float] = None,
    *,
    allow_zero: bool = False,
) -> Optional[float]:
    """Parses a positive duration (`ms`, `s`, `m`, `h`, or bare seconds) into seconds.

    When `allow_zero=True`, inputs `0`, `'0'`, `'0s'`, `'0ms'`, `'none'`, `'off'`, or
    `'disabled'` cleanly return `None` (timeout disabled — never `0.0` which could cause
    an instant `t = 0 s` abort).
    """
    if raw is None or raw == "":
        return fallback_sec
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = float(raw)
        if val > 0:
            return val
        if allow_zero and val == 0:
            return None
        raise ValueError(f"Duration must be positive: {raw!r}")

    text = str(raw).strip()
    if not text:
        return fallback_sec
    if allow_zero and text.lower() in ("0", "0s", "0ms", "0m", "0h", "none", "off", "disabled", "false", "unlimited"):
        return None
    match = _DURATION_RE.match(text)
    if not match:
        raise ValueError(
            f"Invalid duration '{text}' (expected e.g. '180s', '45m', '90m', '2h', or positive seconds)"
        )
    val = float(match.group(1))
    if val <= 0:
        if allow_zero and val == 0:
            return None
        raise ValueError(f"Duration must be positive: '{text}'")
    unit = (match.group(2) or "s").lower()
    if unit == "ms":
        return val / 1000.0
    if unit == "s":
        return val
    if unit == "m":
        return val * 60.0
    if unit == "h":
        return val * 3600.0
    return fallback_sec


def normalize_sqlite_timestamp(since_input: str) -> str:
    """Normalizes a date or ISO timestamp into UTC `'YYYY-MM-DD HH:MM:SS'` for SQLite queries."""
    if not isinstance(since_input, str) or not since_input.strip():
        raise ValueError("Empty --since timestamp input")
    raw = since_input.strip()
    if _ISO_DATE_ONLY_RE.match(raw):
        try:
            datetime.strptime(raw, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"Invalid date '{raw}'") from exc
        return f"{raw} 00:00:00"

    space_match = _SQLITE_SPACE_TS_RE.match(raw)
    if space_match:
        return f"{space_match.group(1)} {space_match.group(2)}"

    iso_candidate = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        dt = datetime.fromisoformat(iso_candidate)
    except ValueError as exc:
        raise ValueError(f"Invalid timestamp '{raw}'") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def to_sqlite_utc_now(dt: Optional[datetime] = None) -> str:
    """Formats a UTC datetime as `'YYYY-MM-DD HH:MM:SS.mmm+00:00'`."""
    cur = dt or datetime.now(timezone.utc)
    if cur.tzinfo is None:
        cur = cur.replace(tzinfo=timezone.utc)
    else:
        cur = cur.astimezone(timezone.utc)
    ms = cur.microsecond // 1000
    return f"{cur.strftime('%Y-%m-%d %H:%M:%S')}.{ms:03d}+00:00"


def generate_run_id(dt: Optional[datetime] = None) -> str:
    """Generates a run ID formatted as `'YYYYMMDDTHHMMSS-mmm-<4hex>'`."""
    cur = dt or datetime.now(timezone.utc)
    if cur.tzinfo is None:
        cur = cur.replace(tzinfo=timezone.utc)
    else:
        cur = cur.astimezone(timezone.utc)
    ms = cur.microsecond // 1000
    rand_hex = os.urandom(2).hex()
    return f"{cur.strftime('%Y%m%dT%H%M%S')}-{ms:03d}-{rand_hex}"


class RunLogger:
    """Thread-safe buffered pipeline logger writing to stdout/stderr and an optional run log file."""

    def __init__(self, log_path: Optional[Union[Path, str]], quiet: bool = False) -> None:
        self.log_path: Optional[Path] = Path(log_path) if log_path else None
        self.quiet = bool(quiet)
        self._lock = threading.Lock()
        self._stream: Optional[TextIO] = None
        self._closed = False

    def _ensure_stream(self) -> Optional[TextIO]:
        if self.log_path is None or self._closed:
            return None
        if self._stream is None:
            ensure_dir_cached(self.log_path.parent)
            self._stream = open(self.log_path, "a", encoding="utf-8", buffering=8192)
        return self._stream

    def _emit(self, level: str, msg: str) -> None:
        now = datetime.now(timezone.utc)
        ts = f"{now.strftime('%Y-%m-%dT%H:%M:%S')}.{now.microsecond // 1000:03d}Z"
        line = f"[{ts}] [{level}] {msg}"
        with self._lock:
            if not self.quiet:
                dest = sys.stderr if level in ("ERROR", "WARN") else sys.stdout
                try:
                    dest.write(line + "\n")
                    dest.flush()
                except OSError:
                    pass
            try:
                stream = self._ensure_stream()
                if stream is not None:
                    stream.write(line + "\n")
            except OSError:
                # Secondary log file failures must not abort the main pipeline.
                pass

    def info(self, msg: str) -> None:
        self._emit("INFO", str(msg))

    def warn(self, msg: str) -> None:
        self._emit("WARN", str(msg))

    def error(self, msg: str) -> None:
        self._emit("ERROR", str(msg))

    def flush(self) -> None:
        with self._lock:
            if self._stream is not None and not self._closed:
                try:
                    self._stream.flush()
                except OSError:
                    pass

    def close(self) -> None:
        with self._lock:
            self._closed = True
            if self._stream is not None:
                try:
                    self._stream.flush()
                    self._stream.close()
                except OSError:
                    pass
                finally:
                    self._stream = None


def create_run_logger(
    log_path: Optional[Union[Path, str]],
    quiet: bool = False,
) -> RunLogger:
    """Creates a `RunLogger` bound to `log_path`."""
    return RunLogger(log_path=log_path, quiet=quiet)
