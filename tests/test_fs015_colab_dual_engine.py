"""
FS-015 Slice B Verification Suite — Dual-Engine Colab Serving (`vLLM` + `llama.cpp` GGUF),
Zero Custom Serving Math, Cross-Engine Hot-Swapping, Canonical Drive Caching & Active Runtime Unassignment.

Runs standalone in the Slice B worktree AND against merged Slice A `platodoom/catalog.py` (`schema_version=2`).
"""

from __future__ import annotations

import ast
import copy
import json
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import curation.colab_server as cs
import scripts.provision_colab_serving as pcs


def _make_canonical_v2_catalog_payload() -> Dict[str, Any]:
    """Canonical Contract §3.1/§3.2 `schema_version=2` catalog payload for deterministic Slice B tests."""
    tiers = {
        "v5e-1": {
            "display_label": "Cloud TPU v5e-1 (16GB HBM)",
            "accelerator_type": "TPU",
            "colab_accelerator": "TPU",
            "colab_gpu_type": None,
            "colab_tpu_type": "v5e-1",
            "compute_capability": None,
            "nominal_vram_gb": 16.0,
            "usable_vram_gib": 16.0,
            "usable_host_ram_gib": 47.0,
            "rank": 1,
            "max_num_seqs": 4,
        },
        "T4": {
            "display_label": "T4 (16GB VRAM)",
            "accelerator_type": "GPU",
            "colab_accelerator": "GPU",
            "colab_gpu_type": "T4",
            "colab_tpu_type": None,
            "compute_capability": "sm_75",
            "nominal_vram_gb": 16.0,
            "usable_vram_gib": 15.0,
            "usable_host_ram_gib": 25.5,
            "rank": 2,
            "max_num_seqs": 32,
        },
        "L4": {
            "display_label": "L4 (24GB VRAM · High-RAM)",
            "accelerator_type": "GPU",
            "colab_accelerator": "GPU",
            "colab_gpu_type": "L4",
            "colab_tpu_type": None,
            "compute_capability": "sm_89",
            "nominal_vram_gb": 24.0,
            "usable_vram_gib": 22.5,
            "usable_host_ram_gib": 53.0,
            "rank": 3,
            "max_num_seqs": 64,
        },
        "v6e-1": {
            "display_label": "Cloud TPU v6e-1 (32GB HBM)",
            "accelerator_type": "TPU",
            "colab_accelerator": "TPU",
            "colab_gpu_type": None,
            "colab_tpu_type": "v6e-1",
            "compute_capability": None,
            "nominal_vram_gb": 32.0,
            "usable_vram_gib": 32.0,
            "usable_host_ram_gib": 64.0,
            "rank": 4,
            "max_num_seqs": 8,
        },
        "A100": {
            "display_label": "A100-40GB High-RAM",
            "accelerator_type": "GPU",
            "colab_accelerator": "GPU",
            "colab_gpu_type": "A100",
            "colab_tpu_type": None,
            "compute_capability": "sm_80",
            "nominal_vram_gb": 40.0,
            "usable_vram_gib": 39.5,
            "usable_host_ram_gib": 77.8,
            "rank": 5,
            "max_num_seqs": 96,
        },
        "A100-80GB": {
            "display_label": "A100-80GB High-RAM",
            "accelerator_type": "GPU",
            "colab_accelerator": "GPU",
            "colab_gpu_type": "A100",
            "colab_tpu_type": None,
            "compute_capability": "sm_80",
            "nominal_vram_gb": 80.0,
            "usable_vram_gib": 79.25,
            "usable_host_ram_gib": 155.5,
            "rank": 6,
            "max_num_seqs": 128,
        },
        "H100": {
            "display_label": "H100 (80GB HBM3 · High-RAM)",
            "accelerator_type": "GPU",
            "colab_accelerator": "GPU",
            "colab_gpu_type": "H100",
            "colab_tpu_type": None,
            "compute_capability": "sm_90",
            "nominal_vram_gb": 80.0,
            "usable_vram_gib": 79.25,
            "usable_host_ram_gib": 155.5,
            "rank": 7,
            "max_num_seqs": 160,
        },
        "G4": {
            "display_label": "G4 Blackwell (96GB VRAM · High-RAM)",
            "accelerator_type": "GPU",
            "colab_accelerator": "GPU",
            "colab_gpu_type": "G4",
            "colab_tpu_type": None,
            "compute_capability": "sm_120",
            "nominal_vram_gb": 96.0,
            "usable_vram_gib": 95.0,
            "usable_host_ram_gib": 180.0,
            "rank": 8,
            "max_num_seqs": 256,
        },
    }
    models = {
        "qwen3.8-27b": {
            "alias": "qwen3.8-27b",
            "modality": "text",
            "hf_repo_id": "Qwen/Qwen3.8-27B",
            "quantized_hf_repo_id": "cyankiwi/Qwen3.8-27B-AWQ-INT4",
            "preferred_gpu": "A100",
            "vision": False,
            "default_precision_by_gpu": {"A100": "Q4", "A100-80GB": "BF16", "H100": "BF16", "G4": "BF16"},
            "precision_variants": {
                "Q4": {
                    "hf_repo_id": "cyankiwi/Qwen3.8-27B-AWQ-INT4",
                    "gpu_weights_gib": 16.5,
                    "weights_gb": 16.5,
                    "ple_host_ram_gib": 0.0,
                    "disk_gib": 17.5,
                },
                "BF16": {
                    "hf_repo_id": "Qwen/Qwen3.8-27B",
                    "gpu_weights_gib": 51.0,
                    "weights_gb": 51.0,
                    "ple_host_ram_gib": 0.0,
                    "disk_gib": 52.0,
                },
            },
            "gguf_artifacts": [
                {
                    "variant": "Q4_K_M",
                    "hf_repo_id": "unsloth/Qwen3.8-27B-GGUF",
                    "pattern": "*Q4_K_M*.gguf",
                    "disk_gib": 16.2,
                    "estimated_total_gib": 16.8,
                }
            ],
        },
        "qwen-122b-moe": {
            "alias": "qwen-122b-moe",
            "modality": "text",
            "hf_repo_id": "Qwen/Qwen3.5-122B-A10B",
            "quantized_hf_repo_id": "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4",
            "preferred_gpu": "G4",
            "precision_variants": {
                "Q4": {
                    "hf_repo_id": "Qwen/Qwen3.5-122B-A10B-GPTQ-Int4",
                    "gpu_weights_gib": 65.0,
                    "weights_gb": 65.0,
                    "ple_host_ram_gib": 0.0,
                    "disk_gib": 66.0,
                },
            },
            "gguf_artifacts": [
                {
                    "variant": "Q4_K_M",
                    "hf_repo_id": "unsloth/Qwen3.5-122B-A10B-GGUF",
                    "pattern": "*Q4_K_M*.gguf",
                    "disk_gib": 73.5,
                    "estimated_total_gib": 74.5,
                }
            ],
        },
        "qwen4-35b-official": {
            "alias": "qwen4-35b-official",
            "modality": "text",
            "model_type": "qwen4_moe",
            "is_qwen4_family": True,
            "cuda_only": True,
            "vision": True,
            "hf_repo_id": "Qwen/Qwen4-35B-A3B",
            "quantized_hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
            "preferred_gpu": "H100",
            "default_precision_by_gpu": {"G4": "FP8", "H100": "FP8", "A100-80GB": "FP8", "A100": "MXFP4_ONLINE"},
            "precision_variants": {
                "FP8": {
                    "hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
                    "gpu_weights_gib": 35.27,
                    "weights_gb": 35.27,
                    "mtp_weights_gib": 0.85,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 19.07,
                    "disk_gib": 56.03,
                    "has_mtp": True,
                },
                "BF16": {
                    "hf_repo_id": "Qwen/Qwen4-35B-A3B",
                    "gpu_weights_gib": 65.26,
                    "weights_gb": 65.26,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 38.15,
                    "disk_gib": 105.84,
                    "has_mtp": True,
                },
                "MXFP4_ONLINE": {
                    "hf_repo_id": "Qwen/Qwen4-35B-A3B",
                    "gpu_weights_gib": 21.20,
                    "weights_gb": 21.20,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 38.15,
                    "disk_gib": 105.84,
                    "has_mtp": True,
                    "online_quantization": "mxfp4",
                    "online_quantization_config": {
                        "linear": {"activation": None, "weight": None},
                        "moe": {"weight": "mxfp4", "activation": None},
                    },
                },
            },
            "gguf_artifacts": [],
        },
        "qwen4-cyberfrost-35b": {
            "alias": "qwen4-cyberfrost-35b",
            "modality": "text",
            "model_type": "qwen4_moe",
            "is_qwen4_family": True,
            "cuda_only": True,
            "vision": True,
            "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B",
            "quantized_hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
            "preferred_gpu": "H100",
            "default_precision_by_gpu": {"G4": "FP8", "H100": "FP8", "A100-80GB": "FP8", "A100": "NVFP4"},
            "precision_variants": {
                "FP8": {
                    "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
                    "gpu_weights_gib": 35.27,
                    "weights_gb": 35.27,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 19.07,
                    "disk_gib": 56.78,
                    "has_mtp": True,
                },
                "NVFP4": {
                    "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-NVFP4",
                    "gpu_weights_gib": 22.14,
                    "weights_gb": 22.14,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 19.07,
                    "disk_gib": 43.66,
                    "has_mtp": True,
                },
                "BF16": {
                    "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B",
                    "gpu_weights_gib": 65.26,
                    "weights_gb": 65.26,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 38.15,
                    "disk_gib": 105.84,
                    "has_mtp": True,
                },
            },
            "gguf_artifacts": [
                {
                    "variant": "Q4_K_M",
                    "hf_repo_id": "freakyskittle/Cyber-Frost-35B-GGUF",
                    "pattern": "*Q4_K_M*.gguf",
                    "mmproj_filename": "mmproj-F16.gguf",
                    "disk_gib": 31.20,
                    "estimated_total_gib": 32.04,
                },
                {
                    "variant": "Q8_0",
                    "hf_repo_id": "freakyskittle/Cyber-Frost-35B-GGUF",
                    "pattern": "*Q8_0*.gguf",
                    "mmproj_filename": "mmproj-F16.gguf",
                    "disk_gib": 55.87,
                    "estimated_total_gib": 56.71,
                },
            ],
        },
        "qwen4-obliteratus-35b": {
            "alias": "qwen4-obliteratus-35b",
            "modality": "text",
            "model_type": "qwen4_moe",
            "is_qwen4_family": True,
            "cuda_only": True,
            "vision": True,
            "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
            "quantized_hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
            "preferred_gpu": "G4",
            "default_precision_by_gpu": {"G4": "BF16", "H100": "BF16", "A100-80GB": "BF16"},
            "precision_variants": {
                "BF16": {
                    "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
                    "gpu_weights_gib": 65.26,
                    "weights_gb": 65.26,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 38.15,
                    "disk_gib": 105.84,
                    "has_mtp": True,
                },
                "MXFP4_ONLINE": {
                    "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
                    "gpu_weights_gib": 21.20,
                    "weights_gb": 21.20,
                    "mtp_weights_gib": 1.60,
                    "vision_weights_gib": 0.83,
                    "ple_host_ram_gib": 38.15,
                    "disk_gib": 105.84,
                    "has_mtp": True,
                    "online_quantization": "mxfp4",
                    "online_quantization_config": {
                        "linear": {"activation": None, "weight": None},
                        "moe": {"weight": "mxfp4", "activation": None},
                    },
                },
            },
            "gguf_artifacts": [
                {
                    "variant": "Q4_K_M",
                    "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                    "pattern": "*Q4_K_M*.gguf",
                    "disk_gib": 30.64,
                    "estimated_total_gib": 30.64,
                },
                {
                    "variant": "Q4_K_M_BUNDLED",
                    "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
                    "pattern": "gguf/*Q4_K_M*.gguf",
                    "disk_gib": 33.08,
                    "estimated_total_gib": 33.08,
                },
            ],
        },
        "massive-400b-impossible": {
            "alias": "massive-400b-impossible",
            "modality": "text",
            "hf_repo_id": "org/massive-400b",
            "precision_variants": {
                "BF16": {
                    "hf_repo_id": "org/massive-400b",
                    "gpu_weights_gib": 400.0,
                    "weights_gb": 400.0,
                    "ple_host_ram_gib": 0.0,
                    "disk_gib": 400.0,
                }
            },
            "gguf_artifacts": [
                {
                    "variant": "Q4_K_M",
                    "hf_repo_id": "org/massive-400b-GGUF",
                    "pattern": "*Q4_K_M*.gguf",
                    "disk_gib": 220.0,
                    "estimated_total_gib": 230.0,
                }
            ],
        },
        "flux-klein-4b": {
            "alias": "flux-klein-4b",
            "modality": "image",
            "hf_repo_id": "black-forest-labs/FLUX.2-klein-base-4B",
            "preferred_gpu": "T4",
        },
    }
    return {
        "schema_version": 2,
        "all_hardware_tiers": ["G4", "H100", "A100-80GB", "A100", "v6e-1", "L4", "T4", "v5e-1"],
        "priority_text_models": ["qwen3.8-27b", "qwen-122b-moe", "qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b"],
        "qwen4_model_aliases": ["qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b"],
        "qwen4_runtime": {
            "venv_dir": "/opt/vllm-qwen4-venv",
            "vllm_bin": "/opt/vllm-qwen4-venv/bin/vllm",
            "sentinel_path": "/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json",
            "wheel_index_url": "https://wheels.vllm.ai/nightly",
            "wheel_spec": cs.QWEN4_VLLM_WHEEL_SPEC,
            "runtime_packages": ["transformers>=5.25.0,<5.26.0", "tiktoken", "ninja", "pillow", "hf_transfer", "fastsafetensors"],
        },
        "vllm_default_gpu_memory_utilization": 0.90,
        "vllm_standard_runtime": {
            "venv_dir": "/opt/vllm-venv",
            "vllm_bin": "/opt/vllm-venv/bin/vllm",
            "vllm_spec": "vllm==0.35.0",
            "runtime_packages": ["ninja", "pillow", "hf_transfer", "fastsafetensors"],
        },
        "llama_cpp_runtime": {
            "install_dir": "/opt/llama-cpp",
            "server_bin": "/opt/llama-cpp/bin/llama-server",
            "min_release_tag": "b5420",
            "sentinel_path": "/opt/llama-cpp/.platodoom_llama_cpp_ready.json",
        },
        "gpu_tier_specs": tiers,
        "hardware_tiers": tiers,
        "compute_dtype_by_gpu": {"T4": "float16", "L4": "bfloat16", "A100": "bfloat16", "A100-80GB": "bfloat16", "H100": "bfloat16", "G4": "bfloat16", "v5e-1": "bfloat16", "v6e-1": "bfloat16"},
        "colab_serving_required_packages": ["uv", "huggingface_hub[hf_transfer]", "hf_transfer", "requests", "pyngrok"],
        "tpu_safe_serving_packages": ["huggingface_hub[hf_transfer]", "hf_transfer", "accelerate>=0.34.0", "transformers>=4.49.0", "diffusers", "sentencepiece", "requests", "pyngrok"],
        "models": models,
        "hardware_stack_presets": {},
    }


def _write_fake_safetensors_dir(target: Path, *, has_mtp: bool = False, has_ple: bool = False, model_type: str = "qwen4_moe") -> Path:
    target.mkdir(parents=True, exist_ok=True)
    (target / "config.json").write_text(
        json.dumps({"model_type": model_type, "architectures": ["Qwen4MoeForConditionalGeneration"]}),
        encoding="utf-8",
    )
    weight_map: Dict[str, str] = {"model.layers.0.self_attn.q_proj.weight": "model-00001-of-00001.safetensors"}
    if has_mtp:
        weight_map["mtp.layers.0.weight"] = "model-00001-of-00001.safetensors"
    if has_ple:
        weight_map["model.language_model.embed_tokens_per_layer.weight"] = "model-00001-of-00001.safetensors"
    (target / "model.safetensors.index.json").write_text(json.dumps({"weight_map": weight_map}), encoding="utf-8")
    header = json.dumps({k: {"dtype": "BF16", "shape": [1], "data_offsets": [0, 2]} for k in weight_map}).encode("utf-8")
    (target / "model-00001-of-00001.safetensors").write_bytes(struct.pack("<Q", len(header)) + header + b"\x00\x00")
    return target


def _start_mock_upstream_http(
    *,
    engine_kind: str = "vllm",
    model_id: str = "qwen4-obliteratus-35b",
    max_model_len: int = 65536,
    reasoning_field: str = "reasoning_content",
) -> Tuple[ThreadingHTTPServer, int]:
    """Starts a real local HTTP upstream mimicking `vllm serve` or `llama-server` on an ephemeral port."""
    class _UpstreamHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _json(self, status: int, obj: Any) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path.startswith("/health"):
                self._json(200, {"status": "ok"})
                return
            if self.path.startswith("/props"):
                self._json(200, {"default_generation_settings": {"n_ctx": max_model_len}, "n_ctx": max_model_len})
                return
            if self.path.startswith("/v1/models"):
                self._json(
                    200,
                    {
                        "object": "list",
                        "data": [
                            {
                                "id": model_id,
                                "object": "model",
                                "max_model_len": max_model_len,
                                "meta": {"n_ctx_train": max_model_len},
                            }
                        ],
                    },
                )
                return
            self._json(404, {"error": "not found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0") or 0)
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if body.get("stream"):
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                chunk1 = {
                    "id": f"chatcmpl-{engine_kind}-stream",
                    "object": "chat.completion.chunk",
                    "model": model_id,
                    "choices": [{"index": 0, "delta": {reasoning_field: "step1"}, "finish_reason": None}],
                }
                chunk2 = {
                    "id": f"chatcmpl-{engine_kind}-stream",
                    "object": "chat.completion.chunk",
                    "model": model_id,
                    "choices": [{"index": 0, "delta": {"content": f"OK-{engine_kind}"}, "finish_reason": "stop"}],
                }
                self.wfile.write(f"data: {json.dumps(chunk1)}\n\n".encode("utf-8"))
                self.wfile.write(f"data: {json.dumps(chunk2)}\n\n".encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                return
            self._json(
                200,
                {
                    "id": f"chatcmpl-{engine_kind}",
                    "object": "chat.completion",
                    "model": model_id,
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": f"OK-{engine_kind}",
                                reasoning_field: "trace",
                            },
                            "finish_reason": "stop",
                        }
                    ],
                },
            )

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _UpstreamHandler)
    port = int(srv.server_address[1])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


class TestFS015SliceBZeroMathAndHardwareAudit(unittest.TestCase):
    """Gate 1 static invariants: zero custom serving math, zero shadow catalogs, valid 6-cell notebook AST."""

    def test_zero_forbidden_math_and_shadow_symbols_across_slice_b_files(self) -> None:
        forbidden = [
            "compute_physical_vllm_memory_budget",
            "MODEL_VRAM_REQUIREMENTS",
            "bitsandbytes",
            "min_kv_cache_headroom",
            "min_kv_headroom",
            "kv_bytes_per_token",
            "aligned_block_bytes",
            "vllm_workspace_gb",
            "cuda_graph_overhead_gb",
            "available_for_kv_gb",
            "compute_dynamic_max_num_seqs",
            "estimate_model_kv_and_state_footprint",
            "VLLM_NVFP4_SM_120_ONLY",
            "MODEL_PREFERRED_GPU_TIERS",
            "MODEL_HF_REPOS",
            "sandcastle_models",
            "_CELL2_MODEL_SPECS",
            "_SUPERVISOR_MODEL_SPECS",
            "_SUPERVISOR_GPU_TIERS",
            "DynamicBatchCoordinator",
            "parse_vllm_reported_max_model_len",
            "_VLLM_ESTIMATED_MAX_LEN_RE",
            "reported_max_model_len",
            "allow_context_retry",
            "tight_qwen4_bf16",
            "tot * 0.85",
        ]
        targets = [
            REPO_ROOT / "curation" / "colab_server.py",
            REPO_ROOT / "scripts" / "provision_colab_serving.py",
            REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb",
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            low = text.lower()
            hits = [sym for sym in forbidden if sym.lower() in low]
            self.assertEqual(hits, [], f"Forbidden FS-015 legacy symbols found in {path.name}: {hits}")

    def test_static_notebook_six_code_cells_parse_and_use_canonical_drive(self) -> None:
        nb_path = REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb"
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertEqual(len(nb["cells"]), 7)
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        joined = []
        for idx, cell in enumerate(code_cells, 1):
            src = "".join(cell.get("source") or [])
            ast.parse(src, filename=f"serve_sandcastle_vllm_cell_{idx}.py")
            joined.append(src)
        self.assertIn("PLATODOOM_CATALOG_PAYLOAD", joined[0])
        self.assertIn("_colab_fail_and_unassign", joined[0])
        self.assertIn("MyDrive/platodoom_models", joined[2])
        self.assertNotIn("MyDrive/sandcastle_models", joined[2])
        self.assertIn("llama-server", joined[1])
        self.assertIn("BatchedQwen35ServingEngine", joined[3])

    def test_accurate_gpu_tier_classification_no_a100_80gb_as_h100_bug(self) -> None:
        self.assertEqual(cs.classify_gpu_tier(39.5, (8, 0), "NVIDIA A100-SXM4-40GB"), "A100")
        self.assertEqual(cs.classify_gpu_tier(79.25, (8, 0), "NVIDIA A100-SXM4-80GB"), "A100-80GB")
        self.assertEqual(cs.classify_gpu_tier(79.25, (9, 0), "NVIDIA H100 80GB HBM3"), "H100")
        self.assertEqual(cs.classify_gpu_tier(95.0, (12, 0), "NVIDIA RTX PRO 6000 Blackwell"), "G4")
        self.assertEqual(cs.classify_gpu_tier(22.5, (8, 9), "NVIDIA L4"), "L4")
        self.assertEqual(cs.classify_gpu_tier(15.0, (7, 5), "Tesla T4"), "T4")


class TestFS015DualEngineRouting(unittest.TestCase):
    """Contract §3.3 deterministic Rule 1/2/3 dual-engine routing tests."""

    def setUp(self) -> None:
        self.cat = _make_canonical_v2_catalog_payload()

    def test_a100_40gb_auto_routes_cyberfrost_nvfp4_to_vllm(self) -> None:
        hw = {
            "gpu_tier": "A100",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 39.5,
            "host_ram_avail_gib": 74.0,
            "disk_free_gib": 150.0,
        }
        plan = cs.select_colab_engine_and_artifact(
            "qwen4-cyberfrost-35b",
            hardware=hw,
            engine_preference="auto",
            catalog_payload=self.cat,
        )
        self.assertEqual(plan["engine"], "vllm")
        self.assertEqual(plan["precision"], "NVFP4")
        self.assertEqual(plan["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B-NVFP4")
        self.assertEqual(plan["memory_placement"], "gpu_with_cpu_ple_offload")

    def test_a100_40gb_auto_routes_obliteratus_to_llama_cpp_gguf(self) -> None:
        hw = {
            "gpu_tier": "A100",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 39.5,
            "host_ram_avail_gib": 74.0,
            "disk_free_gib": 150.0,
        }
        plan = cs.select_colab_engine_and_artifact(
            "qwen4-obliteratus-35b",
            hardware=hw,
            engine_preference="auto",
            catalog_payload=self.cat,
        )
        self.assertTrue(plan["ok"])
        self.assertEqual(plan["engine"], "llama.cpp")
        self.assertEqual(plan["hf_repo_id"], "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF")
        self.assertEqual(plan["precision"], "Q4_K_M")

    def test_a100_40gb_explicit_mxfp4_online_routes_to_vllm_with_online_quant(self) -> None:
        hw = {
            "gpu_tier": "A100",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 39.5,
            "host_ram_avail_gib": 74.0,
            "disk_free_gib": 150.0,
        }
        plan = cs.select_colab_engine_and_artifact(
            "qwen4-obliteratus-35b@MXFP4_ONLINE",
            hardware=hw,
            engine_preference="vllm",
            catalog_payload=self.cat,
        )
        self.assertEqual(plan["engine"], "vllm")
        self.assertEqual(plan["precision"], "MXFP4_ONLINE")
        self.assertEqual(plan["online_quantization"], "mxfp4")

    def test_a100_40gb_122b_moe_routes_to_llama_cpp_hybrid_offload(self) -> None:
        hw = {
            "gpu_tier": "A100",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 39.5,
            "host_ram_avail_gib": 74.0,
            "disk_free_gib": 150.0,
        }
        plan = cs.select_colab_engine_and_artifact(
            "qwen-122b-moe",
            hardware=hw,
            engine_preference="auto",
            catalog_payload=self.cat,
        )
        self.assertEqual(plan["engine"], "llama.cpp")
        self.assertEqual(plan["memory_placement"], "hybrid_gpu_cpu_offload")
        self.assertEqual(plan["hf_repo_id"], "unsloth/Qwen3.5-122B-A10B-GGUF")

    def test_a100_80gb_auto_routes_obliteratus_bf16_and_cyberfrost_fp8_to_vllm(self) -> None:
        hw = {
            "gpu_tier": "A100-80GB",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 79.25,
            "host_ram_avail_gib": 145.0,
            "disk_free_gib": 180.0,
        }
        p_ob = cs.select_colab_engine_and_artifact("qwen4-obliteratus-35b", hardware=hw, engine_preference="auto", catalog_payload=self.cat)
        self.assertEqual(p_ob["engine"], "vllm")
        self.assertEqual(p_ob["precision"], "BF16")
        p_cf = cs.select_colab_engine_and_artifact("qwen4-cyberfrost-35b", hardware=hw, engine_preference="auto", catalog_payload=self.cat)
        self.assertEqual(p_cf["engine"], "vllm")
        self.assertEqual(p_cf["precision"], "FP8")

    def test_explicit_engine_never_silently_cross_falls_back(self) -> None:
        hw_a100 = {
            "gpu_tier": "A100",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 39.5,
            "host_ram_avail_gib": 74.0,
            "disk_free_gib": 150.0,
        }
        # Explicit --engine vllm on 122B on A100-40GB must fail fast (never silently switch to llama.cpp)
        res_v = cs.select_colab_engine_and_artifact("qwen-122b-moe", hardware=hw_a100, engine_preference="vllm", catalog_payload=self.cat)
        self.assertFalse(res_v["ok"])
        self.assertIn("vllm", str(res_v["diagnostic"]).lower())

        # Explicit --engine llama.cpp on qwen4-35b-official (no GGUF declared) must fail fast (never silently switch to vllm)
        res_l = cs.select_colab_engine_and_artifact("qwen4-35b-official", hardware=hw_a100, engine_preference="llama.cpp", catalog_payload=self.cat)
        self.assertFalse(res_l["ok"])
        self.assertIn("gguf", str(res_l["diagnostic"]).lower())

    def test_impossible_400b_model_fails_fast_with_hardware_telemetry(self) -> None:
        hw = {
            "gpu_tier": "A100",
            "accelerator_type": "GPU",
            "compute_capability": (8, 0),
            "vram_total_gib": 39.5,
            "host_ram_avail_gib": 74.0,
            "disk_free_gib": 150.0,
        }
        res = cs.select_colab_engine_and_artifact("massive-400b-impossible", hardware=hw, engine_preference="auto", catalog_payload=self.cat)
        self.assertFalse(res["ok"])
        msg = str(res["diagnostic"])
        self.assertIn("39.5", msg)
        self.assertIn("74.0", msg)


class TestFS015NativeVLLMAndLlamaCppArgv(unittest.TestCase):
    """Native `vllm serve` & `llama-server` argv, bounded retry, and format-filtered staging."""

    def setUp(self) -> None:
        self.cat = _make_canonical_v2_catalog_payload()

    def test_vllm_serve_args_allows_nvfp4_on_sm80_uses_lossless_kv_and_omits_forced_max_len(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            ckpt = _write_fake_safetensors_dir(Path(td) / "cyberfrost-nvfp4", has_mtp=True, has_ple=True)
            built = cs.build_vllm_serve_args(
                model_alias="qwen4-cyberfrost-35b",
                checkpoint_target=str(ckpt),
                port=8001,
                total_vram_gb=39.5,
                free_vram_gb=38.0,
                compute_capability=(8, 0),
                gpu_tier="A100",
                precision="NVFP4",
                enable_vision=False,
                vllm_bin="/opt/vllm-qwen4-venv/bin/vllm",
                catalog_payload=self.cat,
            )
            argv = built["argv"]
            self.assertIn("--dtype", argv)
            self.assertEqual(argv[argv.index("--dtype") + 1], "auto")
            self.assertIn("--kv-cache-dtype", argv)
            self.assertEqual(argv[argv.index("--kv-cache-dtype") + 1], "auto")
            # FS-032 Part 2: auto mode delegates context length natively via `--max-model-len auto`
            self.assertIn("--max-model-len", argv)
            self.assertEqual(argv[argv.index("--max-model-len") + 1], "auto")
            self.assertIsNone(built["resolved_flags"]["max_model_len"])
            self.assertEqual(built["resolved_flags"]["max_model_len_mode"], "auto")
            self.assertIn("--enable-prefix-caching", argv)
            self.assertIn("--enable-chunked-prefill", argv)
            self.assertIn("--disable-flashinfer-autotune", argv)
            self.assertIn("--language-model-only", argv)
            self.assertIn("--speculative-config", argv)
            # Safe Qwen4 concurrency cap (vllm#72161)
            self.assertIn("--max-num-seqs", argv)
            self.assertLessEqual(int(argv[argv.index("--max-num-seqs") + 1]), 32)
            self.assertEqual(built["resolved_flags"]["memory_placement"], "gpu_with_cpu_ple_offload")

            # ISA-safe KV cache dtype on sm_89 (Ada L4): MUST stay `auto` (never nvfp4!)
            built_sm89 = cs.build_vllm_serve_args(
                model_alias="qwen4-cyberfrost-35b",
                checkpoint_target=str(ckpt),
                port=8001,
                total_vram_gb=22.5,
                free_vram_gb=22.0,
                compute_capability=(8, 9),
                gpu_tier="L4",
                precision="NVFP4",
                enable_vision=False,
                vllm_bin="/opt/vllm-qwen4-venv/bin/vllm",
                catalog_payload=self.cat,
            )
            self.assertEqual(built_sm89["argv"][built_sm89["argv"].index("--kv-cache-dtype") + 1], "auto")
            self.assertNotIn("--attention-config.indexer_kv_dtype", built_sm89["argv"])

            # Explicit override passes verbatim
            built_exp = cs.build_vllm_serve_args(
                model_alias="qwen4-cyberfrost-35b",
                checkpoint_target=str(ckpt),
                port=8001,
                total_vram_gb=39.5,
                free_vram_gb=38.0,
                compute_capability=(8, 0),
                gpu_tier="A100",
                precision="NVFP4",
                max_model_len=65536,
                enable_vision=False,
                vllm_bin="/opt/vllm-qwen4-venv/bin/vllm",
                catalog_payload=self.cat,
            )
            self.assertEqual(built_exp["argv"][built_exp["argv"].index("--max-model-len") + 1], "65536")
            self.assertEqual(built_exp["resolved_flags"]["max_model_len"], 65536)

    def test_vllm_single_pass_native_auto_context_boot(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            ckpt = _write_fake_safetensors_dir(Path(td) / "qwen4-bf16", has_mtp=False, has_ple=True)
            srv, port = _start_mock_upstream_http(engine_kind="vllm", model_id="qwen4-obliteratus-35b", max_model_len=196608)
            spawn_argvs: List[List[str]] = []

            class _FakeProc:
                def __init__(self, pid: int, alive: bool) -> None:
                    self.pid = pid
                    self._alive = alive

                def poll(self) -> Optional[int]:
                    return None if self._alive else 1

            def _fake_popen(argv: List[str], **kwargs: Any) -> _FakeProc:
                spawn_argvs.append(list(argv))
                stdout_fh = kwargs.get("stdout")
                if stdout_fh:
                    stdout_fh.write("Uvicorn running on http://127.0.0.1\n")
                    stdout_fh.flush()
                return _FakeProc(999002, alive=True)

            try:
                with patch.object(cs.subprocess, "Popen", side_effect=_fake_popen), \
                     patch.object(cs, "_resolve_vllm_bin_for_model", return_value="/opt/vllm-qwen4-venv/bin/vllm"), \
                     patch.object(cs, "_ensure_target_vllm_venv_installed", return_value="/opt/vllm-qwen4-venv/bin/vllm"), \
                     patch.object(cs, "_terminate_slot_process_group", return_value={"reclaimed": True}):
                    slot = cs._default_spawn_vllm_process_slot(
                        model_alias="qwen4-obliteratus-35b",
                        hf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
                        checkpoint_target=str(ckpt),
                        port=port,
                        total_vram_gb=79.25,
                        free_vram_gb=78.0,
                        compute_capability=(8, 0),
                        gpu_tier="A100-80GB",
                        precision="BF16",
                        host_ram_gb=155.5,
                        catalog_payload=self.cat,
                    )
                # Strictly 1 single boot pass with native `--max-model-len auto` and live `/v1/models` readback
                self.assertEqual(len(spawn_argvs), 1)
                self.assertIn("--max-model-len", spawn_argvs[0])
                self.assertEqual(spawn_argvs[0][spawn_argvs[0].index("--max-model-len") + 1], "auto")
                self.assertEqual(slot.active_context_length, 196608)
                self.assertEqual(slot.max_model_len, 196608)
                self.assertEqual(slot.engine, "vllm")
            finally:
                srv.shutdown()
                srv.server_close()

    def test_vllm_single_pass_fail_fast_zero_retry_on_oom(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            ckpt = _write_fake_safetensors_dir(Path(td) / "tiny-kv", has_mtp=False, has_ple=False, model_type="qwen3_5")
            spawn_count = {"n": 0}

            class _DeadProc:
                pid = 999111
                returncode = 1
                def poll(self) -> int:
                    return 1

            def _fake_popen(argv: List[str], **kwargs: Any) -> _DeadProc:
                spawn_count["n"] += 1
                stdout_fh = kwargs.get("stdout")
                if stdout_fh:
                    stdout_fh.write(
                        "ValueError: To serve at least one request with the model's max seq len (262144), "
                        "20.5 GiB KV cache is needed, which is larger than the available KV cache memory (1.1 GiB). "
                        "Based on the available memory, the estimated maximum model length is 71680.\n"
                    )
                    stdout_fh.flush()
                return _DeadProc()

            with patch.object(cs.subprocess, "Popen", side_effect=_fake_popen), \
                 patch.object(cs, "_resolve_vllm_bin_for_model", return_value="/opt/vllm-venv/bin/vllm"), \
                 patch.object(cs, "_ensure_target_vllm_venv_installed", return_value="/opt/vllm-venv/bin/vllm"), \
                 patch.object(cs, "_terminate_slot_process_group", return_value={"reclaimed": True}):
                with self.assertRaises(cs.VLLMStartupError) as ctx:
                    cs._default_spawn_vllm_process_slot(
                        model_alias="qwen3.8-27b",
                        hf_repo_id="cyankiwi/Qwen3.8-27B-AWQ-INT4",
                        checkpoint_target=str(ckpt),
                        port=59999,
                        total_vram_gb=15.0,
                        free_vram_gb=14.5,
                        compute_capability=(7, 5),
                        gpu_tier="T4",
                        catalog_payload=self.cat,
                    )
            # Strictly 1 spawn pass — zero 0.85x crash-scrape-retry loop!
            self.assertEqual(spawn_count["n"], 1)
            self.assertTrue(ctx.exception.is_oom)
            self.assertIn("larger than the available KV cache memory", str(ctx.exception))

    def test_llama_server_args_and_multishard_gguf_staging(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gguf_dir = root / "oblit-gguf"
            gguf_dir.mkdir()
            s1 = gguf_dir / "Qwen4-35B-Q4_K_M-00001-of-00002.gguf"
            s2 = gguf_dir / "Qwen4-35B-Q4_K_M-00002-of-00002.gguf"
            mm = gguf_dir / "mmproj-F16.gguf"
            s1.write_bytes(b"GGUF-1")
            s2.write_bytes(b"GGUF-2")
            mm.write_bytes(b"MMPROJ")

            entry, mm_found, gg_err = cs._resolve_gguf_entry_file(gguf_dir, pattern="*Q4_K_M*.gguf")
            self.assertIsNone(gg_err)
            self.assertEqual(entry, s1)
            self.assertEqual(mm_found, mm)
            ok_v, err_v = cs._verify_checkpoint_files_fast(gguf_dir, expected_engine="llama.cpp", gguf_pattern="*Q4_K_M*.gguf")
            self.assertTrue(ok_v, err_v)

            # Incomplete shard must fail verification
            s2.unlink()
            ok_inc, _ = cs._verify_checkpoint_files_fast(gguf_dir, expected_engine="llama.cpp", gguf_pattern="*Q4_K_M*.gguf")
            self.assertFalse(ok_inc)
            s2.write_bytes(b"GGUF-2")

            # Format filter strictly excludes safetensors for llama.cpp
            ig_gguf = cs.resolve_download_ignore_patterns(engine="llama.cpp")
            self.assertIn("*.safetensors", ig_gguf)
            self.assertIn("*.safetensors.index.json", ig_gguf)
            ig_vllm = cs.resolve_download_ignore_patterns(engine="vllm")
            self.assertIn("*.gguf", ig_vllm)

            # Auto mode: `--fit on`, `--fit-target 1024`, `--ctx-size 0`, `--fit-ctx 32768`, `--kv-unified`, solo `--parallel 1`, `--flash-attn on`, `--cache-type-k/v q8_0`
            built_auto = cs.build_llama_server_args(
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(s1),
                port=8002,
                llama_server_bin="/opt/llama-cpp/bin/llama-server",
            )
            argv_auto = built_auto["argv"]
            self.assertEqual(argv_auto[argv_auto.index("--fit") + 1], "on")
            self.assertEqual(argv_auto[argv_auto.index("--fit-target") + 1], "1024")
            self.assertEqual(argv_auto[argv_auto.index("--ctx-size") + 1], "0")
            self.assertEqual(argv_auto[argv_auto.index("--fit-ctx") + 1], "32768")
            self.assertIn("--kv-unified", argv_auto)
            self.assertEqual(argv_auto[argv_auto.index("--parallel") + 1], "1")
            self.assertEqual(argv_auto[argv_auto.index("--flash-attn") + 1], "on")
            self.assertEqual(argv_auto[argv_auto.index("--cache-type-k") + 1], "q8_0")
            self.assertEqual(argv_auto[argv_auto.index("--cache-type-v") + 1], "q8_0")
            self.assertIsNone(built_auto["resolved_flags"]["max_model_len"])

            # Explicit override passes `--ctx-size 65536` verbatim and omits `--fit-ctx`
            built = cs.build_llama_server_args(
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(s1),
                port=8002,
                llama_server_bin="/opt/llama-cpp/bin/llama-server",
                mmproj_path=str(mm),
                enable_vision=True,
                max_model_len=65536,
            )
            argv = built["argv"]
            self.assertIn("--fit", argv)
            self.assertEqual(argv[argv.index("--fit") + 1], "on")
            self.assertIn("--flash-attn", argv)
            self.assertEqual(argv[argv.index("--flash-attn") + 1], "on")
            self.assertIn("--kv-unified", argv)
            self.assertEqual(argv[argv.index("--cache-type-k") + 1], "q8_0")
            self.assertEqual(argv[argv.index("--cache-type-v") + 1], "q8_0")
            self.assertIn("--jinja", argv)
            self.assertIn("--reasoning-format", argv)
            self.assertIn("--metrics", argv)
            self.assertIn("--mmproj", argv)
            self.assertEqual(argv[argv.index("--ctx-size") + 1], "65536")
            self.assertNotIn("--fit-ctx", argv)
            self.assertTrue(built["resolved_flags"]["vision"])

            # Fail fast when vision explicitly requested without mmproj on disk
            mm.unlink()
            with self.assertRaises(ValueError):
                cs.build_llama_server_args(
                    model_alias="qwen4-obliteratus-35b",
                    checkpoint_target=str(s1),
                    port=8002,
                    llama_server_bin="/opt/llama-cpp/bin/llama-server",
                    mmproj_path=None,
                    enable_vision=True,
                )

    def test_llama_server_live_props_n_ctx_readback(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            gguf = Path(td) / "model.gguf"
            gguf.write_bytes(b"GGUF-DATA")
            srv, port = _start_mock_upstream_http(engine_kind="llama.cpp", model_id="qwen4-obliteratus-35b", max_model_len=49152)

            class _FakeLlamaProc:
                pid = 888001
                def poll(self) -> None:
                    return None

            def _fake_popen(argv: List[str], **kwargs: Any) -> _FakeLlamaProc:
                stdout_fh = kwargs.get("stdout")
                if stdout_fh:
                    stdout_fh.write("llm_load_tensors: offloaded 24/40 layers to GPU\n")
                    stdout_fh.flush()
                return _FakeLlamaProc()

            try:
                with patch.object(cs.subprocess, "Popen", side_effect=_fake_popen), \
                     patch.object(cs, "_ensure_llama_cpp_installed", return_value="/opt/llama-cpp/bin/llama-server"):
                    slot = cs._default_spawn_llama_server_process_slot(
                        model_alias="qwen4-obliteratus-35b",
                        hf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                        checkpoint_target=str(gguf),
                        port=port,
                        precision="Q4_K_M",
                    )
                self.assertEqual(slot.engine, "llama.cpp")
                self.assertEqual(slot.active_context_length, 49152)
                self.assertEqual(slot.memory_placement, "hybrid_gpu_cpu_offload")
            finally:
                srv.shutdown()
                srv.server_close()


class TestFS015CrossEngineHotSwapAndHTTPContract(unittest.TestCase):
    """4-way cross-engine hot-swapping, HTTP 409/507 guards, SSE/JSON proxy & POST /v1/internal/shutdown."""

    def setUp(self) -> None:
        self.cat = _make_canonical_v2_catalog_payload()

    def test_four_way_cross_engine_hotswap_and_live_http_endpoints(self) -> None:
        srv_vllm, port_vllm = _start_mock_upstream_http(engine_kind="vllm", model_id="qwen4-cyberfrost-35b", max_model_len=131072, reasoning_field="reasoning_content")
        srv_llama, port_llama = _start_mock_upstream_http(engine_kind="llama.cpp", model_id="qwen4-obliteratus-35b", max_model_len=65536, reasoning_field="reasoning")
        spawned_log: List[Tuple[str, str]] = []
        killed_pids: List[int] = []
        shutdown_events: List[Tuple[bool, str]] = []

        def _make_vllm_slot(**kw: Any) -> cs.EngineProcessSlot:
            alias = kw["model_alias"]
            ckpt_t = kw["checkpoint_target"]
            spawned_log.append(("vllm", alias))
            return cs.EngineProcessSlot(
                alias=alias,
                hf_repo_id=kw.get("hf_repo_id") or alias,
                checkpoint_target=ckpt_t,
                checkpoint_id=ckpt_t,
                port=port_vllm,
                process=None,
                pid=7000 + len(spawned_log),
                engine="vllm",
                precision=kw.get("precision") or "NVFP4",
                memory_placement="gpu_with_cpu_ple_offload",
                active_context_length=131072,
                max_model_len=131072,
                resolved_flags={"vision": bool(kw.get("enable_vision", False))},
            )

        def _make_llama_slot(**kw: Any) -> cs.EngineProcessSlot:
            alias = kw["model_alias"]
            ckpt_t = kw["checkpoint_target"]
            spawned_log.append(("llama.cpp", alias))
            return cs.EngineProcessSlot(
                alias=alias,
                hf_repo_id=kw.get("hf_repo_id") or alias,
                checkpoint_target=ckpt_t,
                checkpoint_id=ckpt_t,
                port=port_llama,
                process=None,
                pid=8000 + len(spawned_log),
                engine="llama.cpp",
                precision=kw.get("precision") or "Q4_K_M",
                memory_placement="hybrid_gpu_cpu_offload",
                active_context_length=65536,
                max_model_len=65536,
                resolved_flags={"vision": bool(kw.get("enable_vision", False))},
            )

        def _fake_terminate(slot: Any, **kw: Any) -> Dict[str, Any]:
            if slot is not None:
                killed_pids.append(int(getattr(slot, "pid", 0) or 0))
            return {"terminated": True, "reclaimed": True, "vram_free_gib": 38.0}

        import tempfile
        with tempfile.TemporaryDirectory() as td:
            ckpt_dir = _write_fake_safetensors_dir(Path(td) / "ckpt", has_mtp=True, has_ple=True)
            gguf_path = Path(td) / "oblit.gguf"
            gguf_path.write_bytes(b"GGUF-DATA")

            def _fake_stage(*args: Any, **kw: Any) -> str:
                return str(gguf_path) if kw.get("engine") == "llama.cpp" else str(ckpt_dir)

            engine = cs.BatchedQwen35ServingEngine(
                model=None,
                tokenizer=None,
                total_vram_gb=39.5,
                free_vram_gb=38.0,
                use_vllm_subprocess=True,
                vllm_spawner=_make_vllm_slot,
                llama_spawner=_make_llama_slot,
                gpu_tier="A100",
                compute_capability=(8, 0),
                accelerator_name="NVIDIA A100-SXM4-40GB",
                host_ram_total_gib=77.8,
                host_ram_available_gib=72.0,
                disk_free_gib=150.0,
                catalog_payload=self.cat,
            )
            http_srv = cs.create_openai_http_server(
                engine=engine,
                host="127.0.0.1",
                port=0,
                bearer_token="test-secret-token",
                require_auth=True,
                shutdown_hook=lambda unassign, reason: shutdown_events.append((unassign, reason)),
            )
            http_port = int(http_srv.server_address[1])
            http_thread = threading.Thread(target=http_srv.serve_forever, daemon=True)
            http_thread.start()
            auth_headers = {"Authorization": "Bearer test-secret-token", "Content-Type": "application/json"}

            def _http(method: str, path: str, body: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> Tuple[int, Any]:
                data = json.dumps(body).encode("utf-8") if body is not None else None
                req = urllib.request.Request(f"http://127.0.0.1:{http_port}{path}", data=data, headers=headers or auth_headers, method=method)
                try:
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        raw = resp.read().decode("utf-8")
                        return resp.status, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw)
                except urllib.error.HTTPError as herr:
                    raw = herr.read().decode("utf-8")
                    return herr.code, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw)

            try:
                with patch.object(cs, "stage_checkpoint_to_disk", side_effect=_fake_stage), \
                     patch.object(cs, "_terminate_slot_process_group", side_effect=_fake_terminate), \
                     patch.object(cs, "_invoke_colab_runtime_unassign", return_value=True):
                    # 1. Boot vLLM (qwen4-cyberfrost-35b@NVFP4)
                    st, r1 = _http("POST", "/v1/internal/switch-model", {"model_alias": "qwen4-cyberfrost-35b"})
                    self.assertEqual(st, 200)
                    self.assertEqual(r1["engine"], "vllm")
                    self.assertEqual(r1["active_context_length"], 131072)

                    # 2. vLLM -> vLLM (qwen3.8-27b@Q4)
                    st, r2 = _http("POST", "/v1/internal/switch-model", {"model_alias": "qwen3.8-27b"})
                    self.assertEqual(st, 200)
                    self.assertEqual(r2["engine"], "vllm")

                    # 3. vLLM -> llama.cpp (qwen4-obliteratus-35b auto on A100-40GB)
                    st, r3 = _http("POST", "/v1/internal/switch-model", {"model_alias": "qwen4-obliteratus-35b"})
                    self.assertEqual(st, 200)
                    self.assertEqual(r3["engine"], "llama.cpp")
                    self.assertEqual(r3["memory_placement"], "hybrid_gpu_cpu_offload")
                    self.assertEqual(r3["active_context_length"], 65536)

                    # Verify GET /health & GET /v1/models Contract §3.5 fields
                    st_h, health = _http("GET", "/health")
                    self.assertEqual(st_h, 200)
                    for k in ("status", "loaded", "model", "engine", "slot_engines", "checkpoint_id", "gpu_tier", "compute_capability", "vram_total_gib", "host_ram_total_gib", "active_context_length", "memory_placement", "vision"):
                        self.assertIn(k, health, f"Missing /health Contract §3.5 key: {k}")
                    self.assertEqual(health["engine"], "llama.cpp")
                    self.assertEqual(health["gpu_tier"], "A100")
                    self.assertEqual(health["compute_capability"], "sm_80")
                    self.assertEqual(health["active_context_length"], 65536)

                    st_m, models_resp = _http("GET", "/v1/models")
                    self.assertEqual(st_m, 200)
                    item = models_resp["data"][0]
                    self.assertEqual(item["engine"], "llama.cpp")
                    self.assertEqual(item["memory_placement"], "hybrid_gpu_cpu_offload")
                    self.assertEqual(item["active_context_length"], 65536)

                    # Verify non-stream & SSE streaming proxy through llama.cpp with reasoning <-> reasoning_content parity
                    st_c, chat_resp = _http("POST", "/v1/chat/completions", {"model": "qwen4-obliteratus-35b", "messages": [{"role": "user", "content": "hi"}]})
                    self.assertEqual(st_c, 200)
                    msg = chat_resp["choices"][0]["message"]
                    self.assertEqual(msg["content"], "OK-llama.cpp")
                    self.assertEqual(msg["reasoning_content"], "trace")
                    self.assertEqual(msg["reasoning"], "trace")

                    st_s, sse_txt = _http("POST", "/v1/chat/completions", {"model": "qwen4-obliteratus-35b", "messages": [{"role": "user", "content": "hi"}], "stream": True})
                    self.assertEqual(st_s, 200)
                    self.assertIn("OK-llama.cpp", sse_txt)
                    self.assertIn("[DONE]", sse_txt)

                    # 4. llama.cpp -> llama.cpp (qwen-122b-moe on A100-40GB)
                    st, r4 = _http("POST", "/v1/internal/switch-model", {"model_alias": "qwen-122b-moe"})
                    self.assertEqual(st, 200)
                    self.assertEqual(r4["engine"], "llama.cpp")

                    # 5. llama.cpp -> vLLM (back to qwen4-cyberfrost-35b)
                    st, r5 = _http("POST", "/v1/internal/switch-model", {"model_alias": "qwen4-cyberfrost-35b"})
                    self.assertEqual(st, 200)
                    self.assertEqual(r5["engine"], "vllm")
                    self.assertGreaterEqual(len(killed_pids), 4)

                    # Unauthorized /v1/internal/shutdown must be rejected with 401
                    st_unauth, _ = _http("POST", "/v1/internal/shutdown", {"unassign_runtime": True}, headers={"Content-Type": "application/json"})
                    self.assertEqual(st_unauth, 401)

                    # Authorized /v1/internal/shutdown terminates engine and schedules unassign
                    st_sd, sd_body = _http("POST", "/v1/internal/shutdown", {"unassign_runtime": True, "reason": "test_owner_exit"})
                    self.assertEqual(st_sd, 200)
                    self.assertTrue(sd_body["ok"])
                    self.assertTrue(sd_body["engine_stopped"])
                    self.assertTrue(sd_body["unassign_scheduled"])
                    time.sleep(0.5)
                    self.assertEqual(shutdown_events, [(True, "test_owner_exit")])
            finally:
                try:
                    http_srv.shutdown()
                    http_srv.server_close()
                except Exception:
                    pass
                srv_vllm.shutdown()
                srv_vllm.server_close()
                srv_llama.shutdown()
                srv_llama.server_close()

    def test_concurrent_switch_returns_409_and_vram_reclaim_leak_returns_507(self) -> None:
        engine = cs.BatchedQwen35ServingEngine(
            model=None,
            tokenizer=None,
            total_vram_gb=39.5,
            use_vllm_subprocess=True,
            llama_spawner=lambda **kw: cs.EngineProcessSlot(
                alias=kw["model_alias"], hf_repo_id=kw["hf_repo_id"], checkpoint_target=kw["checkpoint_target"], port=8002, pid=8002, engine="llama.cpp"
            ),
            gpu_tier="A100",
            compute_capability=(8, 0),
            host_ram_total_gib=77.8,
            host_ram_available_gib=72.0,
            disk_free_gib=150.0,
            catalog_payload=self.cat,
        )
        # Hold control lock to force HTTP 409 switch_in_progress
        self.assertTrue(engine._control_lock.acquire(blocking=False))
        try:
            res_409 = engine.switch_model("qwen3.8-27b")
            self.assertFalse(res_409["ok"])
            self.assertEqual(res_409["http_status"], 409)
            self.assertEqual(res_409["code"], "switch_in_progress")
        finally:
            engine._control_lock.release()

        # Simulate stuck VRAM reclamation returning vram_reclaimed=False -> HTTP 507 gpu_vram_reclamation_failed
        fake_existing = cs.EngineProcessSlot(
            alias="qwen3.8-27b",
            hf_repo_id="cyankiwi/Qwen3.8-27B-AWQ-INT4",
            checkpoint_target="/tmp/fake",
            port=8001,
            pid=4242,
            engine="vllm",
        )
        engine.loaded_models["qwen3.8-27b"] = cs.LoadedModelSlot(
            alias="qwen3.8-27b",
            hf_repo_id="/tmp/fake",
            checkpoint_id="/tmp/fake",
            vllm_slot=fake_existing,
            engine="vllm",
        )
        with patch.object(
            cs,
            "_terminate_slot_process_group",
            return_value={"terminated": True, "vram_reclaimed": False, "free_vram_gb": 5.0, "expected_free_vram_gb": 36.0},
        ):
            res_507 = engine.switch_model("qwen4-obliteratus-35b")
        self.assertFalse(res_507["ok"])
        self.assertEqual(res_507["http_status"], 507)
        self.assertEqual(res_507["code"], "gpu_vram_reclamation_failed")


class TestFS015ProvisionerLifecycleAndCells(unittest.TestCase):
    """Cell 1-3 execution, canonical Drive dual lookup, active unassign, fatal sentinel priority & owner shutdown."""

    def setUp(self) -> None:
        self.cat = _make_canonical_v2_catalog_payload()

    def test_cell1_and_cell2_execute_and_unassign_on_impossible_model(self) -> None:
        nb_bytes = pcs._build_headless_drive_notebook_bytes(
            model_alias="massive-400b-impossible",
            gpu_override="A100",
            engine_preference="auto",
            catalog_payload=self.cat,
        )
        nb = json.loads(nb_bytes.decode("utf-8"))
        code_cells = ["".join(c["source"]) for c in nb["cells"] if c.get("cell_type") == "code"]
        c1_src, c2_src = code_cells[0], code_cells[1]

        unassigned = {"called": False}
        fake_colab_mod = types.ModuleType("google.colab")
        fake_rt_mod = types.ModuleType("google.colab.runtime")
        fake_rt_mod.unassign = lambda: unassigned.__setitem__("called", True)  # type: ignore[attr-defined]
        fake_colab_mod.runtime = fake_rt_mod  # type: ignore[attr-defined]

        fake_props = MagicMock(total_memory=int(39.5 * (1024 ** 3)))
        fake_torch = types.ModuleType("torch")
        fake_torch.float16 = "float16"  # type: ignore[attr-defined]
        fake_torch.bfloat16 = "bfloat16"  # type: ignore[attr-defined]
        fake_cuda = MagicMock()
        fake_cuda.is_available.return_value = True
        fake_cuda.get_device_name.return_value = "NVIDIA A100-SXM4-40GB"
        fake_cuda.get_device_properties.return_value = fake_props
        fake_cuda.mem_get_info.return_value = (int(38.0 * (1024 ** 3)), int(39.5 * (1024 ** 3)))
        fake_cuda.get_device_capability.return_value = (8, 0)
        fake_torch.cuda = fake_cuda  # type: ignore[attr-defined]

        ns: Dict[str, Any] = {}
        env_backup = dict(os.environ)
        try:
            with patch.dict(sys.modules, {"google": types.ModuleType("google"), "google.colab": fake_colab_mod, "google.colab.runtime": fake_rt_mod, "torch": fake_torch}):
                # Execute Cell 1 with COLAB_GPU unset so pip isn't invoked, then verify Cell 2 triggers unassign
                os.environ.pop("COLAB_GPU", None)
                os.environ.pop("COLAB_TPU_ADDR", None)
                # Temporarily hide google.colab during Cell 1 pip check so Cell 1 only writes catalog & defines helper
                with patch.dict(sys.modules):
                    sys.modules.pop("google.colab", None)
                    exec(compile(c1_src, "cell1.py", "exec"), ns, ns)
                self.assertIn("PLATODOOM_CATALOG_PAYLOAD", ns)
                self.assertTrue(callable(ns.get("_colab_fail_and_unassign")))
                # Now restore fake google.colab.runtime and execute Cell 2 -> must call runtime.unassign()!
                with patch("time.sleep", return_value=None):
                    with self.assertRaises(RuntimeError) as ctx:
                        exec(compile(c2_src, "cell2.py", "exec"), ns, ns)
                self.assertIn("massive-400b-impossible", str(ctx.exception))
                self.assertTrue(unassigned["called"], "Cell 2 MUST invoke google.colab.runtime.unassign() on impossible model!")
        finally:
            os.environ.clear()
            os.environ.update(env_backup)

    def test_cell3_probes_canonical_platodoom_models_both_repo_and_alias_layouts(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            gdrive_root = Path(td) / "platodoom_models"
            # Stage GGUF under <gdrive_dir>/<model_alias_slug> (platodoom/cache_model.py layout)
            alias_dir = gdrive_root / "qwen4-obliteratus-35b"
            alias_dir.mkdir(parents=True)
            gguf_file = alias_dir / "Qwen4-35B-Q4_K_M.gguf"
            gguf_file.write_bytes(b"GGUF-CACHED-IN-DRIVE")

            env_backup = dict(os.environ)
            try:
                os.environ["PLATODOOM_GDRIVE_MODELS_DIR"] = str(gdrive_root)
                os.environ.pop("COLAB_GPU", None)
                os.environ.pop("COLAB_TPU_ADDR", None)
                c3_src = pcs._build_cell3_dual_source_code("test-slug", "")
                ns: Dict[str, Any] = {"PLATODOOM_CATALOG_PAYLOAD": self.cat, "ACTIVE_ENGINE": "llama.cpp"}
                exec(compile(c3_src, "cell3.py", "exec"), ns, ns)
                dl_fn = ns["download_model_for_colab_cell3"]
                called_hf = {"n": 0}
                def _fail_if_hf(**kw: Any) -> None:
                    called_hf["n"] += 1
                    raise AssertionError("Should reuse Drive cache without hitting HF Hub!")
                resolved = dl_fn(
                    "qwen4-obliteratus-35b",
                    base_dir=str(Path(td) / "ephemeral"),
                    snapshot_download_fn=_fail_if_hf,
                    hf_repo_id_override="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                    engine="llama.cpp",
                    gguf_pattern="*Q4_K_M*.gguf",
                )
                self.assertEqual(Path(resolved), gguf_file)
                self.assertEqual(called_hf["n"], 0)
            finally:
                os.environ.clear()
                os.environ.update(env_backup)

    def test_parse_detected_colab_accelerator_and_fatal_unassign_sentinel(self) -> None:
        out = (
            "Detected GPU: NVIDIA A100-SXM4-40GB "
            "(39.50 GiB VRAM, free=38.90 GiB, tier=A100, sm=sm_80, precision=Q4_K_M, "
            "ram=77.8GB, disk=142.3GB, engine=llama.cpp, placement=hybrid_gpu_cpu_offload)\n"
        )
        parsed = pcs.parse_detected_colab_accelerator(out)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["gpu_tier"], "A100")
        self.assertEqual(parsed["host_ram_total_gib"], 77.8)
        self.assertEqual(parsed["disk_free_gib"], 142.3)
        self.assertEqual(parsed["engine"], "llama.cpp")
        self.assertEqual(parsed["memory_placement"], "hybrid_gpu_cpu_offload")

        sentinel_out = (
            'PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{"stage": "cell2", "reason": "VRAM insufficient for 400B", "unassign_invoked": true}\n'
        )
        fatal = pcs.parse_fatal_unassign_sentinel(sentinel_out)
        self.assertIsNotNone(fatal)
        assert fatal is not None
        self.assertEqual(fatal["stage"], "cell2")
        self.assertTrue(fatal["unassign_invoked"])

    def test_terminate_directory_daemon_calls_remote_shutdown_for_owner_and_skips_for_borrower(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td)
            slug_owner = "platodoom-chat-owner1"
            slug_borrower = "platodoom-chat-borrower1"
            pcs.register_colab_qwen_endpoint(
                "https://fake-colab.ngrok.app/v1",
                metadata={"gpu_role": "owner", "bearer_token": "tok-owner"},
                repo_dir=repo_dir,
                session_slug=slug_owner,
            )
            pcs.register_colab_qwen_endpoint(
                "https://fake-colab.ngrok.app/v1",
                metadata={"gpu_role": "borrower", "bearer_token": "tok-owner"},
                repo_dir=repo_dir,
                session_slug=slug_borrower,
            )
            shutdown_calls: List[Tuple[str, Optional[str]]] = []

            def _fake_remote_sd(ep_url: str, *, bearer_token: Optional[str] = None, **kw: Any) -> Dict[str, Any]:
                shutdown_calls.append((ep_url, bearer_token))
                return {"ok": True, "attempted": True, "http_status": 200}

            with patch.object(pcs, "_request_remote_colab_shutdown", side_effect=_fake_remote_sd):
                res_owner = pcs.terminate_directory_daemon(repo_dir=repo_dir, session_slug=slug_owner, timeout_sec=1.0)
                self.assertTrue(res_owner["ok"])
                self.assertEqual(len(shutdown_calls), 1)
                self.assertEqual(shutdown_calls[0][1], "tok-owner")

                res_borrower = pcs.terminate_directory_daemon(repo_dir=repo_dir, session_slug=slug_borrower, timeout_sec=1.0)
                self.assertTrue(res_borrower["ok"])
                # Borrower MUST NOT call remote /v1/internal/shutdown on the owner's Colab VM!
                self.assertEqual(len(shutdown_calls), 1)

    def test_run_headless_colab_session_parses_fatal_sentinel_before_dialog_errors(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            repo_dir = Path(td)
            fake_driver = MagicMock()
            fake_driver.current_url = "https://colab.research.google.com/drive/abc"
            fake_driver.execute_script.side_effect = [
                True,  # COLAB_RUN_ALL_JS
                {
                    "combinedOutput": (
                        'PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{"stage": "cell2", '
                        '"reason": "Explicit vLLM cannot fit 122B on A100-40GB", "unassign_invoked": true}\n'
                    ),
                    "activeIdx": 1,
                    "completedCount": 1,
                    "kernelState": "disconnected",
                    "cellErrors": [],
                    "dialogErrors": ["Runtime disconnected"],
                    "outageBanners": [],
                    "sessionLimitDialogs": [],
                },
            ]
            fake_webdriver = MagicMock()
            fake_webdriver.Chrome.return_value = fake_driver
            fake_webdriver.ChromeOptions.return_value = MagicMock()
            fake_selenium = types.ModuleType("selenium")
            fake_selenium.webdriver = fake_webdriver  # type: ignore[attr-defined]
            fake_chrome_service_mod = types.ModuleType("selenium.webdriver.chrome.service")
            fake_chrome_service_mod.Service = MagicMock()  # type: ignore[attr-defined]

            with patch.dict(
                sys.modules,
                {
                    "selenium": fake_selenium,
                    "selenium.webdriver": fake_webdriver,
                    "selenium.webdriver.chrome": types.ModuleType("selenium.webdriver.chrome"),
                    "selenium.webdriver.chrome.service": fake_chrome_service_mod,
                },
            ), patch("time.sleep", return_value=None), \
               patch.object(pcs, "_resolve_chromedriver_executable", return_value="/usr/bin/chromedriver"), \
               patch.object(pcs, "_sync_headless_browser_profile", return_value=repo_dir / "prof"):
                with self.assertRaises(RuntimeError) as ctx:
                    pcs.run_headless_colab_session(
                        colab_url="https://colab.research.google.com/drive/abc",
                        repo_dir=repo_dir,
                        session_slug="platodoom-chat-fatal1",
                        model_alias="qwen-122b-moe",
                    )
            msg = str(ctx.exception)
            self.assertIn("Explicit vLLM cannot fit 122B on A100-40GB", msg)
            self.assertNotIn("Colab GPU backend / quota dialog error", msg)


class TestMergedCrossSliceContracts(unittest.TestCase):
    """Merged Slice A + Slice B integration invariants (real catalog SSOT, real release asset filtering, notebook sync)."""

    def test_llama_cpp_release_selector_excludes_cudart_and_prefers_matching_cuda_major(self) -> None:
        releases = [
            {
                "tag_name": "b13435",
                "draft": False,
                "assets": [
                    {
                        "name": "cudart-llama-b13435-bin-ubuntu-cuda-12.8-x64.tar.gz",
                        "browser_download_url": "https://example.invalid/cudart-12.8.tar.gz",
                    },
                    {
                        "name": "cudart-llama-b13435-bin-ubuntu-cuda-13.5-x64.tar.gz",
                        "browser_download_url": "https://example.invalid/cudart-13.5.tar.gz",
                    },
                    {
                        "name": "llama-b13435-bin-ubuntu-cuda-13.5-x64.tar.gz",
                        "browser_download_url": "https://example.invalid/llama-13.5.tar.gz",
                    },
                    {
                        "name": "llama-b13435-bin-ubuntu-cuda-12.8-x64.tar.gz",
                        "browser_download_url": "https://example.invalid/llama-12.8.tar.gz",
                    },
                    {
                        "name": "llama-b13435-bin-ubuntu-vulkan-x64.tar.gz",
                        "browser_download_url": "https://example.invalid/llama-vulkan.tar.gz",
                    },
                ],
            }
        ]
        picks = cs._select_llama_cpp_cuda_release_assets(releases, cuda_ver="12.6")
        self.assertEqual(len(picks), 2)
        # First candidate MUST be the actual CUDA 12.x llama-server archive, NOT cudart-* and NOT cuda-13.5!
        self.assertEqual(picks[0][0], "b13435")
        self.assertEqual(picks[0][1], "https://example.invalid/llama-12.8.tar.gz")
        self.assertEqual(picks[0][2], "https://example.invalid/cudart-12.8.tar.gz")

    def test_slice_a_and_slice_b_routers_agree_on_live_ssot_catalog(self) -> None:
        from platodoom import catalog as plato_catalog

        live_payload = plato_catalog.export_colab_catalog_payload()
        hw_cases = [
            {"gpu_tier": "A100", "vram_total_gib": 39.5, "host_ram_available_gib": 77.8, "disk_free_gib": 195.0},
            {"gpu_tier": "A100-80GB", "vram_total_gib": 79.25, "host_ram_available_gib": 155.5, "disk_free_gib": 195.0},
        ]
        models = [
            "qwen4-35b-official",
            "qwen4-cyberfrost-35b",
            "qwen4-obliteratus-35b",
            "qwen-122b-moe",
            "qwen3.8-27b",
            "qwen-35b-moe",
            "r1-32b",
        ]
        for model in models:
            for hw in hw_cases:
                r_local = plato_catalog.select_engine_and_artifact(
                    model,
                    gpu_tier=hw["gpu_tier"],
                    vram_total_gib=hw["vram_total_gib"],
                    host_ram_avail_gib=hw["host_ram_available_gib"],
                    disk_free_gib=hw["disk_free_gib"],
                    engine_preference="auto",
                )
                r_colab = cs.select_colab_engine_and_artifact(
                    model,
                    hardware=hw,
                    engine_preference="auto",
                    catalog_payload=live_payload,
                )
                self.assertEqual(bool(r_local.get("compatible")), bool(r_colab.get("ok")), (model, hw, r_local, r_colab))
                if r_local.get("compatible"):
                    self.assertEqual(r_local.get("engine"), r_colab.get("engine"), (model, hw))
                    self.assertEqual(r_local.get("selected_precision"), r_colab.get("precision"), (model, hw))
                    self.assertEqual(r_local.get("selected_repo"), r_colab.get("hf_repo_id"), (model, hw))
                    self.assertEqual(r_local.get("memory_placement"), r_colab.get("memory_placement"), (model, hw))

        # Explicitly assert flagship oversized 122B MoE runs via llama.cpp on A100-40GB High-RAM
        r122 = cs.select_colab_engine_and_artifact("qwen-122b-moe", hardware=hw_cases[0], engine_preference="auto", catalog_payload=live_payload)
        self.assertTrue(r122["ok"], r122)
        self.assertEqual(r122["engine"], "llama.cpp")
        self.assertEqual(r122["hf_repo_id"], "unsloth/Qwen3.5-122B-A10B-GGUF")
        self.assertEqual(r122["memory_placement"], "hybrid_gpu_cpu_offload")

    def test_checked_in_notebook_ssot_snapshot_matches_live_catalog_and_has_no_secrets(self) -> None:
        from platodoom import catalog as plato_catalog

        nb_path = Path(__file__).resolve().parents[1] / "notebooks" / "serve_sandcastle_vllm.ipynb"
        nb_txt = nb_path.read_text(encoding="utf-8")
        nb = json.loads(nb_txt)
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        for idx, c in enumerate(code_cells, 1):
            self.assertIsInstance(c["source"], list)
            self.assertGreater(len(c["source"]), 10, f"Cell {idx} must be line-split for clean diffs")

        cell1 = "".join(code_cells[0]["source"])
        nb_payload = None
        for ln in cell1.splitlines():
            if "_PLATODOOM_CATALOG_JSON_STR" in ln and "=" in ln:
                nb_payload = json.loads(ast.literal_eval(ln.split("=", 1)[1].strip()))
                break
        self.assertIsNotNone(nb_payload)
        self.assertEqual(nb_payload, plato_catalog.export_colab_catalog_payload())
        for secret_key in ("NGROK_AUTHTOKEN", "PLATODOOM_HF_TOKEN", "SANDCASTLE_SERVING_TOKEN"):
            self.assertNotIn(f"['{secret_key}'] =", nb_txt)
            self.assertNotIn(f'["{secret_key}"] =', nb_txt)

    def test_fresh_provisioning_mints_shared_bearer_token_before_daemon_spawn(self) -> None:
        import tempfile

        captured: Dict[str, Any] = {}

        def _fake_spawn(**kwargs):
            captured["spawn_token"] = kwargs.get("bearer_token")
            return 42424

        def _fake_wait(**kwargs):
            captured["wait_token"] = kwargs.get("bearer_token")
            return {
                "endpoint_url": "https://example.ngrok-free.app/v1",
                "status": "Online",
                "model": "qwen4-cyberfrost-35b",
                "bearer_token": kwargs.get("bearer_token"),
            }

        with tempfile.TemporaryDirectory() as td:
            with patch.dict(os.environ, {}, clear=False), \
                 patch.object(pcs, "discover_warm_colab_endpoints", return_value=[]), \
                 patch.object(pcs, "is_directory_daemon_alive", return_value=False), \
                 patch.object(pcs, "spawn_directory_keepalive_daemon", side_effect=_fake_spawn), \
                 patch.object(pcs, "wait_for_directory_daemon_endpoint", side_effect=_fake_wait):
                os.environ.pop("PLATODOOM_TUNNEL_TOKEN", None)
                os.environ.pop("SANDCASTLE_VLLM_API_KEY", None)
                rec = pcs.ensure_colab_serving_endpoint(
                    repo_dir=Path(td),
                    auto_provision=True,
                    headless_launch=True,
                    new_gpu=True,
                    allow_cross_registry_warm=False,
                    model_alias="qwen4-cyberfrost-35b",
                    gpu_override="A100",
                    session_slug="fs015-token-mint-test",
                    bearer_token=None,
                )
        self.assertTrue(str(captured.get("spawn_token") or "").startswith("sk-plato-"))
        self.assertEqual(captured.get("spawn_token"), captured.get("wait_token"))
        self.assertEqual(rec.get("bearer_token"), captured.get("spawn_token"))

        # Dynamic Cell 3 label reflects runtime-selected precision variant (NVFP4 instead of default FP8)
        labels = pcs.get_colab_stage_labels(
            model_alias="qwen4-cyberfrost-35b",
            gpu_tier="A100",
            engine_preference="vllm",
            precision_tier="NVFP4",
        )
        self.assertIn("Cyber-Frost-35B-NVFP4", labels["cell_3"])

    def test_async_switch_model_returns_202_and_completes_via_switch_status(self) -> None:
        from http.server import ThreadingHTTPServer

        initial_slot = cs.EngineProcessSlot(
            alias="qwen4-cyberfrost-35b",
            hf_repo_id="Blackfrost-AI/Cyber-Frost-35B-FP8",
            checkpoint_target="/content/models/cf-fp8",
            checkpoint_id="/content/models/cf-fp8",
            engine="vllm",
            memory_placement="gpu_with_cpu_ple_offload",
            precision="FP8",
            host="127.0.0.1",
            port=59881,
            pid=99801,
            pgid=99801,
            process=None,
            max_model_len=1048576,
            active_context_length=1048576,
            healthy=True,
        )

        def _fake_llama_spawner(**kwargs):
            time.sleep(0.15)
            return cs.EngineProcessSlot(
                alias=str(kwargs["model_alias"]),
                hf_repo_id=str(kwargs["hf_repo_id"]),
                checkpoint_target=str(kwargs["checkpoint_target"]),
                checkpoint_id="/content/models/qwen-122b-gguf/Q8_0-00001-of-00004.gguf",
                engine="llama.cpp",
                memory_placement="hybrid_gpu_cpu_offload",
                precision="Q8_0",
                host="127.0.0.1",
                port=59882,
                pid=99802,
                pgid=99802,
                process=None,
                max_model_len=32768,
                active_context_length=32768,
                healthy=True,
            )

        from platodoom import catalog as plato_catalog

        eng = cs.BatchedQwen35ServingEngine(
            model=None,
            tokenizer=None,
            total_vram_gb=79.25,
            free_vram_gb=78.5,
            host_ram_total_gib=155.5,
            host_ram_available_gib=145.0,
            disk_free_gib=195.0,
            gpu_tier="A100-80GB",
            compute_capability=(8, 0),
            accelerator_name="NVIDIA A100-SXM4-80GB",
            initial_vllm_slot=initial_slot,
            llama_spawner=_fake_llama_spawner,
            use_vllm_subprocess=True,
            catalog_payload=plato_catalog.export_colab_catalog_payload(),
        )
        tok = "sk-test-async-switch"
        handler_cls = cs.build_openai_request_handler(eng, bearer_token=tok, require_auth=True)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with patch.object(cs, "_terminate_slot_process_group", return_value={"reclaimed": True, "vram_reclaimed": True}):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/v1/internal/switch-model",
                    data=json.dumps({
                        "model_alias": "qwen-122b-moe",
                        "precision": "Q8_0",
                        "engine_preference": "llama.cpp",
                        "async": True,
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5.0) as resp:
                    self.assertEqual(resp.status, 202)
                    acc = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(acc.get("accepted"))
                self.assertEqual(acc.get("engine"), "llama.cpp")

                # Poll GET /v1/internal/switch-status until succeeded
                final_st = None
                for _ in range(40):
                    sreq = urllib.request.Request(
                        f"http://127.0.0.1:{port}/v1/internal/switch-status",
                        headers={"Authorization": f"Bearer {tok}"},
                        method="GET",
                    )
                    with urllib.request.urlopen(sreq, timeout=5.0) as sresp:
                        self.assertEqual(sresp.status, 200)
                        st = json.loads(sresp.read().decode("utf-8"))
                    if st.get("status") in ("succeeded", "failed"):
                        final_st = st
                        break
                    time.sleep(0.05)
                self.assertIsNotNone(final_st)
                self.assertEqual(final_st["status"], "succeeded", final_st)
                self.assertEqual(final_st["result"]["engine"], "llama.cpp")
                self.assertEqual(final_st["result"]["memory_placement"], "hybrid_gpu_cpu_offload")
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
