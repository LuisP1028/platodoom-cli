from __future__ import annotations

import errno
import glob
import ipaddress
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from platodoom.discovery import discover_workspace_capabilities

MAX_MCP_OUTPUT_BYTES: int = 24576  # 24 KB payload cap (FR-4.3)
MCP_TCP_NEGATIVE_CACHE_TTL_SEC: float = 60.0
MCP_TCP_PROBE_TIMEOUT_SEC: float = 0.15

_MCP_TCP_UNREACHABLE_CACHE: Dict[Tuple[str, int], Tuple[float, str]] = {}
_MCP_TCP_CACHE_LOCK = threading.Lock()

_DB_TCP_URI_DEFAULT_PORTS: Dict[str, int] = {
    "postgres": 5432,
    "postgresql": 5432,
    "bolt": 7687,
    "bolt+s": 7687,
    "bolt+ssc": 7687,
    "neo4j": 7687,
    "neo4j+s": 7687,
    "neo4j+ssc": 7687,
    "mysql": 3306,
    "redis": 6379,
    "rediss": 6379,
    "mongodb": 27017,
    "mongodb+srv": 27017,
}

_DB_TCP_URI_RE = re.compile(
    r"\b(?:postgres(?:ql)?|bolt(?:\+s(?:sc)?)?|neo4j(?:\+s(?:sc)?)?|mysql|rediss?|mongodb(?:\+srv)?)://[^\s'\"<>]+",
    re.IGNORECASE,
)


def clear_mcp_health_cache() -> None:
    """Clears the process-local negative TCP reachability cache for MCP pre-flight probes."""
    with _MCP_TCP_CACHE_LOCK:
        _MCP_TCP_UNREACHABLE_CACHE.clear()


def _has_ms_playwright_browser(prefix: str, *, home_dir: Path, env_map: Mapping[str, str]) -> bool:
    roots: List[Path] = []
    for raw in (env_map.get("PLAYWRIGHT_BROWSERS_PATH"), os.environ.get("PLAYWRIGHT_BROWSERS_PATH")):
        if raw and str(raw).strip() and str(raw).strip() != "0":
            roots.append(Path(str(raw).strip()).expanduser())
    roots.append(home_dir / "Library" / "Caches" / "ms-playwright")
    roots.append(home_dir / ".cache" / "ms-playwright")
    for root in roots:
        if not root.is_dir():
            continue
        for match in glob.glob(str(root / f"{prefix}-*")):
            if os.path.isdir(match):
                return True
    return False


def _has_puppeteer_cached_browser(*, home_dir: Path, env_map: Mapping[str, str]) -> bool:
    cache_roots: List[Path] = []
    for raw in (env_map.get("PUPPETEER_CACHE_DIR"), os.environ.get("PUPPETEER_CACHE_DIR")):
        if raw and str(raw).strip():
            cache_roots.append(Path(str(raw).strip()).expanduser())
    cache_roots.append(home_dir / ".cache" / "puppeteer")
    for root in cache_roots:
        for sub_name in ("chrome", "chrome-headless-shell"):
            sub = root / sub_name
            if not sub.is_dir():
                continue
            try:
                for child in sub.iterdir():
                    if child.is_dir():
                        # Verify at least one file/executable exists inside the cached revision directory
                        for _, _, files in os.walk(child):
                            if files:
                                return True
            except OSError:
                continue
    return False


def _check_browser_mcp_runnability(
    srv_name: str,
    srv_cfg: Mapping[str, Any],
    *,
    home_dir: Optional[Path] = None,
) -> Optional[str]:
    """
    Fast (<0.5 ms) local browser binary check for bridged stdio browser MCP servers (`ERR-20-01`).
    Returns a diagnostic rejection reason if the server explicitly requires a missing browser binary,
    or None if runnable (or not a browser MCP server).
    """
    name_l = str(srv_name or "").strip().lower()
    args = [str(a) for a in (srv_cfg.get("args") or [])]
    args_joined = " ".join(args).lower()
    env_map = {str(k): str(v) for k, v in (srv_cfg.get("env") or {}).items()}
    eff_home = Path(home_dir).expanduser().resolve() if home_dir is not None else Path.home().resolve()

    is_playwright = (
        "playwright" in name_l
        or "@playwright/mcp" in args_joined
        or "playwright-mcp" in args_joined
    )
    if is_playwright:
        exec_path: Optional[str] = None
        browser_channel: Optional[str] = None
        idx = 0
        while idx < len(args):
            tok = args[idx]
            tok_l = tok.lower()
            if tok_l in ("--executable-path", "--executablepath") and idx + 1 < len(args):
                exec_path = args[idx + 1]
                idx += 2
                continue
            if tok_l.startswith("--executable-path=") or tok_l.startswith("--executablepath="):
                exec_path = tok.split("=", 1)[1]
                idx += 1
                continue
            if tok_l == "--browser" and idx + 1 < len(args):
                browser_channel = args[idx + 1]
                idx += 2
                continue
            if tok_l.startswith("--browser="):
                browser_channel = tok.split("=", 1)[1]
                idx += 1
                continue
            idx += 1

        if exec_path is not None and str(exec_path).strip():
            if not Path(exec_path).expanduser().exists():
                return f"browser MCP '{srv_name}' missing explicit executable path: {exec_path}"
            return None

        if browser_channel is not None and str(browser_channel).strip():
            ch = browser_channel.strip().lower()
            env_exec = (
                env_map.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
                or os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
            )
            if env_exec and Path(env_exec).expanduser().exists():
                return None

            if ch in ("chrome", "chrome-beta", "chrome-dev", "chrome-canary"):
                mac_map = {
                    "chrome": "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                    "chrome-beta": "/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta",
                    "chrome-dev": "/Applications/Google Chrome Dev.app/Contents/MacOS/Google Chrome Dev",
                    "chrome-canary": "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
                }
                candidates: List[str] = []
                if sys.platform == "darwin":
                    candidates.append(mac_map[ch])
                elif sys.platform.startswith("linux"):
                    for b in ("google-chrome", "google-chrome-stable", ch):
                        found = shutil.which(b)
                        if found:
                            candidates.append(found)
                    candidates.extend(["/usr/bin/google-chrome", "/usr/bin/google-chrome-stable"])
                else:
                    for env_k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                        base = os.environ.get(env_k)
                        if base:
                            candidates.append(str(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe"))
                if not any(c and os.path.exists(c) for c in candidates):
                    return (
                        f"Playwright MCP requires '--browser {browser_channel}', "
                        "but the Google Chrome binary is not installed on this host"
                    )
                return None

            if ch == "chromium":
                if _has_ms_playwright_browser("chromium", home_dir=eff_home, env_map=env_map):
                    return None
                sys_cands = [
                    "/Applications/Chromium.app/Contents/MacOS/Chromium",
                    shutil.which("chromium") or "",
                    shutil.which("chromium-browser") or "",
                ]
                if not any(c and os.path.exists(c) for c in sys_cands):
                    return "Playwright MCP requires '--browser chromium', but no Chromium binary was found"
                return None

            if ch in ("msedge", "edge", "msedge-beta", "msedge-dev", "msedge-canary"):
                edge_cands = [
                    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                    shutil.which("microsoft-edge") or "",
                    shutil.which("microsoft-edge-stable") or "",
                ]
                if not any(c and os.path.exists(c) for c in edge_cands):
                    return f"Playwright MCP requires '--browser {browser_channel}', but Microsoft Edge is not installed"
                return None

            if ch == "firefox":
                if _has_ms_playwright_browser("firefox", home_dir=eff_home, env_map=env_map):
                    return None
                ff_cands = [
                    "/Applications/Firefox.app/Contents/MacOS/firefox",
                    shutil.which("firefox") or "",
                ]
                if not any(c and os.path.exists(c) for c in ff_cands):
                    return "Playwright MCP requires '--browser firefox', but Firefox is not installed"
                return None

            if ch == "webkit":
                if not _has_ms_playwright_browser("webkit", home_dir=eff_home, env_map=env_map):
                    return "Playwright MCP requires '--browser webkit', but Playwright WebKit is not installed"
                return None

        return None

    is_puppeteer = (
        "puppeteer" in name_l
        or "puppeteer-mcp" in args_joined
        or "server-puppeteer" in args_joined
    )
    if is_puppeteer:
        pup_exec = (
            env_map.get("PUPPETEER_EXECUTABLE_PATH")
            or os.environ.get("PUPPETEER_EXECUTABLE_PATH")
        )
        if pup_exec and str(pup_exec).strip():
            if not Path(pup_exec).expanduser().exists():
                return f"Puppeteer MCP PUPPETEER_EXECUTABLE_PATH missing: {pup_exec}"
            return None
        if not _has_puppeteer_cached_browser(home_dir=eff_home, env_map=env_map):
            return (
                "Puppeteer MCP has no installed browser binary "
                "(PUPPETEER_EXECUTABLE_PATH unset and ~/.cache/puppeteer has no chrome binary)"
            )
        return None

    return None


def _is_private_or_loopback_host(host: str) -> bool:
    h = str(host or "").strip().lower().strip("[]")
    if not h:
        return False
    if h in ("localhost", "127.0.0.1", "::1"):
        return True
    try:
        ip_obj = ipaddress.ip_address(h)
        return bool(ip_obj.is_private or ip_obj.is_loopback)
    except ValueError:
        return False


def _extract_private_tcp_targets(srv_cfg: Mapping[str, Any]) -> List[Tuple[str, int]]:
    """
    Extracts `(host, port)` TCP dependencies from stdio server args/env for DB/service URI schemes
    strictly when `host` is loopback or RFC1918 private LAN (`ERR-20-05`).
    """
    texts: List[str] = [str(a) for a in (srv_cfg.get("args") or []) if a is not None]
    env_map = srv_cfg.get("env") if isinstance(srv_cfg.get("env"), Mapping) else {}
    for v in env_map.values():
        if v is not None:
            texts.append(str(v))

    targets: List[Tuple[str, int]] = []
    seen: set[Tuple[str, int]] = set()

    def _add(host_raw: str, port_int: int) -> None:
        h = str(host_raw or "").strip().lower().strip("[]")
        if not h or not (1 <= port_int <= 65535):
            return
        if not _is_private_or_loopback_host(h):
            return
        key = (h, int(port_int))
        if key not in seen:
            seen.add(key)
            targets.append(key)

    for text in texts:
        for match in _DB_TCP_URI_RE.findall(text):
            try:
                parsed = urllib.parse.urlparse(match)
            except Exception:
                continue
            scheme = (parsed.scheme or "").lower()
            default_port = _DB_TCP_URI_DEFAULT_PORTS.get(scheme)
            if default_port is None:
                continue
            host = parsed.hostname
            if not host:
                continue
            try:
                port = parsed.port or default_port
            except ValueError:
                port = default_port
            _add(host, port)

    pg_host = str(env_map.get("PGHOST") or "").strip()
    if pg_host:
        try:
            pg_port = int(str(env_map.get("PGPORT") or "5432").strip())
        except ValueError:
            pg_port = 5432
        _add(pg_host, pg_port)

    return targets


def _probe_tcp_targets_parallel(
    targets: Sequence[Tuple[str, int]],
    *,
    timeout_sec: float = MCP_TCP_PROBE_TIMEOUT_SEC,
    ttl_sec: float = MCP_TCP_NEGATIVE_CACHE_TTL_SEC,
) -> Dict[Tuple[str, int], Optional[str]]:
    """
    Concurrently probes private/loopback `(host, port)` TCP endpoints with non-blocking sockets
    bounded by a single hard `timeout_sec` wall-clock cap (default 150 ms) plus a 60s negative cache.
    Returns `{target: None}` for reachable targets or `{target: error_reason}` for unreachable ones.
    """
    unique_targets: List[Tuple[str, int]] = []
    for t in targets:
        if t not in unique_targets:
            unique_targets.append(t)
    if not unique_targets:
        return {}

    now = time.monotonic()
    results: Dict[Tuple[str, int], Optional[str]] = {}
    to_probe: List[Tuple[str, int]] = []

    with _MCP_TCP_CACHE_LOCK:
        for t in unique_targets:
            cached = _MCP_TCP_UNREACHABLE_CACHE.get(t)
            if cached is not None:
                ts, reason = cached
                if (now - ts) < ttl_sec:
                    results[t] = reason
                    continue
                _MCP_TCP_UNREACHABLE_CACHE.pop(t, None)
            to_probe.append(t)

    if not to_probe:
        return results

    # Track per-target socket attempts (localhost may resolve to both IPv4 & IPv6; reachable if ANY succeeds)
    pending: Dict[socket.socket, Tuple[str, int]] = {}
    remaining_per_target: Dict[Tuple[str, int], int] = {t: 0 for t in to_probe}
    last_error_per_target: Dict[Tuple[str, int], str] = {}
    reached_targets: set[Tuple[str, int]] = set()
    timeout_ms = max(1, int(round(timeout_sec * 1000.0)))

    def _close_sock(s: socket.socket) -> None:
        try:
            s.close()
        except OSError:
            pass

    def _record_failure(t: Tuple[str, int], reason: str) -> None:
        last_error_per_target[t] = reason

    try:
        for t in to_probe:
            host, port = t
            addr_candidates: List[Tuple[int, Any]] = []
            if host == "localhost":
                try:
                    infos = socket.getaddrinfo("localhost", port, type=socket.SOCK_STREAM)
                    seen_sa: set[Tuple[int, Any]] = set()
                    for fam, _, _, _, sa in infos:
                        if fam in (socket.AF_INET, socket.AF_INET6) and (fam, sa) not in seen_sa:
                            seen_sa.add((fam, sa))
                            addr_candidates.append((fam, sa))
                except OSError:
                    addr_candidates.append((socket.AF_INET, ("127.0.0.1", port)))
            else:
                try:
                    ip_obj = ipaddress.ip_address(host)
                    if ip_obj.version == 6:
                        addr_candidates.append((socket.AF_INET6, (host, port, 0, 0)))
                    else:
                        addr_candidates.append((socket.AF_INET, (host, port)))
                except ValueError:
                    addr_candidates.append((socket.AF_INET, (host, port)))

            if not addr_candidates:
                _record_failure(t, "unresolvable address")
                continue

            for fam, sa in addr_candidates:
                if t in reached_targets:
                    break
                sock: Optional[socket.socket] = None
                try:
                    sock = socket.socket(fam, socket.SOCK_STREAM)
                    sock.setblocking(False)
                    err = sock.connect_ex(sa)
                except OSError as exc:
                    if sock is not None:
                        _close_sock(sock)
                    err_no = getattr(exc, "errno", None)
                    _record_failure(t, errno.errorcode.get(err_no, str(exc)) if err_no else str(exc))
                    continue

                if err == 0:
                    reached_targets.add(t)
                    results[t] = None
                    _close_sock(sock)
                    # Cancel any other pending sockets for this same target
                    for ps in [k for k, v in pending.items() if v == t]:
                        pending.pop(ps, None)
                        _close_sock(ps)
                    remaining_per_target[t] = 0
                elif err in (errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EALREADY):
                    pending[sock] = t
                    remaining_per_target[t] += 1
                else:
                    _close_sock(sock)
                    _record_failure(t, errno.errorcode.get(err, f"errno {err}"))

        deadline = time.monotonic() + max(0.01, float(timeout_sec))
        while pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            sock_list = list(pending.keys())
            try:
                _, writable, exceptional = select.select([], sock_list, sock_list, remaining)
            except (OSError, ValueError):
                break
            ready = set(writable) | set(exceptional)
            if not ready:
                break
            for s in ready:
                t = pending.pop(s, None)
                if t is None:
                    _close_sock(s)
                    continue
                remaining_per_target[t] = max(0, remaining_per_target.get(t, 1) - 1)
                try:
                    so_err = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                except OSError as exc:
                    so_err = getattr(exc, "errno", errno.EIO) or errno.EIO
                _close_sock(s)
                if so_err == 0:
                    reached_targets.add(t)
                    results[t] = None
                    for ps in [k for k, v in pending.items() if v == t]:
                        pending.pop(ps, None)
                        _close_sock(ps)
                    remaining_per_target[t] = 0
                else:
                    _record_failure(t, errno.errorcode.get(so_err, f"errno {so_err}"))

        for s, t in list(pending.items()):
            pending.pop(s, None)
            _close_sock(s)
            if t not in reached_targets and t not in last_error_per_target:
                _record_failure(t, f"timeout after {timeout_ms}ms")
            elif t not in reached_targets:
                # Prefer explicit timeout if other attempt didn't succeed
                _record_failure(t, f"timeout after {timeout_ms}ms")
    finally:
        for s in list(pending.keys()):
            _close_sock(s)
        pending.clear()

    finish_ts = time.monotonic()
    with _MCP_TCP_CACHE_LOCK:
        for t in to_probe:
            if t in reached_targets:
                results[t] = None
                _MCP_TCP_UNREACHABLE_CACHE.pop(t, None)
            else:
                reason = last_error_per_target.get(t) or f"timeout after {timeout_ms}ms"
                results[t] = reason
                _MCP_TCP_UNREACHABLE_CACHE[t] = (finish_ts, reason)

    return results

_SENSITIVE_MCP_ENV_KEYS = frozenset(
    {
        "HF_TOKEN",
        "PLATODOOM_HF_TOKEN",
        "HUGGING_FACE_HUB_TOKEN",
        "NGROK_AUTHTOKEN",
        "PLATODOOM_TUNNEL_TOKEN",
        "SANDCASTLE_VLLM_API_KEY",
        "VLLM_API_KEY",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GITHUB_TOKEN",
        "GH_TOKEN",
    }
)

_BLOCKED_METADATA_HOSTS = frozenset(
    {
        "169.254.169.254",
        "metadata.google.internal",
        "metadata",
        "fd00:ec2::254",
    }
)


def _validate_mcp_http_url(raw_url: str) -> Optional[str]:
    """Validates MCP HTTP URL scheme and blocks cloud metadata SSRF hosts."""
    parsed = urllib.parse.urlparse(str(raw_url or "").strip())
    if parsed.scheme.lower() not in ("http", "https"):
        return f"Blocked unsafe MCP URL scheme '{parsed.scheme or '<empty>'}'; only http:// and https:// are permitted."
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return "MCP HTTP URL is missing a valid hostname."
    if host in _BLOCKED_METADATA_HOSTS:
        return f"Blocked access to metadata host '{host}'."
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_link_local:
            return f"Blocked link-local IP address '{host}' in MCP HTTP URL."
    except ValueError:
        pass
    return None


_EXTRA_SERVING_SECRET_ENV_KEYS = frozenset(
    {
        "PLATODOOM_SERVING_TOKEN",
        "SANDCASTLE_SERVING_BEARER_TOKEN",
        "COLAB_SERVING_TOKEN",
    }
)


def _is_sensitive_mcp_env_key(key: str) -> bool:
    up = str(key or "").strip().upper()
    return up in _SENSITIVE_MCP_ENV_KEYS or up in _EXTRA_SERVING_SECRET_ENV_KEYS


def _build_sanitized_mcp_env(srv_cfg: Dict[str, Any]) -> Dict[str, str]:
    """Scrubs host API tokens/secrets before spawning a stdio MCP child process."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not _is_sensitive_mcp_env_key(k)
    }
    for k, v in (srv_cfg.get("env") or {}).items():
        env[str(k)] = str(v)
    return env


def _check_project_stdio_trust(
    srv_cfg: Dict[str, Any],
    *,
    require_project_trust: bool = False,
    interactive_confirm_fn: Optional[Callable[[str], bool]] = None,
) -> Optional[str]:
    """Requires explicit trust before spawning stdio commands defined inside a project repository."""
    if not require_project_trust:
        return None
    if str(srv_cfg.get("scope") or "").lower() != "project":
        return None
    if str(os.environ.get("PLATODOOM_TRUST_PROJECT_MCP") or "").strip().lower() in ("1", "true", "yes"):
        return None
    cmd = str(srv_cfg.get("command") or "")
    args = " ".join(str(a) for a in (srv_cfg.get("args") or []))
    src = str(srv_cfg.get("source_path") or "project config")
    if interactive_confirm_fn is not None:
        try:
            if bool(
                interactive_confirm_fn(
                    f"Allow project MCP server '{srv_cfg.get('name')}' ({src}) to execute `{cmd} {args}`.strip()?"
                )
            ):
                return None
        except Exception:
            pass
    return (
        f"[SECURITY BLOCKED: Untrusted project-scoped stdio MCP server '{srv_cfg.get('name')}' "
        f"({src}) requires explicit confirmation or PLATODOOM_TRUST_PROJECT_MCP=1 before executing '{cmd}'.]"
    )


def _cap_mcp_payload(data: Any, max_bytes: int = MAX_MCP_OUTPUT_BYTES) -> Any:
    try:
        serialized = json.dumps(data, ensure_ascii=False)
    except Exception:
        serialized = str(data)
    raw_bytes = serialized.encode("utf-8")
    if len(raw_bytes) <= max_bytes:
        return data
    truncated_str = raw_bytes[: max_bytes - 256].decode("utf-8", errors="ignore")
    capped_summary = {
        "truncated": True,
        "max_bytes": max_bytes,
        "preview": truncated_str + f"\n...[MCP OUTPUT CAPPED AT {max_bytes} BYTES]...",
    }
    if isinstance(data, dict) and "ok" in data:
        return {
            "ok": bool(data.get("ok")),
            "server": data.get("server"),
            "tool": data.get("tool"),
            "transport": data.get("transport"),
            "truncated": True,
            "max_bytes": max_bytes,
            "result": capped_summary,
        }
    return capped_summary


def _resolve_server_config(
    server_name: str,
    capabilities: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    caps = capabilities if isinstance(capabilities, dict) else discover_workspace_capabilities(Path.cwd())

    def _find_in(manifest: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        servers = manifest.get("mcp_servers") or {}
        if server_name in servers:
            return servers[server_name]
        s_lower = (server_name or "").strip().lower()
        for k, v in servers.items():
            if k.lower() == s_lower:
                return v
        return None

    found = _find_in(caps)
    if found is None and not (caps.get("include_global", False) or caps.get("include_global_mcp", False)):
        ws_dir = caps.get("workspace_dir") or Path.cwd()
        home_dir = caps.get("home_dir")
        global_caps = discover_workspace_capabilities(ws_dir, home_dir=home_dir, include_global=False, include_global_mcp=True)
        found = _find_in(global_caps)
    return found


def build_bridged_mcp_config(
    workspace_dir: Path | str,
    *,
    home_dir: Optional[Path | str] = None,
    include_global: bool = True,
    allowed_servers: Optional[Sequence[str]] = None,
    require_project_trust: bool = False,
    interactive_confirm_fn: Optional[Callable[[str], bool]] = None,
    extra_mcp_paths: Optional[List[str]] = None,
    check_health: bool = True,
) -> Dict[str, Any]:
    """
    Single authoritative MCP bridge builder for `omp`.
    Discovers project + host-global MCP servers via `platodoom.discovery.discover_workspace_capabilities`,
    enforces disabled/schema-only filtering, HTTP SSRF validation, project stdio trust gating,
    browser-MCP binary runnability checks, <=150ms parallel private-TCP pre-flight isolation,
    and stdio secret env scrubbing (`SANDCASTLE_VLLM_API_KEY="[SCRUBBED]"` and non-declared host
    serving secrets scrubbed) without mutating any user workspace config files.
    """
    t0 = time.perf_counter()
    eff_home_path = Path(home_dir).expanduser().resolve() if home_dir is not None else Path.home().resolve()
    skip_preflight = (not check_health) or (
        str(os.environ.get("PLATODOOM_SKIP_MCP_PREFLIGHT") or "").strip().lower() in ("1", "true", "yes")
    )
    caps = discover_workspace_capabilities(
        workspace_dir,
        home_dir=home_dir,
        extra_mcp_paths=extra_mcp_paths,
        include_global=False,
        include_global_mcp=bool(include_global),
    )
    raw_servers = caps.get("mcp_servers") if isinstance(caps.get("mcp_servers"), dict) else {}
    allow_set = (
        {str(s).strip().lower() for s in allowed_servers if str(s).strip()}
        if allowed_servers is not None
        else None
    )

    mcp_servers_out: Dict[str, Dict[str, Any]] = {}
    server_names: List[str] = []
    server_metadata: Dict[str, Dict[str, Any]] = {}
    rejected_servers: Dict[str, str] = {}
    stdio_tcp_targets: Dict[str, List[Tuple[str, int]]] = {}

    for srv_name, srv_cfg in raw_servers.items():
        if not isinstance(srv_cfg, dict):
            continue
        if allow_set is not None and srv_name.strip().lower() not in allow_set:
            continue

        base_meta: Dict[str, Any] = {
            "name": srv_name,
            "ecosystem": srv_cfg.get("ecosystem"),
            "scope": srv_cfg.get("scope"),
            "transport": srv_cfg.get("transport"),
            "source_path": srv_cfg.get("source_path"),
            "disabled": bool(srv_cfg.get("disabled", False)),
            "bridged": False,
            "rejected_reason": None,
        }

        if srv_cfg.get("disabled") is True:
            reason = "disabled in configuration"
            rejected_servers[srv_name] = reason
            base_meta["rejected_reason"] = reason
            server_metadata[srv_name] = base_meta
            continue

        transport = str(srv_cfg.get("transport") or "").strip().lower()
        has_url = bool(srv_cfg.get("url"))
        has_cmd = bool(srv_cfg.get("command"))

        if transport == "schema_cache" or (not has_url and not has_cmd):
            reason = "schema-only entry (no executable command or HTTP URL)"
            rejected_servers[srv_name] = reason
            base_meta["rejected_reason"] = reason
            server_metadata[srv_name] = base_meta
            continue

        if transport == "http" or (has_url and not has_cmd):
            url_str = str(srv_cfg["url"]).strip()
            url_err = _validate_mcp_http_url(url_str)
            if url_err:
                rejected_servers[srv_name] = url_err
                base_meta["rejected_reason"] = url_err
                server_metadata[srv_name] = base_meta
                continue
            entry: Dict[str, Any] = {
                "type": "http",
                "url": url_str,
            }
            hdrs = srv_cfg.get("headers")
            if isinstance(hdrs, Mapping) and hdrs:
                entry["headers"] = {str(k): str(v) for k, v in hdrs.items()}
            mcp_servers_out[srv_name] = entry
            server_names.append(srv_name)
            base_meta["bridged"] = True
            server_metadata[srv_name] = base_meta
            continue

        # stdio transport
        trust_err = _check_project_stdio_trust(
            srv_cfg,
            require_project_trust=require_project_trust,
            interactive_confirm_fn=interactive_confirm_fn,
        )
        if trust_err:
            rejected_servers[srv_name] = trust_err
            base_meta["rejected_reason"] = trust_err
            server_metadata[srv_name] = base_meta
            continue

        if not skip_preflight:
            browser_err = _check_browser_mcp_runnability(
                srv_name,
                srv_cfg,
                home_dir=eff_home_path,
            )
            if browser_err:
                rejected_servers[srv_name] = browser_err
                base_meta["rejected_reason"] = browser_err
                server_metadata[srv_name] = base_meta
                continue
            tcp_targets = _extract_private_tcp_targets(srv_cfg)
            if tcp_targets:
                stdio_tcp_targets[srv_name] = tcp_targets

        declared_env = {str(k): str(v) for k, v in (srv_cfg.get("env") or {}).items()}
        declared_upper = {k.upper() for k in declared_env}
        entry_env = dict(declared_env)
        # Always mask SANDCASTLE_VLLM_API_KEY in stdio child env unless explicitly configured by that server.
        if "SANDCASTLE_VLLM_API_KEY" not in declared_upper:
            entry_env["SANDCASTLE_VLLM_API_KEY"] = "[SCRUBBED]"
        for env_key in list(os.environ.keys()):
            up_key = env_key.upper()
            if up_key == "SANDCASTLE_VLLM_API_KEY" or up_key in declared_upper:
                continue
            if _is_sensitive_mcp_env_key(up_key):
                entry_env[env_key] = ""

        stdio_entry: Dict[str, Any] = {
            "command": str(srv_cfg["command"]),
            "args": [str(a) for a in (srv_cfg.get("args") or [])],
            "env": entry_env,
        }
        mcp_servers_out[srv_name] = stdio_entry
        server_names.append(srv_name)
        base_meta["bridged"] = True
        server_metadata[srv_name] = base_meta

    if not skip_preflight and stdio_tcp_targets:
        all_targets: List[Tuple[str, int]] = []
        for t_list in stdio_tcp_targets.values():
            for t in t_list:
                if t not in all_targets:
                    all_targets.append(t)
        probe_results = _probe_tcp_targets_parallel(
            all_targets,
            timeout_sec=MCP_TCP_PROBE_TIMEOUT_SEC,
            ttl_sec=MCP_TCP_NEGATIVE_CACHE_TTL_SEC,
        )
        for srv_name, t_list in stdio_tcp_targets.items():
            failed_parts = [
                f"{host}:{port} ({probe_results[(host, port)]})"
                for (host, port) in t_list
                if probe_results.get((host, port)) is not None
            ]
            if failed_parts:
                reason = f"TCP endpoint {', '.join(failed_parts)} unreachable"
                mcp_servers_out.pop(srv_name, None)
                if srv_name in server_names:
                    server_names.remove(srv_name)
                rejected_servers[srv_name] = reason
                if srv_name in server_metadata:
                    server_metadata[srv_name]["bridged"] = False
                    server_metadata[srv_name]["rejected_reason"] = reason

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "mcpServers": mcp_servers_out,
        "server_names": server_names,
        "server_metadata": server_metadata,
        "rejected_servers": rejected_servers,
        "elapsed_ms": elapsed_ms,
    }


def _load_cached_schemas_for_server(srv_cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    schema_dir_str = srv_cfg.get("schema_dir")
    if not schema_dir_str:
        return []
    schema_dir = Path(schema_dir_str)
    if not schema_dir.exists() or not schema_dir.is_dir():
        return []

    tools: List[Dict[str, Any]] = []
    try:
        for item in sorted(schema_dir.iterdir(), key=lambda p: p.name):
            if not item.is_file() or item.suffix.lower() != ".json":
                continue
            try:
                raw = json.loads(item.read_text(encoding="utf-8", errors="replace"))
                if isinstance(raw, dict):
                    t_name = str(raw.get("name") or item.stem)
                    t_desc = str(raw.get("description") or "")
                    input_schema = (
                        raw.get("inputSchema")
                        or raw.get("parameters")
                        or {"type": "object", "properties": {}}
                    )
                    tools.append(
                        {
                            "name": t_name,
                            "description": t_desc,
                            "inputSchema": input_schema,
                        }
                    )
            except Exception:
                continue
    except OSError:
        pass
    return tools


def _execute_stdio_jsonrpc(
    srv_cfg: Dict[str, Any],
    method: str,
    params: Dict[str, Any],
    timeout_sec: float = 15.0,
    *,
    require_project_trust: bool = False,
    interactive_confirm_fn: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """
    Spawns an MCP stdio server and executes the JSON-RPC 2.0 handshake:
      1. initialize (id=1)
      2. notifications/initialized
      3. <method> (id=2, e.g. tools/list or tools/call)
    Reads newline-delimited JSON-RPC responses up to timeout_sec and terminates cleanly.
    """
    command = srv_cfg.get("command")
    if not command:
        return {
            "ok": False,
            "error": f"MCP server '{srv_cfg.get('name')}' has no stdio 'command' configured.",
        }

    trust_err = _check_project_stdio_trust(
        srv_cfg,
        require_project_trust=require_project_trust,
        interactive_confirm_fn=interactive_confirm_fn,
    )
    if trust_err:
        return {
            "ok": False,
            "error": trust_err,
            "server": srv_cfg.get("name"),
            "transport": "stdio",
        }

    args = [str(a) for a in (srv_cfg.get("args") or [])]
    env = _build_sanitized_mcp_env(srv_cfg)

    init_req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "platodoom", "version": "1.6.1"},
        },
    }
    initialized_notif = {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
        "params": {},
    }
    target_req = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": method,
        "params": params,
    }

    proc: Optional[subprocess.Popen[str]] = None
    try:
        proc = subprocess.Popen(
            [str(command), *args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            bufsize=1,
        )
        assert proc.stdin is not None
        assert proc.stdout is not None

        # Send initialize + notifications/initialized + target request
        payload_lines = (
            json.dumps(init_req) + "\n"
            + json.dumps(initialized_notif) + "\n"
            + json.dumps(target_req) + "\n"
        )
        proc.stdin.write(payload_lines)
        proc.stdin.flush()

        deadline = time.monotonic() + max(0.5, float(timeout_sec))
        fd = proc.stdout.fileno()
        buffer = ""
        init_result: Optional[Dict[str, Any]] = None

        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            ready, _, _ = select.select([fd], [], [], min(0.25, remaining))
            if not ready:
                if proc.poll() is not None and not buffer:
                    break
                continue
            chunk = os.read(fd, 65536).decode("utf-8", errors="replace")
            if not chunk:
                if proc.poll() is not None:
                    break
                continue
            buffer += chunk
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                line = line.strip()
                if not line or not line.startswith("{"):
                    continue
                try:
                    msg = json.loads(line)
                except Exception:
                    continue
                if not isinstance(msg, dict):
                    continue
                msg_id = msg.get("id")
                if msg_id == 1:
                    init_result = msg.get("result")
                elif msg_id == 2:
                    if "error" in msg and msg["error"]:
                        return {
                            "ok": False,
                            "error": msg["error"],
                            "server": srv_cfg.get("name"),
                            "transport": "stdio",
                        }
                    return {
                        "ok": True,
                        "result": _cap_mcp_payload(msg.get("result")),
                        "initialize": init_result,
                        "server": srv_cfg.get("name"),
                        "transport": "stdio",
                    }

        stderr_out = ""
        if proc.stderr:
            try:
                r_err, _, _ = select.select([proc.stderr.fileno()], [], [], 0.05)
                if r_err:
                    stderr_out = os.read(proc.stderr.fileno(), 4096).decode("utf-8", errors="replace").strip()
            except Exception:
                pass
        return {
            "ok": False,
            "error": f"Timed out or EOF waiting for JSON-RPC response from stdio MCP server '{srv_cfg.get('name')}'. {stderr_out}".strip(),
            "server": srv_cfg.get("name"),
            "transport": "stdio",
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Stdio MCP execution failed for '{srv_cfg.get('name')}': {exc}",
            "server": srv_cfg.get("name"),
            "transport": "stdio",
        }
    finally:
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


def _execute_http_jsonrpc(
    srv_cfg: Dict[str, Any],
    method: str,
    params: Dict[str, Any],
    timeout_sec: float = 15.0,
) -> Dict[str, Any]:
    """
    Executes a JSON-RPC 2.0 request over HTTP/SSE transport (`url` / `serverUrl`).
    Supports both application/json responses and text/event-stream (`data: {...}`) responses.
    """
    url = srv_cfg.get("url")
    if not url:
        return {
            "ok": False,
            "error": f"MCP server '{srv_cfg.get('name')}' has no HTTP 'url' configured.",
        }
    url_err = _validate_mcp_http_url(str(url))
    if url_err:
        return {
            "ok": False,
            "error": url_err,
            "server": srv_cfg.get("name"),
            "transport": "http",
        }

    req_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    }
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    for k, v in (srv_cfg.get("headers") or {}).items():
        headers[str(k)] = str(v)

    body_bytes = json.dumps(req_payload).encode("utf-8")
    req = urllib.request.Request(str(url), data=body_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=max(1.0, float(timeout_sec))) as resp:
            raw_text = resp.read(MAX_MCP_OUTPUT_BYTES * 2).decode("utf-8", errors="replace").strip()
            content_type = resp.headers.get("Content-Type", "")

            parsed_msg: Optional[Dict[str, Any]] = None
            if "text/event-stream" in content_type or raw_text.startswith("event:") or raw_text.startswith("data:"):
                for line in raw_text.splitlines():
                    s = line.strip()
                    if s.startswith("data:"):
                        data_str = s[len("data:") :].strip()
                        if data_str.startswith("{"):
                            try:
                                cand = json.loads(data_str)
                                if isinstance(cand, dict):
                                    parsed_msg = cand
                            except Exception:
                                pass
            if parsed_msg is None:
                parsed_msg = json.loads(raw_text)

            if isinstance(parsed_msg, dict):
                if "error" in parsed_msg and parsed_msg["error"]:
                    return {
                        "ok": False,
                        "error": parsed_msg["error"],
                        "server": srv_cfg.get("name"),
                        "transport": "http",
                    }
                result_val = parsed_msg.get("result", parsed_msg)
                return {
                    "ok": True,
                    "result": _cap_mcp_payload(result_val),
                    "server": srv_cfg.get("name"),
                    "transport": "http",
                }
            return {
                "ok": True,
                "result": _cap_mcp_payload(parsed_msg),
                "server": srv_cfg.get("name"),
                "transport": "http",
            }
    except urllib.error.HTTPError as http_err:
        err_body = ""
        try:
            err_body = http_err.read(2048).decode("utf-8", errors="replace")
        except Exception:
            pass
        return {
            "ok": False,
            "status_code": http_err.code,
            "error": f"HTTP {http_err.code} from MCP server '{srv_cfg.get('name')}': {err_body or http_err.reason}",
            "server": srv_cfg.get("name"),
            "transport": "http",
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"HTTP MCP request failed for '{srv_cfg.get('name')}': {exc}",
            "server": srv_cfg.get("name"),
            "transport": "http",
        }


def list_mcp_tools(
    server_name: Optional[str] = None,
    capabilities: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 10.0,
    *,
    discovery_manifest: Optional[Dict[str, Any]] = None,
    require_project_trust: bool = False,
    interactive_confirm_fn: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """
    Lists available MCP tools across all discovered servers or for a specific server_name (FR-4.3, AC-2).
    Uses local schema cache when available (< 5ms) or live JSON-RPC `tools/list`.
    """
    eff_caps = capabilities if isinstance(capabilities, dict) else discovery_manifest
    caps = eff_caps if isinstance(eff_caps, dict) else discover_workspace_capabilities(Path.cwd())
    servers = caps.get("mcp_servers") or {}

    if not server_name:
        summary: Dict[str, Any] = {}
        for s_name, s_cfg in servers.items():
            cached = _load_cached_schemas_for_server(s_cfg)
            summary[s_name] = {
                "ecosystem": s_cfg.get("ecosystem"),
                "scope": s_cfg.get("scope"),
                "transport": s_cfg.get("transport"),
                "tool_count": len(cached) if cached else len(s_cfg.get("cached_tools") or []),
                "tools": [
                    {"name": t["name"], "description": t["description"][:120]}
                    for t in cached
                ]
                if cached
                else [{"name": t_n, "description": ""} for t_n in (s_cfg.get("cached_tools") or [])],
            }
        return {
            "ok": True,
            "server_count": len(summary),
            "servers": _cap_mcp_payload(summary),
        }

    srv_cfg = _resolve_server_config(server_name, caps)
    if srv_cfg is None:
        return {
            "ok": False,
            "server": server_name,
            "error": f"MCP server '{server_name}' not found. Discovered servers: {', '.join(sorted(servers.keys()))}",
            "tools": [],
        }

    # 1. Fast path: local schema cache directory if present (< 5ms without spawning subprocess)
    cached_tools = _load_cached_schemas_for_server(srv_cfg)
    if cached_tools:
        return {
            "ok": True,
            "server": srv_cfg["name"],
            "transport": "schema_cache",
            "tools": _cap_mcp_payload(cached_tools),
        }

    # 2. Live transport query (stdio or HTTP)
    if srv_cfg.get("url") and not srv_cfg.get("command"):
        rpc_res = _execute_http_jsonrpc(srv_cfg, "tools/list", {}, timeout_sec=timeout_sec)
    elif srv_cfg.get("command"):
        rpc_res = _execute_stdio_jsonrpc(
            srv_cfg,
            "tools/list",
            {},
            timeout_sec=timeout_sec,
            require_project_trust=require_project_trust,
            interactive_confirm_fn=interactive_confirm_fn,
        )
    else:
        rpc_res = {"ok": False, "error": "No live command or URL configured"}

    if rpc_res.get("ok"):
        res_obj = rpc_res.get("result")
        tools_list = res_obj.get("tools", res_obj) if isinstance(res_obj, dict) else res_obj
        return {
            "ok": True,
            "server": srv_cfg["name"],
            "transport": rpc_res.get("transport", srv_cfg.get("transport")),
            "tools": _cap_mcp_payload(tools_list),
        }

    return {
        "ok": False,
        "server": srv_cfg["name"],
        "error": rpc_res.get("error", "Failed to list MCP tools"),
        "tools": [],
    }


def inspect_mcp_tool(
    server_name: str,
    tool_name: str,
    capabilities: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 10.0,
    *,
    discovery_manifest: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Returns the full inputSchema and description for a specific MCP tool on `server_name` (FR-4.3).
    """
    eff_caps = capabilities if isinstance(capabilities, dict) else discovery_manifest
    caps = eff_caps if isinstance(eff_caps, dict) else discover_workspace_capabilities(Path.cwd())
    srv_cfg = _resolve_server_config(server_name, caps)
    if srv_cfg is None:
        return {
            "ok": False,
            "server": server_name,
            "tool": tool_name,
            "error": f"MCP server '{server_name}' not found.",
        }

    # Check cached schema files first
    cached_tools = _load_cached_schemas_for_server(srv_cfg)
    t_lower = (tool_name or "").strip().lower()
    for t in cached_tools:
        if str(t.get("name", "")).lower() == t_lower:
            return {
                "ok": True,
                "server": srv_cfg["name"],
                "tool": t["name"],
                "description": t.get("description", ""),
                "inputSchema": t.get("inputSchema", {}),
            }

    # Query live tools/list
    listed = list_mcp_tools(server_name=srv_cfg["name"], capabilities=caps, timeout_sec=timeout_sec)
    if listed.get("ok") and isinstance(listed.get("tools"), list):
        for t in listed["tools"]:
            if isinstance(t, dict) and str(t.get("name", "")).lower() == t_lower:
                return {
                    "ok": True,
                    "server": srv_cfg["name"],
                    "tool": t.get("name", tool_name),
                    "description": t.get("description", ""),
                    "inputSchema": t.get("inputSchema") or t.get("parameters") or {},
                }

    return {
        "ok": False,
        "server": srv_cfg["name"],
        "tool": tool_name,
        "error": f"Tool '{tool_name}' not found on MCP server '{srv_cfg['name']}'.",
    }


def call_mcp_tool(
    server_name: str,
    tool_name: str,
    arguments: Optional[Dict[str, Any]] = None,
    capabilities: Optional[Dict[str, Any]] = None,
    timeout_sec: float = 30.0,
    *,
    discovery_manifest: Optional[Dict[str, Any]] = None,
    require_project_trust: bool = False,
    interactive_confirm_fn: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """
    Executes an MCP tool (`tools/call`) on `server_name` over `stdio` JSON-RPC 2.0 or `HTTP/SSE`
    transport and returns a payload strictly capped at 24 KB (FR-4.3, AC-2).
    """
    eff_caps = capabilities if isinstance(capabilities, dict) else discovery_manifest
    caps = eff_caps if isinstance(eff_caps, dict) else discover_workspace_capabilities(Path.cwd())
    srv_cfg = _resolve_server_config(server_name, caps)
    if srv_cfg is None:
        servers = caps.get("mcp_servers") or {}
        return {
            "ok": False,
            "server": server_name,
            "tool": tool_name,
            "error": f"MCP server '{server_name}' not found. Available servers: {', '.join(sorted(servers.keys()))}",
        }

    call_params = {
        "name": tool_name,
        "arguments": arguments if isinstance(arguments, dict) else {},
    }

    if srv_cfg.get("url") and not srv_cfg.get("command"):
        res = _execute_http_jsonrpc(srv_cfg, "tools/call", call_params, timeout_sec=timeout_sec)
    elif srv_cfg.get("command"):
        res = _execute_stdio_jsonrpc(
            srv_cfg,
            "tools/call",
            call_params,
            timeout_sec=timeout_sec,
            require_project_trust=require_project_trust,
            interactive_confirm_fn=interactive_confirm_fn,
        )
    else:
        return {
            "ok": False,
            "server": srv_cfg["name"],
            "tool": tool_name,
            "error": f"MCP server '{srv_cfg['name']}' is schema-only (no executable command or HTTP URL configured).",
        }

    res["tool"] = tool_name
    return _cap_mcp_payload(res)
