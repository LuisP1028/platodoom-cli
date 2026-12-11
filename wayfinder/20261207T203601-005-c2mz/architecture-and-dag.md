# System Architecture, Module Contracts & Execution DAG — Functional Specification 006

**Run ID:** `20261207T203601-005-c2mz`  
**Target Specification:** `functional_specification_006.md` (`wayfinder/20261207T203601-005-c2mz/refined-specification.md`)  
**Codebase Map:** `wayfinder/20261207T203601-005-c2mz/codebase-map.md`  
**Domain Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. System Architecture, End-to-End Dataflow & Project Logic

### 1.1 Architectural Principles & Boundaries
1. **Single-Source Catalog Integrity with Synced Standalone Supervisor:**
   `platodoom/catalog.py` remains the authoritative catalog, precision, hardware-gating, safetensors-header, KV-footprint, parser, and download-filter source of truth. Because `curation/colab_server.py` executes standalone inside Colab Cell 4 (where `platodoom` is not installed as a wheel, hitting its `except ImportError:` fallback at `curation/colab_server.py:898`), its `_SUPERVISOR_MODEL_SPECS` and fallback helper block (`curation/colab_server.py:899-1293`) MUST stay structurally and mathematically synchronized with `platodoom/catalog.py`, while `build_vllm_serve_args` and `switch_model` consume the unified contracts cleanly.
2. **Strict Runtime Engine Isolation (Zero Regression on `vLLM 0.33.0`):**
   Non-Qwen4 models (all 14 existing text models and 3 diffusion models) continue using `/opt/vllm-venv` (`vllm==0.33.0`, `transformers>=4.49.0`) with **zero** package or flag changes. Qwen4 models (`model_type == "qwen4_moe"` / alias in `{"qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b"}`) route exclusively to an isolated virtual environment `/opt/vllm-qwen4-venv` containing a pinned Qwen4-capable upstream vLLM wheel, `transformers>=5.27.0`, `tiktoken`, `ninja`, `pillow`, `hf_transfer`, and `fastsafetensors`.
3. **Physical-Reality Memory & Hardware Accounting (No Hacks, Fail Fast):**
   - Underpowered GPUs (`T4`, `L4`, `A100` 40 GB), TPUs (`v5e-1`, `v6e-1`), and invalid tier/precision combinations (`BF16` or `NVFP4` on `H100`/`A100-80GB`, or `qwen4-obliteratus-35b` on anything below `G4`) fail fast at catalog/preflight validation before Colab provisioning or hot-swap begins.
   - Local safetensors header inspection (`<= 50 ms`, zero network I/O, zero tensor-body reads) separates CPU-offloaded Per-Layer N-gram Embeddings (`*ple_embedding.ngram_embedding*` -> `offloaded_ple_host_ram_gib`) from GPU-resident weights (`estimated_gpu_weights_gib`), and detects native MTP tensors (`mtp.*` / `model.mtp.*` -> `has_mtp_weights`).
   - Hybrid `qwen4_moe` memory budgeting models 30 constant-state Gated DeltaNet (GDN) layers + 10 Qwen Sparse Attention (QSA) layers (2 KV heads × 256 head dim + 4×-compressed indexer KV) under `nvfp4` (`H100`/`G4`) vs `auto`/BF16 (`A100-80GB`) KV cache dtypes, plus host system RAM validation (`>= 28 GB` for FP8/NVFP4, `>= 48 GB` for BF16).
4. **Universal Interactive Pre-Boot `Vision? [y/N]:` Flow:**
   A single shared pre-boot prompt helper drives both initial CLI launch (`platodoom/cli.py`) and interactive REPL startup/model switching (`platodoom/repl.py`, `platodoom/session.py`), covering every vision-capable model (`qwen-9b`, `qwen-27b`, `qwen3.8-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`) while deterministically auto-skipping non-vision models, warm-GPU re-attachments, explicit `--vision`/`--no-vision` overrides, and non-interactive/scripted invocations.

---

### 1.2 End-to-End Runtime Dataflow

```text
[1. Operator Invocation]
  platodoom [-m <alias[@prec]>] [-g <tier>] [--vision | --no-vision] [--non-interactive|-p|--json|--dry-run|--no-colab|--new-gpu]
        │
        ▼
[2. Catalog, Tier & Precision Preflight] (platodoom/catalog.py)
  resolve_model_profile(model) -> validate_model_gpu_compatibility(model, gpu_tier, precision)
    ├─ Fails fast on: T4/L4/A100(40GB)/v5e-1/v6e-1 for Qwen4; BF16/NVFP4 on H100/A100-80GB;
    │                 non-G4 for qwen4-obliteratus-35b; unsupported @precision (e.g. obliteratus@FP8)
    └─ Passes -> canonical alias, allowed precision, repo_id, is_vision_capable
        │
        ▼
[3. Warm Discovery & Pre-Boot Vision Gate] (platodoom/cli.py -> platodoom/session.py -> platodoom/repl.py)
  Case A: Warm GPU attached (no --new-gpu, model matches)
    └─ Skip Vision? prompt; inspect /v1/models live `vision` state:
       ├─ If explicit --vision (enable_vision=True) and warm GPU vision==False -> Fail fast (or explicit reload)
       └─ Else inherit live warm `vision` state into session.warm_vision_enabled & status display
  Case B: Cold GPU boot OR /model switch requiring new GPU / model reload
    └─ should_prompt_preboot_vision(...)
       ├─ True (interactive TTY, model is vision-capable, enable_vision is None, not scripted/dry-run/no-colab):
       │    Render `Vision? [y/N]: `
       │      ├─ Enter / n / no  -> enable_vision = False (--language-model-only)
       │      ├─ y / yes         -> enable_vision = True  (multimodal VLM)
       │      ├─ invalid         -> print `Please enter y or n (Enter for No)` & re-prompt
       │      └─ Ctrl+C / EOF    -> clean exit (exit 130 / 0), zero Colab launch, zero lease acquisition
       └─ False -> enable_vision stays explicit CLI value or defaults silently to False
        │
        ▼
[4. Colab Notebook Synthesis & Provisioning] (scripts/provision_colab_serving.py)
  PlatoSession.ensure_endpoint() -> ensure_colab_serving_endpoint(..., enable_vision=session.enable_vision)
    ├─ Propagate `enable_vision` to:
    │    _build_cell1_setup_code, synthesize_colab_notebook_json, sync_serve_notebook_to_google_drive,
    │    _write_ephemeral_local_notebook, spawn_directory_keepalive_daemon, _attempt_inplace_endpoint_model_switch
    ├─ Cell 1 (_build_cell1_setup_code):
    │    ├─ Non-Qwen4: /opt/vllm-venv (vllm==0.33.0, unchanged) + PLATODOOM_VLLM_BIN=/opt/vllm-venv/bin/vllm
    │    └─ Qwen4:     /opt/vllm-qwen4-venv (pinned Qwen4 vLLM wheel, transformers>=5.27.0, tiktoken, ninja, pillow, hf_transfer, fastsafetensors)
    │                  + PLATODOOM_VLLM_BIN=/opt/vllm-qwen4-venv/bin/vllm (fail fast on error; zero fallback to 0.33.0)
    └─ Cell 3 (_build_cell3_dual_source_code):
         snapshot_download(..., ignore_patterns=resolve_download_ignore_patterns(...))
         -> strictly excludes `*.gguf` & `gguf/*` (saves 94.6 GB on OBLITERATUS) while keeping *.py, tiktoken.model, chat_template.jinja, tokenizer-compat/, configs, safetensors
        │
        ▼
[5. Cell 4 Colab Supervisor & Native vLLM Launch] (curation/colab_server.py)
  switch_model(...) / _default_spawn_vllm_process_slot(...) -> build_vllm_serve_args(...)
    ├─ Hot-swap engine routing: if target is Qwen4 & /opt/vllm-qwen4-venv/bin/vllm missing -> provision on demand (fail fast on error)
    ├─ Local header scan (<=50ms): inspect_local_checkpoint_footprint_gib(ckpt_path, language_model_only=not enable_vlm)
    │    -> excludes *ple_embedding.ngram_embedding* from GPU weights; returns offloaded_ple_host_ram_gib & has_mtp_weights
    ├─ Host-RAM guard: verify Colab host RAM >= ple_host_ram_gib + OS headroom (>=28 GB FP8/NVFP4, >=48 GB BF16)
    ├─ Physical VRAM budget: compute_physical_vllm_memory_budget(..., kv_cache_dtype="nvfp4" on H100/G4 else "auto" on A100-80GB)
    ├─ Vision guard: if enable_vlm, require preprocessor_config.json & net_kv_pool_gib >= 6.0 GiB (fail fast; never drop vision silently)
    └─ Spawn `/opt/vllm-qwen4-venv/bin/vllm serve <ckpt>` with:
         --trust-remote-code --disable-flashinfer-autotune
         --reasoning-parser qwen4 --enable-auto-tool-choice --tool-call-parser qwen4
         --kv-cache-dtype nvfp4 --attention-config.indexer_kv_dtype fp8  (H100/G4) | --kv-cache-dtype auto (A100-80GB)
         --max-model-len <up to 1048576>
         [--language-model-only] (when Vision OFF) | [--limit-mm-per-prompt '{"image": 8, "video": 0}'] (when Vision ON)
         [--speculative-config '{"method":"mtp","num_speculative_tokens":3,...}'] (ONLY when has_mtp_weights==True & not enable_vlm)
        │
        ▼
[6. OpenAI Client / OMP Adapter / Streaming] (scripts/omp_qwen_adapter.py + platodoom/session.py)
  GET /v1/models -> reads live max_model_len (up to 1M), vision, input_modalities, reasoning=True
  resolve_omp_model_compat("qwen4_moe") + resolve_model_context_profile(..., context_window=live_ctx)
  -> SSE streaming (reasoning_delta + token_delta + tool_call) with zero 16K/32K clamping
```

---

## 2. Discrete Modules & Function Responsibilities

### Module 1: `platodoom/catalog.py` — Qwen4 Registry, Precision, Tier Gating, PLE/KV Accounting & Download Filters

1. **Precision & Catalog Constants:**
   - `PRECISION_TIERS`: `("BF16", "FP8", "NVFP4", "INT8", "Q8", "Q6", "Q5", "Q4")`.
   - `_PRECISION_CODE_ALIASES`: add `"nvfp4": "NVFP4"`, `"fp4": "NVFP4"`, `"w4a4": "NVFP4"`.
   - `PRIORITY_TEXT_MODELS`: keep indices `0..13` untouched (`qwen3.8-27b` first); append `"qwen4-35b-official"`, `"qwen4-cyberfrost-35b"`, `"qwen4-obliteratus-35b"`.
   - `QWEN4_MODEL_ALIASES: Tuple[str, ...] = ("qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b")`.
   - `BUILTIN_MODEL_CATALOG`: add three complete Qwen4 entries:
     - Each entry carries `"family": "qwen"`, `"model_type": "qwen4_moe"`, `"architecture": "Qwen4MoeForConditionalGeneration"`, `"total_params_b": 35.0`, `"active_params_b": 3.8`, `"is_moe": True`, `"vision_capable": True`, `"modality": "text"` (matches existing multimodal VLM catalog entries like `qwen3.8-27b` / `qwen-35b-moe`), `"max_model_len": 1048576`, `"max_model_len_a100": 1048576`, `"trust_remote_code": True`, `"ple_offload": True`, `"stop_token_ids": [248046, 248044]`.
     - Explicit `precision_variants` (each variant dict includes `precision`, `weights_gb`, `min_vram_gb`, `ple_host_ram_gb`, `disk_gb`, `hf_repo_id`, `quant_method`, `bits`, `allowed_gpus`, `has_mtp`):
       - `qwen4-35b-official`:
         - `FP8`: `Qwen/Qwen4-35B-A3B-FP8`, `weights_gb=39.7`, `min_vram_gb=44.0`, `ple_host_ram_gb=20.5`, `disk_gb=60.2`, `quant_method="fp8"`, `bits=8`, `allowed_gpus=["G4", "H100", "A100-80GB"]`, `has_mtp=True`.
         - `BF16`: `Qwen/Qwen4-35B-A3B`, `weights_gb=72.7`, `min_vram_gb=79.5`, `ple_host_ram_gb=41.0`, `disk_gb=113.7`, `quant_method="bfloat16"`, `bits=16`, `allowed_gpus=["G4"]`, `has_mtp=True`.
       - `qwen4-cyberfrost-35b`:
         - `FP8`: `Blackfrost-AI/Cyber-Frost-35B-FP8`, `weights_gb=36.0`, `min_vram_gb=40.5`, `ple_host_ram_gb=20.5`, `disk_gb=61.4`, `quant_method="fp8"`, `bits=8`, `allowed_gpus=["G4", "H100", "A100-80GB"]`, `has_mtp=True`.
         - `NVFP4`: `Blackfrost-AI/Cyber-Frost-35B-NVFP4`, `weights_gb=27.9`, `min_vram_gb=32.5`, `ple_host_ram_gb=20.5`, `disk_gb=47.3`, `quant_method="nvfp4"`, `bits=4`, `allowed_gpus=["G4"]`, `has_mtp=True`.
         - `BF16`: `Blackfrost-AI/Cyber-Frost-35B`, `weights_gb=67.0`, `min_vram_gb=73.5`, `ple_host_ram_gb=41.0`, `disk_gb=114.0`, `quant_method="bfloat16"`, `bits=16`, `allowed_gpus=["G4"]`, `has_mtp=True`.
       - `qwen4-obliteratus-35b`:
         - `BF16` (only): `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`, `weights_gb=72.0`, `min_vram_gb=78.5`, `ple_host_ram_gb=41.0`, `disk_gb=111.9`, `quant_method="bfloat16"`, `bits=16`, `allowed_gpus=["G4"]`, `has_mtp=False`.
     - `default_precision_by_gpu`:
       - `qwen4-35b-official` & `qwen4-cyberfrost-35b`: `{"G4": "FP8", "H100": "FP8", "A100-80GB": "FP8"}`.
       - `qwen4-obliteratus-35b`: `{"G4": "BF16"}`.
     - `supported_hardware_tiers` / `supported_gpus` / `compatible_gpus`:
       - `["G4", "H100", "A100-80GB"]` for `official` and `cyberfrost`; `["G4"]` for `obliteratus`.
     - `HARDWARE_STACK_PRESETS`:
       - Append `{"alias": "qwen4-35b-official", "precision": "FP8"}` and `{"alias": "qwen4-cyberfrost-35b", "precision": "FP8"}` to `G4["solo_options"]`, `H100["solo_options"]`, and `A100-80GB["solo_options"]`.
       - Append `{"alias": "qwen4-obliteratus-35b", "precision": "BF16"}` to `G4["solo_options"]`.
       - Leave `default_solo` and `presets` (`premium`, `heavy-agent`, `best-balanced`, `max-quality`, `speed-stack`, etc.) **100% unchanged**.
     - Repo alias map (`_REPO_OR_ALIAS_TO_BASE_REPO`): map all 6 HF repo IDs and short aliases (`qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`, `Qwen/Qwen4-35B-A3B*`, `Blackfrost-AI/Cyber-Frost-35B*`, `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`) to their canonical entries.

2. **Vision Capability & Engine Classification Helpers (New / Public):**
   - `is_qwen4_model(model_alias_or_config: Any, *, config: Optional[Dict[str, Any]] = None) -> bool`
     - Deterministic predicate returning `True` iff the resolved profile/config has `model_type == "qwen4_moe"`, architecture `"Qwen4MoeForConditionalGeneration"`, or alias/repo matching one of the three Qwen4 models.
   - `is_vision_capable_model(model_alias: str, *, config: Optional[Dict[str, Any]] = None) -> bool`
     - Authoritative check used by `cli.py`, `repl.py`, and `session.py`: returns `False` for `diffusion_image` and text-only models (`r1-7b`, `r1-14b`, `r1-32b`, `qwen-4b`, `qwen-8b`, `qwen-14b`, `qwen-30b-moe`, `qwen-coder-30b-moe`, `deepseek-v2-lite`), and `True` for all multimodal VLMs (`qwen-9b`, `qwen-27b`, `qwen-27b-36`, `qwen3.8-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`, or custom models with `vision_capable=True` / `ConditionalGeneration` VLM architecture).

3. **Strict Precision & Tier Gating (`resolve_model_precision_variant`, `verify_vram_compatibility`, `validate_model_gpu_compatibility`, `select_optimal_gpu_tier`):**
   - `resolve_model_precision_variant(...)`:
     - When `profile.get("strict_precision_variants")` is `True` (set on all 3 Qwen4 entries) and `norm_code not in variants`: **raise `ValueError`** listing the exact allowed precisions (e.g., `['FP8', 'BF16']`, `['FP8', 'NVFP4', 'BF16']`, or `['BF16']`) rather than silently synthesizing a `Q4`/`nf4_4bit` fallback.
   - `verify_vram_compatibility(...)`:
     - Enforce **hardware tier eligibility** before VRAM arithmetic:
       1. If `profile.get("cuda_only")` (or `is_qwen4_model`) and `tier_spec["accelerator_type"] == "TPU"` (`v5e-1`, `v6e-1`), return `compatible=False` with actionable CUDA-tier diagnostic.
       2. Check `supported_tiers = profile.get("supported_hardware_tiers")`: if `inferred_gpu in GPU_TIER_SPECS` and `inferred_gpu not in supported_tiers`, return `compatible=False`, `action="provision_supported_gpu_tier"`, diagnostic explicitly naming the rejected tier and valid tiers (`G4`, `H100`, `A100-80GB` or `G4` only).
       3. Check per-variant `allowed_gpus = variant_info.get("allowed_gpus")`: if `allowed_gpus` is present and `inferred_gpu in GPU_TIER_SPECS` and `inferred_gpu not in allowed_gpus`, return `compatible=False` (do **not** silently step down precision when an incompatible precision like `BF16` or `NVFP4` is requested on `H100`/`A100-80GB`), with diagnostic stating `G4 (96 GB Blackwell)` is required (or `FP8` if using `H100`/`A100-80GB`).

4. **PLE Offload & MTP Tensor Safetensors Inspection (`_read_safetensors_header_tensor_bytes`, `inspect_local_checkpoint_footprint_gib`):**
   - Add helper `_is_ple_offload_tensor_name(tensor_name: str) -> bool`: returns `True` iff `"ple_embedding.ngram_embedding"` is in `tensor_name.lower()`.
   - Add helper `_is_mtp_tensor_name(tensor_name: str) -> bool`: returns `True` iff `tensor_name.lower().startswith(("mtp.", "model.mtp."))`.
   - Keep `_read_safetensors_header_tensor_bytes(shard_path)` returning `(total_b, non_lm_b)` for existing callers, and add `_read_safetensors_header_tensor_breakdown(shard_path) -> Optional[Dict[str, int]]` returning:
     `{"total_bytes": int, "non_lm_bytes": int, "ple_offload_bytes": int, "mtp_bytes": int}` (single-pass read of the 8-byte header length + JSON header once per shard, `<= 15–50 ms` total, zero network I/O).
   - Update `inspect_local_checkpoint_footprint_gib(checkpoint_dir, *, language_model_only=False, quant_method=None)`:
     - Fast-path `mtp.*` / `model.mtp.*` detection from `model.safetensors.index.json` `weight_map` keys when present, and also during the single-pass shard header scan when unindexed.
     - Always subtract `ple_offload_bytes` from GPU-resident tensor bytes (whether `language_model_only` is `True` or `False`), ensuring zero double-subtraction with `non_lm_bytes`.
     - If `language_model_only=True`, additionally subtract `non_lm_bytes` (`visual.*`, `vision_tower.*`, `mtp.*`).
     - Handle `nvfp4` / `modelopt` in `repack_factor` (`1.005`, pre-packed; no Marlin 4-bit repack inflation).
     - Return additional fields on the result dict (preserving all existing keys):
       - `"offloaded_ple_host_ram_bytes": int`
       - `"offloaded_ple_host_ram_gib": float`
       - `"has_ple_offload": bool`
       - `"has_mtp_weights": bool`
       - `"mtp_tensor_bytes": int`
       - `"gpu_resident_tensor_gib": float` (alias matching `lm_tensor_gib`)

5. **Hybrid `qwen4_moe` KV + GDN + Indexer Footprint (`estimate_model_kv_and_state_footprint` & `compute_physical_vllm_memory_budget`):**
   - Recognize `mt == "qwen4_moe"` (or `is_qwen4_model`):
     - `n_layers = 40`, `n_linear = 30` (GDN layers), `n_full = 10` (QSA sparse-attention layers).
     - `n_kv_heads = int(text_cfg.get("num_key_value_heads", 2) or 2)`, `head_dim = int(text_cfg.get("head_dim", 256) or 256)`.
     - KV element bytes by `kv_cache_dtype`:
       - `"nvfp4"` / `"fp4"`: main KV `elem_bytes = 0.5` (+ scale overhead + 4×-compressed `fp8` QSA indexer KV -> `~6.0 GiB` total KV + `~61.4 MiB` GDN state = `~6.06 GiB/seq` at `1,048,576` tokens).
       - `"fp8"`*: `elem_bytes = 1.0` (+ indexer KV).
       - `"auto"` / `"bfloat16"`: `elem_bytes = 2.0` (+ indexer KV -> `~20.0–21.6 GiB/seq` at `1,048,576` tokens).
     - GDN state footprint across 30 linear layers (`~61.4 MiB/seq` at `mamba_ssm_cache_dtype="auto"`).
     - **Critical `compute_physical_vllm_memory_budget` distinction:** Do **not** apply `qwen3_5`'s 40-layer `mamba_cache_mode='align'` block multiplier (`blocks_for_req_len * aligned_block_gib ≈ 22.5–24.8 GiB`) to `qwen4_moe`, which would falsely clamp `1M` context on `G4` BF16 (`~15.5 GiB` free VRAM). Instead, `qwen4_moe` sizes `single_seq_full_gib` directly from `total_gb_per_seq_at_max_len` (`~6.06 GiB` for `nvfp4` KV on `H100`/`G4`; `~20.06 GiB` for `auto`/BF16 KV on `A100-80GB`).

6. **Parsers, OMP Compatibility, Context Profile, Packages & Download Ignore Patterns:**
   - `resolve_vllm_model_parser_spec`: add `is_qwen4` branch **before** `is_qwen35`/`is_qwen3`:
     ```python
     {
         "family": "qwen4_moe",
         "reasoning_parser": "qwen4",
         "tool_call_parser": "qwen4",
         "enable_auto_tool_choice": True,
         "mamba_ssm_cache_dtype": "auto",
         "language_model_only": True,
         "supports_enable_thinking": True,
         "client_prompt_tool_fallback": False,
     }
     ```
   - `resolve_omp_model_compat`: include `"qwen4_moe"` alongside `("qwen3_5", "qwen3")` for `"streamMarkupHealingPattern": "qwen"` and `"thinkingFormat": "qwen-chat-template"`.
   - `resolve_model_context_profile`: add `QWEN4_MODEL_ALIASES` to `_CLASS_C_LARGE_REASONING_MODELS` so `1M`-window profiles receive `class_c_large_reasoning` budgets (`comp_threshold=82`, `comp_async=True`, zero `16K`/`32K` fallback).
   - `resolve_download_ignore_patterns`: for non-GGUF models (explicitly including all Qwen4 repos), return `["*.gguf", "gguf/*", "*.bin", "original/*", "*.msgpack", "*.h5", "consolidated*"]` — ensuring `gguf/*.gguf` (`94.6 GB` in `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`) is strictly excluded while `*.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/**`, `*.json`, and `*.safetensors` are preserved.
   - `resolve_required_runtime_packages`: when Qwen4 is selected on CUDA, return Qwen4 runtime package closure (`vllm` pinned pre-release/wheel constant, `transformers>=5.27.0`, `tiktoken`, `ninja`, `pillow`, `hf_transfer`, `fastsafetensors`), while keeping non-Qwen4 CUDA models pinned to `vllm==0.33.0` (`COLAB_SERVING_REQUIRED_PACKAGES`).
   - `classify_model_family_neutral` (`platodoom/catalog.py:2762+`): add `qwen4_moe` / `Qwen4MoeForConditionalGeneration` branch returning `vocab_size=248320`, `template_family="qwen3_chatml"`, `eos_token_ids=[248046, 248044]`.

---

### Module 2: `scripts/provision_colab_serving.py` — Isolated Dual-Venv Provisioning & `enable_vision` Propagation

1. **Pinned Qwen4 Engine Constants (Single Configuration Point):**
   - Define `QWEN4_VLLM_VENV_DIR = "/opt/vllm-qwen4-venv"` and `QWEN4_VLLM_BIN = "/opt/vllm-qwen4-venv/bin/vllm"` alongside `DEFAULT_VLLM_VENV_DIR = "/opt/vllm-venv"` and `DEFAULT_VLLM_BIN = "/opt/vllm-venv/bin/vllm"`.
   - Define `QWEN4_VLLM_WHEEL_SPEC` (pinned upstream Qwen4-capable vLLM pre-release wheel / official nightly index URL, configurable via `PLATODOOM_QWEN4_VLLM_WHEEL` override for CI/reproducibility) and `QWEN4_RUNTIME_PACKAGES = ("transformers>=5.27.0", "tiktoken", "ninja", "pillow", "hf_transfer", "fastsafetensors")`.
   - Add helper `_requires_qwen4_vllm_engine(model_alias, stack_models=None) -> bool` checking `is_qwen4_model` across the primary alias and any stack models.

2. **`_build_cell1_setup_code(...)`:**
   - **Mandatory Non-Qwen4 Zero-Regression + Single-Venv Boot:**
     - **Non-Qwen4 branch (`not _requires_qwen4_vllm_engine`):** Identical to current behavior — provisions **only** `/opt/vllm-venv` (`vllm==0.33.0`, `transformers>=4.49.0`, `compressed-tensors==0.17.0`), sets `PLATODOOM_VLLM_BIN=/opt/vllm-venv/bin/vllm`. Zero new packages, zero Qwen4 wheel downloads, `0 s` overhead.
     - **Qwen4 branch (`_requires_qwen4_vllm_engine`):** Provisions **only** `/opt/vllm-qwen4-venv` (skipping `/opt/vllm-venv` at initial boot to save `60–120 s` and `~12 GB` disk, deferring `/opt/vllm-venv` to on-demand hot-swap if the user later switches back to a non-Qwen4 model). Sets `PLATODOOM_VLLM_BIN=/opt/vllm-qwen4-venv/bin/vllm` and `PLATODOOM_QWEN4_VENV=/opt/vllm-qwen4-venv`.
     - Creates `/opt/vllm-qwen4-venv` via `uv venv --python 3.12 /opt/vllm-qwen4-venv` (if absent and sentinel `.platodoom_qwen4_ready` is missing), installs the pinned Qwen4 vLLM wheel + `transformers>=5.27.0` + `tiktoken` + `ninja` + `pillow` + `hf_transfer` + `fastsafetensors` via `_run_checked(['uv', 'pip', 'install', ...])`, runs an early import gate (`import vllm, transformers, tiktoken`) inside `/opt/vllm-qwen4-venv/bin/python` **before Cell 3** starts downloading 60–114 GB of weights, writes the sentinel stamp, and **fails fast** with full stderr tail on any install/ABI failure (never falling back to `/opt/vllm-venv` or `vllm==0.33.0`).
     - Also export `QWEN4_VLLM_WHEEL_SPEC` / env config so Cell 4 `curation/colab_server.py` can invoke the exact same installer on demand during a warm non-Qwen4 ↔ Qwen4 hot-swap.

3. **`_build_cell3_dual_source_code(...)`:**
   - Ensure `_ignore_pats` includes `'gguf/*'` alongside `'*.gguf'` (`['*.gguf', 'gguf/*', '*.bin', 'original/*']` for non-GGUF repos) in both primary HF download and GCS fallback path, and verify `config.json` + at least one `*.safetensors` shard exists after download.

4. **End-to-End `enable_vision` Plumbing in `scripts/provision_colab_serving.py`:**
   - Add `enable_vision: Optional[bool] = None` parameter to:
     - `ensure_colab_serving_endpoint(...)` (L5239)
     - `spawn_directory_keepalive_daemon(...)` (L3448) — forwarding `--vision` / `--no-vision` CLI flag when `enable_vision is not None` and setting `SANDCASTLE_VLLM_ENABLE_VISION` in `daemon_env`.
   - Inside `ensure_colab_serving_endpoint(...)`:
     - Forward `enable_vision=enable_vision` into `_attempt_inplace_endpoint_model_switch(...)` (L5431 & L5763), `_attempt_inplace_endpoint_stack_load(...)` (L5423 & L5755), `sync_serve_notebook_to_google_drive(...)` (L6000), `_write_ephemeral_local_notebook(...)` (L6014), and `spawn_directory_keepalive_daemon(...)` (L6052).
     - Inside `main()` `--keepalive-daemon` (L6341): forward `enable_vision=args.enable_vision` to `sync_serve_notebook_to_google_drive` and `_write_ephemeral_local_notebook`, and inside `--ensure-serving` (L6394) forward `enable_vision=args.enable_vision` to `ensure_colab_serving_endpoint`.

---

### Module 3: `curation/colab_server.py` — Standalone Supervisor Sync, Qwen4 `vllm serve` Synthesis & Hot-Swap Engine Isolation

1. **Sync `_SUPERVISOR_MODEL_SPECS` & Fallback Helpers (L418–1293):**
   - Add `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b` entries to `_SUPERVISOR_MODEL_SPECS` (with `model_type="qwen4_moe"`, `weights_fp8_gb`, `weights_nvfp4_gb`, `weights_bf16_gb`, `ple_host_ram_fp8_gb=20.5`, `ple_host_ram_bf16_gb=41.0`, `kv_bytes_nvfp4`, `kv_bytes_fp8`, `kv_bytes_bf16`, `state_bytes`, `max_pos=1048576`, `max_model_len=1048576`, `max_model_len_a100=1048576`, `tool_parser="qwen4"`, `reasoning_parser="qwen4"`, `has_mtp=True/False`).
   - Update fallback `normalize_precision_code` (L954) to handle `"NVFP4"`.
   - Update fallback `inspect_local_checkpoint_footprint_gib` (L964) to match `platodoom/catalog.py` (use `model.safetensors.index.json` when present, exclude `*ple_embedding.ngram_embedding*` from GPU weights, report `offloaded_ple_host_ram_gib` and `has_mtp_weights`).
   - Update fallback `resolve_download_ignore_patterns` (L1076) to include `"gguf/*"` alongside `"*.gguf"`.
   - Update fallback `resolve_vllm_model_parser_spec` (L1205) and `estimate_model_kv_and_state_footprint` (L1237) for `qwen4_moe` and `nvfp4` KV cache.
   - Update fallback `verify_vram_compatibility` (L1079) to enforce `G4`/`H100`/`A100-80GB` tier & precision rules during remote hot-swaps too.

2. **Native Qwen4 Serving Synthesis (`build_vllm_serve_args`, L3581):**
   - **Binary Routing & Target-Venv `fastsafetensors` Check:** Add helper `_resolve_vllm_bin_for_model(model_alias, model_type, explicit_vllm_bin)`:
     - If `explicit_vllm_bin` is passed, use it.
     - Else if Qwen4 (`model_type == "qwen4_moe"` or alias in `QWEN4_MODEL_ALIASES`), resolve `/opt/vllm-qwen4-venv/bin/vllm` (never `/opt/vllm-venv/bin/vllm`).
     - Else resolve `os.environ.get("PLATODOOM_VLLM_BIN")` (if not `/opt/vllm-qwen4-venv/...`) or `/opt/vllm-venv/bin/vllm`.
     - Check `fastsafetensors` availability inside the **target venv** (via `Path(resolved_bin).parent` `python -c "import importlib.util; ..."` or `glob` in target venv `site-packages`, or explicit `has_fastsafetensors` / `PLATODOOM_ENABLE_FASTSAFETENSORS=1`), NOT in Cell 4's system Python (`importlib.util.find_spec`).
   - **Pre-Quantized Recognition:** Recognize `"nvfp4"`, `"modelopt"`, `"modelopt_fp4"`, `"fp4"` (or `"nvfp4"` in `ckpt_str.lower()`) as `is_prequant=True`, `resolved_precision="NVFP4"`, `quantization_flag=None`. Also enforce Blackwell `sm >= 120` (`cc_int >= 120`) if `NVFP4` checkpoint is loaded on an incompatible CC.
   - **KV Cache Precision (`kv_cache_dtype` & QSA indexer):**
     - For `is_qwen4`:
       - If `cc_int >= 89` (`H100` `sm_90` or `G4` `sm_120`): set `kv_cache_dtype = "nvfp4"` and append `"--attention-config.indexer_kv_dtype", "fp8"` (explicit CLI flag per spec).
       - Else (`A100-80GB` `sm_80`): fall back cleanly to `kv_cache_dtype = "auto"` (no `--attention-config.indexer_kv_dtype fp8` crash).
   - **Host System RAM Validation (`_check_host_ram_for_ple_offload`):**
     - When `is_qwen4`, read host system RAM (`host_ram_gb` / `host_available_ram_gb` args or `/proc/meminfo` `MemTotal` and `MemAvailable`, falling back to `os.sysconf` when `/proc/meminfo` is unavailable — critically using **`MemAvailable`**, NOT `MemFree`, because 60–114 GB HF downloads populate reclaimable Linux page cache).
     - Determine `required_host_ram_gb`: `28.0` for `FP8`/`NVFP4` (`20.5 GB` PLE + runtime headroom), `48.0` for `BF16` (`41.0 GB` PLE + runtime headroom).
     - If `host_total_ram_gb < required_host_ram_gb` (or `host_avail_ram_gb < ple_host_ram_gib + 4.0`): raise `RuntimeError` immediately with exact total/available vs required host-RAM diagnostic before spawning `vllm serve`.
   - **Hybrid VLM & Vision Handling:**
     - Include `model_type == "qwen4_moe"` in `is_hybrid_vlm` (replacing/extending `is_q35_hybrid`).
     - `use_language_model_only = bool(is_hybrid_vlm and not enable_vlm)`.
     - Pass `--language-model-only` when Vision OFF; omit and enforce `preprocessor_config.json` + `net_kv_pool_gib >= 6.0` when Vision ON (`--limit-mm-per-prompt '{"image": 8, "video": 0}'`).
   - **Qwen4 Official Flags:**
     - Always emit `--trust-remote-code` and `--disable-flashinfer-autotune` for Qwen4.
     - Emit `--reasoning-parser qwen4 --enable-auto-tool-choice --tool-call-parser qwen4`.
   - **Checkpoint-Aware MTP (`mtp.*` tensor detection):**
     - Add helper `_checkpoint_has_mtp_weights(ckpt_path, local_fp, spec_entry) -> bool`:
       - If `local_fp` was inspected, use `bool(local_fp.get("has_mtp_weights"))`.
       - Else if `ckpt_path / "model.safetensors.index.json"` exists, check `weight_map` keys for `mtp.` / `model.mtp.` in `<= 10 ms`.
       - Else fall back to `bool(spec_entry.get("has_mtp", True))` (which is explicitly `False` for `qwen4-obliteratus-35b`!).
     - For Qwen4 (`is_qwen4`), default speculative decoding ON when `enable_speculative` is `True` or `None` (with `_default_spawn_vllm_process_slot` passing `enable_speculative=None` so Qwen4 opts in automatically unless explicitly disabled) and `agent_count <= 8` and `not enable_vlm`:
       - ONLY if `_checkpoint_has_mtp_weights(...)` is `True`, emit `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'` (omitting it cleanly when `has_mtp_weights == False`).

3. **On-Demand Cross-Generation Hot-Swap & Precision-Accurate Disk Pruning (`switch_model`):**
   - **Precision-Accurate Disk Budgeting & Evict-Before-Stage Fallback (`L6281`):**
     - Compute `req_gb` from precision-specific `disk_gb` (`~63 GB` FP8, `~49 GB` NVFP4, `~116 GB` BF16), NOT `weights_q4_gb` (`6.0 GB`).
     - When free disk space after pruning inactive LRU caches is still `< req_gb` (e.g., hot-swapping from `60 GB` FP8 to `112 GB` `qwen4-obliteratus-35b` BF16 on a `200–235 GB` Colab volume), validate hardware/tier compatibility first, then evict the active `vllm serve` process (`_evict_loaded_model()`) and prune the old checkpoint directory before downloading the new checkpoint so staging never fails with `ENOSPC`.
   - **On-Demand Dual-Venv Provisioning:**
     - Before spawning `vllm serve` for a Qwen4 model, if `/opt/vllm-qwen4-venv/bin/vllm` is not yet present on the warm 80 GB+ VM (or vice versa for `/opt/vllm-venv/bin/vllm` when switching back to non-Qwen4 after a Qwen4-only boot), invoke `_ensure_target_vllm_venv_installed(is_qwen4=...)` via `uv venv` + `uv pip install`, failing fast on error without contaminating the other venv.
     - `_evict_loaded_model()` terminates the previous `vllm serve` process group and verifies VRAM release before `_default_spawn_vllm_process_slot` launches the matching binary (`/opt/vllm-qwen4-venv/bin/vllm` or `/opt/vllm-venv/bin/vllm`).

---

### Module 4: `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` — Universal `Vision? [y/N]:` Prompt & `enable_vision` State

1. **Shared Pre-Boot Vision Prompt Helper (`platodoom/repl.py`):**
   - `should_prompt_preboot_vision(*, model_alias: str, explicit_vision: Optional[bool], is_tty: Optional[bool] = None, non_interactive: bool = False, as_json: bool = False, dry_run: bool = False, no_colab: bool = False, has_explicit_endpoint: bool = False, warm_attached: bool = False, config: Optional[Dict[str, Any]] = None) -> bool`
     - Returns `True` **iff** ALL hold:
       - `explicit_vision is None`
       - `is_vision_capable_model(model_alias, config=config)` is `True`
       - `not non_interactive and not as_json and not dry_run and not no_colab and not has_explicit_endpoint and not warm_attached`
       - `(sys.stdin.isatty() if is_tty is None else bool(is_tty))` is `True`
   - `prompt_preboot_vision_choice(*, model_alias: str, input_fn: Optional[Callable[[str], str]] = None, output_fn: Callable[[str], None] = print) -> bool`
     - Loops prompting `Vision? [y/N]: `:
       - `""`, `"n"`, `"no"` (case-insensitive, stripped) -> returns `False`
       - `"y"`, `"yes"` (case-insensitive, stripped) -> returns `True`
       - Anything else -> calls `output_fn("Please enter y or n (Enter for No)")` and re-prompts
       - `KeyboardInterrupt` / `EOFError` (or `"\x03"` / `"\x04"` from custom `read_line`) -> propagates cleanly so caller aborts with zero Colab launch and zero lease acquisition.

2. **`platodoom/cli.py`:**
   - `_build_arg_parser()` / `build_arg_parser()`: add mutually exclusive `--vision` (`dest="enable_vision"`, `action="store_true"`, `default=None`) and `--no-vision` (`dest="enable_vision"`, `action="store_false"`).
   - `_cmd_models()`: renders all `PRIORITY_TEXT_MODELS` including the 3 Qwen4 models cleanly in both table and `--json` formats.
   - `main()`:
     - Pass `enable_vision=args.enable_vision` into `PlatoSession(**session_kwargs)`.
     - After `session.try_attach_warm_endpoint(...)`:
       - If warm attach succeeded (`session.endpoint_url` is set): skip prompt; if `args.enable_vision is True` and `session.warm_vision_enabled is False`, fail fast (or require explicit `--new-gpu` / reload) rather than sending images to `--language-model-only`.
       - Else if `args.prompt is None` (interactive launch) and `should_prompt_preboot_vision(...)` is `True`: prompt `Vision? [y/N]: ` **before** `run_interactive_repl(...)` / GPU boot! On `KeyboardInterrupt` -> `emit_terminal_goodbye(force=True); return 130`; on `EOFError` -> `emit_terminal_goodbye(force=True); return 0`. Store result on `session.enable_vision`.
       - Else if `args.prompt is not None` (`-p` one-shot): `should_prompt_preboot_vision` sees `non_interactive=True` -> skips prompt, leaving `session.enable_vision` as `args.enable_vision` (or `False` when `None`).

3. **`platodoom/repl.py` & `platodoom/session.py`:**
   - `platodoom/repl.py`:
     - Add `MODEL_ROW_SPECS` metadata for `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`.
     - In `render_compact_top_left_welcome(session)`: show live vision state (`Vision: ON` / `Vision: OFF (text-only)`) when connected to an endpoint or explicitly set.
     - In `run_interactive_repl(...)` `/model` command (L1493): when `chosen_arg` selects a vision-capable model, check if switching requires a new GPU boot or model reload (`session.will_model_switch_require_boot_or_reload(chosen_arg)`). If interactive TTY and `should_prompt_preboot_vision(...)` is `True`, prompt `Vision? [y/N]: ` before calling `session.handle_slash_command(f"/model {chosen_arg}", enable_vision=...)` (or `session.switch_model(chosen_arg, enable_vision=...)`); if cancelled with `Ctrl+C`/`EOF`, abort the switch cleanly without modifying the active model or GPU.
   - `platodoom/session.py`:
     - Update `classify_model_family` (L359+) with `qwen4_moe` / `Qwen4MoeForConditionalGeneration` branch (`vocab_size=248320`, `is_qwen35_family=False`, `is_qwen4_family=True`).
     - Update `PlatoSession.__init__`: store `self.enable_vision: Optional[bool]` and `self.warm_vision_enabled: Optional[bool] = None`.
     - Update `_adopt_warm_endpoint_record`: populate `self.warm_vision_enabled` from `probe["model_details"]` / `record.get("vision")`, and enforce fail-fast guard if `self.enable_vision is True` and `self.warm_vision_enabled is False`.
     - Update `ensure_endpoint`: pass `enable_vision=self.enable_vision` into `ensure_colab_serving_endpoint(...)` (and into `switch_model` on `model_mismatch`).
     - Update `switch_model(..., enable_vision: Optional[bool] = None)`: pass `enable_vision` in `/internal/switch-model` `req_body` and `isolated_gpu` `ensure_colab_serving_endpoint` call, update `self.enable_vision` and `self.warm_vision_enabled` from post-switch probe, and verify live `/v1/models` `vision` matches if `enable_vision is True`.
     - Update `handle_slash_command`: accept optional `enable_vision: Optional[bool] = None` (or parse `--vision` / `--no-vision` tokens in `/model <alias> [--vision|--no-vision]`).

---

## 3. Dependency Graph & Execution DAG

### 3.1 Build / Implementation Execution DAG (Parallel Tracks + Synchronization Gates)

```mermaid
flowchart TD
    S0["G0: Shared Contracts & Interface Freeze (this doc)"] --> T1A["T1-A: platodoom/catalog.py (NVFP4, 3 Qwen4 entries, tier/precision gating, PLE & MTP header scan, qwen4_moe KV/GDN/QSA, parsers, ignore_patterns, packages)"]
    S0 --> T3A["T3-A: platodoom/repl.py + platodoom/cli.py (Vision? [y/N] helper, --vision/--no-vision CLI flags, MODEL_ROW_SPECS, welcome vision badge)"]

    T1A --> T1B["T1-B: platodoom/session.py + scripts/omp_qwen_adapter.py (classify_model_family qwen4_moe, enable_vision state & propagation, warm-GPU vision guard, 1M context compat)"]
    T1A --> T2A["T2-A: scripts/provision_colab_serving.py (Cell 1 dual-venv /opt/vllm-qwen4-venv vs /opt/vllm-venv, Cell 3 gguf/* exclusion, enable_vision end-to-end plumbing)"]
    T1A --> T2B["T2-B: curation/colab_server.py (_SUPERVISOR_MODEL_SPECS sync, PLE/MTP/KV fallback sync, build_vllm_serve_args Qwen4 flags + nvfp4/auto KV + host-RAM gate + checkpoint MTP, on-demand venv hot-swap)"]

    T3A --> T1B
    T1B --> T4A["T4-A: Unit & Contract Test Suite (tests/test_qwen4_and_vision_prompt.py + existing regression suite)"]
    T2A --> T4A
    T2B --> T4A
    T4A --> T4B["T4-B: Live Google Colab End-to-End Runtime Verification (qwen4-35b-official, qwen4-cyberfrost-35b, qwen4-obliteratus-35b, Vision y/N, non-Qwen4 zero-regression check)"]
```

**Parallel vs. Sequential Separation:**
- **Stage 1 (Parallel):** `T1-A` (`platodoom/catalog.py`) and `T3-A` (`platodoom/repl.py` prompt helper & `platodoom/cli.py` flags) have disjoint file ownership and run in parallel.
- **Stage 2 (Parallel Fan-Out after `T1-A`):**
  - `T1-B` (`platodoom/session.py`, `scripts/omp_qwen_adapter.py` — also depends on `T3-A` prompt helper)
  - `T2-A` (`scripts/provision_colab_serving.py`)
  - `T2-B` (`curation/colab_server.py`)
  All three modify disjoint files and share the frozen catalog/env/API contract (`SANDCASTLE_VLLM_ENABLE_VISION`, `PLATODOOM_VLLM_BIN`, `/opt/vllm-qwen4-venv`, `offloaded_ple_host_ram_gib`, `has_mtp_weights`, `qwen4_moe`).
- **Stage 3 (Sequential Verification Gate):** `T4-A` local automated unit & contract test suite (must pass 100% including all existing tests) -> `T4-B` live Google Colab runtime verification on real `H100`/`G4` GPUs.

---

### 3.2 Module Dependency Graph

| Module | Depends On | Exposes To Downstream |
|---|---|---|
| `platodoom/catalog.py` | stdlib (`json`, `struct`, `math`, `re`, `pathlib`) | `PRECISION_TIERS` (+`NVFP4`), `BUILTIN_MODEL_CATALOG` (+3 Qwen4), `HARDWARE_STACK_PRESETS`, `is_qwen4_model`, `is_vision_capable_model`, `verify_vram_compatibility`, `inspect_local_checkpoint_footprint_gib`, `estimate_model_kv_and_state_footprint`, `resolve_vllm_model_parser_spec`, `resolve_omp_model_compat`, `resolve_model_context_profile`, `resolve_download_ignore_patterns`, `resolve_required_runtime_packages` |
| `platodoom/repl.py` | `platodoom/catalog.py` (`is_vision_capable_model`, `get_model_catalog`) | `should_prompt_preboot_vision`, `prompt_preboot_vision_choice`, `MODEL_ROW_SPECS`, `render_compact_top_left_welcome`, `run_interactive_repl` |
| `platodoom/session.py` | `platodoom/catalog.py`, `platodoom/repl.py`, `scripts/provision_colab_serving.py` | `PlatoSession` (`enable_vision`, `warm_vision_enabled`, `ensure_endpoint`, `switch_model`, `handle_slash_command`, `classify_model_family`) |
| `platodoom/cli.py` | `platodoom/catalog.py`, `platodoom/session.py`, `platodoom/repl.py` | `_build_arg_parser` (`--vision`/`--no-vision`), `_cmd_models`, `main` |
| `scripts/provision_colab_serving.py` | `platodoom/catalog.py` | `ensure_colab_serving_endpoint(..., enable_vision)`, `_build_cell1_setup_code`, `_build_cell3_dual_source_code`, `synthesize_colab_notebook_json`, `spawn_directory_keepalive_daemon` |
| `curation/colab_server.py` | `platodoom/catalog.py` (with synced standalone fallback) | `_SUPERVISOR_MODEL_SPECS`, `compute_physical_vllm_memory_budget`, `build_vllm_serve_args`, `BatchedQwen35ServingEngine.switch_model`, `/v1/models` |
| `scripts/omp_qwen_adapter.py` | `platodoom/catalog.py` (`resolve_omp_model_compat`, `resolve_model_context_profile`) | Live `/v1/models` `1M`-context & Qwen4 `compat` resolution |

---

## 4. Verification & Contract Alignment Checklist
1. **No Duplicate Logic:** `should_prompt_preboot_vision` + `prompt_preboot_vision_choice` live once in `platodoom/repl.py` and are reused by both `cli.py` (initial launch) and `repl.py` (`/model`). `curation/colab_server.py` imports from `platodoom.catalog` when available and keeps its standalone Colab fallback identically aligned.
2. **Zero Silent Fallbacks:**
   - Invalid tier/precision -> raises/returns `compatible=False` upfront before Colab launch.
   - Cell 1 Qwen4 venv failure -> raises `RuntimeError` immediately, never falls back to `vllm==0.33.0`.
   - Missing `mtp.*` tensors (`qwen4-obliteratus-35b`) -> omits `--speculative-config` deterministically.
   - Insufficient host RAM (`< 28 GB` FP8/NVFP4 or `< 48 GB` BF16) -> raises `RuntimeError` before spawning `vllm serve`.
   - Vision requested on tight VRAM or missing `preprocessor_config.json` or text-only warm GPU -> fails fast, never silently degrades to `--language-model-only`.
3. **Zero Regression Boundary:** `/opt/vllm-venv` (`vllm==0.33.0`), `PRIMARY_MENU_MODELS` ordering, default models (`qwen3.8-27b`), and multi-model presets remain unchanged.
