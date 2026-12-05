"""
server/ — SSH Server Mac Public Website Backend Package (`architecture-implementer`).

Re-exports the standalone CORS-protected HTTP backend (`platodoom.web_api`), starter GCS
reference character & `<= 15.0s` video seeder (`server.seed_starter_assets`), and free HTTPS
Cloudflare Tunnel helper (`server.cloudflare_tunnel`) with zero coupling to `platodoom/films.py`.
"""

from __future__ import annotations

from platodoom.web_api import (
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
    create_web_api_server,
    enrich_public_gcs_item,
    is_origin_allowed,
    resolve_web_api_config,
    run_web_api_cli,
    stream_multipart_file_to_temp,
)

__all__ = [
    "DEFAULT_WEB_API_HOST",
    "DEFAULT_WEB_API_PORT",
    "MAX_ORTHO_IMAGE_UPLOAD_BYTES",
    "MAX_VIDEO_UPLOAD_FILE_BYTES",
    "WEBSITE_MAX_VIDEO_DURATION_SEC",
    "WEBSITE_VIDEO_DURATION_TOLERANCE_SEC",
    "WebApiError",
    "WebApiHTTPHandler",
    "WebApiHTTPServer",
    "WebApiService",
    "WebApiValidationError",
    "WebOrthoPreviewStore",
    "build_public_gcs_url",
    "create_web_api_server",
    "enrich_public_gcs_item",
    "is_origin_allowed",
    "resolve_web_api_config",
    "run_web_api_cli",
    "stream_multipart_file_to_temp",
]
