"""
Pure-Stdlib POSIX Interactive Terminal UI Widgets for platodoom (FS-024 Issues #3, #4, #8).

Zero third-party dependencies (immune to macOS Apple libedit quirks):
- `RawTerminalGuard` & `read_key_event`: UTF-8 safe decoding, all macOS/Linux Alt/Option+Arrow
  sequences, bracketed paste (`\x1b[200~...\x1b[201~`), Ctrl+O (`0x0F`), unconditional termios
  and cursor/paste-mode restoration on exit, Ctrl+C, EOF, SIGTERM/SIGHUP, and exceptions.
- `InteractiveLineEditor`: ANSI-aware prompt width & multi-line wrapping redraw, word navigation,
  command history with live draft preservation, bracketed paste, and idle `Ctrl+O` callback.
- `CoTDisplayController`: Thread-safe (`RLock`) display-only Chain-of-Thought expand/collapse
  controller supporting mid-stream and idle-prompt `Ctrl+O` toggles while preserving 100% verbatim
  reasoning buffers.
- `run_interactive_resume_picker`: Strict <=10-row arrow-key scrollable `/resume` viewport widget
  with single-line display-width truncation, active highlight, and clean frame teardown.
"""

from __future__ import annotations

import os
import re
import select
import shutil
import signal
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, TextIO, Tuple

try:
    import termios  # type: ignore[import-not-found]
    import tty  # type: ignore[import-not-found]
except Exception:  # pragma: no cover - non-POSIX fallback
    termios = None  # type: ignore[assignment]
    tty = None  # type: ignore[assignment]


ANSI_ESCAPE_RE = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])"
)

BOX_TOP_LEFT = "╭"
BOX_BOTTOM_LEFT = "╰"
BOX_HORIZONTAL = "─"

_DIM = "\033[2m"
_BOLD = "\033[1m"
_CYAN = "\033[36m"
_REVERSE = "\033[1;7m"
_RESET = "\033[0m"


@dataclass(frozen=True)
class KeyEvent:
    kind: str
    text: str = ""
    raw: bytes = b""


class EscapeCancelError(Exception):
    """Raised when the user presses Esc inside a prompt configured with cancel_on_esc=True."""


def is_interactive_tty(fd: Optional[int] = None, *, check_stdout: bool = True) -> bool:
    """Returns True iff POSIX termios/tty are available and stdin (and optionally stdout) are TTYs."""
    if termios is None or tty is None:
        return False
    try:
        target_fd = fd if fd is not None else sys.stdin.fileno()
        if not os.isatty(target_fd):
            return False
    except Exception:
        return False
    if check_stdout:
        try:
            if not sys.stdout.isatty():
                return False
        except Exception:
            return False
    return True


def char_display_width(ch: str) -> int:
    """Returns terminal display cell width (0 for combining/control, 2 for wide/emoji, 1 otherwise)."""
    if not ch:
        return 0
    cp = ord(ch)
    if cp < 32 or (0x7F <= cp < 0xA0):
        return 0
    if (0xFE00 <= cp <= 0xFE0F) or (0xE0100 <= cp <= 0xE01EF):
        return 0
    cat = unicodedata.category(ch)
    if cat in ("Mn", "Me", "Cf"):
        return 0
    eaw = unicodedata.east_asian_width(ch)
    if eaw in ("W", "F"):
        return 2
    if (0x1F300 <= cp <= 0x1FAFF) or (0x2600 <= cp <= 0x27BF):
        return 2
    return 1


def text_display_width(text: str) -> int:
    """Strips ANSI escape sequences and sums terminal cell widths across codepoints."""
    if not text:
        return 0
    plain = ANSI_ESCAPE_RE.sub("", text)
    return sum(char_display_width(ch) for ch in plain)


def truncate_to_display_width(text: str, max_width: int, ellipsis: str = "...") -> str:
    """Width-accurate, single-line, UTF-8-safe truncation never exceeding `max_width` display cells."""
    if max_width <= 0:
        return ""
    cleaned = re.sub(r"[\r\n\t]+", " ", ANSI_ESCAPE_RE.sub("", str(text or "")))
    if text_display_width(cleaned) <= max_width:
        return cleaned
    ell_w = text_display_width(ellipsis)
    if max_width <= ell_w:
        out: List[str] = []
        used = 0
        for ch in ellipsis:
            w = char_display_width(ch)
            if used + w > max_width:
                break
            out.append(ch)
            used += w
        return "".join(out)
    budget = max_width - ell_w
    out_chars: List[str] = []
    used = 0
    for ch in cleaned:
        w = char_display_width(ch)
        if used + w > budget:
            break
        out_chars.append(ch)
        used += w
    return "".join(out_chars).rstrip() + ellipsis


def _safe_write(stream: TextIO, data: str) -> None:
    try:
        stream.write(data)
        stream.flush()
    except Exception:
        pass


class RawTerminalGuard:
    """Context manager putting `fd` into non-canonical no-echo POSIX mode with unconditional cleanup."""

    def __init__(
        self,
        fd: int,
        *,
        enable_bracketed_paste: bool = False,
        hide_cursor: bool = False,
        stream: Optional[TextIO] = None,
    ) -> None:
        self.fd = int(fd)
        self.enable_bracketed_paste = bool(enable_bracketed_paste)
        self.hide_cursor = bool(hide_cursor)
        self.stream: TextIO = stream if stream is not None else sys.stdout
        self._orig_termios: Any = None
        self._restored: bool = False
        self._prev_sigterm: Any = None
        self._prev_sighup: Any = None
        self._signals_installed: bool = False

    def _restore_now(self) -> None:
        if self._restored:
            return
        self._restored = True
        if self.enable_bracketed_paste:
            _safe_write(self.stream, "\033[?2004l")
        if self.hide_cursor:
            _safe_write(self.stream, "\033[?25h")
        if self._orig_termios is not None and termios is not None:
            try:
                termios.tcsetattr(self.fd, termios.TCSADRAIN, self._orig_termios)
            except Exception:
                try:
                    termios.tcsetattr(self.fd, termios.TCSANOW, self._orig_termios)
                except Exception:
                    pass

    def _restore_signals(self) -> None:
        if not self._signals_installed:
            return
        self._signals_installed = False
        try:
            if self._prev_sigterm is not None:
                signal.signal(signal.SIGTERM, self._prev_sigterm)
        except Exception:
            pass
        try:
            if hasattr(signal, "SIGHUP") and self._prev_sighup is not None:
                signal.signal(signal.SIGHUP, self._prev_sighup)
        except Exception:
            pass

    def __enter__(self) -> "RawTerminalGuard":
        self._restored = False
        if termios is not None:
            self._orig_termios = termios.tcgetattr(self.fd)
            new_attrs = list(self._orig_termios)
            # Disable XON/XOFF flow control so Ctrl+S/Q never freeze input; preserve OPOST for \n -> \r\n.
            new_attrs[0] = new_attrs[0] & ~(termios.IXON | termios.IXOFF)
            # Disable canonical line buffering, echo, extended input (macOS VDISCARD on Ctrl+O), and ISIG (so Ctrl+C arrives as 0x03).
            new_attrs[3] = new_attrs[3] & ~(
                termios.ICANON | termios.ECHO | termios.IEXTEN | termios.ISIG | getattr(termios, "FLUSHO", 0)
            )
            cc = list(new_attrs[6])
            if hasattr(termios, "VDISCARD") and termios.VDISCARD < len(cc):
                cc[termios.VDISCARD] = b"\x00"
            if hasattr(termios, "VLNEXT") and termios.VLNEXT < len(cc):
                cc[termios.VLNEXT] = b"\x00"
            cc[termios.VMIN] = 1
            cc[termios.VTIME] = 0
            new_attrs[6] = cc
            termios.tcsetattr(self.fd, termios.TCSADRAIN, new_attrs)

        if threading.current_thread() is threading.main_thread():
            try:
                self._prev_sigterm = signal.getsignal(signal.SIGTERM)
                self._prev_sighup = (
                    signal.getsignal(signal.SIGHUP) if hasattr(signal, "SIGHUP") else None
                )

                def _term_handler(signum: int, _frame: Any) -> None:
                    self._restore_now()
                    self._restore_signals()
                    raise SystemExit(128 + signum)

                signal.signal(signal.SIGTERM, _term_handler)
                if hasattr(signal, "SIGHUP"):
                    signal.signal(signal.SIGHUP, _term_handler)
                self._signals_installed = True
            except Exception:
                self._signals_installed = False

        if self.enable_bracketed_paste:
            _safe_write(self.stream, "\033[?2004h")
        if self.hide_cursor:
            _safe_write(self.stream, "\033[?25l")
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self._restore_now()
        self._restore_signals()


def _read_byte_timeout(fd: int, timeout_sec: Optional[float]) -> bytes:
    """Reads 1 byte from `fd`; when `timeout_sec` is not None, waits up to `timeout_sec` via select()."""
    if timeout_sec is not None:
        try:
            r, _, _ = select.select([fd], [], [], max(0.0, float(timeout_sec)))
        except (OSError, ValueError):
            return b""
        if not r:
            return b""
    try:
        return os.read(fd, 1)
    except OSError:
        return b""


def _read_bracketed_paste(fd: int, max_bytes: int = 512 * 1024) -> KeyEvent:
    """Reads a bracketed paste payload until `\x1b[201~` (with safety cap and idle timeout)."""
    end_marker = b"\x1b[201~"
    buf = bytearray()
    while len(buf) < max_bytes:
        ch = _read_byte_timeout(fd, 0.25)
        if not ch:
            break
        buf.extend(ch)
        if buf.endswith(end_marker):
            del buf[-len(end_marker) :]
            break
    raw = b"\x1b[200~" + bytes(buf) + end_marker
    text = bytes(buf).decode("utf-8", errors="replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return KeyEvent("paste", text=text, raw=raw)


def read_key_event(fd: int, *, disambig_sec: float = 0.035) -> KeyEvent:
    """Reads and decodes a single logical key, UTF-8 character, escape sequence, or bracketed paste."""
    b0 = _read_byte_timeout(fd, None)
    if not b0:
        return KeyEvent("eof")

    code = b0[0]
    if b0 in (b"\r", b"\n"):
        return KeyEvent("enter", raw=b0)
    if b0 in (b"\x7f", b"\x08"):
        return KeyEvent("backspace", raw=b0)
    if b0 == b"\x01":
        return KeyEvent("home", raw=b0)
    if b0 == b"\x05":
        return KeyEvent("end", raw=b0)
    if b0 == b"\x02":
        return KeyEvent("left", raw=b0)
    if b0 == b"\x06":
        return KeyEvent("right", raw=b0)
    if b0 == b"\x10":
        return KeyEvent("up", raw=b0)
    if b0 == b"\x0e":
        return KeyEvent("down", raw=b0)
    if b0 == b"\x03":
        return KeyEvent("ctrl_c", raw=b0)
    if b0 == b"\x04":
        return KeyEvent("ctrl_d", raw=b0)
    if b0 == b"\x0f":
        return KeyEvent("ctrl_o", raw=b0)
    if b0 == b"\x16":
        return KeyEvent("ctrl_v", raw=b0)
    if b0 == b"\x09":
        return KeyEvent("tab", raw=b0)
    if b0 == b"\x17":
        return KeyEvent("delete_word_left", raw=b0)
    if b0 == b"\x15":
        return KeyEvent("kill_to_start", raw=b0)
    if b0 == b"\x0b":
        return KeyEvent("kill_to_end", raw=b0)

    if b0 == b"\x1b":
        b1 = _read_byte_timeout(fd, disambig_sec)
        if not b1:
            return KeyEvent("esc", raw=b0)
        if b1 in (b"b", b"B"):
            return KeyEvent("word_left", raw=b0 + b1)
        if b1 in (b"f", b"F"):
            return KeyEvent("word_right", raw=b0 + b1)
        if b1 in (b"d", b"D"):
            return KeyEvent("delete_word_right", raw=b0 + b1)
        if b1 in (b"\x7f", b"\x08"):
            return KeyEvent("delete_word_left", raw=b0 + b1)

        if b1 == b"\x1b":
            # Double-ESC prefix (e.g. \x1b\x1b[D / \x1b\x1b[C on macOS/rxvt)
            b2 = _read_byte_timeout(fd, 0.02)
            if not b2:
                return KeyEvent("esc", raw=b0 + b1)
            if b2 == b"[":
                seq = bytearray()
                for _ in range(32):
                    nb = _read_byte_timeout(fd, 0.02)
                    if not nb:
                        break
                    seq.extend(nb)
                    if 0x40 <= nb[0] <= 0x7E:
                        break
                raw = b0 + b1 + b2 + bytes(seq)
                s_bytes = bytes(seq)
                if s_bytes == b"D":
                    return KeyEvent("word_left", raw=raw)
                if s_bytes == b"C":
                    return KeyEvent("word_right", raw=raw)
                if s_bytes == b"A":
                    return KeyEvent("up", raw=raw)
                if s_bytes == b"B":
                    return KeyEvent("down", raw=raw)
                return KeyEvent("noop", raw=raw)
            return KeyEvent("noop", raw=b0 + b1 + b2)

        if b1 == b"O":
            b2 = _read_byte_timeout(fd, 0.02)
            raw = b0 + b1 + b2
            ss3_map = {
                b"D": "left",
                b"C": "right",
                b"A": "up",
                b"B": "down",
                b"H": "home",
                b"F": "end",
            }
            return KeyEvent(ss3_map.get(b2, "noop"), raw=raw)

        if b1 == b"[":
            seq = bytearray()
            for _ in range(64):
                nb = _read_byte_timeout(fd, 0.02)
                if not nb:
                    break
                seq.extend(nb)
                if 0x40 <= nb[0] <= 0x7E:
                    break
            s_bytes = bytes(seq)
            raw = b0 + b1 + s_bytes
            if s_bytes == b"200~":
                return _read_bracketed_paste(fd)
            csi_map = {
                b"D": "left",
                b"C": "right",
                b"A": "up",
                b"B": "down",
                b"H": "home",
                b"1~": "home",
                b"7~": "home",
                b"F": "end",
                b"4~": "end",
                b"8~": "end",
                b"3~": "delete",
                b"5~": "page_up",
                b"6~": "page_down",
                # All macOS/Linux Alt/Option/Meta/Ctrl + Left/Right encodings
                b"1;3D": "word_left",
                b"1;9D": "word_left",
                b"3D": "word_left",
                b"5D": "word_left",
                b"1;5D": "word_left",
                b"1;3C": "word_right",
                b"1;9C": "word_right",
                b"3C": "word_right",
                b"5C": "word_right",
                b"1;5C": "word_right",
                # Word delete variants
                b"3;3~": "delete_word_right",
                b"3;5~": "delete_word_right",
                b"3;9~": "delete_word_right",
            }
            return KeyEvent(csi_map.get(s_bytes, "noop"), raw=raw)

        if b1 == b"]":
            # Drain OSC sequence until BEL or ST
            osc = bytearray()
            prev = b""
            for _ in range(512):
                nb = _read_byte_timeout(fd, 0.015)
                if not nb:
                    break
                osc.extend(nb)
                if nb == b"\x07" or (prev == b"\x1b" and nb == b"\\"):
                    break
                prev = nb
            return KeyEvent("noop", raw=b0 + b1 + bytes(osc))

        return KeyEvent("noop", raw=b0 + b1)

    if code < 0x20:
        return KeyEvent("noop", raw=b0)

    if code < 0x7F:
        return KeyEvent("char", text=b0.decode("ascii"), raw=b0)

    # Multi-byte UTF-8 sequence
    if (code & 0xE0) == 0xC0:
        expected = 2
    elif (code & 0xF0) == 0xE0:
        expected = 3
    elif (code & 0xF8) == 0xF0:
        expected = 4
    else:
        return KeyEvent("noop", raw=b0)

    utf8_buf = bytearray(b0)
    for _ in range(expected - 1):
        nb = _read_byte_timeout(fd, 0.02)
        if not nb:
            break
        utf8_buf.extend(nb)
    try:
        ch_str = bytes(utf8_buf).decode("utf-8")
    except UnicodeDecodeError:
        ch_str = bytes(utf8_buf).decode("utf-8", errors="replace")
    return KeyEvent("char", text=ch_str, raw=bytes(utf8_buf))


def _is_word_char(ch: str) -> bool:
    return bool(ch) and (ch.isalnum() or ch == "_")


def _prev_word_boundary(buf: str, cursor: int) -> int:
    pos = max(0, min(cursor, len(buf)))
    while pos > 0 and not _is_word_char(buf[pos - 1]):
        pos -= 1
    while pos > 0 and _is_word_char(buf[pos - 1]):
        pos -= 1
    return pos


def _next_word_boundary(buf: str, cursor: int) -> int:
    n = len(buf)
    pos = max(0, min(cursor, n))
    while pos < n and not _is_word_char(buf[pos]):
        pos += 1
    while pos < n and _is_word_char(buf[pos]):
        pos += 1
    return pos


def _visual_cursor_pos(prompt_width: int, text: str, index: int, cols: int) -> Tuple[int, int]:
    """Computes exact terminal (row, col) using VT100/xterm deferred-wrap cell semantics."""
    c = max(1, int(cols))
    row = prompt_width // c
    col = prompt_width % c
    limit = max(0, min(index, len(text)))
    for ch in text[:limit]:
        if ch == "\n":
            row += 1
            col = 0
            continue
        w = char_display_width(ch)
        if w == 0:
            continue
        if col == c:
            row += 1
            col = 0
        if col + w > c:
            row += 1
            col = w
        else:
            col += w
    return row, col


class InteractiveLineEditor:
    """ANSI-aware, UTF-8-safe POSIX line editor with word navigation, wrapping, paste, history & Ctrl+O."""

    def __init__(
        self,
        fd: Optional[int] = None,
        stream: Optional[TextIO] = None,
        max_history: int = 500,
    ) -> None:
        self._fd_override = fd
        self.stream: TextIO = stream if stream is not None else sys.stdout
        self.max_history = max(1, int(max_history))
        self.history: List[str] = []
        self._prev_cursor_row: int = 0

    def _get_cols(self) -> int:
        try:
            return max(20, int(shutil.get_terminal_size(fallback=(80, 24)).columns))
        except Exception:
            return 80

    def _clear_rendered_block(self) -> None:
        parts: List[str] = []
        if self._prev_cursor_row > 0:
            parts.append(f"\033[{self._prev_cursor_row}A")
        parts.append("\r\033[J")
        _safe_write(self.stream, "".join(parts))
        self._prev_cursor_row = 0

    def _render(
        self,
        prompt: str,
        prompt_tail_width: int,
        buf: str,
        cursor: int,
        header_lines: Optional[Sequence[str]] = None,
    ) -> None:
        cols = self._get_cols()
        parts: List[str] = []
        if self._prev_cursor_row > 0:
            parts.append(f"\033[{self._prev_cursor_row}A")
        parts.append("\r\033[J")

        header_rows = 0
        if header_lines:
            for hl in header_lines:
                hl_str = str(hl)
                parts.append(hl_str)
                parts.append("\n")
                h_end_row, h_end_col = _visual_cursor_pos(0, hl_str, len(hl_str), cols)
                if h_end_col == cols and hl_str:
                    header_rows += h_end_row + 1
                else:
                    header_rows += h_end_row + 1

        parts.append(prompt)
        parts.append(buf)

        end_row, end_col = _visual_cursor_pos(prompt_tail_width, buf, len(buf), cols)
        cur_row, cur_col = _visual_cursor_pos(prompt_tail_width, buf, cursor, cols)

        # If text ended exactly on the right margin, force wrap so cursor coordinates stay unambiguous
        if end_col == cols and (prompt_tail_width > 0 or buf):
            parts.append(" \b")
            end_row += 1
            end_col = 0
            if cursor == len(buf):
                cur_row = end_row
                cur_col = 0

        if cur_col == cols:
            cur_row += 1
            cur_col = 0

        up_rows = end_row - cur_row
        if up_rows > 0:
            parts.append(f"\033[{up_rows}A")
        parts.append("\r")
        if cur_col > 0:
            parts.append(f"\033[{cur_col}C")

        _safe_write(self.stream, "".join(parts))
        self._prev_cursor_row = header_rows + cur_row

    def readline(
        self,
        prompt: str = "",
        *,
        on_ctrl_o: Optional[Callable[[], None]] = None,
        on_ctrl_v: Optional[Callable[[], Optional[Mapping[str, Any]]]] = None,
        on_paste: Optional[Callable[[str], Optional[Mapping[str, Any]]]] = None,
        on_tab: Optional[Callable[[str, int], Optional[Mapping[str, Any]]]] = None,
        get_header_lines: Optional[Callable[[], Sequence[str]]] = None,
        save_history: bool = True,
        cancel_on_esc: bool = False,
        wakeup_fd: Optional[int] = None,
        on_wakeup: Optional[Callable[[], Optional[str]]] = None,
    ) -> str:
        eff_fd = self._fd_override if self._fd_override is not None else sys.stdin.fileno()
        prompt_tail = prompt.split("\n")[-1] if "\n" in prompt else prompt
        prompt_tail_width = text_display_width(prompt_tail)

        def _current_headers() -> Sequence[str]:
            if get_header_lines is None:
                return ()
            try:
                res = get_header_lines()
                return list(res) if res else ()
            except Exception:
                return ()

        def _emit_notice_and_redraw(notice_text: Optional[str]) -> None:
            if notice_text:
                self._clear_rendered_block()
                _safe_write(self.stream, str(notice_text).rstrip("\n") + "\n")
                self._prev_cursor_row = 0
            self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())

        buf = ""
        cursor = 0
        hist_idx = len(self.history)
        saved_draft = ""
        self._prev_cursor_row = 0

        with RawTerminalGuard(eff_fd, enable_bracketed_paste=True, hide_cursor=False, stream=self.stream):
            self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
            while True:
                if wakeup_fd is not None:
                    while True:
                        try:
                            r_ready, _, _ = select.select([eff_fd, wakeup_fd], [], [], None)
                        except InterruptedError:
                            continue
                        except (OSError, ValueError):
                            break
                        if wakeup_fd in r_ready:
                            try:
                                os.read(wakeup_fd, 64)
                            except OSError:
                                pass
                            if on_wakeup is not None:
                                try:
                                    w_val = on_wakeup()
                                except Exception:
                                    w_val = None
                                if w_val:
                                    self._clear_rendered_block()
                                    self._prev_cursor_row = 0
                                    return str(w_val)
                            if eff_fd in r_ready:
                                break
                            continue
                        if eff_fd in r_ready:
                            break
                ev = read_key_event(eff_fd)
                kind = ev.kind

                if kind == "enter":
                    # Move cursor to the end of the rendered block cleanly before newline
                    self._render(prompt, prompt_tail_width, buf, len(buf), header_lines=_current_headers())
                    _safe_write(self.stream, "\n")
                    self._prev_cursor_row = 0
                    if save_history and buf.strip():
                        if not self.history or self.history[-1] != buf:
                            self.history.append(buf)
                            if len(self.history) > self.max_history:
                                del self.history[: len(self.history) - self.max_history]
                    return buf

                if kind == "ctrl_c":
                    self._render(prompt, prompt_tail_width, buf, len(buf), header_lines=_current_headers())
                    _safe_write(self.stream, "^C\n")
                    self._prev_cursor_row = 0
                    raise KeyboardInterrupt()

                if kind == "eof":
                    self._render(prompt, prompt_tail_width, buf, len(buf), header_lines=_current_headers())
                    _safe_write(self.stream, "\n")
                    self._prev_cursor_row = 0
                    if buf:
                        return buf
                    raise EOFError()

                if kind == "ctrl_d":
                    if not buf:
                        _safe_write(self.stream, "\n")
                        self._prev_cursor_row = 0
                        raise EOFError()
                    if cursor < len(buf):
                        buf = buf[:cursor] + buf[cursor + 1 :]
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "ctrl_o":
                    if on_ctrl_o is not None:
                        self._clear_rendered_block()
                        try:
                            on_ctrl_o()
                        except Exception:
                            pass
                        self._prev_cursor_row = 0
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "ctrl_v":
                    if on_ctrl_v is not None:
                        try:
                            v_res = on_ctrl_v()
                        except Exception as exc:
                            v_res = {"notice": f"Clipboard error: {exc}"}
                        if isinstance(v_res, Mapping):
                            ins = str(v_res.get("insert_text") or "")
                            if ins:
                                buf = buf[:cursor] + ins + buf[cursor:]
                                cursor += len(ins)
                            _emit_notice_and_redraw(v_res.get("notice"))
                        else:
                            self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "tab":
                    if on_tab is not None:
                        try:
                            t_res = on_tab(buf, cursor)
                        except Exception:
                            t_res = None
                        if isinstance(t_res, Mapping):
                            if "buf" in t_res and isinstance(t_res["buf"], str):
                                buf = t_res["buf"]
                            if "cursor" in t_res and isinstance(t_res["cursor"], int):
                                cursor = max(0, min(t_res["cursor"], len(buf)))
                            _emit_notice_and_redraw(t_res.get("notice"))
                    continue

                if kind == "char":
                    if ev.text:
                        buf = buf[:cursor] + ev.text + buf[cursor:]
                        cursor += len(ev.text)
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "paste":
                    handled = False
                    if on_paste is not None:
                        try:
                            p_res = on_paste(ev.text)
                        except Exception as exc:
                            p_res = {"handled": True, "notice": f"Paste error: {exc}"}
                        if isinstance(p_res, Mapping) and bool(p_res.get("handled")):
                            handled = True
                            ins = str(p_res.get("insert_text") or "")
                            if ins:
                                buf = buf[:cursor] + ins + buf[cursor:]
                                cursor += len(ins)
                            _emit_notice_and_redraw(p_res.get("notice"))
                    if not handled and ev.text:
                        buf = buf[:cursor] + ev.text + buf[cursor:]
                        cursor += len(ev.text)
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "backspace":
                    if cursor > 0:
                        buf = buf[: cursor - 1] + buf[cursor:]
                        cursor -= 1
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "delete":
                    if cursor < len(buf):
                        buf = buf[:cursor] + buf[cursor + 1 :]
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "left":
                    if cursor > 0:
                        cursor -= 1
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "right":
                    if cursor < len(buf):
                        cursor += 1
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "word_left":
                    new_pos = _prev_word_boundary(buf, cursor)
                    if new_pos != cursor:
                        cursor = new_pos
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "word_right":
                    new_pos = _next_word_boundary(buf, cursor)
                    if new_pos != cursor:
                        cursor = new_pos
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "home":
                    if cursor != 0:
                        cursor = 0
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "end":
                    if cursor != len(buf):
                        cursor = len(buf)
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "delete_word_left":
                    new_pos = _prev_word_boundary(buf, cursor)
                    if new_pos < cursor:
                        buf = buf[:new_pos] + buf[cursor:]
                        cursor = new_pos
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "delete_word_right":
                    new_pos = _next_word_boundary(buf, cursor)
                    if new_pos > cursor:
                        buf = buf[:cursor] + buf[new_pos:]
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "kill_to_start":
                    if cursor > 0:
                        buf = buf[cursor:]
                        cursor = 0
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "kill_to_end":
                    if cursor < len(buf):
                        buf = buf[:cursor]
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "up":
                    if self.history and hist_idx > 0:
                        if hist_idx == len(self.history):
                            saved_draft = buf
                        hist_idx -= 1
                        buf = self.history[hist_idx]
                        cursor = len(buf)
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "down":
                    if hist_idx < len(self.history):
                        hist_idx += 1
                        buf = saved_draft if hist_idx == len(self.history) else self.history[hist_idx]
                        cursor = len(buf)
                        self._render(prompt, prompt_tail_width, buf, cursor, header_lines=_current_headers())
                    continue

                if kind == "esc" and cancel_on_esc:
                    self._clear_rendered_block()
                    self._prev_cursor_row = 0
                    raise EscapeCancelError()

                # esc / page_up / page_down / noop: cleanly ignored without echoing raw bytes


class CoTDisplayController:
    """Thread-safe display-layer Chain-of-Thought toggle controller (FS-024 Issue #4).

    Display-only: always buffers 100% verbatim reasoning text regardless of `expanded` state so
    switching collapsed <-> expanded mid-stream or at the idle prompt reveals complete reasoning,
    while session transcripts / `omp/*.jsonl` persist 100% verbatim CoT independently.
    """

    def __init__(
        self,
        *,
        expanded: bool = True,
        is_tty: bool = True,
        stream: Optional[TextIO] = None,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self.expanded: bool = bool(expanded)
        self.is_tty: bool = bool(is_tty)
        self.stream: TextIO = stream if stream is not None else sys.stdout
        self.output_fn: Callable[[str], None] = output_fn
        self._lock = threading.RLock()
        self._in_turn: bool = False
        self._in_reasoning_step: bool = False
        self._current_step_chunks: List[str] = []
        self._active_turn_steps: List[str] = []
        self._last_turn_steps: List[str] = []
        self._collapsed_line_active: bool = False
        self._header_printed: bool = False

    def _use_direct_stream(self) -> bool:
        return self.output_fn is print

    def _write_raw(self, text: str) -> None:
        if self._use_direct_stream():
            _safe_write(self.stream, text)
        else:
            # Strip pure line-overwrite escape when custom output_fn captures lines in tests
            cleaned = text.replace("\r\033[2K", "")
            if cleaned.endswith("\n"):
                self.output_fn(cleaned[:-1])
            elif cleaned:
                self.output_fn(cleaned)

    def _box_header(self) -> str:
        if self.is_tty:
            return f"{_DIM}{BOX_TOP_LEFT}{BOX_HORIZONTAL} Reasoning (Ctrl+O to collapse) {BOX_HORIZONTAL * 12}{_RESET}\n"
        return f"{BOX_TOP_LEFT}{BOX_HORIZONTAL} Reasoning (Ctrl+O to collapse) {BOX_HORIZONTAL * 12}\n"

    def _box_footer(self, suffix: str = "") -> str:
        tail = f" {suffix}" if suffix else ""
        if self.is_tty:
            return f"{_DIM}{BOX_BOTTOM_LEFT}{BOX_HORIZONTAL * 3}{tail}{_RESET}\n"
        return f"{BOX_BOTTOM_LEFT}{BOX_HORIZONTAL * 3}{tail}\n"

    def _collapsed_line(self, char_count: int, *, streaming: bool) -> str:
        state_lbl = "streaming · " if streaming else ""
        if self.is_tty:
            return f"\r\033[2K{_DIM}▸ Reasoning ({char_count} chars · {state_lbl}Ctrl+O to expand){_RESET}"
        return f"▸ Reasoning ({char_count} chars · {state_lbl}Ctrl+O to expand)"

    @property
    def in_reasoning_step(self) -> bool:
        with self._lock:
            return self._in_reasoning_step

    @property
    def last_turn_steps(self) -> List[str]:
        with self._lock:
            return list(self._last_turn_steps)

    def begin_turn(self) -> None:
        with self._lock:
            self._in_turn = True
            self._in_reasoning_step = False
            self._current_step_chunks = []
            self._active_turn_steps = []
            self._collapsed_line_active = False
            self._header_printed = False

    def append_reasoning_delta(self, delta: str) -> None:
        if not delta:
            return
        with self._lock:
            self._current_step_chunks.append(delta)
            total_chars = sum(len(c) for c in self._current_step_chunks)
            if not self._in_reasoning_step:
                self._in_reasoning_step = True
                if self.expanded:
                    self._write_raw(self._box_header())
                    self._header_printed = True
                    self._write_raw(delta)
                else:
                    if self.is_tty and self._use_direct_stream():
                        self._write_raw(self._collapsed_line(total_chars, streaming=True))
                        self._collapsed_line_active = True
            else:
                if self.expanded:
                    self._write_raw(delta)
                else:
                    if self.is_tty and self._use_direct_stream():
                        self._write_raw(self._collapsed_line(total_chars, streaming=True))
                        self._collapsed_line_active = True

    def emit_reasoning_block(self, text: str) -> None:
        cleaned = str(text or "")
        if not cleaned.strip():
            return
        with self._lock:
            if self._in_reasoning_step:
                self.finish_reasoning_step()
            self._active_turn_steps.append(cleaned)
            self._last_turn_steps = list(self._active_turn_steps)
            if self.expanded:
                body = cleaned if cleaned.endswith("\n") else (cleaned + "\n")
                self._write_raw(self._box_header() + body + self._box_footer())
            else:
                self._write_raw(self._collapsed_line(len(cleaned), streaming=False) + "\n")

    def finish_reasoning_step(self) -> None:
        with self._lock:
            if not self._in_reasoning_step:
                return
            step_text = "".join(self._current_step_chunks)
            if step_text:
                self._active_turn_steps.append(step_text)
                self._last_turn_steps = list(self._active_turn_steps)
            if self.expanded:
                prefix = "" if (not step_text or step_text.endswith("\n")) else "\n"
                self._write_raw(prefix + self._box_footer())
            else:
                self._write_raw(self._collapsed_line(len(step_text), streaming=False) + "\n")
            self._in_reasoning_step = False
            self._current_step_chunks = []
            self._collapsed_line_active = False
            self._header_printed = False

    def end_turn(self) -> None:
        with self._lock:
            self.finish_reasoning_step()
            if self._active_turn_steps:
                self._last_turn_steps = list(self._active_turn_steps)
            self._in_turn = False

    def reset_conversation(self) -> None:
        with self._lock:
            self._in_turn = False
            self._in_reasoning_step = False
            self._current_step_chunks = []
            self._active_turn_steps = []
            self._last_turn_steps = []
            self._collapsed_line_active = False
            self._header_printed = False

    def toggle_during_stream(self) -> bool:
        """Toggles expanded/collapsed mid-turn without interrupting generation."""
        with self._lock:
            self.expanded = not self.expanded
            if self._in_reasoning_step:
                buf = "".join(self._current_step_chunks)
                if self.expanded:
                    # Collapsed -> Expanded: clear single status line and reveal full buffered CoT
                    if self.is_tty and self._collapsed_line_active:
                        self._write_raw("\r\033[2K")
                    self._collapsed_line_active = False
                    self._header_printed = True
                    self._write_raw(self._box_header() + buf)
                else:
                    # Expanded -> Collapsed: close open box and show compact live status line
                    prefix = "" if (not buf or buf.endswith("\n")) else "\n"
                    self._write_raw(prefix + self._box_footer("[collapsed · Ctrl+O to expand]"))
                    if self.is_tty and self._use_direct_stream():
                        self._write_raw(self._collapsed_line(len(buf), streaming=True))
                        self._collapsed_line_active = True
            else:
                state_lbl = "expanded" if self.expanded else "collapsed"
                msg = f"\n[platodoom] Reasoning display: {state_lbl} (Ctrl+O to toggle)\n"
                self._write_raw(msg)
            return self.expanded

    def toggle_at_idle_prompt(self) -> bool:
        """Toggles expanded/collapsed at the idle REPL prompt, rendering or collapsing last turn's CoT."""
        with self._lock:
            self.expanded = not self.expanded
            if self._last_turn_steps:
                total_chars = sum(len(s) for s in self._last_turn_steps)
                if self.expanded:
                    for idx, step in enumerate(self._last_turn_steps, start=1):
                        header = self._box_header()
                        if len(self._last_turn_steps) > 1:
                            lbl = f"Reasoning step {idx}/{len(self._last_turn_steps)} (Ctrl+O to collapse)"
                            header = (
                                f"{_DIM}{BOX_TOP_LEFT}{BOX_HORIZONTAL} {lbl} {BOX_HORIZONTAL * 6}{_RESET}\n"
                                if self.is_tty
                                else f"{BOX_TOP_LEFT}{BOX_HORIZONTAL} {lbl} {BOX_HORIZONTAL * 6}\n"
                            )
                        body = step if step.endswith("\n") else (step + "\n")
                        self._write_raw(header + body + self._box_footer())
                else:
                    steps_n = len(self._last_turn_steps)
                    summary = (
                        f"▸ Reasoning collapsed ({total_chars} chars across {steps_n} "
                        f"step{'s' if steps_n != 1 else ''} · Ctrl+O to expand)\n"
                    )
                    if self.is_tty:
                        self._write_raw(f"{_DIM}{summary}{_RESET}")
                    else:
                        self._write_raw(summary)
            else:
                state_lbl = "expanded" if self.expanded else "collapsed"
                self._write_raw(
                    f"[platodoom] Reasoning display: {state_lbl} (Ctrl+O to toggle; no reasoning in last turn)\n"
                )
            return self.expanded


def _format_picker_relative_time(iso_ts: Optional[str]) -> str:
    """Compact relative age label for `/resume` rows."""
    if not iso_ts:
        return "unknown"
    try:
        from datetime import datetime, timezone

        dt = datetime.fromisoformat(str(iso_ts).replace("Z", "+00:00"))
        delta = max(0.0, (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds())
        if delta < 60:
            return "just now"
        if delta < 3600:
            return f"{int(delta // 60)}m ago"
        if delta < 86400:
            return f"{int(delta // 3600)}h ago"
        if delta < 86400 * 30:
            return f"{int(delta // 86400)}d ago"
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return str(iso_ts)[:10]


def _clean_picker_title(sess: Dict[str, Any]) -> str:
    raw = str(
        sess.get("title")
        or sess.get("last_prompt_preview")
        or sess.get("session_slug")
        or "Untitled"
    )
    cleaned = re.sub(r"[\r\n\t]+", " ", ANSI_ESCAPE_RE.sub("", raw)).strip()
    return cleaned or "Untitled"


def run_interactive_resume_picker(
    sessions: Sequence[Dict[str, Any]],
    *,
    active_slug: Optional[str] = None,
    page_size: int = 10,
    fd: Optional[int] = None,
    stream: Optional[TextIO] = None,
) -> Optional[Dict[str, Any]]:
    """Interactive arrow-key scrollable `/resume` viewport widget capped strictly at <=10 rows (FS-024 Issue #8)."""
    items = list(sessions or [])
    if not items:
        return None

    eff_fd = fd if fd is not None else sys.stdin.fileno()
    out: TextIO = stream if stream is not None else sys.stdout
    total = len(items)
    selected = 0
    scroll_top = 0
    rendered_lines = 0

    def _get_dims() -> Tuple[int, int]:
        try:
            sz = shutil.get_terminal_size(fallback=(80, 24))
            return max(24, int(sz.columns)), max(8, int(sz.lines))
        except Exception:
            return 80, 24

    def _clear_frame() -> None:
        nonlocal rendered_lines
        if rendered_lines <= 0:
            return
        parts: List[str] = []
        if rendered_lines > 1:
            parts.append(f"\033[{rendered_lines - 1}A")
        parts.append("\r\033[J")
        _safe_write(out, "".join(parts))
        rendered_lines = 0

    def _render_frame() -> int:
        nonlocal rendered_lines, scroll_top
        term_cols, term_rows = _get_dims()
        max_line_w = max(16, term_cols - 1)
        vis_rows = min(max(1, int(page_size)), 10, total, max(1, term_rows - 6))

        if selected < scroll_top:
            scroll_top = selected
        elif selected >= scroll_top + vis_rows:
            scroll_top = selected - vis_rows + 1
        scroll_top = max(0, min(scroll_top, max(0, total - vis_rows)))
        end_idx = min(total, scroll_top + vis_rows)

        lines: List[str] = []
        header_plain = (
            f"Resume conversation · Showing {scroll_top + 1}-{end_idx} of {total} "
            f"· selected {selected + 1}/{total}"
        )
        lines.append(f"{_BOLD}{_CYAN}{truncate_to_display_width(header_plain, max_line_w)}{_RESET}")

        if scroll_top > 0:
            above_plain = f"  ↑ {scroll_top} more above"
            lines.append(f"{_DIM}{truncate_to_display_width(above_plain, max_line_w)}{_RESET}")

        for idx in range(scroll_top, end_idx):
            sess = items[idx]
            is_sel = idx == selected
            prefix = "❯ " if is_sel else "  "
            title = _clean_picker_title(sess)
            turns = int(sess.get("turn_count") or 0)
            rel = _format_picker_relative_time(sess.get("updated_at") or sess.get("created_at"))
            cur_tag = " (current)" if (active_slug and sess.get("session_slug") == active_slug) else ""
            meta = f" [{turns}t · {rel}]{cur_tag}"
            preview = str(sess.get("last_prompt_preview") or "").strip()
            preview_clean = re.sub(r"[\r\n\t]+", " ", ANSI_ESCAPE_RE.sub("", preview)).strip()
            if preview_clean and preview_clean.lower() != title.lower() and len(title) < max_line_w // 2:
                row_plain = f"{prefix}{idx + 1:>3}. {title}{meta} — {preview_clean}"
            else:
                row_plain = f"{prefix}{idx + 1:>3}. {title}{meta}"
            row_trunc = truncate_to_display_width(row_plain, max_line_w)
            if is_sel:
                lines.append(f"{_REVERSE}{row_trunc}{_RESET}")
            else:
                lines.append(row_trunc)

        remaining_below = total - end_idx
        if remaining_below > 0:
            below_plain = f"  ↓ {remaining_below} more below"
            lines.append(f"{_DIM}{truncate_to_display_width(below_plain, max_line_w)}{_RESET}")

        footer_plain = "  ↑/↓ scroll · PgUp/PgDn page · Enter resume · Esc/q cancel"
        lines.append(f"{_DIM}{truncate_to_display_width(footer_plain, max_line_w)}{_RESET}")

        _clear_frame()
        _safe_write(out, "\r\n".join(lines))
        rendered_lines = len(lines)
        return vis_rows

    with RawTerminalGuard(eff_fd, enable_bracketed_paste=False, hide_cursor=True, stream=out):
        try:
            vis_rows = _render_frame()
            while True:
                ev = read_key_event(eff_fd)
                kind = ev.kind
                if kind == "up" or (kind == "char" and ev.text in ("k", "K")):
                    if selected > 0:
                        selected -= 1
                        vis_rows = _render_frame()
                elif kind == "down" or (kind == "char" and ev.text in ("j", "J")):
                    if selected < total - 1:
                        selected += 1
                        vis_rows = _render_frame()
                elif kind == "page_up":
                    new_sel = max(0, selected - max(1, vis_rows))
                    if new_sel != selected:
                        selected = new_sel
                        vis_rows = _render_frame()
                elif kind == "page_down":
                    new_sel = min(total - 1, selected + max(1, vis_rows))
                    if new_sel != selected:
                        selected = new_sel
                        vis_rows = _render_frame()
                elif kind == "home":
                    if selected != 0:
                        selected = 0
                        vis_rows = _render_frame()
                elif kind == "end":
                    if selected != total - 1:
                        selected = total - 1
                        vis_rows = _render_frame()
                elif kind == "enter":
                    _clear_frame()
                    return dict(items[selected])
                elif (
                    kind in ("esc", "ctrl_c", "ctrl_d", "eof")
                    or (kind == "char" and ev.text in ("q", "Q"))
                ):
                    _clear_frame()
                    return None
        finally:
            _clear_frame()
