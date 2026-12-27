"""
Comprehensive Part 2 Verification Suite for FS-037:
`platodoom films` Loopback HTTP API (`/api/image-studio/*` — all 12 routes),
Loopback Security/CSRF/Traversal Isolation, RGBA Upload & Server-Side Reference
Library Promotion, Mode Registry / CLI (`platodoom films image`, `modes`),
REPL (`/films image`, `/help`), and 3rd Top-Level `Image Studio` Tab HTML/JS Contract.

Runs 100% locally against a real multi-threaded `FilmsLocalServer` (`127.0.0.1`)
wired to a real linearizable loopback fake GCS HTTP server.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import http.client
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.parse
from typing import Any, Dict, List, Mapping, Optional, Tuple

import platodoom.films as films_mod
import platodoom.films_colab as films_colab
from platodoom.films import (
    CANONICAL_MODE_ORDER,
    FILMS_MODES_REGISTRY,
    FilmsError,
    FilmsLocalServer,
    _CSRF_HEADER_NAME,
    _SESSION_COOKIE_NAME,
    _render_studio_html,
    format_films_modes_text,
    format_films_status_text,
    list_films_modes,
    resolve_films_mode,
    run_films_cli,
    stop_films_server,
)
from platodoom.image_studio import (
    SESSION_ACTIVE_PATH,
    SESSION_CONTROL_PATH,
    SESSION_STALE_AFTER_SEC,
)
from platodoom.session import PlatoSession
from tests.test_fs037_part1_image_studio_engine import (
    _LoopbackGCSState,
    _make_minimal_jpeg,
    _make_minimal_webp_vp8x,
    _make_png,
    _start_loopback_gcs_server,
)


def _http_req(
    port: int,
    method: str,
    path: str,
    *,
    body: Optional[bytes] = None,
    json_body: Optional[Mapping[str, Any]] = None,
    headers: Optional[Mapping[str, str]] = None,
    cookie: Optional[str] = None,
    csrf: Optional[str] = None,
    host_override: Optional[str] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
    try:
        hdrs: Dict[str, str] = {"Host": host_override or f"127.0.0.1:{port}"}
        if cookie:
            hdrs["Cookie"] = cookie
        if csrf:
            hdrs[_CSRF_HEADER_NAME] = csrf
        payload = body
        if json_body is not None:
            payload = json.dumps(json_body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        if headers:
            hdrs.update(headers)
        if payload is not None:
            hdrs.setdefault("Content-Length", str(len(payload)))
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        resp_hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_hdrs, raw
    finally:
        conn.close()


def _multipart_file_body(field_name: str, filename: str, content_type: str, data: bytes) -> Tuple[str, bytes]:
    boundary = "----PlatoDoomImageStudioTestBoundary987654"
    parts = [
        f"--{boundary}\r\n".encode("utf-8"),
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"),
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"),
        data,
        f"\r\n--{boundary}--\r\n".encode("utf-8"),
    ]
    return f"multipart/form-data; boundary={boundary}", b"".join(parts)


class TestFS037Part2ModeRegistryCliAndRepl(unittest.TestCase):
    def tearDown(self) -> None:
        stop_films_server()

    def test_01_mode_registry_includes_image_mode(self) -> None:
        self.assertEqual(CANONICAL_MODE_ORDER, ("default", "swap", "image", "voice"))
        self.assertIn("image", FILMS_MODES_REGISTRY)

        modes = list_films_modes()
        mode_names = [m["mode"] for m in modes]
        self.assertEqual(mode_names, ["default", "swap", "image", "voice"])

        img_mode = resolve_films_mode("image")
        self.assertTrue(img_mode["ok"])
        self.assertEqual(img_mode["command"], "/films image")
        self.assertEqual(img_mode["cli_command"], "platodoom films image")
        self.assertEqual(img_mode["backing_notebook"], "notebooks/Qwen_Image_2_1_Studio.ipynb")
        self.assertEqual(img_mode["notebook_name"], "Qwen_Image_2_1_Studio.ipynb")
        self.assertTrue(img_mode["notebook_exists"])
        self.assertEqual(img_mode["sampling_profile"]["steps"], 40)
        self.assertEqual(img_mode["sampling_profile"]["cfg"], 1.0)
        self.assertEqual(img_mode["active_adapter_stack"], [])
        self.assertFalse(img_mode["sam_verification_required"])

        txt = format_films_modes_text(modes)
        self.assertIn("/films image", txt)
        self.assertIn("Qwen_Image_2_1_Studio.ipynb", txt)
        self.assertIn("platodoom films image", txt)

    def test_02_cli_modes_and_image_subcommand_under_500ms(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs037_p2_cli_") as td:
            env = {
                **os.environ,
                "PLATODOOM_HOME": td,
                "PLATODOOM_FILMS_DETACH": "1",
            }
            buf_modes = io.StringIO()
            with mock.patch("sys.stdout", buf_modes):
                rc_modes = run_films_cli(["modes", "--json"], env=env)
            self.assertEqual(rc_modes, 0)
            parsed_modes = json.loads(buf_modes.getvalue())
            self.assertTrue(parsed_modes["ok"])
            self.assertIn("image", [m["mode"] for m in parsed_modes["modes"]])

            buf_img = io.StringIO()
            t0 = time.perf_counter()
            with mock.patch("sys.stdout", buf_img):
                rc_img = run_films_cli(["image", "--no-open", "--json", "--port", "0"], env=env)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertEqual(rc_img, 0)
            parsed_img = json.loads(buf_img.getvalue())
            self.assertTrue(parsed_img["ok"])
            self.assertTrue(parsed_img["running"])
            self.assertEqual(parsed_img["workspace"], "image")
            self.assertIn("?workspace=image", parsed_img["launch_url"])
            self.assertEqual(parsed_img["image_studio_notebook"], "notebooks/Qwen_Image_2_1_Studio.ipynb")
            self.assertLessEqual(elapsed_ms, 500.0, f"CLI `platodoom films image --no-open --json` took {elapsed_ms:.1f}ms > 500ms")

            status_txt = format_films_status_text(parsed_img)
            self.assertIn("Workspace   : image (Qwen/Qwen-Image-2.1 Image Studio)", status_txt)

    def test_03_repl_films_image_and_help(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs037_p2_repl_") as td:
            sess = PlatoSession(
                workspace_dir=td,
                config={},
                env={**os.environ, "PLATODOOM_HOME": td},
            )
            help_res = sess.handle_slash_command("/help")
            self.assertTrue(help_res["handled"])
            self.assertIn("/films [open|swap|image|voice|status|stop|modes]", help_res["output"])

            fake_status = {
                "ok": True,
                "running": True,
                "reused": False,
                "port": 18888,
                "launch_url": "http://127.0.0.1:18888/launch?workspace=image&token=abc",
                "workspace": "image",
                "gcs_bucket": None,
                "gcs_ready": False,
            }
            with mock.patch("platodoom.films.ensure_films_server", return_value=fake_status) as m_ensure:
                res = sess.handle_slash_command("/films image --no-open")
            self.assertTrue(res["ok"])
            self.assertTrue(res["handled"])
            self.assertEqual(res["action"], "image")
            self.assertEqual(res["workspace"], "image")
            self.assertIn("?workspace=image", res["films"]["launch_url"])
            m_ensure.assert_called_once()
            _, kwargs = m_ensure.call_args
            self.assertEqual(kwargs.get("workspace"), "image")
            self.assertFalse(kwargs.get("open_browser"))


class TestFS037Part2LoopbackHttpApiAndHtml(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="fs037_p2_api_")
        self.env = {
            **os.environ,
            "PLATODOOM_HOME": self._tmp.name,
        }
        self.gcs_state = _LoopbackGCSState(bucket="platodoom-fs037-part2-test")
        self.gcs_httpd, _gcs_url, self.gcs_store = _start_loopback_gcs_server(self.gcs_state)
        self.clock = [1_760_000_000.0]

        # Seed existing Reference Library assets
        self.ref_person_png = _make_png(64, 96, color_type=2)
        self.ref_prop_rgba = _make_png(80, 60, color_type=6)
        self.gcs_state.seed(
            "refs/people/hero_knight.png",
            self.ref_person_png,
            content_type="image/png",
            metadata={"width": "64", "height": "96"},
        )
        self.gcs_state.seed(
            "refs/assets/props/magic_sword.png",
            self.ref_prop_rgba,
            content_type="image/png",
            metadata={"width": "80", "height": "60", "platodoom_has_alpha": "true"},
        )
        # Seed a protected non-image-studio object to test media proxy 403 boundary
        self.gcs_state.seed_json("channels/knightcore/channel.json", {"channel_id": "knightcore"})

        self.drive_sync_calls: List[Dict[str, Any]] = []
        self.drive_sync_mode = ["ok"]

        def _fake_drive_sync(nb_bytes: bytes, *, drive_filename: str, config=None, env=None) -> Dict[str, Any]:
            self.drive_sync_calls.append({"filename": drive_filename, "size": len(nb_bytes)})
            if self.drive_sync_mode[0] == "auth_required":
                raise FilmsError(
                    "DRIVE_AUTH_REQUIRED",
                    "Connect Google Drive to sync Qwen_Image_2_1_Studio.ipynb.",
                    status_code=401,
                )
            return {
                "ok": True,
                "file_id": "drive_file_qwen_123",
                "name": drive_filename,
                "folder_name": "PLATODOOM_COLAB_LAUNCHERS",
                "colab_url": "https://colab.research.google.com/drive/drive_file_qwen_123",
            }

        self.worker_started = threading.Event()
        self.worker_release = threading.Event()

        def _fake_image_worker(run_id, cancel_ev, staged, **kwargs) -> Dict[str, Any]:
            self.worker_started.set()
            while not cancel_ev.is_set() and not self.worker_release.is_set():
                time.sleep(0.02)
            return {
                "ok": True,
                "state": "offline",
                "stop_reason": "user_shutdown" if cancel_ev.is_set() else "idle_timeout",
                "message": "Clean synthetic worker exit.",
            }

        self.server = FilmsLocalServer(
            port=0,
            env=self.env,
            gcs_store=self.gcs_store,
            drive_sync_fn=_fake_drive_sync,
            image_studio_worker_fn=_fake_image_worker,
            image_studio_now_fn=lambda: self.clock[0],
        )
        self.server.start()
        self.port = self.server.port
        self.csrf = self.server.csrf_token
        self.cookie = f"{_SESSION_COOKIE_NAME}={self.server.session_cookie_token}"

    def tearDown(self) -> None:
        self.worker_release.set()
        try:
            films_colab.stop_image_studio_colab_autorun(wait_sec=1.0)
        except Exception:
            pass
        try:
            self.server.stop()
        except Exception:
            pass
        try:
            self.gcs_httpd.shutdown()
            self.gcs_httpd.server_close()
        except Exception:
            pass
        self._tmp.cleanup()

    def _iso_at(self, epoch: float) -> str:
        return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def test_01_deep_link_launch_and_oauth_callback_return_ws_image(self) -> None:
        url = self.server.build_launch_url(workspace="image")
        self.assertIn("?workspace=image&token=", url)

        parsed = urllib.parse.urlsplit(url)
        status, hdrs, _ = _http_req(self.port, "GET", f"{parsed.path}?{parsed.query}")
        self.assertEqual(status, 302)
        self.assertEqual(hdrs.get("location"), "/?workspace=image")
        self.assertIn(_SESSION_COOKIE_NAME, hdrs.get("set-cookie", ""))

        # OAuth callback preserving return_ws="image"
        with mock.patch.object(
            self.server.auth_manager,
            "complete_oauth_callback",
            return_value={"ok": True, "cancelled": False, "return_ws": "image", "return_channel": "knightcore"},
        ):
            cb_status, cb_hdrs, _ = _http_req(self.port, "GET", "/auth/callback?code=abc&state=xyz")
        self.assertEqual(cb_status, 302)
        self.assertEqual(cb_hdrs.get("location"), "/?auth_notice=connected&workspace=image")

        # Existing channels launch URL unchanged
        ch_url = self.server.build_launch_url(workspace="channels", channel_id="character-swap")
        self.assertIn("ws=channels", ch_url)
        self.assertIn("channel=character-swap", ch_url)

    def test_02_loopback_security_cookie_csrf_origin_guards(self) -> None:
        # Missing cookie -> 403 SESSION_REQUIRED
        st, _, raw = _http_req(self.port, "GET", "/api/image-studio/status")
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "SESSION_REQUIRED")

        # Missing CSRF on mutating POST/DELETE -> 403 CSRF_MISMATCH
        for method, route in [
            ("POST", "/api/image-studio/jobs"),
            ("POST", "/api/image-studio/uploads"),
            ("POST", "/api/image-studio/session/boot"),
            ("POST", "/api/image-studio/session/shutdown"),
            ("DELETE", "/api/image-studio/jobs/img_20260101_000000_abcdef"),
        ]:
            st, _, raw = _http_req(self.port, method, route, json_body={}, cookie=self.cookie)
            self.assertEqual(st, 403, f"Expected 403 CSRF_MISMATCH on {method} {route}")
            self.assertEqual(json.loads(raw)["code"], "CSRF_MISMATCH")

        # Cross-origin rejected -> 403 FORBIDDEN_ORIGIN
        st, _, raw = _http_req(
            self.port,
            "GET",
            "/api/image-studio/status",
            cookie=self.cookie,
            headers={"Origin": "https://evil.example"},
        )
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "FORBIDDEN_ORIGIN")

        # Cross-site rejected -> 403 FORBIDDEN_CROSS_SITE
        st, _, raw = _http_req(
            self.port,
            "GET",
            "/api/image-studio/status",
            cookie=self.cookie,
            headers={"Sec-Fetch-Site": "cross-site"},
        )
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(raw)["code"], "FORBIDDEN_CROSS_SITE")

    def test_03_status_live_stale_and_worker_lost_reconciliation(self) -> None:
        # Live session (5s old)
        sid = "img_sess_live_001"
        self.gcs_state.seed_json(
            SESSION_ACTIVE_PATH,
            {
                "schema_version": "1.0",
                "session_id": sid,
                "state": "ready",
                "gpu_name": "NVIDIA A100-SXM4-40GB",
                "gpu_vram_gb": 40.0,
                "execution_mode": "cpu_offload_vae_tiling",
                "started_at": self._iso_at(self.clock[0] - 120),
                "updated_at": self._iso_at(self.clock[0] - 5),
            },
        )
        st, _, raw = _http_req(self.port, "GET", "/api/image-studio/status", cookie=self.cookie)
        self.assertEqual(st, 200)
        body = json.loads(raw)
        self.assertTrue(body["ok"])
        self.assertTrue(body["is_live"])
        self.assertFalse(body["is_stale"])
        self.assertEqual(body["state"], "ready")
        self.assertEqual(body["session"]["gpu_name"], "NVIDIA A100-SXM4-40GB")

        # Seed a running job claimed by sid, then advance clock past 45s staleness
        stuck_jid = "img_20261226_010000_a1b2c3"
        self.gcs_state.seed_json(
            f"image_studio/jobs/{stuck_jid}/job.json",
            {
                "schema_version": "1.0",
                "job_id": stuck_jid,
                "status": "running",
                "claimed_by_session_id": sid,
                "prompt": "Stuck run",
                "references": [],
                "outputs": [],
                "created_at": self._iso_at(self.clock[0] - 20),
            },
        )
        self.gcs_state.seed_json(
            f"image_studio/inbox/{stuck_jid}.json",
            {"job_id": stuck_jid, "job_object_path": f"image_studio/jobs/{stuck_jid}/job.json"},
        )
        self.clock[0] += SESSION_STALE_AFTER_SEC + 15.0

        st2, _, raw2 = _http_req(self.port, "GET", "/api/image-studio/status", cookie=self.cookie)
        self.assertEqual(st2, 200)
        body2 = json.loads(raw2)
        self.assertFalse(body2["is_live"])
        self.assertTrue(body2["is_stale"])
        self.assertEqual(body2["state"], "stale")
        self.assertIn(stuck_jid, body2["reconciled_job_ids"])

        # Verify stuck job reconciled to WORKER_LOST
        st3, _, raw3 = _http_req(self.port, "GET", f"/api/image-studio/jobs/{stuck_jid}", cookie=self.cookie)
        self.assertEqual(st3, 200)
        job_after = json.loads(raw3)["job"]
        self.assertEqual(job_after["status"], "failed")
        self.assertEqual(job_after["error"]["code"], "WORKER_LOST")

    def test_04_boot_open_tab_drive_auth_required_autorun_isolation_shutdown_and_notebook_download(self) -> None:
        # 1) open_tab fails fast on DRIVE_AUTH_REQUIRED with download_url (never #create=true)
        self.drive_sync_mode[0] = "auth_required"
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/boot",
            json_body={"mode": "open_tab", "idle_timeout_min": 45},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st, 401)
        err = json.loads(raw)
        self.assertEqual(err["code"], "DRIVE_AUTH_REQUIRED")
        dl_url = err["details"]["download_url"]
        self.assertTrue(dl_url.startswith("/api/image-studio/notebook/"))

        # Staged local 0o600 .ipynb is immediately downloadable via Route 12
        nb_st, nb_hdrs, nb_raw = _http_req(self.port, "GET", dl_url, cookie=self.cookie)
        self.assertEqual(nb_st, 200)
        self.assertEqual(nb_hdrs.get("content-type"), "application/x-ipynb+json")
        self.assertIn("attachment; filename=", nb_hdrs.get("content-disposition", ""))
        nb_json = json.loads(nb_raw.decode("utf-8"))
        self.assertEqual(nb_json["metadata"]["colab"]["gpuType"], "A100")

        # Remove local file and verify GCS fallback unpacks (bytes, meta) cleanly
        local_nb_path = Path(err["details"]["local_notebook_path"])
        local_nb_path.unlink()
        nb_st2, _, nb_raw2 = _http_req(self.port, "GET", dl_url, cookie=self.cookie)
        self.assertEqual(nb_st2, 200)
        self.assertEqual(json.loads(nb_raw2.decode("utf-8"))["metadata"]["colab"]["machine_shape"], "hm")

        # Notebook traversal / invalid filename -> 400 INVALID_FILENAME; missing -> 404
        bad_nb_st, _, bad_nb_raw = _http_req(
            self.port, "GET", "/api/image-studio/notebook/..%2Fsecret.ipynb", cookie=self.cookie
        )
        self.assertEqual(bad_nb_st, 400)
        self.assertEqual(json.loads(bad_nb_raw)["code"], "INVALID_FILENAME")

        miss_nb_st, _, miss_nb_raw = _http_req(
            self.port, "GET", "/api/image-studio/notebook/does_not_exist.ipynb", cookie=self.cookie
        )
        self.assertEqual(miss_nb_st, 404)
        self.assertEqual(json.loads(miss_nb_raw)["code"], "NOTEBOOK_NOT_FOUND")

        # 2) open_tab success returns real Drive Colab URL
        self.drive_sync_mode[0] = "ok"
        st_ok, _, raw_ok = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/boot",
            json_body={"mode": "open_tab", "idle_timeout_min": 30},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_ok, 200)
        ok_body = json.loads(raw_ok)
        self.assertEqual(ok_body["colab_url"], "https://colab.research.google.com/drive/drive_file_qwen_123")
        self.assertNotIn("#create=true", ok_body["colab_url"])

        # 3) Invalid non-int idle_timeout_min fails fast (no silent coercion)
        st_bad, _, raw_bad = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/boot",
            json_body={"mode": "open_tab", "idle_timeout_min": "30"},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_bad, 400)

        # 4) autorun isolated from MiniMax _AUTORUN_STATE & stop_autorun_only skips control.json
        minimax_before = copy.deepcopy(films_colab.get_episode_colab_autorun_status())
        st_ar, _, raw_ar = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/boot",
            json_body={"mode": "autorun", "idle_timeout_min": 30, "headless": True},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_ar, 200)
        ar_body = json.loads(raw_ar)
        self.assertEqual(ar_body["mode"], "autorun")
        self.assertTrue(ar_body["run_id"].startswith("imgrun_"))
        self.assertTrue(self.worker_started.wait(timeout=3.0))
        self.assertEqual(films_colab.get_episode_colab_autorun_status(), minimax_before)

        # stop_autorun_only=True stops local browser WITHOUT writing control.json
        st_stop_ar, _, raw_stop_ar = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/shutdown",
            json_body={"stop_autorun_only": True},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_stop_ar, 200)
        self.assertTrue(json.loads(raw_stop_ar)["autorun_stopped"])
        self.assertIsNone(self.gcs_state.read_json(SESSION_CONTROL_PATH))

        # Full remote shutdown writes control.json
        st_sd, _, raw_sd = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/shutdown",
            json_body={"session_id": ok_body["session_id"]},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_sd, 200)
        ctrl_doc = self.gcs_state.read_json(SESSION_CONTROL_PATH)
        self.assertIsNotNone(ctrl_doc)
        self.assertEqual(ctrl_doc["action"], "shutdown")
        self.assertEqual(ctrl_doc["session_id"], ok_body["session_id"])

    def test_05_server_stop_does_not_kill_remote_colab_gpu(self) -> None:
        self.assertIsNone(self.gcs_state.read_json(SESSION_CONTROL_PATH))
        self.server.stop()
        # Local restart MUST NOT write image_studio/session/control.json (§3.1 #3, §6 #15)
        self.assertIsNone(self.gcs_state.read_json(SESSION_CONTROL_PATH))

    def test_06_rgba_uploads_media_proxy_security_and_invalid_rejections(self) -> None:
        # 1) Multipart RGBA PNG upload preserves alpha bytes bit-for-bit
        rgba_bytes = _make_png(128, 96, color_type=6)
        ct, mp_body = _multipart_file_body("file", "sticker_alpha.png", "image/png", rgba_bytes)
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/image-studio/uploads",
            body=mp_body,
            headers={"Content-Type": ct},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st, 200)
        up = json.loads(raw)
        self.assertTrue(up["ok"])
        self.assertTrue(up["has_alpha"])
        self.assertEqual(up["width"], 128)
        self.assertEqual(up["height"], 96)
        self.assertTrue(up["gcs_object_path"].startswith("image_studio/uploads/"))
        self.assertTrue(up["preview_url"].startswith("/api/image-studio/media?path="))
        self.assertEqual(self.gcs_state.read_bytes(up["gcs_object_path"]), rgba_bytes)

        # 2) Media proxy serves uploaded RGBA PNG cleanly + HEAD + download=1 attachment header
        m_st, m_hdrs, m_bytes = _http_req(self.port, "GET", up["preview_url"], cookie=self.cookie)
        self.assertEqual(m_st, 200)
        self.assertEqual(m_hdrs.get("content-type"), "image/png")
        self.assertIn("max-age=300", m_hdrs.get("cache-control", ""))
        self.assertEqual(m_bytes, rgba_bytes)

        mh_st, mh_hdrs, mh_bytes = _http_req(self.port, "HEAD", up["preview_url"], cookie=self.cookie)
        self.assertEqual(mh_st, 200)
        self.assertEqual(mh_hdrs.get("content-type"), "image/png")
        self.assertEqual(mh_bytes, b"")

        dl_st, dl_hdrs, _ = _http_req(self.port, "GET", up["preview_url"] + "&download=1", cookie=self.cookie)
        self.assertEqual(dl_st, 200)
        self.assertIn("attachment; filename=", dl_hdrs.get("content-disposition", ""))

        # 3) Raw binary WebP VP8X upload with alpha
        webp_bytes = _make_minimal_webp_vp8x(160, 120, has_alpha=True)
        st_w, _, raw_w = _http_req(
            self.port,
            "POST",
            "/api/image-studio/uploads",
            body=webp_bytes,
            headers={"Content-Type": "image/webp", "X-Platodoom-Filename": "icon_alpha.webp"},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_w, 200)
        up_w = json.loads(raw_w)
        self.assertTrue(up_w["has_alpha"])
        self.assertEqual(up_w["format"], "WEBP")
        self.assertEqual((up_w["width"], up_w["height"]), (160, 120))

        # 4) Unsupported / corrupt upload rejected with 400
        ct_bad, mp_bad = _multipart_file_body("file", "bad.pdf", "application/pdf", b"%PDF-1.7 fake")
        st_bad, _, raw_bad = _http_req(
            self.port,
            "POST",
            "/api/image-studio/uploads",
            body=mp_bad,
            headers={"Content-Type": ct_bad},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_bad, 400)
        self.assertIn(json.loads(raw_bad)["code"], ("UNSUPPORTED_IMAGE_FORMAT", "CORRUPT_IMAGE"))

        # 5) Media proxy traversal (400) & outside prefix (403) enforcement
        for bad_path in ("", "../secret.png", "image_studio/../channels/knightcore/channel.json", "image_studio\\evil.png"):
            q = urllib.parse.urlencode({"path": bad_path})
            st_t, _, raw_t = _http_req(self.port, "GET", f"/api/image-studio/media?{q}", cookie=self.cookie)
            self.assertEqual(st_t, 400, f"Expected 400 for path={bad_path!r}, got {st_t}")
            self.assertEqual(json.loads(raw_t)["code"], "INVALID_MEDIA_PATH")

        for forb_path in ("channels/knightcore/channel.json", "feeds/catalog.json", "queue/episodes/x.json"):
            q = urllib.parse.urlencode({"path": forb_path})
            st_f, _, raw_f = _http_req(self.port, "GET", f"/api/image-studio/media?{q}", cookie=self.cookie)
            self.assertEqual(st_f, 403, f"Expected 403 for path={forb_path!r}, got {st_f}")
            self.assertEqual(json.loads(raw_f)["code"], "FORBIDDEN_MEDIA_PATH")

    def test_07_jobs_validation_crud_cancel_delete_and_rgba_promote_to_library(self) -> None:
        # 1) Create T2I job (0 refs -> 2048x2048, 40 steps, CFG 1.0, use_kv_cache=True)
        st, _, raw = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={"prompt": 'A neon sign reading "PLATODOOM" in rain'},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st, 200)
        j1 = json.loads(raw)["job"]
        self.assertEqual(j1["mode"], "t2i")
        self.assertEqual((j1["width"], j1["height"]), (2048, 2048))
        self.assertEqual(j1["num_inference_steps"], 40)
        self.assertEqual(j1["true_cfg_scale"], 1.0)
        self.assertTrue(j1["use_kv_cache"])

        # 2) Single-Image Edit referencing existing refs/people/hero_knight.png + match_image_1
        st2, _, raw2 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "Replace the armor with brushed obsidian steel",
                "references": [{"gcs_object_path": "refs/people/hero_knight.png", "source_kind": "library_ref"}],
                "aspect_ratio_spec": "match_image_1",
                "resolution_tier": "2k",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st2, 200)
        j2 = json.loads(raw2)["job"]
        self.assertEqual(j2["mode"], "single_edit")
        self.assertEqual(j2["width"] % 32, 0)
        self.assertEqual(j2["height"] % 32, 0)
        self.assertGreater(j2["height"], j2["width"])  # 64x96 portrait ratio preserved
        self.assertTrue(j2["references"][0]["preview_url"].startswith("/api/image-studio/media?path="))

        # 3) Multi-ref + transparent_background=True wraps effective_prompt cleanly
        st3, _, raw3 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "Have the knight from <image1> hold the glowing blade from <image2>",
                "references": [
                    {"gcs_object_path": "refs/people/hero_knight.png"},
                    {"gcs_object_path": "refs/assets/props/magic_sword.png"},
                ],
                "transparent_background": True,
                "resolution_tier": "1k",
                "aspect_ratio_spec": "16:9",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st3, 200)
        j3 = json.loads(raw3)["job"]
        self.assertEqual(j3["mode"], "multi_ref")
        self.assertEqual((j3["width"], j3["height"]), (1376, 768))
        self.assertTrue(j3["effective_prompt"].startswith("This is an RGBA image with transparency."))
        self.assertTrue(j3["effective_prompt"].endswith("The image has alpha channel and the background is transparent."))
        self.assertEqual(j3["prompt"], "Have the knight from <image1> hold the glowing blade from <image2>")

        # 4) Strict §2 fail-fast validations (400)
        invalid_cases = [
            ({"prompt": "   "}, "EMPTY_PROMPT"),
            ({"prompt": "x", "width": 1000, "height": 1000}, "INVALID_DIMENSIONS"),
            ({"prompt": "x", "true_cfg_scale": 4.0, "negative_prompt": ""}, "INVALID_CFG_CONFIGURATION"),
            (
                {
                    "prompt": "x",
                    "references": [{"gcs_object_path": "refs/people/hero_knight.png"}] * 11,
                },
                "TOO_MANY_REFERENCE_IMAGES",
            ),
            (
                {
                    "prompt": "x",
                    "references": [{"gcs_object_path": "refs/people/hero_knight.png"}] * 4,
                    "condition_resolution": 999,
                },
                "INVALID_CONDITION_RESOLUTION",
            ),
        ]
        for payload, exp_code in invalid_cases:
            bad_st, _, bad_raw = _http_req(
                self.port, "POST", "/api/image-studio/jobs", json_body=payload, cookie=self.cookie, csrf=self.csrf
            )
            self.assertEqual(bad_st, 400, f"Expected 400 {exp_code} for {payload}")
            self.assertEqual(json.loads(bad_raw)["code"], exp_code)

        # Invalid ?limit= fails fast
        lim_st, _, lim_raw = _http_req(self.port, "GET", "/api/image-studio/jobs?limit=abc", cookie=self.cookie)
        self.assertEqual(lim_st, 400)
        self.assertEqual(json.loads(lim_raw)["code"], "INVALID_LIMIT")

        # 5) Cancel queued job -> immediate cancelled + inbox removed (AND verify HTTP/1.1 keep-alive body draining!)
        conn = http.client.HTTPConnection("127.0.0.1", int(self.port), timeout=10)
        try:
            cancel_payload = b"{}"
            conn.request(
                "POST",
                f"/api/image-studio/jobs/{j1['job_id']}/cancel",
                body=cancel_payload,
                headers={
                    "Host": f"127.0.0.1:{self.port}",
                    "Cookie": self.cookie,
                    _CSRF_HEADER_NAME: self.csrf,
                    "Content-Type": "application/json",
                    "Content-Length": str(len(cancel_payload)),
                },
            )
            r1 = conn.getresponse()
            c_st, c_raw = r1.status, r1.read()
            self.assertEqual(c_st, 200)
            # Reuse the exact same HTTP/1.1 keep-alive TCP connection immediately
            conn.request(
                "GET",
                "/api/image-studio/status",
                headers={"Host": f"127.0.0.1:{self.port}", "Cookie": self.cookie},
            )
            r2 = conn.getresponse()
            self.assertEqual(r2.status, 200, "Keep-alive socket corrupted after POST /cancel!")
            r2.read()
        finally:
            conn.close()
        c_body = json.loads(c_raw)
        self.assertTrue(c_body["cancelled_immediately"])
        self.assertEqual(c_body["job"]["status"], "cancelled")
        self.assertIsNone(self.gcs_state.read_json(f"image_studio/inbox/{j1['job_id']}.json"))

        # 5b) Cancel running job -> sets cancel_requested=True without immediate cancel
        j2_doc = self.gcs_state.read_json(f"image_studio/jobs/{j2['job_id']}/job.json")
        assert j2_doc is not None
        j2_doc["status"] = "running"
        self.gcs_state.seed_json(f"image_studio/jobs/{j2['job_id']}/job.json", j2_doc)
        c_run_st, _, c_run_raw = _http_req(
            self.port,
            "POST",
            f"/api/image-studio/jobs/{j2['job_id']}/cancel",
            json_body={},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(c_run_st, 200)
        c_run = json.loads(c_run_raw)
        self.assertFalse(c_run["cancelled_immediately"])
        self.assertTrue(c_run["job"]["cancel_requested"])
        self.assertEqual(c_run["job"]["status"], "running")

        # 6) Simulate Colab worker completing j3 with a genuine lossless RGBA PNG output
        out_rgba = _make_png(128, 128, color_type=6)
        out_path = f"image_studio/jobs/{j3['job_id']}/outputs/out_00.png"
        self.gcs_state.seed(out_path, out_rgba, content_type="image/png")
        j3_doc = self.gcs_state.read_json(f"image_studio/jobs/{j3['job_id']}/job.json")
        assert j3_doc is not None
        j3_doc["status"] = "completed"
        j3_doc["outputs"] = [
            {
                "index": 0,
                "filename": "out_00.png",
                "gcs_object_path": out_path,
                "width": 128,
                "height": 128,
                "size_bytes": len(out_rgba),
                "has_alpha": True,
                "seed_used": j3["seed"],
            }
        ]
        self.gcs_state.seed_json(f"image_studio/jobs/{j3['job_id']}/job.json", j3_doc)

        # Cancelling completed job -> 409 JOB_ALREADY_TERMINAL
        c_term_st, _, c_term_raw = _http_req(
            self.port,
            "POST",
            f"/api/image-studio/jobs/{j3['job_id']}/cancel",
            json_body={},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(c_term_st, 409)
        self.assertEqual(json.loads(c_term_raw)["code"], "JOB_ALREADY_TERMINAL")

        # GET list returns enriched outputs with preview_url & download_url
        list_st, _, list_raw = _http_req(self.port, "GET", "/api/image-studio/jobs?limit=20", cookie=self.cookie)
        self.assertEqual(list_st, 200)
        listed_jobs = json.loads(list_raw)["jobs"]
        found_j3 = next(j for j in listed_jobs if j["job_id"] == j3["job_id"])
        self.assertTrue(found_j3["outputs"][0]["preview_url"].startswith("/api/image-studio/media?path="))
        self.assertIn("&download=1", found_j3["outputs"][0]["download_url"])

        # 7) Promote RGBA output server-side to refs/assets/weapons/crystal_blade.png
        p_st, _, p_raw = _http_req(
            self.port,
            "POST",
            f"/api/image-studio/jobs/{j3['job_id']}/promote",
            json_body={
                "output_index": 0,
                "category": "assets",
                "asset_subfolder": "weapons",
                "filename": "crystal_blade.png",
                "conflict_policy": "replace",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(p_st, 200)
        prom = json.loads(p_raw)
        self.assertEqual(prom["destination_gcs_path"], "refs/assets/weapons/crystal_blade.png")
        self.assertTrue(prom["has_alpha"])
        self.assertEqual(self.gcs_state.read_bytes("refs/assets/weapons/crystal_blade.png"), out_rgba)

        # Verify promoted PNG immediately shows up in Reference Library API (`GET /api/files`)
        f_st, _, f_raw = _http_req(
            self.port, "GET", "/api/files?include_asset_subfolders=1", cookie=self.cookie
        )
        self.assertEqual(f_st, 200)
        files_body = json.loads(f_raw)
        asset_paths = [it["object_path"] for it in files_body["categories"]["assets"]]
        self.assertIn("refs/assets/weapons/crystal_blade.png", asset_paths)

        # 8) Delete job j3 -> removes job outputs, NEVER deletes promoted refs/ file!
        d_st, _, d_raw = _http_req(
            self.port,
            "DELETE",
            f"/api/image-studio/jobs/{j3['job_id']}",
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(d_st, 200)
        self.assertGreaterEqual(json.loads(d_raw)["deleted_count"], 2)
        self.assertIsNone(self.gcs_state.read_bytes(out_path))
        self.assertEqual(self.gcs_state.read_bytes("refs/assets/weapons/crystal_blade.png"), out_rgba)

    def test_08_rendered_studio_html_image_tab_markers_and_valid_single_script(self) -> None:
        html = _render_studio_html("csrf-part2", 8765)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1)

        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(scripts[0])
            js_path = tf.name
        try:
            res = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"JS syntax error:\n{res.stderr}")
        finally:
            os.unlink(js_path)

        required_dom_ids = [
            'id="wsTabImageStudio"',
            'id="imageStudioView"',
            'id="imgSessionBar"',
            'id="imgSessionStatusPill"',
            'id="imgLicensePill"',
            'id="imgIdleTimeoutSelect"',
            'id="imgBootOpenColabBtn"',
            'id="imgBootAutorunBtn"',
            'id="imgDownloadNotebookLink"',
            'id="imgShutdownGpuBtn"',
            'id="imgStopAutorunBtn"',
            'id="imgRefTrayPanel"',
            'id="imgRefSlotsList"',
            'id="imgToggleLibPickerBtn"',
            'id="imgLibPickerDrawer"',
            'id="imgUploadDropzone"',
            'id="imgModeHint"',
            'id="imgPromptInput"',
            'id="imgTier2kBtn"',
            'id="imgTier1kBtn"',
            'id="imgAspectSelect"',
            'id="imgTransparentCheck"',
            'id="imgNumImagesSelect"',
            'id="imgSeedInput"',
            'id="imgAdvancedDrawer"',
            'id="imgStepsInput"',
            'id="imgCfgScaleInput"',
            'id="imgNegativePromptInput"',
            'id="imgConditionResSelect"',
            'id="imgSubmitBtn"',
            'id="imgActiveJobBanner"',
            'id="imgCancelActiveJobBtn"',
            'id="imgJobsList"',
            'id="imgLightboxModal"',
            'id="imgPromoteModal"',
        ]
        for marker in required_dom_ids:
            self.assertIn(marker, html, f"Missing required Image Studio UI marker: {marker}")

        # Verify zero FS-034 banned phrase leakage
        self.assertNotIn("PNG · JPEG · WebP", html)

    def test_09_unconfigured_gcs_jobs_and_status_return_clean_200(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fs037_p2_unconf_") as td:
            unconf_env = {**os.environ, "PLATODOOM_HOME": td}
            unconf_env.pop("PLATODOOM_GCS_BUCKET", None)
            srv = FilmsLocalServer(port=0, env=unconf_env, config={})
            srv.start()
            try:
                ck = f"{_SESSION_COOKIE_NAME}={srv.session_cookie_token}"
                st1, _, raw1 = _http_req(srv.port, "GET", "/api/image-studio/status", cookie=ck)
                self.assertEqual(st1, 200)
                b1 = json.loads(raw1)
                self.assertTrue(b1["ok"])
                self.assertFalse(b1["configured"])
                self.assertEqual(b1["state"], "offline")

                st2, _, raw2 = _http_req(srv.port, "GET", "/api/image-studio/jobs", cookie=ck)
                self.assertEqual(st2, 200)
                b2 = json.loads(raw2)
                self.assertTrue(b2["ok"])
                self.assertFalse(b2["configured"])
                self.assertEqual(b2["jobs"], [])
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
