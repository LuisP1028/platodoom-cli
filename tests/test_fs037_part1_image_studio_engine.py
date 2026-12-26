"""
Comprehensive Part 1 Verification Suite for FS-037:
`Qwen/Qwen-Image-2.1` Image Studio Core Domain Engine, `{GCS Single Source of Truth}` Store,
Tracked Colab Worker Notebook (`notebooks/Qwen_Image_2_1_Studio.ipynb`), Isolated Staging /
Selenium Auto-Run (`films_image_studio`), Wipe Safety & 179-Entry Bundle Parity.

Runs 100% locally against a real linearizable loopback fake GCS HTTP server supporting
GET/HEAD/LIST(delimiter)/PUT(multipart+ifGenerationMatch 412)/POST(rewriteTo)/DELETE.
"""

from __future__ import annotations

import ast
import contextlib
import copy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock
import urllib.parse
import zlib
from typing import Any, Dict, List, Mapping, Optional, Tuple

import platodoom.bundle as plato_bundle
import platodoom.films_colab as films_colab
from platodoom.films import FilmsError, FilmsValidationError, MAX_UPLOAD_FILE_BYTES
from platodoom.gcs_storage import (
    CANONICAL_GCS_PREFIXES,
    FilmsGCSStore,
    GCSStorageError,
    validate_gcs_object_path,
    wipe_all_generated_videos,
)
from platodoom.image_studio import (
    DEFAULT_CONDITION_RESOLUTION,
    DEFAULT_INFERENCE_STEPS,
    DEFAULT_NUM_IMAGES,
    DEFAULT_TRUE_CFG_SCALE,
    ImageStudioGCSStore,
    MAX_PIXEL_AREA,
    OFFICIAL_1K_ASPECT_RATIOS,
    OFFICIAL_2K_ASPECT_RATIOS,
    QWEN_IMAGE_MODEL_ID,
    SESSION_ACTIVE_PATH,
    SESSION_CONTROL_PATH,
    SESSION_STALE_AFTER_SEC,
    compute_match_image_dimensions,
    detect_image_has_alpha,
    format_rgba_effective_prompt,
    inspect_studio_image_payload,
    resolve_and_validate_dimensions,
    validate_explicit_dimensions,
    validate_job_request,
    validate_media_proxy_path,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "Qwen_Image_2_1_Studio.ipynb"


# ---------------------------------------------------------------------------
# Pure-Stdlib Synthetic Image Generators (PNG RGB/RGBA/tRNS, JPEG, WebP)
# ---------------------------------------------------------------------------
def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _make_png(width: int = 16, height: int = 16, *, color_type: int = 6, with_trns: bool = False) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    bpp = {2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter type 0
        for x in range(width):
            if color_type == 6:
                # Half transparent pixels so real alpha < 255 is present
                alpha = 64 if (x + y) % 2 == 0 else 255
                rows.extend((120, 40, 200, alpha))
            elif color_type == 2:
                rows.extend((120, 40, 200))
            elif color_type == 4:
                rows.extend((128, 100))
            else:
                rows.append(0)
    chunks = [_png_chunk(b"IHDR", ihdr)]
    if color_type == 3:
        chunks.append(_png_chunk(b"PLTE", bytes([255, 0, 0, 0, 255, 0])))
        if with_trns:
            chunks.append(_png_chunk(b"tRNS", bytes([0, 255])))
    chunks.append(_png_chunk(b"IDAT", zlib.compress(bytes(rows))))
    chunks.append(_png_chunk(b"IEND", b""))
    return b"\x89PNG\r\n\x1a\n" + b"".join(chunks)


def _make_minimal_jpeg(width: int = 64, height: int = 48) -> bytes:
    sof0_payload = struct.pack(">BHHB", 8, height, width, 3) + bytes([1, 0x11, 0, 2, 0x11, 1, 3, 0x11, 1])
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload
    return b"\xff\xd8" + sof0 + b"\xff\xd9"


def _make_minimal_webp_vp8x(width: int = 128, height: int = 96, *, has_alpha: bool = True) -> bytes:
    flags = 0x10 if has_alpha else 0x00
    vp8x_data = (
        bytes([flags, 0, 0, 0])
        + int(width - 1).to_bytes(3, "little")
        + int(height - 1).to_bytes(3, "little")
    )
    chunk = b"VP8X" + struct.pack("<I", len(vp8x_data)) + vp8x_data
    riff_payload = b"WEBP" + chunk
    return b"RIFF" + struct.pack("<I", len(riff_payload)) + riff_payload


def _make_minimal_webp_vp8l(width: int = 128, height: int = 96, *, has_alpha: bool = True) -> bytes:
    bits = ((width - 1) & 0x3FFF) | (((height - 1) & 0x3FFF) << 14) | ((1 if has_alpha else 0) << 28)
    vp8l_data = b"\x2f" + struct.pack("<I", bits) + b"\x00" * 16
    chunk = b"VP8L" + struct.pack("<I", len(vp8l_data)) + vp8l_data
    riff_payload = b"WEBP" + chunk
    return b"RIFF" + struct.pack("<I", len(riff_payload)) + riff_payload


# ---------------------------------------------------------------------------
# Linearizable Loopback Fake GCS HTTP Server (with rewriteTo + OCC 412)
# ---------------------------------------------------------------------------
class _LoopbackGCSState:
    def __init__(self, bucket: str = "platodoom-image-studio-test") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 100
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []

    def seed(
        self,
        name: str,
        data: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: Optional[Dict[str, str]] = None,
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
                "timeCreated": now,
                "updated": now,
                "metadata": dict(metadata or {}),
                "_bytes": bytes(data),
            }
            return gen

    def seed_json(self, name: str, obj: Mapping[str, Any]) -> str:
        raw = (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        return self.seed(name, raw, content_type="application/json")

    def read_json(self, name: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            rec = self.objects.get(name)
            if rec is None:
                return None
            return json.loads(rec["_bytes"].decode("utf-8"))

    def read_bytes(self, name: str) -> Optional[bytes]:
        with self.lock:
            rec = self.objects.get(name)
            return bytes(rec["_bytes"]) if rec is not None else None


def _start_loopback_gcs_server(state: _LoopbackGCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
    rewrite_re = re.compile(
        rf"^/storage/v1/b/{re.escape(state.bucket)}/o/(.+)/rewriteTo/b/{re.escape(state.bucket)}/o/(.+)$"
    )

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
                self._send_json(200, {"kind": "storage#bucket", "name": state.bucket})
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
                        meta = None
                    else:
                        raw = None
                        ctype = ""
                        gen = str(rec["generation"])
                        meta = {k: v for k, v in rec.items() if k != "_bytes"}
                if raw is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(raw)))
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
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""

            # Server-side GCS rewriteTo
            m_rw = rewrite_re.match(parsed.path)
            if m_rw is not None:
                src_name = urllib.parse.unquote(m_rw.group(1))
                dst_name = urllib.parse.unquote(m_rw.group(2))
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                with state.lock:
                    src_rec = state.objects.get(src_name)
                    if src_rec is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Source Not Found"}})
                        return
                    dst_existing = state.objects.get(dst_name)
                    cur_dst_gen = str(dst_existing["generation"]) if dst_existing else "0"
                    if if_gen is not None and str(if_gen) != cur_dst_gen:
                        state.op_log.append(("REWRITE_412", dst_name, {"src": src_name, "if_gen": if_gen}))
                        self._send_json(412, {"error": {"code": 412, "message": "Destination already exists"}})
                        return
                    state.next_gen += 1
                    gen = str(state.next_gen)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    new_rec = {
                        "bucket": state.bucket,
                        "name": dst_name,
                        "generation": gen,
                        "etag": f'"{gen}"',
                        "size": str(len(src_rec["_bytes"])),
                        "contentType": src_rec["contentType"],
                        "timeCreated": now,
                        "updated": now,
                        "metadata": dict(src_rec.get("metadata") or {}),
                        "_bytes": bytes(src_rec["_bytes"]),
                    }
                    state.objects[dst_name] = new_rec
                    state.op_log.append(("REWRITE", dst_name, {"src": src_name}))
                    res_obj = {k: v for k, v in new_rec.items() if k != "_bytes"}
                self._send_json(200, {"kind": "storage#rewriteResponse", "done": True, "resource": res_obj})
                return

            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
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
                state.op_log.append(("PUT", name, {"size": len(payload_bytes)}))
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


# ---------------------------------------------------------------------------
# 1. Qwen/Qwen-Image-2.1 Pure Domain Contract & Validation Matrix (§2)
# ---------------------------------------------------------------------------
class TestQwenImage21DomainContracts(unittest.TestCase):
    def test_t2i_single_edit_multi_ref_and_11_ref_rejection(self) -> None:
        # 0 refs -> t2i, default 2048x2048, steps=40, true_cfg_scale=1.0, use_kv_cache=True
        t2i = validate_job_request({"prompt": "A medieval castle at dusk."})
        self.assertEqual(t2i["model_id"], QWEN_IMAGE_MODEL_ID)
        self.assertEqual(t2i["mode"], "t2i")
        self.assertEqual((t2i["width"], t2i["height"]), (2048, 2048))
        self.assertEqual(t2i["resolution_tier"], "2k")
        self.assertEqual(t2i["aspect_ratio_spec"], "1:1")
        self.assertEqual(t2i["num_inference_steps"], DEFAULT_INFERENCE_STEPS)
        self.assertEqual(t2i["true_cfg_scale"], DEFAULT_TRUE_CFG_SCALE)
        self.assertIsNone(t2i["negative_prompt"])
        self.assertEqual(t2i["num_images_per_prompt"], DEFAULT_NUM_IMAGES)
        self.assertEqual(t2i["condition_resolution"], DEFAULT_CONDITION_RESOLUTION)
        self.assertTrue(t2i["use_kv_cache"])

        # 1 ref -> single_edit, default match_image_1
        ref1 = {
            "gcs_object_path": "refs/people/hero.png",
            "width": 1600,
            "height": 900,
            "has_alpha": True,
        }
        edit1 = validate_job_request({"prompt": "Change the armor to gold.", "references": [ref1]})
        self.assertEqual(edit1["mode"], "single_edit")
        self.assertEqual(edit1["aspect_ratio_spec"], "match_image_1")
        self.assertEqual(edit1["references"][0]["slot"], 1)
        self.assertEqual(edit1["references"][0]["tag"], "<image1>")
        self.assertEqual(edit1["references"][0]["source_kind"], "library_ref")
        self.assertEqual(edit1["width"] % 32, 0)
        self.assertEqual(edit1["height"] % 32, 0)
        self.assertGreater(edit1["width"], edit1["height"])

        # 10 refs -> multi_ref with exact <image1>..<image10>
        refs10 = [
            {"gcs_object_path": f"image_studio/uploads/upl_{i:02d}/img_{i}.png", "width": 1024, "height": 1024, "has_alpha": False}
            for i in range(1, 11)
        ]
        multi = validate_job_request({"prompt": "Combine <image1> and <image10>.", "references": refs10})
        self.assertEqual(multi["mode"], "multi_ref")
        self.assertEqual([r["tag"] for r in multi["references"]], [f"<image{i}>" for i in range(1, 11)])
        self.assertEqual([r["slot"] for r in multi["references"]], list(range(1, 11)))

        # 11 refs -> fail fast TOO_MANY_REFERENCE_IMAGES
        refs11 = refs10 + [{"gcs_object_path": "refs/styles/extra.png", "width": 1024, "height": 1024}]
        with self.assertRaises(FilmsValidationError) as ctx:
            validate_job_request({"prompt": "Too many refs", "references": refs11})
        self.assertEqual(ctx.exception.code, "TOO_MANY_REFERENCE_IMAGES")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_official_2k_1k_presets_match_image_math_and_strict_raw_dims(self) -> None:
        for ar, expected in OFFICIAL_2K_ASPECT_RATIOS.items():
            w, h, tier, spec = resolve_and_validate_dimensions(aspect_ratio_spec=ar, resolution_tier="2k")
            self.assertEqual((w, h), expected)
            self.assertEqual(tier, "2k")
            self.assertEqual(spec, ar)
            self.assertEqual(w % 32, 0)
            self.assertEqual(h % 32, 0)
            self.assertLessEqual(w * h, MAX_PIXEL_AREA)

        for ar, expected in OFFICIAL_1K_ASPECT_RATIOS.items():
            w, h, tier, spec = resolve_and_validate_dimensions(aspect_ratio_spec=ar, resolution_tier="1k")
            self.assertEqual((w, h), expected)
            self.assertEqual(tier, "1k")
            self.assertEqual(w % 32, 0)
            self.assertEqual(h % 32, 0)

        # Match image calculator across wide, tall, square, and extreme ratios
        for sw, sh in [(1000, 1000), (1920, 1080), (1080, 1920), (4000, 500), (500, 4000), (1, 100000)]:
            for tier in ("2k", "1k"):
                w, h = compute_match_image_dimensions(sw, sh, tier)
                self.assertEqual(w % 32, 0)
                self.assertEqual(h % 32, 0)
                self.assertGreaterEqual(w, 512)
                self.assertGreaterEqual(h, 512)
                self.assertLessEqual(w, 2752)
                self.assertLessEqual(h, 2752)
                self.assertLessEqual(w * h, MAX_PIXEL_AREA)

        # Strict raw explicit dimension failures (zero silent clamping!)
        for bad_w, bad_h in [
            (1025, 1024),   # not multiple of 32
            (1024, 1023),   # not multiple of 32
            (480, 1024),    # < 512
            (2784, 1024),   # > 2752
            (2752, 2048),   # area 5,636,096 > 4,300,800
            (True, 1024),   # bool rejected
        ]:
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_explicit_dimensions(bad_w, bad_h)
            self.assertEqual(ctx.exception.code, "INVALID_DIMENSIONS")

        # Partial width without height rejected
        with self.assertRaises(FilmsValidationError) as ctx:
            resolve_and_validate_dimensions(width=1024, height=None)
        self.assertEqual(ctx.exception.code, "INVALID_DIMENSIONS")

    def test_condition_resolution_cfg_steps_variations_seed_and_model_gates(self) -> None:
        refs3 = [{"gcs_object_path": f"refs/people/p{i}.png", "width": 1024, "height": 1024} for i in range(3)]
        refs4 = refs3 + [{"gcs_object_path": "refs/people/p3.png", "width": 1024, "height": 1024}]

        # 3 refs with 1536 and 4 refs with 0 or 2048 all allowed (FS-040 retired custom multi-ref VRAM clamp!)
        ok3 = validate_job_request({"prompt": "Combine <image1> <image2> <image3>", "references": refs3, "condition_resolution": 1536})
        self.assertEqual(ok3["condition_resolution"], 1536)

        ok4_native = validate_job_request({"prompt": "4 refs native", "references": refs4, "condition_resolution": 0})
        self.assertEqual(ok4_native["condition_resolution"], 0)

        ok4_2k = validate_job_request({"prompt": "4 refs 2048", "references": refs4, "condition_resolution": 2048})
        self.assertEqual(ok4_2k["condition_resolution"], 2048)

        # Legacy use_kv_cache=False maps cleanly to kv_cache_device="off"
        ok_kv_off = validate_job_request({"prompt": "KV off", "use_kv_cache": False})
        self.assertEqual(ok_kv_off["kv_cache_device"], "off")
        self.assertFalse(ok_kv_off["use_kv_cache"])

        # Strict CFG pairing
        for bad_cfg in (
            {"prompt": "x", "true_cfg_scale": 4.0},
            {"prompt": "x", "true_cfg_scale": 4.0, "negative_prompt": "   "},
            {"prompt": "x", "true_cfg_scale": 1.0, "negative_prompt": "blurry"},
            {"prompt": "x", "true_cfg_scale": 12.0, "negative_prompt": "blurry"},
        ):
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_job_request(bad_cfg)
            self.assertEqual(ctx.exception.code, "INVALID_CFG_CONFIGURATION")

        ok_cfg = validate_job_request({"prompt": "sharp portrait", "true_cfg_scale": 4.0, "negative_prompt": "blurry"})
        self.assertEqual(ok_cfg["true_cfg_scale"], 4.0)
        self.assertEqual(ok_cfg["negative_prompt"], "blurry")

        # Steps, num_images, seed, prompt, model_id, contradictory kv_cache settings
        for bad_payload, expected_code in [
            ({"prompt": "   "}, "EMPTY_PROMPT"),
            ({"prompt": "x", "num_inference_steps": 9}, "INVALID_STEPS"),
            ({"prompt": "x", "num_inference_steps": 61}, "INVALID_STEPS"),
            ({"prompt": "x", "num_images_per_prompt": 0}, "INVALID_NUM_IMAGES"),
            ({"prompt": "x", "num_images_per_prompt": 5}, "INVALID_NUM_IMAGES"),
            ({"prompt": "x", "seed": -1}, "INVALID_SEED"),
            ({"prompt": "x", "seed": 2 ** 31}, "INVALID_SEED"),
            ({"prompt": "x", "model_id": "Qwen/Qwen-Image-2.1-Turbo"}, "UNSUPPORTED_MODEL_ID"),
            ({"prompt": "x", "model_id": "Comfy-Org/Qwen-Image-2.1"}, "UNSUPPORTED_MODEL_ID"),
            ({"prompt": "x", "use_kv_cache": False, "kv_cache_device": "gpu"}, "INVALID_KV_CACHE_SETTING"),
            ({"prompt": "x", "kv_cache_device": "invalid"}, "INVALID_KV_CACHE_DEVICE"),
        ]:
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_job_request(bad_payload)
            self.assertEqual(ctx.exception.code, expected_code, f"Payload {bad_payload} raised {ctx.exception.code}")

    def test_rgba_prompt_wrapper_and_lossless_alpha_detection(self) -> None:
        self.assertEqual(format_rgba_effective_prompt("  A ruby sword  ", False), "A ruby sword")
        wrapped1 = format_rgba_effective_prompt("A ruby sword", True)
        wrapped2 = format_rgba_effective_prompt("A ruby sword.", True)
        expected = (
            "This is an RGBA image with transparency. A ruby sword. "
            "The image has alpha channel and the background is transparent."
        )
        self.assertEqual(wrapped1, expected)
        self.assertEqual(wrapped2, expected)
        # Idempotent double-wrap protection
        self.assertEqual(format_rgba_effective_prompt(wrapped1, True), expected)

        # Alpha detection across PNG RGBA, PNG RGB, PNG indexed+tRNS, WebP VP8X/VP8L, JPEG
        png_rgba = _make_png(32, 24, color_type=6)
        png_rgb = _make_png(32, 24, color_type=2)
        png_trns = _make_png(32, 24, color_type=3, with_trns=True)
        png_idx = _make_png(32, 24, color_type=3, with_trns=False)
        jpeg_bytes = _make_minimal_jpeg(64, 48)
        webp_vp8x_a = _make_minimal_webp_vp8x(128, 96, has_alpha=True)
        webp_vp8x_no = _make_minimal_webp_vp8x(128, 96, has_alpha=False)
        webp_vp8l_a = _make_minimal_webp_vp8l(128, 96, has_alpha=True)
        webp_vp8l_no = _make_minimal_webp_vp8l(128, 96, has_alpha=False)

        self.assertTrue(inspect_studio_image_payload(png_rgba, "sprite.png")["has_alpha"])
        self.assertFalse(inspect_studio_image_payload(png_rgb, "photo.png")["has_alpha"])
        self.assertTrue(detect_image_has_alpha(png_trns, "png"))
        self.assertFalse(detect_image_has_alpha(png_idx, "png"))
        self.assertFalse(inspect_studio_image_payload(jpeg_bytes, "photo.jpg")["has_alpha"])
        self.assertTrue(inspect_studio_image_payload(webp_vp8x_a, "sticker.webp")["has_alpha"])
        self.assertFalse(inspect_studio_image_payload(webp_vp8x_no, "opaque.webp")["has_alpha"])
        self.assertTrue(inspect_studio_image_payload(webp_vp8l_a, "lossless.webp")["has_alpha"])
        self.assertFalse(inspect_studio_image_payload(webp_vp8l_no, "lossless_no.webp")["has_alpha"])

        # Reject unsupported & corrupt payloads
        for bad_bytes, fname, exp_code in [
            (b"%PDF-1.7\n...", "doc.pdf", "UNSUPPORTED_IMAGE_FORMAT"),
            (b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "icon.svg", "UNSUPPORTED_IMAGE_FORMAT"),
            (b"GIF89a" + b"\x00" * 30, "anim.gif", "UNSUPPORTED_IMAGE_FORMAT"),
            (b"\x00\x00\x00\x18ftypheic" + b"\x00" * 30, "pic.heic", "UNSUPPORTED_IMAGE_FORMAT"),
            (b"\x89PNG\r\n\x1a\nTRUNCATED", "broken.png", "CORRUPT_IMAGE"),
        ]:
            with self.assertRaises(FilmsValidationError) as ctx:
                inspect_studio_image_payload(bad_bytes, fname)
            self.assertEqual(ctx.exception.code, exp_code)

        # Reject > 25 MiB
        with self.assertRaises(FilmsValidationError) as ctx:
            inspect_studio_image_payload(b"\x89PNG" + b"\x00" * (MAX_UPLOAD_FILE_BYTES + 1), "huge.png")
        self.assertEqual(ctx.exception.code, "FILE_TOO_LARGE")


# ---------------------------------------------------------------------------
# 2. ImageStudioGCSStore Full Lifecycle, Security, Staleness & Wipe Safety
# ---------------------------------------------------------------------------
class TestImageStudioGCSStoreLifecycle(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.fake_now = [1_750_000_000.0]
        self.store = ImageStudioGCSStore(self.gcs, now_fn=lambda: self.fake_now[0])

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def test_upload_rgba_media_proxy_25mb_and_traversal_guards(self) -> None:
        self.assertIn("image_studio/", CANONICAL_GCS_PREFIXES)
        self.assertEqual(validate_gcs_object_path("image_studio/session/active.json"), "image_studio/session/active.json")

        png_rgba = _make_png(48, 32, color_type=6)
        up = self.store.upload_reference_image(png_rgba, "hero sprite.png")
        self.assertTrue(up["ok"])
        self.assertTrue(up["has_alpha"])
        self.assertEqual((up["width"], up["height"]), (48, 32))
        self.assertTrue(up["gcs_object_path"].startswith("image_studio/uploads/"))

        # Exact byte-for-byte preservation on readback
        raw_back, _ = self.store.read_media_bytes(up["gcs_object_path"])
        self.assertEqual(raw_back, png_rgba)

        # > 16 MiB (17 MiB) readback succeeds (proving 25 MiB cap instead of 16 MiB default!)
        big_17mb = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (17 * 1024 * 1024))
        self.state.seed("image_studio/jobs/img_big/outputs/out_01.png", big_17mb, content_type="image/png")
        got_big, _ = self.store.read_media_bytes("image_studio/jobs/img_big/outputs/out_01.png")
        self.assertEqual(len(got_big), len(big_17mb))

        # Path traversal -> 400; foreign prefix -> 403
        with self.assertRaises(FilmsValidationError) as c400:
            validate_media_proxy_path("image_studio/../channels/secret.png")
        self.assertEqual(c400.exception.status_code, 400)
        self.assertEqual(c400.exception.code, "INVALID_MEDIA_PATH")

        with self.assertRaises(FilmsError) as c403:
            self.store.read_media_bytes("channels/knightcore/episode.mp4")
        self.assertEqual(c403.exception.status_code, 403)
        self.assertEqual(c403.exception.code, "FORBIDDEN_MEDIA_PATH")

    def test_topological_create_list_cancel_delete_and_server_side_promote(self) -> None:
        # Seed legacy refs/ image WITHOUT custom metadata so create_job inspects raw header bytes
        legacy_png = _make_png(64, 32, color_type=6)
        self.state.seed("refs/people/knight.png", legacy_png, content_type="image/png")

        self.state.op_log.clear()
        created = self.store.create_job(
            {
                "prompt": "Make the knight hold a glowing torch",
                "references": [{"gcs_object_path": "refs/people/knight.png"}],
                "transparent_background": True,
            }
        )
        job = created["job"]
        jid = job["job_id"]
        self.assertEqual(job["mode"], "single_edit")
        self.assertTrue(job["references"][0]["has_alpha"])
        self.assertEqual((job["references"][0]["width"], job["references"][0]["height"]), (64, 32))
        self.assertGreater(job["width"], job["height"])  # matched 2:1 aspect ratio

        # Verify topological write order: job.json PUT strictly BEFORE inbox/<job_id>.json PUT
        put_paths = [p for (op, p, _) in self.state.op_log if op == "PUT"]
        self.assertEqual(put_paths.index(f"image_studio/jobs/{jid}/job.json") + 1, put_paths.index(f"image_studio/inbox/{jid}.json"))

        # Missing reference fails fast
        with self.assertRaises(FilmsValidationError) as cm:
            self.store.create_job({"prompt": "Edit", "references": [{"gcs_object_path": "refs/people/missing.png"}]})
        self.assertEqual(cm.exception.code, "REFERENCE_NOT_FOUND")

        # list_jobs uses delimiter="/" and returns newest first
        self.fake_now[0] += 5.0
        created2 = self.store.create_job({"prompt": "Second T2I job"})
        jid2 = created2["job"]["job_id"]
        listed = self.store.list_jobs(limit=50)
        self.assertEqual([j["job_id"] for j in listed["jobs"]], [jid2, jid])

        # Cancel queued job -> immediately cancelled + inbox deleted
        c_res = self.store.cancel_job(jid2)
        self.assertTrue(c_res["cancelled_immediately"])
        self.assertEqual(c_res["job"]["status"], "cancelled")
        self.assertNotIn(f"image_studio/inbox/{jid2}.json", self.state.objects)

        # Cancel running job -> sets cancel_requested=True and leaves inbox for worker cleanup
        j1_doc = self.state.read_json(f"image_studio/jobs/{jid}/job.json")
        assert j1_doc is not None
        j1_doc["status"] = "running"
        self.state.seed_json(f"image_studio/jobs/{jid}/job.json", j1_doc)
        c_run = self.store.cancel_job(jid)
        self.assertFalse(c_run["cancelled_immediately"])
        self.assertTrue(c_run["job"]["cancel_requested"])
        self.assertIn(f"image_studio/inbox/{jid}.json", self.state.objects)

        # Mark completed with an RGBA output PNG, test 409 on cancel, and test server-side promote
        out_png = _make_png(32, 32, color_type=6)
        out_path = f"image_studio/jobs/{jid}/outputs/out_01.png"
        self.state.seed(out_path, out_png, content_type="image/png")
        j1_doc["status"] = "completed"
        j1_doc["outputs"] = [
            {
                "index": 0,
                "filename": "out_01.png",
                "gcs_object_path": out_path,
                "width": 32,
                "height": 32,
                "size_bytes": len(out_png),
                "has_alpha": True,
                "seed_used": 123,
            }
        ]
        self.state.seed_json(f"image_studio/jobs/{jid}/job.json", j1_doc)

        with self.assertRaises(FilmsError) as c409:
            self.store.cancel_job(jid)
        self.assertEqual(c409.exception.status_code, 409)
        self.assertEqual(c409.exception.code, "JOB_ALREADY_TERMINAL")

        # Promote to refs/assets/weapons/ via server-side rewriteTo (0 media downloads!)
        self.state.op_log.clear()
        prom1 = self.store.promote_output_to_reference_library(
            jid,
            output_index=0,
            category="assets",
            asset_subfolder="weapons",
            filename="torch_sword.png",
            conflict_policy="unique_suffix",
        )
        self.assertEqual(prom1["destination_gcs_path"], "refs/assets/weapons/torch_sword.png")
        self.assertEqual(self.state.read_bytes("refs/assets/weapons/torch_sword.png"), out_png)
        # Zero GET_MEDIA downloads on the PNG (pure server-side rewriteTo)
        png_downloads = [p for (op, p, _) in self.state.op_log if op == "GET_MEDIA" and p.endswith(".png")]
        self.assertEqual(png_downloads, [])
        self.assertTrue(any(op == "REWRITE" for (op, _, _) in self.state.op_log))

        # Second promote with unique_suffix produces distinct filename; ask raises 409; replace overwrites
        prom2 = self.store.promote_output_to_reference_library(
            jid, output_index=0, category="assets", asset_subfolder="weapons", filename="torch_sword.png", conflict_policy="unique_suffix"
        )
        self.assertNotEqual(prom2["destination_gcs_path"], prom1["destination_gcs_path"])
        with self.assertRaises(GCSStorageError) as cask:
            self.store.promote_output_to_reference_library(
                jid, output_index=0, category="assets", asset_subfolder="weapons", filename="torch_sword.png", conflict_policy="ask"
            )
        self.assertEqual(cask.exception.status_code, 409)
        prom_rep = self.store.promote_output_to_reference_library(
            jid, output_index=0, category="people", filename="hero_portrait.png", conflict_policy="replace"
        )
        self.assertEqual(prom_rep["destination_gcs_path"], "refs/people/hero_portrait.png")

        # delete_job removes job objects & inbox but preserves promoted refs/!
        del_res = self.store.delete_job(jid)
        self.assertTrue(del_res["ok"])
        self.assertNotIn(f"image_studio/jobs/{jid}/job.json", self.state.objects)
        self.assertNotIn(out_path, self.state.objects)
        self.assertIn("refs/assets/weapons/torch_sword.png", self.state.objects)
        self.assertIn("refs/people/hero_portrait.png", self.state.objects)

    def test_staleness_45s_detection_worker_lost_recovery_and_wipe_videos_preservation(self) -> None:
        # Seed live session + 1 stuck running job + 1 waiting queued job
        now_iso = datetime.fromtimestamp(self.fake_now[0], tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.state.seed_json(
            SESSION_ACTIVE_PATH,
            {
                "schema_version": "1.0",
                "session_id": "img_sess_dead_01",
                "worker_token": "wt_dead",
                "state": "generating",
                "active_job_id": "img_stuck_01",
                "updated_at": now_iso,
                "started_at": now_iso,
            },
        )
        self.state.seed_json(
            "image_studio/jobs/img_stuck_01/job.json",
            {
                "job_id": "img_stuck_01",
                "status": "running",
                "claimed_by_session_id": "img_sess_dead_01",
                "updated_at": now_iso,
            },
        )
        self.state.seed_json("image_studio/inbox/img_stuck_01.json", {"job_id": "img_stuck_01"})
        self.state.seed_json(
            "image_studio/jobs/img_queued_02/job.json",
            {
                "job_id": "img_queued_02",
                "status": "queued",
                "claimed_by_session_id": None,
                "updated_at": now_iso,
            },
        )
        self.state.seed_json("image_studio/inbox/img_queued_02.json", {"job_id": "img_queued_02"})

        # At +30s (<= 45s): still live
        self.fake_now[0] += 30.0
        st_live = self.store.get_session_status()
        self.assertTrue(st_live["is_live"])
        self.assertFalse(st_live["is_stale"])
        self.assertEqual(st_live["state"], "generating")
        self.assertEqual(st_live["reconciled_job_ids"], [])

        # At +46s (> 45s): stale + stuck running job reconciled to WORKER_LOST, queued job untouched!
        self.fake_now[0] += 16.0
        st_stale = self.store.get_session_status()
        self.assertFalse(st_stale["is_live"])
        self.assertTrue(st_stale["is_stale"])
        self.assertEqual(st_stale["state"], "stale")
        self.assertEqual(st_stale["reconciled_job_ids"], ["img_stuck_01"])

        stuck_doc = self.state.read_json("image_studio/jobs/img_stuck_01/job.json")
        assert stuck_doc is not None
        self.assertEqual(stuck_doc["status"], "failed")
        self.assertEqual(stuck_doc["error"]["code"], "WORKER_LOST")
        self.assertNotIn("image_studio/inbox/img_stuck_01.json", self.state.objects)

        queued_doc = self.state.read_json("image_studio/jobs/img_queued_02/job.json")
        assert queued_doc is not None
        self.assertEqual(queued_doc["status"], "queued")
        self.assertIn("image_studio/inbox/img_queued_02.json", self.state.objects)

        # wipe_all_generated_videos preserves ALL image_studio/ and refs/ objects
        self.state.seed("refs/people/keep.png", _make_png(), content_type="image/png")
        self.state.seed("channels/knightcore/channel.json", b'{"channel_id":"knightcore"}', content_type="application/json")
        self.state.seed("channels/knightcore/episodes/ep01/final.mp4", b"FAKE_MP4", content_type="video/mp4")
        self.state.seed_json("feeds/catalog.json", {"schema_version": 1, "channels": {}, "entries": []})

        wipe_res = wipe_all_generated_videos(self.gcs, confirm_wipe=True)
        self.assertTrue(wipe_res["ok"])
        self.assertNotIn("channels/knightcore/episodes/ep01/final.mp4", self.state.objects)
        self.assertIn("refs/people/keep.png", self.state.objects)
        self.assertIn(SESSION_ACTIVE_PATH, self.state.objects)
        self.assertIn("image_studio/jobs/img_queued_02/job.json", self.state.objects)
        self.assertGreater(wipe_res["preserved_counts_before"]["image_studio/"], 0)
        self.assertEqual(
            wipe_res["preserved_counts_before"]["image_studio/"],
            wipe_res["preserved_counts_after"]["image_studio/"],
        )


# ---------------------------------------------------------------------------
# 3. Colab Staging, Secret Guard, Drive Auth & Isolated Auto-Run (films_colab)
# ---------------------------------------------------------------------------
class TestImageStudioColabStagingAndIsolation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {"PLATODOOM_HOME": str(Path(self.tmp.name) / ".platodoom"), "HOME": self.tmp.name}
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)

    def tearDown(self) -> None:
        films_colab.stop_image_studio_colab_autorun(wait_sec=2.0)
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def test_stamping_preserves_disk_template_metadata_and_blocks_secret_leaks(self) -> None:
        disk_before = NOTEBOOK_PATH.read_bytes()
        nb_dict, nb_name, _ = films_colab.build_configured_image_studio_notebook_dict(
            gcs_bucket="my-studio-bucket",
            gcs_project_id="986841091516",
            session_id="img_sess_20261226_abc123",
            idle_timeout_min=45,
            session_soft_limit_sec=14400,
            repo_dir=REPO_ROOT,
            env=self.env,
        )
        self.assertEqual(nb_name, "Qwen_Image_2_1_Studio.ipynb")
        self.assertEqual(NOTEBOOK_PATH.read_bytes(), disk_before)  # ZERO disk mutation!
        self.assertEqual(nb_dict["metadata"]["colab"]["gpuType"], "A100")
        self.assertEqual(nb_dict["metadata"]["colab"]["machine_shape"], "hm")

        c1_src = "".join(nb_dict["cells"][1]["source"])
        self.assertIn('GCS_BUCKET = "my-studio-bucket"', c1_src)
        self.assertIn('SESSION_ID = "img_sess_20261226_abc123"', c1_src)
        self.assertIn("IDLE_TIMEOUT_MIN = 45", c1_src)
        self.assertIn("SESSION_SOFT_LIMIT_SEC = 14400", c1_src)
        self.assertIn('WEIGHT_PRECISION = "bf16"', c1_src)

        # Secret leak guard rejects injected tokens
        for bad_secret in ("hf_" + "A" * 30, "AIzaSy" + "B" * 28, "-----BEGIN PRIVATE KEY-----"):
            bad_nb = copy.deepcopy(nb_dict)
            bad_nb["cells"][1]["source"].append(f"# {bad_secret}\n")
            with self.assertRaises(FilmsError) as cs:
                films_colab._assert_notebook_has_no_hardcoded_secrets(bad_nb, nb_name)
            self.assertEqual(cs.exception.code, "NOTEBOOK_SECRET_LEAK")

        # Filename traversal guard
        with self.assertRaises(FilmsValidationError) as cf:
            films_colab.resolve_staged_image_studio_notebook_path("../evil.ipynb", env=self.env)
        self.assertEqual(cf.exception.code, "INVALID_FILENAME")

    def test_open_tab_drive_sync_and_fail_fast_drive_auth_required(self) -> None:
        # Happy path open_tab
        def _fake_drive_sync(nb_bytes: bytes, *, drive_filename: str, **kwargs: Any) -> Dict[str, Any]:
            self.assertIn("Qwen_Image_2_1_Studio", drive_filename)
            return {
                "file_id": "driveFileImg123",
                "colab_url": "https://colab.research.google.com/drive/driveFileImg123",
                "folder_name": "PLATODOOM_COLAB_LAUNCHERS",
                "name": drive_filename,
                "mode": "create",
            }

        res = films_colab.launch_image_studio_on_colab(
            self.gcs,
            mode="open_tab",
            session_id="img_sess_tab_01",
            repo_dir=REPO_ROOT,
            env=self.env,
            drive_sync_fn=_fake_drive_sync,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["colab_url"], "https://colab.research.google.com/drive/driveFileImg123")
        self.assertNotIn("#create=true", res["colab_url"])
        self.assertEqual(res["download_url"], "/api/image-studio/notebook/Qwen_Image_2_1_Studio.ipynb")
        local_p = Path(res["local_notebook_path"])
        self.assertTrue(local_p.is_file())
        self.assertEqual(stat.S_IMODE(local_p.stat().st_mode), 0o600)
        self.assertIn("image_studio/launchers/Qwen_Image_2_1_Studio.ipynb", self.state.objects)

        # Missing Drive auth -> HTTP 401 DRIVE_AUTH_REQUIRED with download_url
        def _fail_drive_auth(*args: Any, **kwargs: Any) -> Dict[str, Any]:
            raise FilmsError("DRIVE_AUTH_REQUIRED", "Drive write scope missing.", status_code=401)

        with self.assertRaises(FilmsError) as cd:
            films_colab.launch_image_studio_on_colab(
                self.gcs,
                mode="open_tab",
                repo_dir=REPO_ROOT,
                env=self.env,
                drive_sync_fn=_fail_drive_auth,
            )
        self.assertEqual(cd.exception.code, "DRIVE_AUTH_REQUIRED")
        self.assertEqual(cd.exception.status_code, 401)
        self.assertEqual(cd.exception.details.get("download_url"), "/api/image-studio/notebook/Qwen_Image_2_1_Studio.ipynb")

    def test_isolated_autorun_concurrency_with_minimax_and_receipt_first_unassign(self) -> None:
        # Simulate active MiniMax direct & batch states simultaneously!
        with films_colab._AUTORUN_LOCK:
            orig_direct = copy.deepcopy(films_colab._AUTORUN_STATE)
            films_colab._AUTORUN_STATE["active"] = True
            films_colab._AUTORUN_STATE["state"] = "running"
            films_colab._AUTORUN_STATE["run_id"] = "minimax_direct_active_01"
        with films_colab._BATCH_AUTORUN_LOCK:
            orig_batch = copy.deepcopy(films_colab._BATCH_AUTORUN_STATE)
            films_colab._BATCH_AUTORUN_STATE["active"] = True
            films_colab._BATCH_AUTORUN_STATE["state"] = "running"

        try:
            finished_ev = threading.Event()

            def _fake_worker(run_id: str, cancel_ev: threading.Event, staged: Mapping[str, Any], **kwargs: Any) -> Dict[str, Any]:
                finished_ev.wait(timeout=2.0)
                return {
                    "ok": True,
                    "state": "offline",
                    "stop_reason": "user_shutdown",
                    "receipt": {"session_id": staged["session_id"], "stop_reason": "user_shutdown", "unassign_invoked": True},
                }

            launch = films_colab.launch_image_studio_on_colab(
                self.gcs,
                mode="autorun",
                session_id="img_sess_ar_01",
                repo_dir=REPO_ROOT,
                env=self.env,
                worker_fn=_fake_worker,
            )
            self.assertTrue(launch["ok"])
            self.assertTrue(launch["autorun"]["active"])

            # Verify MiniMax direct & batch states were 100% UNTOUCHED!
            self.assertTrue(films_colab.get_episode_colab_autorun_status()["active"])
            self.assertEqual(films_colab.get_episode_colab_autorun_status()["run_id"], "minimax_direct_active_01")
            self.assertTrue(films_colab.get_batch_colab_autorun_status()["active"])

            finished_ev.set()
            deadline = time.time() + 3.0
            while time.time() < deadline and films_colab.get_image_studio_colab_autorun_status()["active"]:
                time.sleep(0.02)
            ar_done = films_colab.get_image_studio_colab_autorun_status()
            self.assertFalse(ar_done["active"])
            self.assertEqual(ar_done["state"], "offline")
            self.assertEqual(ar_done["stop_reason"], "user_shutdown")
            # MiniMax STILL untouched after Image Studio completes!
            self.assertTrue(films_colab.get_episode_colab_autorun_status()["active"])
            self.assertTrue(films_colab.get_batch_colab_autorun_status()["active"])
        finally:
            with films_colab._AUTORUN_LOCK:
                films_colab._AUTORUN_STATE.clear()
                films_colab._AUTORUN_STATE.update(orig_direct)
            with films_colab._BATCH_AUTORUN_LOCK:
                films_colab._BATCH_AUTORUN_STATE.clear()
                films_colab._BATCH_AUTORUN_STATE.update(orig_batch)

        # Now test REAL `_run_selenium_colab_image_studio_worker` receipt-first unassign handling!
        staged = films_colab.stage_image_studio_colab_notebook(
            self.gcs,
            session_id="img_sess_sel_01",
            sync_to_drive=False,
            repo_dir=REPO_ROOT,
            env=self.env,
        )
        captured_slugs: List[str] = []

        class _FakeDriver:
            current_url = "https://colab.research.google.com/drive/fake"
            quit_called = False

            def __init__(self, **kwargs: Any) -> None:
                self.dom_calls = 0

            def execute_script(self, script: str) -> Any:
                if "codeCells" in script:
                    return {"hasNotebook": True, "totalCells": 5, "codeCells": 4, "url": self.current_url}
                if script == "FAKE_RUN_ALL":
                    return True
                if script == "FAKE_DOM":
                    self.dom_calls += 1
                    receipt_line = 'PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:{"session_id":"img_sess_sel_01","stop_reason":"user_shutdown","jobs_completed":2,"unassign_invoked":true}'
                    return {
                        "kernelState": "disconnected",
                        "activeIdx": -1,
                        "completedCount": 4,
                        "cellErrors": [],
                        # Colab shows "Runtime disconnected" dialog right after runtime.unassign()!
                        "dialogErrors": ["Runtime disconnected by user or inactivity."],
                        "outageBanners": [],
                        "sessionLimitDialogs": [],
                        "combinedOutput": f"[worker] shutting down...\n{receipt_line}\n",
                    }
                return None

            def quit(self) -> None:
                self.quit_called = True

        fake_pcs = types.SimpleNamespace(
            _sync_headless_browser_profile=lambda root, session_slug="": (captured_slugs.append(session_slug) or "/tmp/fake_profile"),
            _detect_chromium_browser_binary=lambda: "/usr/bin/fake-chrome",
            _resolve_chromedriver_executable=lambda: None,
            _upload_local_notebook_in_colab_browser=lambda drv, nb, timeout_sec=35.0: True,
            COLAB_RUN_ALL_JS="FAKE_RUN_ALL",
            COLAB_DOM_INSPECT_JS="FAKE_DOM",
            COLAB_KEEPALIVE_PING_JS="FAKE_KA",
        )
        fake_options_cls = type(
            "ChromeOptions",
            (),
            {
                "add_argument": lambda self, arg: None,
                "add_experimental_option": lambda self, k, v: None,
            },
        )
        fake_webdriver = types.ModuleType("selenium.webdriver")
        fake_webdriver.ChromeOptions = fake_options_cls  # type: ignore[attr-defined]
        fake_webdriver.Chrome = lambda **kw: _FakeDriver(**kw)  # type: ignore[attr-defined]
        fake_chrome_service = types.ModuleType("selenium.webdriver.chrome.service")
        fake_chrome_service.Service = lambda **kw: object()  # type: ignore[attr-defined]
        fake_selenium = types.ModuleType("selenium")
        fake_selenium.webdriver = fake_webdriver  # type: ignore[attr-defined]

        run_id = "imgrun_sel_test"
        with films_colab._IMAGE_STUDIO_AUTORUN_LOCK:
            films_colab._IMAGE_STUDIO_AUTORUN_STATE["run_id"] = run_id
            films_colab._IMAGE_STUDIO_AUTORUN_STATE["active"] = True

        with mock.patch.dict(
            sys.modules,
            {
                "selenium": fake_selenium,
                "selenium.webdriver": fake_webdriver,
                "selenium.webdriver.chrome": types.ModuleType("selenium.webdriver.chrome"),
                "selenium.webdriver.chrome.service": fake_chrome_service,
            },
        ), mock.patch.object(films_colab, "_import_provision_colab_helpers", return_value=fake_pcs):
            res = films_colab._run_selenium_colab_image_studio_worker(
                run_id,
                threading.Event(),
                staged,
                headless=True,
                repo_dir=REPO_ROOT,
                poll_interval_sec=0.01,
                receipt_grace_sec=0.01,
            )

        self.assertEqual(captured_slugs, ["films_image_studio"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["state"], "offline")
        self.assertIsNone(res["error"])
        self.assertEqual(res["stop_reason"], "user_shutdown")
        self.assertEqual(res["receipt"]["jobs_completed"], 2)


# ---------------------------------------------------------------------------
# 4. Notebook JSON, AST & Simulated Execution of Cells 1, 3, and 4
# ---------------------------------------------------------------------------
class _FakeGenerator:
    def __init__(self, device: str = "cpu") -> None:
        self.device = device
        self.seed = 0

    def manual_seed(self, seed: int) -> "_FakeGenerator":
        self.seed = int(seed)
        return self


class _FakeTorch:
    bfloat16 = "torch.bfloat16"

    @staticmethod
    def Generator(device: str = "cpu") -> _FakeGenerator:
        return _FakeGenerator(device=device)

    class cuda:
        cleared = 0

        @staticmethod
        def is_available() -> bool:
            return True

        @classmethod
        def empty_cache(cls) -> None:
            cls.cleared += 1


class _FakePILImageObj:
    """Pure-stdlib fake PIL.Image object supporting PNG save/open & RGBA preservation without requiring Pillow."""

    def __init__(self, width: int, height: int, mode: str = "RGBA", *, raw_png: Optional[bytes] = None) -> None:
        self.size = (int(width), int(height))
        self.mode = mode
        self.info: Dict[str, Any] = {}
        self._raw_png = raw_png

    def load(self) -> None:
        return None

    def convert(self, mode: str) -> "_FakePILImageObj":
        return _FakePILImageObj(self.size[0], self.size[1], mode=mode, raw_png=self._raw_png)

    def getbands(self) -> Tuple[str, ...]:
        return tuple(self.mode)

    def save(self, path: str, format: str = "PNG") -> None:
        color_type = 6 if "A" in self.mode else 2
        png_bytes = self._raw_png if self._raw_png is not None else _make_png(self.size[0], self.size[1], color_type=color_type)
        Path(path).write_bytes(png_bytes)


class _FakePILImageMod:
    @staticmethod
    def open(path: str) -> _FakePILImageObj:
        raw = Path(path).read_bytes()
        info = inspect_studio_image_payload(raw, Path(path).name)
        mode = "RGBA" if info["has_alpha"] else "RGB"
        return _FakePILImageObj(info["width"], info["height"], mode=mode, raw_png=raw)


class TestQwenImage21NotebookExecution(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.store = ImageStudioGCSStore(self.gcs)
        self.nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
        self.ns: Dict[str, Any] = {}
        with mock.patch.dict(os.environ, {"PLATODOOM_NOTEBOOK_IMPORT_ONLY": "1", "PLATODOOM_GCS_ACCESS_TOKEN": "fake-token"}):
            for idx in (1, 2, 3, 4):
                code = "".join(self.nb["cells"][idx]["source"])
                exec(compile(code, f"Qwen_Image_2_1_Studio_cell_{idx}.py", "exec"), self.ns)

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def _make_nb_gcs_client(self) -> Any:
        with mock.patch.dict(os.environ, {"PLATODOOM_GCS_ACCESS_TOKEN": "fake-token"}):
            return self.ns["HeadlessGCSColabClient"](
                self.state.bucket,
                "986841091516",
                api_base=f"{self.base_url}/storage/v1",
                upload_api_base=f"{self.base_url}/upload/storage/v1",
            )

    def test_notebook_structure_ast_metadata_secret_guard_and_zero_forbidden_patterns(self) -> None:
        self.assertEqual(self.nb["nbformat"], 4)
        self.assertEqual([c["cell_type"] for c in self.nb["cells"]], ["markdown", "code", "code", "code", "code"])
        self.assertEqual(self.nb["metadata"]["accelerator"], "GPU")
        self.assertEqual(self.nb["metadata"]["colab"]["gpuType"], "A100")
        self.assertEqual(self.nb["metadata"]["colab"]["machine_shape"], "hm")

        for idx in range(1, 5):
            ast.parse("".join(self.nb["cells"][idx]["source"]), filename=f"cell_{idx}.py")

        films_colab._assert_notebook_has_no_hardcoded_secrets(self.nb, "Qwen_Image_2_1_Studio.ipynb")
        raw_text = NOTEBOOK_PATH.read_text(encoding="utf-8")
        for forbidden in (
            "QwenImage21Pipeline",
            "enable_model_cpu_offload",
            "TextEncodeQwenImageEdit",
            "TextEncodeQwenImageEditPlus",
            "Qwen-Image-2.1-Turbo",
            "mask_image=",
            "guidance_scale=",
            "ngrok",
            "cloudflared",
        ):
            self.assertNotIn(forbidden, raw_text)

    def test_cell1_all_five_hardware_gates(self) -> None:
        eval_hw = self.ns["evaluate_image_studio_hardware_gates"]
        hw_err_cls = self.ns["HardwareGateError"]
        nb_gcs = self._make_nb_gcs_client()

        # 1. T4 16 GiB -> INSUFFICIENT_GPU_VRAM + active.json state="error"
        with self.assertRaises(hw_err_cls) as c1:
            eval_hw(gpu_name="Tesla T4", gpu_vram_gb=15.0, host_ram_gb=51.0, nvme_free_gb=100.0)
        self.assertEqual(c1.exception.code, "INSUFFICIENT_GPU_VRAM")
        self.ns["record_hardware_gate_failure"](
            nb_gcs,
            session_id="img_sess_t4",
            worker_token="wt_t4",
            hw_probe={"gpu_name": "Tesla T4", "gpu_vram_gb": 15.0, "host_ram_gb": 51.0},
            err_code=c1.exception.code,
            err_msg=c1.exception.detail_message,
        )
        err_doc = self.state.read_json(SESSION_ACTIVE_PATH)
        assert err_doc is not None
        self.assertEqual(err_doc["state"], "error")
        self.assertEqual(err_doc["backend"], "comfyui")
        self.assertIn("INSUFFICIENT_GPU_VRAM", err_doc["error"])

        # 2. A100-40GB + standard 12.7 GiB RAM -> INSUFFICIENT_HOST_RAM
        with self.assertRaises(hw_err_cls) as c2:
            eval_hw(gpu_name="NVIDIA A100-SXM4-40GB", gpu_vram_gb=40.0, host_ram_gb=12.7, nvme_free_gb=100.0)
        self.assertEqual(c2.exception.code, "INSUFFICIENT_HOST_RAM")

        # 3. A100-40GB + 83.5 GiB High-RAM -> comfyui_dynamic_vram
        res_40 = eval_hw(gpu_name="NVIDIA A100-SXM4-40GB", gpu_vram_gb=40.0, host_ram_gb=83.5, nvme_free_gb=120.0)
        self.assertEqual(res_40["execution_mode"], "comfyui_dynamic_vram")

        # 4. A100-80GB -> comfyui_highvram
        res_80 = eval_hw(gpu_name="NVIDIA A100-SXM4-80GB", gpu_vram_gb=79.3, host_ram_gb=167.0, nvme_free_gb=150.0)
        self.assertEqual(res_80["execution_mode"], "comfyui_highvram")

        # 5. Low NVMe (< 45 GiB for bf16) -> INSUFFICIENT_NVME_SPACE
        with self.assertRaises(hw_err_cls) as c5:
            eval_hw(gpu_name="NVIDIA A100-SXM4-80GB", gpu_vram_gb=79.3, host_ram_gb=167.0, nvme_free_gb=30.0)
        self.assertEqual(c5.exception.code, "INSUFFICIENT_NVME_SPACE")

    def test_cell3_comfy_weight_download_cache_hit_and_vram_mode_flags(self) -> None:
        dl_calls: List[Tuple[str, str]] = []

        def _fake_hf_hub_download(*, repo_id: str, filename: str, local_dir: str, token: Any = None) -> str:
            dl_calls.append((repo_id, filename))
            dst = Path(local_dir) / filename
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"FAKE_SAFETENSORS_WEIGHTS")
            return str(dst)

        models_dir = Path(self.tmp.name) / "ComfyUI" / "models"
        # Cold run -> downloads exact 3 official Comfy-Org/Qwen-Image-2.1 bf16 files
        mf1 = self.ns["download_qwen_comfy_weights"](
            precision="bf16",
            comfy_models_dir=models_dir,
            hf_hub_download_fn=_fake_hf_hub_download,
            min_file_bytes=4,
        )
        self.assertEqual(len(dl_calls), 3)
        self.assertEqual(mf1["unet_name"], "qwen_image_2.1_bf16.safetensors")

        # Warm VM re-run -> skips download completely
        self.ns["download_qwen_comfy_weights"](
            precision="bf16",
            comfy_models_dir=models_dir,
            hf_hub_download_fn=_fake_hf_hub_download,
            min_file_bytes=4,
        )
        self.assertEqual(len(dl_calls), 3)

        cmd_hi, env_hi = self.ns["build_comfyui_launch_command_and_env"](execution_mode="comfyui_highvram")
        self.assertIn("--highvram", cmd_hi)
        self.assertEqual(env_hi["PYTORCH_CUDA_ALLOC_CONF"], "expandable_segments:True")

        cmd_dyn, env_dyn = self.ns["build_comfyui_launch_command_and_env"](execution_mode="comfyui_dynamic_vram")
        self.assertNotIn("--highvram", cmd_dyn)
        self.assertEqual(env_dyn["PYTORCH_CUDA_ALLOC_CONF"], "expandable_segments:True")

    def test_cell4_live_worker_t2i_multiref_rgba_cancel_oom_shutdown_idle_and_superseded(self) -> None:
        from tests.test_fs040_part1_comfyui_worker_and_store import _LoopbackComfyUIServer, _MockComfyProc

        nb_gcs = self._make_nb_gcs_client()
        comfy_dir = Path(self.tmp.name) / "ComfyUI_fs037"
        work_dir = Path(self.tmp.name) / "work"
        cache_dir = Path(self.tmp.name) / "cache"
        req_nodes = self.ns["REQUIRED_QWEN_COMFY_NODES"]
        model_files = {
            "unet_name": "qwen_image_2.1_bf16.safetensors",
            "clip_name": "qwen3vl_8b_bf16.safetensors",
            "vae_name": "qwen_image_2.1_vae_bf16.safetensors",
        }

        # Upload 1 RGBA PNG & 1 opaque PNG via ImageStudioGCSStore
        up_rgba = self.store.upload_reference_image(_make_png(32, 32, color_type=6), "badge_rgba.png")
        up_rgb = self.store.upload_reference_image(_make_png(32, 32, color_type=2), "bg_rgb.png")

        # Enqueue Job 1 (T2I, 2 variations, transparent RGBA)
        j1 = self.store.create_job(
            {
                "prompt": "A glowing crystal potion",
                "transparent_background": True,
                "num_images_per_prompt": 2,
                "num_inference_steps": 12,
                "seed": 1000,
                "resolution_tier": "1k",
                "aspect_ratio_spec": "1:1",
            }
        )["job"]
        # Enqueue Job 2 (Multi-ref with RGBA + RGB + CFG ON)
        j2 = self.store.create_job(
            {
                "prompt": "Place <image1> on top of <image2>",
                "references": [
                    {"gcs_object_path": up_rgba["gcs_object_path"]},
                    {"gcs_object_path": up_rgb["gcs_object_path"]},
                ],
                "true_cfg_scale": 4.0,
                "negative_prompt": "blurry, distorted",
                "num_inference_steps": 12,
                "seed": 2000,
            }
        )["job"]
        # Enqueue Job 3 (Will be cancelled mid-step via ComfyUI POST /interrupt!)
        j3 = self.store.create_job({"prompt": "Cancel me mid-step", "num_inference_steps": 12, "seed": 3000})["job"]
        # Enqueue Job 4 (Will hit simulated CUDA OOM -> failed, POST /free recovers worker to ready!)
        j4 = self.store.create_job({"prompt": "Trigger OOM error", "num_inference_steps": 12, "seed": 4000})["job"]
        # Enqueue Job 5 (Runs AFTER OOM -> proves worker stayed warm & ready, then triggers remote shutdown!)
        j5 = self.store.create_job({"prompt": "Post-OOM recovery job", "num_inference_steps": 12, "seed": 5000})["job"]

        session_id = "img_sess_live_01"
        worker_token = "wt_live_01"
        hw_info = {
            "gpu_name": "NVIDIA A100-SXM4-40GB",
            "gpu_vram_gb": 40.0,
            "host_ram_gb": 83.5,
            "nvme_free_gb": 120.0,
            "backend": "comfyui",
            "precision": "bf16",
            "execution_mode": "comfyui_dynamic_vram",
        }
        self.ns["claim_image_studio_session"](nb_gcs, session_id=session_id, worker_token=worker_token, hw_info=hw_info)
        hb = self.ns["SessionHeartbeatThread"](nb_gcs, session_id=session_id, worker_token=worker_token, interval_sec=5.0)
        store_ref = self.store

        def _on_prompt(srv: _LoopbackComfyUIServer, pid: str, cid: str, graph: Dict[str, Any]) -> None:
            prompt = str(graph["5"]["inputs"]["prompt"])
            steps = int(graph["7"]["inputs"]["steps"])
            prefix = str(graph["9"]["inputs"]["filename_prefix"])
            if "Trigger OOM error" in prompt:
                srv.send_ws_json(
                    cid,
                    {
                        "type": "execution_error",
                        "data": {
                            "prompt_id": pid,
                            "node_type": "KSampler",
                            "exception_type": "RuntimeError",
                            "exception_message": "CUDA out of memory while allocating activations",
                        },
                    },
                )
                return
            if "Cancel me mid-step" in prompt:
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": 1, "max": steps}})
                store_ref.cancel_job(j3["job_id"])
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": 4, "max": steps}})
                srv.interrupt_event.wait(timeout=3.0)
                srv.send_ws_json(cid, {"type": "execution_interrupted", "data": {"prompt_id": pid}})
                return

            for s in (1, 4, 8, steps):
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": s, "max": steps}})
            out_name = f"{prefix}_00001_.png"
            color_t = 6 if "RGBA image with transparency" in prompt else 2
            (srv.comfy_dir / "output" / out_name).write_bytes(_make_png(16, 16, color_type=color_t))
            img_desc = {"filename": out_name, "subfolder": "", "type": "output"}
            with srv.lock:
                srv.history[pid] = {"outputs": {"9": {"images": [img_desc]}}}
            srv.send_ws_json(cid, {"type": "executed", "data": {"prompt_id": pid, "node": "9", "output": {"images": [img_desc]}}})
            srv.send_ws_json(cid, {"type": "executing", "data": {"prompt_id": pid, "node": None}})
            if "Post-OOM recovery job" in prompt:
                def _shutdown_after_j5_commits() -> None:
                    deadline = time.time() + 5.0
                    while time.time() < deadline:
                        doc = self.state.read_json(f"image_studio/jobs/{j5['job_id']}/job.json")
                        if isinstance(doc, dict) and doc.get("status") == "completed":
                            store_ref.request_shutdown(session_id=session_id)
                            return
                        time.sleep(0.01)

                threading.Thread(target=_shutdown_after_j5_commits, daemon=True).start()

        comfy_srv = _LoopbackComfyUIServer(comfy_dir=comfy_dir, object_info_nodes=req_nodes, on_prompt_fn=_on_prompt)
        fake_proc = _MockComfyProc()
        unassign_called: List[bool] = []
        stdout_buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(stdout_buf):
                receipt = self.ns["run_image_studio_worker_loop"](
                    nb_gcs,
                    comfy_url=comfy_srv.url,
                    comfy_proc=fake_proc,
                    comfy_dir=comfy_dir,
                    model_files=model_files,
                    session_id=session_id,
                    worker_token=worker_token,
                    session_started_epoch=time.time() - 1.0,
                    idle_timeout_sec=600.0,
                    soft_limit_sec=3600.0,
                    heartbeat=hb,
                    poll_interval_sec=0.01,
                    work_dir=work_dir,
                    cache_dir=cache_dir,
                    invoke_unassign=True,
                    unassign_fn=lambda: unassign_called.append(True),
                    control_poll_sec=0.05,
                    flush_sleep_sec=0.0,
                )
        finally:
            comfy_srv.close()

        # Verify clean user_shutdown receipt + unassign + active.json offline
        self.assertEqual(receipt["stop_reason"], "user_shutdown")
        self.assertEqual(receipt["jobs_completed"], 3)  # j1, j2, j5
        self.assertEqual(receipt["jobs_failed"], 1)     # j4 (OOM)
        self.assertTrue(receipt["unassign_invoked"])
        self.assertEqual(unassign_called, [True])
        self.assertTrue(fake_proc.terminated)
        parsed_stdout_receipt = films_colab.parse_image_studio_receipt_from_output(stdout_buf.getvalue())
        self.assertEqual(parsed_stdout_receipt["session_id"], session_id)

        active_after = self.state.read_json(SESSION_ACTIVE_PATH)
        assert active_after is not None
        self.assertEqual(active_after["state"], "offline")
        self.assertTrue(active_after["unassign_invoked"])
        self.assertEqual(active_after["stop_reason"], "user_shutdown")

        # Job 1: 2 sequential variations with incremented seeds 1000 & 1001, lossless RGBA output!
        j1_done = self.store.get_job(j1["job_id"])["job"]
        self.assertEqual(j1_done["status"], "completed")
        self.assertEqual(len(j1_done["outputs"]), 2)
        self.assertEqual([o["seed_used"] for o in j1_done["outputs"]], [1000, 1001])
        self.assertTrue(all(o["has_alpha"] for o in j1_done["outputs"]))
        out1_bytes, _ = self.store.read_media_bytes(j1_done["outputs"][0]["gcs_object_path"])
        self.assertTrue(inspect_studio_image_payload(out1_bytes, "out_01.png")["has_alpha"])
        self.assertNotIn(f"image_studio/inbox/{j1['job_id']}.json", self.state.objects)

        # Job 2: Multi-ref routed RGBA slot 1 through JoinImageWithAlpha, RGB slot 2 through LoadImage + CFG ON
        j2_done = self.store.get_job(j2["job_id"])["job"]
        self.assertEqual(j2_done["status"], "completed")
        j2_graph = [g for g in comfy_srv.submitted_graphs if "Place <image1>" in g["5"]["inputs"]["prompt"]][0]
        self.assertEqual(j2_graph[j2_graph["5"]["inputs"]["images.image_1"][0]]["class_type"], "JoinImageWithAlpha")
        self.assertEqual(j2_graph[j2_graph["5"]["inputs"]["images.image_2"][0]]["class_type"], "LoadImage")
        self.assertEqual(j2_graph["7"]["inputs"]["cfg"], 4.0)
        self.assertEqual(j2_graph["5"]["inputs"]["negative_prompt"], "blurry, distorted")

        # Job 3: Cancelled cleanly mid-step with zero outputs uploaded
        j3_done = self.store.get_job(j3["job_id"])["job"]
        self.assertEqual(j3_done["status"], "cancelled")
        self.assertEqual(j3_done["outputs"], [])
        self.assertNotIn(f"image_studio/inbox/{j3['job_id']}.json", self.state.objects)

        # Job 4: Isolated CUDA OOM failure + POST /free(unload_models=True); Job 5 succeeded right after!
        j4_done = self.store.get_job(j4["job_id"])["job"]
        self.assertEqual(j4_done["status"], "failed")
        self.assertEqual(j4_done["error"]["code"], "CUDA_OOM")
        self.assertNotIn(f"image_studio/inbox/{j4['job_id']}.json", self.state.objects)
        self.assertIn({"unload_models": True, "free_memory": True}, comfy_srv.free_calls)

        j5_done = self.store.get_job(j5["job_id"])["job"]
        self.assertEqual(j5_done["status"], "completed")

        # Verify idle_timeout exit path
        self.state.objects.pop(SESSION_CONTROL_PATH, None)
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_idle", worker_token="wt_idle", hw_info=hw_info)
        hb_idle = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_idle", worker_token="wt_idle")
        idle_unassign: List[bool] = []
        with contextlib.redirect_stdout(io.StringIO()):
            rec_idle = self.ns["run_image_studio_worker_loop"](
                nb_gcs,
                comfy_url="http://127.0.0.1:1",
                comfy_proc=_MockComfyProc(),
                comfy_dir=comfy_dir,
                model_files=model_files,
                session_id="img_sess_idle",
                worker_token="wt_idle",
                session_started_epoch=time.time(),
                idle_timeout_sec=0.05,
                soft_limit_sec=3600.0,
                heartbeat=hb_idle,
                poll_interval_sec=0.01,
                work_dir=work_dir,
                cache_dir=cache_dir,
                invoke_unassign=True,
                unassign_fn=lambda: idle_unassign.append(True),
                flush_sleep_sec=0.0,
            )
        self.assertEqual(rec_idle["stop_reason"], "idle_timeout")
        self.assertEqual(idle_unassign, [True])

        # Verify superseded session detection (worker 1 exits without overwriting worker 2's active.json!)
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_old", worker_token="wt_old", hw_info=hw_info)
        hb_old = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_old", worker_token="wt_old")
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_new", worker_token="wt_new", hw_info=hw_info)
        sup_unassign: List[bool] = []
        with contextlib.redirect_stdout(io.StringIO()):
            rec_sup = self.ns["run_image_studio_worker_loop"](
                nb_gcs,
                comfy_url="http://127.0.0.1:1",
                comfy_proc=_MockComfyProc(),
                comfy_dir=comfy_dir,
                model_files=model_files,
                session_id="img_sess_old",
                worker_token="wt_old",
                session_started_epoch=time.time(),
                idle_timeout_sec=60.0,
                soft_limit_sec=3600.0,
                heartbeat=hb_old,
                poll_interval_sec=0.01,
                work_dir=work_dir,
                cache_dir=cache_dir,
                invoke_unassign=True,
                unassign_fn=lambda: sup_unassign.append(True),
                flush_sleep_sec=0.0,
            )
        self.assertEqual(rec_sup["stop_reason"], "superseded")
        self.assertEqual(sup_unassign, [True])
        newest_active = self.state.read_json(SESSION_ACTIVE_PATH)
        assert newest_active is not None
        self.assertEqual(newest_active["session_id"], "img_sess_new")
        self.assertEqual(newest_active["state"], "booting")


# ---------------------------------------------------------------------------
# 5. Packaging Parity, Cold Import Latency & Scope Boundaries
# ---------------------------------------------------------------------------
class TestPackagingParityAndPerformance(unittest.TestCase):
    def test_179_entry_bundle_manifest_parity_and_package_json(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 179)
        self.assertIn("platodoom/image_studio.py", py_manifest)
        self.assertIn("notebooks/Qwen_Image_2_1_Studio.ipynb", py_manifest)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)

        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest file on disk: {rel}")

        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("notebooks/Qwen_Image_2_1_Studio.ipynb", pkg.get("files") or [])

    def test_cold_import_latency_under_500ms(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import time; t0 = time.perf_counter(); import platodoom.image_studio; print(round((time.perf_counter()-t0)*1000, 2))",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        ms = float(proc.stdout.strip())
        self.assertLessEqual(ms, 500.0, f"Cold import latency {ms} ms exceeded 500 ms budget")


if __name__ == "__main__":
    unittest.main()
