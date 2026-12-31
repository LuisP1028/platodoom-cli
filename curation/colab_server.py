"""
Dual-Engine OpenAI Serving Supervisor for Google Colab (`vLLM` + `llama.cpp` GGUF).
Document ID: colab_server_fs015_v2
Governing Standards: functional_specification_015.md, LANGUAGE.md, RULE[user_global]

Key Architectural Invariants (FS-015):
1. Zero Custom Serving Math:
   Zero hand-rolled KV-cache byte-per-token equations, aligned-block calculators,
   CUDA-graph/workspace estimators, custom utilization curves, manual context-clamping,
   manual precision-stepping, or manual layer-split math.
2. Single Declarative Source of Truth:
   Consumes strictly the exported JSON catalog snapshot (`PLATODOOM_CATALOG_PAYLOAD` /
   `/tmp/platodoom_catalog.json` / `platodoom.catalog.export_colab_catalog_payload()`).
3. Native Dual-Engine Delegation on CUDA GPUs:
   - Native `vLLM` (`vllm serve`) for VRAM-resident checkpoints (including Qwen4 CPU PLE offload).
   - Native `llama.cpp` (`llama-server --fit on --flash-attn on --jinja`) for oversized GGUF models
     leveraging Colab High-RAM CPU memory via native automatic GPU+CPU offloading.
   - Zero in-process PyTorch CUDA LLM generation loops or legacy 4-bit/8-bit wrapper fallbacks.
4. Authoritative Live Telemetry, Cross-Engine Hot-Swapping & Active Runtime Unassignment:
   - `/health` & `/v1/models` report measured hardware and live engine context length.
   - Cross-engine hot-swaps terminate prior process groups (`os.killpg`) and verify VRAM reclamation.
   - `POST /v1/internal/shutdown` and fatal Cell 4 failures actively invoke `google.colab.runtime.unassign()`.
"""

from __future__ import annotations

# === BEGIN_COLAB_SUPERVISOR_CORE ===
import concurrent.futures
import fnmatch
import gc
import hashlib
import hmac
import http.client
import importlib
import importlib.util
import inspect
import json
import logging
import os
import queue
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

if __name__ not in sys.modules:
    class _SupervisorNamespaceModule:
        pass
    _sup_ns_mod = _SupervisorNamespaceModule()
    _sup_ns_mod.__dict__ = globals()
    sys.modules[__name__] = _sup_ns_mod  # type: ignore[assignment]

logger = logging.getLogger("curation.colab_server")

UNIFIED_MODEL_ALIAS = "qwen3.8-27b"
BASE_MODEL_ID = "Qwen/Qwen3.8-27B"
DISK_SAFETY_MARGIN_GIB = 15.0

DEFAULT_VLLM_VENV_DIR: str = "/opt/vllm-venv"
DEFAULT_VLLM_BIN: str = "/opt/vllm-venv/bin/vllm"
DEFAULT_VLLM_SENTINEL_PATH: str = "/opt/vllm-venv/.platodoom_vllm_ready.json"
DEFAULT_VLLM_SPEC: str = "vllm==0.35.0"
VLLM_DEFAULT_GPU_MEMORY_UTILIZATION: float = 0.90
VLLM_HIGH_RAM_MIN_GIB: float = 48.0
QWEN4_DEFAULT_MAX_NUM_SEQS: int = 32
LLAMA_DEFAULT_FIT_TARGET_MIB: int = 1024
LLAMA_FIT_CTX_MIN_FLOOR: int = 32768
LLAMA_DEFAULT_KV_CACHE_TYPE: str = "q8_0"

QWEN4_VLLM_VENV_DIR: str = "/opt/vllm-qwen4-venv"
QWEN4_VLLM_BIN: str = "/opt/vllm-qwen4-venv/bin/vllm"
QWEN4_VLLM_SENTINEL_PATH: str = "/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json"
QWEN4_VLLM_WHEEL_INDEX_URL: str = "https://wheels.vllm.ai/nightly"
QWEN4_VLLM_WHEEL_SPEC: str = (
    "https://wheels.vllm.ai/54d590dfea08569e5b366ac52fa78aea37015697/"
    "vllm-0.35.0rc1.dev448%2Bg54d590dfe-cp38-abi3-manylinux_2_28_x86_64.whl"
)
QWEN4_TRANSFORMERS_SPEC: str = "transformers>=5.25.0,<5.26.0"

LLAMA_CPP_INSTALL_DIR: str = "/opt/llama-cpp"
LLAMA_CPP_SERVER_BIN: str = "/opt/llama-cpp/bin/llama-server"
LLAMA_CPP_SENTINEL_PATH: str = "/opt/llama-cpp/.platodoom_llama_cpp_ready.json"
LLAMA_CPP_MIN_RELEASE_TAG: str = "b5420"

_GGUF_SHARD_RE = re.compile(r"^(.*)-(\d{5})-of-(\d{5})\.gguf$", re.IGNORECASE)
_HF_REPO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")
_MODEL_ALIAS_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_LLAMA_OFFLOAD_LAYERS_RE = re.compile(r"offloaded\s+(\d+)/(\d+)\s+layers\s+to\s+GPU", re.IGNORECASE)

# Universal 4-format tool call and reasoning regexes (shared proxy helper for non-parser models)
XML_TOOL_CALL_RE = re.compile(r"<tool_call>\s*<function=([^>\n]+)>(.*?)</function>\s*</tool_call>", re.DOTALL)
XML_PARAM_RE = re.compile(r"<parameter=([^>\n]+)>\n?(.*?)\n?</parameter>", re.DOTALL)
JSON_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.DOTALL)
DEEPSEEK_TOOL_CALL_RE = re.compile(
    r"[<｜|]*tool[ ▁_]call[ ▁_]begin[>｜|]*(?:function[<｜|]*tool[ ▁_]sep[>｜|]*)?([^\n<]+)?\n?(?:```(?:json)?\n)?(.*?)(?:\n```)?[<｜|]*tool[ ▁_]call[ ▁_]end[>｜|]*",
    re.DOTALL,
)
FENCED_TOOL_CALL_RE = re.compile(r"```tool_call\s*(\{.*?\})\s*```", re.DOTALL)
THINK_BLOCK_RE = re.compile(r"<think>(.*?)(?:</think>|$)", re.DOTALL)


def _resolve_default_gcs_bucket_and_project() -> Tuple[str, str]:
    """Dynamically resolves optional GCS bucket and project ID without hardcoded credentials."""
    bucket = os.environ.get("PLATODOOM_GCS_BUCKET") or os.environ.get("GCS_BUCKET_NAME")
    project = os.environ.get("PLATODOOM_GCS_PROJECT") or os.environ.get("GCP_PROJECT_ID")

    if not bucket or not project:
        cfg_path = Path.home() / ".platodoom" / "config.json"
        if cfg_path.is_file():
            try:
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                storage_cfg = cfg.get("storage", {}) if isinstance(cfg, dict) else {}
                bucket = bucket or storage_cfg.get("gcs_bucket")
                project = project or storage_cfg.get("gcs_project_id")
            except Exception:
                pass

    bucket = bucket or "platodoom-models"
    project = project or "platodoom-default"
    return str(bucket), str(project)


_DEF_BUCKET, _DEF_PROJECT = _resolve_default_gcs_bucket_and_project()
DEFAULT_GCS_PROJECT_ID = _DEF_PROJECT
DEFAULT_GCS_BUCKET_NAME = _DEF_BUCKET
DEFAULT_GCS_MODEL_PREFIX = "models/"

try:
    from platodoom.security import verify_bearer_authorization
except ImportError:
    def verify_bearer_authorization(auth_header: Optional[str], expected_token: Optional[str]) -> bool:
        if not expected_token or expected_token == "EMPTY":
            return True
        if not auth_header:
            return False
        parts = auth_header.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            return hmac.compare_digest(parts[1].strip(), expected_token.strip())
        return False


# ---------------------------------------------------------------------------
# Single Declarative SSOT Catalog Consumer (ZERO inline shadow catalog tables)
# ---------------------------------------------------------------------------

_CACHED_SSOT_CATALOG_PAYLOAD: Optional[Dict[str, Any]] = None


def _load_ssot_catalog_payload(
    *,
    catalog_payload: Optional[Mapping[str, Any]] = None,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """Loads the sole declarative catalog snapshot from:
      1. Explicit `catalog_payload` argument;
      2. In-process `PLATODOOM_CATALOG_PAYLOAD` injected by Cell 1 inside Colab;
      3. `/tmp/platodoom_catalog.json` (or `PLATODOOM_CATALOG_PAYLOAD_PATH`) written by Cell 1;
      4. `platodoom.catalog.export_colab_catalog_payload()` when running locally.
    Never falls back to a hardcoded inline shadow model/tier catalog.
    """
    global _CACHED_SSOT_CATALOG_PAYLOAD
    if isinstance(catalog_payload, Mapping):
        return dict(catalog_payload)

    injected = globals().get("PLATODOOM_CATALOG_PAYLOAD")
    if isinstance(injected, Mapping) and injected.get("models") is not None:
        return dict(injected)

    env_payload_path = str(os.environ.get("PLATODOOM_CATALOG_PAYLOAD_PATH") or "").strip()
    in_colab = bool("google.colab" in sys.modules or os.environ.get("COLAB_GPU") or os.environ.get("COLAB_TPU_ADDR"))
    if env_payload_path:
        payload_path = Path(env_payload_path)
        if payload_path.is_file():
            try:
                loaded = json.loads(payload_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("models"), dict):
                    _CACHED_SSOT_CATALOG_PAYLOAD = loaded
                    return dict(loaded)
            except Exception:
                pass
    elif in_colab:
        payload_path = Path("/tmp/platodoom_catalog.json")
        if payload_path.is_file():
            try:
                loaded = json.loads(payload_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("models"), dict):
                    _CACHED_SSOT_CATALOG_PAYLOAD = loaded
                    return dict(loaded)
            except Exception:
                pass

    if not force_reload and isinstance(_CACHED_SSOT_CATALOG_PAYLOAD, dict):
        return dict(_CACHED_SSOT_CATALOG_PAYLOAD)

    try:
        from platodoom.catalog import export_colab_catalog_payload as _export_ssot

        exported = _export_ssot()
        if isinstance(exported, dict):
            _CACHED_SSOT_CATALOG_PAYLOAD = exported
            return dict(exported)
    except Exception:
        pass

    default_payload_path = Path("/tmp/platodoom_catalog.json")
    if default_payload_path.is_file():
        try:
            loaded = json.loads(default_payload_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("models"), dict):
                _CACHED_SSOT_CATALOG_PAYLOAD = loaded
                return dict(loaded)
        except Exception:
            pass

    return {
        "schema_version": 2,
        "all_hardware_tiers": ["G4", "H100", "A100-80GB", "A100", "v6e-1", "L4", "T4", "v5e-1"],
        "qwen4_model_aliases": [],
        "gpu_tier_specs": {},
        "hardware_tiers": {},
        "models": {},
        "hardware_stack_presets": {},
    }


def _get_catalog_models(catalog_payload: Optional[Mapping[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    payload = _load_ssot_catalog_payload(catalog_payload=catalog_payload)
    models = payload.get("models")
    return dict(models) if isinstance(models, Mapping) else {}


def _get_catalog_tier_specs(catalog_payload: Optional[Mapping[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    payload = _load_ssot_catalog_payload(catalog_payload=catalog_payload)
    specs = payload.get("gpu_tier_specs") or payload.get("hardware_tiers")
    return dict(specs) if isinstance(specs, Mapping) else {}


def _get_runtime_config(
    key: str,
    *,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    payload = _load_ssot_catalog_payload(catalog_payload=catalog_payload)
    val = payload.get(key)
    return dict(val) if isinstance(val, Mapping) else {}


def normalize_precision_code(raw_precision: Optional[str]) -> str:
    """Normalizes user/catalog precision identifiers cleanly without inventing synthetic tiers."""
    s = str(raw_precision or "").strip().upper()
    if not s:
        return ""
    if s in ("NVFP4", "FP4", "W4A4", "MODELOPT", "MODELOPT_FP4"):
        return "NVFP4"
    if s in ("MXFP4_ONLINE", "MXFP4"):
        return "MXFP4_ONLINE"
    if s in ("FP8_ONLINE", "FP8_PER_BLOCK"):
        return "FP8_ONLINE"
    if s in ("FP8", "W8A8", "W8A16"):
        return "FP8"
    if s in ("BF16", "BFLOAT16"):
        return "BF16"
    if s in ("FP16", "FLOAT16", "HALF"):
        return "FP16"
    if s in ("Q4", "INT4", "AWQ", "AWQ_4BIT", "GPTQ", "GPTQ_4BIT", "4BIT", "W4A16"):
        return "Q4"
    if s in ("GGUF", "Q4_K_M", "Q4_K_S", "Q5_K_M", "Q6_K", "Q8_0", "IQ4_XS", "IQ4_NL"):
        return s
    return s


def normalize_engine_preference(
    raw_engine: Optional[str] = None,
    *,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
) -> str:
    """Normalizes engine preference into `'auto'`, `'vllm'`, or `'llama.cpp'`; fails fast on invalid values."""
    s = str(raw_engine or "").strip().lower()
    if not s or s == "auto":
        if (gguf_repo_id and str(gguf_repo_id).strip()) or (gguf_file and str(gguf_file).strip()):
            return "llama.cpp"
        return "auto"
    if s == "vllm":
        return "vllm"
    if s in ("llama.cpp", "llama_cpp", "llama-cpp", "llamacpp", "gguf", "llama-server"):
        return "llama.cpp"
    raise ValueError(
        f"Invalid engine preference {raw_engine!r}. Supported values: 'auto', 'vllm', 'llama.cpp', 'gguf'."
    )


def _split_alias_and_precision(raw_model: str) -> Tuple[str, Optional[str]]:
    s = str(raw_model or "").strip()
    if "@" in s and not _is_valid_local_checkpoint_dir(s):
        base, prec = s.split("@", 1)
        return base.strip(), (prec.strip() or None)
    return s, None


def _is_valid_local_checkpoint_dir(candidate: str | Path) -> bool:
    try:
        p = Path(candidate)
        if not p.is_dir():
            return False
        if (p / "config.json").is_file() or (p / "model_index.json").is_file():
            return True
        if any(f.is_file() and f.suffix.lower() == ".gguf" and f.stat().st_size > 0 for f in p.iterdir()):
            return True
        gguf_sub = p / "gguf"
        if gguf_sub.is_dir() and any(
            f.is_file() and f.suffix.lower() == ".gguf" and f.stat().st_size > 0 for f in gguf_sub.iterdir()
        ):
            return True
        return False
    except Exception:
        return False


def _is_valid_local_gguf_file(candidate: str | Path) -> bool:
    try:
        p = Path(candidate)
        return p.is_file() and p.suffix.lower() == ".gguf" and p.stat().st_size > 0
    except Exception:
        return False


def resolve_model_profile(
    model_alias: str,
    *,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves a declarative model descriptor from the single exported catalog payload or synthesizes one for custom repos."""
    clean_alias, _ = _split_alias_and_precision(model_alias)
    models = _get_catalog_models(catalog_payload=catalog_payload)
    if clean_alias in models:
        return dict(models[clean_alias])
    low = clean_alias.lower()
    for alias_k, entry in models.items():
        if alias_k.lower() == low:
            return dict(entry)
        repo_candidates = [
            str(entry.get("hf_repo_id") or ""),
            str(entry.get("base_hf_repo_id") or ""),
            str(entry.get("quantized_hf_repo_id") or ""),
        ]
        for pv in (entry.get("precision_variants") or {}).values():
            if isinstance(pv, Mapping) and pv.get("hf_repo_id"):
                repo_candidates.append(str(pv["hf_repo_id"]))
        for ga in (entry.get("gguf_artifacts") or []):
            if isinstance(ga, Mapping) and ga.get("hf_repo_id"):
                repo_candidates.append(str(ga["hf_repo_id"]))
        if any(rc.lower() == low for rc in repo_candidates if rc):
            return dict(entry)

    # Synthesize a minimal declarative descriptor for unlisted HF/GGUF repos or local dirs
    if _HF_REPO_ID_RE.match(clean_alias) or _is_valid_local_checkpoint_dir(clean_alias) or _is_valid_local_gguf_file(clean_alias):
        is_q4 = _is_qwen4_model_target(clean_alias, ckpt_str=clean_alias)
        is_gguf_repo = "gguf" in low or clean_alias.lower().endswith(".gguf")
        synth: Dict[str, Any] = {
            "alias": clean_alias,
            "family": "qwen" if "qwen" in low else "custom",
            "modality": "image" if any(k in low for k in ("flux", "z-image")) else "text",
            "source": "local" if (_is_valid_local_checkpoint_dir(clean_alias) or _is_valid_local_gguf_file(clean_alias)) else "hf_hub",
            "hf_repo_id": clean_alias,
            "is_qwen4_family": is_q4,
            "requires_qwen4_vllm": is_q4,
            "ple_offload": is_q4,
            "supports_vision": is_q4 or any(k in low for k in ("qwen3.5", "qwen3_5", "qwen3.8", "vl")),
            "trust_remote_code": is_q4,
            "precision_variants": {} if is_gguf_repo else {
                "AUTO": {
                    "precision": "AUTO",
                    "hf_repo_id": clean_alias,
                    "gpu_weights_gib": 0.0,
                    "ple_host_ram_gib": 0.0,
                    "disk_gib": 0.0,
                }
            },
            "gguf_artifacts": [
                {
                    "variant": "AUTO",
                    "hf_repo_id": clean_alias,
                    "filename": clean_alias if _is_valid_local_gguf_file(clean_alias) else None,
                    "pattern": "*.gguf",
                    "disk_gib": 0.0,
                    "estimated_total_gib": 0.0,
                }
            ] if is_gguf_repo else [],
        }
        return synth

    raise ValueError(f"Unknown model alias '{model_alias}' (not found in SSOT catalog payload and not a valid '<org>/<repo>' or local checkpoint).")


def resolve_vllm_model_parser_spec(
    model_alias: str,
    *,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Reads native `vLLM` reasoning/tool parser spec strictly from the exported catalog payload."""
    clean_alias, _ = _split_alias_and_precision(model_alias)
    models = _get_catalog_models(catalog_payload=catalog_payload)
    entry = models.get(clean_alias)
    if isinstance(entry, Mapping):
        ps = entry.get("vllm_parser_spec")
        if isinstance(ps, Mapping):
            return dict(ps)
    low = clean_alias.lower()
    if _is_qwen4_model_target(clean_alias):
        return {
            "family": "qwen4_moe",
            "reasoning_parser": "qwen4",
            "tool_call_parser": "qwen4",
            "enable_auto_tool_choice": True,
            "mamba_ssm_cache_dtype": "auto",
            "language_model_only": True,
            "supports_enable_thinking": True,
        }
    if any(k in low for k in ("qwen3.5", "qwen3_5", "qwen3.8", "qwen3_8")):
        return {
            "family": "qwen3_5",
            "reasoning_parser": "qwen3",
            "tool_call_parser": "qwen3_coder",
            "enable_auto_tool_choice": True,
            "mamba_ssm_cache_dtype": "auto",
            "mamba_hybrid": True,
            "language_model_only": True,
            "supports_enable_thinking": True,
        }
    if "r1" in low or "deepseek-r1" in low:
        return {
            "family": "deepseek_r1_distill",
            "reasoning_parser": "deepseek_r1",
            "tool_call_parser": "hermes",
            "enable_auto_tool_choice": True,
            "supports_enable_thinking": False,
        }
    if "qwen" in low:
        return {
            "family": "qwen3",
            "reasoning_parser": "qwen3",
            "tool_call_parser": "hermes",
            "enable_auto_tool_choice": True,
            "supports_enable_thinking": True,
        }
    return {}


def resolve_download_ignore_patterns(
    model_alias_or_repo: str = "",
    *,
    precision: Optional[str] = None,
    quant_method: Optional[str] = None,
    engine: Optional[str] = None,
) -> List[str]:
    """Strict single-format download filter:
      - `llama.cpp` / `gguf`: excludes `*.safetensors` & `*.safetensors.index.json` (protects Colab ephemeral disk).
      - `vllm` / safetensors: excludes `*.gguf` & `gguf/*`.
    """
    eng_low = str(engine or "").strip().lower()
    raw = str(model_alias_or_repo or "").strip().lower()
    prec_low = str(precision or "").strip().lower()
    qm_low = str(quant_method or "").strip().lower()

    is_gguf = (
        eng_low in ("llama.cpp", "llama_cpp", "llama-cpp", "gguf")
        or "gguf" in raw
        or "gguf" in prec_low
        or "gguf" in qm_low
    )
    if is_gguf:
        return [
            "*.safetensors",
            "*.safetensors.index.json",
            "*.bin",
            "original/*",
            "*.msgpack",
            "*.h5",
            "*.pth",
            "consolidated*",
        ]
    return [
        "*.gguf",
        "gguf/*",
        "*.bin",
        "original/*",
        "*.msgpack",
        "*.h5",
        "*.pth",
        "consolidated*",
    ]


# ---------------------------------------------------------------------------
# Truthful Hardware Classification & Probing (Distinguishes A100 vs A100-80GB vs H100 vs G4)
# ---------------------------------------------------------------------------

def classify_gpu_tier(
    vram_total_gib: float,
    compute_capability: Optional[Tuple[int, int]] = None,
    gpu_name: str = "",
    *,
    is_tpu: bool = False,
) -> str:
    """Canonical hardware tier classifier strictly from measured VRAM (binary GiB) + compute capability.
    Explicitly distinguishes `A100` (40 GiB, sm_80) vs `A100-80GB` (79.25 GiB, sm_80) vs `H100` (79.25 GiB, sm_90) vs `G4` (95 GiB, sm_120).
    """
    vram = float(vram_total_gib or 0.0)
    if is_tpu:
        return "v6e-1" if vram >= 24.0 else "v5e-1"
    cc = (int(compute_capability[0]), int(compute_capability[1])) if compute_capability is not None else (0, 0)
    name_up = str(gpu_name or "").upper()
    if vram >= 88.0 or cc >= (12, 0) or ("BLACKWELL" in name_up and vram >= 85.0):
        return "G4"
    if vram >= 70.0:
        if cc >= (9, 0) or "H100" in name_up:
            return "H100"
        return "A100-80GB"
    if vram >= 34.0 and (cc >= (8, 0) or cc == (0, 0) or "A100" in name_up):
        return "A100"
    if vram >= 20.0 and (cc >= (8, 9) or cc == (0, 0) or "L4" in name_up):
        return "L4"
    return "T4"


def _infer_cc_from_tier(
    gpu_tier: Optional[str],
    compute_capability: Optional[Tuple[int, int]] = None,
    *,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Tuple[int, int]:
    if compute_capability is not None:
        return (int(compute_capability[0]), int(compute_capability[1]))
    tier_key = str(gpu_tier or "").strip()
    specs = _get_catalog_tier_specs(catalog_payload=catalog_payload)
    tier_entry = specs.get(tier_key)
    if isinstance(tier_entry, Mapping):
        cc_raw = tier_entry.get("compute_capability")
        if isinstance(cc_raw, str) and cc_raw.lower().startswith("sm_"):
            digits = cc_raw[3:]
            if len(digits) >= 3:
                return (int(digits[:-1]), int(digits[-1]))
            if len(digits) == 2:
                return (int(digits[0]), int(digits[1]))
        elif isinstance(cc_raw, (list, tuple)) and len(cc_raw) >= 2:
            return (int(cc_raw[0]), int(cc_raw[1]))
    # Canonical NVIDIA architectural ISA mapping (non-math hardware constants)
    _tier_cc_defaults = {
        "G4": (12, 0),
        "H100": (9, 0),
        "A100-80GB": (8, 0),
        "A100": (8, 0),
        "L4": (8, 9),
        "T4": (7, 5),
    }
    if tier_key in _tier_cc_defaults:
        return _tier_cc_defaults[tier_key]
    try:
        import torch

        if torch.cuda.is_available():
            maj, minr = torch.cuda.get_device_capability(0)
            return (int(maj), int(minr))
    except Exception:
        pass
    return (8, 0)


def _format_sm_label(compute_capability: Optional[Tuple[int, int]], *, is_tpu: bool = False) -> str:
    if is_tpu:
        return "tpu"
    if isinstance(compute_capability, (list, tuple)) and len(compute_capability) >= 2 and int(compute_capability[0]) > 0:
        return f"sm_{int(compute_capability[0])}{int(compute_capability[1])}"
    return ""


def _read_host_ram_gib() -> Tuple[Optional[float], Optional[float]]:
    """O(1) (< 1 ms) host RAM reader returning `(total_gib, available_gib)` from `/proc/meminfo` (`MemAvailable`)."""
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        try:
            total_kib: Optional[int] = None
            avail_kib: Optional[int] = None
            with meminfo.open("r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if line.startswith("MemTotal:"):
                        parts = line.split()
                        if len(parts) >= 2:
                            total_kib = int(parts[1])
                    elif line.startswith("MemAvailable:"):
                        parts = line.split()
                        if len(parts) >= 2:
                            avail_kib = int(parts[1])
                    if total_kib is not None and avail_kib is not None:
                        break
            tot_gib = (total_kib / (1024.0 * 1024.0)) if total_kib is not None else None
            av_gib = (avail_kib / (1024.0 * 1024.0)) if avail_kib is not None else None
            return tot_gib, av_gib
        except Exception:
            pass
    try:
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_sz = os.sysconf("SC_PAGE_SIZE")
            if isinstance(pages, int) and isinstance(page_sz, int) and pages > 0 and page_sz > 0:
                tot = (pages * page_sz) / float(1024 ** 3)
                return tot, None
    except Exception:
        pass
    return None, None


def _read_disk_free_gib(cache_root: str | Path = "/content") -> float:
    p = Path(cache_root)
    probe = p if p.exists() else (p.parent if p.parent.exists() else Path("/tmp"))
    try:
        return round(float(shutil.disk_usage(str(probe)).free) / float(1024 ** 3), 3)
    except Exception:
        return 0.0


def _detect_colab_hardware(
    cache_root: str | Path = "/content",
    *,
    fallback_tier: Optional[str] = None,
    fallback_vram_gib: Optional[float] = None,
    fallback_cc: Optional[Tuple[int, int]] = None,
) -> Dict[str, Any]:
    """Measures physical GPU/TPU, VRAM (binary GiB), compute capability, host RAM, and free ephemeral disk."""
    host_tot, host_avail = _read_host_ram_gib()
    disk_free = _read_disk_free_gib(cache_root)
    is_tpu = bool(os.environ.get("COLAB_TPU_ADDR") or os.environ.get("TPU_NAME"))

    accel_name = "NVIDIA GPU"
    vram_total = float(fallback_vram_gib or 0.0)
    vram_free = vram_total
    cc_tuple: Optional[Tuple[int, int]] = fallback_cc

    if not is_tpu:
        try:
            import torch

            if torch.cuda.is_available():
                accel_name = str(torch.cuda.get_device_name(0))
                vram_total = float(torch.cuda.get_device_properties(0).total_memory) / float(1024 ** 3)
                try:
                    free_b, _ = torch.cuda.mem_get_info(0)
                    vram_free = float(free_b) / float(1024 ** 3)
                except Exception:
                    vram_free = vram_total
                cc_raw = torch.cuda.get_device_capability(0)
                cc_tuple = (int(cc_raw[0]), int(cc_raw[1]))
        except Exception:
            pass
    else:
        accel_name = f"Google Cloud TPU {fallback_tier or 'v5e-1'}"
        if vram_total <= 0.0:
            vram_total = 32.0 if str(fallback_tier or "") == "v6e-1" else 16.0
        vram_free = vram_total

    if vram_total <= 0.0 and fallback_tier:
        tspec = _get_catalog_tier_specs().get(str(fallback_tier)) or {}
        vram_total = float(tspec.get("usable_vram_gib") or tspec.get("vram_gb") or 15.0)
        vram_free = vram_total
    if cc_tuple is None and not is_tpu:
        cc_tuple = _infer_cc_from_tier(fallback_tier, None)

    gpu_tier = (
        classify_gpu_tier(vram_total, cc_tuple, accel_name, is_tpu=is_tpu)
        if vram_total > 0.0
        else (str(fallback_tier) if fallback_tier else ("v5e-1" if is_tpu else "T4"))
    )

    return {
        "accelerator_type": "TPU" if is_tpu else "GPU",
        "accelerator_name": accel_name,
        "gpu_tier": gpu_tier,
        "compute_capability_tuple": cc_tuple if not is_tpu else (0, 0),
        "compute_capability": _format_sm_label(cc_tuple, is_tpu=is_tpu),
        "vram_total_gib": round(vram_total, 3),
        "vram_free_gib": round(vram_free, 3),
        "host_ram_total_gib": round(host_tot, 2) if host_tot is not None else None,
        "host_ram_available_gib": round(host_avail, 2) if host_avail is not None else None,
        "disk_free_gib": round(disk_free, 2),
        "is_tpu": is_tpu,
    }


# ---------------------------------------------------------------------------
# Coarse Dual-Engine Selection Policy (Contract 3 — Zero Custom Serving Math)
# ---------------------------------------------------------------------------

def _variant_gpu_weights_gib(variant: Mapping[str, Any]) -> float:
    for k in ("gpu_weights_gib", "weights_gb"):
        val = variant.get(k)
        if val is not None:
            try:
                return float(val)
            except (TypeError, ValueError):
                pass
    return 0.0


def _variant_resident_gpu_weights_gib(
    variant: Mapping[str, Any],
    *,
    enable_vision: bool = False,
) -> float:
    base_w = _variant_gpu_weights_gib(variant)
    mtp_w = float(variant.get("mtp_weights_gib", 0.0) or 0.0) if bool(variant.get("has_mtp", False)) else 0.0
    vis_w = float(variant.get("vision_weights_gib", 0.0) or 0.0) if bool(enable_vision) else 0.0
    return base_w + mtp_w + vis_w


def _variant_ple_host_ram_gib(variant: Mapping[str, Any]) -> float:
    for k in ("ple_host_ram_gib", "ple_host_ram_gb"):
        val = variant.get(k)
        if val is not None:
            try:
                return float(val)
            except (TypeError, ValueError):
                pass
    return 0.0


def _variant_disk_gib(variant: Mapping[str, Any]) -> float:
    for k in ("disk_gib", "disk_gb"):
        val = variant.get(k)
        if val is not None:
            try:
                return float(val)
            except (TypeError, ValueError):
                pass
    return _variant_gpu_weights_gib(variant) + _variant_ple_host_ram_gib(variant)


def _dir_size_gib(path: Path) -> float:
    if not path.exists():
        return 0.0
    total = 0
    try:
        if path.is_file():
            return float(path.stat().st_size) / float(1024 ** 3)
        for p in path.rglob("*"):
            if p.is_file():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
    except OSError:
        return 0.0
    return float(total) / float(1024 ** 3)


def select_colab_engine_and_artifact(
    model_alias_or_repo: str,
    *,
    hardware: Mapping[str, Any],
    engine_preference: Optional[str] = None,
    requested_precision: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    mmproj_file: Optional[str] = None,
    enable_vision: bool = False,
    existing_staged_gib: float = 0.0,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministic coarse dual-engine router matching FS-015 Contract 3 (§3.3).
    Zero KV-cache, block-alignment, workspace, or layer-split calculations.
    """
    clean_alias, inline_prec = _split_alias_and_precision(model_alias_or_repo)
    eff_prec_req = normalize_precision_code(requested_precision or inline_prec)
    eff_engine_pref = normalize_engine_preference(
        engine_preference,
        gguf_repo_id=gguf_repo_id,
        gguf_file=gguf_file,
    )

    try:
        entry = resolve_model_profile(clean_alias, catalog_payload=catalog_payload)
    except ValueError as verr:
        return {
            "ok": False,
            "code": "invalid_model_identifier",
            "http_status": 400,
            "diagnostic": str(verr),
        }

    tier = str(hardware.get("gpu_tier") or "T4")
    vram_total = float(hardware.get("vram_total_gib") or hardware.get("vram_gb") or 0.0)
    host_ram_tot = hardware.get("host_ram_total_gib")
    host_ram_avail = (
        hardware.get("host_ram_available_gib")
        if hardware.get("host_ram_available_gib") is not None
        else hardware.get("host_ram_avail_gib")
    )
    tier_specs = _get_catalog_tier_specs(catalog_payload=catalog_payload)
    tier_ram_default = float(
        (tier_specs.get(tier) or {}).get("usable_host_ram_gib")
        or (tier_specs.get(tier) or {}).get("system_ram_gb")
        or 0.0
    )
    eff_ram_cap = (
        float(host_ram_tot)
        if (host_ram_tot is not None and float(host_ram_tot) > 0.0)
        else (
            float(host_ram_avail)
            if (host_ram_avail is not None and float(host_ram_avail) > 0.0)
            else (tier_ram_default if tier_ram_default > 0.0 else 9999.0)
        )
    )
    raw_disk_free = hardware.get("disk_free_gib")
    eff_disk_free = (
        float(raw_disk_free) + max(0.0, float(existing_staged_gib))
        if raw_disk_free is not None
        else 9999.0
    )
    is_tpu = bool(hardware.get("is_tpu") or str(hardware.get("accelerator_type") or "").upper() == "TPU")

    modality = str(entry.get("modality") or "text").strip().lower()
    if modality == "image":
        return {
            "ok": True,
            "engine": "diffusion",
            "model_alias": str(entry.get("alias") or clean_alias),
            "hf_repo_id": str(entry.get("hf_repo_id") or clean_alias),
            "precision": eff_prec_req or "BF16",
            "memory_placement": "gpu_resident",
            "artifact": dict(entry),
            "disk_gib": 0.0,
            "gpu_weights_gib": 0.0,
            "ple_host_ram_gib": 0.0,
            "use_ple_disk_offload": False,
        }

    # Vision capability pre-check (FS-025 §3.6)
    if bool(enable_vision):
        entry_vis = entry.get("supports_vision")
        if entry_vis is None:
            entry_vis = entry.get("vision_capable")
        if entry_vis is None:
            alias_low = str(entry.get("alias") or clean_alias).strip().lower()
            entry_vis = bool(
                entry.get("is_qwen4_family")
                or entry.get("is_qwen35_family")
                or _is_qwen4_model_target(clean_alias)
                or alias_low in ("qwen-9b", "qwen-27b", "qwen-27b-36", "qwen-27b-38", "qwen3.8-27b", "qwen-35b-moe", "qwen-122b-moe")
            )
        if not bool(entry_vis):
            return {
                "ok": False,
                "code": "vision_unsupported_model",
                "http_status": 400,
                "diagnostic": (
                    f"Model '{entry.get('alias') or clean_alias}' is text-only and does not support Vision mode (--vision). "
                    f"Use a vision-capable model (e.g., qwen3.8-27b, qwen-9b, qwen-27b, qwen-35b-moe, qwen-122b-moe, "
                    f"qwen4-35b-official, qwen4-cyberfrost-35b, qwen4-obliteratus-35b)."
                ),
            }

    if is_tpu:
        if bool(entry.get("cuda_only")) or bool(entry.get("is_qwen4_family")) or _is_qwen4_model_target(clean_alias):
            return {
                "ok": False,
                "code": "unsupported_tpu_model",
                "http_status": 400,
                "diagnostic": (
                    f"Model '{clean_alias}' requires an NVIDIA CUDA GPU and is unsupported on Colab TPU ({tier}). "
                    f"Re-provision on a CUDA GPU tier (A100, A100-80GB, H100, or G4)."
                ),
            }
        return {
            "ok": True,
            "engine": "tpu",
            "model_alias": str(entry.get("alias") or clean_alias),
            "hf_repo_id": str(entry.get("hf_repo_id") or clean_alias),
            "precision": eff_prec_req or "BF16",
            "memory_placement": "tpu_hbm",
            "artifact": dict(entry),
            "disk_gib": 0.0,
            "gpu_weights_gib": 0.0,
            "ple_host_ram_gib": 0.0,
            "use_ple_disk_offload": False,
        }

    allow_ple_disk_offload = str(os.environ.get("PLATODOOM_ALLOW_PLE_DISK_OFFLOAD") or "").strip().lower() in (
        "1", "true", "yes", "on",
    )

    def _eval_vllm_variant(
        prec_key: str,
        var: Mapping[str, Any],
        *,
        explicit_vllm_pin: bool = False,
    ) -> Tuple[bool, str, str, bool]:
        gpu_w = _variant_gpu_weights_gib(var)
        resident_w = _variant_resident_gpu_weights_gib(var, enable_vision=bool(enable_vision))
        ple_ram = _variant_ple_host_ram_gib(var)
        disk_g = _variant_disk_gib(var)
        if explicit_vllm_pin:
            if gpu_w > 0.0 and vram_total > 0.0 and gpu_w >= vram_total:
                return False, "insufficient_vram", (
                    f"vLLM variant {clean_alias}@{prec_key} GPU weights ({gpu_w:.2f} GiB) >= "
                    f"physical {tier} VRAM ({vram_total:.2f} GiB)."
                ), False
        else:
            vram_pool = vram_total * VLLM_DEFAULT_GPU_MEMORY_UTILIZATION
            if resident_w > 0.0 and vram_total > 0.0 and resident_w >= vram_pool:
                return False, "insufficient_vram", (
                    f"vLLM variant {clean_alias}@{prec_key} resident GPU weights ({resident_w:.2f} GiB) >= "
                    f"vLLM pool ({vram_pool:.2f} GiB = {VLLM_DEFAULT_GPU_MEMORY_UTILIZATION:.2f} * {vram_total:.2f} GiB {tier} VRAM)."
                ), False
        use_disk_offload = False
        if ple_ram > 0.0 and ple_ram >= eff_ram_cap:
            if allow_ple_disk_offload:
                use_disk_offload = True
            else:
                return False, "insufficient_ram", (
                    f"vLLM variant {clean_alias}@{prec_key} requires {ple_ram:.2f} GiB CPU PLE host RAM, "
                    f"exceeding physical host RAM ({eff_ram_cap:.2f} GiB)."
                ), False
        if disk_g > 0.0 and (disk_g + DISK_SAFETY_MARGIN_GIB) > eff_disk_free:
            return False, "insufficient_disk", (
                f"vLLM variant {clean_alias}@{prec_key} requires {disk_g:.2f} GiB + {DISK_SAFETY_MARGIN_GIB:.0f} GiB "
                f"safety margin ({disk_g + DISK_SAFETY_MARGIN_GIB:.2f} GiB), but only {eff_disk_free:.2f} GiB disk is free."
            ), False
        return True, "", "", use_disk_offload

    def _build_vllm_selection(prec_key: str, var: Mapping[str, Any], use_disk_offload: bool) -> Dict[str, Any]:
        ple_ram = _variant_ple_host_ram_gib(var)
        is_ple = bool(entry.get("ple_offload") or ple_ram > 0.0)
        placement = "gpu_with_cpu_ple_offload" if is_ple else "gpu_resident"
        return {
            "ok": True,
            "engine": "vllm",
            "model_alias": str(entry.get("alias") or clean_alias),
            "hf_repo_id": str(var.get("hf_repo_id") or entry.get("hf_repo_id") or clean_alias),
            "precision": str(var.get("precision") or prec_key or "AUTO"),
            "memory_placement": placement,
            "artifact": dict(var),
            "disk_gib": round(_variant_disk_gib(var), 3),
            "gpu_weights_gib": round(_variant_gpu_weights_gib(var), 3),
            "ple_host_ram_gib": round(ple_ram, 3),
            "use_ple_disk_offload": bool(use_disk_offload),
            "online_quantization": var.get("online_quantization"),
            "online_quantization_config": var.get("online_quantization_config"),
        }

    def _ordered_vllm_candidates(*, include_online: bool) -> List[Tuple[str, Dict[str, Any]]]:
        pvars = entry.get("precision_variants")
        if not isinstance(pvars, Mapping) or not pvars:
            repo = str(entry.get("quantized_hf_repo_id") or entry.get("hf_repo_id") or clean_alias)
            return [("AUTO", {"precision": "AUTO", "hf_repo_id": repo, "gpu_weights_gib": 0.0, "disk_gib": 0.0})]
        if eff_prec_req:
            for k, v in pvars.items():
                if isinstance(v, Mapping) and normalize_precision_code(k) == eff_prec_req:
                    return [(str(k), dict(v))]
            return []
        def_by_gpu = entry.get("default_precision_by_gpu") if isinstance(entry.get("default_precision_by_gpu"), Mapping) else {}
        def_p = normalize_precision_code(def_by_gpu.get(tier))
        pref_order = [p for p in (def_p, "FP8", "NVFP4", "Q4", "BF16", "FP16", "AUTO") if p]
        if include_online:
            pref_order.extend(["FP8_ONLINE", "MXFP4_ONLINE"])
        ordered: List[Tuple[str, Dict[str, Any]]] = []
        seen_k: set[str] = set()
        for target_p in pref_order:
            for k, v in pvars.items():
                if k in seen_k or not isinstance(v, Mapping):
                    continue
                if not include_online and v.get("online_quantization"):
                    continue
                if normalize_precision_code(k) == target_p:
                    ordered.append((str(k), dict(v)))
                    seen_k.add(str(k))
        for k, v in pvars.items():
            if str(k) in seen_k or not isinstance(v, Mapping):
                continue
            if not include_online and v.get("online_quantization"):
                continue
            ordered.append((str(k), dict(v)))
            seen_k.add(str(k))
        return ordered

    def _resolve_gguf_candidates() -> List[Dict[str, Any]]:
        if (gguf_repo_id and str(gguf_repo_id).strip()) or (gguf_file and str(gguf_file).strip()):
            explicit_repo = str(gguf_repo_id or entry.get("hf_repo_id") or clean_alias).strip()
            explicit_file = str(gguf_file or "").strip() or None
            explicit_mmproj = str(mmproj_file or "").strip() or None
            # Enrich with catalog disk/size metadata if matching a declared artifact
            for ga in (entry.get("gguf_artifacts") or []):
                if not isinstance(ga, Mapping):
                    continue
                if str(ga.get("hf_repo_id") or "").strip().lower() == explicit_repo.lower():
                    if not explicit_file or str(ga.get("filename") or "") == explicit_file or (
                        ga.get("pattern") and fnmatch.fnmatch(explicit_file, str(ga["pattern"]))
                    ):
                        merged = dict(ga)
                        if explicit_file:
                            merged["filename"] = explicit_file
                            merged["pattern"] = explicit_file
                        if explicit_mmproj:
                            merged["mmproj_filename"] = explicit_mmproj
                        return [merged]
            return [{
                "variant": eff_prec_req or "GGUF",
                "hf_repo_id": explicit_repo,
                "filename": explicit_file if (explicit_file and "*" not in explicit_file) else None,
                "pattern": explicit_file or "*.gguf",
                "mmproj_filename": explicit_mmproj,
                "disk_gib": 0.0,
                "estimated_total_gib": 0.0,
            }]
        raw_list = [dict(g) for g in (entry.get("gguf_artifacts") or []) if isinstance(g, Mapping)]
        if not raw_list:
            return []
        if eff_prec_req and eff_prec_req != "GGUF":
            matched = [
                g for g in raw_list
                if eff_prec_req in str(g.get("variant") or "").upper()
                or eff_prec_req in str(g.get("pattern") or "").upper()
                or eff_prec_req in str(g.get("filename") or "").upper()
            ]
            if matched:
                raw_list = matched
        # Prefer dedicated standalone GGUF repos (smaller disk footprint) ahead of bundled dual-format repos
        raw_list.sort(
            key=lambda g: (
                1 if str(g.get("pattern") or "").startswith("gguf/") else 0,
                float(g.get("disk_gib") or g.get("estimated_total_gib") or 0.0),
            )
        )
        return raw_list

    def _eval_gguf_artifact(ga: Mapping[str, Any]) -> Tuple[bool, str, str]:
        if bool(enable_vision):
            eff_mm = str(mmproj_file or ga.get("mmproj_filename") or "").strip()
            if not eff_mm:
                return False, "missing_mmproj", (
                    f"GGUF artifact '{ga.get('hf_repo_id')}' ({ga.get('variant')}) lacks a verified mmproj*.gguf "
                    f"multimodal projector (mmproj_filename=None) required for Vision mode."
                )
        disk_g = float(ga.get("disk_gib") or ga.get("estimated_total_gib") or 0.0)
        est_tot = float(ga.get("estimated_total_gib") or disk_g)
        if disk_g > 0.0 and (disk_g + DISK_SAFETY_MARGIN_GIB) > eff_disk_free:
            return False, "insufficient_disk", (
                f"GGUF artifact '{ga.get('hf_repo_id')}' ({ga.get('variant')}) requires {disk_g:.2f} GiB + "
                f"{DISK_SAFETY_MARGIN_GIB:.0f} GiB safety margin ({disk_g + DISK_SAFETY_MARGIN_GIB:.2f} GiB), "
                f"but only {eff_disk_free:.2f} GiB ephemeral disk is free."
            )
        combined_cap = vram_total + eff_ram_cap
        if est_tot > 0.0 and vram_total > 0.0 and est_tot > combined_cap + 1e-6:
            return False, "insufficient_resources", (
                f"GGUF artifact '{ga.get('hf_repo_id')}' ({ga.get('variant')}, {est_tot:.2f} GiB) exceeds "
                f"combined physical {tier} VRAM ({vram_total:.2f} GiB) + host RAM ({eff_ram_cap:.2f} GiB) "
                f"= {combined_cap:.2f} GiB."
            )
        return True, "", ""

    def _build_gguf_selection(ga: Mapping[str, Any]) -> Dict[str, Any]:
        disk_g = float(ga.get("disk_gib") or ga.get("estimated_total_gib") or 0.0)
        est_tot = float(ga.get("estimated_total_gib") or disk_g)
        is_ple_q4 = bool(entry.get("ple_offload") or entry.get("is_qwen4_family"))
        if is_ple_q4 or est_tot <= 0.0 or vram_total <= 0.0 or est_tot >= vram_total:
            placement = "hybrid_gpu_cpu_offload"
        else:
            placement = "gpu_resident"
        return {
            "ok": True,
            "engine": "llama.cpp",
            "model_alias": str(entry.get("alias") or clean_alias),
            "hf_repo_id": str(ga.get("hf_repo_id") or clean_alias),
            "precision": str(ga.get("variant") or "GGUF"),
            "memory_placement": placement,
            "artifact": dict(ga),
            "gguf_repo_id": str(ga.get("hf_repo_id") or clean_alias),
            "gguf_file": ga.get("filename"),
            "gguf_pattern": ga.get("pattern") or ga.get("filename") or "*.gguf",
            "mmproj_filename": mmproj_file or ga.get("mmproj_filename"),
            "disk_gib": round(disk_g, 3),
            "gpu_weights_gib": round(min(vram_total, est_tot), 3) if vram_total > 0.0 else round(est_tot, 3),
            "estimated_total_gib": round(est_tot, 3),
            "ple_host_ram_gib": 0.0,
            "use_ple_disk_offload": False,
        }

    # Rule 1: Explicit llama.cpp / GGUF request (never silently switch to vLLM)
    if eff_engine_pref == "llama.cpp":
        gguf_cands = _resolve_gguf_candidates()
        if not gguf_cands:
            return {
                "ok": False,
                "code": "no_gguf_artifact",
                "http_status": 400,
                "diagnostic": (
                    f"llama.cpp / GGUF serving requested for '{clean_alias}', but no GGUF artifact is declared "
                    f"in catalog and no --gguf-repo / --gguf-file was supplied."
                ),
            }
        rejections: List[str] = []
        last_code = "insufficient_resources"
        for ga in gguf_cands:
            ok_g, g_code, g_reason = _eval_gguf_artifact(ga)
            if ok_g:
                return _build_gguf_selection(ga)
            last_code = g_code or last_code
            rejections.append(g_reason)
        return {
            "ok": False,
            "code": last_code,
            "http_status": 400 if last_code == "missing_mmproj" else 507,
            "diagnostic": (
                f"Explicit llama.cpp GGUF selection failed for '{clean_alias}' on {tier} "
                f"(VRAM={vram_total:.2f} GiB, host_RAM={eff_ram_cap:.2f} GiB, disk_free={eff_disk_free:.2f} GiB): "
                + " | ".join(rejections)
            ),
        }

    # Rule 2: Explicit vLLM request (never silently fall back to llama.cpp or PyTorch)
    if eff_engine_pref == "vllm":
        v_cands = _ordered_vllm_candidates(include_online=True)
        if not v_cands:
            return {
                "ok": False,
                "code": "invalid_precision_variant",
                "http_status": 400,
                "diagnostic": f"No vLLM precision variant matching '{eff_prec_req}' exists for '{clean_alias}'.",
            }
        rejections = []
        last_code = "insufficient_vram"
        explicit_vllm_pin = bool(eff_prec_req)
        for pk, var in v_cands:
            ok_v, v_code, v_reason, use_disk_off = _eval_vllm_variant(
                pk, var, explicit_vllm_pin=explicit_vllm_pin
            )
            if ok_v:
                return _build_vllm_selection(pk, var, use_disk_off)
            last_code = v_code or last_code
            rejections.append(v_reason)
        return {
            "ok": False,
            "code": last_code,
            "http_status": 507,
            "diagnostic": (
                f"Explicit vLLM selection failed for '{clean_alias}' on {tier} "
                f"(VRAM={vram_total:.2f} GiB, host_RAM={eff_ram_cap:.2f} GiB, disk_free={eff_disk_free:.2f} GiB): "
                + " | ".join(rejections)
                + " — Try --engine llama.cpp (GGUF), a smaller quantized variant, or a higher GPU tier."
            ),
        }

    # Rule 3: Automatic selection (`"auto"`)
    # 3a. Native/pre-quantized VRAM-resident vLLM variants first (fast path)
    auto_rejections: List[str] = []
    last_err_code = "insufficient_vram"
    v_native_cands = _ordered_vllm_candidates(include_online=bool(eff_prec_req))
    for pk, var in v_native_cands:
        ok_v, v_code, v_reason, use_disk_off = _eval_vllm_variant(pk, var)
        if ok_v:
            return _build_vllm_selection(pk, var, use_disk_off)
        last_err_code = v_code or last_err_code
        auto_rejections.append(v_reason)

    # 3b. Oversized hybrid GPU + High-RAM llama.cpp GGUF path (if weights exceed GPU VRAM)
    if not eff_prec_req or eff_prec_req not in ("BF16", "FP8", "NVFP4", "MXFP4_ONLINE", "FP8_ONLINE"):
        for ga in _resolve_gguf_candidates():
            ok_g, g_code, g_reason = _eval_gguf_artifact(ga)
            if ok_g:
                return _build_gguf_selection(ga)
            last_err_code = g_code or last_err_code
            auto_rejections.append(g_reason)

    # 3c. Online-quantized vLLM variants if no pre-quantized vLLM or GGUF fit
    if not eff_prec_req:
        for pk, var in _ordered_vllm_candidates(include_online=True):
            if not var.get("online_quantization"):
                continue
            ok_v, v_code, v_reason, use_disk_off = _eval_vllm_variant(pk, var)
            if ok_v:
                return _build_vllm_selection(pk, var, use_disk_off)
            last_err_code = v_code or last_err_code
            auto_rejections.append(v_reason)

    return {
        "ok": False,
        "code": last_err_code,
        "http_status": 507,
        "diagnostic": (
            f"Model '{clean_alias}' cannot physically fit on {tier} "
            f"(measured VRAM={vram_total:.2f} GiB, host_RAM={eff_ram_cap:.2f} GiB, disk_free={eff_disk_free:.2f} GiB): "
            + (" | ".join(auto_rejections) if auto_rejections else "no compatible vLLM or GGUF artifact declared.")
            + " Supply a fitting --gguf-repo/--gguf-file, choose a smaller model/variant, or request a larger GPU tier."
        ),
    }


def _estimate_required_disk_gb_for_model(
    model_alias: str,
    precision: Optional[str] = None,
    *,
    engine: Optional[str] = None,
    gguf_artifact: Optional[Mapping[str, Any]] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> float:
    """Returns declarative artifact disk footprint + 15.0 GiB FS-015 safety margin (zero ratio guesswork)."""
    if isinstance(gguf_artifact, Mapping):
        dg = float(gguf_artifact.get("disk_gib") or gguf_artifact.get("estimated_total_gib") or 0.0)
        if dg > 0.0:
            return round(dg + DISK_SAFETY_MARGIN_GIB, 2)
    clean_alias, inline_p = _split_alias_and_precision(model_alias)
    eff_p = normalize_precision_code(precision or inline_p)
    try:
        entry = resolve_model_profile(clean_alias, catalog_payload=catalog_payload)
    except ValueError:
        return round(20.0 + DISK_SAFETY_MARGIN_GIB, 2)
    eng = str(engine or "").strip().lower()
    if eng in ("llama.cpp", "gguf"):
        glist = [g for g in (entry.get("gguf_artifacts") or []) if isinstance(g, Mapping)]
        if glist:
            picked = next(
                (g for g in glist if eff_p and eff_p in str(g.get("variant") or "").upper()),
                glist[0],
            )
            dg = float(picked.get("disk_gib") or picked.get("estimated_total_gib") or 0.0)
            if dg > 0.0:
                return round(dg + DISK_SAFETY_MARGIN_GIB, 2)
    pvars = entry.get("precision_variants") if isinstance(entry.get("precision_variants"), Mapping) else {}
    if pvars:
        target = None
        if eff_p:
            for k, v in pvars.items():
                if isinstance(v, Mapping) and normalize_precision_code(k) == eff_p:
                    target = v
                    break
        if target is None:
            target = next((v for v in pvars.values() if isinstance(v, Mapping)), None)
        if isinstance(target, Mapping):
            dg = _variant_disk_gib(target)
            if dg > 0.0:
                return round(dg + DISK_SAFETY_MARGIN_GIB, 2)
    return round(20.0 + DISK_SAFETY_MARGIN_GIB, 2)


# ---------------------------------------------------------------------------
# Checkpoint Inspection, Format-Filtered Staging & Non-Math Header Checks
# ---------------------------------------------------------------------------

def is_qwen35_architecture(model_or_config: Any) -> bool:
    if model_or_config is None:
        return False
    cfg = getattr(model_or_config, "config", model_or_config)
    if cfg is None:
        return False
    if isinstance(cfg, Mapping):
        mt = str(cfg.get("model_type") or "").strip().lower()
        archs = cfg.get("architectures") or []
        t_cfg = cfg.get("text_config") if isinstance(cfg.get("text_config"), Mapping) else {}
        sub_mt = str(t_cfg.get("model_type") or "").strip().lower()
    else:
        mt = str(getattr(cfg, "model_type", "") or "").strip().lower()
        archs = getattr(cfg, "architectures", None) or []
        t_obj = getattr(cfg, "text_config", None)
        sub_mt = str(getattr(t_obj, "model_type", "") or "").strip().lower() if t_obj is not None else ""
    q35_types = {"qwen3_5", "qwen3_5_text", "qwen3_5_moe", "qwen3_5_moe_text"}
    if mt in q35_types or sub_mt in q35_types:
        return True
    if isinstance(archs, (list, tuple, set)):
        for arch_name in archs:
            if str(arch_name) in {
                "Qwen3_5ForConditionalGeneration",
                "Qwen3_5MoeForConditionalGeneration",
                "Qwen3_5ForCausalLM",
                "Qwen3_5MoeForCausalLM",
            }:
                return True
    return False


def inspect_checkpoint_architecture(
    model_path_or_id: Any,
    token: Any = None,
    allow_remote: bool = False,
) -> Dict[str, Any]:
    """Reads declarative checkpoint metadata (`config.json` / `model_index.json`) without any parameter-count math."""
    if isinstance(token, bool):
        allow_remote = token
        token = None
    if isinstance(model_path_or_id, (str, Path)):
        raw_str_id = str(model_path_or_id)
        p_diff = Path(raw_str_id)
        if p_diff.is_dir() and (p_diff / "model_index.json").is_file() and not (p_diff / "config.json").is_file():
            try:
                mi = json.loads((p_diff / "model_index.json").read_text(encoding="utf-8"))
            except Exception:
                mi = {}
            cls_name = str(mi.get("_class_name") or "DiffusionPipeline")
            return {
                "model_type": "diffusion_image",
                "architecture_family": "diffusion_image",
                "loader_kind": "diffusion_pipeline",
                "loader_class_name": cls_name,
                "is_qwen35_family": False,
                "quant_method": None,
                "quantization_config": None,
                "metadata_origin": "local_dir",
            }
        low_id = raw_str_id.lower()
        if not p_diff.is_dir() and any(k in low_id for k in ("flux", "z-image")):
            cls_name = "FluxPipeline" if "flux" in low_id else "ZImagePipeline"
            return {
                "model_type": "diffusion_image",
                "architecture_family": "diffusion_image",
                "loader_kind": "diffusion_pipeline",
                "loader_class_name": cls_name,
                "is_qwen35_family": False,
                "quant_method": "gguf" if "gguf" in low_id else None,
                "quantization_config": None,
                "metadata_origin": "repo_heuristic",
            }

    raw_cfg: Dict[str, Any] = {}
    origin = "dict"
    if isinstance(model_path_or_id, Mapping):
        raw_cfg = dict(model_path_or_id)
    elif hasattr(model_path_or_id, "config"):
        cfg_obj = getattr(model_path_or_id, "config")
        origin = "model_config"
        if isinstance(cfg_obj, Mapping):
            raw_cfg = dict(cfg_obj)
        elif hasattr(cfg_obj, "to_dict"):
            raw_cfg = dict(cfg_obj.to_dict())
    else:
        p = Path(str(model_path_or_id))
        if p.is_dir() and (p / "config.json").is_file():
            origin = "local_dir"
            try:
                raw_cfg = json.loads((p / "config.json").read_text(encoding="utf-8"))
            except Exception:
                raw_cfg = {}

    archs = [str(a) for a in (raw_cfg.get("architectures") or [])]
    mt = str(raw_cfg.get("model_type") or "").strip().lower()
    t_cfg = raw_cfg.get("text_config") if isinstance(raw_cfg.get("text_config"), Mapping) else {}
    q_cfg = raw_cfg.get("quantization_config") if isinstance(raw_cfg.get("quantization_config"), Mapping) else None
    q_method = str((q_cfg or {}).get("quant_method") or "").strip().lower() or None
    is_q35 = is_qwen35_architecture(raw_cfg)
    loader_kind = "conditional_generation" if is_q35 else "causal_lm"
    loader_cls = (
        "Qwen3_5MoeForConditionalGeneration"
        if ("Qwen3_5MoeForConditionalGeneration" in archs or mt in ("qwen3_5_moe", "qwen3_5_moe_text"))
        else (
            "Qwen3_5ForConditionalGeneration"
            if is_q35
            else "AutoModelForCausalLM"
        )
    )
    return {
        "model_type": mt or "causal_lm",
        "architecture_family": mt or "causal_lm",
        "loader_kind": loader_kind,
        "loader_class_name": loader_cls,
        "is_qwen35_family": is_q35,
        "quant_method": q_method,
        "quantization_config": dict(q_cfg) if q_cfg is not None else None,
        "torch_dtype": raw_cfg.get("torch_dtype") or t_cfg.get("dtype"),
        "metadata_origin": origin,
        "raw_config": raw_cfg,
    }


def _scan_safetensors_tensor_names_fast(ckpt_path: Path) -> Optional[List[str]]:
    """O(1) non-math tensor-name reader scanning `model.safetensors.index.json` or single-shard safetensors JSON headers."""
    if not ckpt_path.is_dir():
        return None
    idx_file = ckpt_path / "model.safetensors.index.json"
    if idx_file.is_file():
        try:
            idx_obj = json.loads(idx_file.read_text(encoding="utf-8"))
            wmap = idx_obj.get("weight_map") if isinstance(idx_obj, Mapping) else None
            if isinstance(wmap, Mapping) and wmap:
                return [str(k) for k in wmap.keys()]
        except Exception:
            pass
    st_files = sorted(ckpt_path.glob("*.safetensors"))
    if not st_files:
        return None
    names: List[str] = []
    for sf in st_files:
        try:
            with sf.open("rb") as fh:
                hdr_len_raw = fh.read(8)
                if len(hdr_len_raw) < 8:
                    continue
                hdr_len = struct.unpack("<Q", hdr_len_raw)[0]
                if hdr_len <= 0 or hdr_len > 64 * 1024 * 1024:
                    continue
                hdr_obj = json.loads(fh.read(hdr_len).decode("utf-8"))
                if isinstance(hdr_obj, Mapping):
                    for k in hdr_obj.keys():
                        if k != "__metadata__":
                            names.append(str(k))
        except Exception:
            continue
    return names or None


def _checkpoint_has_mtp_weights(
    ckpt_path: Path,
    spec_entry: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Non-math boolean check whether actual `mtp.*` / `model.mtp.*` tensors exist in checkpoint."""
    names = _scan_safetensors_tensor_names_fast(ckpt_path)
    if names is not None:
        return any(n.strip().lower().startswith(("mtp.", "model.mtp.")) for n in names)
    if isinstance(spec_entry, Mapping) and spec_entry.get("has_mtp") is not None:
        return bool(spec_entry["has_mtp"])
    return False


def _checkpoint_has_ple_weights(
    ckpt_path: Path,
    spec_entry: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Non-math boolean check whether Qwen4 CPU-offloaded PLE N-gram tensors exist in checkpoint."""
    names = _scan_safetensors_tensor_names_fast(ckpt_path)
    if names is not None:
        return any("ple_embedding.ngram_embedding" in n.lower() for n in names)
    if isinstance(spec_entry, Mapping):
        return bool(spec_entry.get("ple_offload") or _variant_ple_host_ram_gib(spec_entry) > 0.0)
    return False


def _resolve_gguf_entry_file(
    checkpoint_dir: Path | str,
    *,
    preferred_filename: Optional[str] = None,
    pattern: Optional[str] = None,
) -> Tuple[Optional[Path], Optional[Path], Optional[str]]:
    """Resolves the entry `.gguf` model path (shard `00001-of-0000N` for multi-shard) and optional `mmproj*.gguf`."""
    p = Path(checkpoint_dir)
    if p.is_file() and p.suffix.lower() == ".gguf":
        if p.stat().st_size <= 0:
            return None, None, f"GGUF file '{p}' is empty."
        mmproj = next(
            (c for c in sorted(p.parent.glob("*mmproj*.gguf")) if c.is_file() and c.stat().st_size > 0),
            None,
        )
        return p, mmproj, None
    if not p.is_dir():
        return None, None, f"GGUF checkpoint directory does not exist: {p}"

    all_ggufs: List[Path] = []
    for search_dir in (p, p / "gguf"):
        if search_dir.is_dir():
            for f in sorted(search_dir.iterdir()):
                if f.is_file() and f.suffix.lower() == ".gguf":
                    all_ggufs.append(f)

    mmproj_candidates = [f for f in all_ggufs if "mmproj" in f.name.lower() and f.stat().st_size > 0]
    model_candidates = [f for f in all_ggufs if "mmproj" not in f.name.lower()]
    if not model_candidates:
        return None, (mmproj_candidates[0] if mmproj_candidates else None), f"No non-mmproj .gguf files found in {p}"

    filtered = model_candidates
    if preferred_filename:
        pref_name = Path(str(preferred_filename)).name
        exact = [f for f in model_candidates if f.name == pref_name or str(f).endswith(str(preferred_filename))]
        if exact:
            filtered = exact
    elif pattern:
        pat_name = Path(str(pattern)).name
        matched = [
            f for f in model_candidates
            if fnmatch.fnmatch(f.name, pat_name) or fnmatch.fnmatch(str(f.relative_to(p)), str(pattern))
        ]
        if matched:
            filtered = matched

    # Check multi-shard completeness (`-00001-of-0000N.gguf`)
    shard_groups: Dict[Tuple[Path, str, int], Dict[int, Path]] = {}
    singles: List[Path] = []
    for f in filtered:
        m = _GGUF_SHARD_RE.match(f.name)
        if m:
            prefix, idx_s, total_s = m.group(1), int(m.group(2)), int(m.group(3))
            shard_groups.setdefault((f.parent, prefix, total_s), {})[idx_s] = f
        else:
            singles.append(f)

    mmproj_path = mmproj_candidates[0] if mmproj_candidates else None

    if shard_groups:
        # Pick the first shard group and validate ALL 1..N shards exist and are non-empty
        (s_dir, s_prefix, s_total), shard_map = next(iter(sorted(shard_groups.items(), key=lambda kv: kv[0][1])))
        missing: List[int] = []
        empty: List[str] = []
        for idx in range(1, s_total + 1):
            sf = shard_map.get(idx)
            if sf is None or not sf.is_file():
                # Also check directory directly in case preferred_filename only matched shard 1
                cand = s_dir / f"{s_prefix}-{idx:05d}-of-{s_total:05d}.gguf"
                if cand.is_file():
                    sf = cand
                    shard_map[idx] = cand
            if sf is None or not sf.is_file():
                missing.append(idx)
            elif sf.stat().st_size <= 0:
                empty.append(sf.name)
        if missing:
            return None, mmproj_path, (
                f"Incomplete multi-shard GGUF '{s_prefix}' in {s_dir}: missing shard(s) {missing} of {s_total}."
            )
        if empty:
            return None, mmproj_path, f"Empty GGUF shard file(s) in {s_dir}: {empty}."
        return shard_map[1], mmproj_path, None

    valid_singles = [f for f in singles if f.stat().st_size > 0]
    if not valid_singles:
        return None, mmproj_path, f"All matching .gguf files in {p} are empty."
    return valid_singles[0], mmproj_path, None


def _verify_checkpoint_files_fast(
    checkpoint_dir: Path | str,
    *,
    expected_engine: Optional[str] = None,
    preferred_gguf_file: Optional[str] = None,
    gguf_pattern: Optional[str] = None,
    require_mmproj: bool = False,
    require_preprocessor_config: bool = False,
) -> Tuple[bool, Optional[str]]:
    """O(shards) physical checkpoint integrity check covering safetensors, multi-shard GGUF (+ nested gguf/), mmproj, preprocessor_config, and diffusion."""
    ckpt = Path(checkpoint_dir)
    if _is_valid_local_gguf_file(ckpt):
        if require_mmproj:
            _, sibling_mmproj, _ = _resolve_gguf_entry_file(ckpt.parent, preferred_filename=ckpt.name)
            if sibling_mmproj is None:
                return False, f"Vision mode requires mmproj*.gguf projector alongside {ckpt.name} in {ckpt.parent}, but none was found."
        return True, None
    if not ckpt.is_dir():
        return False, f"Checkpoint directory does not exist: {ckpt}"

    eng_low = str(expected_engine or "").strip().lower()
    if eng_low in ("llama.cpp", "gguf"):
        entry_gguf, mmproj_path, err = _resolve_gguf_entry_file(
            ckpt,
            preferred_filename=preferred_gguf_file,
            pattern=gguf_pattern,
        )
        if entry_gguf is None:
            return False, err or f"Invalid GGUF checkpoint in {ckpt}"
        if require_mmproj and mmproj_path is None:
            return False, f"Vision mode requires mmproj*.gguf projector in {ckpt}, but none was found."
        return True, None

    model_index_path = ckpt / "model_index.json"
    if model_index_path.is_file() and model_index_path.stat().st_size > 0:
        diff_weights = [
            p for p in ckpt.rglob("*")
            if p.is_file() and p.suffix in (".safetensors", ".bin", ".gguf") and p.stat().st_size > 0
        ]
        if not diff_weights:
            return False, f"No non-empty diffusion weight files found in {ckpt}"
        return True, None

    cfg_path = ckpt / "config.json"
    if not cfg_path.is_file():
        # Auto-detect pure GGUF checkpoint dir when engine wasn't explicitly specified
        entry_gguf, mmproj_path, err = _resolve_gguf_entry_file(
            ckpt,
            preferred_filename=preferred_gguf_file,
            pattern=gguf_pattern,
        )
        if entry_gguf is not None:
            if require_mmproj and mmproj_path is None:
                return False, f"Vision mode requires mmproj*.gguf projector in {ckpt}, but none was found."
            return True, None
        return False, f"Missing config.json (and no complete GGUF files) in {ckpt}"

    if cfg_path.stat().st_size == 0:
        return False, f"Empty config.json in {ckpt}"

    has_tokenizer = any(
        (ckpt / name).is_file() and (ckpt / name).stat().st_size > 0
        for name in ("tokenizer_config.json", "tokenizer.json", "tokenizer.model", "tiktoken.model")
    )
    if not has_tokenizer:
        return False, f"Missing tokenizer metadata (tokenizer_config.json / tokenizer.json / tiktoken.model) in {ckpt}"

    if require_preprocessor_config:
        preproc_path = ckpt / "preprocessor_config.json"
        if not preproc_path.is_file() or preproc_path.stat().st_size == 0:
            return False, f"Vision mode requires non-empty preprocessor_config.json in {ckpt}, but it is missing."

    index_path = ckpt / "model.safetensors.index.json"
    if index_path.is_file():
        if index_path.stat().st_size == 0:
            return False, f"Empty model.safetensors.index.json in {ckpt}"
        try:
            idx_data = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return False, f"Corrupted model.safetensors.index.json in {ckpt}: {exc}"
        weight_map = idx_data.get("weight_map")
        if not isinstance(weight_map, dict) or not weight_map:
            return False, f"model.safetensors.index.json has empty weight_map in {ckpt}"
        for shard_name in sorted(set(str(v) for v in weight_map.values())):
            shard_file = ckpt / shard_name
            if not shard_file.is_file() or shard_file.stat().st_size == 0:
                return False, f"Missing or empty weight shard '{shard_name}' in {ckpt}"
        return True, None

    weight_files = [
        p for p in ckpt.iterdir()
        if p.is_file() and (p.suffix in (".safetensors", ".bin", ".gguf") or p.name.endswith(".pt")) and p.stat().st_size > 0
    ]
    if not weight_files:
        return False, f"No non-empty weight files (*.safetensors / *.bin / *.gguf) found in {ckpt}"
    return True, None


def validate_model_identifier_syntax(
    model_alias: str,
    hf_repo_id: Optional[str] = None,
) -> Tuple[bool, Optional[str]]:
    """Validates model_alias and optional hf_repo_id before mutating GPU memory (HTTP 400 guard; imported by platodoom.session)."""
    alias = str(model_alias or "").strip()
    if not alias:
        return False, "Model alias must be a non-empty string."
    if any(ch.isspace() for ch in alias) or "://" in alias or "\x00" in alias:
        return False, f"Malformed model identifier '{alias}'."

    if not (_is_valid_local_checkpoint_dir(alias) or _is_valid_local_gguf_file(alias)):
        if ".." in alias or alias.startswith("/") or alias.startswith("./") or alias.startswith("\\"):
            return False, f"Local checkpoint path '{alias}' does not exist or lacks config.json / .gguf weights."
        if "/" in alias:
            if not _HF_REPO_ID_RE.match(alias):
                return False, f"Invalid HuggingFace repository identifier '{alias}'. Expected '<org>/<repo>'."
        elif not _MODEL_ALIAS_TOKEN_RE.match(alias):
            return False, f"Invalid model alias syntax '{alias}'."

    if hf_repo_id is not None and str(hf_repo_id).strip():
        repo = str(hf_repo_id).strip()
        if any(ch.isspace() for ch in repo) or "://" in repo or "\x00" in repo:
            return False, f"Malformed hf_repo_id '{repo}'."
        if not (_is_valid_local_checkpoint_dir(repo) or _is_valid_local_gguf_file(repo)):
            if ".." in repo or repo.startswith("/") or repo.startswith("./") or not _HF_REPO_ID_RE.match(repo):
                return False, f"Invalid hf_repo_id '{repo}'. Expected '<org>/<repo>' or existing local checkpoint path."

    return True, None


def download_merged_model_parallel(
    local_model_dir: Path | str,
    project_id: str = DEFAULT_GCS_PROJECT_ID,
    bucket_name: str = DEFAULT_GCS_BUCKET_NAME,
    gcs_prefix: str = DEFAULT_GCS_MODEL_PREFIX,
    max_workers: int = 16,
    storage_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Downloads a GCS-hosted checkpoint in parallel."""
    target_dir = Path(local_model_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    if (target_dir / "config.json").exists() and any(target_dir.glob("*.safetensors")):
        existing_files = [p.name for p in target_dir.iterdir() if p.is_file()]
        return {"cached": True, "local_model_dir": str(target_dir), "downloaded_files": len(existing_files), "elapsed_sec": 0.0}

    t0 = time.perf_counter()
    if storage_client is None:
        import google.auth
        from google.cloud import storage

        if "google.colab" in sys.modules and not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
            from google.colab import auth

            auth.authenticate_user()
        credentials, _ = google.auth.default(quota_project_id=project_id)
        storage_client = storage.Client(project=project_id, credentials=credentials)

    bucket = storage_client.bucket(bucket_name)
    blobs = [b for b in bucket.list_blobs(prefix=gcs_prefix) if not b.name.endswith("/")]
    if not blobs:
        raise RuntimeError(f"FATAL: No model files found under gs://{bucket_name}/{gcs_prefix}")

    def _download_one(blob: Any) -> Tuple[str, int]:
        rel_path = os.path.relpath(blob.name, gcs_prefix.rstrip("/"))
        dest_file = target_dir / rel_path
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        if dest_file.exists() and blob.size and dest_file.stat().st_size == blob.size:
            return (rel_path, int(blob.size))
        blob.download_to_filename(str(dest_file))
        return (rel_path, int(blob.size or dest_file.stat().st_size))

    downloaded: List[Tuple[str, int]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(max_workers))) as pool:
        futures = [pool.submit(_download_one, b) for b in blobs]
        for fut in concurrent.futures.as_completed(futures):
            downloaded.append(fut.result())

    return {
        "cached": False,
        "local_model_dir": str(target_dir),
        "downloaded_files": len(downloaded),
        "total_bytes": sum(sz for _, sz in downloaded),
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def resolve_serving_checkpoint_source(
    model_alias: str,
    hf_repo_id: Optional[str] = None,
    total_vram_gb: float = 40.0,
    precision: Optional[str] = None,
    source: Optional[str] = None,
    storage_uri: Optional[str] = None,
    gcs_bucket: Optional[str] = None,
    gcs_prefix: Optional[str] = None,
    fallback_hf_repo_id: Optional[str] = None,
    cache_root: Path | str = "/content/models",
    *,
    engine: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
    gguf_pattern: Optional[str] = None,
    mmproj_file: Optional[str] = None,
    enable_vision: bool = False,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolves authoritative checkpoint source and format filters for either `vllm` or `llama.cpp`."""
    alias, inline_prec = _split_alias_and_precision(model_alias)
    if precision is None and inline_prec:
        precision = inline_prec

    valid, err = validate_model_identifier_syntax(alias, hf_repo_id)
    if not valid:
        raise ValueError(err or f"Invalid model identifier: {model_alias}")

    explicit_repo = str(hf_repo_id).strip() if hf_repo_id and str(hf_repo_id).strip() else None
    eff_engine = str(engine or "vllm").strip().lower()
    if eff_engine == "gguf":
        eff_engine = "llama.cpp"

    if explicit_repo and (_is_valid_local_checkpoint_dir(explicit_repo) or _is_valid_local_gguf_file(explicit_repo)):
        resolved_dir = str(Path(explicit_repo).resolve())
        return {
            "model_alias": alias,
            "engine": eff_engine,
            "source": "local",
            "local_dir": resolved_dir,
            "hf_repo_id": explicit_repo,
            "fallback_hf_repo_id": fallback_hf_repo_id,
            "precision": precision or "AUTO",
            "gguf_file": gguf_file,
            "gguf_pattern": gguf_pattern,
            "mmproj_file": mmproj_file,
            "enable_vision": bool(enable_vision),
        }

    if _is_valid_local_checkpoint_dir(alias) or _is_valid_local_gguf_file(alias):
        resolved_dir = str(Path(alias).resolve())
        return {
            "model_alias": alias,
            "engine": eff_engine,
            "source": "local",
            "local_dir": resolved_dir,
            "hf_repo_id": explicit_repo or alias,
            "fallback_hf_repo_id": fallback_hf_repo_id,
            "precision": precision or "AUTO",
            "gguf_file": gguf_file,
            "gguf_pattern": gguf_pattern,
            "mmproj_file": mmproj_file,
            "enable_vision": bool(enable_vision),
        }

    profile = resolve_model_profile(alias, catalog_payload=catalog_payload)
    if eff_engine == "llama.cpp":
        effective_repo = str(gguf_repo_id or explicit_repo or profile.get("hf_repo_id") or alias).strip()
        resolved_source = source or "hf_hub"
    else:
        effective_repo = str(explicit_repo or profile.get("hf_repo_id") or alias).strip()
        resolved_source = source or str(profile.get("source") or "hf_hub")

    eff_bucket = gcs_bucket
    eff_prefix = gcs_prefix
    eff_uri = storage_uri or str(profile.get("storage_uri") or "")
    if eff_uri.startswith("gs://"):
        without_scheme = eff_uri[len("gs://"):]
        b_part, _, p_part = without_scheme.partition("/")
        eff_bucket = eff_bucket or b_part
        eff_prefix = eff_prefix or p_part
        resolved_source = "gcs"

    if resolved_source == "gcs":
        eff_bucket = eff_bucket or DEFAULT_GCS_BUCKET_NAME
        eff_prefix = eff_prefix or f"models/v2/{alias}/"

    slug_suffix = f"--{normalize_precision_code(precision)}" if (eff_engine == "llama.cpp" and precision) else ""
    safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "--", str(effective_repo or alias)).strip("-") + slug_suffix
    target_dir = str(Path(cache_root) / safe_slug)

    return {
        "model_alias": alias,
        "engine": eff_engine,
        "source": resolved_source,
        "local_dir": target_dir,
        "hf_repo_id": effective_repo,
        "fallback_hf_repo_id": fallback_hf_repo_id or profile.get("fallback_hf_repo_id") or effective_repo,
        "gcs_bucket": eff_bucket,
        "gcs_prefix": eff_prefix,
        "gcs_project": DEFAULT_GCS_PROJECT_ID,
        "precision": precision or "AUTO",
        "gguf_file": gguf_file,
        "gguf_pattern": gguf_pattern,
        "mmproj_file": mmproj_file,
        "enable_vision": bool(enable_vision),
    }


def stage_checkpoint_to_disk(
    resolved_spec: Dict[str, Any],
    total_vram_gb: float = 40.0,
    token: Optional[str] = None,
) -> str:
    """Stages strictly ONE checkpoint format on disk:
      - `vllm`: excludes `*.gguf` / `gguf/*`.
      - `llama.cpp`: fetches ONLY target `.gguf` file/shards (+ optional `mmproj` iff `enable_vision=True`) and excludes `*.safetensors`.
    """
    src = str(resolved_spec.get("source") or "hf_hub")
    engine = str(resolved_spec.get("engine") or "vllm").strip().lower()
    if engine == "gguf":
        engine = "llama.cpp"
    local_dir_str = str(resolved_spec.get("local_dir") or "").strip()
    if not local_dir_str:
        raise ValueError("Resolved checkpoint specification is missing local_dir.")

    gguf_file = str(resolved_spec.get("gguf_file") or "").strip() or None
    gguf_pattern = str(resolved_spec.get("gguf_pattern") or "").strip() or None
    mmproj_file = str(resolved_spec.get("mmproj_file") or "").strip() or None
    enable_vision = bool(resolved_spec.get("enable_vision", False))
    require_mmproj = bool(engine == "llama.cpp" and enable_vision)
    require_preprocessor_config = bool(engine == "vllm" and enable_vision)

    target_dir = Path(local_dir_str)
    if src == "local":
        ok_fast, reason = _verify_checkpoint_files_fast(
            target_dir,
            expected_engine=engine,
            preferred_gguf_file=gguf_file,
            gguf_pattern=gguf_pattern,
            require_mmproj=require_mmproj,
            require_preprocessor_config=require_preprocessor_config,
        )
        if not ok_fast:
            raise RuntimeError(f"Local checkpoint verification failed for '{target_dir}': {reason}")
        return str(target_dir)

    if target_dir.is_dir():
        ok_cached, _ = _verify_checkpoint_files_fast(
            target_dir,
            expected_engine=engine,
            preferred_gguf_file=gguf_file,
            gguf_pattern=gguf_pattern,
            require_mmproj=require_mmproj,
            require_preprocessor_config=require_preprocessor_config,
        )
        if ok_cached:
            return str(target_dir)

    # Probe canonical Google Drive cache (`/content/drive/MyDrive/platodoom_models`) across both repo slug & alias slug
    gdrive_root = Path(os.environ.get("PLATODOOM_GDRIVE_MODELS_DIR") or "/content/drive/MyDrive/platodoom_models")
    if gdrive_root.is_dir():
        alias_slug = re.sub(r"[^A-Za-z0-9._-]+", "--", str(resolved_spec.get("model_alias") or "")).strip("-")
        repo_slug = re.sub(r"[^A-Za-z0-9._-]+", "--", str(resolved_spec.get("hf_repo_id") or "")).strip("-")
        for cand_name in dict.fromkeys(x for x in (repo_slug, alias_slug, target_dir.name) if x):
            cand_drive = gdrive_root / cand_name
            if cand_drive.is_dir():
                ok_drv, _ = _verify_checkpoint_files_fast(
                    cand_drive,
                    expected_engine=engine,
                    preferred_gguf_file=gguf_file,
                    gguf_pattern=gguf_pattern,
                    require_mmproj=require_mmproj,
                    require_preprocessor_config=require_preprocessor_config,
                )
                if ok_drv:
                    return str(cand_drive)

    target_dir.mkdir(parents=True, exist_ok=True)
    hf_token = token or os.environ.get("PLATODOOM_HF_TOKEN") or os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")

    if src == "gcs":
        gcs_err: Optional[Exception] = None
        try:
            download_merged_model_parallel(
                local_model_dir=target_dir,
                project_id=str(resolved_spec.get("gcs_project") or DEFAULT_GCS_PROJECT_ID),
                bucket_name=str(resolved_spec.get("gcs_bucket") or DEFAULT_GCS_BUCKET_NAME),
                gcs_prefix=str(resolved_spec.get("gcs_prefix") or DEFAULT_GCS_MODEL_PREFIX),
            )
            ok_gcs, gcs_reason = _verify_checkpoint_files_fast(
                target_dir,
                expected_engine=engine,
                preferred_gguf_file=gguf_file,
                gguf_pattern=gguf_pattern,
                require_mmproj=require_mmproj,
                require_preprocessor_config=require_preprocessor_config,
            )
            if ok_gcs:
                return str(target_dir)
            gcs_err = RuntimeError(f"GCS checkpoint incomplete at '{target_dir}': {gcs_reason}")
        except Exception as exc:
            gcs_err = exc
        fb_repo = str(resolved_spec.get("fallback_hf_repo_id") or "").strip()
        if not fb_repo or not _HF_REPO_ID_RE.match(fb_repo):
            raise RuntimeError(f"GCS checkpoint download failed and no valid fallback HF repo available: {gcs_err}")
        resolved_spec = dict(resolved_spec)
        resolved_spec["hf_repo_id"] = fb_repo

    repo_id = str(resolved_spec.get("hf_repo_id") or "").strip()
    if not _HF_REPO_ID_RE.match(repo_id):
        raise ValueError(f"Invalid HuggingFace repository identifier '{repo_id}'.")

    try:
        from huggingface_hub import hf_hub_download, snapshot_download

        if importlib.util.find_spec("hf_transfer") is not None:
            os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "1")
        os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")

        ignore_pats = resolve_download_ignore_patterns(
            repo_id,
            precision=str(resolved_spec.get("precision") or ""),
            engine=engine,
        )

        if engine == "llama.cpp":
            if gguf_file and "*" not in gguf_file:
                # Avoid redownloading GGUF if already verified in target_dir (e.g. text-only -> Vision upgrade)
                ok_gg_only, _ = _verify_checkpoint_files_fast(
                    target_dir,
                    expected_engine=engine,
                    preferred_gguf_file=gguf_file,
                    gguf_pattern=gguf_pattern,
                    require_mmproj=False,
                )
                if not ok_gg_only:
                    hf_hub_download(
                        repo_id=repo_id,
                        filename=gguf_file,
                        local_dir=str(target_dir),
                        token=hf_token,
                    )
                if enable_vision:
                    if mmproj_file:
                        hf_hub_download(
                            repo_id=repo_id,
                            filename=mmproj_file,
                            local_dir=str(target_dir),
                            token=hf_token,
                        )
                    else:
                        snapshot_download(
                            repo_id=repo_id,
                            local_dir=str(target_dir),
                            allow_patterns=["*mmproj*.gguf", "**/*mmproj*.gguf"],
                            ignore_patterns=ignore_pats,
                            token=hf_token,
                        )
            else:
                allow_pats: List[str] = [gguf_pattern or gguf_file or "*.gguf"]
                if enable_vision:
                    if mmproj_file:
                        allow_pats.append(mmproj_file)
                        allow_pats.append(f"**/{Path(mmproj_file).name}")
                    else:
                        allow_pats.extend(["*mmproj*.gguf", "**/*mmproj*.gguf"])
                dl_kwargs: Dict[str, Any] = {
                    "repo_id": repo_id,
                    "local_dir": str(target_dir),
                    "allow_patterns": allow_pats,
                    "ignore_patterns": ignore_pats,
                    "token": hf_token,
                }
                try:
                    dl_sig = inspect.signature(snapshot_download)
                    if "max_workers" in dl_sig.parameters or any(
                        p.kind == inspect.Parameter.VAR_KEYWORD for p in dl_sig.parameters.values()
                    ):
                        dl_kwargs["max_workers"] = 12
                except Exception:
                    pass
                snapshot_download(**dl_kwargs)
        else:
            dl_kwargs = {
                "repo_id": repo_id,
                "local_dir": str(target_dir),
                "ignore_patterns": ignore_pats,
                "token": hf_token,
            }
            try:
                dl_sig = inspect.signature(snapshot_download)
                if "max_workers" in dl_sig.parameters or any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in dl_sig.parameters.values()
                ):
                    dl_kwargs["max_workers"] = 12
            except Exception:
                pass
            snapshot_download(**dl_kwargs)
    except Exception as exc:
        exc_cls = exc.__class__.__name__
        exc_msg = str(exc)
        if exc_cls in ("RepositoryNotFoundError", "HFValidationError") or "404" in exc_msg or "Repo id must" in exc_msg:
            raise ValueError(f"HuggingFace repository '{repo_id}' not found or invalid: {exc}") from exc
        raise RuntimeError(f"Failed downloading checkpoint '{repo_id}' to '{target_dir}': {exc}") from exc

    ok_final, final_reason = _verify_checkpoint_files_fast(
        target_dir,
        expected_engine=engine,
        preferred_gguf_file=gguf_file,
        gguf_pattern=gguf_pattern,
        require_mmproj=require_mmproj,
        require_preprocessor_config=require_preprocessor_config,
    )
    if not ok_final:
        raise RuntimeError(f"Staged checkpoint '{repo_id}' at '{target_dir}' is incomplete: {final_reason}")
    return str(target_dir)


# ---------------------------------------------------------------------------
# Non-LLM Diffusion Image & Isolated TPU Loader (ZERO CUDA PyTorch LLM Fallback)
# ---------------------------------------------------------------------------

def select_model_loader_from_config(
    config_or_meta: Any,
    transformers_module: Any = None,
    diffusers_module: Any = None,
) -> Tuple[Any, str, str]:
    """Selects loader strictly for Diffusion image pipelines or isolated TPU runtimes."""
    meta = dict(config_or_meta) if isinstance(config_or_meta, Mapping) and "loader_kind" in config_or_meta else inspect_checkpoint_architecture(config_or_meta)
    loader_kind = str(meta.get("loader_kind") or "causal_lm")
    loader_cls_name = str(meta.get("loader_class_name") or "")
    arch_family = str(meta.get("architecture_family") or "causal_lm")

    if loader_kind == "diffusion_pipeline" or arch_family == "diffusion_image" or loader_cls_name.endswith("Pipeline"):
        df_mod = diffusers_module or __import__("diffusers")
        cls = (getattr(df_mod, loader_cls_name, None) if loader_cls_name else None) or getattr(df_mod, "DiffusionPipeline", None)
        if cls is None:
            raise ImportError(f"diffusers lacks '{loader_cls_name}' and 'DiffusionPipeline'.")
        return cls, "diffusion_pipeline", "diffusion_image"

    tf_mod = transformers_module or __import__("transformers")
    cls = getattr(tf_mod, "AutoModelForCausalLM")
    return cls, "causal_lm", arch_family


def default_physical_model_loader(
    model_alias: str,
    hf_repo_id: Optional[str] = None,
    total_vram_gb: float = 16.0,
    precision: Optional[str] = None,
    checkpoint_dir: Optional[str] = None,
    resolved_spec: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> Tuple[Any, Any, str]:
    """Isolated loader strictly for non-LLM Diffusion image pipelines and non-CUDA TPU runtimes.
    Refuses in-process PyTorch CUDA LLM loading per FS-015 §1.3 (CUDA LLMs MUST run via native `vLLM` or `llama.cpp`).
    """
    import torch

    spec = resolved_spec or resolve_serving_checkpoint_source(
        model_alias=model_alias,
        hf_repo_id=hf_repo_id,
        total_vram_gb=total_vram_gb,
        precision=precision,
        cache_root=kwargs.get("cache_root") or os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models"),
    )
    ckpt_dir = checkpoint_dir or stage_checkpoint_to_disk(spec, total_vram_gb=total_vram_gb)
    arch_meta = inspect_checkpoint_architecture(ckpt_dir, allow_remote=False)

    is_diffusion = (
        arch_meta.get("loader_kind") == "diffusion_pipeline"
        or arch_meta.get("architecture_family") == "diffusion_image"
    )
    is_tpu_runtime = bool(
        os.environ.get("COLAB_TPU_ADDR")
        or os.environ.get("TPU_NAME")
        or str(kwargs.get("gpu_tier") or "").startswith(("v5e", "v6e"))
    )

    if is_diffusion:
        loader_cls, _, _ = select_model_loader_from_config(arch_meta)
        compute_dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        pipe = loader_cls.from_pretrained(str(ckpt_dir), torch_dtype=compute_dtype)
        if torch.cuda.is_available() and hasattr(pipe, "to"):
            pipe = pipe.to("cuda")
        return pipe, None, str(spec.get("hf_repo_id") or hf_repo_id or model_alias)

    if not is_tpu_runtime and torch.cuda.is_available():
        raise RuntimeError(
            f"Refusing in-process PyTorch CUDA LLM loading for '{model_alias}' (FS-015 §1.3): "
            "CUDA LLMs must run exclusively through native `vLLM` or native `llama.cpp` (`llama-server`)."
        )

    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(ckpt_dir, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(ckpt_dir, torch_dtype=torch.bfloat16, trust_remote_code=True)
    if hasattr(model, "eval"):
        model.eval()
    return model, tokenizer, str(spec.get("hf_repo_id") or hf_repo_id or model_alias)


# ---------------------------------------------------------------------------
# Engine Process Slot & Runtime Provisioners (`vLLM` + On-Demand `llama.cpp`)
# ---------------------------------------------------------------------------

@dataclass
class EngineProcessSlot:
    """Tracks a native `vllm serve` or `llama-server` child process group on `127.0.0.1:<port>`."""

    alias: str
    hf_repo_id: str
    checkpoint_target: str
    port: int = 8001
    host: str = "127.0.0.1"
    engine: str = "vllm"
    memory_placement: str = "gpu_resident"
    checkpoint_id: str = ""
    precision: str = "Q4"
    weights_gb: float = 0.0
    role: str = "primary"
    agent_count: int = 1
    gpu_memory_utilization: float = 0.90
    max_model_len: int = 0
    active_context_length: int = 0
    max_num_seqs: int = 32
    max_num_batched_tokens: Optional[int] = None
    argv: List[str] = field(default_factory=list)
    resolved_flags: Dict[str, Any] = field(default_factory=dict)
    process: Optional[Any] = None
    pid: Optional[int] = None
    pgid: Optional[int] = None
    log_path: Optional[str] = None
    healthy: bool = False
    started_at: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        if not self.checkpoint_id:
            self.checkpoint_id = self.checkpoint_target
        if not self.active_context_length:
            self.active_context_length = int(self.max_model_len)
        elif not self.max_model_len:
            self.max_model_len = int(self.active_context_length)

    @property
    def vision(self) -> bool:
        return bool((self.resolved_flags or {}).get("vision", False))


# Backward-compatible alias
VLLMProcessSlot = EngineProcessSlot


def _parse_optional_bool_flag(raw: Any, *, field_name: str = "enable_vision") -> Optional[bool]:
    """Strictly parses an optional boolean toggle (`None`, `bool`, or `'1'/'0'/'true'/'false'/'yes'/'no'/'on'/'off'`)."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)) and raw in (0, 1):
        return bool(int(raw))
    if isinstance(raw, str):
        s = raw.strip().lower()
        if not s:
            return None
        if s in ("1", "true", "yes", "on"):
            return True
        if s in ("0", "false", "no", "off"):
            return False
    raise ValueError(f"Invalid boolean value for '{field_name}': {raw!r}. Expected true/false or 1/0.")


def _resolve_env_vision_toggle() -> Optional[bool]:
    for env_key in ("SANDCASTLE_VLLM_ENABLE_VISION", "SANDCASTLE_VLLM_ENABLE_VLM"):
        raw = os.environ.get(env_key)
        if raw is not None and str(raw).strip() != "":
            return _parse_optional_bool_flag(raw, field_name=env_key)
    lang_only = _parse_optional_bool_flag(
        os.environ.get("SANDCASTLE_VLLM_LANGUAGE_ONLY"),
        field_name="SANDCASTLE_VLLM_LANGUAGE_ONLY",
    )
    if lang_only is True:
        return False
    return None


_VENV_FST_CACHE: Dict[str, bool] = {}
_VLLM_CAPABILITIES_CACHE: Dict[str, Dict[str, Any]] = {}
_LLAMA_CAPABILITIES_CACHE: Dict[str, Dict[str, Any]] = {}


def _default_vllm_serve_capabilities(vllm_bin: str = "") -> Dict[str, Any]:
    return {
        "probed": False,
        "vllm_bin": str(vllm_bin or "").strip(),
        "supports_max_model_len_auto": True,
        "max_model_len_auto_token": "auto",
        "supports_kv_offloading_size": True,
        "supports_kv_offloading_backend": True,
        "supports_engram_config": True,
        "supports_indexer_kv_dtype": True,
        "probe_error": None,
    }


def _detect_vllm_serve_capabilities(
    vllm_bin: str,
    *,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """O(1)-cached spawn-time CLI capability detector inspecting `[vllm_bin, "serve", "--help"]`."""
    key = str(vllm_bin or "").strip()
    if not force_refresh and key in _VLLM_CAPABILITIES_CACHE:
        return dict(_VLLM_CAPABILITIES_CACHE[key])
    if not key or not os.path.isfile(key):
        return _default_vllm_serve_capabilities(key)

    caps: Dict[str, Any] = {
        "probed": True,
        "vllm_bin": key,
        "supports_max_model_len_auto": False,
        "max_model_len_auto_token": None,
        "supports_kv_offloading_size": False,
        "supports_kv_offloading_backend": False,
        "supports_engram_config": False,
        "supports_indexer_kv_dtype": False,
        "probe_error": None,
    }
    try:
        proc = subprocess.run(
            [key, "serve", "--help"],
            capture_output=True,
            text=True,
            timeout=25.0,
        )
        help_text = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        if proc.returncode != 0 and not help_text:
            caps["probe_error"] = f"vllm serve --help exited with code {proc.returncode}"
            _VLLM_CAPABILITIES_CACHE[key] = dict(caps)
            return dict(caps)

        mml_match = re.search(
            r"--max-model-len\b(.*?)(?=\n\s+--[a-zA-Z0-9]|\Z)",
            help_text,
            re.DOTALL,
        )
        if mml_match:
            mml_sec = mml_match.group(1)
            if re.search(r'(?:^|[\s"\'`(=,/])auto(?:[\s"\'`),./;]|$)', mml_sec, re.IGNORECASE):
                caps["supports_max_model_len_auto"] = True
                caps["max_model_len_auto_token"] = "auto"
            elif re.search(r'(?:^|[\s"\'`(=,/])-1(?:[\s"\'`),./;]|$)', mml_sec):
                caps["supports_max_model_len_auto"] = True
                caps["max_model_len_auto_token"] = "-1"

        caps["supports_kv_offloading_size"] = bool(re.search(r"--kv-offloading-size\b", help_text))
        caps["supports_kv_offloading_backend"] = bool(re.search(r"--kv-offloading-backend\b", help_text))
        caps["supports_engram_config"] = bool(re.search(r"--engram-config\b", help_text))
        caps["supports_indexer_kv_dtype"] = bool(
            re.search(r"--attention-config\.indexer_kv_dtype\b", help_text)
            or (re.search(r"--attention-config\b", help_text) and "indexer_kv_dtype" in help_text)
        )
    except Exception as exc:
        caps["probe_error"] = str(exc)

    _VLLM_CAPABILITIES_CACHE[key] = dict(caps)
    return dict(caps)


def _default_llama_server_capabilities(llama_server_bin: str = "") -> Dict[str, Any]:
    return {
        "probed": False,
        "llama_server_bin": str(llama_server_bin or "").strip(),
        "supports_fit": True,
        "supports_fit_ctx": True,
        "supports_fit_target": True,
        "supports_kv_unified": True,
        "supports_flash_attn": True,
        "supports_cache_type_k": True,
        "supports_cache_type_v": True,
        "probe_error": None,
    }


def _detect_llama_server_capabilities(
    llama_server_bin: str,
    *,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """O(1)-cached spawn-time CLI capability detector inspecting `[llama_server_bin, "--help"]`."""
    key = str(llama_server_bin or "").strip()
    if not force_refresh and key in _LLAMA_CAPABILITIES_CACHE:
        return dict(_LLAMA_CAPABILITIES_CACHE[key])
    if not key or not os.path.isfile(key):
        return _default_llama_server_capabilities(key)

    caps: Dict[str, Any] = {
        "probed": True,
        "llama_server_bin": key,
        "supports_fit": False,
        "supports_fit_ctx": False,
        "supports_fit_target": False,
        "supports_kv_unified": False,
        "supports_flash_attn": False,
        "supports_cache_type_k": False,
        "supports_cache_type_v": False,
        "probe_error": None,
    }
    try:
        install_root = Path(key).parent.parent if (os.path.isabs(key) or os.sep in key) else Path(LLAMA_CPP_INSTALL_DIR)
        proc = subprocess.run(
            [key, "--help"],
            capture_output=True,
            text=True,
            timeout=15.0,
            env=_llama_cpp_env_for_dir(install_root),
        )
        help_text = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        if proc.returncode != 0 and not help_text:
            caps["probe_error"] = f"llama-server --help exited with code {proc.returncode}"
            _LLAMA_CAPABILITIES_CACHE[key] = dict(caps)
            return dict(caps)

        caps["supports_fit"] = bool(re.search(r"(?:--fit|-fit)(?:\s|=|,|$)", help_text))
        caps["supports_fit_ctx"] = bool(re.search(r"--fit-ctx\b", help_text))
        caps["supports_fit_target"] = bool(re.search(r"--fit-target\b", help_text))
        caps["supports_kv_unified"] = bool(re.search(r"(?:--kv-unified|-kvu)\b", help_text))
        caps["supports_flash_attn"] = bool(re.search(r"(?:--flash-attn|-fa)\b", help_text))
        caps["supports_cache_type_k"] = bool(re.search(r"(?:--cache-type-k|-ctk)\b", help_text))
        caps["supports_cache_type_v"] = bool(re.search(r"(?:--cache-type-v|-ctv)\b", help_text))
    except Exception as exc:
        caps["probe_error"] = str(exc)

    _LLAMA_CAPABILITIES_CACHE[key] = dict(caps)
    return dict(caps)


def _is_qwen4_model_target(
    model_alias: str = "",
    model_type: str = "",
    meta: Optional[Mapping[str, Any]] = None,
    ckpt_str: str = "",
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> bool:
    """Deterministic predicate returning True iff target model/checkpoint is Qwen4 (`qwen4_moe`)."""
    clean = str(model_alias or "").strip().split("@", 1)[0].strip().lower()
    mt = str(model_type or "").strip().lower()
    if mt in ("qwen4_moe", "qwen4_moe_text", "qwen4"):
        return True
    payload = _load_ssot_catalog_payload(catalog_payload=catalog_payload)
    q4_aliases = {str(a).lower() for a in (payload.get("qwen4_model_aliases") or [])}
    if clean in q4_aliases:
        return True
    entry = (payload.get("models") or {}).get(str(model_alias or "").split("@", 1)[0].strip())
    if isinstance(entry, Mapping) and (entry.get("is_qwen4_family") or entry.get("requires_qwen4_vllm")):
        return True
    if any(tok in clean for tok in ("qwen4", "qwen4_moe", "cyber-frost-35b", "cyberfrost-35b")):
        return True
    if isinstance(meta, Mapping):
        mmt = str(meta.get("model_type") or "").strip().lower()
        tcfg = meta.get("text_config") if isinstance(meta.get("text_config"), Mapping) else {}
        tmt = str(tcfg.get("model_type") or "").strip().lower()
        if mmt in ("qwen4_moe", "qwen4_moe_text", "qwen4") or tmt in ("qwen4_moe", "qwen4_moe_text", "qwen4"):
            return True
        archs = meta.get("architectures") or []
        if isinstance(archs, (list, tuple)) and any("Qwen4Moe" in str(a) for a in archs):
            return True
    ckpt_low = str(ckpt_str or "").strip().lower()
    if any(tok in ckpt_low for tok in ("qwen4-35b", "qwen4_moe", "cyber-frost-35b", "cyberfrost-35b")):
        return True
    return False


def _resolve_vllm_bin_for_model(
    model_alias: str,
    model_type: str = "",
    explicit_vllm_bin: Optional[str] = None,
    meta: Optional[Mapping[str, Any]] = None,
    ckpt_str: str = "",
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> str:
    """Routes Qwen4 models strictly to `/opt/vllm-qwen4-venv/bin/vllm` and standard models to `/opt/vllm-venv/bin/vllm`."""
    if explicit_vllm_bin and str(explicit_vllm_bin).strip():
        return str(explicit_vllm_bin).strip()
    if _is_qwen4_model_target(model_alias, model_type=model_type, meta=meta, ckpt_str=ckpt_str, catalog_payload=catalog_payload):
        env_q4 = os.environ.get("PLATODOOM_QWEN4_VLLM_BIN", "").strip()
        if env_q4:
            return env_q4
        q4_rt = _get_runtime_config("qwen4_runtime", catalog_payload=catalog_payload)
        return str(q4_rt.get("vllm_bin") or QWEN4_VLLM_BIN)
    env_bin = os.environ.get("PLATODOOM_VLLM_BIN", "").strip()
    if env_bin and QWEN4_VLLM_VENV_DIR not in env_bin:
        return env_bin
    std_rt = _get_runtime_config("vllm_standard_runtime", catalog_payload=catalog_payload)
    std_bin = str(std_rt.get("vllm_bin") or DEFAULT_VLLM_BIN)
    if Path(std_bin).exists():
        return std_bin
    return std_bin


def _resolve_llama_server_bin(
    explicit_bin: Optional[str] = None,
    *,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> str:
    if explicit_bin and str(explicit_bin).strip():
        return str(explicit_bin).strip()
    env_bin = os.environ.get("PLATODOOM_LLAMA_SERVER_BIN", "").strip()
    if env_bin:
        return env_bin
    rt = _get_runtime_config("llama_cpp_runtime", catalog_payload=catalog_payload)
    return str(rt.get("server_bin") or LLAMA_CPP_SERVER_BIN)


def _detect_target_venv_fastsafetensors(resolved_bin: str) -> bool:
    """O(1) site-packages check cached per binary path."""
    if os.environ.get("PLATODOOM_ENABLE_FASTSAFETENSORS") == "1":
        return True
    key = str(resolved_bin or "").strip()
    if key in _VENV_FST_CACHE:
        return _VENV_FST_CACHE[key]
    found = False
    bin_path = Path(key)
    if key and (bin_path.is_absolute() or os.sep in key):
        venv_root = bin_path.parent.parent
        lib_dir = venv_root / "lib"
        if lib_dir.is_dir():
            for sp_dir in lib_dir.glob("python*/site-packages"):
                if (sp_dir / "fastsafetensors").exists() or any(sp_dir.glob("fastsafetensors-*.dist-info")):
                    found = True
                    break
    else:
        found = importlib.util.find_spec("fastsafetensors") is not None
    _VENV_FST_CACHE[key] = found
    return found


def _check_host_ram_for_ple_offload(
    *,
    model_alias: str,
    resolved_precision: str,
    ple_host_ram_gib: float,
    host_ram_gb: Optional[float] = None,
    host_available_ram_gb: Optional[float] = None,
    allow_disk_offload: bool = False,
) -> Dict[str, Any]:
    """Factual physical host RAM check for Qwen4 CPU PLE tables (zero arbitrary headroom subtraction)."""
    eff_ple_gib = float(ple_host_ram_gib or 0.0)
    if eff_ple_gib <= 0.0:
        eff_ple_gib = 38.15 if str(resolved_precision or "").upper() == "BF16" else 19.07
    has_proc_meminfo = Path("/proc/meminfo").is_file()
    det_total, det_avail = _read_host_ram_gib() if has_proc_meminfo else (None, None)
    eff_total = float(host_ram_gb) if host_ram_gb is not None else det_total
    eff_avail = float(host_available_ram_gb) if host_available_ram_gb is not None else det_avail
    eff_ram_cap = (
        eff_total
        if (eff_total is not None and eff_total > 0.0)
        else (eff_avail if (eff_avail is not None and eff_avail > 0.0) else None)
    )

    use_disk_offload = False
    if eff_ram_cap is not None and eff_ple_gib >= eff_ram_cap:
        if allow_disk_offload:
            use_disk_offload = True
        else:
            raise RuntimeError(
                f"Insufficient physical Colab host RAM for '{model_alias}' ({resolved_precision}) PLE CPU offload: "
                f"host_RAM={eff_ram_cap:.1f} GiB <= PLE table {eff_ple_gib:.2f} GiB. "
                f"Use a High-RAM Colab runtime or set PLATODOOM_ALLOW_PLE_DISK_OFFLOAD=1."
            )
    return {
        "ok": True,
        "ple_host_ram_gib": round(eff_ple_gib, 3),
        "required_host_ram_gib": round(eff_ple_gib, 3),
        "detected_total_gib": round(eff_total, 2) if eff_total is not None else None,
        "detected_available_gib": round(eff_avail, 2) if eff_avail is not None else None,
        "use_ple_disk_offload": use_disk_offload,
    }


def _needs_vllm_auto_context(explicit_max_model_len: Optional[int] = None) -> bool:
    """Returns False iff an explicit positive max_model_len override is supplied (param or env)."""
    if explicit_max_model_len is not None:
        try:
            if int(explicit_max_model_len) > 0:
                return False
        except (TypeError, ValueError):
            pass
    raw_env = str(os.environ.get("PLATODOOM_MAX_MODEL_LEN") or "").strip()
    if raw_env:
        try:
            if int(raw_env) > 0:
                return False
        except ValueError:
            pass
    return True


def _is_standard_vllm_venv_sentinel_ready(
    venv_dir: Path | str = DEFAULT_VLLM_VENV_DIR,
    *,
    vllm_spec: Optional[str] = None,
    require_auto_context: Optional[bool] = None,
) -> bool:
    """Returns True iff isolated standard vLLM venv exists with matching `vllm_spec` and (when needed) verified auto-context support."""
    vdir = Path(venv_dir)
    vllm_bin = vdir / "bin" / "vllm"
    py_bin = vdir / "bin" / "python"
    sentinel_path = vdir / ".platodoom_vllm_ready.json"
    if not (vllm_bin.is_file() and py_bin.is_file() and sentinel_path.is_file()):
        return False
    expected_spec = str(vllm_spec or DEFAULT_VLLM_SPEC).strip()
    eff_req_auto = _needs_vllm_auto_context() if require_auto_context is None else bool(require_auto_context)
    try:
        sdata = json.loads(sentinel_path.read_text(encoding="utf-8"))
        if not (isinstance(sdata, dict) and str(sdata.get("vllm_spec") or "").strip() == expected_spec):
            return False
        if eff_req_auto:
            return bool(
                sdata.get("supports_max_model_len_auto") is True
                and str(sdata.get("max_model_len_auto_token") or "").strip() in ("auto", "-1")
            )
        return True
    except Exception:
        return False


def _verify_standard_vllm_auto_context_or_raise(
    vllm_bin: str,
    *,
    explicit_max_model_len: Optional[int] = None,
    vllm_spec: Optional[str] = None,
) -> Dict[str, Any]:
    """Probes `[vllm_bin, 'serve', '--help']` and raises `VLLMStartupError(error_code='unsupported_vllm_auto_context')` if auto-context is required but unsupported."""
    caps = _detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)
    if _needs_vllm_auto_context(explicit_max_model_len) and not caps.get("supports_max_model_len_auto"):
        spec_label = str(vllm_spec or DEFAULT_VLLM_SPEC).strip()
        probe_err = str(caps.get("probe_error") or "").strip()
        suffix = f" (probe_error={probe_err})" if probe_err else ""
        raise VLLMStartupError(
            f"Installed standard vLLM binary '{vllm_bin}' ({spec_label}) does not support native automatic "
            f"context-length sizing (--max-model-len auto / -1){suffix}; refusing to proceed to weight staging "
            f"or hand-rolled memory math. Align to a compatible vLLM build, switch to llama.cpp/GGUF, or supply "
            f"an explicit --max-model-len.",
            error_code="unsupported_vllm_auto_context",
            http_status=500,
            root_cause_line=f"unsupported_vllm_auto_context: {vllm_bin} lacks --max-model-len auto / -1",
            diagnostic_excerpt=f"unsupported_vllm_auto_context: {vllm_bin} ({spec_label}) lacks --max-model-len auto / -1{suffix}",
            engine="vllm",
        )
    return caps


def _is_qwen4_venv_sentinel_ready(
    venv_dir: Path | str,
    *,
    wheel_spec: Optional[str] = None,
    tf_spec: str = QWEN4_TRANSFORMERS_SPEC,
) -> bool:
    """Returns True iff isolated Qwen4 venv exists with matching wheel, transformers, and verified FlashInfer kernels."""
    vdir = Path(venv_dir)
    vllm_bin = vdir / "bin" / "vllm"
    py_bin = vdir / "bin" / "python"
    sentinel_path = vdir / ".platodoom_qwen4_ready.json"
    if not (vllm_bin.is_file() and py_bin.is_file() and sentinel_path.is_file()):
        return False
    expected_wheel = wheel_spec or os.environ.get("PLATODOOM_QWEN4_VLLM_WHEEL") or QWEN4_VLLM_WHEEL_SPEC
    try:
        sdata = json.loads(sentinel_path.read_text(encoding="utf-8"))
        return bool(
            isinstance(sdata, dict)
            and sdata.get("wheel_spec") == expected_wheel
            and sdata.get("transformers_spec", tf_spec) == tf_spec
            and sdata.get("kernels_verified") is True
        )
    except Exception:
        return False


def _ensure_target_vllm_venv_installed(
    *,
    is_qwen4: bool,
    require_auto_context: Optional[bool] = None,
) -> str:
    """Provisions strictly the target isolated vLLM venv on demand (zero legacy quantization wrappers, zero cross-contamination)."""
    if is_qwen4:
        venv_dir = os.environ.get("PLATODOOM_QWEN4_VENV") or QWEN4_VLLM_VENV_DIR
        vllm_bin = os.path.join(venv_dir, "bin", "vllm")
        py_bin = os.path.join(venv_dir, "bin", "python")
        sentinel_path = os.path.join(venv_dir, ".platodoom_qwen4_ready.json")
        wheel_spec = os.environ.get("PLATODOOM_QWEN4_VLLM_WHEEL") or QWEN4_VLLM_WHEEL_SPEC
        index_url = os.environ.get("PLATODOOM_QWEN4_VLLM_INDEX") or QWEN4_VLLM_WHEEL_INDEX_URL
        tf_spec = QWEN4_TRANSFORMERS_SPEC
        if _is_qwen4_venv_sentinel_ready(venv_dir, wheel_spec=wheel_spec, tf_spec=tf_spec):
            return vllm_bin

        def _run_install_checked(cmd: List[str]) -> str:
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-1600:]
                raise RuntimeError(
                    f"Isolated Qwen4 vLLM venv setup failed (exit {proc.returncode}) for {cmd} "
                    f"(refusing fallback to vLLM 0.33.0):\n{tail}"
                )
            return (proc.stdout or "").strip()

        if not os.path.isfile(py_bin):
            _run_install_checked(["uv", "venv", "--python", "3.12", "--seed", venv_dir])
        _run_install_checked([
            "uv", "pip", "install",
            "--python", py_bin,
            "--torch-backend=auto",
            "--index-strategy", "unsafe-best-match",
            "--prerelease=allow",
            "--extra-index-url", index_url,
            wheel_spec,
            tf_spec,
            "tiktoken",
            "ninja",
            "pip",
            "pillow",
            "hf_transfer",
            "fastsafetensors",
            "packaging",
        ])
        if not os.path.isfile(vllm_bin):
            raise RuntimeError(f"Missing isolated Qwen4 vLLM binary '{vllm_bin}' after installation.")
        fi_dl_code = "\n".join([
            "import importlib.metadata, importlib.util, os, subprocess, sys, torch",
            "from packaging.version import Version",
            "from vllm.utils.flashinfer import has_flashinfer_jit_cache_wheels",
            "if importlib.util.find_spec('flashinfer') is None:",
            "    sys.exit(0)",
            "fi_ver = Version(importlib.metadata.version('flashinfer-python')).public",
            "def _pub(dist):",
            "    try:",
            "        return Version(importlib.metadata.version(dist)).public",
            "    except importlib.metadata.PackageNotFoundError:",
            "        return None",
            "need_jit = has_flashinfer_jit_cache_wheels()",
            "if _pub('flashinfer-cubin') == fi_ver and ((not need_jit) or _pub('flashinfer-jit-cache') == fi_ver):",
            "    sys.exit(0)",
            "env = {**os.environ, 'FLASHINFER_DISABLE_VERSION_CHECK': '1'}",
            "if need_jit:",
            "    cmd = [sys.executable, '-m', 'flashinfer', 'download-kernels']",
            "    if torch.cuda.is_available():",
            "        cmd.extend(['--mode', 'minimal'])",
            "else:",
            "    cmd = [sys.executable, '-m', 'flashinfer', 'install-cubin-wheel']",
            "sys.exit(subprocess.run(cmd, env=env, check=False).returncode)",
        ])
        _run_install_checked([py_bin, "-c", fi_dl_code])
        gate_code = "\n".join([
            "import importlib.metadata, importlib.util, vllm, transformers, tiktoken, vllm.models.qwen4_exp, vllm.parser.qwen4",
            "from packaging.version import Version",
            "from vllm.utils.flashinfer import has_flashinfer_jit_cache_wheels",
            "assert Version(transformers.__version__) >= Version('5.25.0'), f'transformers too old: {transformers.__version__}'",
            "assert hasattr(transformers, 'Qwen4ExpConfig') or hasattr(transformers, 'Qwen4MoeConfig'), "
            "f'transformers {transformers.__version__} missing Qwen4ExpConfig/Qwen4MoeConfig'",
            "fi_ver = cubin_ver = jit_ver = None",
            "if importlib.util.find_spec('flashinfer') is not None:",
            "    fi_ver = Version(importlib.metadata.version('flashinfer-python')).public",
            "    cubin_ver = Version(importlib.metadata.version('flashinfer-cubin')).public",
            "    assert cubin_ver == fi_ver, f'flashinfer-cubin {cubin_ver} != flashinfer-python {fi_ver}'",
            "    if has_flashinfer_jit_cache_wheels():",
            "        jit_ver = Version(importlib.metadata.version('flashinfer-jit-cache')).public",
            "        assert jit_ver == fi_ver, f'flashinfer-jit-cache {jit_ver} != flashinfer-python {fi_ver}'",
            "print(f'QWEN4_ENGINE_VERIFIED vllm={vllm.__version__} transformers={transformers.__version__} flashinfer={fi_ver} cubin={cubin_ver} jit_cache={jit_ver}')",
        ])
        gate_out = _run_install_checked([py_bin, "-c", gate_code])
        try:
            Path(sentinel_path).write_text(
                json.dumps({
                    "wheel_spec": wheel_spec,
                    "index_url": index_url,
                    "transformers_spec": tf_spec,
                    "kernels_verified": True,
                    "verified_out": gate_out,
                    "ts": time.time(),
                }),
                encoding="utf-8",
            )
        except OSError:
            pass
        _VENV_FST_CACHE.pop(vllm_bin, None)
        _VLLM_CAPABILITIES_CACHE.pop(vllm_bin, None)
        return vllm_bin

    venv_dir = os.environ.get("PLATODOOM_VLLM_VENV") or DEFAULT_VLLM_VENV_DIR
    vllm_bin = os.path.join(venv_dir, "bin", "vllm")
    py_bin = os.path.join(venv_dir, "bin", "python")
    sentinel_path = os.path.join(venv_dir, ".platodoom_vllm_ready.json")
    std_rt = _get_runtime_config("vllm_standard_runtime")
    std_vllm_spec = str(std_rt.get("vllm_spec") or DEFAULT_VLLM_SPEC).strip()
    eff_req_auto = _needs_vllm_auto_context() if require_auto_context is None else bool(require_auto_context)
    if _is_standard_vllm_venv_sentinel_ready(
        venv_dir,
        vllm_spec=std_vllm_spec,
        require_auto_context=eff_req_auto,
    ):
        return vllm_bin

    def _run_std_checked(cmd: List[str]) -> str:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            tail = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-1600:]
            raise RuntimeError(f"Isolated standard /opt/vllm-venv setup failed (exit {proc.returncode}) for {cmd}:\n{tail}")
        return (proc.stdout or "").strip()

    if not os.path.isfile(py_bin):
        _run_std_checked(["uv", "venv", "--python", "3.12", venv_dir])
    std_pkgs = list(std_rt.get("runtime_packages") or ["ninja", "pillow", "hf_transfer", "fastsafetensors"])
    _run_std_checked([
        "uv", "pip", "install",
        "--python", py_bin,
        "--torch-backend=auto",
        std_vllm_spec,
        *std_pkgs,
    ])
    if not os.path.isfile(vllm_bin):
        raise RuntimeError(f"Missing isolated standard vLLM binary '{vllm_bin}' after installation.")

    caps = _detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)
    if eff_req_auto and not caps.get("supports_max_model_len_auto"):
        upgrade_spec = str(
            os.environ.get("PLATODOOM_VLLM_AUTO_CONTEXT_UPGRADE_SPEC")
            or std_rt.get("auto_context_upgrade_spec")
            or ""
        ).strip()
        if upgrade_spec:
            upgrade_index = str(
                os.environ.get("PLATODOOM_VLLM_AUTO_CONTEXT_INDEX_URL")
                or std_rt.get("auto_context_index_url")
                or ""
            ).strip()
            upgrade_cmd = [
                "uv", "pip", "install",
                "--python", py_bin,
                "--torch-backend=auto",
            ]
            if upgrade_index:
                upgrade_cmd.extend([
                    "--index-strategy", "unsafe-best-match",
                    "--prerelease=allow",
                    "--extra-index-url", upgrade_index,
                ])
            upgrade_cmd.append(upgrade_spec)
            _run_std_checked(upgrade_cmd)
            caps = _detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)
        if not caps.get("supports_max_model_len_auto"):
            try:
                Path(sentinel_path).unlink(missing_ok=True)
            except OSError:
                pass
            _VENV_FST_CACHE.pop(vllm_bin, None)
            _VLLM_CAPABILITIES_CACHE.pop(vllm_bin, None)
            _verify_standard_vllm_auto_context_or_raise(
                vllm_bin,
                explicit_max_model_len=None,
                vllm_spec=std_vllm_spec,
            )

    _run_std_checked([vllm_bin, "download-kernels"])
    try:
        Path(sentinel_path).write_text(
            json.dumps({
                "vllm_spec": std_vllm_spec,
                "supports_max_model_len_auto": bool(caps.get("supports_max_model_len_auto")),
                "max_model_len_auto_token": caps.get("max_model_len_auto_token"),
                "probed": bool(caps.get("probed")),
                "ts": time.time(),
            }),
            encoding="utf-8",
        )
    except OSError:
        pass
    _VENV_FST_CACHE.pop(vllm_bin, None)
    _VLLM_CAPABILITIES_CACHE.pop(vllm_bin, None)
    return vllm_bin


def _is_llama_cpp_sentinel_ready(install_dir: Path | str = LLAMA_CPP_INSTALL_DIR) -> bool:
    """O(1) check whether CUDA `llama-server` is installed and verified."""
    idir = Path(install_dir)
    srv_bin = idir / "bin" / "llama-server"
    sentinel = idir / ".platodoom_llama_cpp_ready.json"
    if not (srv_bin.is_file() and os.access(str(srv_bin), os.X_OK) and sentinel.is_file()):
        return False
    try:
        sdata = json.loads(sentinel.read_text(encoding="utf-8"))
        return bool(isinstance(sdata, dict) and sdata.get("cuda_verified") is True)
    except Exception:
        return False


def _detect_colab_cuda_major_minor() -> str:
    try:
        import torch

        if getattr(torch.version, "cuda", None):
            return str(torch.version.cuda).strip()
    except Exception:
        pass
    try:
        proc = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=5)
        m = re.search(r"CUDA Version:\s*([0-9]+\.[0-9]+)", proc.stdout or "")
        if m:
            return m.group(1)
    except Exception:
        pass
    return "12.4"


def _llama_cpp_env_for_dir(install_dir: Path | str) -> Dict[str, str]:
    idir = Path(install_dir)
    env = dict(os.environ)
    extra_libs = [str(p) for p in (idir / "lib", idir / "bin", idir) if p.is_dir()]
    cur_ld = env.get("LD_LIBRARY_PATH", "")
    merged = [p for p in (*extra_libs, *(cur_ld.split(":") if cur_ld else [])) if p]
    if merged:
        env["LD_LIBRARY_PATH"] = ":".join(dict.fromkeys(merged))
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _verify_llama_server_cuda_binary(server_bin: str, install_dir: Path) -> Tuple[str, str]:
    """Fail-fast gate verifying `llama-server --version` and CUDA backend enumeration via `--list-devices`."""
    env = _llama_cpp_env_for_dir(install_dir)
    ver_proc = subprocess.run([server_bin, "--version"], capture_output=True, text=True, env=env, timeout=20)
    if ver_proc.returncode != 0:
        tail = ((ver_proc.stdout or "") + "\n" + (ver_proc.stderr or "")).strip()[-1200:]
        raise RuntimeError(f"llama-server --version failed (exit {ver_proc.returncode}): {tail}")
    ver_out = ((ver_proc.stdout or "") + "\n" + (ver_proc.stderr or "")).strip()

    dev_proc = subprocess.run([server_bin, "--list-devices"], capture_output=True, text=True, env=env, timeout=20)
    dev_out = ((dev_proc.stdout or "") + "\n" + (dev_proc.stderr or "")).strip()
    if dev_proc.returncode != 0:
        raise RuntimeError(f"llama-server --list-devices failed (exit {dev_proc.returncode}): {dev_out[-1200:]}")
    if "CUDA" not in dev_out.upper() and "NVIDIA" not in dev_out.upper():
        raise RuntimeError(
            f"llama-server CUDA verification failed — refusing silent CPU-only fallback! "
            f"--list-devices output:\n{dev_out[-1200:]}"
        )
    return ver_out, dev_out


def _detect_local_cuda_arch_code() -> str:
    """Detects single local NVIDIA SM architecture code (e.g., '75', '80', '89', '90', '120') for minimal cmake builds."""
    try:
        import torch

        if torch.cuda.is_available():
            maj, min_ = torch.cuda.get_device_capability(0)
            if maj >= 7:
                return f"{maj}{min_}"
    except Exception:
        pass
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=compute_cap", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        first = (proc.stdout or "").strip().splitlines()[0].strip() if (proc.stdout or "").strip() else ""
        if "." in first:
            maj_s, min_s = first.split(".", 1)
            if maj_s.isdigit() and min_s.isdigit() and int(maj_s) >= 7:
                return f"{int(maj_s)}{int(min_s)}"
    except Exception:
        pass
    return "80"


def _select_llama_cpp_cuda_release_assets(
    releases: Sequence[Mapping[str, Any]],
    cuda_ver: str = "12.4",
) -> List[Tuple[str, str, Optional[str]]]:
    """Selects real Ubuntu x64 CUDA `llama-server` release tarballs (strictly excluding `cudart-*` runtime-only archives)
    paired with each release's matching companion `cudart-*` archive when published.
    Returns ordered `(tag, bin_download_url, cudart_download_url)` tuples preferring matching CUDA major/minor versions.
    """
    ver_clean = str(cuda_ver or "12.4").strip()
    major = ver_clean.split(".", 1)[0] if "." in ver_clean else "12"
    ver_compact = ver_clean.replace(".", "")
    selected: List[Tuple[str, str, Optional[str]]] = []

    for rel in releases:
        if not isinstance(rel, Mapping) or rel.get("draft"):
            continue
        tag = str(rel.get("tag_name") or "").strip()
        assets = rel.get("assets") or []
        bin_assets: List[Mapping[str, Any]] = []
        cudart_by_name: Dict[str, str] = {}
        cudart_assets: List[Mapping[str, Any]] = []

        for a in assets:
            if not isinstance(a, Mapping):
                continue
            name = str(a.get("name") or "").strip()
            lname = name.lower()
            url = str(a.get("browser_download_url") or "").strip()
            if not url or not lname.endswith((".tar.gz", ".tgz", ".zip")):
                continue
            if "ubuntu" not in lname or "x64" not in lname:
                continue
            if not ("cuda" in lname or "cu12" in lname or "cu13" in lname):
                continue
            if any(bad in lname for bad in ("rocm", "sycl", "vulkan", "openvino", "arm64", "s390x")):
                continue
            if lname.startswith("cudart-"):
                cudart_by_name[lname] = url
                cudart_assets.append(a)
            elif lname.startswith("llama-"):
                bin_assets.append(a)

        if not bin_assets:
            continue

        def _rank_cuda(a: Mapping[str, Any]) -> Tuple[int, str]:
            ln = str(a.get("name") or "").lower()
            if f"cuda-{ver_clean}" in ln or f"cu{ver_compact}" in ln:
                return (0, ln)
            if f"cuda-{major}." in ln or f"cu{major}" in ln:
                return (1, ln)
            return (2, ln)

        bin_assets.sort(key=_rank_cuda)
        for ba in bin_assets:
            bname = str(ba.get("name") or "").strip()
            burl = str(ba.get("browser_download_url") or "").strip()
            blname = bname.lower()
            comp_url = cudart_by_name.get(f"cudart-{blname}")
            if comp_url is None:
                m_ver = re.search(r"cuda-([0-9]+\.[0-9]+)", blname)
                if m_ver:
                    tok = f"cuda-{m_ver.group(1)}"
                    for ca in cudart_assets:
                        if tok in str(ca.get("name") or "").lower():
                            comp_url = str(ca.get("browser_download_url") or "").strip() or None
                            break
            selected.append((tag, burl, comp_url))
        if selected:
            break

    return selected


def _ensure_llama_cpp_installed(
    install_dir: Optional[str | Path] = None,
    *,
    min_release_tag: str = LLAMA_CPP_MIN_RELEASE_TAG,
) -> str:
    """Provisions CUDA-enabled `llama-server` strictly on demand (`0s` overhead on pure `vLLM` runs)."""
    idir = Path(install_dir or os.environ.get("PLATODOOM_LLAMA_CPP_DIR") or LLAMA_CPP_INSTALL_DIR)
    bin_dir = idir / "bin"
    lib_dir = idir / "lib"
    srv_bin = bin_dir / "llama-server"
    sentinel_path = idir / ".platodoom_llama_cpp_ready.json"

    if _is_llama_cpp_sentinel_ready(idir):
        return str(srv_bin)

    idir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)
    lib_dir.mkdir(parents=True, exist_ok=True)

    cuda_ver = _detect_colab_cuda_major_minor()
    release_tag = min_release_tag
    downloaded_ok = False
    prebuilt_error = ""
    ver_out = ""
    dev_out = ""

    def _extract_archive_into_install(archive_path: Path, *, libs_only: bool = False) -> None:
        with tempfile.TemporaryDirectory() as tmp_ex:
            ex_root = Path(tmp_ex)
            if str(archive_path).endswith(".zip"):
                with zipfile.ZipFile(archive_path, "r") as zf:
                    zf.extractall(ex_root)
            else:
                with tarfile.open(archive_path, "r:*") as tf:
                    tf.extractall(ex_root)
            if not libs_only:
                for cand in ex_root.rglob("llama-server"):
                    if cand.is_file():
                        shutil.copy2(cand, srv_bin)
                        os.chmod(str(srv_bin), 0o755)
            for so_f in ex_root.rglob("*.so*"):
                if so_f.is_file() or so_f.is_symlink():
                    dest = lib_dir / so_f.name
                    if dest.exists() or dest.is_symlink():
                        dest.unlink()
                    shutil.copy2(so_f, dest, follow_symlinks=True)

    def _download_and_extract(url: str, *, libs_only: bool = False) -> None:
        ext = ".zip" if url.lower().endswith(".zip") else ".tar.gz"
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tmp_arc = Path(tf.name)
        try:
            urllib.request.urlretrieve(url, str(tmp_arc))
            _extract_archive_into_install(tmp_arc, libs_only=libs_only)
        finally:
            tmp_arc.unlink(missing_ok=True)

    override_url = str(os.environ.get("PLATODOOM_LLAMA_CPP_RELEASE_URL") or "").strip()
    asset_candidates: List[Tuple[str, str, Optional[str]]] = []
    if override_url:
        asset_candidates.append(("override", override_url, None))
    else:
        try:
            api_req = urllib.request.Request(
                "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15",
                headers={"Accept": "application/vnd.github+json", "User-Agent": "platodoom-colab-supervisor"},
            )
            with urllib.request.urlopen(api_req, timeout=15) as resp:
                releases = json.loads(resp.read().decode("utf-8"))
            if isinstance(releases, list):
                asset_candidates = _select_llama_cpp_cuda_release_assets(releases, cuda_ver=cuda_ver)
        except Exception as exc:
            prebuilt_error = f"GitHub release query failed: {exc}"

    for tag_cand, url, cudart_url in asset_candidates:
        try:
            _download_and_extract(url, libs_only=False)
            if not srv_bin.is_file():
                raise RuntimeError(f"Archive '{url}' did not contain a llama-server executable.")
            try:
                ver_out, dev_out = _verify_llama_server_cuda_binary(str(srv_bin), idir)
            except Exception as first_err:
                if cudart_url:
                    print(
                        f"Prebuilt llama-server check failed without companion cudart ({first_err}); "
                        f"staging companion CUDA runtime libraries...",
                        flush=True,
                    )
                    _download_and_extract(cudart_url, libs_only=True)
                    ver_out, dev_out = _verify_llama_server_cuda_binary(str(srv_bin), idir)
                else:
                    raise
            release_tag = tag_cand
            downloaded_ok = True
            break
        except Exception as exc:
            prebuilt_error = f"Prebuilt CUDA tarball '{url}' failed ABI/CUDA check: {exc}"
            if srv_bin.exists():
                srv_bin.unlink(missing_ok=True)

    if not downloaded_ok:
        # Minimal single-architecture CUDA cmake build fallback strictly for `llama-server` target (streaming output)
        arch_code = _detect_local_cuda_arch_code()
        print(
            f"Prebuilt CUDA llama.cpp fetch unavailable ({prebuilt_error}); "
            f"building llama-server for single CUDA arch sm_{arch_code}...",
            flush=True,
        )
        src_dir = idir / "src"
        if src_dir.exists():
            shutil.rmtree(src_dir, ignore_errors=True)
        clone_proc = subprocess.run(
            ["git", "clone", "--depth", "1", "https://github.com/ggml-org/llama.cpp.git", str(src_dir)],
            check=False,
        )
        if clone_proc.returncode != 0:
            raise RuntimeError(
                f"llama.cpp prebuilt CUDA fetch failed ({prebuilt_error}) and git clone fallback failed "
                f"(exit {clone_proc.returncode})."
            )
        build_dir = src_dir / "build"
        cfg_proc = subprocess.run(
            [
                "cmake", "-S", str(src_dir), "-B", str(build_dir),
                "-DGGML_CUDA=ON",
                "-DLLAMA_BUILD_SERVER=ON",
                "-DLLAMA_BUILD_TESTS=OFF",
                "-DLLAMA_BUILD_EXAMPLES=OFF",
                f"-DCMAKE_CUDA_ARCHITECTURES={arch_code}",
            ],
            check=False,
        )
        if cfg_proc.returncode != 0:
            raise RuntimeError(
                f"llama.cpp CUDA cmake configure failed for sm_{arch_code} (exit {cfg_proc.returncode})."
            )
        ncpu = str(max(2, os.cpu_count() or 4))
        bld_proc = subprocess.run(
            ["cmake", "--build", str(build_dir), "--target", "llama-server", "-j", ncpu],
            check=False,
        )
        if bld_proc.returncode != 0:
            raise RuntimeError(
                f"llama.cpp CUDA llama-server build failed for sm_{arch_code} (exit {bld_proc.returncode})."
            )
        built_bin = next((p for p in build_dir.rglob("llama-server") if p.is_file()), None)
        if built_bin is None:
            raise RuntimeError(f"Built llama-server binary missing under {build_dir}")
        shutil.copy2(built_bin, srv_bin)
        os.chmod(str(srv_bin), 0o755)
        for so_f in build_dir.rglob("*.so*"):
            if so_f.is_file():
                shutil.copy2(so_f, lib_dir / so_f.name, follow_symlinks=True)
        shutil.rmtree(src_dir, ignore_errors=True)
        ver_out, dev_out = _verify_llama_server_cuda_binary(str(srv_bin), idir)
        release_tag = f"source-cuda-sm{arch_code}"

    sha256 = hashlib.sha256(srv_bin.read_bytes()).hexdigest()
    try:
        sentinel_path.write_text(
            json.dumps({
                "release_tag": release_tag,
                "cuda_version": cuda_ver,
                "binary_sha256": sha256,
                "version_output": ver_out[:500],
                "devices_output": dev_out[:500],
                "cuda_verified": True,
                "ts": time.time(),
            }),
            encoding="utf-8",
        )
    except OSError:
        pass
    _LLAMA_CAPABILITIES_CACHE.pop(str(srv_bin), None)
    return str(srv_bin)


# ---------------------------------------------------------------------------
# Native `vllm serve` & `llama-server` Argv Builders (ZERO Custom Serving Math)
# ---------------------------------------------------------------------------

def build_vllm_serve_args(
    *,
    model_alias: str,
    checkpoint_target: str,
    port: int = 8001,
    host: str = "127.0.0.1",
    gpu_tier: str = "A100",
    compute_capability: Optional[Tuple[int, int]] = None,
    free_vram_gb: float = 39.5,
    total_vram_gb: Optional[float] = None,
    slot_vram_fraction: Optional[float] = None,
    max_model_len: Optional[int] = None,
    max_num_seqs: Optional[int] = None,
    max_num_batched_tokens: Optional[int] = None,
    active_slot_count: int = 1,
    agent_count: int = 1,
    arch_meta: Optional[Mapping[str, Any]] = None,
    precision: Optional[str] = None,
    enable_speculative: Optional[bool] = None,
    vllm_bin: Optional[str] = None,
    has_fastsafetensors: Optional[bool] = None,
    enable_vision: Optional[bool] = None,
    host_ram_gb: Optional[float] = None,
    host_available_ram_gb: Optional[float] = None,
    online_quantization: Optional[str] = None,
    online_quantization_config: Optional[Mapping[str, Any]] = None,
    use_ple_disk_offload: bool = False,
    vllm_capabilities: Optional[Mapping[str, Any]] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Synthesizes clean native `vllm serve` CLI argv with ZERO custom KV/block/workspace/precision-stepping math.

    - Delegates quantization detection, `--dtype auto` (`float16` only `< sm_80`), GPU profiling,
      KV-cache allocation, prefix caching, chunked prefill, native `--max-model-len auto`/`-1`,
      and native High-RAM `--kv-offloading-size` offloading directly to `vllm serve`.
    - Verifies capability flags via `vllm_capabilities` (fails fast if a probed binary lacks native auto-context).
    - Emits ISA-safe `--kv-cache-dtype` (`nvfp4` strictly on `sm_90+` for Qwen4; `auto` on `sm_75`/`sm_80`/`sm_89`).
    """
    clean_alias, inline_prec = _split_alias_and_precision(model_alias)
    try:
        cat_entry = resolve_model_profile(clean_alias, catalog_payload=catalog_payload)
    except ValueError:
        cat_entry = {}

    meta: Dict[str, Any] = dict(arch_meta or {})
    ckpt_str = str(checkpoint_target or cat_entry.get("hf_repo_id") or clean_alias).strip()
    ckpt_path = Path(ckpt_str)
    has_local_safetensors = False
    if ckpt_path.is_dir():
        has_local_safetensors = any(ckpt_path.glob("*.safetensors"))
        if (ckpt_path / "config.json").is_file():
            try:
                disk_cfg = json.loads((ckpt_path / "config.json").read_text(encoding="utf-8"))
                if isinstance(disk_cfg, dict):
                    for k, v in disk_cfg.items():
                        meta.setdefault(k, v)
            except Exception:
                pass

    cc_maj, cc_min = _infer_cc_from_tier(gpu_tier, compute_capability, catalog_payload=catalog_payload)
    cc_int = cc_maj * 10 + cc_min
    tier_specs = _get_catalog_tier_specs(catalog_payload=catalog_payload)
    tier_ram_default = float(
        (tier_specs.get(gpu_tier) or {}).get("usable_host_ram_gib")
        or (tier_specs.get(gpu_tier) or {}).get("system_ram_gb")
        or 0.0
    )

    model_type = str(meta.get("model_type") or cat_entry.get("model_type") or "causal_lm").strip().lower()
    is_qwen4 = _is_qwen4_model_target(
        clean_alias,
        model_type=model_type,
        meta=meta,
        ckpt_str=ckpt_str,
        catalog_payload=catalog_payload,
    )
    if is_qwen4 and model_type == "causal_lm":
        model_type = "qwen4_moe"

    norm_prec = normalize_precision_code(precision or inline_prec)
    pvars = cat_entry.get("precision_variants") if isinstance(cat_entry.get("precision_variants"), Mapping) else {}
    matched_var: Dict[str, Any] = {}
    if norm_prec and pvars:
        for pk, pv in pvars.items():
            if isinstance(pv, Mapping) and normalize_precision_code(pk) == norm_prec:
                matched_var = dict(pv)
                break
    if not matched_var and pvars:
        for pv in pvars.values():
            if isinstance(pv, Mapping) and str(pv.get("hf_repo_id") or "").lower() == ckpt_str.lower():
                matched_var = dict(pv)
                if not norm_prec:
                    norm_prec = normalize_precision_code(pv.get("precision"))
                break

    eff_online_quant = online_quantization or matched_var.get("online_quantization")
    eff_online_qcfg = online_quantization_config or matched_var.get("online_quantization_config")
    resolved_precision = norm_prec or normalize_precision_code(matched_var.get("precision")) or "AUTO"

    # Native dtype: `--dtype auto` on sm_80+, `float16` ONLY on sm_75 (T4 lacks hardware BF16)
    resolved_dtype = "float16" if cc_int < 80 else "auto"

    resolved_bin = _resolve_vllm_bin_for_model(
        clean_alias,
        model_type=model_type,
        explicit_vllm_bin=vllm_bin,
        meta=meta,
        ckpt_str=ckpt_str,
        catalog_payload=catalog_payload,
    )
    caps = (
        dict(vllm_capabilities)
        if isinstance(vllm_capabilities, Mapping)
        else _default_vllm_serve_capabilities(resolved_bin)
    )
    has_fst = _detect_target_venv_fastsafetensors(resolved_bin) if has_fastsafetensors is None else bool(has_fastsafetensors)
    load_format_flag: Optional[str] = None
    if (not is_qwen4) and has_fst and (has_local_safetensors or has_fastsafetensors is True):
        load_format_flag = "fastsafetensors"

    # ISA-safe KV cache dtype rule (zero byte math):
    # sm_75 (T4), sm_80 (A100), sm_89 (L4 Ada) -> lossless `--kv-cache-dtype auto` (no nvfp4 / fp8 indexer).
    # sm_90 (H100), sm_100, sm_120 (G4 Blackwell) for Qwen4 -> `--kv-cache-dtype nvfp4` + optional fp8 indexer.
    indexer_kv_dtype: Optional[str] = None
    if is_qwen4 and cc_int >= 90:
        kv_cache_dtype = "nvfp4"
        if caps.get("supports_indexer_kv_dtype", True):
            indexer_kv_dtype = "fp8"
    else:
        kv_cache_dtype = "auto"

    parser_spec = resolve_vllm_model_parser_spec(clean_alias, catalog_payload=catalog_payload)
    is_q35_hybrid = bool(
        (not is_qwen4)
        and (
            parser_spec.get("mamba_hybrid")
            or parser_spec.get("language_model_only")
            or model_type in ("qwen3_5", "qwen3_5_text", "qwen3_5_moe", "qwen3_5_moe_text")
        )
    )
    is_hybrid_vlm = bool(is_q35_hybrid or is_qwen4)
    supports_vision = bool(cat_entry.get("supports_vision") or cat_entry.get("vision_capable") or is_hybrid_vlm)

    explicit_vision = (
        _parse_optional_bool_flag(enable_vision, field_name="enable_vision")
        if enable_vision is not None
        else _resolve_env_vision_toggle()
    )
    enable_vlm = False
    if explicit_vision is True:
        if not supports_vision:
            raise ValueError(
                f"Vision mode requested for '{clean_alias}', which is not a vision-capable model (model_type={model_type!r})."
            )
        if ckpt_path.is_dir() and not (ckpt_path / "preprocessor_config.json").is_file():
            raise ValueError(
                f"Vision mode requested for '{clean_alias}' at '{ckpt_str}', but 'preprocessor_config.json' is missing "
                f"(text-only checkpoint cannot serve multimodal image inputs)."
            )
        enable_vlm = True

    ple_host_ram_gib = 0.0
    host_ram_check: Optional[Dict[str, Any]] = None
    eff_ple_disk_offload = bool(
        use_ple_disk_offload
        or str(os.environ.get("PLATODOOM_ALLOW_PLE_DISK_OFFLOAD") or "").strip().lower() in ("1", "true", "yes", "on")
    )
    is_ple_model = bool(is_qwen4 or cat_entry.get("ple_offload") or _checkpoint_has_ple_weights(ckpt_path, matched_var or cat_entry))
    if is_ple_model:
        ple_host_ram_gib = _variant_ple_host_ram_gib(matched_var) or (38.15 if resolved_precision == "BF16" else 19.07)
        host_ram_check = _check_host_ram_for_ple_offload(
            model_alias=clean_alias,
            resolved_precision=resolved_precision,
            ple_host_ram_gib=ple_host_ram_gib,
            host_ram_gb=host_ram_gb,
            host_available_ram_gb=host_available_ram_gb,
            allow_disk_offload=eff_ple_disk_offload,
        )
        if host_ram_check.get("use_ple_disk_offload"):
            eff_ple_disk_offload = True

    # Native GPU memory utilization (single-slot 0.90 or caller multi-slot fraction; zero custom curve math)
    if slot_vram_fraction is not None:
        gpu_util = round(min(0.94, max(0.15, float(slot_vram_fraction))), 4)
    elif int(active_slot_count) > 1:
        gpu_util = round(max(0.20, VLLM_DEFAULT_GPU_MEMORY_UTILIZATION / float(max(1, int(active_slot_count)))), 4)
    else:
        gpu_util = VLLM_DEFAULT_GPU_MEMORY_UTILIZATION

    # Native automatic context length (`--max-model-len auto` / `-1`) vs verbatim explicit override
    if max_model_len is not None and int(max_model_len) > 0:
        max_model_len_arg = str(int(max_model_len))
        max_model_len_mode = "explicit"
        resolved_max_model_len: Optional[int] = int(max_model_len)
    else:
        if caps.get("probed") and not caps.get("supports_max_model_len_auto"):
            raise VLLMStartupError(
                f"Installed vLLM binary '{resolved_bin}' does not support native automatic context-length sizing "
                f"(--max-model-len auto / -1); refusing to fall back to hand-rolled memory math. "
                f"Upgrade to {DEFAULT_VLLM_SPEC} or supply an explicit --max-model-len.",
                error_code="unsupported_vllm_auto_context",
                http_status=500,
                engine="vllm",
            )
        max_model_len_arg = str(caps.get("max_model_len_auto_token") or "auto")
        max_model_len_mode = "auto"
        resolved_max_model_len = None

    # Flat Qwen4 concurrency ceiling for vllm#72161 host-pinning safety (zero VRAM-threshold branching)
    resolved_seqs: Optional[int] = None
    if is_qwen4:
        q4_cap = QWEN4_DEFAULT_MAX_NUM_SEQS
        resolved_seqs = min(int(max_num_seqs), q4_cap) if (max_num_seqs is not None and int(max_num_seqs) > 0) else q4_cap
    elif max_num_seqs is not None and int(max_num_seqs) > 0:
        resolved_seqs = int(max_num_seqs)

    # Native High-RAM KV offloading (`--kv-offloading-size` + `--kv-offloading-backend native`) for uniform-KV models
    kv_offload_gib = 0
    kv_offload_backend: Optional[str] = None
    if (not is_hybrid_vlm) and caps.get("supports_kv_offloading_size", True):
        env_kv_off = str(os.environ.get("PLATODOOM_VLLM_KV_OFFLOAD_GIB") or "").strip()
        if env_kv_off:
            try:
                parsed_off = int(float(env_kv_off))
                kv_offload_gib = max(0, parsed_off)
            except ValueError:
                kv_offload_gib = 0
        else:
            det_tot_ram, _ = _read_host_ram_gib() if Path("/proc/meminfo").is_file() else (None, None)
            eff_host_ram_tot = (
                float(host_ram_gb)
                if (host_ram_gb is not None and float(host_ram_gb) > 0.0)
                else (
                    float(host_available_ram_gb)
                    if (host_available_ram_gb is not None and float(host_available_ram_gb) > 0.0)
                    else (
                        float(det_tot_ram)
                        if (det_tot_ram is not None and float(det_tot_ram) > 0.0)
                        else tier_ram_default
                    )
                )
            )
            if eff_host_ram_tot >= VLLM_HIGH_RAM_MIN_GIB:
                kv_offload_gib = 32 if eff_host_ram_tot >= 120.0 else 16
        if kv_offload_gib > 0 and caps.get("supports_kv_offloading_backend", True):
            kv_offload_backend = "native"

    argv: List[str] = [
        str(resolved_bin),
        "serve",
        ckpt_str,
        "--host",
        str(host),
        "--port",
        str(int(port)),
        "--served-model-name",
        clean_alias,
        "--dtype",
        resolved_dtype,
        "--kv-cache-dtype",
        kv_cache_dtype,
        "--gpu-memory-utilization",
        f"{gpu_util:.4f}",
        "--max-model-len",
        max_model_len_arg,
        "--enable-prefix-caching",
        "--enable-chunked-prefill",
    ]
    if indexer_kv_dtype:
        argv.extend(["--attention-config.indexer_kv_dtype", str(indexer_kv_dtype)])
    if kv_offload_gib > 0:
        argv.extend(["--kv-offloading-size", str(int(kv_offload_gib))])
        if kv_offload_backend:
            argv.extend(["--kv-offloading-backend", kv_offload_backend])
    if resolved_seqs is not None:
        argv.extend(["--max-num-seqs", str(int(resolved_seqs))])
    if max_num_batched_tokens is not None and int(max_num_batched_tokens) > 0:
        argv.extend(["--max-num-batched-tokens", str(int(max_num_batched_tokens))])
    if eff_online_quant:
        argv.extend(["--quantization", str(eff_online_quant)])
    if isinstance(eff_online_qcfg, Mapping) and eff_online_qcfg:
        argv.extend(["--quantization-config", json.dumps(dict(eff_online_qcfg), separators=(",", ":"))])
    if load_format_flag:
        argv.extend(["--load-format", load_format_flag])
    if is_hybrid_vlm:
        argv.extend(["--mamba-ssm-cache-dtype", "auto"])
        if enable_vlm:
            argv.extend(["--limit-mm-per-prompt", '{"image": 8, "video": 0}'])
        else:
            argv.append("--language-model-only")
    elif enable_vlm:
        argv.extend(["--limit-mm-per-prompt", '{"image": 8, "video": 0}'])
    if is_qwen4:
        argv.append("--disable-flashinfer-autotune")
        if eff_ple_disk_offload and caps.get("supports_engram_config", True):
            argv.extend(["--engram-config", '{"disk_offload":true}'])
    if is_qwen4 or model_type == "deepseek_v2" or bool(cat_entry.get("trust_remote_code")) or bool(meta.get("trust_remote_code")):
        argv.append("--trust-remote-code")

    tool_parser = parser_spec.get("tool_call_parser")
    reasoning_parser = parser_spec.get("reasoning_parser")
    if parser_spec.get("enable_auto_tool_choice") and tool_parser:
        argv.extend(["--enable-auto-tool-choice", "--tool-call-parser", str(tool_parser)])
    if reasoning_parser:
        argv.extend(["--reasoning-parser", str(reasoning_parser)])

    has_mtp_weights = _checkpoint_has_mtp_weights(ckpt_path, matched_var or cat_entry) if is_qwen4 else False
    eff_enable_speculative = (enable_speculative is not False) if is_qwen4 else bool(enable_speculative)
    spec_cfg: Optional[Dict[str, Any]] = None
    if eff_enable_speculative and int(agent_count) <= 8 and not enable_vlm:
        if is_qwen4 and has_mtp_weights:
            spec_cfg = {
                "method": "mtp",
                "num_speculative_tokens": 3,
                "index_share_for_mtp_iteration": True,
            }
        elif is_q35_hybrid and not is_qwen4:
            spec_cfg = {"method": "mtp", "num_speculative_tokens": 1}
        if spec_cfg is not None:
            argv.extend(["--speculative-config", json.dumps(spec_cfg, separators=(",", ":"))])

    child_env = dict(os.environ)
    resolved_bin_str = str(resolved_bin)
    if os.path.isabs(resolved_bin_str) or os.sep in resolved_bin_str:
        bin_dir = str(Path(resolved_bin_str).parent)
        path_parts = [p for p in child_env.get("PATH", "").split(os.pathsep) if p]
        if bin_dir and bin_dir not in path_parts:
            child_env["PATH"] = os.pathsep.join([bin_dir, *path_parts]) if path_parts else bin_dir
    child_env.setdefault("VLLM_CACHE_ROOT", "/content/.cache/vllm")
    child_env.setdefault("TORCHINDUCTOR_CACHE_DIR", "/content/.cache/inductor")
    child_env.setdefault("FLASHINFER_WORKSPACE_BASE", "/content/.cache/flashinfer")
    child_env.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "1")
    child_env.setdefault("HF_XET_HIGH_PERFORMANCE", "1")
    child_env["PYTHONUNBUFFERED"] = "1"

    text_meta = meta.get("text_config") if isinstance(meta.get("text_config"), Mapping) else meta
    raw_native_max_pos = (
        text_meta.get("max_position_embeddings")
        or meta.get("max_position_embeddings")
        or cat_entry.get("native_max_position_embeddings")
        or (1048576 if is_qwen4 else None)
    )
    native_max_pos = int(raw_native_max_pos) if raw_native_max_pos is not None else None
    eff_weights_gb = _variant_gpu_weights_gib(matched_var)
    memory_placement = "gpu_with_cpu_ple_offload" if is_ple_model else "gpu_resident"

    return {
        "argv": argv,
        "env": child_env,
        "resolved_flags": {
            "engine": "vllm",
            "model_alias": clean_alias,
            "checkpoint_target": ckpt_str,
            "vllm_bin": resolved_bin_str,
            "is_qwen4": bool(is_qwen4),
            "host": str(host),
            "port": int(port),
            "dtype": resolved_dtype,
            "resolved_precision": resolved_precision,
            "kv_cache_dtype": kv_cache_dtype,
            "indexer_kv_dtype": indexer_kv_dtype,
            "kv_offloading_size_gib": kv_offload_gib,
            "kv_offloading_backend": kv_offload_backend,
            "quantization": eff_online_quant,
            "quantization_config": dict(eff_online_qcfg) if isinstance(eff_online_qcfg, Mapping) else None,
            "load_format": load_format_flag,
            "gpu_memory_utilization": gpu_util,
            "max_model_len": resolved_max_model_len,
            "max_model_len_mode": max_model_len_mode,
            "max_model_len_arg": max_model_len_arg,
            "native_max_position_embeddings": native_max_pos,
            "explicit_max_model_len": resolved_max_model_len,
            "max_num_seqs": resolved_seqs,
            "max_num_batched_tokens": int(max_num_batched_tokens) if (max_num_batched_tokens is not None and int(max_num_batched_tokens) > 0) else None,
            "mamba_ssm_cache_dtype": "auto" if is_hybrid_vlm else None,
            "language_model_only": bool(is_hybrid_vlm and not enable_vlm),
            "vision": bool(enable_vlm),
            "enable_vlm": bool(enable_vlm),
            "max_images_per_prompt": 8 if enable_vlm else 0,
            "enforce_eager": False,
            "disable_flashinfer_autotune": bool(is_qwen4),
            "trust_remote_code": bool(is_qwen4 or model_type == "deepseek_v2" or bool(cat_entry.get("trust_remote_code")) or bool(meta.get("trust_remote_code"))),
            "tool_call_parser": tool_parser,
            "reasoning_parser": reasoning_parser,
            "enable_auto_tool_choice": bool(parser_spec.get("enable_auto_tool_choice") and tool_parser),
            "speculative_config": spec_cfg,
            "has_mtp_weights": bool(has_mtp_weights),
            "offloaded_ple_host_ram_gib": round(ple_host_ram_gib, 4),
            "use_ple_disk_offload": eff_ple_disk_offload,
            "host_ram_check": host_ram_check,
            "weights_gb": round(eff_weights_gb, 3),
            "memory_placement": memory_placement,
        },
    }


def build_llama_server_args(
    *,
    model_alias: str,
    checkpoint_target: str,
    port: int = 8001,
    host: str = "127.0.0.1",
    precision: Optional[str] = None,
    max_model_len: Optional[int] = None,
    agent_count: int = 1,
    parallel_slots: Optional[int] = None,
    fit_ctx: Optional[int] = None,
    fit_target_mib: int = LLAMA_DEFAULT_FIT_TARGET_MIB,
    kv_cache_type: str = LLAMA_DEFAULT_KV_CACHE_TYPE,
    enable_vision: Optional[bool] = None,
    mmproj_path: Optional[str] = None,
    preferred_gguf_file: Optional[str] = None,
    gguf_pattern: Optional[str] = None,
    llama_server_bin: Optional[str] = None,
    llama_capabilities: Optional[Mapping[str, Any]] = None,
    memory_placement: str = "hybrid_gpu_cpu_offload",
    weights_gb: float = 0.0,
    catalog_payload: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Synthesizes native `llama-server` argv delegating GPU+CPU layer/expert fitting and KV management
    exclusively to `--fit on`, `--kv-unified`, `--ctx-size 0`, `--fit-ctx`, `--flash-attn on`, and native KV quantization.
    Zero hand-rolled `-ngl` or `-ot` layer-split calculations!
    """
    clean_alias, _ = _split_alias_and_precision(model_alias)
    resolved_bin = _resolve_llama_server_bin(llama_server_bin, catalog_payload=catalog_payload)
    caps = (
        dict(llama_capabilities)
        if isinstance(llama_capabilities, Mapping)
        else _default_llama_server_capabilities(resolved_bin)
    )
    if caps.get("probed") and not caps.get("supports_fit"):
        raise VLLMStartupError(
            f"Installed llama-server binary '{resolved_bin}' does not support native --fit on auto-fitting; "
            f"refusing to fall back to manual layer-split math.",
            error_code="unsupported_llama_fit",
            http_status=500,
            engine="llama.cpp",
        )

    ckpt_p = Path(checkpoint_target)
    detected_mmproj = None
    if ckpt_p.exists():
        entry_gguf, detected_mmproj, err = _resolve_gguf_entry_file(
            ckpt_p,
            preferred_filename=preferred_gguf_file,
            pattern=gguf_pattern,
        )
        if entry_gguf is None:
            raise ValueError(err or f"Cannot locate GGUF model file under '{checkpoint_target}'.")
        model_file_str = str(entry_gguf)
        raw_mmproj = str(mmproj_path or "").strip()
        if raw_mmproj:
            mm_cand = Path(raw_mmproj)
            if not mm_cand.is_file():
                base_dir = ckpt_p.parent if ckpt_p.is_file() else ckpt_p
                rel_cand = base_dir / mm_cand.name
                rel_sub = base_dir / raw_mmproj
                if rel_sub.is_file():
                    raw_mmproj = str(rel_sub)
                elif rel_cand.is_file():
                    raw_mmproj = str(rel_cand)
                elif detected_mmproj is not None and detected_mmproj.is_file():
                    raw_mmproj = str(detected_mmproj)
        eff_mmproj = raw_mmproj or (str(detected_mmproj) if detected_mmproj else None)
    else:
        model_file_str = str(checkpoint_target)
        eff_mmproj = str(mmproj_path or "").strip() or None

    explicit_vision = (
        _parse_optional_bool_flag(enable_vision, field_name="enable_vision")
        if enable_vision is not None
        else _resolve_env_vision_toggle()
    )
    enable_vlm = bool(explicit_vision is True)
    if enable_vlm:
        if not eff_mmproj or (ckpt_p.exists() and not Path(eff_mmproj).is_file()):
            raise ValueError(
                f"Vision mode requested for GGUF '{clean_alias}', but multimodal projector (mmproj*.gguf) is missing."
            )

    eff_parallel = (
        max(1, int(parallel_slots))
        if (parallel_slots is not None and int(parallel_slots) > 0)
        else max(1, int(agent_count or 1))
    )
    eff_fit_target = max(128, int(fit_target_mib or LLAMA_DEFAULT_FIT_TARGET_MIB))
    eff_kv_type = str(kv_cache_type if kv_cache_type is not None else LLAMA_DEFAULT_KV_CACHE_TYPE).strip()

    argv: List[str] = [
        str(resolved_bin),
        "--model",
        model_file_str,
        "--host",
        str(host),
        "--port",
        str(int(port)),
        "--alias",
        clean_alias,
        "--fit",
        "on",
    ]
    if caps.get("supports_fit_target", True):
        argv.extend(["--fit-target", str(eff_fit_target)])

    eff_fit_ctx: Optional[int] = None
    if max_model_len is not None and int(max_model_len) > 0:
        resolved_max_model_len: Optional[int] = int(max_model_len)
        max_model_len_mode = "explicit"
        argv.extend(["--ctx-size", str(resolved_max_model_len)])
    else:
        resolved_max_model_len = None
        max_model_len_mode = "auto"
        argv.extend(["--ctx-size", "0"])
        if fit_ctx is not None:
            eff_fit_ctx = max(0, int(fit_ctx))
        else:
            env_fc = str(os.environ.get("PLATODOOM_LLAMA_FIT_CTX") or "").strip()
            if env_fc:
                try:
                    eff_fit_ctx = max(0, int(env_fc))
                except ValueError:
                    eff_fit_ctx = LLAMA_FIT_CTX_MIN_FLOOR
            else:
                eff_fit_ctx = LLAMA_FIT_CTX_MIN_FLOOR
        if eff_fit_ctx and eff_fit_ctx > 0 and caps.get("supports_fit_ctx", True):
            argv.extend(["--fit-ctx", str(eff_fit_ctx)])

    if caps.get("supports_kv_unified", True):
        argv.append("--kv-unified")
    argv.extend(["--parallel", str(eff_parallel)])
    if caps.get("supports_flash_attn", True):
        argv.extend(["--flash-attn", "on"])
    if eff_kv_type:
        if caps.get("supports_cache_type_k", True):
            argv.extend(["--cache-type-k", eff_kv_type])
        if caps.get("supports_cache_type_v", True):
            argv.extend(["--cache-type-v", eff_kv_type])
    argv.extend([
        "--jinja",
        "--reasoning-format",
        "auto",
        "--metrics",
    ])
    if enable_vlm and eff_mmproj:
        argv.extend(["--mmproj", eff_mmproj])

    install_root = Path(resolved_bin).parent.parent if (os.path.isabs(resolved_bin) or os.sep in resolved_bin) else Path(LLAMA_CPP_INSTALL_DIR)
    child_env = _llama_cpp_env_for_dir(install_root)

    return {
        "argv": argv,
        "env": child_env,
        "resolved_flags": {
            "engine": "llama.cpp",
            "model_alias": clean_alias,
            "checkpoint_target": model_file_str,
            "checkpoint_id": model_file_str,
            "llama_server_bin": str(resolved_bin),
            "host": str(host),
            "port": int(port),
            "resolved_precision": str(precision or "GGUF"),
            "max_model_len": resolved_max_model_len,
            "max_model_len_mode": max_model_len_mode,
            "explicit_max_model_len": resolved_max_model_len,
            "fit_ctx": eff_fit_ctx,
            "fit_target_mib": eff_fit_target,
            "kv_unified": bool(caps.get("supports_kv_unified", True)),
            "kv_cache_type": eff_kv_type or None,
            "max_num_seqs": eff_parallel,
            "vision": enable_vlm,
            "enable_vlm": enable_vlm,
            "mmproj_path": eff_mmproj if enable_vlm else None,
            "memory_placement": memory_placement,
            "weights_gb": round(float(weights_gb or 0.0), 3),
        },
    }


# ---------------------------------------------------------------------------
# Process-Group Termination, Deterministic VRAM Reclamation & LRU Cache Pruner
# ---------------------------------------------------------------------------

def _terminate_slot_process_group(
    slot: Any,
    timeout_sec: float = 10.0,
    poll_vram: bool = True,
    vram_reclaim_timeout_sec: float = 15.0,
    min_expected_free_gib: Optional[float] = None,
) -> Dict[str, Any]:
    """Terminates an entire engine child process group (`SIGTERM` -> `SIGKILL`) and polls GPU VRAM reclamation."""
    proc = getattr(slot, "process", None) if not isinstance(slot, Mapping) else slot.get("process")
    pgid = getattr(slot, "pgid", None) if not isinstance(slot, Mapping) else slot.get("pgid")
    pid = getattr(slot, "pid", None) if not isinstance(slot, Mapping) else slot.get("pid")
    if pid is None and proc is not None:
        pid = getattr(proc, "pid", None)

    killed_sig: Optional[str] = None
    resolved_pgid = pgid
    if resolved_pgid is None and pid is not None and hasattr(os, "getpgid"):
        try:
            resolved_pgid = os.getpgid(int(pid))
        except Exception:
            resolved_pgid = None

    has_distinct_pgid = bool(
        resolved_pgid is not None and hasattr(os, "killpg") and int(resolved_pgid) != os.getpgrp()
    )
    proc_running = bool(proc is not None and proc.poll() is None)

    if has_distinct_pgid:
        try:
            os.killpg(int(resolved_pgid), signal.SIGTERM)
            killed_sig = "SIGTERM"
        except ProcessLookupError:
            pass
        except Exception:
            if proc_running:
                try:
                    proc.terminate()
                    killed_sig = "SIGTERM"
                except Exception:
                    pass
    elif proc_running:
        try:
            proc.terminate()
            killed_sig = "SIGTERM"
        except Exception:
            pass

    deadline = time.monotonic() + max(0.2, float(timeout_sec))
    while time.monotonic() < deadline:
        pg_alive = False
        if has_distinct_pgid:
            try:
                os.killpg(int(resolved_pgid), 0)
                pg_alive = True
            except ProcessLookupError:
                pg_alive = False
            except PermissionError:
                pg_alive = True
        leader_alive = bool(proc is not None and proc.poll() is None)
        if not leader_alive and not pg_alive:
            break
        if leader_alive:
            try:
                proc.wait(timeout=min(0.15, max(0.03, deadline - time.monotonic())))
            except Exception:
                pass
        else:
            time.sleep(min(0.05, max(0.01, deadline - time.monotonic())))

    pg_still_alive = False
    if has_distinct_pgid:
        try:
            os.killpg(int(resolved_pgid), 0)
            pg_still_alive = True
        except ProcessLookupError:
            pg_still_alive = False
        except PermissionError:
            pg_still_alive = True

    if (proc is not None and proc.poll() is None) or pg_still_alive:
        if has_distinct_pgid:
            try:
                os.killpg(int(resolved_pgid), signal.SIGKILL)
                killed_sig = "SIGKILL"
            except ProcessLookupError:
                pass
            except Exception:
                if proc is not None and proc.poll() is None:
                    try:
                        proc.kill()
                        killed_sig = "SIGKILL"
                    except Exception:
                        pass
        elif proc is not None and proc.poll() is None:
            try:
                proc.kill()
                killed_sig = "SIGKILL"
            except Exception:
                pass
        if proc is not None and proc.poll() is None:
            try:
                proc.wait(timeout=3.0)
            except Exception:
                pass

    if not isinstance(slot, Mapping):
        if hasattr(slot, "process"):
            slot.process = None
        if hasattr(slot, "healthy"):
            slot.healthy = False

    gc.collect()
    free_gb: Optional[float] = None
    total_gb: Optional[float] = None
    expected_free_gb: Optional[float] = None
    vram_reclaimed = True

    if poll_vram:
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                if hasattr(torch.cuda, "ipc_collect"):
                    torch.cuda.ipc_collect()
                vram_deadline = time.monotonic() + max(0.25, float(vram_reclaim_timeout_sec))
                vram_reclaimed = False
                while True:
                    free_b, total_b = torch.cuda.mem_get_info(0)
                    free_gb = round(float(free_b) / float(1024 ** 3), 3)
                    total_gb = round(float(total_b) / float(1024 ** 3), 3)
                    expected_free_gb = (
                        float(min_expected_free_gib)
                        if min_expected_free_gib is not None
                        else max(0.5, total_gb - 2.5)
                    )
                    if free_gb >= expected_free_gb:
                        vram_reclaimed = True
                        break
                    if time.monotonic() >= vram_deadline:
                        break
                    time.sleep(min(0.25, max(0.02, vram_deadline - time.monotonic())))
        except Exception:
            free_gb = None
            vram_reclaimed = True

    return {
        "terminated": True,
        "pid": pid,
        "pgid": resolved_pgid,
        "signal": killed_sig,
        "free_vram_gb": free_gb,
        "total_vram_gb": total_gb,
        "expected_free_vram_gb": expected_free_gb,
        "vram_reclaimed": vram_reclaimed,
    }


def _prune_model_cache_lru(
    cache_root: Path | str,
    required_free_gb: float,
    protected_dirs: Sequence[Path | str] = (),
    headroom_gb: float = 0.0,
) -> Dict[str, Any]:
    """Evicts oldest inactive model directories when free ephemeral disk `< required_free_gb + headroom_gb`."""
    root = Path(cache_root)
    probe_dir = root if root.exists() else (root.parent if root.parent.exists() else Path("/tmp"))

    protected_resolved = set()
    for p in protected_dirs:
        if p:
            try:
                protected_resolved.add(str(Path(p).resolve()))
            except Exception:
                protected_resolved.add(str(p))

    req_bytes = int(max(0.0, float(required_free_gb)) * (1024 ** 3))
    target_bytes = int(max(0.0, float(required_free_gb) + float(headroom_gb)) * (1024 ** 3))
    evicted: List[str] = []

    if root.is_dir():
        for dl_cache in root.glob("*/.cache/huggingface/download"):
            if dl_cache.is_dir():
                try:
                    shutil.rmtree(dl_cache)
                except Exception:
                    pass

    usage = shutil.disk_usage(str(probe_dir))
    if usage.free < target_bytes and root.is_dir():
        candidates: List[Tuple[float, Path]] = []
        for child in root.iterdir():
            if not child.is_dir():
                continue
            try:
                c_res = str(child.resolve())
            except Exception:
                c_res = str(child)
            if c_res in protected_resolved:
                continue
            try:
                mtime = float(child.stat().st_mtime)
            except Exception:
                mtime = 0.0
            candidates.append((mtime, child))
        candidates.sort(key=lambda item: (item[0], item[1].name))
        for _, victim in candidates:
            if shutil.disk_usage(str(probe_dir)).free >= target_bytes:
                break
            try:
                shutil.rmtree(victim)
                evicted.append(str(victim))
            except Exception:
                pass

    final_usage = shutil.disk_usage(str(probe_dir))
    free_gb = round(float(final_usage.free) / float(1024 ** 3), 3)
    return {
        "ok": final_usage.free >= req_bytes,
        "free_gb": free_gb,
        "required_free_gb": float(required_free_gb),
        "evicted_dirs": evicted,
    }


# ---------------------------------------------------------------------------
# Engine Startup Diagnostics, Health Waiter & Live Engine Telemetry Readback
# ---------------------------------------------------------------------------

class VLLMStartupError(RuntimeError):
    """Structured fail-fast exception surfaced when an engine child process (`vllm serve` or `llama-server`) exits prematurely."""

    def __init__(
        self,
        message: str,
        *,
        is_oom: bool = False,
        error_code: str = "checkpoint_load_failed",
        http_status: int = 500,
        root_cause_line: str = "",
        diagnostic_excerpt: str = "",
        returncode: Optional[int] = None,
        engine: str = "vllm",
    ) -> None:
        super().__init__(message)
        self.is_oom = bool(is_oom)
        self.error_code = str(error_code)
        self.http_status = int(http_status)
        self.root_cause_line = str(root_cause_line)
        self.diagnostic_excerpt = str(diagnostic_excerpt)
        self.returncode = returncode
        self.engine = str(engine)


def _read_vllm_log_tail_milestone(log_path: str, max_bytes: int = 4096) -> str:
    try:
        p = Path(log_path)
        if not p.is_file():
            return ""
        sz = p.stat().st_size
        if sz <= 0:
            return ""
        with p.open("rb") as fh:
            if sz > max_bytes:
                fh.seek(sz - max_bytes)
            chunk = fh.read().decode("utf-8", errors="replace")
        for raw_ln in reversed(chunk.splitlines()):
            s = raw_ln.strip()
            if not s:
                continue
            if "Loading safetensors checkpoint shards:" in s or re.search(r"\b\d+%\|[█▏▎▍▌▋▊▉\s]+\|", s):
                continue
            return s[:160]
    except Exception:
        return ""
    return ""


def extract_vllm_root_cause_diagnostic(
    log_text: str,
    max_chars: int = 6000,
    *,
    is_timeout: bool = False,
) -> Dict[str, Any]:
    """Extracts the primary causal failure block from `vllm serve` or `llama-server` logs without false OOMs."""
    raw_lines = str(log_text or "").splitlines()
    filtered: List[str] = []
    dtype_warn_run = 0
    for raw_ln in raw_lines:
        stripped = raw_ln.strip()
        if not stripped:
            continue
        if "Loading safetensors checkpoint shards:" in stripped or re.search(r"\b\d+%\|[█▏▎▍▌▋▊▉\s]+\|", stripped):
            continue
        if "Attempted to load weight " in stripped and " with dtype " in stripped:
            dtype_warn_run += 1
            if dtype_warn_run <= 2:
                filtered.append(raw_ln)
            continue
        if dtype_warn_run > 2:
            filtered.append(f"... [{dtype_warn_run - 2} similar weight-dtype warnings omitted]")
        dtype_warn_run = 0
        filtered.append(raw_ln)
    if dtype_warn_run > 2:
        filtered.append(f"... [{dtype_warn_run - 2} similar weight-dtype warnings omitted]")

    oom_patterns = (
        "outofmemoryerror",
        "cuda out of memory",
        "cuda error: out of memory",
        "cudamalloc failed: out of memory",
        "memory allocation failed with oom",
        "no available memory for the cache blocks",
        "larger than the available kv cache memory",
        "is less than desired gpu memory utilization",
        "failed to fit model",
    )
    invalid_patterns = (
        "unrecognized arguments:",
        "invalid argument",
        "repositorynotfounderror",
        "hfvalidationerror",
        "failed to load model",
    )
    wrapper_noise = (
        "engine core initialization failed. see root cause above",
        "see stack trace (above) for the root cause",
        "enginedeaderror: enginecore encountered an issue",
        "wait_for_engine_startup",
    )

    is_oom = False
    is_invalid = False
    is_unsupported_auto_ctx = False
    primary_idx: Optional[int] = None
    primary_line = ""
    allocator_oom_lines: List[str] = []

    for idx, ln in enumerate(filtered):
        low = ln.lower()
        if (
            "unsupported_vllm_auto_context" in low
            or "does not support native automatic context-length sizing" in low
            or (
                ("max-model-len" in low or "max_model_len" in low)
                and (
                    "invalid int value: 'auto'" in low
                    or 'invalid int value: "auto"' in low
                    or "invalid int value: auto" in low
                    or "invalid int value: '-1'" in low
                    or 'invalid int value: "-1"' in low
                    or ("'auto'" in low and any(tok in low for tok in ("invalid", "unrecognized", "not support", "unsupported", "expected int", "must be")))
                    or ("-1" in low and any(tok in low for tok in ("not support", "unsupported", "must be positive", "greater than 0", "invalid")))
                )
            )
        ):
            is_unsupported_auto_ctx = True
            primary_idx = idx
            primary_line = ln.strip()
        if "cudacachingallocator" in low and "oom" in low:
            is_oom = True
            if ln not in allocator_oom_lines:
                allocator_oom_lines.append(ln)
        is_free_mem_oom = "free memory on device" in low and "is less than desired" in low
        if is_free_mem_oom or any(pat in low for pat in oom_patterns):
            is_oom = True
            if (
                "outofmemoryerror" in low
                or "cuda out of memory" in low
                or "no available memory" in low
                or "larger than the available kv cache memory" in low
                or is_free_mem_oom
            ):
                if primary_idx is None or "outofmemoryerror" not in primary_line.lower():
                    primary_idx = idx
                    primary_line = ln.strip()
        if any(pat in low for pat in invalid_patterns):
            is_invalid = True
            if primary_idx is None:
                primary_idx = idx
                primary_line = ln.strip()

    if is_timeout and not is_oom and not is_invalid and filtered:
        milestone_tokens = (
            "flashinfer", "download-kernels", "loading", "weight", "safetensors",
            "torch.compile", "inductor", "dynamo", "available kv cache", "jit kernel warmup",
            "triton", "qsa", "cutedsl", "cudagraph", "graph capturing", "speculator",
            "offloaded", "ggml_cuda", "llama_model_load", "warning", "error", "sigterm",
            "shutdown", "free memory on device",
        )
        timeline_lines: List[str] = []
        seen: set[str] = set()

        def _push(line: str) -> None:
            if line not in seen:
                seen.add(line)
                timeline_lines.append(line)

        for ln in filtered[:4]:
            _push(ln)
        milestone_hits = [
            ln for ln in filtered[4:-14] if any(tok in ln.lower() for tok in milestone_tokens)
        ] if len(filtered) > 18 else []
        for ln in milestone_hits[:32]:
            _push(ln)
        if len(milestone_hits) > 32:
            timeline_lines.append(f"... [{len(milestone_hits) - 32} earlier milestone lines omitted] ...")
        tail_slice = filtered[-14:]
        if len(filtered) > 18 and tail_slice and tail_slice[0] not in seen:
            timeline_lines.append("--- [tail at timeout] ---")
        for ln in tail_slice:
            _push(ln)

        excerpt = "\n".join(timeline_lines).strip()
        if len(excerpt) > max_chars:
            head_budget = max(800, max_chars // 2 - 20)
            tail_budget = max(800, max_chars - head_budget - 32)
            excerpt = f"{excerpt[:head_budget].rstrip()}\n...[middle omitted]...\n{excerpt[-tail_budget:].lstrip()}"
        primary_line = filtered[-1].strip()
        return {
            "is_oom": False,
            "error_code": "startup_timeout",
            "http_status": 504,
            "root_cause_line": primary_line,
            "summary": primary_line,
            "diagnostic_excerpt": excerpt,
            "diagnostic": excerpt,
        }

    if primary_idx is None:
        for idx, ln in enumerate(filtered):
            low = ln.lower()
            if any(w in low for w in wrapper_noise):
                continue
            if (
                re.search(r"\b([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)):", ln)
                or ("error " in low and "[core.py:" in low and "traceback" not in low and "failed to start" not in low)
                or low.startswith("error:")
            ):
                primary_idx = idx
                primary_line = ln.strip()

    if primary_idx is None and filtered:
        primary_idx = len(filtered) - 1
        primary_line = filtered[-1].strip()

    excerpt_lines: List[str] = list(allocator_oom_lines[:2])
    if primary_idx is not None and filtered:
        start_i = max(0, primary_idx - 18)
        end_i = min(len(filtered), primary_idx + 12)
        for cand_ln in filtered[start_i:end_i]:
            if cand_ln not in excerpt_lines:
                excerpt_lines.append(cand_ln)
        tail_start = max(end_i, len(filtered) - 8)
        if tail_start < len(filtered):
            if tail_start > end_i:
                excerpt_lines.append("... [outer wrapper frames omitted] ...")
            for tail_ln in filtered[tail_start:]:
                if tail_ln not in excerpt_lines:
                    excerpt_lines.append(tail_ln)

    excerpt = "\n".join(excerpt_lines).strip()
    if len(excerpt) > max_chars:
        if primary_line and primary_line not in excerpt[: max_chars // 2]:
            excerpt = f"{primary_line}\n...\n{excerpt[-(max_chars - len(primary_line) - 10):]}"
        else:
            excerpt = excerpt[: max_chars - 24] + "\n...[truncated]..."

    if is_unsupported_auto_ctx:
        err_code, http_status = "unsupported_vllm_auto_context", 500
    elif is_oom:
        err_code, http_status = "cuda_oom", 507
    elif is_invalid:
        err_code, http_status = "invalid_model_identifier", 400
    else:
        err_code, http_status = "checkpoint_load_failed", 500

    return {
        "is_oom": is_oom,
        "error_code": err_code,
        "http_status": http_status,
        "root_cause_line": primary_line,
        "summary": primary_line,
        "diagnostic_excerpt": excerpt,
        "diagnostic": excerpt,
    }


def _wait_for_vllm_slot_health(
    host: str,
    port: int,
    process: Optional[Any] = None,
    poll_interval_sec: float = 0.15,
    log_path: Optional[str] = None,
    *,
    emit_progress: bool = False,
    progress_interval_sec: float = 15.0,
    engine_label: str = "vllm",
    cancel_event: Optional[threading.Event] = None,
) -> bool:
    """Polls `GET http://<host>:<port>/health` until native HTTP 200 readiness with immediate crash fail-fast (<= 10s), operator cancel support, and live milestone telemetry (zero hardcoded boot or stall kill timers)."""
    start_mono = time.monotonic()
    last_log_size = -1
    last_log_mtime = 0.0
    last_stat_mono = 0.0
    last_milestone = ""
    last_emitted_milestone = ""
    last_progress_emit_mono = start_mono
    stat_interval = 1.0
    eff_progress_interval = max(1.0, float(progress_interval_sec))
    eff_poll_interval = max(0.02, float(poll_interval_sec))
    tag = f"{engine_label}-boot"

    while True:
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError(f"{engine_label} startup wait on {host}:{port} cancelled.")
        if process is not None and process.poll() is not None:
            rc = process.returncode
            raw_log = ""
            if log_path and Path(log_path).is_file():
                try:
                    raw_log = Path(log_path).read_text(encoding="utf-8", errors="replace")
                except Exception:
                    raw_log = ""
            parsed = extract_vllm_root_cause_diagnostic(raw_log)
            root_ln = parsed["root_cause_line"]
            excerpt = parsed["diagnostic_excerpt"]
            headline = f"{engine_label} child on {host}:{port} exited prematurely with code {rc}."
            if root_ln:
                headline += f" Root cause: {root_ln}"
            full_msg = headline + (f"\nDiagnostic log excerpt:\n{excerpt}" if excerpt else "")
            raise VLLMStartupError(
                full_msg,
                is_oom=bool(parsed["is_oom"]),
                error_code=str(parsed["error_code"]),
                http_status=int(parsed["http_status"]),
                root_cause_line=str(root_ln),
                diagnostic_excerpt=str(excerpt),
                returncode=rc,
                engine=engine_label,
            )
        conn: Optional[http.client.HTTPConnection] = None
        try:
            conn = http.client.HTTPConnection(str(host), int(port), timeout=1.0)
            conn.request("GET", "/health")
            resp = conn.getresponse()
            resp.read()
            if resp.status == 200:
                if emit_progress:
                    print(f"[{tag} :{int(port)}] ready in {time.monotonic() - start_mono:.1f}s", flush=True)
                return True
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError(f"{engine_label} startup wait on {host}:{port} cancelled.")
        if process is not None and process.poll() is not None:
            continue

        now = time.monotonic()
        if log_path and (now - last_stat_mono) >= stat_interval:
            last_stat_mono = now
            try:
                st = os.stat(log_path)
                if st.st_size != last_log_size or st.st_mtime > last_log_mtime:
                    last_log_size = st.st_size
                    last_log_mtime = st.st_mtime
                    ms = _read_vllm_log_tail_milestone(log_path)
                    if ms:
                        last_milestone = ms
            except OSError:
                pass

            if emit_progress:
                new_phase = bool(last_milestone and last_milestone != last_emitted_milestone and (now - last_progress_emit_mono) >= 5.0)
                if new_phase or (now - last_progress_emit_mono) >= eff_progress_interval:
                    elapsed = now - start_mono
                    print(f"[{tag} :{int(port)}] {elapsed:.0f}s elapsed | {last_milestone or 'initializing...'}", flush=True)
                    last_progress_emit_mono = now
                    last_emitted_milestone = last_milestone

        if cancel_event is not None:
            if cancel_event.wait(eff_poll_interval):
                raise RuntimeError(f"{engine_label} startup wait on {host}:{port} cancelled.")
        else:
            time.sleep(eff_poll_interval)


def _query_live_engine_metadata(
    host: str,
    port: int,
    *,
    engine: str = "vllm",
    retries: int = 3,
    retry_delay_sec: float = 0.2,
) -> Dict[str, Any]:
    """Queries live child engine (`/v1/models` for `vLLM`, `/props` + `/v1/models` for `llama.cpp`)
    for authoritative `active_context_length`. Strictly never substitutes training `meta.n_ctx_train`
    for active fitted `n_ctx`.
    """
    out: Dict[str, Any] = {}
    max_attempts = max(1, int(retries))
    for attempt in range(max_attempts):
        if engine == "llama.cpp":
            conn: Optional[http.client.HTTPConnection] = None
            try:
                conn = http.client.HTTPConnection(str(host), int(port), timeout=5.0)
                conn.request("GET", "/props")
                resp = conn.getresponse()
                raw = resp.read().decode("utf-8", errors="replace")
                if resp.status == 200 and raw.strip():
                    props = json.loads(raw)
                    if isinstance(props, dict):
                        dgs = props.get("default_generation_settings")
                        if isinstance(dgs, dict) and dgs.get("n_ctx"):
                            cand = int(dgs["n_ctx"])
                            if cand > 0:
                                out["active_context_length"] = cand
                        elif props.get("n_ctx"):
                            cand = int(props["n_ctx"])
                            if cand > 0:
                                out["active_context_length"] = cand
                        if props.get("total_slots"):
                            slots_val = int(props["total_slots"])
                            if slots_val > 0:
                                out["max_num_seqs"] = slots_val
                        mods = props.get("modalities")
                        if isinstance(mods, dict) and "vision" in mods:
                            out["vision"] = bool(mods["vision"])
                else:
                    logger.warning(
                        "Live llama-server GET /props on %s:%s returned HTTP %s (attempt %d/%d).",
                        host, port, resp.status, attempt + 1, max_attempts,
                    )
            except Exception as exc:
                logger.warning(
                    "Live llama-server GET /props failed on %s:%s (attempt %d/%d): %s",
                    host, port, attempt + 1, max_attempts, exc,
                )
            finally:
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass

        if not out.get("active_context_length"):
            conn2: Optional[http.client.HTTPConnection] = None
            try:
                conn2 = http.client.HTTPConnection(str(host), int(port), timeout=5.0)
                conn2.request("GET", "/v1/models")
                resp2 = conn2.getresponse()
                raw2 = resp2.read().decode("utf-8", errors="replace")
                if resp2.status == 200 and raw2.strip():
                    m_obj = json.loads(raw2)
                    data = m_obj.get("data") if isinstance(m_obj, dict) else None
                    if isinstance(data, list) and data and isinstance(data[0], dict):
                        item0 = data[0]
                        for k in ("max_model_len", "context_length"):
                            raw_v = item0.get(k)
                            if raw_v and not out.get("active_context_length"):
                                cand = int(raw_v)
                                if cand > 0:
                                    out["active_context_length"] = cand
                else:
                    logger.warning(
                        "Live %s GET /v1/models on %s:%s returned HTTP %s (attempt %d/%d).",
                        engine, host, port, resp2.status, attempt + 1, max_attempts,
                    )
            except Exception as exc:
                logger.warning(
                    "Live %s GET /v1/models failed on %s:%s (attempt %d/%d): %s",
                    engine, host, port, attempt + 1, max_attempts, exc,
                )
            finally:
                if conn2 is not None:
                    try:
                        conn2.close()
                    except Exception:
                        pass

        if out.get("active_context_length"):
            break
        if attempt + 1 < max_attempts:
            time.sleep(max(0.01, float(retry_delay_sec)))
    return out


def _detect_llama_server_memory_placement(log_path: str, default_placement: str = "hybrid_gpu_cpu_offload") -> str:
    """Inspects `llama-server` startup log to report truthful `gpu_resident` vs `hybrid_gpu_cpu_offload` placement."""
    try:
        p = Path(log_path)
        if not p.is_file():
            return default_placement
        txt = p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return default_placement
    m = _LLAMA_OFFLOAD_LAYERS_RE.search(txt)
    if m:
        offloaded, total = int(m.group(1)), int(m.group(2))
        if offloaded < total:
            return "hybrid_gpu_cpu_offload"
        if "CPU_Mapped" in txt or "per_layer_tok_embd" in txt and "CPU" in txt:
            return "hybrid_gpu_cpu_offload"
        return "gpu_resident"
    if "CPU_Mapped" in txt or "CUDA_Host" in txt:
        return "hybrid_gpu_cpu_offload"
    return default_placement


def _default_spawn_vllm_process_slot(
    *,
    model_alias: str,
    hf_repo_id: str,
    checkpoint_target: str,
    port: int = 8001,
    host: str = "127.0.0.1",
    precision: Optional[str] = None,
    weights_gb: float = 0.0,
    role: str = "primary",
    agent_count: int = 1,
    gpu_tier: str = "A100",
    compute_capability: Optional[Tuple[int, int]] = None,
    free_vram_gb: float = 39.5,
    total_vram_gb: Optional[float] = None,
    slot_vram_fraction: Optional[float] = None,
    max_model_len: Optional[int] = None,
    max_num_seqs: Optional[int] = None,
    max_num_batched_tokens: Optional[int] = None,
    active_slot_count: int = 1,
    arch_meta: Optional[Mapping[str, Any]] = None,
    enable_vision: Optional[bool] = None,
    host_ram_gb: Optional[float] = None,
    host_available_ram_gb: Optional[float] = None,
    online_quantization: Optional[str] = None,
    online_quantization_config: Optional[Mapping[str, Any]] = None,
    use_ple_disk_offload: bool = False,
    vllm_bin: Optional[str] = None,
    catalog_payload: Optional[Mapping[str, Any]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> EngineProcessSlot:
    """Spawns a native `vllm serve` child process group (`start_new_session=True`) in strictly 1 pass:
    probes binary CLI capabilities once (cached), delegates context sizing natively via `--max-model-len auto`/`-1`,
    awaits `/health` HTTP 200, and reads authoritative live `max_model_len` from `/v1/models`.
    """
    clean_alias, _ = _split_alias_and_precision(model_alias)
    ckpt_str = str(checkpoint_target or hf_repo_id or clean_alias).strip()
    is_q4_target = _is_qwen4_model_target(
        clean_alias,
        meta=arch_meta,
        ckpt_str=ckpt_str,
        catalog_payload=catalog_payload,
    )
    resolved_bin_path = _resolve_vllm_bin_for_model(
        clean_alias,
        explicit_vllm_bin=vllm_bin,
        meta=arch_meta,
        ckpt_str=ckpt_str,
        catalog_payload=catalog_payload,
    )
    std_rt = _get_runtime_config("vllm_standard_runtime", catalog_payload=catalog_payload)
    std_vllm_spec = str(std_rt.get("vllm_spec") or DEFAULT_VLLM_SPEC).strip()
    needs_auto_venv = (
        resolved_bin_path.startswith((DEFAULT_VLLM_VENV_DIR + "/", QWEN4_VLLM_VENV_DIR + "/"))
        and (
            not os.path.isfile(resolved_bin_path)
            or (
                is_q4_target
                and resolved_bin_path.startswith(QWEN4_VLLM_VENV_DIR + "/")
                and not _is_qwen4_venv_sentinel_ready(Path(resolved_bin_path).parent.parent)
            )
            or (
                (not is_q4_target)
                and resolved_bin_path.startswith(DEFAULT_VLLM_VENV_DIR + "/")
                and not _is_standard_vllm_venv_sentinel_ready(
                    Path(resolved_bin_path).parent.parent,
                    vllm_spec=std_vllm_spec,
                    require_auto_context=_needs_vllm_auto_context(max_model_len),
                )
            )
        )
        and (
            "google.colab" in sys.modules
            or bool(os.environ.get("COLAB_GPU"))
            or os.environ.get("PLATODOOM_AUTO_PROVISION_VENV") == "1"
        )
    )
    if needs_auto_venv:
        resolved_bin_path = _ensure_target_vllm_venv_installed(
            is_qwen4=is_q4_target,
            require_auto_context=_needs_vllm_auto_context(max_model_len),
        )

    vllm_caps = _detect_vllm_serve_capabilities(resolved_bin_path)
    built = build_vllm_serve_args(
        model_alias=model_alias,
        checkpoint_target=checkpoint_target,
        port=port,
        host=host,
        gpu_tier=gpu_tier,
        compute_capability=compute_capability,
        free_vram_gb=free_vram_gb,
        total_vram_gb=total_vram_gb,
        slot_vram_fraction=slot_vram_fraction,
        max_model_len=max_model_len,
        max_num_seqs=max_num_seqs,
        max_num_batched_tokens=max_num_batched_tokens,
        active_slot_count=active_slot_count,
        agent_count=agent_count,
        arch_meta=arch_meta,
        precision=precision,
        vllm_bin=resolved_bin_path,
        enable_vision=enable_vision,
        host_ram_gb=host_ram_gb,
        host_available_ram_gb=host_available_ram_gb,
        online_quantization=online_quantization,
        online_quantization_config=online_quantization_config,
        use_ple_disk_offload=use_ple_disk_offload,
        vllm_capabilities=vllm_caps,
        catalog_payload=catalog_payload,
    )
    flags = built["resolved_flags"]
    eff_slot_prec = str(flags.get("resolved_precision") or precision or "AUTO")
    log_dir = Path(os.environ.get("PLATODOOM_VLLM_LOG_DIR", "/tmp"))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"platodoom_vllm_slot_{int(port)}.log"

    with open(log_file, "w", encoding="utf-8") as log_fp:
        proc = subprocess.Popen(
            built["argv"],
            env=built["env"],
            stdout=log_fp,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    pgid_val: Optional[int] = None
    if hasattr(os, "getpgid"):
        try:
            pgid_val = os.getpgid(proc.pid)
        except Exception:
            pgid_val = proc.pid

    init_ctx = int(flags["max_model_len"]) if flags.get("max_model_len") else 0
    v_slot = EngineProcessSlot(
        alias=flags["model_alias"],
        hf_repo_id=hf_repo_id,
        checkpoint_target=checkpoint_target,
        checkpoint_id=checkpoint_target,
        port=int(port),
        host=str(host),
        engine="vllm",
        memory_placement=str(flags.get("memory_placement") or "gpu_resident"),
        precision=eff_slot_prec,
        weights_gb=float(weights_gb or flags.get("weights_gb") or 0.0),
        role=role,
        agent_count=max(1, int(agent_count)),
        gpu_memory_utilization=float(flags["gpu_memory_utilization"]),
        max_model_len=init_ctx,
        active_context_length=init_ctx,
        max_num_seqs=int(flags["max_num_seqs"]) if flags.get("max_num_seqs") else 32,
        max_num_batched_tokens=int(flags["max_num_batched_tokens"]) if flags.get("max_num_batched_tokens") else None,
        argv=list(built["argv"]),
        resolved_flags=dict(flags),
        process=proc,
        pid=proc.pid,
        pgid=pgid_val,
        log_path=str(log_file),
        healthy=False,
    )
    try:
        _wait_for_vllm_slot_health(
            host=host,
            port=port,
            process=proc,
            log_path=str(log_file),
            emit_progress=True,
            engine_label="vllm",
            cancel_event=cancel_event,
        )
        v_slot.healthy = True
        live_meta = _query_live_engine_metadata(host, port, engine="vllm")
        if live_meta.get("active_context_length"):
            live_ctx = int(live_meta["active_context_length"])
            v_slot.max_model_len = live_ctx
            v_slot.active_context_length = live_ctx
            v_slot.resolved_flags["max_model_len"] = live_ctx
        return v_slot
    except Exception as exc:
        _terminate_slot_process_group(v_slot, timeout_sec=5.0, poll_vram=True)
        if cancel_event is not None and cancel_event.is_set():
            raise exc
        if isinstance(exc, VLLMStartupError):
            raise
        diag_excerpt = ""
        try:
            if log_file.is_file():
                diag_excerpt = str(
                    extract_vllm_root_cause_diagnostic(
                        log_file.read_text(encoding="utf-8", errors="replace"),
                        is_timeout=isinstance(exc, TimeoutError),
                    ).get("diagnostic_excerpt")
                    or ""
                ).strip()
        except Exception:
            diag_excerpt = ""
        if diag_excerpt and diag_excerpt not in str(exc):
            raise RuntimeError(
                f"vllm serve failed for '{flags['model_alias']}' (vision={bool(flags.get('vision', False))}): "
                f"{exc}\n{diag_excerpt}"
            ) from exc
        raise exc


def _default_spawn_llama_server_process_slot(
    *,
    model_alias: str,
    hf_repo_id: str,
    checkpoint_target: str,
    port: int = 8001,
    host: str = "127.0.0.1",
    precision: Optional[str] = None,
    weights_gb: float = 0.0,
    role: str = "primary",
    agent_count: int = 1,
    max_model_len: Optional[int] = None,
    parallel_slots: Optional[int] = None,
    fit_ctx: Optional[int] = None,
    fit_target_mib: int = LLAMA_DEFAULT_FIT_TARGET_MIB,
    kv_cache_type: str = LLAMA_DEFAULT_KV_CACHE_TYPE,
    enable_vision: Optional[bool] = None,
    mmproj_path: Optional[str] = None,
    preferred_gguf_file: Optional[str] = None,
    gguf_pattern: Optional[str] = None,
    llama_server_bin: Optional[str] = None,
    memory_placement: str = "hybrid_gpu_cpu_offload",
    catalog_payload: Optional[Mapping[str, Any]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> EngineProcessSlot:
    """Spawns a native CUDA `llama-server` child process group with `--fit on --kv-unified --ctx-size 0 --fit-ctx 32768 --flash-attn on --cache-type-k/v q8_0`."""
    resolved_bin_path = _resolve_llama_server_bin(llama_server_bin, catalog_payload=catalog_payload)
    needs_install = (
        not os.path.isfile(resolved_bin_path)
        and (
            "google.colab" in sys.modules
            or bool(os.environ.get("COLAB_GPU"))
            or os.environ.get("PLATODOOM_AUTO_PROVISION_LLAMA_CPP") == "1"
        )
    )
    if needs_install:
        resolved_bin_path = _ensure_llama_cpp_installed()

    llama_caps = _detect_llama_server_capabilities(resolved_bin_path)
    built = build_llama_server_args(
        model_alias=model_alias,
        checkpoint_target=checkpoint_target,
        port=port,
        host=host,
        precision=precision,
        max_model_len=max_model_len,
        agent_count=agent_count,
        parallel_slots=parallel_slots,
        fit_ctx=fit_ctx,
        fit_target_mib=fit_target_mib,
        kv_cache_type=kv_cache_type,
        enable_vision=enable_vision,
        mmproj_path=mmproj_path,
        preferred_gguf_file=preferred_gguf_file,
        gguf_pattern=gguf_pattern,
        llama_server_bin=resolved_bin_path,
        llama_capabilities=llama_caps,
        memory_placement=memory_placement,
        weights_gb=weights_gb,
        catalog_payload=catalog_payload,
    )
    flags = built["resolved_flags"]
    log_dir = Path(os.environ.get("PLATODOOM_VLLM_LOG_DIR", "/tmp"))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"platodoom_llama_slot_{int(port)}.log"

    with open(log_file, "w", encoding="utf-8") as log_fp:
        proc = subprocess.Popen(
            built["argv"],
            env=built["env"],
            stdout=log_fp,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    pgid_val: Optional[int] = None
    if hasattr(os, "getpgid"):
        try:
            pgid_val = os.getpgid(proc.pid)
        except Exception:
            pgid_val = proc.pid

    init_ctx = int(flags["max_model_len"]) if flags.get("max_model_len") else 0
    slot = EngineProcessSlot(
        alias=flags["model_alias"],
        hf_repo_id=hf_repo_id,
        checkpoint_target=str(flags["checkpoint_target"]),
        checkpoint_id=str(flags["checkpoint_id"]),
        port=int(port),
        host=str(host),
        engine="llama.cpp",
        memory_placement=str(flags.get("memory_placement") or memory_placement),
        precision=str(flags.get("resolved_precision") or precision or "GGUF"),
        weights_gb=float(weights_gb or flags.get("weights_gb") or 0.0),
        role=role,
        agent_count=max(1, int(agent_count)),
        gpu_memory_utilization=0.0,
        max_model_len=init_ctx,
        active_context_length=init_ctx,
        max_num_seqs=int(flags.get("max_num_seqs") or max(1, int(agent_count or 1))),
        max_num_batched_tokens=None,
        argv=list(built["argv"]),
        resolved_flags=dict(flags),
        process=proc,
        pid=proc.pid,
        pgid=pgid_val,
        log_path=str(log_file),
        healthy=False,
    )
    try:
        _wait_for_vllm_slot_health(
            host=host,
            port=port,
            process=proc,
            log_path=str(log_file),
            emit_progress=True,
            engine_label="llama.cpp",
            cancel_event=cancel_event,
        )
        slot.healthy = True
        live_meta = _query_live_engine_metadata(host, port, engine="llama.cpp")
        if live_meta.get("active_context_length"):
            live_ctx = int(live_meta["active_context_length"])
            slot.max_model_len = live_ctx
            slot.active_context_length = live_ctx
            slot.resolved_flags["max_model_len"] = live_ctx
        if live_meta.get("max_num_seqs"):
            slot.max_num_seqs = int(live_meta["max_num_seqs"])
            slot.resolved_flags["max_num_seqs"] = int(live_meta["max_num_seqs"])
        if "vision" in live_meta:
            slot.resolved_flags["vision"] = bool(live_meta["vision"])
        live_placement = _detect_llama_server_memory_placement(str(log_file), default_placement=slot.memory_placement)
        slot.memory_placement = live_placement
        slot.resolved_flags["memory_placement"] = live_placement
        return slot
    except Exception as exc:
        _terminate_slot_process_group(slot, timeout_sec=5.0, poll_vram=True)
        if isinstance(exc, VLLMStartupError):
            raise
        diag_excerpt = ""
        try:
            if log_file.is_file():
                diag_excerpt = str(
                    extract_vllm_root_cause_diagnostic(
                        log_file.read_text(encoding="utf-8", errors="replace"),
                        is_timeout=isinstance(exc, TimeoutError),
                    ).get("diagnostic_excerpt")
                    or ""
                ).strip()
        except Exception:
            diag_excerpt = ""
        if diag_excerpt and diag_excerpt not in str(exc):
            raise RuntimeError(f"llama-server failed for '{flags['model_alias']}': {exc}\n{diag_excerpt}") from exc
        raise


# ---------------------------------------------------------------------------
# Shared Proxy Helpers (Dual-Engine `vLLM` + `llama.cpp` OpenAI Parity)
# ---------------------------------------------------------------------------

class ToolCallExtractionResult(tuple):
    def __new__(cls, cleaned_text: str, tool_calls: List[Dict[str, Any]], reasoning_content: Optional[str] = None):
        return super().__new__(cls, (cleaned_text, tool_calls))

    def __init__(self, cleaned_text: str, tool_calls: List[Dict[str, Any]], reasoning_content: Optional[str] = None) -> None:
        self.cleaned_text = cleaned_text
        self.tool_calls = tool_calls
        self.reasoning_content = reasoning_content


def extract_tool_calls_from_text(text: str) -> ToolCallExtractionResult:
    if not text:
        return ToolCallExtractionResult("", [], None)

    reasoning_content: Optional[str] = None
    think_matches = THINK_BLOCK_RE.findall(text)
    if think_matches:
        joined_think = "\n\n".join(m.strip() for m in think_matches if m.strip())
        reasoning_content = joined_think if joined_think else None
        cleaned_text = THINK_BLOCK_RE.sub("", text)
    elif "</think>" in text:
        think_part, remainder = text.split("</think>", 1)
        think_part = re.sub(r"^\s*<think>\s*", "", think_part, flags=re.IGNORECASE).strip()
        reasoning_content = think_part if think_part else None
        cleaned_text = remainder
    elif text.lstrip().startswith("<think>"):
        think_part = re.sub(r"^\s*<think>\s*", "", text.lstrip(), flags=re.IGNORECASE).strip()
        reasoning_content = think_part if think_part else None
        cleaned_text = ""
    else:
        cleaned_text = text

    tool_calls: List[Dict[str, Any]] = []
    xml_matches = list(XML_TOOL_CALL_RE.finditer(cleaned_text))
    if xml_matches:
        for m in xml_matches:
            fn_name = m.group(1).strip()
            fn_body = m.group(2)
            args_dict: Dict[str, Any] = {}
            for pm in XML_PARAM_RE.finditer(fn_body):
                param_name = pm.group(1).strip()
                param_val_raw = pm.group(2).strip()
                try:
                    param_val = json.loads(param_val_raw)
                except Exception:
                    param_val = param_val_raw
                args_dict[param_name] = param_val
            tool_calls.append({
                "id": f"call_{uuid.uuid4().hex[:10]}_{len(tool_calls)}",
                "type": "function",
                "function": {"name": fn_name, "arguments": json.dumps(args_dict)},
            })
        cleaned_text = XML_TOOL_CALL_RE.sub("", cleaned_text)

    for rx in (JSON_TOOL_CALL_RE, FENCED_TOOL_CALL_RE):
        for m in list(rx.finditer(cleaned_text)):
            raw_json = m.group(1).strip()
            try:
                parsed = json.loads(raw_json)
                name = str(parsed.get("name") or parsed.get("tool") or "run_command")
                args_obj = parsed.get("arguments", parsed.get("args", parsed.get("parameters", {})))
                args_str = json.dumps(args_obj) if not isinstance(args_obj, str) else args_obj
                tool_calls.append({
                    "id": f"call_{uuid.uuid4().hex[:10]}_{len(tool_calls)}",
                    "type": "function",
                    "function": {"name": name, "arguments": args_str},
                })
            except Exception:
                tool_calls.append({
                    "id": f"call_{uuid.uuid4().hex[:10]}_{len(tool_calls)}",
                    "type": "function",
                    "function": {"name": "malformed_tool_call", "arguments": raw_json},
                })
        cleaned_text = rx.sub("", cleaned_text)

    ds_matches = list(DEEPSEEK_TOOL_CALL_RE.finditer(cleaned_text))
    if ds_matches:
        for m in ds_matches:
            fn_name = (m.group(1) or "").strip()
            body = (m.group(2) or "").strip()
            try:
                parsed = json.loads(body)
                if not fn_name:
                    fn_name = str(parsed.get("name") or parsed.get("tool") or "run_command")
                    args_obj = parsed.get("arguments", parsed.get("args", parsed.get("parameters", {})))
                else:
                    args_obj = parsed
                args_str = json.dumps(args_obj) if not isinstance(args_obj, str) else args_obj
                tool_calls.append({
                    "id": f"call_{uuid.uuid4().hex[:10]}_{len(tool_calls)}",
                    "type": "function",
                    "function": {"name": fn_name, "arguments": args_str},
                })
            except Exception:
                if body:
                    tool_calls.append({
                        "id": f"call_{uuid.uuid4().hex[:10]}_{len(tool_calls)}",
                        "type": "function",
                        "function": {"name": fn_name or "malformed_tool_call", "arguments": body},
                    })
        cleaned_text = DEEPSEEK_TOOL_CALL_RE.sub("", cleaned_text)

    cleaned_text = re.sub(r"[<｜|]tool[ ▁_]calls?[ ▁_](?:begin|end)[>｜|]", "", cleaned_text)
    return ToolCallExtractionResult(cleaned_text.strip(), tool_calls, reasoning_content)


_THINKING_POSITIVE_EFFORTS: FrozenSet[str] = frozenset(
    {"minimal", "low", "medium", "high", "xhigh", "max", "enabled", "true", "on"}
)
_THINKING_NEGATIVE_EFFORTS: FrozenSet[str] = frozenset(
    {"none", "off", "disabled", "false", "0"}
)
_OPENAI_STANDARD_REASONING_EFFORTS: FrozenSet[str] = frozenset({"low", "medium", "high"})


def _extract_caller_thinking_flag(payload: Dict[str, Any]) -> Optional[bool]:
    if not isinstance(payload, dict):
        return None
    if isinstance(payload.get("enable_thinking"), bool):
        return bool(payload["enable_thinking"])
    ctk = payload.get("chat_template_kwargs")
    if isinstance(ctk, dict) and isinstance(ctk.get("enable_thinking"), bool):
        return bool(ctk["enable_thinking"])
    think_cfg = payload.get("thinking")
    if isinstance(think_cfg, bool):
        return think_cfg
    if isinstance(think_cfg, dict):
        if isinstance(think_cfg.get("enabled"), bool):
            return bool(think_cfg["enabled"])
        t_type = str(think_cfg.get("type") or "").strip().lower()
        if t_type in ("enabled", "true", "on"):
            return True
        if t_type in ("disabled", "false", "off", "none"):
            return False
    effort = payload.get("reasoning_effort")
    if isinstance(effort, str):
        eff_low = effort.strip().lower()
        if eff_low in _THINKING_NEGATIVE_EFFORTS:
            return False
        if eff_low in _THINKING_POSITIVE_EFFORTS:
            return True
    reas = payload.get("reasoning")
    if isinstance(reas, bool):
        return reas
    if isinstance(reas, dict):
        if isinstance(reas.get("enabled"), bool):
            return bool(reas["enabled"])
        reas_effort = reas.get("effort")
        if isinstance(reas_effort, str):
            r_eff_low = reas_effort.strip().lower()
            if r_eff_low in _THINKING_NEGATIVE_EFFORTS:
                return False
            if r_eff_low in _THINKING_POSITIVE_EFFORTS:
                return True
        reas_max_tokens = reas.get("max_tokens")
        if isinstance(reas_max_tokens, int) and not isinstance(reas_max_tokens, bool):
            return reas_max_tokens > 0
    return None


def _normalize_chat_messages_roles_and_content(
    raw_msgs: Any,
    *,
    max_images_per_prompt: int = 8,
    engine: str = "vllm",
) -> List[Dict[str, Any]]:
    if not isinstance(raw_msgs, list):
        return []
    eff_engine = str(engine or "vllm").strip().lower()
    raw_norm_msgs: List[Dict[str, Any]] = []
    for m_idx, raw_m in enumerate(raw_msgs):
        if not isinstance(raw_m, Mapping):
            continue
        m_copy = dict(raw_m)
        role_low = str(m_copy.get("role") or "").strip().lower()
        if role_low == "developer":
            m_copy["role"] = "system"
            role_low = "system"
        elif role_low:
            m_copy["role"] = role_low
        raw_content = m_copy.get("content")
        if isinstance(raw_content, list):
            text_parts: List[str] = []
            all_text_parts = True
            for part in raw_content:
                if isinstance(part, Mapping) and part.get("type") in ("text", "input_text"):
                    text_parts.append(str(part.get("text") or ""))
                elif isinstance(part, str):
                    text_parts.append(part)
                else:
                    all_text_parts = False
                    break
            if all_text_parts:
                m_copy["content"] = "\n\n".join(p for p in text_parts if p)
        tcs = m_copy.get("tool_calls")
        if isinstance(tcs, list):
            norm_tcs: List[Dict[str, Any]] = []
            for tc_idx, tc in enumerate(tcs):
                if not isinstance(tc, Mapping):
                    continue
                fn_raw = tc.get("function") if isinstance(tc.get("function"), Mapping) else {}
                fn_name = str(fn_raw.get("name") or tc.get("name") or "unknown")
                raw_args = fn_raw.get("arguments", tc.get("arguments", "{}"))
                args_str = raw_args if isinstance(raw_args, str) else json.dumps(raw_args if raw_args is not None else {}, ensure_ascii=False)
                norm_tcs.append({
                    "id": str(tc.get("id") or f"call_{m_idx}_{tc_idx}"),
                    "type": "function",
                    "function": {"name": fn_name, "arguments": args_str},
                })
            if norm_tcs:
                m_copy["tool_calls"] = norm_tcs
            else:
                m_copy.pop("tool_calls", None)
        if role_low == "assistant" and m_copy.get("content") is None:
            if eff_engine == "llama.cpp" or not m_copy.get("tool_calls"):
                m_copy["content"] = ""
        if role_low == "tool":
            cur_tool_content = m_copy.get("content")
            if cur_tool_content is None:
                m_copy["content"] = ""
            elif isinstance(cur_tool_content, list) and any(
                isinstance(p, Mapping) and str(p.get("type") or "").lower() in ("image_url", "input_image", "image", "text", "input_text")
                for p in cur_tool_content
            ):
                # Preserve structured multimodal tool result arrays (FS-025 §3.4)
                m_copy["content"] = list(cur_tool_content)
            elif not isinstance(cur_tool_content, str):
                m_copy["content"] = json.dumps(cur_tool_content, ensure_ascii=False)
            if m_copy.get("tool_call_id") is not None:
                m_copy["tool_call_id"] = str(m_copy["tool_call_id"]).strip()
        raw_norm_msgs.append(m_copy)

    # Repair unpaired assistant tool_calls and drop orphan tool messages so strict Jinja templates never 400
    norm_msgs: List[Dict[str, Any]] = []
    pending_tc_ids: List[str] = []
    seen_tc_ids: Set[str] = set()

    def _flush_pending_tool_results() -> None:
        nonlocal pending_tc_ids, seen_tc_ids
        if not pending_tc_ids:
            return
        for tid in pending_tc_ids:
            if tid not in seen_tc_ids:
                norm_msgs.append({
                    "role": "tool",
                    "tool_call_id": tid,
                    "content": "[Tool execution interrupted before completion]",
                })
        pending_tc_ids = []
        seen_tc_ids = set()

    for msg in raw_norm_msgs:
        role = str(msg.get("role") or "")
        tcs = msg.get("tool_calls") if isinstance(msg.get("tool_calls"), list) else None
        if role == "assistant" and tcs:
            _flush_pending_tool_results()
            norm_msgs.append(msg)
            pending_tc_ids = [str(tc.get("id") or "") for tc in tcs if isinstance(tc, Mapping) and tc.get("id")]
            seen_tc_ids = set()
        elif role == "tool":
            if not pending_tc_ids:
                # Orphan role=tool without preceding assistant tool_calls
                continue
            tc_id = str(msg.get("tool_call_id") or "").strip()
            if tc_id and tc_id in pending_tc_ids and tc_id not in seen_tc_ids:
                seen_tc_ids.add(tc_id)
                norm_msgs.append(msg)
            elif not tc_id:
                unmatched = [tid for tid in pending_tc_ids if tid not in seen_tc_ids]
                if unmatched:
                    msg["tool_call_id"] = unmatched[0]
                    seen_tc_ids.add(unmatched[0])
                    norm_msgs.append(msg)
            # Else: duplicate or mismatched tool_call_id -> drop orphan
        else:
            _flush_pending_tool_results()
            norm_msgs.append(msg)
    _flush_pending_tool_results()

    if max_images_per_prompt is not None and int(max_images_per_prompt) > 0:
        cap = int(max_images_per_prompt)
        image_coords: List[Tuple[int, int]] = []
        for msg_idx, msg in enumerate(norm_msgs):
            content_list = msg.get("content")
            if not isinstance(content_list, list):
                continue
            for part_idx, part in enumerate(content_list):
                if isinstance(part, Mapping) and part.get("type") in ("image_url", "input_image", "image"):
                    image_coords.append((msg_idx, part_idx))
        if len(image_coords) > cap:
            to_evict = set(image_coords[:-cap])
            for msg_idx in {m_i for m_i, _ in to_evict}:
                old_list = norm_msgs[msg_idx].get("content")
                if not isinstance(old_list, list):
                    continue
                norm_msgs[msg_idx]["content"] = [
                    {"type": "text", "text": "[Image previously inspected and evicted from active pixel buffer: per-prompt image limit]"}
                    if (msg_idx, part_idx) in to_evict
                    else part
                    for part_idx, part in enumerate(old_list)
                ]

    # Idempotent multi-image text separators for llama.cpp safety (FS-025 §3.3.3)
    if eff_engine == "llama.cpp":
        sep_re = re.compile(r"^Image\s+\d+\s*\([^)]*\):\s*$")
        for msg in norm_msgs:
            c_list = msg.get("content")
            if not isinstance(c_list, list):
                continue
            img_indices = [
                idx for idx, p in enumerate(c_list)
                if isinstance(p, Mapping) and p.get("type") in ("image_url", "input_image", "image")
            ]
            if len(img_indices) < 2:
                continue
            rebuilt: List[Any] = []
            ordinal = 0
            for p in c_list:
                if isinstance(p, Mapping) and p.get("type") in ("image_url", "input_image", "image"):
                    ordinal += 1
                    already_labeled = False
                    if rebuilt and isinstance(rebuilt[-1], Mapping) and rebuilt[-1].get("type") in ("text", "input_text"):
                        if sep_re.match(str(rebuilt[-1].get("text") or "").strip()):
                            already_labeled = True
                    if not already_labeled:
                        rebuilt.append({"type": "text", "text": f"Image {ordinal} (image_{ordinal}):"})
                rebuilt.append(p)
            msg["content"] = rebuilt
    return norm_msgs


def _payload_contains_images(payload: Mapping[str, Any]) -> bool:
    """Returns True iff any message in an OpenAI chat payload carries an image content part."""
    msgs = payload.get("messages")
    if not isinstance(msgs, list):
        return False
    for m in msgs:
        if not isinstance(m, Mapping):
            continue
        content = m.get("content")
        if isinstance(content, list):
            for p in content:
                if isinstance(p, Mapping) and str(p.get("type") or "").strip().lower() in ("image_url", "input_image", "image"):
                    return True
    return False


def _make_probe_png_data_url_local() -> str:
    """Self-contained stdlib 32x32 PNG data URI for live multimodal slot readiness probes."""
    import base64 as _b64
    import struct as _st
    import zlib as _zl

    w, h = 32, 32

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return _st.pack(">I", len(data)) + tag + data + _st.pack(">I", _zl.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = _st.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw_rows = b"".join(b"\x00" + (b"\x20\x80\xe0" * w) for _ in range(h))
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", _zl.compress(raw_rows, level=6))
        + _chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + _b64.b64encode(png_bytes).decode("ascii")


def _connect_upstream_http(
    host: str,
    port: int,
    *,
    connect_timeout_sec: float = 10.0,
    read_timeout_sec: Optional[float] = None,
) -> http.client.HTTPConnection:
    """Opens a loopback/upstream TCP connection with a bounded connect timeout, then applies `read_timeout_sec` (default `None` = unbounded) and `TCP_NODELAY`."""
    eff_connect = max(0.5, float(connect_timeout_sec))
    eff_read = None if read_timeout_sec is None else max(0.1, float(read_timeout_sec))
    if eff_read is not None:
        eff_connect = min(eff_connect, eff_read)
    conn = http.client.HTTPConnection(str(host), int(port), timeout=eff_connect)
    try:
        conn.connect()
        if conn.sock is not None:
            conn.sock.settimeout(eff_read)
            try:
                conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except Exception:
                pass
        conn.timeout = eff_read  # type: ignore[assignment]
        return conn
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        raise


class _ChildProcessExitAbortWatcher:
    """Watches an optional child engine process during a blocking loopback HTTP read and immediately aborts the socket if the child exits."""

    def __init__(
        self,
        process: Optional[Any],
        on_exit: Callable[[], None],
        *,
        poll_interval_sec: float = 0.25,
    ) -> None:
        self._process = process
        self._on_exit = on_exit
        self._poll_interval_sec = max(0.02, float(poll_interval_sec))
        self.exited = threading.Event()
        self.returncode: Optional[int] = None
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        proc = self._process
        if proc is None or not hasattr(proc, "poll"):
            return
        try:
            rc = proc.poll()
        except Exception:
            rc = -1
        if rc is not None:
            self.returncode = int(rc)
            self._trigger()
            return
        self._thread = threading.Thread(
            target=self._run,
            name="colab-child-exit-abort-watcher",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            try:
                self._thread.join(timeout=0.5)
            except Exception:
                pass

    def _run(self) -> None:
        proc = self._process
        while not self._stop_event.is_set() and not self.exited.is_set():
            try:
                rc = proc.poll()
            except Exception:
                rc = -1
            if rc is not None:
                self.returncode = int(rc)
                self._trigger()
                return
            self._stop_event.wait(self._poll_interval_sec)

    def _trigger(self) -> None:
        if not self.exited.is_set():
            self.exited.set()
            try:
                self._on_exit()
            except Exception:
                pass


def _post_loopback_warmup_json(
    port: int,
    path: str,
    payload: Mapping[str, Any],
    headers: Mapping[str, str],
    *,
    connect_timeout_sec: float = 10.0,
    process: Optional[Any] = None,
) -> Dict[str, Any]:
    """Executes a loopback POST with bounded TCP connect and unbounded read, aborting immediately on child crash or HTTP error."""
    raw_req = json.dumps(dict(payload), ensure_ascii=False).encode("utf-8")
    req_headers = dict(headers or {})
    req_headers.setdefault("Content-Type", "application/json")
    req_headers.setdefault("Accept", "application/json")
    req_headers["Content-Length"] = str(len(raw_req))
    req_headers["Connection"] = "close"

    conn = _connect_upstream_http(
        "127.0.0.1",
        int(port),
        connect_timeout_sec=connect_timeout_sec,
        read_timeout_sec=None,
    )
    raw_sock = conn.sock
    sock_lock = threading.Lock()

    def _abort_sock() -> None:
        with sock_lock:
            s_ref = raw_sock
            if s_ref is not None:
                try:
                    s_ref.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                try:
                    s_ref.close()
                except Exception:
                    pass

    watcher = _ChildProcessExitAbortWatcher(process, _abort_sock)
    watcher.start()
    try:
        if watcher.exited.is_set():
            raise RuntimeError(
                f"Backing engine process exited (code={watcher.returncode}) before loopback warmup POST {path}."
            )
        conn.request("POST", str(path), body=raw_req, headers=req_headers)
        resp = conn.getresponse()
        raw_resp = resp.read().decode("utf-8", errors="replace")
        status = int(resp.status)
    except Exception as exc:
        if watcher.exited.is_set():
            raise RuntimeError(
                f"Backing engine process exited (code={watcher.returncode}) during loopback warmup POST {path}."
            ) from exc
        raise
    finally:
        watcher.stop()
        try:
            conn.close()
        except Exception:
            pass

    if watcher.exited.is_set():
        raise RuntimeError(
            f"Backing engine process exited (code={watcher.returncode}) during loopback warmup POST {path}."
        )
    if status != 200:
        raise RuntimeError(f"Loopback warmup POST {path} returned HTTP {status}: {raw_resp[:1000]}")
    try:
        parsed = json.loads(raw_resp) if raw_resp.strip() else {}
    except Exception as exc:
        raise RuntimeError(f"Loopback warmup POST {path} returned non-JSON body: {raw_resp[:500]}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"Loopback warmup POST {path} returned unexpected JSON payload type: {type(parsed).__name__}")
    return parsed


def _verify_slot_multimodal_readiness(
    host: str,
    port: int,
    model_alias: str,
    engine: str = "vllm",
    *,
    process: Optional[Any] = None,
    log_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Verifies a freshly booted Vision-ON subprocess slot actually processes a 32x32 PNG image_url probe (bounded connect, zero artificial read kill timer)."""
    probe_payload = {
        "model": model_alias,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Reply with OK."},
                    {"type": "image_url", "image_url": {"url": _make_probe_png_data_url_local()}},
                ],
            }
        ],
        "max_tokens": 8,
        "temperature": 0.0,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }

    def _read_diag_excerpt() -> str:
        if log_path and os.path.isfile(str(log_path)):
            try:
                raw_log = Path(str(log_path)).read_text(encoding="utf-8", errors="replace")
                return str(extract_vllm_root_cause_diagnostic(raw_log).get("diagnostic_excerpt") or "").strip()
            except Exception:
                return ""
        return ""

    try:
        status_code, resp = _proxy_chat_completion_to_vllm_slot(
            host,
            int(port),
            model_alias,
            probe_payload,
            timeout_sec=None,
            engine=engine,
            process=process,
        )
    except Exception as exc:
        diag = _read_diag_excerpt()
        raise RuntimeError(
            f"Live multimodal PNG readiness probe failed for '{model_alias}' (engine={engine}): {exc}"
            + (f"\nDiagnostic log excerpt:\n{diag}" if diag else "")
        ) from exc

    if status_code != 200 or not isinstance(resp, Mapping) or not resp.get("choices"):
        diag = _read_diag_excerpt()
        raise RuntimeError(
            f"Live multimodal PNG readiness probe failed for '{model_alias}' (engine={engine}, status={status_code}): {resp}"
            + (f"\nDiagnostic log excerpt:\n{diag}" if diag else "")
        )
    return {"ok": True, "status_code": status_code, "vision_verified": True}


def _normalize_openai_chat_request_for_vllm(
    payload: Mapping[str, Any],
    target_model_alias: Optional[str] = None,
    *,
    max_images_per_prompt: int = 8,
    engine: str = "vllm",
) -> Dict[str, Any]:
    """Normalizes OpenAI `/v1/chat/completions` payloads uniformly for both `vLLM` and `llama-server --jinja`."""
    out = dict(payload)
    if target_model_alias:
        out["model"] = str(target_model_alias)

    thinking_pref = _extract_caller_thinking_flag(out)
    if thinking_pref is not None:
        ctk = dict(out.get("chat_template_kwargs") or {})
        ctk.setdefault("enable_thinking", bool(thinking_pref))
        out["chat_template_kwargs"] = ctk

    for custom_key in ("enable_thinking", "thinking", "reasoning", "prefer_batched"):
        out.pop(custom_key, None)

    raw_eff = out.get("reasoning_effort")
    if raw_eff is not None:
        if not isinstance(raw_eff, str) or raw_eff.strip().lower() not in _OPENAI_STANDARD_REASONING_EFFORTS:
            out.pop("reasoning_effort", None)

    raw_tools = out.get("tools")
    if isinstance(raw_tools, list) and len(raw_tools) > 0:
        norm_tools: List[Dict[str, Any]] = []
        for t in raw_tools:
            if not isinstance(t, Mapping):
                continue
            t_copy = dict(t)
            t_copy.setdefault("type", "function")
            fn_obj = t_copy.get("function")
            if isinstance(fn_obj, Mapping):
                fn_copy = dict(fn_obj)
                if not isinstance(fn_copy.get("parameters"), Mapping):
                    fn_copy["parameters"] = {"type": "object", "properties": {}}
                t_copy["function"] = fn_copy
            norm_tools.append(t_copy)
        if norm_tools:
            out["tools"] = norm_tools
        else:
            out.pop("tools", None)
            out.pop("tool_choice", None)
            out.pop("parallel_tool_calls", None)
    else:
        if "tools" in out and not raw_tools:
            out.pop("tools", None)
        if not out.get("tools"):
            out.pop("tool_choice", None)
            out.pop("parallel_tool_calls", None)

    if out.get("stream"):
        s_opts = dict(out.get("stream_options") or {})
        s_opts.setdefault("include_usage", True)
        out["stream_options"] = s_opts

    raw_msgs = out.get("messages")
    if isinstance(raw_msgs, list):
        out["messages"] = _normalize_chat_messages_roles_and_content(
            raw_msgs,
            max_images_per_prompt=max_images_per_prompt,
            engine=engine,
        )
    return out


def _normalize_response_tool_call_entry(
    tc: Mapping[str, Any],
    *,
    default_index: int,
    is_delta: bool = False,
) -> Dict[str, Any]:
    out = dict(tc)
    if is_delta:
        if out.get("index") is None:
            out["index"] = int(default_index)
        else:
            try:
                out["index"] = int(out["index"])
            except (TypeError, ValueError):
                out["index"] = int(default_index)
    fn_raw = out.get("function")
    if isinstance(fn_raw, Mapping):
        fn_copy = dict(fn_raw)
        if "arguments" in fn_copy and fn_copy["arguments"] is not None and not isinstance(fn_copy["arguments"], str):
            fn_copy["arguments"] = json.dumps(fn_copy["arguments"], ensure_ascii=False)
        out["function"] = fn_copy
    elif not is_delta:
        fn_name = str(out.get("name") or "unknown")
        raw_args = out.get("arguments", "{}")
        args_str = raw_args if isinstance(raw_args, str) else json.dumps(raw_args if raw_args is not None else {}, ensure_ascii=False)
        out["function"] = {"name": fn_name, "arguments": args_str}
    if not is_delta:
        if not out.get("id"):
            out["id"] = f"call_{uuid.uuid4().hex[:10]}_{default_index}"
        out["type"] = "function"
    else:
        has_header = bool(out.get("id") or (isinstance(out.get("function"), Mapping) and out["function"].get("name")))
        if has_header:
            out.setdefault("type", "function")
    return out


def _augment_vllm_response_reasoning_compat(
    obj: Dict[str, Any],
    fallback_model_alias: Optional[str] = None,
) -> Dict[str, Any]:
    """Mirrors `reasoning` <-> `reasoning_content` and normalizes `tool_calls` across non-streaming & SSE chunks for both `vLLM` and `llama.cpp`."""
    if not isinstance(obj, dict):
        return obj
    if fallback_model_alias:
        obj["model"] = fallback_model_alias
    choices = obj.get("choices")
    if isinstance(choices, list):
        for ch in choices:
            if not isinstance(ch, dict):
                continue
            msg = ch.get("message")
            if isinstance(msg, dict):
                if msg.get("reasoning") is not None and msg.get("reasoning_content") is None:
                    msg["reasoning_content"] = msg["reasoning"]
                elif msg.get("reasoning_content") is not None and msg.get("reasoning") is None:
                    msg["reasoning"] = msg["reasoning_content"]
                if isinstance(msg.get("tool_calls"), list):
                    msg["tool_calls"] = [
                        _normalize_response_tool_call_entry(tc, default_index=idx, is_delta=False)
                        for idx, tc in enumerate(msg["tool_calls"])
                        if isinstance(tc, Mapping)
                    ]
                content_txt = msg.get("content")
                if (
                    isinstance(content_txt, str)
                    and not msg.get("tool_calls")
                    and any(tok in content_txt for tok in ("<tool_call>", "```tool_call", "tool▁call▁begin", "<think>"))
                ):
                    extracted = extract_tool_calls_from_text(content_txt)
                    msg["content"] = extracted.cleaned_text
                    if extracted.reasoning_content and not msg.get("reasoning_content"):
                        msg["reasoning_content"] = extracted.reasoning_content
                        msg.setdefault("reasoning", extracted.reasoning_content)
                    if extracted.tool_calls:
                        msg["tool_calls"] = [
                            _normalize_response_tool_call_entry(tc, default_index=idx, is_delta=False)
                            for idx, tc in enumerate(extracted.tool_calls)
                        ]
                        if ch.get("finish_reason") in (None, "stop"):
                            ch["finish_reason"] = "tool_calls"
            delta = ch.get("delta")
            if isinstance(delta, dict):
                if delta.get("reasoning") is not None and delta.get("reasoning_content") is None:
                    delta["reasoning_content"] = delta["reasoning"]
                elif delta.get("reasoning_content") is not None and delta.get("reasoning") is None:
                    delta["reasoning"] = delta["reasoning_content"]
                if isinstance(delta.get("tool_calls"), list):
                    delta["tool_calls"] = [
                        _normalize_response_tool_call_entry(tc, default_index=idx, is_delta=True)
                        for idx, tc in enumerate(delta["tool_calls"])
                        if isinstance(tc, Mapping)
                    ]
    return obj


def _proxy_chat_completion_to_vllm_slot(
    slot_host: str,
    slot_port: int,
    slot_alias: str,
    payload: Mapping[str, Any],
    timeout_sec: Optional[float] = None,
    *,
    engine: str = "vllm",
    connect_timeout_sec: float = 10.0,
    process: Optional[Any] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Forwards non-streaming `/v1/chat/completions` locklessly to `vllm serve` or `llama-server` with bounded TCP connect and zero default read cutoff."""
    norm_payload = _normalize_openai_chat_request_for_vllm(payload, target_model_alias=slot_alias, engine=engine)
    norm_payload["stream"] = False
    raw_req = json.dumps(norm_payload, ensure_ascii=False).encode("utf-8")

    conn = _connect_upstream_http(
        str(slot_host),
        int(slot_port),
        connect_timeout_sec=connect_timeout_sec,
        read_timeout_sec=timeout_sec,
    )
    raw_sock = conn.sock
    sock_lock = threading.Lock()

    def _abort_sock() -> None:
        with sock_lock:
            s_ref = raw_sock
            if s_ref is not None:
                try:
                    s_ref.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                try:
                    s_ref.close()
                except Exception:
                    pass

    watcher = _ChildProcessExitAbortWatcher(process, _abort_sock)
    watcher.start()
    try:
        if watcher.exited.is_set():
            raise RuntimeError(
                f"Upstream {engine} process exited (code={watcher.returncode}) before /v1/chat/completions."
            )
        conn.request(
            "POST",
            "/v1/chat/completions",
            body=raw_req,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        resp = conn.getresponse()
        raw_resp = resp.read().decode("utf-8", errors="replace")
        status = int(resp.status)
    except Exception as exc:
        if watcher.exited.is_set():
            raise RuntimeError(
                f"Upstream {engine} process exited (code={watcher.returncode}) during /v1/chat/completions."
            ) from exc
        raise
    finally:
        watcher.stop()
        try:
            conn.close()
        except Exception:
            pass

    if watcher.exited.is_set():
        raise RuntimeError(
            f"Upstream {engine} process exited (code={watcher.returncode}) during /v1/chat/completions."
        )

    try:
        parsed = json.loads(raw_resp) if raw_resp else {}
    except Exception:
        parsed = {"error": {"message": raw_resp or f"Upstream {engine} HTTP {status}", "type": "upstream_error"}}

    if status == 200 and isinstance(parsed, dict):
        parsed = _augment_vllm_response_reasoning_compat(parsed, fallback_model_alias=slot_alias)
    return status, parsed


class _ClientDisconnectMonitor:
    """Watches an HTTP client socket for EOF/RST during both upstream prefill and SSE streaming."""

    def __init__(
        self,
        client_sock: Any,
        on_disconnect: Callable[[], None],
        *,
        poll_interval_sec: float = 0.05,
    ) -> None:
        self._client_sock = client_sock
        self._on_disconnect = on_disconnect
        self._poll_interval_sec = max(0.01, float(poll_interval_sec))
        self.disconnected = threading.Event()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        sock = self._client_sock
        if not isinstance(sock, socket.socket):
            return
        try:
            if sock.fileno() < 0:
                return
        except Exception:
            return
        self._thread = threading.Thread(
            target=self._run,
            name="colab-sse-disconnect-monitor",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            try:
                self._thread.join(timeout=0.5)
            except Exception:
                pass

    def _run(self) -> None:
        sock = self._client_sock
        while not self._stop_event.is_set() and not self.disconnected.is_set():
            try:
                fd = sock.fileno()
                if fd < 0:
                    self._trigger()
                    return
                rlist, _, xlist = select.select([sock], [], [sock], self._poll_interval_sec)
            except (OSError, ValueError):
                if not self._stop_event.is_set():
                    self._trigger()
                return
            if not rlist and not xlist:
                continue
            try:
                peek_flags = socket.MSG_PEEK | getattr(socket, "MSG_DONTWAIT", 0)
                peeked = sock.recv(1, peek_flags)
                if peeked == b"":
                    self._trigger()
                    return
                # Client sent unexpected pipelined bytes rather than closing; yield briefly.
                self._stop_event.wait(self._poll_interval_sec)
            except BlockingIOError:
                continue
            except (ConnectionResetError, BrokenPipeError, OSError):
                if not self._stop_event.is_set():
                    self._trigger()
                return

    def _trigger(self) -> None:
        if not self.disconnected.is_set():
            self.disconnected.set()
            try:
                self._on_disconnect()
            except Exception:
                pass


def _proxy_sse_chat_completion_to_vllm_slot(
    handler: BaseHTTPRequestHandler,
    slot_host: str,
    slot_port: int,
    slot_alias: str,
    payload: Mapping[str, Any],
    timeout_sec: Optional[float] = None,
    *,
    engine: str = "vllm",
    connect_timeout_sec: float = 10.0,
) -> None:
    """Streams SSE chunks line-by-line from `vllm serve` or `llama-server` with bounded connect, zero default read cutoff, and immediate `SHUT_RDWR` abort propagation during both prefill and streaming."""
    client_sock = getattr(handler, "connection", None)
    if client_sock is not None:
        try:
            client_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass

    norm_payload = _normalize_openai_chat_request_for_vllm(payload, target_model_alias=slot_alias, engine=engine)
    norm_payload["stream"] = True
    raw_req = json.dumps(norm_payload, ensure_ascii=False).encode("utf-8")

    conn: Optional[http.client.HTTPConnection] = None
    resp: Optional[http.client.HTTPResponse] = None
    raw_sock: Optional[socket.socket] = None
    sock_close_lock = threading.Lock()
    disconnect_monitor: Optional[_ClientDisconnectMonitor] = None

    def _abort_upstream_socket() -> None:
        with sock_close_lock:
            s_ref = raw_sock
            if s_ref is not None:
                try:
                    s_ref.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                try:
                    s_ref.close()
                except Exception:
                    pass

    # Streaming fallback healer for raw `<tool_call>...</tool_call>` leaks + delta tool_call ID consistency
    _TC_OPEN_TAG = "<tool_call>"
    _TC_CLOSE_TAG = "</tool_call>"
    tc_prefix_buf = ""
    in_raw_tc_block = False
    raw_tc_block_buf = ""
    next_synth_tc_index = 0
    seen_tc_ids_by_idx: Dict[int, str] = {}
    emitted_healed_tool_calls = False
    last_chunk_template: Dict[str, Any] = {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": slot_alias,
    }

    def _write_sse_obj(obj: Dict[str, Any]) -> None:
        handler.wfile.write(f"data: {json.dumps(obj, ensure_ascii=False)}\n\n".encode("utf-8"))
        handler.wfile.flush()

    def _flush_healed_raw_tool_calls(block_text: str) -> None:
        nonlocal next_synth_tc_index, emitted_healed_tool_calls
        extracted = extract_tool_calls_from_text(block_text)
        if extracted.cleaned_text:
            _write_sse_obj({
                **last_chunk_template,
                "choices": [{"index": 0, "delta": {"content": extracted.cleaned_text}, "finish_reason": None}],
            })
        if extracted.tool_calls:
            emitted_healed_tool_calls = True
            for raw_tc in extracted.tool_calls:
                norm_tc = _normalize_response_tool_call_entry(raw_tc, default_index=next_synth_tc_index, is_delta=False)
                tc_idx = next_synth_tc_index
                next_synth_tc_index += 1
                seen_tc_ids_by_idx[tc_idx] = str(norm_tc["id"])
                _write_sse_obj({
                    **last_chunk_template,
                    "choices": [{
                        "index": 0,
                        "delta": {
                            "tool_calls": [{
                                "index": tc_idx,
                                "id": norm_tc["id"],
                                "type": "function",
                                "function": {
                                    "name": norm_tc["function"]["name"],
                                    "arguments": norm_tc["function"]["arguments"],
                                },
                            }]
                        },
                        "finish_reason": None,
                    }],
                })
        elif not extracted.cleaned_text and block_text:
            _write_sse_obj({
                **last_chunk_template,
                "choices": [{"index": 0, "delta": {"content": block_text}, "finish_reason": None}],
            })

    try:
        conn = _connect_upstream_http(
            str(slot_host),
            int(slot_port),
            connect_timeout_sec=connect_timeout_sec,
            read_timeout_sec=timeout_sec,
        )
        raw_sock = conn.sock
        disconnect_monitor = _ClientDisconnectMonitor(client_sock, _abort_upstream_socket)
        disconnect_monitor.start()

        conn.request(
            "POST",
            "/v1/chat/completions",
            body=raw_req,
            headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
        )
        resp = conn.getresponse()
        if disconnect_monitor.disconnected.is_set():
            return
        if int(resp.status) != 200:
            err_raw = resp.read()
            handler.send_response(int(resp.status))
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Content-Length", str(len(err_raw)))
            handler.end_headers()
            handler.wfile.write(err_raw)
            return

        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
        handler.send_header("Cache-Control", "no-cache, no-transform")
        handler.send_header("Connection", "keep-alive")
        handler.send_header("X-Accel-Buffering", "no")
        handler.end_headers()
        handler.wfile.write(b": keepalive\n\n")
        handler.wfile.flush()

        while not disconnect_monitor.disconnected.is_set():
            raw_line = resp.fp.readline()
            if not raw_line or disconnect_monitor.disconnected.is_set():
                break
            line_str = raw_line.decode("utf-8", errors="replace").strip()
            if not line_str:
                continue
            if line_str.startswith(":"):
                handler.wfile.write(f"{line_str}\n\n".encode("utf-8"))
                handler.wfile.flush()
                continue
            if not line_str.startswith("data:"):
                continue
            data_part = line_str[5:].strip()
            if data_part == "[DONE]":
                if in_raw_tc_block and raw_tc_block_buf:
                    _flush_healed_raw_tool_calls(raw_tc_block_buf)
                    raw_tc_block_buf = ""
                    in_raw_tc_block = False
                if tc_prefix_buf:
                    _write_sse_obj({
                        **last_chunk_template,
                        "choices": [{"index": 0, "delta": {"content": tc_prefix_buf}, "finish_reason": None}],
                    })
                    tc_prefix_buf = ""
                handler.wfile.write(b"data: [DONE]\n\n")
                handler.wfile.flush()
                break
            try:
                chunk_obj = json.loads(data_part)
                if not isinstance(chunk_obj, dict):
                    handler.wfile.write(f"data: {data_part}\n\n".encode("utf-8"))
                    handler.wfile.flush()
                    continue
                chunk_obj = _augment_vllm_response_reasoning_compat(chunk_obj, fallback_model_alias=slot_alias)
                if chunk_obj.get("id"):
                    last_chunk_template["id"] = chunk_obj["id"]
                if chunk_obj.get("created"):
                    last_chunk_template["created"] = chunk_obj["created"]
                choices = chunk_obj.get("choices")
                if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict):
                    ch0 = choices[0]
                    delta0 = ch0.get("delta") if isinstance(ch0.get("delta"), dict) else {}
                    # Enforce valid id/type on first chunk for each structured delta.tool_calls index
                    if isinstance(delta0.get("tool_calls"), list):
                        for tc_item in delta0["tool_calls"]:
                            if not isinstance(tc_item, dict):
                                continue
                            idx_val = int(tc_item.get("index", 0))
                            next_synth_tc_index = max(next_synth_tc_index, idx_val + 1)
                            if idx_val not in seen_tc_ids_by_idx:
                                tc_id = str(tc_item.get("id") or f"call_{uuid.uuid4().hex[:10]}_{idx_val}")
                                tc_item["id"] = tc_id
                                tc_item.setdefault("type", "function")
                                seen_tc_ids_by_idx[idx_val] = tc_id
                    # Lightweight prefix-triggered raw `<tool_call>` leak healer (zero buffering on ordinary text)
                    d_content = delta0.get("content")
                    if isinstance(d_content, str) and d_content and not delta0.get("tool_calls"):
                        stream_text = tc_prefix_buf + d_content
                        tc_prefix_buf = ""
                        emit_text_parts: List[str] = []
                        while stream_text:
                            if in_raw_tc_block:
                                close_idx = stream_text.find(_TC_CLOSE_TAG)
                                if close_idx != -1:
                                    raw_tc_block_buf += stream_text[: close_idx + len(_TC_CLOSE_TAG)]
                                    stream_text = stream_text[close_idx + len(_TC_CLOSE_TAG) :]
                                    _flush_healed_raw_tool_calls(raw_tc_block_buf)
                                    raw_tc_block_buf = ""
                                    in_raw_tc_block = False
                                else:
                                    raw_tc_block_buf += stream_text
                                    stream_text = ""
                            else:
                                open_idx = stream_text.find(_TC_OPEN_TAG)
                                if open_idx != -1:
                                    if open_idx > 0:
                                        emit_text_parts.append(stream_text[:open_idx])
                                    in_raw_tc_block = True
                                    raw_tc_block_buf = _TC_OPEN_TAG
                                    stream_text = stream_text[open_idx + len(_TC_OPEN_TAG) :]
                                else:
                                    # Check whether trailing chars are a strict prefix of `<tool_call>`
                                    lt_idx = stream_text.rfind("<")
                                    if lt_idx != -1:
                                        tail = stream_text[lt_idx:]
                                        if len(tail) < len(_TC_OPEN_TAG) and _TC_OPEN_TAG.startswith(tail):
                                            if lt_idx > 0:
                                                emit_text_parts.append(stream_text[:lt_idx])
                                            tc_prefix_buf = tail
                                            stream_text = ""
                                            break
                                    emit_text_parts.append(stream_text)
                                    stream_text = ""
                        joined_emit = "".join(emit_text_parts)
                        if joined_emit:
                            delta0["content"] = joined_emit
                        else:
                            delta0.pop("content", None)
                            if not delta0 and ch0.get("finish_reason") is None and not chunk_obj.get("usage"):
                                continue
                    if ch0.get("finish_reason") is not None:
                        if in_raw_tc_block and raw_tc_block_buf:
                            _flush_healed_raw_tool_calls(raw_tc_block_buf)
                            raw_tc_block_buf = ""
                            in_raw_tc_block = False
                        if tc_prefix_buf:
                            _write_sse_obj({
                                **last_chunk_template,
                                "choices": [{"index": 0, "delta": {"content": tc_prefix_buf}, "finish_reason": None}],
                            })
                            tc_prefix_buf = ""
                        if emitted_healed_tool_calls and ch0.get("finish_reason") == "stop":
                            ch0["finish_reason"] = "tool_calls"
                _write_sse_obj(chunk_obj)
            except Exception:
                handler.wfile.write(f"data: {data_part}\n\n".encode("utf-8"))
                handler.wfile.flush()
    except (BrokenPipeError, ConnectionResetError, OSError, http.client.HTTPException):
        pass
    finally:
        if disconnect_monitor is not None:
            disconnect_monitor.stop()
        handler.close_connection = True
        _abort_upstream_socket()
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _proxy_stream_to_token_queue(
    slot_host: str,
    slot_port: int,
    slot_alias: str,
    payload: Mapping[str, Any],
    token_queue: queue.Queue,
    abort_event: threading.Event,
    timeout_sec: Optional[float] = None,
    *,
    engine: str = "vllm",
    connect_timeout_sec: float = 10.0,
) -> None:
    norm_payload = _normalize_openai_chat_request_for_vllm(payload, target_model_alias=slot_alias, engine=engine)
    norm_payload["stream"] = True
    raw_req = json.dumps(norm_payload, ensure_ascii=False).encode("utf-8")
    conn = _connect_upstream_http(
        str(slot_host),
        int(slot_port),
        connect_timeout_sec=connect_timeout_sec,
        read_timeout_sec=timeout_sec,
    )
    resp: Optional[http.client.HTTPResponse] = None
    try:
        conn.request(
            "POST",
            "/v1/chat/completions",
            body=raw_req,
            headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
        )
        resp = conn.getresponse()
        if int(resp.status) != 200:
            err_body = resp.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Upstream {engine} HTTP {resp.status}: {err_body}")
        while not abort_event.is_set():
            raw_line = resp.fp.readline()
            if not raw_line:
                break
            line_str = raw_line.decode("utf-8", errors="replace").strip()
            if not line_str or not line_str.startswith("data:"):
                continue
            data_part = line_str[5:].strip()
            if data_part == "[DONE]":
                break
            try:
                chunk_obj = json.loads(data_part)
                if isinstance(chunk_obj, dict):
                    chunk_obj = _augment_vllm_response_reasoning_compat(chunk_obj, fallback_model_alias=slot_alias)
                    token_queue.put({"type": "chunk", "data": chunk_obj})
            except Exception:
                pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Dual-Engine Supervisor (`BatchedQwen35ServingEngine` / `BatchedModelServingEngine`)
# ---------------------------------------------------------------------------

@dataclass
class LoadedModelSlot:
    """Represents a resident serving slot (`vllm`, `llama.cpp`, `diffusion`, or `tpu`)."""

    alias: str
    hf_repo_id: str
    checkpoint_id: str
    engine: str = "vllm"
    memory_placement: str = "gpu_resident"
    precision: str = "AUTO"
    weights_gb: float = 0.0
    role: str = "primary"
    agent_count: int = 1
    expected_concurrency: int = 1
    model: Any = None
    tokenizer: Any = None
    upstream_host: str = "127.0.0.1"
    upstream_port: Optional[int] = None
    vllm_slot: Optional[EngineProcessSlot] = None
    max_model_len: int = 0
    active_context_length: int = 0
    modality: str = "text"

    @property
    def engine_slot(self) -> Optional[EngineProcessSlot]:
        return self.vllm_slot

    @property
    def is_resident(self) -> bool:
        if self.vllm_slot is not None:
            proc = getattr(self.vllm_slot, "process", None)
            if proc is not None and hasattr(proc, "poll"):
                try:
                    if proc.poll() is not None:
                        return False
                except Exception:
                    return False
        if self.upstream_port is not None:
            return True
        if self.model is not None and (self.tokenizer is not None or self.modality == "image"):
            return True
        return False

    @property
    def resolved_flags(self) -> Dict[str, Any]:
        if self.vllm_slot is not None and isinstance(getattr(self.vllm_slot, "resolved_flags", None), dict):
            return dict(self.vllm_slot.resolved_flags)
        return {}

    @property
    def vision(self) -> bool:
        return bool(self.resolved_flags.get("vision", False))


class _UpstreamHTTPStatusError(RuntimeError):
    def __init__(self, status_code: int, payload: Dict[str, Any]):
        self.status_code = int(status_code)
        self.payload = payload if isinstance(payload, dict) else {"error": {"message": str(payload)}}
        err_obj = self.payload.get("error")
        msg = err_obj.get("message") if isinstance(err_obj, dict) else str(err_obj or self.payload)
        super().__init__(str(msg or f"Upstream HTTP {self.status_code}"))


class BatchedQwen35ServingEngine:
    """Port-8000 Dual-Engine Supervisor (`vLLM` + `llama.cpp` GGUF) with zero custom serving math."""

    def __init__(
        self,
        model: Any = None,
        tokenizer: Any = None,
        total_vram_gb: float = 40.0,
        max_num_seqs: int = 32,
        max_model_len: Optional[int] = None,
        max_num_batched_tokens: int = 16384,
        active_model_alias: Optional[str] = None,
        active_hf_repo_id: Optional[str] = None,
        loaded_checkpoint_path: Optional[str] = None,
        model_loader: Optional[Callable[..., Tuple[Any, Any, str]]] = None,
        initial_stack: Optional[Sequence[Any]] = None,
        agent_counts: Optional[Mapping[str, int]] = None,
        vllm_spawner: Optional[Callable[..., EngineProcessSlot]] = None,
        llama_spawner: Optional[Callable[..., EngineProcessSlot]] = None,
        use_vllm_subprocess: Optional[bool] = None,
        base_vllm_port: int = 8001,
        gpu_tier: Optional[str] = None,
        compute_capability: Optional[Tuple[int, int]] = None,
        accelerator_name: Optional[str] = None,
        initial_vllm_slot: Optional[EngineProcessSlot] = None,
        free_vram_gb: Optional[float] = None,
        host_ram_total_gib: Optional[float] = None,
        host_ram_available_gib: Optional[float] = None,
        disk_free_gib: Optional[float] = None,
        catalog_payload: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self.model = model
        self.tokenizer = tokenizer
        self.total_vram_gb = float(total_vram_gb)
        self._explicit_free_vram_gb = float(free_vram_gb) if free_vram_gb is not None else None
        self._explicit_host_ram_total_gib = float(host_ram_total_gib) if host_ram_total_gib is not None else None
        self._explicit_host_ram_avail_gib = float(host_ram_available_gib) if host_ram_available_gib is not None else None
        self._explicit_disk_free_gib = float(disk_free_gib) if disk_free_gib is not None else None
        self._catalog_payload = dict(catalog_payload) if isinstance(catalog_payload, Mapping) else None

        self._model_loader = model_loader or default_physical_model_loader
        self._vllm_spawner = vllm_spawner or _default_spawn_vllm_process_slot
        self._llama_spawner = llama_spawner or _default_spawn_llama_server_process_slot
        self._use_vllm_subprocess = (
            bool(use_vllm_subprocess)
            if use_vllm_subprocess is not None
            else (vllm_spawner is not None or llama_spawner is not None or initial_vllm_slot is not None or model is None)
        )
        self._base_vllm_port = int(base_vllm_port)
        self.compute_capability = compute_capability
        self.accelerator_name = accelerator_name or "NVIDIA GPU"
        _detected_tier = (
            classify_gpu_tier(self.total_vram_gb, compute_capability, self.accelerator_name)
            if float(self.total_vram_gb or 0.0) > 0.0
            else None
        )
        if _detected_tier and (
            not gpu_tier
            or (str(gpu_tier).strip().upper() == "A100" and float(self.total_vram_gb or 0.0) >= 70.0)
        ):
            self.gpu_tier = _detected_tier
        else:
            self.gpu_tier = gpu_tier or _detected_tier or "T4"

        self.switch_in_progress: Optional[str] = None
        self.last_switch_error: Optional[str] = None
        self._shutdown_requested: bool = False
        self._shutdown_reason: Optional[str] = None
        self._shutdown_event = threading.Event()
        self._tunnel_url: Optional[str] = None
        self._tunnel_provider: Optional[str] = None
        self._tunnel_probe_fn: Optional[Callable[[], bool]] = None
        self._active_lease_count: int = 0
        self._switch_job_state: Dict[str, Any] = {
            "status": "idle",
            "job_id": None,
            "target_model": None,
            "engine": None,
            "stage": "idle",
            "started_at": None,
            "http_status": None,
            "result": None,
        }
        self._loaded_checkpoint_id: Optional[str] = loaded_checkpoint_path
        self.stack_preset: Optional[str] = None
        self.loaded_models: Dict[str, LoadedModelSlot] = {}
        self.inactive_unloaded_models: Dict[str, Dict[str, Any]] = {}
        self.model_agent_counts: Dict[str, int] = {}
        self.configured_models: List[str] = []
        self.active_model_alias: Optional[str] = active_model_alias
        self.active_hf_repo_id: Optional[str] = active_hf_repo_id
        self.config: Dict[str, Any] = {
            "total_vram_gb": float(total_vram_gb),
            "max_num_seqs": max(1, int(max_num_seqs)),
            "max_model_len": int(max_model_len) if (max_model_len is not None and int(max_model_len) > 0) else None,
            "max_num_batched_tokens": max(1024, int(max_num_batched_tokens)),
        }
        self._control_lock = threading.Lock()
        self._metrics_lock = threading.Lock()
        self._server_started_at: float = time.time()
        self._total_requests_served = 0
        self._total_inference_requests = 0
        self._inflight_requests = 0
        self._last_activity_epoch = self._server_started_at
        self._last_inference_activity_at: Optional[float] = None
        self._crashed_slots: List[Dict[str, Any]] = []
        self._last_error_excerpt: Optional[str] = None

        if initial_vllm_slot is not None:
            self._bind_engine_process_slot(initial_vllm_slot)
        elif self.model is not None:
            alias = active_model_alias or UNIFIED_MODEL_ALIAS
            repo = active_hf_repo_id or alias
            is_img = self.tokenizer is None
            init_inproc_ctx = int(self.config["max_model_len"] or 0)
            slot = LoadedModelSlot(
                alias=alias,
                hf_repo_id=repo,
                checkpoint_id=loaded_checkpoint_path or repo,
                engine="diffusion" if is_img else "tpu",
                memory_placement="gpu_resident" if is_img else "tpu_hbm",
                model=self.model,
                tokenizer=self.tokenizer,
                modality="image" if is_img else "text",
                max_model_len=init_inproc_ctx,
                active_context_length=init_inproc_ctx,
            )
            self.loaded_models = {alias: slot}
            self.configured_models = [alias]
            self.model_agent_counts = {alias: 1}
            self.active_model_alias = alias
            self.active_hf_repo_id = repo

        if initial_stack is not None:
            st_res = self.load_model_stack(initial_stack, agent_counts=agent_counts)
            if not st_res.get("ok"):
                raise RuntimeError(str(st_res.get("diagnostic") or "Failed loading initial_stack."))

    def _record_request_served(self, count: int = 1) -> None:
        now = time.time()
        with self._metrics_lock:
            self._total_requests_served += int(count)
            self._total_inference_requests += int(count)
            self._last_activity_epoch = now
            self._last_inference_activity_at = now

    @contextmanager
    def _track_inflight_request(self) -> Iterator[None]:
        now = time.time()
        with self._metrics_lock:
            self._inflight_requests += 1
            self._last_activity_epoch = now
            self._last_inference_activity_at = now
        try:
            yield
        finally:
            done_ts = time.time()
            with self._metrics_lock:
                self._inflight_requests = max(0, self._inflight_requests - 1)
                self._last_activity_epoch = done_ts
                self._last_inference_activity_at = done_ts

    def set_tunnel_state(
        self,
        *,
        public_url: Optional[str] = None,
        provider: Optional[str] = None,
        probe_fn: Optional[Callable[[], bool]] = None,
    ) -> None:
        """Registers live public HTTPS tunnel metadata and a non-blocking O(1) liveness probe."""
        with self._metrics_lock:
            if public_url is not None:
                self._tunnel_url = str(public_url).strip() or None
            if provider is not None:
                self._tunnel_provider = str(provider).strip() or None
            if probe_fn is not None:
                self._tunnel_probe_fn = probe_fn

    def get_tunnel_status(self) -> Dict[str, Any]:
        """Returns non-blocking public tunnel telemetry (`tunnel_url`, `tunnel_provider`, `tunnel_alive`)."""
        with self._metrics_lock:
            t_url = self._tunnel_url
            t_prov = self._tunnel_provider
            t_probe = self._tunnel_probe_fn
        t_alive: Optional[bool]
        if callable(t_probe):
            try:
                t_alive = bool(t_probe())
            except Exception:
                t_alive = False
        elif t_url:
            t_alive = True
        else:
            t_alive = None
        return {
            "tunnel_url": t_url,
            "tunnel_provider": t_prov,
            "tunnel_alive": t_alive,
        }

    def _reap_dead_slots(self) -> List[Dict[str, Any]]:
        """Detects exited child engine subprocesses, captures exit code + diagnostic tail, and evicts phantom slots."""
        evicted: List[Dict[str, Any]] = []
        for alias, slot in list((self.loaded_models or {}).items()):
            e_slot = getattr(slot, "vllm_slot", None)
            if e_slot is None:
                continue
            proc = getattr(e_slot, "process", None)
            if proc is None or not hasattr(proc, "poll"):
                continue
            try:
                rc = proc.poll()
            except Exception:
                rc = -1
            if rc is None:
                continue

            log_tail = ""
            log_path = getattr(e_slot, "log_path", None)
            if log_path and os.path.isfile(str(log_path)):
                try:
                    with open(str(log_path), "r", encoding="utf-8", errors="replace") as lf:
                        lf.seek(0, os.SEEK_END)
                        size = lf.tell()
                        lf.seek(max(0, size - 32768), os.SEEK_SET)
                        log_tail = lf.read()
                except Exception:
                    log_tail = ""
            diag = extract_vllm_root_cause_diagnostic(log_tail) if log_tail else {}
            diag_excerpt = str(diag.get("diagnostic_excerpt") or "").strip()
            if not diag_excerpt:
                diag_excerpt = f"{slot.engine} subprocess for '{alias}' exited unexpectedly with exit code {rc}."
            crash_rec: Dict[str, Any] = {
                "alias": alias,
                "engine": slot.engine,
                "exit_code": int(rc),
                "pid": getattr(e_slot, "pid", None) or getattr(proc, "pid", None),
                "detected_at_epoch": time.time(),
                "is_oom": bool(diag.get("is_oom", False)),
                "diagnostic_excerpt": diag_excerpt[:2000],
            }
            e_slot.healthy = False
            slot.upstream_port = None
            self.loaded_models.pop(alias, None)
            evicted.append(crash_rec)
            with self._metrics_lock:
                self._crashed_slots.append(crash_rec)
                if len(self._crashed_slots) > 8:
                    self._crashed_slots = self._crashed_slots[-8:]
                self._last_error_excerpt = crash_rec["diagnostic_excerpt"]
            self.last_switch_error = crash_rec["diagnostic_excerpt"]

        if evicted:
            if self.active_model_alias not in self.loaded_models:
                self.active_model_alias = next(iter(self.loaded_models.keys()), None)
        return evicted

    def _probe_free_vram_gb(self) -> float:
        if self._explicit_free_vram_gb is not None:
            return min(self.total_vram_gb, max(0.5, float(self._explicit_free_vram_gb)))
        try:
            import torch

            if torch.cuda.is_available():
                free_b, total_b = torch.cuda.mem_get_info(0)
                live_total = float(total_b) / float(1024 ** 3)
                if abs(live_total - self.total_vram_gb) <= 2.5:
                    return round(float(free_b) / float(1024 ** 3), 3)
        except Exception:
            pass
        return self.total_vram_gb

    def get_live_hardware_snapshot(self, cache_root: str = "/content/models") -> Dict[str, Any]:
        det_tot_ram, det_avail_ram = _read_host_ram_gib()
        tot_ram = self._explicit_host_ram_total_gib if self._explicit_host_ram_total_gib is not None else det_tot_ram
        avail_ram = self._explicit_host_ram_avail_gib if self._explicit_host_ram_avail_gib is not None else det_avail_ram
        disk_free = self._explicit_disk_free_gib if self._explicit_disk_free_gib is not None else _read_disk_free_gib(cache_root)
        is_tpu = bool(str(self.gpu_tier or "").startswith(("v5e", "v6e")))
        cc = _infer_cc_from_tier(self.gpu_tier, self.compute_capability, catalog_payload=self._catalog_payload) if not is_tpu else (0, 0)
        return {
            "accelerator_type": "TPU" if is_tpu else "GPU",
            "accelerator_name": self.accelerator_name,
            "gpu_tier": self.gpu_tier,
            "compute_capability_tuple": cc,
            "compute_capability": _format_sm_label(cc, is_tpu=is_tpu),
            "vram_total_gib": round(self.total_vram_gb, 3),
            "vram_free_gib": round(self._probe_free_vram_gb(), 3),
            "host_ram_total_gib": round(tot_ram, 2) if tot_ram is not None else None,
            "host_ram_available_gib": round(avail_ram, 2) if avail_ram is not None else None,
            "disk_free_gib": round(disk_free, 2),
            "is_tpu": is_tpu,
        }

    def _bind_engine_process_slot(self, e_slot: EngineProcessSlot, role: str = "primary") -> LoadedModelSlot:
        ctx_len = int(e_slot.active_context_length or e_slot.max_model_len or 0)
        slot = LoadedModelSlot(
            alias=e_slot.alias,
            hf_repo_id=e_slot.hf_repo_id,
            checkpoint_id=e_slot.checkpoint_id or e_slot.checkpoint_target,
            engine=e_slot.engine,
            memory_placement=e_slot.memory_placement,
            precision=e_slot.precision,
            weights_gb=e_slot.weights_gb,
            role=role,
            agent_count=e_slot.agent_count,
            expected_concurrency=e_slot.agent_count,
            upstream_host=e_slot.host,
            upstream_port=e_slot.port,
            vllm_slot=e_slot,
            max_model_len=ctx_len,
            active_context_length=ctx_len,
            modality="text",
        )
        self.loaded_models = {e_slot.alias: slot}
        self.inactive_unloaded_models = {}
        self.model_agent_counts = {e_slot.alias: e_slot.agent_count}
        self.configured_models = [e_slot.alias]
        self.stack_preset = None
        self.active_model_alias = e_slot.alias
        self.active_hf_repo_id = e_slot.hf_repo_id
        self._loaded_checkpoint_id = slot.checkpoint_id
        self.config["max_model_len"] = ctx_len if ctx_len > 0 else None
        self.config["max_num_seqs"] = int(e_slot.max_num_seqs)
        if e_slot.max_num_batched_tokens is not None and int(e_slot.max_num_batched_tokens) > 0:
            self.config["max_num_batched_tokens"] = int(e_slot.max_num_batched_tokens)
        with self._metrics_lock:
            self._crashed_slots.clear()
            self._last_error_excerpt = None
            self._last_activity_epoch = time.time()
        return slot

    def _evict_loaded_model(
        self,
        *,
        verify_vram_reclaimed: bool = True,
        terminate_timeout_sec: float = 10.0,
    ) -> Dict[str, Any]:
        reclaim_info: Dict[str, Any] = {"vram_reclaimed": True, "free_vram_gb": None}
        for sl in list(self.loaded_models.values()):
            if sl.vllm_slot is not None:
                term_res = _terminate_slot_process_group(
                    sl.vllm_slot,
                    timeout_sec=float(terminate_timeout_sec),
                    poll_vram=verify_vram_reclaimed,
                    vram_reclaim_timeout_sec=15.0,
                )
                reclaim_info = term_res
                sl.vllm_slot = None
            sl.upstream_port = None
            sl.model = None
            sl.tokenizer = None
        self.loaded_models.clear()
        self.inactive_unloaded_models.clear()
        self.model_agent_counts.clear()
        self.configured_models.clear()
        self.stack_preset = None
        self.model = None
        self.tokenizer = None
        self.active_model_alias = None
        self.active_hf_repo_id = None
        self._loaded_checkpoint_id = None
        gc.collect()
        return reclaim_info

    def close(self, reason: Optional[str] = None) -> None:
        if reason is not None and str(reason).strip():
            self._shutdown_reason = str(reason).strip()
        self._shutdown_requested = True
        self._shutdown_event.set()
        self._evict_loaded_model(verify_vram_reclaimed=False, terminate_timeout_sec=2.5)

    def get_switch_job_status(self) -> Dict[str, Any]:
        st = dict(self._switch_job_state)
        started = st.get("started_at")
        if started is not None and st.get("status") == "running":
            st["elapsed_sec"] = round(max(0.0, time.time() - float(started)), 2)
        elif started is not None and st.get("finished_at") is not None:
            st["elapsed_sec"] = round(max(0.0, float(st["finished_at"]) - float(started)), 2)
        else:
            st["elapsed_sec"] = 0.0
        st["switch_in_progress"] = self.switch_in_progress
        return st

    def _set_switch_job_stage(self, stage: str) -> None:
        if isinstance(self._switch_job_state, dict) and self._switch_job_state.get("status") == "running":
            self._switch_job_state["stage"] = str(stage)

    def start_switch_model_async(
        self,
        *,
        sync_callback: Optional[Callable[[], None]] = None,
        **switch_kwargs: Any,
    ) -> Dict[str, Any]:
        """Tunnel-safe async hot-swap entrypoint: validates lock & physical fit synchronously (<20ms),
        then executes staging + VRAM reclamation + engine boot in a background worker and returns HTTP 202 Accepted.
        Eliminates ngrok 300s (ERR_NGROK_3004) and Cloudflare 100s (524) proxy timeouts on large model downloads.
        """
        model_alias = str(switch_kwargs.get("model_alias") or "").strip()
        if not self._control_lock.acquire(blocking=False):
            in_prog = self.switch_in_progress or (self._switch_job_state.get("target_model") or "active")
            msg = f"Model switch already in progress ('{in_prog}'). Poll GET /v1/internal/switch-status."
            return {
                "ok": False,
                "http_status": 409,
                "code": "switch_in_progress",
                "switching_to": in_prog,
                "error": {"code": "SWITCH_IN_PROGRESS", "message": msg},
                "requested_model": model_alias,
                "diagnostic": msg,
            }

        try:
            if self._switch_job_state.get("status") == "running":
                in_prog = self.switch_in_progress or (self._switch_job_state.get("target_model") or "active")
                msg = f"Model switch already in progress ('{in_prog}'). Poll GET /v1/internal/switch-status."
                return {
                    "ok": False,
                    "http_status": 409,
                    "code": "switch_in_progress",
                    "switching_to": in_prog,
                    "error": {"code": "SWITCH_IN_PROGRESS", "message": msg},
                    "requested_model": model_alias,
                    "diagnostic": msg,
                }
            clean_alias, inline_prec = _split_alias_and_precision(model_alias)
            eff_prec = switch_kwargs.get("precision") or inline_prec
            hf_repo_id = switch_kwargs.get("hf_repo_id")
            valid_syntax, syntax_err = validate_model_identifier_syntax(clean_alias, hf_repo_id)
            if not valid_syntax:
                msg = syntax_err or f"Invalid model identifier '{model_alias}'."
                self.last_switch_error = msg
                return {
                    "ok": False,
                    "http_status": 400,
                    "code": "invalid_model_identifier",
                    "error": {"code": "INVALID_MODEL_IDENTIFIER", "message": msg},
                    "requested_model": model_alias,
                    "diagnostic": msg,
                }
            eff_engine_pref = normalize_engine_preference(
                switch_kwargs.get("engine_preference")
                if switch_kwargs.get("engine_preference") is not None
                else switch_kwargs.get("engine"),
                gguf_repo_id=switch_kwargs.get("gguf_repo_id"),
                gguf_file=switch_kwargs.get("gguf_file"),
            )
            eff_enable_vision = _parse_optional_bool_flag(switch_kwargs.get("enable_vision"), field_name="enable_vision")
            eff_cache_root = switch_kwargs.get("cache_root") or os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models")
            hw = self.get_live_hardware_snapshot(cache_root=eff_cache_root)
            reclaimable_gib = _dir_size_gib(Path(eff_cache_root)) if Path(eff_cache_root).is_dir() else 0.0
            selection = select_colab_engine_and_artifact(
                model_alias,
                hardware=hw,
                engine_preference=eff_engine_pref,
                requested_precision=eff_prec,
                gguf_repo_id=switch_kwargs.get("gguf_repo_id"),
                gguf_file=switch_kwargs.get("gguf_file"),
                mmproj_file=switch_kwargs.get("mmproj_file"),
                enable_vision=bool(eff_enable_vision is True),
                existing_staged_gib=reclaimable_gib,
                catalog_payload=self._catalog_payload,
            )
            if not selection.get("ok"):
                diag = str(selection.get("diagnostic") or f"Model '{model_alias}' cannot fit on {hw['gpu_tier']}.")
                self.last_switch_error = diag
                code = str(selection.get("code") or "insufficient_vram")
                http_st = int(selection.get("http_status") or 507)
                return {
                    "ok": False,
                    "http_status": http_st,
                    "code": code,
                    "error": {"code": code.upper(), "message": diag},
                    "compatible": False,
                    "requested_model": model_alias,
                    "diagnostic": diag,
                }

            job_id = f"sw-{int(time.time() * 1000)}"
            target_alias = str(selection["model_alias"])
            target_engine = str(selection["engine"])
            self._switch_job_state = {
                "status": "running",
                "job_id": job_id,
                "target_model": target_alias,
                "engine": target_engine,
                "precision": str(selection.get("precision") or ""),
                "stage": "queued",
                "started_at": time.time(),
                "finished_at": None,
                "http_status": 202,
                "result": None,
            }
        finally:
            self._control_lock.release()

        def _bg_worker() -> None:
            try:
                res = self.switch_model(**switch_kwargs)
                if callable(sync_callback):
                    try:
                        sync_callback()
                    except Exception:
                        pass
                ok_flag = bool(res.get("ok"))
                self._switch_job_state.update({
                    "status": "succeeded" if ok_flag else "failed",
                    "stage": "succeeded" if ok_flag else "failed",
                    "finished_at": time.time(),
                    "http_status": int(res.get("http_status", 200 if ok_flag else 500)),
                    "result": res,
                })
            except Exception as bg_exc:
                err_res = {
                    "ok": False,
                    "http_status": 500,
                    "code": "switch_internal_error",
                    "error": {"code": "SWITCH_INTERNAL_ERROR", "message": str(bg_exc)},
                    "diagnostic": str(bg_exc),
                }
                self.last_switch_error = str(bg_exc)
                self._switch_job_state.update({
                    "status": "failed",
                    "stage": "failed",
                    "finished_at": time.time(),
                    "http_status": 500,
                    "result": err_res,
                })

        threading.Thread(target=_bg_worker, name=f"colab-switch-{job_id}", daemon=True).start()
        return {
            "ok": True,
            "accepted": True,
            "http_status": 202,
            "status": "running",
            "job_id": job_id,
            "target_model": target_alias,
            "engine": target_engine,
            "precision": str(selection.get("precision") or ""),
            "poll_url": "/v1/internal/switch-status",
        }

    def start_load_model_stack_async(
        self,
        stack_specs: Sequence[str | Dict[str, Any]],
        *,
        sync_callback: Optional[Callable[[], None]] = None,
        **load_kwargs: Any,
    ) -> Dict[str, Any]:
        """Tunnel-safe async multi-model stack loader: validates lock, cardinality, and VRAM fit synchronously (<20ms),
        then executes staging + eviction + multi-slot engine boot in a background worker and returns HTTP 202 Accepted.
        Shares `_switch_job_state` and `GET /v1/internal/switch-status` with `start_switch_model_async`.
        """
        if not self._control_lock.acquire(blocking=False):
            in_prog = self.switch_in_progress or (self._switch_job_state.get("target_model") or "active")
            msg = f"Model stack transition already in progress ('{in_prog}'). Poll GET /v1/internal/switch-status."
            return {
                "ok": False,
                "http_status": 409,
                "code": "switch_in_progress",
                "switching_to": in_prog,
                "error": {"code": "SWITCH_IN_PROGRESS", "message": msg},
                "diagnostic": msg,
            }

        try:
            if self._switch_job_state.get("status") == "running":
                in_prog = self.switch_in_progress or (self._switch_job_state.get("target_model") or "active")
                msg = f"Model stack transition already in progress ('{in_prog}'). Poll GET /v1/internal/switch-status."
                return {
                    "ok": False,
                    "http_status": 409,
                    "code": "switch_in_progress",
                    "switching_to": in_prog,
                    "error": {"code": "SWITCH_IN_PROGRESS", "message": msg},
                    "diagnostic": msg,
                }

            agent_counts = load_kwargs.get("agent_counts")
            items = list(stack_specs or [])
            if not items and agent_counts:
                items = [{"alias": k, "agent_count": int(v)} for k, v in agent_counts.items()]
            if not items:
                msg = "Invalid stack payload: at least 1 model is required."
                return {"ok": False, "http_status": 400, "code": "invalid_stack_cardinality", "diagnostic": msg}

            eff_cache_root = load_kwargs.get("cache_root") or os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models")
            hw = self.get_live_hardware_snapshot(cache_root=eff_cache_root)
            hardware_tier = load_kwargs.get("hardware_tier")
            if hardware_tier:
                hw = dict(hw)
                hw["gpu_tier"] = str(hardware_tier)

            active_specs: List[Dict[str, Any]] = []
            inactive_specs: List[Dict[str, Any]] = []
            for raw_it in items:
                if isinstance(raw_it, Mapping):
                    s_alias = str(raw_it.get("alias") or raw_it.get("model_alias") or raw_it.get("model") or "").strip()
                    s_agents = int(raw_it.get("agent_count", (agent_counts or {}).get(s_alias, 1)))
                    item_d = dict(raw_it)
                    item_d["alias"] = s_alias
                    item_d["agent_count"] = s_agents
                else:
                    s_alias = str(raw_it).strip()
                    s_agents = int((agent_counts or {}).get(s_alias, 1))
                    item_d = {"alias": s_alias, "agent_count": s_agents}
                if s_agents <= 0:
                    inactive_specs.append(item_d)
                else:
                    active_specs.append(item_d)

            if len(active_specs) > 3:
                msg = f"Invalid active stack cardinality {len(active_specs)} > 3."
                return {"ok": False, "http_status": 400, "code": "invalid_stack_cardinality", "diagnostic": msg}

            eff_vision = _parse_optional_bool_flag(load_kwargs.get("enable_vision"), field_name="enable_vision")
            engine_preference = load_kwargs.get("engine_preference")
            selections: List[Dict[str, Any]] = []
            sum_gpu_weights = 0.0
            for item_d in active_specs:
                raw_slot_vis = item_d.get("enable_vision") if "enable_vision" in item_d else item_d.get("vision")
                slot_vis = (
                    _parse_optional_bool_flag(raw_slot_vis, field_name="enable_vision")
                    if raw_slot_vis is not None
                    else eff_vision
                )
                sel = select_colab_engine_and_artifact(
                    item_d["alias"],
                    hardware=hw,
                    engine_preference=item_d.get("engine") or item_d.get("engine_preference") or engine_preference,
                    requested_precision=item_d.get("precision"),
                    gguf_repo_id=item_d.get("gguf_repo_id"),
                    gguf_file=item_d.get("gguf_file"),
                    mmproj_file=item_d.get("mmproj_file"),
                    enable_vision=bool(slot_vis is True),
                    existing_staged_gib=_dir_size_gib(Path(str(item_d["hf_repo_id"]))) if (item_d.get("hf_repo_id") and os.path.exists(str(item_d["hf_repo_id"]))) else 0.0,
                    catalog_payload=self._catalog_payload,
                )
                if not sel.get("ok"):
                    return {
                        "ok": False,
                        "http_status": int(sel.get("http_status") or 507),
                        "code": str(sel.get("code") or "insufficient_vram"),
                        "diagnostic": str(sel.get("diagnostic") or "Stack slot cannot fit on hardware."),
                    }
                if sel["engine"] == "vllm":
                    sum_gpu_weights += float(sel.get("gpu_weights_gib") or 0.0)
                selections.append(sel)

            if len(active_specs) > 1 and hw["vram_total_gib"] > 0.0 and sum_gpu_weights >= hw["vram_total_gib"]:
                diag = (
                    f"Aggregate declared weights ({sum_gpu_weights:.2f} GiB) >= physical VRAM ({hw['vram_total_gib']:.2f} GiB) "
                    f"on {hw['gpu_tier']}."
                )
                return {"ok": False, "http_status": 507, "code": "insufficient_vram", "diagnostic": diag}

            job_id = f"st-{int(time.time() * 1000)}"
            target_aliases = (
                [str(sel["model_alias"]) for sel in selections]
                if selections
                else [_split_alias_and_precision(str(m.get("alias") or ""))[0] for m in inactive_specs]
            )
            target_label = ",".join(a for a in target_aliases if a)
            target_engine = str(selections[0]["engine"]) if selections else "none"
            target_prec = str(selections[0].get("precision") or "") if selections else ""
            self._switch_job_state = {
                "status": "running",
                "job_id": job_id,
                "target_model": target_label,
                "target_models": list(target_aliases),
                "engine": target_engine,
                "precision": target_prec,
                "stage": "queued",
                "started_at": time.time(),
                "finished_at": None,
                "http_status": 202,
                "result": None,
            }
        finally:
            self._control_lock.release()

        def _bg_stack_worker() -> None:
            try:
                res = self.load_model_stack(stack_specs, **load_kwargs)
                if callable(sync_callback):
                    try:
                        sync_callback()
                    except Exception:
                        pass
                ok_flag = bool(res.get("ok"))
                self._switch_job_state.update({
                    "status": "succeeded" if ok_flag else "failed",
                    "stage": "succeeded" if ok_flag else "failed",
                    "finished_at": time.time(),
                    "http_status": int(res.get("http_status", 200 if ok_flag else 500)),
                    "result": res,
                })
            except Exception as bg_exc:
                err_res = {
                    "ok": False,
                    "http_status": 500,
                    "code": "load_stack_internal_error",
                    "error": {"code": "LOAD_STACK_INTERNAL_ERROR", "message": str(bg_exc)},
                    "diagnostic": str(bg_exc),
                }
                self.last_switch_error = str(bg_exc)
                self._switch_job_state.update({
                    "status": "failed",
                    "stage": "failed",
                    "finished_at": time.time(),
                    "http_status": 500,
                    "result": err_res,
                })

        threading.Thread(target=_bg_stack_worker, name=f"colab-stack-{job_id}", daemon=True).start()
        return {
            "ok": True,
            "accepted": True,
            "http_status": 202,
            "status": "running",
            "job_id": job_id,
            "target_model": target_label,
            "target_models": list(target_aliases),
            "engine": target_engine,
            "precision": target_prec,
            "poll_url": "/v1/internal/switch-status",
        }

    def _is_explicitly_inactive_model(self, requested_model: Optional[str]) -> bool:
        if not self.inactive_unloaded_models or not requested_model or not str(requested_model).strip():
            return False
        req_low = _split_alias_and_precision(str(requested_model))[0].lower()
        for inact_alias, meta in self.inactive_unloaded_models.items():
            if inact_alias.lower() == req_low:
                return True
            repo = str((meta or {}).get("hf_repo_id") or "")
            if repo and repo.lower() == req_low:
                return True
        return False

    def resolve_loaded_slot(self, requested_model: Optional[str] = None) -> LoadedModelSlot:
        self._reap_dead_slots()
        if self._is_explicitly_inactive_model(requested_model):
            raise KeyError(f"Model '{requested_model}' has 0 active agents assigned and is unloaded.")
        if not self.loaded_models:
            with self._metrics_lock:
                crash_note = self._last_error_excerpt
            if crash_note:
                raise RuntimeError(f"Backing inference engine crashed: {crash_note}")
            raise RuntimeError("No model is physically loaded in accelerator memory.")
        if requested_model is None or not str(requested_model).strip():
            if self.active_model_alias and self.active_model_alias in self.loaded_models:
                return self.loaded_models[self.active_model_alias]
            return next(iter(self.loaded_models.values()))
        req_clean, _ = _split_alias_and_precision(str(requested_model))
        if req_clean in self.loaded_models:
            return self.loaded_models[req_clean]
        req_low = req_clean.lower()
        for s_alias, slot in self.loaded_models.items():
            if s_alias.lower() == req_low or slot.hf_repo_id.lower() == req_low:
                return slot
        if len(self.loaded_models) == 1 and not self.inactive_unloaded_models:
            return next(iter(self.loaded_models.values()))
        raise KeyError(
            f"Requested model '{requested_model}' is not resident in active stack {list(self.loaded_models.keys())}."
        )

    def _spawn_for_selection(
        self,
        *,
        selection: Mapping[str, Any],
        checkpoint_target: str,
        port: int,
        role: str = "primary",
        agent_count: int = 1,
        slot_vram_fraction: Optional[float] = None,
        active_slot_count: int = 1,
        max_model_len: Optional[int] = None,
        enable_vision: Optional[bool] = None,
        hw: Mapping[str, Any],
    ) -> EngineProcessSlot:
        target_engine = str(selection.get("engine") or "vllm")
        alias = str(selection["model_alias"])
        hf_repo = str(selection["hf_repo_id"])
        prec = str(selection.get("precision") or "AUTO")
        weights_gb = float(selection.get("gpu_weights_gib") or 0.0)
        placement = str(selection.get("memory_placement") or "gpu_resident")

        if target_engine == "llama.cpp":
            spawner = self._llama_spawner
            sp_kwargs: Dict[str, Any] = {
                "model_alias": alias,
                "hf_repo_id": hf_repo,
                "checkpoint_target": checkpoint_target,
                "port": int(port),
                "host": "127.0.0.1",
                "precision": prec,
                "weights_gb": weights_gb,
                "role": role,
                "agent_count": max(1, int(agent_count or 1)),
                "parallel_slots": max(1, int(agent_count or 1)),
                "max_model_len": int(max_model_len) if (max_model_len is not None and int(max_model_len) > 0) else None,
                "enable_vision": enable_vision,
                "mmproj_path": selection.get("mmproj_path") or selection.get("mmproj_filename"),
                "preferred_gguf_file": selection.get("gguf_file"),
                "gguf_pattern": selection.get("gguf_pattern"),
                "memory_placement": placement,
                "catalog_payload": self._catalog_payload,
                "cancel_event": self._shutdown_event,
            }
            return self._invoke_spawner_filtered(spawner, sp_kwargs)

        spawner = self._vllm_spawner
        sp_kwargs = {
            "model_alias": alias,
            "hf_repo_id": hf_repo,
            "checkpoint_target": checkpoint_target,
            "port": int(port),
            "host": "127.0.0.1",
            "precision": prec,
            "weights_gb": weights_gb,
            "role": role,
            "agent_count": agent_count,
            "gpu_tier": str(hw.get("gpu_tier") or self.gpu_tier),
            "compute_capability": hw.get("compute_capability_tuple") or self.compute_capability,
            "free_vram_gb": float(hw.get("vram_free_gib") or self._probe_free_vram_gb()),
            "total_vram_gb": float(hw.get("vram_total_gib") or self.total_vram_gb),
            "host_ram_gb": hw.get("host_ram_total_gib"),
            "host_available_ram_gb": hw.get("host_ram_available_gib"),
            "slot_vram_fraction": slot_vram_fraction,
            "max_model_len": int(max_model_len) if (max_model_len is not None and int(max_model_len) > 0) else None,
            "active_slot_count": active_slot_count,
            "enable_vision": enable_vision,
            "online_quantization": selection.get("online_quantization"),
            "online_quantization_config": selection.get("online_quantization_config"),
            "use_ple_disk_offload": bool(selection.get("use_ple_disk_offload", False)),
            "catalog_payload": self._catalog_payload,
            "cancel_event": self._shutdown_event,
        }
        return self._invoke_spawner_filtered(spawner, sp_kwargs)

    @staticmethod
    def _invoke_spawner_filtered(spawner: Callable[..., EngineProcessSlot], kwargs: Dict[str, Any]) -> EngineProcessSlot:
        try:
            sig = inspect.signature(spawner)
            if not any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
                kwargs = {k: v for k, v in kwargs.items() if k in sig.parameters}
        except Exception:
            pass
        return spawner(**kwargs)

    def switch_model(
        self,
        model_alias: str,
        hf_repo_id: Optional[str] = None,
        precision: Optional[str] = None,
        max_model_len: Optional[int] = None,
        new_model: Optional[Any] = None,
        new_tokenizer: Optional[Any] = None,
        source: Optional[str] = None,
        storage_uri: Optional[str] = None,
        gcs_bucket: Optional[str] = None,
        gcs_prefix: Optional[str] = None,
        fallback_hf_repo_id: Optional[str] = None,
        cache_root: Optional[str] = None,
        enable_vision: Optional[bool] = None,
        engine_preference: Optional[str] = None,
        engine: Optional[str] = None,
        gguf_repo_id: Optional[str] = None,
        gguf_file: Optional[str] = None,
        mmproj_file: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Cross-engine hot-swap supporting all 4 transitions (`vLLM <-> vLLM`, `vLLM -> llama.cpp`, `llama.cpp -> vLLM`, `llama.cpp -> llama.cpp`)."""
        if not self._control_lock.acquire(blocking=False):
            in_prog = self.switch_in_progress or "active"
            msg = f"Model switch already in progress ('{in_prog}'). Retry once /health returns 200."
            return {
                "ok": False,
                "http_status": 409,
                "code": "switch_in_progress",
                "switching_to": in_prog,
                "error": {"code": "SWITCH_IN_PROGRESS", "message": msg},
                "requested_model": model_alias,
                "diagnostic": msg,
            }
        try:
            clean_alias, inline_prec = _split_alias_and_precision(model_alias)
            eff_prec = precision or inline_prec
            valid_syntax, syntax_err = validate_model_identifier_syntax(clean_alias, hf_repo_id)
            if not valid_syntax:
                msg = syntax_err or f"Invalid model identifier '{model_alias}'."
                self.last_switch_error = msg
                return {
                    "ok": False,
                    "http_status": 400,
                    "code": "invalid_model_identifier",
                    "error": {"code": "INVALID_MODEL_IDENTIFIER", "message": msg},
                    "requested_model": model_alias,
                    "diagnostic": msg,
                }

            eff_engine_pref = normalize_engine_preference(
                engine_preference if engine_preference is not None else engine,
                gguf_repo_id=gguf_repo_id,
                gguf_file=gguf_file,
            )
            eff_enable_vision = _parse_optional_bool_flag(enable_vision, field_name="enable_vision")
            eff_cache_root = cache_root or os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models")
            hw = self.get_live_hardware_snapshot(cache_root=eff_cache_root)

            # Include reclaimable cache directories under eff_cache_root so LRU eviction headroom is accounted for accurately
            existing_staged_gib = 0.0
            if hf_repo_id and os.path.exists(str(hf_repo_id)):
                existing_staged_gib = _dir_size_gib(Path(str(hf_repo_id)))
            elif os.path.exists(str(clean_alias)):
                existing_staged_gib = _dir_size_gib(Path(str(clean_alias)))
            elif Path(eff_cache_root).is_dir():
                existing_staged_gib = _dir_size_gib(Path(eff_cache_root))

            selection = select_colab_engine_and_artifact(
                model_alias,
                hardware=hw,
                engine_preference=eff_engine_pref,
                requested_precision=eff_prec,
                gguf_repo_id=gguf_repo_id,
                gguf_file=gguf_file,
                mmproj_file=mmproj_file,
                enable_vision=bool(eff_enable_vision is True),
                existing_staged_gib=existing_staged_gib,
                catalog_payload=self._catalog_payload,
            )
            if not selection.get("ok"):
                diag = str(selection.get("diagnostic") or f"Model '{model_alias}' cannot fit on {hw['gpu_tier']}.")
                self.last_switch_error = diag
                code = str(selection.get("code") or "insufficient_vram")
                http_st = int(selection.get("http_status") or 507)
                return {
                    "ok": False,
                    "http_status": http_st,
                    "code": code,
                    "error": {"code": code.upper(), "message": diag},
                    "compatible": False,
                    "requested_model": model_alias,
                    "diagnostic": diag,
                }

            target_engine = str(selection["engine"])
            target_alias = str(selection["model_alias"])
            target_repo = str(hf_repo_id or selection["hf_repo_id"])
            target_prec = str(selection["precision"])

            # Check exact already-loaded match
            cur_slot = self.loaded_models.get(target_alias)
            if (
                new_model is None
                and cur_slot is not None
                and cur_slot.is_resident
                and len(self.loaded_models) == 1
                and cur_slot.engine == target_engine
                and (eff_enable_vision is None or bool(cur_slot.vision) == bool(eff_enable_vision))
                and (not eff_prec or normalize_precision_code(cur_slot.precision) == normalize_precision_code(target_prec))
                and (not hf_repo_id or hf_repo_id == cur_slot.hf_repo_id)
                and (max_model_len is None or int(max_model_len) == int(cur_slot.active_context_length))
            ):
                return {
                    "ok": True,
                    "http_status": 200,
                    "already_loaded": True,
                    "previous_model": self.active_model_alias,
                    "model": self.active_model_alias,
                    "active_model": self.active_model_alias,
                    "served_model_id": self.active_hf_repo_id or target_alias,
                    "hf_repo_id": self.active_hf_repo_id or target_alias,
                    "engine": cur_slot.engine,
                    "checkpoint_id": cur_slot.checkpoint_id,
                    "memory_placement": cur_slot.memory_placement,
                    "active_context_length": int(cur_slot.active_context_length) if int(cur_slot.active_context_length or 0) > 0 else None,
                    "max_model_len": int(cur_slot.active_context_length) if int(cur_slot.active_context_length or 0) > 0 else None,
                    "vision": bool(cur_slot.vision),
                    "input_modalities": ["text", "image"] if cur_slot.vision else ["text"],
                    "total_vram_gb": self.total_vram_gb,
                }

            is_subprocess_engine = target_engine in ("vllm", "llama.cpp") and new_model is None and self._use_vllm_subprocess
            staged_dir: Optional[str] = None
            is_custom_spawner = (
                (target_engine == "vllm" and self._vllm_spawner is not _default_spawn_vllm_process_slot)
                or (target_engine == "llama.cpp" and self._llama_spawner is not _default_spawn_llama_server_process_slot)
            )
            needs_staging = (
                new_model is None
                and not is_custom_spawner
                and (is_subprocess_engine or self._model_loader is default_physical_model_loader)
            )

            if needs_staging:
                self._set_switch_job_stage("staging")
                is_already_local = bool(
                    (hf_repo_id and os.path.exists(str(hf_repo_id)))
                    or os.path.exists(str(clean_alias))
                )
                if not is_already_local:
                    req_gb = _estimate_required_disk_gb_for_model(
                        target_alias,
                        precision=target_prec,
                        engine=target_engine,
                        gguf_artifact=selection.get("artifact") if target_engine == "llama.cpp" else None,
                        catalog_payload=self._catalog_payload,
                    )
                    active_protected = [sl.checkpoint_id for sl in self.loaded_models.values() if sl.checkpoint_id]
                    prune_res = _prune_model_cache_lru(
                        eff_cache_root,
                        required_free_gb=req_gb,
                        protected_dirs=active_protected,
                    )
                    if not prune_res["ok"] and active_protected:
                        # Evict active slot + cache before staging when tight disk cannot hold both
                        reclaim_res = self._evict_loaded_model(verify_vram_reclaimed=True)
                        if not reclaim_res.get("vram_reclaimed", True):
                            msg = (
                                f"GPU VRAM failed to reclaim after evicting prior slot "
                                f"(free={reclaim_res.get('free_vram_gb')} GiB < expected={reclaim_res.get('expected_free_vram_gb')} GiB)."
                            )
                            self.last_switch_error = msg
                            return {
                                "ok": False,
                                "http_status": 507,
                                "code": "gpu_vram_reclamation_failed",
                                "error": {"code": "GPU_VRAM_RECLAMATION_FAILED", "message": msg},
                                "diagnostic": msg,
                            }
                        prune_res = _prune_model_cache_lru(eff_cache_root, required_free_gb=req_gb, protected_dirs=[])
                    if not prune_res["ok"]:
                        msg = (
                            f"Insufficient disk space in '{eff_cache_root}' "
                            f"({prune_res['free_gb']} GiB free < {req_gb} GiB required including 15 GiB safety margin)."
                        )
                        self.last_switch_error = msg
                        return {
                            "ok": False,
                            "http_status": 507,
                            "code": "insufficient_disk",
                            "error": {"code": "INSUFFICIENT_DISK", "message": msg},
                            "requested_model": model_alias,
                            "diagnostic": msg,
                        }
                try:
                    r_spec = resolve_serving_checkpoint_source(
                        model_alias=target_alias,
                        hf_repo_id=target_repo,
                        total_vram_gb=self.total_vram_gb,
                        precision=target_prec,
                        source=source,
                        storage_uri=storage_uri,
                        gcs_bucket=gcs_bucket,
                        gcs_prefix=gcs_prefix,
                        fallback_hf_repo_id=fallback_hf_repo_id,
                        cache_root=eff_cache_root,
                        engine=target_engine,
                        gguf_repo_id=selection.get("gguf_repo_id"),
                        gguf_file=selection.get("gguf_file"),
                        gguf_pattern=selection.get("gguf_pattern"),
                        mmproj_file=selection.get("mmproj_filename"),
                        enable_vision=bool(eff_enable_vision is True),
                        catalog_payload=self._catalog_payload,
                    )
                    staged_dir = stage_checkpoint_to_disk(r_spec, total_vram_gb=self.total_vram_gb)
                except ValueError as verr:
                    msg = str(verr)
                    self.last_switch_error = msg
                    return {
                        "ok": False,
                        "http_status": 400,
                        "code": "invalid_model_identifier",
                        "error": {"code": "INVALID_MODEL_IDENTIFIER", "message": msg},
                        "diagnostic": msg,
                    }
                except Exception as serr:
                    msg = f"Checkpoint staging failed prior to GPU eviction: {serr}"
                    self.last_switch_error = msg
                    return {
                        "ok": False,
                        "http_status": 500,
                        "code": "checkpoint_stage_failed",
                        "error": {"code": "CHECKPOINT_STAGE_FAILED", "message": msg},
                        "diagnostic": msg,
                    }

            if self._shutdown_requested:
                msg = "Model switch aborted because owner shutdown was requested."
                return {
                    "ok": False,
                    "http_status": 503,
                    "code": "shutdown_in_progress",
                    "error": {"code": "SHUTDOWN_IN_PROGRESS", "message": msg},
                    "diagnostic": msg,
                }

            previous_model = self.active_model_alias
            self.switch_in_progress = target_alias
            try:
                if self.loaded_models:
                    self._set_switch_job_stage("evicting_prior")
                    reclaim_res = self._evict_loaded_model(verify_vram_reclaimed=True)
                    if not reclaim_res.get("vram_reclaimed", True):
                        msg = (
                            f"GPU VRAM failed to reclaim within timeout after terminating prior engine "
                            f"(free={reclaim_res.get('free_vram_gb')} GiB < expected={reclaim_res.get('expected_free_vram_gb')} GiB)."
                        )
                        self.last_switch_error = msg
                        return {
                            "ok": False,
                            "http_status": 507,
                            "code": "gpu_vram_reclamation_failed",
                            "error": {"code": "GPU_VRAM_RECLAMATION_FAILED", "message": msg},
                            "diagnostic": msg,
                        }

                if is_subprocess_engine:
                    self._set_switch_job_stage(f"booting_{target_engine}")
                    hw_fresh = self.get_live_hardware_snapshot(cache_root=eff_cache_root)
                    e_slot = self._spawn_for_selection(
                        selection={**selection, "hf_repo_id": target_repo},
                        checkpoint_target=staged_dir or target_repo,
                        port=int(self._base_vllm_port),
                        role="primary",
                        agent_count=1,
                        slot_vram_fraction=None,
                        active_slot_count=1,
                        max_model_len=max_model_len,
                        enable_vision=eff_enable_vision,
                        hw=hw_fresh,
                    )
                    self._bind_engine_process_slot(e_slot)
                    if bool(getattr(e_slot, "vision", False)) and not is_custom_spawner and e_slot.port:
                        self._set_switch_job_stage("verifying_vision_probe")
                        _verify_slot_multimodal_readiness(
                            e_slot.host,
                            int(e_slot.port),
                            e_slot.alias,
                            engine=e_slot.engine,
                            process=e_slot.process,
                            log_path=e_slot.log_path,
                        )
                else:
                    if new_model is not None:
                        loaded_m, loaded_t, resolved_r = new_model, new_tokenizer, target_repo
                    else:
                        loaded_m, loaded_t, resolved_r = self._model_loader(
                            model_alias=target_alias,
                            hf_repo_id=target_repo,
                            total_vram_gb=self.total_vram_gb,
                            precision=target_prec,
                            checkpoint_dir=staged_dir,
                            gpu_tier=self.gpu_tier,
                            cache_root=eff_cache_root,
                        )
                    inproc_ctx = int(max_model_len) if (max_model_len is not None and int(max_model_len) > 0) else int(self.config.get("max_model_len") or 0)
                    slot = LoadedModelSlot(
                        alias=target_alias,
                        hf_repo_id=str(resolved_r or target_repo),
                        checkpoint_id=staged_dir or str(resolved_r or target_repo),
                        engine=target_engine,
                        memory_placement=str(selection.get("memory_placement") or "gpu_resident"),
                        precision=target_prec,
                        model=loaded_m,
                        tokenizer=loaded_t,
                        modality="image" if target_engine == "diffusion" else "text",
                        max_model_len=inproc_ctx,
                        active_context_length=inproc_ctx,
                    )
                    self.loaded_models = {target_alias: slot}
                    self.configured_models = [target_alias]
                    self.model_agent_counts = {target_alias: 1}
                    self.active_model_alias = target_alias
                    self.active_hf_repo_id = slot.hf_repo_id
                    self._loaded_checkpoint_id = slot.checkpoint_id
                    self.model = loaded_m
                    self.tokenizer = loaded_t
                self.last_switch_error = None
            except Exception as exc:
                self._evict_loaded_model(verify_vram_reclaimed=False)
                exc_text = str(exc)
                exc_low = exc_text.lower()
                is_oom = bool(
                    getattr(exc, "is_oom", False)
                    or "out of memory" in exc_low
                    or "no available memory for the cache blocks" in exc_low
                )
                if is_oom:
                    status, err_code = 507, "cuda_oom"
                elif isinstance(exc, ValueError) or getattr(exc, "error_code", None) == "invalid_model_identifier":
                    status, err_code = 400, "invalid_model_identifier"
                else:
                    status = int(getattr(exc, "http_status", 500))
                    err_code = str(getattr(exc, "error_code", "checkpoint_load_failed"))
                self.last_switch_error = exc_text
                return {
                    "ok": False,
                    "http_status": status,
                    "code": err_code,
                    "error": {"code": err_code.upper(), "message": exc_text},
                    "requested_model": model_alias,
                    "diagnostic": exc_text,
                }
            finally:
                self.switch_in_progress = None

            active_slot = self.loaded_models.get(self.active_model_alias) if self.active_model_alias else None
            active_vis = bool(getattr(active_slot, "vision", False)) if active_slot is not None else False
            raw_active_ctx = (
                int(getattr(active_slot, "active_context_length", 0) or getattr(active_slot, "max_model_len", 0) or 0)
                if active_slot is not None
                else int(self.config.get("max_model_len") or 0)
            )
            active_ctx: Optional[int] = raw_active_ctx if raw_active_ctx > 0 else None
            return {
                "ok": True,
                "http_status": 200,
                "already_loaded": False,
                "previous_model": previous_model,
                "model": self.active_model_alias,
                "active_model": self.active_model_alias,
                "served_model_id": self.active_hf_repo_id,
                "hf_repo_id": self.active_hf_repo_id,
                "engine": active_slot.engine if active_slot else target_engine,
                "checkpoint_id": active_slot.checkpoint_id if active_slot else self._loaded_checkpoint_id,
                "memory_placement": active_slot.memory_placement if active_slot else str(selection.get("memory_placement") or "gpu_resident"),
                "active_context_length": active_ctx,
                "max_model_len": active_ctx,
                "vision": active_vis,
                "input_modalities": ["text", "image"] if active_vis else ["text"],
                "total_vram_gb": self.total_vram_gb,
            }
        finally:
            self._control_lock.release()

    def load_model_stack(
        self,
        stack_specs: Sequence[str | Dict[str, Any]],
        *,
        hardware_tier: Optional[str] = None,
        stack_preset: Optional[str] = None,
        cache_root: Optional[str] = None,
        agent_counts: Optional[Mapping[str, int]] = None,
        enable_vision: Optional[bool] = None,
        engine_preference: Optional[str] = None,
        max_model_len: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Co-resident stack loader (`1 <= x <= 3` active slots) using strictly declarative artifact sizes (zero per-slot KV-floor math)."""
        if not self._control_lock.acquire(blocking=False):
            in_prog = self.switch_in_progress or "active"
            msg = f"Model stack transition already in progress ('{in_prog}'). Retry once /health returns 200."
            return {
                "ok": False,
                "http_status": 409,
                "code": "switch_in_progress",
                "switching_to": in_prog,
                "error": {"code": "SWITCH_IN_PROGRESS", "message": msg},
                "diagnostic": msg,
            }
        try:
            items = list(stack_specs or [])
            if not items and agent_counts:
                items = [{"alias": k, "agent_count": int(v)} for k, v in agent_counts.items()]
            if not items:
                msg = "Invalid stack payload: at least 1 model is required."
                return {"ok": False, "http_status": 400, "code": "invalid_stack_cardinality", "diagnostic": msg}

            eff_cache_root = cache_root or os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models")
            hw = self.get_live_hardware_snapshot(cache_root=eff_cache_root)
            if hardware_tier:
                hw = dict(hw)
                hw["gpu_tier"] = str(hardware_tier)

            active_specs: List[Dict[str, Any]] = []
            inactive_specs: List[Dict[str, Any]] = []
            resolved_counts: Dict[str, int] = {}
            for raw_it in items:
                if isinstance(raw_it, Mapping):
                    s_alias = str(raw_it.get("alias") or raw_it.get("model_alias") or raw_it.get("model") or "").strip()
                    s_agents = int(raw_it.get("agent_count", (agent_counts or {}).get(s_alias, 1)))
                    item_d = dict(raw_it)
                    item_d["alias"] = s_alias
                    item_d["agent_count"] = s_agents
                else:
                    s_alias = str(raw_it).strip()
                    s_agents = int((agent_counts or {}).get(s_alias, 1))
                    item_d = {"alias": s_alias, "agent_count": s_agents}
                clean_a, _ = _split_alias_and_precision(item_d["alias"])
                resolved_counts[clean_a] = s_agents
                if s_agents <= 0:
                    inactive_specs.append(item_d)
                else:
                    active_specs.append(item_d)

            if len(active_specs) > 3:
                msg = f"Invalid active stack cardinality {len(active_specs)} > 3."
                return {"ok": False, "http_status": 400, "code": "invalid_stack_cardinality", "diagnostic": msg}

            if not active_specs:
                prev_evicted = list(self.loaded_models.keys())
                self._evict_loaded_model(verify_vram_reclaimed=False)
                self.inactive_unloaded_models = {_split_alias_and_precision(m["alias"])[0]: dict(m) for m in inactive_specs}
                self.model_agent_counts = dict(resolved_counts)
                self.configured_models = list(resolved_counts.keys())
                self.stack_preset = stack_preset or "inactive"
                return {
                    "ok": True,
                    "http_status": 200,
                    "stack_preset": self.stack_preset,
                    "model_count": 0,
                    "configured_models": list(self.configured_models),
                    "active_model": None,
                    "resident_models": [],
                    "inactive_unloaded_models": list(self.inactive_unloaded_models.keys()),
                    "evicted_models": prev_evicted,
                }

            eff_vision = _parse_optional_bool_flag(enable_vision, field_name="enable_vision")
            selections: List[Tuple[Dict[str, Any], Dict[str, Any], Optional[bool]]] = []
            sum_gpu_weights = 0.0
            for item_d in active_specs:
                raw_slot_vis = item_d.get("enable_vision") if "enable_vision" in item_d else item_d.get("vision")
                slot_vis = (
                    _parse_optional_bool_flag(raw_slot_vis, field_name="enable_vision")
                    if raw_slot_vis is not None
                    else eff_vision
                )
                sel = select_colab_engine_and_artifact(
                    item_d["alias"],
                    hardware=hw,
                    engine_preference=item_d.get("engine") or item_d.get("engine_preference") or engine_preference,
                    requested_precision=item_d.get("precision"),
                    gguf_repo_id=item_d.get("gguf_repo_id"),
                    gguf_file=item_d.get("gguf_file"),
                    mmproj_file=item_d.get("mmproj_file"),
                    enable_vision=bool(slot_vis is True),
                    existing_staged_gib=_dir_size_gib(Path(str(item_d["hf_repo_id"]))) if (item_d.get("hf_repo_id") and os.path.exists(str(item_d["hf_repo_id"]))) else 0.0,
                    catalog_payload=self._catalog_payload,
                )
                if not sel.get("ok"):
                    return {
                        "ok": False,
                        "http_status": int(sel.get("http_status") or 507),
                        "code": str(sel.get("code") or "insufficient_vram"),
                        "diagnostic": str(sel.get("diagnostic") or "Stack slot cannot fit on hardware."),
                    }
                if sel["engine"] == "vllm":
                    sum_gpu_weights += float(sel.get("gpu_weights_gib") or 0.0)
                selections.append((item_d, sel, slot_vis))

            if len(active_specs) > 1 and hw["vram_total_gib"] > 0.0 and sum_gpu_weights >= hw["vram_total_gib"]:
                diag = (
                    f"Aggregate declared weights ({sum_gpu_weights:.2f} GiB) >= physical VRAM ({hw['vram_total_gib']:.2f} GiB) "
                    f"on {hw['gpu_tier']}."
                )
                return {"ok": False, "http_status": 507, "code": "insufficient_vram", "diagnostic": diag}

            # Stage before evicting active slots
            self._set_switch_job_stage("staging")
            staged_dirs: Dict[str, Optional[str]] = {}
            for item_d, sel, slot_vis in selections:
                s_alias = str(sel["model_alias"])
                s_repo = str(item_d.get("hf_repo_id") or sel["hf_repo_id"])
                s_engine = str(sel["engine"])
                is_already_local = bool(os.path.exists(s_repo))
                is_custom_sp = (
                    (s_engine == "vllm" and self._vllm_spawner is not _default_spawn_vllm_process_slot)
                    or (s_engine == "llama.cpp" and self._llama_spawner is not _default_spawn_llama_server_process_slot)
                )
                if is_already_local:
                    staged_dirs[s_alias] = s_repo
                elif not is_custom_sp:
                    req_disk = _estimate_required_disk_gb_for_model(
                        s_alias,
                        precision=sel["precision"],
                        engine=s_engine,
                        gguf_artifact=sel.get("artifact") if s_engine == "llama.cpp" else None,
                        catalog_payload=self._catalog_payload,
                    )
                    protected = [sl.checkpoint_id for sl in self.loaded_models.values() if sl.checkpoint_id]
                    prune_r = _prune_model_cache_lru(eff_cache_root, required_free_gb=req_disk, protected_dirs=protected)
                    if not prune_r["ok"]:
                        msg = f"Insufficient disk space in '{eff_cache_root}' ({prune_r['free_gb']} GiB < {req_disk} GiB required)."
                        return {"ok": False, "http_status": 507, "code": "insufficient_disk", "diagnostic": msg}
                    r_spec = resolve_serving_checkpoint_source(
                        model_alias=s_alias,
                        hf_repo_id=s_repo,
                        total_vram_gb=self.total_vram_gb,
                        precision=sel["precision"],
                        cache_root=eff_cache_root,
                        engine=s_engine,
                        gguf_repo_id=sel.get("gguf_repo_id"),
                        gguf_file=sel.get("gguf_file"),
                        gguf_pattern=sel.get("gguf_pattern"),
                        mmproj_file=item_d.get("mmproj_file") or sel.get("mmproj_filename"),
                        enable_vision=bool(slot_vis is True),
                        catalog_payload=self._catalog_payload,
                    )
                    staged_dirs[s_alias] = stage_checkpoint_to_disk(r_spec, total_vram_gb=self.total_vram_gb)
                else:
                    staged_dirs[s_alias] = None

            if self._shutdown_requested:
                msg = "Model stack load aborted because owner shutdown was requested."
                return {
                    "ok": False,
                    "http_status": 503,
                    "code": "shutdown_in_progress",
                    "error": {"code": "SHUTDOWN_IN_PROGRESS", "message": msg},
                    "diagnostic": msg,
                }

            if self.loaded_models:
                self._set_switch_job_stage("evicting_prior")
                reclaim_res = self._evict_loaded_model(verify_vram_reclaimed=True)
                if not reclaim_res.get("vram_reclaimed", True):
                    msg = f"GPU VRAM failed to reclaim before stack load (free={reclaim_res.get('free_vram_gb')} GiB)."
                    return {"ok": False, "http_status": 507, "code": "gpu_vram_reclamation_failed", "diagnostic": msg}

            self.switch_in_progress = ",".join(str(sel["model_alias"]) for _, sel, _ in selections)
            new_slots: Dict[str, LoadedModelSlot] = {}
            n_active = len(selections)
            slot_util = None if n_active == 1 else round(max(0.20, 0.90 / float(n_active)), 4)
            try:
                hw_fresh = self.get_live_hardware_snapshot(cache_root=eff_cache_root)
                for idx, (item_d, sel, slot_vis) in enumerate(selections):
                    self._set_switch_job_stage(f"booting_{sel['engine']}")
                    s_alias = str(sel["model_alias"])
                    s_repo = str(item_d.get("hf_repo_id") or sel["hf_repo_id"])
                    s_role = str(item_d.get("role") or ("primary" if idx == 0 else f"slot_{idx + 1}"))
                    s_agents = max(1, int(item_d.get("agent_count", 1)))
                    sel_for_spawn = {**sel, "hf_repo_id": s_repo}
                    if item_d.get("mmproj_file"):
                        sel_for_spawn["mmproj_filename"] = item_d.get("mmproj_file")
                    e_slot = self._spawn_for_selection(
                        selection=sel_for_spawn,
                        checkpoint_target=staged_dirs.get(s_alias) or s_repo,
                        port=int(self._base_vllm_port) + idx,
                        role=s_role,
                        agent_count=s_agents,
                        slot_vram_fraction=slot_util,
                        active_slot_count=n_active,
                        max_model_len=item_d.get("max_model_len") or max_model_len,
                        enable_vision=slot_vis,
                        hw=hw_fresh,
                    )
                    ctx_len = int(e_slot.active_context_length or e_slot.max_model_len or 0)
                    new_slots[s_alias] = LoadedModelSlot(
                        alias=s_alias,
                        hf_repo_id=s_repo,
                        checkpoint_id=e_slot.checkpoint_id or e_slot.checkpoint_target,
                        engine=e_slot.engine,
                        memory_placement=e_slot.memory_placement,
                        precision=e_slot.precision,
                        weights_gb=e_slot.weights_gb,
                        role=s_role,
                        agent_count=s_agents,
                        expected_concurrency=s_agents,
                        upstream_host=e_slot.host,
                        upstream_port=e_slot.port,
                        vllm_slot=e_slot,
                        max_model_len=ctx_len,
                        active_context_length=ctx_len,
                        modality="text",
                    )

                self.loaded_models = new_slots
                self.inactive_unloaded_models = {_split_alias_and_precision(m["alias"])[0]: dict(m) for m in inactive_specs}
                self.model_agent_counts = dict(resolved_counts)
                self.configured_models = list(resolved_counts.keys())
                primary = next(iter(self.loaded_models.values()))
                self.active_model_alias = primary.alias
                self.active_hf_repo_id = primary.hf_repo_id
                self._loaded_checkpoint_id = primary.checkpoint_id
                self.config["max_model_len"] = int(primary.active_context_length) if int(primary.active_context_length or 0) > 0 else None
                self.stack_preset = stack_preset or ("solo" if len(self.loaded_models) == 1 else "custom")
                self.last_switch_error = None
                with self._metrics_lock:
                    self._crashed_slots.clear()
                    self._last_error_excerpt = None
                    self._last_activity_epoch = time.time()
            except Exception as exc:
                for pslot in new_slots.values():
                    if pslot.vllm_slot is not None:
                        _terminate_slot_process_group(pslot.vllm_slot, timeout_sec=5.0, poll_vram=False)
                self._evict_loaded_model(verify_vram_reclaimed=False)
                self.last_switch_error = str(exc)
                is_oom = bool(getattr(exc, "is_oom", False) or "out of memory" in str(exc).lower())
                return {
                    "ok": False,
                    "http_status": 507 if is_oom else int(getattr(exc, "http_status", 500)),
                    "code": "cuda_oom" if is_oom else "stack_load_failed",
                    "diagnostic": str(exc),
                }
            finally:
                self.switch_in_progress = None

            return {
                "ok": True,
                "http_status": 200,
                "stack_preset": self.stack_preset,
                "model_count": len(self.loaded_models),
                "configured_models": list(self.configured_models),
                "active_model": self.active_model_alias,
                "resident_models": list(self.loaded_models.keys()),
                "loaded_models": [
                    {
                        "alias": sl.alias,
                        "hf_repo_id": sl.hf_repo_id,
                        "engine": sl.engine,
                        "checkpoint_id": sl.checkpoint_id,
                        "memory_placement": sl.memory_placement,
                        "active_context_length": int(sl.active_context_length) if int(sl.active_context_length or 0) > 0 else None,
                        "precision": sl.precision,
                        "weights_gb": sl.weights_gb,
                        "agent_count": sl.agent_count,
                        "role": sl.role,
                        "vision": bool(sl.vision),
                        "upstream_port": sl.upstream_port,
                    }
                    for sl in self.loaded_models.values()
                ],
                "inactive_unloaded_models": list(self.inactive_unloaded_models.keys()),
                "agent_counts": dict(self.model_agent_counts),
            }
        finally:
            self._control_lock.release()

    def handle_chat_completion(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        slot = self.resolve_loaded_slot(payload.get("model"))
        if _payload_contains_images(payload) and not bool(getattr(slot, "vision", False)):
            raise _UpstreamHTTPStatusError(
                400,
                {
                    "error": {
                        "code": "vision_disabled",
                        "type": "invalid_request_error",
                        "message": (
                            f"Model slot '{slot.alias}' is running in text-only mode (vision=false). "
                            f"Enable Vision (/vision on or --vision) before sending image attachments."
                        ),
                    }
                },
            )
        if slot.upstream_port is not None:
            with self._track_inflight_request():
                status_code, resp = _proxy_chat_completion_to_vllm_slot(
                    slot.upstream_host,
                    int(slot.upstream_port),
                    slot.alias,
                    payload,
                    engine=slot.engine,
                    process=getattr(slot.vllm_slot, "process", None),
                )
            if status_code >= 400:
                raise _UpstreamHTTPStatusError(status_code, resp)
            self._record_request_served(1)
            return resp
        raise RuntimeError(
            f"Slot '{slot.alias}' (engine={slot.engine!r}) has no active subprocess upstream port for chat completions."
        )

    def stream_chat_completion(
        self,
        payload: Dict[str, Any],
        request_id: str,
        created_ts: int,
        token_queue: queue.Queue,
        abort_event: threading.Event,
    ) -> None:
        if abort_event.is_set():
            return
        slot = self.resolve_loaded_slot(payload.get("model"))
        if slot.upstream_port is not None:
            self._record_request_served(1)
            with self._track_inflight_request():
                _proxy_stream_to_token_queue(
                    slot.upstream_host,
                    int(slot.upstream_port),
                    slot.alias,
                    payload,
                    token_queue,
                    abort_event,
                    engine=slot.engine,
                )
            return
        raise RuntimeError(
            f"Slot '{slot.alias}' (engine={slot.engine!r}) has no active subprocess upstream port for streaming."
        )


# Neutral multi-family alias
BatchedModelServingEngine = BatchedQwen35ServingEngine


# ---------------------------------------------------------------------------
# Active Colab Runtime Unassignment Helper (FS-015 §3.4.1 & §5)
# ---------------------------------------------------------------------------

def _invoke_colab_runtime_unassign(
    reason: str = "shutdown",
    *,
    stage: Optional[str] = None,
    emit_fatal: bool = False,
    error_code: Optional[str] = None,
) -> bool:
    """Flushes structured sentinel and calls `google.colab.runtime.unassign()` when running inside Colab."""
    unassign_available = False
    colab_runtime = None
    try:
        from google.colab import runtime as _cr  # type: ignore

        colab_runtime = _cr
        unassign_available = hasattr(_cr, "unassign")
    except Exception:
        colab_runtime = None
        unassign_available = False

    if emit_fatal:
        sentinel_payload: Dict[str, Any] = {
            "stage": str(stage or "cell4"),
            "reason": str(reason),
            "unassign_invoked": bool(unassign_available),
        }
        if error_code and str(error_code).strip():
            sentinel_payload["error_code"] = str(error_code).strip()
        print(f"PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{json.dumps(sentinel_payload, separators=(',', ':'))}", flush=True)
    else:
        sentinel_payload = {
            "ok": True,
            "reason": str(reason),
            "unassign_invoked": bool(unassign_available),
        }
        print(f"PLATODOOM_COLAB_SHUTDOWN_JSON:{json.dumps(sentinel_payload, separators=(',', ':'))}", flush=True)
    sys.stdout.flush()
    time.sleep(0.5)
    if unassign_available and colab_runtime is not None:
        try:
            colab_runtime.unassign()
            return True
        except Exception:
            return False
    return False


# ---------------------------------------------------------------------------
# HTTP Server & OpenAI + Internal Control Plane Request Handler (Contract 5)
# ---------------------------------------------------------------------------

MAX_HTTP_REQUEST_BODY_BYTES: int = 64 * 1024 * 1024


class _HTTPPayloadError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = int(status_code)
        self.message = str(message)


def _validate_safe_cache_root(raw_cache_root: Optional[Any]) -> Optional[str]:
    if raw_cache_root is None or not str(raw_cache_root).strip():
        return None
    allowed_base = Path(os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models")).expanduser().resolve()
    candidate = Path(str(raw_cache_root).strip()).expanduser().resolve()
    if candidate != allowed_base and allowed_base not in candidate.parents:
        raise ValueError(f"Rejected unsafe cache_root '{raw_cache_root}': must stay within '{allowed_base}'.")
    return str(candidate)


def _handle_sse_streaming_chat_completion(
    handler: BaseHTTPRequestHandler,
    engine: Any,
    body: Dict[str, Any],
    keepalive_interval_sec: float = 10.0,
) -> None:
    resolved_slot = engine.resolve_loaded_slot(body.get("model"))
    if resolved_slot is not None and _payload_contains_images(body) and not bool(getattr(resolved_slot, "vision", False)):
        raise _UpstreamHTTPStatusError(
            400,
            {
                "error": {
                    "code": "vision_disabled",
                    "type": "invalid_request_error",
                    "message": (
                        f"Model slot '{resolved_slot.alias}' is running in text-only mode (vision=false). "
                        f"Enable Vision (/vision on or --vision) before sending image attachments."
                    ),
                }
            },
        )
    if resolved_slot is not None and resolved_slot.upstream_port is not None:
        if hasattr(engine, "_record_request_served"):
            engine._record_request_served(1)
        track_cm = engine._track_inflight_request() if hasattr(engine, "_track_inflight_request") else None
        if track_cm is not None:
            with track_cm:
                _proxy_sse_chat_completion_to_vllm_slot(
                    handler,
                    resolved_slot.upstream_host,
                    int(resolved_slot.upstream_port),
                    resolved_slot.alias,
                    body,
                    engine=resolved_slot.engine,
                )
        else:
            _proxy_sse_chat_completion_to_vllm_slot(
                handler,
                resolved_slot.upstream_host,
                int(resolved_slot.upstream_port),
                resolved_slot.alias,
                body,
                engine=resolved_slot.engine,
            )
        return
    raise RuntimeError("No active subprocess serving engine available for SSE streaming.")


def build_openai_request_handler(
    engine: BatchedQwen35ServingEngine,
    bearer_token: Optional[str] = None,
    sync_namespace: Optional[Dict[str, Any]] = None,
    keepalive_interval_sec: float = 10.0,
    require_auth: bool = False,
    shutdown_hook: Optional[Callable[[bool, str], None]] = None,
) -> Any:
    """Builds the Port-8000 Supervisor BaseHTTPRequestHandler implementing Contract 5 (`/health`, `/v1/models`, `/v1/chat/completions`, `/v1/internal/switch-model`, `/v1/internal/load-stack`, `/v1/internal/shutdown`)."""
    expected_token = (
        bearer_token
        if bearer_token is not None
        else (
            os.environ.get("PLATODOOM_TUNNEL_TOKEN")
            or os.environ.get("SANDCASTLE_VLLM_API_KEY")
            or os.environ.get("SANDCASTLE_SERVING_BEARER_TOKEN")
            or os.environ.get("COLAB_SERVING_TOKEN")
        )
    )

    def _sync_ns() -> None:
        if isinstance(sync_namespace, dict):
            sync_namespace["serve_model"] = getattr(engine, "model", None)
            sync_namespace["serve_tokenizer"] = getattr(engine, "tokenizer", None)
            sync_namespace["active_served_model"] = getattr(engine, "active_model_alias", None)

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _send_json(self, status: int, data: Dict[str, Any]) -> None:
            raw = json.dumps(data).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_bounded_json_body(self, *, allow_empty: bool = False) -> Dict[str, Any]:
            raw_cl = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_cl)
            except (TypeError, ValueError) as exc:
                raise _HTTPPayloadError(400, f"Invalid Content-Length header: {raw_cl!r}") from exc
            if length < 0:
                raise _HTTPPayloadError(400, "Negative Content-Length header is not allowed.")
            if length > MAX_HTTP_REQUEST_BODY_BYTES:
                raise _HTTPPayloadError(413, f"Request body too large ({length} > {MAX_HTTP_REQUEST_BODY_BYTES}).")
            if length == 0:
                if allow_empty:
                    return {}
                raise _HTTPPayloadError(400, "Empty JSON request body.")
            parsed = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(parsed, dict):
                raise _HTTPPayloadError(400, "JSON request body must be an object.")
            return parsed

        def _is_authenticated(self) -> bool:
            if not expected_token or expected_token == "EMPTY":
                return not require_auth
            return verify_bearer_authorization(self.headers.get("Authorization"), expected_token)

        def _send_unauthorized(self) -> None:
            self._send_json(
                401,
                {
                    "error": {
                        "message": "Unauthorized: valid Authorization: Bearer sk-plato-... token required.",
                        "type": "authentication_error",
                        "code": "invalid_api_key",
                    }
                },
            )

        def do_GET(self) -> None:
            if not self._is_authenticated():
                self._send_unauthorized()
                return

            hw = engine.get_live_hardware_snapshot()

            if self.path.startswith("/v1/models") or self.path.startswith("/models"):
                if hasattr(engine, "_reap_dead_slots"):
                    engine._reap_dead_slots()
                loaded_slots = getattr(engine, "loaded_models", None) or {}
                models_data: List[Dict[str, Any]] = []
                cat_models = _get_catalog_models(catalog_payload=getattr(engine, "_catalog_payload", None))
                for slot in loaded_slots.values():
                    if not slot.is_resident:
                        continue
                    cat_entry = cat_models.get(slot.alias) or {}
                    p_spec = resolve_vllm_model_parser_spec(slot.alias, catalog_payload=getattr(engine, "_catalog_payload", None))
                    has_reas = bool(p_spec.get("reasoning_parser") is not None)
                    supports_enable_thinking = bool(p_spec.get("supports_enable_thinking", False))
                    raw_ctx = int(slot.active_context_length or slot.max_model_len or 0)
                    ctx_len: Optional[int] = raw_ctx if raw_ctx > 0 else None
                    max_out = int(cat_entry.get("max_output_tokens") or (8192 if (ctx_len or 0) >= 65536 else 4096))
                    slot_max_batch = (
                        int(slot.vllm_slot.max_num_seqs)
                        if slot.vllm_slot is not None
                        else int(engine.config["max_num_seqs"])
                    )
                    slot_vision = bool(slot.vision)
                    models_data.append({
                        "id": slot.alias,
                        "object": "model",
                        "owned_by": "platodoom",
                        "root": slot.hf_repo_id or slot.alias,
                        "precision": slot.precision,
                        "weights_gb": slot.weights_gb,
                        "vram_allocated_gb": float(slot.weights_gb),
                        "agent_count": int(slot.agent_count),
                        "max_batch_size": slot_max_batch,
                        "role": slot.role,
                        "max_model_len": ctx_len,
                        "context_length": ctx_len,
                        "active_context_length": ctx_len,
                        "max_output_tokens": max_out,
                        "reasoning": has_reas,
                        "supports_enable_thinking": supports_enable_thinking,
                        "vision": slot_vision,
                        "input_modalities": ["text", "image"] if slot_vision else ["text"],
                        "max_num_seqs": slot_max_batch,
                        "backend": slot.engine,
                        "engine": slot.engine,
                        "checkpoint_id": slot.checkpoint_id,
                        "memory_placement": slot.memory_placement,
                        "gpu_tier": hw["gpu_tier"],
                        "compute_capability": hw["compute_capability"],
                        "vram_total_gib": hw["vram_total_gib"],
                        "host_ram_total_gib": hw["host_ram_total_gib"],
                        "upstream_port": slot.upstream_port,
                    })
                self._send_json(200, {"object": "list", "data": models_data})
                return

            if self.path.startswith("/v1/internal/switch-status") or self.path.startswith("/internal/switch-status"):
                self._send_json(200, engine.get_switch_job_status())
                return

            if self.path.startswith("/health"):
                if hasattr(engine, "_reap_dead_slots"):
                    engine._reap_dead_slots()
                switch_target = getattr(engine, "switch_in_progress", None)
                loaded_slots = getattr(engine, "loaded_models", None) or {}
                resident_slots = [s for s in loaded_slots.values() if s.is_resident]
                resident_list = [s.alias for s in resident_slots]
                primary_slot = (
                    loaded_slots.get(engine.active_model_alias)
                    if (engine.active_model_alias and engine.active_model_alias in loaded_slots)
                    else (resident_slots[0] if resident_slots else None)
                )
                slot_engines = {s.alias: s.engine for s in resident_slots}
                vram_by_model = {s.alias: round(float(s.weights_gb), 4) for s in resident_slots}
                inactive_list = list(getattr(engine, "inactive_unloaded_models", {}) or [])
                for inact in inactive_list:
                    vram_by_model.setdefault(inact, 0.0)
                raw_active_ctx = (
                    int(primary_slot.active_context_length or primary_slot.max_model_len or 0)
                    if primary_slot is not None
                    else int(engine.config.get("max_model_len") or 0)
                )
                active_ctx: Optional[int] = raw_active_ctx if raw_active_ctx > 0 else None
                metrics_lock = getattr(engine, "_metrics_lock", None)
                now_health = time.time()
                if metrics_lock is not None:
                    with metrics_lock:
                        total_reqs = int(getattr(engine, "_total_requests_served", 0))
                        total_inf_reqs = int(getattr(engine, "_total_inference_requests", total_reqs))
                        inflight_reqs = int(getattr(engine, "_inflight_requests", 0))
                        server_started_at = float(getattr(engine, "_server_started_at", now_health))
                        last_act_epoch = float(getattr(engine, "_last_activity_epoch", server_started_at))
                        last_inf_raw = getattr(engine, "_last_inference_activity_at", None)
                        last_inf_at = float(last_inf_raw) if isinstance(last_inf_raw, (int, float)) else None
                        crashed_slots = list(getattr(engine, "_crashed_slots", []) or [])
                        last_err_excerpt = getattr(engine, "_last_error_excerpt", None) or getattr(engine, "last_switch_error", None)
                else:
                    total_reqs = int(getattr(engine, "_total_requests_served", 0))
                    total_inf_reqs = int(getattr(engine, "_total_inference_requests", total_reqs))
                    inflight_reqs = int(getattr(engine, "_inflight_requests", 0))
                    server_started_at = float(getattr(engine, "_server_started_at", now_health))
                    last_act_epoch = float(getattr(engine, "_last_activity_epoch", server_started_at))
                    last_inf_raw = getattr(engine, "_last_inference_activity_at", None)
                    last_inf_at = float(last_inf_raw) if isinstance(last_inf_raw, (int, float)) else None
                    crashed_slots = list(getattr(engine, "_crashed_slots", []) or [])
                    last_err_excerpt = getattr(engine, "_last_error_excerpt", None) or getattr(engine, "last_switch_error", None)
                idle_sec = round(max(0.0, now_health - last_act_epoch), 3)
                if inflight_reqs > 0:
                    idle_inf_sec = 0.0
                else:
                    ref_inf_ts = last_inf_at if (last_inf_at is not None and last_inf_at > 0.0) else server_started_at
                    idle_inf_sec = round(max(0.0, now_health - ref_inf_ts), 3)
                raw_active_leases = getattr(engine, "_active_leases", None)
                if isinstance(raw_active_leases, (list, tuple, set, dict)):
                    active_lease_count = len(raw_active_leases)
                else:
                    active_lease_count = int(getattr(engine, "_active_lease_count", 0) or 0)
                tunnel_status = (
                    engine.get_tunnel_status()
                    if hasattr(engine, "get_tunnel_status") and callable(getattr(engine, "get_tunnel_status"))
                    else {"tunnel_url": None, "tunnel_provider": None, "tunnel_alive": None}
                )
                shutdown_requested = bool(getattr(engine, "_shutdown_requested", False))
                shutdown_reason = getattr(engine, "_shutdown_reason", None)
                primary_vision = bool(primary_slot.vision) if primary_slot is not None else False
                primary_modalities = ["text", "image"] if primary_vision else ["text"]

                base_health: Dict[str, Any] = {
                    "stateless_inference_only": True,
                    "persistent_storage_bytes": 0,
                    "engine": primary_slot.engine if primary_slot is not None else None,
                    "slot_engines": slot_engines,
                    "slot_backends": dict(slot_engines),
                    "checkpoint_id": primary_slot.checkpoint_id if primary_slot is not None else None,
                    "accelerator_name": hw["accelerator_name"],
                    "gpu_tier": hw["gpu_tier"],
                    "compute_capability": hw["compute_capability"],
                    "vram_total_gib": hw["vram_total_gib"],
                    "vram_free_gib": hw["vram_free_gib"],
                    "host_ram_total_gib": hw["host_ram_total_gib"],
                    "host_ram_available_gib": hw["host_ram_available_gib"],
                    "active_context_length": active_ctx,
                    "max_model_len": active_ctx,
                    "memory_placement": primary_slot.memory_placement if primary_slot is not None else None,
                    "vision": primary_vision,
                    "input_modalities": primary_modalities,
                    "total_vram_gb": hw["vram_total_gib"],
                    "max_num_seqs": int(primary_slot.vllm_slot.max_num_seqs) if (primary_slot and primary_slot.vllm_slot) else int(engine.config["max_num_seqs"]),
                    "total_requests_served": total_reqs,
                    "total_inference_requests": total_inf_reqs,
                    "inflight_requests": inflight_reqs,
                    "active_request_count": inflight_reqs,
                    "active_lease_count": active_lease_count,
                    "last_activity_epoch": last_act_epoch,
                    "last_inference_activity_at": last_inf_at,
                    "idle_seconds": idle_sec,
                    "idle_inference_seconds": idle_inf_sec,
                    "server_started_at": server_started_at,
                    "tunnel_alive": tunnel_status.get("tunnel_alive"),
                    "tunnel_url": tunnel_status.get("tunnel_url"),
                    "tunnel_provider": tunnel_status.get("tunnel_provider"),
                    "shutdown_requested": shutdown_requested,
                    "shutdown_reason": shutdown_reason,
                    "crashed_slots": crashed_slots,
                    "last_error_excerpt": last_err_excerpt,
                    "resident_models": resident_list,
                    "inactive_unloaded_models": inactive_list,
                    "configured_models": list(getattr(engine, "configured_models", []) or resident_list),
                    "agent_counts": dict(getattr(engine, "model_agent_counts", {}) or {}),
                    "vram_allocated_by_model": vram_by_model,
                    "model_count": len(resident_list),
                    "stack_preset": getattr(engine, "stack_preset", None),
                }
                if shutdown_requested:
                    base_health.update({
                        "status": "shutting_down",
                        "loaded": False,
                        "backend_alive": False,
                        "model": None,
                        "root": None,
                    })
                    self._send_json(503, base_health)
                    return
                if switch_target:
                    base_health.update({
                        "status": "switching",
                        "loaded": False,
                        "backend_alive": False,
                        "switching_to": switch_target,
                        "model": None,
                        "root": None,
                    })
                    self._send_json(503, base_health)
                    return
                if not resident_slots or primary_slot is None:
                    unloaded_status = "crashed" if crashed_slots else "unloaded"
                    base_health.update({
                        "status": unloaded_status,
                        "loaded": False,
                        "backend_alive": False,
                        "model": None,
                        "root": None,
                        "last_switch_error": last_err_excerpt,
                        "last_error_excerpt": last_err_excerpt,
                    })
                    self._send_json(503, base_health)
                    return
                base_health.update({
                    "status": "ok",
                    "loaded": True,
                    "backend_alive": True,
                    "model": primary_slot.alias,
                    "root": primary_slot.hf_repo_id or primary_slot.alias,
                })
                self._send_json(200, base_health)
                return

            self._send_json(404, {"error": "Not found"})

        def _handle_load_stack_body(self, body: Dict[str, Any]) -> None:
            raw_models = body.get("models")
            if raw_models is None:
                raw_models = body.get("stack") if "stack" in body else body.get("stack_models")
            raw_agent_counts = body.get("agent_counts") if "agent_counts" in body else body.get("allocations")
            if isinstance(raw_models, dict):
                if raw_agent_counts is None:
                    raw_agent_counts = dict(raw_models)
                raw_models = list(raw_models.keys())
            if raw_models is None and isinstance(raw_agent_counts, dict):
                raw_models = list(raw_agent_counts.keys())
            if not isinstance(raw_models, list):
                self._send_json(400, {"ok": False, "http_status": 400, "code": "invalid_stack_payload", "error": "Missing or non-list 'models' parameter."})
                return
            raw_vis = body.get("enable_vision") if "enable_vision" in body else body.get("vision")
            load_kwargs = {
                "hardware_tier": body.get("hardware_tier") or body.get("gpu_tier"),
                "stack_preset": body.get("stack_preset"),
                "cache_root": _validate_safe_cache_root(body.get("cache_root")),
                "agent_counts": raw_agent_counts if isinstance(raw_agent_counts, Mapping) else None,
                "enable_vision": _parse_optional_bool_flag(raw_vis, field_name="enable_vision"),
                "engine_preference": body.get("engine_preference") or body.get("engine"),
                "max_model_len": body.get("max_model_len"),
            }
            use_async = bool(body.get("async") or body.get("async_mode"))
            if use_async:
                res = engine.start_load_model_stack_async(raw_models, sync_callback=_sync_ns, **load_kwargs)
                self._send_json(int(res.get("http_status", 202 if res.get("ok") else 507)), res)
                return
            res = engine.load_model_stack(raw_models, **load_kwargs)
            _sync_ns()
            self._send_json(int(res.get("http_status", 200 if res.get("ok") else 507)), res)

        def do_POST(self) -> None:
            if not self._is_authenticated():
                self._send_unauthorized()
                return

            # Active owner shutdown & Colab runtime unassignment (Contract 5 §3.5.4)
            if self.path.startswith("/v1/internal/shutdown") or self.path.startswith("/internal/shutdown"):
                try:
                    body = self._read_bounded_json_body(allow_empty=True)
                except _HTTPPayloadError as perr:
                    self._send_json(perr.status_code, {"ok": False, "error": perr.message})
                    return
                unassign_rt = bool(body.get("unassign_runtime", True))
                reason = str(body.get("reason") or "owner_shutdown")
                try:
                    setattr(engine, "_shutdown_reason", reason)
                except Exception:
                    pass
                engine.close()
                _sync_ns()
                resp_payload = {
                    "ok": True,
                    "engine_stopped": True,
                    "unassign_scheduled": bool(unassign_rt),
                    "reason": reason,
                }
                self._send_json(200, resp_payload)
                srv_ref = getattr(self, "server", None)

                def _deferred_shutdown() -> None:
                    time.sleep(0.3)
                    if callable(shutdown_hook):
                        try:
                            shutdown_hook(unassign_rt, reason)
                        except Exception:
                            pass
                    if srv_ref is not None and hasattr(srv_ref, "shutdown"):
                        try:
                            srv_ref.shutdown()
                        except Exception:
                            pass
                    if unassign_rt:
                        _invoke_colab_runtime_unassign(reason=reason, emit_fatal=False)

                threading.Thread(target=_deferred_shutdown, name="colab-shutdown-unassign", daemon=True).start()
                return

            if (
                self.path.startswith("/v1/internal/load-stack")
                or self.path.startswith("/internal/load-stack")
                or self.path.startswith("/v1/admin/load-stack")
                or self.path.startswith("/v1/models/load_stack")
                or self.path.startswith("/v1/models/load-stack")
            ):
                try:
                    body = self._read_bounded_json_body(allow_empty=True)
                    self._handle_load_stack_body(body)
                except _HTTPPayloadError as perr:
                    self._send_json(perr.status_code, {"ok": False, "http_status": perr.status_code, "code": "invalid_payload", "error": perr.message})
                except ValueError as verr:
                    self._send_json(400, {"ok": False, "http_status": 400, "code": "invalid_model_identifier", "error": str(verr)})
                except Exception as exc:
                    self._send_json(500, {"ok": False, "http_status": 500, "code": "load_stack_internal_error", "error": str(exc)})
                return

            if (
                self.path.startswith("/v1/internal/switch-model")
                or self.path.startswith("/internal/switch-model")
                or self.path.startswith("/v1/admin/switch-model")
                or self.path.startswith("/v1/models/switch")
            ):
                try:
                    body = self._read_bounded_json_body(allow_empty=True)
                    if isinstance(body.get("models") or body.get("stack"), (list, dict)) or "agent_counts" in body:
                        self._handle_load_stack_body(body)
                        return
                    raw_alias = body.get("model_alias") if "model_alias" in body else body.get("model")
                    if raw_alias is None or not str(raw_alias).strip():
                        self._send_json(400, {"ok": False, "http_status": 400, "code": "invalid_model_identifier", "error": "Missing or empty 'model_alias' parameter"})
                        return
                    raw_vis = body.get("enable_vision") if "enable_vision" in body else body.get("vision")
                    parsed_vis = _parse_optional_bool_flag(raw_vis, field_name="enable_vision")
                    sw_kwargs = {
                        "model_alias": str(raw_alias),
                        "hf_repo_id": body.get("hf_repo_id"),
                        "precision": body.get("precision"),
                        "max_model_len": body.get("max_model_len"),
                        "source": body.get("source"),
                        "storage_uri": body.get("storage_uri"),
                        "gcs_bucket": body.get("gcs_bucket"),
                        "gcs_prefix": body.get("gcs_prefix"),
                        "fallback_hf_repo_id": body.get("fallback_hf_repo_id"),
                        "cache_root": _validate_safe_cache_root(body.get("cache_root")),
                        "enable_vision": parsed_vis,
                        "engine_preference": body.get("engine_preference") or body.get("engine"),
                        "gguf_repo_id": body.get("gguf_repo_id"),
                        "gguf_file": body.get("gguf_file"),
                        "mmproj_file": body.get("mmproj_file"),
                    }
                    use_async = bool(body.get("async") or body.get("async_mode"))
                    if use_async:
                        res = engine.start_switch_model_async(sync_callback=_sync_ns, **sw_kwargs)
                        self._send_json(int(res.get("http_status", 202 if res.get("ok") else 507)), res)
                        return
                    res = engine.switch_model(**sw_kwargs)
                    _sync_ns()
                    self._send_json(int(res.get("http_status", 200 if res.get("ok") else 507)), res)
                except _HTTPPayloadError as perr:
                    self._send_json(perr.status_code, {"ok": False, "http_status": perr.status_code, "code": "invalid_payload", "error": perr.message})
                except ValueError as verr:
                    self._send_json(400, {"ok": False, "http_status": 400, "code": "invalid_model_identifier", "error": str(verr)})
                except Exception as exc:
                    self._send_json(500, {"ok": False, "http_status": 500, "code": "switch_internal_error", "error": str(exc)})
                return

            if self.path.startswith("/v1/chat/completions") or self.path.startswith("/chat/completions"):
                try:
                    if hasattr(engine, "_reap_dead_slots"):
                        engine._reap_dead_slots()
                    body = self._read_bounded_json_body(allow_empty=False)
                    if engine._is_explicitly_inactive_model(body.get("model")):
                        raise KeyError(f"Model '{body.get('model')}' is unloaded.")
                    if not any(s.is_resident for s in (engine.loaded_models or {}).values()):
                        crashed_slots = getattr(engine, "_crashed_slots", []) or []
                        err_detail = getattr(engine, "_last_error_excerpt", None)
                        if crashed_slots and err_detail:
                            self._send_json(503, {"error": {"message": f"Backing inference engine crashed: {err_detail}", "type": "engine_crashed", "code": "engine_crashed"}})
                        else:
                            self._send_json(503, {"error": {"message": "No model is physically loaded.", "type": "model_unloaded", "code": "no_model_loaded"}})
                        return
                    if body.get("stream", False):
                        _handle_sse_streaming_chat_completion(self, engine, body, keepalive_interval_sec=keepalive_interval_sec)
                        return
                    resp = engine.handle_chat_completion(body)
                    self._send_json(200, resp)
                except _HTTPPayloadError as perr:
                    self._send_json(perr.status_code, {"error": {"message": perr.message, "type": "invalid_request_error"}})
                except _UpstreamHTTPStatusError as uerr:
                    self._send_json(uerr.status_code, uerr.payload)
                except KeyError as kerr:
                    self._send_json(404, {"error": {"message": str(kerr), "type": "invalid_request_error", "code": "model_not_loaded"}})
                except Exception as exc:
                    self._send_json(500, {"error": {"message": str(exc), "type": "server_error"}})
                return

            if self.path.startswith("/v1/completions"):
                try:
                    body = self._read_bounded_json_body(allow_empty=False)
                    if not any(s.is_resident for s in (engine.loaded_models or {}).values()):
                        self._send_json(503, {"error": {"message": "No model is physically loaded.", "type": "model_unloaded", "code": "no_model_loaded"}})
                        return
                    body_conv = dict(body)
                    body_conv["messages"] = [{"role": "user", "content": body.get("prompt", "")}]
                    if body_conv.get("stream", False):
                        _handle_sse_streaming_chat_completion(self, engine, body_conv, keepalive_interval_sec=keepalive_interval_sec)
                        return
                    resp = engine.handle_chat_completion(body_conv)
                    self._send_json(200, resp)
                except _HTTPPayloadError as perr:
                    self._send_json(perr.status_code, {"error": {"message": perr.message, "type": "invalid_request_error"}})
                except _UpstreamHTTPStatusError as uerr:
                    self._send_json(uerr.status_code, uerr.payload)
                except KeyError as kerr:
                    self._send_json(404, {"error": {"message": str(kerr), "type": "invalid_request_error", "code": "model_not_loaded"}})
                except Exception as exc:
                    self._send_json(500, {"error": {"message": str(exc), "type": "server_error"}})
                return

            self._send_json(404, {"error": "Not found"})

    return _Handler


def create_openai_http_server(
    engine: BatchedQwen35ServingEngine,
    host: str = "127.0.0.1",
    port: int = 0,
    bearer_token: Optional[str] = None,
    keepalive_interval_sec: float = 10.0,
    require_auth: bool = False,
    shutdown_hook: Optional[Callable[[bool, str], None]] = None,
) -> ThreadingHTTPServer:
    handler_cls = build_openai_request_handler(
        engine=engine,
        bearer_token=bearer_token,
        keepalive_interval_sec=keepalive_interval_sec,
        require_auth=require_auth,
        shutdown_hook=shutdown_hook,
    )
    return ThreadingHTTPServer((host, port), handler_cls)


def _evict_prior_cell4_runtime_state(ns: Dict[str, Any]) -> None:
    """Evicts prior Cell 4 HTTP server and child engine process groups on warm kernel re-runs."""
    for _srv_key in ("http_srv", "server"):
        _old_srv = ns.pop(_srv_key, None)
        if _old_srv is not None:
            for _fn_name in ("shutdown", "server_close"):
                _fn = getattr(_old_srv, _fn_name, None)
                if callable(_fn):
                    try:
                        _fn()
                    except Exception:
                        pass
    _old_eng = ns.pop("_engine", None)
    if _old_eng is not None and callable(getattr(_old_eng, "close", None)):
        try:
            _old_eng.close()
        except Exception:
            pass
    gc.collect()
    _torch_mod = sys.modules.get("torch")
    if _torch_mod is not None and hasattr(_torch_mod, "cuda") and _torch_mod.cuda.is_available():
        try:
            _torch_mod.cuda.empty_cache()
        except Exception:
            pass


# === END_COLAB_SUPERVISOR_CORE ===


_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE = """
# === Cell 4 Dual-Engine Runtime Supervisor Bootstrap (Single-Sourced from curation/colab_server.py) ===
_evict_prior_cell4_runtime_state(globals())

_engine = None
loaded_models_registry: Dict[str, Any] = {}
serve_model = None
serve_tokenizer = None
active_served_model = None
_ColabServingHandler = None


def _cell4_fatal_unassign(reason: str, *, error_code: Optional[str] = None) -> None:
    _evict_prior_cell4_runtime_state(globals())
    _c1_fail = globals().get("_colab_fail_and_unassign")
    if callable(_c1_fail):
        _accepts_err_code = False
        if error_code:
            try:
                _c1_params = inspect.signature(_c1_fail).parameters
                _accepts_err_code = (
                    "error_code" in _c1_params
                    or len(_c1_params) >= 3
                    or any(
                        p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
                        for p in _c1_params.values()
                    )
                )
            except Exception:
                _accepts_err_code = False
        if _accepts_err_code:
            _c1_fail("cell4", reason, error_code=error_code)
        else:
            _c1_fail("cell4", reason)
    _invoke_colab_runtime_unassign(reason=reason, stage="cell4", emit_fatal=True, error_code=error_code)
    raise RuntimeError(reason)


def _switch_colab_served_model(
    model_alias: str,
    hf_repo_id: Optional[str] = None,
    precision: Optional[str] = None,
    max_model_len: Optional[int] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    if _engine is None:
        raise RuntimeError("Supervisor engine is not initialized.")
    res = _engine.switch_model(
        model_alias=model_alias,
        hf_repo_id=hf_repo_id,
        precision=precision,
        max_model_len=max_model_len,
        **kwargs,
    )
    globals()["serve_model"] = getattr(_engine, "model", None)
    globals()["serve_tokenizer"] = getattr(_engine, "tokenizer", None)
    globals()["active_served_model"] = getattr(_engine, "active_model_alias", None)
    return res


if 'LOCAL_MODEL_DIR' in globals():
    _g = globals()
    _init_local_dir = str(_g.get("LOCAL_MODEL_DIR") or "")
    _init_alias = str(
        _g.get("ACTIVE_MODEL_ALIAS")
        or _g.get("MODEL_ALIAS")
        or os.environ.get("PLATODOOM_MODEL")
        or "qwen3.8-27b"
    ).strip()
    _init_repo = str(_g.get("INITIAL_SERVED_REPO") or _g.get("ACTIVE_HF_REPO") or _init_local_dir).strip()
    _init_engine_name = str(_g.get("ACTIVE_ENGINE") or os.environ.get("PLATODOOM_ENGINE") or "auto").strip()
    _init_precision = str(_g.get("SELECTED_MODEL_PRECISION") or "").strip() or None
    _init_gguf_repo = str(_g.get("ACTIVE_GGUF_REPO") or os.environ.get("PLATODOOM_GGUF_REPO") or "").strip() or None
    _init_gguf_file = str(_g.get("ACTIVE_GGUF_FILE") or os.environ.get("PLATODOOM_GGUF_FILE") or "").strip() or None
    _init_mmproj_file = str(_g.get("ACTIVE_MMPROJ_PATH") or os.environ.get("PLATODOOM_ACTIVE_MMPROJ_PATH") or "").strip() or None
    _raw_explicit_ctx = os.environ.get("PLATODOOM_MAX_MODEL_LEN", "").strip()
    _init_explicit_max_len = int(_raw_explicit_ctx) if _raw_explicit_ctx.isdigit() and int(_raw_explicit_ctx) > 0 else None

    _vram_gb = float(_g.get("vram_gb") or _g.get("free_vram_gb") or 15.0)
    _free_vram_gb = float(_g.get("free_vram_gb") or _vram_gb)
    _host_ram_tot = _g.get("host_ram_total_gib")
    _host_ram_av = _g.get("host_ram_available_gib") if _g.get("host_ram_available_gib") is not None else _g.get("host_ram_avail_gib")
    _disk_free = _g.get("disk_free_gib")
    _hw_tier = str(_g.get("detected_tier") or os.environ.get("PLATODOOM_GPU") or "T4")
    _cc_val = _g.get("compute_capability")
    _gpu_name_val = str(_g.get("gpu_name") or "NVIDIA GPU")
    _expected_tok = (
        _g.get("expected_token")
        or os.environ.get("PLATODOOM_TUNNEL_TOKEN")
        or os.environ.get("SANDCASTLE_VLLM_API_KEY")
        or os.environ.get("SANDCASTLE_SERVING_BEARER_TOKEN")
        or os.environ.get("COLAB_SERVING_TOKEN")
    )
    _custom_loader = _g.get("_cell4_model_loader")
    _custom_spawner = _g.get("_cell4_vllm_spawner")
    _custom_llama_spawner = _g.get("_cell4_llama_spawner")
    _is_tpu_env = bool(
        _g.get("IS_TPU_RUNTIME")
        or any(os.environ.get(k) for k in ("COLAB_TPU_ADDR", "TPU_NAME", "TPU_WORKER_ID"))
        or _hw_tier.startswith(("v5e", "v6e"))
    )

    try:
        if _custom_loader is not None:
            _init_mdl, _init_tok, _resolved_repo = _custom_loader(_init_alias, _init_repo, total_vram_gb=_vram_gb)
            _engine = BatchedQwen35ServingEngine(
                model=_init_mdl,
                tokenizer=_init_tok,
                total_vram_gb=_vram_gb,
                free_vram_gb=_free_vram_gb,
                active_model_alias=_init_alias,
                active_hf_repo_id=str(_resolved_repo or _init_repo),
                model_loader=_custom_loader,
                use_vllm_subprocess=False,
                gpu_tier=_hw_tier,
                compute_capability=_cc_val if isinstance(_cc_val, tuple) else None,
                accelerator_name=_gpu_name_val,
                host_ram_total_gib=_host_ram_tot,
                host_ram_available_gib=_host_ram_av,
                disk_free_gib=_disk_free,
            )
        else:
            # Strict FS-015 Dispatch: CUDA LLM -> Native `vLLM` or `llama.cpp` subprocess ONLY (ZERO PyTorch/BnB fallback!)
            _engine = BatchedQwen35ServingEngine(
                model=None,
                tokenizer=None,
                total_vram_gb=_vram_gb,
                free_vram_gb=_free_vram_gb,
                active_model_alias=None,
                active_hf_repo_id=None,
                use_vllm_subprocess=(not _is_tpu_env and _init_engine_name != "diffusion"),
                vllm_spawner=_custom_spawner,
                llama_spawner=_custom_llama_spawner,
                gpu_tier=_hw_tier,
                compute_capability=_cc_val if isinstance(_cc_val, tuple) else None,
                accelerator_name=_gpu_name_val,
                host_ram_total_gib=_host_ram_tot,
                host_ram_available_gib=_host_ram_av,
                disk_free_gib=_disk_free,
            )
            _staged_stack = _g.get("STAGED_STACK_MODELS")
            _staged_counts = _g.get("STAGED_AGENT_COUNTS")
            _init_enable_vision = _resolve_env_vision_toggle()
            if isinstance(_staged_stack, list) and len(_staged_stack) > 0:
                _boot_res = _engine.load_model_stack(
                    _staged_stack,
                    hardware_tier=_hw_tier,
                    agent_counts=_staged_counts if isinstance(_staged_counts, dict) else None,
                    cache_root=os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models"),
                    enable_vision=_init_enable_vision,
                    engine_preference=_init_engine_name if _init_engine_name in ("auto", "vllm", "llama.cpp", "gguf") else "auto",
                    max_model_len=_init_explicit_max_len,
                )
                if not _boot_res.get("ok"):
                    _cell4_fatal_unassign(
                        f"Initial stack boot failed: {_boot_res.get('diagnostic') or _boot_res}",
                        error_code=str(_boot_res.get("code") or "").strip() or None,
                    )
            else:
                _boot_res = _engine.switch_model(
                    model_alias=_init_alias,
                    hf_repo_id=_init_local_dir if os.path.exists(_init_local_dir) else _init_repo,
                    precision=_init_precision,
                    max_model_len=_init_explicit_max_len,
                    cache_root=os.environ.get("PLATODOOM_MODEL_CACHE_DIR", "/content/models"),
                    enable_vision=_init_enable_vision,
                    engine_preference=_init_engine_name if _init_engine_name in ("auto", "vllm", "llama.cpp", "gguf") else "auto",
                    gguf_repo_id=_init_gguf_repo,
                    gguf_file=_init_gguf_file,
                    mmproj_file=_init_mmproj_file,
                )
                if not _boot_res.get("ok"):
                    _cell4_fatal_unassign(
                        f"Initial dual-engine slot boot failed: {_boot_res.get('diagnostic') or _boot_res}",
                        error_code=str(_boot_res.get("code") or "").strip() or None,
                    )
    except RuntimeError:
        raise
    except Exception as _boot_exc:
        _cell4_fatal_unassign(f"Cell 4 supervisor initialization failed: {_boot_exc}")

    loaded_models_registry = _engine.loaded_models
    serve_model = getattr(_engine, "model", None)
    serve_tokenizer = getattr(_engine, "tokenizer", None)
    active_served_model = getattr(_engine, "active_model_alias", None)
    _allow_unauth = str(os.environ.get("PLATODOOM_ALLOW_UNAUTHENTICATED") or "").strip().lower() in ("1", "true", "yes")
    if not _expected_tok or _expected_tok == "EMPTY":
        if not _allow_unauth:
            import secrets as _sc_sec
            _expected_tok = f"sk-plato-{_sc_sec.token_hex(32)}"
            os.environ["PLATODOOM_TUNNEL_TOKEN"] = _expected_tok
    _ColabServingHandler = build_openai_request_handler(
        _engine,
        bearer_token=_expected_tok,
        sync_namespace=_g,
        require_auth=not _allow_unauth,
    )

http_srv = ThreadingHTTPServer(("0.0.0.0", 8000), _ColabServingHandler) if (__name__ == "__main__" and _ColabServingHandler is not None) else None
if http_srv is not None:
    threading.Thread(target=http_srv.serve_forever, daemon=True).start()
    _primary_slot_c4 = next(iter(loaded_models_registry.values()), None)
    _primary_engine_c4 = getattr(_primary_slot_c4, "engine", "vllm") if _primary_slot_c4 is not None else "vllm"
    _primary_proc_c4 = getattr(getattr(_primary_slot_c4, "vllm_slot", None), "process", None) if _primary_slot_c4 is not None else None
    _warmup_headers = {"Content-Type": "application/json"}
    _warmup_tok = os.environ.get("PLATODOOM_TUNNEL_TOKEN") or os.environ.get("SANDCASTLE_VLLM_API_KEY")
    if _warmup_tok:
        _warmup_headers["Authorization"] = f"Bearer {_warmup_tok}"
    if _primary_engine_c4 in ("vllm", "llama.cpp"):
        try:
            _post_loopback_warmup_json(
                8000,
                "/v1/chat/completions",
                {
                    "model": active_served_model or "default",
                    "messages": [{"role": "user", "content": "ping"}],
                    "max_tokens": 8,
                    "temperature": 0.0,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
                _warmup_headers,
                connect_timeout_sec=10.0,
                process=_primary_proc_c4,
            )
            if bool(getattr(_primary_slot_c4, "vision", False)):
                _post_loopback_warmup_json(
                    8000,
                    "/v1/chat/completions",
                    {
                        "model": active_served_model or "default",
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": "Reply with OK."},
                                    {"type": "image_url", "image_url": {"url": _make_probe_png_data_url_local()}},
                                ],
                            }
                        ],
                        "max_tokens": 8,
                        "temperature": 0.0,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                    _warmup_headers,
                    connect_timeout_sec=10.0,
                    process=_primary_proc_c4,
                )
                print(f"Local {_primary_engine_c4} multimodal Vision probe warmed up cleanly on port 8000")
            print(f"Local {_primary_engine_c4} engine warmed up cleanly on port 8000")
        except Exception as _w_exc:
            _w_diag = ""
            if _engine is not None and isinstance(getattr(_engine, "loaded_models", None), dict):
                for _ws in _engine.loaded_models.values():
                    _wv = getattr(_ws, "vllm_slot", None)
                    _wlog = getattr(_wv, "log_path", None) if _wv is not None else None
                    if _wlog and os.path.isfile(str(_wlog)):
                        try:
                            with open(str(_wlog), "r", encoding="utf-8", errors="replace") as _wf:
                                _w_diag = extract_vllm_root_cause_diagnostic(_wf.read()).get("diagnostic_excerpt", "")
                        except Exception:
                            _w_diag = ""
                        break
            _cell4_fatal_unassign(
                f"Cell 4 warmup inference failed ({_w_exc})"
                + (f":\\n{_w_diag}" if _w_diag else "")
            )
    _vision_map = {k: bool(getattr(v, "vision", False)) for k, v in loaded_models_registry.items()}
    _engine_map = {k: getattr(v, "engine", "vllm") for k, v in loaded_models_registry.items()}
    print(f"[Supervisor] Port-8000 dual-engine supervisor active (model={active_served_model}, engines={_engine_map}, vision={_vision_map})")
"""


def get_cell4_supervisor_source(env_bootstrap: str = "") -> str:
    """Extracts the single-source-of-truth Cell 4 supervisor module + runtime bootstrap."""
    src_path = Path(__file__).resolve()
    full_text = src_path.read_text(encoding="utf-8")
    begin_marker = "# === BEGIN_COLAB_SUPERVISOR_CORE ==="
    end_marker = "# === END_COLAB_SUPERVISOR_CORE ==="
    b_idx = full_text.find(begin_marker)
    e_idx = full_text.find(end_marker)
    if b_idx == -1 or e_idx == -1 or e_idx <= b_idx:
        raise RuntimeError("Missing BEGIN/END_COLAB_SUPERVISOR_CORE markers in curation/colab_server.py")
    core_src = full_text[b_idx + len(begin_marker) : e_idx].strip()
    parts: List[str] = []
    if env_bootstrap and env_bootstrap.strip():
        parts.append(env_bootstrap.rstrip())
    parts.append(core_src)
    parts.append(_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE.strip())
    return "\n\n".join(parts) + "\n"
