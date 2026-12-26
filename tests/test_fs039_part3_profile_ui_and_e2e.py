"""
tests/test_fs039_part3_profile_ui_and_e2e.py — Comprehensive Live Runtime & Browser E2E Verification
for FS-039 Part 3 of 3 (`PLATODOOM WORLD` Frontend Profile Platform — §6.2, §7, §8, §9, §10 E10/E13, §11.2 #5/#6).

Verifies:
  1. Static syntax (`node --check` on every JS file), `<= 1.5 MiB` web/ footprint, `<meta>` contract, zero secrets.
  2. Real DOM-free Node ESM unit contracts (`config.js`, `gcs-feed.js`, `api-client.js`, `player.js`, `profile-view.js`).
  3. Live Headless Chromium Mobile Playwright E2E against REAL loopback `WebApiHTTPServer` (SQLite WAL `0600` + real
     RS256 JWKS server + real Pillow WebP avatars) + REAL local static `web/` server + REAL mock GCS catalog/media
     server (all strictly bound to `127.0.0.1` for real `SameSite=Lax` `HttpOnly` cookie transport):
       - 4-tab bottom dock single-row geometry across 320px, 375px, 390px, 430px viewports
       - Native Sign Up -> Edit Profile & XSS escaping -> Valid PNG avatar & SVG rejection -> Active Renders -> Sign Out -> Log In
       - Google GIS 1-step `@username` onboarding (`needs_username` -> `google/complete`) + Add Password
       - `+ Create` guest 1-render banner, zero manual creator input, 429 CTA & full draft preservation across tab switches
       - Clickable verified `@handle` vs non-clickable anonymous/legacy credit -> `?u=<handle>` public profile -> creator reel
         (`<= 3` `<video>` elements globally) -> `BACK TO PROFILE` -> live API server shutdown -> offline GCS fallback!
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Tuple
import unittest
import urllib.parse

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
# Guard against third-party `tests` packages in site-packages shadowing the repo `tests/` directory.
import types as _types

_repo_tests_dir = str(REPO_ROOT / "tests")
_existing_tests = sys.modules.get("tests")
if _existing_tests is None:
    _pkg = _types.ModuleType("tests")
    _pkg.__path__ = [_repo_tests_dir]  # type: ignore[attr-defined]
    sys.modules["tests"] = _pkg
elif _repo_tests_dir not in list(getattr(_existing_tests, "__path__", [])):
    _existing_tests.__path__.insert(0, _repo_tests_dir)  # type: ignore[attr-defined]

from PIL import Image
from playwright.sync_api import sync_playwright

from platodoom.channels import ChannelGCSStore
from platodoom.social_auth import AuthQuotaConfig, SocialAuthStore
from platodoom.web_api import WebApiHTTPServer, WebApiService
from server.seed_starter_assets import seed_starter_gcs_assets
from tests.test_fs039_part2_auth_quotas_and_attribution import (
    _FaultInjectableGCSFixture,
    _LocalJWKSServer,
    _create_tiny_mp4,
    _fake_gemini_scene_or_swap,
    _make_rsa_keypair,
    _make_tiny_valid_png,
    _make_valid_ortho_png,
    _sign_google_id_token,
)

WEB_DIR = REPO_ROOT / "web"

SECRET_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r'"type"\s*:\s*"service_account"'),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{24,}"),
    re.compile(r"GOCSPX-[0-9A-Za-z_-]{10,}"),
]

TEXT_EXTS = {".html", ".js", ".mjs", ".css", ".json", ".svg", ".txt", ".md"}


def _make_poster_jpg(color: Tuple[int, int, int] = (40, 120, 140)) -> bytes:
    img = Image.new("RGB", (360, 640), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class _StaticWebAndMockGCSServer:
    """Serves real `web/` static files AND mock public GCS catalog/media over `http://127.0.0.1:<port>`."""

    def __init__(self, web_dir: Path, mp4_bytes: bytes, poster_bytes: bytes) -> None:
        self.web_dir = web_dir.resolve()
        self.mp4_bytes = mp4_bytes
        self.poster_bytes = poster_bytes
        self.catalog_lock = threading.Lock()
        self.catalog_data: Dict[str, Any] = {
            "schema_version": 1,
            "updated_at": "2026-12-26T22:00:00Z",
            "channels": {
                "knightcore": {
                    "channel_id": "knightcore",
                    "display_title": "KNIGHTCORE",
                    "description": "Nocturnal armored chaos",
                }
            },
            "entries": [],
        }

        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def _send_bytes(self, code: int, body: bytes, content_type: str) -> None:
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self) -> None:
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
                self.end_headers()

            def do_GET(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                req_path = urllib.parse.unquote(parsed.path)

                if req_path == "/mock-gcs/catalog.json":
                    with parent.catalog_lock:
                        payload = json.dumps(parent.catalog_data).encode("utf-8")
                    self._send_bytes(200, payload, "application/json; charset=UTF-8")
                    return

                if req_path.startswith("/mock-gcs/") and req_path.endswith(".mp4"):
                    self._send_bytes(200, parent.mp4_bytes, "video/mp4")
                    return

                if req_path.startswith("/mock-gcs/") and (req_path.endswith(".jpg") or req_path.endswith(".png")):
                    self._send_bytes(200, parent.poster_bytes, "image/jpeg")
                    return

                rel = "index.html" if req_path in ("", "/") else req_path.lstrip("/")
                target = (parent.web_dir / rel).resolve()
                try:
                    target.relative_to(parent.web_dir)
                except ValueError:
                    self._send_bytes(403, b"Forbidden", "text/plain")
                    return

                if not target.is_file():
                    self._send_bytes(404, b"Not Found", "text/plain")
                    return

                ctype, _ = mimetypes.guess_type(str(target))
                if target.suffix == ".js":
                    ctype = "application/javascript; charset=UTF-8"
                elif target.suffix == ".css":
                    ctype = "text/css; charset=UTF-8"
                elif target.suffix == ".svg":
                    ctype = "image/svg+xml"
                elif target.suffix == ".html":
                    ctype = "text/html; charset=UTF-8"
                self._send_bytes(200, target.read_bytes(), ctype or "application/octet-stream")

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = int(self.httpd.server_address[1])
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.catalog_url = f"{self.base_url}/mock-gcs/catalog.json"
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()

    def set_entries(self, entries: List[Dict[str, Any]]) -> None:
        with self.catalog_lock:
            self.catalog_data["entries"] = list(entries)

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


class TestFS039Part3StaticAndNodeESMContracts(unittest.TestCase):
    """Verifies syntax, bundle budget, zero secrets, HTML contracts, and DOM-free Node ESM modules."""

    def test_01_static_syntax_footprint_and_zero_secret(self) -> None:
        js_files = [WEB_DIR / "config.js"] + sorted((WEB_DIR / "js").glob("*.js"))
        chk = subprocess.run(
            ["node", "--check", *[str(p) for p in js_files]],
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        self.assertEqual(chk.returncode, 0, msg=f"node --check failed:\n{chk.stderr}")

        total_bytes = sum(p.stat().st_size for p in WEB_DIR.rglob("*") if p.is_file())
        self.assertLessEqual(total_bytes, 1_572_864, msg=f"web/ exceeds 1.5 MiB: {total_bytes} B")

        index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
        for required_snippet in (
            "<title>PLATODOOM WORLD</title>",
            '<meta name="platodoom-gcs-bucket" content="platodoom-films" />',
            '<meta name="platodoom-api-base" content="" />',
            '<meta name="platodoom-google-client-id" content="" />',
            'href="./css/profile.css"',
            'id="view-profile"',
            'id="profile-main-panel"',
            'id="profile-feed-panel"',
            'id="btn-back-profile"',
            'id="profile-feed-stage"',
            'id="dock-btn-feed"',
            'id="dock-btn-create"',
            'id="dock-btn-channels"',
            'id="dock-btn-profile"',
        ):
            self.assertIn(required_snippet, index_html)

        privacy_html = (WEB_DIR / "privacy.html").read_text(encoding="utf-8")
        self.assertIn("PLATODOOM WORLD", privacy_html)
        self.assertIn("pd_session", privacy_html)
        self.assertIn("Google", privacy_html)

        for p in WEB_DIR.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in TEXT_EXTS:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for pat in SECRET_PATTERNS:
                self.assertIsNone(pat.search(txt), msg=f"Secret pattern matched in {p}")

    def test_02_node_esm_unit_contracts(self) -> None:
        config_uri = (WEB_DIR / "config.js").resolve().as_uri()
        gcs_feed_uri = (WEB_DIR / "js" / "gcs-feed.js").resolve().as_uri()
        api_client_uri = (WEB_DIR / "js" / "api-client.js").resolve().as_uri()
        player_uri = (WEB_DIR / "js" / "player.js").resolve().as_uri()
        profile_uri = (WEB_DIR / "js" / "profile-view.js").resolve().as_uri()

        node_script = f"""
import assert from 'node:assert/strict';
import {{ resolvePublicConfig }} from '{config_uri}';
import {{ normalizeCatalogEntry, filterEntriesByCreator }} from '{gcs_feed_uri}';
import {{ createApiClient }} from '{api_client_uri}';
import {{ formatCreatorAttribution }} from '{player_uri}';
import {{
  escapeHtml,
  normalizeHandleInput,
  extractInitials,
  mapJobStatusPill,
  validateAvatarFile,
}} from '{profile_uri}';

// 1. config.js maxAvatarBytes + existing defaults
const cfg = resolvePublicConfig();
assert.equal(cfg.maxAvatarBytes, 5 * 1024 * 1024);
assert.equal(cfg.gcsBucket, 'platodoom-films');

// 2. gcs-feed.js attribution normalization & strict verified creator filter
const verifiedEntry = normalizeCatalogEntry({{
  video_id: 'v_02',
  channel_id: 'knightcore',
  creator: 'TestCreator',
  creator_user_id: 'usr_abc123',
  creator_handle: '@TestCreator',
  title: 'Night Patrol',
  description: 'Verified clip',
  created_at: '2026-12-26T22:10:00Z',
  web_video_path: 'videos/v_02.mp4',
  poster_path: 'videos/v_02.jpg',
}}, cfg);
assert.equal(verifiedEntry.creator_user_id, 'usr_abc123');
assert.equal(verifiedEntry.creator_handle, 'testcreator');

const verifiedOlder = normalizeCatalogEntry({{
  video_id: 'v_01',
  channel_id: 'knightcore',
  creator: 'TestCreator',
  creator_user_id: 'usr_abc123',
  creator_handle: 'testcreator',
  created_at: '2026-12-26T20:00:00Z',
  web_video_path: 'videos/v_01.mp4',
}}, cfg);

const spoofedLegacy = normalizeCatalogEntry({{
  video_id: 'v_spoof',
  channel_id: 'knightcore',
  creator: 'testcreator',
  created_at: '2026-12-26T23:00:00Z',
  web_video_path: 'videos/v_spoof.mp4',
}}, cfg);
assert.equal(spoofedLegacy.creator_user_id, '');
assert.equal(spoofedLegacy.creator_handle, '');

const filtered = filterEntriesByCreator([verifiedOlder, spoofedLegacy, verifiedEntry], {{ handle: '@TestCreator' }});
assert.deepEqual(filtered.map((e) => e.video_id), ['v_02', 'v_01']);
assert.deepEqual(filterEntriesByCreator([verifiedOlder, spoofedLegacy], {{}}), []);

// 3. player.js formatCreatorAttribution
assert.deepEqual(formatCreatorAttribution(verifiedEntry), {{
  clickable: true,
  handle: 'testcreator',
  label: '@TestCreator',
  isAnonymous: false,
}});
assert.deepEqual(formatCreatorAttribution(spoofedLegacy), {{
  clickable: false,
  handle: '',
  label: '@testcreator',
  isAnonymous: false,
}});
assert.deepEqual(formatCreatorAttribution({{ creator: '', creator_handle: '' }}), {{
  clickable: false,
  handle: '',
  label: 'Anonymous',
  isAnonymous: true,
}});

// 4. api-client.js resolveAvatarUrl + 13 auth/profile/users methods
const unconfClient = createApiClient({{ apiBaseUrl: '' }});
assert.equal(unconfClient.resolveAvatarUrl('/api/web/avatars/av_1.webp'), '');
assert.equal(unconfClient.resolveAvatarUrl('javascript:alert(1)'), '');
assert.equal(unconfClient.resolveAvatarUrl('data:image/svg+xml,<svg/>'), '');
assert.equal(unconfClient.resolveAvatarUrl('//evil.example/a.png'), '');
assert.equal(unconfClient.resolveAvatarUrl('https://cdn.example/a.webp'), 'https://cdn.example/a.webp');

const calls = [];
globalThis.fetch = async (url, opts) => {{
  calls.push({{ url, opts }});
  return {{
    ok: true,
    status: 200,
    headers: new Headers({{ 'content-type': 'application/json' }}),
    async json() {{
      return {{ ok: true }};
    }},
  }};
}};

const api = createApiClient({{ apiBaseUrl: 'https://api.platodoom.com/' }});
assert.equal(
  api.resolveAvatarUrl('/api/web/avatars/av_0123.webp'),
  'https://api.platodoom.com/api/web/avatars/av_0123.webp'
);

await api.fetchMe();
await api.register({{ username: 'TestUser', password: 'Password123!', display_name: 'Test User' }});
await api.login({{ username: 'TestUser', password: 'Password123!' }});
await api.loginWithGoogle('tok_google');
await api.completeGoogleSignup({{ pending_token: 'pt_1', username: 'GoogleUser', display_name: 'G User' }});
await api.logout();
await api.logoutAll();
await api.linkGoogle('tok_link');
await api.linkPassword('NewPass123!');
await api.updateProfile({{ display_name: 'Renamed', bio: 'Hello' }});
const fakeFile = new File(['pngbytes'], 'me.png', {{ type: 'image/png' }});
await api.uploadAvatar(fakeFile);
await api.fetchProfileJobs(99);
await api.fetchPublicUser('@TestUser');

assert.equal(calls.length, 13);
for (const c of calls) {{
  assert.equal(c.opts.credentials, 'include');
  assert.equal(c.opts.mode, 'cors');
  assert.equal(c.opts.cache, 'no-store');
  assert.equal(c.opts.headers['X-Platodoom-Request'], '1');
}}
assert.equal(calls[0].url, 'https://api.platodoom.com/api/web/auth/me');
assert.equal(calls[0].opts.method, 'GET');
assert.equal(calls[1].url, 'https://api.platodoom.com/api/web/auth/register');
assert.equal(calls[1].opts.method, 'POST');
assert.equal(calls[2].url, 'https://api.platodoom.com/api/web/auth/login');
assert.equal(calls[3].url, 'https://api.platodoom.com/api/web/auth/google');
assert.equal(calls[4].url, 'https://api.platodoom.com/api/web/auth/google/complete');
assert.equal(calls[5].url, 'https://api.platodoom.com/api/web/auth/logout');
assert.equal(calls[5].opts.body, '{{}}');
assert.equal(calls[6].url, 'https://api.platodoom.com/api/web/auth/logout-all');
assert.equal(calls[7].url, 'https://api.platodoom.com/api/web/auth/link/google');
assert.equal(calls[8].url, 'https://api.platodoom.com/api/web/auth/link/password');
assert.equal(calls[9].url, 'https://api.platodoom.com/api/web/profile');
assert.equal(calls[9].opts.method, 'PATCH');
assert.equal('username' in JSON.parse(calls[9].opts.body), false);
assert.equal(calls[10].url, 'https://api.platodoom.com/api/web/profile/avatar');
assert.equal(calls[10].opts.headers['Content-Type'], undefined);
assert.equal(calls[10].opts.headers['X-Upload-Filename'], 'me.png');
assert.ok(calls[10].opts.body instanceof FormData);
assert.equal(calls[11].url, 'https://api.platodoom.com/api/web/profile/jobs?limit=50');
assert.equal(calls[12].url, 'https://api.platodoom.com/api/web/users/testuser');

// 5. profile-view.js pure helpers
assert.equal(
  escapeHtml('<img src=x onerror="alert(\\'1\\')">&'),
  '&lt;img src=x onerror=&quot;alert(&#39;1&#39;)&quot;&gt;&amp;'
);
assert.equal(normalizeHandleInput('@Valid_User1').valid, true);
assert.equal(normalizeHandleInput('@Valid_User1').lower, 'valid_user1');
assert.equal(normalizeHandleInput('ab').valid, false);
assert.equal(normalizeHandleInput('a'.repeat(25)).valid, false);
assert.equal(normalizeHandleInput('___').valid, false);
assert.equal(normalizeHandleInput('bad-name!').valid, false);

assert.equal(extractInitials('Plato Doom', 'plato'), 'PD');
assert.equal(extractInitials('', 'testcreator'), 'TE');
assert.equal(extractInitials('', '@alpha_knight'), 'AK');

assert.deepEqual(mapJobStatusPill('PENDING_COMPILE'), {{ label: 'COMPILING', tone: 'active' }});
assert.deepEqual(mapJobStatusPill('QUEUED', 3), {{ label: 'QUEUED #3', tone: 'active' }});
assert.deepEqual(mapJobStatusPill('RENDERING'), {{ label: 'RENDERING', tone: 'active' }});
assert.deepEqual(mapJobStatusPill('COMPLETED'), {{ label: 'COMPLETED', tone: 'done' }});
assert.deepEqual(mapJobStatusPill('FAILED'), {{ label: 'FAILED', tone: 'failed' }});

assert.equal(validateAvatarFile({{ name: 'ok.png', type: 'image/png', size: 1024 }}).ok, true);
assert.equal(validateAvatarFile({{ name: 'bad.svg', type: 'image/svg+xml', size: 120 }}).ok, false);
assert.equal(validateAvatarFile({{ name: 'bad.html', type: 'text/html', size: 120 }}).ok, false);
assert.equal(validateAvatarFile({{ name: 'empty.png', type: 'image/png', size: 0 }}).ok, false);
assert.equal(validateAvatarFile({{ name: 'huge.webp', type: 'image/webp', size: 6 * 1024 * 1024 }}).ok, false);

console.log('PART3_NODE_ESM_OK');
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            capture_output=True,
            text=True,
            timeout=20.0,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            msg=f"Part 3 Node ESM contract tests failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )
        self.assertIn("PART3_NODE_ESM_OK", proc.stdout)


def _launch_playwright_chromium(pw: Any) -> Any:
    try:
        return pw.chromium.launch(headless=True)
    except Exception:
        cache_root = Path.home() / "Library" / "Caches" / "ms-playwright"
        if cache_root.is_dir():
            candidates = sorted(
                cache_root.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"),
                reverse=True,
            )
            for cand in candidates:
                if cand.is_file() and os.access(cand, os.X_OK):
                    return pw.chromium.launch(headless=True, executable_path=str(cand))
        raise


class TestFS039Part3LivePlaywrightE2E(unittest.TestCase):
    """Live Headless Chromium Mobile E2E against real loopback WebApiHTTPServer + static web/ + mock GCS."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs039_p3_e2e_"))
        cls.mp4_path = cls.tmp_root / "sample_clip.mp4"
        _create_tiny_mp4(cls.mp4_path)
        cls.mp4_bytes = cls.mp4_path.read_bytes()
        cls.poster_bytes = _make_poster_jpg()

        cls.pw = sync_playwright().start()
        cls.browser = _launch_playwright_chromium(cls.pw)

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.browser.close()
        finally:
            cls.pw.stop()
            shutil.rmtree(cls.tmp_root, ignore_errors=True)

    def setUp(self) -> None:
        self.case_dir = Path(tempfile.mkdtemp(prefix="case_", dir=str(self.tmp_root)))
        self.gcs_fix = _FaultInjectableGCSFixture("platodoom-films")
        self.addCleanup(self.gcs_fix.close)

        self.google_client_id = "test-fs039-client.apps.googleusercontent.com"
        self.rsa_priv, self.rsa_jwk = _make_rsa_keypair("fs039-p3-kid-1")
        self.jwks_server = _LocalJWKSServer([self.rsa_jwk])
        self.addCleanup(self.jwks_server.close)

        self.web_server = _StaticWebAndMockGCSServer(WEB_DIR, self.mp4_bytes, self.poster_bytes)
        self.addCleanup(self.web_server.close)

        self.env = {
            "PLATODOOM_CONFIG_DIR": str(self.case_dir / "home"),
            "PLATODOOM_GCS_BUCKET": "platodoom-films",
            "PLATODOOM_GCS_ACCESS_TOKEN": "test-gcs-token",
            "PLATODOOM_GCS_API_BASE": f"{self.gcs_fix.base_url}/storage/v1",
            "PLATODOOM_GCS_UPLOAD_API_BASE": f"{self.gcs_fix.base_url}/upload/storage/v1",
            "PLATODOOM_GEMINI_API_KEY": "AIzaSyTestFakeKeyForFs039Part30000000",
            "PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR": "1",
            "PLATODOOM_GOOGLE_CLIENT_ID": self.google_client_id,
            "PLATODOOM_GOOGLE_JWKS_URL": self.jwks_server.url,
        }
        self.gcs = self.gcs_fix.make_store(env=self.env)
        seed_starter_gcs_assets(self.gcs, ensure_public_read=True)
        self.ch_store = ChannelGCSStore(gcs_store=self.gcs, env=self.env)
        self.ch_store.read_or_init_channel_manifest("knightcore", env=self.env)

        self.api_svc, self.api_httpd, self.api_base_url = self._start_api_server()
        self.api_running = True

        self.web_server.set_entries(self._default_catalog_entries())

    def _start_api_server(self) -> Tuple[WebApiService, WebApiHTTPServer, str]:
        db_path = Path(self.env["PLATODOOM_CONFIG_DIR"]) / "social_auth.db"
        quota_cfg = AuthQuotaConfig(
            anon_render_limit=1,
            anon_render_window_sec=86400,
            anon_ortho_limit=5,
            native_register_limit=10,
            login_fail_limit=10,
            google_auth_limit=20,
            user_render_limit=10,
            user_max_active_jobs=2,
            profile_update_limit=20,
        )
        auth_store = SocialAuthStore(
            db_path=db_path,
            google_client_id=self.google_client_id,
            quota_config=quota_cfg,
            scrypt_n=16384,
            jwks_url=self.jwks_server.url,
            env=self.env,
        )
        svc = WebApiService(
            gcs_store=self.gcs,
            channel_store=self.ch_store,
            auth_store=auth_store,
            config={
                "bucket": "platodoom-films",
                "allowed_origins": ["https://world.platodoom.com", "https://*.github.io"],
                "google_client_id": self.google_client_id,
            },
            env=self.env,
            ortho_generator_fn=lambda prompt, refs, view: _make_valid_ortho_png(),
            genai_client_fn=_fake_gemini_scene_or_swap,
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

        def _cleanup_api() -> None:
            if self.api_running:
                self.api_running = False
                httpd.shutdown()
                httpd.server_close()

        self.addCleanup(_cleanup_api)
        return svc, httpd, f"http://127.0.0.1:{httpd.server_address[1]}"

    def _stop_api_server(self) -> None:
        if self.api_running:
            self.api_running = False
            self.api_httpd.shutdown()
            self.api_httpd.server_close()

    def _default_catalog_entries(self) -> List[Dict[str, Any]]:
        base = self.web_server.base_url
        return [
            {
                "video_id": "vid_verified_1",
                "channel_id": "knightcore",
                "channel_title": "KNIGHTCORE",
                "video_kind": "scene",
                "aspect_ratio": "9:16",
                "width": 360,
                "height": 640,
                "creator": "TestCreator",
                "creator_user_id": "usr_seed_verified",
                "creator_handle": "testcreator",
                "title": "Moonlit Bastion",
                "description": "Verified creator clip #1",
                "created_at": "2026-12-26T22:05:00Z",
                "public_web_video_url": f"{base}/mock-gcs/vid_verified_1.mp4",
                "public_poster_url": f"{base}/mock-gcs/vid_verified_1.jpg",
            },
            {
                "video_id": "vid_verified_2",
                "channel_id": "knightcore",
                "channel_title": "KNIGHTCORE",
                "video_kind": "scene",
                "aspect_ratio": "9:16",
                "width": 360,
                "height": 640,
                "creator": "TestCreator",
                "creator_user_id": "usr_seed_verified",
                "creator_handle": "testcreator",
                "title": "Iron Torchlight",
                "description": "Verified creator clip #2",
                "created_at": "2026-12-26T21:05:00Z",
                "public_web_video_url": f"{base}/mock-gcs/vid_verified_2.mp4",
                "public_poster_url": f"{base}/mock-gcs/vid_verified_2.jpg",
            },
            {
                "video_id": "vid_legacy_studio",
                "channel_id": "knightcore",
                "channel_title": "KNIGHTCORE",
                "video_kind": "scene",
                "aspect_ratio": "9:16",
                "width": 360,
                "height": 640,
                "creator": "OldStudioCredit",
                "creator_user_id": "",
                "creator_handle": "",
                "title": "Legacy Vault Tape",
                "description": "Unverified studio credit must stay non-clickable",
                "created_at": "2026-12-26T20:05:00Z",
                "public_web_video_url": f"{base}/mock-gcs/vid_legacy.mp4",
                "public_poster_url": f"{base}/mock-gcs/vid_legacy.jpg",
            },
            {
                "video_id": "vid_anonymous_1",
                "channel_id": "knightcore",
                "channel_title": "KNIGHTCORE",
                "video_kind": "scene",
                "aspect_ratio": "9:16",
                "width": 360,
                "height": 640,
                "creator": "",
                "creator_user_id": "",
                "creator_handle": "",
                "title": "Anonymous Wanderer",
                "description": "Guest clip must stay non-clickable",
                "created_at": "2026-12-26T19:05:00Z",
                "public_web_video_url": f"{base}/mock-gcs/vid_anon.mp4",
                "public_poster_url": f"{base}/mock-gcs/vid_anon.jpg",
            },
        ]

    def _app_url(self, extra_params: Optional[Mapping[str, str]] = None, include_google: bool = False) -> str:
        qs: Dict[str, str] = {
            "api": self.api_base_url,
            "catalogUrl": self.web_server.catalog_url,
        }
        if include_google:
            qs["googleClientId"] = self.google_client_id
        if extra_params:
            qs.update(extra_params)
        return f"{self.web_server.base_url}/?{urllib.parse.urlencode(qs)}"

    def _new_mobile_page(self, width: int = 390, height: int = 844):
        context = self.browser.new_context(viewport={"width": width, "height": height})
        self.addCleanup(context.close)
        page = context.new_page()
        page_errors: List[str] = []
        console_errors: List[str] = []
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        return context, page, page_errors, console_errors

    def test_03_live_mobile_4tab_dock_geometry_across_viewports(self) -> None:
        for width, height in ((320, 667), (375, 667), (390, 844), (430, 932)):
            with self.subTest(viewport=f"{width}x{height}"):
                _, page, page_errors, console_errors = self._new_mobile_page(width, height)
                page.goto(self._app_url(), wait_until="domcontentloaded")
                page.wait_for_selector("#dock-btn-profile", state="visible", timeout=10000)
                page.wait_for_function(
                    "() => document.getElementById('splash-overlay')?.classList.contains('is-hidden')",
                    timeout=10000,
                )

                metrics = page.evaluate(
                    """() => {
                        const ids = ['dock-btn-feed', 'dock-btn-create', 'dock-btn-channels', 'dock-btn-profile'];
                        const dock = document.querySelector('.hw-dock');
                        const btns = ids.map((id) => {
                            const el = document.getElementById(id);
                            const r = el.getBoundingClientRect();
                            return {
                                id,
                                x: r.x,
                                y: r.y,
                                width: r.width,
                                height: r.height,
                                right: r.right,
                                scrollWidth: el.scrollWidth,
                                clientWidth: el.clientWidth,
                                text: el.textContent.trim(),
                            };
                        });
                        return {
                            innerWidth: window.innerWidth,
                            docScrollWidth: document.documentElement.scrollWidth,
                            dockScrollWidth: dock.scrollWidth,
                            dockClientWidth: dock.clientWidth,
                            btns,
                        };
                    }"""
                )

                self.assertLessEqual(metrics["docScrollWidth"], metrics["innerWidth"])
                self.assertLessEqual(metrics["dockScrollWidth"], metrics["dockClientWidth"] + 1)

                btns = metrics["btns"]
                self.assertEqual(len(btns), 4)
                y_positions = [b["y"] for b in btns]
                self.assertLessEqual(max(y_positions) - min(y_positions), 6.0, msg=f"Buttons wrapped at {width}px: {btns}")

                for idx, b in enumerate(btns):
                    self.assertGreaterEqual(b["height"], 37.0, msg=f"Height < 37px on {b}")
                    self.assertLessEqual(b["scrollWidth"], b["clientWidth"] + 1, msg=f"Clipped text on {b}")
                    self.assertLessEqual(b["right"], metrics["innerWidth"] + 0.5, msg=f"Overflow on {b}")
                    if idx > 0:
                        self.assertGreater(b["x"], btns[idx - 1]["right"] - 0.5, msg=f"Overlap between buttons: {btns}")

                self.assertEqual(page_errors, [])
                self.assertEqual(console_errors, [])

    def test_04_live_native_signup_edit_xss_avatar_jobs_logout_login(self) -> None:
        context, page, page_errors, console_errors = self._new_mobile_page(390, 844)
        page.goto(self._app_url({"tab": "profile"}), wait_until="domcontentloaded")
        page.wait_for_selector("#profile-auth-deck", state="visible", timeout=10000)

        # Verify Privacy Policy modal opens and closes cleanly
        page.click('[data-action="open-privacy-modal"]')
        page.wait_for_selector("#profile-privacy-modal", state="visible")
        page.click('[data-action="close-privacy-modal"]')
        self.assertEqual(page.locator("#profile-privacy-modal").count(), 0)

        # Native Sign Up (@TestCreator)
        page.click("#auth-mode-signup")
        page.fill("#auth-signup-username", "TestCreator")
        page.fill("#auth-signup-display-name", "Test Creator")
        page.fill("#auth-signup-password", "StrongPass99!")
        page.fill("#auth-signup-confirm", "StrongPass99!")
        page.click("#btn-auth-signup")

        page.wait_for_selector("#profile-dashboard", state="visible", timeout=10000)
        self.assertIn("@TestCreator", page.text_content("#profile-handle-label"))
        self.assertTrue(
            page.evaluate("() => document.getElementById('dock-btn-profile').classList.contains('is-authenticated')")
        )

        # Verify real HttpOnly cookie was set by WebApiHTTPServer (Path=/api/web/) and zero tokens in localStorage
        cookies = context.cookies(f"{self.api_base_url}/api/web/auth/me")
        pd_cookies = [c for c in cookies if c["name"] == "pd_session"]
        self.assertEqual(len(pd_cookies), 1)
        self.assertTrue(pd_cookies[0]["httpOnly"])
        self.assertEqual(pd_cookies[0]["path"], "/api/web/")
        self.assertEqual(page.evaluate("() => window.localStorage.length"), 0)

        # Edit Display Name & Bio with XSS payload -> must escape literally and never execute
        xss_bio = 'Hi <img src=x onerror="window.__xssRan=1"><script>window.__xssRan=2</script> knight!'
        page.click("#btn-profile-edit-toggle")
        page.wait_for_selector("#profile-edit-panel", state="visible")
        page.fill("#profile-edit-display-name", "Sir <b>Plato</b>")
        page.fill("#profile-edit-bio", xss_bio)
        page.click("#btn-profile-save")

        page.wait_for_selector("#profile-edit-alert.is-success", state="visible", timeout=10000)
        self.assertEqual(page.text_content("#profile-display-name"), "Sir <b>Plato</b>")
        self.assertEqual(page.text_content("#profile-bio-text"), xss_bio)
        self.assertIsNone(page.evaluate("() => window.__xssRan"))
        self.assertEqual(page.locator("#profile-bio-text img, #profile-bio-text script").count(), 0)

        # Reject SVG avatar upload cleanly
        svg_path = self.case_dir / "evil.svg"
        svg_path.write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', encoding="utf-8")
        page.set_input_files("#profile-avatar-input", str(svg_path))
        page.wait_for_selector("#profile-edit-alert.is-error", state="visible", timeout=10000)
        self.assertIn("PNG, JPEG, or WebP", page.text_content("#profile-edit-alert"))

        # Upload valid PNG avatar -> WebP served from /api/web/avatars/... and rendered in #profile-avatar-img
        png_path = self.case_dir / "avatar.png"
        png_path.write_bytes(_make_tiny_valid_png(128, 128))
        page.set_input_files("#profile-avatar-input", str(png_path))
        page.wait_for_selector("#profile-avatar-img", state="visible", timeout=10000)
        avatar_src = page.get_attribute("#profile-avatar-img", "src") or ""
        self.assertTrue(avatar_src.startswith(f"{self.api_base_url}/api/web/avatars/av_"), msg=avatar_src)
        self.assertTrue(avatar_src.endswith(".webp"), msg=avatar_src)
        img_loaded = page.evaluate(
            "() => { const img = document.getElementById('profile-avatar-img'); return img && img.complete && img.naturalWidth > 0; }"
        )
        self.assertTrue(img_loaded)

        # Seed a real user job via SocialAuthStore to confirm Active Renders strip renders status pills live
        user_rec = self.api_svc.auth_store.get_public_user("testcreator")
        self.assertIsNotNone(user_rec)
        res_slot = self.api_svc.auth_store.reserve_render_quota(
            user_id=user_rec["user_id"],
            ip_key="127.0.0.1",
            job_kind="episodes",
            channel_id="knightcore",
            title="Live Active Knight Render",
            creator_handle="testcreator",
        )
        self.api_svc.auth_store.finalize_reserved_job(
            res_slot,
            batch_job_id="batch_e2e_active_001",
            episode_id="ep_e2e_001",
            gcs_output_prefix="channels/knightcore/episodes/ep_e2e_001/",
            status="QUEUED",
            user_id=user_rec["user_id"],
            creator_handle="testcreator",
            ip_key="127.0.0.1",
            job_kind="episodes",
            channel_id="knightcore",
            title="Live Active Knight Render",
        )
        # Switch away and back to PROFILE so loadJobs runs immediately
        page.click("#dock-btn-channels")
        page.click("#dock-btn-profile")
        page.wait_for_selector('[data-job-id="batch_e2e_active_001"]', state="visible", timeout=10000)
        self.assertIn("Live Active Knight Render", page.text_content("#profile-jobs-list"))
        self.assertIn("QUEUED", page.text_content("#profile-jobs-list"))

        # Sign Out -> back to Auth Deck, dock LED cleared
        page.click("#btn-profile-logout")
        page.wait_for_selector("#profile-auth-deck", state="visible", timeout=10000)
        self.assertFalse(
            page.evaluate("() => document.getElementById('dock-btn-profile').classList.contains('is-authenticated')")
        )

        # Log back in with native credentials
        page.fill("#auth-login-username", "testcreator")
        page.fill("#auth-login-password", "StrongPass99!")
        page.click("#btn-auth-login")
        page.wait_for_selector("#profile-dashboard", state="visible", timeout=10000)
        self.assertEqual(page.text_content("#profile-display-name"), "Sir <b>Plato</b>")

        self.assertEqual(page_errors, [])
        self.assertEqual(console_errors, [])

    def test_05_live_google_gis_one_step_onboarding_and_link_password(self) -> None:
        _, page, page_errors, console_errors = self._new_mobile_page(390, 844)
        id_token = _sign_google_id_token(
            self.rsa_priv,
            kid="fs039-p3-kid-1",
            aud=self.google_client_id,
            sub="google-sub-fs039-p3-001",
            email="knight.google@example.com",
            name="Google Knight",
        )

        # Inject lightweight window.google.accounts.id mock before page scripts boot
        page.add_init_script(
            f"""
            window.__testGisToken = {json.dumps(id_token)};
            window.google = {{
              accounts: {{
                id: {{
                  _cb: null,
                  initialize(cfg) {{
                    this._cb = cfg.callback;
                  }},
                  renderButton(container) {{
                    const btn = document.createElement('button');
                    btn.type = 'button';
                    btn.id = 'mock-gis-continue-btn';
                    btn.textContent = 'Continue with Google';
                    btn.addEventListener('click', () => {{
                      if (this._cb) this._cb({{ credential: window.__testGisToken }});
                    }});
                    container.appendChild(btn);
                  }},
                }},
              }},
            }};
            """
        )

        page.goto(self._app_url({"tab": "profile"}, include_google=True), wait_until="domcontentloaded")
        page.wait_for_selector("#mock-gis-continue-btn", state="visible", timeout=10000)

        # Click Google button -> backend verifies real RS256 signature against loopback JWKS -> needs_username
        page.click("#mock-gis-continue-btn")
        page.wait_for_selector("#google-onboarding-form", state="visible", timeout=10000)
        suggested = page.input_value("#google-onboarding-username")
        self.assertTrue(len(suggested) >= 3)

        # Confirm handle in 1 step -> POST /api/web/auth/google/complete -> signed-in dashboard
        page.fill("#google-onboarding-username", "GoogleKnight_99")
        page.click("#btn-google-complete")
        page.wait_for_selector("#profile-dashboard", state="visible", timeout=10000)
        self.assertIn("@GoogleKnight_99", page.text_content("#profile-handle-label"))

        # Add Password via Account Security panel
        page.click("#btn-profile-edit-toggle")
        page.wait_for_selector("#profile-link-password-form", state="visible", timeout=10000)
        page.fill("#profile-link-password-input", "LinkedSecret88!")
        page.fill("#profile-link-password-confirm", "LinkedSecret88!")
        page.click("#btn-profile-link-password")
        page.wait_for_selector("#profile-edit-alert.is-success", state="visible", timeout=10000)
        # Once password is linked, Add Password form disappears and both providers show
        self.assertEqual(page.locator("#profile-link-password-form").count(), 0)
        self.assertIn("PASSWORD", page.text_content("#profile-edit-panel"))
        self.assertIn("GOOGLE", page.text_content("#profile-edit-panel"))

        self.assertEqual(page_errors, [])
        self.assertEqual(console_errors, [])

    def test_06_live_create_guest_quota_429_and_draft_preservation(self) -> None:
        _, page, page_errors, console_errors = self._new_mobile_page(390, 844)

        # Pre-consume the guest's 1 free render on loopback IP so submitting triggers real 429 ANONYMOUS_QUOTA_EXCEEDED
        self.api_svc.auth_store.reserve_render_quota(
            user_id=None,
            ip_key="127.0.0.1",
            job_kind="episodes",
            channel_id="knightcore",
            title="Prior Guest Render",
            creator_handle="",
        )

        page.goto(self._app_url({"tab": "create"}), wait_until="domcontentloaded")
        page.wait_for_selector("#create-account-banner", state="visible", timeout=10000)

        # Manual free-text #create-creator-input MUST NOT exist; banner reflects guest 0/1 depleted state
        self.assertEqual(page.locator("#create-creator-input").count(), 0)
        banner_txt = page.text_content("#create-account-banner") or ""
        self.assertIn("GUEST", banner_txt)
        self.assertIn("0/1", banner_txt)
        self.assertIn("ANONYMOUS", page.text_content("#create-attribution-badge") or "")

        # Wait for shared library people tiles to load, select 1 visual ref, fill draft fields
        page.wait_for_selector('[data-action="pick-visual"]', state="visible", timeout=10000)
        page.locator('[data-action="pick-visual"]').first.click()
        page.fill("#create-title-input", "Preserved Draft Title")
        page.fill("#create-description-input", "My carefully crafted scene description")
        page.fill("#create-prompt-input", "Armored knight rides across moonlit marble ruins")

        # Submit -> hits real backend 429 ANONYMOUS_QUOTA_EXCEEDED -> shows CTA & preserves draft
        page.click("#btn-submit-queue")
        page.wait_for_selector("#create-inline-alert", state="visible", timeout=10000)
        self.assertIn("SIGN UP / CONTINUE WITH GOOGLE", page.text_content("#create-inline-alert") or "")

        # Tap CTA -> jumps to PROFILE -> Sign Up as @DraftHero
        page.click('#create-inline-alert [data-action="open-auth"]')
        page.wait_for_selector("#profile-auth-deck", state="visible", timeout=10000)
        page.click("#auth-mode-signup")
        page.fill("#auth-signup-username", "DraftHero")
        page.fill("#auth-signup-password", "DraftPass123!")
        page.fill("#auth-signup-confirm", "DraftPass123!")
        page.click("#btn-auth-signup")
        page.wait_for_selector("#profile-dashboard", state="visible", timeout=10000)

        # Return to + CREATE -> banner updates live to @DraftHero (10/10) AND 100% of draft is preserved!
        page.click("#dock-btn-create")
        page.wait_for_selector("#create-account-banner.is-authenticated", state="visible", timeout=10000)
        auth_banner = page.text_content("#create-account-banner") or ""
        self.assertIn("POSTING AS @DraftHero", auth_banner)
        self.assertIn("10/10", auth_banner)
        self.assertEqual(page.input_value("#create-title-input"), "Preserved Draft Title")
        self.assertEqual(page.input_value("#create-description-input"), "My carefully crafted scene description")
        self.assertEqual(page.input_value("#create-prompt-input"), "Armored knight rides across moonlit marble ruins")
        self.assertGreaterEqual(page.locator(".selected-chip").count(), 1)

        # Now submit succeeds cleanly with authoritative @DraftHero attribution!
        page.click("#btn-submit-queue")
        page.wait_for_selector(".queue-telemetry-card", state="visible", timeout=15000)

        self.assertEqual(page_errors, [])
        # Only expected Chromium network log is the intentionally provoked 429 from guest quota test
        non_429_errors = [m for m in console_errors if "status of 429" not in m]
        self.assertEqual(non_429_errors, [])

    def test_07_live_clickable_handle_public_profile_reel_decoder_cap_and_offline_gcs_fallback(self) -> None:
        # Seed verified user @TestCreator in real SQLite DB with bio
        _, reg_user = self.api_svc.auth_store.register_native(
            username="TestCreator",
            password="CreatorPass99!",
            display_name="Lord Plato",
            ip_key="10.0.0.1",
        )
        self.api_svc.auth_store.update_profile(
            user_id=reg_user["user_id"],
            display_name="Lord Plato",
            bio="Directing nocturnal knightcore reels.",
        )

        _, page, page_errors, console_errors = self._new_mobile_page(390, 844)

        # 1. Verify legacy unverified & anonymous clips render strictly non-clickable <span>
        page.goto(self._app_url({"v": "vid_legacy_studio"}), wait_until="domcontentloaded")
        page.wait_for_selector('.feed-slide[data-video-id="vid_legacy_studio"]', state="visible", timeout=10000)
        legacy_slide = page.locator('.feed-slide[data-video-id="vid_legacy_studio"]')
        self.assertEqual(legacy_slide.locator('[data-action="open-profile"]').count(), 0)
        self.assertIn("@OldStudioCredit", legacy_slide.locator(".lcd-creator-line").text_content() or "")

        page.goto(self._app_url({"v": "vid_anonymous_1"}), wait_until="domcontentloaded")
        page.wait_for_selector('.feed-slide[data-video-id="vid_anonymous_1"]', state="visible", timeout=10000)
        anon_slide = page.locator('.feed-slide[data-video-id="vid_anonymous_1"]')
        self.assertEqual(anon_slide.locator('[data-action="open-profile"]').count(), 0)
        self.assertIn("Anonymous", anon_slide.locator(".lcd-creator-line").text_content() or "")

        # 2. Verify clickable verified @TestCreator handle on feed slide -> opens ?u=testcreator
        page.goto(self._app_url({"v": "vid_verified_1"}), wait_until="domcontentloaded")
        page.wait_for_selector(
            '.feed-slide[data-video-id="vid_verified_1"] [data-action="open-profile"]',
            state="visible",
            timeout=10000,
        )
        page.click('.feed-slide[data-video-id="vid_verified_1"] [data-action="open-profile"]')

        page.wait_for_selector("#public-profile-view", state="visible", timeout=10000)
        page.wait_for_function(
            "() => (document.getElementById('profile-display-name')?.textContent || '').includes('Lord Plato')",
            timeout=10000,
        )
        # URL updated cleanly to ?u=testcreator while preserving api & catalogUrl overrides
        cur_url = urllib.parse.urlsplit(page.url)
        cur_qs = urllib.parse.parse_qs(cur_url.query)
        self.assertEqual(cur_qs.get("u"), ["testcreator"])
        self.assertEqual(cur_qs.get("api"), [self.api_base_url])
        self.assertEqual(cur_qs.get("catalogUrl"), [self.web_server.catalog_url])
        self.assertIn("Directing nocturnal knightcore reels.", page.text_content("#profile-bio-text") or "")
        self.assertEqual(page.locator('#profile-videos-grid [data-action="play-profile-video"]').count(), 2)

        # 3. Tap video tile -> opens #profile-feed-panel & enforces <= 3 global <video> decoders
        page.locator('#profile-videos-grid [data-action="play-profile-video"]').first.click()
        page.wait_for_selector("#profile-feed-panel", state="visible", timeout=10000)
        total_videos = page.evaluate("() => document.querySelectorAll('video').length")
        self.assertGreaterEqual(total_videos, 1)
        self.assertLessEqual(total_videos, 3)

        # Tap BACK TO PROFILE -> closes reel & destroys profilePlayer decoders cleanly
        page.click("#btn-back-profile")
        page.wait_for_selector("#profile-main-panel", state="visible", timeout=10000)
        self.assertEqual(page.locator("#profile-feed-stage video").count(), 0)

        # 4. Nonexistent handle when API is online & 0 GCS videos -> clean Not Found card
        page.goto(self._app_url({"u": "nonexistent_ghost_999"}), wait_until="domcontentloaded")
        page.wait_for_selector("#public-profile-not-found", state="visible", timeout=10000)
        self.assertIn("@nonexistent_ghost_999", page.text_content("#public-profile-not-found") or "")

        self.assertEqual(page_errors, [])
        # Only expected Chromium network log is the intentionally provoked 404 for nonexistent_ghost_999
        non_404_errors = [m for m in console_errors if "status of 404" not in m]
        self.assertEqual(non_404_errors, [])

        # 5. OFFLINE RESILIENCE PROOF: stop API server & reload ?u=testcreator!
        self._stop_api_server()
        _, offline_page, offline_page_errors, offline_console_errors = self._new_mobile_page(390, 844)
        offline_page.goto(self._app_url({"u": "testcreator"}), wait_until="domcontentloaded")
        offline_page.wait_for_selector("#public-profile-offline-badge", state="visible", timeout=10000)
        self.assertIn("OFFLINE", offline_page.text_content("#public-profile-offline-badge") or "")
        # Full playable GCS video grid renders directly from catalog.json with ZERO API dependency!
        self.assertEqual(offline_page.locator('#profile-videos-grid [data-action="play-profile-video"]').count(), 2)
        offline_page.locator('#profile-videos-grid [data-action="play-profile-video"]').first.click()
        offline_page.wait_for_selector("#profile-feed-panel video", state="attached", timeout=10000)
        self.assertLessEqual(offline_page.evaluate("() => document.querySelectorAll('video').length"), 3)
        self.assertEqual(offline_page_errors, [])
        non_net_offline_errors = [m for m in offline_console_errors if "ERR_CONNECTION_REFUSED" not in m]
        self.assertEqual(non_net_offline_errors, [])


if __name__ == "__main__":
    unittest.main()
