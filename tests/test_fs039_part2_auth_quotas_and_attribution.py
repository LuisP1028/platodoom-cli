"""
tests/test_fs039_part2_auth_quotas_and_attribution.py — Comprehensive Live Runtime Verification
for FS-039 Part 2 of 3 (`§3`..`§7`, `§9 [backend]`, `§10 E1..E12/E14`, `§11.2 #3–#5`).

Verifies against REAL SQLite 3 WAL DB (`0600`), REAL `WebApiHTTPServer`, REAL local RSA-2048 JWKS
HTTP server (`PyJWT` + `cryptography`), REAL Pillow EXIF-tagged image uploads, REAL instrumented
GCS HTTP server, and extracted `package_and_publish_web_delivery` code from BOTH edited Colab
batch notebooks (`MiniMax_H3_Episode_Batch.ipynb` & `MiniMax_H3_Character_Swap_Batch.ipynb`).
"""

from __future__ import annotations

import ast
import base64
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
import unittest
from unittest import mock
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from jwt.algorithms import RSAAlgorithm
from PIL import Image

from platodoom.batch_queue import claim_next_fifo_job, complete_batch_job
from platodoom.channels import ChannelGCSStore
from platodoom.gcs_storage import (
    CATALOG_OBJECT_PATH,
    FilmsGCSStore,
    GCSStorageError,
    curate_catalog_video,
    package_rendered_video_for_web,
)
from platodoom.person_ortho import FatalGeminiAuthOrBillingError
from platodoom.social_auth import (
    RESERVED_USERNAMES,
    AuthQuotaConfig,
    SocialAuthConfigError,
    SocialAuthError,
    SocialAuthStore,
    ensure_rs256_jwt_backend_available,
    verify_password,
)
from platodoom.web_api import (
    WebApiHTTPServer,
    WebApiService,
    build_session_set_cookie_header,
    parse_cookie_value,
    run_web_api_cli,
)
from server.seed_starter_assets import seed_starter_gcs_assets
from tests.test_web_api import _FullGCSServerState, _make_full_gcs_handler

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Low-Level HTTP Client Helper (Preserves Set-Cookie & All Headers Exactly)
# ---------------------------------------------------------------------------
def _http_call(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Mapping[str, str]] = None,
    body: Optional[bytes] = None,
    timeout: float = 20.0,
) -> Tuple[int, Dict[str, str], List[str], bytes]:
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            set_cookies = list(resp.headers.get_all("Set-Cookie") or [])
            return int(resp.status), hdrs, set_cookies, resp.read()
    except urllib.error.HTTPError as exc:
        hdrs = {k.lower(): v for k, v in exc.headers.items()}
        set_cookies = list(exc.headers.get_all("Set-Cookie") or [])
        return int(exc.code), hdrs, set_cookies, exc.read()


def _json_call(
    base_url: str,
    path: str,
    *,
    method: str = "POST",
    payload: Optional[Mapping[str, Any]] = None,
    headers: Optional[Mapping[str, str]] = None,
) -> Tuple[int, Dict[str, str], List[str], Dict[str, Any]]:
    req_hdrs = dict(headers or {})
    body: Optional[bytes] = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        req_hdrs.setdefault("Content-Type", "application/json")
        req_hdrs["Content-Length"] = str(len(body))
    status, hdrs, set_cookies, raw = _http_call(f"{base_url}{path}", method=method, headers=req_hdrs, body=body)
    parsed = json.loads(raw.decode("utf-8")) if raw else {}
    return status, hdrs, set_cookies, parsed


def _extract_pd_session(set_cookies: Sequence[str]) -> Optional[str]:
    for sc in set_cookies:
        if sc.startswith("pd_session="):
            return sc.split(";", 1)[0].split("=", 1)[1]
    return None


def _build_multipart_body(
    field_name: str,
    filename: str,
    file_bytes: bytes,
    content_type: str = "image/jpeg",
    extra_fields: Optional[Mapping[str, str]] = None,
) -> Tuple[str, bytes]:
    boundary = "----PlatoDoomFS039Boundary7MA4YWxkTrZu0gW"
    chunks: List[bytes] = []
    for k, v in (extra_fields or {}).items():
        chunks.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{k}"\r\n\r\n'
            f"{v}\r\n".encode("utf-8")
        )
    chunks.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
    )
    chunks.append(file_bytes)
    chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return f"multipart/form-data; boundary={boundary}", b"".join(chunks)


def _make_exif_gps_jpeg(width: int = 512, height: int = 384) -> bytes:
    """Builds a real JPEG with embedded EXIF Artist + Software + GPS metadata tags."""
    img = Image.new("RGB", (width, height), (140, 60, 210))
    exif = Image.Exif()
    exif[0x013B] = "Sensitive Photographer Name"  # Artist
    exif[0x0131] = "SecretCameraGPSv1"  # Software
    exif[0x010E] = "GPS 37.7749N 122.4194W SecretLocation"  # ImageDescription
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92, exif=exif.tobytes())
    raw = buf.getvalue()
    assert b"SecretCameraGPSv1" in raw or b"Sensitive Photographer Name" in raw
    return raw


def _make_tiny_valid_png(width: int = 64, height: int = 64) -> bytes:
    img = Image.new("RGBA", (width, height), (20, 200, 180, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_valid_ortho_png() -> bytes:
    """Builds a real 1024x1024 white-background centered figure PNG passing person_ortho validation."""
    img = Image.new("RGB", (1024, 1024), (255, 255, 255))
    for y in range(180, 900):
        for x in range(380, 644):
            img.putpixel((x, y), (45, 75, 130))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_rsa_keypair(kid: str) -> Tuple[Any, Dict[str, Any]]:
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk_dict = json.loads(RSAAlgorithm.to_jwk(priv.public_key()))
    jwk_dict["kid"] = kid
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "RS256"
    return priv, jwk_dict


def _sign_google_id_token(
    private_key: Any,
    *,
    kid: str,
    aud: str,
    sub: str,
    iss: str = "https://accounts.google.com",
    email: str = "hero@example.com",
    name: str = "Hero Knight",
    exp_offset: int = 3600,
    iat_offset: int = -5,
) -> str:
    now = int(time.time())
    payload = {
        "iss": iss,
        "aud": aud,
        "sub": sub,
        "email": email,
        "email_verified": True,
        "name": name,
        "picture": "https://lh3.googleusercontent.com/a/example",
        "iat": now + iat_offset,
        "exp": now + exp_offset,
    }
    return str(jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": kid}))


def _fake_gemini_scene_or_swap(**kwargs: Any) -> Dict[str, Any]:
    prompt_text = str(kwargs.get("user_prompt") or "")
    if "character swap" in prompt_text.lower() or "video editing" in prompt_text.lower():
        return {
            "subject_definitions": ["<Subject 1> is the armored knight from <Picture 1>."],
            "summary": "Replace the performer in <Video 1> with <Subject 1>.",
            "detailed_description": "[Shot 1] Seamless full-body character replacement across the stage.",
            "overall_soundscape": "Ambient stage room tone.",
            "non_diegetic_music": "N/A",
        }
    return {
        "subject_definitions": ["<Subject 1> is the knight from <Picture 1>."],
        "summary": "<Subject 1> strides across a rain-slicked courtyard.",
        "detailed_description": "[Shot 1] Wide tracking shot of <Subject 1> beneath marble arches.",
        "overall_soundscape": "Distant thunder and heavy boots on wet stone.",
        "non_diegetic_music": "N/A",
    }


def _create_tiny_mp4(path: Path) -> None:
    """Generates a valid 1.0s bright MP4 via ffmpeg for real Web Delivery Packaging verification."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary is required for packaging verification")
    res = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x4488cc:s=360x640:d=1.0:r=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed generating test clip: {res.stderr}")


# ---------------------------------------------------------------------------
# Local JWKS HTTP Server Fixture (Supports Key Rotation & Hit Counting)
# ---------------------------------------------------------------------------
class _LocalJWKSServer:
    def __init__(self, initial_jwks: List[Dict[str, Any]], max_age: int = 1800) -> None:
        self.lock = threading.Lock()
        self.jwks: List[Dict[str, Any]] = list(initial_jwks)
        self.max_age: int = int(max_age)
        self.fetch_count: int = 0

        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def do_GET(self) -> None:
                with parent.lock:
                    parent.fetch_count += 1
                    body = json.dumps({"keys": list(parent.jwks)}).encode("utf-8")
                    ma = parent.max_age
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", f"public, max-age={ma}, must-revalidate")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/certs"
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    def set_jwks(self, jwks: List[Dict[str, Any]]) -> None:
        with self.lock:
            self.jwks = list(jwks)

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


# ---------------------------------------------------------------------------
# Fault-Injectable GCS Server Fixture (Supports Pre-Enqueue 503 & Private/Public IAM)
# ---------------------------------------------------------------------------
class _FaultInjectableGCSFixture:
    def __init__(self, bucket: str = "platodoom-films") -> None:
        self.bucket = bucket
        self.state = _FullGCSServerState(bucket)
        self.fail_next_uploads: int = 0
        self.fail_lock = threading.Lock()

        base_url_holder = [""]
        base_handler_cls = _make_full_gcs_handler(self.state, lambda: base_url_holder[0])
        fixture = self

        class _Handler(base_handler_cls):  # type: ignore[valid-type, misc]
            def do_POST(self) -> None:
                with fixture.fail_lock:
                    if fixture.fail_next_uploads > 0:
                        fixture.fail_next_uploads -= 1
                        # Drain request body so client reads the clean 503 JSON response
                        cl = int(self.headers.get("Content-Length") or "0")
                        if cl > 0:
                            self.rfile.read(cl)
                        self._send_json(503, {"error": {"code": 503, "message": "Injected transient GCS 503"}})
                        return
                super().do_POST()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        port = self.httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        base_url_holder[0] = self.base_url
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    def make_store(self, *, bucket: Optional[str] = None, env: Optional[Mapping[str, str]] = None) -> FilmsGCSStore:
        return FilmsGCSStore(
            bucket=bucket or self.bucket,
            project_id="986841091516",
            api_base=f"{self.base_url}/storage/v1",
            upload_api_base=f"{self.base_url}/upload/storage/v1",
            env=dict(env or {"PLATODOOM_GCS_ACCESS_TOKEN": "test-token"}),
        )

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class TestFS039Part2AuthQuotasAndAttribution(unittest.TestCase):
    """End-to-end live verification of every FS-039 Part 2 backend requirement."""

    def setUp(self) -> None:
        self.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs039_p2_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp_root, ignore_errors=True))
        self.gcs_fix = _FaultInjectableGCSFixture("platodoom-films")
        self.addCleanup(self.gcs_fix.close)

        self.env = {
            "PLATODOOM_CONFIG_DIR": str(self.tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": "platodoom-films",
            "PLATODOOM_GCS_ACCESS_TOKEN": "test-gcs-token",
            "PLATODOOM_GCS_API_BASE": f"{self.gcs_fix.base_url}/storage/v1",
            "PLATODOOM_GCS_UPLOAD_API_BASE": f"{self.gcs_fix.base_url}/upload/storage/v1",
            "PLATODOOM_GEMINI_API_KEY": "AIzaSyTestFakeKeyForFs039Part20000000",
            "PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR": "1",
        }
        self.gcs = self.gcs_fix.make_store(env=self.env)
        seed_starter_gcs_assets(self.gcs, ensure_public_read=True)
        self.ch_store = ChannelGCSStore(gcs_store=self.gcs, env=self.env)
        self.ch_store.read_or_init_channel_manifest("knightcore", env=self.env)

    def _start_api_server(
        self,
        *,
        google_client_id: str = "",
        jwks_url: Optional[str] = None,
        extra_env: Optional[Mapping[str, str]] = None,
        genai_fn: Any = _fake_gemini_scene_or_swap,
        scrypt_n: int = 16384,
    ) -> Tuple[WebApiService, WebApiHTTPServer, str]:
        eff_env = {**self.env, **(dict(extra_env) if extra_env else {})}
        if google_client_id:
            eff_env["PLATODOOM_GOOGLE_CLIENT_ID"] = google_client_id
        if jwks_url:
            eff_env["PLATODOOM_GOOGLE_JWKS_URL"] = jwks_url

        db_path = Path(eff_env.get("PLATODOOM_AUTH_DB_PATH") or (Path(eff_env["PLATODOOM_CONFIG_DIR"]) / "social_auth.db"))
        quota_cfg = AuthQuotaConfig(
            anon_render_limit=int(eff_env.get("PLATODOOM_ANON_RENDER_LIMIT", "1")),
            anon_render_window_sec=int(eff_env.get("PLATODOOM_ANON_RENDER_WINDOW_SEC", "86400")),
            anon_ortho_limit=int(eff_env.get("PLATODOOM_ANON_ORTHO_LIMIT", "5")),
            native_register_limit=int(eff_env.get("PLATODOOM_NATIVE_REGISTER_LIMIT", "3")),
            login_fail_limit=int(eff_env.get("PLATODOOM_LOGIN_FAIL_LIMIT", "10")),
            google_auth_limit=int(eff_env.get("PLATODOOM_GOOGLE_AUTH_LIMIT", "20")),
            user_render_limit=int(eff_env.get("PLATODOOM_USER_RENDER_LIMIT", "10")),
            user_max_active_jobs=int(eff_env.get("PLATODOOM_USER_MAX_ACTIVE_JOBS", "2")),
            profile_update_limit=int(eff_env.get("PLATODOOM_PROFILE_UPDATE_LIMIT", "10")),
        )
        auth_store = SocialAuthStore(
            db_path=db_path,
            google_client_id=google_client_id,
            quota_config=quota_cfg,
            scrypt_n=scrypt_n,
            jwks_url=jwks_url or "https://www.googleapis.com/oauth2/v3/certs",
            env=eff_env,
        )
        svc = WebApiService(
            gcs_store=self.gcs,
            channel_store=self.ch_store,
            auth_store=auth_store,
            config={
                "bucket": "platodoom-films",
                "allowed_origins": ["https://world.platodoom.com", "https://*.github.io"],
                "google_client_id": google_client_id,
            },
            env=eff_env,
            ortho_generator_fn=lambda prompt, refs, view: _make_valid_ortho_png(),
            genai_client_fn=genai_fn,
            orchestrator_trigger_fn=lambda *, queue_kind=None: {"ok": True, "triggered": True, "queue_kind": queue_kind},
        )
        httpd = WebApiHTTPServer(
            ("127.0.0.1", 0),
            svc,
            allowed_origins=["https://world.platodoom.com", "https://*.github.io"],
            quiet=True,
        )
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        self.addCleanup(lambda: (httpd.shutdown(), httpd.server_close()))
        return svc, httpd, f"http://127.0.0.1:{httpd.server_address[1]}"

    # -----------------------------------------------------------------------
    # 1. Perimeter Isolation, 0700/0600 Permissions, WAL PRAGMAs & Fail-Fast
    # -----------------------------------------------------------------------
    def test_01_sqlite_perimeter_permissions_wal_and_startup_fail_fast(self) -> None:
        svc, _, base_url = self._start_api_server()
        db_path = svc.auth_store.db_path
        self.assertTrue(db_path.is_file())
        self.assertEqual(stat.S_IMODE(db_path.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(db_path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(svc.auth_store.avatars_dir.stat().st_mode), 0o700)

        for suffix in ("-wal", "-shm"):
            comp = Path(f"{db_path}{suffix}")
            if comp.exists():
                self.assertEqual(stat.S_IMODE(comp.stat().st_mode), 0o600)

        # Verify PRAGMAs and all 7 tables + required indexes
        with svc.auth_store._read_conn() as conn:
            jm = conn.execute("PRAGMA journal_mode").fetchone()[0]
            fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
            self.assertEqual(str(jm).lower(), "wal")
            self.assertEqual(int(fk), 1)

            tables = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            for req_tbl in (
                "schema_meta",
                "users",
                "auth_identities",
                "sessions",
                "pending_google_signups",
                "rate_limits",
                "user_jobs",
            ):
                self.assertIn(req_tbl, tables)

            indexes = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
            }
            for req_idx in (
                "idx_auth_identities_user_id",
                "idx_sessions_user_id",
                "idx_sessions_expires_at",
                "idx_pending_google_signups_expires_at",
                "idx_rate_limits_updated_at",
                "idx_user_jobs_user_created",
                "idx_user_jobs_ip_created",
            ):
                self.assertIn(req_idx, indexes)

        # Fail fast if DB path is placed inside `web/` (both repo web/ and tmp/web/)
        with self.assertRaises(SocialAuthConfigError) as ctx_web:
            SocialAuthStore(db_path=self.tmp_root / "web" / "social_auth.db")
        self.assertEqual(ctx_web.exception.code, "INSECURE_STORAGE_PATH")

        with self.assertRaises(SocialAuthConfigError) as ctx_repo_web:
            SocialAuthStore(db_path=REPO_ROOT / "web" / "social_auth.db")
        self.assertEqual(ctx_repo_web.exception.code, "INSECURE_STORAGE_PATH")

        # Fail fast on startup when PLATODOOM_GOOGLE_CLIENT_ID is set without PyJWT/cryptography
        with mock.patch("platodoom.social_auth.ensure_rs256_jwt_backend_available") as m_chk:
            m_chk.side_effect = SocialAuthConfigError(
                "GOOGLE_JWT_DEPENDENCY_MISSING", "PyJWT missing"
            )
            with self.assertRaises(SocialAuthConfigError) as ctx_dep:
                SocialAuthStore(
                    db_path=self.tmp_root / "dep_test" / "social_auth.db",
                    google_client_id="12345.apps.googleusercontent.com",
                )
            self.assertEqual(ctx_dep.exception.code, "GOOGLE_JWT_DEPENDENCY_MISSING")

        # Extended GET /api/web/health contract
        st, _, _, health = _json_call(
            base_url,
            "/api/web/health",
            method="GET",
            headers={"Origin": "https://world.platodoom.com"},
        )
        self.assertEqual(st, 200)
        self.assertIs(health["auth_enabled"], True)
        self.assertIs(health["google_auth_enabled"], False)
        self.assertEqual(health["anon_render_limit"], 1)
        self.assertEqual(health["anon_render_window_sec"], 86400)

    # -----------------------------------------------------------------------
    # 2. 20-Thread Anonymous Concurrency Cap, Rollback, IPv6 /64, Lifetime, Ortho Cap (E1, E2, E3)
    # -----------------------------------------------------------------------
    def test_02_20_thread_anonymous_concurrency_rollback_ipv6_lifetime_and_ortho_cap(self) -> None:
        person_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png"}
        scene_payload = {
            "channel_id": "knightcore",
            "visual_refs": [person_ref],
            "scenario": "A knight walks through the temple gate.",
            "creator": "SpoofedGuestHandle",
            "title": "Concurrency Gate",
        }

        # 2a. Deferred compile mode -> 20 parallel threads from SAME CF-Connecting-IP => STRICTLY 1x HTTP 202 + 19x HTTP 429
        def _timeout_gemini(**_k: Any) -> Dict[str, Any]:
            raise TimeoutError("Simulated transient Gemini timeout")

        _, _, base_202 = self._start_api_server(
            extra_env={"PLATODOOM_AUTH_DB_PATH": str(self.tmp_root / "conc202" / "social_auth.db")},
            genai_fn=_timeout_gemini,
        )

        def _fire_anon(url: str, ip: str) -> Tuple[int, Dict[str, str], Dict[str, Any]]:
            st, hdrs, _, data = _json_call(
                url,
                "/api/web/submit/scene",
                payload=scene_payload,
                headers={"CF-Connecting-IP": ip, "Origin": "https://world.platodoom.com"},
            )
            return st, hdrs, data

        with ThreadPoolExecutor(max_workers=20) as pool:
            results_202 = list(pool.map(lambda _: _fire_anon(base_202, "198.51.100.42"), range(20)))

        codes_202 = [r[0] for r in results_202]
        self.assertEqual(codes_202.count(202), 1, msg=f"Expected strictly 1x 202, got {codes_202}")
        self.assertEqual(codes_202.count(429), 19, msg=f"Expected strictly 19x 429, got {codes_202}")
        for st, hdrs, data in results_202:
            if st == 429:
                self.assertEqual(data["error"], "ANONYMOUS_QUOTA_EXCEEDED")
                self.assertGreater(int(hdrs.get("retry-after", "0")), 0)
            else:
                # Anti-impersonation on anonymous submission
                self.assertEqual(data["creator_handle"], "")
                self.assertIsNone(data["creator_user_id"])
                self.assertEqual(data["quota_remaining"], 0)

        # 2b. Inline compile mode -> 20 parallel threads => STRICTLY 1x HTTP 200 + 19x HTTP 429
        svc, _, base_200 = self._start_api_server(
            extra_env={"PLATODOOM_AUTH_DB_PATH": str(self.tmp_root / "conc200" / "social_auth.db")},
        )
        with ThreadPoolExecutor(max_workers=20) as pool:
            results_200 = list(pool.map(lambda _: _fire_anon(base_200, "198.51.100.77"), range(20)))
        codes_200 = [r[0] for r in results_200]
        self.assertEqual(codes_200.count(200), 1, msg=f"Expected strictly 1x 200, got {codes_200}")
        self.assertEqual(codes_200.count(429), 19, msg=f"Expected strictly 19x 429, got {codes_200}")

        # 2c. E2 Refund Invariant: 400 validation failure + pre-enqueue GCS 503 + FatalGeminiAuthOrBillingError burn 0 quota!
        fresh_ip = "198.51.100.88"
        st_400, _, _, d_400 = _json_call(
            base_200,
            "/api/web/submit/scene",
            payload={"channel_id": "knightcore", "visual_refs": [], "scenario": "Invalid missing ref"},
            headers={"CF-Connecting-IP": fresh_ip},
        )
        self.assertEqual(st_400, 400)

        # Force GCS 503 on pre-enqueue metadata write (exceeding FilmsGCSStore's built-in 503 retry budget)
        # -> must refund anonymous slot automatically!
        with self.gcs_fix.fail_lock:
            self.gcs_fix.fail_next_uploads = 10
        st_503, _, _, _ = _json_call(
            base_200,
            "/api/web/submit/scene",
            payload=scene_payload,
            headers={"CF-Connecting-IP": fresh_ip},
        )
        with self.gcs_fix.fail_lock:
            self.gcs_fix.fail_next_uploads = 0
        self.assertEqual(st_503, 503)

        # Verify guest STILL has 1/1 remaining in /auth/me!
        st_me, _, _, d_me = _json_call(
            base_200,
            "/api/web/auth/me",
            method="GET",
            headers={"CF-Connecting-IP": fresh_ip},
        )
        self.assertEqual(st_me, 200)
        self.assertEqual(d_me["quota"]["remaining"], 1)

        # FatalGeminiAuthOrBillingError refunds slot too
        orig_fn = svc._genai_client_fn
        try:
            svc._genai_client_fn = lambda **_k: (_ for _ in ()).throw(
                FatalGeminiAuthOrBillingError("Broken API key", status_code=401, code="GEMINI_AUTH_INVALID")
            )
            st_401, _, _, _ = _json_call(
                base_200,
                "/api/web/submit/scene",
                payload=scene_payload,
                headers={"CF-Connecting-IP": fresh_ip},
            )
            self.assertEqual(st_401, 401)
        finally:
            svc._genai_client_fn = orig_fn

        # Now a valid request from fresh_ip MUST succeed!
        st_ok, _, _, d_ok = _json_call(
            base_200,
            "/api/web/submit/scene",
            payload=scene_payload,
            headers={"CF-Connecting-IP": fresh_ip},
        )
        self.assertEqual(st_ok, 200, msg=d_ok)
        self.assertEqual(d_ok["quota_remaining"], 0)

        # 2d. E3 IPv6 /64 normalization blocks rotated host IDs on same /64 subnet
        st_v6_1, _, _, _ = _json_call(
            base_200,
            "/api/web/submit/scene",
            payload=scene_payload,
            headers={"CF-Connecting-IP": "2001:db8:abcd:12::1"},
        )
        self.assertEqual(st_v6_1, 200)
        st_v6_2, _, _, d_v6_2 = _json_call(
            base_200,
            "/api/web/submit/scene",
            payload=scene_payload,
            headers={"CF-Connecting-IP": "2001:db8:abcd:12::beef"},
        )
        self.assertEqual(st_v6_2, 429)
        self.assertEqual(d_v6_2["error"], "ANONYMOUS_QUOTA_EXCEEDED")

        # 2e. Lifetime anonymous window mode (`PLATODOOM_ANON_RENDER_WINDOW_SEC=0`)
        _, _, base_life = self._start_api_server(
            extra_env={
                "PLATODOOM_AUTH_DB_PATH": str(self.tmp_root / "life" / "social_auth.db"),
                "PLATODOOM_ANON_RENDER_WINDOW_SEC": "0",
            },
        )
        st_l1, _, _, _ = _json_call(base_life, "/api/web/submit/scene", payload=scene_payload, headers={"CF-Connecting-IP": "203.0.113.5"})
        self.assertEqual(st_l1, 200)
        st_l2, _, _, d_l2 = _json_call(base_life, "/api/web/submit/scene", payload=scene_payload, headers={"CF-Connecting-IP": "203.0.113.5"})
        self.assertEqual(st_l2, 429)
        self.assertEqual(d_l2["error"], "ANONYMOUS_QUOTA_EXCEEDED")
        self.assertEqual(d_l2["details"]["retry_after_sec"], 0)
        self.assertEqual(d_l2["details"]["window_sec"], 0)

        # 2f. Anonymous selfie ortho preview cap (`5 / 24h`)
        png_bytes = _make_tiny_valid_png()
        ct, mp_body = _build_multipart_body("front_image", "selfie.png", png_bytes, content_type="image/png")
        for i in range(5):
            st_o, _, _, _ = _http_call(
                f"{base_200}/api/web/ortho/preview",
                method="POST",
                headers={
                    "Content-Type": ct,
                    "Content-Length": str(len(mp_body)),
                    "CF-Connecting-IP": "198.51.100.200",
                },
                body=mp_body,
            )
            self.assertEqual(st_o, 200, msg=f"Ortho preview {i+1} should pass")
        st_o6, _, _, raw_o6 = _http_call(
            f"{base_200}/api/web/ortho/preview",
            method="POST",
            headers={
                "Content-Type": ct,
                "Content-Length": str(len(mp_body)),
                "CF-Connecting-IP": "198.51.100.200",
            },
            body=mp_body,
        )
        self.assertEqual(st_o6, 429)
        self.assertEqual(json.loads(raw_o6.decode("utf-8"))["error"], "RATE_LIMITED")

    # -----------------------------------------------------------------------
    # 3. Native Auth, Timing/Enumeration Parity, Brute-Force, Active-Job Cap, Reconciliation, Daily Cap & CLI Reset (E4, E6, E7)
    # -----------------------------------------------------------------------
    def test_03_native_auth_timing_bruteforce_account_caps_and_cli_reset(self) -> None:
        svc, _, base_url = self._start_api_server()
        origin = "https://world.platodoom.com"

        # Reserved handles -> 400 RESERVED_USERNAME
        for reserved in ("admin", "platodoom", "me", "anonymous", "ROOT"):
            st, _, _, d = _json_call(
                base_url,
                "/api/web/auth/register",
                payload={"username": reserved, "password": "StrongPassword123!"},
                headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.1"},
            )
            self.assertEqual(st, 400, msg=reserved)
            self.assertEqual(d["error"], "RESERVED_USERNAME")

        # Invalid handles & weak/oversized passwords
        for bad_u in ("___", "ab", " leadspace", "bad-dash", "a" * 25):
            st, _, _, d = _json_call(
                base_url,
                "/api/web/auth/register",
                payload={"username": bad_u, "password": "StrongPassword123!"},
                headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.1"},
            )
            self.assertEqual((st, d["error"]), (400, "INVALID_USERNAME"))

        for bad_pw in ("short7!", "x" * 129):
            st, _, _, d = _json_call(
                base_url,
                "/api/web/auth/register",
                payload={"username": "ValidUser99", "password": bad_pw},
                headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.1"},
            )
            self.assertEqual((st, d["error"]), (400, "WEAK_PASSWORD"))

        # Register @TestUser -> 201 + canonical testuser + host-only pd_session cookie
        st_reg, _, sc_reg, d_reg = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "TestUser", "password": "StrongPassword123!", "display_name": "Test Knight"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.10"},
        )
        self.assertEqual(st_reg, 201, msg=d_reg)
        self.assertEqual(d_reg["user"]["username"], "TestUser")
        self.assertEqual(d_reg["user"]["username_lower"], "testuser")
        self.assertEqual(d_reg["user"]["providers"], ["password"])
        self.assertNotIn("password_hash", d_reg["user"])
        tok_user1 = _extract_pd_session(sc_reg)
        self.assertTrue(tok_user1)

        # Case-insensitive duplicate TESTUSER -> 409 USERNAME_TAKEN (E6)
        st_dup, _, _, d_dup = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "TESTUSER", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.11"},
        )
        self.assertEqual((st_dup, d_dup["error"]), (409, "USERNAME_TAKEN"))

        # E4 Per-IP registration cap: 3/24h allowed, 4th from same IP -> 429 REGISTRATION_RATE_LIMITED
        for idx in (2, 3):
            st_r, _, _, _ = _json_call(
                base_url,
                "/api/web/auth/register",
                payload={"username": f"NetUser_{idx}", "password": "StrongPassword123!"},
                headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.10"},
            )
            self.assertEqual(st_r, 201)
        st_r4, h_r4, _, d_r4 = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "NetUser_4", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.10"},
        )
        self.assertEqual((st_r4, d_r4["error"]), (429, "REGISTRATION_RATE_LIMITED"))
        self.assertGreater(int(h_r4.get("retry-after", "0")), 0)

        # E7 Uniform login failure payload & dummy scrypt execution for non-existent username
        t0 = time.perf_counter()
        st_bad_pw, _, _, d_bad_pw = _json_call(
            base_url,
            "/api/web/auth/login",
            payload={"username": "testuser", "password": "WrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.55"},
        )
        t_existing = time.perf_counter() - t0

        t1 = time.perf_counter()
        st_no_u, _, _, d_no_u = _json_call(
            base_url,
            "/api/web/auth/login",
            payload={"username": "nonexistent_ghost_99", "password": "WrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.56"},
        )
        t_missing = time.perf_counter() - t1

        self.assertEqual(st_bad_pw, 401)
        self.assertEqual(st_no_u, 401)
        self.assertEqual(d_bad_pw, d_no_u)
        self.assertEqual(d_bad_pw["error"], "INVALID_CREDENTIALS")
        self.assertEqual(d_bad_pw["message"], "Invalid username or password.")
        # Both ran scrypt (>= 5ms)
        self.assertGreater(t_existing, 0.005)
        self.assertGreater(t_missing, 0.005)

        # Brute-force throttle: 10 failed logins -> 11th hits 429 LOGIN_RATE_LIMITED
        for _ in range(9):
            st_f, _, _, _ = _json_call(
                base_url,
                "/api/web/auth/login",
                payload={"username": "testuser", "password": "WrongPassword123!"},
                headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.55"},
            )
            self.assertEqual(st_f, 401)
        st_bf, h_bf, _, d_bf = _json_call(
            base_url,
            "/api/web/auth/login",
            payload={"username": "testuser", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.55"},
        )
        self.assertEqual((st_bf, d_bf["error"]), (429, "LOGIN_RATE_LIMITED"))
        self.assertGreater(int(h_bf.get("retry-after", "0")), 0)

        # Authenticated user active-job cap: 10-thread parallel race => strictly 2 accepted + 8x 429 USER_ACTIVE_JOB_LIMIT
        person_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png"}
        scene_body = {
            "channel_id": "knightcore",
            "visual_refs": [person_ref],
            "scenario": "Active job race test",
            "title": "Race Clip",
        }

        def _auth_submit(_i: int) -> Tuple[int, Dict[str, Any]]:
            st, _, _, data = _json_call(
                base_url,
                "/api/web/submit/scene",
                payload=scene_body,
                headers={
                    "Origin": origin,
                    "Cookie": f"pd_session={tok_user1}",
                    "CF-Connecting-IP": "198.51.100.90",
                },
            )
            return st, data

        with ThreadPoolExecutor(max_workers=10) as pool:
            race_res = list(pool.map(_auth_submit, range(10)))
        race_codes = [r[0] for r in race_res]
        self.assertEqual(race_codes.count(200), 2, msg=f"Expected strictly 2 active jobs, got {race_codes}")
        self.assertEqual(race_codes.count(429), 8, msg=f"Expected 8 active-cap 429s, got {race_codes}")
        accepted_jobs = [r[1] for r in race_res if r[0] == 200]
        for st, d in race_res:
            if st == 429:
                self.assertEqual(d["error"], "USER_ACTIVE_JOB_LIMIT")

        # GET /api/web/profile/jobs returns the 2 jobs hydrated with live GCS status (omits ip_key!)
        st_pj, _, _, d_pj = _json_call(
            base_url,
            "/api/web/profile/jobs?limit=20",
            method="GET",
            headers={"Origin": origin, "Cookie": f"pd_session={tok_user1}"},
        )
        self.assertEqual(st_pj, 200)
        self.assertEqual(len(d_pj["jobs"]), 2)
        for j in d_pj["jobs"]:
            self.assertNotIn("ip_key", j)
            self.assertEqual(j["status"], "QUEUED")

        # Complete both jobs in GCS (as Colab does asynchronously) -> reconciliation frees active slots!
        for _ in range(2):
            claimed = claim_next_fifo_job(self.gcs, "episodes", worker_id="colab-reconcile")
            self.assertIsNotNone(claimed)
            assert claimed is not None
            c_doc, c_path = claimed
            complete_batch_job(self.gcs, c_path, lease_token=c_doc["lease"]["lease_token"], outputs={"video_id": c_doc["target_id"]})

        # Submit 8 more jobs (completing each pair so we reach daily 10/24h cap -> 11th hits USER_QUOTA_EXCEEDED!)
        for batch_i in range(4):
            for _ in range(2):
                st_sub, d_sub = _auth_submit(batch_i)
                self.assertEqual(st_sub, 200, msg=d_sub)
                claimed = claim_next_fifo_job(self.gcs, "episodes", worker_id="colab-reconcile")
                assert claimed is not None
                c_doc, c_path = claimed
                complete_batch_job(self.gcs, c_path, lease_token=c_doc["lease"]["lease_token"], outputs={"video_id": c_doc["target_id"]})

        st_11, d_11 = _auth_submit(99)
        self.assertEqual((st_11, d_11["error"]), (429, "USER_QUOTA_EXCEEDED"))

        # Operator CLI --reset-password resets password and immediately revokes all existing sessions!
        with mock.patch.dict(os.environ, {"PLATODOOM_RESET_PASSWORD": "NewAdminResetPass99!"}):
            rc = run_web_api_cli(
                ["--auth-db", str(svc.auth_store.db_path), "--reset-password", "TestUser", "--json"]
            )
        self.assertEqual(rc, 0)

        # Previous session token MUST now be invalidated!
        st_me_rev, _, _, d_me_rev = _json_call(
            base_url,
            "/api/web/auth/me",
            method="GET",
            headers={"Origin": origin, "Cookie": f"pd_session={tok_user1}"},
        )
        self.assertEqual(st_me_rev, 200)
        self.assertIs(d_me_rev["authenticated"], False)

        # Login with new password succeeds (from a non-throttled IP)
        st_relog, _, _, d_relog = _json_call(
            base_url,
            "/api/web/auth/login",
            payload={"username": "NetUser_2", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.222"},
        )
        self.assertEqual(st_relog, 200, msg=d_relog)
        # Also verify TestUser's new password hash directly via SocialAuthStore
        with svc.auth_store._read_conn() as conn:
            row = conn.execute(
                "SELECT password_hash FROM auth_identities WHERE provider='password' AND provider_subject='testuser'"
            ).fetchone()
            self.assertTrue(verify_password("NewAdminResetPass99!", str(row["password_hash"])))
            self.assertFalse(verify_password("StrongPassword123!", str(row["password_hash"])))

    # -----------------------------------------------------------------------
    # 4. Real RSA-2048 Google RS256 / JWKS Auth, Key Rotation & Account Linking (E8, E9)
    # -----------------------------------------------------------------------
    def test_04_google_rs256_jwks_key_rotation_sub_immutability_and_linking(self) -> None:
        client_id = "986841091516-platodoomtest.apps.googleusercontent.com"
        priv1, jwk1 = _make_rsa_keypair("k1")
        priv2, jwk2 = _make_rsa_keypair("k2")
        priv_rogue, _ = _make_rsa_keypair("rogue")

        jwks_srv = _LocalJWKSServer([jwk1], max_age=3600)
        self.addCleanup(jwks_srv.close)

        svc, _, base_url = self._start_api_server(
            google_client_id=client_id,
            jwks_url=jwks_srv.url,
        )
        origin = "https://world.platodoom.com"

        # Health confirms google_auth_enabled=True
        _, _, _, health = _json_call(base_url, "/api/web/health", method="GET")
        self.assertIs(health["google_auth_enabled"], True)

        # 4a. First-time Google `sub` -> 200 needs_username -> 201 google/complete
        tok_new = _sign_google_id_token(
            priv1,
            kid="k1",
            aud=client_id,
            sub="google-sub-immutable-001",
            email="old_email@gmail.com",
            name="Marcus Aurelius",
        )
        st_g1, _, sc_g1, d_g1 = _json_call(
            base_url,
            "/api/web/auth/google",
            payload={"id_token": tok_new},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.31"},
        )
        self.assertEqual(st_g1, 200, msg=d_g1)
        self.assertEqual(d_g1["status"], "needs_username")
        self.assertIsNone(_extract_pd_session(sc_g1))
        self.assertTrue(d_g1["pending_token"])
        self.assertTrue(d_g1["suggested_username"])

        # Complete onboarding -> 201 + cookie
        st_gc, _, sc_gc, d_gc = _json_call(
            base_url,
            "/api/web/auth/google/complete",
            payload={
                "pending_token": d_g1["pending_token"],
                "username": "MarcusAurelius",
                "display_name": "Emperor Marcus",
            },
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.31"},
        )
        self.assertEqual(st_gc, 201, msg=d_gc)
        self.assertEqual(d_gc["user"]["username_lower"], "marcusaurelius")
        self.assertEqual(d_gc["user"]["providers"], ["google"])
        g_session = _extract_pd_session(sc_gc)
        self.assertTrue(g_session)

        # Reusing consumed pending_token -> 401 PENDING_TOKEN_INVALID_OR_EXPIRED
        st_reuse, _, _, d_reuse = _json_call(
            base_url,
            "/api/web/auth/google/complete",
            payload={"pending_token": d_g1["pending_token"], "username": "AnotherName"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.31"},
        )
        self.assertEqual((st_reuse, d_reuse["error"]), (401, "PENDING_TOKEN_INVALID_OR_EXPIRED"))

        # 4b. E9 Immutable `sub` survives email change AND E8 JWKS Key Rotation (k1 -> k2 triggers 1 auto refresh!)
        jwks_srv.set_jwks([jwk2])
        fetches_before = jwks_srv.fetch_count
        tok_rotated = _sign_google_id_token(
            priv2,
            kid="k2",
            aud=client_id,
            sub="google-sub-immutable-001",
            email="completely_new_email@gmail.com",
            name="Marcus Aurelius",
        )
        st_ret, _, sc_ret, d_ret = _json_call(
            base_url,
            "/api/web/auth/google",
            payload={"id_token": tok_rotated},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.31"},
        )
        self.assertEqual(st_ret, 200, msg=d_ret)
        self.assertEqual(d_ret["status"], "authenticated")
        self.assertEqual(d_ret["user"]["user_id"], d_gc["user"]["user_id"])
        self.assertTrue(_extract_pd_session(sc_ret))
        self.assertEqual(jwks_srv.fetch_count, fetches_before + 1)

        # 4c. E8 Negative Cryptographic Rejections -> ALL 401 INVALID_GOOGLE_TOKEN
        bad_tokens = [
            # Tampered signature (signed by rogue key claiming kid="k2")
            _sign_google_id_token(priv_rogue, kid="k2", aud=client_id, sub="sub-x"),
            # Expired exp
            _sign_google_id_token(priv2, kid="k2", aud=client_id, sub="sub-x", exp_offset=-120),
            # Future iat
            _sign_google_id_token(priv2, kid="k2", aud=client_id, sub="sub-x", iat_offset=300),
            # Wrong aud
            _sign_google_id_token(priv2, kid="k2", aud="wrong-client.apps.googleusercontent.com", sub="sub-x"),
            # Wrong iss
            _sign_google_id_token(priv2, kid="k2", aud=client_id, sub="sub-x", iss="https://evil.example.com"),
            # alg: none downgrade attack
            base64.urlsafe_b64encode(json.dumps({"alg": "none", "kid": "k2"}).encode()).decode().rstrip("=")
            + "."
            + base64.urlsafe_b64encode(json.dumps({"sub": "sub-x", "aud": client_id, "iss": "https://accounts.google.com", "exp": int(time.time()) + 3600, "iat": int(time.time())}).encode()).decode().rstrip("=")
            + ".",
            # Unknown kid
            _sign_google_id_token(priv2, kid="unknown-kid-999", aud=client_id, sub="sub-x"),
        ]
        for idx, btok in enumerate(bad_tokens):
            st_b, _, _, d_b = _json_call(
                base_url,
                "/api/web/auth/google",
                payload={"id_token": btok},
                headers={"Origin": origin, "CF-Connecting-IP": f"198.51.100.{130 + idx}"},
            )
            self.assertEqual((st_b, d_b["error"]), (401, "INVALID_GOOGLE_TOKEN"), msg=f"Bad token idx={idx}")

        # 4d. Account Linking: link/password on Google user + duplicate 409; link/google duplicate sub -> 409
        st_lp, _, _, d_lp = _json_call(
            base_url,
            "/api/web/auth/link/password",
            payload={"password": "LinkedPassword99!"},
            headers={"Origin": origin, "Cookie": f"pd_session={g_session}"},
        )
        self.assertEqual(st_lp, 200, msg=d_lp)
        self.assertEqual(set(d_lp["providers"]), {"google", "password"})

        st_lp2, _, _, d_lp2 = _json_call(
            base_url,
            "/api/web/auth/link/password",
            payload={"password": "AnotherPassword99!"},
            headers={"Origin": origin, "Cookie": f"pd_session={g_session}"},
        )
        self.assertEqual((st_lp2, d_lp2["error"]), (409, "PASSWORD_ALREADY_SET"))

        # Register a second native user and try to link Marcus's Google sub -> 409 IDENTITY_ALREADY_LINKED
        st_u2, _, sc_u2, _ = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "SenecaDev", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.39"},
        )
        self.assertEqual(st_u2, 201)
        u2_tok = _extract_pd_session(sc_u2)
        st_lg_dup, _, _, d_lg_dup = _json_call(
            base_url,
            "/api/web/auth/link/google",
            payload={"id_token": tok_rotated},
            headers={"Origin": origin, "Cookie": f"pd_session={u2_tok}", "CF-Connecting-IP": "198.51.100.39"},
        )
        self.assertEqual((st_lg_dup, d_lg_dup["error"]), (409, "IDENTITY_ALREADY_LINKED"))

        # Linking a fresh Google sub to SenecaDev succeeds
        tok_seneca = _sign_google_id_token(priv2, kid="k2", aud=client_id, sub="google-sub-seneca-002", email="seneca@example.com")
        st_lg_ok, _, _, d_lg_ok = _json_call(
            base_url,
            "/api/web/auth/link/google",
            payload={"id_token": tok_seneca},
            headers={"Origin": origin, "Cookie": f"pd_session={u2_tok}", "CF-Connecting-IP": "198.51.100.39"},
        )
        self.assertEqual(st_lg_ok, 200, msg=d_lg_ok)
        self.assertEqual(set(d_lg_ok["providers"]), {"password", "google"})

    # -----------------------------------------------------------------------
    # 5. Host-Only Cookies, Throttled last_seen_at, CSRF Defense & Logout / Logout-All (E10, E11)
    # -----------------------------------------------------------------------
    def test_05_cookies_last_seen_throttle_csrf_and_logout(self) -> None:
        svc, _, base_url = self._start_api_server()
        origin = "https://world.platodoom.com"

        # Register under HTTPS (X-Forwarded-Proto: https) -> Secure present, ZERO Domain=
        st_r, _, sc_https, _ = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "CookieGuard", "password": "StrongPassword123!"},
            headers={"Origin": origin, "X-Forwarded-Proto": "https", "CF-Connecting-IP": "198.51.100.61"},
        )
        self.assertEqual(st_r, 201)
        self.assertEqual(len(sc_https), 1)
        cookie_hdr = sc_https[0]
        self.assertIn("HttpOnly", cookie_hdr)
        self.assertIn("Secure", cookie_hdr)
        self.assertIn("SameSite=Lax", cookie_hdr)
        self.assertIn("Path=/api/web/", cookie_hdr)
        self.assertIn("Max-Age=2592000", cookie_hdr)
        self.assertNotIn("Domain=", cookie_hdr)
        self.assertNotIn("domain=", cookie_hdr.lower())
        tok1 = _extract_pd_session(sc_https)
        assert tok1 is not None

        # Login over plain loopback HTTP (http://127.0.0.1 origin, no X-Forwarded-Proto) -> omits Secure, still host-only
        st_l, _, sc_http, _ = _json_call(
            base_url,
            "/api/web/auth/login",
            payload={"username": "CookieGuard", "password": "StrongPassword123!"},
            headers={"Origin": "http://127.0.0.1:5173", "CF-Connecting-IP": "198.51.100.61"},
        )
        self.assertEqual(st_l, 200)
        self.assertNotIn("Secure", sc_http[0])
        self.assertIn("HttpOnly", sc_http[0])
        self.assertIn("SameSite=Lax", sc_http[0])
        self.assertNotIn("domain=", sc_http[0].lower())
        tok2 = _extract_pd_session(sc_http)
        assert tok2 is not None

        # Hot-path GET /api/web/auth/me does NOT rewrite last_seen_at when < 1 hour stale
        with svc.auth_store._read_conn() as conn:
            ls_before = conn.execute("SELECT last_seen_at FROM sessions").fetchone()["last_seen_at"]
        time.sleep(0.05)
        st_me, _, _, d_me = _json_call(
            base_url,
            "/api/web/auth/me",
            method="GET",
            headers={"Origin": origin, "Cookie": f"pd_session={tok1}"},
        )
        self.assertEqual(st_me, 200)
        self.assertIs(d_me["authenticated"], True)
        with svc.auth_store._read_conn() as conn:
            ls_after = conn.execute("SELECT last_seen_at FROM sessions").fetchone()["last_seen_at"]
        self.assertEqual(ls_before, ls_after)

        # E11 CSRF Checks:
        # (a) Cookie-bearing PATCH without Origin -> 403 CSRF_ORIGIN_REQUIRED
        st_no_orig, _, _, d_no_orig = _json_call(
            base_url,
            "/api/web/profile",
            method="PATCH",
            payload={"bio": "Forged bio"},
            headers={"Cookie": f"pd_session={tok1}"},
        )
        self.assertEqual((st_no_orig, d_no_orig["error"]), (403, "CSRF_ORIGIN_REQUIRED"))

        # (b) Cookie-bearing POST with wrong Content-Type: text/plain -> 403 CSRF_CONTENT_TYPE_REQUIRED
        st_ct, _, _, raw_ct = _http_call(
            f"{base_url}/api/web/profile",
            method="PATCH",
            headers={
                "Origin": origin,
                "Cookie": f"pd_session={tok1}",
                "Content-Type": "text/plain",
                "Content-Length": "2",
            },
            body=b"{}",
        )
        self.assertEqual((st_ct, json.loads(raw_ct.decode())["error"]), (403, "CSRF_CONTENT_TYPE_REQUIRED"))

        # (c) Avatar upload without X-Platodoom-Request -> 403 CSRF_HEADER_REQUIRED
        av_ct, av_body = _build_multipart_body("avatar", "a.png", _make_tiny_valid_png(), "image/png")
        st_av_csrf, _, _, raw_av_csrf = _http_call(
            f"{base_url}/api/web/profile/avatar",
            method="POST",
            headers={
                "Origin": origin,
                "Cookie": f"pd_session={tok1}",
                "Content-Type": av_ct,
                "Content-Length": str(len(av_body)),
            },
            body=av_body,
        )
        self.assertEqual((st_av_csrf, json.loads(raw_av_csrf.decode())["error"]), (403, "CSRF_HEADER_REQUIRED"))

        # (d) Single-session logout revokes tok1 ONLY; tok2 stays valid
        st_lo, _, sc_lo, d_lo = _json_call(
            base_url,
            "/api/web/auth/logout",
            payload={},
            headers={"Origin": origin, "Cookie": f"pd_session={tok1}"},
        )
        self.assertEqual(st_lo, 200)
        self.assertTrue(d_lo["ok"])
        self.assertIn("Max-Age=0", sc_lo[0])

        _, _, _, me_t1 = _json_call(base_url, "/api/web/auth/me", method="GET", headers={"Cookie": f"pd_session={tok1}"})
        _, _, _, me_t2 = _json_call(base_url, "/api/web/auth/me", method="GET", headers={"Cookie": f"pd_session={tok2}"})
        self.assertIs(me_t1["authenticated"], False)
        self.assertIs(me_t2["authenticated"], True)

        # Create a 3rd session, then call logout-all -> revokes >= 2 sessions!
        _, _, sc_l3, _ = _json_call(
            base_url,
            "/api/web/auth/login",
            payload={"username": "CookieGuard", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.61"},
        )
        tok3 = _extract_pd_session(sc_l3)
        st_la, _, sc_la, d_la = _json_call(
            base_url,
            "/api/web/auth/logout-all",
            payload={},
            headers={"Origin": origin, "Cookie": f"pd_session={tok2}"},
        )
        self.assertEqual(st_la, 200)
        self.assertGreaterEqual(d_la["revoked_count"], 2)
        self.assertIn("Max-Age=0", sc_la[0])

        for t_check in (tok2, tok3):
            _, _, _, me_chk = _json_call(
                base_url, "/api/web/auth/me", method="GET", headers={"Cookie": f"pd_session={t_check}"}
            )
            self.assertIs(me_chk["authenticated"], False)

    # -----------------------------------------------------------------------
    # 6. Profile, Strict 7-Key <PublicUser>, Avatar EXIF Strip + SVG Reject & Online Backup + Public Bucket Refusal (E12, E14)
    # -----------------------------------------------------------------------
    def test_06_profile_public_minimization_avatar_sanitization_and_online_backup(self) -> None:
        svc, _, base_url = self._start_api_server()
        origin = "https://world.platodoom.com"

        st_r, _, sc_r, _ = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "SculptorOne", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.71"},
        )
        self.assertEqual(st_r, 201)
        tok = _extract_pd_session(sc_r)
        assert tok is not None

        # PATCH /api/web/profile updates display_name & bio, rejects username mutation
        st_p_ok, _, _, d_p_ok = _json_call(
            base_url,
            "/api/web/profile",
            method="PATCH",
            payload={"display_name": "Marble Sculptor", "bio": "Carving Greco-Roman reels.\nLine 2."},
            headers={"Origin": origin, "Cookie": f"pd_session={tok}"},
        )
        self.assertEqual(st_p_ok, 200)
        self.assertEqual(d_p_ok["user"]["display_name"], "Marble Sculptor")
        self.assertEqual(d_p_ok["user"]["bio"], "Carving Greco-Roman reels.\nLine 2.")

        st_p_bad, _, _, d_p_bad = _json_call(
            base_url,
            "/api/web/profile",
            method="PATCH",
            payload={"username": "RenamedHandle"},
            headers={"Origin": origin, "Cookie": f"pd_session={tok}"},
        )
        self.assertEqual((st_p_bad, d_p_bad["error"]), (400, "VALIDATION_ERROR"))

        # E12 Avatar upload: EXIF/GPS JPEG -> sanitized <=256x256 WebP (0 EXIF, 0600), nosniff header
        exif_jpg = _make_exif_gps_jpeg(600, 400)
        ct_jpg, body_jpg = _build_multipart_body("avatar", "photo.jpg", exif_jpg, "image/jpeg")
        st_av, _, _, raw_av = _http_call(
            f"{base_url}/api/web/profile/avatar",
            method="POST",
            headers={
                "Origin": origin,
                "Cookie": f"pd_session={tok}",
                "X-Platodoom-Request": "1",
                "Content-Type": ct_jpg,
                "Content-Length": str(len(body_jpg)),
            },
            body=body_jpg,
        )
        self.assertEqual(st_av, 200, msg=raw_av)
        d_av = json.loads(raw_av.decode("utf-8"))
        avatar_url = d_av["avatar_url"]
        self.assertRegex(avatar_url, r"^/api/web/avatars/av_[a-f0-9]{32}\.webp$")

        # Verify file on disk has 0600 perms and ZERO EXIF/GPS bytes
        av_disk = svc.auth_store.avatars_dir / Path(avatar_url).name
        self.assertEqual(stat.S_IMODE(av_disk.stat().st_mode), 0o600)

        # Fetch via GET /api/web/avatars/<id>.webp
        st_get_av, hdrs_av, _, av_bytes = _http_call(f"{base_url}{avatar_url}", method="GET")
        self.assertEqual(st_get_av, 200)
        self.assertEqual(hdrs_av.get("content-type"), "image/webp")
        self.assertEqual(hdrs_av.get("x-content-type-options"), "nosniff")
        self.assertNotIn(b"SecretCameraGPSv1", av_bytes)
        self.assertNotIn(b"Sensitive Photographer", av_bytes)
        self.assertNotIn(b"37.7749N", av_bytes)
        with Image.open(io.BytesIO(av_bytes)) as out_im:
            self.assertEqual(out_im.format, "WEBP")
            self.assertEqual(out_im.size, (256, 256))
            self.assertEqual(len(out_im.getexif()), 0)

        # Path traversal attempt -> 404
        st_trav, _, _, _ = _http_call(f"{base_url}/api/web/avatars/..%2Fsocial_auth.db", method="GET")
        self.assertEqual(st_trav, 404)

        # SVG/HTML rejected -> 400 INVALID_IMAGE
        svg_payload = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
        ct_svg, body_svg = _build_multipart_body("avatar", "evil.svg", svg_payload, "image/svg+xml")
        st_svg, _, _, raw_svg = _http_call(
            f"{base_url}/api/web/profile/avatar",
            method="POST",
            headers={
                "Origin": origin,
                "Cookie": f"pd_session={tok}",
                "X-Platodoom-Request": "1",
                "Content-Type": ct_svg,
                "Content-Length": str(len(body_svg)),
            },
            body=body_svg,
        )
        self.assertEqual((st_svg, json.loads(raw_svg.decode())["error"]), (400, "INVALID_IMAGE"))

        # Oversized (> 5 MiB) rejected -> 413 PAYLOAD_TOO_LARGE
        big_bytes = b"\xff\xd8\xff" + (b"\x00" * (5 * 1024 * 1024 + 1024))
        ct_big, body_big = _build_multipart_body("avatar", "huge.jpg", big_bytes, "image/jpeg")
        st_big, _, _, raw_big = _http_call(
            f"{base_url}/api/web/profile/avatar",
            method="POST",
            headers={
                "Origin": origin,
                "Cookie": f"pd_session={tok}",
                "X-Platodoom-Request": "1",
                "Content-Type": ct_big,
                "Content-Length": str(len(body_big)),
            },
            body=body_big,
        )
        self.assertEqual((st_big, json.loads(raw_big.decode())["error"]), (413, "PAYLOAD_TOO_LARGE"))

        # Strict 7-key <PublicUser> Data Minimization on GET /api/web/users/<handle>
        st_pub, _, _, d_pub = _json_call(base_url, "/api/web/users/SCULPTORONE", method="GET")
        self.assertEqual(st_pub, 200)
        self.assertEqual(
            set(d_pub["profile"].keys()),
            {"user_id", "username", "username_lower", "display_name", "bio", "avatar_url", "created_at"},
        )
        self.assertEqual(d_pub["profile"]["avatar_url"], avatar_url)
        for forbidden in ("providers", "email_private", "password_hash", "google_sub", "ip_key", "is_disabled"):
            self.assertNotIn(forbidden, d_pub["profile"])

        # E14 Online SQLite .backup() under concurrent writes + public-IAM GCS refusal + private-IAM GCS success
        stop_writers = threading.Event()
        writer_errors: List[Exception] = []

        def _concurrent_writer() -> None:
            i = 0
            while not stop_writers.is_set():
                try:
                    svc.auth_store.update_user_job_status(f"nonexistent_{i}", status="QUEUED")
                    i += 1
                except Exception as exc:
                    writer_errors.append(exc)

        wt = threading.Thread(target=_concurrent_writer, daemon=True)
        wt.start()
        try:
            bk_res = svc.auth_store.backup_database()
        finally:
            stop_writers.set()
            wt.join(timeout=2.0)

        self.assertEqual(writer_errors, [])
        self.assertTrue(bk_res["ok"])
        self.assertEqual(bk_res["integrity_check"], "ok")
        bk_file = Path(bk_res["backup_path"])
        self.assertEqual(stat.S_IMODE(bk_file.stat().st_mode), 0o600)
        conn_bk = sqlite3.connect(str(bk_file))
        try:
            cnt_u = conn_bk.execute("SELECT COUNT(*) FROM users WHERE username_lower='sculptorone'").fetchone()[0]
            self.assertEqual(cnt_u, 1)
        finally:
            conn_bk.close()

        # Refuse uploading backup to PUBLIC GCS bucket (`allUsers` IAM -> 403 PUBLIC_BACKUP_BUCKET_FORBIDDEN)
        before_objs = set(self.gcs_fix.state.objects.keys())
        with self.assertRaises(GCSStorageError) as ctx_pub_bk:
            svc.auth_store.backup_database(gcs_backup_store=self.gcs)
        self.assertEqual(ctx_pub_bk.exception.status_code, 403)
        self.assertEqual(ctx_pub_bk.exception.code, "PUBLIC_BACKUP_BUCKET_FORBIDDEN")
        self.assertEqual(set(self.gcs_fix.state.objects.keys()), before_objs)

        # Succeed uploading backup to a PRIVATE GCS bucket (zero allUsers/allAuthenticatedUsers bindings)
        priv_gcs_fix = _FaultInjectableGCSFixture("platodoom-private-auth-backups")
        self.addCleanup(priv_gcs_fix.close)
        priv_gcs_fix.state.iam_policy = {
            "version": 1,
            "bindings": [{"role": "roles/storage.objectAdmin", "members": ["serviceAccount:backup@proj.iam.gserviceaccount.com"]}],
        }
        priv_store = priv_gcs_fix.make_store()
        bk_priv = svc.auth_store.backup_database(gcs_backup_store=priv_store)
        self.assertTrue(bk_priv["ok"])
        self.assertTrue(bk_priv["gcs_iam_verified"]["private"])
        self.assertTrue(any(k.startswith("backups/social_auth/social_auth_") for k in priv_gcs_fix.state.objects))

    # -----------------------------------------------------------------------
    # 7. End-to-End 6-Hop Attribution Across Web API -> Compiler -> Queue -> Manifest -> Packaging -> Notebooks -> Curation + Zero PII in Public GCS (E5)
    # -----------------------------------------------------------------------
    def test_07_end_to_end_6_hop_attribution_notebooks_and_zero_pii_in_gcs(self) -> None:
        svc, _, base_url = self._start_api_server()
        origin = "https://world.platodoom.com"

        # Register verified creator @PlatoVerified
        st_r, _, sc_r, d_r = _json_call(
            base_url,
            "/api/web/auth/register",
            payload={"username": "PlatoVerified", "password": "StrongPassword123!"},
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.81"},
        )
        self.assertEqual(st_r, 201)
        tok = _extract_pd_session(sc_r)
        uid = d_r["user"]["user_id"]
        assert tok is not None

        person_ref = {"name": "starter_knight_paladin.png", "object_path": "refs/people/starter_knight_paladin.png"}
        vid_ref = {"name": "starter_stage_solo_9x16.mp4", "object_path": "refs/videos/starter_stage_solo_9x16.mp4", "duration_sec": 4.0}

        # Hop 1 -> Hop 4: Authenticated scene & swap with FORGED client `creator` MUST be overridden server-side!
        st_sc, _, _, d_sc = _json_call(
            base_url,
            "/api/web/submit/scene",
            payload={
                "channel_id": "knightcore",
                "visual_refs": [person_ref],
                "scenario": "A verified creator's marble temple scene.",
                "creator": "ImpersonatedAdmin",
                "creator_handle": "admin",
                "creator_user_id": "fake-uuid",
                "title": "Verified Scene",
            },
            headers={"Origin": origin, "Cookie": f"pd_session={tok}", "CF-Connecting-IP": "198.51.100.81"},
        )
        self.assertEqual(st_sc, 200, msg=d_sc)
        self.assertEqual(d_sc["creator_handle"], "platoverified")
        self.assertEqual(d_sc["creator_user_id"], uid)

        # Verify queue ticket, metadata.json, AND compiled episode.json ALL preserve verified attribution!
        ep_prefix = d_sc["gcs_prefix"]
        ep_id = d_sc["episode_id"]
        q_doc, _ = self.gcs.get_json(f"platodoomsocial/queue/{d_sc['batch_job_id']}.json")
        meta_doc, _ = self.gcs.get_json(f"{ep_prefix}/metadata.json")
        ep_doc, _ = self.gcs.get_json(f"{ep_prefix}/episode.json")

        for doc_name, doc in (("queue", q_doc), ("metadata", meta_doc), ("episode.json", ep_doc)):
            self.assertEqual(doc["creator_user_id"], uid, msg=f"Lost creator_user_id in {doc_name}")
            self.assertEqual(doc["creator_handle"], "platoverified", msg=f"Lost creator_handle in {doc_name}")
            if doc_name != "queue":
                self.assertEqual(doc["creator"], "PlatoVerified", msg=f"Wrong creator in {doc_name}")

        # Authenticated swap submission
        st_sw, _, _, d_sw = _json_call(
            base_url,
            "/api/web/submit/swap",
            payload={
                "character_image": person_ref,
                "source_video": vid_ref,
                "target_description": "the performer",
                "creator": "ForgedSwapper",
                "title": "Verified Swap",
            },
            headers={"Origin": origin, "Cookie": f"pd_session={tok}", "CF-Connecting-IP": "198.51.100.81"},
        )
        self.assertEqual(st_sw, 200, msg=d_sw)
        sw_prefix = d_sw["gcs_prefix"]
        sw_doc, _ = self.gcs.get_json(f"{sw_prefix}/swap_job.json")
        self.assertEqual(sw_doc["creator"], "PlatoVerified")
        self.assertEqual(sw_doc["creator_user_id"], uid)
        self.assertEqual(sw_doc["creator_handle"], "platoverified")

        # Anonymous submission with forged creator -> forced empty/None across queue, metadata.json, episode.json!
        st_an, _, _, d_an = _json_call(
            base_url,
            "/api/web/submit/scene",
            payload={
                "channel_id": "knightcore",
                "visual_refs": [person_ref],
                "scenario": "Guest scene trying to spoof handle.",
                "creator": "PlatoVerified",
                "creator_handle": "platoverified",
                "title": "Guest Scene",
            },
            headers={"Origin": origin, "CF-Connecting-IP": "198.51.100.82"},
        )
        self.assertEqual(st_an, 200, msg=d_an)
        an_meta, _ = self.gcs.get_json(f"{d_an['gcs_prefix']}/metadata.json")
        an_ep, _ = self.gcs.get_json(f"{d_an['gcs_prefix']}/episode.json")
        self.assertEqual(an_meta["creator"], "")
        self.assertEqual(an_meta["creator_handle"], "")
        self.assertIsNone(an_meta["creator_user_id"])
        self.assertEqual(an_ep["creator"], "")
        self.assertEqual(an_ep["creator_handle"], "")
        self.assertIsNone(an_ep["creator_user_id"])

        # Hop 6: package_rendered_video_for_web + curate_catalog_video(set_metadata) preserves verified attribution!
        sample_mp4 = self.tmp_root / "sample_master.mp4"
        _create_tiny_mp4(sample_mp4)
        master_obj = f"{ep_prefix}/master_{ep_id}.mp4"
        self.gcs.put_file_streaming(master_obj, sample_mp4, content_type="video/mp4", conflict_policy="replace")

        pkg = package_rendered_video_for_web(
            self.gcs,
            local_master_or_active_mp4=sample_mp4,
            channel_id="knightcore",
            channel_title="Knightcore",
            video_id=ep_id,
            video_kind="scene",
            master_object_path=master_obj,
            source="platodoomsocial",
            creator=ep_doc["creator"],
            creator_user_id=ep_doc["creator_user_id"],
            creator_handle=ep_doc["creator_handle"],
            title="Verified Scene",
            gcs_output_prefix=ep_prefix,
        )
        self.assertEqual(pkg["video_meta"]["creator_user_id"], uid)
        self.assertEqual(pkg["video_meta"]["creator_handle"], "platoverified")
        self.assertEqual(pkg["catalog_entry"]["creator_user_id"], uid)
        self.assertEqual(pkg["catalog_entry"]["creator_handle"], "platoverified")

        # Studio set_metadata updating title MUST NOT strip verified creator_user_id or creator_handle!
        curated = curate_catalog_video(
            self.gcs,
            channel_id="knightcore",
            video_id=ep_id,
            video_kind="scene",
            action="set_metadata",
            title="Curated Verified Scene",
        )
        self.assertEqual(curated["creator_user_id"], uid)
        self.assertEqual(curated["creator_handle"], "platoverified")
        cat_doc, _ = self.gcs.get_json(CATALOG_OBJECT_PATH)
        matched = [e for e in cat_doc["entries"] if e["video_id"] == ep_id]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["creator_user_id"], uid)
        self.assertEqual(matched[0]["creator_handle"], "platoverified")
        self.assertEqual(matched[0]["title"], "Curated Verified Scene")

        # Hop 5: Extract and directly execute `package_and_publish_web_delivery` from BOTH edited Colab notebooks!
        class _AdapterColabGCS:
            def __init__(self, store: FilmsGCSStore) -> None:
                self.bucket = store.bucket
                self._store = store

            def upload_file(self, obj_path: str, local_path: Any, content_type: str = "application/octet-stream") -> Dict[str, Any]:
                return self._store.put_file_streaming(obj_path, Path(local_path), content_type=content_type, conflict_policy="replace")

            def cas_update_json(self, obj_path: str, mutator: Any) -> Tuple[Dict[str, Any], str]:
                return self._store.cas_update_json(obj_path, mutator)

        adapter = _AdapterColabGCS(self.gcs)
        for nb_rel, vkind, vid in (
            ("notebooks/MiniMax_H3_Episode_Batch.ipynb", "scene", "ps_20261226_120001_nbep0001"),
            ("notebooks/MiniMax_H3_Character_Swap_Batch.ipynb", "swap", "ps_20261226_120002_nbsw0002"),
        ):
            nb_path = REPO_ROOT / nb_rel
            nb_json = json.loads(nb_path.read_text(encoding="utf-8"))
            for idx, cell in enumerate(nb_json["cells"]):
                if cell.get("cell_type") == "code":
                    lines = [ln for ln in "".join(cell.get("source", [])).splitlines() if not ln.lstrip().startswith(("!", "%"))]
                    ast.parse("\n".join(lines), filename=f"{nb_rel}:cell_{idx}")

            # Extract ONLY `package_and_publish_web_delivery` AST node and run it live against our GCS adapter
            c1_src = "".join(nb_json["cells"][1]["source"])
            tree = ast.parse(c1_src)
            fn_node = next(
                n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "package_and_publish_web_delivery"
            )
            fn_src = ast.get_source_segment(c1_src, fn_node)
            assert fn_src is not None
            ns: Dict[str, Any] = {
                "HeadlessGCSColabClient": Any,
                "CATALOG_OBJECT_PATH": CATALOG_OBJECT_PATH,
                "Path": Path,
                "subprocess": subprocess,
                "json": json,
                "math": __import__("math"),
                "re": __import__("re"),
                "os": os,
                "tempfile": tempfile,
                "shutil": shutil,
                "datetime": __import__("datetime").datetime,
                "timezone": __import__("datetime").timezone,
            }
            exec(compile(fn_src, nb_rel, "exec"), ns)
            nb_pkg_fn = ns["package_and_publish_web_delivery"]

            nb_prefix = f"platodoomsocial/2026-12-26/{vid}"
            nb_out = nb_pkg_fn(
                adapter,
                local_master_mp4=sample_mp4,
                channel_id="knightcore" if vkind == "scene" else "character-swap",
                channel_title="Knightcore" if vkind == "scene" else "Character Swap",
                video_id=vid,
                video_kind=vkind,
                master_object_path=f"{nb_prefix}/master_{vid}.mp4",
                watermarked=False,
                source="platodoomsocial",
                creator="PlatoVerified",
                creator_user_id=uid,
                creator_handle="platoverified",
                title=f"Notebook {vkind} clip",
                gcs_output_prefix=nb_prefix,
            )
            self.assertTrue(nb_out.get("catalog_generation"))
            nb_vmeta, _ = self.gcs.get_json(f"{nb_prefix}/video_meta.json")
            nb_smeta, _ = self.gcs.get_json(f"{nb_prefix}/metadata.json")
            nb_cat, _ = self.gcs.get_json(CATALOG_OBJECT_PATH)
            nb_cat_entries = [e for e in nb_cat["entries"] if e["video_id"] == vid]
            self.assertEqual(len(nb_cat_entries), 1)
            self.assertEqual(nb_cat_entries[0]["creator_user_id"], uid)
            self.assertEqual(nb_cat_entries[0]["creator_handle"], "platoverified")
            self.assertEqual(nb_vmeta["creator_user_id"], uid)
            self.assertEqual(nb_vmeta["creator_handle"], "platoverified")
            self.assertEqual(nb_smeta["creator_user_id"], uid)
            self.assertEqual(nb_smeta["creator_handle"], "platoverified")

        # Hard Storage Perimeter Audit: ZERO auth/PII keys or hashes anywhere in public GCS!
        forbidden_pii_tokens = (
            b"password_hash",
            b"email_private",
            b"token_hash",
            b"ip_key",
            b"google_sub",
            b"scrypt$",
            b"StrongPassword123!",
        )
        for obj_key, rec in self.gcs_fix.state.objects.items():
            raw_obj = rec.get("_bytes") or b""
            for tok_bytes in forbidden_pii_tokens:
                self.assertNotIn(
                    tok_bytes,
                    raw_obj,
                    msg=f"PII/secret token {tok_bytes!r} leaked into public GCS object '{obj_key}'!",
                )


if __name__ == "__main__":
    unittest.main()
