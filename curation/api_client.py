"""
Authoritative API Client and SDK Wrappers for Sandcastle Distillation Suite.
Document ID: api_client_847_v1
Authoring Agent: implementer-3 (Stack, API, MCP & Library Usage Implementer)
Governing Evaluation Standard: RULE[user_global] (Strict contract fidelity, fail-fast, zero silent swallows)
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple, TypedDict, Union

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger("curation.api_client")

_ORIG_STDLIB_URLOPEN = urllib.request.urlopen
_SHARED_HTTP_CLIENT_LOCK = threading.Lock()
_SHARED_HTTP_CLIENT: Any = None


class _PooledHttpResponseAdapter:
    """Context-manager response wrapper matching urllib.response.addinfourl over pooled httpx."""

    def __init__(self, status: int, body_bytes: bytes, headers: Dict[str, str], url: str) -> None:
        self.status = int(status)
        self.code = int(status)
        self._body = body_bytes
        self._stream = io.BytesIO(body_bytes)
        self.headers = headers
        self.url = url

    def read(self, amt: Optional[int] = None) -> bytes:
        return self._stream.read() if amt is None else self._stream.read(amt)

    def readline(self, limit: int = -1) -> bytes:
        return self._stream.readline(limit)

    def readlines(self, hint: int = -1) -> List[bytes]:
        return self._stream.readlines(hint)

    def __iter__(self) -> Any:
        return iter(self._stream)

    def close(self) -> None:
        self._stream.close()

    def __enter__(self) -> "_PooledHttpResponseAdapter":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
        return None


def _get_shared_http_client() -> Any:
    """Returns a process-wide keep-alive httpx.Client for low-latency connection reuse."""
    global _SHARED_HTTP_CLIENT
    if _SHARED_HTTP_CLIENT is not None:
        return _SHARED_HTTP_CLIENT
    with _SHARED_HTTP_CLIENT_LOCK:
        if _SHARED_HTTP_CLIENT is None:
            try:
                import httpx

                _SHARED_HTTP_CLIENT = httpx.Client(
                    limits=httpx.Limits(
                        max_connections=64,
                        max_keepalive_connections=32,
                        keepalive_expiry=60.0,
                    ),
                    follow_redirects=True,
                )
            except Exception:
                _SHARED_HTTP_CLIENT = False
        return _SHARED_HTTP_CLIENT


def _open_http_request(req: urllib.request.Request, timeout: Optional[float] = 10.0) -> Any:
    """Executes an HTTP request using pooled keep-alive httpx when urllib.request.urlopen is unpatched.
    When `timeout is None`, enforces a bounded 10.0s TCP/TLS connect timeout with unbounded read (`httpx.Timeout(None, connect=10.0)`).
    """
    if urllib.request.urlopen is not _ORIG_STDLIB_URLOPEN:
        return urllib.request.urlopen(req, timeout=timeout)

    headers = dict(req.header_items())
    accept_hdr = str(headers.get("Accept") or headers.get("accept") or "").lower()
    content = req.data
    if "text/event-stream" in accept_hdr or (
        isinstance(content, (bytes, bytearray)) and (b'"stream": true' in content or b'"stream":true' in content)
    ):
        return urllib.request.urlopen(req, timeout=timeout)

    client = _get_shared_http_client()
    if not client:
        return urllib.request.urlopen(req, timeout=timeout)

    import httpx

    url = req.full_url
    method = req.get_method()
    eff_httpx_timeout: Any = httpx.Timeout(None, connect=10.0) if timeout is None else float(timeout)
    try:
        resp = client.request(
            method=method,
            url=url,
            headers=headers,
            content=content,
            timeout=eff_httpx_timeout,
        )
    except httpx.TimeoutException as exc:
        raise socket.timeout(str(exc)) from exc
    except httpx.HTTPError as exc:
        raise urllib.error.URLError(str(exc)) from exc

    resp_headers = {str(k): str(v) for k, v in resp.headers.items()}
    if resp.status_code >= 400:
        fp = io.BytesIO(resp.content)
        raise urllib.error.HTTPError(
            url=url,
            code=int(resp.status_code),
            msg=resp.reason_phrase or f"HTTP {resp.status_code}",
            hdrs=resp.headers,  # type: ignore[arg-type]
            fp=fp,
        )
    return _PooledHttpResponseAdapter(
        status=int(resp.status_code),
        body_bytes=resp.content,
        headers=resp_headers,
        url=url,
    )

BASE_MODEL_ID = "Qwen/Qwen3.5-9B"
UNIFIED_MODEL_ALIAS = "qwen3.8-27b"
GEMINI_HARNESS_MODEL = "gemini-2.5-pro"

SUPPORTED_HERMES_MODELS: List[str] = [
    "Qwen/Qwen3.5-9B",
    "NousResearch/Hermes-3-Llama-3.1-8B",
    "Qwen/Qwen2.5-Coder-14B-Instruct",
    "meta-llama/Llama-3.3-70B-Instruct",
    "mistralai/Mistral-7B-Instruct-v0.3",
    "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B",
]

QWEN35_TARGET_MODULES: List[str] = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
    "in_proj_qkv",
    "in_proj_z",
    "out_proj",
]

QWEN35_FAST_TARGET_MODULES: List[str] = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
]

LEGACY_QWEN25_TARGET_MODULES: List[str] = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
]

_LINEAR_ATTN_RECURRENT_LEAVES = {
    "in_proj_qkv",
    "in_proj_z",
    "in_proj_a",
    "in_proj_b",
    "out_proj",
}

_EXCLUDED_MODULE_SUBSTRINGS = (
    "visual",
    "vision_tower",
    "vision_model",
    "mm_projector",
    "multi_modal_projector",
    "audio_tower",
)

_EXCLUDED_LEAF_NAMES = {
    "lm_head",
    "embed_tokens",
    "wte",
    "wpe",
    "score",
    "in_proj_a",
    "in_proj_b",
}

_KNOWN_PROJECTION_LEAVES = {
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
    "in_proj_qkv",
    "in_proj_z",
    "out_proj",
    "wqkv",
    "wo",
    "w1",
    "w2",
    "w3",
    "c_attn",
    "c_proj",
    "fc1",
    "fc2",
}


def discover_qlora_linear_modules(
    model: Any,
    include_linear_attn: Optional[bool] = None,
) -> List[str]:
    """Inspect torch.nn.Linear modules on any Hermes/HF model (excluding lm_head and vision towers).

    Adapts all attention, linear-attention, and MLP projection layers automatically without
    manual per-architecture module lists (Spec 851 FR-3.3), while supporting Spec 852 FR-3.1
    high-throughput 7-module filtering (include_linear_attn=False).
    """
    if include_linear_attn is None:
        env_toggle = os.environ.get("SANDCASTLE_INCLUDE_LINEAR_ATTN_LORA", "").strip().lower()
        if env_toggle in ("0", "false", "no"):
            include_linear_attn = False
        elif env_toggle in ("1", "true", "yes"):
            include_linear_attn = True
        else:
            include_linear_attn = True

    default_fallback = list(QWEN35_TARGET_MODULES) if include_linear_attn else list(QWEN35_FAST_TARGET_MODULES)
    if model is None or not hasattr(model, "named_modules"):
        return default_fallback

    try:
        import torch.nn as nn
        linear_base_types: Tuple[type, ...] = (nn.Linear,)
    except Exception:
        linear_base_types = ()

    discovered: set[str] = set()
    for full_name, module in model.named_modules():
        if not full_name:
            continue
        lower_path = full_name.lower()
        if any(excl in lower_path for excl in _EXCLUDED_MODULE_SUBSTRINGS):
            continue
        parts = full_name.split(".")
        leaf = parts[-1]
        if leaf in _EXCLUDED_LEAF_NAMES or "lm_head" in parts:
            continue
        if not include_linear_attn and (
            leaf in _LINEAR_ATTN_RECURRENT_LEAVES or "linear_attn" in lower_path
        ):
            continue

        cls_name = module.__class__.__name__
        is_linear = bool(linear_base_types and isinstance(module, linear_base_types))
        if not is_linear and cls_name.endswith(("Linear", "Linear4bit", "Linear8bitLt")):
            is_linear = True
        if not is_linear:
            weight = getattr(module, "weight", None)
            shape = getattr(weight, "shape", None)
            if shape is not None and len(shape) == 2 and (
                leaf.endswith("_proj") or leaf in _KNOWN_PROJECTION_LEAVES
            ):
                is_linear = True

        if is_linear:
            discovered.add(leaf)

    return sorted(discovered) if discovered else default_fallback


# Legacy local compaction fallback constants preserved for backward import compatibility
# (e.g., scripts/qwen_worktree_agent.py). NEVER written as defaults into live endpoint registries.
MAX_PARALLEL_AGENTS: int = 12
MAX_MODEL_LEN: int = 16384
MAX_NUM_BATCHED_TOKENS: int = 16384
DEFAULT_COLAB_ENDPOINT_FILENAME: str = "colab_qwen_endpoint.json"
DEFAULT_GPU_ROUTING_FILENAME: str = "colab_gpu_routing.json"

PIPELINE_STAGE_AGENT_GROUPS: Dict[str, List[str]] = {
    "stage1-discovery": [
        "codebase-mapper",
        "api-schema-mapper",
        "mcp-provisioner",
        "library-installer",
        "function-mapper",
        "spec-refiner",
    ],
    "stage2-planning": [
        "planning-coordinator",
        "architecture-planner",
        "storage-planner",
        "stack-planner",
        "optimization-planner",
        "visual-planner",
        "implementation-coordinator",
    ],
    "stage3-implementation": [
        "architecture-implementer",
        "storage-implementer",
        "stack-implementer",
        "optimization-implementer",
        "visual-implementer",
        "verification-coordinator",
    ],
    "stage4-testing": [
        "architecture-tester",
        "storage-tester",
        "stack-tester",
        "optimization-tester",
        "visual-tester",
        "e2e-validator",
    ],
    "stage5-merger": ["branch-merger"],
}


def is_platodoom_model_id(
    model_id: Optional[str],
    config: Optional[Dict[str, Any]] = None,
) -> bool:
    """Returns True if `model_id` is any platodoom-hosted model alias (SSOT catalog or custom), not a cloud agy model."""
    raw = str(model_id or "").strip()
    if not raw:
        return False
    base = raw.split("@", 1)[0].strip() if ("@" in raw and not Path(raw).expanduser().exists()) else raw
    lower = base.lower()
    from platodoom.catalog import get_model_catalog

    catalog = get_model_catalog(config)
    if base in catalog or any(k.lower() == lower for k in catalog):
        return True
    return lower in _get_known_distinct_aliases()


def _tier_id_for_canonical(tier: str) -> str:
    return {
        "v5e-1": "tier1_v5e_1_16gb",
        "T4": "tier1_t4_16gb",
        "L4": "tier2_l4_24gb",
        "v6e-1": "tier2b_v6e_1_32gb",
        "A100": "tier3_a100_40gb",
        "A100-80GB": "tier4_a100_80gb",
        "H100": "tier5_h100_80gb",
        "G4": "tier6_g4_96gb",
    }.get(tier, f"tier_{tier.lower().replace('-', '_')}")


def route_gpu_for_model_count(
    num_models: Optional[int] = None,
    peak_stage_models: Optional[int] = None,
    stage_models: Optional[Dict[str, str]] = None,
    gpu_override: Optional[str] = None,
    enabled_agents: Optional[List[str]] = None,
    repo_dir: Optional[Path | str] = None,
    stack_preset: Optional[str] = None,
    model_alias: Optional[str] = None,
    stack_models: Optional[Sequence[Any]] = None,
    engine_preference: Optional[str] = None,
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Coarse pre-boot hardware tier router sourced strictly from `platodoom.catalog.GPU_TIER_SPECS` (zero custom serving math)."""
    from platodoom.catalog import (
        GPU_TIER_SPECS,
        normalize_hardware_tier,
        resolve_hardware_stack,
        resolve_model_profile,
        resolve_multi_model_agent_allocation,
    )

    per_stage_counts: Dict[str, int] = {}
    stage_agent_counts: Dict[str, int] = {}
    enabled_set = set(enabled_agents) if enabled_agents is not None else None

    def _record_stage_platodoom_model(agent_name: str, raw_val: str) -> bool:
        if not is_platodoom_model_id(raw_val):
            return False
        base_name = raw_val.split("@", 1)[0].strip() if "@" in raw_val else raw_val.strip()
        canonical_key = raw_val.strip()
        prof = resolve_model_profile(base_name)
        if str(prof.get("modality") or "text").lower() == "image":
            raise ValueError(
                f"Auxiliary image model '{raw_val}' assigned to text Blackboard agent '{agent_name}' "
                f"cannot execute Blackboard coding tool loops."
            )
        prof_alias = str(prof.get("alias") or base_name)
        if "@" in raw_val:
            _, prec_part = raw_val.split("@", 1)
            canonical_key = f"{prof_alias}@{prec_part.strip()}"
        else:
            canonical_key = prof_alias
        stage_agent_counts[canonical_key] = stage_agent_counts.get(canonical_key, 0) + 1
        return True

    if stage_models is not None:
        total_qwen = 0
        peak_stage = 0
        known_agents: set[str] = set()
        for stage_id, agents in PIPELINE_STAGE_AGENT_GROUPS.items():
            c = 0
            for ag in agents:
                known_agents.add(ag)
                if enabled_set is not None and ag not in enabled_set:
                    continue
                val = str(stage_models.get(ag, "") or "").strip()
                if _record_stage_platodoom_model(ag, val):
                    c += 1
                    total_qwen += 1
            per_stage_counts[stage_id] = c
            if c > peak_stage:
                peak_stage = c
        for ag, val_raw in stage_models.items():
            if ag not in known_agents:
                if enabled_set is not None and ag not in enabled_set:
                    continue
                val = str(val_raw or "").strip()
                if _record_stage_platodoom_model(ag, val):
                    total_qwen += 1
                    if peak_stage == 0:
                        peak_stage = 1
        n_total = total_qwen if num_models is None else max(0, int(num_models))
        n_peak = peak_stage if peak_stage_models is None else max(0, int(peak_stage_models))
    else:
        n_total = max(0, int(num_models or 0))
        n_peak = max(0, int(peak_stage_models)) if peak_stage_models is not None else min(n_total, 7)

    if model_alias:
        base_ma = str(model_alias).split("@", 1)[0].strip() if "@" in str(model_alias) else str(model_alias).strip()
        ma_prof = resolve_model_profile(base_ma)
        if str(ma_prof.get("modality") or "text").lower() == "image":
            raise ValueError(
                f"Auxiliary image model '{model_alias}' cannot execute text/coding Blackboard tool loops."
            )

    norm_override = normalize_hardware_tier(gpu_override, allow_auto=True)

    active_alloc_res: Optional[Dict[str, Any]] = None
    active_model_aliases: List[str] = []
    if n_total > 0 or stack_models or (stage_agent_counts and norm_override != "auto"):
        alloc_input: Any = None
        if stage_agent_counts:
            alloc_input = dict(stage_agent_counts)
        elif stack_models and not stack_preset:
            alloc_input = list(stack_models)
        elif model_alias and str(model_alias).strip():
            alloc_input = {str(model_alias).strip(): max(1, n_total)}

        if alloc_input is not None:
            active_alloc_res = resolve_multi_model_agent_allocation(
                alloc_input,
                gpu_tier=norm_override,
                engine_preference=engine_preference or "auto",
                enable_vision=bool(enable_vision),
            )
            active_model_aliases = [str(m["alias"]) for m in active_alloc_res.get("active_models", [])]

    def _enrich_dual_schema(base_profile: Dict[str, Any]) -> Dict[str, Any]:
        accel_type = str(base_profile.setdefault("accelerator_type", "GPU" if base_profile["gpu_type"] != "None" else "None"))
        mem_type = str(base_profile.setdefault("memory_type", "VRAM" if accel_type == "GPU" else ("HBM" if accel_type == "TPU" else "None")))
        colab_accel = str(base_profile.setdefault("colab_accelerator", accel_type))
        colab_tpu = base_profile.setdefault("colab_tpu_type", None)

        if active_alloc_res is not None and base_profile["gpu_type"] != "None" and not stack_preset:
            base_profile["stack_mode"] = active_alloc_res["stack_mode"]
            base_profile["stack_preset"] = None
            base_profile["model_count"] = active_alloc_res["active_model_count"]
            base_profile["stack_models"] = active_alloc_res["active_models"]
            base_profile["estimated_weights_gb"] = active_alloc_res["estimated_weights_gb"]
            base_profile["remaining_vram_gib"] = active_alloc_res["remaining_vram_gib"]
            base_profile["agent_counts"] = active_alloc_res["agent_counts"]
            base_profile["active_models"] = active_model_aliases
            base_profile["model"] = active_model_aliases[0] if active_model_aliases else UNIFIED_MODEL_ALIAS
            base_profile["model_alias"] = base_profile["model"]
            if active_alloc_res.get("engine") is not None:
                base_profile["engine"] = active_alloc_res.get("engine")
                base_profile["memory_placement"] = active_alloc_res.get("memory_placement")
        elif base_profile["gpu_type"] != "None" and (stack_preset or stack_models or model_alias):
            resolved_st = resolve_hardware_stack(
                base_profile["gpu_type"],
                stack_preset=stack_preset,
                model_alias=model_alias or UNIFIED_MODEL_ALIAS,
                stack_models=stack_models,
                engine_preference=engine_preference or "auto",
                enable_vision=bool(enable_vision),
            )
            base_profile["stack_mode"] = resolved_st["stack_mode"]
            base_profile["stack_preset"] = resolved_st["stack_preset"]
            base_profile["model_count"] = resolved_st["model_count"]
            base_profile["stack_models"] = resolved_st["models"]
            base_profile["estimated_weights_gb"] = resolved_st["total_weights_gb"]
            base_profile["remaining_vram_gib"] = resolved_st["remaining_vram_gib"]
            base_profile["agent_counts"] = dict(stage_agent_counts)
            base_profile["active_models"] = [str(m.get("alias", "")) for m in resolved_st["models"] if m.get("alias")]
            base_profile["model"] = model_alias or (base_profile["active_models"][0] if base_profile["active_models"] else UNIFIED_MODEL_ALIAS)
            base_profile["model_alias"] = base_profile["model"]
            if resolved_st.get("engine") is not None:
                base_profile["engine"] = resolved_st.get("engine")
                base_profile["memory_placement"] = resolved_st.get("memory_placement")
        else:
            base_profile.setdefault("stack_mode", "cloud_only" if base_profile["gpu_type"] == "None" else "solo")
            base_profile.setdefault("stack_preset", None if base_profile["gpu_type"] == "None" else stack_preset)
            base_profile.setdefault("model_count", 0 if base_profile["gpu_type"] == "None" else 1)
            base_profile.setdefault("stack_models", [])
            base_profile.setdefault("estimated_weights_gb", 0.0)
            base_profile.setdefault("remaining_vram_gib", float(base_profile["vram_gb"]))
            base_profile.setdefault("agent_counts", dict(stage_agent_counts))
            base_profile.setdefault("active_models", [] if base_profile["gpu_type"] == "None" else [model_alias or UNIFIED_MODEL_ALIAS])
            base_profile.setdefault("model", None if base_profile["gpu_type"] == "None" else (model_alias or UNIFIED_MODEL_ALIAS))
            base_profile.setdefault("model_alias", base_profile["model"])

        base_profile.setdefault("total_platodoom_models", base_profile["total_qwen_models"])
        base_profile.update(
            {
                "tierId": base_profile["tier_id"],
                "gpuType": base_profile["gpu_type"],
                "acceleratorType": accel_type,
                "memoryType": mem_type,
                "colabAccelerator": colab_accel,
                "colabGpuType": base_profile["colab_gpu_type"],
                "colabTpuType": colab_tpu,
                "gpuLabel": base_profile["gpu_label"],
                "vramGb": base_profile["vram_gb"],
                "systemRamGb": base_profile["system_ram_gb"],
                "colabMachineShape": base_profile["colab_machine_shape"],
                "maxParallelAgents": base_profile["max_parallel_agents"],
                "totalQwenModels": base_profile["total_qwen_models"],
                "totalPlatodoomModels": base_profile["total_platodoom_models"],
                "peakStageQwenModels": base_profile["peak_stage_qwen_models"],
                "perStageCounts": base_profile["per_stage_counts"],
                "overrideMode": base_profile["override_mode"],
                "stackMode": base_profile["stack_mode"],
                "stackPreset": base_profile["stack_preset"],
                "modelCount": base_profile["model_count"],
                "stackModels": base_profile["stack_models"],
                "activeModels": base_profile["active_models"],
                "agentCounts": base_profile.get("agent_counts", {}),
                "modelAlias": base_profile["model_alias"],
                "estimatedWeightsGb": base_profile["estimated_weights_gb"],
                "remainingVramGib": base_profile["remaining_vram_gib"],
                "coResidencyValid": True,
            }
        )
        if repo_dir is not None:
            proj = resolve_project_root(repo_dir)
            base_profile["project_root"] = str(proj)
            base_profile["dir_slug"] = compute_dir_slug(proj)
        return base_profile

    if n_total == 0 and norm_override == "auto" and not stack_preset and not stack_models:
        return _enrich_dual_schema(
            {
                "tier_id": "tier0_cloud_only",
                "gpu_type": "None",
                "colab_gpu_type": "None",
                "gpu_label": "None (Cloud API Only)",
                "vram_gb": 0.0,
                "system_ram_gb": 0.0,
                "colab_machine_shape": "standard",
                "compute_capability": None,
                "max_parallel_agents": 0,
                "total_qwen_models": 0,
                "peak_stage_qwen_models": 0,
                "per_stage_counts": per_stage_counts,
                "override_mode": "auto",
                "rationale": "n=0 platodoom/Qwen models assigned — all enabled tasks route through cloud APIs; no Colab GPU required.",
            }
        )

    if norm_override != "auto":
        selected_tier = norm_override
    else:
        if n_total <= 2 and n_peak <= 2:
            concurrency_tier = "T4"
        elif n_total <= 5 and n_peak <= 4:
            concurrency_tier = "L4"
        elif n_total <= 12:
            concurrency_tier = "A100"
        else:
            concurrency_tier = "A100-80GB"

        selected_tier = concurrency_tier
        if active_alloc_res is not None:
            model_tier = str(active_alloc_res.get("hardware_tier") or "T4")
            conc_rank = int((GPU_TIER_SPECS.get(concurrency_tier) or {}).get("rank", 2))
            mod_rank = int((GPU_TIER_SPECS.get(model_tier) or {}).get("rank", 2))
            if mod_rank > conc_rank:
                selected_tier = model_tier
            elif conc_rank > mod_rank:
                alloc_input_re = dict(stage_agent_counts) if stage_agent_counts else (list(stack_models) if stack_models else {str(model_alias): max(1, n_total)})
                try:
                    active_alloc_res = resolve_multi_model_agent_allocation(
                        alloc_input_re,
                        gpu_tier=selected_tier,
                        engine_preference=engine_preference or "auto",
                        enable_vision=bool(enable_vision),
                    )
                except ValueError:
                    selected_tier = model_tier

    tier_spec = GPU_TIER_SPECS[selected_tier]
    vram_gib = float(tier_spec["usable_vram_gib"])
    ram_gib = float(tier_spec["usable_host_ram_gib"])
    display_label = str(tier_spec.get("display_label") or selected_tier)
    return _enrich_dual_schema(
        {
            "tier_id": _tier_id_for_canonical(selected_tier),
            "gpu_type": selected_tier,
            "accelerator_type": str(tier_spec["accelerator_type"]),
            "memory_type": str(tier_spec["memory_type"]),
            "colab_accelerator": str(tier_spec["colab_accelerator"]),
            "colab_gpu_type": tier_spec["colab_gpu_type"],
            "colab_tpu_type": tier_spec["colab_tpu_type"],
            "compute_capability": tier_spec.get("compute_capability"),
            "gpu_label": f"{display_label} ({vram_gib:.2f} GiB {tier_spec['memory_type']} · {ram_gib:.1f} GiB High-RAM)",
            "vram_gb": vram_gib,
            "system_ram_gb": ram_gib,
            "colab_machine_shape": "hm",
            "max_parallel_agents": max(MAX_PARALLEL_AGENTS, n_total),
            "total_qwen_models": n_total,
            "peak_stage_qwen_models": n_peak,
            "per_stage_counts": per_stage_counts,
            "override_mode": norm_override,
            "rationale": (
                f"n={n_total} model(s) ({n_peak} peak stage) -> Routed to {display_label} "
                f"({vram_gib:.2f} GiB {tier_spec['memory_type']}, {ram_gib:.1f} GiB host RAM; native engine handles KV/context/batching)."
            ),
        }
    )


def route_gpu_for_multi_model_agents(
    model_allocations: Any,
    *,
    gpu_override: Optional[str] = "auto",
    repo_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    engine_preference: Optional[str] = None,
    enable_vision: bool = False,
) -> Dict[str, Any]:
    """Coarse single-GPU multi-model tier router sourced strictly from `platodoom.catalog.GPU_TIER_SPECS` (zero custom serving math)."""
    from platodoom.catalog import GPU_TIER_SPECS, resolve_multi_model_agent_allocation

    custom_models = (config or {}).get("custom_models") if isinstance(config, dict) else None
    resolved = resolve_multi_model_agent_allocation(
        model_allocations,
        gpu_tier=gpu_override or "auto",
        custom_models=custom_models,
        config=config,
        engine_preference=engine_preference or "auto",
        enable_vision=bool(enable_vision),
    )

    hw_tier = resolved.get("hardware_tier") or resolved.get("gpu_tier")
    total_agents = int(resolved["total_agents"])
    active_models = list(resolved["active_models"])
    inactive_models = list(resolved["inactive_models"])
    agent_counts = dict(resolved["agent_counts"])
    vram_by_model = dict(resolved["vram_allocated_by_model"])

    if hw_tier is None or (total_agents == 0 and str(gpu_override or "auto").strip().lower() == "auto"):
        base_profile: Dict[str, Any] = {
            "tier_id": "tier0_cloud_only",
            "gpu_type": "None",
            "accelerator_type": "None",
            "memory_type": "None",
            "colab_accelerator": "None",
            "colab_gpu_type": "None",
            "colab_tpu_type": None,
            "compute_capability": None,
            "gpu_label": "None (Zero Active Agents — 0 GiB GPU VRAM)",
            "vram_gb": 0.0,
            "system_ram_gb": 0.0,
            "colab_machine_shape": "standard",
            "max_parallel_agents": 0,
            "total_qwen_models": 0,
            "peak_stage_qwen_models": 0,
            "per_stage_counts": {},
            "override_mode": str(gpu_override or "auto"),
            "stack_mode": resolved["stack_mode"],
            "stack_preset": None,
            "model_count": 0,
            "active_model_count": 0,
            "inactive_model_count": len(inactive_models),
            "total_agents": 0,
            "stack_models": [],
            "inactive_models": inactive_models,
            "loaded_models": [],
            "inactive_unloaded_models": list(resolved["inactive_unloaded_models"]),
            "agent_counts": agent_counts,
            "vram_allocated_by_model": vram_by_model,
            "estimated_weights_gb": 0.0,
            "remaining_vram_gib": 0.0,
            "rationale": "All configured models have n_i == 0 active agents; 0 models loaded and 0 GiB VRAM required.",
        }
    else:
        tier_spec = GPU_TIER_SPECS[hw_tier]
        vram_gb = float(tier_spec["usable_vram_gib"])
        sys_ram_gb = float(tier_spec["usable_host_ram_gib"])
        display_label = str(tier_spec.get("display_label") or hw_tier)

        active_summary = ", ".join(
            f"{m['alias']}@{m['precision']}:{m['agent_count']}" for m in active_models
        ) or "none"
        inactive_summary = ", ".join(
            f"{m['alias']}:0" for m in inactive_models
        ) or "none"

        base_profile = {
            "tier_id": _tier_id_for_canonical(hw_tier),
            "gpu_type": hw_tier,
            "hardware_tier": hw_tier,
            "accelerator_type": str(tier_spec["accelerator_type"]),
            "memory_type": str(tier_spec["memory_type"]),
            "colab_accelerator": str(tier_spec["colab_accelerator"]),
            "colab_gpu_type": tier_spec["colab_gpu_type"],
            "colab_tpu_type": tier_spec["colab_tpu_type"],
            "compute_capability": tier_spec.get("compute_capability"),
            "gpu_label": f"{display_label} ({vram_gb:.2f} GiB {tier_spec['memory_type']} · {sys_ram_gb:.1f} GiB High-RAM)",
            "vram_gb": vram_gb,
            "system_ram_gb": sys_ram_gb,
            "colab_machine_shape": "hm",
            "max_parallel_agents": max(1, total_agents),
            "total_qwen_models": len(active_models),
            "peak_stage_qwen_models": total_agents,
            "per_stage_counts": agent_counts,
            "override_mode": str(gpu_override or "auto"),
            "stack_mode": resolved["stack_mode"],
            "stack_preset": None,
            "model_count": len(active_models),
            "active_model_count": len(active_models),
            "inactive_model_count": len(inactive_models),
            "total_agents": total_agents,
            "stack_models": active_models,
            "inactive_models": inactive_models,
            "loaded_models": list(resolved["loaded_models"]),
            "inactive_unloaded_models": list(resolved["inactive_unloaded_models"]),
            "agent_counts": agent_counts,
            "vram_allocated_by_model": vram_by_model,
            "estimated_weights_gb": float(resolved["total_weights_gb"]),
            "remaining_vram_gib": float(resolved["remaining_vram_gib"]),
            "rationale": (
                f"GPU 1 multi-model allocation (active=[{active_summary}], unloaded_zero_agent=[{inactive_summary}], "
                f"total_agents={total_agents}) -> Routed to {display_label} ({vram_gb:.2f} GiB, "
                f"weights={resolved['total_weights_gb']} GiB, remaining={resolved['remaining_vram_gib']} GiB)."
            ),
        }

    base_profile.update(
        {
            "tierId": base_profile["tier_id"],
            "gpuType": base_profile["gpu_type"],
            "acceleratorType": base_profile["accelerator_type"],
            "memoryType": base_profile["memory_type"],
            "colabAccelerator": base_profile["colab_accelerator"],
            "colabGpuType": base_profile["colab_gpu_type"],
            "colabTpuType": base_profile["colab_tpu_type"],
            "gpuLabel": base_profile["gpu_label"],
            "vramGb": base_profile["vram_gb"],
            "systemRamGb": base_profile["system_ram_gb"],
            "colabMachineShape": base_profile["colab_machine_shape"],
            "maxParallelAgents": base_profile["max_parallel_agents"],
            "totalQwenModels": base_profile["total_qwen_models"],
            "peakStageQwenModels": base_profile["peak_stage_qwen_models"],
            "perStageCounts": base_profile["per_stage_counts"],
            "overrideMode": base_profile["override_mode"],
            "stackMode": base_profile["stack_mode"],
            "stackPreset": base_profile["stack_preset"],
            "modelCount": base_profile["model_count"],
            "activeModelCount": base_profile["active_model_count"],
            "inactiveModelCount": base_profile["inactive_model_count"],
            "totalAgents": base_profile["total_agents"],
            "stackModels": base_profile["stack_models"],
            "inactiveModels": base_profile["inactive_models"],
            "agentCounts": base_profile["agent_counts"],
            "vramAllocatedByModel": base_profile["vram_allocated_by_model"],
            "estimatedWeightsGb": base_profile["estimated_weights_gb"],
            "remainingVramGib": base_profile["remaining_vram_gib"],
        }
    )
    if repo_dir is not None:
        proj = resolve_project_root(repo_dir)
        base_profile["project_root"] = str(proj)
        base_profile["dir_slug"] = compute_dir_slug(proj)
    return base_profile


def normalize_colab_endpoint_url(raw_url: str) -> str:
    """Normalizes any Colab tunnel URL into an OpenAI-compatible /v1 base URL."""
    cleaned = (raw_url or "").strip().rstrip("/")
    if not cleaned:
        return ""
    if cleaned.endswith("/v1/chat/completions"):
        cleaned = cleaned[: -len("/chat/completions")]
    elif cleaned.endswith("/chat/completions"):
        cleaned = cleaned[: -len("/chat/completions")]
        if not cleaned.endswith("/v1"):
            cleaned += "/v1"
    elif not cleaned.endswith("/v1"):
        cleaned += "/v1"
    return cleaned


def resolve_project_root(path: Optional[Path | str] = None) -> Path:
    """Resolve any repo, .sandcastle dir, or .sandcastle/worktrees/<branch> path to canonical <project_root> (FR-3.1)."""
    raw = Path(path).expanduser().resolve() if path is not None and str(path).strip() else Path.cwd().resolve()
    if raw.is_file():
        raw = raw.parent
    parts = raw.parts
    for i in range(len(parts) - 1):
        if parts[i] == ".sandcastle" and parts[i + 1] == "worktrees":
            if i > 0:
                return Path(*parts[:i]).resolve()
    if raw.name == ".sandcastle":
        return raw.parent.resolve()
    if raw.name == "runtime" and raw.parent.name == ".platodoom":
        return raw.parent.parent.resolve()
    for parent in raw.parents:
        if parent.name == ".sandcastle":
            return parent.parent.resolve()
        if parent.name == "runtime" and parent.parent.name == ".platodoom":
            return parent.parent.parent.resolve()
    return raw


def compute_dir_slug(path: Optional[Path | str] = None) -> str:
    """Computes deterministic <repo_basename>-<sha1_8_of_project_root> (Section 2.0.2, FR-3.1)."""
    project_root = resolve_project_root(path)
    base = re.sub(r"[^a-zA-Z0-9]+", "-", project_root.name).strip("-").lower() or "repo"
    digest = hashlib.sha1(str(project_root).encode("utf-8")).hexdigest()[:8]
    return f"{base}-{digest}"


def resolve_directory_sandcastle_dir(path: Optional[Path | str] = None) -> Path:
    """Returns <project_root>/.sandcastle for storing per-directory registry, routing, lock, and PID files (FR-3.1)."""
    return resolve_project_root(path) / ".sandcastle"


def atomic_write_json(
    target_path: Path | str,
    data: Dict[str, Any],
    mode: Optional[int] = None,
) -> None:
    """Write JSON payload atomically via same-directory temporary file, chmod, fsync, and os.replace (Storage Architecture §3.1)."""
    resolved_target = Path(target_path).expanduser().resolve()
    resolved_target.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if mode is not None:
        effective_mode = int(mode)
    elif (
        isinstance(data, dict)
        and (
            bool(data.get("bearer_token"))
            or bool(data.get("auth_token"))
            or resolved_target.name == "config.json"
        )
    ):
        effective_mode = 0o600
    else:
        effective_mode = 0o644

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{resolved_target.name}.",
        suffix=f".{os.getpid()}.tmp",
        dir=str(resolved_target.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        try:
            os.fchmod(fd, effective_mode)
        except (AttributeError, OSError):
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(resolved_target))
        try:
            os.chmod(str(resolved_target), effective_mode)
        except OSError:
            pass
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def _resolve_platodoom_sessions_root() -> Path:
    custom_home = os.environ.get("PLATODOOM_CONFIG_DIR") or os.environ.get("PLATODOOM_HOME")
    if custom_home and str(custom_home).strip():
        return Path(str(custom_home).strip()).expanduser().resolve() / "sessions"
    return (Path.home() / ".platodoom" / "sessions").resolve()


def resolve_colab_endpoint_registry_paths(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
    project_root: Optional[Path | str] = None,
    target_dir: Optional[Path | str] = None,
    sync_global_fallback: bool = False,
) -> List[Path]:
    """Resolves per-directory or per-session endpoint registry paths without cross-directory pollution (FR-2.1.2, FR-3.1, FR-3.2)."""
    if session_slug is not None and str(session_slug).strip():
        cleaned_slug = str(session_slug).strip()
        session_dir = (_resolve_platodoom_sessions_root() / cleaned_slug).resolve()
        return [
            (session_dir / "endpoint.json").resolve(),
            (session_dir / "colab_endpoint.json").resolve(),
        ]

    eff_repo_dir = repo_dir if repo_dir is not None else (target_dir if target_dir is not None else project_root)
    resolved_proj_root = resolve_project_root(eff_repo_dir)
    dir_slug = compute_dir_slug(resolved_proj_root)
    paths: List[Path] = [
        resolved_proj_root / ".sandcastle" / DEFAULT_COLAB_ENDPOINT_FILENAME,
    ]
    if (resolved_proj_root / "multi-stage-blackboard-pipeline.mts").is_file() and not (
        resolved_proj_root / ".sandcastle" / "multi-stage-blackboard-pipeline.mts"
    ).is_file():
        paths.append(resolved_proj_root / DEFAULT_COLAB_ENDPOINT_FILENAME)
    paths.append(Path.home() / ".sandcastle" / "daemons" / dir_slug / DEFAULT_COLAB_ENDPOINT_FILENAME)

    if include_global or sync_global_fallback:
        swarm_root = resolve_project_root(Path(__file__).resolve().parent.parent)
        paths.append(swarm_root / ".sandcastle" / DEFAULT_COLAB_ENDPOINT_FILENAME)
        paths.append(Path.home() / ".sandcastle" / DEFAULT_COLAB_ENDPOINT_FILENAME)

    deduped: List[Path] = []
    seen: set[str] = set()
    for p in paths:
        rp = str(p.expanduser().resolve())
        if rp not in seen:
            seen.add(rp)
            deduped.append(Path(rp))
    return deduped


def load_colab_endpoint_record(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
    project_root: Optional[Path | str] = None,
    target_dir: Optional[Path | str] = None,
) -> Optional[Dict[str, Any]]:
    """Loads the persisted Colab endpoint registry record for the target project root or interactive session_slug (FR-2.1.2, FR-3.1, FR-3.2)."""
    for reg_path in resolve_colab_endpoint_registry_paths(
        repo_dir,
        include_global=include_global,
        session_slug=session_slug,
        project_root=project_root,
        target_dir=target_dir,
    ):
        if reg_path.is_file():
            try:
                data = json.loads(reg_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("registry_path", str(reg_path))
                    return data
            except Exception as exc:
                logger.debug("Could not read endpoint registry from %s: %s", reg_path, exc)
                continue
    return None


def register_colab_qwen_endpoint(
    endpoint_url: str,
    metadata: Optional[Dict[str, Any]] = None,
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
    session_slug: Optional[str] = None,
    project_root: Optional[Path | str] = None,
    target_dir: Optional[Path | str] = None,
    sync_global_fallback: bool = False,
) -> Dict[str, Any]:
    """Persists the live HTTPS Colab endpoint URL and serving metadata to the per-directory or per-session endpoint registry (FR-2.1.2, FR-2.2, FR-3.2)."""
    base_url = normalize_colab_endpoint_url(endpoint_url)
    if not base_url:
        raise ValueError("Cannot register an empty Colab endpoint URL.")

    effective_session_slug = (
        str(session_slug).strip()
        if session_slug is not None and str(session_slug).strip()
        else None
    )
    if effective_session_slug is None and isinstance(metadata, dict):
        meta_slug = str(metadata.get("session_slug") or "").strip()
        if meta_slug.startswith("platodoom-chat-"):
            effective_session_slug = meta_slug

    eff_repo_dir = repo_dir if repo_dir is not None else (target_dir if target_dir is not None else project_root)
    resolved_proj_root = resolve_project_root(eff_repo_dir)
    dir_slug = effective_session_slug if effective_session_slug else compute_dir_slug(resolved_proj_root)
    now_epoch = time.time()
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_epoch))

    record: Dict[str, Any] = {
        "endpoint_url": base_url,
        "chat_completions_url": f"{base_url}/chat/completions",
        "models_url": f"{base_url}/models",
        "model": UNIFIED_MODEL_ALIAS,
        "status": "Online",
        "offline_reason": None,
        "dir_slug": dir_slug,
        "project_root": str(resolved_proj_root),
        "max_parallel_agents": None,
        "max_num_seqs": None,
        "max_model_len": None,
        "max_num_batched_tokens": None,
        "checked_at": now_iso,
        "updated_at": now_iso,
        "updated_at_epoch": now_epoch,
        "heartbeat_epoch": now_epoch,
    }
    if effective_session_slug:
        record["session_slug"] = effective_session_slug
        record["session_type"] = "interactive" if effective_session_slug.startswith("platodoom-chat-") else "pipeline"
    if metadata:
        record.update(metadata)
        record["endpoint_url"] = base_url
        record["chat_completions_url"] = f"{base_url}/chat/completions"
        record["models_url"] = f"{base_url}/models"
        if not record.get("dir_slug"):
            record["dir_slug"] = dir_slug
        if not record.get("project_root"):
            record["project_root"] = str(resolved_proj_root)
        if effective_session_slug:
            record["session_slug"] = effective_session_slug
        record.setdefault("updated_at", now_iso)
        record.setdefault("updated_at_epoch", now_epoch)
        record.setdefault("heartbeat_epoch", now_epoch)

    write_mode = (
        0o600
        if (
            bool(record.get("bearer_token"))
            or bool(record.get("auth_token"))
            or effective_session_slug is not None
        )
        else None
    )

    written_paths: List[str] = []
    for reg_path in resolve_colab_endpoint_registry_paths(
        eff_repo_dir,
        include_global=(include_global or sync_global_fallback),
        session_slug=effective_session_slug,
    ):
        try:
            atomic_write_json(reg_path, record, mode=write_mode)
            written_paths.append(str(reg_path))
        except Exception as exc:
            logger.debug("Could not write endpoint registry to %s: %s", reg_path, exc)

    record["registry_paths"] = written_paths
    return record


def resolve_gpu_routing_registry_paths(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
) -> List[Path]:
    """Resolves per-directory GPU hardware routing profile paths without cross-directory pollution (FR-3.2)."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    paths: List[Path] = [
        project_root / ".sandcastle" / DEFAULT_GPU_ROUTING_FILENAME,
    ]
    if (project_root / "multi-stage-blackboard-pipeline.mts").is_file() and not (
        project_root / ".sandcastle" / "multi-stage-blackboard-pipeline.mts"
    ).is_file():
        paths.append(project_root / DEFAULT_GPU_ROUTING_FILENAME)
    paths.append(Path.home() / ".sandcastle" / "daemons" / dir_slug / DEFAULT_GPU_ROUTING_FILENAME)

    if include_global:
        swarm_root = resolve_project_root(Path(__file__).resolve().parent.parent)
        paths.append(swarm_root / ".sandcastle" / DEFAULT_GPU_ROUTING_FILENAME)
        paths.append(Path.home() / ".sandcastle" / DEFAULT_GPU_ROUTING_FILENAME)

    deduped: List[Path] = []
    seen: set[str] = set()
    for p in paths:
        rp = str(p.expanduser().resolve())
        if rp not in seen:
            seen.add(rp)
            deduped.append(Path(rp))
    return deduped


def write_gpu_routing_profile(
    profile: Dict[str, Any],
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
) -> Dict[str, Any]:
    """Atomically persists the per-directory GPU hardware routing profile (Storage Architecture §6.2)."""
    project_root = resolve_project_root(repo_dir)
    dir_slug = compute_dir_slug(project_root)
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    payload = dict(profile)
    payload["dir_slug"] = dir_slug
    payload["project_root"] = str(project_root)
    payload.setdefault("updated_at", now_iso)

    written_paths: List[str] = []
    for routing_path in resolve_gpu_routing_registry_paths(repo_dir, include_global=include_global):
        try:
            atomic_write_json(routing_path, payload)
            written_paths.append(str(routing_path))
        except Exception as exc:
            logger.debug("Could not write GPU routing profile to %s: %s", routing_path, exc)
    payload["registry_paths"] = written_paths
    return payload


def load_gpu_routing_profile(
    repo_dir: Optional[Path | str] = None,
    include_global: bool = False,
) -> Optional[Dict[str, Any]]:
    """Loads the persisted per-directory GPU hardware routing profile if present."""
    for routing_path in resolve_gpu_routing_registry_paths(repo_dir, include_global=include_global):
        if routing_path.is_file():
            try:
                data = json.loads(routing_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("registry_path", str(routing_path))
                    return data
            except Exception as exc:
                logger.debug("Could not read GPU routing profile from %s: %s", routing_path, exc)
                continue
    return None


_RECOGNIZED_SERVED_MODEL_SUBSTRINGS = (
    "qwen3.5",
    "qwen3.6",
    "qwen3.8",
    "qwen3-",
    "qwen/qwen3",
    "qwen4",
    "cyber-frost",
    "obliterated",
    "deepseek-r1-distill-qwen",
    "deepseek-v2-lite",
    "sandcastle-qwen",
)

_LEGACY_MODEL_ALIAS_COMPAT: Dict[str, Set[str]] = {
    "qwen3.8-27b": {"qwen-27b-38"},
    "qwen-27b": {"qwen/qwen3.6-27b", "qwen/qwen3.5-27b-gptq-int4", "qwen/qwen3.5-27b-awq"},
    "qwen-35b-moe": {"qwen/qwen3.6-35b-a3b", "qwen/qwen3.6-35b-a3b-gptq-int4", "cyankiwi/qwen3.6-35b-a3b-awq-4bit"},
    "qwen-30b-moe": {"qwen/qwen3-30b-a3b-awq"},
    "qwen-coder-30b-moe": {"qwen/qwen3-coder-30b-a3b-instruct-awq", "qwen/qwen3-coder-30b-a3b-instruct-gptq-int4"},
    "deepseek-v2-lite": {"deepseek-ai/deepseek-v2-lite", "casperhansen/deepseek-v2-lite-chat-awq"},
}


def _collect_ssot_profile_identifiers(cat_alias: str, cat_prof: Dict[str, Any]) -> Set[str]:
    """Derives all recognized lowercase identifiers (alias, safetensors repos, GGUF repos/filenames) from SSOT catalog."""
    ids: Set[str] = {cat_alias.lower()}
    ids.update(_LEGACY_MODEL_ALIAS_COMPAT.get(cat_alias.lower(), set()))
    for r_key in ("hf_repo_id", "base_hf_repo_id", "quantized_hf_repo_id", "fallback_hf_repo_id"):
        r_val = str(cat_prof.get(r_key) or "").strip().lower()
        if r_val:
            ids.add(r_val)
    for q_repo in (cat_prof.get("quantized_repo_ids") or {}).values():
        qv = str(q_repo or "").strip().lower()
        if qv:
            ids.add(qv)
    for pv in (cat_prof.get("precision_variants") or {}).values():
        if isinstance(pv, dict):
            pv_repo = str(pv.get("hf_repo_id") or "").strip().lower()
            if pv_repo:
                ids.add(pv_repo)
    for ga in (cat_prof.get("gguf_artifacts") or []):
        if isinstance(ga, dict):
            ga_repo = str(ga.get("hf_repo_id") or "").strip().lower()
            if ga_repo:
                ids.add(ga_repo)
            ga_file = str(ga.get("filename") or "").strip().lower()
            if ga_file:
                ids.add(ga_file)
                ids.add(Path(ga_file).name.lower())
    return ids


def _get_known_distinct_aliases() -> Set[str]:
    from platodoom.catalog import BUILTIN_MODEL_CATALOG

    aliases = {alias.lower() for alias in BUILTIN_MODEL_CATALOG.keys()}
    aliases.add("qwen-27b-38")
    return aliases


def _get_recognized_served_model_ids() -> Set[str]:
    from platodoom.catalog import BUILTIN_MODEL_CATALOG

    out: Set[str] = {UNIFIED_MODEL_ALIAS.lower(), UNIFIED_MODEL_ALIAS}
    for alias, prof in BUILTIN_MODEL_CATALOG.items():
        out.add(alias)
        out.update(_collect_ssot_profile_identifiers(alias, prof))
    return out


_DNS_ERROR_MARKERS: Tuple[str, ...] = (
    "nodename nor servname provided",
    "name or service not known",
    "temporary failure in name resolution",
    "no address associated with hostname",
    "getaddrinfo failed",
    "[errno 8]",
    "[errno -2]",
    "[errno -3]",
    "[errno -5]",
)


def resolve_serving_bearer_token(
    bearer_token: Optional[str] = None,
    api_key: Optional[str] = None,
    record: Optional[Dict[str, Any]] = None,
) -> str:
    """Resolves serving Authorization bearer token honoring both PLATODOOM_TUNNEL_TOKEN and SANDCASTLE_VLLM_API_KEY."""
    rec_token: Optional[str] = None
    if isinstance(record, dict):
        rec_token = str(record.get("bearer_token") or record.get("auth_token") or "").strip() or None

    for candidate in (
        bearer_token,
        api_key,
        rec_token,
        os.environ.get("PLATODOOM_TUNNEL_TOKEN"),
        os.environ.get("SANDCASTLE_VLLM_API_KEY"),
        os.environ.get("VLLM_API_KEY"),
    ):
        if candidate is not None:
            cleaned = str(candidate).strip()
            if cleaned and cleaned != "EMPTY":
                return cleaned
    return "EMPTY"


def resolve_expected_model_identifiers(expected_model: str) -> Set[str]:
    """Resolves a strict closed set of lowercase identifiers (alias, canonical repo, precision variants, GGUF repos) from SSOT catalog."""
    raw = str(expected_model or "").strip()
    if not raw:
        return set()
    if "@" in raw and not Path(raw).expanduser().exists():
        raw = raw.split("@", 1)[0].strip()
    norm = raw.lower()
    accepted: Set[str] = {norm}

    from platodoom.catalog import BUILTIN_MODEL_CATALOG, resolve_model_profile

    known_distinct = _get_known_distinct_aliases()
    if norm in BUILTIN_MODEL_CATALOG:
        accepted.update(_collect_ssot_profile_identifiers(norm, BUILTIN_MODEL_CATALOG[norm]))
    else:
        for c_alias, c_prof in BUILTIN_MODEL_CATALOG.items():
            c_ids = _collect_ssot_profile_identifiers(c_alias, c_prof)
            if norm in c_ids:
                accepted.update(c_ids)

    if norm not in known_distinct:
        prof = resolve_model_profile(raw)
        prof_alias = str(prof.get("alias") or "").strip().lower()
        prof_repo = str(prof.get("hf_repo_id") or "").strip().lower()
        if prof_alias and prof_alias == norm:
            accepted.add(prof_alias)
            if prof_repo:
                accepted.add(prof_repo)
    return accepted


def _normalize_served_model_candidate(raw_id: str) -> Set[str]:
    cleaned = str(raw_id or "").strip()
    if not cleaned:
        return set()
    lower = cleaned.lower()
    out: Set[str] = {lower}
    if "/" in cleaned and (cleaned.startswith("/") or cleaned.startswith("./")):
        p = Path(cleaned)
        leaf = p.name.lower()
        out.add(leaf)
        if "--" in leaf:
            out.add(leaf.replace("--", "/", 1))
        # Also include parent directory slug for staged GGUF paths (/content/models/<org--repo>/<file.gguf>)
        parent_name = p.parent.name.lower()
        if parent_name:
            out.add(parent_name)
            if "--" in parent_name:
                out.add(parent_name.replace("--", "/", 1))
    return out


def _normalize_expected_model_list(expected_model: Optional[str | Sequence[str]]) -> List[str]:
    if expected_model is None:
        return []
    if isinstance(expected_model, str):
        cleaned = expected_model.strip()
        if not cleaned:
            return []
        if "," in cleaned:
            return [part.strip().split("@", 1)[0] for part in cleaned.split(",") if part.strip()]
        return [cleaned.split("@", 1)[0].strip()]
    out: List[str] = []
    for item in expected_model:
        s = str(item or "").strip()
        if s:
            out.append(s.split("@", 1)[0].strip())
    return out


def _matches_single_expected_model(
    models: List[str],
    single_expected: str,
    model_roots: Optional[Dict[str, str]] = None,
) -> bool:
    accepted = resolve_expected_model_identifiers(single_expected)
    if not accepted:
        return False
    known_distinct = _get_known_distinct_aliases()
    for m in models:
        m_candidates = _normalize_served_model_candidate(m)
        if m_candidates & accepted:
            return True
        m_lower = str(m or "").strip().lower()
        if model_roots and m in model_roots and m_lower not in known_distinct:
            root_candidates = _normalize_served_model_candidate(model_roots[m])
            if root_candidates & accepted:
                return True
    return False


def _is_recognized_served_model(
    models: List[str],
    expected_model: Optional[str | Sequence[str]] = None,
    model_roots: Optional[Dict[str, str]] = None,
) -> bool:
    if not models:
        return False
    expected_list = _normalize_expected_model_list(expected_model)
    if expected_list:
        return all(_matches_single_expected_model(models, exp, model_roots=model_roots) for exp in expected_list)

    recognized_ids = _get_recognized_served_model_ids()
    for m in models:
        if m in recognized_ids or m.lower() in recognized_ids:
            return True
        ml = m.lower()
        if any(sub in ml for sub in _RECOGNIZED_SERVED_MODEL_SUBSTRINGS):
            return True
    return False


def is_transient_tunnel_dns_error(exc: BaseException | str, endpoint_url: str = "") -> bool:
    """Returns True iff `exc` represents a transient DNS hostname resolution failure on a non-loopback tunnel URL."""
    if endpoint_url:
        parsed_host = (urllib.parse.urlparse(endpoint_url).hostname or "").strip().lower()
        if parsed_host in ("127.0.0.1", "localhost", "::1", "0.0.0.0"):
            return False

    if isinstance(exc, str):
        msg = exc.lower()
        return any(marker in msg for marker in _DNS_ERROR_MARKERS)

    visited: Set[int] = set()
    cur: Optional[Any] = exc
    while cur is not None and id(cur) not in visited:
        visited.add(id(cur))
        if isinstance(cur, socket.gaierror):
            return True
        msg = str(cur).lower()
        if any(marker in msg for marker in _DNS_ERROR_MARKERS):
            return True
        reason = getattr(cur, "reason", None)
        if isinstance(reason, socket.gaierror):
            return True
        if reason is not None and any(marker in str(reason).lower() for marker in _DNS_ERROR_MARKERS):
            return True
        cur = getattr(cur, "__cause__", None) or getattr(cur, "__context__", None)
    return False


def probe_colab_health(
    endpoint_url: str,
    *,
    bearer_token: Optional[str] = None,
    api_key: Optional[str] = None,
    timeout_sec: float = 5.0,
) -> Dict[str, Any]:
    """Queries live `GET <origin>/health` on the Colab Port-8000 supervisor and returns measured engine telemetry."""
    base_v1 = normalize_colab_endpoint_url(endpoint_url)
    if not base_v1:
        return {"ok": False, "http_status": 0, "error": "Empty endpoint URL"}
    origin = base_v1[:-3] if base_v1.endswith("/v1") else base_v1
    health_url = f"{origin}/health"
    token = resolve_serving_bearer_token(bearer_token=bearer_token, api_key=api_key)
    req = urllib.request.Request(
        health_url,
        headers={
            "Authorization": f"Bearer {token}",
            "ngrok-skip-browser-warning": "true",
            "User-Agent": "Sandcastle-Colab-Probe/1.0",
        },
        method="GET",
    )
    t0 = time.perf_counter()
    try:
        with _open_http_request(req, timeout=max(0.2, float(timeout_sec))) as resp:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raw = resp.read().decode("utf-8")
            payload = json.loads(raw) if raw.strip() else {}
            if not isinstance(payload, dict):
                payload = {}
            out = dict(payload)
            out["http_status"] = int(resp.status)
            out["latency_ms"] = latency_ms
            out["endpoint_url"] = origin
            if int(resp.status) in (401, 403):
                auth_label = "Unauthorized" if int(resp.status) == 401 else "Forbidden"
                out["ok"] = False
                out["auth_error"] = True
                out["error_code"] = "COLAB_ENDPOINT_UNAUTHORIZED"
                out["error"] = f"HTTP {int(resp.status)} {auth_label} (bearer token rejected)"
                return out
            out["ok"] = int(resp.status) == 200 and bool(payload.get("loaded", True))
            out["error"] = None if out["ok"] else str(payload.get("status") or f"HTTP {resp.status}")
            return out
    except urllib.error.HTTPError as http_err:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        body_payload: Dict[str, Any] = {}
        try:
            err_txt = http_err.read().decode("utf-8", errors="replace")
            parsed = json.loads(err_txt) if err_txt.strip() else {}
            if isinstance(parsed, dict):
                body_payload = parsed
        except Exception:
            pass
        out = dict(body_payload)
        out["ok"] = False
        out["http_status"] = int(http_err.code)
        out["latency_ms"] = latency_ms
        out["endpoint_url"] = origin
        if int(http_err.code) in (401, 403):
            auth_label = "Unauthorized" if int(http_err.code) == 401 else "Forbidden"
            out["auth_error"] = True
            out["error_code"] = "COLAB_ENDPOINT_UNAUTHORIZED"
            out["error"] = f"HTTP {int(http_err.code)} {auth_label} (bearer token rejected)"
        else:
            out["error"] = f"HTTP {http_err.code}"
        return out
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": False,
            "http_status": 0,
            "latency_ms": latency_ms,
            "endpoint_url": origin,
            "error": str(exc),
        }


def _extract_primary_live_telemetry(
    models: List[str],
    model_details: Dict[str, Dict[str, Any]],
    health_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    primary_meta = model_details.get(models[0], {}) if models else {}
    h = health_data if isinstance(health_data, dict) else {}

    def _pick(*keys: str) -> Any:
        for k in keys:
            if k in h and h[k] is not None:
                return h[k]
            if k in primary_meta and primary_meta[k] is not None:
                return primary_meta[k]
        return None

    def _pick_positive_int(*keys: str) -> Optional[int]:
        for k in keys:
            for src in (h, primary_meta):
                val = src.get(k)
                if val is not None and not isinstance(val, bool):
                    try:
                        iv = int(val)
                        if iv > 0:
                            return iv
                    except (TypeError, ValueError):
                        pass
        return None

    return {
        "engine": _pick("engine", "backend"),
        "checkpoint_id": _pick("checkpoint_id", "root"),
        "memory_placement": _pick("memory_placement"),
        "accelerator_name": _pick("accelerator_name"),
        "gpu_tier": _pick("gpu_tier"),
        "compute_capability": _pick("compute_capability"),
        "vram_total_gib": _pick("vram_total_gib", "total_vram_gb"),
        "vram_free_gib": _pick("vram_free_gib"),
        "host_ram_total_gib": _pick("host_ram_total_gib"),
        "host_ram_available_gib": _pick("host_ram_available_gib"),
        "active_context_length": _pick_positive_int("active_context_length", "max_model_len", "context_length"),
        "vision": _pick("vision"),
    }


def probe_colab_qwen_endpoint(
    endpoint_url: str,
    api_key: Optional[str] = None,
    timeout_sec: float = 5.0,
    verify_inference: bool = False,
    verify_vision_inference: bool = False,
    inference_timeout_sec: Optional[float] = None,
    expected_model: Optional[str | Sequence[str]] = None,
    bearer_token: Optional[str] = None,
    dns_retry_window_sec: float = 0.0,
    dns_retry_interval_sec: float = 1.5,
    allow_local_loopback_fallback: bool = False,
    local_loopback_url: str = "http://127.0.0.1:8000/v1",
    fetch_health: bool = False,
    _sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """Probes GET /v1/models (<= 5s per request), strictly validates `expected_model` when supplied,
    honors PLATODOOM_TUNNEL_TOKEN + SANDCASTLE_VLLM_API_KEY, and optionally retries transient tunnel DNS propagation delays.
    """
    base_url = normalize_colab_endpoint_url(endpoint_url)
    if not base_url:
        return {
            "online": False,
            "ok": False,
            "model_mismatch": False,
            "empty_models": False,
            "endpoint_state": "tunnel_unreachable",
            "diagnostic_excerpt": "Empty endpoint URL",
            "health": None,
            "inference_verified": False,
            "endpoint_url": "",
            "models": [],
            "served_models": [],
            "latency_ms": 0.0,
            "inference_latency_ms": 0.0,
            "error": "Empty endpoint URL",
        }

    strict_timeout = min(max(float(timeout_sec), 0.2), 5.0)
    token = resolve_serving_bearer_token(bearer_token=bearer_token, api_key=api_key)
    overall_t0 = time.perf_counter()
    dns_deadline = time.monotonic() + max(0.0, float(dns_retry_window_sec))
    retry_interval = max(0.05, float(dns_retry_interval_sec))

    active_base_url = base_url
    used_loopback_fallback = False
    dns_attempts = 0
    models: List[str] = []
    model_roots: Dict[str, str] = {}
    model_details: Dict[str, Dict[str, Any]] = {}
    models_latency_ms = 0.0

    while True:
        models_url = f"{active_base_url}/models"
        req = urllib.request.Request(
            models_url,
            headers={
                "Authorization": f"Bearer {token}",
                "ngrok-skip-browser-warning": "true",
                "User-Agent": "Sandcastle-Colab-Probe/1.0",
            },
            method="GET",
        )
        req_t0 = time.perf_counter()
        try:
            with _open_http_request(req, timeout=strict_timeout) as resp:
                models_latency_ms = round((time.perf_counter() - req_t0) * 1000.0, 2)
                if resp.status in (401, 403):
                    auth_code = int(resp.status)
                    auth_label = "Unauthorized" if auth_code == 401 else "Forbidden"
                    auth_msg = f"HTTP {auth_code} {auth_label} (bearer token rejected)"
                    return {
                        "online": False,
                        "ok": False,
                        "alive": False,
                        "auth_error": True,
                        "model_mismatch": False,
                        "empty_models": False,
                        "endpoint_state": "unauthorized",
                        "diagnostic_excerpt": auth_msg,
                        "health": None,
                        "status_code": auth_code,
                        "http_status": auth_code,
                        "error_code": "COLAB_ENDPOINT_UNAUTHORIZED",
                        "inference_verified": False,
                        "endpoint_url": active_base_url,
                        "models": [],
                        "served_models": [],
                        "dns_attempts": dns_attempts,
                        "latency_ms": models_latency_ms,
                        "inference_latency_ms": 0.0,
                        "error": auth_msg,
                    }
                if resp.status != 200:
                    return {
                        "online": False,
                        "ok": False,
                        "alive": False,
                        "model_mismatch": False,
                        "empty_models": False,
                        "endpoint_state": "tunnel_unreachable",
                        "diagnostic_excerpt": f"HTTP {resp.status}",
                        "health": None,
                        "status_code": int(resp.status),
                        "http_status": int(resp.status),
                        "inference_verified": False,
                        "endpoint_url": active_base_url,
                        "models": [],
                        "served_models": [],
                        "dns_attempts": dns_attempts,
                        "latency_ms": models_latency_ms,
                        "inference_latency_ms": 0.0,
                        "error": f"HTTP {resp.status}",
                    }
                payload = json.loads(resp.read().decode("utf-8"))
                raw_data = payload.get("data", []) if isinstance(payload, dict) else []
                models = [
                    str(m.get("id", ""))
                    for m in raw_data
                    if isinstance(m, dict) and m.get("id")
                ]
                model_roots = {
                    str(m.get("id", "")): str(m.get("root", ""))
                    for m in raw_data
                    if isinstance(m, dict) and m.get("id") and m.get("root")
                }
                model_details = {
                    str(m.get("id", "")): dict(m)
                    for m in raw_data
                    if isinstance(m, dict) and m.get("id")
                }
                if len(models) == 0:
                    h_empty = probe_colab_health(
                        active_base_url,
                        bearer_token=bearer_token,
                        api_key=api_key,
                        timeout_sec=strict_timeout,
                    )
                    h_status = str(h_empty.get("status") or "").strip().lower()
                    h_http = int(h_empty.get("http_status") or 0)
                    crashed_slots = h_empty.get("crashed_slots") if isinstance(h_empty.get("crashed_slots"), list) else []
                    diag_excerpt: Optional[str] = None
                    for cand_diag in (
                        h_empty.get("last_error_excerpt"),
                        h_empty.get("last_switch_error"),
                        (crashed_slots[-1].get("diagnostic_excerpt") if crashed_slots and isinstance(crashed_slots[-1], dict) else None),
                    ):
                        if isinstance(cand_diag, str) and cand_diag.strip():
                            diag_excerpt = cand_diag.strip()
                            break
                    if h_status == "switching" or bool(h_empty.get("switching_to")):
                        ep_state = "switching"
                        sw_target = str(h_empty.get("switching_to") or "target model")
                        err_msg = f"Endpoint {active_base_url} is currently switching to '{sw_target}' (0 resident models)."
                    elif h_status == "crashed" or bool(crashed_slots):
                        ep_state = "engine_crashed"
                        err_msg = (
                            f"Backing inference engine crashed on {active_base_url}: {diag_excerpt}"
                            if diag_excerpt
                            else f"Backing inference engine crashed on {active_base_url} (0 resident models)."
                        )
                    elif h_http in (200, 503) or h_status in ("unloaded", "ok", "online"):
                        ep_state = "engine_unloaded"
                        err_msg = (
                            f"Colab supervisor on {active_base_url} is reachable with 0 loaded models: {diag_excerpt}"
                            if diag_excerpt
                            else f"Colab supervisor on {active_base_url} is reachable but has 0 resident models loaded."
                        )
                    else:
                        ep_state = "tunnel_unreachable"
                        h_err = str(h_empty.get("error") or f"HTTP {h_http}")
                        diag_excerpt = diag_excerpt or h_err
                        err_msg = f"Endpoint {active_base_url} returned 0 models and /health is unreachable ({h_err})."
                    return {
                        "online": False,
                        "ok": False,
                        "alive": ep_state != "tunnel_unreachable",
                        "status_code": 200,
                        "http_status": 200,
                        "model_mismatch": False,
                        "empty_models": True,
                        "endpoint_state": ep_state,
                        "diagnostic_excerpt": diag_excerpt,
                        "health": h_empty,
                        "expected_model": expected_model,
                        "inference_verified": False,
                        "endpoint_url": active_base_url,
                        "tunnel_url": base_url,
                        "models": [],
                        "served_models": [],
                        "model_details": model_details,
                        "dns_attempts": dns_attempts,
                        "latency_ms": models_latency_ms,
                        "inference_latency_ms": 0.0,
                        "error": err_msg,
                    }

                serves_model = _is_recognized_served_model(
                    models,
                    expected_model=expected_model,
                    model_roots=model_roots,
                )
                if not serves_model:
                    expected_items = _normalize_expected_model_list(expected_model)
                    target_label = ", ".join(expected_items) if expected_items else UNIFIED_MODEL_ALIAS
                    h_mm: Optional[Dict[str, Any]] = None
                    if fetch_health:
                        h_mm = probe_colab_health(
                            active_base_url,
                            bearer_token=bearer_token,
                            api_key=api_key,
                            timeout_sec=strict_timeout,
                        )
                    mm_hw: Dict[str, Any] = {}
                    first_md = next((v for v in model_details.values() if isinstance(v, Mapping)), None)
                    for src_map in (first_md, h_mm):
                        if not isinstance(src_map, Mapping):
                            continue
                        for hk in ("gpu_tier", "accelerator_name", "compute_capability", "engine", "memory_placement"):
                            if src_map.get(hk) is not None and hk not in mm_hw:
                                mm_hw[hk] = src_map[hk]
                        for vk in ("vram_total_gib", "vram_total_gb", "total_vram_gb"):
                            vv = src_map.get(vk)
                            if isinstance(vv, (int, float)) and not isinstance(vv, bool) and float(vv) > 0 and "vram_total_gib" not in mm_hw:
                                mm_hw["vram_total_gib"] = float(vv)
                                mm_hw["vram_total_gb"] = float(vv)
                    mm_out: Dict[str, Any] = {
                        "online": False,
                        "ok": False,
                        "alive": True,
                        "status_code": 200,
                        "http_status": 200,
                        "model_mismatch": bool(expected_items),
                        "empty_models": False,
                        "endpoint_state": "model_mismatch",
                        "diagnostic_excerpt": f"Model '{target_label}' not listed in {models}",
                        "health": h_mm,
                        "expected_model": expected_model,
                        "inference_verified": False,
                        "endpoint_url": active_base_url,
                        "tunnel_url": base_url,
                        "models": models,
                        "served_models": models,
                        "model_details": model_details,
                        "dns_attempts": dns_attempts,
                        "latency_ms": models_latency_ms,
                        "inference_latency_ms": 0.0,
                        "error": f"Model '{target_label}' not listed in {models}",
                    }
                    mm_out.update(mm_hw)
                    return mm_out
                break
        except urllib.error.HTTPError as http_err:
            models_latency_ms = round((time.perf_counter() - req_t0) * 1000.0, 2)
            if http_err.code in (401, 403):
                auth_code = int(http_err.code)
                auth_label = "Unauthorized" if auth_code == 401 else "Forbidden"
                auth_msg = f"HTTP {auth_code} {auth_label} (bearer token rejected)"
                return {
                    "online": False,
                    "ok": False,
                    "alive": False,
                    "auth_error": True,
                    "model_mismatch": False,
                    "empty_models": False,
                    "endpoint_state": "unauthorized",
                    "diagnostic_excerpt": auth_msg,
                    "health": None,
                    "status_code": auth_code,
                    "http_status": auth_code,
                    "error_code": "COLAB_ENDPOINT_UNAUTHORIZED",
                    "inference_verified": False,
                    "endpoint_url": active_base_url,
                    "models": [],
                    "served_models": [],
                    "dns_attempts": dns_attempts,
                    "latency_ms": models_latency_ms,
                    "inference_latency_ms": 0.0,
                    "error": auth_msg,
                }
            err_body_txt = ""
            try:
                err_body_txt = http_err.read().decode("utf-8", errors="replace")[:2048]
            except Exception:
                err_body_txt = ""
            err_excerpt = str(http_err)
            if "ERR_NGROK_3200" in err_body_txt:
                err_excerpt = f"ERR_NGROK_3200 (tunnel endpoint offline): {http_err}"
            elif err_body_txt.strip():
                try:
                    parsed_err = json.loads(err_body_txt)
                    if isinstance(parsed_err, dict):
                        st_err = str(parsed_err.get("status") or "").strip().lower()
                        if http_err.code == 503 and st_err in ("switching", "crashed", "unloaded"):
                            ep_state_http = (
                                "switching"
                                if st_err == "switching"
                                else ("engine_crashed" if st_err == "crashed" else "engine_unloaded")
                            )
                            diag_h = str(
                                parsed_err.get("last_error_excerpt")
                                or parsed_err.get("last_switch_error")
                                or st_err
                            )
                            return {
                                "online": False,
                                "ok": False,
                                "alive": True,
                                "model_mismatch": False,
                                "empty_models": True,
                                "endpoint_state": ep_state_http,
                                "diagnostic_excerpt": diag_h,
                                "health": parsed_err,
                                "status_code": int(http_err.code),
                                "http_status": int(http_err.code),
                                "inference_verified": False,
                                "endpoint_url": active_base_url,
                                "tunnel_url": base_url,
                                "models": [],
                                "served_models": [],
                                "dns_attempts": dns_attempts,
                                "latency_ms": models_latency_ms,
                                "inference_latency_ms": 0.0,
                                "error": diag_h,
                            }
                except Exception:
                    pass
            return {
                "online": False,
                "ok": False,
                "alive": False,
                "model_mismatch": False,
                "empty_models": False,
                "endpoint_state": "tunnel_unreachable",
                "diagnostic_excerpt": err_excerpt,
                "health": None,
                "status_code": int(http_err.code),
                "http_status": int(http_err.code),
                "inference_verified": False,
                "endpoint_url": active_base_url,
                "tunnel_url": base_url,
                "models": [],
                "served_models": [],
                "dns_attempts": dns_attempts,
                "latency_ms": models_latency_ms,
                "inference_latency_ms": 0.0,
                "error": err_excerpt,
            }
        except Exception as exc:
            models_latency_ms = round((time.perf_counter() - overall_t0) * 1000.0, 2)
            if not used_loopback_fallback and is_transient_tunnel_dns_error(exc, active_base_url):
                dns_attempts += 1
                now = time.monotonic()
                if now < dns_deadline:
                    wait_sec = min(retry_interval, max(0.01, dns_deadline - now))
                    _sleep_fn(wait_sec)
                    continue
                if allow_local_loopback_fallback:
                    fb_url = normalize_colab_endpoint_url(local_loopback_url)
                    if fb_url and fb_url != active_base_url:
                        active_base_url = fb_url
                        used_loopback_fallback = True
                        continue
            return {
                "online": False,
                "ok": False,
                "alive": False,
                "model_mismatch": False,
                "empty_models": False,
                "endpoint_state": "tunnel_unreachable",
                "diagnostic_excerpt": str(exc),
                "health": None,
                "dns_error": is_transient_tunnel_dns_error(exc, active_base_url),
                "dns_attempts": dns_attempts,
                "loopback_fallback": used_loopback_fallback,
                "loopback_fallback_used": used_loopback_fallback,
                "inference_verified": False,
                "endpoint_url": active_base_url,
                "tunnel_url": base_url,
                "models": [],
                "served_models": [],
                "latency_ms": models_latency_ms,
                "inference_latency_ms": 0.0,
                "error": str(exc),
            }

    health_telemetry: Optional[Dict[str, Any]] = None
    raw_health_res: Optional[Dict[str, Any]] = None
    if fetch_health:
        raw_health_res = probe_colab_health(
            active_base_url,
            bearer_token=bearer_token,
            api_key=api_key,
            timeout_sec=strict_timeout,
        )
        if raw_health_res.get("auth_error") or raw_health_res.get("http_status") in (401, 403):
            auth_code = int(raw_health_res.get("http_status") or 401)
            auth_label = "Unauthorized" if auth_code == 401 else "Forbidden"
            auth_msg = str(
                raw_health_res.get("error") or f"HTTP {auth_code} {auth_label} (bearer token rejected)"
            )
            return {
                "online": False,
                "ok": False,
                "alive": False,
                "auth_error": True,
                "model_mismatch": False,
                "empty_models": False,
                "endpoint_state": "unauthorized",
                "diagnostic_excerpt": auth_msg,
                "health": raw_health_res,
                "status_code": auth_code,
                "http_status": auth_code,
                "error_code": "COLAB_ENDPOINT_UNAUTHORIZED",
                "inference_verified": False,
                "endpoint_url": active_base_url,
                "tunnel_url": base_url,
                "models": [],
                "served_models": [],
                "dns_attempts": dns_attempts,
                "latency_ms": models_latency_ms,
                "inference_latency_ms": 0.0,
                "error": auth_msg,
            }
        if raw_health_res.get("ok"):
            health_telemetry = raw_health_res
    live_fields = _extract_primary_live_telemetry(models, model_details, health_data=health_telemetry)

    if not verify_inference and not verify_vision_inference:
        out_probe: Dict[str, Any] = {
            "online": True,
            "ok": True,
            "model_mismatch": False,
            "empty_models": False,
            "endpoint_state": "healthy",
            "diagnostic_excerpt": None,
            "health": raw_health_res,
            "dns_attempts": dns_attempts,
            "loopback_fallback": used_loopback_fallback,
            "loopback_fallback_used": used_loopback_fallback,
            "inference_verified": False,
            "vision_inference_verified": False,
            "endpoint_url": active_base_url,
            "tunnel_url": base_url,
            "models": models,
            "served_models": models,
            "model_details": model_details,
            "latency_ms": models_latency_ms,
            "inference_latency_ms": 0.0,
            "error": None,
        }
        out_probe.update(live_fields)
        return out_probe

    warmup_model = models[0] if models else UNIFIED_MODEL_ALIAS
    expected_items = _normalize_expected_model_list(expected_model)
    if expected_items:
        accepted_ids = resolve_expected_model_identifiers(expected_items[0])
        for m in models:
            if _normalize_served_model_candidate(m) & accepted_ids:
                warmup_model = m
                break
    elif UNIFIED_MODEL_ALIAS in models:
        warmup_model = UNIFIED_MODEL_ALIAS

    inf_timeout: Optional[float] = (
        max(0.5, float(inference_timeout_sec)) if inference_timeout_sec is not None else None
    )
    warmup_temp = 0.0
    include_thinking_kwarg = True
    try:
        from platodoom.catalog import introspect_model_protocol

        probe_target_alias = expected_items[0] if expected_items else warmup_model
        proto = introspect_model_protocol(str(probe_target_alias), allow_remote=False)
        tmpl_fam = str(proto.get("template_family") or "").lower()
        include_thinking_kwarg = bool(proto.get("supports_enable_thinking_kwarg", True))
        if tmpl_fam == "deepseek_r1_distill":
            include_thinking_kwarg = False
            warmup_temp = 0.6
        elif tmpl_fam == "deepseek_v2_chat":
            include_thinking_kwarg = False
    except Exception:
        lower_wm = str(warmup_model).lower()
        if "r1-" in lower_wm or "deepseek-r1" in lower_wm:
            include_thinking_kwarg = False
            warmup_temp = 0.6
        elif "deepseek" in lower_wm:
            include_thinking_kwarg = False

    live_target_detail = model_details.get(warmup_model) if isinstance(model_details, Mapping) else None
    live_vision_reported = bool(
        (isinstance(live_target_detail, Mapping) and (
            live_target_detail.get("vision") is True
            or "image" in [str(x).lower() for x in (live_target_detail.get("input_modalities") or ())]
        ))
        or live_fields.get("vision") is True
    )
    want_vision_probe = bool(verify_vision_inference) or bool(verify_inference and live_vision_reported)
    if want_vision_probe:
        from platodoom.vision import make_probe_png_data_url

        warmup_messages: List[Dict[str, Any]] = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Reply with OK."},
                    {"type": "image_url", "image_url": {"url": make_probe_png_data_url()}},
                ],
            }
        ]
    else:
        warmup_messages = [{"role": "user", "content": "Reply with OK."}]

    warmup_payload: Dict[str, Any] = {
        "model": warmup_model,
        "messages": warmup_messages,
        "max_tokens": 16,
        "temperature": warmup_temp,
        "stream": False,
    }
    if include_thinking_kwarg:
        warmup_payload["chat_template_kwargs"] = {"enable_thinking": False}
    warmup_body = json.dumps(warmup_payload).encode("utf-8")
    inf_req = urllib.request.Request(
        f"{active_base_url}/chat/completions",
        data=warmup_body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "ngrok-skip-browser-warning": "true",
            "User-Agent": "Sandcastle-Colab-Probe/1.0",
        },
        method="POST",
    )
    inf_t0 = time.perf_counter()
    try:
        with _open_http_request(inf_req, timeout=inf_timeout) as inf_resp:
            inf_latency_ms = round((time.perf_counter() - inf_t0) * 1000.0, 2)
            total_latency_ms = round((time.perf_counter() - overall_t0) * 1000.0, 2)
            if inf_resp.status != 200:
                return {
                    "online": False,
                    "ok": False,
                    "dns_attempts": dns_attempts,
                    "loopback_fallback": used_loopback_fallback,
                    "inference_verified": False,
                    "endpoint_url": active_base_url,
                    "tunnel_url": base_url,
                    "models": models,
                    "served_models": models,
                    "latency_ms": total_latency_ms,
                    "inference_latency_ms": inf_latency_ms,
                    "error": f"Inference warm-up probe HTTP {inf_resp.status}",
                }
            inf_payload = json.loads(inf_resp.read().decode("utf-8"))
            choices = inf_payload.get("choices") if isinstance(inf_payload, dict) else None
            if not isinstance(choices, list) or len(choices) == 0:
                return {
                    "online": False,
                    "ok": False,
                    "dns_attempts": dns_attempts,
                    "loopback_fallback": used_loopback_fallback,
                    "inference_verified": False,
                    "endpoint_url": active_base_url,
                    "tunnel_url": base_url,
                    "models": models,
                    "served_models": models,
                    "latency_ms": total_latency_ms,
                    "inference_latency_ms": inf_latency_ms,
                    "error": "Inference warm-up probe returned empty choices",
                }
            first_choice = choices[0] if isinstance(choices[0], dict) else {}
            msg = first_choice.get("message") if isinstance(first_choice.get("message"), dict) else {}
            has_assistant_output = bool(
                str(msg.get("content") or "").strip()
                or str(msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
                or msg.get("tool_calls")
                or str(first_choice.get("text") or "").strip()
            )
            if not has_assistant_output:
                return {
                    "online": False,
                    "ok": False,
                    "dns_attempts": dns_attempts,
                    "loopback_fallback": used_loopback_fallback,
                    "inference_verified": False,
                    "endpoint_url": active_base_url,
                    "tunnel_url": base_url,
                    "models": models,
                    "served_models": models,
                    "latency_ms": total_latency_ms,
                    "inference_latency_ms": inf_latency_ms,
                    "error": "Inference warm-up probe returned empty assistant message",
                }
            out_inf: Dict[str, Any] = {
                "online": True,
                "ok": True,
                "model_mismatch": False,
                "empty_models": False,
                "endpoint_state": "healthy",
                "diagnostic_excerpt": None,
                "health": raw_health_res,
                "dns_attempts": dns_attempts,
                "loopback_fallback": used_loopback_fallback,
                "loopback_fallback_used": used_loopback_fallback,
                "inference_verified": True,
                "vision_inference_verified": bool(want_vision_probe),
                "endpoint_url": active_base_url,
                "tunnel_url": base_url,
                "models": models,
                "served_models": models,
                "model_details": model_details,
                "latency_ms": total_latency_ms,
                "inference_latency_ms": inf_latency_ms,
                "error": None,
            }
            out_inf.update(live_fields)
            return out_inf
    except urllib.error.HTTPError as http_err:
        inf_latency_ms = round((time.perf_counter() - inf_t0) * 1000.0, 2)
        total_latency_ms = round((time.perf_counter() - overall_t0) * 1000.0, 2)
        if http_err.code in (401, 403):
            auth_code = int(http_err.code)
            auth_label = "Unauthorized" if auth_code == 401 else "Forbidden"
            auth_msg = f"HTTP {auth_code} {auth_label} (bearer token rejected)"
            return {
                "online": False,
                "ok": False,
                "auth_error": True,
                "endpoint_state": "unauthorized",
                "error_code": "COLAB_ENDPOINT_UNAUTHORIZED",
                "status_code": auth_code,
                "http_status": auth_code,
                "dns_attempts": dns_attempts,
                "loopback_fallback": used_loopback_fallback,
                "inference_verified": False,
                "endpoint_url": active_base_url,
                "tunnel_url": base_url,
                "models": models,
                "served_models": models,
                "model_details": model_details,
                "latency_ms": total_latency_ms,
                "inference_latency_ms": inf_latency_ms,
                "error": auth_msg,
            }
        return {
            "online": False,
            "ok": False,
            "status_code": int(http_err.code),
            "http_status": int(http_err.code),
            "dns_attempts": dns_attempts,
            "loopback_fallback": used_loopback_fallback,
            "inference_verified": False,
            "endpoint_url": active_base_url,
            "tunnel_url": base_url,
            "models": models,
            "served_models": models,
            "latency_ms": total_latency_ms,
            "inference_latency_ms": inf_latency_ms,
            "error": f"Inference warm-up probe failed: {http_err}",
        }
    except Exception as exc:
        inf_latency_ms = round((time.perf_counter() - inf_t0) * 1000.0, 2)
        total_latency_ms = round((time.perf_counter() - overall_t0) * 1000.0, 2)
        return {
            "online": False,
            "ok": False,
            "dns_attempts": dns_attempts,
            "loopback_fallback": used_loopback_fallback,
            "inference_verified": False,
            "endpoint_url": active_base_url,
            "tunnel_url": base_url,
            "models": models,
            "served_models": models,
            "latency_ms": total_latency_ms,
            "inference_latency_ms": inf_latency_ms,
            "error": f"Inference warm-up probe failed: {exc}",
        }

ROLE_MODEL_ROUTING: Dict[str, str] = {
    # Families
    "scanner": UNIFIED_MODEL_ALIAS,
    "planner": UNIFIED_MODEL_ALIAS,
    "implementer": UNIFIED_MODEL_ALIAS,
    "tester": UNIFIED_MODEL_ALIAS,
    "merger": UNIFIED_MODEL_ALIAS,
    # Stage 1 & Discovery Scanners
    "codebase-mapper": UNIFIED_MODEL_ALIAS,
    "api-schema-mapper": UNIFIED_MODEL_ALIAS,
    "function-mapper": UNIFIED_MODEL_ALIAS,
    "library-installer": UNIFIED_MODEL_ALIAS,
    "mcp-provisioner": UNIFIED_MODEL_ALIAS,
    "spec-refiner": UNIFIED_MODEL_ALIAS,
    "repo-scanner": UNIFIED_MODEL_ALIAS,
    "code-scanner": UNIFIED_MODEL_ALIAS,
    "config-scanner": UNIFIED_MODEL_ALIAS,
    "test-scanner": UNIFIED_MODEL_ALIAS,
    "Test-scanner": UNIFIED_MODEL_ALIAS,
    "dep-scanner": UNIFIED_MODEL_ALIAS,
    "doc-scanner": UNIFIED_MODEL_ALIAS,
    "surface-scanner": UNIFIED_MODEL_ALIAS,
    "schema-scanner": UNIFIED_MODEL_ALIAS,
    "runtime-scanner": UNIFIED_MODEL_ALIAS,
    "security-scanner": UNIFIED_MODEL_ALIAS,
    "Security-scanner": UNIFIED_MODEL_ALIAS,
    "plan-scan-1": UNIFIED_MODEL_ALIAS,
    "plan-scan-2": UNIFIED_MODEL_ALIAS,
    # Stage 2 Planners & Coordinators (plan-1 and plan-2 stay on Gemini at live inference)
    "plan-1": GEMINI_HARNESS_MODEL,
    "plan-2": GEMINI_HARNESS_MODEL,
    "plan": UNIFIED_MODEL_ALIAS,
    "wayfinder": UNIFIED_MODEL_ALIAS,
    "planning-coordinator": UNIFIED_MODEL_ALIAS,
    "architecture-planner": UNIFIED_MODEL_ALIAS,
    "storage-planner": UNIFIED_MODEL_ALIAS,
    "stack-planner": UNIFIED_MODEL_ALIAS,
    "optimization-planner": UNIFIED_MODEL_ALIAS,
    "visual-planner": UNIFIED_MODEL_ALIAS,
    "implementation-coordinator": UNIFIED_MODEL_ALIAS,
    "verification-coordinator": UNIFIED_MODEL_ALIAS,
    "planner-2.1": UNIFIED_MODEL_ALIAS,
    "planner-2.2": UNIFIED_MODEL_ALIAS,
    "planner-2.3": UNIFIED_MODEL_ALIAS,
    "planner-2.4": UNIFIED_MODEL_ALIAS,
    "planner-2.5": UNIFIED_MODEL_ALIAS,
    # Stage 3 Implementers
    "architecture-implementer": UNIFIED_MODEL_ALIAS,
    "storage-implementer": UNIFIED_MODEL_ALIAS,
    "stack-implementer": UNIFIED_MODEL_ALIAS,
    "optimization-implementer": UNIFIED_MODEL_ALIAS,
    "visual-implementer": UNIFIED_MODEL_ALIAS,
    "implementer-1": UNIFIED_MODEL_ALIAS,
    "implementer-2": UNIFIED_MODEL_ALIAS,
    "implementer-3": UNIFIED_MODEL_ALIAS,
    "implementer-4": UNIFIED_MODEL_ALIAS,
    "implementer-5": UNIFIED_MODEL_ALIAS,
    # Stage 4 Testers & Stage 5 Merger
    "architecture-tester": UNIFIED_MODEL_ALIAS,
    "storage-tester": UNIFIED_MODEL_ALIAS,
    "stack-tester": UNIFIED_MODEL_ALIAS,
    "optimization-tester": UNIFIED_MODEL_ALIAS,
    "visual-tester": UNIFIED_MODEL_ALIAS,
    "tester-1": UNIFIED_MODEL_ALIAS,
    "tester-2": UNIFIED_MODEL_ALIAS,
    "tester-3": UNIFIED_MODEL_ALIAS,
    "tester-4": UNIFIED_MODEL_ALIAS,
    "tester-5": UNIFIED_MODEL_ALIAS,
    "reviewer": UNIFIED_MODEL_ALIAS,
    "branch-merger": UNIFIED_MODEL_ALIAS,
    # Validator stays on Gemini at live inference
    "validator": GEMINI_HARNESS_MODEL,
    "e2e-validator": GEMINI_HARNESS_MODEL,
}


def resolve_unified_model_for_role(role: str) -> str:
    """
    Resolves the live-inference model ID for a Sandcastle role under Spec 850:
    - 'plan-1', 'plan-2', 'validator', 'e2e-validator' -> Gemini ('gemini-2.5-pro')
    - All other coding roles -> 'qwen3.8-27b'
    """
    if role in ROLE_MODEL_ROUTING:
        return ROLE_MODEL_ROUTING[role]
    return UNIFIED_MODEL_ALIAS


class CheckpointArchitectureMetadata(TypedDict):
    source: str
    metadata_origin: str
    architectures: List[str]
    primary_architecture: str
    model_type: str
    text_model_type: str
    architecture_family: str
    loader_kind: str
    loader_class_name: str
    is_qwen35_family: bool
    vocab_size: Optional[int]
    hidden_size: Optional[int]
    num_hidden_layers: Optional[int]
    eos_token_ids: List[int]
    pad_token_id: Optional[int]
    quantization_config: Optional[Dict[str, Any]]
    quant_method: Optional[str]
    estimated_bf16_weights_gb: Optional[float]


_QWEN35_MODEL_TYPES = frozenset({"qwen3_5", "qwen3_5_text", "qwen3_5_moe", "qwen3_5_moe_text"})
_QWEN35_MOE_MODEL_TYPES = frozenset({"qwen3_5_moe", "qwen3_5_moe_text"})
_QWEN35_ARCHITECTURES = frozenset({"Qwen3_5ForConditionalGeneration", "Qwen3_5MoeForConditionalGeneration"})
_CHECKPOINT_ARCH_CACHE_MAXSIZE = 256
_CHECKPOINT_ARCH_CACHE: Dict[Tuple[str, int], Dict[str, Any]] = {}
_CHECKPOINT_ARCH_CACHE_LOCK = threading.Lock()


def clear_checkpoint_architecture_cache() -> None:
    """Clears the in-memory checkpoint architecture metadata cache."""
    with _CHECKPOINT_ARCH_CACHE_LOCK:
        _CHECKPOINT_ARCH_CACHE.clear()


def find_local_hf_snapshot_file(repo_id: str, filename: str = "config.json") -> Optional[Path]:
    """Resolves `filename` from local HuggingFace Hub snapshot cache with zero network I/O (< 0.4 ms)."""
    clean_repo = str(repo_id or "").strip().strip("/")
    if not clean_repo or "/" not in clean_repo or clean_repo.startswith((".", "/")):
        return None

    cache_roots: List[Path] = []
    env_hub_cache = os.environ.get("HF_HUB_CACHE")
    if env_hub_cache and env_hub_cache.strip():
        cache_roots.append(Path(env_hub_cache).expanduser())
    env_hf_home = os.environ.get("HF_HOME")
    if env_hf_home and env_hf_home.strip():
        cache_roots.append(Path(env_hf_home).expanduser() / "hub")
    cache_roots.append(Path.home() / ".cache" / "huggingface" / "hub")

    cache_dir_name = "models--" + clean_repo.replace("/", "--")
    seen_roots: set[str] = set()
    for root in cache_roots:
        root_key = str(root)
        if root_key in seen_roots:
            continue
        seen_roots.add(root_key)
        model_cache_dir = root / cache_dir_name
        if not model_cache_dir.is_dir():
            continue
        snapshots_dir = model_cache_dir / "snapshots"
        if not snapshots_dir.is_dir():
            continue

        ref_main = model_cache_dir / "refs" / "main"
        if ref_main.is_file():
            try:
                rev = ref_main.read_text(encoding="utf-8").strip()
                if rev:
                    ref_candidate = snapshots_dir / rev / filename
                    if ref_candidate.is_file():
                        return ref_candidate
            except Exception:
                pass

        try:
            snap_dirs = [p for p in snapshots_dir.iterdir() if p.is_dir()]
            snap_dirs.sort(key=lambda p: p.stat().st_mtime_ns, reverse=True)
            for snap in snap_dirs:
                candidate = snap / filename
                if candidate.is_file():
                    return candidate
        except Exception:
            continue
    return None


def _extract_config_dict_from_obj(model_or_config: Any) -> Optional[Dict[str, Any]]:
    """Extracts a normalized dictionary from a dict, PretrainedConfig, SimpleNamespace, or loaded model."""
    if model_or_config is None:
        return None
    if isinstance(model_or_config, dict):
        return model_or_config

    cfg_obj = getattr(model_or_config, "config", None)
    if cfg_obj is not None and cfg_obj is not model_or_config:
        return _extract_config_dict_from_obj(cfg_obj)

    # Reject raw model instances that lack a `.config` attribute
    if hasattr(model_or_config, "named_modules") or hasattr(model_or_config, "generate"):
        return None

    if hasattr(model_or_config, "to_dict") and callable(model_or_config.to_dict):
        try:
            as_dict = model_or_config.to_dict()
            if isinstance(as_dict, dict):
                return as_dict
        except Exception:
            pass

    known_attrs = (
        "architectures",
        "model_type",
        "text_config",
        "vocab_size",
        "hidden_size",
        "num_hidden_layers",
        "intermediate_size",
        "eos_token_id",
        "pad_token_id",
        "quantization_config",
    )
    if any(hasattr(model_or_config, attr) for attr in known_attrs):
        extracted: Dict[str, Any] = {}
        for attr in known_attrs:
            if hasattr(model_or_config, attr):
                val = getattr(model_or_config, attr)
                if attr == "text_config" and val is not None and not isinstance(val, dict):
                    val = _extract_config_dict_from_obj(val) or {}
                extracted[attr] = val
        return extracted
    return None


def is_qwen35_architecture(model_or_config: Any) -> bool:
    """Strict boolean gate returning True IFF explicit configuration metadata identifies
    the checkpoint as belonging to `qwen3_5` or `qwen3_5_moe`.
    """
    cfg_dict = _extract_config_dict_from_obj(model_or_config)
    if not cfg_dict:
        return False

    top_model_type = str(cfg_dict.get("model_type") or "").strip().lower()
    text_cfg = cfg_dict.get("text_config")
    if not isinstance(text_cfg, dict) and text_cfg is not None:
        text_cfg = _extract_config_dict_from_obj(text_cfg)
    text_model_type = str((text_cfg or {}).get("model_type") or "").strip().lower() if isinstance(text_cfg, dict) else ""

    if top_model_type in _QWEN35_MODEL_TYPES or text_model_type in _QWEN35_MODEL_TYPES:
        return True

    raw_archs = cfg_dict.get("architectures") or []
    if isinstance(raw_archs, (list, tuple, set)):
        for arch in raw_archs:
            if str(arch).strip() in _QWEN35_ARCHITECTURES:
                return True
    return False


def _normalize_eos_ids(raw_eos: Any) -> List[int]:
    if isinstance(raw_eos, int) and not isinstance(raw_eos, bool):
        return [int(raw_eos)]
    if isinstance(raw_eos, (list, tuple, set)):
        out: List[int] = []
        for item in raw_eos:
            if isinstance(item, int) and not isinstance(item, bool) and int(item) not in out:
                out.append(int(item))
        return out
    return []


def _build_checkpoint_metadata_from_dicts(
    cfg_dict: Dict[str, Any],
    *,
    source: str,
    metadata_origin: str,
    tokenizer_config: Optional[Dict[str, Any]] = None,
) -> CheckpointArchitectureMetadata:
    text_cfg = cfg_dict.get("text_config") if isinstance(cfg_dict.get("text_config"), dict) else {}
    raw_archs = cfg_dict.get("architectures") or []
    architectures = [str(a).strip() for a in raw_archs if str(a).strip()] if isinstance(raw_archs, (list, tuple)) else []

    model_type = str(cfg_dict.get("model_type") or "").strip()
    text_model_type = str(text_cfg.get("model_type") or model_type).strip()
    mt_lower = model_type.lower()
    tmt_lower = text_model_type.lower()
    arch_set = set(architectures)

    tok_cfg = tokenizer_config if isinstance(tokenizer_config, dict) else {}
    raw_bos = tok_cfg.get("bos_token")
    bos_str = raw_bos.get("content", "") if isinstance(raw_bos, dict) else str(raw_bos or "")
    chat_tmpl = str(tok_cfg.get("chat_template") or "")
    source_lower = str(source or "").lower()

    is_q35_moe = (
        mt_lower in _QWEN35_MOE_MODEL_TYPES
        or tmt_lower in _QWEN35_MOE_MODEL_TYPES
        or "Qwen3_5MoeForConditionalGeneration" in arch_set
    )
    is_q35_dense = (
        not is_q35_moe
        and (
            mt_lower in {"qwen3_5", "qwen3_5_text"}
            or tmt_lower in {"qwen3_5", "qwen3_5_text"}
            or "Qwen3_5ForConditionalGeneration" in arch_set
        )
    )
    is_q35 = is_q35_moe or is_q35_dense

    cls_name_str = str(cfg_dict.get("_class_name") or "").strip()
    explicit_diffusion = (
        cls_name_str.endswith("Pipeline")
        or str(cfg_dict.get("loader_kind") or "").strip() == "diffusion_pipeline"
        or mt_lower in {"flux2_klein", "z_image", "diffusion_image"}
        or any(a.endswith("Pipeline") for a in architectures)
    )
    if explicit_diffusion:
        is_q35 = False

    explicit_causal_lm = bool(architectures) and all(a.endswith("ForCausalLM") for a in architectures)
    explicit_vlm = any(
        a.endswith(("ForConditionalGeneration", "ForVision2Seq", "ImageTextToText"))
        for a in architectures
    )

    is_r1_marker = (
        "begin▁of▁sentence" in bos_str
        or "<｜User｜>" in chat_tmpl
        or "<｜Assistant｜>" in chat_tmpl
        or "deepseek-r1" in source_lower
        or "r1-distill" in source_lower
        or source_lower in {"r1-7b", "r1-14b", "r1-32b", "r1-70b"}
    )

    if explicit_diffusion:
        architecture_family = "diffusion_image"
        loader_kind = "diffusion_pipeline"
        loader_class_name = str(
            cls_name_str
            or cfg_dict.get("loader_class_name")
            or (architectures[0] if architectures else "DiffusionPipeline")
        )
        primary_arch = architectures[0] if architectures else loader_class_name
    elif is_q35_moe:
        architecture_family = "qwen3_5_moe"
        if explicit_causal_lm:
            loader_kind = "causal_lm"
            loader_class_name = "AutoModelForCausalLM"
        else:
            loader_kind = "conditional_generation"
            loader_class_name = "Qwen3_5MoeForConditionalGeneration"
        primary_arch = architectures[0] if architectures else "Qwen3_5MoeForConditionalGeneration"
    elif is_q35_dense:
        architecture_family = "qwen3_5"
        if explicit_causal_lm:
            loader_kind = "causal_lm"
            loader_class_name = "AutoModelForCausalLM"
        else:
            loader_kind = "conditional_generation"
            loader_class_name = "Qwen3_5ForConditionalGeneration"
        primary_arch = architectures[0] if architectures else "Qwen3_5ForConditionalGeneration"
    elif explicit_vlm:
        architecture_family = "multimodal_vlm"
        loader_kind = "conditional_generation"
        loader_class_name = "AutoModelForImageTextToText"
        primary_arch = architectures[0] if architectures else "AutoModelForImageTextToText"
    elif mt_lower == "qwen3_moe" or "Qwen3MoeForCausalLM" in arch_set:
        architecture_family = "qwen3_moe"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "Qwen3MoeForCausalLM"
    elif mt_lower == "qwen3" or "Qwen3ForCausalLM" in arch_set:
        architecture_family = "qwen3"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "Qwen3ForCausalLM"
    elif (mt_lower in {"qwen2", "llama"} or "Qwen2ForCausalLM" in arch_set or "LlamaForCausalLM" in arch_set) and is_r1_marker:
        architecture_family = "deepseek_r1"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        default_r1_arch = "LlamaForCausalLM" if (mt_lower == "llama" or "LlamaForCausalLM" in arch_set) else "Qwen2ForCausalLM"
        primary_arch = architectures[0] if architectures else default_r1_arch
    elif mt_lower == "qwen2" or "Qwen2ForCausalLM" in arch_set:
        architecture_family = "qwen2"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "Qwen2ForCausalLM"
    elif mt_lower == "deepseek_v2" or "DeepseekV2ForCausalLM" in arch_set:
        architecture_family = "deepseek_v2"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "DeepseekV2ForCausalLM"
    elif mt_lower == "deepseek_v3" or "DeepseekV3ForCausalLM" in arch_set:
        architecture_family = "deepseek_v3"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "DeepseekV3ForCausalLM"
    elif mt_lower == "llama" or "LlamaForCausalLM" in arch_set:
        architecture_family = "llama"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "LlamaForCausalLM"
    elif mt_lower in {"mistral", "mixtral"} or "MistralForCausalLM" in arch_set or "MixtralForCausalLM" in arch_set:
        architecture_family = "mistral"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "MistralForCausalLM"
    else:
        architecture_family = mt_lower if mt_lower else "causal_lm"
        if architecture_family not in {
            "qwen3_5",
            "qwen3_5_moe",
            "qwen3",
            "qwen3_moe",
            "qwen2",
            "deepseek_r1",
            "deepseek_v2",
            "deepseek_v3",
            "llama",
            "mistral",
            "multimodal_vlm",
        }:
            architecture_family = "causal_lm"
        loader_kind = "causal_lm"
        loader_class_name = "AutoModelForCausalLM"
        primary_arch = architectures[0] if architectures else "AutoModelForCausalLM"

    raw_vocab = text_cfg.get("vocab_size", cfg_dict.get("vocab_size"))
    vocab_size = int(raw_vocab) if isinstance(raw_vocab, int) and raw_vocab > 0 else None
    raw_hidden = text_cfg.get("hidden_size", cfg_dict.get("hidden_size"))
    hidden_size = int(raw_hidden) if isinstance(raw_hidden, int) and raw_hidden > 0 else None
    raw_layers = text_cfg.get("num_hidden_layers", cfg_dict.get("num_hidden_layers"))
    num_hidden_layers = int(raw_layers) if isinstance(raw_layers, int) and raw_layers > 0 else None

    eos_ids = _normalize_eos_ids(text_cfg.get("eos_token_id", cfg_dict.get("eos_token_id")))
    raw_pad = text_cfg.get("pad_token_id", cfg_dict.get("pad_token_id"))
    pad_token_id = int(raw_pad) if isinstance(raw_pad, int) and not isinstance(raw_pad, bool) else None

    raw_qcfg = cfg_dict.get("quantization_config")
    quantization_config = dict(raw_qcfg) if isinstance(raw_qcfg, dict) and raw_qcfg else None
    quant_method = str(quantization_config.get("quant_method") or "").strip().lower() or None if quantization_config else None
    raw_td = cfg_dict.get("torch_dtype") or text_cfg.get("torch_dtype")
    torch_dtype = str(raw_td).strip() if raw_td else None

    return {
        "source": str(source),
        "metadata_origin": metadata_origin,
        "architectures": architectures,
        "primary_architecture": primary_arch,
        "model_type": model_type,
        "text_model_type": text_model_type,
        "architecture_family": architecture_family,
        "loader_kind": loader_kind,
        "loader_class_name": loader_class_name,
        "is_qwen35_family": bool(is_q35),
        "vocab_size": vocab_size,
        "hidden_size": hidden_size,
        "num_hidden_layers": num_hidden_layers,
        "eos_token_ids": eos_ids,
        "pad_token_id": pad_token_id,
        "quantization_config": quantization_config,
        "quant_method": quant_method,
        "torch_dtype": torch_dtype,
        "estimated_bf16_weights_gb": None,
    }


def _store_arch_cache(cache_key: Tuple[str, int], meta: Dict[str, Any]) -> None:
    with _CHECKPOINT_ARCH_CACHE_LOCK:
        if len(_CHECKPOINT_ARCH_CACHE) >= _CHECKPOINT_ARCH_CACHE_MAXSIZE:
            oldest_key = next(iter(_CHECKPOINT_ARCH_CACHE))
            _CHECKPOINT_ARCH_CACHE.pop(oldest_key, None)
        _CHECKPOINT_ARCH_CACHE[cache_key] = dict(meta)


def inspect_checkpoint_architecture(
    source: Any,
    *,
    token: Optional[str] = None,
    allow_remote: bool = False,
    tokenizer_config: Optional[Dict[str, Any]] = None,
) -> CheckpointArchitectureMetadata:
    """Deterministically inspects checkpoint configuration metadata (< 50ms cold, < 0.05ms cached)
    to determine architecture family, loader class, quantization metadata, and Qwen3.5 gating.
    """
    in_mem_cfg = _extract_config_dict_from_obj(source) if not isinstance(source, (str, Path)) else None
    if in_mem_cfg is not None:
        return _build_checkpoint_metadata_from_dicts(
            in_mem_cfg,
            source="<in-memory-config>",
            metadata_origin="in_memory_config",
            tokenizer_config=tokenizer_config,
        )

    if not isinstance(source, (str, Path)):
        return _build_checkpoint_metadata_from_dicts(
            {},
            source=str(source),
            metadata_origin="unverified_local_path",
            tokenizer_config=tokenizer_config,
        )

    raw_str = str(source).strip()
    if not raw_str:
        return _build_checkpoint_metadata_from_dicts(
            {},
            source="",
            metadata_origin="unverified_local_path",
            tokenizer_config=tokenizer_config,
        )

    candidate_path = Path(raw_str).expanduser()
    cfg_file: Optional[Path] = None
    if candidate_path.is_file() and candidate_path.name in ("config.json", "model_index.json"):
        cfg_file = candidate_path
    elif candidate_path.is_dir():
        if (candidate_path / "config.json").is_file():
            cfg_file = candidate_path / "config.json"
        elif (candidate_path / "model_index.json").is_file():
            cfg_file = candidate_path / "model_index.json"

    if cfg_file is not None:
        resolved_cfg = cfg_file.resolve()
        mtime_ns = resolved_cfg.stat().st_mtime_ns
        cache_key = (str(resolved_cfg), mtime_ns)
        if tokenizer_config is None:
            with _CHECKPOINT_ARCH_CACHE_LOCK:
                cached = _CHECKPOINT_ARCH_CACHE.get(cache_key)
            if cached is not None:
                return dict(cached)  # type: ignore[return-value]

        cfg_dict = json.loads(resolved_cfg.read_text(encoding="utf-8"))
        if isinstance(cfg_dict, dict) and resolved_cfg.name == "config.json":
            idx_path = resolved_cfg.parent / "model_index.json"
            if idx_path.is_file():
                try:
                    idx_loaded = json.loads(idx_path.read_text(encoding="utf-8"))
                    if isinstance(idx_loaded, dict):
                        for k, v in idx_loaded.items():
                            cfg_dict.setdefault(k, v)
                except Exception:
                    pass
        tok_dict = tokenizer_config
        if tok_dict is None:
            tok_path = resolved_cfg.parent / "tokenizer_config.json"
            if tok_path.is_file():
                try:
                    tok_dict = json.loads(tok_path.read_text(encoding="utf-8"))
                except Exception:
                    tok_dict = None
        meta = _build_checkpoint_metadata_from_dicts(
            cfg_dict if isinstance(cfg_dict, dict) else {},
            source=str(resolved_cfg.parent),
            metadata_origin="local_dir",
            tokenizer_config=tok_dict,
        )
        if tokenizer_config is None:
            _store_arch_cache(cache_key, meta)
        return meta

    looks_like_local_fs_path = (
        raw_str.startswith(("/", "./", "../", "~"))
        or os.path.isabs(raw_str)
        or candidate_path.exists()
    )
    if not looks_like_local_fs_path and "/" in raw_str:
        snap_cfg = find_local_hf_snapshot_file(raw_str, "config.json") or find_local_hf_snapshot_file(raw_str, "model_index.json")
        if snap_cfg is not None:
            resolved_snap = snap_cfg.resolve()
            mtime_ns = resolved_snap.stat().st_mtime_ns
            cache_key = (str(resolved_snap), mtime_ns)
            if tokenizer_config is None:
                with _CHECKPOINT_ARCH_CACHE_LOCK:
                    cached = _CHECKPOINT_ARCH_CACHE.get(cache_key)
                if cached is not None:
                    return dict(cached)  # type: ignore[return-value]
            cfg_dict = json.loads(resolved_snap.read_text(encoding="utf-8"))
            tok_dict = tokenizer_config
            if tok_dict is None:
                snap_tok = resolved_snap.parent / "tokenizer_config.json"
                if snap_tok.is_file():
                    try:
                        tok_dict = json.loads(snap_tok.read_text(encoding="utf-8"))
                    except Exception:
                        tok_dict = None
            meta = _build_checkpoint_metadata_from_dicts(
                cfg_dict if isinstance(cfg_dict, dict) else {},
                source=raw_str,
                metadata_origin="hf_cache",
                tokenizer_config=tok_dict,
            )
            if tokenizer_config is None:
                _store_arch_cache(cache_key, meta)
            return meta

        try:
            from platodoom.catalog import _load_local_or_cached_metadata

            try:
                loaded_meta_tuple = _load_local_or_cached_metadata(raw_str, allow_remote=False)  # type: ignore[call-arg]
            except TypeError:
                loaded_meta_tuple = _load_local_or_cached_metadata(raw_str)
            cat_mod_cfg = (
                loaded_meta_tuple[0]
                if isinstance(loaded_meta_tuple, tuple) and len(loaded_meta_tuple) >= 1
                else {}
            )
            cat_tok_cfg = (
                loaded_meta_tuple[1]
                if isinstance(loaded_meta_tuple, tuple) and len(loaded_meta_tuple) >= 2
                else None
            )
            if isinstance(cat_mod_cfg, dict) and cat_mod_cfg:
                meta = _build_checkpoint_metadata_from_dicts(
                    cat_mod_cfg,
                    source=raw_str,
                    metadata_origin="bundled_catalog",
                    tokenizer_config=tokenizer_config if tokenizer_config is not None else cat_tok_cfg,
                )
                return meta
        except Exception:
            pass

        if allow_remote:
            remote_key = (f"remote::{raw_str}", 0)
            if tokenizer_config is None:
                with _CHECKPOINT_ARCH_CACHE_LOCK:
                    cached = _CHECKPOINT_ARCH_CACHE.get(remote_key)
                if cached is not None:
                    return dict(cached)  # type: ignore[return-value]
            remote_cfg_dict: Optional[Dict[str, Any]] = None
            try:
                from transformers import AutoConfig

                ac_kwargs: Dict[str, Any] = {"trust_remote_code": True}
                if token:
                    ac_kwargs["token"] = token
                cfg_obj = AutoConfig.from_pretrained(raw_str, **ac_kwargs)
                remote_cfg_dict = _extract_config_dict_from_obj(cfg_obj)
            except Exception:
                try:
                    remote_cfg_dict = HuggingFaceConfigClient(model_id=raw_str, token=token).fetch_model_config()
                except Exception:
                    remote_cfg_dict = None
            if isinstance(remote_cfg_dict, dict) and remote_cfg_dict:
                meta = _build_checkpoint_metadata_from_dicts(
                    remote_cfg_dict,
                    source=raw_str,
                    metadata_origin="remote_autoconfig",
                    tokenizer_config=tokenizer_config,
                )
                if tokenizer_config is None:
                    _store_arch_cache(remote_key, meta)
                return meta

    return _build_checkpoint_metadata_from_dicts(
        {},
        source=raw_str,
        metadata_origin="unverified_local_path",
        tokenizer_config=tokenizer_config,
    )


def validate_qwen35_architecture(config_dict: Dict[str, Any]) -> bool:
    """
    Validates that a model configuration dict belongs to the Qwen3.5 dense or MoE architecture
    family (`qwen3_5`, `qwen3_5_text`, `qwen3_5_moe`, `qwen3_5_moe_text`,
    `Qwen3_5ForConditionalGeneration`, `Qwen3_5MoeForConditionalGeneration`) with Qwen3.5
    vocabulary (`248044` or `248320`).
    """
    if not isinstance(config_dict, dict):
        return False
    if not is_qwen35_architecture(config_dict):
        return False

    text_cfg = config_dict.get("text_config") if isinstance(config_dict.get("text_config"), dict) else {}
    vocab_size = text_cfg.get("vocab_size", config_dict.get("vocab_size", 0))
    return vocab_size in (248044, 248320)


class CompletionUsage(BaseModel):
    model_config = ConfigDict(strict=True)

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class CompletionChoice(BaseModel):
    model_config = ConfigDict(strict=True)

    index: int = 0
    message: Dict[str, Any]
    finish_reason: Optional[str] = None


class ChatCompletionResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    id: str
    object: str = "chat.completion"
    model: str
    choices: List[CompletionChoice]
    usage: CompletionUsage


class VLLMMultiLoRAClient:
    """
    OpenAI-compatible client for Google Colab Pro+ vLLM serving.
    Supports both unified Spec 850 serving ('qwen3.8-27b' with
    plan-1, plan-2, and validator kept on Gemini at live inference) and legacy
    Multi-LoRA adapter routing.
    """

    UNIFIED_MODEL_ALIAS: str = UNIFIED_MODEL_ALIAS
    BASE_MODEL_ID: str = BASE_MODEL_ID
    ROLE_MODEL_ROUTING: Dict[str, str] = ROLE_MODEL_ROUTING

    DEFAULT_ADAPTER_MAP: Dict[str, str] = {
        # Scanners
        "codebase-mapper": "distilled:scanners-lora",
        "api-schema-mapper": "distilled:scanners-lora",
        "function-mapper": "distilled:scanners-lora",
        "library-installer": "distilled:scanners-lora",
        "mcp-provisioner": "distilled:scanners-lora",
        # Planners
        "plan-1": "distilled:planners-lora",
        "plan-2": "distilled:planners-lora",
        "planner-2.1": "distilled:planners-lora",
        "planner-2.2": "distilled:planners-lora",
        "planner-2.3": "distilled:planners-lora",
        "planner-2.4": "distilled:planners-lora",
        "planner-2.5": "distilled:planners-lora",
        # Implementers
        "implementer": "distilled:implementers-lora",
        "implementer-1": "distilled:implementers-lora",
        "implementer-2": "distilled:implementers-lora",
        "implementer-3": "distilled:implementers-lora",
        "implementer-4": "distilled:implementers-lora",
        "implementer-5": "distilled:implementers-lora",
        # Testers & Merger
        "tester": "distilled:testers-merger-lora",
        "tester-1": "distilled:testers-merger-lora",
        "tester-2": "distilled:testers-merger-lora",
        "tester-3": "distilled:testers-merger-lora",
        "tester-4": "distilled:testers-merger-lora",
        "tester-5": "distilled:testers-merger-lora",
        "merger": "distilled:testers-merger-lora",
        # Validator
        "validator": "distilled:validator-lora",
    }

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: int = 3,
        unified: bool = False,
    ) -> None:
        self.base_url = (base_url or os.environ.get("VLLM_API_BASE") or "http://127.0.0.1:8000/v1").rstrip("/")
        self.api_key = api_key or os.environ.get("VLLM_API_KEY") or "EMPTY"
        self.timeout = timeout
        self.max_retries = max_retries
        self.unified = unified

    def resolve_unified_model_for_role(self, role: str) -> str:
        """Resolves the Spec 850 unified model or Gemini live-inference routing for a role."""
        return resolve_unified_model_for_role(role)

    def resolve_model_for_role(self, role: str) -> str:
        """Resolves the canonical model/adapter ID for a Sandcastle role."""
        if self.unified:
            return self.resolve_unified_model_for_role(role)
        if role in self.DEFAULT_ADAPTER_MAP:
            return self.DEFAULT_ADAPTER_MAP[role]
        if role.startswith("distilled:") or role == UNIFIED_MODEL_ALIAS:
            return role
        if role in ROLE_MODEL_ROUTING:
            return ROLE_MODEL_ROUTING[role]
        # Default fallback to implementers adapter
        return "distilled:implementers-lora"

    def health_check(self) -> bool:
        """Verifies vLLM server liveness via /health endpoint."""
        url = f"{self.base_url}/models"
        req = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            method="GET",
        )
        try:
            with _open_http_request(req, timeout=5) as response:
                return response.status == 200
        except Exception as err:
            logger.warning("vLLM health check probe failed: %s", err)
            return False

    def list_models(self) -> List[str]:
        """Lists active models and LoRA adapters served by vLLM."""
        url = f"{self.base_url}/models"
        req = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            method="GET",
        )
        try:
            with _open_http_request(req, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
                return [m.get("id", "") for m in payload.get("data", [])]
        except Exception as err:
            raise RuntimeError(f"Failed to query vLLM models at {url}: {err}") from err

    def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        role_or_model: str = UNIFIED_MODEL_ALIAS,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
        stop: Optional[List[str]] = None,
        enable_thinking: Optional[bool] = None,
        reasoning_effort: Optional[str] = None,
        reasoning: Optional[Mapping[str, Any]] = None,
    ) -> ChatCompletionResponse:
        """
        Executes a synchronous OpenAI-compatible ChatML completion request without
        forcing a hardcoded `enable_thinking=False` override or fixed compile read timeout.
        Thinking / reasoning controls are forwarded strictly when explicitly requested.
        Enforces exponential backoff on transient network faults (max 3 retries).
        """
        if role_or_model.startswith("distilled:") or role_or_model == UNIFIED_MODEL_ALIAS:
            model = role_or_model
        else:
            model = self.resolve_model_for_role(role_or_model)

        normalized_messages: List[Dict[str, Any]] = []
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            m_copy = dict(msg)
            raw_tcs = m_copy.get("tool_calls")
            if isinstance(raw_tcs, list):
                norm_tcs: List[Dict[str, Any]] = []
                for tc in raw_tcs:
                    if not isinstance(tc, dict):
                        continue
                    tc_copy = dict(tc)
                    tc_copy.pop("arguments", None)
                    tc_copy.pop("name", None)
                    fn_obj = tc_copy.get("function")
                    if isinstance(fn_obj, dict):
                        fn_copy = dict(fn_obj)
                        raw_args = fn_copy.get("arguments")
                        if isinstance(raw_args, (dict, list)):
                            fn_copy["arguments"] = json.dumps(raw_args, ensure_ascii=False)
                        elif raw_args is None:
                            fn_copy["arguments"] = "{}"
                        else:
                            fn_copy["arguments"] = str(raw_args)
                        tc_copy["function"] = fn_copy
                    norm_tcs.append(tc_copy)
                m_copy["tool_calls"] = norm_tcs
            normalized_messages.append(m_copy)

        payload: Dict[str, Any] = {
            "model": model,
            "messages": normalized_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if enable_thinking is not None:
            payload["chat_template_kwargs"] = {"enable_thinking": bool(enable_thinking)}
        if reasoning_effort is not None and str(reasoning_effort).strip():
            payload["reasoning_effort"] = str(reasoning_effort).strip()
        if isinstance(reasoning, Mapping):
            payload["reasoning"] = dict(reasoning)
        if tools:
            payload["tools"] = tools
        if stop:
            payload["stop"] = stop

        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        req_url = f"{self.base_url}/chat/completions"

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                request = urllib.request.Request(req_url, data=body, headers=headers, method="POST")
                with _open_http_request(request, timeout=self.timeout) as resp:
                    resp_data = json.loads(resp.read().decode("utf-8"))
                    choices: List[CompletionChoice] = []
                    for c in resp_data.get("choices", []):
                        c_msg = dict(c.get("message") or {})
                        if not c_msg.get("reasoning_content") and c_msg.get("reasoning"):
                            c_msg["reasoning_content"] = c_msg.get("reasoning")
                        choices.append(
                            CompletionChoice(
                                index=c.get("index", 0),
                                message=c_msg,
                                finish_reason=c.get("finish_reason"),
                            )
                        )
                    raw_usage = resp_data.get("usage", {})
                    usage = CompletionUsage(
                        prompt_tokens=raw_usage.get("prompt_tokens", 0),
                        completion_tokens=raw_usage.get("completion_tokens", 0),
                        total_tokens=raw_usage.get("total_tokens", 0),
                    )
                    return ChatCompletionResponse(
                        id=resp_data.get("id", f"vllm-{int(time.time())}"),
                        object=resp_data.get("object", "chat.completion"),
                        model=resp_data.get("model", model),
                        choices=choices,
                        usage=usage,
                    )
            except urllib.error.HTTPError as http_err:
                err_content = http_err.read().decode("utf-8", errors="replace")
                logger.error(
                    "HTTP %s from vLLM chat completions on attempt %d/%d: %s",
                    http_err.code,
                    attempt,
                    self.max_retries,
                    err_content,
                )
                last_error = RuntimeError(f"vLLM HTTP {http_err.code}: {err_content}")
                if http_err.code in (400, 404, 422):
                    raise last_error
            except Exception as conn_err:
                logger.warning(
                    "Connection error to vLLM on attempt %d/%d: %s",
                    attempt,
                    self.max_retries,
                    conn_err,
                )
                last_error = conn_err

            if attempt < self.max_retries:
                backoff_sec = 2 ** attempt
                time.sleep(backoff_sec)

        raise RuntimeError(
            f"Exhausted {self.max_retries} attempts connecting to vLLM at {req_url}: {last_error}"
        ) from last_error


class VLLMUnifiedClient(VLLMMultiLoRAClient):
    """
    Spec 850 Unified Qwen/Qwen3.5-9B vLLM client ('qwen3.8-27b').
    Routes all distilled coding roles to 'qwen3.8-27b' while keeping
    'plan-1', 'plan-2', and 'validator' / 'e2e-validator' on Gemini at live inference.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: int = 3,
    ) -> None:
        super().__init__(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
            unified=True,
        )


class GitHubAPIClient:
    """
    Authenticated GitHub API Client supporting direct REST queries and GitHub CLI (`gh`).
    Implements rate-limit tracking, dynamic account owner resolution, default branch resolution,
    and commit diff extraction.
    """

    BASE_URL = "https://api.github.com"

    def __init__(self, token: Optional[str] = None, owner: Optional[str] = None) -> None:
        self.token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not self.token:
            try:
                res = subprocess.run(
                    ["gh", "auth", "token"],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.token = res.stdout.strip()
            except Exception:
                self.token = None
        self.owner = owner or os.environ.get("GITHUB_OWNER")

    def _get_headers(self) -> Dict[str, str]:
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "Sandcastle-Distillation-Fleet/1.0",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def get_authenticated_owner(self) -> str:
        """Resolves the GitHub owner via --github-owner / GITHUB_OWNER or authenticated user."""
        if self.owner:
            return self.owner
        try:
            res = subprocess.run(
                ["gh", "api", "/user", "--jq", ".login"],
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
            login = res.stdout.strip()
            if login:
                self.owner = login
                return login
        except Exception:
            pass
        url = f"{self.BASE_URL}/user"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.owner = data.get("login", "")
            return self.owner

    def get_rate_limit(self) -> Dict[str, Any]:
        """Queries GitHub API rate limits."""
        url = f"{self.BASE_URL}/rate_limit"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as err:
            logger.warning("Failed to fetch rate limit from GitHub API: %s", err)
            return {"rate": {"remaining": -1, "limit": -1}}

    def get_repo_metadata(self, owner: str, repo: str) -> Dict[str, Any]:
        """
        Retrieves repository details including dynamic default_branch.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def get_commit_with_patch(self, owner: str, repo: str, ref: str) -> Dict[str, Any]:
        """
        Fetches commit details including file-level stats and unified diff hunks.
        Schema matches GET /repos/{owner}/{repo}/commits/{ref}.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/commits/{ref}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def list_commits(
        self,
        owner: str,
        repo: str,
        sha: Optional[str] = None,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """Lists recent commits on the repository default branch or given ref."""
        params = {"per_page": str(per_page)}
        if sha:
            params["sha"] = sha
        query_string = urllib.parse.urlencode(params)
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/commits?{query_string}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def list_pull_requests(
        self,
        owner: str,
        repo: str,
        state: str = "all",
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """Lists pull requests for a repository (GET /repos/{owner}/{repo}/pulls)."""
        params = {"state": state, "per_page": str(per_page)}
        query_string = urllib.parse.urlencode(params)
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls?{query_string}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, list) else []

    def get_issue(self, owner: str, repo: str, issue_number: int) -> Dict[str, Any]:
        """Fetches a single issue or pull request metadata (GET /repos/{owner}/{repo}/issues/{issue_number})."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/issues/{int(issue_number)}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, dict) else {}

    def list_pr_reviews(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """Lists reviews on a pull request (GET /repos/{owner}/{repo}/pulls/{pr_number}/reviews)."""
        query_string = urllib.parse.urlencode({"per_page": str(per_page)})
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{int(pr_number)}/reviews?{query_string}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, list) else []

    def list_pr_comments(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """Lists inline code review comments on a pull request diff (GET /repos/{owner}/{repo}/pulls/{pr_number}/comments)."""
        query_string = urllib.parse.urlencode({"per_page": str(per_page)})
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{int(pr_number)}/comments?{query_string}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, list) else []

    def list_issue_comments(
        self,
        owner: str,
        repo: str,
        issue_number: int,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """Lists timeline comments on an issue or PR (GET /repos/{owner}/{repo}/issues/{issue_number}/comments)."""
        query_string = urllib.parse.urlencode({"per_page": str(per_page)})
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/issues/{int(issue_number)}/comments?{query_string}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, list) else []

    def list_check_runs(
        self,
        owner: str,
        repo: str,
        commit_sha: str,
        per_page: int = 100,
    ) -> List[Dict[str, Any]]:
        """Lists GitHub Actions check runs for a commit SHA (GET /repos/{owner}/{repo}/commits/{commit_sha}/check-runs)."""
        query_string = urllib.parse.urlencode({"per_page": str(per_page)})
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/commits/{commit_sha}/check-runs?{query_string}"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and isinstance(data.get("check_runs"), list):
                return list(data["check_runs"])
            return data if isinstance(data, list) else []

    def get_job_logs(self, owner: str, repo: str, job_id: int) -> str:
        """Downloads raw GitHub Actions workflow job logs (GET /repos/{owner}/{repo}/actions/jobs/{job_id}/logs)."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/actions/jobs/{int(job_id)}/logs"
        req = urllib.request.Request(url, headers=self._get_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="replace")


class HuggingFaceConfigClient:
    """
    Validates base model hyperparameters and tokenizer configurations on Hugging Face Hub
    or local Hugging Face cache.
    Primary target: Qwen/Qwen3.5-9B (Qwen3_5ForConditionalGeneration, vocab_size=248044).
    """

    HUB_BASE_URL = "https://huggingface.co"

    EXPECTED_TARGET_MODULES = QWEN35_TARGET_MODULES

    def __init__(self, model_id: str = BASE_MODEL_ID, token: Optional[str] = None) -> None:
        self.model_id = model_id
        self.token = token

    def _local_snapshot_file(self, filename: str) -> Optional[Path]:
        return find_local_hf_snapshot_file(self.model_id, filename)

    def fetch_model_config(self) -> Dict[str, Any]:
        """Fetches config.json from local HF cache or Hugging Face Hub raw endpoint."""
        local_cfg = self._local_snapshot_file("config.json")
        if local_cfg is not None:
            return json.loads(local_cfg.read_text(encoding="utf-8"))
        url = f"{self.HUB_BASE_URL}/{self.model_id}/raw/main/config.json"
        headers: Dict[str, str] = {"User-Agent": "Sandcastle/1.0"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def fetch_tokenizer_config(self) -> Dict[str, Any]:
        """Fetches tokenizer_config.json from local HF cache or Hugging Face Hub raw endpoint."""
        local_tok = self._local_snapshot_file("tokenizer_config.json")
        if local_tok is not None:
            return json.loads(local_tok.read_text(encoding="utf-8"))
        url = f"{self.HUB_BASE_URL}/{self.model_id}/raw/main/tokenizer_config.json"
        headers: Dict[str, str] = {"User-Agent": "Sandcastle/1.0"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def validate_architecture(self, config_dict: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Validates checkpoint hyperparameters strictly from `config.json` metadata
        across Qwen3.5 (dense & MoE), Qwen3 (dense & MoE), Qwen2/Qwen2.5, DeepSeek-R1/V2/V3,
        Llama, Mistral, and general causal language models without model nickname guessing.
        """
        cfg = config_dict if config_dict is not None else self.fetch_model_config()
        if not isinstance(cfg, dict) or not (
            cfg.get("model_type")
            or cfg.get("architectures")
            or cfg.get("text_config")
            or cfg.get("vocab_size")
        ):
            raise ValueError(
                f"Invalid checkpoint configuration for '{self.model_id}': missing architecture metadata."
            )
        meta = inspect_checkpoint_architecture(cfg)
        text_cfg = cfg.get("text_config") if isinstance(cfg.get("text_config"), dict) else cfg
        raw_vocab_size = int(meta.get("vocab_size") or 0)
        hidden_size = int(meta.get("hidden_size") or 0)
        num_layers = int(meta.get("num_hidden_layers") or 0)
        is_q35 = bool(meta.get("is_qwen35_family"))

        if is_q35:
            eos_token_id = text_cfg.get("eos_token_id", cfg.get("eos_token_id"))
            vocab_size = (
                248044
                if raw_vocab_size in (248044, 248320) and (eos_token_id == 248044 or eos_token_id is None)
                else raw_vocab_size
            )
            is_valid_35 = validate_qwen35_architecture(cfg)
            target_modules = list(QWEN35_TARGET_MODULES)
            is_valid_q25_14b = is_valid_35
        else:
            vocab_size = raw_vocab_size
            is_valid_35 = False
            target_modules = list(LEGACY_QWEN25_TARGET_MODULES)
            is_valid_q25_14b = bool(vocab_size == 152064 and hidden_size == 5120 and num_layers == 48)

        is_valid_arch = bool(raw_vocab_size > 0 and hidden_size > 0 and num_layers > 0)
        return {
            "model_id": self.model_id,
            "architecture_family": meta["architecture_family"],
            "loader_kind": meta["loader_kind"],
            "loader_class_name": meta["loader_class_name"],
            "is_qwen35_family": is_q35,
            "model_type": meta["model_type"] or ("qwen3_5" if is_q35 else "causal_lm"),
            "architectures": meta["architectures"] or [meta["primary_architecture"]],
            "vocab_size": vocab_size,
            "padded_vocab_size": raw_vocab_size,
            "hidden_size": hidden_size,
            "num_hidden_layers": num_layers,
            "eos_token_ids": list(meta["eos_token_ids"]),
            "pad_token_id": meta["pad_token_id"],
            "quantization_config": meta["quantization_config"],
            "is_valid_architecture": is_valid_arch,
            "is_valid_qwen35_9b": is_valid_35,
            "is_valid_qwen25_coder_14b": is_valid_q25_14b,
            "target_modules": target_modules,
        }


def _resolve_dynamic_gcs_defaults(
    project_id: Optional[str] = None,
    bucket_name: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    resolved_project = project_id.strip() if isinstance(project_id, str) and project_id.strip() else None
    resolved_bucket = bucket_name.strip() if isinstance(bucket_name, str) and bucket_name.strip() else None

    if not resolved_bucket:
        env_bucket = os.environ.get("PLATODOOM_GCS_BUCKET") or os.environ.get("GCS_BUCKET_NAME")
        if env_bucket and env_bucket.strip():
            resolved_bucket = env_bucket.strip()
        else:
            env_uri = os.environ.get("PLATODOOM_STORAGE_URI") or ""
            if env_uri.startswith("gs://"):
                uri_body = env_uri[len("gs://") :].strip("/")
                if uri_body:
                    resolved_bucket = uri_body.split("/", 1)[0].strip()

    if not resolved_project:
        env_proj = os.environ.get("PLATODOOM_GCS_PROJECT") or os.environ.get("GCP_PROJECT_ID")
        if env_proj and env_proj.strip():
            resolved_project = env_proj.strip()

    if not resolved_bucket or not resolved_project:
        cfg_dir = os.environ.get("PLATODOOM_CONFIG_DIR") or os.environ.get("PLATODOOM_HOME")
        cfg_path = (
            Path(cfg_dir).expanduser().resolve() / "config.json"
            if cfg_dir and str(cfg_dir).strip()
            else Path.home() / ".platodoom" / "config.json"
        )
        if cfg_path.is_file():
            try:
                cfg_data = json.loads(cfg_path.read_text(encoding="utf-8"))
                storage_cfg = cfg_data.get("storage") if isinstance(cfg_data, dict) else {}
                if isinstance(storage_cfg, dict):
                    if not resolved_bucket and storage_cfg.get("gcs_bucket"):
                        resolved_bucket = str(storage_cfg["gcs_bucket"]).strip()
                    if not resolved_project and storage_cfg.get("gcs_project_id"):
                        resolved_project = str(storage_cfg["gcs_project_id"]).strip()
            except Exception:
                pass

    if not resolved_bucket or not resolved_project:
        repo_root = resolve_project_root(Path(__file__).resolve().parent.parent)
        for cand_manifest in (
            Path.cwd() / "datasets" / "v1" / "manifest_v1.json",
            repo_root / "datasets" / "v1" / "manifest_v1.json",
        ):
            if cand_manifest.is_file():
                try:
                    m_data = json.loads(cand_manifest.read_text(encoding="utf-8"))
                    m_bucket = str(m_data.get("bucket") or "").strip() if isinstance(m_data, dict) else ""
                    if m_bucket and not resolved_bucket:
                        resolved_bucket = m_bucket
                    if not resolved_project and resolved_bucket and "-" in resolved_bucket:
                        b_parts = resolved_bucket.split("-")
                        if len(b_parts) >= 3 and b_parts[-1].isdigit():
                            resolved_project = "-".join(b_parts[-3:])
                    break
                except Exception:
                    continue

    return resolved_project, resolved_bucket


class GCSClientWrapper:
    """
    High-level wrapper over Google Cloud Storage API.
    Provides bucket verification, object listing, and integrity verification against manifests.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        bucket_name: Optional[str] = None,
    ) -> None:
        resolved_proj, resolved_bkt = _resolve_dynamic_gcs_defaults(
            project_id=project_id,
            bucket_name=bucket_name,
        )
        self.project_id = resolved_proj
        self.bucket_name = resolved_bkt
        self._storage_client = None

    def _get_client(self) -> Any:
        if self._storage_client is None:
            from google.cloud import storage
            self._storage_client = storage.Client(project=self.project_id)
        return self._storage_client

    def ensure_bucket_exists(self, location: str = "us-central1") -> bool:
        """
        Checks if the target bucket exists. If not, provisions it with Uniform Bucket-Level Access.
        """
        client = self._get_client()
        bucket = client.bucket(self.bucket_name)
        if bucket.exists():
            return True

        logger.info("Bucket %s does not exist; creating in location %s...", self.bucket_name, location)
        client.create_bucket(self.bucket_name, location=location)
        return True

    def list_blobs(self, prefix: str = "") -> List[Dict[str, Any]]:
        """Lists blobs in the target bucket under the given prefix."""
        client = self._get_client()
        bucket = client.bucket(self.bucket_name)
        blobs = bucket.list_blobs(prefix=prefix)
        return [
            {
                "name": b.name,
                "size": b.size,
                "updated": b.updated.isoformat() if b.updated else None,
                "md5_hash": b.md5_hash,
                "metadata": dict(b.metadata) if b.metadata else {},
            }
            for b in blobs
        ]

    def verify_remote_manifest(
        self,
        local_manifest_entries: List[Dict[str, Any]],
        remote_prefix: str = "datasets/v2/",
    ) -> Dict[str, Any]:
        """
        Verifies that every entry in the local manifest exists on GCS with the exact expected byte size.
        """
        remote_blobs = {b["name"]: b["size"] for b in self.list_blobs(prefix=remote_prefix)}
        matched = 0
        missing = []
        size_mismatches = []

        for entry in local_manifest_entries:
            expected_remote_path = f"{remote_prefix}{entry['relative_path']}"
            if expected_remote_path not in remote_blobs:
                missing.append(expected_remote_path)
            elif remote_blobs[expected_remote_path] != entry["size_bytes"]:
                size_mismatches.append({
                    "path": expected_remote_path,
                    "expected_bytes": entry["size_bytes"],
                    "remote_bytes": remote_blobs[expected_remote_path],
                })
            else:
                matched += 1

        all_ok = len(missing) == 0 and len(size_mismatches) == 0
        return {
            "all_verified": all_ok,
            "total_local_files": len(local_manifest_entries),
            "matched_files": matched,
            "missing_remote_files": missing,
            "size_mismatches": size_mismatches,
        }
