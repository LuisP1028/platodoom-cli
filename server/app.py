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

from platodoom.social_auth import (  # noqa: E402
    AuthQuotaConfig,
    SocialAuthConfigError,
    SocialAuthError,
    SocialAuthStore,
)
from platodoom.web_api import (  # noqa: E402
    ALLOWED_CORS_HEADERS,
    ALLOWED_CORS_METHODS,
    DEFAULT_ALLOWED_CORS_ORIGINS,
    DEFAULT_API_PUBLIC_HOSTNAME,
    DEFAULT_PRODUCTION_WEB_ORIGIN,
    WebApiHTTPHandler,
    WebApiHTTPServer,
    WebApiService,
    WebOrthoPreviewStore,
    build_session_set_cookie_header,
    create_web_api_server,
    extract_client_ip,
    is_loopback_host,
    is_origin_allowed,
    normalize_ip_key,
    parse_cookie_value,
    resolve_client_ip_key,
    resolve_web_api_config,
    run_web_api_cli,
    stream_multipart_file_to_temp,
)

__all__ = [
    "ALLOWED_CORS_HEADERS",
    "ALLOWED_CORS_METHODS",
    "AuthQuotaConfig",
    "DEFAULT_ALLOWED_CORS_ORIGINS",
    "DEFAULT_API_PUBLIC_HOSTNAME",
    "DEFAULT_PRODUCTION_WEB_ORIGIN",
    "SocialAuthConfigError",
    "SocialAuthError",
    "SocialAuthStore",
    "WebApiHTTPHandler",
    "WebApiHTTPServer",
    "WebApiService",
    "WebOrthoPreviewStore",
    "build_session_set_cookie_header",
    "create_web_api_server",
    "extract_client_ip",
    "is_loopback_host",
    "is_origin_allowed",
    "normalize_ip_key",
    "parse_cookie_value",
    "resolve_client_ip_key",
    "resolve_web_api_config",
    "run_web_api_cli",
    "stream_multipart_file_to_temp",
]


if __name__ == "__main__":
    sys.exit(run_web_api_cli())
