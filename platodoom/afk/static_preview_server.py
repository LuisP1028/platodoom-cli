"""Zero-dependency Python static preview HTTP server for bootstrap/static GUI repos.

Invoked via:
    python3 -m platodoom.afk.static_preview_server --root <dir> --host 127.0.0.1 --port <port>
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Sequence

MIME_TYPES: Dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".cjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".wasm": "application/wasm",
    ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
}


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class StaticPreviewHandler(BaseHTTPRequestHandler):
    root_dir: Path = Path(".").resolve()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return

    def _serve(self, *, head_only: bool) -> None:
        try:
            parsed = urllib.parse.urlsplit(self.path or "/")
            try:
                decoded = urllib.parse.unquote(parsed.path)
            except Exception:
                self._send_text(400, "Bad Request")
                return

            rel = decoded.lstrip("/")
            root_real = os.path.realpath(self.root_dir)
            candidate = os.path.realpath(os.path.join(root_real, rel))
            if candidate != root_real and not candidate.startswith(f"{root_real}{os.sep}"):
                self._send_text(403, "Forbidden")
                return

            cand_path = Path(candidate)
            if cand_path.is_dir():
                cand_path = cand_path / "index.html"
            elif not cand_path.is_file():
                # SPA fallback for extensionless routes when index.html exists at root
                if "." not in Path(rel).name:
                    spa_index = Path(root_real) / "index.html"
                    if spa_index.is_file():
                        cand_path = spa_index

            if not cand_path.is_file():
                self._send_text(404, "Not Found")
                return

            real_final = os.path.realpath(cand_path)
            if real_final != root_real and not real_final.startswith(f"{root_real}{os.sep}"):
                self._send_text(403, "Forbidden")
                return

            body = cand_path.read_bytes()
            ext = cand_path.suffix.lower()
            ctype = MIME_TYPES.get(ext, "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if not head_only:
                self.wfile.write(body)
        except Exception as exc:
            self._send_text(500, f"Internal Server Error: {exc}")

    def _send_text(self, code: int, msg: str) -> None:
        raw = msg.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        self._serve(head_only=False)

    def do_HEAD(self) -> None:  # noqa: N802
        self._serve(head_only=True)


def create_static_preview_server(
    root_dir: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
) -> ReusableThreadingHTTPServer:
    resolved_root = Path(root_dir).expanduser().resolve()

    class _BoundHandler(StaticPreviewHandler):
        pass

    _BoundHandler.root_dir = resolved_root
    return ReusableThreadingHTTPServer((host, int(port)), _BoundHandler)


def serve_static_preview(
    root_dir: Path | str,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
) -> int:
    server = create_static_preview_server(root_dir, host=host, port=port)
    actual_host, actual_port = server.server_address[:2]

    def _handle_stop(_signum: int, _frame: object) -> None:
        import threading

        threading.Thread(target=server.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGTERM, _handle_stop)
        signal.signal(signal.SIGINT, _handle_stop)
    except ValueError:
        pass

    sys.stdout.write(f"READY http://{actual_host}:{actual_port} (root={Path(root_dir).expanduser().resolve()})\n")
    sys.stdout.flush()
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="PlatoDoom AFK zero-dep static preview HTTP server")
    parser.add_argument("--root", default=".", help="Directory root to serve")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host")
    parser.add_argument("--port", type=int, default=0, help="Bind port (0 for ephemeral)")
    parsed = parser.parse_args(list(argv) if argv is not None else None)
    if not (0 <= parsed.port <= 65535):
        sys.stderr.write(f"Invalid --port '{parsed.port}'\n")
        return 2
    return serve_static_preview(parsed.root, host=parsed.host.strip() or "127.0.0.1", port=parsed.port)


if __name__ == "__main__":
    raise SystemExit(main())
