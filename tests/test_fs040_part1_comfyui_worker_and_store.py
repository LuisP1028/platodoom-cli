"""
Comprehensive Verification Suite for FS-040 Part 1 of 2:
  1. `platodoom/image_studio.py`: zero-custom-VRAM-math domain evolution (`condition_resolution=0`,
     4..10 refs at 2048 accepted, `kv_cache_device`/`kv_cache_dtype` + legacy `use_kv_cache`,
     additive prompt metadata, historical FS-037 `job.json` read normalization, `precision`
     validation, cold import <= 500 ms pure stdlib).
  2. `platodoom/films_colab.py`: `WEIGHT_PRECISION` 6th `@param` stamping, `INVALID_WEIGHT_PRECISION`
     HTTP 400, zero disk mutation, secret leak guard, isolated `films_image_studio` Auto-Run & Drive sync.
  3. `notebooks/Qwen_Image_2_1_Studio.ipynb`: 4-code-cell native headless ComfyUI (`127.0.0.1:8188`)
     worker covering Cell 1 coarse HW gates, Cell 2 ComfyUI setup & empirical `comfy-kitchen`
     CUDA >= 13.0 kernel probe (strict `comfy.quant_ops` import-order check), Cell 3 official
     `Comfy-Org/Qwen-Image-2.1` 3-file download + warm NVMe skip + `--highvram` gate +
     `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` + 11-node `/object_info` verification,
     and Cell 4 deterministic graph builder (`JoinImageWithAlpha` RGBA preservation, `QwenImage21Cache`,
     literal `condition_resolution=0`) + real loopback TCP HTTP + RFC 6455 WebSocket E2E loop
     (live progress, mid-step `/interrupt` cancel, non-fatal `CUDA_OOM` `/free` recovery,
     `COMFYUI_PROCESS_CRASHED` teardown, idle/superseded/shutdown + `runtime.unassign()`).
"""

from __future__ import annotations

import ast
import base64
import contextlib
import copy
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import socket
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
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

import platodoom.films_colab as films_colab
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.gcs_storage import FilmsGCSStore
import platodoom.image_studio as image_studio
from platodoom.image_studio import (
    DEFAULT_CONDITION_RESOLUTION,
    DEFAULT_KV_CACHE_DEVICE,
    DEFAULT_KV_CACHE_DTYPE,
    DEFAULT_PROMPT_MODE,
    DEFAULT_SAMPLER_NAME,
    DEFAULT_SCHEDULER,
    DEFAULT_WEIGHT_PRECISION,
    ImageStudioGCSStore,
    SESSION_ACTIVE_PATH,
    SESSION_CONTROL_PATH,
    VALID_CONDITION_RESOLUTIONS,
    VALID_KV_CACHE_DEVICES,
    VALID_KV_CACHE_DTYPES,
    VALID_PROMPT_MODES,
    VALID_WEIGHT_PRECISIONS,
    inspect_studio_image_payload,
    normalize_job_record_for_read,
    validate_job_request,
    validate_weight_precision,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_PY_PATH = REPO_ROOT / "platodoom" / "image_studio.py"

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


# ---------------------------------------------------------------------------
# Pure-Stdlib PNG Helpers
# ---------------------------------------------------------------------------
def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _make_png(width: int = 16, height: int = 16, *, color_type: int = 6, with_trns: bool = False) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            if color_type == 6:
                alpha = 64 if (x + y) % 2 == 0 else 255
                rows.extend((90, 150, 220, alpha))
            elif color_type == 2:
                rows.extend((90, 150, 220))
            elif color_type == 4:
                rows.extend((120, 180))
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


# ---------------------------------------------------------------------------
# Minimal Loopback Linearizable Fake GCS Server
# ---------------------------------------------------------------------------
class _LoopbackGCSState:
    def __init__(self, bucket: str = "platodoom-fs040-test") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 100
        self.objects: Dict[str, Dict[str, Any]] = {}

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
            return json.loads(rec["_bytes"].decode("utf-8")) if rec is not None else None


def _start_loopback_gcs_server(state: _LoopbackGCSState) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore]:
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
                    names = sorted(k for k in state.objects.keys() if k.startswith(pfx))
                    items, prefixes = [], []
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

            self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            clen = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(clen) if clen > 0 else b""
            upload_base = f"/upload/storage/v1/b/{state.bucket}/o"
            if parsed.path != upload_base:
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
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
                    self._send_json(412, {"error": {"code": 412, "message": "Precondition Failed"}})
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
# Real Loopback TCP HTTP + RFC 6455 WebSocket Mock ComfyUI Server
# ---------------------------------------------------------------------------
def _encode_ws_text_frame(text: str) -> bytes:
    payload = text.encode("utf-8")
    n = len(payload)
    header = bytearray([0x81])  # FIN=1, opcode=text
    if n < 126:
        header.append(n)
    elif n < 65536:
        header.append(126)
        header.extend(struct.pack("!H", n))
    else:
        header.append(127)
        header.extend(struct.pack("!Q", n))
    return bytes(header) + payload


class _MockComfyProc:
    def __init__(self, rc: Optional[int] = None) -> None:
        self._rc = rc
        self.terminated = False
        self.killed = False

    def poll(self) -> Optional[int]:
        return self._rc

    def crash(self, rc: int = 137) -> None:
        self._rc = int(rc)

    def terminate(self) -> None:
        self.terminated = True
        if self._rc is None:
            self._rc = 0

    def wait(self, timeout: Optional[float] = None) -> int:
        if self._rc is None:
            self._rc = 0
        return self._rc

    def kill(self) -> None:
        self.killed = True
        self._rc = -9


class _LoopbackComfyUIServer:
    """
    Real localhost TCP HTTP + RFC 6455 WebSocket server mimicking ComfyUI:
      - `GET /object_info`
      - `GET /ws?clientId=...` (HTTP 101 WebSocket upgrade)
      - `POST /prompt`
      - `POST /interrupt`
      - `POST /queue`
      - `POST /free`
      - `GET /history/<prompt_id>`
    """

    def __init__(
        self,
        *,
        comfy_dir: Path,
        object_info_nodes: Sequence[str],
        on_prompt_fn: Optional[Callable[["_LoopbackComfyUIServer", str, str, Dict[str, Any]], None]] = None,
    ) -> None:
        self.comfy_dir = Path(comfy_dir)
        (self.comfy_dir / "input").mkdir(parents=True, exist_ok=True)
        (self.comfy_dir / "output").mkdir(parents=True, exist_ok=True)
        self.object_info_nodes = list(object_info_nodes)
        self.on_prompt_fn = on_prompt_fn

        self.lock = threading.Lock()
        self.ws_clients: Dict[str, socket.socket] = {}
        self.history: Dict[str, Dict[str, Any]] = {}
        self.submitted_graphs: List[Dict[str, Any]] = []
        self.interrupt_calls: int = 0
        self.queue_deletes: List[List[str]] = []
        self.free_calls: List[Dict[str, Any]] = []
        self.interrupt_event = threading.Event()
        self._prompt_seq = 0
        self._shutdown = threading.Event()

        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(32)
        self._sock.settimeout(0.2)
        self.port = int(self._sock.getsockname()[1])
        self.url = f"http://127.0.0.1:{self.port}"
        self._accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._accept_thread.start()

    def send_ws_json(self, client_id: str, event: Mapping[str, Any]) -> bool:
        with self.lock:
            csock = self.ws_clients.get(client_id)
        if csock is None:
            return False
        try:
            csock.sendall(_encode_ws_text_frame(json.dumps(event)))
            return True
        except OSError:
            return False

    def _accept_loop(self) -> None:
        while not self._shutdown.is_set():
            try:
                conn, _addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            t = threading.Thread(target=self._handle_conn, args=(conn,), daemon=True)
            t.start()

    def _handle_conn(self, conn: socket.socket) -> None:
        keep_ws_open = False
        client_id_ws = ""
        try:
            conn.settimeout(5.0)
            buf = bytearray()
            while b"\r\n\r\n" not in buf:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                buf.extend(chunk)
            sep = buf.index(b"\r\n\r\n")
            head_raw = buf[:sep].decode("iso-8859-1", errors="replace")
            body = bytearray(buf[sep + 4 :])
            lines = head_raw.split("\r\n")
            req_parts = lines[0].split(" ")
            method = req_parts[0].upper()
            raw_target = req_parts[1]
            headers: Dict[str, str] = {}
            for ln in lines[1:]:
                if ":" in ln:
                    k, v = ln.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            parsed = urllib.parse.urlsplit(raw_target)
            qs = urllib.parse.parse_qs(parsed.query)

            # RFC 6455 WebSocket upgrade
            if parsed.path == "/ws" and headers.get("upgrade", "").lower() == "websocket":
                ws_key = headers.get("sec-websocket-key", "")
                accept = base64.b64encode(hashlib.sha1((ws_key + WS_GUID).encode("ascii")).digest()).decode("ascii")
                resp = (
                    "HTTP/1.1 101 Switching Protocols\r\n"
                    "Upgrade: websocket\r\n"
                    "Connection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept}\r\n"
                    "\r\n"
                ).encode("ascii")
                conn.sendall(resp)
                client_id_ws = qs.get("clientId", [""])[0]
                with self.lock:
                    self.ws_clients[client_id_ws] = conn
                keep_ws_open = True
                # Keep socket open until peer closes or server shuts down
                conn.settimeout(0.2)
                while not self._shutdown.is_set():
                    try:
                        data = conn.recv(1024)
                        if not data:
                            break
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                return

            clen = int(headers.get("content-length") or 0)
            while len(body) < clen:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                body.extend(chunk)

            def _reply_json(code: int, obj: Any) -> None:
                raw = json.dumps(obj).encode("utf-8")
                hdr = (
                    f"HTTP/1.1 {code} OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(raw)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode("ascii")
                conn.sendall(hdr + raw)

            if method == "GET" and parsed.path == "/object_info":
                _reply_json(200, {node: {"name": node, "input": {}} for node in self.object_info_nodes})
                return

            if method == "GET" and parsed.path.startswith("/history/"):
                pid = urllib.parse.unquote(parsed.path[len("/history/") :])
                with self.lock:
                    entry = self.history.get(pid)
                _reply_json(200, {pid: entry} if entry is not None else {})
                return

            payload_obj = json.loads(bytes(body).decode("utf-8")) if body.strip() else {}

            if method == "POST" and parsed.path == "/prompt":
                with self.lock:
                    self._prompt_seq += 1
                    pid = f"prompt_{self._prompt_seq:04d}"
                    graph = payload_obj.get("prompt") or {}
                    cid = str(payload_obj.get("client_id") or "")
                    self.submitted_graphs.append(copy.deepcopy(graph))
                self.interrupt_event.clear()
                _reply_json(200, {"prompt_id": pid, "number": self._prompt_seq, "node_errors": {}})
                if callable(self.on_prompt_fn):
                    threading.Thread(
                        target=self.on_prompt_fn,
                        args=(self, pid, cid, graph),
                        daemon=True,
                    ).start()
                return

            if method == "POST" and parsed.path == "/interrupt":
                with self.lock:
                    self.interrupt_calls += 1
                self.interrupt_event.set()
                _reply_json(200, {})
                return

            if method == "POST" and parsed.path == "/queue":
                with self.lock:
                    self.queue_deletes.append(list(payload_obj.get("delete") or []))
                _reply_json(200, {})
                return

            if method == "POST" and parsed.path == "/free":
                with self.lock:
                    self.free_calls.append(dict(payload_obj))
                _reply_json(200, {})
                return

            _reply_json(404, {"error": f"Unknown route {method} {parsed.path}"})
        except Exception:
            pass
        finally:
            if keep_ws_open and client_id_ws:
                with self.lock:
                    if self.ws_clients.get(client_id_ws) is conn:
                        self.ws_clients.pop(client_id_ws, None)
            try:
                conn.close()
            except OSError:
                pass

    def close(self) -> None:
        self._shutdown.set()
        with self.lock:
            for cs in list(self.ws_clients.values()):
                try:
                    cs.close()
                except OSError:
                    pass
            self.ws_clients.clear()
        try:
            self._sock.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# 1. `platodoom/image_studio.py` FS-040 Part 1 Contracts
# ---------------------------------------------------------------------------
class TestFS040ImageStudioDomainAndStore(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.store = ImageStudioGCSStore(self.gcs)

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def test_cold_import_budget_pure_stdlib_and_retired_vram_clamp(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys, time; t0 = time.perf_counter(); import platodoom.image_studio; "
                    "dt = (time.perf_counter() - t0) * 1000.0; "
                    "bad = [m for m in ('PIL', 'numpy', 'torch', 'selenium', 'websocket') if m in sys.modules]; "
                    "print(f'{dt:.2f}|{bad}')"
                ),
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        ms_str, bad_str = proc.stdout.strip().split("|", 1)
        self.assertLessEqual(float(ms_str), 500.0)
        self.assertEqual(bad_str, "[]")

        src = IMAGE_STUDIO_PY_PATH.read_text(encoding="utf-8")
        self.assertNotIn("MULTI_REF_COND_RES_THRESHOLD", src)
        self.assertNotIn("CONDITION_RES_TOO_HIGH_FOR_MULTI_REF", src)
        self.assertFalse(hasattr(image_studio, "MULTI_REF_COND_RES_THRESHOLD"))

    def test_condition_resolution_zero_and_multiref_2048_accepted(self) -> None:
        self.assertEqual(VALID_CONDITION_RESOLUTIONS, (0, 1024, 1536, 2048))
        refs4 = [{"gcs_object_path": f"refs/people/p{i}.png", "width": 1024, "height": 1024} for i in range(4)]
        refs10 = [{"gcs_object_path": f"refs/people/p{i}.png", "width": 1024, "height": 1024} for i in range(10)]

        # 0 (Native Size) preserved literally as integer 0 (no falsy-zero bug!)
        r_zero = validate_job_request({"prompt": "Edit <image1>", "references": refs4, "condition_resolution": 0})
        self.assertIs(type(r_zero["condition_resolution"]), int)
        self.assertEqual(r_zero["condition_resolution"], 0)

        # 4 refs & 10 refs with 2048 accepted (zero custom VRAM clamp!)
        r4 = validate_job_request({"prompt": "Combine <image1>..<image4>", "references": refs4, "condition_resolution": 2048})
        self.assertEqual(r4["condition_resolution"], 2048)
        r10 = validate_job_request({"prompt": "Combine <image1>..<image10>", "references": refs10, "condition_resolution": 2048})
        self.assertEqual(r10["condition_resolution"], 2048)

        # Invalid condition_resolution still rejected
        for bad_cr in (-1, 512, 4096, True, "0"):
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_job_request({"prompt": "x", "condition_resolution": bad_cr})
            self.assertEqual(ctx.exception.code, "INVALID_CONDITION_RESOLUTION")

    def test_kv_cache_device_dtype_and_legacy_use_kv_cache_compatibility(self) -> None:
        self.assertEqual(VALID_KV_CACHE_DEVICES, ("auto", "gpu", "cpu", "off"))
        self.assertEqual(VALID_KV_CACHE_DTYPES, ("default", "int8"))

        # Defaults
        d = validate_job_request({"prompt": "Castle"})
        self.assertEqual(d["kv_cache_device"], DEFAULT_KV_CACHE_DEVICE)
        self.assertEqual(d["kv_cache_dtype"], DEFAULT_KV_CACHE_DTYPE)
        self.assertTrue(d["use_kv_cache"])
        self.assertEqual(d["sampler_name"], DEFAULT_SAMPLER_NAME)
        self.assertEqual(d["scheduler"], DEFAULT_SCHEDULER)

        # Explicit device & dtype combinations
        for dev in VALID_KV_CACHE_DEVICES:
            for dt in VALID_KV_CACHE_DTYPES:
                v = validate_job_request({"prompt": "Castle", "kv_cache_device": dev, "kv_cache_dtype": dt})
                self.assertEqual(v["kv_cache_device"], dev)
                self.assertEqual(v["kv_cache_dtype"], dt)
                self.assertEqual(v["use_kv_cache"], dev != "off")

        # Legacy use_kv_cache=False maps to kv_cache_device="off"; True maps to "auto"
        legacy_off = validate_job_request({"prompt": "Castle", "use_kv_cache": False})
        self.assertEqual(legacy_off["kv_cache_device"], "off")
        self.assertFalse(legacy_off["use_kv_cache"])
        legacy_on = validate_job_request({"prompt": "Castle", "use_kv_cache": True})
        self.assertEqual(legacy_on["kv_cache_device"], "auto")
        self.assertTrue(legacy_on["use_kv_cache"])

        # Contradictions & invalid types rejected fail-fast
        for bad_payload, exp_code in [
            ({"prompt": "x", "use_kv_cache": False, "kv_cache_device": "gpu"}, "INVALID_KV_CACHE_SETTING"),
            ({"prompt": "x", "use_kv_cache": False, "kv_cache_device": "auto"}, "INVALID_KV_CACHE_SETTING"),
            ({"prompt": "x", "use_kv_cache": True, "kv_cache_device": "off"}, "INVALID_KV_CACHE_SETTING"),
            ({"prompt": "x", "use_kv_cache": "yes"}, "INVALID_KV_CACHE_SETTING"),
            ({"prompt": "x", "kv_cache_device": "tpu"}, "INVALID_KV_CACHE_DEVICE"),
            ({"prompt": "x", "kv_cache_dtype": "fp4"}, "INVALID_KV_CACHE_DTYPE"),
            ({"prompt": "x", "sampler_name": "ddim"}, "INVALID_SAMPLER_NAME"),
            ({"prompt": "x", "scheduler": "karras"}, "INVALID_SCHEDULER"),
        ]:
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_job_request(bad_payload)
            self.assertEqual(ctx.exception.code, exp_code)

    def test_additive_prompt_metadata_and_historical_fs037_read_normalization(self) -> None:
        # Compiled mode with full metadata + RGBA wrapping
        comp = validate_job_request(
            {
                "prompt_mode": "compiled",
                "raw_prompt": "knight holding torch",
                "compiled_prompt": "A medieval knight standing in warm torchlight.",
                "transparent_background": True,
                "compiler_backend": "agy-local",
                "compiler_ratio_suggestion": {"wh_ratio": "3:4", "ratio_follow": ""},
                "syntax_warnings": [{"code": "RATIO_OR_RES_IN_PROMPT", "severity": "warning", "message": "Removed ratio"}],
            }
        )
        self.assertEqual(comp["prompt_mode"], "compiled")
        self.assertEqual(comp["raw_prompt"], "knight holding torch")
        self.assertEqual(comp["compiled_prompt"], "A medieval knight standing in warm torchlight.")
        self.assertEqual(comp["prompt"], "A medieval knight standing in warm torchlight.")
        self.assertTrue(comp["effective_prompt"].startswith("This is an RGBA image with transparency."))
        self.assertEqual(comp["compiler_backend"], "agy-local")
        self.assertEqual(comp["compiler_ratio_suggestion"], {"wh_ratio": "3:4", "ratio_follow": ""})
        self.assertEqual(len(comp["syntax_warnings"]), 1)

        # Compiled mode without compiled_prompt -> MISSING_COMPILED_PROMPT
        with self.assertRaises(FilmsValidationError) as cm:
            validate_job_request({"prompt_mode": "compiled", "raw_prompt": "knight"})
        self.assertEqual(cm.exception.code, "MISSING_COMPILED_PROMPT")

        # Create job persists all new §4.1 fields cleanly
        created = self.store.create_job(
            {
                "prompt_mode": "compiled",
                "raw_prompt": "knight",
                "compiled_prompt": "A detailed studio photograph of a medieval knight.",
                "condition_resolution": 0,
                "kv_cache_device": "cpu",
                "kv_cache_dtype": "int8",
                "compiler_backend": "gemini",
            }
        )["job"]
        self.assertEqual(created["condition_resolution"], 0)
        self.assertEqual(created["kv_cache_device"], "cpu")
        self.assertEqual(created["kv_cache_dtype"], "int8")
        self.assertEqual(created["prompt_mode"], "compiled")
        self.assertEqual(created["compiler_backend"], "gemini")

        # Seed a legacy FS-037 job.json lacking ALL FS-040 fields and verify seamless readback
        legacy_jid = "img_20251201_120000_000abc"
        legacy_doc = {
            "schema_version": "1.0",
            "job_id": legacy_jid,
            "status": "completed",
            "cancel_requested": False,
            "model_id": "Qwen/Qwen-Image-2.1",
            "mode": "t2i",
            "prompt": "Legacy FS-037 knight",
            "effective_prompt": "Legacy FS-037 knight",
            "negative_prompt": None,
            "transparent_background": False,
            "references": [],
            "width": 2048,
            "height": 2048,
            "resolution_tier": "2k",
            "aspect_ratio_spec": "1:1",
            "condition_resolution": 1024,
            "num_inference_steps": 40,
            "true_cfg_scale": 1.0,
            "num_images_per_prompt": 1,
            "seed": 42,
            "use_kv_cache": True,
            "outputs": [],
            "created_at": "2025-12-01T12:00:00Z",
        }
        self.state.seed_json(f"image_studio/jobs/{legacy_jid}/job.json", legacy_doc)

        fetched = self.store.get_job(legacy_jid)["job"]
        self.assertEqual(fetched["raw_prompt"], "Legacy FS-037 knight")
        self.assertIsNone(fetched["compiled_prompt"])
        self.assertEqual(fetched["prompt_mode"], "raw")
        self.assertIsNone(fetched["compiler_backend"])
        self.assertIsNone(fetched["compiler_ratio_suggestion"])
        self.assertEqual(fetched["syntax_warnings"], [])
        self.assertEqual(fetched["kv_cache_device"], "auto")
        self.assertEqual(fetched["kv_cache_dtype"], "default")
        self.assertTrue(fetched["use_kv_cache"])
        self.assertEqual(fetched["sampler_name"], "euler")
        self.assertEqual(fetched["scheduler"], "simple")

        listed = self.store.list_jobs(limit=10)["jobs"]
        legacy_listed = [j for j in listed if j["job_id"] == legacy_jid][0]
        self.assertEqual(legacy_listed["kv_cache_device"], "auto")
        self.assertEqual(legacy_listed["raw_prompt"], "Legacy FS-037 knight")

    def test_precision_validation_and_boot_session_forwarding(self) -> None:
        self.assertEqual(VALID_WEIGHT_PRECISIONS, ("bf16", "int8_convrot", "auto"))
        self.assertEqual(validate_weight_precision(None), "bf16")
        self.assertEqual(validate_weight_precision("INT8_CONVROT"), "int8_convrot")
        self.assertEqual(validate_weight_precision("auto"), "auto")

        for bad_prec in ("fp8", "gguf", "", True, 8):
            with self.assertRaises(FilmsValidationError) as ctx:
                validate_weight_precision(bad_prec)
            self.assertEqual(ctx.exception.code, "INVALID_WEIGHT_PRECISION")
            self.assertEqual(ctx.exception.status_code, 400)

        with self.assertRaises(FilmsValidationError) as cb:
            self.store.boot_session(precision="fp4")
        self.assertEqual(cb.exception.code, "INVALID_WEIGHT_PRECISION")

        with tempfile.TemporaryDirectory() as tmp:
            env = {"PLATODOOM_HOME": str(Path(tmp) / ".platodoom"), "HOME": tmp}
            store_env = ImageStudioGCSStore(self.gcs, env=env)
            res = store_env.boot_session(
                mode="open_tab",
                precision="int8_convrot",
                repo_dir=REPO_ROOT,
                drive_sync_fn=lambda nb_bytes, *, drive_filename, **kw: {
                    "file_id": "df123",
                    "colab_url": "https://colab.research.google.com/drive/df123",
                    "folder_name": "PLATODOOM_COLAB_LAUNCHERS",
                    "name": drive_filename,
                    "mode": "create",
                },
            )
            self.assertEqual(res["precision"], "int8_convrot")
            self.assertEqual(res["autorun"]["precision"], "int8_convrot")
            staged_nb = json.loads(Path(res["local_notebook_path"]).read_text(encoding="utf-8"))
            c1 = "".join(staged_nb["cells"][1]["source"])
            self.assertIn('WEIGHT_PRECISION = "int8_convrot"  #@param ["bf16", "int8_convrot", "auto"]', c1)


# ---------------------------------------------------------------------------
# 2. `platodoom/films_colab.py` 6-Param Stamping & Isolation
# ---------------------------------------------------------------------------
class TestFS040FilmsColabPrecisionStamping(unittest.TestCase):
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

    def test_six_param_stamping_and_invalid_weight_precision_400(self) -> None:
        disk_before = NOTEBOOK_PATH.read_bytes()
        for prec in ("bf16", "int8_convrot", "auto"):
            nb, nb_name, _ = films_colab.build_configured_image_studio_notebook_dict(
                gcs_bucket="bkt-fs040",
                gcs_project_id="986841091516",
                session_id=f"img_sess_{prec}",
                idle_timeout_min=35,
                session_soft_limit_sec=12000,
                precision=prec,
                repo_dir=REPO_ROOT,
                env=self.env,
            )
            self.assertEqual(nb_name, "Qwen_Image_2_1_Studio.ipynb")
            c1 = "".join(nb["cells"][1]["source"])
            self.assertIn('GCS_BUCKET = "bkt-fs040"', c1)
            self.assertIn(f'SESSION_ID = "img_sess_{prec}"', c1)
            self.assertIn("IDLE_TIMEOUT_MIN = 35", c1)
            self.assertIn("SESSION_SOFT_LIMIT_SEC = 12000", c1)
            self.assertIn(f'WEIGHT_PRECISION = "{prec}"  #@param ["bf16", "int8_convrot", "auto"]', c1)
            films_colab._assert_notebook_has_no_hardcoded_secrets(nb, nb_name)

        self.assertEqual(NOTEBOOK_PATH.read_bytes(), disk_before)

        for bad in ("fp8", "nf4", 16, False):
            with self.assertRaises(FilmsValidationError) as ctx:
                films_colab.validate_image_studio_weight_precision(bad)
            self.assertEqual(ctx.exception.code, "INVALID_WEIGHT_PRECISION")
            self.assertEqual(ctx.exception.status_code, 400)

        # Default caller without precision argument still stamps "bf16"
        staged = films_colab.stage_image_studio_colab_notebook(
            self.gcs,
            session_id="img_sess_default",
            sync_to_drive=False,
            repo_dir=REPO_ROOT,
            env=self.env,
        )
        self.assertEqual(staged["precision"], "bf16")


# ---------------------------------------------------------------------------
# 3. `notebooks/Qwen_Image_2_1_Studio.ipynb` Native ComfyUI Cells 1-4
# ---------------------------------------------------------------------------
class TestFS040ComfyUINotebookWorker(unittest.TestCase):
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

    def test_notebook_structural_ast_secret_and_forbidden_pattern_audit(self) -> None:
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
            self.assertNotIn(forbidden, raw_text, f"Forbidden pattern '{forbidden}' leaked into notebook")

    def test_cell1_coarse_hardware_gates_and_active_json_schema(self) -> None:
        eval_hw = self.ns["evaluate_image_studio_hardware_gates"]
        hw_err_cls = self.ns["HardwareGateError"]
        nb_gcs = self._make_nb_gcs_client()

        # T4 15 GiB -> INSUFFICIENT_GPU_VRAM
        with self.assertRaises(hw_err_cls) as c1:
            eval_hw(gpu_name="Tesla T4", gpu_vram_gb=15.0, host_ram_gb=51.0, nvme_free_gb=100.0, requested_precision="bf16")
        self.assertEqual(c1.exception.code, "INSUFFICIENT_GPU_VRAM")
        self.ns["record_hardware_gate_failure"](
            nb_gcs,
            session_id="img_sess_t4",
            worker_token="wt_t4",
            hw_probe={"gpu_name": "Tesla T4", "gpu_vram_gb": 15.0, "host_ram_gb": 51.0},
            err_code=c1.exception.code,
            err_msg=c1.exception.detail_message,
            requested_precision="bf16",
        )
        err_doc = self.state.read_json(SESSION_ACTIVE_PATH)
        assert err_doc is not None
        self.assertEqual(err_doc["state"], "error")
        self.assertEqual(err_doc["backend"], "comfyui")
        self.assertEqual(err_doc["precision"], "bf16")
        self.assertIn("INSUFFICIENT_GPU_VRAM", err_doc["error"])

        # L4 22.03 GiB bf16 RAM < 48 GiB -> INSUFFICIENT_HOST_RAM; NVMe < 45 -> INSUFFICIENT_NVME_SPACE
        with self.assertRaises(hw_err_cls) as c_ram:
            eval_hw(gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=32.0, nvme_free_gb=80.0, requested_precision="bf16")
        self.assertEqual(c_ram.exception.code, "INSUFFICIENT_HOST_RAM")
        with self.assertRaises(hw_err_cls) as c_nvme:
            eval_hw(gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=52.96, nvme_free_gb=40.0, requested_precision="bf16")
        self.assertEqual(c_nvme.exception.code, "INSUFFICIENT_NVME_SPACE")

        # L4 22.03 GiB bf16 High-RAM -> comfyui_dynamic_vram
        l4_bf16 = eval_hw(gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=52.96, nvme_free_gb=80.0, requested_precision="bf16")
        self.assertEqual(l4_bf16["backend"], "comfyui")
        self.assertEqual(l4_bf16["execution_mode"], "comfyui_dynamic_vram")

        # int8_convrot allows 32 GiB RAM & 30 GiB NVMe, rejects < 28 GiB RAM / < 26 GiB NVMe
        l4_int8 = eval_hw(gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=32.0, nvme_free_gb=30.0, requested_precision="int8_convrot")
        self.assertEqual(l4_int8["execution_mode"], "comfyui_dynamic_vram")
        with self.assertRaises(hw_err_cls) as c_i8_ram:
            eval_hw(gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=20.0, nvme_free_gb=30.0, requested_precision="int8_convrot")
        self.assertEqual(c_i8_ram.exception.code, "INSUFFICIENT_HOST_RAM")
        with self.assertRaises(hw_err_cls) as c_i8_nvme:
            eval_hw(gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=32.0, nvme_free_gb=20.0, requested_precision="int8_convrot")
        self.assertEqual(c_i8_nvme.exception.code, "INSUFFICIENT_NVME_SPACE")

        # A100-80GB -> comfyui_highvram
        a80 = eval_hw(gpu_name="NVIDIA A100-SXM4-80GB", gpu_vram_gb=79.3, host_ram_gb=167.0, nvme_free_gb=120.0, requested_precision="bf16")
        self.assertEqual(a80["execution_mode"], "comfyui_highvram")

        # claim_image_studio_session publishes all FS-040 §4.1 active.json fields
        claimed = self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_l4", worker_token="wt_l4", hw_info=l4_bf16)
        self.assertEqual(claimed["backend"], "comfyui")
        self.assertEqual(claimed["precision"], "bf16")
        self.assertEqual(claimed["execution_mode"], "comfyui_dynamic_vram")
        self.assertEqual(claimed["comfyui_version"], "")
        self.assertFalse(claimed["comfy_kitchen_cuda_ready"])

    def test_cell2_comfyui_setup_and_empirical_comfy_kitchen_cuda13_probe(self) -> None:
        nb_gcs = self._make_nb_gcs_client()
        comfy_dir = Path(self.tmp.name) / "ComfyUI"
        (comfy_dir / "comfy_extras").mkdir(parents=True)
        (comfy_dir / "comfy" / "text_encoders").mkdir(parents=True)
        (comfy_dir / "main.py").write_text("# main\n", encoding="utf-8")
        (comfy_dir / "comfy_extras" / "nodes_qwen.py").write_text(
            "class TextEncodeQwenImage21: pass\nclass QwenImage21Cache: pass\n",
            encoding="utf-8",
        )
        (comfy_dir / "comfy" / "text_encoders" / "qwen_image21.py").write_text("# te\n", encoding="utf-8")
        (comfy_dir / ".platodoom_deps_installed_abc1234").write_text("abc1234\n", encoding="utf-8")

        cmds_seen: List[List[str]] = []

        def _fake_run(cmd: List[str], **kwargs: Any) -> Any:
            cmds_seen.append(list(cmd))
            if "rev-parse" in cmd:
                return types.SimpleNamespace(returncode=0, stdout="abc1234\n")
            return types.SimpleNamespace(returncode=0, stdout="")

        # Warm checkout + sentinel + ready imports -> zero git clone/pull/pip calls!
        with mock.patch.dict(self.ns, {"_core_comfy_worker_imports_ready": lambda: True}):
            setup = self.ns["ensure_comfyui_installed"](str(comfy_dir), subprocess_run=_fake_run)
        self.assertTrue(setup["warm_reused"])
        self.assertEqual(setup["comfyui_version"], "abc1234")
        self.assertEqual(len(cmds_seen), 1)  # Only git rev-parse

        # Missing QwenImage21Cache symbol fails fast with COMFYUI_SETUP_FAILED
        (comfy_dir / "comfy_extras" / "nodes_qwen.py").write_text("class LegacyOnly: pass\n", encoding="utf-8")
        with self.assertRaises(RuntimeError) as cs:
            self.ns["ensure_comfyui_installed"](str(comfy_dir), subprocess_run=_fake_run)
        self.assertIn("COMFYUI_SETUP_FAILED", str(cs.exception))

        # Empirical kernel probe: verify comfy.quant_ops is imported STRICTLY BEFORE comfy_kitchen.list_backends()
        call_order: List[str] = []
        cuda_disabled = {"flag": False}

        def _make_probe_env(cuda_ver: str, sm: Tuple[int, int]):
            call_order.clear()
            cuda_disabled["flag"] = False

            fake_torch = types.SimpleNamespace(
                version=types.SimpleNamespace(cuda=cuda_ver),
                cuda=types.SimpleNamespace(
                    is_available=lambda: True,
                    get_device_capability=lambda idx=0: sm,
                ),
            )

            def _fake_import(name: str) -> Any:
                call_order.append(f"import:{name}")
                if name == "comfy.quant_ops":
                    # Mirror real ComfyUI comfy/quant_ops.py CUDA < 13.0 disable behavior!
                    major = int(cuda_ver.split(".")[0])
                    if major < 13:
                        cuda_disabled["flag"] = True
                    return types.SimpleNamespace(QUANT_ALGOS={"int8_tensorwise": object()})
                if name == "comfy_kitchen":
                    def _list_backends() -> dict:
                        call_order.append("call:list_backends")
                        return {"cuda": {"available": True, "disabled": cuda_disabled["flag"]}}

                    return types.SimpleNamespace(list_backends=_list_backends)
                if name == "comfy_kitchen.tensor":
                    return types.SimpleNamespace(TensorWiseINT8Layout=object)
                raise ImportError(name)

            return fake_torch, _fake_import

        # Case A: CUDA 12.4 (< 13.0) -> comfy_kitchen_cuda_ready == False
        ft12, imp12 = _make_probe_env("12.4", (8, 9))
        probe12 = self.ns["probe_qwen_quant_kernels"](str(comfy_dir), torch_mod=ft12, import_module_fn=imp12)
        self.assertFalse(probe12["comfy_kitchen_cuda_ready"])
        self.assertFalse(probe12["cuda_ge_13"])
        self.assertFalse(probe12["cuda_backend_active"])
        self.assertLess(call_order.index("import:comfy.quant_ops"), call_order.index("call:list_backends"))

        # Explicit int8_convrot on CUDA 12.4 -> fails fast with QUANT_KERNEL_UNAVAILABLE & active.json state="error"
        hw_l4 = self.ns["evaluate_image_studio_hardware_gates"](
            gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=52.96, nvme_free_gb=80.0, requested_precision="int8_convrot"
        )
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_qfail", worker_token="wt_qfail", hw_info=hw_l4)
        hb_q = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_qfail", worker_token="wt_qfail")
        with self.assertRaises(self.ns["HardwareGateError"]) as cq:
            self.ns["resolve_qwen_weight_precision"](
                requested_precision="int8_convrot",
                gpu_vram_gb=22.03,
                kernel_probe=probe12,
                hw_probe={"gpu_name": "NVIDIA L4", "gpu_vram_gb": 22.03, "host_ram_gb": 52.96, "nvme_free_gb": 80.0},
                comfyui_version="abc1234",
                heartbeat=hb_q,
            )
        self.assertEqual(cq.exception.code, "QUANT_KERNEL_UNAVAILABLE")
        err_active = self.state.read_json(SESSION_ACTIVE_PATH)
        assert err_active is not None
        self.assertEqual(err_active["state"], "error")
        self.assertFalse(err_active["comfy_kitchen_cuda_ready"])
        self.assertIn("QUANT_KERNEL_UNAVAILABLE", err_active["error"])

        # auto on CUDA 12.4 -> falls back to bf16 AND re-gates host RAM >= 48 GiB!
        res_auto_ok = self.ns["resolve_qwen_weight_precision"](
            requested_precision="auto",
            gpu_vram_gb=22.03,
            kernel_probe=probe12,
            hw_probe={"gpu_name": "NVIDIA L4", "gpu_vram_gb": 22.03, "host_ram_gb": 52.96, "nvme_free_gb": 80.0},
        )
        self.assertEqual(res_auto_ok, "bf16")
        with self.assertRaises(self.ns["HardwareGateError"]) as cregate:
            self.ns["resolve_qwen_weight_precision"](
                requested_precision="auto",
                gpu_vram_gb=22.03,
                kernel_probe=probe12,
                hw_probe={"gpu_name": "NVIDIA L4", "gpu_vram_gb": 22.03, "host_ram_gb": 32.0, "nvme_free_gb": 80.0},
            )
        self.assertEqual(cregate.exception.code, "INSUFFICIENT_HOST_RAM")

        # Case B: CUDA 13.0 + SM 8.9 + active CUDA INT8 kernels -> comfy_kitchen_cuda_ready == True
        ft13, imp13 = _make_probe_env("13.0", (8, 9))
        probe13 = self.ns["probe_qwen_quant_kernels"](str(comfy_dir), torch_mod=ft13, import_module_fn=imp13)
        self.assertTrue(probe13["comfy_kitchen_cuda_ready"])
        self.assertEqual(
            self.ns["resolve_qwen_weight_precision"](requested_precision="auto", gpu_vram_gb=22.03, kernel_probe=probe13),
            "int8_convrot",
        )
        self.assertEqual(
            self.ns["resolve_qwen_weight_precision"](requested_precision="auto", gpu_vram_gb=79.3, kernel_probe=probe13),
            "bf16",
        )
        self.assertEqual(
            self.ns["resolve_qwen_weight_precision"](requested_precision="int8_convrot", gpu_vram_gb=22.03, kernel_probe=probe13),
            "int8_convrot",
        )

    def test_cell3_weight_download_launch_env_and_object_info_11_node_gate(self) -> None:
        nb_gcs = self._make_nb_gcs_client()
        models_dir = Path(self.tmp.name) / "ComfyUI" / "models"
        dl_calls: List[Tuple[str, str]] = []

        def _fake_hf_dl(*, repo_id: str, filename: str, local_dir: str, token: Any = None) -> str:
            dl_calls.append((repo_id, filename))
            dst = Path(local_dir) / filename
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b"SAFETENSORS_STUB_DATA")
            return str(dst)

        # 1. BF16 download -> exact 3 official Comfy-Org/Qwen-Image-2.1 files
        mf_bf16 = self.ns["download_qwen_comfy_weights"](
            precision="bf16",
            comfy_models_dir=models_dir,
            hf_hub_download_fn=_fake_hf_dl,
            min_file_bytes=4,
        )
        self.assertEqual(
            dl_calls,
            [
                ("Comfy-Org/Qwen-Image-2.1", "diffusion_models/qwen_image_2.1_bf16.safetensors"),
                ("Comfy-Org/Qwen-Image-2.1", "text_encoders/qwen3vl_8b_bf16.safetensors"),
                ("Comfy-Org/Qwen-Image-2.1", "vae/qwen_image_2.1_vae_bf16.safetensors"),
            ],
        )
        self.assertEqual(mf_bf16["unet_name"], "qwen_image_2.1_bf16.safetensors")
        self.assertEqual(mf_bf16["clip_name"], "qwen3vl_8b_bf16.safetensors")
        self.assertEqual(mf_bf16["vae_name"], "qwen_image_2.1_vae_bf16.safetensors")

        # 2. Warm NVMe re-run -> 0 new downloads!
        dl_calls.clear()
        mf_warm = self.ns["download_qwen_comfy_weights"](
            precision="bf16",
            comfy_models_dir=models_dir,
            hf_hub_download_fn=_fake_hf_dl,
            min_file_bytes=4,
        )
        self.assertEqual(dl_calls, [])
        self.assertEqual(len(mf_warm["skipped"]), 3)

        # 3. Launch command + env: PYTORCH_CUDA_ALLOC_CONF & strict --highvram gate
        cmd_dyn, env_dyn = self.ns["build_comfyui_launch_command_and_env"](
            comfy_dir="/content/ComfyUI",
            execution_mode="comfyui_dynamic_vram",
            port=8188,
        )
        self.assertNotIn("--highvram", cmd_dyn)
        self.assertIn("--listen", cmd_dyn)
        self.assertIn("127.0.0.1", cmd_dyn)
        self.assertEqual(env_dyn["PYTORCH_CUDA_ALLOC_CONF"], "expandable_segments:True")

        cmd_hi, env_hi = self.ns["build_comfyui_launch_command_and_env"](
            comfy_dir="/content/ComfyUI",
            execution_mode="comfyui_highvram",
            port=8188,
        )
        self.assertIn("--highvram", cmd_hi)
        self.assertEqual(env_hi["PYTORCH_CUDA_ALLOC_CONF"], "expandable_segments:True")

        # 4. /object_info 11-node verification: happy path -> active.json state="ready"
        req_nodes = self.ns["REQUIRED_QWEN_COMFY_NODES"]
        self.assertEqual(len(req_nodes), 11)
        comfy_srv_ok = _LoopbackComfyUIServer(comfy_dir=Path(self.tmp.name) / "c_ok", object_info_nodes=req_nodes)
        try:
            hw_l4 = self.ns["evaluate_image_studio_hardware_gates"](
                gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=52.96, nvme_free_gb=80.0
            )
            self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_boot", worker_token="wt_boot", hw_info=hw_l4)
            hb = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_boot", worker_token="wt_boot")
            fake_proc = _MockComfyProc()
            launched = self.ns["start_headless_comfyui_server"](
                comfy_dir=str(comfy_srv_ok.comfy_dir),
                execution_mode="comfyui_dynamic_vram",
                precision="bf16",
                port=comfy_srv_ok.port,
                log_path=Path(self.tmp.name) / "ok.log",
                startup_timeout_sec=5.0,
                poll_interval_sec=0.05,
                heartbeat=hb,
                popen_fn=lambda *a, **kw: fake_proc,
                kill_stale_port_fn=lambda p: None,
            )
            self.assertEqual(launched["verified_nodes"], list(req_nodes))
            self.ns["terminate_comfyui_server"](launched["proc"], log_fp=launched["log_fp"])
            ready_doc = self.state.read_json(SESSION_ACTIVE_PATH)
            assert ready_doc is not None
            self.assertEqual(ready_doc["state"], "ready")
        finally:
            comfy_srv_ok.close()

        # 5. Missing node -> terminates proc & records MISSING_REQUIRED_COMFY_NODES
        missing_nodes = [n for n in req_nodes if n != "QwenImage21Cache"]
        comfy_srv_bad = _LoopbackComfyUIServer(comfy_dir=Path(self.tmp.name) / "c_bad", object_info_nodes=missing_nodes)
        try:
            fake_proc_bad = _MockComfyProc()
            with self.assertRaises(RuntimeError) as cm:
                self.ns["start_headless_comfyui_server"](
                    comfy_dir=str(comfy_srv_bad.comfy_dir),
                    execution_mode="comfyui_dynamic_vram",
                    precision="bf16",
                    port=comfy_srv_bad.port,
                    log_path=Path(self.tmp.name) / "bad.log",
                    startup_timeout_sec=5.0,
                    poll_interval_sec=0.02,
                    heartbeat=hb,
                    popen_fn=lambda *a, **kw: fake_proc_bad,
                    kill_stale_port_fn=lambda p: None,
                )
            self.assertIn("MISSING_REQUIRED_COMFY_NODES", str(cm.exception))
            self.assertIn("QwenImage21Cache", str(cm.exception))
            self.assertTrue(fake_proc_bad.terminated)
            err_doc = self.state.read_json(SESSION_ACTIVE_PATH)
            assert err_doc is not None
            self.assertEqual(err_doc["state"], "error")
        finally:
            comfy_srv_bad.close()

        # 6. Early process exit -> COMFYUI_STARTUP_FAILED
        dead_proc = _MockComfyProc(rc=1)
        with self.assertRaises(RuntimeError) as ce:
            self.ns["start_headless_comfyui_server"](
                comfy_dir=str(Path(self.tmp.name)),
                execution_mode="comfyui_dynamic_vram",
                precision="bf16",
                port=1,
                log_path=Path(self.tmp.name) / "dead.log",
                startup_timeout_sec=2.0,
                poll_interval_sec=0.02,
                heartbeat=hb,
                popen_fn=lambda *a, **kw: dead_proc,
                kill_stale_port_fn=lambda p: None,
            )
        self.assertIn("COMFYUI_STARTUP_FAILED", str(ce.exception))

    def test_cell4_comfyui_graph_builder_t2i_edit_multiref_and_rgba_wiring(self) -> None:
        build_graph = self.ns["build_qwen_comfy_prompt_graph"]
        model_files = {
            "unet_name": "qwen_image_2.1_bf16.safetensors",
            "clip_name": "qwen3vl_8b_bf16.safetensors",
            "vae_name": "qwen_image_2.1_vae_bf16.safetensors",
        }

        # 1. Pure T2I (0 refs)
        g_t2i = build_graph(
            {
                "effective_prompt": "A medieval stone fortress at twilight.",
                "width": 2048,
                "height": 2048,
                "condition_resolution": 1024,
                "num_inference_steps": 40,
                "true_cfg_scale": 1.0,
                "negative_prompt": None,
                "kv_cache_device": "auto",
                "kv_cache_dtype": "default",
            },
            staged_refs=[],
            model_files=model_files,
            seed_used=1234,
            filename_prefix="qwen21_t2i_01",
        )
        self.assertEqual(g_t2i["1"]["class_type"], "UNETLoader")
        self.assertEqual(g_t2i["2"]["class_type"], "QwenImage21Cache")
        self.assertEqual(g_t2i["2"]["inputs"], {"model": ["1", 0], "device": "auto", "dtype": "default"})
        self.assertEqual(g_t2i["3"]["inputs"]["type"], "qwen_image")
        self.assertEqual(g_t2i["5"]["class_type"], "TextEncodeQwenImage21")
        self.assertNotIn("vae", g_t2i["5"]["inputs"])
        self.assertFalse(any(k.startswith("images.") for k in g_t2i["5"]["inputs"]))
        self.assertEqual(g_t2i["7"]["inputs"]["model"], ["2", 0])
        self.assertEqual(g_t2i["7"]["inputs"]["sampler_name"], "euler")
        self.assertEqual(g_t2i["7"]["inputs"]["scheduler"], "simple")
        self.assertEqual(g_t2i["7"]["inputs"]["denoise"], 1.0)
        self.assertEqual(g_t2i["7"]["inputs"]["cfg"], 1.0)
        self.assertFalse(any(n["class_type"] in ("LoadImage", "JoinImageWithAlpha") for n in g_t2i.values()))

        # 2. Single Edit with RGBA ref & literal condition_resolution=0 (zero falsy-zero corruption!)
        g_edit = build_graph(
            {
                "effective_prompt": "Change the armor to polished bronze.",
                "width": 1792,
                "height": 2400,
                "condition_resolution": 0,
                "num_inference_steps": 30,
                "true_cfg_scale": 4.0,
                "negative_prompt": "blurry",
                "kv_cache_device": "cpu",
                "kv_cache_dtype": "int8",
            },
            staged_refs=[{"slot": 1, "comfy_filename": "ref1.png", "has_alpha": True}],
            model_files=model_files,
            seed_used=0,
            filename_prefix="qwen21_edit_01",
        )
        self.assertIs(type(g_edit["5"]["inputs"]["resolution"]), int)
        self.assertEqual(g_edit["5"]["inputs"]["resolution"], 0)
        self.assertEqual(g_edit["5"]["inputs"]["vae"], ["4", 0])
        self.assertEqual(g_edit["5"]["inputs"]["negative_prompt"], "blurry")
        self.assertEqual(g_edit["10"]["class_type"], "LoadImage")
        self.assertEqual(g_edit["11"]["class_type"], "JoinImageWithAlpha")
        self.assertEqual(g_edit["11"]["inputs"], {"image": ["10", 0], "alpha": ["10", 1]})
        self.assertEqual(g_edit["5"]["inputs"]["images.image_1"], ["11", 0])
        self.assertEqual(g_edit["2"]["inputs"], {"model": ["1", 0], "device": "cpu", "dtype": "int8"})
        self.assertEqual(g_edit["7"]["inputs"]["seed"], 0)

        # 3. 10-ref multi-ref (alternating RGBA + RGB)
        refs10 = [
            {"slot": i, "comfy_filename": f"ref_{i}.png", "has_alpha": (i % 2 == 1)}
            for i in range(1, 11)
        ]
        g_10 = build_graph(
            {
                "effective_prompt": "Composite <image1> through <image10>.",
                "width": 2048,
                "height": 2048,
                "condition_resolution": 2048,
                "num_inference_steps": 20,
                "true_cfg_scale": 1.0,
            },
            staged_refs=refs10,
            model_files=model_files,
            seed_used=77,
            filename_prefix="qwen21_m10_01",
        )
        for i in range(1, 11):
            key = f"images.image_{i}"
            self.assertIn(key, g_10["5"]["inputs"])
            src_node_id = g_10["5"]["inputs"][key][0]
            if i % 2 == 1:
                self.assertEqual(g_10[src_node_id]["class_type"], "JoinImageWithAlpha")
            else:
                self.assertEqual(g_10[src_node_id]["class_type"], "LoadImage")

        # Verify zero legacy edit nodes in any graph
        for g in (g_t2i, g_edit, g_10):
            classes = {n["class_type"] for n in g.values()}
            self.assertNotIn("TextEncodeQwenImageEdit", classes)
            self.assertNotIn("TextEncodeQwenImageEditPlus", classes)

    def test_cell4_real_loopback_http_and_rfc6455_ws_worker_e2e(self) -> None:
        nb_gcs = self._make_nb_gcs_client()
        comfy_dir = Path(self.tmp.name) / "ComfyUI_live"
        work_dir = Path(self.tmp.name) / "work"
        cache_dir = Path(self.tmp.name) / "cache"
        req_nodes = self.ns["REQUIRED_QWEN_COMFY_NODES"]
        model_files = {
            "unet_name": "qwen_image_2.1_bf16.safetensors",
            "clip_name": "qwen3vl_8b_bf16.safetensors",
            "vae_name": "qwen_image_2.1_vae_bf16.safetensors",
        }

        # Upload 1 RGBA ref & 1 RGB ref
        up_rgba = self.store.upload_reference_image(_make_png(32, 24, color_type=6), "sprite_rgba.png")
        up_rgb = self.store.upload_reference_image(_make_png(32, 24, color_type=2), "scene_rgb.png")
        # Also seed a raw RGBA PNG without metadata to test header-based alpha detection!
        self.state.seed("refs/assets/props/raw_rgba_nometa.png", _make_png(24, 24, color_type=6), content_type="image/png")

        # Job 1: T2I RGBA with 2 variations
        j1 = self.store.create_job(
            {
                "prompt": "A glowing emerald potion",
                "transparent_background": True,
                "num_images_per_prompt": 2,
                "num_inference_steps": 12,
                "seed": 1000,
                "resolution_tier": "1k",
                "aspect_ratio_spec": "1:1",
            }
        )["job"]
        # Job 2: 3-ref multi-ref with condition_resolution=0 + CFG ON + RGBA header detection
        j2 = self.store.create_job(
            {
                "prompt": "Place <image1> and <image3> inside <image2>",
                "references": [
                    {"gcs_object_path": up_rgba["gcs_object_path"]},
                    {"gcs_object_path": up_rgb["gcs_object_path"]},
                    {"gcs_object_path": "refs/assets/props/raw_rgba_nometa.png"},
                ],
                "condition_resolution": 0,
                "true_cfg_scale": 4.0,
                "negative_prompt": "blurry, flat",
                "num_inference_steps": 12,
                "seed": 2000,
            }
        )["job"]
        # Strip has_alpha from slot 3 in GCS job.json to verify Cell 4 header inspection fallback!
        j2_doc = self.state.read_json(f"image_studio/jobs/{j2['job_id']}/job.json")
        assert j2_doc is not None
        j2_doc["references"][2]["has_alpha"] = False
        self.state.seed_json(f"image_studio/jobs/{j2['job_id']}/job.json", j2_doc)

        # Job 3: Mid-step cancel via /interrupt
        j3 = self.store.create_job({"prompt": "Cancel me mid-step", "num_inference_steps": 12, "seed": 3000})["job"]
        # Job 4: Non-fatal CUDA OOM -> POST /free(unload_models=True) -> return to ready
        j4 = self.store.create_job({"prompt": "Trigger CUDA OOM", "num_inference_steps": 12, "seed": 4000})["job"]
        # Job 5: Follow-up after OOM -> proves daemon recovered cleanly, then triggers remote shutdown
        j5 = self.store.create_job({"prompt": "Post-OOM recovery job", "num_inference_steps": 12, "seed": 5000})["job"]

        session_id = "img_sess_comfy_e2e"
        worker_token = "wt_comfy_e2e"
        store_ref = self.store

        def _on_prompt(srv: _LoopbackComfyUIServer, pid: str, cid: str, graph: Dict[str, Any]) -> None:
            prompt_text = str(graph["5"]["inputs"]["prompt"])
            steps = int(graph["7"]["inputs"]["steps"])
            prefix = str(graph["9"]["inputs"]["filename_prefix"])

            if "Trigger CUDA OOM" in prompt_text:
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": 1, "max": steps}})
                srv.send_ws_json(
                    cid,
                    {
                        "type": "execution_error",
                        "data": {
                            "prompt_id": pid,
                            "node_type": "KSampler",
                            "exception_type": "OutOfMemoryError",
                            "exception_message": "CUDA out of memory while allocating latent buffer",
                        },
                    },
                )
                return

            if "Cancel me mid-step" in prompt_text:
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": 1, "max": steps}})
                store_ref.cancel_job(j3["job_id"])
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": 4, "max": steps}})
                # Wait briefly for worker POST /interrupt
                srv.interrupt_event.wait(timeout=3.0)
                srv.send_ws_json(cid, {"type": "execution_interrupted", "data": {"prompt_id": pid}})
                return

            # Normal execution with live step progress
            for s in (1, 4, 8, steps):
                srv.send_ws_json(cid, {"type": "progress", "data": {"prompt_id": pid, "value": s, "max": steps}})
            out_name = f"{prefix}_00001_.png"
            is_rgba = "RGBA image with transparency" in prompt_text
            (srv.comfy_dir / "output" / out_name).write_bytes(_make_png(16, 16, color_type=(6 if is_rgba else 2)))
            img_desc = {"filename": out_name, "subfolder": "", "type": "output"}
            with srv.lock:
                srv.history[pid] = {"outputs": {"9": {"images": [img_desc]}}}
            srv.send_ws_json(cid, {"type": "executed", "data": {"prompt_id": pid, "node": "9", "output": {"images": [img_desc]}}})
            srv.send_ws_json(cid, {"type": "executing", "data": {"prompt_id": pid, "node": None}})

            if "Post-OOM recovery job" in prompt_text:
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
        hw_l4 = self.ns["evaluate_image_studio_hardware_gates"](
            gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=52.96, nvme_free_gb=80.0
        )
        self.ns["claim_image_studio_session"](nb_gcs, session_id=session_id, worker_token=worker_token, hw_info=hw_l4)
        hb = self.ns["SessionHeartbeatThread"](nb_gcs, session_id=session_id, worker_token=worker_token, interval_sec=5.0)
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

        # Verify clean shutdown + ComfyUI terminated + receipt + unassign
        self.assertTrue(fake_proc.terminated)
        self.assertEqual(receipt["stop_reason"], "user_shutdown")
        self.assertEqual(receipt["jobs_completed"], 3)
        self.assertEqual(receipt["jobs_failed"], 1)
        self.assertTrue(receipt["unassign_invoked"])
        self.assertEqual(unassign_called, [True])
        parsed_rec = films_colab.parse_image_studio_receipt_from_output(stdout_buf.getvalue())
        self.assertEqual(parsed_rec["session_id"], session_id)

        active_after = self.state.read_json(SESSION_ACTIVE_PATH)
        assert active_after is not None
        self.assertEqual(active_after["state"], "offline")

        # Job 1: 2 RGBA variations uploaded with incremented seeds 1000 & 1001
        j1_done = self.store.get_job(j1["job_id"])["job"]
        self.assertEqual(j1_done["status"], "completed")
        self.assertEqual([o["seed_used"] for o in j1_done["outputs"]], [1000, 1001])
        self.assertTrue(all(o["has_alpha"] for o in j1_done["outputs"]))
        out1_raw, _ = self.store.read_media_bytes(j1_done["outputs"][0]["gcs_object_path"])
        self.assertTrue(inspect_studio_image_payload(out1_raw, "out_01.png")["has_alpha"])

        # Job 2: 3-ref graph verified JoinImageWithAlpha on slots 1 & 3 (header-detected!), LoadImage on slot 2, resolution=0!
        j2_graph = [g for g in comfy_srv.submitted_graphs if "Place <image1>" in g["5"]["inputs"]["prompt"]][0]
        self.assertEqual(j2_graph["5"]["inputs"]["resolution"], 0)
        self.assertEqual(j2_graph[j2_graph["5"]["inputs"]["images.image_1"][0]]["class_type"], "JoinImageWithAlpha")
        self.assertEqual(j2_graph[j2_graph["5"]["inputs"]["images.image_2"][0]]["class_type"], "LoadImage")
        self.assertEqual(j2_graph[j2_graph["5"]["inputs"]["images.image_3"][0]]["class_type"], "JoinImageWithAlpha")
        self.assertEqual(j2_graph["5"]["inputs"]["negative_prompt"], "blurry, flat")
        self.assertEqual(self.store.get_job(j2["job_id"])["job"]["status"], "completed")

        # Job 3: Mid-step cancel called POST /interrupt + POST /queue delete & kept daemon alive
        self.assertGreaterEqual(comfy_srv.interrupt_calls, 1)
        self.assertTrue(len(comfy_srv.queue_deletes) >= 1)
        j3_done = self.store.get_job(j3["job_id"])["job"]
        self.assertEqual(j3_done["status"], "cancelled")
        self.assertEqual(j3_done["outputs"], [])

        # Job 4: CUDA OOM called POST /free with unload_models=True; Job 5 completed right after!
        self.assertIn({"unload_models": True, "free_memory": True}, comfy_srv.free_calls)
        j4_done = self.store.get_job(j4["job_id"])["job"]
        self.assertEqual(j4_done["status"], "failed")
        self.assertEqual(j4_done["error"]["code"], "CUDA_OOM")
        self.assertEqual(self.store.get_job(j5["job_id"])["job"]["status"], "completed")

        # Per-job ComfyUI input/ & output/ scratch files completely cleaned up!
        self.assertEqual(list((comfy_dir / "input").iterdir()), [])
        self.assertEqual(list((comfy_dir / "output").iterdir()), [])

    def test_cell4_comfyui_process_crash_idle_timeout_and_superseded_teardown(self) -> None:
        nb_gcs = self._make_nb_gcs_client()
        comfy_dir = Path(self.tmp.name) / "ComfyUI_life"
        work_dir = Path(self.tmp.name) / "work_life"
        cache_dir = Path(self.tmp.name) / "cache_life"
        model_files = {
            "unet_name": "qwen_image_2.1_bf16.safetensors",
            "clip_name": "qwen3vl_8b_bf16.safetensors",
            "vae_name": "qwen_image_2.1_vae_bf16.safetensors",
        }
        hw_l4 = self.ns["evaluate_image_studio_hardware_gates"](
            gpu_name="NVIDIA L4", gpu_vram_gb=22.03, host_ram_gb=52.96, nvme_free_gb=80.0
        )

        # 1. ComfyUI daemon crash detection -> active.json state="error" (COMFYUI_PROCESS_CRASHED) + unassign
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_crash", worker_token="wt_crash", hw_info=hw_l4)
        hb_crash = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_crash", worker_token="wt_crash")
        crashed_proc = _MockComfyProc(rc=137)
        crash_unassign: List[bool] = []
        with contextlib.redirect_stdout(io.StringIO()):
            rec_crash = self.ns["run_image_studio_worker_loop"](
                nb_gcs,
                comfy_url="http://127.0.0.1:1",
                comfy_proc=crashed_proc,
                comfy_dir=comfy_dir,
                model_files=model_files,
                session_id="img_sess_crash",
                worker_token="wt_crash",
                session_started_epoch=time.time(),
                idle_timeout_sec=60.0,
                soft_limit_sec=3600.0,
                heartbeat=hb_crash,
                poll_interval_sec=0.01,
                work_dir=work_dir,
                cache_dir=cache_dir,
                invoke_unassign=True,
                unassign_fn=lambda: crash_unassign.append(True),
                flush_sleep_sec=0.0,
            )
        self.assertEqual(rec_crash["stop_reason"], "comfyui_process_crashed")
        self.assertEqual(rec_crash["final_state"], "error")
        self.assertEqual(crash_unassign, [True])
        crash_active = self.state.read_json(SESSION_ACTIVE_PATH)
        assert crash_active is not None
        self.assertEqual(crash_active["state"], "error")
        self.assertIn("COMFYUI_PROCESS_CRASHED", crash_active["error"])

        # 1b. Mid-job silent-prefill WS-timeout cancel + mid-job ComfyUI process crash
        j_prefill = self.store.create_job({"prompt": "Slow prefill cancel", "num_inference_steps": 12, "seed": 700})["job"]
        j_midcrash = self.store.create_job({"prompt": "Crash mid job", "num_inference_steps": 12, "seed": 800})["job"]
        mid_proc = _MockComfyProc()
        store_ref = self.store

        def _on_mid_prompt(srv: _LoopbackComfyUIServer, pid: str, cid: str, graph: Dict[str, Any]) -> None:
            ptxt = str(graph["5"]["inputs"]["prompt"])
            if "Slow prefill cancel" in ptxt:
                # Emit ZERO progress frames (simulating silent VLM prefill); cancel during WS timeout polling!
                time.sleep(0.08)
                store_ref.cancel_job(j_prefill["job_id"])
                srv.interrupt_event.wait(timeout=3.0)
                return
            if "Crash mid job" in ptxt:
                time.sleep(0.05)
                mid_proc.crash(137)
                return

        srv_mid = _LoopbackComfyUIServer(
            comfy_dir=comfy_dir,
            object_info_nodes=self.ns["REQUIRED_QWEN_COMFY_NODES"],
            on_prompt_fn=_on_mid_prompt,
        )
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_midcrash", worker_token="wt_midcrash", hw_info=hw_l4)
        hb_mid = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_midcrash", worker_token="wt_midcrash")
        mid_unassign: List[bool] = []
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rec_mid = self.ns["run_image_studio_worker_loop"](
                    nb_gcs,
                    comfy_url=srv_mid.url,
                    comfy_proc=mid_proc,
                    comfy_dir=comfy_dir,
                    model_files=model_files,
                    session_id="img_sess_midcrash",
                    worker_token="wt_midcrash",
                    session_started_epoch=time.time(),
                    idle_timeout_sec=60.0,
                    soft_limit_sec=3600.0,
                    heartbeat=hb_mid,
                    poll_interval_sec=0.01,
                    work_dir=work_dir,
                    cache_dir=cache_dir,
                    invoke_unassign=True,
                    unassign_fn=lambda: mid_unassign.append(True),
                    control_poll_sec=0.05,
                    flush_sleep_sec=0.0,
                )
        finally:
            srv_mid.close()

        self.assertGreaterEqual(srv_mid.interrupt_calls, 1)
        self.assertEqual(self.store.get_job(j_prefill["job_id"])["job"]["status"], "cancelled")
        j_mc_done = self.store.get_job(j_midcrash["job_id"])["job"]
        self.assertEqual(j_mc_done["status"], "failed")
        self.assertEqual(j_mc_done["error"]["code"], "COMFYUI_PROCESS_CRASHED")
        self.assertEqual(rec_mid["stop_reason"], "comfyui_process_crashed")
        self.assertEqual(rec_mid["final_state"], "error")
        self.assertEqual(mid_unassign, [True])

        # 2. Idle timeout -> terminates ComfyUI + offline + unassign
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_idle", worker_token="wt_idle", hw_info=hw_l4)
        hb_idle = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_idle", worker_token="wt_idle")
        idle_proc = _MockComfyProc()
        idle_unassign: List[bool] = []
        with contextlib.redirect_stdout(io.StringIO()):
            rec_idle = self.ns["run_image_studio_worker_loop"](
                nb_gcs,
                comfy_url="http://127.0.0.1:1",
                comfy_proc=idle_proc,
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
        self.assertTrue(idle_proc.terminated)
        self.assertEqual(rec_idle["stop_reason"], "idle_timeout")
        self.assertEqual(idle_unassign, [True])

        # 3. Superseded session -> terminates own ComfyUI + unassigns WITHOUT overwriting newer worker's active.json
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_old", worker_token="wt_old", hw_info=hw_l4)
        hb_old = self.ns["SessionHeartbeatThread"](nb_gcs, session_id="img_sess_old", worker_token="wt_old")
        self.ns["claim_image_studio_session"](nb_gcs, session_id="img_sess_new", worker_token="wt_new", hw_info=hw_l4)
        sup_proc = _MockComfyProc()
        sup_unassign: List[bool] = []
        with contextlib.redirect_stdout(io.StringIO()):
            rec_sup = self.ns["run_image_studio_worker_loop"](
                nb_gcs,
                comfy_url="http://127.0.0.1:1",
                comfy_proc=sup_proc,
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
        self.assertTrue(sup_proc.terminated)
        self.assertEqual(rec_sup["stop_reason"], "superseded")
        self.assertEqual(sup_unassign, [True])
        newest = self.state.read_json(SESSION_ACTIVE_PATH)
        assert newest is not None
        self.assertEqual(newest["session_id"], "img_sess_new")
        self.assertEqual(newest["state"], "booting")


if __name__ == "__main__":
    unittest.main()
