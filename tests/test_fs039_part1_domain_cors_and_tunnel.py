"""
FS-039 Part 1 Runtime, Credentialed Strict HTTPS CORS, Authoritative CF-Connecting-IP,
PLATODOOM WORLD Branding, Node ESM, GitHub Actions Zero-Secret Audit & Named Cloudflare
Tunnel Verification Suite.

Executes against real loopback TCP sockets (`WebApiHTTPServer`), real Node.js ESM imports
(`web/config.js`, `web/js/api-client.js`), real Python scripts extracted verbatim from
`.github/workflows/deploy-web.yml`, real `plistlib` / `yaml` parsers, and live CLI processes.
"""

from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple
import unittest
import urllib.parse

import yaml

import server as server_pkg
import server.app as server_app
from platodoom.web_api import (
    ALLOWED_CORS_HEADERS,
    ALLOWED_CORS_METHODS,
    DEFAULT_ALLOWED_CORS_ORIGINS,
    DEFAULT_API_PUBLIC_HOSTNAME,
    DEFAULT_PRODUCTION_WEB_ORIGIN,
    WebApiHTTPHandler,
    WebApiHTTPServer,
    WebApiService,
    WebApiValidationError,
    extract_client_ip,
    is_loopback_host,
    is_origin_allowed,
    normalize_ip_key,
    resolve_client_ip_key,
    resolve_web_api_config,
)
from server.cloudflare_tunnel import (
    DEFAULT_NAMED_TUNNEL_NAME,
    DEFAULT_TUNNEL_HOSTNAME,
    build_cloudflared_command,
    build_cloudflared_ingress_config,
    build_launchd_plists,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _StubGCSStore:
    """Minimal read-only GCS stub for health probes without live GCP network calls."""

    def __init__(self, bucket: str = "platodoom-films") -> None:
        self.bucket = bucket
        self.configured = True

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        return {"name": object_path, "generation": "1"}


def _raw_http_request(
    host: str,
    port: int,
    method: str,
    path: str,
    *,
    headers: Optional[List[Tuple[str, str]]] = None,
    body: Optional[bytes] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    """
    Sends an exact wire-level HTTP/1.1 request supporting duplicate headers and empty header
    values (e.g., empty `Origin:` or duplicate `CF-Connecting-IP:` smuggling tests).
    """
    conn = http.client.HTTPConnection(host, port, timeout=10.0)
    try:
        conn.putrequest(method, path)
        hdr_list = list(headers or [])
        has_cl = any(k.lower() == "content-length" for k, _ in hdr_list)
        if body is not None and not has_cl:
            hdr_list.append(("Content-Length", str(len(body))))
        for hk, hv in hdr_list:
            conn.putheader(hk, hv)
        conn.endheaders(body)
        resp = conn.getresponse()
        raw_body = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        return int(resp.status), resp_headers, raw_body
    finally:
        conn.close()


def _extract_workflow_step_python(workflow_path: Path, step_name: str) -> str:
    doc = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    steps = doc["jobs"]["build-and-deploy"]["steps"]
    for step in steps:
        if step.get("name") == step_name:
            run_script = str(step.get("run") or "")
            m = re.search(r"python3\s+-\s+<<'PY'\n(.*?)\nPY\s*$", run_script, re.DOTALL)
            if not m:
                raise AssertionError(f"Could not extract python3 heredoc from workflow step '{step_name}'")
            return m.group(1)
    raise AssertionError(f"Workflow step '{step_name}' not found in {workflow_path}")


class FS039Part1DomainCorsAndTunnelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp_root = Path(tempfile.mkdtemp(prefix="platodoom_fs039_part1_"))
        cls.env = {
            "PLATODOOM_CONFIG_DIR": str(cls.tmp_root / "home"),
            "PLATODOOM_GCS_BUCKET": "platodoom-films",
            "PLATODOOM_GEMINI_API_KEY": "AIzaSyTestFakeKeyForFs039Part100000000",
        }
        cls.service = WebApiService(
            gcs_store=_StubGCSStore("platodoom-films"),
            config={"bucket": "platodoom-films", "gcs_public_host": "https://storage.googleapis.com"},
            env=cls.env,
        )
        # Intentionally omit `allowed_origins` to verify Part 1 production defaults live!
        cls.httpd = WebApiHTTPServer(("127.0.0.1", 0), cls.service, quiet=True)
        cls.port = int(cls.httpd.server_address[1])
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(str(cls.tmp_root), ignore_errors=True)

    def test_01_live_loopback_credentialed_strict_https_cors(self) -> None:
        """Verifies live loopback WebApiHTTPServer credentialed CORS, SkateAlley isolation, and 403 rejections."""
        # 1. Production PLATODOOM WORLD origin: OPTIONS preflight -> 204 + exact ACAO + ACAC: true
        status, hdrs, body = _raw_http_request(
            "127.0.0.1",
            self.port,
            "OPTIONS",
            "/api/web/health",
            headers=[
                ("Origin", "https://world.platodoom.com"),
                ("Access-Control-Request-Method", "POST"),
                ("Access-Control-Request-Headers", "Content-Type, X-Platodoom-Request"),
            ],
        )
        self.assertEqual(status, 204)
        self.assertEqual(body, b"")
        self.assertEqual(hdrs.get("access-control-allow-origin"), "https://world.platodoom.com")
        self.assertEqual(hdrs.get("access-control-allow-credentials"), "true")
        self.assertEqual(hdrs.get("vary"), "Origin")
        self.assertEqual(hdrs.get("access-control-allow-methods"), ALLOWED_CORS_METHODS)
        self.assertIn("PATCH", hdrs.get("access-control-allow-methods", ""))
        self.assertIn("DELETE", hdrs.get("access-control-allow-methods", ""))
        self.assertEqual(hdrs.get("access-control-allow-headers"), ALLOWED_CORS_HEADERS)
        self.assertIn("X-Platodoom-Request", hdrs.get("access-control-allow-headers", ""))
        self.assertEqual(hdrs.get("access-control-max-age"), "3600")

        # 2. Production PLATODOOM WORLD origin: GET /api/web/health -> 200 + truthful Part 1 auth flags
        g_status, g_hdrs, g_body = _raw_http_request(
            "127.0.0.1",
            self.port,
            "GET",
            "/api/web/health",
            headers=[("Origin", "https://world.platodoom.com")],
        )
        self.assertEqual(g_status, 200)
        self.assertEqual(g_hdrs.get("access-control-allow-origin"), "https://world.platodoom.com")
        self.assertEqual(g_hdrs.get("access-control-allow-credentials"), "true")
        self.assertEqual(g_hdrs.get("vary"), "Origin")
        health = json.loads(g_body.decode("utf-8"))
        self.assertTrue(health["ok"])
        self.assertIs(health["auth_enabled"], True)
        self.assertIs(health["google_auth_enabled"], False)
        self.assertEqual(health["anon_render_limit"], 1)
        self.assertEqual(health["anon_render_window_sec"], 86400)
        for required_key in (
            "status",
            "bucket",
            "gcs_public_host",
            "gcs_configured",
            "gcs_reachable",
            "gemini_configured",
            "ffprobe_available",
            "max_swap_video_sec",
            "max_image_upload_bytes",
            "max_video_upload_bytes",
            "timestamp",
        ):
            self.assertIn(required_key, health)

        # 3. Legacy GitHub Pages & localhost dev origins allowed with ACAC: true
        for ok_origin in (
            "https://luisp1028.github.io",
            "http://localhost:5173",
            "http://127.0.0.1:8080",
        ):
            for method, expected_status in (("OPTIONS", 204), ("GET", 200)):
                st, hd, _ = _raw_http_request(
                    "127.0.0.1",
                    self.port,
                    method,
                    "/api/web/health",
                    headers=[("Origin", ok_origin)],
                )
                self.assertEqual(st, expected_status, msg=f"{method} failed for {ok_origin}")
                self.assertEqual(hd.get("access-control-allow-origin"), ok_origin)
                self.assertEqual(hd.get("access-control-allow-credentials"), "true")
                self.assertEqual(hd.get("vary"), "Origin")

        # 4. Disallowed origins (non-localhost HTTP, evil, SkateAlley apex, lookalike, empty Origin:) -> 403 + ZERO ACAO/ACAC
        for bad_origin in (
            "http://world.platodoom.com",
            "https://evil.example.com",
            "https://platodoom.com",
            "https://world.platodoom.com.evil.com",
            "",
        ):
            for method in ("OPTIONS", "GET"):
                st, hd, raw = _raw_http_request(
                    "127.0.0.1",
                    self.port,
                    method,
                    "/api/web/health",
                    headers=[("Origin", bad_origin)],
                )
                self.assertEqual(st, 403, msg=f"Expected 403 for {method} Origin={bad_origin!r}")
                self.assertIsNone(hd.get("access-control-allow-origin"))
                self.assertIsNone(hd.get("access-control-allow-credentials"))
                self.assertEqual(hd.get("vary"), "Origin")
                payload = json.loads(raw.decode("utf-8"))
                self.assertEqual(payload["error"], "ORIGIN_NOT_ALLOWED")

    def test_02_cors_config_overrides_loopback_bind_guard_and_reexports(self) -> None:
        """Verifies fail-fast wildcard/HTTP rejection, explicit override semantics, loopback bind enforcement, and re-exports."""
        # Default config includes world.platodoom.com + https://*.github.io
        cfg_default = resolve_web_api_config(env={})
        self.assertEqual(cfg_default["allowed_origins"], [DEFAULT_PRODUCTION_WEB_ORIGIN, "https://*.github.io"])

        # PLATODOOM_PUBLIC_WEB_ORIGIN overrides default production origin cleanly
        cfg_stage = resolve_web_api_config(env={"PLATODOOM_PUBLIC_WEB_ORIGIN": "https://stage.platodoom.com"})
        self.assertEqual(cfg_stage["allowed_origins"], ["https://stage.platodoom.com", "https://*.github.io"])

        # PLATODOOM_WEB_API_CORS_ORIGINS explicit CSV override
        cfg_csv = resolve_web_api_config(env={"PLATODOOM_WEB_API_CORS_ORIGINS": "https://custom.platodoom.com/"})
        self.assertEqual(cfg_csv["allowed_origins"], ["https://custom.platodoom.com"])

        # Loopback dev wildcard port rule (used by FS-036 test) accepted cleanly
        cfg_dev = resolve_web_api_config(allowed_origins=["http://127.0.0.1:*"])
        self.assertEqual(cfg_dev["allowed_origins"], ["http://127.0.0.1:*"])

        # Explicit allowlist semantics in is_origin_allowed
        self.assertTrue(is_origin_allowed("https://luisp1028.github.io", ["https://*.github.io"]))
        self.assertFalse(is_origin_allowed("https://world.platodoom.com", ["https://*.github.io"]))
        self.assertTrue(is_origin_allowed("https://world.platodoom.com"))
        self.assertFalse(is_origin_allowed("https://platodoom.com"))
        self.assertFalse(is_origin_allowed("http://world.platodoom.com", ["http://world.platodoom.com"]))
        self.assertFalse(is_origin_allowed("https://evil.example.com", ["*"]))

        # Fail-fast on wildcard '*' and non-localhost http:// in resolve_web_api_config
        for bad_rule, expected_code in (
            ("*", "INVALID_CORS_ORIGIN"),
            ("http://world.platodoom.com", "INSECURE_CORS_ORIGIN"),
            ("https://world.platodoom.com/path", "INVALID_CORS_ORIGIN"),
            ("https://user@world.platodoom.com", "INVALID_CORS_ORIGIN"),
        ):
            with self.assertRaises(WebApiValidationError) as ctx:
                resolve_web_api_config(allowed_origins=[bad_rule])
            self.assertEqual(ctx.exception.code, expected_code, msg=f"Unexpected code for {bad_rule!r}")
            self.assertEqual(ctx.exception.status_code, 400)

        # Loopback host validator truth table
        for good_host in ("127.0.0.1", "127.0.0.2", "::1", "[::1]", "localhost", "LOCALHOST", "::ffff:127.0.0.1"):
            self.assertTrue(is_loopback_host(good_host), msg=f"Expected loopback True for {good_host!r}")
        for bad_host in ("0.0.0.0", "::", "", None, "192.168.1.50", "8.8.8.8", "api.platodoom.com", "[[::1]]"):
            self.assertFalse(is_loopback_host(bad_host), msg=f"Expected loopback False for {bad_host!r}")

        # Fail-fast on non-loopback bind host at config AND server layers
        for bad_bind in ("0.0.0.0", "::", "192.168.1.10"):
            with self.assertRaises(WebApiValidationError) as cfg_ctx:
                resolve_web_api_config(host=bad_bind)
            self.assertEqual(cfg_ctx.exception.code, "NON_LOOPBACK_BIND_HOST")

        with self.assertRaises(WebApiValidationError) as srv_ctx:
            WebApiHTTPServer(("0.0.0.0", 0), self.service, quiet=True)
        self.assertEqual(srv_ctx.exception.code, "NON_LOOPBACK_BIND_HOST")

        # Verify server/__init__.py & server/app.py re-export all new public symbols identically
        expected_symbols = (
            ("ALLOWED_CORS_HEADERS", ALLOWED_CORS_HEADERS),
            ("ALLOWED_CORS_METHODS", ALLOWED_CORS_METHODS),
            ("DEFAULT_ALLOWED_CORS_ORIGINS", DEFAULT_ALLOWED_CORS_ORIGINS),
            ("DEFAULT_API_PUBLIC_HOSTNAME", DEFAULT_API_PUBLIC_HOSTNAME),
            ("DEFAULT_PRODUCTION_WEB_ORIGIN", DEFAULT_PRODUCTION_WEB_ORIGIN),
            ("extract_client_ip", extract_client_ip),
            ("is_loopback_host", is_loopback_host),
            ("normalize_ip_key", normalize_ip_key),
            ("resolve_client_ip_key", resolve_client_ip_key),
        )
        for mod in (server_pkg, server_app):
            for sym_name, sym_val in expected_symbols:
                self.assertIn(sym_name, mod.__all__)
                self.assertIs(getattr(mod, sym_name), sym_val)

    def test_03_authoritative_cf_connecting_ip_anti_spoof_and_ipv6_slash64(self) -> None:
        """Verifies loopback-only CF-Connecting-IP trust, anti-spoof, XFF rejection, IPv6 /64 normalization, and live HTTP handler hooks."""
        # Loopback IPv4, IPv6, and IPv4-mapped IPv6 trust single valid CF-Connecting-IP (case-insensitive)
        self.assertEqual(extract_client_ip("127.0.0.1", {"CF-Connecting-IP": "203.0.113.42"}), "203.0.113.42")
        self.assertEqual(extract_client_ip("::1", {"cf-connecting-ip": "203.0.113.42"}), "203.0.113.42")
        self.assertEqual(extract_client_ip("::ffff:127.0.0.1", {"Cf-Connecting-Ip": "2001:0db8:abcd:0012:1111::1"}), "2001:db8:abcd:12:1111::1")

        # Non-loopback peer NEVER trusts CF-Connecting-IP (anti-spoof)
        self.assertEqual(extract_client_ip("198.51.100.99", {"CF-Connecting-IP": "203.0.113.42"}), "198.51.100.99")
        self.assertEqual(extract_client_ip("2001:db8::99", {"CF-Connecting-IP": "203.0.113.42"}), "2001:db8::99")

        # X-Forwarded-For is NEVER trusted even from loopback
        self.assertEqual(extract_client_ip("127.0.0.1", {"X-Forwarded-For": "203.0.113.42"}), "127.0.0.1")

        # Malformed, comma-chained, CIDR, zone-id, and duplicate CF-Connecting-IP headers fall back to peer IP
        for bad_hdr_val in (
            "not-an-ip",
            "203.0.113.1, 198.51.100.2",
            "203.0.113.1/24",
            "fe80::1%en0",
            "203.0.113.1 198.51.100.2",
            "[2001:db8::1]",
            "",
        ):
            self.assertEqual(
                extract_client_ip("127.0.0.1", {"CF-Connecting-IP": bad_hdr_val}),
                "127.0.0.1",
                msg=f"Should ignore malformed CF-Connecting-IP={bad_hdr_val!r}",
            )

        # Duplicate CF-Connecting-IP in HTTPMessage AND in mixed-case dict -> ignored (anti-smuggling)
        dup_msg = http.client.HTTPMessage()
        dup_msg.add_header("CF-Connecting-IP", "203.0.113.10")
        dup_msg.add_header("CF-Connecting-IP", "198.51.100.20")
        self.assertEqual(extract_client_ip("127.0.0.1", dup_msg), "127.0.0.1")
        self.assertEqual(
            extract_client_ip("127.0.0.1", {"CF-Connecting-IP": "203.0.113.10", "cf-connecting-ip": "198.51.100.20"}),
            "127.0.0.1",
        )

        # IPv6 /64 normalization collapses rotated privacy addresses into the same bucket key
        k1 = normalize_ip_key("2001:0db8:abcd:0012:1111::1")
        k2 = normalize_ip_key("2001:db8:abcd:12:ffff:eeee:dddd:cccc")
        self.assertEqual(k1, "2001:db8:abcd:12::/64")
        self.assertEqual(k1, k2)
        self.assertEqual(normalize_ip_key("::ffff:203.0.113.42"), "203.0.113.42")
        self.assertEqual(
            resolve_client_ip_key("127.0.0.1", {"CF-Connecting-IP": "2001:0db8:abcd:0012:dead:beef::1"}),
            "2001:db8:abcd:12::/64",
        )

        # Garbage input fails fast with ValueError
        with self.assertRaises(ValueError):
            extract_client_ip("garbage-peer")
        with self.assertRaises(ValueError):
            normalize_ip_key("garbage-ip")

        # Live loopback TCP probe verifying WebApiHTTPHandler._get_client_ip() & _get_client_ip_key()
        captured: List[Tuple[str, str]] = []

        class _IPProbeHandler(WebApiHTTPHandler):
            def do_GET(self) -> None:
                captured.append((self._get_client_ip(), self._get_client_ip_key()))
                self._send_json(200, {"ok": True, "ip": captured[-1][0], "ip_key": captured[-1][1]})

        probe_srv = WebApiHTTPServer(("127.0.0.1", 0), self.service, quiet=True)
        probe_srv.RequestHandlerClass = _IPProbeHandler
        probe_port = int(probe_srv.server_address[1])
        probe_thread = threading.Thread(target=probe_srv.serve_forever, daemon=True)
        probe_thread.start()
        try:
            st1, _, b1 = _raw_http_request(
                "127.0.0.1",
                probe_port,
                "GET",
                "/probe",
                headers=[("CF-Connecting-IP", "2001:0db8:abcd:0012:cafe::1")],
            )
            self.assertEqual(st1, 200)
            self.assertEqual(json.loads(b1.decode("utf-8"))["ip_key"], "2001:db8:abcd:12::/64")

            # Duplicate CF-Connecting-IP on the wire -> rejected -> falls back to 127.0.0.1
            st2, _, b2 = _raw_http_request(
                "127.0.0.1",
                probe_port,
                "GET",
                "/probe",
                headers=[
                    ("CF-Connecting-IP", "203.0.113.1"),
                    ("CF-Connecting-IP", "198.51.100.2"),
                ],
            )
            self.assertEqual(st2, 200)
            self.assertEqual(json.loads(b2.decode("utf-8"))["ip"], "127.0.0.1")

            # X-Forwarded-For alone -> ignored -> falls back to 127.0.0.1
            st3, _, b3 = _raw_http_request(
                "127.0.0.1",
                probe_port,
                "GET",
                "/probe",
                headers=[("X-Forwarded-For", "203.0.113.77")],
            )
            self.assertEqual(st3, 200)
            self.assertEqual(json.loads(b3.decode("utf-8"))["ip"], "127.0.0.1")
        finally:
            probe_srv.shutdown()
            probe_srv.server_close()

    def test_04_static_branding_and_node_esm_config_and_api_client(self) -> None:
        """Verifies PLATODOOM WORLD HTML branding, node --check, and real Node ESM runtime behavior."""
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("<title>PLATODOOM WORLD</title>", index_html)
        self.assertIn('<meta name="platodoom-gcs-bucket" content="platodoom-films" />', index_html)
        self.assertIn('<meta name="platodoom-google-client-id" content="" />', index_html)
        self.assertIn('aria-label="PLATODOOM WORLD Media Deck"', index_html)
        self.assertIn('aria-label="Loading PLATODOOM WORLD"', index_html)
        self.assertIn('alt="PLATODOOM WORLD"', index_html)
        for dom_id in ("dock-btn-feed", "dock-btn-create", "dock-btn-channels"):
            self.assertIn(f'id="{dom_id}"', index_html)

        # Syntax check JS modules with live Node.js
        chk = subprocess.run(
            ["node", "--check", str(REPO_ROOT / "web" / "config.js"), str(REPO_ROOT / "web" / "js" / "api-client.js")],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(chk.returncode, 0, msg=chk.stderr)

        # Real Node ESM execution of web/config.js and web/js/api-client.js
        config_url = (REPO_ROOT / "web" / "config.js").resolve().as_uri()
        api_client_url = (REPO_ROOT / "web" / "js" / "api-client.js").resolve().as_uri()
        node_script = f"""
import assert from 'node:assert/strict';
import {{ resolvePublicConfig }} from '{config_url}';
import {{ createApiClient }} from '{api_client_url}';

function setMockEnv({{ search = '', hostname = 'world.platodoom.com', includeLocation = true, winCfg = undefined, metas = {{}} }} = {{}}) {{
  const win = {{}};
  if (includeLocation) {{
    win.location = {{ search, hostname }};
  }}
  if (winCfg !== undefined) {{
    win.__PLATODOOM_PUBLIC_CONFIG__ = winCfg;
  }}
  globalThis.window = win;
  globalThis.document = {{
    querySelector(sel) {{
      const m = /^meta\\[name="([^"]+)"\\]$/.exec(sel);
      if (!m) return null;
      const val = metas[m[1]];
      if (val === undefined) return null;
      return {{ getAttribute: (attr) => (attr === 'content' ? val : null) }};
    }},
  }};
}}

// 1. Default empty googleClientId + all 13 existing properties preserved + headless window without location
setMockEnv({{ includeLocation: false, metas: {{ 'platodoom-gcs-bucket': 'platodoom-films', 'platodoom-google-client-id': '' }} }});
const c0 = resolvePublicConfig();
assert.equal(c0.googleClientId, '');
assert.equal(c0.gcsBucket, 'platodoom-films');
assert.equal(c0.gcsPublicHost, 'https://storage.googleapis.com');
assert.equal(c0.apiBaseUrl, '');
assert.equal(c0.catalogUrl, '');
assert.equal(c0.explicitBucket, false);
assert.equal(c0.maxImageBytes, 25 * 1024 * 1024);
assert.equal(c0.maxVideoBytes, 250 * 1024 * 1024);
assert.equal(c0.maxSwapVideoSec, 15.0);
assert.equal(c0.maxVisualRefs, 9);
assert.equal(c0.maxVoiceRefs, 3);
assert.equal(c0.maxVoiceDurationSec, 15.0);
assert.equal(c0.voiceDurationToleranceSec, 0.25);
assert.equal(c0.maxCombinedRefs, 12);

// 2. Meta tier
setMockEnv({{ metas: {{ 'platodoom-google-client-id': 'meta-cid.apps.googleusercontent.com' }} }});
assert.equal(resolvePublicConfig().googleClientId, 'meta-cid.apps.googleusercontent.com');

// 3. window.__PLATODOOM_PUBLIC_CONFIG__ overrides meta
setMockEnv({{
  winCfg: {{ googleClientId: 'win-cid.apps.googleusercontent.com' }},
  metas: {{ 'platodoom-google-client-id': 'meta-cid.apps.googleusercontent.com' }},
}});
assert.equal(resolvePublicConfig().googleClientId, 'win-cid.apps.googleusercontent.com');

// 4. Query param ?googleClientId overrides window and meta
setMockEnv({{
  search: '?googleClientId=query-cid.apps.googleusercontent.com',
  winCfg: {{ googleClientId: 'win-cid.apps.googleusercontent.com' }},
  metas: {{ 'platodoom-google-client-id': 'meta-cid.apps.googleusercontent.com' }},
}});
assert.equal(resolvePublicConfig().googleClientId, 'query-cid.apps.googleusercontent.com');

// 5. Verify api-client.js sends credentials: 'include' + X-Platodoom-Request: '1' across GET, POST JSON, and POST FormData
const calls = [];
globalThis.fetch = async (url, opts) => {{
  calls.push({{ url, opts }});
  return {{
    ok: true,
    status: 200,
    headers: new Headers({{ 'content-type': 'application/json' }}),
    async json() {{
      return {{ ok: true, preview_url: '/api/web/ortho/preview/ortho_0123456789abcdef' }};
    }},
  }};
}};

const client = createApiClient({{ apiBaseUrl: 'https://api.platodoom.com' }});
await client.checkHealth();
await client.approveOrthoPreview('ortho_0123456789abcdef');
await client.uploadOrthoPreview(new Blob(['fake-png'], {{ type: 'image/png' }}), 'standing_neutral');

assert.equal(calls.length, 3);

// GET /api/web/health
assert.equal(calls[0].url, 'https://api.platodoom.com/api/web/health');
assert.equal(calls[0].opts.method, 'GET');
assert.equal(calls[0].opts.mode, 'cors');
assert.equal(calls[0].opts.credentials, 'include');
assert.equal(calls[0].opts.cache, 'no-store');
assert.equal(calls[0].opts.headers['X-Platodoom-Request'], '1');

// POST JSON /api/web/ortho/approve
assert.equal(calls[1].url, 'https://api.platodoom.com/api/web/ortho/approve');
assert.equal(calls[1].opts.method, 'POST');
assert.equal(calls[1].opts.mode, 'cors');
assert.equal(calls[1].opts.credentials, 'include');
assert.equal(calls[1].opts.cache, 'no-store');
assert.equal(calls[1].opts.headers['X-Platodoom-Request'], '1');
assert.equal(calls[1].opts.headers['Content-Type'], 'application/json');

// POST FormData /api/web/ortho/preview (no manual Content-Type!)
assert.equal(calls[2].url, 'https://api.platodoom.com/api/web/ortho/preview');
assert.equal(calls[2].opts.method, 'POST');
assert.equal(calls[2].opts.mode, 'cors');
assert.equal(calls[2].opts.credentials, 'include');
assert.equal(calls[2].opts.cache, 'no-store');
assert.equal(calls[2].opts.headers['X-Platodoom-Request'], '1');
assert.equal(calls[2].opts.headers['Content-Type'], undefined);
assert.ok(calls[2].opts.body instanceof FormData);

console.log('NODE_ESM_OK');
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"Node ESM verification failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
        self.assertIn("NODE_ESM_OK", proc.stdout)

    def test_05_deploy_web_workflow_meta_injection_and_zero_secret_audit(self) -> None:
        """Executes verbatim Python injection and zero-secret audit scripts from .github/workflows/deploy-web.yml."""
        workflow_path = REPO_ROOT / ".github" / "workflows" / "deploy-web.yml"
        wf_doc = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
        self.assertIn("PLATODOOM WORLD", wf_doc["name"])
        dispatch_inputs = wf_doc[True]["workflow_dispatch"]["inputs"]
        self.assertIn("google_client_id", dispatch_inputs)

        inject_code = _extract_workflow_step_python(
            workflow_path, "Inject optional non-secret public endpoints into web/index.html"
        )
        audit_code = _extract_workflow_step_python(
            workflow_path, "Verify zero secrets in static web/ bundle"
        )

        # 1. Execute actual injection script against a temporary copy of web/index.html
        stage_dir = self.tmp_root / "wf_stage"
        (stage_dir / "web").mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "web" / "index.html", stage_dir / "web" / "index.html")
        inj_env = dict(os.environ)
        inj_env.update(
            {
                "PUBLIC_GCS_BUCKET": "platodoom-films",
                "PUBLIC_API_BASE_URL": "https://api.platodoom.com/",
                "PUBLIC_GOOGLE_CLIENT_ID": '1234567890-abc&"def.apps.googleusercontent.com',
            }
        )
        inj_proc = subprocess.run(
            [sys.executable, "-c", inject_code],
            cwd=str(stage_dir),
            env=inj_env,
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(inj_proc.returncode, 0, msg=inj_proc.stderr)
        injected_html = (stage_dir / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta name="platodoom-api-base" content="https://api.platodoom.com" />', injected_html)
        self.assertIn(
            '<meta name="platodoom-google-client-id" content="1234567890-abc&amp;&quot;def.apps.googleusercontent.com" />',
            injected_html,
        )

        # 2. Negative fail-fast test: missing placeholder <meta> must exit 1
        broken_dir = self.tmp_root / "wf_broken"
        (broken_dir / "web").mkdir(parents=True, exist_ok=True)
        (broken_dir / "web" / "index.html").write_text("<html><head><title>Broken</title></head></html>", encoding="utf-8")
        bad_inj = subprocess.run(
            [sys.executable, "-c", inject_code],
            cwd=str(broken_dir),
            env={**os.environ, "PUBLIC_GOOGLE_CLIENT_ID": "1234.apps.googleusercontent.com"},
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(bad_inj.returncode, 1)
        self.assertIn("platodoom-google-client-id", bad_inj.stderr)

        # 3. Execute actual zero-secret audit script against real repo web/ -> PASS (exit 0)
        audit_ok = subprocess.run(
            [sys.executable, "-c", audit_code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(audit_ok.returncode, 0, msg=audit_ok.stderr)
        self.assertIn("Zero-secret static bundle audit PASSED.", audit_ok.stdout)

        # 4. Negative test: synthetic GOCSPX- Google OAuth client secret MUST abort with exit 1
        leak_dir = self.tmp_root / "wf_secret_leak"
        (leak_dir / "web").mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "web" / "index.html", leak_dir / "web" / "index.html")
        leak_inj = subprocess.run(
            [sys.executable, "-c", inject_code],
            cwd=str(leak_dir),
            env={**os.environ, "PUBLIC_GOOGLE_CLIENT_ID": "GOCSPX-TestSecretValue1234567890"},
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(leak_inj.returncode, 0, msg=leak_inj.stderr)

        audit_fail = subprocess.run(
            [sys.executable, "-c", audit_code],
            cwd=str(leak_dir),
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(audit_fail.returncode, 1)
        self.assertIn("Google OAuth Client Secret", audit_fail.stderr)

    def test_06_named_cloudflare_tunnel_ingress_launchd_and_runbook(self) -> None:
        """Verifies named tunnel ingress YAML, launchd plists, loopback/HTTPS guards, CLI flags, and server/README.md."""
        # 1. Named tunnel command places --config BEFORE run <tunnel_name>
        cmd_cfg = build_cloudflared_command(
            tunnel_name=DEFAULT_NAMED_TUNNEL_NAME,
            tunnel_config="/Users/test/.cloudflared/config.yml",
            cloudflared_bin="/opt/homebrew/bin/cloudflared",
        )
        self.assertLess(cmd_cfg.index("--config"), cmd_cfg.index("run"))
        self.assertEqual(
            cmd_cfg[1:],
            ["tunnel", "--no-autoupdate", "--config", "/Users/test/.cloudflared/config.yml", "run", DEFAULT_NAMED_TUNNEL_NAME],
        )

        # 2. Ingress YAML builder outputs valid YAML routing api.platodoom.com -> http://127.0.0.1:8787 + 404 catch-all
        yaml_text = build_cloudflared_ingress_config(
            tunnel="platodoom-web-api",
            hostname=DEFAULT_TUNNEL_HOSTNAME,
            host="127.0.0.1",
            port=8787,
            credentials_file="/Users/test/.cloudflared/11111111-2222-3333-4444-555555555555.json",
        )
        parsed_yaml = yaml.safe_load(yaml_text)
        self.assertEqual(parsed_yaml["tunnel"], "platodoom-web-api")
        self.assertEqual(
            parsed_yaml["credentials-file"],
            "/Users/test/.cloudflared/11111111-2222-3333-4444-555555555555.json",
        )
        self.assertEqual(
            parsed_yaml["ingress"],
            [
                {"hostname": "api.platodoom.com", "service": "http://127.0.0.1:8787"},
                {"service": "http_status:404"},
            ],
        )

        # Fail-fast validation on ingress config builder
        with self.assertRaises(ValueError):
            build_cloudflared_ingress_config(tunnel="platodoom-web-api", host="0.0.0.0")
        with self.assertRaises(ValueError):
            build_cloudflared_ingress_config(tunnel="", host="127.0.0.1")
        with self.assertRaises(ValueError):
            build_cloudflared_ingress_config(tunnel="platodoom-web-api", hostname="bad host")
        with self.assertRaises(ValueError):
            build_cloudflared_ingress_config(tunnel="platodoom-web-api", port=70000)

        # 3. launchd plist generation defaults to https://world.platodoom.com + https://*.github.io and strict loopback
        plists = build_launchd_plists(
            bucket="platodoom-films",
            tunnel_name="platodoom-web-api",
            tunnel_config="/Users/test/.cloudflared/config.yml",
            cloudflared_bin="/opt/homebrew/bin/cloudflared",
        )
        self.assertEqual(
            set(plists.keys()),
            {
                "com.platodoom.web-api.plist",
                "com.platodoom.cloudflared.plist",
                "com.platodoom.social-safety-check.plist",
            },
        )
        api_plist = plistlib.loads(plists["com.platodoom.web-api.plist"])
        api_args = api_plist["ProgramArguments"]
        self.assertIn("--host", api_args)
        self.assertEqual(api_args[api_args.index("--host") + 1], "127.0.0.1")
        cors_values = [api_args[i + 1] for i, a in enumerate(api_args) if a == "--cors-origin"]
        self.assertEqual(cors_values, ["https://world.platodoom.com", "https://*.github.io"])

        cf_plist = plistlib.loads(plists["com.platodoom.cloudflared.plist"])
        cf_args = cf_plist["ProgramArguments"]
        self.assertLess(cf_args.index("--config"), cf_args.index("run"))
        self.assertIn("/Users/test/.cloudflared/config.yml", cf_args)
        self.assertIn("platodoom-web-api", cf_args)
        self.assertIn("/opt/homebrew/bin", cf_plist["EnvironmentVariables"]["PATH"])

        safety_plist = plistlib.loads(plists["com.platodoom.social-safety-check.plist"])
        self.assertEqual(safety_plist["StartInterval"], 300)
        self.assertTrue(safety_plist["RunAtLoad"])
        self.assertIn("--social-safety-check", safety_plist["ProgramArguments"])

        # Fail-fast on non-loopback host or insecure/wildcard CORS in build_launchd_plists
        with self.assertRaises(ValueError):
            build_launchd_plists(host="0.0.0.0", bucket="platodoom-films")
        with self.assertRaises(ValueError):
            build_launchd_plists(cors_origins=["http://world.platodoom.com"], bucket="platodoom-films")
        with self.assertRaises(ValueError):
            build_launchd_plists(cors_origins=["*"], bucket="platodoom-films")

        # 4. Live CLI smoke tests for --print-tunnel-config and --install-launchd (0o600 permissions)
        cli_missing = subprocess.run(
            [sys.executable, str(REPO_ROOT / "server" / "cloudflare_tunnel.py"), "--print-tunnel-config"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(cli_missing.returncode, 1)

        cli_ok = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "server" / "cloudflare_tunnel.py"),
                "--print-tunnel-config",
                "--tunnel-name",
                "platodoom-web-api",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        self.assertEqual(cli_ok.returncode, 0, msg=cli_ok.stderr)
        cli_yaml = yaml.safe_load(cli_ok.stdout)
        self.assertEqual(cli_yaml["ingress"][0]["hostname"], "api.platodoom.com")
        self.assertEqual(cli_yaml["ingress"][0]["service"], "http://127.0.0.1:8787")

        fake_home = self.tmp_root / "launchd_home"
        fake_home.mkdir(parents=True, exist_ok=True)
        install_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "server" / "cloudflare_tunnel.py"),
                "--install-launchd",
                "--bucket",
                "platodoom-films",
                "--tunnel-name",
                "platodoom-web-api",
                "--tunnel-config",
                str(fake_home / ".cloudflared" / "config.yml"),
            ],
            cwd=str(REPO_ROOT),
            env={**os.environ, "HOME": str(fake_home)},
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        self.assertEqual(install_proc.returncode, 0, msg=install_proc.stderr)
        install_json = json.loads(install_proc.stdout)
        self.assertTrue(install_json["ok"])
        self.assertEqual(len(install_json["installed_plists"]), 3)
        for plist_path_str in install_json["installed_plists"]:
            p = Path(plist_path_str)
            self.assertTrue(p.is_file())
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)

        # 5. Verify server/README.md covers all Phase 1 cutover invariants
        readme = (REPO_ROOT / "server" / "README.md").read_text(encoding="utf-8")
        for needle in (
            "PLATODOOM WORLD",
            "world.platodoom.com",
            "api.platodoom.com",
            "DNS only",
            "grey cloud",
            "127.0.0.1:8787",
            "PLATODOOM_GOOGLE_CLIENT_ID",
            "GOCSPX-",
            "--print-tunnel-config",
            "--tunnel-config",
            "dig +short CNAME world.platodoom.com",
        ):
            self.assertIn(needle, readme, msg=f"Missing required Phase 1 runbook item: {needle!r}")


if __name__ == "__main__":
    unittest.main()
