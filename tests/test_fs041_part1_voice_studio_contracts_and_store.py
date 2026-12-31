"""
Comprehensive Part 1 Verification Suite for FS-041:
Official `VoxCPM2` & `Qwen3-TTS` (`VoiceDesign` + `Base`) Colab Voice Studio
Domain Engine, Input Contracts, LoRA Manifest/YAML Builders, MiniMax-H3 Clip-Duration
Gate, `{GCS Single Source of Truth}` `VoiceStudioGCSStore`, Backward-Compatible
Flat + Structured `refs/voices/` Resolution, Isolated `films_voice_studio` Colab
Staging / Auto-Run, Wipe Safety & 182-Entry Bundle Parity.

Runs 100% locally against a real linearizable loopback fake GCS HTTP server supporting
GET/HEAD/LIST(delimiter)/PUT(multipart+ifGenerationMatch 412)/POST(rewriteTo)/DELETE
with exact operation & `head_object()` telemetry.
"""

from __future__ import annotations

import base64
import copy
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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
from typing import Any, Dict, List, Mapping, Optional, Tuple

import platodoom.bundle as plato_bundle
import platodoom.channels as plato_channels
import platodoom.films_colab as films_colab
from platodoom.films import FilmsError, FilmsValidationError
from platodoom.gcs_storage import (
    CANONICAL_GCS_PREFIXES,
    FilmsGCSStore,
    _is_safe_wipe_target,
    validate_gcs_object_path,
    wipe_all_generated_videos,
)
from platodoom.voice_studio import (
    QWEN3_TTS_LANGUAGES,
    QWEN_BASE_0B6_MODEL_ID,
    QWEN_BASE_1B7_MODEL_ID,
    QWEN_VOICE_DESIGN_MODEL_ID,
    SESSION_STALE_AFTER_SEC,
    VOICE_INBOX_PREFIX,
    VOICE_JOBS_PREFIX,
    VOICE_LIBRARY_PREFIX,
    VOICE_SESSION_ACTIVE_PATH,
    VOICE_SESSION_CONTROL_PATH,
    VOICE_UPLOADS_PREFIX,
    VOXCPM2_INLINE_TAGS,
    VOXCPM2_MODEL_ID,
    VoiceStudioGCSStore,
    assert_voxcpm2_lora_loaded_clean,
    build_structured_voice_paths,
    build_voxcpm2_lora_config,
    chunk_dialogue_sentences,
    classify_colab_gpu_tier,
    ensure_base64_audio_data_uri,
    format_voxcpm_wire_text,
    generate_voice_job_id,
    lint_voxcpm_inline_tags,
    measure_wav_duration_exact,
    normalize_qwen_language,
    populate_lora_ref_audio_pairs,
    render_voxcpm2_lora_yaml,
    sanitize_voxcpm_control,
    validate_colab_environment_versions,
    validate_dialogue_clip_duration,
    validate_qwen3_base_clone_request,
    validate_qwen3_voice_design_request,
    validate_qwen_prompt_model_compatibility,
    validate_voice_cleanup_request,
    validate_voice_id,
    validate_voice_media_proxy_path,
    validate_voice_meta,
    validate_voice_studio_job_request,
    validate_voxcpm2_lora_dataset,
    validate_voxcpm2_request,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Pure-Stdlib Exact-Duration PCM WAV Generator
# ---------------------------------------------------------------------------
def _make_wav_bytes(
    *,
    duration_sec: Optional[float] = None,
    sample_count: Optional[int] = None,
    sample_rate: int = 48000,
    channels: int = 1,
    bits_per_sample: int = 16,
) -> bytes:
    bytes_per_sample = bits_per_sample // 8
    block_align = channels * bytes_per_sample
    byte_rate = sample_rate * block_align
    if sample_count is not None:
        frames = int(sample_count)
    else:
        frames = int(round(float(duration_sec or 5.0) * sample_rate))
    data_size = frames * block_align
    fmt_chunk = struct.pack(
        "<4sIHHIIHH",
        b"fmt ",
        16,
        1,  # PCM
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
    )
    data_header = struct.pack("<4sI", b"data", data_size)
    riff_size = 4 + len(fmt_chunk) + len(data_header) + data_size
    return struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE") + fmt_chunk + data_header + (b"\x00" * data_size)


# ---------------------------------------------------------------------------
# Linearizable Loopback Fake GCS HTTP Server (OCC 412 + rewriteTo + op_log)
# ---------------------------------------------------------------------------
class _LoopbackGCSState:
    def __init__(self, bucket: str = "platodoom-voice-studio-test") -> None:
        self.bucket = bucket
        self.lock = threading.Lock()
        self.next_gen = 200
        self.objects: Dict[str, Dict[str, Any]] = {}
        self.op_log: List[Tuple[str, str, Dict[str, Any]]] = []
        self.head_calls: int = 0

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
                    if not is_media:
                        state.head_calls += 1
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
                    resource = {k: v for k, v in new_rec.items() if k != "_bytes"}
                self._send_json(200, {"done": True, "resource": resource})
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
                state.op_log.append(("PUT", name, {"if_gen": if_gen, "size": len(payload_bytes)}))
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


def _build_mock_voice_studio_notebook(*, include_voxcpm_optimize: bool = True, secret_line: str = "") -> Dict[str, Any]:
    cell1_lines = [
        'GCS_BUCKET = "" #@param {type:"string"}\n',
        'GCS_PROJECT_ID = "986841091516" #@param {type:"string"}\n',
        'SESSION_ID = "" #@param {type:"string"}\n',
        'IDLE_TIMEOUT_MIN = 30 #@param {type:"integer"}\n',
        'SESSION_SOFT_LIMIT_SEC = 28800 #@param {type:"integer"}\n',
        'ENABLE_LORA_TRAINING = False #@param {type:"boolean"}\n',
    ]
    if include_voxcpm_optimize:
        cell1_lines.append('VOXCPM_OPTIMIZE = True #@param {type:"boolean"}\n')
    if secret_line:
        cell1_lines.append(secret_line + "\n")
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "accelerator": "GPU",
            "colab": {"name": "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", "gpuType": "L4"},
        },
        "cells": [
            {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": cell1_lines},
            {"cell_type": "code", "metadata": {}, "outputs": [], "execution_count": None, "source": ["print('ready')\n"]},
        ],
    }


# ---------------------------------------------------------------------------
# Group 1: Cold Import Latency & Zero Heavy Eager Imports
# ---------------------------------------------------------------------------
class TestColdImportAndZeroHeavyDeps(unittest.TestCase):
    def test_voice_studio_cold_import_under_500ms_and_zero_heavy_modules(self) -> None:
        code = (
            "import json, sys, time; "
            "t0 = time.perf_counter(); "
            "import platodoom.voice_studio; "
            "ms = (time.perf_counter() - t0) * 1000.0; "
            "bad = [m for m in ('torch','transformers','voxcpm','qwen_tts','librosa','soundfile','numpy','scipy','PIL','selenium','yaml') if m in sys.modules]; "
            "print(json.dumps({'import_ms': round(ms, 2), 'bad': bad}))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        parsed = json.loads(proc.stdout.strip())
        self.assertEqual(parsed["bad"], [], f"Forbidden heavy eager imports loaded: {parsed['bad']}")
        self.assertLessEqual(parsed["import_ms"], 500.0, f"Cold import exceeded 500 ms: {parsed['import_ms']} ms")


# ---------------------------------------------------------------------------
# Group 2: Colab GPU Tier & Dependency Coexistence Gates (EC-01..04, EC-15)
# ---------------------------------------------------------------------------
class TestColabHardwareAndDependencyGates(unittest.TestCase):
    def test_gpu_tier_classification_and_fail_fast_gates(self) -> None:
        with self.assertRaises(FilmsValidationError) as ctx_cpu:
            classify_colab_gpu_tier(24.0, cuda_available=False)
        self.assertEqual(ctx_cpu.exception.code, "INSUFFICIENT_GPU_VRAM")

        with self.assertRaises(FilmsValidationError) as ctx_low:
            classify_colab_gpu_tier(12.0, cuda_available=True)
        self.assertEqual(ctx_low.exception.code, "INSUFFICIENT_GPU_VRAM")

        with self.assertRaises(FilmsValidationError) as ctx_nvme:
            classify_colab_gpu_tier(24.0, nvme_free_gib=20.0)
        self.assertEqual(ctx_nvme.exception.code, "INSUFFICIENT_NVME_SPACE")

        t4 = classify_colab_gpu_tier(16.0, nvme_free_gib=40.0)
        self.assertEqual(t4["tier"], "t4")
        self.assertEqual(t4["qwen_dtype"], "float16")
        self.assertEqual(t4["code2wav_max_batch"], 4)
        self.assertFalse(t4["allow_lora"])
        with self.assertRaises(FilmsValidationError) as ctx_t4_lora:
            classify_colab_gpu_tier(16.0, requested_capability="lora")
        self.assertEqual(ctx_t4_lora.exception.code, "INSUFFICIENT_VRAM_FOR_LORA")

        l4 = classify_colab_gpu_tier(24.0, nvme_free_gib=50.0, requested_capability="lora")
        self.assertEqual(l4["tier"], "l4")
        self.assertEqual(l4["qwen_dtype"], "bfloat16")
        self.assertTrue(l4["allow_lora"])
        self.assertFalse(l4["allow_full_sft"])
        with self.assertRaises(FilmsValidationError) as ctx_l4_sft:
            classify_colab_gpu_tier(24.0, requested_capability="full_sft")
        self.assertEqual(ctx_l4_sft.exception.code, "INSUFFICIENT_VRAM_FOR_FULL_SFT")

        a100 = classify_colab_gpu_tier(40.0, nvme_free_gib=80.0, requested_capability="full_sft")
        self.assertEqual(a100["tier"], "a100_h100")
        self.assertTrue(a100["allow_lora"])
        self.assertTrue(a100["allow_full_sft"])

    def test_dependency_coexistence_pins_and_gcc_fallback(self) -> None:
        ok = validate_colab_environment_versions(
            python_version="3.11.11",
            torch_version="2.6.0+cu124",
            transformers_version="4.57.3",
            accelerate_version="1.12.0",
            cuda_available=True,
            voxcpm_has_seed=True,
            voxcpm_denoiser_loaded=False,
            gcc_available=True,
            voxcpm_optimize_requested=True,
        )
        self.assertTrue(ok["ok"])
        self.assertTrue(ok["effective_voxcpm_optimize"])
        self.assertEqual(ok["warnings"], [])

        # EC-15 / #419: missing gcc disables optimize deterministically with warning
        no_gcc = validate_colab_environment_versions(
            torch_version="2.6.0+cu124",
            transformers_version="4.57.3",
            accelerate_version="1.12.0",
            gcc_available=False,
            voxcpm_optimize_requested=True,
        )
        self.assertFalse(no_gcc["effective_voxcpm_optimize"])
        self.assertEqual(len(no_gcc["warnings"]), 1)

        # EC-01..04 negative checks
        with self.assertRaises(FilmsValidationError) as ctx_py:
            validate_colab_environment_versions(
                python_version="3.14.7",
                torch_version="2.6.0",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
            )
        self.assertEqual(ctx_py.exception.code, "UNSUPPORTED_PYTHON_VERSION")

        with self.assertRaises(FilmsValidationError) as ctx_torch:
            validate_colab_environment_versions(
                torch_version="2.16.0+cu126",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
            )
        self.assertEqual(ctx_torch.exception.code, "UNSUPPORTED_TORCH_VERSION")

        with self.assertRaises(FilmsValidationError) as ctx_tf:
            validate_colab_environment_versions(
                torch_version="2.6.0",
                transformers_version="5.0.0",
                accelerate_version="1.12.0",
            )
        self.assertEqual(ctx_tf.exception.code, "TRANSFORMERS_VERSION_CONFLICT")

        with self.assertRaises(FilmsValidationError) as ctx_acc:
            validate_colab_environment_versions(
                torch_version="2.6.0",
                transformers_version="4.57.3",
                accelerate_version="1.13.0",
            )
        self.assertEqual(ctx_acc.exception.code, "ACCELERATE_VERSION_CONFLICT")

        with self.assertRaises(FilmsValidationError) as ctx_seed:
            validate_colab_environment_versions(
                torch_version="2.6.0",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
                voxcpm_has_seed=False,
            )
        self.assertEqual(ctx_seed.exception.code, "OUTDATED_VOXCPM_BUILD")

        with self.assertRaises(FilmsValidationError) as ctx_den:
            validate_colab_environment_versions(
                torch_version="2.6.0",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
                voxcpm_denoiser_loaded=True,
            )
        self.assertEqual(ctx_den.exception.code, "VOXCPM_DENOISER_FORBIDDEN")


# ---------------------------------------------------------------------------
# Group 3: VoxCPM2 Modes 1/2/3, Sanitization, Inline Tags & Chunking
# ---------------------------------------------------------------------------
class TestVoxCPM2Contracts(unittest.TestCase):
    def test_sanitization_and_three_modes_wire_formatting(self) -> None:
        cleaned = sanitize_voxcpm_control("  Deep (gravelly) \n  baritone （heroic）   cadence  ")
        self.assertEqual(cleaned, "Deep gravelly baritone heroic cadence")

        # Mode 1: Voice Design -> zero space after closing parenthesis
        m1 = validate_voxcpm2_request(
            {
                "mode": "voice_design",
                "control": "Elderly (raspy) narrator\nwith calm tone（warm）",
                "text": "The torches flickered along the stone wall.",
                "seed": 42,
            }
        )
        self.assertEqual(
            m1["wire_text"],
            "(Elderly raspy narrator with calm tonewarm)The torches flickered along the stone wall.",
        )
        self.assertFalse(m1["normalize"])
        self.assertFalse(m1["load_denoiser"])
        self.assertFalse(m1["denoise"])

        # Mode 2: Controllable Clone (with & without control)
        m2_ctrl = validate_voxcpm2_request(
            {
                "mode": "controllable_clone",
                "reference_wav_path": "refs/voices/sir_galahad/master_ref.wav",
                "control": "whispering urgently",
                "text": "Keep your helm down.",
            }
        )
        self.assertEqual(m2_ctrl["wire_text"], "(whispering urgently)Keep your helm down.")

        m2_plain = validate_voxcpm2_request(
            {
                "mode": "controllable_clone",
                "reference_wav_path": "refs/voices/sir_galahad/master_ref.wav",
                "text": "Steady now.",
            }
        )
        self.assertEqual(m2_plain["wire_text"], "Steady now.")

        # Mode 3: Ultimate Clone (same WAV in both args + verbatim prompt_text, plain wire_text)
        m3 = validate_voxcpm2_request(
            {
                "mode": "ultimate_clone",
                "reference_wav_path": "refs/voices/sir_galahad/master_ref.wav",
                "prompt_wav_path": "refs/voices/sir_galahad/master_ref.wav",
                "prompt_text": "Stand back, mortal—this blade hasn't missed since the third crusade!",
                "text": "We ride at dawn.",
            }
        )
        self.assertEqual(m3["wire_text"], "We ride at dawn.")
        self.assertEqual(m3["control"], "")

    def test_voxcpm2_fail_fast_guards_ec04_ec05_ec06_ec12(self) -> None:
        # EC-05: control + prompt_wav_path/prompt_text MUST fail fast
        with self.assertRaises(FilmsValidationError) as ctx_conflict:
            validate_voxcpm2_request(
                {
                    "mode": "ultimate_clone",
                    "reference_wav_path": "refs/voices/a/master_ref.wav",
                    "prompt_wav_path": "refs/voices/a/master_ref.wav",
                    "prompt_text": "Hello world.",
                    "control": "angry, shouting",
                    "text": "Charge!",
                }
            )
        self.assertEqual(ctx_conflict.exception.code, "INVALID_VOXCPM_MODE_CONFLICT")

        with self.assertRaises(FilmsValidationError) as ctx_wire:
            format_voxcpm_wire_text("ultimate_clone", "Charge!", control="angry")
        self.assertEqual(ctx_wire.exception.code, "INVALID_VOXCPM_MODE_CONFLICT")

        # Mismatched WAV in Mode 3
        with self.assertRaises(FilmsValidationError) as ctx_mismatch:
            validate_voxcpm2_request(
                {
                    "mode": "ultimate_clone",
                    "reference_wav_path": "refs/voices/a/master_ref.wav",
                    "prompt_wav_path": "refs/voices/b/master_ref.wav",
                    "prompt_text": "Hello world.",
                    "text": "Charge!",
                }
            )
        self.assertEqual(ctx_mismatch.exception.code, "MISMATCHED_ULTIMATE_CLONE_WAV")

        # EC-04: load_denoiser=True or denoise=True forbidden
        for flag in ("load_denoiser", "denoise"):
            with self.assertRaises(FilmsValidationError) as ctx_den:
                validate_voxcpm2_request({"mode": "voice_design", "control": "deep voice", "text": "Hi there.", flag: True})
            self.assertEqual(ctx_den.exception.code, "VOXCPM_DENOISER_FORBIDDEN")

        # EC-06: normalize=True forbidden with control, inline tags, or phonemes
        with self.assertRaises(FilmsValidationError) as ctx_norm1:
            validate_voxcpm2_request({"mode": "voice_design", "control": "warm male", "text": "Hello there.", "normalize": True})
        self.assertEqual(ctx_norm1.exception.code, "VOXCPM_NORMALIZE_UNSAFE")

        with self.assertRaises(FilmsValidationError) as ctx_norm2:
            validate_voxcpm2_request(
                {
                    "mode": "controllable_clone",
                    "reference_wav_path": "refs/voices/a/master_ref.wav",
                    "text": "Wait [sigh] let me think.",
                    "normalize": True,
                }
            )
        self.assertEqual(ctx_norm2.exception.code, "VOXCPM_NORMALIZE_UNSAFE")

        with self.assertRaises(FilmsValidationError) as ctx_norm3:
            validate_voxcpm2_request(
                {
                    "mode": "controllable_clone",
                    "reference_wav_path": "refs/voices/a/master_ref.wav",
                    "text": "Say {HH AH0 L OW1} cleanly.",
                    "normalize": True,
                }
            )
        self.assertEqual(ctx_norm3.exception.code, "VOXCPM_NORMALIZE_UNSAFE")

        # Streaming rejected
        with self.assertRaises(FilmsValidationError) as ctx_stream:
            validate_voxcpm2_request({"mode": "voice_design", "control": "warm male", "text": "Hello.", "streaming": True})
        self.assertEqual(ctx_stream.exception.code, "VOXCPM_STREAMING_UNSUPPORTED")

        # All 11 exact case-sensitive inline tags accepted; wrong-case/unknown rejected
        for tag in VOXCPM2_INLINE_TAGS:
            info = lint_voxcpm_inline_tags(f"Well {tag} that happened.")
            self.assertEqual(info["inline_tags"], [tag])
        for bad_tag in ("[LAUGHING]", "[uhm]", "[gasp]", "[whisper]"):
            with self.assertRaises(FilmsValidationError) as ctx_tag:
                lint_voxcpm_inline_tags(f"Wait {bad_tag} now.")
            self.assertEqual(ctx_tag.exception.code, "INVALID_VOXCPM_INLINE_TAG")

        # Context overflow & numeric bounds
        with self.assertRaises(FilmsValidationError) as ctx_ovf:
            validate_voxcpm2_request(
                {
                    "mode": "voice_design",
                    "control": "deep voice",
                    "text": "Hello world.",
                    "estimated_prefix_tokens": 5000,
                    "max_len": 4096,
                }
            )
        self.assertEqual(ctx_ovf.exception.code, "VOXCPM_CONTEXT_OVERFLOW")

        # Sentence chunking (1..3 sentences) & <1s short-word warning (#357)
        script = "Dr. Vance checked gauge 3.14 carefully. The hatch opened! Steam poured out? Wait for the signal. Move now."
        chunked = chunk_dialogue_sentences(script, max_sentences=2)
        self.assertEqual(chunked["sentence_count"], 5)
        self.assertTrue(chunked["was_chunked"])
        self.assertEqual(len(chunked["chunks"]), 3)
        self.assertIn("Dr. Vance checked gauge 3.14 carefully.", chunked["chunks"][0])

        short_res = chunk_dialogue_sentences("Hey.")
        self.assertIsNotNone(short_res["short_utterance_warning"])


# ---------------------------------------------------------------------------
# Group 4: VoxCPM2 LoRA Manifests, YAML & Hot-Swap (EC-10, EC-11)
# ---------------------------------------------------------------------------
class TestVoxCPM2LoRAContracts(unittest.TestCase):
    def _sample_rows(self, count: int = 12, *, dur: float = 8.0) -> List[Dict[str, Any]]:
        return [
            {
                "audio": f"clips/utt_{i:03d}.wav",
                "text": f"This is clean sentence number {i} for voice training.",
                "duration": dur,
                "trailing_silence_sec": 0.25,
            }
            for i in range(1, count + 1)
        ]

    def test_lora_dataset_jsonl_ref_pairing_and_negative_gates(self) -> None:
        rows = self._sample_rows(12, dur=8.0)
        res = validate_voxcpm2_lora_dataset(
            rows,
            auto_split_val=True,
            auto_populate_ref_pairs=True,
            require_ref_ratio=True,
        )
        self.assertEqual(res["total_clips"], 12)
        self.assertEqual(res["val_count"], 2)
        self.assertEqual(res["train_count"], 10)
        self.assertGreaterEqual(res["total_duration_sec"], 60.0)
        self.assertGreaterEqual(res["ref_audio_ratio"], 0.30)
        self.assertLessEqual(res["ref_audio_ratio"], 0.50)
        parsed_train = [json.loads(line) for line in res["train_jsonl"].splitlines()]
        self.assertEqual(len(parsed_train), 10)

        # < 60s total -> INSUFFICIENT_LORA_AUDIO
        with self.assertRaises(FilmsValidationError) as ctx_short:
            validate_voxcpm2_lora_dataset(self._sample_rows(4, dur=8.0), self._sample_rows(2, dur=8.0))
        self.assertEqual(ctx_short.exception.code, "INSUFFICIENT_LORA_AUDIO")

        # ALL-CAPS transcript -> INVALID_LORA_TRANSCRIPT_CASE
        bad_caps = self._sample_rows(10, dur=8.0)
        bad_caps[0]["text"] = "THIS IS AN ALL CAPS TRANSCRIPT."
        with self.assertRaises(FilmsValidationError) as ctx_caps:
            validate_voxcpm2_lora_dataset(bad_caps, self._sample_rows(2, dur=8.0))
        self.assertEqual(ctx_caps.exception.code, "INVALID_LORA_TRANSCRIPT_CASE")

        # Trailing silence >= 0.50s -> EXCESSIVE_TRAILING_SILENCE
        bad_tail = self._sample_rows(10, dur=8.0)
        bad_tail[1]["trailing_silence_sec"] = 0.55
        with self.assertRaises(FilmsValidationError) as ctx_tail:
            validate_voxcpm2_lora_dataset(bad_tail, self._sample_rows(2, dur=8.0))
        self.assertEqual(ctx_tail.exception.code, "EXCESSIVE_TRAILING_SILENCE")

        # Clip duration out of [3.0, 30.0]s -> INVALID_LORA_CLIP_DURATION
        bad_dur = self._sample_rows(10, dur=8.0)
        bad_dur[0]["duration"] = 35.0
        with self.assertRaises(FilmsValidationError) as ctx_dur:
            validate_voxcpm2_lora_dataset(bad_dur, self._sample_rows(2, dur=8.0))
        self.assertEqual(ctx_dur.exception.code, "INVALID_LORA_CLIP_DURATION")

        # populate_lora_ref_audio_pairs never self-pairs
        paired = populate_lora_ref_audio_pairs(self._sample_rows(10, dur=7.0), target_ratio=0.40)
        for row in paired:
            if "ref_audio" in row:
                self.assertNotEqual(row["ref_audio"], row["audio"])

    def test_lora_yaml_16khz_lock_and_hot_swap_assertion(self) -> None:
        built = build_voxcpm2_lora_config({"gpu_vram_gib": 24.0})
        cfg = built["config"]
        yaml_text = built["yaml_text"]

        self.assertEqual(cfg["pretrained_path"], VOXCPM2_MODEL_ID)
        self.assertEqual(cfg["sample_rate"], 16000)
        self.assertEqual(cfg["out_sample_rate"], 48000)
        self.assertEqual(cfg["batch_size"], 2)
        self.assertEqual(cfg["grad_accum_steps"], 8)
        self.assertEqual(cfg["lora"], {"enable_lm": True, "enable_dit": True, "enable_proj": False, "r": 32, "alpha": 32, "dropout": 0.0})
        self.assertTrue(cfg["distribute"])
        self.assertEqual(cfg["hf_model_id"], VOXCPM2_MODEL_ID)

        self.assertIn("sample_rate: 16000", yaml_text)
        self.assertIn("out_sample_rate: 48000", yaml_text)
        self.assertIn("hf_model_id: 'openbmb/VoxCPM2'", yaml_text)

        # Round-trip through yaml.safe_load if PyYAML is available in the test interpreter
        try:
            import yaml  # type: ignore
        except ImportError:
            yaml = None
        if yaml is not None:
            parsed = yaml.safe_load(yaml_text)
            self.assertEqual(parsed, cfg)
            self.assertEqual(render_voxcpm2_lora_yaml(parsed), yaml_text)

        # sample_rate=48000 MUST fail fast with INVALID_LORA_SAMPLE_RATE
        with self.assertRaises(FilmsValidationError) as ctx_sr:
            build_voxcpm2_lora_config({"sample_rate": 48000})
        self.assertEqual(ctx_sr.exception.code, "INVALID_LORA_SAMPLE_RATE")

        # T4 16 GiB rejected for LoRA
        with self.assertRaises(FilmsValidationError) as ctx_vram:
            build_voxcpm2_lora_config({"gpu_vram_gib": 16.0})
        self.assertEqual(ctx_vram.exception.code, "INSUFFICIENT_VRAM_FOR_LORA")

        # EC-11: Hot-swap assertion
        ok_swap = assert_voxcpm2_lora_loaded_clean(["lm.layers.0.q_proj.lora_A"], [])
        self.assertTrue(ok_swap["ok"])
        with self.assertRaises(FilmsValidationError) as ctx_skip:
            assert_voxcpm2_lora_loaded_clean(["lm.layers.0.q_proj.lora_A"], ["dit.layers.2.lora_B"])
        self.assertEqual(ctx_skip.exception.code, "LORA_WEIGHT_MISMATCH")


# ---------------------------------------------------------------------------
# Group 5: Qwen3-TTS VoiceDesign & Base Contracts (EC-07..EC-09, EC-13)
# ---------------------------------------------------------------------------
class TestQwen3TTSContracts(unittest.TestCase):
    def test_language_enum_and_voice_design_contracts(self) -> None:
        for lang in QWEN3_TTS_LANGUAGES:
            self.assertEqual(normalize_qwen_language(lang.lower()), lang)
            self.assertEqual(normalize_qwen_language(lang.upper()), lang)

        for bad_lang in ("beijing_dialect", "Cantonese", "en-US", "Klingon", ""):
            with self.assertRaises(FilmsValidationError) as ctx:
                normalize_qwen_language(bad_lang)
            self.assertEqual(ctx.exception.code, "INVALID_QWEN_LANGUAGE")

        vd = validate_qwen3_voice_design_request(
            {
                "text": "Stand back, mortal—this blade hasn't missed since the third crusade!",
                "language": "english",
                "instruct": "Male, 45 years old, deep gravelly baritone, medium pace, confident without laughing.",
                "audition_count": 3,
            }
        )
        self.assertEqual(vd["model_id"], QWEN_VOICE_DESIGN_MODEL_ID)
        self.assertEqual(vd["language"], "English")
        self.assertEqual(vd["audition_count"], 3)
        self.assertTrue(vd["non_streaming_mode"])
        self.assertEqual(vd["max_new_tokens"], 2048)
        self.assertEqual(vd["warnings"], [])

        # Missing / >500 / celebrity instruct + ref_audio rejection
        with self.assertRaises(FilmsValidationError) as ctx_empty:
            validate_qwen3_voice_design_request({"text": "Hi.", "language": "English", "instruct": "   "})
        self.assertEqual(ctx_empty.exception.code, "MISSING_VOICE_DESIGN_INSTRUCT")

        with self.assertRaises(FilmsValidationError) as ctx_long:
            validate_qwen3_voice_design_request({"text": "Hi.", "language": "English", "instruct": "a" * 501})
        self.assertEqual(ctx_long.exception.code, "INVALID_VOICE_DESIGN_INSTRUCT")

        with self.assertRaises(FilmsValidationError) as ctx_celeb:
            validate_qwen3_voice_design_request(
                {"text": "Hi.", "language": "English", "instruct": "Deep warm narrator voice that sounds like Morgan Freeman."}
            )
        self.assertEqual(ctx_celeb.exception.code, "INVALID_VOICE_DESIGN_INSTRUCT")

        with self.assertRaises(FilmsValidationError) as ctx_ref:
            validate_qwen3_voice_design_request(
                {
                    "text": "Hi.",
                    "language": "English",
                    "instruct": "Warm middle-aged male baritone.",
                    "ref_audio": "refs/voices/hero.wav",
                }
            )
        self.assertEqual(ctx_ref.exception.code, "QWEN_VOICE_DESIGN_REF_AUDIO_UNSUPPORTED")

        # Prompting lint advisories
        vd_warn = validate_qwen3_voice_design_request(
            {"text": "Welcome!", "language": "English", "instruct": "Nice cheerful young female voice."}
        )
        self.assertEqual(len(vd_warn["warnings"]), 2)

    def test_qwen3_base_clone_guards_and_sft_prohibition(self) -> None:
        # EC-07: non-empty instruct on Base MUST fail fast
        with self.assertRaises(FilmsValidationError) as ctx_inst:
            validate_qwen3_base_clone_request(
                {
                    "text": "Hold the line.",
                    "language": "English",
                    "ref_audio_gcs_path": "refs/voices/knight/master_ref.wav",
                    "ref_text": "Stand back, mortal.",
                    "instruct": "whispering dramatically",
                }
            )
        self.assertEqual(ctx_inst.exception.code, "QWEN_BASE_INSTRUCT_UNSUPPORTED")

        # ICL missing ref_text -> MISSING_REF_TEXT_FOR_ICL
        with self.assertRaises(FilmsValidationError) as ctx_icl:
            validate_qwen3_base_clone_request(
                {
                    "text": "Hold the line.",
                    "language": "English",
                    "ref_audio_gcs_path": "refs/voices/knight/master_ref.wav",
                }
            )
        self.assertEqual(ctx_icl.exception.code, "MISSING_REF_TEXT_FOR_ICL")

        # EC-09: 0b6 vs 1b7 prompt mismatch -> QWEN_PROMPT_MODEL_MISMATCH
        with self.assertRaises(FilmsValidationError) as ctx_pt:
            validate_qwen_prompt_model_compatibility("0b6", QWEN_BASE_1B7_MODEL_ID)
        self.assertEqual(ctx_pt.exception.code, "QWEN_PROMPT_MODEL_MISMATCH")

        with self.assertRaises(FilmsValidationError) as ctx_pt_req:
            validate_qwen3_base_clone_request(
                {
                    "model_id": QWEN_BASE_1B7_MODEL_ID,
                    "text": "Hold the line.",
                    "language": "English",
                    "voice_clone_prompt_gcs_path": "refs/voices/knight/qwen_prompt_0b6.pt",
                    "ref_text": "Stand back.",
                }
            )
        self.assertEqual(ctx_pt_req.exception.code, "QWEN_PROMPT_MODEL_MISMATCH")

        # EC-08: Base64 data URI normalization
        raw_b64 = base64.b64encode(b"RIFFtestaudio/slash+plus").decode("ascii")
        uri = ensure_base64_audio_data_uri(raw_b64)
        self.assertEqual(uri, f"data:audio/wav;base64,{raw_b64}")
        self.assertEqual(ensure_base64_audio_data_uri(uri), uri)
        with self.assertRaises(FilmsValidationError) as ctx_b64:
            ensure_base64_audio_data_uri("not!!valid$$base64")
        self.assertEqual(ctx_b64.exception.code, "INVALID_BASE64_AUDIO")

        # T4 batch > 4 -> QWEN_BATCH_SIZE_EXCEEDED
        with self.assertRaises(FilmsValidationError) as ctx_batch:
            validate_qwen3_base_clone_request(
                {
                    "text": ["Line 1.", "Line 2.", "Line 3.", "Line 4.", "Line 5."],
                    "language": "English",
                    "ref_audio_gcs_path": "refs/voices/knight/master_ref.wav",
                    "ref_text": "Stand back.",
                    "gpu_vram_gib": 16.0,
                }
            )
        self.assertEqual(ctx_batch.exception.code, "QWEN_BATCH_SIZE_EXCEEDED")

        # Unconditional QWEN_SFT_PROHIBITED
        for bad_req in (
            {"job_type": "qwen3_sft"},
            {"job_type": "qwen_sft"},
            {"job_type": "voice_lora_train", "engine": "qwen3_tts"},
        ):
            with self.assertRaises(FilmsValidationError) as ctx_sft:
                validate_voice_studio_job_request(bad_req)
            self.assertEqual(ctx_sft.exception.code, "QWEN_SFT_PROHIBITED")


# ---------------------------------------------------------------------------
# Group 6: VoiceStudioGCSStore OCC CAS, Voice Library & Wipe Protection
# ---------------------------------------------------------------------------
class TestVoiceStudioGCSStoreAndWipeSafety(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.clock = [1_800_000_000.0]
        self.store = VoiceStudioGCSStore(gcs=self.gcs, now_fn=lambda: self.clock[0])

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def test_voice_studio_prefix_registered_and_preserved_by_wipe(self) -> None:
        self.assertIn("voice_studio/", CANONICAL_GCS_PREFIXES)
        self.assertEqual(validate_gcs_object_path("voice_studio/session/active.json"), "voice_studio/session/active.json")
        self.assertFalse(_is_safe_wipe_target("voice_studio/jobs/voc_123/job.json"))

        self.state.seed_json("voice_studio/session/active.json", {"session_id": "voc_sess_1", "state": "ready"})
        self.state.seed("refs/voices/sir_galahad/master_ref.wav", _make_wav_bytes(duration_sec=6.0), content_type="audio/wav")
        self.state.seed_json("channels/knightcore/channel.json", {"channel_id": "knightcore", "display_title": "knightcore"})
        self.state.seed("channels/knightcore/episodes/ep_1/web_ep_1.mp4", b"mp4", content_type="video/mp4")
        self.state.seed_json("feeds/catalog.json", {"schema_version": 1, "channels": {}, "entries": [{"video_id": "ep_1"}]})

        receipt = wipe_all_generated_videos(self.gcs, confirm_wipe=True)
        self.assertTrue(receipt["ok"])
        self.assertTrue(receipt["preserved_intact"])
        self.assertEqual(receipt["preserved_counts_after"]["voice_studio/"], 1)
        self.assertIn("voice_studio/session/active.json", self.state.objects)
        self.assertIn("refs/voices/sir_galahad/master_ref.wav", self.state.objects)
        self.assertNotIn("channels/knightcore/episodes/ep_1/web_ep_1.mp4", self.state.objects)

    def test_session_fencing_stale_reconciliation_and_full_job_lifecycle(self) -> None:
        # 1. Boot session A + heartbeat + supersede by session B + fence A
        hb_a = self.store.update_session_heartbeat("voc_sess_a", state="booting", gpu_name="NVIDIA L4", gpu_vram_gib=24.0, gpu_tier="l4")
        self.assertEqual(hb_a["session"]["session_id"], "voc_sess_a")
        self.store.update_session_heartbeat("voc_sess_a", state="ready")

        hb_b = self.store.update_session_heartbeat("voc_sess_b", state="booting", gpu_name="NVIDIA L4", gpu_vram_gib=24.0, gpu_tier="l4")
        self.assertEqual(hb_b["session"]["supersedes_session_id"], "voc_sess_a")

        with self.assertRaises(FilmsError) as ctx_sup:
            self.store.update_session_heartbeat("voc_sess_a", state="ready")
        self.assertEqual(ctx_sup.exception.status_code, 409)
        self.assertEqual(ctx_sup.exception.code, "SESSION_SUPERSEDED")

        with self.assertRaises(FilmsError) as ctx_claim_sup:
            self.store.claim_next_job("voc_sess_a")
        self.assertEqual(ctx_claim_sup.exception.status_code, 409)
        self.assertEqual(ctx_claim_sup.exception.code, "SESSION_SUPERSEDED")

        # 2. Upload raw audio + create jobs for all 4 canonical job types; verify topological commit order
        wav_6s = _make_wav_bytes(duration_sec=6.0, sample_rate=48000)
        up = self.store.upload_raw_voice_audio(wav_6s, "my_recording.wav", purpose="clone_ref")
        self.assertTrue(up["gcs_object_path"].startswith(VOICE_UPLOADS_PREFIX))

        self.state.op_log.clear()
        j_design = self.store.create_job(
            {
                "job_type": "voice_design",
                "engine": "voxcpm2",
                "control": "Warm baritone narrator",
                "text": "The banners rose above the castle.",
                "target_clip_duration_sec": 5.0,
            }
        )
        jid1 = j_design["job"]["job_id"]
        put_ops = [op[1] for op in self.state.op_log if op[0] == "PUT"]
        self.assertEqual(put_ops, [f"{VOICE_JOBS_PREFIX}{jid1}/job.json", f"{VOICE_INBOX_PREFIX}{jid1}.json"])

        j_clean = self.store.create_job(
            {"job_type": "voice_cleanup", "source_gcs_path": up["gcs_object_path"]}
        )
        self.assertEqual(j_clean["job"]["engine"], "audio_hygiene")

        # Seed a structured voice and submit synthesis + LoRA jobs
        saved_v = self.store.save_structured_voice(
            voice_id="sir_galahad",
            display_name="Sir Galahad",
            master_wav_bytes=wav_6s,
            origin="designed_voxcpm2",
            language="English",
            ref_text="The banners rose above the castle.",
            design_instruct="Warm baritone narrator",
        )
        self.assertTrue(saved_v["ok"])

        j_synth = self.store.create_job(
            {
                "job_type": "voxcpm2_ultimate_clone",
                "voice_id": "sir_galahad",
                "text": "Hold the western gate.",
            }
        )
        self.assertEqual(j_synth["job"]["job_type"], "voice_synthesize")
        self.assertEqual(j_synth["job"]["synthesis_mode"], "ultimate_clone")
        self.assertEqual(j_synth["job"]["params"]["prompt_text"], "The banners rose above the castle.")

        lora_rows = [
            {"audio": up["gcs_object_path"], "text": f"Clean sentence {i}.", "duration": 8.0}
            for i in range(1, 13)
        ]
        j_lora = self.store.create_job(
            {
                "job_type": "voice_lora_train",
                "voice_id": "sir_galahad",
                "train_rows": lora_rows,
                "auto_split_val": True,
            }
        )
        self.assertEqual(j_lora["job"]["job_type"], "voice_lora_train")
        self.assertEqual(j_lora["job"]["params"]["config"]["sample_rate"], 16000)

        # 3. FIFO claim -> running -> cancel running sets cancel_requested -> stale > 45s reconciles WORKER_LOST
        claimed = self.store.claim_next_job("voc_sess_b")
        self.assertTrue(claimed["claimed"])
        self.assertEqual(claimed["job"]["job_id"], jid1)
        self.assertEqual(claimed["job"]["status"], "running")

        cancel_run = self.store.cancel_job(jid1)
        self.assertFalse(cancel_run["cancelled_immediately"])
        self.assertTrue(cancel_run["job"]["cancel_requested"])

        # Queued job cancels immediately + idempotent repeat
        jid2 = j_clean["job"]["job_id"]
        cancel_q = self.store.cancel_job(jid2)
        self.assertTrue(cancel_q["cancelled_immediately"])
        self.assertEqual(cancel_q["job"]["status"], "cancelled")
        self.assertNotIn(f"{VOICE_INBOX_PREFIX}{jid2}.json", self.state.objects)
        cancel_q2 = self.store.cancel_job(jid2)
        self.assertEqual(cancel_q2["job"]["status"], "cancelled")

        # Advance clock > 45s -> stale session triggers WORKER_LOST reconciliation
        self.store.update_session_heartbeat("voc_sess_b", state="synthesizing", active_job_id=jid1)
        self.clock[0] += SESSION_STALE_AFTER_SEC + 5.0
        status = self.store.get_session_status(reconcile_stale_jobs=True)
        self.assertEqual(status["effective_state"], "stale")
        self.assertTrue(status["is_stale"])
        self.assertIn(jid1, status["reconciled_job_ids"])

        j1_after = self.store.get_job(jid1)["job"]
        self.assertEqual(j1_after["status"], "failed")
        self.assertEqual(j1_after["error"]["code"], "WORKER_LOST")

        # Cancelling terminal failed job raises 409 JOB_ALREADY_TERMINAL
        with self.assertRaises(FilmsError) as ctx_term:
            self.store.cancel_job(jid1)
        self.assertEqual(ctx_term.exception.status_code, 409)
        self.assertEqual(ctx_term.exception.code, "JOB_ALREADY_TERMINAL")

        # 4. Lock voice from completed job output via server-side rewriteTo + 409 duplicate guard
        out_path = f"{VOICE_JOBS_PREFIX}{jid1}/outputs/take_00.wav"
        self.state.seed(out_path, wav_6s, content_type="audio/wav", metadata={"duration_sec": "6.0"})
        j1_doc = self.state.read_json(f"{VOICE_JOBS_PREFIX}{jid1}/job.json")
        assert j1_doc is not None
        j1_doc["status"] = "completed"
        j1_doc["outputs"] = [{"index": 0, "gcs_object_path": out_path, "duration_sec": 6.0, "sample_rate": 48000}]
        self.state.seed_json(f"{VOICE_JOBS_PREFIX}{jid1}/job.json", j1_doc)

        self.state.op_log.clear()
        locked = self.store.lock_voice_from_job(
            jid1,
            voice_id="lady_isolde",
            display_name="Lady Isolde",
            output_index=0,
            default_character_ref="refs/people/isolde.png",
        )
        self.assertEqual(locked["master_ref_object_path"], "refs/voices/lady_isolde/master_ref.wav")
        self.assertEqual(locked["voice_meta"]["origin"], "designed_voxcpm2")
        # Verify rewriteTo happened BEFORE voice_meta.json PUT
        rw_idx = next(i for i, op in enumerate(self.state.op_log) if op[0] == "REWRITE" and op[1] == "refs/voices/lady_isolde/master_ref.wav")
        meta_idx = next(i for i, op in enumerate(self.state.op_log) if op[0] == "PUT" and op[1] == "refs/voices/lady_isolde/voice_meta.json")
        self.assertLess(rw_idx, meta_idx)

        with self.assertRaises(FilmsError) as ctx_dup:
            self.store.lock_voice_from_job(jid1, voice_id="lady_isolde", display_name="Lady Isolde")
        self.assertEqual(ctx_dup.exception.status_code, 409)
        self.assertEqual(ctx_dup.exception.code, "VOICE_ALREADY_EXISTS")

        # 5. Update voice_meta OCC CAS + delete_job reverse-topological (leaves refs/voices/ & uploads/ intact)
        upd = self.store.update_voice_meta("lady_isolde", {"display_name": "Lady Isolde (Master)"})
        self.assertEqual(upd["voice_meta"]["display_name"], "Lady Isolde (Master)")

        self.state.op_log.clear()
        del_res = self.store.delete_job(jid1)
        self.assertTrue(del_res["ok"])
        del_ops = [op[1] for op in self.state.op_log if op[0] == "DELETE"]
        self.assertEqual(del_ops[-1], f"{VOICE_JOBS_PREFIX}{jid1}/job.json")
        self.assertIn("refs/voices/lady_isolde/master_ref.wav", self.state.objects)
        self.assertIn(up["gcs_object_path"], self.state.objects)

        # 6. Shutdown control.json + delete_voice + media proxy guards
        shut = self.store.request_shutdown(session_id="voc_sess_b")
        self.assertEqual(shut["control_path"], VOICE_SESSION_CONTROL_PATH)
        self.assertEqual(self.state.read_json(VOICE_SESSION_CONTROL_PATH)["action"], "shutdown")

        raw_read, _ = self.store.read_media_bytes("refs/voices/lady_isolde/master_ref.wav")
        self.assertEqual(raw_read, wav_6s)

        with self.assertRaises(FilmsValidationError) as ctx_trav:
            validate_voice_media_proxy_path("voice_studio/../refs/people/hero.png")
        self.assertEqual(ctx_trav.exception.status_code, 400)
        self.assertEqual(ctx_trav.exception.code, "INVALID_MEDIA_PATH")

        with self.assertRaises(FilmsError) as ctx_forb:
            validate_voice_media_proxy_path("channels/knightcore/channel.json")
        self.assertEqual(ctx_forb.exception.status_code, 403)
        self.assertEqual(ctx_forb.exception.code, "FORBIDDEN_MEDIA_PATH")

        dv = self.store.delete_voice("lady_isolde")
        self.assertTrue(dv["ok"])
        self.assertNotIn("refs/voices/lady_isolde/master_ref.wav", self.state.objects)
        self.assertNotIn("refs/voices/lady_isolde/voice_meta.json", self.state.objects)


# ---------------------------------------------------------------------------
# Group 7: MiniMax-H3 Clip-Duration Gate (EC-14 — Unrounded Precision)
# ---------------------------------------------------------------------------
class TestMiniMaxH3ClipDurationGate(unittest.TestCase):
    def test_exact_unrounded_wav_measurement_and_clip_tiers(self) -> None:
        # 4.85s exactly passes 5s tier (124f)
        wav_485 = _make_wav_bytes(sample_count=round(4.85 * 48000), sample_rate=48000)
        m_ok = measure_wav_duration_exact(wav_485)
        self.assertAlmostEqual(m_ok["duration_sec"], 4.85, places=6)
        gate_ok = validate_dialogue_clip_duration(m_ok["duration_sec"], target_clip_duration_sec=5.0)
        self.assertTrue(gate_ok["ok"])
        self.assertEqual(gate_ok["target_num_frames"], 124)

        # 4.854s MUST NOT round down to 4.85s — MUST fail fast recommending 10s (243f)!
        wav_4854 = _make_wav_bytes(sample_count=int(round(4.854 * 48000)), sample_rate=48000)
        m_over = measure_wav_duration_exact(wav_4854)
        self.assertGreater(m_over["duration_sec"], 4.85)
        with self.assertRaises(FilmsValidationError) as ctx_5:
            validate_dialogue_clip_duration(m_over["duration_sec"], target_num_frames=124)
        self.assertEqual(ctx_5.exception.code, "DIALOGUE_EXCEEDS_CLIP_DURATION")
        self.assertEqual(ctx_5.exception.details["recommended_clip_duration_sec"], 10.0)
        self.assertEqual(ctx_5.exception.details["recommended_num_frames"], 243)

        # 9.86s fails 10s tier recommending 15s (362f)
        with self.assertRaises(FilmsValidationError) as ctx_10:
            validate_dialogue_clip_duration(9.86, target_clip_duration_sec=10.0)
        self.assertEqual(ctx_10.exception.code, "DIALOGUE_EXCEEDS_CLIP_DURATION")
        self.assertEqual(ctx_10.exception.details["recommended_clip_duration_sec"], 15.0)
        self.assertEqual(ctx_10.exception.details["recommended_num_frames"], 362)

        # 14.90s fails 15s tier recommending shorter wording
        with self.assertRaises(FilmsValidationError) as ctx_15:
            validate_dialogue_clip_duration(14.90, target_num_frames=362)
        self.assertEqual(ctx_15.exception.code, "DIALOGUE_EXCEEDS_CLIP_DURATION")
        self.assertIsNone(ctx_15.exception.details["recommended_clip_duration_sec"])


# ---------------------------------------------------------------------------
# Group 8: Backward-Compatible channels.py Flat + Structured refs/voices/
# ---------------------------------------------------------------------------
class TestChannelsFlatAndStructuredVoiceCompatibility(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.ch_store = plato_channels.ChannelGCSStore(gcs_store=self.gcs)

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()

    def test_mixed_flat_and_structured_listing_zero_head_calls_and_episode_validation(self) -> None:
        wav_6s = _make_wav_bytes(duration_sec=6.0, sample_rate=48000)

        # 1. Legacy flat voice
        self.state.seed(
            "refs/voices/hero_flat.wav",
            wav_6s,
            content_type="audio/wav",
            metadata={"category": "voices", "format": "WAV", "sample_rate": "48000", "channels": "1", "duration_sec": "6.0"},
        )
        # 2. Structured FS-041 voice with ALL sidecars
        self.state.seed(
            "refs/voices/sir_galahad/master_ref.wav",
            wav_6s,
            content_type="audio/wav",
            metadata={"category": "voices", "format": "WAV", "sample_rate": "48000", "channels": "1", "duration_sec": "6.0"},
        )
        self.state.seed_json(
            "refs/voices/sir_galahad/voice_meta.json",
            validate_voice_meta(
                {
                    "voice_id": "sir_galahad",
                    "display_name": "Sir Galahad",
                    "origin": "designed_voxcpm2",
                    "language": "English",
                    "ref_text": "Stand back, mortal!",
                    "design_instruct": "Heroic baritone",
                    "duration_sec": 6.0,
                    "sample_rate": 48000,
                    "has_lora": True,
                    "lora_gcs_prefix": "refs/voices/sir_galahad/lora/",
                    "qwen_prompt_model_size": "1b7",
                    "default_character_ref": "refs/people/galahad.png",
                    "cleanup_applied": True,
                }
            ),
        )
        self.state.seed("refs/voices/sir_galahad/raw_upload.m4a", b"m4a-raw", content_type="audio/mp4")
        self.state.seed("refs/voices/sir_galahad/qwen_prompt_1b7.pt", b"pt-weights", content_type="application/octet-stream")
        self.state.seed("refs/voices/sir_galahad/lora/lora_weights.safetensors", b"lora-bin", content_type="application/octet-stream")
        self.state.seed_json("refs/voices/sir_galahad/lora/lora_config.json", {"r": 32, "alpha": 32})
        # 3. Orphan folder lacking master_ref.wav (MUST be ignored)
        self.state.seed_json("refs/voices/orphan_folder/voice_meta.json", {"voice_id": "orphan_folder"})

        head_before = self.state.head_calls
        listed = self.ch_store.list_reference_files(category="voices", include_voices=True)
        self.assertEqual(
            self.state.head_calls - head_before,
            0,
            "list_reference_files() MUST issue strictly ZERO head_object() calls",
        )

        voices = listed["categories"]["voices"]
        self.assertEqual(len(voices), 2, f"Expected exactly 2 playable voices, got: {[v['object_path'] for v in voices]}")
        by_path = {v["object_path"]: v for v in voices}
        self.assertIn("refs/voices/hero_flat.wav", by_path)
        self.assertIn("refs/voices/sir_galahad/master_ref.wav", by_path)

        flat_v = by_path["refs/voices/hero_flat.wav"]
        self.assertFalse(flat_v["structured"])
        self.assertEqual(flat_v["voice_label"], "hero flat")

        struct_v = by_path["refs/voices/sir_galahad/master_ref.wav"]
        self.assertTrue(struct_v["structured"])
        self.assertEqual(struct_v["voice_id"], "sir_galahad")
        self.assertEqual(struct_v["voice_label"], "Sir Galahad")
        self.assertEqual(struct_v["display_name"], "Sir Galahad")
        self.assertTrue(struct_v["has_lora"])
        self.assertEqual(struct_v["lora_gcs_prefix"], "refs/voices/sir_galahad/lora/")
        self.assertEqual(struct_v["qwen_prompt_model_size"], "1b7")
        self.assertEqual(struct_v["default_character_ref"], "refs/people/galahad.png")
        self.assertEqual(struct_v["raw_upload_object_path"], "refs/voices/sir_galahad/raw_upload.m4a")
        self.assertEqual(struct_v["qwen_prompt_object_path"], "refs/voices/sir_galahad/qwen_prompt_1b7.pt")

        # clean_voice_label fallback without display_name MUST humanize voice_id, never "master ref"
        self.assertEqual(
            plato_channels.clean_voice_label({"object_path": "refs/voices/sir_galahad/master_ref.wav", "name": "master_ref.wav"}),
            "sir galahad",
        )

        # FS-050 §3.4: Episode video manifests reject retired video voice refs fail-fast (0 video voice refs,
        # RETIRED_VOICE_MODE), while standalone Voice Studio listing & storage above remain 100% intact.
        legacy_voice_items = [
            {"voice_id": "sir_galahad", "object_path": "refs/voices/sir_galahad/master_ref.wav", "name": "master_ref.wav", "duration_sec": 6.0},
            {"object_path": "refs/voices/hero_flat.wav", "name": "hero_flat.wav", "duration_sec": 6.0},
        ]
        with self.assertRaises(FilmsValidationError) as ctx_cap:
            plato_channels.normalize_voice_references(legacy_voice_items)
        self.assertEqual(ctx_cap.exception.code, "REF_CONTEXT_OVERFLOW")

        with self.assertRaises(FilmsValidationError) as ctx_ret:
            self.ch_store.validate_episode_assets_on_gcs(
                {
                    "channel_id": "knightcore",
                    "assets": {"subjects": [], "items": [], "sets": [], "voices": legacy_voice_items},
                    "clips": [],
                }
            )
        self.assertEqual(ctx_ret.exception.code, "RETIRED_VOICE_MODE")
        self.assertEqual(ctx_ret.exception.status_code, 400)


# ---------------------------------------------------------------------------
# Group 9: films_colab.py Voice Studio 6-Param Stamping, Drive Sync & Auto-Run
# ---------------------------------------------------------------------------
class TestFilmsColabVoiceStudioStagingAndAutoRun(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _LoopbackGCSState()
        self.srv, self.base_url, self.gcs = _start_loopback_gcs_server(self.state)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo_dir = self.root / "repo"
        self.home_dir = self.root / "plato_home"
        (self.repo_dir / "notebooks").mkdir(parents=True, exist_ok=True)
        self.nb_path = self.repo_dir / "notebooks" / films_colab.VOICE_STUDIO_NOTEBOOK_NAME
        self.env = {**os.environ, "PLATODOOM_HOME": str(self.home_dir)}

    def tearDown(self) -> None:
        films_colab.stop_voice_studio_colab_autorun(wait_sec=2.0)
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def test_six_param_stamping_secret_guard_drive_sync_and_fail_fast(self) -> None:
        # 1. Exact 6-param template (without optional VOXCPM_OPTIMIZE) stamps cleanly without mutating template
        raw_nb = _build_mock_voice_studio_notebook(include_voxcpm_optimize=False)
        orig_text = json.dumps(raw_nb, indent=2)
        self.nb_path.write_text(orig_text, encoding="utf-8")

        nb_dict, nb_name, _tpl = films_colab.build_configured_voice_studio_notebook_dict(
            gcs_bucket="my-bucket",
            gcs_project_id="986841091516",
            session_id="voc_sess_test01",
            idle_timeout_min=45,
            session_soft_limit_sec=14400,
            enable_lora_training=True,
            repo_dir=self.repo_dir,
            env=self.env,
        )
        self.assertEqual(nb_name, films_colab.VOICE_STUDIO_NOTEBOOK_NAME)
        self.assertEqual(self.nb_path.read_text(encoding="utf-8"), orig_text, "Template on disk must never be mutated")
        cell_src = "".join(nb_dict["cells"][0]["source"])
        self.assertIn('GCS_BUCKET = "my-bucket"', cell_src)
        self.assertIn('SESSION_ID = "voc_sess_test01"', cell_src)
        self.assertIn("IDLE_TIMEOUT_MIN = 45", cell_src)
        self.assertIn("SESSION_SOFT_LIMIT_SEC = 14400", cell_src)
        self.assertIn("ENABLE_LORA_TRAINING = True", cell_src)
        self.assertEqual(nb_dict["metadata"]["colab"]["gpuType"], "L4")

        # 2. Optional VOXCPM_OPTIMIZE also stamped when declared in template
        self.nb_path.write_text(json.dumps(_build_mock_voice_studio_notebook(include_voxcpm_optimize=True)), encoding="utf-8")
        nb_opt, _, _ = films_colab.build_configured_voice_studio_notebook_dict(
            gcs_bucket="my-bucket",
            session_id="voc_sess_test02",
            voxcpm_optimize=False,
            repo_dir=self.repo_dir,
            env=self.env,
        )
        self.assertIn("VOXCPM_OPTIMIZE = False", "".join(nb_opt["cells"][0]["source"]))

        # 3. Secret leak guard rejects hardcoded tokens
        self.nb_path.write_text(
            json.dumps(_build_mock_voice_studio_notebook(secret_line='TOKEN = "ya29.a0AfH6SM_LEAKED_SECRET_TOKEN"')),
            encoding="utf-8",
        )
        with self.assertRaises(FilmsError) as ctx_sec:
            films_colab.build_configured_voice_studio_notebook_dict(
                gcs_bucket="my-bucket",
                session_id="voc_sess_leak",
                repo_dir=self.repo_dir,
                env=self.env,
            )
        self.assertEqual(ctx_sec.exception.code, "NOTEBOOK_SECRET_LEAK")

        # 4. Staging writes 0o600 local file, uploads to GCS launcher path, and Drive sync works (and fails fast on 401)
        self.nb_path.write_text(json.dumps(_build_mock_voice_studio_notebook(include_voxcpm_optimize=True)), encoding="utf-8")
        staged = films_colab.stage_voice_studio_colab_notebook(
            self.gcs,
            session_id="voc_sess_stage1",
            enable_lora_training=True,
            sync_to_drive=True,
            drive_sync_fn=lambda nb_bytes, drive_filename, **kw: {
                "colab_url": "https://colab.research.google.com/drive/FILE_VOICE_123",
                "file_id": "FILE_VOICE_123",
                "folder_name": "PLATODOOM_COLAB_LAUNCHERS",
                "name": drive_filename,
                "mode": "create",
            },
            repo_dir=self.repo_dir,
            env=self.env,
        )
        local_p = Path(staged["local_notebook_path"])
        self.assertTrue(local_p.is_file())
        self.assertEqual(stat.S_IMODE(local_p.stat().st_mode), 0o600)
        self.assertIn(films_colab.VOICE_STUDIO_GCS_LAUNCHER_PATH, self.state.objects)
        self.assertEqual(staged["colab_url"], "https://colab.research.google.com/drive/FILE_VOICE_123")
        self.assertEqual(staged["download_url"], "/api/voice-studio/notebook/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")

        # Reject #create=true fallback
        with self.assertRaises(FilmsError) as ctx_create:
            films_colab.stage_voice_studio_colab_notebook(
                self.gcs,
                sync_to_drive=True,
                drive_sync_fn=lambda *a, **kw: {"colab_url": "https://colab.research.google.com/#create=true"},
                repo_dir=self.repo_dir,
                env=self.env,
            )
        self.assertEqual(ctx_create.exception.code, "DRIVE_NOTEBOOK_SYNC_FAILED")

        # Propagate 401 DRIVE_AUTH_REQUIRED
        def _fail_auth(*a: Any, **kw: Any) -> Dict[str, Any]:
            raise FilmsError("DRIVE_AUTH_REQUIRED", "Missing Drive write scope", status_code=401)

        with self.assertRaises(FilmsError) as ctx_401:
            films_colab.stage_voice_studio_colab_notebook(
                self.gcs,
                sync_to_drive=True,
                drive_sync_fn=_fail_auth,
                repo_dir=self.repo_dir,
                env=self.env,
            )
        self.assertEqual(ctx_401.exception.status_code, 401)
        self.assertEqual(ctx_401.exception.code, "DRIVE_AUTH_REQUIRED")

    def test_receipt_first_unassign_and_strict_state_isolation(self) -> None:
        self.nb_path.write_text(json.dumps(_build_mock_voice_studio_notebook(include_voxcpm_optimize=True)), encoding="utf-8")

        # Snapshot MiniMax, Batch, and Image Studio states before running Voice Studio Auto-Run
        mm_before = copy.deepcopy(films_colab.get_episode_colab_autorun_status())
        batch_before = copy.deepcopy(films_colab.get_batch_colab_autorun_status())
        img_before = copy.deepcopy(films_colab.get_image_studio_colab_autorun_status())

        staged = films_colab.stage_voice_studio_colab_notebook(
            self.gcs,
            session_id="voc_sess_ar1",
            sync_to_drive=False,
            repo_dir=self.repo_dir,
            env=self.env,
        )

        # Fake Selenium driver simulating clean receipt + runtime.unassign() Disconnected dialog
        receipt_line = 'PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:{"session_id":"voc_sess_ar1","stop_reason":"idle_timeout","jobs_completed":2,"unassign_invoked":true}'
        parsed = films_colab.parse_voice_studio_receipt_from_output(f"logs...\n{receipt_line}\n")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["jobs_completed"], 2)

        class _FakeDriver:
            current_url = "https://colab.research.google.com/drive/fake"

            def __init__(self, *a: Any, **kw: Any) -> None:
                self.polls = 0

            def execute_script(self, js: str) -> Any:
                if "codeCells" in js:
                    return {"codeCells": 4, "url": self.current_url}
                if "RUN_ALL" in js or js == "RUN_ALL":
                    return True
                if "AUTO_CONFIRM" in js:
                    return None
                if "DOM_INSPECT" in js:
                    self.polls += 1
                    return {
                        "kernelState": "disconnected",
                        "activeIdx": -1,
                        "completedCount": 4,
                        "cellErrors": [],
                        "dialogErrors": ["Runtime disconnected after unassign."],
                        "outageBanners": [],
                        "sessionLimitDialogs": [],
                        "combinedOutput": receipt_line,
                    }
                return None

            def quit(self) -> None:
                return None

        fake_pcs = types.SimpleNamespace(
            _sync_headless_browser_profile=lambda root, session_slug: Path(self.root / f"prof_{session_slug}"),
            _detect_chromium_browser_binary=lambda: None,
            _resolve_chromedriver_executable=lambda: None,
            _upload_local_notebook_in_colab_browser=lambda drv, nb, timeout_sec=35.0: True,
            COLAB_RUN_ALL_JS="RUN_ALL",
            COLAB_DOM_INSPECT_JS="DOM_INSPECT",
            COLAB_KEEPALIVE_PING_JS="KEEPALIVE",
        )
        fake_selenium = types.ModuleType("selenium")
        fake_webdriver = types.ModuleType("selenium.webdriver")
        fake_chrome_mod = types.ModuleType("selenium.webdriver.chrome")
        fake_chrome_svc = types.ModuleType("selenium.webdriver.chrome.service")

        class _FakeOptions:
            def __init__(self) -> None:
                self.args: List[str] = []

            def add_argument(self, a: str) -> None:
                self.args.append(a)

            def add_experimental_option(self, k: str, v: Any) -> None:
                return None

        fake_webdriver.ChromeOptions = _FakeOptions  # type: ignore[attr-defined]
        fake_webdriver.Chrome = _FakeDriver  # type: ignore[attr-defined]
        fake_chrome_svc.Service = lambda executable_path=None: object()  # type: ignore[attr-defined]
        fake_selenium.webdriver = fake_webdriver  # type: ignore[attr-defined]

        slug_captured: List[str] = []
        orig_sync = fake_pcs._sync_headless_browser_profile

        def _cap_sync(root: Path, session_slug: str) -> Path:
            slug_captured.append(session_slug)
            return orig_sync(root, session_slug)

        fake_pcs._sync_headless_browser_profile = _cap_sync

        with mock.patch.dict(
            sys.modules,
            {
                "selenium": fake_selenium,
                "selenium.webdriver": fake_webdriver,
                "selenium.webdriver.chrome": fake_chrome_mod,
                "selenium.webdriver.chrome.service": fake_chrome_svc,
            },
        ), mock.patch.object(films_colab, "_import_provision_colab_helpers", return_value=fake_pcs):
            res = films_colab._run_selenium_colab_voice_studio_worker(
                "vocrun_test1",
                threading.Event(),
                staged,
                headless=True,
                repo_dir=self.repo_dir,
                poll_interval_sec=0.01,
                receipt_grace_sec=0.01,
            )

        self.assertTrue(res["ok"])
        self.assertEqual(res["state"], "offline")
        self.assertIsNone(res["error"])
        self.assertEqual(res["stop_reason"], "idle_timeout")
        self.assertEqual(slug_captured, [films_colab.VOICE_STUDIO_BROWSER_PROFILE_SLUG])

        # Verify ZERO state mutation across MiniMax, Batch, and Image Studio
        self.assertEqual(films_colab.get_episode_colab_autorun_status(), mm_before)
        self.assertEqual(films_colab.get_batch_colab_autorun_status(), batch_before)
        self.assertEqual(films_colab.get_image_studio_colab_autorun_status(), img_before)


# ---------------------------------------------------------------------------
# Group 10: Bundle Manifest Parity (182 Entries, All On Disk)
# ---------------------------------------------------------------------------
class TestBundleManifestParity182(unittest.TestCase):
    def test_182_entry_lockstep_parity_and_digest(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 198)
        self.assertIn("platodoom/voice_studio.py", py_manifest)
        self.assertIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)

        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest entry on disk: {rel}")

        digest = plato_bundle.compute_bundle_digest(REPO_ROOT)
        self.assertTrue(isinstance(digest, str) and len(digest) >= 16 and re.fullmatch(r"[0-9a-f]+", digest) is not None)


if __name__ == "__main__":
    unittest.main()
