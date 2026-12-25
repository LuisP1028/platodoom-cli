"""
Comprehensive isolated unit & integration tests for Functional Specification 033 (Run 1 of 3):
  - Operator-safe, reverse-topological, idempotent full generated video wipe (`wipe_all_generated_videos` & CLI)
  - Canonical human video metadata contract (`creator <= 80`, `title <= 140`, `description <= 1000`, blank -> `""`)
  - Single-RTT `FilmsGCSStore.get_json()` & sub-1.5s atomic retroactive editing (`<= 3` GCS JSON writes, `0` media downloads)
  - `{Web Delivery Packaging}` zero auto-tags + watermark re-run preservation
  - Manifest validators, compilers, `FilmsLocalServer`, `WebApiService`, `gemini_compiler`, all 5 Colab notebooks, and `web/`
Zero live GCS calls — all storage operations run against isolated in-memory / loopback fake GCS servers.
"""

from __future__ import annotations

import ast
import copy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Tuple

from platodoom.channels import (
    ChannelGCSStore,
    validate_episode_manifest,
)
from platodoom.character_swap import validate_swap_job_manifest
from platodoom.episode_compiler import compile_verbatim_episode
from platodoom.films import FilmsLocalServer, FilmsValidationError, run_films_cli
from platodoom.gcs_storage import (
    CATALOG_OBJECT_PATH,
    DEFAULT_DISPLAY_CREATOR,
    DEFAULT_DISPLAY_DESCRIPTION,
    FilmsGCSStore,
    GCSStorageError,
    MAX_VIDEO_CREATOR_LEN,
    MAX_VIDEO_DESCRIPTION_LEN,
    MAX_VIDEO_TITLE_LEN,
    _recompute_catalog_channels,
    curate_catalog_video,
    is_technical_or_prompt_title,
    normalize_video_metadata,
    normalize_video_metadata_field,
    package_rendered_video_for_web,
    wipe_all_generated_videos,
)
from platodoom.gemini_compiler import (
    compile_website_custom_scene_submission,
    compile_website_swap_submission,
)
from platodoom.watermark import apply_watermark_on_gcs_object
from platodoom.web_api import WebApiService, WebApiValidationError


REPO_ROOT = Path(__file__).resolve().parent.parent

ALL_FIVE_NOTEBOOKS = [
    "notebooks/MiniMax_H3_Episode_Engine.ipynb",
    "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
    "notebooks/MiniMax_H3_Episode_Batch.ipynb",
    "notebooks/MiniMax_H3_Character_Swap.ipynb",
    "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb",
]


# ---------------------------------------------------------------------------
# Isolated Linearizable Fake GCS HTTP Server (tracks exact op log & RTT headers)
# ---------------------------------------------------------------------------
class _InstrumentedGCSState:
    def __init__(self, bucket: str = "platodoom-films-test", *, emit_gen_header: bool = True) -> None:
        self.bucket = bucket
        self.emit_gen_header = emit_gen_header
        self.lock = threading.Lock()
        self.next_gen = 1000
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []
        self.inject_412_once: Dict[str, int] = {}

    def seed(self, name: str, data: bytes, content_type: str = "application/octet-stream", metadata: Optional[Dict[str, str]] = None) -> str:
        with self.lock:
            self.next_gen += 1
            gen = str(self.next_gen)
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.objects[name] = {
                "bucket": self.bucket,
                "name": name,
                "generation": gen,
                "etag": f'"{gen}"',
                "size": str(len(data)),
                "contentType": content_type,
                "timeCreated": now,
                "updated": now,
                "metadata": dict(metadata or {}),
                "_bytes": bytes(data),
            }
            return gen

    def seed_json(self, name: str, obj: Mapping[str, Any], metadata: Optional[Dict[str, str]] = None) -> str:
        raw = (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        return self.seed(name, raw, content_type="application/json", metadata=metadata)

    def read_json(self, name: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            rec = self.objects.get(name)
            if rec is None:
                return None
            return json.loads(rec["_bytes"].decode("utf-8"))


def _start_instrumented_gcs_server(state: _InstrumentedGCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, obj: Any) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            b_base = f"/storage/v1/b/{state.bucket}"
            o_base = f"{b_base}/o"

            if parsed.path == b_base:
                self._send_json(200, {"kind": "storage#bucket", "name": state.bucket, "cors": []})
                return

            if parsed.path == o_base:
                pfx = qs.get("prefix", [""])[0]
                delim = qs.get("delimiter", [None])[0]
                max_res = int(qs.get("maxResults", ["1000"])[0])
                with state.lock:
                    state.op_log.append(("LIST", pfx, {"delimiter": delim}))
                    names = sorted(k for k in state.objects.keys() if k.startswith(pfx))
                    items = []
                    prefixes = []
                    for nm in names:
                        rest = nm[len(pfx) :]
                        if delim and delim in rest:
                            sub_pfx = pfx + rest.split(delim, 1)[0] + delim
                            if sub_pfx not in prefixes:
                                prefixes.append(sub_pfx)
                            continue
                        rec = state.objects[nm]
                        items.append({k: v for k, v in rec.items() if k != "_bytes"})
                        if len(items) >= max_res:
                            break
                self._send_json(200, {"kind": "storage#objects", "items": items, "prefixes": prefixes})
                return

            if parsed.path.startswith(o_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) + 1 :])
                is_media = qs.get("alt", [""])[0] == "media"
                with state.lock:
                    state.op_log.append(("GET_MEDIA" if is_media else "HEAD", obj_name, {}))
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    if is_media:
                        raw = rec["_bytes"]
                        ctype = rec["contentType"]
                        gen = str(rec["generation"])
                    else:
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                        raw = None
                        gen = str(rec["generation"])
                if raw is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
                    if state.emit_gen_header:
                        self.send_header("x-goog-generation", gen)
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(200, meta)
                return

            self._send_json(404, {"error": {"code": 404, "message": f"Unknown GET {self.path}"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""

            if parsed.path != upload_base:
                self._send_json(404, {"error": {"code": 404, "message": f"Unknown POST {self.path}"}})
                return

            upload_type = qs.get("uploadType", ["media"])[0]
            if_gen = qs.get("ifGenerationMatch", [None])[0]
            name = qs.get("name", [""])[0]
            ctype = self.headers.get("Content-Type", "application/octet-stream")
            custom_meta: Dict[str, str] = {}
            payload_bytes = body

            if upload_type == "multipart":
                m = re.search(r"boundary=([^\s;]+)", ctype)
                boundary = m.group(1).strip('"').encode("ascii") if m else b""
                parts = body.split(b"--" + boundary)
                if len(parts) >= 3:
                    meta_part = parts[1].split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n")
                    meta_json = json.loads(meta_part.decode("utf-8"))
                    name = str(meta_json.get("name") or name)
                    ctype = str(meta_json.get("contentType") or "application/octet-stream")
                    custom_meta = dict(meta_json.get("metadata") or {})
                    data_part = parts[2].split(b"\r\n\r\n", 1)[1]
                    if data_part.endswith(b"\r\n"):
                        data_part = data_part[:-2]
                    payload_bytes = data_part

            with state.lock:
                rem_412 = state.inject_412_once.get(name, 0)
                if rem_412 > 0:
                    state.inject_412_once[name] = rem_412 - 1
                    state.op_log.append(("PUT_412", name, {"if_gen": if_gen}))
                    self._send_json(412, {"error": {"code": 412, "message": "Injected CAS conflict"}})
                    return
                existing = state.objects.get(name)
                cur_gen = str(existing["generation"]) if existing else "0"
                if if_gen is not None and str(if_gen) != cur_gen:
                    state.op_log.append(("PUT_412", name, {"expected": if_gen, "actual": cur_gen}))
                    self._send_json(412, {"error": {"code": 412, "message": f"Precondition Failed {if_gen} != {cur_gen}"}})
                    return
                state.next_gen += 1
                gen = str(state.next_gen)
                now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                rec = {
                    "bucket": state.bucket,
                    "name": name,
                    "generation": gen,
                    "etag": f'"{gen}"',
                    "size": str(len(payload_bytes)),
                    "contentType": ctype,
                    "timeCreated": existing["timeCreated"] if existing else now,
                    "updated": now,
                    "metadata": custom_meta,
                    "_bytes": bytes(payload_bytes),
                }
                state.objects[name] = rec
                snap: Dict[str, Any] = {"size": len(payload_bytes)}
                if name == CATALOG_OBJECT_PATH:
                    parsed_cat = json.loads(payload_bytes.decode("utf-8"))
                    snap["entries_len"] = len(parsed_cat.get("entries") or [])
                state.op_log.append(("PUT", name, snap))
                resp_obj = {k: v for k, v in rec.items() if k != "_bytes"}
            self._send_json(200, resp_obj)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o/"
            if not parsed.path.startswith(o_base):
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            obj_name = urllib.parse.unquote(parsed.path[len(o_base) :])
            with state.lock:
                state.op_log.append(("DELETE", obj_name, {}))
                existed = obj_name in state.objects
                state.objects.pop(obj_name, None)
            if not existed:
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    gcs = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-token"},
    )
    gcs._get_token = lambda force_refresh=False: "fake-token"  # type: ignore[method-assign]
    return srv, base_url, gcs


def _synthesize_tiny_mp4(dest: Path, *, width: int = 320, height: int = 568, duration_sec: float = 1.2) -> Path:
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"testsrc2=size={width}x{height}:rate=24:duration={duration_sec}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={duration_sec}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ac", "2", "-ar", "48000",
        "-movflags", "+faststart", str(dest),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return dest


# ---------------------------------------------------------------------------
# 1. Canonical Metadata Contract & Bounds Tests
# ---------------------------------------------------------------------------
class TestCanonicalVideoMetadataContract(unittest.TestCase):
    def test_normalization_utf8_trim_control_chars_and_blank_empty_string(self) -> None:
        self.assertEqual(DEFAULT_DISPLAY_CREATOR, "Anonymous")
        self.assertEqual(DEFAULT_DISPLAY_DESCRIPTION, "No description available")

        # Blank / None -> "" (never literal fallback string stored in JSON!)
        blank = normalize_video_metadata({"creator": "   \t\n ", "title": None, "description": "  \r\n  "})
        self.assertEqual(blank, {"creator": "", "title": "", "description": ""})

        # UTF-8 + newlines preserved only in description; control chars stripped
        cleaned = normalize_video_metadata(
            {
                "creator": "  Diesel\x00\tKnight ⚔️  ",
                "title": "  Night\nPatrol\x07  ",
                "description": "  Line 1\r\nLine 2\x00\x07\n日本語 🎬  ",
            }
        )
        self.assertEqual(cleaned["creator"], "Diesel Knight ⚔️")
        self.assertEqual(cleaned["title"], "Night Patrol")
        self.assertEqual(cleaned["description"], "Line 1\nLine 2\n日本語 🎬")

    def test_strict_length_bounds_fail_fast_http_400(self) -> None:
        # Exact limits pass
        ok = normalize_video_metadata(
            {
                "creator": "c" * MAX_VIDEO_CREATOR_LEN,
                "title": "t" * MAX_VIDEO_TITLE_LEN,
                "description": "d" * MAX_VIDEO_DESCRIPTION_LEN,
            },
            strict=True,
        )
        self.assertEqual(len(ok["creator"]), 80)
        self.assertEqual(len(ok["title"]), 140)
        self.assertEqual(len(ok["description"]), 1000)

        # +1 char fails fast with HTTP 400
        for field, bad_val in (
            ("creator", "c" * (MAX_VIDEO_CREATOR_LEN + 1)),
            ("title", "t" * (MAX_VIDEO_TITLE_LEN + 1)),
            ("description", "d" * (MAX_VIDEO_DESCRIPTION_LEN + 1)),
        ):
            with self.assertRaises(GCSStorageError) as ctx:
                normalize_video_metadata({field: bad_val}, strict=True)
            self.assertEqual(ctx.exception.status_code, 400)
            self.assertEqual(ctx.exception.code, "INVALID_VIDEO_METADATA")
            self.assertEqual(ctx.exception.details.get("field"), field)

        # Non-string fails fast with HTTP 400
        with self.assertRaises(GCSStorageError) as ctx:
            normalize_video_metadata({"creator": 12345}, strict=True)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_technical_or_prompt_title_detection(self) -> None:
        self.assertTrue(is_technical_or_prompt_title("", video_id="ep_1"))
        self.assertTrue(is_technical_or_prompt_title("ep_20261224071934", video_id="ep_20261224071934"))
        self.assertTrue(is_technical_or_prompt_title("swap_20261223192200"))
        self.assertTrue(is_technical_or_prompt_title("Replace the selected person in <Video 1> with <Picture 1>"))
        self.assertTrue(is_technical_or_prompt_title("[1] kc-seed-13-parking-lot-cart-joust: knights joust"))
        self.assertFalse(is_technical_or_prompt_title("Night Patrol"))
        self.assertFalse(is_technical_or_prompt_title("Neon Jousting Highlights"))


# ---------------------------------------------------------------------------
# 2. Wipe Engine Safety, Reverse-Topological Ordering, Preservation & Idempotency
# ---------------------------------------------------------------------------
class TestWipeAllGeneratedVideos(unittest.TestCase):
    def _seed_realistic_bucket(self, state: _InstrumentedGCSState) -> None:
        # Preserved non-generated studio objects
        state.seed("refs/people/sir_todd.png", b"png-todd", "image/png")
        state.seed("refs/videos/skater.mp4", b"mp4-skater", "video/mp4")
        state.seed("refs/styles/cel.png", b"png-cel", "image/png")
        state.seed("studio_assets/platodoom_logo.png", b"png-logo", "image/png")
        state.seed_json("channels/knightcore/channel.json", {"channel_id": "knightcore", "display_title": "knightcore — Late Night Comedy"})
        state.seed("channels/knightcore/sets/diner.png", b"png-diner", "image/png")
        state.seed("channels/knightcore/music/synth.wav", b"wav-synth", "audio/wav")
        state.seed_json("channels/ice/channel.json", {"channel_id": "ice", "display_title": "Ice-1"})
        state.seed("channels/ice/sets/rink.png", b"png-rink", "image/png")
        state.seed_json("channels/character-swap/channel.json", {"channel_id": "character-swap", "display_title": "character-swap — V1.5"})
        state.seed("channels/character-swap/MiniMax_H3_Character_Swap.ipynb", b'{"cells":[]}', "application/json")

        # Generated episodes & swap jobs (MUST be wiped)
        state.seed_json("channels/knightcore/episodes/ep_001/episode.json", {"episode_id": "ep_001"})
        state.seed_json("channels/knightcore/episodes/ep_001/video_meta.json", {"video_id": "ep_001", "channel_id": "knightcore"})
        state.seed("channels/knightcore/episodes/ep_001/web_ep_001.mp4", b"web-mp4", "video/mp4")
        state.seed("channels/knightcore/episodes/ep_001/poster_ep_001.jpg", b"jpg-poster", "image/jpeg")
        state.seed_json("channels/ice/episodes/ep_ice1/video_meta.json", {"video_id": "ep_ice1", "channel_id": "ice"})
        state.seed("channels/ice/episodes/ep_ice1/master_ep_ice1.mp4", b"ice-mp4", "video/mp4")
        state.seed_json("channels/character-swap/jobs/swap_001/swap_job.json", {"job_id": "swap_001"})
        state.seed_json("channels/character-swap/jobs/swap_001/video_meta.json", {"video_id": "swap_001", "channel_id": "character-swap"})
        state.seed("channels/character-swap/jobs/swap_001/web_swap_001.mp4", b"swap-web", "video/mp4")

        # Populated feeds/catalog.json with stale video-specific poster_path / public_poster_url
        state.seed_json(
            CATALOG_OBJECT_PATH,
            {
                "schema_version": 1,
                "updated_at": "2026-12-24T00:00:00Z",
                "channels": {
                    "knightcore": {
                        "channel_id": "knightcore",
                        "display_title": "knightcore — Late Night Comedy",
                        "video_count": 1,
                        "total_video_count": 1,
                        "poster_path": "channels/knightcore/episodes/ep_001/poster_ep_001.jpg",
                        "public_poster_url": "https://storage.googleapis.com/x/poster_ep_001.jpg",
                    },
                    "ice": {"channel_id": "ice", "display_title": "Ice-1", "video_count": 1, "total_video_count": 1},
                    "character-swap": {
                        "channel_id": "character-swap",
                        "display_title": "character-swap — V1.5",
                        "video_count": 1,
                        "total_video_count": 1,
                    },
                },
                "entries": [
                    {"video_id": "ep_001", "channel_id": "knightcore", "video_kind": "scene"},
                    {"video_id": "ep_ice1", "channel_id": "ice", "video_kind": "scene"},
                    {"video_id": "swap_001", "channel_id": "character-swap", "video_kind": "swap"},
                ],
            },
        )

    def test_dry_run_default_reverse_topological_wipe_preservation_and_idempotency(self) -> None:
        state = _InstrumentedGCSState()
        self._seed_realistic_bucket(state)
        srv, _, gcs = _start_instrumented_gcs_server(state)
        try:
            # 1. Dry-run by default performs ZERO mutations
            state.op_log.clear()
            dry = wipe_all_generated_videos(gcs)
            self.assertTrue(dry["ok"])
            self.assertTrue(dry["dry_run"])
            self.assertFalse(dry["catalog_reset"])
            self.assertEqual(dry["would_delete_count"], 9)
            self.assertEqual(dry["deleted_count"], 0)
            self.assertEqual(dry["catalog_entries_before"], 3)
            self.assertEqual(dry["catalog_entries_after"], 3)
            mutations = [op for op in state.op_log if op[0] in ("PUT", "DELETE")]
            self.assertEqual(mutations, [], "Dry-run MUST perform 0 GCS writes or deletes")

            # 2. Live wipe (confirm_wipe=True) executes reverse-topologically
            state.op_log.clear()
            receipt = wipe_all_generated_videos(gcs, confirm_wipe=True)
            self.assertTrue(receipt["ok"])
            self.assertFalse(receipt["dry_run"])
            self.assertTrue(receipt["catalog_reset"])
            self.assertEqual(receipt["catalog_entries_before"], 3)
            self.assertEqual(receipt["catalog_entries_after"], 0)
            self.assertEqual(receipt["deleted_count"], 9)
            self.assertTrue(receipt["preserved_intact"])
            self.assertEqual(receipt["preserved_counts_before"], receipt["preserved_counts_after"])

            # Verify reverse-topological ordering: feeds/catalog.json PUT with entries=[] happens BEFORE first DELETE
            cat_put_idx = next(
                i for i, op in enumerate(state.op_log)
                if op[0] == "PUT" and op[1] == CATALOG_OBJECT_PATH and op[2].get("entries_len") == 0
            )
            first_del_idx = next(i for i, op in enumerate(state.op_log) if op[0] == "DELETE")
            self.assertLess(cat_put_idx, first_del_idx, "feeds/catalog.json MUST reset BEFORE any object deletion!")

            # Verify 0 objects remain under episodes/ and jobs/
            remaining_gen = [
                k for k in state.objects.keys()
                if "/episodes/" in k or "/jobs/" in k
            ]
            self.assertEqual(remaining_gen, [])

            # Verify catalog reset cleanly with active channels at video_count=0 and ZERO stale posters
            cat_after = state.read_json(CATALOG_OBJECT_PATH)
            self.assertIsNotNone(cat_after)
            self.assertEqual(cat_after["entries"], [])
            self.assertEqual(set(cat_after["channels"].keys()), {"character-swap", "ice", "knightcore"})
            for cid, ch in cat_after["channels"].items():
                self.assertEqual(ch["video_count"], 0)
                self.assertEqual(ch["total_video_count"], 0)
                self.assertNotIn("poster_path", ch)
                self.assertNotIn("public_poster_url", ch)

            # Verify 100% preservation of all non-generated objects
            for must_exist in (
                "refs/people/sir_todd.png",
                "refs/videos/skater.mp4",
                "refs/styles/cel.png",
                "studio_assets/platodoom_logo.png",
                "channels/knightcore/channel.json",
                "channels/knightcore/sets/diner.png",
                "channels/knightcore/music/synth.wav",
                "channels/ice/channel.json",
                "channels/ice/sets/rink.png",
                "channels/character-swap/channel.json",
                "channels/character-swap/MiniMax_H3_Character_Swap.ipynb",
            ):
                self.assertIn(must_exist, state.objects, f"Preserved object missing: {must_exist}")

            # 3. Second wipe run is deterministic idempotent no-op
            second = wipe_all_generated_videos(gcs, confirm_wipe=True)
            self.assertTrue(second["ok"])
            self.assertEqual(second["deleted_count"], 0)
            self.assertEqual(second["catalog_entries_after"], 0)
            self.assertTrue(second["preserved_intact"])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_wipe_strict_allowlist_blocks_unsafe_path_before_any_mutation(self) -> None:
        state = _InstrumentedGCSState()
        self._seed_realistic_bucket(state)
        srv, _, gcs = _start_instrumented_gcs_server(state)
        try:
            orig_list = gcs.list_objects

            def _poisoned_list(prefix: str, **kwargs: Any) -> Dict[str, Any]:
                if prefix == "channels/knightcore/episodes/":
                    return {"items": [{"object_path": "refs/people/sir_todd.png"}], "prefixes": []}
                return orig_list(prefix, **kwargs)

            state.op_log.clear()
            with mock.patch.object(gcs, "list_objects", side_effect=_poisoned_list):
                with self.assertRaises(GCSStorageError) as ctx:
                    wipe_all_generated_videos(gcs, confirm_wipe=True)
            self.assertEqual(ctx.exception.code, "WIPE_SAFETY_VIOLATION")
            self.assertEqual([op for op in state.op_log if op[0] in ("PUT", "DELETE")], [])
        finally:
            srv.shutdown()
            srv.server_close()

    def test_cli_wipe_videos_respects_dry_run_default_and_confirm_flag(self) -> None:
        state = _InstrumentedGCSState()
        self._seed_realistic_bucket(state)
        srv, _, gcs = _start_instrumented_gcs_server(state)
        try:
            with mock.patch("platodoom.gcs_storage.FilmsGCSStore", return_value=gcs):
                # Default (no --confirm-wipe) -> dry-run
                buf = io.StringIO()
                with mock.patch("sys.stdout", buf):
                    rc = run_films_cli(["wipe-videos", "--bucket", state.bucket, "--json"])
                self.assertEqual(rc, 0)
                parsed = json.loads(buf.getvalue())
                self.assertTrue(parsed["dry_run"])
                self.assertEqual(parsed["deleted_count"], 0)

                # Both --confirm-wipe and --dry-run -> safe dry-run wins
                buf2 = io.StringIO()
                with mock.patch("sys.stdout", buf2):
                    rc2 = run_films_cli(["wipe-videos", "--bucket", state.bucket, "--confirm-wipe", "--dry-run", "--json"])
                self.assertEqual(rc2, 0)
                self.assertTrue(json.loads(buf2.getvalue())["dry_run"])

                # Explicit --confirm-wipe executes wipe
                buf3 = io.StringIO()
                with mock.patch("sys.stdout", buf3):
                    rc3 = run_films_cli(["wipe-videos", "--bucket", state.bucket, "--confirm-wipe", "--json"])
                self.assertEqual(rc3, 0)
                res3 = json.loads(buf3.getvalue())
                self.assertFalse(res3["dry_run"])
                self.assertEqual(res3["deleted_count"], 9)
                self.assertEqual(res3["catalog_entries_after"], 0)
        finally:
            srv.shutdown()
            srv.server_close()


# ---------------------------------------------------------------------------
# 3. Single-RTT get_json, Retroactive CAS Metadata Edit, Packaging & Watermark
# ---------------------------------------------------------------------------
class TestPackagingCurationAndWatermarkMetadata(unittest.TestCase):
    def test_get_json_single_rtt_and_fallback_without_header(self) -> None:
        # With x-goog-generation header -> strictly 1 HTTP RTT (0 HEAD calls!)
        state_fast = _InstrumentedGCSState(emit_gen_header=True)
        state_fast.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": []})
        srv1, _, gcs1 = _start_instrumented_gcs_server(state_fast)
        try:
            state_fast.op_log.clear()
            doc, gen = gcs1.get_json("feeds/catalog.json")
            self.assertEqual(doc["entries"], [])
            self.assertTrue(gen.isdigit())
            self.assertEqual([op[0] for op in state_fast.op_log], ["GET_MEDIA"])
        finally:
            srv1.shutdown()
            srv1.server_close()

        # Without x-goog-generation header (minimal fake servers) -> linearizable generation-pinned get_bytes() fallback
        state_compat = _InstrumentedGCSState(emit_gen_header=False)
        state_compat.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": []})
        srv2, _, gcs2 = _start_instrumented_gcs_server(state_compat)
        try:
            state_compat.op_log.clear()
            doc, gen = gcs2.get_json("feeds/catalog.json")
            self.assertEqual(doc["entries"], [])
            self.assertTrue(gen.isdigit())
            self.assertEqual([op[0] for op in state_compat.op_log], ["GET_MEDIA", "HEAD", "GET_MEDIA"])
        finally:
            srv2.shutdown()
            srv2.server_close()

    def test_package_zero_auto_tags_preserves_empty_channels_and_watermark_preserves_metadata(self) -> None:
        state = _InstrumentedGCSState()
        # Post-wipe catalog with 3 active channels at 0 videos
        state.seed_json(
            CATALOG_OBJECT_PATH,
            {
                "schema_version": 1,
                "updated_at": "2026-12-24T00:00:00Z",
                "channels": {
                    "character-swap": {"channel_id": "character-swap", "display_title": "Character Swap", "video_count": 0, "total_video_count": 0},
                    "ice": {"channel_id": "ice", "display_title": "Ice-1", "video_count": 0, "total_video_count": 0},
                    "knightcore": {"channel_id": "knightcore", "display_title": "Knightcore", "video_count": 0, "total_video_count": 0},
                },
                "entries": [],
            },
        )
        srv, _, gcs = _start_instrumented_gcs_server(state)
        with tempfile.TemporaryDirectory() as td:
            try:
                mp4_path = _synthesize_tiny_mp4(Path(td) / "master_ep_meta1.mp4")
                master_gcs = "channels/knightcore/episodes/ep_meta1/master_ep_meta1.mp4"
                state.seed(master_gcs, mp4_path.read_bytes(), "video/mp4")

                # 1. Package with explicit creator/title/description + legacy auto_tags arg (MUST be ignored!)
                pkg = package_rendered_video_for_web(
                    gcs,
                    local_master_or_active_mp4=mp4_path,
                    channel_id="knightcore",
                    channel_title="Knightcore",
                    video_id="ep_meta1",
                    video_kind="scene",
                    master_object_path=master_gcs,
                    watermarked=False,
                    creator="Diesel",
                    title="Night Patrol",
                    description="Armor test in the rain",
                    auto_tags=["scene", "9:16", "swap_hero_30step"],
                )
                self.assertEqual(pkg["video_meta"]["creator"], "Diesel")
                self.assertEqual(pkg["video_meta"]["title"], "Night Patrol")
                self.assertEqual(pkg["video_meta"]["description"], "Armor test in the rain")
                self.assertEqual(pkg["video_meta"]["auto_tags"], [])
                self.assertEqual(pkg["video_meta"]["tags"], [])
                self.assertEqual(pkg["catalog_entry"]["creator"], "Diesel")
                self.assertEqual(pkg["catalog_entry"]["title"], "Night Patrol")
                self.assertEqual(pkg["catalog_entry"]["description"], "Armor test in the rain")

                # Verify empty channels from post-wipe catalog are STILL preserved!
                cat = state.read_json(CATALOG_OBJECT_PATH)
                self.assertEqual(set(cat["channels"].keys()), {"character-swap", "ice", "knightcore"})
                self.assertEqual(cat["channels"]["knightcore"]["video_count"], 1)
                self.assertEqual(cat["channels"]["ice"]["video_count"], 0)
                self.assertEqual(cat["channels"]["character-swap"]["video_count"], 0)

                # 2. Blank metadata stores "" (NEVER falls back title to video_id)
                master_gcs2 = "channels/knightcore/episodes/ep_blank1/master_ep_blank1.mp4"
                state.seed(master_gcs2, mp4_path.read_bytes(), "video/mp4")
                pkg2 = package_rendered_video_for_web(
                    gcs,
                    local_master_or_active_mp4=mp4_path,
                    channel_id="knightcore",
                    channel_title="Knightcore",
                    video_id="ep_blank1",
                    video_kind="scene",
                    master_object_path=master_gcs2,
                    watermarked=False,
                    creator="",
                    title="",
                    description="",
                )
                self.assertEqual(pkg2["video_meta"]["creator"], "")
                self.assertEqual(pkg2["video_meta"]["title"], "")
                self.assertEqual(pkg2["video_meta"]["description"], "")
                self.assertEqual(pkg2["video_meta"]["tags"], [])

                # 3. Retroactively edit metadata, then run on-demand watermark -> MUST preserve edited metadata verbatim!
                curate_catalog_video(
                    gcs,
                    channel_id="knightcore",
                    video_id="ep_meta1",
                    video_kind="scene",
                    action="set_metadata",
                    creator="Sir Updated",
                    title="Rainy Patrol Remastered",
                    description="Updated multiline\ndescription",
                )
                wm_res = apply_watermark_on_gcs_object(
                    gcs,
                    source_object_path=master_gcs,
                    channel_id="knightcore",
                    channel_title="Knightcore",
                    video_id="ep_meta1",
                    video_kind="scene",
                    repo_dir=REPO_ROOT,
                )
                self.assertTrue(wm_res["ok"])
                wm_meta = state.read_json("channels/knightcore/episodes/ep_meta1/video_meta.json")
                self.assertEqual(wm_meta["creator"], "Sir Updated")
                self.assertEqual(wm_meta["title"], "Rainy Patrol Remastered")
                self.assertEqual(wm_meta["description"], "Updated multiline\ndescription")
                self.assertTrue(wm_meta["watermarked"])
                cat_after_wm = state.read_json(CATALOG_OBJECT_PATH)
                entry_wm = next(e for e in cat_after_wm["entries"] if e["video_id"] == "ep_meta1")
                self.assertEqual(entry_wm["creator"], "Sir Updated")
                self.assertEqual(entry_wm["title"], "Rainy Patrol Remastered")
                self.assertEqual(entry_wm["description"], "Updated multiline\ndescription")
            finally:
                srv.shutdown()
                srv.server_close()

    def test_retroactive_cas_edit_roundtrips_404_400_and_412_retry(self) -> None:
        state = _InstrumentedGCSState()
        meta_path = "channels/knightcore/episodes/ep_edit1/video_meta.json"
        ep_path = "channels/knightcore/episodes/ep_edit1/episode.json"
        state.seed_json(
            ep_path,
            {"schema_version": 2, "episode_id": "ep_edit1", "channel_id": "knightcore", "creator": "", "title": "", "description": ""},
        )
        state.seed_json(
            meta_path,
            {
                "schema_version": 1,
                "video_id": "ep_edit1",
                "channel_id": "knightcore",
                "channel_title": "Knightcore",
                "video_kind": "scene",
                "creator": "",
                "title": "",
                "description": "",
                "tags": [],
                "hidden": False,
                "created_at": "2026-12-24T01:00:00Z",
                "updated_at": "2026-12-24T01:00:00Z",
                "master_video_path": "channels/knightcore/episodes/ep_edit1/master_ep_edit1.mp4",
                "web_video_path": "channels/knightcore/episodes/ep_edit1/web_ep_edit1.mp4",
                "poster_path": "channels/knightcore/episodes/ep_edit1/poster_ep_edit1.jpg",
            },
        )
        state.seed("channels/knightcore/episodes/ep_edit1/web_ep_edit1.mp4", b"fake-video-bytes", "video/mp4")
        state.seed_json(CATALOG_OBJECT_PATH, {"schema_version": 1, "channels": {}, "entries": []})

        srv, _, gcs = _start_instrumented_gcs_server(state)
        try:
            # 1. Valid edit: <= 3 JSON PUTs, 0 media downloads, updates video_meta + catalog + episode.json
            state.op_log.clear()
            res = curate_catalog_video(
                gcs,
                channel_id="knightcore",
                video_id="ep_edit1",
                video_kind="scene",
                action="set_metadata",
                creator="Diesel",
                title="Midnight Joust",
                description="Line 1\nLine 2",
            )
            self.assertTrue(res["ok"])
            self.assertTrue(res["manifest_synced"])
            self.assertEqual(res["creator"], "Diesel")
            self.assertEqual(res["title"], "Midnight Joust")
            self.assertEqual(res["description"], "Line 1\nLine 2")

            put_paths = [op[1] for op in state.op_log if op[0] == "PUT"]
            self.assertEqual(len(put_paths), 3)
            self.assertEqual(set(put_paths), {meta_path, CATALOG_OBJECT_PATH, ep_path})
            media_reads = [op[1] for op in state.op_log if op[0] == "GET_MEDIA" and op[1].endswith(".mp4")]
            self.assertEqual(media_reads, [], "Metadata edit MUST perform 0 media downloads!")

            self.assertEqual(state.read_json(ep_path)["creator"], "Diesel")
            self.assertEqual(state.read_json(meta_path)["title"], "Midnight Joust")
            cat_e = state.read_json(CATALOG_OBJECT_PATH)["entries"][0]
            self.assertEqual(cat_e["description"], "Line 1\nLine 2")

            # 2. Missing video -> HTTP 404 & ZERO orphan creation
            with self.assertRaises(GCSStorageError) as ctx_404:
                curate_catalog_video(
                    gcs,
                    channel_id="knightcore",
                    video_id="ep_nonexistent",
                    video_kind="scene",
                    action="set_metadata",
                    creator="Ghost",
                )
            self.assertEqual(ctx_404.exception.status_code, 404)
            self.assertNotIn("channels/knightcore/episodes/ep_nonexistent/video_meta.json", state.objects)

            # 3. Length overflow -> HTTP 400 & ZERO GCS writes
            state.op_log.clear()
            with self.assertRaises(GCSStorageError) as ctx_400:
                curate_catalog_video(
                    gcs,
                    channel_id="knightcore",
                    video_id="ep_edit1",
                    video_kind="scene",
                    action="set_metadata",
                    title="x" * 141,
                )
            self.assertEqual(ctx_400.exception.status_code, 400)
            self.assertEqual([op for op in state.op_log if op[0] == "PUT"], [])

            # 4. Concurrent CAS 412 contention retries cleanly
            state.inject_412_once[meta_path] = 1
            state.inject_412_once[CATALOG_OBJECT_PATH] = 1
            res_retry = curate_catalog_video(
                gcs,
                channel_id="knightcore",
                video_id="ep_edit1",
                video_kind="scene",
                action="set_metadata",
                creator="",  # explicit clear back to blank!
                title="Cleared Creator Title",
            )
            self.assertTrue(res_retry["ok"])
            self.assertEqual(res_retry["creator"], "")
            self.assertEqual(state.read_json(meta_path)["creator"], "")
            self.assertEqual(state.read_json(CATALOG_OBJECT_PATH)["entries"][0]["creator"], "")

            # 5. Video without episode.json succeeds cleanly without creating orphan manifest
            meta2 = "channels/knightcore/episodes/ep_nomanifest/video_meta.json"
            state.seed_json(
                meta2,
                {
                    "schema_version": 1,
                    "video_id": "ep_nomanifest",
                    "channel_id": "knightcore",
                    "channel_title": "Knightcore",
                    "video_kind": "scene",
                    "master_video_path": "channels/knightcore/episodes/ep_nomanifest/master_ep_nomanifest.mp4",
                    "web_video_path": "channels/knightcore/episodes/ep_nomanifest/web_ep_nomanifest.mp4",
                    "poster_path": "channels/knightcore/episodes/ep_nomanifest/poster_ep_nomanifest.jpg",
                },
            )
            res_nm = curate_catalog_video(
                gcs,
                channel_id="knightcore",
                video_id="ep_nomanifest",
                video_kind="scene",
                action="set_metadata",
                title="No Manifest Needed",
            )
            self.assertTrue(res_nm["ok"])
            self.assertFalse(res_nm["manifest_synced"])
            self.assertNotIn("channels/knightcore/episodes/ep_nomanifest/episode.json", state.objects)
        finally:
            srv.shutdown()
            srv.server_close()


# ---------------------------------------------------------------------------
# 4. Validators, Local Studio HTTP Route, Web API & Gemini Compiler
# ---------------------------------------------------------------------------
class TestValidatorsStudioApiAndWebApi(unittest.TestCase):
    def test_episode_and_swap_manifest_validators_persist_and_enforce_bounds(self) -> None:
        ep_req = {
            "channel_id": "knightcore",
            "episode_id": "ep_20261224010101",
            "creator": "Diesel",
            "title": "Diner Ambush",
            "description": "Neon rain outside.",
            "clip_count": 1,
            "subjects": [
                {
                    "id": "p1",
                    "drive_file_id": "p1",
                    "name": "sir_todd.png",
                    "label": "Sir Todd",
                    "object_path": "refs/people/sir_todd.png",
                }
            ],
        }
        ep = compile_verbatim_episode(ep_req)
        self.assertEqual(ep["creator"], "Diesel")
        self.assertEqual(ep["title"], "Diner Ambush")
        self.assertEqual(ep["description"], "Neon rain outside.")

        # Bounds overflow -> FilmsValidationError (HTTP 400)
        bad_ep = copy.deepcopy(ep)
        bad_ep["creator"] = "a" * 81
        with self.assertRaises(FilmsValidationError) as ctx_ep:
            validate_episode_manifest(bad_ep, strict_profile=True)
        self.assertEqual(ctx_ep.exception.status_code, 400)

        swap_raw = {
            "job_id": "swap_20261224010101",
            "channel_id": "character-swap",
            "creator": "Diesel",
            "title": "Knight Skater",
            "description": "Swap test",
            "execution_mode": "full_swap",
            "swap_style": "meld",
            "source_video": {
                "id": "v1",
                "name": "skater.mp4",
                "object_path": "refs/videos/skater.mp4",
                "duration_sec": 5.0,
                "width": 768,
                "height": 1344,
            },
            "character_image": {
                "id": "p1",
                "name": "sir_todd.png",
                "object_path": "refs/people/sir_todd.png",
            },
            "prompt_mode": "verbatim",
            "prompt": "Replace the person in <Video 1> with <Picture 1>.",
        }
        sw = validate_swap_job_manifest(swap_raw, channel_id="character-swap")
        self.assertEqual(sw["creator"], "Diesel")
        self.assertEqual(sw["title"], "Knight Skater")
        self.assertEqual(sw["description"], "Swap test")

        bad_sw = copy.deepcopy(swap_raw)
        bad_sw["description"] = "z" * 1001
        with self.assertRaises(FilmsValidationError) as ctx_sw:
            validate_swap_job_manifest(bad_sw, channel_id="character-swap")
        self.assertEqual(ctx_sw.exception.status_code, 400)

    def test_films_local_server_metadata_endpoint_and_listing(self) -> None:
        state = _InstrumentedGCSState()
        state.seed_json("channels/knightcore/channel.json", {"channel_id": "knightcore", "display_title": "Knightcore"})
        state.seed_json(
            "channels/knightcore/episodes/ep_srv1/episode.json",
            {"schema_version": 2, "episode_id": "ep_srv1", "channel_id": "knightcore", "creator": "", "title": "", "description": ""},
        )
        state.seed_json(
            "channels/knightcore/episodes/ep_srv1/video_meta.json",
            {
                "schema_version": 1,
                "video_id": "ep_srv1",
                "channel_id": "knightcore",
                "channel_title": "Knightcore",
                "video_kind": "scene",
                "creator": "",
                "title": "",
                "description": "",
                "tags": [],
                "hidden": False,
                "created_at": "2026-12-24T01:00:00Z",
                "updated_at": "2026-12-24T01:00:00Z",
                "master_video_path": "channels/knightcore/episodes/ep_srv1/master_ep_srv1.mp4",
                "web_video_path": "channels/knightcore/episodes/ep_srv1/web_ep_srv1.mp4",
                "poster_path": "channels/knightcore/episodes/ep_srv1/poster_ep_srv1.jpg",
            },
        )
        state.seed("channels/knightcore/episodes/ep_srv1/web_ep_srv1.mp4", b"mp4", "video/mp4")
        state.seed_json(
            CATALOG_OBJECT_PATH,
            {
                "schema_version": 1,
                "channels": {"knightcore": {"channel_id": "knightcore", "display_title": "Knightcore", "video_count": 1, "total_video_count": 1}},
                "entries": [state.read_json("channels/knightcore/episodes/ep_srv1/video_meta.json")],
            },
        )

        gcs_srv, _, gcs = _start_instrumented_gcs_server(state)
        films_srv = FilmsLocalServer(port=0, gcs_store=gcs, config={"storage": {"gcs_bucket": state.bucket}})
        try:
            films_srv.start()
            base = films_srv.base_url.rstrip("/")
            csrf = films_srv.csrf_token
            import http.cookiejar

            cj = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
            with opener.open(films_srv.launch_url, timeout=10.0) as launch_resp:
                html_txt = launch_resp.read().decode("utf-8")

            def _req(method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
                data = json.dumps(body).encode("utf-8") if body is not None else None
                headers = {
                    "X-Platodoom-CSRF": csrf,
                    "Origin": base,
                }
                if data is not None:
                    headers["Content-Type"] = "application/json"
                req = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
                try:
                    with opener.open(req, timeout=10.0) as resp:
                        return resp.status, json.loads(resp.read().decode("utf-8"))
                except urllib.error.HTTPError as err:
                    return err.code, json.loads(err.read().decode("utf-8"))

            # 1. POST /metadata -> HTTP 200
            code, payload = _req(
                "POST",
                "/api/channels/knightcore/videos/ep_srv1/metadata",
                {"video_kind": "scene", "creator": "Diesel", "title": "Studio Edit", "description": "Live edit works"},
            )
            self.assertEqual(code, 200)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["creator"], "Diesel")
            self.assertEqual(payload["title"], "Studio Edit")
            self.assertEqual(payload["description"], "Live edit works")

            # 2. Listing reflects updated top-level creator/title/description
            eps = films_srv._get_channel_store().list_episodes("knightcore")
            self.assertEqual(len(eps), 1)
            self.assertEqual(eps[0]["creator"], "Diesel")
            self.assertEqual(eps[0]["title"], "Studio Edit")
            self.assertEqual(eps[0]["description"], "Live edit works")

            # 3. Missing video -> HTTP 404
            code404, _ = _req(
                "POST",
                "/api/channels/knightcore/videos/ep_missing/metadata",
                {"video_kind": "scene", "title": "Nope"},
            )
            self.assertEqual(code404, 404)

            # 4. Length overflow -> HTTP 400
            code400, err400 = _req(
                "POST",
                "/api/channels/knightcore/videos/ep_srv1/metadata",
                {"video_kind": "scene", "creator": "x" * 81},
            )
            self.assertEqual(code400, 400)
            self.assertEqual(err400.get("code"), "INVALID_VIDEO_METADATA")

            # 5. Embedded HTML contains creation inputs and inline metadata editor hooks
            for must_id in (
                "kcVideoTitleInput",
                "kcVideoCreatorInput",
                "kcVideoDescriptionInput",
                "swapVideoTitleInput",
                "swapVideoCreatorInput",
                "swapVideoDescriptionInput",
                "toggle-edit-meta",
                "save-meta",
            ):
                self.assertIn(must_id, html_txt)
        finally:
            films_srv.stop()
            gcs_srv.shutdown()
            gcs_srv.server_close()

    def test_web_api_and_gemini_compiler_propagate_metadata_and_reject_overflow(self) -> None:
        state = _InstrumentedGCSState()
        state.seed_json("channels/knightcore/channel.json", {"channel_id": "knightcore", "display_title": "Knightcore"})
        state.seed_json("channels/character-swap/channel.json", {"channel_id": "character-swap", "display_title": "Character Swap"})
        state.seed("refs/people/sir_todd.png", b"png-todd", "image/png")
        state.seed("refs/videos/skater.mp4", b"mp4-skater", "video/mp4")
        gcs_srv, _, gcs = _start_instrumented_gcs_server(state)
        try:
            svc = WebApiService(gcs_store=gcs, config={"storage": {"gcs_bucket": state.bucket}})
            # Custom Scene normalization
            _, norm_scene = svc._normalize_scene_submission_payload(
                {
                    "channel_id": "knightcore",
                    "visual_refs": [{"object_path": "refs/people/sir_todd.png", "kind": "person", "name": "sir_todd.png"}],
                    "scenario": "Rainy parking lot walk",
                    "creator": "Diesel",
                    "title": "Parking Lot Strut",
                    "description": "Night drizzle test",
                }
            )
            self.assertEqual(norm_scene["creator"], "Diesel")
            self.assertEqual(norm_scene["title"], "Parking Lot Strut")
            self.assertEqual(norm_scene["description"], "Night drizzle test")

            # Overflow rejected with HTTP 400
            with self.assertRaises(WebApiValidationError) as ctx_s:
                svc._normalize_scene_submission_payload(
                    {
                        "channel_id": "knightcore",
                        "visual_refs": [{"object_path": "refs/people/sir_todd.png", "kind": "person"}],
                        "title": "T" * 141,
                    }
                )
            self.assertEqual(ctx_s.exception.status_code, 400)

            # Character Swap normalization
            norm_swap = svc._normalize_swap_submission_payload(
                {
                    "character_image": {"object_path": "refs/people/sir_todd.png", "name": "sir_todd.png"},
                    "source_video": {"object_path": "refs/videos/skater.mp4", "name": "skater.mp4", "duration_sec": 6.0},
                    "target_description": "skater in red jacket",
                    "creator": "Diesel",
                    "title": "Skater Swap",
                    "description": "Kickflip in armor",
                }
            )
            self.assertEqual(norm_swap["creator"], "Diesel")
            self.assertEqual(norm_swap["title"], "Skater Swap")
            self.assertEqual(norm_swap["description"], "Kickflip in armor")

            # Gemini compiler propagates metadata into validated episode.json & swap_job.json
            ch_store = ChannelGCSStore(gcs)

            def _fake_scene_genai(*_args: Any, **_kwargs: Any) -> Dict[str, Any]:
                return {
                    "clip_title": "Ignored LLM Title",
                    "detailed_description": "[Shot 1] <Subject 1> walks across wet neon asphalt.",
                    "overall_soundscape": "Soft rain and armor clinks.",
                    "spoken_dialogue": "",
                }

            ep_out = compile_website_custom_scene_submission(
                ch_store,
                norm_scene,
                channel_id="knightcore",
                genai_client_fn=_fake_scene_genai,
            )
            self.assertEqual(ep_out["creator"], "Diesel")
            self.assertEqual(ep_out["title"], "Parking Lot Strut")
            self.assertEqual(ep_out["description"], "Night drizzle test")

            def _fake_swap_genai(*_args: Any, **_kwargs: Any) -> Dict[str, Any]:
                return {
                    "compiled_prompt": (
                        "Task: [video editing + reference generation]\n"
                        "Detailed description: Replace the skater in <Video 1> with <Picture 1>.\n"
                        "Overall soundscape: Skateboard wheels on concrete."
                    )
                }

            sw_out = compile_website_swap_submission(
                ch_store,
                norm_swap,
                channel_id="character-swap",
                genai_client_fn=_fake_swap_genai,
            )
            self.assertEqual(sw_out["creator"], "Diesel")
            self.assertEqual(sw_out["title"], "Skater Swap")
            self.assertEqual(sw_out["description"], "Kickflip in armor")
        finally:
            gcs_srv.shutdown()
            gcs_srv.server_close()


# ---------------------------------------------------------------------------
# 5. All 5 Colab Notebooks Static & Runtime Contract Verification
# ---------------------------------------------------------------------------
class TestAllFiveColabNotebooksMetadataContract(unittest.TestCase):
    def test_all_five_notebooks_ast_callsites_and_runtime_packaging(self) -> None:
        class _FakeColabGCS:
            def __init__(self) -> None:
                self.bucket = "platodoom-films-nbtest"
                self.docs: Dict[str, Dict[str, Any]] = {
                    CATALOG_OBJECT_PATH: {
                        "schema_version": 1,
                        "channels": {
                            "character-swap": {"channel_id": "character-swap", "display_title": "Character Swap", "video_count": 0, "total_video_count": 0},
                            "ice": {"channel_id": "ice", "display_title": "Ice-1", "video_count": 0, "total_video_count": 0},
                            "knightcore": {"channel_id": "knightcore", "display_title": "Knightcore", "video_count": 0, "total_video_count": 0},
                        },
                        "entries": [],
                    }
                }
                self.uploaded: List[str] = []

            def upload_file(self, obj_path: str, local_path: Any, content_type: str = "") -> Dict[str, Any]:
                self.uploaded.append(obj_path)
                return {"object_path": obj_path}

            def cas_update_json(self, obj_path: str, mutator_fn: Any) -> Tuple[Dict[str, Any], str]:
                prev = copy.deepcopy(self.docs.get(obj_path))
                nxt = mutator_fn(prev)
                self.docs[obj_path] = copy.deepcopy(nxt)
                return nxt, "999"

        with tempfile.TemporaryDirectory() as td:
            mp4 = _synthesize_tiny_mp4(Path(td) / "nb_test.mp4")

            for rel_path in ALL_FIVE_NOTEBOOKS:
                nb_path = REPO_ROOT / rel_path
                nb = json.loads(nb_path.read_text(encoding="utf-8"))
                def_fn_source = None
                call_src = None

                for idx, cell in enumerate(nb["cells"]):
                    if cell.get("cell_type") != "code":
                        continue
                    code = "".join(cell.get("source", []))
                    cleaned = "\n".join(
                        (f"{m.group(1)}pass  # magic" if (m := re.match(r"^(\s*)(!(?!=)|%)", ln)) else ln)
                        for ln in code.splitlines()
                    )
                    tree = ast.parse(cleaned, filename=f"{rel_path}:cell_{idx}")
                    for node in tree.body:
                        if isinstance(node, ast.FunctionDef) and node.name == "package_and_publish_web_delivery":
                            def_fn_source = ast.get_source_segment(cleaned, node)
                    if "package_and_publish_web_delivery(" in code and "def package_and_publish_web_delivery" not in code:
                        call_src = code

                self.assertIsNotNone(def_fn_source, f"Missing package_and_publish_web_delivery def in {rel_path}")
                self.assertIsNotNone(call_src, f"Missing package_and_publish_web_delivery call in {rel_path}")

                # Call-site static checks: passes creator/title/description from manifest, zero legacy fallbacks/auto_tags
                call_idx = call_src.index("package_and_publish_web_delivery(")
                call_snippet = call_src[call_idx : call_idx + 600]
                self.assertIn('get("creator")', call_snippet, f"{rel_path} call site missing creator")
                self.assertIn('get("title")', call_snippet, f"{rel_path} call site missing title")
                self.assertIn('get("description")', call_snippet, f"{rel_path} call site missing description")
                self.assertNotIn("auto_tags=", call_snippet, f"{rel_path} call site must not pass technical auto_tags")
                self.assertNotIn('get("premise")', call_snippet, f"{rel_path} call site must not leak premise into title")
                self.assertNotIn('get("raw_instruction")', call_snippet, f"{rel_path} call site must not leak raw_instruction into title")

                # Runtime execution of extracted Cell 1 function against fake GCS client
                ns: Dict[str, Any] = {
                    "HeadlessGCSColabClient": object,
                    "Path": Path,
                    "subprocess": subprocess,
                    "json": json,
                    "math": __import__("math"),
                    "tempfile": tempfile,
                    "shutil": __import__("shutil"),
                    "re": re,
                    "datetime": datetime,
                    "timezone": timezone,
                    "CATALOG_OBJECT_PATH": CATALOG_OBJECT_PATH,
                    "_utc_iso_now": lambda: "2026-12-24T12:00:00Z",
                }
                exec(compile(def_fn_source, f"{rel_path}:package_and_publish_web_delivery", "exec"), ns)
                fn = ns["package_and_publish_web_delivery"]

                fake_gcs = _FakeColabGCS()
                fn(
                    fake_gcs,
                    local_master_mp4=mp4,
                    channel_id="knightcore",
                    channel_title="Knightcore",
                    video_id="ep_nb_1",
                    video_kind="scene",
                    master_object_path="channels/knightcore/episodes/ep_nb_1/master_ep_nb_1.mp4",
                    watermarked=False,
                    creator="Diesel",
                    title="Notebook Clip",
                    description="Line A\nLine B",
                    auto_tags=["scene", "9:16", "turbo8"],
                )
                meta_doc = fake_gcs.docs["channels/knightcore/episodes/ep_nb_1/video_meta.json"]
                self.assertEqual(meta_doc["creator"], "Diesel", rel_path)
                self.assertEqual(meta_doc["title"], "Notebook Clip", rel_path)
                self.assertEqual(meta_doc["description"], "Line A\nLine B", rel_path)
                self.assertEqual(meta_doc["auto_tags"], [], rel_path)
                self.assertEqual(meta_doc["tags"], [], rel_path)

                cat_doc = fake_gcs.docs[CATALOG_OBJECT_PATH]
                self.assertEqual(cat_doc["entries"][0]["creator"], "Diesel", rel_path)
                self.assertEqual(cat_doc["entries"][0]["title"], "Notebook Clip", rel_path)
                self.assertEqual(cat_doc["entries"][0]["description"], "Line A\nLine B", rel_path)
                # Empty channels preserved!
                self.assertEqual(set(cat_doc["channels"].keys()), {"character-swap", "ice", "knightcore"}, rel_path)

                # Blank metadata stores "" (never falls back title to video_id!)
                fn(
                    fake_gcs,
                    local_master_mp4=mp4,
                    channel_id="knightcore",
                    channel_title="Knightcore",
                    video_id="ep_nb_blank",
                    video_kind="scene",
                    master_object_path="channels/knightcore/episodes/ep_nb_blank/master_ep_nb_blank.mp4",
                    watermarked=False,
                    creator="",
                    title="",
                    description="",
                )
                blank_meta = fake_gcs.docs["channels/knightcore/episodes/ep_nb_blank/video_meta.json"]
                self.assertEqual(blank_meta["creator"], "", rel_path)
                self.assertEqual(blank_meta["title"], "", rel_path)
                self.assertEqual(blank_meta["description"], "", rel_path)


# ---------------------------------------------------------------------------
# 6. Static Web App (`web/`) Alignment, Clean HUD Helpers & JS Syntax Checks
# ---------------------------------------------------------------------------
class TestPlatodoomSocialWebStaticContracts(unittest.TestCase):
    def test_index_html_bucket_aligned_to_platodoom_films(self) -> None:
        html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta name="platodoom-gcs-bucket" content="platodoom-films" />', html)
        self.assertNotIn("platodoom-films-media", html)

    def test_web_js_helpers_and_node_syntax_checks(self) -> None:
        for rel in ("web/js/gcs-feed.js", "web/js/player.js", "web/js/create-deck.js", "web/js/api-client.js"):
            res = subprocess.run(["node", "--check", str(REPO_ROOT / rel)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"node --check failed for {rel}: {res.stderr}")

        # Execute real ESM functions from web/js/player.js and web/js/gcs-feed.js via Node
        node_script = f"""
import assert from 'node:assert/strict';
import {{ formatChannelPillLabel, resolveCleanDisplayTitle }} from 'file://{(REPO_ROOT / "web/js/player.js").as_posix()}';
import {{ normalizeCatalogEntry }} from 'file://{(REPO_ROOT / "web/js/gcs-feed.js").as_posix()}';

assert.equal(formatChannelPillLabel({{ channel_id: 'knightcore', channel_title: 'knightcore — Candid Late-Night Physical Comedy' }}), 'KNIGHTCORE');
assert.equal(formatChannelPillLabel({{ channel_id: 'character-swap', channel_title: 'character-swap — Video-to-Video Character Swap (V1.5)' }}), 'CHARACTER-SWAP');
assert.equal(formatChannelPillLabel({{ channel_id: 'ice', channel_title: 'Ice-1' }}), 'ICE-1');

assert.equal(resolveCleanDisplayTitle('Night Patrol', 'ep_20261224071934'), 'Night Patrol');
assert.equal(resolveCleanDisplayTitle('ep_20261224071934', 'ep_20261224071934'), '');
assert.equal(resolveCleanDisplayTitle('swap_20261223192200', 'swap_20261223192200'), '');
assert.equal(resolveCleanDisplayTitle('Replace the selected person in <Video 1> with <Picture 1>', 'swap_1'), '');
assert.equal(resolveCleanDisplayTitle('[1] kc-seed-13-parking-lot-cart-joust: knights', 'ep_1'), '');
assert.equal(resolveCleanDisplayTitle('', 'ep_1'), '');

const normBlank = normalizeCatalogEntry(
  {{ video_id: 'ep_1', channel_id: 'knightcore', web_video_path: 'channels/knightcore/episodes/ep_1/web_ep_1.mp4', title: '' }},
  {{ gcsBucket: 'platodoom-films', gcsPublicHost: 'https://storage.googleapis.com' }}
);
assert.equal(normBlank.creator, '');
assert.equal(normBlank.title, '');
assert.equal(normBlank.description, '');

const normPop = normalizeCatalogEntry(
  {{
    video_id: 'ep_2',
    channel_id: 'knightcore',
    web_video_path: 'channels/knightcore/episodes/ep_2/web_ep_2.mp4',
    creator: 'Diesel',
    title: 'Night Patrol',
    description: 'Armor test in the rain',
  }},
  {{ gcsBucket: 'platodoom-films', gcsPublicHost: 'https://storage.googleapis.com' }}
);
assert.equal(normPop.creator, 'Diesel');
assert.equal(normPop.title, 'Night Patrol');
assert.equal(normPop.description, 'Armor test in the rain');
console.log('NODE_ESM_CHECKS_OK');
"""
        res = subprocess.run(["node", "--input-type=module", "-e", node_script], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"Node ESM check failed:\n{res.stderr}\n{res.stdout}")
        self.assertIn("NODE_ESM_CHECKS_OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
