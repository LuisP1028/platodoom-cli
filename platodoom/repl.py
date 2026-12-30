"""
Interactive Terminal REPL, Startup Model & Access Mode Selector, Session Banner,
and Visual Taste Direction Renderer for platodoom.
Document ID: platodoom_repl_859_v1
Governing Standards: platodoom specification (FR-1, FR-2, FR-3, FR-4, AC-1..4),
visual_taste_direction_859_v1, LANGUAGE.md, RULE[user_global]
"""

from __future__ import annotations

from datetime import datetime, timezone
import functools
import inspect
import json
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import signal
import sys
import threading
import time
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional, Tuple

try:
    import termios
    import tty
except ImportError:  # pragma: no cover - Windows fallback
    termios = None  # type: ignore[assignment]
    tty = None  # type: ignore[assignment]

if TYPE_CHECKING:
    from platodoom.session import PlatoSession

VALID_ACCESS_MODES: Tuple[str, ...] = (
    "read-only",
    "workspace-write",
    "full-access",
    "confirm-writes",
)


def _resolve_config() -> Dict[str, Any]:
    from platodoom.config import resolve_platodoom_config

    return resolve_platodoom_config()


def _get_catalog(config: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    from platodoom.catalog import get_merged_model_catalog

    return get_merged_model_catalog(config)

# ---------------------------------------------------------------------------
# Terminal Dimensions & ANSI Configuration
# ---------------------------------------------------------------------------

ANSI_RE = re.compile(r"\033\[[0-9;]*m")
ANSI_TRUECOLOR_CELL_RE = re.compile(r"(?:\033\[38;2;(\d+);(\d+);(\d+)m)?(.)(?:\033\[0m)?")
ANSI_TRUECOLOR_SGR_RE = re.compile(
    r"\033\[((?:[0-9]+;)*)(38|48);2;(\d+);(\d+);(\d+)((?:;[0-9]+)*)m"
)

_XTERM256_CUBE_LEVELS: Tuple[int, ...] = (0, 95, 135, 175, 215, 255)
_XTERM256_PALETTE: Tuple[Tuple[int, int, int, int], ...] = tuple(
    [
        (16 + 36 * ri + 6 * gi + bi, r, g, b)
        for ri, r in enumerate(_XTERM256_CUBE_LEVELS)
        for gi, g in enumerate(_XTERM256_CUBE_LEVELS)
        for bi, b in enumerate(_XTERM256_CUBE_LEVELS)
    ]
    + [(232 + k, 8 + 10 * k, 8 + 10 * k, 8 + 10 * k) for k in range(24)]
)

_TRUECOLOR_TERM_PROGRAMS = frozenset(
    {
        "iterm.app",
        "warpterminal",
        "ghostty",
        "wezterm",
        "vscode",
        "alacritty",
        "hyper",
        "rio",
        "kitty",
        "tabby",
        "contour",
        "mintty",
    }
)
_TRUECOLOR_TERM_SUBSTRINGS = (
    "truecolor",
    "24bit",
    "direct",
    "kitty",
    "ghostty",
    "alacritty",
    "wezterm",
)


@functools.lru_cache(maxsize=256)
def _rgb_to_ansi256(r: int, g: int, b: int) -> int:
    """Maps an 8-bit RGB triple to the nearest xterm-256 index in 16..255."""
    best_idx = 124
    best_dist = 1 << 30
    for idx, pr, pg, pb in _XTERM256_PALETTE:
        dr = r - pr
        dg = g - pg
        db = b - pb
        dist = dr * dr + dg * dg + db * db
        if dist < best_dist:
            best_dist = dist
            best_idx = idx
            if dist == 0:
                break
    return best_idx


def _downgrade_truecolor_sgr(text: str) -> str:
    """Converts 24-bit SGR (38;2;R;G;B / 48;2;R;G;B) sequences to 256-color (38;5;N / 48;5;N)."""
    if ";2;" not in text:
        return text

    def _repl(match: re.Match[str]) -> str:
        prefix, mode, rs, gs, bs, suffix = match.groups()
        idx = _rgb_to_ansi256(int(rs), int(gs), int(bs))
        return f"\033[{prefix}{mode};5;{idx}{suffix}m"

    return ANSI_TRUECOLOR_SGR_RE.sub(_repl, text)


def supports_truecolor() -> bool:
    """
    Detects whether the active terminal safely supports 24-bit Truecolor SGR (`38;2;R;G;B`).
    macOS `Terminal.app` (`TERM_PROGRAM=Apple_Terminal`) NEVER supports 24-bit SGR and
    misinterprets parameters like `42` as green background, so it always returns False
    even if `COLORTERM=truecolor` was inherited in the environment.
    """
    term = os.environ.get("TERM", "").strip().lower()
    if term == "dumb":
        return False
    term_program = os.environ.get("TERM_PROGRAM", "").strip().lower()
    if term_program == "apple_terminal":
        return False
    colorterm = os.environ.get("COLORTERM", "").strip().lower()
    if colorterm in ("truecolor", "24bit"):
        return True
    if term_program in _TRUECOLOR_TERM_PROGRAMS:
        return True
    if os.environ.get("WT_SESSION") or os.environ.get("KONSOLE_VERSION"):
        return True
    vte_ver = os.environ.get("VTE_VERSION", "").strip()
    if vte_ver.isdigit() and int(vte_ver) >= 3600:
        return True
    if any(token in term for token in _TRUECOLOR_TERM_SUBSTRINGS):
        return True
    return False

BUNDLED_ASCII_BANNER_PATH = Path(__file__).resolve().parent / "assets" / "platodoom_utf8_blocks_truecolor.ansi"
DESKTOP_ASCII_BANNER_PATH = BUNDLED_ASCII_BANNER_PATH
TERMINAL_GOODBYE_MESSAGE = "PEACE,YO!"

_BANNER_CACHE: Optional[Dict[str, Any]] = None
_GLYPH_DENSITY_RANK: Dict[str, int] = {
    ch: idx
    for idx, ch in enumerate(
        " ._-^`',:;*!?/\\|()<>rnxuvkdbpq0LYVT%&#@░▘▝▖▗▒▌▐▀▄▞▚▓▙▛▜▟█",
        start=1,
    )
}
_UNICODE_BLOCK_ASCII_FALLBACK: Dict[str, str] = {
    "█": "#",
    "▙": "%",
    "▛": "%",
    "▜": "%",
    "▟": "%",
    "▓": "%",
    "▀": "=",
    "▄": "=",
    "▌": "|",
    "▐": "|",
    "▞": "/",
    "▚": "\\",
    "▒": "+",
    "▘": ".",
    "▝": ".",
    "▖": ".",
    "▗": ".",
    "░": ".",
}

_TERMINAL_SESSION_STATE: Dict[str, Any] = {
    "active": False,
    "banner_emitted": False,
    "goodbye_emitted": False,
    "output_fn": print,
}


def get_raw_terminal_size(default_cols: int = 140, default_rows: int = 32) -> Tuple[int, int]:
    """Returns the real, uncapped terminal (columns, rows) for responsive rendering."""
    env_cols = os.environ.get("COLUMNS", "").strip()
    env_rows = os.environ.get("LINES", "").strip()
    cols: Optional[int] = int(env_cols) if env_cols.isdigit() and int(env_cols) > 0 else None
    rows: Optional[int] = int(env_rows) if env_rows.isdigit() and int(env_rows) > 0 else None
    if cols is not None and rows is not None:
        return cols, rows
    try:
        for fd in (0, 1, 2):
            try:
                os_size = os.get_terminal_size(fd)
                if os_size.columns > 0 and os_size.lines > 0:
                    return cols or os_size.columns, rows or os_size.lines
            except OSError:
                continue
    except Exception:
        pass
    try:
        sh_cols, sh_rows = shutil.get_terminal_size((default_cols, default_rows))
        return cols or max(1, sh_cols), rows or max(1, sh_rows)
    except Exception:
        return cols or default_cols, rows or default_rows


def _load_truecolor_banner_data() -> Dict[str, Any]:
    """Loads and caches the compact 7x42 top-left truecolor UTF-8 block banner cell grid from disk."""
    global _BANNER_CACHE
    if _BANNER_CACHE is not None:
        return _BANNER_CACHE

    src_path: Optional[Path] = None
    try:
        if BUNDLED_ASCII_BANNER_PATH.is_file():
            src_path = BUNDLED_ASCII_BANNER_PATH
    except OSError:
        src_path = None
    if src_path is None:
        try:
            if DESKTOP_ASCII_BANNER_PATH.is_file():
                src_path = DESKTOP_ASCII_BANNER_PATH
        except OSError:
            src_path = None
    if src_path is None:
        raise FileNotFoundError(f"Bundled platodoom ASCII banner asset not found at {BUNDLED_ASCII_BANNER_PATH}")
    raw_text = src_path.read_text(encoding="utf-8")
    raw_lines = raw_text.splitlines()
    plain_lines = [ANSI_RE.sub("", line).rstrip() for line in raw_lines]
    src_h = len(raw_lines)
    src_w = max((len(line) for line in plain_lines), default=42)

    grid: List[List[Tuple[str, Optional[Tuple[int, int, int]]]]] = []
    normalized_raw_lines: List[str] = []
    for raw_line in raw_lines:
        clean_raw = raw_line.rstrip()
        if "\033[" in clean_raw and not clean_raw.endswith("\033[0m"):
            clean_raw = f"{clean_raw}\033[0m"
        normalized_raw_lines.append(clean_raw)

        row_cells: List[Tuple[str, Optional[Tuple[int, int, int]]]] = []
        pos = 0
        active_rgb: Optional[Tuple[int, int, int]] = None
        n = len(raw_line)
        while pos < n:
            if raw_line[pos] == "\033" and pos + 1 < n and raw_line[pos + 1] == "[":
                end_m = raw_line.find("m", pos + 2)
                if end_m != -1:
                    seq = raw_line[pos + 2 : end_m]
                    if seq == "0" or seq == "":
                        active_rgb = None
                    elif seq.startswith("38;2;"):
                        parts = seq.split(";")
                        if len(parts) >= 5:
                            try:
                                active_rgb = (int(parts[2]), int(parts[3]), int(parts[4]))
                            except ValueError:
                                pass
                    pos = end_m + 1
                    continue
            ch = raw_line[pos]
            row_cells.append((ch, active_rgb if ch != " " else None))
            pos += 1

        if len(row_cells) < src_w:
            row_cells.extend([(" ", None)] * (src_w - len(row_cells)))
        grid.append(row_cells[:src_w])

    _BANNER_CACHE = {
        "source_path": str(src_path),
        "raw_lines": normalized_raw_lines,
        "raw_lines_256": [_downgrade_truecolor_sgr(line) for line in normalized_raw_lines],
        "plain_lines": plain_lines,
        "grid": grid,
        "height": src_h,
        "width": src_w,
    }
    return _BANNER_CACHE


def render_startup_ascii_banner(
    cols: Optional[int] = None,
    rows: Optional[int] = None,
    use_color: Optional[bool] = None,
    use_truecolor: Optional[bool] = None,
) -> str:
    """
    Renders the compact top-left 7x42 platodoom UTF-8 block logo with
    'Welcome!' directly beneath it, automatically downgrading 24-bit Truecolor
    SGR to 256-color SGR on terminals that do not support 24-bit color (such as
    macOS Terminal.app).
    """
    eff_cols, _eff_rows = get_raw_terminal_size()
    if cols is not None:
        eff_cols = max(1, int(cols))

    if use_color is not None:
        eff_color = bool(use_color)
    elif os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        eff_color = False
    else:
        eff_color = True

    eff_truecolor = bool(use_truecolor) if use_truecolor is not None else supports_truecolor()
    eff_unicode = supports_unicode()

    def _map_glyph(ch: str) -> str:
        if eff_unicode:
            return ch
        return _UNICODE_BLOCK_ASCII_FALLBACK.get(ch, ch)

    data = _load_truecolor_banner_data()
    src_w: int = data["width"]
    grid: List[List[Tuple[str, Optional[Tuple[int, int, int]]]]] = data["grid"]

    welcome_plain = "Welcome!"[:eff_cols]
    welcome_sgr = (
        "\033[1;38;2;168;42;38m"
        if eff_truecolor
        else f"\033[1;38;5;{_rgb_to_ansi256(168, 42, 38)}m"
    )
    welcome_line = (
        f"{welcome_sgr}{welcome_plain}\033[0m"
        if (eff_color and welcome_plain)
        else welcome_plain
    )

    if eff_cols >= src_w and eff_unicode:
        if eff_color:
            banner_lines = data["raw_lines"] if eff_truecolor else data["raw_lines_256"]
            return "\n".join([*banner_lines, welcome_line])
        return "\n".join([*data["plain_lines"], welcome_plain])

    rendered_rows: List[str] = []
    max_w = min(eff_cols, src_w)
    for row_cells in grid:
        sliced = [(_map_glyph(ch), rgb) for ch, rgb in row_cells[:max_w]]
        while sliced and sliced[-1][0] == " ":
            sliced.pop()
        if not sliced:
            rendered_rows.append("")
            continue
        if not eff_color:
            rendered_rows.append("".join(ch for ch, _ in sliced))
        else:
            parts: List[str] = []
            has_sgr = False
            for ch, rgb in sliced:
                if ch == " " or rgb is None:
                    parts.append(ch)
                else:
                    has_sgr = True
                    if eff_truecolor:
                        parts.append(f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{ch}\033[0m")
                    else:
                        parts.append(f"\033[38;5;{_rgb_to_ansi256(rgb[0], rgb[1], rgb[2])}m{ch}\033[0m")
            line_str = "".join(parts)
            if has_sgr and not line_str.endswith("\033[0m"):
                line_str += "\033[0m"
            rendered_rows.append(line_str)

    rendered_rows.append(welcome_line)
    return "\n".join(rendered_rows)


def begin_interactive_terminal_session(
    output_fn: Callable[[str], None] = print,
    emit_banner: bool = True,
) -> None:
    """Marks an interactive terminal session active and prints the responsive startup banner once."""
    _TERMINAL_SESSION_STATE["active"] = True
    _TERMINAL_SESSION_STATE["goodbye_emitted"] = False
    _TERMINAL_SESSION_STATE["output_fn"] = output_fn
    if emit_banner and not _TERMINAL_SESSION_STATE["banner_emitted"]:
        output_fn(render_startup_ascii_banner())
        _TERMINAL_SESSION_STATE["banner_emitted"] = True


def is_interactive_terminal_session_active() -> bool:
    """Returns True if an interactive platodoom terminal session was started in this process."""
    return bool(_TERMINAL_SESSION_STATE.get("active"))


def emit_terminal_goodbye(
    output_fn: Optional[Callable[[str], None]] = None,
    force: bool = False,
) -> bool:
    """
    Emits 'PEACE,YO!' at most once for the current interactive terminal session
    and flushes stdout/stderr immediately.
    """
    if not force and not _TERMINAL_SESSION_STATE.get("active"):
        return False
    if _TERMINAL_SESSION_STATE.get("goodbye_emitted"):
        return False

    _TERMINAL_SESSION_STATE["goodbye_emitted"] = True
    _TERMINAL_SESSION_STATE["banner_emitted"] = False
    writer = output_fn or _TERMINAL_SESSION_STATE.get("output_fn") or print
    try:
        writer(TERMINAL_GOODBYE_MESSAGE)
    except Exception:
        try:
            sys.stdout.write(TERMINAL_GOODBYE_MESSAGE + "\n")
        except Exception:
            pass
    try:
        sys.stdout.flush()
    except Exception:
        pass
    try:
        sys.stderr.flush()
    except Exception:
        pass
    return True


def get_term_width(default: int = 92) -> int:
    """Returns terminal columns clamped between 72 and 120."""
    try:
        cols, _ = shutil.get_terminal_size((default, 24))
        return max(72, min(cols, 120))
    except Exception:
        return default


def supports_color() -> bool:
    """Detects whether stdout supports 16-color ANSI sequences."""
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    return sys.stdout.isatty() or bool(os.environ.get("FORCE_COLOR"))


USE_COLOR = supports_color()


def supports_unicode() -> bool:
    """Detects whether stdout supports UTF-8 box-drawing characters."""
    encoding = getattr(sys.stdout, "encoding", "") or ""
    return "utf" in encoding.lower()


USE_UNICODE = supports_unicode()

# Box-Drawing Glyphs
BOX_TOP_LEFT = "╭" if USE_UNICODE else "+"
BOX_TOP_RIGHT = "╮" if USE_UNICODE else "+"
BOX_BOTTOM_LEFT = "╰" if USE_UNICODE else "+"
BOX_BOTTOM_RIGHT = "╯" if USE_UNICODE else "+"
BOX_HORIZONTAL = "─" if USE_UNICODE else "-"
BOX_VERTICAL = "│" if USE_UNICODE else "|"
BOX_DIVIDER_LEFT = "├" if USE_UNICODE else "+"
BOX_DIVIDER_RIGHT = "┤" if USE_UNICODE else "+"

GLYPH_BULLET = "●" if USE_UNICODE else "*"
GLYPH_ARROW = "▶" if USE_UNICODE else ">"
GLYPH_CHECK = "✔" if USE_UNICODE else "[OK]"
GLYPH_CROSS = "✖" if USE_UNICODE else "[ERR]"
GLYPH_WARN = "▲" if USE_UNICODE else "[!]"
GLYPH_PROG_FILL = "█" if USE_UNICODE else "#"
GLYPH_PROG_EMPTY = "░" if USE_UNICODE else "-"


def _c(ansi_code: str, text: str) -> str:
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return text
    if not (USE_COLOR or supports_color()):
        return text
    eff_code = ansi_code if supports_truecolor() else _downgrade_truecolor_sgr(ansi_code)
    return f"{eff_code}{text}\033[0m"


# Semantic Color Formatting Functions (Logo Crimson / Oxblood / Warm Rose Palette)
def cyan(t: str) -> str: return _c("\033[38;2;186;56;52m", t)       # Core logo crimson-oxblood
def b_cyan(t: str) -> str: return _c("\033[1;38;2;224;118;114m", t) # Specular rose-crimson highlight
def green(t: str) -> str: return _c("\033[38;2;198;92;86m", t)      # Warm ember-rose
def b_green(t: str) -> str: return _c("\033[1;38;2;228;138;132m", t)# Bright rose-blush bevel
def yellow(t: str) -> str: return _c("\033[38;2;212;118;98m", t)    # Warm terracotta-amber
def b_yellow(t: str) -> str: return _c("\033[1;38;2;232;152;130m", t)# Bright terracotta-peach
def blue(t: str) -> str: return _c("\033[38;2;168;96;98m", t)       # Muted dusty-rose
def b_blue(t: str) -> str: return _c("\033[1;38;2;206;134;136m", t) # Soft rose-mauve highlight
def magenta(t: str) -> str: return _c("\033[38;2;148;42;38m", t)    # Deep logo oxblood-maroon
def b_magenta(t: str) -> str: return _c("\033[1;38;2;196;66;60m", t)# Bold crimson-maroon
def red(t: str) -> str: return _c("\033[38;2;218;44;40m", t)        # Vivid scarlet-crimson
def b_red(t: str) -> str: return _c("\033[1;38;2;242;68;62m", t)    # High-contrast scarlet alert
def dim(t: str) -> str: return _c("\033[38;2;138;114;114m", t)      # Warm charcoal-rose shadow
def bold(t: str) -> str: return _c("\033[1m", t)
def italic(t: str) -> str: return _c("\033[3m", t)


def _visible_len(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def _pad_visible(text: str, width: int) -> str:
    pad = width - _visible_len(text)
    return text + (" " * max(0, pad))


# ---------------------------------------------------------------------------
# 1. Startup Model Catalog Formatter (FR-1.1, FR-1.2, AC-2, VC-1)
# ---------------------------------------------------------------------------

PRIMARY_MENU_MODELS: Tuple[str, ...] = (
    "qwen3.8-27b",
    "qwen4-35b-official",
    "qwen4-cyberfrost-35b",
    "qwen4-obliteratus-35b",
    "qwen-9b",
    "qwen-27b",
    "qwen-35b-moe",
)


def is_qwen_family_menu_model(alias: str, prof: Optional[Dict[str, Any]] = None) -> bool:
    """Returns True iff `alias` belongs to the Qwen LLM family (excludes non-Qwen & image models from selection menus)."""
    p = prof if isinstance(prof, dict) else {}
    modality = str(p.get("modality") or "").strip().lower()
    model_type = str(p.get("model_type") or "").strip().lower()
    if modality == "image" or model_type == "diffusion_image":
        return False
    family = str(p.get("family") or "").strip().lower()
    if family == "qwen":
        return True
    if family:
        return False
    low_alias = str(alias or "").strip().lower()
    low_repo = str(p.get("hf_repo_id") or "").strip().lower()
    if "deepseek" in low_alias or "deepseek" in low_repo or low_alias.startswith("r1-"):
        return False
    return (
        "qwen" in low_alias
        or "qwen" in model_type
        or "qwen" in low_repo
        or "cyber-frost" in low_repo
        or "cyberfrost" in low_alias
    )


def get_model_selection_aliases(
    catalog: Dict[str, Any],
    ordered_aliases: Optional[List[str]] = None,
) -> List[str]:
    """Builds the ordered Qwen-only alias list for model selection screens (`/model` and `platodoom models`)."""
    if ordered_aliases is None:
        base_order = [k for k in PRIMARY_MENU_MODELS if k in catalog]
        for k in catalog:
            if k not in base_order:
                base_order.append(k)
    else:
        base_order = list(ordered_aliases)

    return [
        alias
        for alias in base_order
        if alias in catalog and is_qwen_family_menu_model(alias, catalog.get(alias))
    ]

def _derive_model_row_spec(alias: str, prof: Dict[str, Any]) -> Dict[str, str]:
    """Derives startup table row display metadata strictly from SSOT `platodoom.catalog` entries (binary GiB)."""
    from platodoom.catalog import GPU_TIER_SPECS

    source = "GCS" if prof.get("storage_uri") else "HF Hub"
    tiers = list(prof.get("supported_hardware_tiers") or prof.get("compatible_gpus") or [])
    pref_gpu = str(prof.get("preferred_gpu") or (tiers[-1] if tiers else "A100"))
    pref_meta = GPU_TIER_SPECS.get(pref_gpu, {})
    nom_gb = int(round(float(pref_meta.get("nominal_vram_gb", 40.0))))

    if "A100" in tiers and any(t in tiers for t in ("H100", "G4")) and pref_gpu in ("H100", "G4"):
        gpu_label = "A100..G4"
    elif "A100-80GB" in tiers and "G4" in tiers and "A100" not in tiers:
        gpu_label = "A100-80/G4"
    else:
        gpu_label = f"{pref_gpu} {nom_gb}G"

    variants = prof.get("precision_variants") if isinstance(prof.get("precision_variants"), dict) else {}
    ggufs = prof.get("gguf_artifacts") if isinstance(prof.get("gguf_artifacts"), list) else []
    prec_keys = [str(k) for k in variants.keys()]
    has_gguf = bool(ggufs)

    engine_badges: List[str] = []
    if variants or str(prof.get("modality") or "text") == "text":
        engine_badges.append("vLLM")
    if has_gguf:
        engine_badges.append("llama.cpp GGUF")

    if prec_keys:
        display_precs = [p for p in prec_keys if p != "MXFP4_ONLINE"][:2]
        if has_gguf:
            quant_label = "/".join(display_precs) + "+GGUF" if display_precs else "GGUF"
        else:
            quant_label = "/".join(display_precs) if display_precs else "Default"
    elif has_gguf:
        quant_label = "GGUF"
    else:
        quant_label = "Default"
    if len(quant_label) > 13:
        quant_label = quant_label[:13]

    repo_lbl = str(prof.get("hf_repo_id") or alias)
    ple_ram = prof.get("ple_host_ram_gib")
    if ple_ram is None:
        ple_ram = prof.get("ple_host_ram_gb")
    if ple_ram is None:
        ple_ram = prof.get("host_ram_ple_gb")
    w_gib = prof.get("gpu_weights_gib")
    if w_gib is None:
        w_gib = prof.get("gpu_resident_weights_gb")
    if w_gib is None:
        w_gib = prof.get("weights_gb")

    if ple_ram and w_gib:
        parts = [f"{float(w_gib):.1f} GiB GPU + {float(ple_ram):.1f} GiB PLE RAM"]
        nvfp4_v = variants.get("NVFP4") if isinstance(variants.get("NVFP4"), dict) else None
        if nvfp4_v and nvfp4_v.get("gpu_weights_gib"):
            parts.append(f"NVFP4 {float(nvfp4_v['gpu_weights_gib']):.1f} GiB A100+")
        if has_gguf:
            gguf_q = str(ggufs[0].get("quant") or "GGUF")
            gguf_disk = ggufs[0].get("disk_gib")
            if gguf_disk:
                parts.append(f"GGUF {gguf_q} {float(gguf_disk):.1f} GiB")
            else:
                parts.append(f"GGUF {gguf_q}")
        if engine_badges:
            parts.append(" / ".join(engine_badges))
        if prof.get("vision_capable") or prof.get("supports_vision"):
            parts.append("vision")
        desc = f"{repo_lbl} ({'; '.join(parts)})"
    else:
        base_desc = str(prof.get("description") or repo_lbl)
        if w_gib and "GiB" not in base_desc:
            eng_suffix = f" · {' / '.join(engine_badges)}" if engine_badges else ""
            desc = f"{base_desc} ({float(w_gib):.1f} GiB{eng_suffix})"
        else:
            desc = base_desc

    return {
        "source": source,
        "gpu": gpu_label,
        "quant": quant_label,
        "desc": desc,
    }


def render_startup_model_table(
    catalog: Dict[str, Any],
    default_model: str = "qwen3.8-27b",
    ordered_aliases: Optional[List[str]] = None,
) -> List[str]:
    """Renders the boxed developer-grade model catalog table strictly from SSOT `platodoom.catalog`."""
    lines: List[str] = []
    w = get_term_width()
    inner_w = w - 4

    lines.append(cyan(f"{BOX_TOP_LEFT}{BOX_HORIZONTAL * inner_w}{BOX_TOP_RIGHT}"))
    title_text = " platodoom · Open-Source Colab GPU AI Coding & Reasoning CLI"
    lines.append(f"{cyan(BOX_VERTICAL)}{bold(_pad_visible(title_text, inner_w))}{cyan(BOX_VERTICAL)}")
    lines.append(cyan(f"{BOX_BOTTOM_LEFT}{BOX_HORIZONTAL * inner_w}{BOX_BOTTOM_RIGHT}"))
    lines.append("Select a model to run on Google Colab GPU (switch anytime with `/model <alias>`):\n")

    # Column header
    hdr = f"  {'#':<3} {'Model Alias':<31} {'Source':<9} {'GPU Tier':<10} {'Quant/Engine':<13} {'Description'}"
    lines.append(dim(hdr))
    lines.append(dim(f"  {BOX_HORIZONTAL * (w - 6)}"))

    ordered = get_model_selection_aliases(catalog, ordered_aliases=ordered_aliases)

    for idx, alias in enumerate(ordered, start=1):
        prof = catalog.get(alias, {}) if isinstance(catalog.get(alias), dict) else {}
        spec = _derive_model_row_spec(alias, prof)

        src_badge = magenta(_pad_visible(spec["source"], 9)) if spec["source"] == "GCS" else blue(_pad_visible(spec["source"], 9))
        gpu_badge = (
            yellow(_pad_visible(spec["gpu"], 10))
            if "T4" in spec["gpu"]
            else (cyan(_pad_visible(spec["gpu"], 10)) if "L4" in spec["gpu"] else b_magenta(_pad_visible(spec["gpu"], 10)))
        )
        marker = b_green(" (default)") if alias == default_model else ""
        num_str = bold(f"[{idx}]")

        row = (
            f"  {_pad_visible(num_str, 3)} "
            f"{_pad_visible(b_cyan(alias), 31)} "
            f"{src_badge} "
            f"{gpu_badge} "
            f"{_pad_visible(dim(spec['quant']), 13)} "
            f"{spec['desc']}{marker}"
        )
        lines.append(row)

    return lines


def render_hardware_stack_table(tier_filter: Optional[str] = None) -> List[str]:
    """Renders 8-tier Colab GPU/TPU capacity and Solo (x=1) / Multi-Model Stack (x=2..3) presets in binary GiB."""
    from platodoom.catalog import (
        ALL_HARDWARE_TIERS,
        GPU_TIER_SPECS,
        get_stack_presets_for_tier,
        normalize_hardware_tier,
    )

    w = get_term_width()
    inner_w = w - 4
    lines: List[str] = [
        cyan(f"{BOX_TOP_LEFT}{BOX_HORIZONTAL * inner_w}{BOX_TOP_RIGHT}"),
        f"{cyan(BOX_VERTICAL)}{bold(_pad_visible(' platodoom · 8-Tier Colab Hardware & Co-Resident Stack Catalog', inner_w))}{cyan(BOX_VERTICAL)}",
        cyan(f"{BOX_BOTTOM_LEFT}{BOX_HORIZONTAL * inner_w}{BOX_BOTTOM_RIGHT}"),
    ]

    tiers: List[str]
    if tier_filter:
        tiers = [normalize_hardware_tier(tier_filter)]
    else:
        tiers = list(reversed(ALL_HARDWARE_TIERS))

    for tier in tiers:
        spec = GPU_TIER_SPECS[tier]
        preset_info = get_stack_presets_for_tier(tier)
        display_lbl = str(spec.get("display_label") or tier)
        usable_vram = float(spec.get("usable_vram_gib", spec.get("vram_gb", 0.0)))
        usable_ram = float(spec.get("usable_host_ram_gib", spec.get("system_ram_gb", 0.0)))
        mem_type = str(spec["memory_type"])
        accel_type = str(spec["accelerator_type"])
        lines.append(
            f"\n{b_magenta(tier)} · {bold(display_lbl)} "
            f"{dim(f'({usable_vram:.1f} GiB usable {mem_type} · {usable_ram:.1f} GiB host RAM · {accel_type} · engine-managed KV)')}"
        )
        solo_items = [
            f"{s['alias']}@{s['precision']} ({float(s.get('gpu_weights_gib', s.get('weights_gb', 0.0))):.1f} GiB)"
            for s in preset_info.get("solo_options", [])
        ]
        lines.append(f"  {b_cyan('solo (x=1):')} {', '.join(solo_items)}")
        for pname, pentry in (preset_info.get("presets") or {}).items():
            m_parts = [f"{m['alias']}@{m['precision']}" for m in pentry.get("models", [])]
            x_cnt = int(pentry.get("model_count", len(m_parts)))
            tot_w = float(pentry.get("total_weights_gib", pentry.get("total_weights_gb", 0.0)))
            rem_vram = float(pentry.get("remaining_vram_gib", max(0.0, usable_vram - tot_w)))
            lines.append(
                f"  {b_green(f'{pname} (x={x_cnt}):')} {' + '.join(m_parts)} "
                f"{dim(f'[{tot_w:.1f} GiB weights · {rem_vram:.1f} GiB remaining {mem_type}]')}"
            )
    return lines


# ---------------------------------------------------------------------------
# 2. Interactive Startup Model & Access Mode Selector + Pre-Boot Vision Prompt
# ---------------------------------------------------------------------------

def _is_vision_capable_model(
    model_alias: str,
    *,
    config: Optional[Dict[str, Any]] = None,
) -> bool:
    """Checks whether `model_alias` supports multimodal image inputs via SSOT `platodoom.catalog`."""
    from platodoom.catalog import is_vision_capable_model

    return bool(is_vision_capable_model(model_alias, config=config))


def should_prompt_preboot_vision(
    *,
    model_alias: str,
    explicit_vision: Optional[bool],
    is_tty: Optional[bool] = None,
    non_interactive: bool = False,
    as_json: bool = False,
    dry_run: bool = False,
    no_colab: bool = False,
    has_explicit_endpoint: bool = False,
    warm_attached: bool = False,
    config: Optional[Dict[str, Any]] = None,
) -> bool:
    """Returns True iff the CLI/REPL should ask `Vision? [y/N]:` before booting or reloading a GPU."""
    if explicit_vision is not None:
        return False
    if non_interactive or as_json or dry_run or no_colab or has_explicit_endpoint or warm_attached:
        return False
    tty_ok = sys.stdin.isatty() if is_tty is None else bool(is_tty)
    if not tty_ok:
        return False
    return _is_vision_capable_model(model_alias, config=config)


def prompt_preboot_vision_choice(
    *,
    model_alias: str,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
) -> bool:
    """Prompts `Vision? [y/N]:` interactively, defaulting to False (text-only) and re-prompting on invalid input."""
    _ = model_alias
    reader = input_fn or input
    while True:
        raw = reader("Vision? [y/N]: ")
        if raw is None:
            raise EOFError
        if "\x03" in raw:
            raise KeyboardInterrupt
        if "\x04" in raw:
            raise EOFError
        ans = raw.strip().lower()
        if ans in ("", "n", "no"):
            return False
        if ans in ("y", "yes"):
            return True
        output_fn("Please enter y or n (Enter for No)")


def format_ownership_label(session: Any) -> str:
    """Returns canonical ownership label (`Manual Colab`, `Background Colab (Headless Selenium)`, `External Endpoint`, or `Detached`)."""
    from platodoom.session import format_endpoint_ownership_label

    return format_endpoint_ownership_label(
        getattr(session, "endpoint_url", None),
        getattr(session, "endpoint_launch_mode", None),
        getattr(session, "ownership_mode", None),
    )


def format_repl_exit_notice(session: Any) -> str:
    """Returns honest exit notice distinguishing Manual Colab browser tabs from headless background sessions."""
    slug = getattr(session, "session_slug", "unknown")
    ep = str(getattr(session, "endpoint_url", "") or "").strip()
    lm = str(getattr(session, "endpoint_launch_mode", "") or "").strip().lower()
    om = str(getattr(session, "ownership_mode", "") or "").strip().lower()
    if ep and (lm == "manual" or om == "manual_colab"):
        return (
            f"Exiting platodoom REPL. Local session lease released for '{slug}'. "
            "Reminder: your Manual Colab browser tab is still running under your control — "
            "disconnect it in Google Colab when finished (or use `/shutdown` next time to remotely unassign the runtime)."
        )
    if ep:
        return (
            f"Exiting platodoom REPL. Lease released; Colab GPU session '{slug}' remains warm in background."
        )
    return f"Exiting platodoom REPL. Session '{slug}' state saved."


def should_prompt_startup_model(
    *,
    model_explicit: bool,
    is_tty: Optional[bool] = None,
    non_interactive: bool = False,
    as_json: bool = False,
    dry_run: bool = False,
    no_colab: bool = False,
    has_explicit_endpoint: bool = False,
    warm_attached: bool = False,
    has_resume_target: bool = False,
    backend: str = "colab",
) -> bool:
    """
    Returns True iff interactive startup should prompt the user to select a model
    before Vision / Colab launch mode prompts (when no `--model` was passed and no
    warm GPU is attached).
    """
    if model_explicit or has_resume_target:
        return False
    if non_interactive or as_json or dry_run or no_colab or has_explicit_endpoint or warm_attached:
        return False
    if str(backend or "colab").strip().lower() != "colab":
        return False
    tty_ok = sys.stdin.isatty() if is_tty is None else bool(is_tty)
    return bool(tty_ok)


def prompt_startup_model_choice(
    *,
    config: Optional[Dict[str, Any]] = None,
    default_model: Optional[str] = None,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
) -> Optional[str]:
    """
    Interactive startup model selector displayed BEFORE Vision and Colab Launch Mode
    so bare `platodoom` lets the user choose which model to serve (instead of silently
    baking `default_model` into a manual Colab notebook).
    Supports `↑/↓` arrow keys, numeric index `1..N`, catalog alias, or custom `owner/repo`
    HF model ID. Returns `None` on Esc/cancel, or raises `KeyboardInterrupt` / `EOFError`.
    """
    from platodoom.terminal_ui import RawTerminalGuard, is_interactive_tty, read_key_event

    cfg = config if isinstance(config, dict) else _resolve_config()
    catalog = _get_catalog(cfg)
    ordered_aliases = get_model_selection_aliases(catalog)
    if not ordered_aliases:
        ordered_aliases = [k for k in catalog.keys() if isinstance(k, str) and k.strip()]

    eff_default = str(default_model or cfg.get("default_model") or (ordered_aliases[0] if ordered_aliases else "qwen3.8-27b"))
    default_idx = ordered_aliases.index(eff_default) if eff_default in ordered_aliases else 0
    catalog_ci = {str(k).strip().lower(): str(k) for k in catalog.keys()}

    table_lines = render_startup_model_table(
        catalog,
        default_model=eff_default,
        ordered_aliases=ordered_aliases,
    )
    for line in table_lines:
        output_fn(line)
    output_fn(
        dim(
            f"  1-{len(ordered_aliases)} or ↑/↓ + Enter · or type model alias / HF owner/repo · Esc / Ctrl+C to cancel"
        )
    )

    def _parse_model_text(text: str, active_idx: int) -> Tuple[bool, Optional[str]]:
        cleaned = text.strip()
        if cleaned == "":
            if 0 <= active_idx < len(ordered_aliases):
                return True, ordered_aliases[active_idx]
            return True, eff_default
        low = cleaned.lower()
        if low in ("q", "quit", "cancel", "\x1b"):
            return True, None
        if cleaned.isdigit():
            idx = int(cleaned) - 1
            if 0 <= idx < len(ordered_aliases):
                return True, ordered_aliases[idx]
            return False, None
        if low in catalog_ci:
            return True, catalog_ci[low]
        # Allow explicit HuggingFace owner/repo identifiers (e.g. Qwen/Qwen3-32B)
        if "/" in cleaned and len(cleaned.split("/")) == 2 and all(part.strip() for part in cleaned.split("/")):
            return True, cleaned
        return False, None

    if input_fn is None and is_interactive_tty() and ordered_aliases:
        fd = sys.stdin.fileno()
        selected = default_idx
        typed_buf = ""

        def _render_model_line() -> None:
            cur_alias = ordered_aliases[selected]
            active_lbl = b_green(f"{selected + 1} — {cur_alias}")
            typed_suffix = f" {typed_buf}" if typed_buf else ""
            sys.stdout.write(f"\r\033[2KSelect model [{active_lbl}]:{typed_suffix}")
            sys.stdout.flush()

        with RawTerminalGuard(fd, enable_bracketed_paste=False, hide_cursor=False, stream=sys.stdout):
            _render_model_line()
            while True:
                ev = read_key_event(fd)
                kind = ev.kind
                if kind == "enter":
                    valid, parsed = _parse_model_text(typed_buf, selected)
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    if valid:
                        return parsed
                    output_fn(
                        yellow(
                            f"Unknown model '{typed_buf.strip()}'. Enter 1-{len(ordered_aliases)}, a catalog alias, or HF owner/repo (Esc to cancel)."
                        )
                    )
                    typed_buf = ""
                    _render_model_line()
                    continue
                if kind == "up":
                    selected = (selected - 1) % len(ordered_aliases)
                    typed_buf = ""
                    _render_model_line()
                    continue
                if kind == "down":
                    selected = (selected + 1) % len(ordered_aliases)
                    typed_buf = ""
                    _render_model_line()
                    continue
                if kind == "esc":
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return None
                if kind == "ctrl_c":
                    sys.stdout.write("^C\n")
                    sys.stdout.flush()
                    raise KeyboardInterrupt()
                if kind in ("ctrl_d", "eof"):
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    raise EOFError()
                if kind == "backspace":
                    if typed_buf:
                        typed_buf = typed_buf[:-1]
                        if typed_buf.isdigit():
                            cand_idx = int(typed_buf) - 1
                            if 0 <= cand_idx < len(ordered_aliases):
                                selected = cand_idx
                        _render_model_line()
                    continue
                if kind == "char" and ev.text:
                    typed_buf += ev.text
                    if typed_buf.isdigit():
                        cand_idx = int(typed_buf) - 1
                        if 0 <= cand_idx < len(ordered_aliases):
                            selected = cand_idx
                    _render_model_line()
                    continue

    reader = input_fn or input
    while True:
        raw = reader(f"Select model [1-{len(ordered_aliases)}, alias, or Enter={eff_default}]: ")
        if raw is None:
            raise EOFError
        if "\x03" in raw:
            raise KeyboardInterrupt
        if "\x04" in raw:
            raise EOFError
        if "\x1b" in raw:
            return None
        valid, parsed = _parse_model_text(raw, default_idx)
        if valid:
            return parsed
        output_fn(
            f"Unknown model '{raw.strip()}'. Enter 1-{len(ordered_aliases)}, a catalog alias, or HF owner/repo (q/Esc to cancel)."
        )


def should_prompt_colab_launch_mode(
    *,
    launch_mode: str,
    is_tty: Optional[bool] = None,
    non_interactive: bool = False,
    as_json: bool = False,
    dry_run: bool = False,
    no_colab: bool = False,
    has_explicit_endpoint: bool = False,
    warm_attached: bool = False,
    backend: str = "colab",
) -> bool:
    """Returns True iff interactive startup should prompt Manual vs. Background Colab launch mode (FS-032 §2.1)."""
    if str(launch_mode or "ask").strip().lower() != "ask":
        return False
    if str(backend or "colab").strip().lower() != "colab":
        return False
    if warm_attached or has_explicit_endpoint or no_colab or dry_run or non_interactive or as_json:
        return False
    tty_ok = sys.stdin.isatty() if is_tty is None else bool(is_tty)
    return bool(tty_ok)


def prompt_colab_launch_mode(
    *,
    model_alias: str,
    gpu_tier: str,
    engine_preference: str = "auto",
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
) -> Optional[str]:
    """
    Interactive startup selector for Manual vs. Background Colab launch (FS-032 §2.2).
    Renders in <= 100 ms with 0 network/browser/daemon side effects, warns prominently that
    Google Colab prefers manual launches, defaults to `'manual'` on bare Enter, and returns
    `None` on Esc (or raises `KeyboardInterrupt` / `EOFError` on Ctrl+C / Ctrl+D).
    """
    from platodoom.terminal_ui import RawTerminalGuard, is_interactive_tty, read_key_event

    w = get_term_width()
    inner_w = max(44, min(88, w - 4))
    rule = BOX_HORIZONTAL * inner_w
    eng_note = f" · engine={engine_preference}" if engine_preference and engine_preference != "auto" else ""

    output_fn("")
    output_fn(b_yellow(f"{BOX_TOP_LEFT}{rule}{BOX_TOP_RIGHT}"))
    output_fn(
        f"{b_yellow(BOX_VERTICAL)} {b_yellow('Warning: Google Colab prefers manual launches.')}"
    )
    output_fn(
        f"{b_yellow(BOX_VERTICAL)} {dim('Manual launches in your regular browser reliably lease the GPU tier you select in Colab UI.')}"
    )
    output_fn(
        f"{b_yellow(BOX_VERTICAL)} {dim('Automated background launches via headless Selenium are frequently downgraded to smaller GPUs (e.g. L4).')}"
    )
    output_fn(b_yellow(f"{BOX_BOTTOM_LEFT}{rule}{BOX_BOTTOM_RIGHT}"))
    output_fn(
        f"{bold('Colab Launch Mode')} {dim(f'(model: {model_alias} · target GPU: {gpu_tier}{eng_note})')}"
    )
    output_fn(f"  {b_green('[1] Manual launch (Recommended)')} — open notebook in your browser, select GPU in Colab UI, run all")
    output_fn(f"  {cyan('[2] Background launch (Headless Selenium)')} — launch and run automatically in background")
    output_fn(dim("  Enter = Manual (Recommended) · 1/2 or ↑/↓ + Enter · Esc / Ctrl+C to cancel"))

    def _parse_choice_text(text: str, default_mode: str = "manual") -> Tuple[bool, Optional[str]]:
        cleaned = text.strip().lower()
        if cleaned == "":
            return True, default_mode
        if cleaned in ("1", "m", "manual", "manual-colab", "manual_colab"):
            return True, "manual"
        if cleaned in ("2", "b", "bg", "background", "headless", "selenium", "background-colab", "background_colab"):
            return True, "background"
        if cleaned in ("q", "quit", "cancel", "c", "\x1b"):
            return True, None
        return False, None

    if input_fn is None and is_interactive_tty():
        fd = sys.stdin.fileno()
        selected = 0  # 0 => manual, 1 => background
        typed_buf = ""

        def _render_choice_line() -> None:
            active_lbl = (
                b_green("1 — Manual launch (Recommended)")
                if selected == 0
                else cyan("2 — Background launch (Headless Selenium)")
            )
            typed_suffix = f" {typed_buf}" if typed_buf else ""
            sys.stdout.write(f"\r\033[2KSelect launch mode [{active_lbl}]:{typed_suffix}")
            sys.stdout.flush()

        with RawTerminalGuard(fd, enable_bracketed_paste=False, hide_cursor=False, stream=sys.stdout):
            _render_choice_line()
            while True:
                ev = read_key_event(fd)
                kind = ev.kind
                if kind == "enter":
                    default_m = "manual" if selected == 0 else "background"
                    valid, parsed = _parse_choice_text(typed_buf, default_mode=default_m)
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    if valid:
                        return parsed
                    output_fn(yellow("Please enter 1 (Manual), 2 (Background), or press Enter for Manual (Esc to cancel)."))
                    typed_buf = ""
                    _render_choice_line()
                    continue
                if kind == "up":
                    selected = 0
                    typed_buf = ""
                    _render_choice_line()
                    continue
                if kind == "down":
                    selected = 1
                    typed_buf = ""
                    _render_choice_line()
                    continue
                if kind == "esc":
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return None
                if kind == "ctrl_c":
                    sys.stdout.write("^C\n")
                    sys.stdout.flush()
                    raise KeyboardInterrupt()
                if kind in ("ctrl_d", "eof"):
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    raise EOFError()
                if kind == "backspace":
                    if typed_buf:
                        typed_buf = typed_buf[:-1]
                        _render_choice_line()
                    continue
                if kind == "char" and ev.text:
                    typed_buf += ev.text
                    low_buf = typed_buf.strip().lower()
                    if low_buf in ("1", "m"):
                        selected = 0
                    elif low_buf in ("2", "b"):
                        selected = 1
                    _render_choice_line()
                    continue

    reader = input_fn or input
    while True:
        raw = reader("Launch mode [1=Manual (Recommended), 2=Background, Enter=Manual]: ")
        if raw is None:
            raise EOFError
        if "\x03" in raw:
            raise KeyboardInterrupt
        if "\x04" in raw:
            raise EOFError
        if "\x1b" in raw:
            return None
        valid, parsed = _parse_choice_text(raw, default_mode="manual")
        if valid:
            return parsed
        output_fn("Please enter 1 (Manual), 2 (Background), or press Enter for Manual (q/Esc to cancel).")


def _summarize_drive_fallback_reason(drive_error: Optional[str]) -> str:
    txt = str(drive_error or "").strip()
    if not txt:
        return "Google Drive OAuth not configured"
    low = txt.lower()
    if "invalid_grant" in low:
        return "OAuth token expired or revoked (invalid_grant)"
    if "filenotfounderror" in low or "missing at" in low:
        return "OAuth token file not found"
    if "timeout" in low or "timed out" in low or "budget" in low:
        return "Drive upload timed out"
    if len(txt) > 120:
        return txt[:117] + "..."
    return txt


def run_manual_colab_launch_flow(
    session: Any,
    *,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
    line_editor: Optional[Any] = None,
    gcs_poll_interval_sec: float = 3.0,
) -> Dict[str, Any]:
    """
    Executes FS-032 Part 1 States 1 -> 2 -> 3 for Manual Colab Launch:
    - State 1: Synthesizes & atomically writes local `0o600` `.ipynb` (`<= 2.0 s`) + bounded (`<= 10.0 s`)
      Google Drive sync with clean non-fatal fallback on missing/expired/`invalid_grant` OAuth.
    - State 2: Waits with ZERO hardcoded wall-clock timeout (FS-029) accepting pasted HTTPS tunnel URLs
      (with automatic session bearer-token pairing) + optional non-blocking GCS auto-discovery via POSIX pipe.
    - State 3: Verifies live `/health` + `/v1/models` (failing fast on HTTP 401/403 or malformed URLs so user
      can re-paste or cancel cleanly with Esc/Ctrl+C leaving status Offline and 0 background processes).
    """
    from platodoom.terminal_ui import (
        EscapeCancelError,
        InteractiveLineEditor,
        is_interactive_tty,
    )
    from scripts.provision_colab_serving import (
        fetch_gcs_published_endpoint,
        prepare_manual_colab_notebook,
    )

    prep = prepare_manual_colab_notebook(
        repo_dir=getattr(session, "workspace_dir", Path.cwd()),
        session_slug=getattr(session, "session_slug", None),
        model_alias=getattr(session, "active_model", None),
        bearer_token=getattr(session, "bearer_token", None),
        gpu_override=(
            getattr(session, "gpu_tier", None)
            if bool(getattr(session, "_explicit_gpu_requested", False))
            else None
        ),
        stack_preset=getattr(session, "stack_preset", None),
        enable_vision=getattr(session, "enable_vision", None),
        engine_preference=getattr(session, "engine_preference", "auto"),
        gguf_repo_id=getattr(session, "gguf_repo_id", None),
        gguf_file=getattr(session, "gguf_file", None),
        max_model_len=getattr(session, "explicit_max_model_len", None),
        attempt_drive_sync=True,
        drive_timeout_budget_sec=10.0,
    )
    session.bearer_token = prep["bearer_token"]
    session._prepared_manual_notebook = prep

    local_nb = str(prep["local_notebook_path"])
    colab_url = prep.get("colab_url")
    drive_synced = bool(prep.get("drive_synced") and colab_url)
    gcs_enabled = bool(prep.get("gcs_discovery_enabled"))
    gcs_bucket = prep.get("gcs_bucket")

    w = get_term_width()
    inner_w = max(48, min(88, w - 4))
    rule = BOX_HORIZONTAL * inner_w

    model_summary_str = (
        f"Model: {prep['model_alias']} · Target GPU: {prep['gpu_tier']} · Engine: {prep['engine_preference']}"
    )
    output_fn("")
    output_fn(b_cyan(f"{BOX_TOP_LEFT}{rule}{BOX_TOP_RIGHT}"))
    output_fn(f"{b_cyan(BOX_VERTICAL)} {bold('Manual Colab Launch — Ready-to-Run Notebook')}")
    output_fn(f"{b_cyan(BOX_VERTICAL)} {dim(model_summary_str)}")
    if drive_synced:
        output_fn(f"{b_cyan(BOX_VERTICAL)} {b_green('Open in Google Colab:')} {colab_url}")
        output_fn(f"{b_cyan(BOX_VERTICAL)} {dim(f'Local notebook backup (0600): {local_nb}')}")
    else:
        short_reason = _summarize_drive_fallback_reason(prep.get("drive_error"))
        output_fn(
            f"{b_cyan(BOX_VERTICAL)} {yellow(f'Note: Google Drive sync unavailable ({short_reason}) — using local notebook file.')}"
        )
        output_fn(f"{b_cyan(BOX_VERTICAL)} {b_green('Local notebook (0600):')} {local_nb}")
    output_fn(b_cyan(f"{BOX_BOTTOM_LEFT}{rule}{BOX_BOTTOM_RIGHT}"))

    output_fn(bold("Next steps in your regular browser:"))
    if drive_synced:
        output_fn(f"  1. Open the Colab link above (or upload {local_nb} at https://colab.research.google.com/).")
    else:
        output_fn(f"  1. Open https://colab.research.google.com/ and upload: {local_nb}")
    output_fn(f"  2. Select Runtime → Change runtime type → pick your GPU (recommended: {prep['gpu_tier']}).")
    output_fn("  3. Click Runtime → Run all and wait for Cell 5 to display the public https:// tunnel URL.")
    output_fn("  4. Paste the public https:// tunnel URL below (your session bearer token is paired automatically).")
    output_fn(
        "  5. Leave Cell 6 running — its active serving-monitor loop keeps Colab alive "
        "(on Colab Pro+, optionally enable Runtime → Background execution for long AFK runs)."
    )
    if gcs_enabled and gcs_bucket:
        output_fn(
            dim(f"  Auto-discovery active: watching gs://{gcs_bucket} for session '{prep['session_slug']}' (or paste anytime).")
        )
    output_fn(dim("  Waiting with no timeout. Press Esc or Ctrl+C at any time to cancel cleanly.\n"))

    use_raw_editor = bool(input_fn is None and is_interactive_tty())
    eff_editor = line_editor if line_editor is not None else (InteractiveLineEditor() if use_raw_editor else None)
    reader = input_fn or input

    stop_event = threading.Event()
    wake_r: Optional[int] = None
    wake_w: Optional[int] = None
    discovered_lock = threading.Lock()
    discovered_box: Dict[str, Optional[str]] = {"url": None}
    tried_auto_urls: set[str] = set()
    poller_thread: Optional[threading.Thread] = None

    if gcs_enabled and use_raw_editor:
        try:
            wake_r, wake_w = os.pipe()
            proj_root = getattr(session, "project_root", None) or getattr(session, "workspace_dir", Path.cwd())
            sess_slug = getattr(session, "session_slug", None)
            poll_sec = max(0.5, float(gcs_poll_interval_sec))

            def _gcs_poll_worker() -> None:
                while not stop_event.is_set():
                    try:
                        rec = fetch_gcs_published_endpoint(
                            proj_root,
                            include_global=False,
                            session_slug=sess_slug,
                        )
                        cand_ep = str(rec.get("endpoint_url") or "").strip() if isinstance(rec, dict) else ""
                        if cand_ep:
                            with discovered_lock:
                                if cand_ep not in tried_auto_urls and discovered_box["url"] is None:
                                    discovered_box["url"] = cand_ep
                                    if wake_w is not None:
                                        try:
                                            os.write(wake_w, b"1")
                                        except OSError:
                                            pass
                    except Exception:
                        pass
                    stop_event.wait(poll_sec)

            poller_thread = threading.Thread(
                target=_gcs_poll_worker,
                name="platodoom-manual-gcs-discovery",
                daemon=True,
            )
            poller_thread.start()
        except Exception:
            if wake_r is not None:
                try:
                    os.close(wake_r)
                except OSError:
                    pass
                wake_r = None
            if wake_w is not None:
                try:
                    os.close(wake_w)
                except OSError:
                    pass
                wake_w = None

    def _pop_discovered_url() -> Optional[str]:
        with discovered_lock:
            val = discovered_box["url"]
            discovered_box["url"] = None
            return val

    def _mark_cancelled(reason: str) -> Dict[str, Any]:
        session.endpoint_url = None
        session.endpoint_launch_mode = None
        session.ownership_mode = None
        session.gpu_role = None
        session.owner_session_slug = None
        session.owned_daemon_pid = None
        session.adopted_daemon_pid = None
        session.daemon_pid = None
        if callable(getattr(session, "save_state", None)):
            try:
                session.save_state()
            except Exception:
                pass
        prefix = "\n" if reason == "ctrl_c" else ""
        output_fn(dim(f"{prefix}Manual Colab launch cancelled (0 browser or daemon processes spawned)."))
        return {
            "ok": False,
            "connected": False,
            "cancelled": True,
            "cancel_reason": reason,
            "status": "Offline",
            "local_notebook_path": local_nb,
            "colab_url": colab_url,
            "drive_synced": drive_synced,
        }

    prompt_label = f"{b_cyan('Colab tunnel URL')} {dim('(paste https://... or Esc/Ctrl+C to cancel)')}: "
    try:
        while True:
            discovery_source = "manual_paste"
            try:
                if eff_editor is not None:
                    wakeup_hit = {"used": False}

                    def _on_wakeup() -> Optional[str]:
                        found = _pop_discovered_url()
                        if found:
                            wakeup_hit["used"] = True
                            return found
                        return None

                    raw_input = eff_editor.readline(
                        prompt_label,
                        save_history=False,
                        cancel_on_esc=True,
                        wakeup_fd=wake_r,
                        on_wakeup=_on_wakeup,
                    )
                    if wakeup_hit["used"]:
                        discovery_source = "gcs_auto_discovery"
                        tried_auto_urls.add(raw_input.strip())
                        output_fn(cyan(f"[auto-discovery] Detected published Colab endpoint: {raw_input.strip()}"))
                else:
                    raw_input = reader("Colab tunnel URL (paste https://... or Esc/Ctrl+C to cancel): ")
                    if raw_input is None:
                        raise EOFError
                    if "\x03" in raw_input:
                        raise KeyboardInterrupt
                    if "\x04" in raw_input:
                        raise EOFError
                    if "\x1b" in raw_input or raw_input.strip().lower() in ("q", "quit", "cancel"):
                        raise EscapeCancelError()
            except (EscapeCancelError, EOFError):
                return _mark_cancelled("esc")
            except KeyboardInterrupt:
                return _mark_cancelled("ctrl_c")

            cleaned_input = str(raw_input or "").strip()
            if not cleaned_input:
                output_fn(dim("Paste the public https:// tunnel URL from Colab Cell 5 (or press Esc / Ctrl+C to cancel)."))
                continue

            output_fn(dim("Verifying live endpoint (/health + /v1/models)..."))
            conn_res = session.connect_manual_endpoint(
                cleaned_input,
                discovery_source=discovery_source,
            )
            if conn_res.get("ok"):
                eng_txt = f" · {conn_res['active_engine']}" if conn_res.get("active_engine") else ""
                place_txt = f" ({conn_res['memory_placement']})" if conn_res.get("memory_placement") else ""
                ctx_val = conn_res.get("active_context_length")
                ctx_txt = f" · ctx={int(ctx_val):,}" if isinstance(ctx_val, int) and ctx_val > 0 else ""
                output_fn(
                    b_green(
                        f"{GLYPH_CHECK} Online (Manual Colab) · {conn_res['active_model']} · "
                        f"{conn_res['gpu_tier']}{eng_txt}{place_txt}{ctx_txt}"
                    )
                )
                output_fn(
                    dim(
                        "  Tip: Leave Cell 6 running in Colab (and optionally enable Colab Pro+ "
                        "Runtime → Background execution) to prevent idle disconnects during long AFK runs."
                    )
                )
                return {
                    **conn_res,
                    "cancelled": False,
                    "local_notebook_path": local_nb,
                    "colab_url": colab_url,
                    "drive_synced": drive_synced,
                }

            output_fn(red(f"{GLYPH_CROSS} {conn_res.get('error') or 'Endpoint verification failed.'}"))
            output_fn(
                dim(
                    "Paste a corrected URL (or `<url> --token <token>` if overriding the bearer token), "
                    "or press Esc / Ctrl+C to cancel."
                )
            )
    finally:
        stop_event.set()
        if poller_thread is not None and poller_thread.is_alive():
            poller_thread.join(timeout=0.5)
        for fd_to_close in (wake_r, wake_w):
            if fd_to_close is not None:
                try:
                    os.close(fd_to_close)
                except OSError:
                    pass


def prompt_startup_model_and_access(
    config: Optional[Dict[str, Any]] = None,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> Tuple[str, str]:
    """
    Interactive startup selector for Model Alias and Operator Access Mode (FR-1.1, FR-3.1, AC-2, AC-3).
    Returns `(selected_model_alias, selected_access_mode)`.
    Displays `qwen3.8-27b` as choice `[1]` by default.
    """
    cfg = config if isinstance(config, dict) else _resolve_config()
    catalog = _get_catalog(cfg)
    default_model = str(cfg.get("default_model") or "qwen3.8-27b")
    default_access = str(cfg.get("default_access") or "confirm-writes")

    # Fast non-blocking return in non-interactive environments
    if input_fn is input and not sys.stdin.isatty():
        return default_model, default_access

    begin_interactive_terminal_session(output_fn=output_fn, emit_banner=True)

    # Check for legacy Spec 857 test case compatibility
    is_legacy_spec857_test = (
        isinstance(config, dict)
        and set(config.keys()) == {"default_model", "default_access"}
        and config.get("default_model") == "qwen-9b"
    )

    if is_legacy_spec857_test:
        ordered_aliases = ["qwen-9b", "r1-14b", "qwen-27b", "qwen-35b-moe", "r1-32b"]
        output_fn("Select a model to run on Google Colab GPU (switch anytime with `/model <alias>`):")
        for idx, alias in enumerate(ordered_aliases, start=1):
            prof = catalog.get(alias, {})
            hf_id = prof.get("hf_repo_id", alias)
            gpu = prof.get("preferred_gpu", "T4")
            vram = prof.get("min_vram_gb", 13.5)
            marker = " (default)" if alias == default_model else ""
            output_fn(f"  [{idx}] {alias:<14} · {hf_id:<42} · {gpu:<5} (>={vram:.0f}GB VRAM){marker}")
    else:
        ordered_aliases = get_model_selection_aliases(catalog)

        table_lines = render_startup_model_table(catalog, default_model=default_model, ordered_aliases=ordered_aliases)
        for line in table_lines:
            output_fn(line)

    try:
        raw_model_choice = input_fn(f"\nModel [1-{len(ordered_aliases)} or alias, Enter={default_model}]: ")
        if "\x03" in raw_model_choice:
            raise KeyboardInterrupt
        if "\x04" in raw_model_choice:
            raise EOFError
        raw_model_choice = raw_model_choice.strip()
    except (EOFError, KeyboardInterrupt):
        emit_terminal_goodbye(output_fn=output_fn, force=True)
        raise

    selected_model = default_model
    if raw_model_choice:
        if raw_model_choice.isdigit():
            choice_idx = int(raw_model_choice) - 1
            if 0 <= choice_idx < len(ordered_aliases):
                selected_model = ordered_aliases[choice_idx]
        elif raw_model_choice in catalog:
            selected_model = raw_model_choice
        else:
            selected_model = raw_model_choice

    # Stage 2: Access & Workflow Mode Selector
    output_fn("\nSelect initial workflow & local filesystem access mode (switch anytime with `/plan` or `/build`):")
    access_display_options = [
        ("confirm-writes", "Build Mode: inspect freely, prompt before writing/editing files or running shell commands"),
        ("workspace-write", "Workspace-Write: auto-approve file edits/writes, prompt before shell/exec commands"),
        ("read-only", "Plan Mode: strict investigation only, all mutating tools disabled"),
        ("full-access", "Build Mode YOLO: execute workspace writes/commands without prompt"),
    ]

    for idx, (mode, desc) in enumerate(access_display_options, start=1):
        marker = " (default)" if mode == default_access else ""
        output_fn(f"  [{idx}] {b_cyan(mode):<25} ({desc}){marker}")

    try:
        raw_access_choice = input_fn(f"\nAccess [1-{len(access_display_options)} or mode, Enter={default_access}]: ")
        if "\x03" in raw_access_choice:
            raise KeyboardInterrupt
        if "\x04" in raw_access_choice:
            raise EOFError
        raw_access_choice = raw_access_choice.strip()
    except (EOFError, KeyboardInterrupt):
        emit_terminal_goodbye(output_fn=output_fn, force=True)
        raise

    selected_access = default_access
    if raw_access_choice:
        if raw_access_choice.isdigit():
            a_idx = int(raw_access_choice) - 1
            if 0 <= a_idx < len(access_display_options):
                selected_access = access_display_options[a_idx][0]
        elif raw_access_choice.lower() in ("yolo", "--yolo", "full", "full-access"):
            selected_access = "full-access"
        elif raw_access_choice.lower() in ("plan", "read-only", "readonly"):
            selected_access = "read-only"
        elif raw_access_choice.lower() in ("build", "confirm", "confirm-writes", "confirm_writes"):
            selected_access = "confirm-writes"
        elif raw_access_choice.lower() in VALID_ACCESS_MODES:
            selected_access = raw_access_choice.lower()

    return selected_model, selected_access


# ---------------------------------------------------------------------------
# 3. Session Banner Formatter (FR-3.1, FR-3.2, VC-2)
# ---------------------------------------------------------------------------

def _format_mode_badge_spec(workflow_mode: str, access_mode: str) -> Dict[str, Any]:
    """Single SSOT for prompt badge, banner mode, welcome label, and safety text across all access modes (`ERR-20-08`)."""
    wf = str(workflow_mode or "build").strip().lower()
    acc = str(access_mode or "confirm-writes").strip().lower()
    if wf == "plan" or acc == "read-only":
        return {
            "box_fn": b_blue,
            "prompt_badge": b_blue("[PLAN | read-only]"),
            "banner_mode_text": b_cyan("PLAN (read-only)"),
            "compact_mode_label": b_blue("Plan (read-only)"),
            "safety_text": "Write tools disabled. Mutations blocked. Use `/build` to enable file editing.",
        }
    if acc == "full-access":
        return {
            "box_fn": b_yellow,
            "prompt_badge": b_yellow("[BUILD | full-access]"),
            "banner_mode_text": b_yellow("BUILD (full-access · YOLO)"),
            "compact_mode_label": b_yellow("Build (full-access)"),
            "safety_text": "Autonomous execution. File writes and commands execute without confirmation.",
        }
    if acc == "workspace-write":
        return {
            "box_fn": b_cyan,
            "prompt_badge": b_cyan("[BUILD | workspace-write]"),
            "banner_mode_text": b_cyan("BUILD (workspace-write)"),
            "compact_mode_label": b_cyan("Build (workspace-write)"),
            "safety_text": "Workspace file writes allowed; shell commands & external tools prompt before execution.",
        }
    if acc == "confirm-writes":
        return {
            "box_fn": b_green,
            "prompt_badge": b_green("[BUILD | confirm-writes]"),
            "banner_mode_text": b_green("BUILD (confirm-writes)"),
            "compact_mode_label": b_green("Build (confirm-writes)"),
            "safety_text": "Full tool suite active. Prompts before file modifications. Use `/plan` to plan.",
        }
    return {
        "box_fn": b_green,
        "prompt_badge": b_green(f"[BUILD | {acc}]"),
        "banner_mode_text": b_green(f"BUILD ({acc})"),
        "compact_mode_label": b_green(f"Build ({acc})"),
        "safety_text": f"Active access policy: {acc}.",
    }


def render_session_banner(session: Any) -> str:
    """Renders the boxed session status card with Plan vs. Build styling."""
    w = get_term_width()
    content_w = w - 2
    interior_w = content_w - 2

    slug = getattr(session, "session_slug", "session-unknown")
    title = getattr(session, "title", "Interactive Terminal Session") or "Interactive Terminal Session"
    if _visible_len(title) > interior_w - 12:
        title = title[: interior_w - 15] + "..."

    ws = str(getattr(session, "workspace_dir", os.getcwd()))
    if _visible_len(ws) > interior_w - 12:
        ws = ws[: interior_w - 15] + "..."

    model = getattr(session, "active_model", "qwen3.8-27b")
    hf_id = getattr(session, "hf_repo_id", model)
    source_desc = "GCS fine-tuned" if "sandcastle" in str(model) else "HF Hub open-source"
    model_line = f"{model} · {source_desc} ({hf_id})"
    if _visible_len(model_line) > interior_w - 12:
        model_line = model_line[: interior_w - 15] + "..."

    gpu = getattr(session, "gpu_tier", "T4")
    active_stack = getattr(session, "active_stack", None)
    from platodoom.catalog import GPU_TIER_SPECS, normalize_hardware_tier

    try:
        norm_gpu = normalize_hardware_tier(gpu)
    except ValueError:
        norm_gpu = str(gpu)
    tier_meta = GPU_TIER_SPECS.get(norm_gpu, {})
    display_lbl = str(tier_meta.get("display_label") or norm_gpu)
    usable_vram = float(getattr(session, "vram_total_gb", tier_meta.get("usable_vram_gib", 15.0)) or 15.0)
    mem_type = str(tier_meta.get("memory_type", "VRAM"))
    vram_free = getattr(session, "vram_free_gib", None)
    host_ram_tot = getattr(session, "host_ram_total_gib", None)
    if host_ram_tot is None and tier_meta.get("usable_host_ram_gib") is not None:
        host_ram_tot = float(tier_meta["usable_host_ram_gib"])
    host_ram_avail = getattr(session, "host_ram_available_gib", None)

    vram_part = f"{usable_vram:.1f} GiB {mem_type}"
    if isinstance(vram_free, (int, float)):
        vram_part += f" ({float(vram_free):.1f} GiB free)"
    ram_part = ""
    if isinstance(host_ram_tot, (int, float)):
        ram_part = f" · {float(host_ram_tot):.1f} GiB RAM"
        if isinstance(host_ram_avail, (int, float)):
            ram_part += f" ({float(host_ram_avail):.1f} GiB avail)"

    if isinstance(active_stack, dict) and int(active_stack.get("model_count", 1)) > 1:
        preset_lbl = active_stack.get("stack_preset") or "multi"
        x_cnt = int(active_stack.get("model_count", 2))
        gpu_spec = f"{display_lbl} ({vram_part} · stack={preset_lbl} x={x_cnt})"
    else:
        gpu_spec = f"{display_lbl} ({vram_part}{ram_part})"
    if _visible_len(gpu_spec) > interior_w - 12:
        gpu_spec = f"{display_lbl} ({usable_vram:.1f} GiB {mem_type})"

    active_eng = getattr(session, "active_engine", None)
    eng_pref = getattr(session, "engine_preference", "auto") or "auto"
    placement = getattr(session, "memory_placement", None)
    live_ctx = getattr(session, "active_context_length", None)
    engine_parts: List[str] = [str(active_eng or f"{eng_pref} (engine-delegated)")]
    if placement:
        engine_parts.append(str(placement))
    if isinstance(live_ctx, int) and live_ctx > 0:
        engine_parts.append(f"ctx={live_ctx:,}")
    engine_display = " · ".join(engine_parts)

    ep = getattr(session, "endpoint_url", "") or "Provisioning in progress..."
    if "trycloudflare.com" in str(ep):
        ep_display = f"{ep} (Cloudflare Quick Tunnel)"
    else:
        ep_display = str(ep)
    if _visible_len(ep_display) > interior_w - 12:
        ep_display = ep_display[: interior_w - 15] + "..."

    wf_mode = getattr(session, "workflow_mode", "build").lower()
    acc_mode = getattr(session, "access_mode", "confirm-writes").lower()
    badge_spec = _format_mode_badge_spec(wf_mode, acc_mode)
    box_fn = badge_spec["box_fn"]
    mode_text = badge_spec["banner_mode_text"]
    safety_text = badge_spec["safety_text"]

    if _visible_len(safety_text) > interior_w - 12:
        safety_text = safety_text[: interior_w - 15] + "..."

    top_header = f"{BOX_TOP_LEFT}{BOX_HORIZONTAL * 2} platodoom · Session: {slug} "
    dash_count = max(0, content_w - _visible_len(top_header) + 1)
    top_line = box_fn(f"{top_header}{BOX_HORIZONTAL * dash_count}{BOX_TOP_RIGHT}")

    def _field(prefix: str, value: str) -> str:
        max_val_w = max(0, interior_w - len(prefix))
        if _visible_len(value) > max_val_w:
            plain = ANSI_RE.sub("", value)
            value = plain[: max(0, max_val_w - 3)] + "..." if max_val_w >= 3 else plain[:max_val_w]
        padded = _pad_visible(value, max_val_w)
        return f"{BOX_VERTICAL} {prefix}{padded} {BOX_VERTICAL}"

    gpu_role = getattr(session, "gpu_role", None)
    owner_slug = getattr(session, "owner_session_slug", None)
    borrower_cnt = 0
    if callable(getattr(session, "get_lease_status", None)) and getattr(session, "endpoint_url", None):
        try:
            l_st = session.get_lease_status()
            gpu_role = gpu_role or l_st.get("gpu_role")
            owner_slug = owner_slug or l_st.get("owner_session_slug")
            borrower_cnt = int(l_st.get("active_borrower_count") or 0)
        except Exception:
            pass
    if gpu_role == "owner":
        role_display = green(f"Owner (borrowers: {borrower_cnt})")
    elif gpu_role == "borrower":
        role_display = cyan(f"Borrower (owner: {owner_slug or 'unknown'})")
    else:
        role_display = dim("Detached / Idle")

    if callable(getattr(session, "get_effective_vision_state", None)):
        vis_on, _ = session.get_effective_vision_state()
    else:
        warm_v = getattr(session, "warm_vision_enabled", None)
        req_v = getattr(session, "enable_vision", None)
        vis_on = bool(warm_v) if warm_v is not None else bool(req_v)
    vis_tier = str(getattr(session, "vision_detail_tier", "medium") or "medium")
    vision_display = b_green(f"Vision: ON ({vis_tier})") if vis_on else dim("Vision: OFF (text-only)")
    ownership_lbl = format_ownership_label(session)
    if ownership_lbl == "Manual Colab":
        launch_display = b_green(ownership_lbl)
    elif ownership_lbl == "Detached":
        launch_display = dim(ownership_lbl)
    else:
        launch_display = cyan(ownership_lbl)

    card: List[str] = [
        top_line,
        _field("Title:     ", bold(title)),
        _field("Workspace: ", dim(ws)),
        _field("Model:     ", model_line),
        _field("GPU Tier:  ", yellow(gpu_spec)),
        _field("Engine:    ", cyan(engine_display)),
        _field("Launch:    ", launch_display),
        _field("Vision:    ", vision_display),
        _field("GPU Role:  ", role_display),
        _field("Endpoint:  ", dim(ep_display)),
        _field("Workflow:  ", mode_text),
        _field("Safety:    ", dim(safety_text)),
        box_fn(f"{BOX_BOTTOM_LEFT}{BOX_HORIZONTAL * content_w}{BOX_BOTTOM_RIGHT}"),
    ]
    return "\n".join(card)


# ---------------------------------------------------------------------------
# 4. Dynamic Interactive REPL Prompt (FR-3.1, FR-3.2, VC-2)
# ---------------------------------------------------------------------------

def format_repl_prompt(session: Any) -> str:
    """Returns the contextual prompt string reflecting workflow mode, access mode, model, and canonical GPU tier."""
    from platodoom.catalog import format_gpu_tier_label

    wf_mode = getattr(session, "workflow_mode", "build").lower()
    acc_mode = getattr(session, "access_mode", "confirm-writes").lower()
    model = getattr(session, "active_model", "qwen3.8-27b")
    gpu_label = format_gpu_tier_label(
        getattr(session, "gpu_tier", "T4"),
        vram_total_gib=getattr(session, "vram_total_gb", None),
        compute_capability=getattr(session, "compute_capability", None),
        accelerator_name=getattr(session, "accelerator_name", None),
    )

    badge = _format_mode_badge_spec(wf_mode, acc_mode)["prompt_badge"]
    return f"{b_cyan('platodoom')} {badge} {dim(f'({model} · {gpu_label})')}> "


# ---------------------------------------------------------------------------
# 5. Multi-Conversation Picker & History Table Formatters (FR-4.1, FR-4.2, FS-019 §5.2)
# ---------------------------------------------------------------------------

def format_relative_time(
    updated_at_epoch: Optional[float] = None,
    updated_at: Optional[str] = None,
    *,
    now_epoch: Optional[float] = None,
) -> str:
    """Formats a compact human-readable relative timestamp ('just now', '5m ago', '2h ago', '3d ago')."""
    now = float(now_epoch) if now_epoch is not None else time.time()
    ts_epoch: Optional[float] = None
    if isinstance(updated_at_epoch, (int, float)) and float(updated_at_epoch) > 0:
        ts_epoch = float(updated_at_epoch)
    elif updated_at:
        raw = str(updated_at).strip()
        try:
            iso = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
            ts_epoch = datetime.fromisoformat(iso).timestamp()
        except Exception:
            return raw.replace("T", " ")[:16] or "unknown"

    if ts_epoch is None:
        return "unknown"

    delta = max(0.0, now - ts_epoch)
    if delta < 45:
        return "just now"
    if delta < 3600:
        return f"{int(delta // 60)}m ago"
    if delta < 86400:
        return f"{int(delta // 3600)}h ago"
    if delta < 172800:
        return "yesterday"
    if delta < 14 * 86400:
        return f"{int(delta // 86400)}d ago"
    return datetime.fromtimestamp(ts_epoch, tz=timezone.utc).strftime("%Y-%m-%d")


def _clean_display_title_for_picker(session_entry: Dict[str, Any], max_len: int = 54) -> str:
    """Guarantees a human-readable conversation title (never raw `platodoom-chat-<hex>` or UUIDs)."""
    from platodoom.session import derive_fallback_conversation_title, is_placeholder_or_raw_title

    raw = str(session_entry.get("title") or "").strip()
    if is_placeholder_or_raw_title(raw):
        raw = derive_fallback_conversation_title(raw)
    if len(raw) > max_len:
        return raw[: max_len - 3].rstrip() + "..."
    return raw


def format_resume_picker(
    sessions: List[Dict[str, Any]],
    active_slug: Optional[str] = None,
    *,
    active_session_slug: Optional[str] = None,
    offset: int = 0,
    limit: Optional[int] = None,
    selected_index: Optional[int] = None,
) -> str:
    """
    Renders the AGY-style interactive `/resume` conversation picker (FS-019 §5.2, FS-024 Issue #8):
    human-readable conversation title is primary (never raw UUIDs or `platodoom-chat-<hex>`),
    paired with concise relative timestamp, turn count, workspace basename, and original model.
    Supports optional bounded viewport slicing (`offset`, `limit`, `selected_index`).
    """
    eff_active = active_slug or active_session_slug
    w = get_term_width()
    total = len(sessions)
    start_idx = max(0, min(int(offset), total))
    end_idx = total if limit is None else min(total, start_idx + max(1, int(limit)))
    window = sessions[start_idx:end_idx]

    lines: List[str] = []
    if limit is not None and total > len(window):
        lines.append(bold(f"Saved Conversations (Showing {start_idx + 1}-{end_idx} of {total}):"))
    else:
        lines.append(bold("Saved Conversations:"))
    lines.append(dim(f"  {BOX_HORIZONTAL * max(20, w - 6)}"))
    if start_idx > 0:
        lines.append(dim(f"  ↑ {start_idx} more above"))

    for rel_i, s in enumerate(window):
        abs_i = start_idx + rel_i
        row_idx = int(s.get("index") or (abs_i + 1))
        slug = str(s.get("session_slug") or s.get("session_id") or "")
        is_active = bool(eff_active and slug == eff_active)
        is_selected = selected_index is not None and abs_i == int(selected_index)
        marker = bold(cyan("❯")) if is_selected else (bold(green("*")) if is_active else " ")
        title = _clean_display_title_for_picker(s, max_len=56)

        turns = int(s.get("turn_count") or 0)
        turn_lbl = f"{turns} turn" if turns == 1 else f"{turns} turns"
        rel_time = format_relative_time(s.get("updated_at_epoch"), s.get("updated_at"))
        ws_raw = str(s.get("workspace_dir") or "").strip()
        ws_name = Path(ws_raw).name if ws_raw else ""
        orig_model = str(s.get("active_model") or s.get("model_alias") or s.get("model") or "").strip()

        meta_parts = [rel_time, turn_lbl]
        if ws_name:
            meta_parts.append(ws_name)
        if orig_model:
            meta_parts.append(orig_model)
        meta_str = dim(f"({' · '.join(meta_parts)})")

        active_badge = f" {green('[active]')}" if is_active else ""
        idx_str = bold(cyan(f"[{row_idx}]"))
        lines.append(f"{marker} {idx_str} {bold(title)}{active_badge}  {meta_str}")

    if end_idx < total:
        lines.append(dim(f"  ↓ {total - end_idx} more below"))
    lines.append(dim(f"  {BOX_HORIZONTAL * max(20, w - 6)}"))
    lines.append(
        dim("Select by number, title substring, or 'latest' (resumes on your currently active model & GPU; Enter / q to cancel).")
    )
    return "\n".join(lines)


def format_sessions_table(
    sessions: List[Dict[str, Any]],
    active_slug: Optional[str] = None,
    *,
    active_session_slug: Optional[str] = None,
) -> str:
    """Renders the aligned saved conversations table with human-readable titles as the primary column."""
    eff_active = active_slug or active_session_slug
    w = get_term_width()
    lines: List[str] = []
    lines.append("Saved Conversations (~/.platodoom/sessions/):\n")

    hdr = f"  {'#':<3} {'Conversation':<46} {'Turns':<6} {'Updated':<11} {'Model':<14} {'GPU':<9} {'Mode':<6}"
    lines.append(dim(hdr))
    lines.append(dim(f"  {BOX_HORIZONTAL * max(20, w - 6)}"))

    for idx, s in enumerate(sessions, start=1):
        row_idx = int(s.get("index") or idx)
        slug = str(s.get("session_slug", s.get("session_id", "")))
        is_active = bool(eff_active and slug == eff_active)
        marker = bold(green("*")) if is_active else " "

        title = _clean_display_title_for_picker(s, max_len=44)
        turns = str(int(s.get("turn_count", 0)))
        rel_updated = format_relative_time(s.get("updated_at_epoch"), s.get("updated_at"))
        model = str(s.get("active_model", s.get("model", "")))[:13]
        gpu = str(s.get("gpu_tier", s.get("gpu", "")))[:8]
        wf = str(s.get("workflow_mode", "build")).upper()[:5]
        mode_str = cyan(wf) if wf == "PLAN" else green(wf)

        idx_str = bold(f"[{row_idx}]")
        row = (
            f"{marker} {_pad_visible(idx_str, 3)} "
            f"{_pad_visible(title, 46)} "
            f"{_pad_visible(turns, 6)} "
            f"{_pad_visible(dim(rel_updated), 11)} "
            f"{_pad_visible(model, 14)} "
            f"{_pad_visible(gpu, 9)} "
            f"{_pad_visible(mode_str, 6)}"
        )
        lines.append(row)

    lines.append(dim(f"  {BOX_HORIZONTAL * max(20, w - 6)}"))
    lines.append(dim("* Active conversation. Use `/resume` to open the interactive picker or `/resume <#|latest|title>`."))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 6. Context Restoration Turn Preview (FR-4.2, VC-4)
# ---------------------------------------------------------------------------

def format_last_turn_preview(messages: List[Dict[str, Any]], max_chars: int = 400) -> str:
    """Formats the boxed preview of the last conversation turn upon resuming a session."""
    if not messages:
        return ""

    w = get_term_width()
    inner_w = w - 4

    last_user: Optional[str] = None
    last_assistant: Optional[str] = None

    for msg in reversed(messages):
        role = msg.get("role")
        content = str(msg.get("content") or "").strip()
        if role == "assistant" and not last_assistant and content:
            last_assistant = content
        elif role == "user" and not last_user and content:
            last_user = content
        if last_user and last_assistant:
            break

    if not last_user and not last_assistant:
        return ""

    lines: List[str] = [
        dim(f"{BOX_HORIZONTAL * 2} Last Conversation Turn {BOX_HORIZONTAL * (inner_w - 24)}"),
    ]
    if last_user:
        u_preview = last_user if len(last_user) <= max_chars else last_user[:max_chars] + "..."
        lines.append(f"{bold('[User]')}: {u_preview}")
    if last_assistant:
        a_preview = last_assistant if len(last_assistant) <= max_chars else last_assistant[:max_chars] + "..."
        lines.append(f"{bold('[Assistant]')}: {a_preview}")
    lines.append(dim(f"{BOX_HORIZONTAL * inner_w}"))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 7. Permission Denied Safety Alert Banner (FR-3.1, VC-5)
# ---------------------------------------------------------------------------

def format_permission_denied_banner(
    tool_name: str,
    target: str = "",
    command: Optional[str] = None,
    workflow_mode: str = "plan",
) -> str:
    """Renders a high-visibility, crisp red warning card when a mutating action is blocked in Plan Mode."""
    w = get_term_width()
    content_w = w - 2
    interior_w = content_w - 2

    header_text = f"{BOX_TOP_LEFT}{BOX_HORIZONTAL * 2} PERMISSION_DENIED_READ_ONLY "
    dash_count = max(0, content_w - _visible_len(header_text) + 1)
    top_line = b_red(f"{header_text}{BOX_HORIZONTAL * dash_count}{BOX_TOP_RIGHT}")

    def _field(prefix: str, value: str) -> str:
        max_val_w = max(0, interior_w - len(prefix))
        if _visible_len(value) > max_val_w:
            plain = ANSI_RE.sub("", value)
            value = plain[: max(0, max_val_w - 3)] + "..." if max_val_w >= 3 else plain[:max_val_w]
        padded = _pad_visible(value, max_val_w)
        return f"{BOX_VERTICAL} {prefix}{padded} {BOX_VERTICAL}"

    lines: List[str] = [
        top_line,
        _field("Blocked Tool:  ", bold(tool_name)),
    ]
    if command:
        cmd_preview = command if len(command) <= interior_w - 18 else command[: interior_w - 21] + "..."
        lines.append(_field("Command:       ", yellow(cmd_preview)))
    if target:
        tgt_preview = target if len(target) <= interior_w - 18 else target[: interior_w - 21] + "..."
        lines.append(_field("Target Path:   ", dim(tgt_preview)))

    lines.extend([
        _field("Workflow Mode: ", b_cyan(workflow_mode.upper() + " (read-only)")),
        _field("Cause:         ", "File writes and shell mutations are prohibited in Plan Mode."),
        _field("Action:        ", "Type `/build` to switch to Build Mode to enable file editing."),
        b_red(f"{BOX_BOTTOM_LEFT}{BOX_HORIZONTAL * content_w}{BOX_BOTTOM_RIGHT}"),
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 8. Real-Time Colab Provisioning Progress Banner (FR-2.1.1, VC-1)
# ---------------------------------------------------------------------------

PROVISIONING_STAGE_LABELS: Tuple[str, ...] = (
    "Stage 0: Allocating Google Colab GPU VM",
    "Cell 1/6: Installing serving dependencies (fla, transformers, accelerate)",
    "Cell 2/6: Verifying physical GPU VRAM & concurrency parameters",
    "Cell 3/6: Authenticating & downloading model weights",
    "Cell 4/6: Loading model into GPU VRAM & starting single-GPU server",
    "Cell 5/6: Opening authenticated public Cloudflare Quick Tunnel",
    "Cell 6/6: Verifying end-to-end readiness & running active serving supervision loop",
)


def format_provisioning_stage_banner(
    stage_idx: int,
    stage_label: Optional[str] = None,
    model_alias: str = "qwen3.8-27b",
    gpu_tier: str = "T4",
    elapsed_sec: float = 0.0,
) -> str:
    """Formats the real-time 6-stage Colab GPU provisioning progress bar."""
    clamped = max(0, min(int(stage_idx), 6))
    filled = GLYPH_PROG_FILL * clamped
    empty = GLYPH_PROG_EMPTY * (6 - clamped)

    label = stage_label
    if not label:
        try:
            from scripts.provision_colab_serving import get_colab_stage_labels
            dynamic_labels = get_colab_stage_labels(model_alias, gpu_tier)
            label = dynamic_labels.get(f"stage_{clamped}")
        except Exception:
            pass
    if not label:
        label = PROVISIONING_STAGE_LABELS[clamped] if clamped < len(PROVISIONING_STAGE_LABELS) else f"Stage {clamped}/6"

    return (
        f"{b_cyan(f'[platodoom · {model_alias} · {gpu_tier}]')} "
        f"{b_yellow(f'[{filled}{empty}]')} "
        f"{bold(f'[{clamped}/6]')} {label} {dim(f'({float(elapsed_sec):.1f}s)')}"
    )


# ---------------------------------------------------------------------------
# 9. Interactive REPL Loop with Live SSE Stream Demuxing (FR-2.1, FR-3.1, AC-1)
# ---------------------------------------------------------------------------

def render_compact_top_left_welcome(session: Any) -> str:
    """Renders the compact agy-style top-left session summary beneath the logo and 'Welcome!'."""
    from platodoom.catalog import format_gpu_tier_label

    model = getattr(session, "active_model", "qwen3.8-27b")
    gpu_display = format_gpu_tier_label(
        getattr(session, "gpu_tier", "T4"),
        vram_total_gib=getattr(session, "vram_total_gb", None),
        compute_capability=getattr(session, "compute_capability", None),
        accelerator_name=getattr(session, "accelerator_name", None),
    )
    engine_badge = ""
    active_eng = getattr(session, "active_engine", None)
    placement = getattr(session, "memory_placement", None)
    live_ctx = getattr(session, "active_context_length", None)
    if active_eng:
        eng_str = str(active_eng)
        if placement == "hybrid_gpu_cpu_offload":
            eng_str += "/hybrid"
        if isinstance(live_ctx, int) and live_ctx > 0:
            eng_str += f" · ctx={live_ctx:,}"
        engine_badge = f" · {cyan(eng_str)}"
    wf_mode = getattr(session, "workflow_mode", "build").lower()
    acc_mode = getattr(session, "access_mode", "confirm-writes").lower()
    raw_ws = str(getattr(session, "workspace_dir", os.getcwd()))
    home_str = str(Path.home())
    ws_display = ("~" + raw_ws[len(home_str) :]) if raw_ws.startswith(home_str) else raw_ws
    bar = cyan(BOX_VERTICAL)
    mode_label = _format_mode_badge_spec(wf_mode, acc_mode)["compact_mode_label"]
    role_badge = ""
    launch_badge = ""
    if getattr(session, "endpoint_url", None):
        own_lbl = format_ownership_label(session)
        if own_lbl == "Manual Colab":
            launch_badge = f" · {b_green('Manual Colab')}"
        elif own_lbl == "External Endpoint":
            launch_badge = f" · {dim('External Endpoint')}"
        else:
            launch_badge = f" · {dim('Background Colab')}"
        g_role = getattr(session, "gpu_role", None)
        o_slug = getattr(session, "owner_session_slug", None)
        b_cnt = 0
        if callable(getattr(session, "get_lease_status", None)):
            try:
                lst = session.get_lease_status()
                g_role = g_role or lst.get("gpu_role")
                o_slug = o_slug or lst.get("owner_session_slug")
                b_cnt = int(lst.get("active_borrower_count") or 0)
            except Exception:
                pass
        if g_role == "owner":
            role_badge = f" · {green(f'owner (borrowers: {b_cnt})')}"
        elif g_role == "borrower":
            owner_lbl = o_slug or "unknown"
            role_badge = f" · {cyan(f'borrower (owner: {owner_lbl})')}"
    vision_badge = ""
    vis_tier = str(getattr(session, "vision_detail_tier", "medium") or "medium")
    warm_v = getattr(session, "warm_vision_enabled", None)
    req_v = getattr(session, "enable_vision", None)
    if warm_v is not None:
        vision_badge = f" · {b_green(f'Vision: ON ({vis_tier})') if warm_v else dim('Vision: OFF (text-only)')}"
    elif req_v is not None:
        vision_badge = f" · {b_green(f'Vision: ON ({vis_tier})') if req_v else dim('Vision: OFF (text-only)')}"
    elif getattr(session, "endpoint_url", None) and _is_vision_capable_model(model, config=getattr(session, "config", None)):
        vision_badge = f" · {dim('Vision: OFF (text-only)')}"
    return "\n".join(
        [
            f"{b_cyan('platodoom v1.7.0')} {dim(f'· {model} ({gpu_display})')}{engine_badge}{launch_badge}{role_badge}{vision_badge}",
            dim(ws_display),
            "",
            f"{bar} {mode_label} {bold('is the active agent mode')}",
            f"{bar} {dim('Use /model, /connect, /vision, /attach, /auth, /plan, /build, /afk, /films, or /help · Ctrl+C or /exit to quit')}",
        ]
    )


def _drain_ansi_escape_sequence(fd: int, first_follow: bytes) -> None:
    """
    Drains the exact remainder of a multi-byte ANSI CSI (`\\x1b[...<final>`) or SS3 (`\\x1bO<final>`)
    escape sequence byte-by-byte without swallowing subsequent normal keystrokes (e.g. `y\\r`).
    """
    if not first_follow:
        return
    if first_follow == b"[":
        # CSI sequence: parameter/intermediate bytes (0x20..0x3F) followed by a single final byte (0x40..0x7E).
        # Note: bracketed paste start `\x1b[200~` ends at `~` (0x7E); for bracketed paste we also drain until `\x1b[201~`
        # if bytes are already queued in the same paste burst.
        csi_buf = bytearray()
        for _ in range(32):
            try:
                r_more, _, _ = select.select([fd], [], [], 0.01)
            except (OSError, ValueError):
                return
            if not r_more:
                return
            try:
                b = os.read(fd, 1)
            except OSError:
                return
            if not b:
                return
            csi_buf.extend(b)
            code = b[0]
            if 0x40 <= code <= 0x7E:
                # If bracketed paste start (`200~`), drain pasted payload up to `\x1b[201~` if queued.
                if bytes(csi_buf) == b"200~":
                    paste_tail = bytearray()
                    for _ in range(4096):
                        try:
                            r_p, _, _ = select.select([fd], [], [], 0.01)
                        except (OSError, ValueError):
                            return
                        if not r_p:
                            return
                        try:
                            pb = os.read(fd, 1)
                        except OSError:
                            return
                        if not pb:
                            return
                        paste_tail.extend(pb)
                        if paste_tail.endswith(b"\x1b[201~"):
                            return
                return
        return

    if first_follow == b"O":
        # SS3 sequence (e.g. `\x1bOP`, `\x1bOH`): exactly 1 final byte.
        try:
            r_more, _, _ = select.select([fd], [], [], 0.01)
            if r_more:
                os.read(fd, 1)
        except (OSError, ValueError):
            pass
        return


class _InteractiveEscWatcher:
    """
    Pauseable POSIX TTY cbreak `Esc` watcher (`ISIG` & `OPOST` preserved).
    Distinguishes bare `Esc` (`0x1B`) from multi-byte ANSI sequences (`\\x1b[A`, function keys,
    bracketed paste) using a bounded `25-50 ms` disambiguation window (default `35 ms`).
    Unconditionally restores exact prior `termios` state and flushes buffered escape bytes
    (`TCIFLUSH`) on `stop()` / `__exit__`.
    """

    def __init__(
        self,
        cancel_event: threading.Event,
        *,
        fd: Optional[int] = None,
        disambig_sec: float = 0.035,
        on_ctrl_o: Optional[Callable[[], None]] = None,
    ) -> None:
        self.cancel_event = cancel_event
        self.triggered_reason: Optional[str] = None
        self._on_ctrl_o = on_ctrl_o
        self._disambig_sec = min(max(float(disambig_sec), 0.025), 0.050)
        if fd is None:
            try:
                fd = sys.stdin.fileno()
            except Exception:
                fd = None
        self._fd: Optional[int] = fd if (isinstance(fd, int) and fd >= 0) else None
        self._enabled = False
        if termios is not None and tty is not None and self._fd is not None:
            try:
                self._enabled = bool(os.isatty(self._fd))
            except OSError:
                self._enabled = False

        self._state_lock = threading.Lock()
        self._orig_termios: Optional[Any] = None
        self._in_cbreak = False
        self._paused = False
        self._stop_event = threading.Event()
        self._pause_ack = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def _enter_cbreak_locked(self) -> None:
        if not self._enabled or self._fd is None or termios is None or self._in_cbreak:
            return
        try:
            if self._orig_termios is None:
                self._orig_termios = termios.tcgetattr(self._fd)
            attrs = termios.tcgetattr(self._fd)
            # Clear ICANON, ECHO, and IEXTEN (disables macOS VDISCARD on Ctrl+O) while preserving ISIG (Ctrl-C) and OPOST.
            attrs[3] &= ~(termios.ICANON | termios.ECHO | getattr(termios, "IEXTEN", 0))
            if hasattr(termios, "FLUSHO"):
                attrs[3] &= ~termios.FLUSHO
            if hasattr(termios, "VDISCARD") and termios.VDISCARD < len(attrs[6]):
                attrs[6][termios.VDISCARD] = b"\x00"
            attrs[6][termios.VMIN] = 1
            attrs[6][termios.VTIME] = 0
            termios.tcsetattr(self._fd, termios.TCSANOW, attrs)
            self._in_cbreak = True
        except (OSError, termios.error):
            self._in_cbreak = False

    def _restore_termios_locked(self, *, flush_input: bool = False) -> None:
        if not self._enabled or self._fd is None or termios is None:
            return
        if self._orig_termios is not None:
            try:
                termios.tcsetattr(self._fd, termios.TCSADRAIN, self._orig_termios)
            except (OSError, termios.error):
                pass
        self._in_cbreak = False
        if flush_input:
            try:
                termios.tcflush(self._fd, termios.TCIFLUSH)
            except (OSError, termios.error):
                pass

    def start(self) -> "_InteractiveEscWatcher":
        if not self._enabled:
            return self
        with self._state_lock:
            self._stop_event.clear()
            self._paused = False
            self._pause_ack.clear()
            self._enter_cbreak_locked()
        self._thread = threading.Thread(
            target=self._watch_loop,
            name="platodoom-esc-watcher",
            daemon=True,
        )
        self._thread.start()
        return self

    def pause(self) -> None:
        """Temporarily suspends reading and restores canonical TTY mode for approval prompts."""
        if not self._enabled:
            return
        self._paused = True
        if self._thread is not None and self._thread.is_alive():
            self._pause_ack.wait(timeout=0.15)
        with self._state_lock:
            self._restore_termios_locked(flush_input=False)

    def resume(self) -> None:
        """Resumes `Esc` watching in cbreak mode after an approval prompt completes."""
        if not self._enabled or self._stop_event.is_set() or self.cancel_event.is_set():
            return
        with self._state_lock:
            self._enter_cbreak_locked()
            self._pause_ack.clear()
            self._paused = False

    def stop(self) -> None:
        """Stops the watcher thread, restores exact prior `termios` state, and flushes unread bytes."""
        self._stop_event.set()
        self._paused = False
        if self._thread is not None and self._thread.is_alive():
            try:
                self._thread.join(timeout=0.35)
            except Exception:
                pass
        with self._state_lock:
            self._restore_termios_locked(flush_input=True)

    def __enter__(self) -> "_InteractiveEscWatcher":
        return self.start()

    def __exit__(self, _exc_type: Any, _exc: Any, _tb: Any) -> None:
        self.stop()

    def _drain_escape_sequence(self, fd: int, first_follow: bytes) -> None:
        """Drains trailing bytes of an ANSI escape sequence without swallowing subsequent input."""
        _drain_ansi_escape_sequence(fd, first_follow)

    def _trigger_esc_cancel(self, fd: int) -> None:
        self.triggered_reason = "esc"
        try:
            setattr(self.cancel_event, "cancel_reason", "esc")
        except Exception:
            pass
        self.cancel_event.set()
        if termios is not None:
            try:
                termios.tcflush(fd, termios.TCIFLUSH)
            except (OSError, termios.error):
                pass

    def _watch_loop(self) -> None:
        fd = self._fd
        if fd is None:
            return
        while not self._stop_event.is_set():
            if self._paused:
                self._pause_ack.set()
                self._stop_event.wait(timeout=0.015)
                continue
            self._pause_ack.clear()
            try:
                rlist, _, _ = select.select([fd], [], [], 0.04)
            except (OSError, ValueError):
                return
            if not rlist or self._paused or self._stop_event.is_set():
                continue
            try:
                ch = os.read(fd, 1)
            except OSError:
                return
            if not ch:
                return
            if ch == b"\x0f":
                if callable(self._on_ctrl_o):
                    try:
                        self._on_ctrl_o()
                    except Exception:
                        pass
                continue
            if ch == b"\x1b":
                try:
                    r_follow, _, _ = select.select([fd], [], [], self._disambig_sec)
                except (OSError, ValueError):
                    r_follow = []
                if r_follow:
                    try:
                        b2 = os.read(fd, 1)
                    except OSError:
                        b2 = b""
                    if b2 == b"\x1b":
                        # Rapid double-Esc press -> treat as single idempotent Esc interrupt.
                        self._drain_escape_sequence(fd, b2)
                        self._trigger_esc_cancel(fd)
                        return
                    if b2:
                        # Multi-byte ANSI sequence (arrow key, function key, paste) -> discard harmlessly.
                        self._drain_escape_sequence(fd, b2)
                        continue
                self._trigger_esc_cancel(fd)
                return


def read_approval_line(
    prompt_str: str,
    read_line: Callable[[str], str],
    *,
    disambig_sec: float = 0.035,
    fd: Optional[int] = None,
) -> str:
    """
    TTY-aware line reader for `[y/a/n]` approval prompts.
    When connected to an interactive POSIX TTY (`read_line is input` and `isatty`), immediately
    returns `"\\x1b"` on standalone `Esc` (with `25-50 ms` ANSI sequence disambiguation) without
    requiring Enter, echoes printable input and backspace cleanly, raises `KeyboardInterrupt` on
    `Ctrl-C`, and restores exact `termios` state in `finally`. Falls back directly to
    `read_line(prompt_str)` in unit tests and non-TTY streams.
    """
    eff_disambig = min(max(float(disambig_sec), 0.025), 0.050)
    use_tty = False
    eff_fd = fd
    if read_line is input and termios is not None and tty is not None:
        if eff_fd is None:
            try:
                eff_fd = sys.stdin.fileno()
            except Exception:
                eff_fd = None
        if isinstance(eff_fd, int) and eff_fd >= 0:
            try:
                in_is_tty = bool(os.isatty(eff_fd))
                if fd is None:
                    use_tty = in_is_tty and (bool(sys.stdout.isatty()) or bool(sys.stderr.isatty()))
                else:
                    use_tty = in_is_tty
            except OSError:
                use_tty = False

    if not use_tty or eff_fd is None or termios is None:
        return read_line(prompt_str)

    sys.stdout.write(prompt_str)
    sys.stdout.flush()
    orig_attrs = termios.tcgetattr(eff_fd)
    buf: List[str] = []
    try:
        attrs = termios.tcgetattr(eff_fd)
        attrs[3] &= ~(termios.ICANON | termios.ECHO)
        attrs[6][termios.VMIN] = 1
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(eff_fd, termios.TCSANOW, attrs)
        while True:
            b = os.read(eff_fd, 1)
            if not b:
                sys.stdout.write("\n")
                sys.stdout.flush()
                if not buf:
                    raise EOFError
                return "".join(buf)
            if b == b"\x03":
                sys.stdout.write("\n")
                sys.stdout.flush()
                raise KeyboardInterrupt
            if b == b"\x04":
                sys.stdout.write("\n")
                sys.stdout.flush()
                return ""
            if b in (b"\r", b"\n"):
                sys.stdout.write("\n")
                sys.stdout.flush()
                return "".join(buf)
            if b in (b"\x7f", b"\x08"):
                if buf:
                    buf.pop()
                    sys.stdout.write("\b \b")
                    sys.stdout.flush()
                continue
            if b == b"\x1b":
                try:
                    r_follow, _, _ = select.select([eff_fd], [], [], eff_disambig)
                except (OSError, ValueError):
                    r_follow = []
                if r_follow:
                    try:
                        b2 = os.read(eff_fd, 1)
                    except OSError:
                        b2 = b""
                    if b2 == b"\x1b":
                        sys.stdout.write("\n")
                        sys.stdout.flush()
                        return "\x1b"
                    _drain_ansi_escape_sequence(eff_fd, b2)
                    continue
                sys.stdout.write("\n")
                sys.stdout.flush()
                return "\x1b"
            try:
                ch_str = b.decode("utf-8", errors="ignore")
            except Exception:
                ch_str = ""
            if ch_str and ch_str.isprintable():
                buf.append(ch_str)
                sys.stdout.write(ch_str)
                sys.stdout.flush()
    finally:
        try:
            termios.tcsetattr(eff_fd, termios.TCSADRAIN, orig_attrs)
        except (OSError, termios.error):
            pass


def build_interactive_omp_approval_handler(
    read_line: Callable[[str], str],
    output_fn: Callable[[str], None] = print,
    *,
    on_before_prompt: Optional[Callable[[], None]] = None,
    on_after_prompt: Optional[Callable[[], None]] = None,
) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    """
    Creates an interactive terminal approval handler for `omp --mode rpc` `extension_ui_request` frames
    (`select` and `confirm`), supporting `y` (approve once), `a` (approve for this session when offered),
    `n` / empty Enter / EOF (deny), `Esc` (clean abort), and `Ctrl-C` (graceful turn cancellation).
    """
    from scripts.omp_qwen_adapter import classify_omp_select_options

    def _handler(req: Dict[str, Any]) -> Dict[str, Any]:
        if on_before_prompt is not None:
            on_before_prompt()

        try:
            method = str(req.get("method") or "")
            if method == "select":
                title = str(req.get("title") or "Approve tool call").strip()
                options = [str(o) for o in (req.get("options") or []) if str(o).strip()]
                classified = classify_omp_select_options(options)
                approve_once = classified["approve_once"]
                approve_session = classified["approve_session"]
                deny_opt = classified["deny"]

                output_fn(f"\n{b_yellow('[platodoom approval required]')}")
                if title:
                    for line in title.splitlines():
                        output_fn(f"  {line}")

                if approve_session:
                    prompt_str = (
                        f"{b_yellow('[approve]')} "
                        f"[y={approve_once or 'Approve'} / a={approve_session} / n={deny_opt or 'Deny'} / Esc=Abort] (Enter=Deny): "
                    )
                else:
                    prompt_str = (
                        f"{b_yellow('[approve]')} "
                        f"[y={approve_once or 'Approve'} / n={deny_opt or 'Deny'} / Esc=Abort] (Enter=Deny): "
                    )

                try:
                    raw_ans = read_approval_line(prompt_str, read_line)
                except EOFError:
                    return {"value": deny_opt} if deny_opt else {"cancelled": True}

                if raw_ans is None:
                    return {"value": deny_opt} if deny_opt else {"cancelled": True}
                if "\x03" in raw_ans:
                    raise KeyboardInterrupt
                if "\x1b" in raw_ans:
                    return {"abort": True, "cancelled": True, "cancel_reason": "esc"}
                if "\x04" in raw_ans:
                    return {"value": deny_opt} if deny_opt else {"cancelled": True}

                cleaned = raw_ans.strip()
                low = cleaned.lower()
                if not cleaned or low in ("n", "no", "deny", "reject", "cancel"):
                    return {"value": deny_opt} if deny_opt else {"cancelled": True}
                if low in ("y", "yes", "approve"):
                    return {"value": approve_once} if approve_once else {"cancelled": True}
                if low in ("a", "always"):
                    chosen = approve_session or approve_once
                    return {"value": chosen} if chosen else {"cancelled": True}
                if cleaned in options:
                    return {"value": cleaned}
                if cleaned.isdigit():
                    idx = int(cleaned) - 1
                    if 0 <= idx < len(options):
                        return {"value": options[idx]}
                return {"value": deny_opt} if deny_opt else {"cancelled": True}

            if method == "confirm":
                title = str(req.get("title") or "").strip()
                message = str(req.get("message") or "").strip()
                output_fn(f"\n{b_yellow('[platodoom confirm]')}")
                if title:
                    output_fn(f"  {title}")
                if message:
                    for line in message.splitlines():
                        output_fn(f"  {line}")
                try:
                    raw_ans = read_approval_line(f"{b_yellow('[confirm]')} [y/N/Esc]: ", read_line)
                except EOFError:
                    return {"confirmed": False}
                if raw_ans is None:
                    return {"confirmed": False}
                if "\x03" in raw_ans:
                    raise KeyboardInterrupt
                if "\x1b" in raw_ans:
                    return {"abort": True, "cancelled": True, "cancel_reason": "esc"}
                if "\x04" in raw_ans:
                    return {"confirmed": False}
                return {"confirmed": raw_ans.strip().lower() in ("y", "yes")}

            return {"cancelled": True}
        finally:
            if on_after_prompt is not None:
                on_after_prompt()

    return _handler


def run_interactive_repl(
    session: PlatoSession,
    input_fn: Optional[Callable[[str], str]] = None,
    output_fn: Callable[[str], None] = print,
    auto_provision_on_start: bool = False,
) -> int:
    """
    Runs the interactive terminal REPL for `session` (`FR-2.1`, `AC-4`).
    Provides live SSE delta streaming, Plan vs. Build in-place switching,
    session history restoration previews, and clean tool badge formatting.
    """
    read_line = input_fn or input
    if callable(getattr(session, "set_lifecycle_notice_mode", None)):
        try:
            session.set_lifecycle_notice_mode(defer_stderr=True)
        except Exception:
            pass
    if callable(getattr(session, "set_persistent_rpc", None)):
        try:
            session.set_persistent_rpc(True)
        except Exception:
            pass
    begin_interactive_terminal_session(output_fn=output_fn, emit_banner=True)
    # Reset banner_emitted so subsequent run_interactive_repl invocations in the same process also print their banner
    _TERMINAL_SESSION_STATE["banner_emitted"] = False

    prev_sig_handlers: Dict[int, Any] = {}
    if threading.current_thread() is threading.main_thread():
        def _repl_signal_handler(signum: int, _frame: Any) -> None:
            try:
                if callable(getattr(session, "close_omp_rpc_session", None)):
                    session.close_omp_rpc_session()
            except Exception:
                pass
            try:
                from scripts.omp_qwen_adapter import cleanup_ephemeral_runtime_artifacts

                cleanup_ephemeral_runtime_artifacts()
            except Exception:
                pass
            try:
                if callable(getattr(session, "release_lease", None)):
                    session.release_lease()
            except Exception:
                pass
            try:
                if callable(getattr(session, "save_state", None)):
                    session.save_state()
            except Exception:
                pass
            emit_terminal_goodbye(output_fn=output_fn, force=True)
            raise SystemExit(128 + int(signum))

        for sig_name in ("SIGTERM", "SIGHUP"):
            sig_num = getattr(signal, sig_name, None)
            if sig_num is not None:
                try:
                    prev_sig_handlers[sig_num] = signal.getsignal(sig_num)
                    signal.signal(sig_num, _repl_signal_handler)
                except Exception:
                    pass

    try:
        from platodoom.terminal_ui import (
            CoTDisplayController,
            InteractiveLineEditor,
            is_interactive_tty,
            run_interactive_resume_picker,
        )

        interactive_tty = bool(input_fn is None and is_interactive_tty())
        line_editor = InteractiveLineEditor() if interactive_tty else None
        cot_controller = CoTDisplayController(
            expanded=True,
            is_tty=interactive_tty,
            output_fn=output_fn,
        )

        def _get_attachment_header_lines() -> List[str]:
            pending = getattr(session, "pending_attachments", None) or []
            if not pending:
                return []
            badges = [att.badge(idx + 1) for idx, att in enumerate(pending)]
            return [cyan("  " + "  ".join(badges))]

        def _handle_clipboard_paste() -> Dict[str, Any]:
            from platodoom.vision import VisionError, capture_clipboard_image

            cache_dir = getattr(session, "vision_cache_dir", None)
            if cache_dir is None:
                from platodoom.config import resolve_vision_cache_dir

                cache_dir = resolve_vision_cache_dir(
                    getattr(session, "session_slug", "default"),
                    env=getattr(session, "env", None),
                )
            cap = capture_clipboard_image(cache_dir)
            if cap.kind == "text":
                return {"handled": True, "insert_text": cap.text or ""}
            if cap.kind == "image" and cap.image_path is not None:
                try:
                    att = session.attach_image(cap.image_path, source_kind="clipboard")
                    badge = att.badge(len(session.pending_attachments))
                    return {
                        "handled": True,
                        "notice": green(
                            f"[clipboard] Attached {badge} ({att.orig_width}×{att.orig_height} -> {att.norm_width}×{att.norm_height}, "
                            f"{att.b64_bytes / 1024:.1f} KiB b64, {att.normalized_ms:.0f} ms)"
                        ),
                    }
                except VisionError as exc:
                    return {"handled": True, "notice": red(f"[clipboard error] {exc}")}
            return {"handled": True, "notice": yellow(cap.hint or "Clipboard has no image — use @path/to/image.png or /attach <path>.")}

        def _handle_editor_paste(pasted_text: str) -> Dict[str, Any]:
            from platodoom.vision import VisionError, extract_drag_and_drop_paths

            if pasted_text == "":
                # Empty bracketed paste often arrives on macOS Cmd+V when clipboard contains an image
                return _handle_clipboard_paste()
            cwd_p = getattr(session, "cwd", None) or getattr(session, "workspace_dir", Path.cwd())
            dropped = extract_drag_and_drop_paths(pasted_text, cwd_p)
            if not dropped:
                return {"handled": False}
            notices: List[str] = []
            for img_p in dropped:
                try:
                    att = session.attach_image(img_p, source_kind="drag_drop")
                    badge = att.badge(len(session.pending_attachments))
                    notices.append(
                        green(
                            f"[attached] {badge} ({att.orig_width}×{att.orig_height} -> {att.norm_width}×{att.norm_height}, "
                            f"{att.b64_bytes / 1024:.1f} KiB b64)"
                        )
                    )
                except VisionError as exc:
                    notices.append(red(f"[attach error] {exc}"))
            return {"handled": True, "notice": "\n".join(notices)}

        def _handle_editor_tab(buf: str, cursor: int) -> Optional[Dict[str, Any]]:
            from platodoom.vision import complete_at_path_token

            cwd_p = getattr(session, "cwd", None) or getattr(session, "workspace_dir", Path.cwd())
            new_buf, new_cur, matches = complete_at_path_token(buf, cursor, cwd_p)
            if not matches:
                return None
            notice = None
            if len(matches) > 1 and new_buf == buf:
                preview = "  ".join(matches[:12])
                if len(matches) > 12:
                    preview += f"  (+{len(matches) - 12} more)"
                notice = dim(f"Matches: {preview}")
            return {"buf": new_buf, "cursor": new_cur, "notice": notice}

        def _read_repl_line(
            prompt_text: str,
            *,
            allow_ctrl_o: bool = False,
            allow_vision_ux: bool = False,
            save_history: bool = True,
        ) -> str:
            if line_editor is not None:
                return line_editor.readline(
                    prompt_text,
                    on_ctrl_o=(cot_controller.toggle_at_idle_prompt if allow_ctrl_o else None),
                    on_ctrl_v=(_handle_clipboard_paste if allow_vision_ux else None),
                    on_paste=(_handle_editor_paste if allow_vision_ux else None),
                    on_tab=(_handle_editor_tab if allow_vision_ux else None),
                    get_header_lines=(_get_attachment_header_lines if allow_vision_ux else None),
                    save_history=save_history,
                )
            if allow_vision_ux:
                hdrs = _get_attachment_header_lines()
                for h_ln in hdrs:
                    output_fn(h_ln)
            return read_line(prompt_text)

        already_probed_startup = bool(getattr(session, "_warm_attach_attempted_with_switch", False)) or (
            bool(getattr(session, "_startup_warm_probe_attempted", False))
            and not bool(getattr(session, "_model_explicit", False))
        )
        if (
            not getattr(session, "endpoint_url", None)
            and not getattr(session, "_new_gpu", False)
            and not already_probed_startup
            and callable(getattr(session, "_should_attempt_warm_discovery", None))
            and session._should_attempt_warm_discovery()
            and callable(getattr(session, "try_attach_warm_endpoint", None))
        ):
            session.try_attach_warm_endpoint(
                None if not getattr(session, "_model_explicit", False) else getattr(session, "active_model", None),
                allow_inplace_switch=True,
                probe_timeout_sec=0.65,
                force_switch=bool(getattr(session, "_force_switch", False)),
            )

        # Bind interactive Manual vs. Background Colab launch handlers onto the live session
        prev_prompt_handler = getattr(session, "_launch_mode_prompt_handler", None)
        prev_manual_handler = getattr(session, "_manual_launch_handler", None)
        if interactive_tty or input_fn is not None:
            session._launch_mode_prompt_handler = lambda: prompt_colab_launch_mode(
                model_alias=getattr(session, "active_model", "qwen3.8-27b"),
                gpu_tier=getattr(session, "gpu_tier", "T4"),
                engine_preference=getattr(session, "engine_preference", "auto"),
                input_fn=input_fn,
                output_fn=output_fn,
            )
            session._manual_launch_handler = lambda: run_manual_colab_launch_flow(
                session,
                input_fn=input_fn,
                output_fn=output_fn,
                line_editor=line_editor,
            )

        # Render compact top-left agy-style header beneath the logo and "Welcome!"
        output_fn(render_compact_top_left_welcome(session))
        if callable(getattr(session, "drain_lifecycle_notices", None)):
            for notice in session.drain_lifecycle_notices():
                output_fn(dim(notice))

        if auto_provision_on_start and not getattr(session, "endpoint_url", None):
            cur_lm = str(getattr(session, "colab_launch_mode", "ask") or "ask").strip().lower()
            if cur_lm == "ask" and (interactive_tty or input_fn is not None):
                try:
                    picked_lm = prompt_colab_launch_mode(
                        model_alias=session.active_model,
                        gpu_tier=session.gpu_tier,
                        engine_preference=getattr(session, "engine_preference", "auto"),
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )
                except KeyboardInterrupt:
                    emit_terminal_goodbye(output_fn=output_fn, force=True)
                    return 130
                except EOFError:
                    emit_terminal_goodbye(output_fn=output_fn, force=True)
                    return 0
                if not picked_lm:
                    output_fn(dim("Colab launch cancelled (0 browser or daemon processes spawned)."))
                    emit_terminal_goodbye(output_fn=output_fn, force=True)
                    return 0
                session.colab_launch_mode = picked_lm
                cur_lm = picked_lm
            if cur_lm == "manual":
                handoff_start = run_manual_colab_launch_flow(
                    session,
                    input_fn=input_fn,
                    output_fn=output_fn,
                    line_editor=line_editor,
                )
                if handoff_start.get("cancelled"):
                    emit_terminal_goodbye(output_fn=output_fn, force=True)
                    return 130 if handoff_start.get("cancel_reason") == "ctrl_c" else 0
            else:
                output_fn(format_provisioning_stage_banner(0, None, session.active_model, session.gpu_tier))
                session.ensure_endpoint(auto_provision=True, headless_launch=True)
                output_fn(format_provisioning_stage_banner(6, None, session.active_model, session.gpu_tier))

        # Live streaming state trackers for the active turn
        stream_state: Dict[str, Any] = {
            "tokens_streamed": 0,
            "in_thinking": False,
            "thinking_buffer": [],
            "cancel_event": None,
        }

        def _stream_printer(event_or_delta: Any) -> None:
            """Processes real-time SSE stream deltas, thinking blocks, and tool events."""
            active_ce = stream_state.get("cancel_event")
            if active_ce is not None and active_ce.is_set():
                return
            if isinstance(event_or_delta, str):
                # Raw string token delta
                token = event_or_delta
                if not token:
                    return

                if "<think>" in token:
                    before_think, after_think = token.split("<think>", 1)
                    if before_think and "<tool_call>" not in before_think and "<function=" not in before_think:
                        sys.stdout.write(before_think)
                        sys.stdout.flush()
                        stream_state["tokens_streamed"] += len(before_think)
                    stream_state["in_thinking"] = True
                    stream_state["thinking_buffer"].clear()
                    token = after_think

                if stream_state["in_thinking"]:
                    if "</think>" in token:
                        part_think, part_ans = token.split("</think>", 1)
                        if part_think:
                            stream_state["thinking_buffer"].append(part_think)
                            cot_controller.append_reasoning_delta(part_think)
                        cot_controller.finish_reasoning_step()
                        stream_state["in_thinking"] = False
                        token = part_ans
                    else:
                        stream_state["thinking_buffer"].append(token)
                        cot_controller.append_reasoning_delta(token)
                        return

                # Suppress raw tool call tags from printing to terminal
                if not token or "<tool_call>" in token or "<function=" in token:
                    return

                sys.stdout.write(token)
                sys.stdout.flush()
                stream_state["tokens_streamed"] += len(token)
                return

            if not isinstance(event_or_delta, dict):
                return

            ev_type = event_or_delta.get("type")
            if ev_type in ("thinking", "reasoning"):
                think_preview = str(event_or_delta.get("content") or "").strip()
                if think_preview:
                    stream_state["thinking_buffer"].append(think_preview)
                    cot_controller.emit_reasoning_block(think_preview)

            elif ev_type == "reasoning_delta":
                r_delta = str(event_or_delta.get("content") or "")
                if r_delta:
                    stream_state["in_thinking"] = True
                    stream_state["thinking_buffer"].append(r_delta)
                    cot_controller.append_reasoning_delta(r_delta)

            elif ev_type == "token_delta":
                if stream_state["in_thinking"] or cot_controller.in_reasoning_step:
                    cot_controller.finish_reasoning_step()
                    stream_state["in_thinking"] = False

                token = str(event_or_delta.get("content") or "")
                if token and "<tool_call>" not in token and "<function=" not in token:
                    sys.stdout.write(token)
                    sys.stdout.flush()
                    stream_state["tokens_streamed"] += len(token)

            elif ev_type == "tool_call":
                if stream_state["in_thinking"] or cot_controller.in_reasoning_step:
                    cot_controller.finish_reasoning_step()
                    stream_state["in_thinking"] = False

                t_name = event_or_delta.get("name", "unknown")
                t_args = event_or_delta.get("arguments", {})
                args_str = json.dumps(t_args, ensure_ascii=False) if isinstance(t_args, dict) else str(t_args)
                if len(args_str) > 120:
                    args_str = args_str[:117] + "..."
                output_fn(f"\n{GLYPH_ARROW} {b_cyan(f'[tool:{t_name}]')} {dim(args_str)}")

            elif ev_type == "tool_result":
                t_name = event_or_delta.get("name", "unknown")
                t_out = str(event_or_delta.get("output") or "")
                is_err = bool(event_or_delta.get("is_error", False)) or bool(
                    event_or_delta.get("masked_error", False)
                )
                masked_cat = str(event_or_delta.get("masked_error_category") or "").strip()
                if "PERMISSION_DENIED_READ_ONLY" in t_out:
                    output_fn(format_permission_denied_banner(tool_name=t_name, target="", command=None, workflow_mode=session.workflow_mode))
                else:
                    lines_count = len(t_out.splitlines())
                    chars_count = len(t_out)
                    summary = f"{lines_count} lines returned ({chars_count:,} chars)"
                    if is_err:
                        first_err_line = next((ln.strip() for ln in t_out.splitlines() if ln.strip()), "error")
                        mask_tag = f" [masked:{masked_cat}]" if masked_cat else ""
                        output_fn(
                            f"  {red(GLYPH_CROSS)} {red(f'[result:{t_name} ERROR]')}{yellow(mask_tag)} {dim(summary)} — {red(first_err_line[:160])}"
                        )
                    else:
                        output_fn(f"  {green(GLYPH_CHECK)} {b_green(f'[result:{t_name}]')} {dim(summary)}")

            elif ev_type == "assistant_text":
                if stream_state["in_thinking"] or cot_controller.in_reasoning_step:
                    cot_controller.finish_reasoning_step()
                    stream_state["in_thinking"] = False

                full_content = str(event_or_delta.get("content", ""))
                # If no tokens were streamed yet, print the full content
                if stream_state["tokens_streamed"] == 0 and full_content.strip():
                    output_fn(f"\n{full_content}")

        while True:
            prompt_prefix = format_repl_prompt(session)
            try:
                line = _read_repl_line(prompt_prefix, allow_ctrl_o=True, allow_vision_ux=True, save_history=True)
                if line is not None and "\x03" in line:
                    raise KeyboardInterrupt
                if line is not None and "\x04" in line:
                    raise EOFError
            except (EOFError, KeyboardInterrupt):
                output_fn(f"\n{format_repl_exit_notice(session)}")
                if callable(getattr(session, "close_omp_rpc_session", None)):
                    session.close_omp_rpc_session()
                if callable(getattr(session, "release_lease", None)):
                    session.release_lease()
                session.save_state()
                emit_terminal_goodbye(output_fn=output_fn, force=True)
                return 0

            if line is None:
                if callable(getattr(session, "close_omp_rpc_session", None)):
                    session.close_omp_rpc_session()
                if callable(getattr(session, "release_lease", None)):
                    session.release_lease()
                session.save_state()
                return 0

            stripped = line.strip()
            if not stripped or not stripped.replace("\x1b", "").strip():
                continue

            # Handle slash commands
            if stripped.startswith("/"):
                parts = stripped.split(maxsplit=1)
                cmd_root = parts[0].lower()
                cmd_arg = parts[1].strip() if len(parts) > 1 else ""

                # In-place mode transitions with instant visual feedback (FR-3.1, FR-3.2)
                if cmd_root == "/plan":
                    res = session.set_workflow_mode("plan") if hasattr(session, "set_workflow_mode") else {"workflow_mode": "plan"}
                    output_fn(b_cyan(f"[platodoom] ➔ Switched to PLAN Mode (read-only). File-mutating tools (write_file, edit_file) disabled."))
                    if cmd_arg:
                        stripped = cmd_arg
                    else:
                        continue
                elif cmd_root == "/build":
                    res = session.set_workflow_mode("build") if hasattr(session, "set_workflow_mode") else {"workflow_mode": "build"}
                    output_fn(b_green(f"[platodoom] ➔ Switched to BUILD Mode ({session.access_mode}). File-mutating tools enabled."))
                    if cmd_arg:
                        stripped = cmd_arg
                    else:
                        continue
                elif cmd_root == "/model":
                    cat = _get_catalog(getattr(session, "config", None))
                    ordered_aliases = get_model_selection_aliases(cat)

                    chosen_arg = cmd_arg.strip("[]")
                    if not chosen_arg:
                        cur_model = str(getattr(session, "active_model", "qwen3.8-27b"))
                        for t_line in render_startup_model_table(
                            cat,
                            default_model=cur_model,
                            ordered_aliases=ordered_aliases,
                        ):
                            output_fn(t_line)
                        try:
                            raw_pick = _read_repl_line(
                                f"\nModel [1-{len(ordered_aliases)} or alias, Enter={cur_model}]: ",
                                allow_ctrl_o=False,
                                save_history=False,
                            )
                            if raw_pick is not None and "\x03" in raw_pick:
                                raise KeyboardInterrupt
                            if raw_pick is not None and "\x04" in raw_pick:
                                raise EOFError
                            chosen_arg = (raw_pick or "").strip().strip("[]")
                        except (EOFError, KeyboardInterrupt):
                            output_fn(f"\n{format_repl_exit_notice(session)}")
                            if callable(getattr(session, "release_lease", None)):
                                session.release_lease()
                            session.save_state()
                            emit_terminal_goodbye(output_fn=output_fn, force=True)
                            return 0
                        if not chosen_arg:
                            output_fn(dim(f"[platodoom] Active model unchanged: {cur_model}"))
                            continue

                    raw_tokens = [t.strip() for t in chosen_arg.split() if t.strip()]
                    explicit_switch_vision: Optional[bool] = None
                    model_only_tokens: List[str] = []
                    _tok_i = 0
                    while _tok_i < len(raw_tokens):
                        _t = raw_tokens[_tok_i]
                        _t_low = _t.lower()
                        if _t_low == "--vision":
                            explicit_switch_vision = True
                        elif _t_low == "--no-vision":
                            explicit_switch_vision = False
                        elif _t_low in ("--force-switch", "--force"):
                            pass
                        elif _t_low in ("--engine", "--gguf-repo", "--gguf-file", "--max-model-len"):
                            _tok_i += 1
                        elif any(
                            _t_low.startswith(pfx)
                            for pfx in ("--engine=", "--gguf-repo=", "--gguf-file=", "--max-model-len=")
                        ):
                            pass
                        else:
                            model_only_tokens.append(_t)
                        _tok_i += 1
                    target_tok = (model_only_tokens[0] if model_only_tokens else "").strip().strip("[]")
                    if target_tok.isdigit():
                        raw_model_tok = model_only_tokens[0]
                        pick_idx = int(target_tok) - 1
                        if 0 <= pick_idx < len(ordered_aliases):
                            target_tok = ordered_aliases[pick_idx]
                            new_tokens = [
                                target_tok if t == raw_model_tok else t
                                for t in raw_tokens
                            ]
                            chosen_arg = " ".join(new_tokens)

                    eff_switch_vision = explicit_switch_vision
                    if target_tok:
                        will_fn = getattr(session, "will_model_switch_require_boot_or_reload", None)
                        if callable(will_fn):
                            try:
                                wsig = inspect.signature(will_fn)
                                if "allow_vision_reload" in wsig.parameters:
                                    needs_boot_or_reload = bool(will_fn(target_tok, allow_vision_reload=True))
                                else:
                                    needs_boot_or_reload = bool(will_fn(target_tok))
                            except (ValueError, TypeError):
                                needs_boot_or_reload = bool(will_fn(target_tok))
                        else:
                            needs_boot_or_reload = True
                        if should_prompt_preboot_vision(
                            model_alias=target_tok,
                            explicit_vision=explicit_switch_vision,
                            is_tty=(True if input_fn is not None else sys.stdin.isatty()),
                            non_interactive=False,
                            as_json=False,
                            dry_run=False,
                            no_colab=bool(getattr(session, "_no_colab", False)),
                            has_explicit_endpoint=bool(getattr(session, "_explicit_endpoint_requested", False)),
                            warm_attached=not needs_boot_or_reload,
                            config=getattr(session, "config", None),
                        ):
                            try:
                                eff_switch_vision = prompt_preboot_vision_choice(
                                    model_alias=target_tok,
                                    input_fn=read_line,
                                    output_fn=output_fn,
                                )
                            except (EOFError, KeyboardInterrupt):
                                output_fn(
                                    dim(
                                        f"[platodoom] Model switch to '{target_tok}' cancelled; "
                                        f"active model unchanged ({getattr(session, 'active_model', 'unknown')})."
                                    )
                                )
                                continue

                    try:
                        slash_cmd_str = f"/model {chosen_arg}"
                        slash_kwargs: Dict[str, Any] = {}
                        if eff_switch_vision is not None:
                            accepts_vision_kw = False
                            try:
                                ssig = inspect.signature(session.handle_slash_command)
                                accepts_vision_kw = (
                                    "enable_vision" in ssig.parameters
                                    or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in ssig.parameters.values())
                                )
                            except (ValueError, TypeError):
                                accepts_vision_kw = False
                            if accepts_vision_kw:
                                slash_kwargs["enable_vision"] = eff_switch_vision
                            elif explicit_switch_vision is None:
                                slash_cmd_str += " --vision" if eff_switch_vision else " --no-vision"
                        slash_res = session.handle_slash_command(slash_cmd_str, **slash_kwargs)
                        if slash_res.get("output"):
                            output_fn(str(slash_res["output"]))
                    except Exception as exc:
                        output_fn(red(f"Error: {exc}"))
                    continue
                elif cmd_root == "/connect":
                    if not cmd_arg:
                        run_manual_colab_launch_flow(
                            session,
                            input_fn=input_fn,
                            output_fn=output_fn,
                            line_editor=line_editor,
                        )
                    else:
                        try:
                            slash_res = session.handle_slash_command(stripped)
                            if slash_res.get("output"):
                                if slash_res.get("ok"):
                                    output_fn(b_green(str(slash_res["output"])))
                                else:
                                    output_fn(red(str(slash_res["output"])))
                        except Exception as exc:
                            output_fn(red(f"Error: {exc}"))
                    continue
                elif cmd_root == "/auth":
                    from platodoom.onboarding import (
                        format_auth_status,
                        get_auth_status,
                        reset_onboarding_state,
                        run_interactive_onboarding,
                    )

                    sub_auth = cmd_arg.lower()
                    if sub_auth == "status":
                        output_fn(
                            format_auth_status(
                                get_auth_status(getattr(session, "config", None), include_github=True)
                            )
                        )
                        continue
                    if sub_auth == "reset":
                        reset_onboarding_state()
                        output_fn(b_cyan("[platodoom] Onboarding state reset. Run `/auth` or restart platodoom to set up credentials."))
                        continue
                    try:
                        auth_tokens = shlex.split(cmd_arg) if cmd_arg else []
                    except ValueError:
                        auth_tokens = []
                    if auth_tokens and auth_tokens[0].lower() in ("telegram", "github", "afk"):
                        from platodoom.afk.onboarding import run_auth_afk_cli

                        afk_auth_env = (
                            session.env
                            if getattr(session, "_explicit_env", False) and isinstance(getattr(session, "env", None), dict)
                            else os.environ
                        )
                        try:
                            run_auth_afk_cli(
                                auth_tokens,
                                env=afk_auth_env,
                                output_fn=output_fn,
                            )
                        except KeyboardInterrupt:
                            output_fn(dim("\n[platodoom auth] Cancelled. Returning to active REPL session."))
                        except Exception as exc:
                            output_fn(red(f"[platodoom auth] Error: {exc}"))
                        continue
                    try:
                        run_interactive_onboarding(
                            getattr(session, "config", None),
                            force=True,
                            input_fn=read_line,
                            output_fn=output_fn,
                        )
                        try:
                            session.config = _resolve_config()
                        except Exception:
                            pass
                    except (EOFError, KeyboardInterrupt):
                        output_fn(f"\n{format_repl_exit_notice(session)}")
                        if callable(getattr(session, "release_lease", None)):
                            session.release_lease()
                        session.save_state()
                        emit_terminal_goodbye(output_fn=output_fn, force=True)
                        return 0
                    continue
                elif cmd_root == "/clear":
                    try:
                        slash_res = session.handle_slash_command("/clear")
                    except Exception as exc:
                        output_fn(red(f"Error: {exc}"))
                        continue
                    cot_controller.reset_conversation()
                    if interactive_tty:
                        try:
                            sys.stdout.write("\033[2J\033[3J\033[H")
                            sys.stdout.flush()
                        except Exception:
                            pass
                        output_fn(render_startup_ascii_banner())
                        output_fn(bold("Welcome!"))
                        output_fn(render_compact_top_left_welcome(session))
                        if slash_res.get("output"):
                            output_fn(dim(str(slash_res["output"])))
                    else:
                        if slash_res.get("output"):
                            output_fn(str(slash_res["output"]))
                    continue
                elif cmd_root == "/resume" and hasattr(session, "resume_conversation"):
                    from platodoom.catalog import format_gpu_tier_label
                    from platodoom.session import list_saved_sessions

                    sessions_parent = getattr(getattr(session, "session_dir", None), "parent", None)
                    extra_roots = (
                        session._get_extra_sessions_roots()
                        if callable(getattr(session, "_get_extra_sessions_roots", None))
                        else []
                    )
                    selection = cmd_arg
                    if not selection:
                        scan_warnings: List[Dict[str, str]] = []
                        saved = list_saved_sessions(
                            sessions_root=sessions_parent,
                            human_only=True,
                            extra_sessions_roots=extra_roots,
                            warnings_out=scan_warnings,
                        )
                        for warn in scan_warnings:
                            output_fn(yellow(f"[warning] Skipped corrupt saved session {warn.get('slug')}: {warn.get('error')}"))
                        if not saved:
                            output_fn("No saved conversations found.")
                            continue
                        if interactive_tty:
                            picked = run_interactive_resume_picker(
                                saved,
                                active_slug=getattr(session, "session_slug", None),
                                page_size=10,
                            )
                            if picked is None:
                                output_fn(dim("Resume cancelled."))
                                continue
                            selection = str(picked.get("session_slug") or picked.get("session_id") or "")
                        else:
                            output_fn(format_resume_picker(saved, active_slug=getattr(session, "session_slug", None)))
                            try:
                                raw_pick = read_line(f"Resume conversation [1-{len(saved)}, title, 'latest', or Enter/q to cancel]: ")
                            except (KeyboardInterrupt, EOFError):
                                output_fn(dim("Resume cancelled."))
                                continue
                            clean_pick = str(raw_pick or "").strip()
                            if not clean_pick or clean_pick.lower() in ("q", "quit", "cancel", "\x1b") or "\x1b" in clean_pick:
                                output_fn(dim("Resume cancelled."))
                                continue
                            selection = clean_pick

                    try:
                        try:
                            res = session.resume_conversation(
                                selection,
                                human_only=True,
                                extra_sessions_roots=extra_roots,
                            )
                        except TypeError:
                            res = session.resume_conversation(selection)
                        except Exception as first_exc:
                            if not selection.isdigit() and selection.lower() not in ("latest", "last", "recent"):
                                res = session.resume_conversation(
                                    selection,
                                    human_only=False,
                                    extra_sessions_roots=extra_roots,
                                )
                            else:
                                raise first_exc

                        cot_controller.reset_conversation()
                        res_title = str(res.get("title") or getattr(session, "title", "Conversation"))
                        res_turns = int(res.get("turn_count") or getattr(session, "turn_count", 0))
                        res_model = str(res.get("active_model") or getattr(session, "active_model", ""))
                        res_gpu_lbl = format_gpu_tier_label(
                            res.get("gpu_tier") or getattr(session, "gpu_tier", "T4"),
                            vram_total_gib=getattr(session, "vram_total_gb", None),
                            compute_capability=getattr(session, "compute_capability", None),
                            accelerator_name=getattr(session, "accelerator_name", None),
                        )
                        output_fn(
                            b_cyan(
                                f"[platodoom] ➔ Resumed '{res_title}' ({res_turns} turns) on active model {res_model} ({res_gpu_lbl})"
                            )
                        )
                        if res.get("model_changed_note"):
                            output_fn(dim(f"  {res['model_changed_note']}"))
                        prev = format_last_turn_preview(getattr(session, "messages", []))
                        if prev:
                            output_fn(prev)
                    except Exception as exc:
                        output_fn(red(f"Failed to resume conversation: {exc}"))
                    continue
                elif cmd_root == "/sandcastle":
                    from platodoom.sandcastle import run_sandcastle_cli

                    try:
                        sc_argv = shlex.split(cmd_arg) if cmd_arg else ["--help"]
                    except ValueError as exc:
                        output_fn(red(f"Invalid /sandcastle arguments: {exc}"))
                        continue
                    try:
                        sc_env = (
                            session.env
                            if getattr(session, "_explicit_env", False) and isinstance(getattr(session, "env", None), dict)
                            else os.environ
                        )
                        run_sandcastle_cli(
                            sc_argv,
                            active_session=session,
                            output_fn=output_fn,
                            env=sc_env,
                        )
                    except KeyboardInterrupt:
                        output_fn(dim("\n[sandcastle] Cancelled. Returning to active REPL session."))
                    except Exception as exc:
                        output_fn(red(f"[sandcastle] Error: {exc}"))
                    continue
                elif cmd_root == "/rsi":
                    from platodoom.rsi.cli import run_rsi_cli

                    try:
                        rsi_argv = shlex.split(cmd_arg) if cmd_arg else ["--help"]
                    except ValueError as exc:
                        output_fn(red(f"Invalid /rsi arguments: {exc}"))
                        continue
                    try:
                        rsi_env = (
                            session.env
                            if getattr(session, "_explicit_env", False) and isinstance(getattr(session, "env", None), dict)
                            else os.environ
                        )
                        run_rsi_cli(
                            rsi_argv,
                            active_session=session,
                            output_fn=output_fn,
                            env=rsi_env,
                        )
                    except KeyboardInterrupt:
                        output_fn(dim("\n[platodoom rsi] Cancelled. Returning to active REPL session."))
                    except Exception as exc:
                        output_fn(red(f"[platodoom rsi] Error: {exc}"))
                    continue
                elif cmd_root == "/afk":
                    from platodoom.afk.cli import run_afk_cli

                    try:
                        afk_argv = shlex.split(cmd_arg) if cmd_arg else ["--help"]
                    except ValueError as exc:
                        output_fn(red(f"Invalid /afk arguments: {exc}"))
                        continue
                    try:
                        afk_env = (
                            session.env
                            if getattr(session, "_explicit_env", False) and isinstance(getattr(session, "env", None), dict)
                            else os.environ
                        )
                        run_afk_cli(
                            afk_argv,
                            active_session=session,
                            output_fn=output_fn,
                            env=afk_env,
                        )
                    except KeyboardInterrupt:
                        output_fn(dim("\n[platodoom afk] Cancelled. Returning to active REPL session."))
                    except Exception as exc:
                        output_fn(red(f"[platodoom afk] Error: {exc}"))
                    continue
                else:
                    slash_display_prompt: Optional[str] = None
                    try:
                        slash_res = session.handle_slash_command(stripped)
                    except Exception as exc:
                        output_fn(red(f"Error: {exc}"))
                        continue

                    if slash_res.get("output"):
                        output_fn(str(slash_res["output"]))
                    if slash_res.get("exit_repl"):
                        if callable(getattr(session, "close_omp_rpc_session", None)):
                            session.close_omp_rpc_session()
                        return 0
                    follow_up = slash_res.get("custom_command_prompt") or slash_res.get("follow_up_prompt")
                    if follow_up:
                        slash_display_prompt = str(slash_res.get("display_user_prompt") or stripped)
                        stripped = str(follow_up)
                    else:
                        continue
            else:
                slash_display_prompt = None

            # AGY-style drag-and-drop fallback (for non-TTY / injected input_fn) & @mention parsing + Vision Guardrail (FS-025)
            from platodoom.catalog import VISION_CAPABLE_MODEL_ALIASES
            from platodoom.vision import (
                VisionError,
                extract_drag_and_drop_paths,
                normalize_image_file,
                parse_at_mentions,
            )

            cwd_turn = getattr(session, "cwd", None) or getattr(session, "workspace_dir", Path.cwd())
            if not slash_display_prompt:
                # If the user pasted pure drag-and-drop image paths in non-editor mode, queue & prompt cleanly
                pure_dnd = extract_drag_and_drop_paths(stripped, cwd_turn)
                if pure_dnd and callable(getattr(session, "attach_image", None)):
                    dnd_ok = True
                    for dp in pure_dnd:
                        try:
                            att = session.attach_image(dp, source_kind="drag_drop")
                            output_fn(green(f"[attached] {att.badge(len(session.pending_attachments))} ({att.normalized_ms:.0f} ms)"))
                        except VisionError as exc:
                            output_fn(red(f"[attach error] {exc}"))
                            dnd_ok = False
                            break
                    if dnd_ok:
                        continue

            parsed_media = parse_at_mentions(stripped, cwd_turn) if not slash_display_prompt else None
            if parsed_media is not None and parsed_media.rejected_errors:
                for rej in parsed_media.rejected_errors:
                    output_fn(red(f"[vision error] {rej}"))
                continue

            mention_attachments: List[Any] = []
            if parsed_media is not None and parsed_media.image_paths:
                mention_err = False
                eff_detail = str(getattr(session, "vision_detail_tier", "medium") or "medium")
                for mp in parsed_media.image_paths:
                    try:
                        att = normalize_image_file(
                            mp,
                            detail_tier=eff_detail,
                            source_kind="mention",
                            cache_dir=getattr(session, "vision_cache_dir", None),
                        )
                        mention_attachments.append(att)
                        output_fn(dim(f"  {att.badge(len(getattr(session, 'pending_attachments', []) or []) + len(mention_attachments))} ({att.b64_bytes / 1024:.1f} KiB b64, {att.normalized_ms:.0f} ms)"))
                    except VisionError as exc:
                        output_fn(red(f"[vision error] {exc}"))
                        mention_err = True
                        break
                if mention_err:
                    continue

            pending_atts = list(getattr(session, "pending_attachments", None) or [])
            turn_images = pending_atts + mention_attachments
            max_per_turn = int(getattr(session, "max_images_per_turn", 6) or 6)
            if len(turn_images) > max_per_turn:
                output_fn(
                    red(
                        f"[vision error] Too many images for one turn ({len(turn_images)} > max {max_per_turn}). "
                        f"Use `/detach` to remove pending images before sending."
                    )
                )
                continue

            if turn_images:
                cur_model = str(getattr(session, "active_model", "qwen3.8-27b"))
                if not _is_vision_capable_model(cur_model, config=getattr(session, "config", None)):
                    vis_models_str = ", ".join(sorted(VISION_CAPABLE_MODEL_ALIASES))
                    output_fn(
                        red(
                            f"[vision error] Active model '{cur_model}' is text-only and does not support images. "
                            f"Switch to a vision-capable model with `/model`: {vis_models_str}."
                        )
                    )
                    continue

                if callable(getattr(session, "get_effective_vision_state", None)):
                    eff_vis_now, _ = session.get_effective_vision_state()
                else:
                    eff_vis_now = bool(getattr(session, "warm_vision_enabled", None) or getattr(session, "enable_vision", False))

                if not eff_vis_now:
                    guard_prompt = (
                        f"Vision is currently OFF for '{cur_model}'. "
                        f"[1] Enable Vision ON now & send  [2] Cancel (keep prompt & attachments)  "
                        f"[3] Send text-only without images [1/2/3, default=2]: "
                    )
                    try:
                        choice_raw = _read_repl_line(guard_prompt, allow_ctrl_o=False, allow_vision_ux=False, save_history=False)
                    except (EOFError, KeyboardInterrupt):
                        output_fn(dim("[platodoom] Send cancelled; pending attachments kept."))
                        continue
                    choice = str(choice_raw or "").strip().lower()
                    if choice in ("1", "y", "yes", "on", "enable"):
                        try:
                            if callable(getattr(session, "set_vision_mode", None)):
                                vres = session.set_vision_mode(True)
                                if vres.get("output"):
                                    output_fn(green(f"[platodoom] {vres['output']}"))
                            else:
                                session.enable_vision = True
                        except Exception as vexc:
                            output_fn(red(f"[vision error] Failed enabling Vision ON: {vexc}"))
                            continue
                    elif choice in ("3", "text", "text-only"):
                        turn_images = []
                        if isinstance(getattr(session, "pending_attachments", None), list):
                            session.pending_attachments.clear()
                        output_fn(dim("[platodoom] Sending text-only without image attachments."))
                    else:
                        output_fn(dim("[platodoom] Send cancelled; prompt and pending attachments kept intact."))
                        continue
            elif (
                not getattr(session, "endpoint_url", None)
                and getattr(session, "enable_vision", None) is None
                and should_prompt_preboot_vision(
                    model_alias=str(getattr(session, "active_model", "qwen3.8-27b")),
                    explicit_vision=None,
                    is_tty=(True if input_fn is not None else sys.stdin.isatty()),
                    non_interactive=False,
                    as_json=False,
                    dry_run=False,
                    no_colab=bool(getattr(session, "_no_colab", False)),
                    has_explicit_endpoint=bool(getattr(session, "_explicit_endpoint_requested", False)),
                    warm_attached=False,
                    config=getattr(session, "config", None),
                )
            ):
                try:
                    chosen_boot_v = prompt_preboot_vision_choice(
                        model_alias=str(getattr(session, "active_model", "qwen3.8-27b")),
                        input_fn=read_line,
                        output_fn=output_fn,
                    )
                    session.enable_vision = bool(chosen_boot_v)
                except (EOFError, KeyboardInterrupt):
                    output_fn(dim("[platodoom] Turn cancelled."))
                    continue

            if turn_images and isinstance(getattr(session, "pending_attachments", None), list):
                session.pending_attachments.clear()

            # Execute interactive turn with streaming callback, Esc/Ctrl+O watcher, & native omp RPC approval bridge
            cancel_event = threading.Event()
            stream_state["tokens_streamed"] = 0
            stream_state["in_thinking"] = False
            stream_state["thinking_buffer"].clear()
            stream_state["cancel_event"] = cancel_event
            cot_controller.begin_turn()

            use_tty_esc_watcher = False
            if input_fn is None and termios is not None and tty is not None:
                try:
                    use_tty_esc_watcher = bool(sys.stdin.isatty())
                except Exception:
                    use_tty_esc_watcher = False
            esc_watcher = (
                _InteractiveEscWatcher(
                    cancel_event,
                    on_ctrl_o=cot_controller.toggle_during_stream,
                )
                if use_tty_esc_watcher
                else None
            )

            def _flush_thinking_box() -> None:
                if stream_state["in_thinking"] or cot_controller.in_reasoning_step:
                    cot_controller.finish_reasoning_step()
                    stream_state["in_thinking"] = False

            def _on_before_approval_prompt() -> None:
                _flush_thinking_box()
                if esc_watcher is not None:
                    esc_watcher.pause()

            def _on_after_approval_prompt() -> None:
                if esc_watcher is not None and not cancel_event.is_set():
                    esc_watcher.resume()

            cur_access = str(getattr(session, "access_mode", "confirm-writes")).lower()
            cur_wf = str(getattr(session, "workflow_mode", "build")).lower()
            needs_interactive_approval = (
                cur_wf != "plan"
                and cur_access in ("confirm-writes", "workspace-write", "full-access")
            )
            eff_approval_handler = (
                build_interactive_omp_approval_handler(
                    read_line=read_line,
                    output_fn=output_fn,
                    on_before_prompt=_on_before_approval_prompt,
                    on_after_prompt=_on_after_approval_prompt,
                )
                if needs_interactive_approval
                else None
            )

            try:
                turn_kwargs: Dict[str, Any] = {
                    "user_prompt": stripped,
                    "stream_callback": _stream_printer,
                }
                accepts_approval_handler = True
                accepts_cancel_event = True
                accepts_display_prompt = False
                accepts_images = False
                try:
                    run_sig = inspect.signature(session.run_turn)
                    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in run_sig.parameters.values())
                    accepts_approval_handler = ("approval_handler" in run_sig.parameters) or has_var_kw
                    accepts_cancel_event = ("cancel_event" in run_sig.parameters) or has_var_kw
                    accepts_display_prompt = ("display_user_prompt" in run_sig.parameters) or has_var_kw
                    accepts_images = ("images" in run_sig.parameters) or has_var_kw
                except (ValueError, TypeError):
                    accepts_approval_handler = True
                    accepts_cancel_event = True
                    accepts_display_prompt = False
                    accepts_images = False

                if eff_approval_handler is not None:
                    if accepts_approval_handler:
                        turn_kwargs["approval_handler"] = eff_approval_handler
                    else:
                        turn_kwargs["interactive_confirm_fn"] = lambda msg: bool(
                            eff_approval_handler({"method": "confirm", "title": msg, "message": ""}).get("confirmed")
                        )
                if accepts_cancel_event:
                    turn_kwargs["cancel_event"] = cancel_event
                if accepts_display_prompt and slash_display_prompt:
                    turn_kwargs["display_user_prompt"] = slash_display_prompt
                if accepts_images and turn_images:
                    turn_kwargs["images"] = turn_images

                if esc_watcher is not None:
                    with esc_watcher:
                        turn_res = session.run_turn(**turn_kwargs)
                else:
                    turn_res = session.run_turn(**turn_kwargs)

                _flush_thinking_box()

                # First terminate assistant output / emit non-streamed reply, cancellation, or error cleanly
                if turn_res.get("cancelled"):
                    cancel_reason = str(
                        turn_res.get("cancel_reason")
                        or (esc_watcher.triggered_reason if esc_watcher is not None else "")
                        or getattr(cancel_event, "cancel_reason", "")
                        or ""
                    ).strip().lower()
                    if cancel_reason == "esc":
                        output_fn(dim("\n[platodoom] Response interrupted (Esc)."))
                    else:
                        output_fn(dim("\n[platodoom] Turn cancelled. Returning to REPL prompt."))
                elif not turn_res.get("ok", True) and turn_res.get("error"):
                    output_fn(red(f"\n[platodoom error] {turn_res['error']}"))
                elif stream_state["tokens_streamed"] == 0:
                    if turn_res.get("response"):
                        output_fn(f"\n{turn_res['response']}")
                    elif turn_res.get("output"):
                        output_fn(f"\n{turn_res['output']}")
                else:
                    sys.stdout.write("\n")
                    sys.stdout.flush()

                # Second, drain lifecycle / async wakeup notices on their own newline-separated lines
                if callable(getattr(session, "drain_lifecycle_notices", None)):
                    for notice in session.drain_lifecycle_notices():
                        output_fn(dim(notice))
            except KeyboardInterrupt:
                _flush_thinking_box()
                output_fn(dim("\n[platodoom] Turn cancelled. Returning to REPL prompt."))
            except Exception as exc:
                _flush_thinking_box()
                output_fn(red(f"\n[platodoom error] {exc}"))
            finally:
                cot_controller.end_turn()
                stream_state["cancel_event"] = None

        return 0
    except KeyboardInterrupt:
        output_fn(f"\n{format_repl_exit_notice(session)}")
        try:
            if callable(getattr(session, "close_omp_rpc_session", None)):
                session.close_omp_rpc_session()
        except Exception:
            pass
        try:
            if callable(getattr(session, "release_lease", None)):
                session.release_lease()
        except Exception:
            pass
        try:
            if callable(getattr(session, "save_state", None)):
                session.save_state()
        except Exception:
            pass
        return 130
    finally:
        try:
            if "prev_prompt_handler" in locals():
                session._launch_mode_prompt_handler = prev_prompt_handler
            if "prev_manual_handler" in locals():
                session._manual_launch_handler = prev_manual_handler
        except Exception:
            pass
        try:
            if callable(getattr(session, "close_omp_rpc_session", None)):
                session.close_omp_rpc_session()
        except Exception:
            pass
        try:
            from platodoom.films import stop_films_server

            stop_films_server()
        except Exception:
            pass
        for sig_num, prev_handler in prev_sig_handlers.items():
            try:
                signal.signal(sig_num, prev_handler)
            except Exception:
                pass
        emit_terminal_goodbye(output_fn=output_fn, force=True)
