#!/usr/bin/env python3
"""
server/app.py — Runnable SSH Server Mac Backend API entrypoint (`python3 -m server.app`
or `python3 server/app.py`), delegating cleanly to `platodoom.web_api` without duplicating logic.
"""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from platodoom.web_api import (  # noqa: E402
    WebApiHTTPHandler,
    WebApiHTTPServer,
    WebApiService,
    WebOrthoPreviewStore,
    create_web_api_server,
    is_origin_allowed,
    resolve_web_api_config,
    run_web_api_cli,
    stream_multipart_file_to_temp,
)

__all__ = [
    "WebApiHTTPHandler",
    "WebApiHTTPServer",
    "WebApiService",
    "WebOrthoPreviewStore",
    "create_web_api_server",
    "is_origin_allowed",
    "resolve_web_api_config",
    "run_web_api_cli",
    "stream_multipart_file_to_temp",
]


if __name__ == "__main__":
    sys.exit(run_web_api_cli())
