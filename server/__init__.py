"""
server/ — SSH Server Mac Public Website Backend Package (`architecture-implementer`).

Re-exports the standalone CORS-protected HTTP backend (`platodoom.web_api`), starter GCS
reference character & `<= 15.0s` video seeder (`server.seed_starter_assets`), and free HTTPS
Cloudflare Tunnel helper (`server.cloudflare_tunnel`) with zero coupling to `platodoom/films.py`.
"""

from __future__ import annotations

from platodoom.social_auth import (
    AuthQuotaConfig,
    SocialAuthConfigError,
    SocialAuthError,
    SocialAuthStore,
)
from platodoom.web_api import (
    ALLOWED_CORS_HEADERS,
    ALLOWED_CORS_METHODS,
    DEFAULT_ALLOWED_CORS_ORIGINS,
    DEFAULT_API_PUBLIC_HOSTNAME,
    DEFAULT_PRODUCTION_WEB_ORIGIN,
    DEFAULT_WEB_API_HOST,
    DEFAULT_WEB_API_PORT,
    MAX_ORTHO_IMAGE_UPLOAD_BYTES,
    MAX_VIDEO_UPLOAD_FILE_BYTES,
    WEBSITE_MAX_VIDEO_DURATION_SEC,
    WEBSITE_VIDEO_DURATION_TOLERANCE_SEC,
    WebApiError,
    WebApiHTTPHandler,
    WebApiHTTPServer,
    WebApiService,
    WebApiValidationError,
    WebOrthoPreviewStore,
    build_public_gcs_url,
    build_session_set_cookie_header,
    create_web_api_server,
    enrich_public_gcs_item,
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
    "DEFAULT_WEB_API_HOST",
    "DEFAULT_WEB_API_PORT",
    "MAX_ORTHO_IMAGE_UPLOAD_BYTES",
    "MAX_VIDEO_UPLOAD_FILE_BYTES",
    "SocialAuthConfigError",
    "SocialAuthError",
    "SocialAuthStore",
    "WEBSITE_MAX_VIDEO_DURATION_SEC",
    "WEBSITE_VIDEO_DURATION_TOLERANCE_SEC",
    "WebApiError",
    "WebApiHTTPHandler",
    "WebApiHTTPServer",
    "WebApiService",
    "WebApiValidationError",
    "WebOrthoPreviewStore",
    "build_public_gcs_url",
    "build_session_set_cookie_header",
    "create_web_api_server",
    "enrich_public_gcs_item",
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
