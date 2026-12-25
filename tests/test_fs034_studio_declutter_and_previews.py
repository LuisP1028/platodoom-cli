"""
Comprehensive isolated unit, HTTP, JS-contract, and real-media proxy tests for
Functional Specification 034 (Run 2 of 3):
  - Complete 26-item utility-only Studio UI declutter & 0 JS null-deref landmines
  - Streamlined Colab launch toast with popup-blocker fallback, Drive OAuth action & inline Stop Auto-Run
  - Collapsed-by-default keyboard-accessible history accordions (Recent GCS Episodes & Recent Swap Jobs)
  - Covering-index custom_metadata on episode.json + concurrent/parallel zero-binary list_episodes() (<= 1.5s for 50 episodes)
  - Human episode naming (0 raw ep_... slugs), lazy poster_*.jpg thumbnails, and single-decoder hover video previews
  - Backend /api/batch/* and /api/server/stop route compatibility preserved
"""

from __future__ import annotations

from datetime import datetime, timezone
import http.cookiejar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Tuple

from platodoom.channels import (
    ChannelGCSStore,
    _build_episode_custom_metadata,
)
from platodoom.films import FilmsLocalServer, _render_studio_html
from platodoom.gcs_storage import FilmsGCSStore


# ---------------------------------------------------------------------------
# Isolated Fake GCS HTTP Server with HTTP 206 Range Support & Request Logging
# ---------------------------------------------------------------------------
class _FS034GCSState:
    def __init__(self, bucket: str = "platodoom-fs034-test", *, json_get_delay_sec: float = 0.0) -> None:
        self.bucket = bucket
        self.json_get_delay_sec = float(json_get_delay_sec)
        self.lock = threading.Lock()
        self.next_gen = 100
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str]] = []

    def seed(
        self,
        name: str,
        data: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[Mapping[str, str]] = None,
        *,
        created_at: Optional[str] = None,
        updated_at: Optional[str] = None,
    ) -> str:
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
                "timeCreated": created_at or now,
                "updated": updated_at or created_at or now,
                "metadata": dict(metadata or {}),
                "_bytes": bytes(data),
            }
            return gen

    def seed_json(
        self,
        name: str,
        obj: Mapping[str, Any],
        metadata: Optional[Mapping[str, str]] = None,
        *,
        created_at: Optional[str] = None,
    ) -> str:
        raw = (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        return self.seed(
            name,
            raw,
            content_type="application/json",
            metadata=metadata,
            created_at=created_at,
        )

    def reset_log(self) -> None:
        with self.lock:
            self.op_log.clear()


def _start_fs034_gcs_server(state: _FS034GCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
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

        def do_HEAD(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o"
            if parsed.path.startswith(o_base + "/"):
                obj_name = urllib.parse.unquote(parsed.path[len(o_base) + 1 :])
                with state.lock:
                    state.op_log.append(("HEAD", obj_name))
                    rec = state.objects.get(obj_name)
                if rec is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", rec["contentType"])
                self.send_header("Content-Length", str(len(rec["_bytes"])))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("x-goog-generation", str(rec["generation"]))
                self.end_headers()
                return
            self.send_response(404)
            self.end_headers()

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
                    state.op_log.append(("LIST", pfx))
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
                if is_media and state.json_get_delay_sec > 0 and obj_name.endswith(".json"):
                    time.sleep(state.json_get_delay_sec)
                with state.lock:
                    state.op_log.append(("GET_MEDIA" if is_media else "META", obj_name))
                    rec = state.objects.get(obj_name)
                    if rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                        return
                    raw = rec["_bytes"] if is_media else None
                    ctype = rec["contentType"]
                    gen = str(rec["generation"])
                    meta = {k: v for k, v in rec.items() if k != "_bytes"}
                if raw is None:
                    self._send_json(200, meta)
                    return

                range_hdr = self.headers.get("Range")
                total_len = len(raw)
                if range_hdr and range_hdr.startswith("bytes="):
                    spec = range_hdr[len("bytes=") :].split(",", 1)[0].strip()
                    s_str, e_str = spec.split("-", 1)
                    if s_str:
                        start = int(s_str)
                        end = int(e_str) if e_str else total_len - 1
                    else:
                        suffix = int(e_str)
                        start = max(0, total_len - suffix)
                        end = total_len - 1
                    end = min(end, total_len - 1)
                    if start >= total_len or start > end:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{total_len}")
                        self.end_headers()
                        return
                    chunk = raw[start : end + 1]
                    self.send_response(206)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(chunk)))
                    self.send_header("Content-Range", f"bytes {start}-{end}/{total_len}")
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("x-goog-generation", gen)
                    self.end_headers()
                    self.wfile.write(chunk)
                    return

                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(total_len))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("x-goog-generation", gen)
                self.end_headers()
                self.wfile.write(raw)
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
            name = qs.get("name", [""])[0]
            ctype = self.headers.get("Content-Type", "application/octet-stream")
            custom_meta: Dict[str, str] = {}
            payload_bytes = body

            if upload_type == "multipart":
                m = re.search(r"boundary=([^\s;]+)", ctype)
                boundary = m.group(1).strip('"').encode("ascii") if m else b""
                parts = body.split(b"--" + boundary)
                parsed_parts: List[Tuple[Dict[str, str], bytes]] = []
                for p in parts:
                    p = p.strip()
                    if not p or p == b"--":
                        continue
                    if b"\r\n\r\n" in p:
                        hdr_raw, content = p.split(b"\r\n\r\n", 1)
                    elif b"\n\n" in p:
                        hdr_raw, content = p.split(b"\n\n", 1)
                    else:
                        continue
                    hdrs: Dict[str, str] = {}
                    for ln in hdr_raw.decode("utf-8", errors="replace").splitlines():
                        if ":" in ln:
                            k, v = ln.split(":", 1)
                            hdrs[k.strip().lower()] = v.strip()
                    parsed_parts.append((hdrs, content))
                if len(parsed_parts) >= 2:
                    meta_obj = json.loads(parsed_parts[0][1].decode("utf-8"))
                    name = str(meta_obj.get("name") or name)
                    ctype = str(meta_obj.get("contentType") or parsed_parts[1][0].get("content-type") or ctype)
                    if isinstance(meta_obj.get("metadata"), dict):
                        custom_meta = {str(k): str(v) for k, v in meta_obj["metadata"].items()}
                    payload_bytes = parsed_parts[1][1]

            gen = state.seed(name, payload_bytes, content_type=ctype, metadata=custom_meta)
            with state.lock:
                state.op_log.append(("PUT", name))
                meta = {k: v for k, v in state.objects[name].items() if k != "_bytes"}
            self._send_json(200, meta)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    gcs = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base}/storage/v1",
        upload_api_base=f"{base}/upload/storage/v1",
        env={"PLATODOOM_GCS_ACCESS_TOKEN": "fake-fs034-token"},
    )
    gcs._get_token = lambda force_refresh=False: "fake-fs034-token"  # type: ignore[method-assign]
    return srv, base, gcs


def _generate_tiny_real_media(tmpdir: Path) -> Tuple[bytes, bytes]:
    """Generate a real tiny JPEG poster and real faststart MP4 using ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise unittest.SkipTest("ffmpeg not available for real-media test")
    poster_path = tmpdir / "poster.jpg"
    video_path = tmpdir / "web.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=#cc2222:s=160x284:d=0.6",
            "-frames:v",
            "1",
            "-q:v",
            "5",
            str(poster_path),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=160x284:rate=12:duration=1.2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(video_path),
        ],
        check=True,
        capture_output=True,
    )
    return poster_path.read_bytes(), video_path.read_bytes()


class TestFS034StudioDeclutterAndPreviews(unittest.TestCase):
    def test_01_studio_html_zero_clutter_and_valid_js(self) -> None:
        html = _render_studio_html("tok-fs034", 8765)
        html_markup, script_tail = html.split("<script>", 1)
        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1)
        js_code = scripts[0]

        # 1) Strict V8 syntax verification
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as tf:
            tf.write(js_code)
            js_path = tf.name
        try:
            res = subprocess.run(["node", "--check", js_path], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"Studio JS syntax error:\n{res.stderr}")
        finally:
            os.unlink(js_path)

        # 2) Complete FS-034 §2.1 & §5 banned markup audit (0 leaked items)
        banned_markup = [
            "Multi-Channel Ref2VA Studio",
            "6.1.0-ref2va-style-coherence",
            "5.0.0-aesthetic-profile",
            "Sticky Render Profile",
            "Batch Queue (E: 0 | S: 0)",
            'id="batchQueuePanel"',
            'id="batchQueueTopBtn"',
            'id="batchQueueHeroBtn"',
            'id="kcAddToBatchBtn"',
            'id="swapAddToBatchBtn"',
            "Stop Server",
            'id="stopServerBtn"',
            "Loopback Isolated",
            "Google Colab Render Runner",
            "Google Colab Character Swap Runner",
            'id="kcColabRunPanel"',
            'id="swapColabRunPanel"',
            "6-Section Ref2VA · 100% Bijection",
            "100% Bijection",
            "0 Ghost Refs",
            'id="kcDraftHealthBadge"',
            "&lt; 10 ms",
            "< 10 ms",
            "PNG · JPEG · WebP",
            "Orthographic pass active",
            "CHANNEL PACK &middot;",
            "Unchecked = Full Character Swap",
            "Built-in Video Player (HTTP 206)",
            "Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown",
            "Applied automatically on Full Swap export",
            "Direct Object Upload (Ortho Bypass)",
            "Target GCS Path:",
            "Studio Modes:",
            'id="modesStrip"',
            'id="chHeroMetaStrip"',
            'id="chHeroKicker"',
            'id="chHeroVersion"',
            'id="wsVersionTag"',
            'id="kcTurboGuardNote"',
            'id="kcApprovePath"',
            'id="kcApproveMeta"',
            'id="swapApprovePath"',
            'id="swapApproveMeta"',
            'id="kcKnightRandMetric"',
            'id="kcSetRandMetric"',
            'id="kcSeedRandMetric"',
            'id="kcEpisodesSubTag"',
            'id="swapJobsSubTag"',
            'id="swapPromptSubTag"',
            'id="swapWatermarkHint"',
            'id="uploadFormatHint"',
            'id="assetSubfolderTargetPath"',
            "Open Colab, Auto-Run, Watermark, Toggle Visibility, Edit Tags, or Delete",
            "Plain Ref2VA Prompt Compiler",
            "Runs <code>MiniMax_H3_Episode_Engine.ipynb</code>",
            "Runs <code>MiniMax_H3_Prompt_Lab_Turbo8.ipynb</code>",
            "Runs <code>MiniMax_H3_Character_Swap.ipynb</code>",
            "<footer",
        ]
        markup_lower = html_markup.lower()
        for banned in banned_markup:
            self.assertNotIn(banned.lower(), markup_lower, f"Leaked §2.1 clutter in markup: {banned!r}")

        # 3) Retired JS DOM dereferences & batch boot calls must be eliminated
        banned_js = [
            "stopServerBtn",
            "modesStripItems",
            "uploadFormatHint",
            "assetSubfolderTargetPath",
            "stickyBadgeTop",
            "stickyBadgeName",
            "stickyBadgeLora",
            "kcTurboGuardNote",
            "kcDraftHealthBadge",
            "kcApprovePath",
            "kcApproveMeta",
            "swapApprovePath",
            "swapApproveMeta",
            "kcColabRunPanel",
            "swapColabRunPanel",
            "kcConnectDriveColabBtn",
            "swapConnectDriveColabBtn",
            "batchConnectDriveColabBtn",
            "kcKnightRandMetric",
            "kcSetRandMetric",
            "kcSeedRandMetric",
            "kcSetsSubTag",
            "kcMusicSubTag",
            "wsVersionTag",
            "chHeroKicker",
            "chHeroVersion",
            "chHeroMetaStrip",
            "swapPromptSubTag",
            "swapWatermarkHint",
            "refreshBatchQueue",
            "enqueueKcEpisodeToBatch",
            "enqueueSwapJobToBatch",
            "5.0.0-aesthetic-profile",
        ]
        for sym in banned_js:
            self.assertNotIn(sym, js_code, f"Retired JS symbol still present: {sym!r}")

        # 4) Required FS-034 UI structures & working controls preserved
        required_markers = [
            'id="connectDriveColabBtn"',
            'id="alertActions"',
            'id="kcStopColabAutorunBtn"',
            'id="swapStopColabAutorunBtn"',
            'id="kcEpisodesAccordion"',
            'id="kcEpisodesToggleBtn"',
            'aria-expanded="false" aria-controls="kcEpisodesBody"',
            'id="kcEpisodesBody" class="accordion-body" hidden',
            'id="swapJobsAccordion"',
            'id="swapJobsToggleBtn"',
            'aria-expanded="false" aria-controls="swapJobsBody"',
            'id="swapJobsBody" class="accordion-body" hidden',
            'id="swapRefreshJobsBtn"',
            # Retained creative controls (§1.2)
            'id="uploadAsIsToggle"',
            'id="orthoPoseSelect"',
            'id="orthoFaceInput"',
            'id="refAssetSubfolderSelect"',
            'id="uploadAlreadyStylizedCheck"',
            'id="channelSwitcherSelect"',
            'id="openNewChannelModalBtn"',
            'id="kcToggleBibleBtn"',
            'id="wmOnDemandToggleBtn"',
            'id="kcSyncBtn"',
            'id="kcVisualStylePresetSelect"',
            'id="kcBaseStepsGroup"',
            'id="kcProfileGrid"',
            'id="swapProfileGrid"',
            'id="kcAspectRatioGroup"',
            'id="kcBuilderModeCustomBtn"',
            'id="ccDialogueCheck"',
            'id="swapMaskPreviewOnlyCheck"',
            'id="swapWatermarkCheck"',
            'id="kcVideoTitleInput"',
            'id="swapVideoTitleInput"',
            'id="kcOpenColabTabBtn"',
            'id="kcAutorunColabBtn"',
            'id="swapOpenColabBtn"',
            'id="swapAutorunColabBtn"',
            # New JS helpers + FS-031 compatibility no-op
            "function refreshKcDraftHealthBadge()",
            "function openColabTabWithFallback(",
            "function isRawEpisodeSlugJS(",
            "function formatEpisodeHumanTitle(",
            "function formatEpisodeCreatorLine(",
            "const epHoverPreview =",
            "function setKcEpisodesAccordionOpen(",
            "function setSwapJobsAccordionOpen(",
            "async function refreshSwapJobsOnly(",
        ]
        for marker in required_markers:
            self.assertIn(marker, html, f"Missing required FS-034 / creative control marker: {marker!r}")

    def test_02_human_episode_naming_js_contract(self) -> None:
        html = _render_studio_html("tok-naming", 8765)
        js_code = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)[0]

        def _extract_fn(name: str) -> str:
            m = re.search(rf"function {name}\b[\s\S]*?\n  \}}\n", js_code)
            self.assertIsNotNone(m, f"Could not extract JS function {name}")
            assert m is not None
            return m.group(0)

        harness = (
            _extract_fn("fmtDate")
            + "\n"
            + _extract_fn("isRawEpisodeSlugJS")
            + "\n"
            + _extract_fn("formatEpisodeHumanTitle")
            + "\n"
            + _extract_fn("formatEpisodeCreatorLine")
            + "\n"
            + r"""
const cases = [
  { ep: { episode_id: "ep_20261201_223246_9e79", title: "Midnight Diner Showdown", creator: "Diesel" } },
  { ep: { episode_id: "ep_20261201_223246_9e79", title: "ep_20261201_223246_9e79", description: "Neon puddle skateboard trick\nExtra line", creator: "" } },
  { ep: { episode_id: "ep_20261201_223246_9e79", title: "", description: "A very long description that keeps going past seventy two characters so it must truncate cleanly on a word boundary right here", creator: "Ada" } },
  { ep: { episode_id: "ep_20261201_223246_9e79", title: "", description: "", created_at: "2026-12-24T21:30:00Z" } },
  { ep: { episode_id: "ep_20261201_223246_9e79", title: "", description: "" } },
];
const out = cases.map((c) => ({
  title: formatEpisodeHumanTitle(c.ep),
  creator: formatEpisodeCreatorLine(c.ep),
  isRaw: isRawEpisodeSlugJS(formatEpisodeHumanTitle(c.ep)),
}));
console.log(JSON.stringify(out));
"""
        )
        proc = subprocess.run(["node", "-e", harness], capture_output=True, text=True, check=True)
        rows = json.loads(proc.stdout)
        self.assertEqual(rows[0]["title"], "Midnight Diner Showdown")
        self.assertEqual(rows[0]["creator"], "Diesel")
        self.assertEqual(rows[1]["title"], "Neon puddle skateboard trick")
        self.assertEqual(rows[1]["creator"], "Anonymous")
        self.assertLessEqual(len(rows[2]["title"]), 72)
        self.assertTrue(rows[2]["title"].endswith("…"))
        self.assertTrue(rows[3]["title"].startswith("Untitled — "))
        self.assertNotIn("ep_20261201", rows[3]["title"])
        self.assertEqual(rows[4]["title"], "Untitled")
        for r in rows:
            self.assertFalse(r["isRaw"], f"Raw slug leaked into human title: {r}")

    def test_03_publish_episode_custom_metadata_and_zero_extra_gets(self) -> None:
        state = _FS034GCSState()
        state.seed("refs/people/sir_todd.png", b"png-bytes", "image/png")
        state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": [], "channels": []})

        srv, _, gcs = _start_fs034_gcs_server(state)
        try:
            store = ChannelGCSStore(gcs_store=gcs)
            manifest = {
                "episode_id": "ep_20261224_112233_abcd",
                "channel_id": "knightcore",
                "title": "Midnight Ramen Spill",
                "creator": "Diesel",
                "description": "Late-night noodle chaos\nSecond line details",
                "aspect_ratio": "9:16",
                "watermark_enabled": False,
                "assets": {
                    "subjects": [{"id": "refs/people/sir_todd.png", "name": "sir_todd.png", "object_path": "refs/people/sir_todd.png"}],
                    "items": [],
                    "sets": [],
                    "styles": [],
                    "voices": [],
                    "music": None,
                },
                "clips": [
                    {
                        "clip_index": 1,
                        "num_frames": 124,
                        "references": [{"id": "refs/people/sir_todd.png", "name": "sir_todd.png", "kind": "person", "object_path": "refs/people/sir_todd.png"}],
                        "prompt": (
                            "subject_definitions:\n<Subject 1>: <Picture 1> (Knight in matte black armor)\n"
                            "summary:\n[reference generation] r34l1sm Midnight ramen spill.\n"
                            "retention_analysis:\n<Subject 1>: fully_preserved\n"
                            "detailed_description:\n<Subject 1> trips over a ramen cart.\n"
                            "overall_soundscape:\nClattering bowls and footsteps.\n"
                            "non_diegetic_music:\nN/A"
                        ),
                    }
                ],
            }
            custom = _build_episode_custom_metadata(manifest)
            self.assertEqual(custom["ep_meta_v"], "1")
            self.assertLess(len(json.dumps(custom).encode("utf-8")), 600)

            pub = store.publish_episode_manifest("knightcore", manifest)
            self.assertTrue(pub["ok"])
            obj_rec = state.objects["channels/knightcore/episodes/ep_20261224_112233_abcd/episode.json"]
            self.assertEqual(obj_rec["metadata"]["ep_meta_v"], "1")
            self.assertEqual(obj_rec["metadata"]["title"], "Midnight Ramen Spill")
            self.assertEqual(obj_rec["metadata"]["creator"], "Diesel")

            state.reset_log()
            eps = store.list_episodes("knightcore")
            self.assertEqual(len(eps), 1)
            ep = eps[0]
            self.assertEqual(ep["title"], "Midnight Ramen Spill")
            self.assertEqual(ep["creator"], "Diesel")
            self.assertIn("Late-night noodle chaos", ep["description"])
            self.assertTrue(bool(ep["created_at"]))
            self.assertIsNone(ep["preview_video_url"])
            self.assertIsNone(ep["poster_url"])
            self.assertFalse(ep["is_rendered"])

            # Strictly 0 GET_MEDIA calls for episode.json (hydrated purely from list_objects covering metadata)
            ep_json_gets = [p for op, p in state.op_log if op == "GET_MEDIA" and p.endswith("episode.json")]
            self.assertEqual(ep_json_gets, [], f"Expected 0 episode.json GETs, saw: {ep_json_gets}")
        finally:
            srv.shutdown()
            srv.server_close()

    def test_04_list_episodes_all_states_fallbacks_and_zero_binary_downloads(self) -> None:
        state = _FS034GCSState()
        # 1. Cataloged rendered episode with poster + web + master
        state.seed_json(
            "channels/knightcore/episodes/ep_cat_01/episode.json",
            {"episode_id": "ep_cat_01", "title": "Old Title"},
            metadata={"ep_meta_v": "1", "title": "Old Title", "created_at": "2026-12-20T10:00:00Z"},
        )
        state.seed("channels/knightcore/episodes/ep_cat_01/poster_ep_cat_01.jpg", b"\xff\xd8\xff\xd9", "image/jpeg")
        state.seed("channels/knightcore/episodes/ep_cat_01/web_ep_cat_01.mp4", b"web-bytes", "video/mp4")
        state.seed("channels/knightcore/episodes/ep_cat_01/master_ep_cat_01.mp4", b"master-bytes", "video/mp4")

        # 2. Uncataloged rendered episode with video_meta.json + master ONLY (no web, no poster)
        state.seed_json(
            "channels/knightcore/episodes/ep_master_only/video_meta.json",
            {
                "video_id": "ep_master_only",
                "title": "Master Only Cut",
                "creator": "Sam",
                "description": "No web mp4 or poster",
                "created_at": "2026-12-21T11:00:00Z",
                "aspect_ratio": "16:9",
            },
        )
        state.seed("channels/knightcore/episodes/ep_master_only/master_ep_master_only.mp4", b"master-bytes", "video/mp4")

        # 3. Rendered episode with watermarked + master (no web) -> prefers watermarked
        state.seed_json(
            "channels/knightcore/episodes/ep_wm_03/video_meta.json",
            {"video_id": "ep_wm_03", "title": "Watermarked Cut", "creator": "Pat", "created_at": "2026-12-22T12:00:00Z"},
        )
        state.seed("channels/knightcore/episodes/ep_wm_03/master_ep_wm_03.mp4", b"m", "video/mp4")
        state.seed("channels/knightcore/episodes/ep_wm_03/master_ep_wm_03_watermarked.mp4", b"wm", "video/mp4")

        # 4. Corrupt video_meta.json + legacy episode.json fallback (FS-034 §4.6)
        state.seed("channels/knightcore/episodes/ep_corrupt_vm/video_meta.json", b"{not-json", "application/json")
        state.seed_json(
            "channels/knightcore/episodes/ep_corrupt_vm/episode.json",
            {"episode_id": "ep_corrupt_vm", "title": "Recovered From Manifest", "creator": "Rex", "created_at": "2026-12-22T13:00:00Z"},
        )
        state.seed("channels/knightcore/episodes/ep_corrupt_vm/web_ep_corrupt_vm.mp4", b"w", "video/mp4")

        # 5. New FS-034 pending episode with intentionally blank title (ep_meta_v="1") -> 0 extra GETs
        state.seed_json(
            "channels/knightcore/episodes/ep_blank_meta/episode.json",
            {"episode_id": "ep_blank_meta", "title": "", "creator": "", "description": ""},
            metadata={"ep_meta_v": "1", "title": "", "creator": "", "description": "", "created_at": "2026-12-23T14:00:00Z"},
        )

        # 6. Legacy pre-FS-034 pending episode (no ep_meta_v) -> fetched via parallel fallback
        state.seed_json(
            "channels/knightcore/episodes/ep_legacy_pend/episode.json",
            {"episode_id": "ep_legacy_pend", "title": "Legacy Pending Title", "creator": "OldUser", "created_at": "2026-12-23T15:00:00Z"},
        )

        state.seed_json(
            "feeds/catalog.json",
            {
                "schema_version": 1,
                "entries": [
                    {
                        "channel_id": "knightcore",
                        "video_id": "ep_cat_01",
                        "title": "Catalog Curated Title",
                        "creator": "Curator",
                        "description": "Curated desc",
                        "created_at": "2026-12-20T10:00:00Z",
                        "aspect_ratio": "9:16",
                    }
                ],
                "channels": [],
            },
        )

        srv, _, gcs = _start_fs034_gcs_server(state)
        try:
            store = ChannelGCSStore(gcs_store=gcs)
            state.reset_log()
            eps = {e["episode_id"]: e for e in store.list_episodes("knightcore")}
            self.assertEqual(len(eps), 6)

            # 1) Cataloged rendered
            e1 = eps["ep_cat_01"]
            self.assertEqual(e1["title"], "Catalog Curated Title")
            self.assertEqual(e1["creator"], "Curator")
            self.assertTrue(e1["is_rendered"])
            self.assertIsNotNone(e1["poster_url"])
            self.assertIn("/thumbnail", e1["poster_url"])
            self.assertEqual(e1["preview_video_url"], e1["web_video_url"])

            # 2) Master-only rendered: poster_url MUST be None (never .mp4!), preview falls back to master
            e2 = eps["ep_master_only"]
            self.assertEqual(e2["title"], "Master Only Cut")
            self.assertIsNone(e2["poster_url"])
            self.assertEqual(e2["preview_video_url"], e2["master_media_url"])
            self.assertTrue(e2["is_rendered"])

            # 3) Watermarked preferred over master when web absent
            e3 = eps["ep_wm_03"]
            self.assertEqual(e3["preview_video_url"], e3["watermarked_media_url"])

            # 4) Corrupt video_meta.json falls back cleanly to episode.json
            e4 = eps["ep_corrupt_vm"]
            self.assertEqual(e4["title"], "Recovered From Manifest")
            self.assertEqual(e4["creator"], "Rex")

            # 5) Blank-title covering metadata episode caused 0 GETs
            e5 = eps["ep_blank_meta"]
            self.assertEqual(e5["title"], "")
            self.assertEqual(e5["created_at"], "2026-12-23T14:00:00Z")
            self.assertFalse(e5["is_rendered"])
            blank_gets = [p for op, p in state.op_log if op == "GET_MEDIA" and "ep_blank_meta" in p]
            self.assertEqual(blank_gets, [])

            # 6) Legacy pre-FS-034 pending episode hydrated via fallback
            e6 = eps["ep_legacy_pend"]
            self.assertEqual(e6["title"], "Legacy Pending Title")
            self.assertEqual(e6["creator"], "OldUser")
            self.assertFalse(e6["is_rendered"])

            # Strictly 0 binary media downloads during list_episodes()
            binary_gets = [
                p for op, p in state.op_log if op == "GET_MEDIA" and (p.endswith(".mp4") or p.endswith(".jpg"))
            ]
            self.assertEqual(binary_gets, [], f"Unexpected binary downloads during list_episodes: {binary_gets}")
        finally:
            srv.shutdown()
            srv.server_close()

    def test_05_50_episodes_performance_budget_and_real_media_proxy(self) -> None:
        # Simulate 40ms latency per fallback JSON GET to prove bounded parallelism keeps 50 episodes <= 1.5s
        state = _FS034GCSState(json_get_delay_sec=0.04)
        state.seed_json("channels/knightcore/channel.json", {"channel_id": "knightcore", "display_title": "Knightcore"})

        with tempfile.TemporaryDirectory(prefix="fs034-media-") as td:
            poster_bytes, video_bytes = _generate_tiny_real_media(Path(td))
            catalog_entries = []
            # 25 cataloged rendered episodes (including ep_00 with real poster + real faststart MP4)
            for i in range(25):
                ep_id = f"ep_20261224_{100000 + i}"
                state.seed_json(f"channels/knightcore/episodes/{ep_id}/episode.json", {"episode_id": ep_id})
                state.seed(
                    f"channels/knightcore/episodes/{ep_id}/poster_{ep_id}.jpg",
                    poster_bytes if i == 0 else b"\xff\xd8\xff\xd9",
                    "image/jpeg",
                )
                state.seed(
                    f"channels/knightcore/episodes/{ep_id}/web_{ep_id}.mp4",
                    video_bytes if i == 0 else b"mp4-stub",
                    "video/mp4",
                )
                catalog_entries.append(
                    {
                        "channel_id": "knightcore",
                        "video_id": ep_id,
                        "title": f"Rendered Episode #{i + 1}",
                        "creator": "Diesel",
                        "description": f"Rendered item {i + 1}",
                        "created_at": f"2026-12-24T12:{i:02d}:00Z",
                        "aspect_ratio": "9:16",
                    }
                )
            # 15 covering-metadata pending episodes (0 extra GETs)
            for i in range(25, 40):
                ep_id = f"ep_20261224_{100000 + i}"
                state.seed_json(
                    f"channels/knightcore/episodes/{ep_id}/episode.json",
                    {"episode_id": ep_id, "title": f"Pending Covering #{i}"},
                    metadata={"ep_meta_v": "1", "title": f"Pending Covering #{i}", "creator": "Ada", "created_at": f"2026-12-24T13:{i:02d}:00Z"},
                )
            # 10 legacy pre-FS-034 pending episodes (triggers parallel fallback JSON GETs)
            for i in range(40, 50):
                ep_id = f"ep_20261224_{100000 + i}"
                state.seed_json(
                    f"channels/knightcore/episodes/{ep_id}/episode.json",
                    {"episode_id": ep_id, "title": f"Legacy Pending #{i}", "creator": "Legacy", "created_at": f"2026-12-24T14:{i:02d}:00Z"},
                )
            state.seed_json("feeds/catalog.json", {"schema_version": 1, "entries": catalog_entries, "channels": []})

            gcs_srv, _, gcs = _start_fs034_gcs_server(state)
            films_srv = FilmsLocalServer(
                port=0,
                gcs_store=gcs,
                config={"storage": {"gcs_bucket": state.bucket, "gcs_project_id": "986841091516"}},
            )
            films_srv._get_gcs_status = lambda probe_remote=False: {  # type: ignore[method-assign]
                "configured": True,
                "ready": True,
                "bucket": state.bucket,
                "project_id": "986841091516",
            }
            films_srv.start()
            try:
                cj = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                with opener.open(films_srv.launch_url, timeout=10.0) as r:
                    self.assertEqual(r.status, 200)

                base = films_srv.base_url.rstrip("/")
                state.reset_log()
                t0 = time.perf_counter()
                with opener.open(f"{base}/api/channels/knightcore/episodes", timeout=10.0) as resp:
                    self.assertEqual(resp.status, 200)
                    payload = json.loads(resp.read().decode("utf-8"))
                elapsed = time.perf_counter() - t0

                self.assertTrue(payload["ok"])
                self.assertEqual(len(payload["episodes"]), 50)
                self.assertLessEqual(elapsed, 1.5, f"50-episode listing took {elapsed:.3f}s > 1.5s budget")

                # Verify 0 binary downloads occurred during listing
                bin_gets = [p for op, p in state.op_log if op == "GET_MEDIA" and (p.endswith(".mp4") or p.endswith(".jpg"))]
                self.assertEqual(bin_gets, [])

                # Verify real poster thumbnail proxy (HTTP 200 + JPEG SOI + Cache-Control)
                ep0 = next(e for e in payload["episodes"] if e["episode_id"] == "ep_20261224_100000")
                with opener.open(f"{base}{ep0['poster_url']}", timeout=10.0) as presp:
                    self.assertEqual(presp.status, 200)
                    self.assertIn("image/jpeg", presp.headers.get("Content-Type", ""))
                    self.assertIn("max-age=300", presp.headers.get("Cache-Control", ""))
                    raw_jpg = presp.read()
                    self.assertTrue(raw_jpg.startswith(b"\xff\xd8\xff"))

                # Verify real faststart MP4 HTTP 206 byte-range streaming proxy
                range_req = urllib.request.Request(
                    f"{base}{ep0['preview_video_url']}",
                    headers={"Range": "bytes=0-1023"},
                )
                with opener.open(range_req, timeout=10.0) as vresp:
                    self.assertEqual(vresp.status, 206)
                    self.assertEqual(vresp.headers.get("Accept-Ranges"), "bytes")
                    self.assertIn("bytes 0-", vresp.headers.get("Content-Range", ""))
                    raw_mp4_head = vresp.read()
                    self.assertIn(b"ftyp", raw_mp4_head[:64])

                # Verify retired studio UI did NOT break backend /api/batch/queue or /api/server/stop
                with opener.open(f"{base}/api/batch/queue", timeout=10.0) as bresp:
                    self.assertEqual(bresp.status, 200)
                    bdata = json.loads(bresp.read().decode("utf-8"))
                    self.assertTrue(bdata.get("ok"))

                stop_req = urllib.request.Request(
                    f"{base}/api/server/stop",
                    data=b"{}",
                    headers={
                        "Content-Type": "application/json",
                        "Origin": base,
                        "X-Platodoom-CSRF": films_srv.csrf_token,
                    },
                    method="POST",
                )
                with opener.open(stop_req, timeout=10.0) as sresp:
                    self.assertEqual(sresp.status, 200)
                    self.assertTrue(films_srv.stop_requested.wait(timeout=2.0))
            finally:
                films_srv.stop()
                gcs_srv.shutdown()
                gcs_srv.server_close()


if __name__ == "__main__":
    unittest.main()
