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

from platodoom.web_api import DEFAULT_WEB_API_HOST, DEFAULT_WEB_API_PORT  # noqa: E402

TRYCLOUDFLARE_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.IGNORECASE)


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
    cloudflared_bin: Optional[str] = None,
) -> List[str]:
    binary = find_cloudflared_binary(cloudflared_bin)
    cmd = [binary, "tunnel", "--no-autoupdate"]
    if tunnel_token and str(tunnel_token).strip():
        cmd.extend(["run", "--token", str(tunnel_token).strip()])
    elif tunnel_name and str(tunnel_name).strip():
        cmd.extend(["run", str(tunnel_name).strip()])
    else:
        cmd.extend(["--url", str(local_url).strip()])
    return cmd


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
    log_dir: Optional[Path] = None,
) -> Dict[str, bytes]:
    """
    Generates clean XML property-list (`plist`) bytes for macOS `~/Library/LaunchAgents/`:
      - `com.platodoom.web-api.plist`
      - `com.platodoom.cloudflared.plist`
      - `com.platodoom.social-safety-check.plist` (5-minute `StartInterval = 300` safety check)
    """
    root = (repo_root or _REPO_ROOT).resolve()
    py_exec = _resolve_preferred_python_bin(python_bin)
    logs = (log_dir or (Path.home() / ".platodoom" / "logs")).expanduser().resolve()
    cf_bin = find_cloudflared_binary()

    api_args: List[str] = [
        py_exec,
        str(root / "scripts" / "web_api_server.py"),
        "--host",
        str(host),
        "--port",
        str(int(port)),
    ]
    if bucket:
        api_args.extend(["--bucket", str(bucket)])
    for origin in cors_origins or ():
        if str(origin).strip():
            api_args.extend(["--cors-origin", str(origin).strip()])

    env_vars: Dict[str, str] = {
        "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHONUNBUFFERED": "1",
    }
    if bucket:
        env_vars["PLATODOOM_GCS_BUCKET"] = str(bucket)

    api_plist_dict: Dict[str, Any] = {
        "Label": "com.platodoom.web-api",
        "ProgramArguments": api_args,
        "WorkingDirectory": str(root),
        "EnvironmentVariables": env_vars,
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(logs / "web_api.out.log"),
        "StandardErrorPath": str(logs / "web_api.err.log"),
    }

    local_url = f"http://{host}:{int(port)}"
    cf_args = build_cloudflared_command(
        local_url=local_url,
        tunnel_name=tunnel_name,
        cloudflared_bin=cf_bin,
    )
    cf_plist_dict: Dict[str, Any] = {
        "Label": "com.platodoom.cloudflared",
        "ProgramArguments": cf_args,
        "WorkingDirectory": str(root),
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
    tunnel_token: Optional[str] = None,
    url_out_file: Optional[Path] = None,
) -> int:
    cmd = build_cloudflared_command(
        local_url=local_url,
        tunnel_name=tunnel_name,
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
        description="Free HTTPS Cloudflare Tunnel helper & launchd generator for the SSH Server Mac Web API."
    )
    parser.add_argument("--host", type=str, default=DEFAULT_WEB_API_HOST, help="Local Web API bind host")
    parser.add_argument("--port", type=int, default=DEFAULT_WEB_API_PORT, help="Local Web API bind port")
    parser.add_argument("--bucket", type=str, default=None, help="GCS bucket for launchd config")
    parser.add_argument("--cors-origin", dest="cors_origins", action="append", default=None, help="Allowed HTTPS origin")
    parser.add_argument("--tunnel-name", type=str, default=None, help="Optional named Cloudflare Tunnel")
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

    if args.print_launchd or args.install_launchd:
        plists = build_launchd_plists(
            host=args.host,
            port=args.port,
            bucket=args.bucket,
            cors_origins=args.cors_origins,
            tunnel_name=args.tunnel_name,
        )
        if args.install_launchd:
            agents_dir = (Path.home() / "Library" / "LaunchAgents").expanduser()
            agents_dir.mkdir(parents=True, exist_ok=True)
            log_dir = (Path.home() / ".platodoom" / "logs").expanduser()
            log_dir.mkdir(parents=True, exist_ok=True)
            written: List[str] = []
            for name, content in plists.items():
                dest = agents_dir / name
                dest.write_bytes(content)
                written.append(str(dest))
            print(json.dumps({"ok": True, "installed_plists": written}, indent=2))
            return 0
        for name, content in plists.items():
            print(f"# --- {name} ---")
            print(content.decode("utf-8"))
        return 0

    tunnel_token = os.environ.get("PLATODOOM_CLOUDFLARE_TUNNEL_TOKEN")
    local_url = f"http://{args.host}:{int(args.port)}"
    out_file = Path(args.url_file).expanduser().resolve() if args.url_file else None
    return run_cloudflare_tunnel_foreground(
        local_url=local_url,
        tunnel_name=args.tunnel_name,
        tunnel_token=tunnel_token,
        url_out_file=out_file,
    )


if __name__ == "__main__":
    sys.exit(main())
