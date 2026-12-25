"""
End-to-end verification of Option A Google Drive Notebook-Shell Sync for PLATODOOM // FILMS:
  - Real loopback HTTP Drive v3 + OAuth token server verifying multipart create, in-place PATCH
    replace, per-episode Drive file isolation, `application/vnd.google.colaboratory` MIME type,
    and real `https://colab.research.google.com/drive/<file_id>` URLs (zero `#create=true`).
  - Strict scope validation (`drive.readonly` skipped/rejected), atomic `0o600` OAuth refresh,
    and fail-fast `DRIVE_AUTH_REQUIRED` with `download_url` preserved in error details.
  - Full Ref2VA (`realism_30step`), Character Swap, and autorun isolation (zero Drive API calls on
    `mode="autorun"`), plus GCS fallback on `/api/channels/<cid>/notebooks/...` downloads.
  - OAuth callback workspace preservation (`return_ws`/`return_channel`) and readonly refresh guard.
"""

from __future__ import annotations

import http.cookiejar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Mapping, Optional, Tuple
import unittest
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class _LoopbackDriveAndOAuthServer:
    """Real loopback HTTP server implementing Google Drive v3 (files + multipart/media upload) & OAuth refresh."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.folders: Dict[str, Dict[str, Any]] = {}
        self.files: Dict[str, Dict[str, Any]] = {}
        self.requests: List[Tuple[str, str]] = []
        self.next_id = 1
        self.refresh_mode = "ok"  # "ok" | "invalid_grant" | "readonly_scope"
        self.require_token: Optional[str] = None
        self.token_counter = 0

        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:  # pragma: no cover
                return

            def _send_json(self, code: int, payload: Mapping[str, Any]) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _read_body(self) -> bytes:
                cl = int(self.headers.get("Content-Length") or 0)
                return self.rfile.read(cl) if cl > 0 else b""

            def _check_auth(self) -> bool:
                auth = str(self.headers.get("Authorization") or "")
                if not auth.startswith("Bearer "):
                    self._send_json(401, {"error": {"code": 401, "message": "Invalid Credentials"}})
                    return False
                tok = auth[7:].strip()
                if owner.require_token and tok != owner.require_token:
                    self._send_json(401, {"error": {"code": 401, "message": "Invalid Credentials"}})
                    return False
                return True

            def do_GET(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                with owner.lock:
                    owner.requests.append(("GET", parsed.path))
                if parsed.path == "/drive/v3/about":
                    if not self._check_auth():
                        return
                    self._send_json(200, {"user": {"emailAddress": "tester@example.com", "displayName": "Tester"}})
                    return
                if parsed.path == "/drive/v3/files":
                    if not self._check_auth():
                        return
                    qs = urllib.parse.parse_qs(parsed.query)
                    q = (qs.get("q") or [""])[0]
                    name_m = re.search(r"name\s*=\s*'([^']+)'", q)
                    parent_m = re.search(r"'([^']+)'\s+in\s+parents", q)
                    is_folder_q = "application/vnd.google-apps.folder" in q
                    target_name = name_m.group(1) if name_m else ""
                    target_parent = parent_m.group(1) if parent_m else ""

                    matches = []
                    with owner.lock:
                        pool = owner.folders if is_folder_q else owner.files
                        for rec in pool.values():
                            if target_name and rec["name"] != target_name:
                                continue
                            if target_parent and target_parent not in rec.get("parents", []):
                                continue
                            matches.append(
                                {
                                    "id": rec["id"],
                                    "name": rec["name"],
                                    "size": str(len(rec.get("content", b""))),
                                    "mimeType": rec["mimeType"],
                                    "modifiedTime": rec["modifiedTime"],
                                    "webViewLink": f"https://drive.google.com/file/d/{rec['id']}/view",
                                }
                            )
                    self._send_json(200, {"files": matches})
                    return
                self._send_json(404, {"error": "not_found"})

            def do_POST(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                raw = self._read_body()
                with owner.lock:
                    owner.requests.append(("POST", parsed.path))

                if parsed.path == "/oauth2/token":
                    form = urllib.parse.parse_qs(raw.decode("utf-8"))
                    grant = (form.get("grant_type") or [""])[0]
                    if grant == "authorization_code":
                        self._send_json(
                            200,
                            {
                                "access_token": "oauth_fresh_write_token",
                                "expires_in": 3600,
                                "scope": "https://www.googleapis.com/auth/drive.file",
                                "token_type": "Bearer",
                            },
                        )
                        return
                    if owner.refresh_mode == "invalid_grant":
                        self._send_json(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
                        return
                    with owner.lock:
                        owner.token_counter += 1
                        tok_val = f"refreshed_access_tok_{owner.token_counter}"
                        owner.require_token = tok_val
                    scope = (
                        "https://www.googleapis.com/auth/drive.readonly"
                        if owner.refresh_mode == "readonly_scope"
                        else "https://www.googleapis.com/auth/drive.file"
                    )
                    self._send_json(
                        200,
                        {
                            "access_token": tok_val,
                            "expires_in": 3600,
                            "scope": scope,
                            "token_type": "Bearer",
                        },
                    )
                    return

                if parsed.path == "/drive/v3/files":
                    if not self._check_auth():
                        return
                    meta = json.loads(raw.decode("utf-8"))
                    with owner.lock:
                        fid = f"folder_{owner.next_id}"
                        owner.next_id += 1
                        rec = {
                            "id": fid,
                            "name": str(meta.get("name") or ""),
                            "mimeType": str(meta.get("mimeType") or ""),
                            "parents": list(meta.get("parents") or ["root"]),
                            "modifiedTime": "2026-12-11T21:30:00Z",
                            "content": b"",
                        }
                        owner.folders[fid] = rec
                    self._send_json(200, {"id": fid, "name": rec["name"]})
                    return

                if parsed.path == "/upload/drive/v3/files":
                    if not self._check_auth():
                        return
                    ctype = str(self.headers.get("Content-Type") or "")
                    bm = re.search(r"boundary=([^\s;]+)", ctype)
                    if not bm:
                        self._send_json(400, {"error": "missing_boundary"})
                        return
                    boundary = ("--" + bm.group(1)).encode("utf-8")
                    parts = [p for p in raw.split(boundary) if p and p not in (b"--\r\n", b"--", b"\r\n")]
                    meta_part = parts[0].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n")
                    media_part = parts[1].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n")
                    meta = json.loads(meta_part.decode("utf-8"))
                    with owner.lock:
                        fid = f"nb_file_{owner.next_id}"
                        owner.next_id += 1
                        rec = {
                            "id": fid,
                            "name": str(meta.get("name") or ""),
                            "mimeType": str(meta.get("mimeType") or ""),
                            "parents": list(meta.get("parents") or []),
                            "modifiedTime": "2026-12-11T21:30:01Z",
                            "content": media_part,
                        }
                        owner.files[fid] = rec
                    self._send_json(
                        200,
                        {
                            "id": fid,
                            "name": rec["name"],
                            "size": str(len(media_part)),
                            "mimeType": rec["mimeType"],
                            "modifiedTime": rec["modifiedTime"],
                            "webViewLink": f"https://drive.google.com/file/d/{fid}/view",
                        },
                    )
                    return

                self._send_json(404, {"error": "not_found"})

            def do_PATCH(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                raw = self._read_body()
                with owner.lock:
                    owner.requests.append(("PATCH", parsed.path))
                if not self._check_auth():
                    return
                m = re.fullmatch(r"/upload/drive/v3/files/([^/]+)", parsed.path)
                if not m:
                    self._send_json(404, {"error": "not_found"})
                    return
                fid = urllib.parse.unquote(m.group(1))
                with owner.lock:
                    rec = owner.files.get(fid)
                    if not rec:
                        self._send_json(404, {"error": "file_not_found"})
                        return
                    rec["content"] = raw
                    rec["modifiedTime"] = "2026-12-11T21:31:00Z"
                self._send_json(
                    200,
                    {
                        "id": fid,
                        "name": rec["name"],
                        "size": str(len(raw)),
                        "mimeType": rec["mimeType"],
                        "modifiedTime": rec["modifiedTime"],
                        "webViewLink": f"https://drive.google.com/file/d/{fid}/view",
                    },
                )

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    @property
    def drive_api_base(self) -> str:
        return f"http://127.0.0.1:{self.port}/drive/v3"

    @property
    def drive_upload_api_base(self) -> str:
        return f"http://127.0.0.1:{self.port}/upload/drive/v3"

    @property
    def token_uri(self) -> str:
        return f"http://127.0.0.1:{self.port}/oauth2/token"

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2.0)


class _InMemoryGCSStore:
    """Minimal in-memory GCS store compatible with ChannelGCSStore and FilmsLocalServer."""

    def __init__(self, bucket: str = "platodoom-test-bucket", project_id: str = "986841091516") -> None:
        self.bucket = bucket
        self.project_id = project_id
        self.objects: Dict[str, Tuple[bytes, str, int]] = {}
        self._gen = 1

    def require_bucket(self) -> str:
        return self.bucket

    def put_bytes(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        conflict_policy: str = "replace",
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        _ = (conflict_policy, custom_metadata)
        self._gen += 1
        self.objects[object_path] = (bytes(data), content_type, self._gen)
        return {
            "object_path": object_path,
            "gcs_uri": f"gs://{self.bucket}/{object_path}",
            "size": len(data),
            "generation": str(self._gen),
            "content_type": content_type,
        }

    def put_json(self, object_path: str, payload: Any, **kwargs: Any) -> Dict[str, Any]:
        _ = kwargs
        raw = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        return self.put_bytes(object_path, raw, content_type="application/json")

    def get_bytes(self, object_path: str) -> bytes:
        if object_path not in self.objects:
            raise FileNotFoundError(object_path)
        return self.objects[object_path][0]

    def get_json(self, object_path: str, *, default: Any = None) -> Tuple[Any, Optional[str]]:
        if object_path not in self.objects:
            return default, None
        raw, _ct, gen = self.objects[object_path]
        return json.loads(raw.decode("utf-8")), str(gen)

    def head_object(self, object_path: str) -> Optional[Dict[str, Any]]:
        if object_path not in self.objects:
            return None
        raw, ct, gen = self.objects[object_path]
        return {"name": object_path, "size": len(raw), "contentType": ct, "generation": str(gen)}

    def list_objects(self, prefix: str = "", *, delimiter: Optional[str] = None, **kwargs: Any) -> Dict[str, Any]:
        _ = kwargs
        items = []
        prefixes = set()
        for k, (raw, ct, gen) in sorted(self.objects.items()):
            if not k.startswith(prefix):
                continue
            rest = k[len(prefix) :]
            if delimiter and delimiter in rest:
                prefixes.add(prefix + rest.split(delimiter, 1)[0] + delimiter)
                continue
            items.append(
                {
                    "name": Path(k).name,
                    "object_path": k,
                    "size": len(raw),
                    "content_type": ct,
                    "contentType": ct,
                    "generation": str(gen),
                    "updated": "2026-12-11T21:30:00Z",
                }
            )
        return {"items": items, "prefixes": sorted(prefixes)}


class TestColabDriveNotebookSync(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_drive_sync_test_"))
        self.drive_srv = _LoopbackDriveAndOAuthServer()
        import platodoom.films_colab as fc

        with fc._DRIVE_FOLDER_LOCK:
            fc._DRIVE_FOLDER_CACHE.clear()
        with fc._DRIVE_AUTH_FAILURE_LOCK:
            fc._DRIVE_AUTH_FAILURE_CACHE.clear()

    def tearDown(self) -> None:
        self.drive_srv.close()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _write_token(self, path: Path, payload: Mapping[str, Any]) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_01_drive_sync_creates_folder_and_uploads_then_replaces_in_place(self) -> None:
        from platodoom.films_colab import (
            DRIVE_COLAB_LAUNCHERS_FOLDER_NAME,
            DRIVE_NOTEBOOK_MIME_TYPE,
            sync_notebook_shell_to_drive,
        )

        plato_home = self.tmp_dir / "plato_home"
        self.drive_srv.require_token = "live_write_access_tok"
        self._write_token(
            plato_home / "films_google_token.json",
            {
                "access_token": "live_write_access_tok",
                "refresh_token": "r_tok",
                "scope": "https://www.googleapis.com/auth/drive.file",
                "expires_at": time.time() + 3600,
                "user_email": "tester@example.com",
            },
        )
        env = {
            "PLATODOOM_HOME": str(plato_home),
            "PLATODOOM_FILMS_DRIVE_API_BASE": self.drive_srv.drive_api_base,
            "PLATODOOM_FILMS_DRIVE_UPLOAD_API_BASE": self.drive_srv.drive_upload_api_base,
        }

        nb_v1 = json.dumps({"nbformat": 4, "cells": [{"cell_type": "code", "source": ["EPISODE_ID = 'ep_1'\n"]}]}).encode("utf-8")
        res1 = sync_notebook_shell_to_drive(nb_v1, drive_filename="MiniMax_H3_Episode_Engine__knightcore__ep_1.ipynb", env=env)
        self.assertEqual(res1["mode"], "create")
        self.assertEqual(res1["folder_name"], DRIVE_COLAB_LAUNCHERS_FOLDER_NAME)
        self.assertEqual(res1["mime_type"], DRIVE_NOTEBOOK_MIME_TYPE)
        self.assertEqual(res1["colab_url"], f"https://colab.research.google.com/drive/{res1['file_id']}")
        self.assertNotIn("#create=true", res1["colab_url"])
        self.assertEqual(self.drive_srv.files[res1["file_id"]]["content"], nb_v1)

        # Second sync for same episode updates in place (PATCH) with zero duplicates
        nb_v2 = json.dumps({"nbformat": 4, "cells": [{"cell_type": "code", "source": ["EPISODE_ID = 'ep_1'\nREROLL_CLIP = 2\n"]}]}).encode("utf-8")
        res2 = sync_notebook_shell_to_drive(nb_v2, drive_filename="MiniMax_H3_Episode_Engine__knightcore__ep_1.ipynb", env=env)
        self.assertEqual(res2["mode"], "replace")
        self.assertEqual(res2["file_id"], res1["file_id"])
        self.assertEqual(self.drive_srv.files[res1["file_id"]]["content"], nb_v2)

        # Different episode gets a distinct Drive file_id so two Colab tabs never conflict on auto-save
        nb_ep2 = json.dumps({"nbformat": 4, "cells": [{"cell_type": "code", "source": ["EPISODE_ID = 'ep_2'\n"]}]}).encode("utf-8")
        res3 = sync_notebook_shell_to_drive(nb_ep2, drive_filename="MiniMax_H3_Episode_Engine__knightcore__ep_2.ipynb", env=env)
        self.assertEqual(res3["mode"], "create")
        self.assertNotEqual(res3["file_id"], res1["file_id"])
        self.assertEqual(len(self.drive_srv.folders), 1)
        self.assertEqual(len(self.drive_srv.files), 2)

    def test_02_readonly_token_rejected_and_expired_token_refreshes_atomically(self) -> None:
        from platodoom.films import FilmsError
        from platodoom.films_colab import inspect_colab_drive_auth_status, sync_notebook_shell_to_drive

        plato_home = self.tmp_dir / "plato_home_ro"
        fake_home = self.tmp_dir / "user_home"
        self._write_token(
            plato_home / "films_google_token.json",
            {
                "access_token": "ro_tok",
                "refresh_token": "ro_refresh",
                "scope": "https://www.googleapis.com/auth/drive.readonly",
                "expires_at": time.time() + 3600,
                "user_email": "tester@example.com",
            },
        )
        env_only_ro = {
            "PLATODOOM_HOME": str(plato_home),
            "HOME": str(fake_home),
            "PLATODOOM_FILMS_DRIVE_API_BASE": self.drive_srv.drive_api_base,
            "PLATODOOM_FILMS_DRIVE_UPLOAD_API_BASE": self.drive_srv.drive_upload_api_base,
        }
        st_ro = inspect_colab_drive_auth_status(env=env_only_ro)
        self.assertFalse(st_ro["ready"])
        self.assertIn("drive.readonly", str(st_ro["reason"]))

        with self.assertRaises(FilmsError) as ctx_ro:
            sync_notebook_shell_to_drive(b'{"nbformat": 4, "cells": []}', drive_filename="test.ipynb", env=env_only_ro)
        self.assertEqual(ctx_ro.exception.code, "DRIVE_AUTH_REQUIRED")
        self.assertEqual(ctx_ro.exception.status_code, 401)

        # Now add an expired `~/.mcp-colab/token.json` with write scope + valid refresh token -> refreshes atomically (0600)
        mcp_tok = self._write_token(
            fake_home / ".mcp-colab" / "token.json",
            {
                "token": "stale_tok",
                "refresh_token": "valid_refresh_tok",
                "client_id": "cid_test",
                "client_secret": "csec_test",
                "token_uri": self.drive_srv.token_uri,
                "scopes": ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/drive.file"],
                "expiry": "2026-11-28T00:00:00.000000Z",
                "account": "tester@example.com",
            },
        )
        res = sync_notebook_shell_to_drive(b'{"nbformat": 4, "cells": []}', drive_filename="refreshed.ipynb", env=env_only_ro)
        self.assertTrue(res["colab_url"].startswith("https://colab.research.google.com/drive/"))
        self.assertEqual(stat.S_IMODE(mcp_tok.stat().st_mode), 0o600)
        persisted = json.loads(mcp_tok.read_text(encoding="utf-8"))
        self.assertEqual(persisted["token"], "refreshed_access_tok_1")

        # Now test invalid_grant caching: expires -> refresh returns 400 invalid_grant -> status flips to ready=False
        self.drive_srv.refresh_mode = "invalid_grant"
        persisted["expiry"] = "2026-11-28T00:00:00.000000Z"
        mcp_tok.write_text(json.dumps(persisted), encoding="utf-8")
        with self.assertRaises(FilmsError) as ctx_revoked:
            sync_notebook_shell_to_drive(b'{"nbformat": 4, "cells": []}', drive_filename="revoked.ipynb", env=env_only_ro)
        self.assertEqual(ctx_revoked.exception.code, "DRIVE_AUTH_REQUIRED")
        st_after = inspect_colab_drive_auth_status(env=env_only_ro)
        self.assertFalse(st_after["ready"])
        self.assertIn("invalid_grant", str(st_after["reason"]))

    def test_03_live_films_server_open_tab_drive_sync_autorun_isolation_and_gcs_download_fallback(self) -> None:
        from platodoom.channels import ChannelGCSStore
        from platodoom.films import FilmsLocalServer
        from platodoom.films_colab import stop_episode_colab_autorun

        plato_home = self.tmp_dir / "studio_home"
        env = {
            "PLATODOOM_HOME": str(plato_home),
            "PLATODOOM_RUNTIME_ROOT": str(REPO_ROOT),
            "PLATODOOM_FILMS_DRIVE_API_BASE": self.drive_srv.drive_api_base,
            "PLATODOOM_FILMS_DRIVE_UPLOAD_API_BASE": self.drive_srv.drive_upload_api_base,
        }
        gcs = _InMemoryGCSStore()
        gcs.put_bytes("refs/people/knight_a.png", b"\x89PNG\r\n\x1a\nfake", content_type="image/png")
        gcs.put_bytes("refs/videos/perf.mp4", b"\x00\x00\x00\x18ftypmp42", content_type="video/mp4")
        ch_store = ChannelGCSStore(gcs, env=env)

        autorun_calls: List[Dict[str, Any]] = []

        def _fake_autorun_worker(run_id: str, cancel_ev: threading.Event, staged: Mapping[str, Any], **_: Any) -> None:
            _ = (run_id, cancel_ev)
            autorun_calls.append(dict(staged))

        server = FilmsLocalServer(
            port=0,
            config={"storage": {"gcs_bucket": gcs.bucket, "gcs_project_id": gcs.project_id}},
            env=env,
            gcs_store=gcs,
            colab_worker_fn=_fake_autorun_worker,
        )
        server._get_gcs_status = lambda probe_remote=False: {  # type: ignore[method-assign]
            "configured": True,
            "ready": True,
            "bucket": gcs.bucket,
            "project_id": gcs.project_id,
        }
        server._get_channel_store = lambda: ch_store  # type: ignore[method-assign]
        server.start()
        try:
            jar = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            with opener.open(server.launch_url, timeout=5.0) as resp:
                self.assertEqual(resp.status, 200)
                studio_html = resp.read().decode("utf-8")
            # FS-034 §2.2 / §4.2: Static runner panels retired; unified Connect Google Drive control preserved.
            self.assertIn('id="connectDriveColabBtn"', studio_html)
            self.assertIn("Connect Google Drive", studio_html)
            self.assertNotIn('id="kcColabRunPanel"', studio_html)
            self.assertNotIn('id="swapColabRunPanel"', studio_html)
            self.assertNotIn('id="kcConnectDriveColabBtn"', studio_html)
            self.assertNotIn('id="swapConnectDriveColabBtn"', studio_html)
            self.assertNotIn('id="batchConnectDriveColabBtn"', studio_html)

            def _req(method: str, path: str, body: Optional[Mapping[str, Any]] = None) -> Tuple[int, Any]:
                url = f"http://127.0.0.1:{server.port}{path}"
                data = json.dumps(body).encode("utf-8") if body is not None else None
                headers = {
                    "Host": f"127.0.0.1:{server.port}",
                    "Origin": f"http://127.0.0.1:{server.port}",
                    "X-Platodoom-CSRF": server.csrf_token,
                }
                if data is not None:
                    headers["Content-Type"] = "application/json"
                req = urllib.request.Request(url, data=data, headers=headers, method=method)
                try:
                    with opener.open(req, timeout=5.0) as r:
                        raw = r.read()
                        if "application/json" in (r.headers.get("Content-Type") or ""):
                            return r.status, json.loads(raw.decode("utf-8"))
                        return r.status, raw
                except urllib.error.HTTPError as e:
                    try:
                        raw = e.read()
                        return e.code, json.loads(raw.decode("utf-8"))
                    finally:
                        e.close()

            # 1) Status reports colab_drive_auth.ready == False before Drive write token exists
            st_code, status_res = _req("GET", "/api/status")
            self.assertEqual(st_code, 200)
            self.assertFalse(status_res["colab_drive_auth"]["ready"])

            ep_draft = {
                "episode_id": "ep_20261211_test_01",
                "aspect_ratio": "9:16",
                "video_spec": {"aspect_ratio": "9:16", "width": 768, "height": 1344},
                "clips": [
                    {
                        "clip_index": 1,
                        "prompt": "summary:\n[reference generation] Stylized knight enters an arcade.",
                        "references": [
                            {
                                "slot": 1,
                                "kind": "person",
                                "object_path": "refs/people/knight_a.png",
                                "drive_name": "knight_a.png",
                            }
                        ],
                    }
                ],
            }

            # 2) open_tab without Drive write token FAILS FAST with 401 DRIVE_AUTH_REQUIRED (never #create=true!)
            #    while still preserving published episode + download_url in error details
            st_code, err_res = _req(
                "POST",
                "/api/channels/knightcore/colab/launch",
                {"mode": "open_tab", "render_profile": "realism_30step", "publish_first": True, "episode": ep_draft},
            )
            self.assertEqual(st_code, 401)
            self.assertEqual(err_res["code"], "DRIVE_AUTH_REQUIRED")
            self.assertTrue(err_res["details"]["published"])
            dl_url = err_res["details"]["download_url"]
            self.assertTrue(dl_url.startswith("/api/channels/knightcore/notebooks/ep_20261211_test_01/"))

            # Verify GCS fallback on notebook download when local staged file is deleted
            local_staged = Path(err_res["details"]["local_notebook_path"])
            self.assertTrue(local_staged.is_file())
            local_staged.unlink()
            st_code, dl_bytes = _req("GET", dl_url)
            self.assertEqual(st_code, 200)
            parsed_dl = json.loads(dl_bytes.decode("utf-8"))
            self.assertGreaterEqual(len(parsed_dl["cells"]), 6)

            # 3) autorun succeeds with ZERO Drive API calls even when no Drive token exists
            drive_req_before = len(self.drive_srv.requests)
            st_code, auto_res = _req(
                "POST",
                "/api/channels/knightcore/colab/launch",
                {"mode": "autorun", "render_profile": "realism_30step", "publish_first": False, "episode_id": "ep_20261211_test_01"},
            )
            self.assertEqual(st_code, 200)
            self.assertEqual(len(self.drive_srv.requests), drive_req_before)
            self.assertEqual(auto_res["colab_url"], "")
            stop_episode_colab_autorun(wait_sec=1.0)

            # 4) Provision valid drive.file token -> open_tab uploads full stamped 7-cell notebook to Drive
            self.drive_srv.require_token = "studio_write_tok"
            self._write_token(
                plato_home / "films_google_token.json",
                {
                    "access_token": "studio_write_tok",
                    "refresh_token": "studio_refresh_tok",
                    "scope": "https://www.googleapis.com/auth/drive.file",
                    "expires_at": time.time() + 3600,
                    "user_email": "tester@example.com",
                },
            )
            st_code, status_ok = _req("GET", "/api/status")
            self.assertEqual(st_code, 200)
            self.assertTrue(status_ok["colab_drive_auth"]["ready"])

            st_code, open_res = _req(
                "POST",
                "/api/channels/knightcore/colab/launch",
                {"mode": "open_tab", "render_profile": "realism_30step", "publish_first": False, "episode_id": "ep_20261211_test_01"},
            )
            self.assertEqual(st_code, 200)
            self.assertTrue(open_res["colab_url"].startswith("https://colab.research.google.com/drive/"))
            self.assertNotIn("#create=true", open_res["colab_url"])
            uploaded_fid = open_res["drive_file_id"]
            uploaded_nb = json.loads(self.drive_srv.files[uploaded_fid]["content"].decode("utf-8"))
            self.assertEqual(len(uploaded_nb["cells"]), 7)
            joined_src = "\n".join(
                "".join(c.get("source") or []) if isinstance(c.get("source"), list) else str(c.get("source") or "")
                for c in uploaded_nb["cells"]
            )
            self.assertIn('GCS_BUCKET = "platodoom-test-bucket"', joined_src)
            self.assertIn('EPISODE_ID = "ep_20261211_test_01"', joined_src)
            self.assertIn("REALISM_LORA_STRENGTH = 0.75", joined_src)

            # 5) Character Swap open_tab also uploads stamped swap notebook to Drive
            swap_job = {
                "job_id": "swap_drive_test_01",
                "execution_mode": "full_swap",
                "source_video": {"object_path": "refs/videos/perf.mp4", "name": "perf.mp4"},
                "character_image": {"object_path": "refs/people/knight_a.png", "name": "knight_a.png"},
                "prompt": "Replace the person in <Video 1> with <Picture 1>.",
            }
            st_code, swap_open = _req(
                "POST",
                "/api/channels/character-swap/colab/launch",
                {"mode": "open_tab", "render_profile": "swap_turbo_8step", "publish_first": True, "job": swap_job},
            )
            self.assertEqual(st_code, 200)
            self.assertTrue(swap_open["colab_url"].startswith("https://colab.research.google.com/drive/"))
            self.assertNotIn("#create=true", swap_open["colab_url"])

            # 6) Channel listings never emit #create=true
            eps = ch_store.list_episodes("knightcore")
            self.assertTrue(eps)
            for ep in eps:
                self.assertNotEqual(ep.get("colab_url"), "https://colab.research.google.com/#create=true")
            swaps = ch_store.list_swap_jobs("character-swap")
            self.assertTrue(swaps)
            for sw in swaps:
                self.assertNotEqual(sw.get("colab_url"), "https://colab.research.google.com/#create=true")
        finally:
            stop_episode_colab_autorun(wait_sec=1.0)
            server.stop()

    def test_04_oauth_callback_preserves_workspace_and_blocks_readonly_refresh_inheritance(self) -> None:
        from platodoom.films import FilmsAuthManager

        plato_home = self.tmp_dir / "oauth_home"
        self._write_token(
            plato_home / "films_google_token.json",
            {
                "access_token": "old_ro_access",
                "refresh_token": "old_ro_refresh_must_not_be_inherited",
                "scope": "https://www.googleapis.com/auth/drive.readonly",
                "expires_at": time.time() + 3600,
                "user_email": "tester@example.com",
            },
        )
        env = {
            "PLATODOOM_HOME": str(plato_home),
            "PLATODOOM_FILMS_GOOGLE_CLIENT_ID": "test_client_id",
            "PLATODOOM_FILMS_GOOGLE_CLIENT_SECRET": "test_client_secret",
        }
        mgr = FilmsAuthManager(
            env=env,
            token_uri=self.drive_srv.token_uri,
            drive_api_base=self.drive_srv.drive_api_base,
        )
        self.drive_srv.require_token = "oauth_fresh_write_token"
        started = mgr.start_oauth_flow(
            "http://127.0.0.1:9999/auth/callback",
            return_ws="channels",
            return_channel="knightcore",
        )
        cb = mgr.complete_oauth_callback({"state": started["state"], "code": "auth_code_123"})
        self.assertTrue(cb["ok"])
        self.assertEqual(cb["return_ws"], "channels")
        self.assertEqual(cb["return_channel"], "knightcore")
        saved = json.loads((plato_home / "films_google_token.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["scope"], "https://www.googleapis.com/auth/drive.file")
        self.assertIsNone(saved["refresh_token"])


if __name__ == "__main__":
    unittest.main()
