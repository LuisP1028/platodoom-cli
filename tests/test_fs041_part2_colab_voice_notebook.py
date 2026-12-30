"""
Comprehensive Part 2 Verification Suite for FS-041:
Official `VoxCPM2` & `Qwen3-TTS` (`VoiceDesign` + `Base`) Colab GPU Worker Notebook
(`notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`) & 182-Entry Lockstep Packaging Parity.

Verification Groups (aligned with `LANGUAGE.md` & `architecture-and-dag.md` §6):
  1. Structural JSON / nbformat 4.5, Python AST, zero-secret guard, forbidden-pattern
     audit & live Part 1 `films_colab` 7-`@param` stamping round-trip.
  2. Cell 1 hardware tiers (< 14.5 GiB, NVMe < 25 GiB, T4 inference-only + LoRA reject,
     L4 24GB LoRA allowed, A100 dual-residency), OCC CAS session claim, 5s heartbeat
     compatibility with real `VoiceStudioGCSStore.get_session_status()`, and superseded fence.
  3. Cell 2 zero-conflict coexistence install ordering (`qwen-tts==0.1.1` -> constraints ->
     `--no-deps OpenBMB/VoxCPM@300e4260`), EC-01 (`torch>=2.16`), EC-02 (`transformers!=4.57.3`),
     EC-03 (missing `seed`), EC-15 (missing `gcc` -> `effective_voxcpm_optimize=False`), warm reuse.
  4. Cell 3 deterministic NVMe `HF_HOME` / `HF_HUB_CACHE` staging, warm cache hit, repo whitelist,
     and zero `cache_dir=` passed into `Qwen3TTSModel.from_pretrained`.
  5. Cell 4 `SingleResidencyModelManager` L4/A100 eviction, `VoxCPM2Adapter` Modes 1/2/3 + EC-04/05/06/11/12
     + prompt cache + LoRA hot-swap (`skipped==[]` / `LORA_WEIGHT_MISMATCH`), `Qwen3TTSAdapter`
     VoiceDesign + Base ICL + EC-07/08/09/13 + T4 batch cap + `QWEN_SFT_PROHIBITED`,
     REAL local `ffmpeg` audio hygiene verification on synthetic WAV (`40 Hz` rumble highpass,
     LUFS/TP mastering, `150–250 ms` lead-in, `< 0.50 s` tail), and `VoxCPM2` LoRA trainer.
  6. Cell 5 real loopback HTTP GCS FIFO worker loop E2E paired with real `VoiceStudioGCSStore`
     (`voice_design` -> `lock_voice_from_job` -> `voice_synthesize` VoxCPM2 & Qwen3 Base ->
     EC-14 `DIALOGUE_EXCEEDS_CLIP_DURATION` -> `voice_cleanup` -> `voice_lora_train` ->
     CUDA OOM recovery back to `ready` + follow-up job -> cancel / shutdown / idle / soft limit /
     superseded exit -> `PLATODOOM_VOICE_STUDIO_RECEIPT_JSON:` + `unassign_fn`).
  7. 182-entry lockstep bundle manifest parity (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`).
"""

from __future__ import annotations

import ast
import base64
import contextlib
import copy
import dataclasses
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import pickle
import re
import shutil
import struct
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.parse
import wave
from typing import Any, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import platodoom.bundle as plato_bundle
import platodoom.films_colab as films_colab
from platodoom.gcs_storage import FilmsGCSStore
import platodoom.voice_studio as voice_studio
from platodoom.voice_studio import (
    LIVE_VOICE_SESSION_STATES,
    VOICE_INBOX_PREFIX,
    VOICE_JOBS_PREFIX,
    VOICE_LIBRARY_PREFIX,
    VOICE_SESSION_ACTIVE_PATH,
    VoiceStudioGCSStore,
)

NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb"


# ---------------------------------------------------------------------------
# Helpers: Notebook Loader, Synthetic WAV Builders & Goertzel Frequency Probe
# ---------------------------------------------------------------------------
def _load_notebook_namespace() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
    ns: Dict[str, Any] = {}
    prev_flag = os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY")
    os.environ["PLATODOOM_NOTEBOOK_IMPORT_ONLY"] = "1"
    try:
        for idx, cell in enumerate(nb["cells"]):
            if cell.get("cell_type") == "code":
                src = "".join(cell.get("source") or [])
                exec(compile(src, f"Voice_Studio_VoxCPM2_Qwen3TTS_cell_{idx}.py", "exec"), ns)
    finally:
        if prev_flag is None:
            os.environ.pop("PLATODOOM_NOTEBOOK_IMPORT_ONLY", None)
        else:
            os.environ["PLATODOOM_NOTEBOOK_IMPORT_ONLY"] = prev_flag
    return nb, ns


def _make_pcm16_wav_bytes(
    *,
    duration_sec: float,
    sample_rate: int = 48000,
    freq_hz: float = 440.0,
    amplitude: float = 0.25,
    lead_silence_sec: float = 0.0,
    tail_silence_sec: float = 0.0,
    rumble_hz: float = 0.0,
    rumble_amp: float = 0.0,
) -> bytes:
    n_lead = int(round(lead_silence_sec * sample_rate))
    n_speech = max(1, int(round(duration_sec * sample_rate)))
    n_tail = int(round(tail_silence_sec * sample_rate))
    total = n_lead + n_speech + n_tail
    pcm = bytearray()
    for i in range(total):
        t = i / float(sample_rate)
        val = 0.0
        if rumble_hz > 0 and rumble_amp > 0:
            val += rumble_amp * math.sin(2.0 * math.pi * rumble_hz * t)
        if n_lead <= i < n_lead + n_speech:
            local = i - n_lead
            env = min(1.0, local / 400.0, (n_speech - 1 - local) / 400.0) if n_speech > 800 else 1.0
            val += env * (
                amplitude * math.sin(2.0 * math.pi * freq_hz * t)
                + (amplitude * 0.4) * math.sin(2.0 * math.pi * (freq_hz * 2.0) * t)
            )
        clamped = max(-32768, min(32767, int(round(max(-1.0, min(1.0, val)) * 32767.0))))
        pcm.extend(struct.pack("<h", clamped))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(bytes(pcm))
    return buf.getvalue()


def _goertzel_magnitude(samples: List[float], sample_rate: int, target_hz: float) -> float:
    n = len(samples)
    if n == 0:
        return 0.0
    k = int(round(0.5 + (n * target_hz) / float(sample_rate)))
    omega = (2.0 * math.pi * k) / float(n)
    coeff = 2.0 * math.cos(omega)
    s_prev = 0.0
    s_prev2 = 0.0
    for x in samples:
        s = x + coeff * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s
    power = s_prev2 * s_prev2 + s_prev * s_prev - coeff * s_prev * s_prev2
    return math.sqrt(max(0.0, power)) / float(n)


def _read_wav_float_samples(wav_path: Path) -> Tuple[List[float], int]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    ints = struct.unpack(f"<{len(raw) // 2}h", raw)
    return [v / 32768.0 for v in ints], sr


# ---------------------------------------------------------------------------
# Linearizable Loopback Fake GCS HTTP Server (GET/HEAD/LIST/POST-multipart/rewriteTo/DELETE)
# ---------------------------------------------------------------------------
class _LoopbackGCSState:
    def __init__(self, bucket: str = "platodoom-fs041-p2-test") -> None:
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

    def exists(self, name: str) -> bool:
        with self.lock:
            return name in self.objects


def _parse_multipart_related(body: bytes, content_type: str) -> Tuple[Dict[str, Any], bytes, str]:
    m = re.search(r'boundary=([^;\s"]+)', content_type)
    if not m:
        return {}, body, "application/octet-stream"
    boundary = m.group(1).encode("utf-8")
    delimiter = b"--" + boundary
    parts = [p for p in body.split(delimiter) if p and p not in (b"--", b"--\r\n", b"\r\n")]
    meta_dict: Dict[str, Any] = {}
    payload = b""
    payload_ctype = "application/octet-stream"
    for idx, part in enumerate(parts):
        if part.startswith(b"--"):
            continue
        cleaned = part.lstrip(b"\r\n")
        if cleaned.endswith(b"\r\n"):
            cleaned = cleaned[:-2]
        sep = cleaned.find(b"\r\n\r\n")
        if sep < 0:
            continue
        hdr_raw = cleaned[:sep].decode("utf-8", errors="replace")
        part_body = cleaned[sep + 4 :]
        if idx == 0:
            try:
                meta_dict = json.loads(part_body.decode("utf-8"))
            except Exception:
                meta_dict = {}
        else:
            payload = part_body
            for hline in hdr_raw.splitlines():
                if hline.lower().startswith("content-type:"):
                    payload_ctype = hline.split(":", 1)[1].strip()
    return meta_dict, payload, payload_ctype


def _start_loopback_gcs_server(
    state: _LoopbackGCSState,
) -> Tuple[ThreadingHTTPServer, str, FilmsGCSStore, VoiceStudioGCSStore]:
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

            # Server-side rewriteTo (used by VoiceStudioGCSStore.lock_voice_from_job)
            rw_match = re.match(
                rf"^/storage/v1/b/{re.escape(state.bucket)}/o/([^/]+)/rewriteTo/b/{re.escape(state.bucket)}/o/([^/]+)$",
                parsed.path,
            )
            if rw_match:
                src_name = urllib.parse.unquote(rw_match.group(1))
                dst_name = urllib.parse.unquote(rw_match.group(2))
                if_gen = qs.get("ifGenerationMatch", [None])[0]
                with state.lock:
                    src = state.objects.get(src_name)
                    if src is None:
                        self._send_json(404, {"error": {"code": 404, "message": "Source Not Found"}})
                        return
                    existing = state.objects.get(dst_name)
                    cur_gen = "0" if existing is None else str(existing["generation"])
                    if if_gen is not None and str(if_gen) != cur_gen:
                        self._send_json(412, {"error": {"code": 412, "message": "Precondition Failed"}})
                        return
                    state.next_gen += 1
                    gen = str(state.next_gen)
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    copied = {
                        "bucket": state.bucket,
                        "name": dst_name,
                        "generation": gen,
                        "etag": f'"{gen}"',
                        "size": str(len(src["_bytes"])),
                        "contentType": src["contentType"],
                        "timeCreated": now,
                        "updated": now,
                        "metadata": dict(src.get("metadata") or {}),
                        "_bytes": bytes(src["_bytes"]),
                    }
                    state.objects[dst_name] = copied
                    res_meta = {k: v for k, v in copied.items() if k != "_bytes"}
                self._send_json(200, {"kind": "storage#rewriteResponse", "done": True, "resource": res_meta})
                return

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
                meta_d, payload_bytes, part_ct = _parse_multipart_related(body, ctype)
                name = str(meta_d.get("name") or name)
                ctype = str(meta_d.get("contentType") or part_ct or "application/octet-stream")
                if isinstance(meta_d.get("metadata"), dict):
                    custom_meta = {str(k): str(v) for k, v in meta_d["metadata"].items()}

            with state.lock:
                existing = state.objects.get(name)
                cur_gen = "0" if existing is None else str(existing["generation"])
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
                    "timeCreated": now,
                    "updated": now,
                    "metadata": custom_meta,
                    "_bytes": bytes(payload_bytes),
                }
                state.objects[name] = rec
                meta_out = {k: v for k, v in rec.items() if k != "_bytes"}
            self._send_json(200, meta_out)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            o_base = f"/storage/v1/b/{state.bucket}/o/"
            if not parsed.path.startswith(o_base):
                self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                return
            obj_name = urllib.parse.unquote(parsed.path[len(o_base) :])
            with state.lock:
                if obj_name not in state.objects:
                    self._send_json(404, {"error": {"code": 404, "message": "Not Found"}})
                    return
                del state.objects[obj_name]
            self.send_response(204)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base_url = f"http://127.0.0.1:{port}"
    env = {
        "PLATODOOM_GCS_BUCKET": state.bucket,
        "PLATODOOM_GCS_PROJECT_ID": "986841091516",
        "PLATODOOM_GCS_ACCESS_TOKEN": "loopback-test-token",
    }
    gcs_store = FilmsGCSStore(
        bucket=state.bucket,
        project_id="986841091516",
        api_base=f"{base_url}/storage/v1",
        upload_api_base=f"{base_url}/upload/storage/v1",
        env=env,
    )
    vs_store = VoiceStudioGCSStore(gcs=gcs_store, env=env)
    return srv, base_url, gcs_store, vs_store


# ---------------------------------------------------------------------------
# Fake Tensor / Torch / Engine Stubs (Pure Stdlib — Zero Local GPU Required)
# ---------------------------------------------------------------------------
class _FakeTensor:
    def __init__(self, shape: Tuple[int, ...], data: Optional[List[float]] = None) -> None:
        self.shape = tuple(shape)
        self.data = list(data) if data is not None else [0.1] * (shape[-1] if shape else 1)

    def detach(self) -> "_FakeTensor":
        return self

    def cpu(self) -> "_FakeTensor":
        return self


def _make_fake_torch_module() -> types.SimpleNamespace:
    calls: Dict[str, List[Any]] = {"save": [], "load": []}

    def _save(obj: Any, path: str) -> None:
        calls["save"].append(path)
        Path(path).write_bytes(pickle.dumps(obj))

    def _load(path: str, *, map_location: str = "cpu", weights_only: bool = False) -> Any:
        calls["load"].append({"path": path, "map_location": map_location, "weights_only": weights_only})
        if not weights_only:
            raise AssertionError("load_qwen_voice_clone_prompt MUST pass weights_only=True")
        return pickle.loads(Path(path).read_bytes())

    return types.SimpleNamespace(
        float16="torch.float16",
        bfloat16="torch.bfloat16",
        save=_save,
        load=_load,
        calls=calls,
    )


class _FakeVoxCPMModel:
    def __init__(
        self,
        *,
        denoiser: Any = None,
        sample_rate: int = 48000,
        duration_sec: float = 1.5,
        skipped_lora_keys: Optional[List[str]] = None,
        fail_with_oom: bool = False,
    ) -> None:
        self.denoiser = denoiser
        self.duration_sec = duration_sec
        self.skipped_lora_keys = list(skipped_lora_keys or [])
        self.fail_with_oom = fail_with_oom
        self.generate_calls: List[Dict[str, Any]] = []
        self.load_lora_calls: List[str] = []
        self.set_lora_enabled_calls: List[bool] = []
        self.lora_enabled = False
        self.tts_model = self._TTSModel(self, sample_rate)

    class _TTSModel:
        def __init__(self, parent: "_FakeVoxCPMModel", sr: int) -> None:
            self._parent = parent
            self.sample_rate = sr
            self.last_successful_seed: Optional[int] = None
            self.build_cache_calls: List[Dict[str, Any]] = []
            self.generate_cached_calls: List[Dict[str, Any]] = []

        def build_prompt_cache(
            self,
            prompt_wav_path: Optional[str] = None,
            prompt_text: Optional[str] = None,
            reference_wav_path: Optional[str] = None,
        ) -> Dict[str, Any]:
            rec = {
                "prompt_wav_path": prompt_wav_path,
                "prompt_text": prompt_text,
                "reference_wav_path": reference_wav_path,
            }
            self.build_cache_calls.append(rec)
            return {"cached": True, **rec}

        def generate_with_prompt_cache(
            self,
            target_text: str,
            prompt_cache: Dict[str, Any],
            cfg_value: float = 2.0,
            inference_timesteps: int = 10,
            min_len: int = 2,
            max_len: int = 4096,
            retry_badcase: bool = True,
            retry_badcase_max_times: int = 3,
            retry_badcase_ratio_threshold: float = 6.0,
            seed: int = 42,
        ) -> List[float]:
            if self._parent.fail_with_oom:
                raise RuntimeError("CUDA out of memory while synthesizing")
            self.generate_cached_calls.append({"target_text": target_text, "prompt_cache": prompt_cache, "seed": seed})
            self.last_successful_seed = int(seed)
            n = int(round(self._parent.duration_sec * self.sample_rate))
            return [0.2 * math.sin(2.0 * math.pi * 440.0 * i / self.sample_rate) for i in range(n)]

    def load_lora(self, path: str) -> Tuple[List[str], List[str]]:
        self.load_lora_calls.append(path)
        if self.skipped_lora_keys:
            return ["layer.0.lora_A"], list(self.skipped_lora_keys)
        return ["layer.0.lora_A", "layer.0.lora_B"], []

    def set_lora_enabled(self, enabled: bool) -> None:
        self.lora_enabled = bool(enabled)
        self.set_lora_enabled_calls.append(bool(enabled))

    def generate(
        self,
        text: str,
        reference_wav_path: Optional[str] = None,
        prompt_wav_path: Optional[str] = None,
        prompt_text: Optional[str] = None,
        cfg_value: float = 2.0,
        inference_timesteps: int = 10,
        min_len: int = 2,
        max_len: int = 4096,
        normalize: bool = False,
        denoise: bool = False,
        retry_badcase: bool = True,
        retry_badcase_max_times: int = 3,
        retry_badcase_ratio_threshold: float = 6.0,
        seed: int = 42,
    ) -> List[float]:
        if self.fail_with_oom:
            raise RuntimeError("CUDA out of memory while synthesizing")
        self.generate_calls.append(
            {
                "text": text,
                "reference_wav_path": reference_wav_path,
                "prompt_wav_path": prompt_wav_path,
                "prompt_text": prompt_text,
                "normalize": normalize,
                "denoise": denoise,
                "seed": seed,
                "lora_enabled": self.lora_enabled,
            }
        )
        self.tts_model.last_successful_seed = int(seed)
        n = int(round(self.duration_sec * self.tts_model.sample_rate))
        return [0.2 * math.sin(2.0 * math.pi * 440.0 * i / self.tts_model.sample_rate) for i in range(n)]


@dataclasses.dataclass
class _TypedPromptItem:
    ref_code: Any
    ref_spk_embedding: Any
    x_vector_only_mode: bool
    icl_mode: bool
    ref_text: Optional[str] = None


class _FakeQwenModel:
    def __init__(self, *, model_size: str = "1b7", duration_sec: float = 3.5, sr: int = 24000) -> None:
        self.model_size = model_size
        self.duration_sec = duration_sec
        self.sr = sr
        self.design_calls: List[Dict[str, Any]] = []
        self.prompt_calls: List[Dict[str, Any]] = []
        self.clone_calls: List[Dict[str, Any]] = []

    def generate_voice_design(
        self,
        *,
        text: Any,
        language: Any,
        instruct: str,
        non_streaming_mode: bool = True,
        max_new_tokens: int = 2048,
    ) -> Tuple[List[List[float]], int]:
        self.design_calls.append(
            {
                "text": text,
                "language": language,
                "instruct": instruct,
                "non_streaming_mode": non_streaming_mode,
                "max_new_tokens": max_new_tokens,
            }
        )
        n = int(round(self.duration_sec * self.sr))
        wav = [0.22 * math.sin(2.0 * math.pi * 330.0 * i / self.sr) for i in range(n)]
        return [wav], self.sr

    def create_voice_clone_prompt(
        self,
        *,
        ref_audio: Any,
        ref_text: Optional[str],
        x_vector_only_mode: bool = False,
    ) -> List[_TypedPromptItem]:
        self.prompt_calls.append(
            {"ref_audio": ref_audio, "ref_text": ref_text, "x_vector_only_mode": x_vector_only_mode}
        )
        dim = 2048 if self.model_size == "1b7" else 1024
        return [
            _TypedPromptItem(
                ref_code=_FakeTensor((1, 16)),
                ref_spk_embedding=_FakeTensor((1, dim)),
                x_vector_only_mode=bool(x_vector_only_mode),
                icl_mode=not bool(x_vector_only_mode),
                ref_text=ref_text,
            )
        ]

    def generate_voice_clone(
        self,
        *,
        text: List[str],
        language: List[str],
        voice_clone_prompt: List[Any],
        non_streaming_mode: bool = False,
        max_new_tokens: int = 2048,
    ) -> Tuple[List[List[float]], int]:
        if not isinstance(voice_clone_prompt, list) or not voice_clone_prompt or isinstance(voice_clone_prompt[0], dict):
            raise TypeError("voice_clone_prompt must be typed List[VoiceClonePromptItem], not raw dicts")
        self.clone_calls.append(
            {
                "text": list(text),
                "language": list(language),
                "prompt_type": type(voice_clone_prompt[0]).__name__,
                "non_streaming_mode": bool(non_streaming_mode),
                "max_new_tokens": max_new_tokens,
            }
        )
        n = int(round(self.duration_sec * self.sr))
        wavs = [[0.2 * math.sin(2.0 * math.pi * 520.0 * i / self.sr) for i in range(n)] for _ in text]
        return wavs, self.sr


# ===========================================================================
# Group 1: Structural JSON, AST, Zero-Secret, Forbidden Patterns & Stamping
# ===========================================================================
class TestGroup1NotebookStructureSecretsAndStamping(unittest.TestCase):
    def test_nbformat_cells_ast_secrets_and_forbidden_patterns(self) -> None:
        self.assertTrue(NOTEBOOK_PATH.is_file(), f"Missing tracked notebook: {NOTEBOOK_PATH}")
        nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        self.assertEqual(nb["nbformat_minor"], 5)
        self.assertEqual(nb["metadata"]["accelerator"], "GPU")
        self.assertEqual(nb["metadata"]["colab"]["gpuType"], "L4")
        self.assertEqual(nb["metadata"]["colab"]["name"], "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")

        cells = nb["cells"]
        self.assertEqual([c["cell_type"] for c in cells], ["markdown", "code", "code", "code", "code", "code"])
        self.assertEqual(
            [c["id"] for c in cells],
            [
                "voice_studio_overview",
                "voice_studio_cell_1_gcs_hw",
                "voice_studio_cell_2_deps",
                "voice_studio_cell_3_weights",
                "voice_studio_cell_4_engines",
                "voice_studio_cell_5_worker",
            ],
        )

        all_code_parts: List[str] = []
        for idx, cell in enumerate(cells):
            src = "".join(cell.get("source") or [])
            if cell["cell_type"] == "code":
                self.assertEqual(cell.get("outputs"), [], f"Cell {idx} must commit zero outputs")
                self.assertIsNone(cell.get("execution_count"), f"Cell {idx} execution_count must be null")
                ast.parse(src, filename=f"voice_studio_cell_{idx}.py")
                self.assertIn('if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):', src)
                all_code_parts.append(src)

        # Zero-secret check via Part 1 films_colab guard
        films_colab._assert_notebook_has_no_hardcoded_secrets(nb, NOTEBOOK_PATH.name)

        # Forbidden-pattern scan across entire notebook
        full_text = "\n".join("".join(c.get("source") or []) for c in cells)
        forbidden_patterns = [
            (r"pip\s+install(?:\s+-q)?\s+voxcpm\b", "plain pip install voxcpm"),
            (r"load_denoiser\s*=\s*True", "load_denoiser=True"),
            (r"sft_12hz", "sft_12hz"),
            (r"(?:from_pretrained|snapshot_download)\([^)]*cache_dir\s*=", "cache_dir= in HF loader"),
            (r"flash-attn|flash_attn", "flash-attn"),
            (r"torchcodec", "torchcodec"),
            (r"wetext", "wetext"),
            (r"kaldifst", "kaldifst"),
            (r"\bngrok\b", "ngrok"),
            (r"\bcloudflared\b", "cloudflared"),
            (r"modelscope", "modelscope"),
        ]
        for pat, desc in forbidden_patterns:
            self.assertIsNone(re.search(pat, full_text, flags=re.IGNORECASE), f"Forbidden pattern '{desc}' found")

    def test_live_part1_films_colab_param_stamping_and_staging_without_disk_mutation(self) -> None:
        disk_before = NOTEBOOK_PATH.read_bytes()
        stamped, nb_name, tpath = films_colab.build_configured_voice_studio_notebook_dict(
            gcs_bucket="my-voice-bucket",
            gcs_project_id="986841091516",
            session_id="voc_sess_stamp_test_01",
            idle_timeout_min=45,
            session_soft_limit_sec=14400,
            enable_lora_training=True,
            voxcpm_optimize=False,
            repo_dir=REPO_ROOT,
        )
        self.assertEqual(nb_name, "Voice_Studio_VoxCPM2_Qwen3TTS.ipynb")
        self.assertEqual(Path(tpath).resolve(), NOTEBOOK_PATH.resolve())
        self.assertEqual(NOTEBOOK_PATH.read_bytes(), disk_before, "Stamping must NEVER mutate tracked .ipynb on disk")

        cell1_src = "".join(stamped["cells"][1]["source"])
        self.assertIn('GCS_BUCKET = "my-voice-bucket"  #@param {type:"string"}', cell1_src)
        self.assertIn('GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}', cell1_src)
        self.assertIn('SESSION_ID = "voc_sess_stamp_test_01"  #@param {type:"string"}', cell1_src)
        self.assertIn('IDLE_TIMEOUT_MIN = 45  #@param {type:"integer"}', cell1_src)
        self.assertIn('SESSION_SOFT_LIMIT_SEC = 14400  #@param {type:"integer"}', cell1_src)
        self.assertIn('ENABLE_LORA_TRAINING = True  #@param {type:"boolean"}', cell1_src)
        self.assertIn('VOXCPM_OPTIMIZE = False  #@param {type:"boolean"}', cell1_src)

        # Live staging round-trip via loopback GCS
        state = _LoopbackGCSState("platodoom-stage-test")
        srv, _url, gcs_store, _vs = _start_loopback_gcs_server(state)
        try:
            with tempfile.TemporaryDirectory() as td:
                staged_res = films_colab.stage_voice_studio_colab_notebook(
                    gcs_store,
                    session_id="voc_sess_stage_02",
                    idle_timeout_min=20,
                    session_soft_limit_sec=7200,
                    enable_lora_training=False,
                    voxcpm_optimize=True,
                    sync_to_drive=False,
                    repo_dir=REPO_ROOT,
                    env={"PLATODOOM_HOME": td},
                )
                self.assertTrue(staged_res["ok"])
                self.assertTrue(Path(staged_res["local_notebook_path"]).is_file())
                self.assertTrue(state.exists(films_colab.VOICE_STUDIO_GCS_LAUNCHER_PATH))
        finally:
            srv.shutdown()
            srv.server_close()


# ===========================================================================
# Group 2: Cell 1 Hardware Tiers, Session Fencing & `active.json` Schema
# ===========================================================================
class TestGroup2Cell1HardwareGatesAndSessionFencing(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_hardware_gates_tiers_and_fail_fast_errors(self) -> None:
        eval_hw = self.ns["evaluate_voice_studio_hardware_gates"]
        HWErr = self.ns["HardwareGateError"]

        # No CUDA or < 14.5 GiB -> INSUFFICIENT_GPU_VRAM
        with self.assertRaises(HWErr) as ctx_cpu:
            eval_hw(cuda_available=False, gpu_name="CPU", gpu_vram_gib=0.0, host_ram_gib=12.0, nvme_free_gib=80.0)
        self.assertEqual(ctx_cpu.exception.code, "INSUFFICIENT_GPU_VRAM")

        with self.assertRaises(HWErr) as ctx_low:
            eval_hw(cuda_available=True, gpu_name="TinyGPU", gpu_vram_gib=12.0, host_ram_gib=16.0, nvme_free_gib=80.0)
        self.assertEqual(ctx_low.exception.code, "INSUFFICIENT_GPU_VRAM")

        # NVMe < 25.0 GiB -> INSUFFICIENT_NVME_SPACE
        with self.assertRaises(HWErr) as ctx_disk:
            eval_hw(cuda_available=True, gpu_name="NVIDIA L4", gpu_vram_gib=22.5, host_ram_gib=50.0, nvme_free_gib=20.0)
        self.assertEqual(ctx_disk.exception.code, "INSUFFICIENT_NVME_SPACE")

        # T4 (15.0 GiB): inference-only OK, LoRA fails fast INSUFFICIENT_VRAM_FOR_LORA
        t4 = eval_hw(cuda_available=True, gpu_name="Tesla T4", gpu_vram_gib=15.0, host_ram_gib=12.7, nvme_free_gib=60.0, enable_lora_training=False)
        self.assertEqual(t4["gpu_tier"], "t4")
        self.assertEqual(t4["qwen_dtype"], "float16")
        self.assertEqual(t4["code2wav_max_batch"], 4)
        self.assertEqual(t4["max_resident_models"], 1)
        self.assertFalse(t4["allow_lora"])

        with self.assertRaises(HWErr) as ctx_t4_lora:
            eval_hw(cuda_available=True, gpu_name="Tesla T4", gpu_vram_gib=15.0, host_ram_gib=12.7, nvme_free_gib=60.0, enable_lora_training=True)
        self.assertEqual(ctx_t4_lora.exception.code, "INSUFFICIENT_VRAM_FOR_LORA")

        # L4 (22.5 GiB): bfloat16, LoRA allowed, single-residency
        l4 = eval_hw(cuda_available=True, gpu_name="NVIDIA L4", gpu_vram_gib=22.5, host_ram_gib=53.0, nvme_free_gib=100.0, enable_lora_training=True)
        self.assertEqual(l4["gpu_tier"], "l4")
        self.assertEqual(l4["qwen_dtype"], "bfloat16")
        self.assertEqual(l4["max_resident_models"], 1)
        self.assertTrue(l4["allow_lora"])

        # A100 (40.0 GiB): bfloat16, LoRA allowed, max_resident_models=2
        a100 = eval_hw(cuda_available=True, gpu_name="NVIDIA A100", gpu_vram_gib=40.0, host_ram_gib=83.0, nvme_free_gib=150.0, enable_lora_training=True)
        self.assertEqual(a100["gpu_tier"], "a100_h100")
        self.assertEqual(a100["max_resident_models"], 2)
        self.assertTrue(a100["allow_lora"])
        self.assertTrue(a100["allow_full_sft"])

    def test_claim_heartbeat_part1_store_compat_and_superseded_fence(self) -> None:
        state = _LoopbackGCSState("platodoom-hb-test")
        srv, base_url, _gcs_store, vs_store = _start_loopback_gcs_server(state)
        prev_tok = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = "loopback-test-token"
        try:
            client = self.ns["HeadlessGCSColabClient"](
                state.bucket,
                "986841091516",
                api_base=f"{base_url}/storage/v1",
                upload_api_base=f"{base_url}/upload/storage/v1",
            )
            # Record hardware gate failure schema
            fail_doc = self.ns["record_hardware_gate_failure"](
                client,
                session_id="voc_sess_bad",
                worker_token="wt_bad",
                hw_probe={"cuda_available": True, "gpu_name": "LowGPU", "gpu_vram_gib": 12.0, "host_ram_gib": 16.0, "nvme_free_gib": 50.0},
                err_code="INSUFFICIENT_GPU_VRAM",
                err_msg="Too small",
            )
            self.assertEqual(fail_doc["state"], "error")
            self.assertEqual(fail_doc["gpu_vram_gib"], 12.0)
            self.assertEqual(fail_doc["gpu_tier"], "unsupported")

            l4_info = self.ns["evaluate_voice_studio_hardware_gates"](
                cuda_available=True, gpu_name="NVIDIA L4", gpu_vram_gib=22.5, host_ram_gib=53.0, nvme_free_gib=100.0
            )
            claimed = self.ns["claim_voice_studio_session"](
                client, session_id="voc_sess_01", worker_token="wt_01", hw_info=l4_info
            )
            self.assertEqual(claimed["supersedes_session_id"], "voc_sess_bad")
            self.assertEqual(claimed["gpu_vram_gib"], 22.5)
            self.assertEqual(claimed["gpu_tier"], "l4")

            hb = self.ns["SessionHeartbeatThread"](client, session_id="voc_sess_01", worker_token="wt_01", interval_sec=10.0)
            # Invalid state (like Image Studio's "generating") MUST fail fast
            with self.assertRaises(ValueError):
                hb.set_state(flush=True, state="generating")

            self.assertTrue(hb.set_state(flush=True, state="ready", active_engine="voxcpm2"))
            st = vs_store.get_session_status(reconcile_stale_jobs=False)
            self.assertTrue(st["is_live"])
            self.assertEqual(st["effective_state"], "ready")
            self.assertEqual(st["session"]["gpu_vram_gib"], 22.5)
            self.assertEqual(st["session"]["gpu_tier"], "l4")

            # Newer worker supersedes session 01
            self.ns["claim_voice_studio_session"](
                client, session_id="voc_sess_02", worker_token="wt_02", hw_info=l4_info
            )
            self.assertFalse(hb.beat_once())
            self.assertTrue(hb.superseded_event.is_set())

            # Superseded exit MUST NOT overwrite voc_sess_02
            unassigned = []
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rcpt = self.ns["emit_voice_studio_receipt_and_unassign"](
                    client,
                    session_id="voc_sess_01",
                    worker_token="wt_01",
                    stop_reason="superseded",
                    invoke_unassign=True,
                    unassign_fn=lambda: unassigned.append(True),
                    flush_sleep_sec=0.0,
                )
            self.assertEqual(unassigned, [True])
            self.assertEqual(rcpt["stop_reason"], "superseded")
            parsed_rcpt = films_colab.parse_voice_studio_receipt_from_output(buf.getvalue())
            self.assertIsNotNone(parsed_rcpt)
            self.assertEqual(parsed_rcpt["session_id"], "voc_sess_01")
            active_now = state.read_json(VOICE_SESSION_ACTIVE_PATH)
            self.assertEqual(active_now["session_id"], "voc_sess_02")
            self.assertEqual(active_now["state"], "booting")
        finally:
            if prev_tok is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = prev_tok
            srv.shutdown()
            srv.server_close()


# ===========================================================================
# Group 3: Cell 2 Zero-Conflict Coexistence Install & Fail-Fast Gate
# ===========================================================================
class TestGroup3Cell2CoexistenceAndDependencyGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_install_command_order_and_constraints(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cpath = Path(td) / "constraints.txt"
            self.ns["write_pin_constraints_file"](cpath)
            ctext = cpath.read_text(encoding="utf-8")
            self.assertIn("transformers==4.57.3", ctext)
            self.assertIn("accelerate==1.12.0", ctext)
            self.assertIn("torch>=2.5.0,<2.16", ctext)

            cmds_no_lora = self.ns["build_voice_studio_install_commands"](
                enable_lora_training=False, constraints_path=cpath
            )
            steps = [c["step"] for c in cmds_no_lora]
            self.assertLess(steps.index("pip_qwen_tts_floor"), steps.index("pip_voxcpm_no_deps"))
            self.assertNotIn("pip_lora_deps", steps)
            vox_cmd = [c["cmd"] for c in cmds_no_lora if c["step"] == "pip_voxcpm_no_deps"][0]
            self.assertIn("--no-deps", vox_cmd)
            self.assertIn("git+https://github.com/OpenBMB/VoxCPM.git@300e4260", vox_cmd)
            for step_name in ("pip_voxcpm_minimal_deps", "pip_audio_hygiene"):
                scmd = [c["cmd"] for c in cmds_no_lora if c["step"] == step_name][0]
                self.assertIn("-c", scmd)
                self.assertIn(str(cpath), scmd)

            hyg_cmd = [c["cmd"] for c in cmds_no_lora if c["step"] == "pip_audio_hygiene"][0]
            self.assertIn("audio-separator", hyg_cmd)
            self.assertNotIn("deepfilternet", hyg_cmd)
            self.assertIn("install_deepfilter_cli", steps)
            df_cmd = [c["cmd"] for c in cmds_no_lora if c["step"] == "install_deepfilter_cli"][0]
            self.assertIn("DeepFilterNet/releases/download/v0.5.6", " ".join(df_cmd))
            self.assertIn("/usr/local/bin/deep-filter", " ".join(df_cmd))

            cmds_lora = self.ns["build_voice_studio_install_commands"](
                enable_lora_training=True, constraints_path=cpath
            )
            self.assertIn("pip_lora_deps", [c["step"] for c in cmds_lora])
            self.assertIn("git_voxcpm_checkout", [c["step"] for c in cmds_lora])

    def test_verify_environment_gate_ec01_ec02_ec03_ec15_and_warm_sentinel(self) -> None:
        verify = self.ns["verify_voice_studio_environment"]
        EnvErr = self.ns["EnvironmentGateError"]

        def _gen_with_seed(text, seed=42):
            return []

        def _gen_old_no_seed(text):
            return []

        # EC-01: torch >= 2.16 -> UNSUPPORTED_TORCH_VERSION
        with self.assertRaises(EnvErr) as c1:
            verify(
                python_version="3.11.11",
                torch_version="2.16.0+cu126",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
                cuda_available=True,
                voxcpm_generate_callable=_gen_with_seed,
                qwen_tts_import_ok=True,
                has_gcc=True,
            )
        self.assertEqual(c1.exception.code, "UNSUPPORTED_TORCH_VERSION")

        # EC-02: transformers != 4.57.3 -> TRANSFORMERS_VERSION_CONFLICT
        with self.assertRaises(EnvErr) as c2:
            verify(
                python_version="3.11.11",
                torch_version="2.6.0+cu124",
                transformers_version="5.0.0",
                accelerate_version="1.12.0",
                cuda_available=True,
                voxcpm_generate_callable=_gen_with_seed,
                qwen_tts_import_ok=True,
                has_gcc=True,
            )
        self.assertEqual(c2.exception.code, "TRANSFORMERS_VERSION_CONFLICT")

        # accelerate != 1.12.0 -> ACCELERATE_VERSION_CONFLICT
        with self.assertRaises(EnvErr) as c_acc:
            verify(
                python_version="3.11.11",
                torch_version="2.6.0+cu124",
                transformers_version="4.57.3",
                accelerate_version="1.11.0",
                cuda_available=True,
                voxcpm_generate_callable=_gen_with_seed,
                qwen_tts_import_ok=True,
                has_gcc=True,
            )
        self.assertEqual(c_acc.exception.code, "ACCELERATE_VERSION_CONFLICT")

        # EC-03: VoxCPM.generate missing seed -> OUTDATED_VOXCPM_BUILD
        with self.assertRaises(EnvErr) as c3:
            verify(
                python_version="3.11.11",
                torch_version="2.6.0+cu124",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
                cuda_available=True,
                voxcpm_generate_callable=_gen_old_no_seed,
                qwen_tts_import_ok=True,
                has_gcc=True,
            )
        self.assertEqual(c3.exception.code, "OUTDATED_VOXCPM_BUILD")

        # Colab Python 3.13 is supported (< 3.14); Python 3.14 fails fast
        rep_py313 = verify(
            python_version="3.13.7",
            torch_version="2.6.0+cu124",
            transformers_version="4.57.3",
            accelerate_version="1.12.0",
            cuda_available=True,
            voxcpm_generate_callable=_gen_with_seed,
            qwen_tts_import_ok=True,
            has_gcc=True,
        )
        self.assertTrue(rep_py313["ok"])
        self.assertEqual(rep_py313["python_version"], "3.13.7")

        with self.assertRaises(EnvErr) as c_py314:
            verify(
                python_version="3.14.0",
                torch_version="2.6.0+cu124",
                transformers_version="4.57.3",
                accelerate_version="1.12.0",
                cuda_available=True,
                voxcpm_generate_callable=_gen_with_seed,
                qwen_tts_import_ok=True,
                has_gcc=True,
            )
        self.assertEqual(c_py314.exception.code, "UNSUPPORTED_PYTHON_VERSION")

        # Real OpenBMB/VoxCPM@300e4260 wrapper: generate(self, *args, **kwargs) delegating to _generate(..., seed=None)
        class _FakeVoxCPM300e4260:
            def generate(self, *args, **kwargs):
                return self._generate(*args, **kwargs)

            def _generate(self, text, seed=None):
                return []

        rep_wrapper = verify(
            python_version="3.13.7",
            torch_version="2.6.0+cu124",
            transformers_version="4.57.3",
            accelerate_version="1.12.0",
            cuda_available=True,
            voxcpm_generate_callable=_FakeVoxCPM300e4260().generate,
            qwen_tts_import_ok=True,
            has_gcc=True,
        )
        self.assertTrue(rep_wrapper["ok"])
        self.assertTrue(rep_wrapper["voxcpm_has_seed"])

        # EC-15: missing gcc -> deterministic effective_voxcpm_optimize=False fallback
        rep_no_gcc = verify(
            python_version="3.11.11",
            torch_version="2.6.0+cu124",
            transformers_version="4.57.3",
            accelerate_version="1.12.0",
            cuda_available=True,
            voxcpm_generate_callable=_gen_with_seed,
            qwen_tts_import_ok=True,
            has_gcc=False,
            voxcpm_optimize_requested=True,
        )
        self.assertTrue(rep_no_gcc["ok"])
        self.assertFalse(rep_no_gcc["effective_voxcpm_optimize"])
        self.assertTrue(rep_no_gcc["warnings"])

        # Warm-VM sentinel skips redundant install commands
        with tempfile.TemporaryDirectory() as td:
            sentinel = Path(td) / "deps_ready.json"
            cpath = Path(td) / "constraints.txt"
            run_calls: List[Any] = []
            res1 = self.ns["ensure_voice_studio_dependencies_installed"](
                enable_lora_training=False,
                sentinel_path=sentinel,
                constraints_path=cpath,
                run_fn=lambda cmd, check=True: run_calls.append(cmd),
                verify_fn=lambda: dict(rep_no_gcc),
            )
            self.assertFalse(res1["warm_reuse"])
            self.assertGreater(len(run_calls), 0)
            count_after_cold = len(run_calls)

            res2 = self.ns["ensure_voice_studio_dependencies_installed"](
                enable_lora_training=False,
                sentinel_path=sentinel,
                constraints_path=cpath,
                run_fn=lambda cmd, check=True: run_calls.append(cmd),
                verify_fn=lambda: dict(rep_no_gcc),
            )
            self.assertTrue(res2["warm_reuse"])
            self.assertEqual(len(run_calls), count_after_cold)


# ===========================================================================
# Group 4: Cell 3 Deterministic NVMe HF Cache Staging & Zero `cache_dir=`
# ===========================================================================
class TestGroup4Cell3NVMeWeightStaging(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_hf_env_cache_staging_warm_hit_whitelist_and_no_cache_dir_kwarg(self) -> None:
        JobErr = self.ns["VoiceStudioJobError"]
        with tempfile.TemporaryDirectory() as td:
            cache_root = Path(td) / "hf_cache"
            dl_calls: List[str] = []

            def _fake_snapshot(repo_id: str) -> str:
                dl_calls.append(repo_id)
                snap = cache_root / "hub" / f"models--{repo_id.replace('/', '--')}" / "snapshots" / "rev1"
                snap.mkdir(parents=True, exist_ok=True)
                (snap / "config.json").write_text("{}", encoding="utf-8")
                (snap / "model.safetensors").write_bytes(b"weights")
                return str(snap)

            res_cold = self.ns["stage_default_voice_studio_weights"](
                cache_root=cache_root,
                snapshot_download_fn=_fake_snapshot,
            )
            self.assertEqual(os.environ.get("HF_HOME"), str(cache_root))
            self.assertEqual(os.environ.get("HF_HUB_CACHE"), str(cache_root / "hub"))
            self.assertEqual(
                dl_calls,
                ["openbmb/VoxCPM2", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"],
            )
            self.assertFalse(res_cold["staged"]["openbmb/VoxCPM2"]["warm_hit"])

            # Warm hit skips network download completely
            res_warm = self.ns["stage_default_voice_studio_weights"](
                cache_root=cache_root,
                snapshot_download_fn=_fake_snapshot,
            )
            self.assertTrue(res_warm["staged"]["openbmb/VoxCPM2"]["warm_hit"])
            self.assertTrue(res_warm["staged"]["Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"]["warm_hit"])
            self.assertEqual(len(dl_calls), 2)

            # Reject unlisted / external repos
            with self.assertRaises(JobErr) as ctx_bad:
                self.ns["ensure_hf_model_staged"](
                    "unlisted/external-repo",
                    hf_hub_cache=cache_root / "hub",
                    snapshot_download_fn=_fake_snapshot,
                )
            self.assertEqual(ctx_bad.exception.code, "FORBIDDEN_MODEL_REPO")

            # Verify Qwen3TTSAdapter.load_model passes ZERO `cache_dir=` kwarg (Issue #389)
            captured_kwargs: Dict[str, Any] = {}

            class _FakeQwenCls:
                @classmethod
                def from_pretrained(cls, model_id: str, **kwargs: Any) -> Any:
                    captured_kwargs["model_id"] = model_id
                    captured_kwargs["kwargs"] = dict(kwargs)
                    return _FakeQwenModel()

            fake_torch = _make_fake_torch_module()
            self.ns["Qwen3TTSAdapter"].load_model(
                "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
                hw_info={"qwen_dtype": "float16"},
                hf_hub_cache=cache_root / "hub",
                model_cls=_FakeQwenCls,
                torch_mod=fake_torch,
            )
            self.assertNotIn("cache_dir", captured_kwargs["kwargs"])
            self.assertEqual(captured_kwargs["kwargs"]["attn_implementation"], "sdpa")
            self.assertEqual(captured_kwargs["kwargs"]["dtype"], fake_torch.float16)


# ===========================================================================
# Group 5: Cell 4 Single-Residency, VoxCPM2, Qwen3-TTS, Real ffmpeg & LoRA
# ===========================================================================
class TestGroup5Cell4EnginesAudioHygieneAndLoRA(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_single_residency_manager_l4_eviction_and_a100_dual_residency(self) -> None:
        empty_calls: List[int] = []
        with tempfile.TemporaryDirectory() as td:
            hub = Path(td) / "hub"
            for rid in ("openbmb/VoxCPM2", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen/Qwen3-TTS-12Hz-1.7B-Base"):
                snap = hub / f"models--{rid.replace('/', '--')}" / "snapshots" / "r1"
                snap.mkdir(parents=True, exist_ok=True)
                (snap / "config.json").write_text("{}", encoding="utf-8")
                (snap / "model.safetensors").write_bytes(b"w")

            mgr_l4 = self.ns["SingleResidencyModelManager"](
                hw_info={"max_resident_models": 1, "qwen_dtype": "bfloat16"},
                env_info={"effective_voxcpm_optimize": False},
                hf_hub_cache=hub,
                voxcpm_loader=lambda **kw: self.ns["VoxCPM2Adapter"](_FakeVoxCPMModel()),
                qwen_loader=lambda **kw: self.ns["Qwen3TTSAdapter"](_FakeQwenModel(), model_id=kw["model_id"], hw_info=kw["hw_info"]),
                cuda_empty_cache_fn=lambda: empty_calls.append(1),
            )
            mgr_l4.acquire("qwen3_tts_voice_design")
            self.assertEqual(mgr_l4.loaded_keys, ["qwen3_tts_voice_design"])
            mgr_l4.acquire("voxcpm2")
            self.assertEqual(mgr_l4.loaded_keys, ["voxcpm2"])
            self.assertGreaterEqual(len(empty_calls), 1)
            self.assertTrue(any("qwen3_tts_voice_design:evict_for_voxcpm2" in e for e in mgr_l4.eviction_log))

            # A100 dual residency keeps 2 models simultaneously
            mgr_a100 = self.ns["SingleResidencyModelManager"](
                hw_info={"max_resident_models": 2, "qwen_dtype": "bfloat16"},
                env_info={"effective_voxcpm_optimize": False},
                hf_hub_cache=hub,
                voxcpm_loader=lambda **kw: self.ns["VoxCPM2Adapter"](_FakeVoxCPMModel()),
                qwen_loader=lambda **kw: self.ns["Qwen3TTSAdapter"](_FakeQwenModel(), model_id=kw["model_id"], hw_info=kw["hw_info"]),
                cuda_empty_cache_fn=lambda: empty_calls.append(1),
            )
            mgr_a100.acquire("qwen3_tts_voice_design")
            mgr_a100.acquire("voxcpm2")
            self.assertEqual(set(mgr_a100.loaded_keys), {"qwen3_tts_voice_design", "voxcpm2"})

    def test_voxcpm2_adapter_all_modes_ec04_ec05_ec06_ec11_prompt_cache_and_lora_hotswap(self) -> None:
        JobErr = self.ns["VoiceStudioJobError"]
        VoxAdapter = self.ns["VoxCPM2Adapter"]

        # EC-04: non-None denoiser rejected immediately
        with self.assertRaises(JobErr) as c_den:
            VoxAdapter(_FakeVoxCPMModel(denoiser=object()))
        self.assertEqual(c_den.exception.code, "VOXCPM_DENOISER_FORBIDDEN")

        fake_model = _FakeVoxCPMModel(denoiser=None, duration_sec=1.2)
        adapter = VoxAdapter(fake_model, effective_optimize=False)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            ref_wav = td_p / "ref.wav"
            ref_wav.write_bytes(_make_pcm16_wav_bytes(duration_sec=4.0, sample_rate=48000))

            # Mode 1: Voice Design + EC-06 parenthesis stripping
            res_vd = adapter.synthesize(
                params={
                    "synthesis_mode": "voice_design",
                    "text": "Hello hero.",
                    "control": "deep (raspy) baritone （heroic）",
                    "normalize": False,
                    "num_takes": 2,
                    "seed": 100,
                },
                out_dir=td_p / "vd",
            )
            self.assertEqual(len(res_vd), 2)
            self.assertEqual(res_vd[0]["sample_rate"], 48000)
            self.assertEqual(res_vd[0]["seed"], 100)
            self.assertEqual(res_vd[1]["seed"], 101)
            self.assertEqual(fake_model.generate_calls[0]["text"], "(deep raspy baritone heroic)Hello hero.")

            # EC-06: normalize=True with control fails fast
            with self.assertRaises(JobErr) as c_norm:
                adapter.synthesize(
                    params={"synthesis_mode": "voice_design", "text": "Hi.", "control": "warm voice", "normalize": True},
                    out_dir=td_p / "bad_norm",
                )
            self.assertEqual(c_norm.exception.code, "VOXCPM_NORMALIZE_UNSAFE")

            # EC-05: control + prompt_wav_path/prompt_text fails fast
            with self.assertRaises(JobErr) as c_ec05:
                adapter.synthesize(
                    params={
                        "synthesis_mode": "ultimate_clone",
                        "text": "Hi.",
                        "control": "angry",
                        "prompt_text": "Exact ref transcript.",
                    },
                    local_ref_wav=str(ref_wav),
                    local_prompt_wav=str(ref_wav),
                    out_dir=td_p / "bad_ec05",
                )
            self.assertEqual(c_ec05.exception.code, "INVALID_VOXCPM_MODE_CONFLICT")

            # Mode 2: Controllable Cloning
            res_cc = adapter.synthesize(
                params={
                    "synthesis_mode": "controllable_clone",
                    "text": "Move quickly!",
                    "control": "whispering urgently",
                    "normalize": False,
                    "num_takes": 1,
                    "seed": 55,
                },
                local_ref_wav=str(ref_wav),
                out_dir=td_p / "cc",
            )
            self.assertEqual(len(res_cc), 1)
            self.assertEqual(fake_model.generate_calls[-1]["text"], "(whispering urgently)Move quickly!")
            self.assertEqual(fake_model.generate_calls[-1]["reference_wav_path"], str(ref_wav))

            # Mode 3: Ultimate Cloning with multi-chunk -> exercises build_prompt_cache ONCE + generate_with_prompt_cache!
            res_uc = adapter.synthesize(
                params={
                    "synthesis_mode": "ultimate_clone",
                    "text": "Line one. Line two. Line three. Line four.",
                    "chunks": ["Line one. Line two. Line three.", "Line four."],
                    "prompt_text": "Exact reference transcript here.",
                    "normalize": False,
                    "num_takes": 1,
                    "seed": 77,
                },
                local_ref_wav=str(ref_wav),
                local_prompt_wav=str(ref_wav),
                out_dir=td_p / "uc",
            )
            self.assertEqual(len(res_uc), 1)
            self.assertTrue(res_uc[0]["used_prompt_cache"])
            self.assertEqual(len(fake_model.tts_model.build_cache_calls), 1)
            self.assertEqual(len(fake_model.tts_model.generate_cached_calls), 2)

            # EC-11: LoRA hot-swap happy path + zero-reload revert to base
            lora_dir = td_p / "lora_ok"
            lora_dir.mkdir()
            adapter.load_and_verify_lora(lora_dir, lora_key="voice_hero")
            self.assertTrue(fake_model.lora_enabled)
            adapter.disable_lora()
            self.assertFalse(fake_model.lora_enabled)

            # EC-11: non-empty skipped keys -> LORA_WEIGHT_MISMATCH
            bad_adapter = VoxAdapter(_FakeVoxCPMModel(skipped_lora_keys=["bad.layer.lora_A"]))
            with self.assertRaises(JobErr) as c_lora:
                bad_adapter.load_and_verify_lora(lora_dir, lora_key="voice_bad")
            self.assertEqual(c_lora.exception.code, "LORA_WEIGHT_MISMATCH")

    def test_qwen3_tts_adapter_voice_design_base_ec07_ec08_ec09_ec13_and_t4_batch(self) -> None:
        JobErr = self.ns["VoiceStudioJobError"]
        QwenAdapter = self.ns["Qwen3TTSAdapter"]
        fake_torch = _make_fake_torch_module()

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            # VoiceDesign happy path + EC-13 errors
            vd_model = _FakeQwenModel(model_size="1b7", duration_sec=3.2)
            vd_adapter = QwenAdapter(vd_model, model_id="Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", hw_info={"qwen_dtype": "bfloat16"})
            takes = vd_adapter.synthesize_voice_design(
                params={
                    "texts": ["Stand back, mortal!"],
                    "languages": ["English"],
                    "instruct": "Male, 45 years old, deep gravelly baritone, confident without laughing.",
                    "audition_count": 2,
                    "max_new_tokens": 2048,
                },
                out_dir=td_p / "qwen_vd",
            )
            self.assertEqual(len(takes), 2)
            self.assertEqual(takes[0]["sample_rate"], 24000)

            # EC-13: > 500 char instruct
            with self.assertRaises(JobErr) as c_len:
                vd_adapter.synthesize_voice_design(
                    params={"text": "Hi.", "language": "English", "instruct": "A" * 501},
                    out_dir=td_p / "bad_len",
                )
            self.assertEqual(c_len.exception.code, "INVALID_VOICE_DESIGN_INSTRUCT")

            # EC-13: celebrity imitation
            with self.assertRaises(JobErr) as c_celeb:
                vd_adapter.synthesize_voice_design(
                    params={"text": "Hi.", "language": "English", "instruct": "Sound like Morgan Freeman narrating."},
                    out_dir=td_p / "bad_celeb",
                )
            self.assertEqual(c_celeb.exception.code, "INVALID_VOICE_DESIGN_INSTRUCT")

            # EC-13: invalid language
            with self.assertRaises(JobErr) as c_lang:
                vd_adapter.synthesize_voice_design(
                    params={"text": "Hi.", "language": "Klingon", "instruct": "Deep calm voice."},
                    out_dir=td_p / "bad_lang",
                )
            self.assertEqual(c_lang.exception.code, "INVALID_QWEN_LANGUAGE")

            # EC-08: Stereo (2, N) & (N, 2) tuple downmix to 1-D mono + raw base64 prefixing
            mono_cf, sr1 = self.ns["normalize_qwen_ref_audio_input"](([[0.2] * 100, [0.6] * 100], 24000))
            self.assertEqual(sr1, 24000)
            self.assertEqual(len(mono_cf), 100)
            self.assertAlmostEqual(mono_cf[0], 0.4, places=5)

            mono_cl, sr2 = self.ns["normalize_qwen_ref_audio_input"](([[0.2, 0.6]] * 80, 24000))
            self.assertEqual(sr2, 24000)
            self.assertEqual(len(mono_cl), 80)
            self.assertAlmostEqual(mono_cl[0], 0.4, places=5)

            raw_b64 = base64.b64encode(b"RIFFtestwavpayload").decode("ascii")
            prefixed = self.ns["normalize_qwen_ref_audio_input"](raw_b64)
            self.assertTrue(prefixed.startswith("data:audio/wav;base64,"))

            # Base cloning + EC-07 + EC-09 + T4 batch cap
            base_model = _FakeQwenModel(model_size="1b7", duration_sec=2.0)
            base_adapter = QwenAdapter(
                base_model,
                model_id="Qwen/Qwen3-TTS-12Hz-1.7B-Base",
                hw_info={"gpu_tier": "l4", "code2wav_max_batch": 8},
            )
            # EC-07: instruct forbidden on Base
            with self.assertRaises(JobErr) as c_ec07:
                base_adapter.synthesize_base_clone(
                    params={"text": "Hi.", "language": "English", "instruct": "whispering", "ref_text": "Ref."},
                    hw_info={"gpu_tier": "l4", "code2wav_max_batch": 8},
                    local_ref_wav=str(td_p / "qwen_vd" / "take_00.wav"),
                    out_dir=td_p / "bad_ec07",
                    torch_mod=fake_torch,
                )
            self.assertEqual(c_ec07.exception.code, "QWEN_BASE_INSTRUCT_UNSUPPORTED")

            # T4 batch_size > 4 rejected
            with self.assertRaises(JobErr) as c_t4b:
                base_adapter.synthesize_base_clone(
                    params={"text": "Hi.", "language": "English", "ref_text": "Ref.", "batch_size": 6},
                    hw_info={"gpu_tier": "t4", "code2wav_max_batch": 4},
                    local_ref_wav=str(td_p / "qwen_vd" / "take_00.wav"),
                    out_dir=td_p / "bad_t4b",
                    torch_mod=fake_torch,
                )
            self.assertEqual(c_t4b.exception.code, "QWEN_BATCH_SIZE_EXCEEDED")

            # Happy path: creates & saves .pt prompt, then reloads typed List[_TypedPromptItem]
            res_base = base_adapter.synthesize_base_clone(
                params={"text": "Clone line one.", "language": "English", "ref_text": "Stand back, mortal!"},
                hw_info={"gpu_tier": "l4", "code2wav_max_batch": 8},
                local_ref_wav=str(td_p / "qwen_vd" / "take_00.wav"),
                out_dir=td_p / "qwen_base_1",
                torch_mod=fake_torch,
            )
            pt_path = res_base["prompt_pt_path"]
            self.assertIsNotNone(pt_path)
            self.assertTrue(Path(pt_path).is_file())
            # FS-043 BUG-02: Qwen3-TTS Base clone MUST explicitly pass non_streaming_mode=True
            self.assertTrue(base_model.clone_calls[-1]["non_streaming_mode"])

            # Reloading into matching 1b7 works and passes typed items (not raw dicts!)
            reloaded = self.ns["load_qwen_voice_clone_prompt"](
                pt_path, expected_model_size="1b7", item_cls=_TypedPromptItem, torch_mod=fake_torch
            )
            self.assertEqual(len(reloaded), 1)
            self.assertIsInstance(reloaded[0], _TypedPromptItem)

            # EC-09: Reloading 1b7 .pt into 0b6 fails fast with QWEN_PROMPT_MODEL_MISMATCH
            with self.assertRaises(JobErr) as c_ec09:
                self.ns["load_qwen_voice_clone_prompt"](
                    pt_path, expected_model_size="0b6", item_cls=_TypedPromptItem, torch_mod=fake_torch
                )
            self.assertEqual(c_ec09.exception.code, "QWEN_PROMPT_MODEL_MISMATCH")

    def test_real_local_ffmpeg_audio_hygiene_highpass_loudnorm_and_silence_trimming(self) -> None:
        self.assertIsNotNone(shutil.which("ffmpeg"), "Real local ffmpeg binary is required for FS-041 Part 2 verification")
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            raw_noisy = td_p / "raw_rumble_noisy.wav"
            raw_bytes = _make_pcm16_wav_bytes(
                duration_sec=2.5,
                sample_rate=48000,
                freq_hz=440.0,
                amplitude=0.18,
                lead_silence_sec=1.2,
                tail_silence_sec=1.5,
                rumble_hz=40.0,
                rumble_amp=0.22,
            )
            raw_noisy.write_bytes(raw_bytes)
            raw_before = raw_noisy.read_bytes()

            # Measure raw 40 Hz / 440 Hz ratio during speech segment
            raw_s, raw_sr = _read_wav_float_samples(raw_noisy)
            mid_raw = raw_s[int(1.4 * raw_sr) : int(3.0 * raw_sr)]
            raw_ratio_40_to_440 = _goertzel_magnitude(mid_raw, raw_sr, 40.0) / max(
                1e-9, _goertzel_magnitude(mid_raw, raw_sr, 440.0)
            )

            out_48k = td_p / "cleaned_48k.wav"
            evicted = []
            dummy_mgr = types.SimpleNamespace(
                max_resident_models=1,
                unload_all=lambda reason="": evicted.append(reason),
                flush_cuda_memory=lambda unload_models=False: None,
            )
            metrics_48 = self.ns["clean_uploaded_voice_recording"](
                raw_noisy,
                out_48k,
                params={
                    "target_sample_rate": 48000,
                    "target_lufs": -17.0,
                    "true_peak_dbfs": -1.5,
                    "highpass_hz": 80,
                    "lead_in_ms": 200,
                    "max_trailing_silence_sec": 0.35,
                },
                work_dir=td_p / "work",
                model_manager=dummy_mgr,
                separator_fn=lambda inp, wd: inp,
                denoise_fn=lambda inp, wd: inp,
            )
            self.assertEqual(evicted, ["audio_hygiene"])
            self.assertEqual(raw_noisy.read_bytes(), raw_before, "Audio hygiene must NEVER mutate raw upload")
            self.assertEqual(metrics_48["sample_rate"], 48000)
            self.assertEqual(metrics_48["channels"], 1)
            self.assertTrue(metrics_48["cleanup_applied"])
            self.assertGreaterEqual(metrics_48["measured_lufs"], -19.5)
            self.assertLessEqual(metrics_48["measured_lufs"], -14.5)
            self.assertLessEqual(metrics_48["measured_true_peak_dbfs"], -1.2)
            self.assertGreaterEqual(metrics_48["measured_lead_in_ms"], 150.0)
            self.assertLessEqual(metrics_48["measured_lead_in_ms"], 250.0)
            self.assertLess(metrics_48["measured_trailing_silence_sec"], 0.50)

            # Verify 40 Hz rumble was attenuated strongly by 80 Hz highpass
            clean_s, clean_sr = _read_wav_float_samples(out_48k)
            mid_clean = clean_s[int(0.4 * clean_sr) : int(2.0 * clean_sr)]
            clean_ratio_40_to_440 = _goertzel_magnitude(mid_clean, clean_sr, 40.0) / max(
                1e-9, _goertzel_magnitude(mid_clean, clean_sr, 440.0)
            )
            self.assertLess(clean_ratio_40_to_440, raw_ratio_40_to_440 * 0.20)

            # Also verify 16 kHz LoRA export + short 20 ms lead-in padding into [150, 250] ms
            short_raw = td_p / "short_lead.wav"
            short_raw.write_bytes(
                _make_pcm16_wav_bytes(
                    duration_sec=1.5, sample_rate=48000, lead_silence_sec=0.02, tail_silence_sec=1.1
                )
            )
            out_16k = td_p / "cleaned_16k.wav"
            metrics_16 = self.ns["master_and_trim_audio_ffmpeg"](
                short_raw, out_16k, target_sample_rate=16000, lead_in_ms=200, max_trailing_silence_sec=0.35
            )
            self.assertEqual(metrics_16["sample_rate"], 16000)
            self.assertEqual(metrics_16["channels"], 1)
            self.assertGreaterEqual(metrics_16["measured_lead_in_ms"], 150.0)
            self.assertLessEqual(metrics_16["measured_lead_in_ms"], 250.0)
            self.assertLess(metrics_16["measured_trailing_silence_sec"], 0.50)

    def test_voxcpm2_lora_trainer_gates_yaml_16k_prep_and_hotswap_verification(self) -> None:
        JobErr = self.ns["VoiceStudioJobError"]
        run_lora = self.ns["run_voxcpm2_lora_training"]

        # Qwen SFT unconditionally prohibited
        with self.assertRaises(JobErr) as c_sft:
            run_lora(
                gcs=None,
                job={"job_id": "j_sft", "job_type": "voice_lora_train", "engine": "qwen3_tts", "params": {}},
                hw_info={"allow_lora": True, "gpu_vram_gib": 24.0},
                model_manager=None,
                work_dir=tempfile.gettempdir(),
            )
        self.assertEqual(c_sft.exception.code, "QWEN_SFT_PROHIBITED")

        # T4 < 21 GiB rejected
        with self.assertRaises(JobErr) as c_vram:
            run_lora(
                gcs=None,
                job={"job_id": "j_t4", "job_type": "voice_lora_train", "engine": "voxcpm2", "params": {}},
                hw_info={"allow_lora": False, "gpu_vram_gib": 15.0},
                model_manager=None,
                work_dir=tempfile.gettempdir(),
            )
        self.assertEqual(c_vram.exception.code, "INSUFFICIENT_VRAM_FOR_LORA")

        # sample_rate != 16000 rejected
        with self.assertRaises(JobErr) as c_sr:
            run_lora(
                gcs=None,
                job={
                    "job_id": "j_sr",
                    "job_type": "voice_lora_train",
                    "engine": "voxcpm2",
                    "params": {"dataset": {"total_duration_sec": 120.0}, "config": {"sample_rate": 48000, "out_sample_rate": 48000}},
                },
                hw_info={"allow_lora": True, "gpu_vram_gib": 22.5},
                model_manager=None,
                work_dir=tempfile.gettempdir(),
            )
        self.assertEqual(c_sr.exception.code, "INVALID_LORA_SAMPLE_RATE")

        # < 60s total audio rejected
        with self.assertRaises(JobErr) as c_dur:
            run_lora(
                gcs=None,
                job={
                    "job_id": "j_dur",
                    "job_type": "voice_lora_train",
                    "engine": "voxcpm2",
                    "params": {"dataset": {"total_duration_sec": 45.0}, "config": {"sample_rate": 16000, "out_sample_rate": 48000}},
                },
                hw_info={"allow_lora": True, "gpu_vram_gib": 22.5},
                model_manager=None,
                work_dir=tempfile.gettempdir(),
            )
        self.assertEqual(c_dur.exception.code, "INSUFFICIENT_LORA_AUDIO")

        # Full end-to-end local 16k dataset prep + YAML lock + unload_all + hot-swap verify
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            clip_paths = []
            for idx in range(4):
                cp = td_p / f"clip_{idx}.wav"
                cp.write_bytes(_make_pcm16_wav_bytes(duration_sec=1.5, sample_rate=48000, lead_silence_sec=0.3, tail_silence_sec=0.8))
                clip_paths.append(str(cp))

            train_rows = [
                {"audio": clip_paths[0], "text": "Sentence one.", "duration": 20.0, "ref_audio": clip_paths[1], "ref_duration": 20.0},
                {"audio": clip_paths[1], "text": "Sentence two.", "duration": 20.0},
            ]
            val_rows = [
                {"audio": clip_paths[2], "text": "Validation one.", "duration": 15.0},
                {"audio": clip_paths[3], "text": "Validation two.", "duration": 15.0},
            ]

            fake_vox = _FakeVoxCPMModel(duration_sec=3.2)
            vox_adapter = self.ns["VoxCPM2Adapter"](fake_vox)
            unloaded_reasons: List[str] = []
            mgr = types.SimpleNamespace(
                unload_all=lambda reason="": unloaded_reasons.append(reason),
                acquire=lambda key: vox_adapter,
            )
            yaml_seen: Dict[str, Any] = {}

            def _fake_runner(*, train_script, yaml_path, save_dir, config, check_cancel_fn, progress_cb):
                yaml_seen["text"] = Path(yaml_path).read_text(encoding="utf-8")
                yaml_seen["config"] = dict(config)
                best_dir = Path(save_dir) / "best"
                best_dir.mkdir(parents=True, exist_ok=True)
                (best_dir / "lora_weights.safetensors").write_bytes(b"SAFETENSORS_LORA")
                (best_dir / "lora_config.json").write_text(json.dumps({"r": 32, "alpha": 32}), encoding="utf-8")
                return {"best_val_loss": 0.21, "steps_completed": 200}

            res = run_lora(
                gcs=None,
                job={
                    "job_id": "voc_lora_test",
                    "job_type": "voice_lora_train",
                    "engine": "voxcpm2",
                    "voice_id": "hero_voice",
                    "params": {
                        "dataset": {"train_rows": train_rows, "val_rows": val_rows, "total_duration_sec": 70.0},
                        "config": {"sample_rate": 16000, "out_sample_rate": 48000, "batch_size": 2, "grad_accum_steps": 8, "max_steps": 200},
                        "target_voice_id": "hero_voice",
                    },
                },
                hw_info={"allow_lora": True, "gpu_vram_gib": 22.5},
                model_manager=mgr,
                work_dir=td_p / "lora_work",
                ensure_lora_runtime_fn=lambda: td_p / "train_voxcpm_finetune.py",
                train_runner_fn=_fake_runner,
            )
            self.assertEqual(unloaded_reasons, ["voxcpm2_lora_train"])
            self.assertIn("sample_rate: 16000", yaml_seen["text"])
            self.assertIn("out_sample_rate: 48000", yaml_seen["text"])
            self.assertTrue(res["hot_swap_verified"])
            self.assertEqual(res["skipped_count"], 0)
            self.assertFalse(fake_vox.lora_enabled, "Base weights must be restored via set_lora_enabled(False)")
            self.assertTrue(Path(res["preview_wav"]).is_file())


# ===========================================================================
# Group 6: Cell 5 Real Loopback HTTP GCS Worker E2E Paired with VoiceStudioGCSStore
# ===========================================================================
class TestGroup6Cell5LoopbackGCSWorkerE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.nb, cls.ns = _load_notebook_namespace()

    def test_full_end_to_end_lifecycle_with_real_part1_voice_studio_store(self) -> None:
        state = _LoopbackGCSState("platodoom-e2e-p2")
        srv, base_url, _gcs_store, vs_store = _start_loopback_gcs_server(state)
        prev_tok = os.environ.get("PLATODOOM_GCS_ACCESS_TOKEN")
        os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = "loopback-test-token"
        try:
            client = self.ns["HeadlessGCSColabClient"](
                state.bucket,
                "986841091516",
                api_base=f"{base_url}/storage/v1",
                upload_api_base=f"{base_url}/upload/storage/v1",
            )
            hw_info = self.ns["evaluate_voice_studio_hardware_gates"](
                cuda_available=True, gpu_name="NVIDIA L4", gpu_vram_gib=22.5, host_ram_gib=53.0, nvme_free_gib=120.0
            )
            self.ns["claim_voice_studio_session"](
                client, session_id="voc_sess_e2e", worker_token="wt_e2e", hw_info=hw_info
            )
            hb = self.ns["SessionHeartbeatThread"](client, session_id="voc_sess_e2e", worker_token="wt_e2e", interval_sec=10.0)

            fake_torch = _make_fake_torch_module()
            fake_vox = _FakeVoxCPMModel(duration_sec=3.2)
            fake_qwen_vd = _FakeQwenModel(model_size="1b7", duration_sec=4.0)
            fake_qwen_base = _FakeQwenModel(model_size="1b7", duration_sec=2.0)

            with tempfile.TemporaryDirectory() as td:
                td_p = Path(td)
                hub = td_p / "hub"
                for rid in ("openbmb/VoxCPM2", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen/Qwen3-TTS-12Hz-1.7B-Base"):
                    snap = hub / f"models--{rid.replace('/', '--')}" / "snapshots" / "r1"
                    snap.mkdir(parents=True, exist_ok=True)
                    (snap / "config.json").write_text("{}", encoding="utf-8")
                    (snap / "model.safetensors").write_bytes(b"w")

                vox_adapter = self.ns["VoxCPM2Adapter"](fake_vox)
                qwen_vd_adapter = self.ns["Qwen3TTSAdapter"](
                    fake_qwen_vd, model_id="Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", hw_info=hw_info
                )
                qwen_base_adapter = self.ns["Qwen3TTSAdapter"](
                    fake_qwen_base, model_id="Qwen/Qwen3-TTS-12Hz-1.7B-Base", hw_info=hw_info
                )
                # Bind fake_torch into Qwen Base synthesize for stdlib local execution
                orig_base_synth = qwen_base_adapter.synthesize_base_clone
                qwen_base_adapter.synthesize_base_clone = lambda **kw: orig_base_synth(
                    **kw, item_cls=_TypedPromptItem, torch_mod=fake_torch
                )

                oom_flushes: List[bool] = []

                def _qwen_loader(**kw):
                    return qwen_vd_adapter if "VoiceDesign" in kw["model_id"] else qwen_base_adapter

                mgr = self.ns["SingleResidencyModelManager"](
                    hw_info=hw_info,
                    env_info={"effective_voxcpm_optimize": False},
                    hf_hub_cache=hub,
                    heartbeat=hb,
                    voxcpm_loader=lambda **kw: vox_adapter,
                    qwen_loader=_qwen_loader,
                    cuda_empty_cache_fn=lambda: oom_flushes.append(True),
                )

                # 1. Create Qwen3 VoiceDesign job via real VoiceStudioGCSStore -> run worker -> lock voice!
                j_vd = vs_store.create_job(
                    {
                        "job_type": "voice_design",
                        "engine": "qwen3_tts",
                        "text": "Stand back, mortal—this blade never misses!",
                        "language": "English",
                        "instruct": "Male, 45 years old, deep gravelly baritone, confident without laughing.",
                        "audition_count": 2,
                    }
                )["job"]
                unassign_hits: List[bool] = []
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rcpt1 = self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_sess_e2e",
                        worker_token="wt_e2e",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        heartbeat=hb,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "work",
                        cache_dir=td_p / "cache",
                        invoke_unassign=True,
                        unassign_fn=lambda: unassign_hits.append(True),
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                self.assertEqual(rcpt1["jobs_completed"], 1)
                self.assertEqual(unassign_hits, [True])
                parsed = films_colab.parse_voice_studio_receipt_from_output(buf.getvalue())
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed["jobs_completed"], 1)

                vd_done = vs_store.get_job(j_vd["job_id"])["job"]
                self.assertEqual(vd_done["status"], "completed")
                self.assertEqual(len(vd_done["outputs"]), 2)
                self.assertFalse(state.exists(f"{VOICE_INBOX_PREFIX}{j_vd['job_id']}.json"))

                # Promote winning VoiceDesign take into refs/voices/sir_aldric/ via real Part 1 lock_voice_from_job()
                locked = vs_store.lock_voice_from_job(
                    j_vd["job_id"],
                    voice_id="sir_aldric",
                    display_name="Sir Aldric",
                    output_index=0,
                )
                self.assertTrue(locked["ok"])
                self.assertEqual(locked["voice_meta"]["origin"], "designed_qwen3")

                # Re-claim fresh active session for next batch of E2E jobs
                self.ns["claim_voice_studio_session"](
                    client, session_id="voc_sess_e2e_2", worker_token="wt_e2e_2", hw_info=hw_info
                )
                hb2 = self.ns["SessionHeartbeatThread"](
                    client, session_id="voc_sess_e2e_2", worker_token="wt_e2e_2", interval_sec=10.0
                )
                mgr.heartbeat = hb2

                # 2. VoxCPM2 Ultimate Clone using locked voice_id
                j_vox = vs_store.create_job(
                    {
                        "job_type": "voice_synthesize",
                        "engine": "voxcpm2",
                        "synthesis_mode": "ultimate_clone",
                        "voice_id": "sir_aldric",
                        "text": "Hold the line at the northern gate.",
                        "target_clip_duration_sec": 5.0,
                    }
                )["job"]

                # 3. Qwen3-TTS Base Clone using locked voice_id (persists qwen_prompt_1b7.pt!)
                j_qbase = vs_store.create_job(
                    {
                        "job_type": "voice_synthesize",
                        "engine": "qwen3_tts",
                        "synthesis_mode": "voice_clone",
                        "voice_id": "sir_aldric",
                        "text": "Charge forward now!",
                        "language": "English",
                    }
                )["job"]

                # 4. Raw upload + real local ffmpeg voice_cleanup
                raw_up = vs_store.upload_raw_voice_audio(
                    _make_pcm16_wav_bytes(duration_sec=4.0, sample_rate=48000, lead_silence_sec=0.8, tail_silence_sec=0.9),
                    "own_voice.wav",
                    purpose="clone_ref",
                )
                j_clean = vs_store.create_job(
                    {
                        "job_type": "voice_cleanup",
                        "source_gcs_path": raw_up["gcs_object_path"],
                        "target_sample_rate": 48000,
                    }
                )["job"]

                # 5. Pre-claim cancelled job
                j_cancel = vs_store.create_job(
                    {
                        "job_type": "voice_design",
                        "engine": "voxcpm2",
                        "text": "Never synthesize this.",
                        "control": "calm baritone",
                    }
                )["job"]
                vs_store.cancel_job(j_cancel["job_id"])

                # 6. LoRA training job updating refs/voices/sir_aldric/voice_meta.json
                lora_clips = []
                for idx in range(4):
                    up = vs_store.upload_raw_voice_audio(
                        _make_pcm16_wav_bytes(duration_sec=3.5, sample_rate=48000, lead_silence_sec=0.2, tail_silence_sec=0.3),
                        f"lora_{idx}.wav",
                        purpose="lora_clip",
                    )
                    lora_clips.append(up["gcs_object_path"])
                j_lora = vs_store.create_job(
                    {
                        "job_type": "voice_lora_train",
                        "voice_id": "sir_aldric",
                        "train_rows": [
                            {"audio": lora_clips[0], "text": "Clip one.", "duration": 20.0, "ref_audio": lora_clips[1], "ref_duration": 20.0},
                            {"audio": lora_clips[1], "text": "Clip two.", "duration": 20.0},
                        ],
                        "val_rows": [
                            {"audio": lora_clips[2], "text": "Val one.", "duration": 15.0},
                            {"audio": lora_clips[3], "text": "Val two.", "duration": 15.0},
                        ],
                    }
                )["job"]

                def _fake_lora_fn(**kw):
                    wdir = Path(kw["work_dir"])
                    ckpt = wdir / "best"
                    ckpt.mkdir(parents=True, exist_ok=True)
                    lw = ckpt / "lora_weights.safetensors"
                    lc = ckpt / "lora_config.json"
                    pv = ckpt / "lora_preview.wav"
                    lw.write_bytes(b"LORA_WEIGHTS")
                    lc.write_text(json.dumps({"r": 32, "alpha": 32}), encoding="utf-8")
                    pv.write_bytes(_make_pcm16_wav_bytes(duration_sec=3.5, sample_rate=48000))
                    return {
                        "best_ckpt_dir": ckpt,
                        "lora_weights_local": lw,
                        "lora_config_local": lc,
                        "preview_wav": pv,
                        "preview_meta": {"ref_text": "Preview line.", "language": "English"},
                        "hot_swap_verified": True,
                        "best_val_loss": 0.19,
                        "steps_completed": 200,
                        "target_voice_id": "sir_aldric",
                    }

                def _fast_clean(inp, outp, *, params, work_dir, model_manager=None, ffmpeg_bin="ffmpeg"):
                    return self.ns["clean_uploaded_voice_recording"](
                        inp,
                        outp,
                        params=params,
                        work_dir=work_dir,
                        model_manager=model_manager,
                        separator_fn=lambda p, wd: p,
                        denoise_fn=lambda p, wd: p,
                        ffmpeg_bin=ffmpeg_bin,
                    )

                with contextlib.redirect_stdout(io.StringIO()):
                    rcpt2 = self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_sess_e2e_2",
                        worker_token="wt_e2e_2",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        heartbeat=hb2,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "work2",
                        cache_dir=td_p / "cache2",
                        invoke_unassign=False,
                        cleanup_fn=_fast_clean,
                        lora_train_fn=_fake_lora_fn,
                        max_iterations=8,
                        flush_sleep_sec=0.0,
                    )
                self.assertEqual(rcpt2["jobs_completed"], 4)
                self.assertEqual(vs_store.get_job(j_vox["job_id"])["job"]["status"], "completed")
                qbase_done = vs_store.get_job(j_qbase["job_id"])["job"]
                self.assertEqual(qbase_done["status"], "completed")
                self.assertTrue(qbase_done["outputs"][0]["qwen_prompt_gcs_path"].endswith("qwen_prompt_1b7.pt"))
                self.assertTrue(state.exists(qbase_done["outputs"][0]["qwen_prompt_gcs_path"]))

                clean_done = vs_store.get_job(j_clean["job_id"])["job"]
                self.assertEqual(clean_done["status"], "completed")
                self.assertTrue(clean_done["outputs"][0]["cleanup_applied"])
                self.assertLess(clean_done["outputs"][0]["audio_metrics"]["measured_trailing_silence_sec"], 0.50)

                lora_done = vs_store.get_job(j_lora["job_id"])["job"]
                self.assertEqual(lora_done["status"], "completed")
                self.assertTrue(state.exists("refs/voices/sir_aldric/lora/lora_weights.safetensors"))
                self.assertTrue(state.exists("refs/voices/sir_aldric/lora/lora_config.json"))
                vmeta = state.read_json("refs/voices/sir_aldric/voice_meta.json")
                self.assertTrue(vmeta["has_lora"])
                self.assertEqual(vmeta["lora_gcs_prefix"], "refs/voices/sir_aldric/lora/")

                # 7. EC-14 Clip Duration Overflow (4.90s > 4.85s ceiling for 5.0s clip) + CUDA OOM Recovery + Remote Shutdown
                self.ns["claim_voice_studio_session"](
                    client, session_id="voc_sess_e2e_3", worker_token="wt_e2e_3", hw_info=hw_info
                )
                hb3 = self.ns["SessionHeartbeatThread"](
                    client, session_id="voc_sess_e2e_3", worker_token="wt_e2e_3", interval_sec=10.0
                )
                mgr.heartbeat = hb3

                # 7a. FS-043 EC-04: Standalone clip-duration overflow (4.90s > 4.85s for 5.0s tier)
                # MUST complete non-destructively, persist WAV to GCS, and attach clip_fit warning metadata.
                fake_vox.duration_sec = 4.90
                j_over = vs_store.create_job(
                    {
                        "job_type": "voice_synthesize",
                        "engine": "voxcpm2",
                        "synthesis_mode": "ultimate_clone",
                        "voice_id": "sir_aldric",
                        "text": "Too long for a five second clip.",
                        "target_clip_duration_sec": 5.0,
                    }
                )["job"]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_sess_e2e_3",
                        worker_token="wt_e2e_3",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        heartbeat=hb3,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "work3",
                        cache_dir=td_p / "cache3",
                        invoke_unassign=False,
                        max_iterations=2,
                        flush_sleep_sec=0.0,
                    )
                over_doc = vs_store.get_job(j_over["job_id"])["job"]
                self.assertEqual(over_doc["status"], "completed")
                self.assertEqual(len(over_doc["outputs"]), 1)
                self.assertTrue(state.exists(over_doc["outputs"][0]["gcs_object_path"]))
                clip_fit = over_doc["outputs"][0]["clip_fit"]
                self.assertTrue(clip_fit["gated"])
                self.assertFalse(clip_fit["fits"])
                self.assertEqual(clip_fit["warning_code"], "DIALOGUE_EXCEEDS_TARGET_WINDOW")
                self.assertEqual(clip_fit["recommended_clip_duration_sec"], 10.0)
                self.assertEqual(clip_fit["recommended_num_frames"], 243)
                self.assertTrue(any("DIALOGUE_EXCEEDS_TARGET_WINDOW" in w for w in (over_doc.get("warnings") or [])))

                # 7b. Single-job CUDA OOM recovery -> returns to ready -> immediately following job succeeds!
                self.ns["claim_voice_studio_session"](
                    client, session_id="voc_sess_e2e_4", worker_token="wt_e2e_4", hw_info=hw_info
                )
                hb4 = self.ns["SessionHeartbeatThread"](
                    client, session_id="voc_sess_e2e_4", worker_token="wt_e2e_4", interval_sec=10.0
                )
                mgr.heartbeat = hb4

                call_counter = {"n": 0}
                orig_gen = fake_vox.generate

                def _oom_first_then_ok(*args: Any, **kwargs: Any) -> List[float]:
                    call_counter["n"] += 1
                    if call_counter["n"] == 1:
                        raise RuntimeError("CUDA out of memory. Tried to allocate 4.00 GiB")
                    fake_vox.duration_sec = 2.0
                    return orig_gen(*args, **kwargs)

                fake_vox.generate = _oom_first_then_ok
                j_oom = vs_store.create_job(
                    {"job_type": "voice_design", "engine": "voxcpm2", "text": "OOM job.", "control": "deep voice"}
                )["job"]
                j_after = vs_store.create_job(
                    {"job_type": "voice_design", "engine": "voxcpm2", "text": "Recovery job.", "control": "deep voice"}
                )["job"]

                t_oom_start = time.monotonic()
                with contextlib.redirect_stdout(io.StringIO()):
                    rcpt_oom = self.ns["run_voice_studio_worker_loop"](
                        client,
                        hw_info=hw_info,
                        model_manager=mgr,
                        session_id="voc_sess_e2e_4",
                        worker_token="wt_e2e_4",
                        session_started_epoch=time.time() - 1.0,
                        idle_timeout_sec=300.0,
                        soft_limit_sec=3600.0,
                        heartbeat=hb4,
                        poll_interval_sec=0.01,
                        work_dir=td_p / "work4",
                        cache_dir=td_p / "cache4",
                        invoke_unassign=False,
                        max_iterations=3,
                        flush_sleep_sec=0.0,
                    )
                self.assertLess(time.monotonic() - t_oom_start, 5.0)
                self.assertEqual(rcpt_oom["jobs_failed"], 1)
                self.assertEqual(rcpt_oom["jobs_completed"], 1)
                self.assertEqual(vs_store.get_job(j_oom["job_id"])["job"]["error"]["code"], "CUDA_OOM")
                self.assertEqual(vs_store.get_job(j_after["job_id"])["job"]["status"], "completed")

                # 7c. Remote shutdown, idle timeout & soft limit exits
                for reason, kwargs in (
                    ("user_shutdown", {"idle_timeout_sec": 300.0, "soft_limit_sec": 3600.0}),
                    ("idle_timeout", {"idle_timeout_sec": 0.0, "soft_limit_sec": 3600.0}),
                    ("soft_limit", {"idle_timeout_sec": 300.0, "soft_limit_sec": 0.0}),
                ):
                    sid = f"voc_sess_{reason}"
                    self.ns["claim_voice_studio_session"](client, session_id=sid, worker_token=f"wt_{reason}", hw_info=hw_info)
                    hb_x = self.ns["SessionHeartbeatThread"](client, session_id=sid, worker_token=f"wt_{reason}", interval_sec=10.0)
                    started_ep = time.time() - 2.0
                    if reason == "user_shutdown":
                        vs_store.request_shutdown(session_id=sid)
                    un_calls: List[bool] = []
                    out_buf = io.StringIO()
                    with contextlib.redirect_stdout(out_buf):
                        rx = self.ns["run_voice_studio_worker_loop"](
                            client,
                            hw_info=hw_info,
                            model_manager=mgr,
                            session_id=sid,
                            worker_token=f"wt_{reason}",
                            session_started_epoch=started_ep,
                            heartbeat=hb_x,
                            poll_interval_sec=0.01,
                            work_dir=td_p / f"work_{reason}",
                            cache_dir=td_p / f"cache_{reason}",
                            invoke_unassign=True,
                            unassign_fn=lambda: un_calls.append(True),
                            flush_sleep_sec=0.0,
                            **kwargs,
                        )
                    self.assertEqual(rx["stop_reason"], reason)
                    self.assertEqual(un_calls, [True])
                    parsed_rx = films_colab.parse_voice_studio_receipt_from_output(out_buf.getvalue())
                    self.assertIsNotNone(parsed_rx)
                    self.assertEqual(parsed_rx["stop_reason"], reason)
                    self.assertTrue(parsed_rx["unassign_invoked"])
        finally:
            if prev_tok is None:
                os.environ.pop("PLATODOOM_GCS_ACCESS_TOKEN", None)
            else:
                os.environ["PLATODOOM_GCS_ACCESS_TOKEN"] = prev_tok
            srv.shutdown()
            srv.server_close()


# ===========================================================================
# Group 7: Lockstep 182-Entry Bundle Manifest Parity & `package.json`
# ===========================================================================
class TestGroup7LockstepBundleManifestParity182(unittest.TestCase):
    def test_182_entry_lockstep_parity_package_json_and_digest(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 184)
        self.assertIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", py_manifest)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)

        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb", pkg["files"])

        for rel in py_manifest:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest file on disk: {rel}")

        digest = plato_bundle.compute_bundle_digest(REPO_ROOT)
        self.assertTrue(isinstance(digest, str) and len(digest) >= 16 and re.fullmatch(r"[0-9a-f]+", digest) is not None)


if __name__ == "__main__":
    unittest.main()
