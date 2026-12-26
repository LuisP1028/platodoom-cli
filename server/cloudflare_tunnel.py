#!/usr/bin/env python3
"""
server/cloudflare_tunnel.py — Free HTTPS Cloudflare Tunnel (`cloudflared`) Helper &
macOS `launchd` Daemon Generator for the SSH Server Mac Backend API (`platodoom/web_api.py`).

Supports:
  1. Ephemeral zero-cost Quick Tunnel (`cloudflared tunnel --url http://127.0.0.1:8787`),
     streaming logs and capturing the live `https://<slug>.trycloudflare.com` URL.
  2. Named persistent free Cloudflare Tunnel (`cloudflared tunnel run <tunnel_name_or_token>`).
  3. Rendering or installing reboot-persistent macOS `launchd` LaunchAgent plists for
     `com.platodoom.web-api`, `com.platodoom.cloudflared`, and the 5-minute safety check
     `com.platodoom.social-safety-check` (`StartInterval = 300`) on the SSH Server Mac.
"""

from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from platodoom.web_api import (  # noqa: E402
    DEFAULT_ALLOWED_CORS_ORIGINS,
    DEFAULT_API_PUBLIC_HOSTNAME,
    DEFAULT_PRODUCTION_WEB_ORIGIN,
    DEFAULT_WEB_API_HOST,
    DEFAULT_WEB_API_PORT,
    _EXPLICIT_ORIGIN_RE,
    _LOCAL_DEV_ORIGIN_RULE_RE,
    _normalize_origin_token,
    is_loopback_host,
)

DEFAULT_NAMED_TUNNEL_NAME: str = "platodoom-web-api"
DEFAULT_TUNNEL_HOSTNAME: str = DEFAULT_API_PUBLIC_HOSTNAME
TRYCLOUDFLARE_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.IGNORECASE)
_TUNNEL_HOSTNAME_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)


def _validate_cors_origins_for_plist(cors_origins: Optional[Sequence[str]]) -> List[str]:
    if cors_origins is None:
        return list(DEFAULT_ALLOWED_CORS_ORIGINS)
    validated: List[str] = []
    for item in cors_origins:
        tok = str(item or "").strip().rstrip("/")
        if not tok:
            continue
        tok_lower = tok.lower()
        if tok_lower == "*":
            raise ValueError("Wildcard '*' CORS origin is forbidden when credentialed CORS is enabled.")
        if tok_lower == "https://*.github.io":
            if "https://*.github.io" not in validated:
                validated.append("https://*.github.io")
            continue
        if _LOCAL_DEV_ORIGIN_RULE_RE.fullmatch(tok_lower):
            if tok_lower not in validated:
                validated.append(tok_lower)
            continue
        norm = _normalize_origin_token(tok)
        if not norm:
            raise ValueError(f"Invalid CORS origin rule '{tok}'.")
        if norm.startswith("http://"):
            raise ValueError(f"Non-localhost HTTP CORS origin '{tok}' is forbidden; use https://.")
        if not _EXPLICIT_ORIGIN_RE.fullmatch(norm):
            raise ValueError(f"Invalid HTTPS CORS origin rule '{tok}'.")
        if norm not in validated:
            validated.append(norm)
    return validated


def _format_loopback_http_url(host: str, port: int) -> str:
    clean_host = str(host or "").strip()
    if not is_loopback_host(clean_host):
        raise ValueError(
            f"Web API and Cloudflare Tunnel target host must be loopback (127.0.0.1, ::1, or localhost); got '{clean_host}'."
        )
    int_port = int(port)
    if int_port <= 0 or int_port > 65535:
        raise ValueError(f"Invalid TCP port: {int_port} (must be 1..65535).")
    if ":" in clean_host and not (clean_host.startswith("[") and clean_host.endswith("]")):
        return f"http://[{clean_host}]:{int_port}"
    return f"http://{clean_host}:{int_port}"


def find_cloudflared_binary(explicit_path: Optional[str] = None) -> str:
    if explicit_path and Path(explicit_path).is_file():
        return str(Path(explicit_path).resolve())
    found = shutil.which("cloudflared")
    if found:
        return found
    for candidate in ("/opt/homebrew/bin/cloudflared", "/usr/local/bin/cloudflared"):
        if Path(candidate).is_file():
            return candidate
    raise FileNotFoundError(
        "cloudflared binary not found on PATH. Install free Cloudflare Tunnel on macOS via `brew install cloudflared`."
    )


def build_cloudflared_command(
    *,
    local_url: str = f"http://{DEFAULT_WEB_API_HOST}:{DEFAULT_WEB_API_PORT}",
    tunnel_name: Optional[str] = None,
    tunnel_token: Optional[str] = None,
    tunnel_config: Optional[str] = None,
    cloudflared_bin: Optional[str] = None,
) -> List[str]:
    binary = find_cloudflared_binary(cloudflared_bin)
    cmd = [binary, "tunnel", "--no-autoupdate"]
    clean_token = str(tunnel_token or "").strip()
    clean_config = str(tunnel_config or "").strip()
    clean_name = str(tunnel_name or "").strip()
    if clean_token:
        cmd.extend(["run", "--token", clean_token])
    elif clean_config:
        cmd.extend(["--config", str(Path(clean_config).expanduser())])
        if clean_name:
            cmd.extend(["run", clean_name])
        else:
            cmd.append("run")
    elif clean_name:
        cmd.extend(["run", clean_name])
    else:
        cmd.extend(["--url", str(local_url).strip()])
    return cmd


def build_cloudflared_ingress_config(
    *,
    tunnel: str,
    hostname: str = DEFAULT_TUNNEL_HOSTNAME,
    host: str = DEFAULT_WEB_API_HOST,
    port: int = DEFAULT_WEB_API_PORT,
    credentials_file: Optional[str] = None,
) -> str:
    """
    Generates a deterministic UTF-8 `~/.cloudflared/config.yml` ingress configuration mapping
    a custom public hostname (default `api.platodoom.com`) strictly to the loopback Web API
    (`http://127.0.0.1:8787`) with a mandatory `http_status:404` catch-all rule.
    """
    clean_tunnel = str(tunnel or "").strip()
    if not clean_tunnel or any(ch in clean_tunnel for ch in ("\r", "\n")):
        raise ValueError("Named Cloudflare Tunnel identifier (--tunnel-name) must be a non-empty single-line string.")
    clean_hostname = str(hostname or "").strip().lower()
    if not _TUNNEL_HOSTNAME_RE.fullmatch(clean_hostname):
        raise ValueError(f"Invalid public tunnel hostname '{hostname}'. Expected a valid DNS hostname such as '{DEFAULT_TUNNEL_HOSTNAME}'.")
    service_url = _format_loopback_http_url(host, port)

    lines: List[str] = [f"tunnel: {clean_tunnel}"]
    clean_creds = str(credentials_file or "").strip()
    if clean_creds:
        if any(ch in clean_creds for ch in ("\r", "\n")):
            raise ValueError("credentials_file must not contain newline characters.")
        lines.append(f"credentials-file: {Path(clean_creds).expanduser()}")
    lines.extend(
        [
            "ingress:",
            f"  - hostname: {clean_hostname}",
            f"    service: {service_url}",
            "  - service: http_status:404",
            "",
        ]
    )
    return "\n".join(lines)


def extract_trycloudflare_url(log_text: str) -> Optional[str]:
    match = TRYCLOUDFLARE_URL_RE.search(str(log_text or ""))
    return match.group(0) if match else None


def _resolve_preferred_python_bin(explicit_python: Optional[str] = None) -> str:
    if explicit_python and Path(explicit_python).is_file():
        return str(Path(explicit_python).resolve())
    candidates = [
        str((Path.home() / ".platodoom" / "venv" / "bin" / "python3").expanduser()),
        "/opt/anaconda3/bin/python",
        sys.executable,
    ]
    for cand in candidates:
        if not cand or not Path(cand).is_file():
            continue
        probe = subprocess.run(
            [cand, "-c", "import PIL, numpy, scipy"],
            capture_output=True,
            timeout=5.0,
            check=False,
        )
        if probe.returncode == 0:
            return cand
    return sys.executable


def _serialize_xml_plist_value(value: Any, indent: str) -> List[str]:
    if isinstance(value, bool):
        return [f"{indent}<{'true' if value else 'false'}/>"]
    if isinstance(value, int):
        return [f"{indent}<integer>{value}</integer>"]
    if isinstance(value, str):
        return [f"{indent}<string>{html.escape(value, quote=False)}</string>"]
    if isinstance(value, (list, tuple)):
        lines = [f"{indent}<array>"]
        for item in value:
            lines.extend(_serialize_xml_plist_value(item, indent + "\t"))
        lines.append(f"{indent}</array>")
        return lines
    if isinstance(value, dict):
        lines = [f"{indent}<dict>"]
        for k, v in value.items():
            lines.append(f"{indent}\t<key>{html.escape(str(k), quote=False)}</key>")
            lines.extend(_serialize_xml_plist_value(v, indent + "\t"))
        lines.append(f"{indent}</dict>")
        return lines
    return [f"{indent}<string>{html.escape(str(value), quote=False)}</string>"]


def _dumps_xml_plist(payload: Dict[str, Any]) -> bytes:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">',
        '<plist version="1.0">',
        *_serialize_xml_plist_value(payload, ""),
        "</plist>",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def build_launchd_plists(
    *,
    repo_root: Optional[Path] = None,
    python_bin: Optional[str] = None,
    host: str = DEFAULT_WEB_API_HOST,
    port: int = DEFAULT_WEB_API_PORT,
    bucket: Optional[str] = None,
    cors_origins: Optional[Sequence[str]] = None,
    tunnel_name: Optional[str] = None,
    tunnel_config: Optional[str] = None,
    tunnel_token: Optional[str] = None,
    cloudflared_bin: Optional[str] = None,
    log_dir: Optional[Path] = None,
    auth_db_path: Optional[str] = None,
    google_client_id: Optional[str] = None,
    anon_render_window_sec: Optional[int] = None,
) -> Dict[str, bytes]:
    """
    Generates clean XML property-list (`plist`) bytes for macOS `~/Library/LaunchAgents/`:
      - `com.platodoom.web-api.plist`
      - `com.platodoom.cloudflared.plist`
      - `com.platodoom.social-safety-check.plist` (5-minute `StartInterval = 300` safety check)
    """
    local_url = _format_loopback_http_url(host, port)
    effective_origins = _validate_cors_origins_for_plist(cors_origins)
    root = (repo_root or _REPO_ROOT).resolve()
    py_exec = _resolve_preferred_python_bin(python_bin)
    logs = (log_dir or (Path.home() / ".platodoom" / "logs")).expanduser().resolve()
    cf_bin = find_cloudflared_binary(cloudflared_bin)

    api_args: List[str] = [
        py_exec,
        str(root / "scripts" / "web_api_server.py"),
        "--host",
        str(host).strip(),
        "--port",
        str(int(port)),
    ]
    if bucket:
        api_args.extend(["--bucket", str(bucket)])
    for origin in effective_origins:
        api_args.extend(["--cors-origin", origin])

    env_vars: Dict[str, str] = {
        "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHONUNBUFFERED": "1",
    }
    if bucket:
        env_vars["PLATODOOM_GCS_BUCKET"] = str(bucket)

    api_env_vars: Dict[str, str] = dict(env_vars)
    if auth_db_path:
        api_env_vars["PLATODOOM_AUTH_DB_PATH"] = str(auth_db_path)
    if google_client_id:
        api_env_vars["PLATODOOM_GOOGLE_CLIENT_ID"] = str(google_client_id)
    if anon_render_window_sec is not None:
        api_env_vars["PLATODOOM_ANON_RENDER_WINDOW_SEC"] = str(int(anon_render_window_sec))

    api_plist_dict: Dict[str, Any] = {
        "Label": "com.platodoom.web-api",
        "ProgramArguments": api_args,
        "WorkingDirectory": str(root),
        "EnvironmentVariables": api_env_vars,
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(logs / "web_api.out.log"),
        "StandardErrorPath": str(logs / "web_api.err.log"),
    }

    cf_args = build_cloudflared_command(
        local_url=local_url,
        tunnel_name=tunnel_name,
        tunnel_config=tunnel_config,
        tunnel_token=tunnel_token,
        cloudflared_bin=cf_bin,
    )
    cf_plist_dict: Dict[str, Any] = {
        "Label": "com.platodoom.cloudflared",
        "ProgramArguments": cf_args,
        "WorkingDirectory": str(root),
        "EnvironmentVariables": {
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        },
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(logs / "cloudflared.out.log"),
        "StandardErrorPath": str(logs / "cloudflared.err.log"),
    }

    safety_args: List[str] = [
        py_exec,
        str(root / "scripts" / "batch_cron_orchestrator.py"),
        "--social-safety-check",
        "--headless",
        "--json",
    ]
    if bucket:
        safety_args.extend(["--bucket", str(bucket)])

    safety_plist_dict: Dict[str, Any] = {
        "Label": "com.platodoom.social-safety-check",
        "ProgramArguments": safety_args,
        "WorkingDirectory": str(root),
        "EnvironmentVariables": dict(env_vars),
        "StartInterval": 300,
        "RunAtLoad": True,
        "StandardOutPath": str(logs / "social_safety_check.out.log"),
        "StandardErrorPath": str(logs / "social_safety_check.err.log"),
    }

    return {
        "com.platodoom.web-api.plist": _dumps_xml_plist(api_plist_dict),
        "com.platodoom.cloudflared.plist": _dumps_xml_plist(cf_plist_dict),
        "com.platodoom.social-safety-check.plist": _dumps_xml_plist(safety_plist_dict),
    }


def run_cloudflare_tunnel_foreground(
    *,
    local_url: str,
    tunnel_name: Optional[str] = None,
    tunnel_config: Optional[str] = None,
    tunnel_token: Optional[str] = None,
    url_out_file: Optional[Path] = None,
) -> int:
    cmd = build_cloudflared_command(
        local_url=local_url,
        tunnel_name=tunnel_name,
        tunnel_config=tunnel_config,
        tunnel_token=tunnel_token,
    )
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    discovered_url: Optional[str] = None

    def _stream() -> None:
        nonlocal discovered_url
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            if discovered_url is None:
                found = extract_trycloudflare_url(line)
                if found:
                    discovered_url = found
                    print(f"\n[platodoom tunnel] Public HTTPS API URL: {discovered_url}", flush=True)
                    if url_out_file is not None:
                        url_out_file.parent.mkdir(parents=True, exist_ok=True)
                        url_out_file.write_text(discovered_url + "\n", encoding="utf-8")

    reader = threading.Thread(target=_stream, daemon=True)
    reader.start()
    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
        return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Free HTTPS Cloudflare Tunnel helper, named ingress config builder, & launchd generator "
            "for the PLATODOOM WORLD SSH Server Mac Web API."
        )
    )
    parser.add_argument(
        "--host",
        type=str,
        default=DEFAULT_WEB_API_HOST,
        help=f"Loopback Web API bind host only (default: {DEFAULT_WEB_API_HOST})",
    )
    parser.add_argument("--port", type=int, default=DEFAULT_WEB_API_PORT, help="Local Web API bind port")
    parser.add_argument("--bucket", type=str, default=None, help="GCS bucket for launchd config")
    parser.add_argument(
        "--cors-origin",
        dest="cors_origins",
        action="append",
        default=None,
        help=f"Allowed HTTPS origin (repeatable; defaults to {DEFAULT_PRODUCTION_WEB_ORIGIN}, https://*.github.io)",
    )
    parser.add_argument("--tunnel-name", type=str, default=None, help="Named Cloudflare Tunnel name or UUID")
    parser.add_argument(
        "--tunnel-config",
        type=str,
        default=None,
        help="Path to ~/.cloudflared/config.yml passed via `cloudflared tunnel --config <path> run`",
    )
    parser.add_argument(
        "--hostname",
        type=str,
        default=DEFAULT_TUNNEL_HOSTNAME,
        help=f"Public tunnel hostname for --print-tunnel-config (default: {DEFAULT_TUNNEL_HOSTNAME})",
    )
    parser.add_argument(
        "--credentials-file",
        type=str,
        default=None,
        help="Optional tunnel credentials JSON path for --print-tunnel-config",
    )
    parser.add_argument(
        "--print-tunnel-config",
        action="store_true",
        help="Print ~/.cloudflared/config.yml ingress YAML for a named tunnel and exit",
    )
    parser.add_argument("--url-file", type=str, default=None, help="Write discovered trycloudflare URL to file")
    parser.add_argument("--print-launchd", action="store_true", help="Print macOS launchd plist files and exit")
    parser.add_argument("--install-launchd", action="store_true", help="Write launchd plists into ~/Library/LaunchAgents")
    parser.add_argument("--check", action="store_true", help="Verify cloudflared binary availability as JSON")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.check:
        try:
            cf_path = find_cloudflared_binary()
            ver = subprocess.run([cf_path, "--version"], capture_output=True, text=True, timeout=5.0, check=False)
            print(
                json.dumps(
                    {
                        "ok": True,
                        "cloudflared_path": cf_path,
                        "version": (ver.stdout or ver.stderr or "").strip(),
                    },
                    indent=2,
                )
            )
            return 0
        except Exception as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            return 1

    if args.print_tunnel_config:
        if not args.tunnel_name or not str(args.tunnel_name).strip():
            print(
                "Error: --tunnel-name <name-or-uuid> is required with --print-tunnel-config.",
                file=sys.stderr,
            )
            return 1
        try:
            yaml_text = build_cloudflared_ingress_config(
                tunnel=args.tunnel_name,
                hostname=args.hostname,
                host=args.host,
                port=args.port,
                credentials_file=args.credentials_file,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        sys.stdout.write(yaml_text)
        return 0

    if args.print_launchd or args.install_launchd:
        try:
            plists = build_launchd_plists(
                host=args.host,
                port=args.port,
                bucket=args.bucket,
                cors_origins=args.cors_origins,
                tunnel_name=args.tunnel_name,
                tunnel_config=args.tunnel_config,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.install_launchd:
            agents_dir = (Path.home() / "Library" / "LaunchAgents").expanduser()
            agents_dir.mkdir(parents=True, exist_ok=True)
            log_dir = (Path.home() / ".platodoom" / "logs").expanduser()
            log_dir.mkdir(parents=True, exist_ok=True)
            written: List[str] = []
            for name, content in plists.items():
                dest = agents_dir / name
                dest.write_bytes(content)
                try:
                    os.chmod(dest, 0o600)
                except OSError:
                    pass
                written.append(str(dest))
            print(json.dumps({"ok": True, "installed_plists": written}, indent=2))
            return 0
        for name, content in plists.items():
            print(f"# --- {name} ---")
            print(content.decode("utf-8"))
        return 0

    try:
        local_url = _format_loopback_http_url(args.host, args.port)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    tunnel_token = os.environ.get("PLATODOOM_CLOUDFLARE_TUNNEL_TOKEN")
    out_file = Path(args.url_file).expanduser().resolve() if args.url_file else None
    return run_cloudflare_tunnel_foreground(
        local_url=local_url,
        tunnel_name=args.tunnel_name,
        tunnel_config=args.tunnel_config,
        tunnel_token=tunnel_token,
        url_out_file=out_file,
    )


if __name__ == "__main__":
    sys.exit(main())
