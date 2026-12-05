#!/usr/bin/env python3
"""
Standalone executable entrypoint for the SSH Server Mac Public Website Backend API
(`platodoom/web_api.py`). Safe for `launchd` and Cloudflare Tunnel (`cloudflared`) execution.
"""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from platodoom.web_api import run_web_api_cli  # noqa: E402


if __name__ == "__main__":
    sys.exit(run_web_api_cli())
