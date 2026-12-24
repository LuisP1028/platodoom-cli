# Implementation Blueprint — FS-032 Part 2 of 2 (Auto-Bridged Stage 2 for Run `20261224T222642-702-uswa`)

## FS-032 PART 2 OF 2 Governance, Anti-Band-Aid Mandate & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never guess upstream CLI flags without verifying capability, never introduce band-aid replacement math, and preserve FS-029's zero-boot-timer invariant.
- **NON-NEGOTIABLE ANTI-WHEEL-REINVENTION MANDATE:**
  - **STRICTLY FORBIDDEN:** Do NOT replace old hardcoded memory/context formulas with new fudge factors, arbitrary safety multipliers (e.g., `0.85x`), crash-scrape-and-reload retry loops, hardcoded `32768` context placeholders, manual `-ngl` / `-ot` layer math, or rigid static VRAM-mismatch rejections that block capable leased GPUs. Any band-aid replacement math is automatically `{insufficient}`.
- **STRICT PART 2 SCOPE ONLY (Part 1 Deferred to `scan-plan-implement-fs032-part1.mts`):**
  - **IN SCOPE (§3, §6.2, §7, Part 2 of §4 & §5):**
    1. **Hardware-Adaptive Boot Across Any Capable Leased GPU (§3.2):** When Google Colab leases a neighboring capable GPU (e.g., A100-40GB 83.5 GB RAM, A100-80GB 167 GB RAM, H100, G4), inspect real hardware once after boot and run cleanly via `vLLM` or `llama.cpp` (strictly honoring explicit engine requests) without throwing hardcoded VRAM-mismatch aborts or silently degrading to CPU-only execution.
    2. **Native `vLLM` Memory & Context Delegation (§3.3):** Delegate GPU memory budgeting to `--gpu-memory-utilization`; delegate automatic context sizing to `vLLM`'s native `--max-model-len auto` / `-1` (verified against installed `vLLM` binary capability so flags never crash with `unrecognized arguments`, aligning pinned wheels if required rather than re-introducing custom math) for single-boot convergence; leverage native `--kv-offloading-size` / host-RAM offloading where supported on Colab High-RAM; use safe ISA-compatible KV cache dtypes across `sm_80`/`sm_90`/`sm_120`; honor explicit `--max-model-len` overrides verbatim; and propagate live `/v1/models` context length as sole source of truth.
    3. **Native `llama.cpp` (`llama-server`) Auto-Fit Delegation (§3.4):** Delegate GPU/CPU layer/expert placement and context fitting exclusively to `--fit on` (`llama_params_fit`); enable `--kv-unified` and align `--parallel` to real demand (zero wasted idle slots halving solo context); start from `--ctx-size 0` with context-preserving `--fit-ctx` and `--fit-target` bounds (unless user explicitly overrides `--ctx-size`); pair `--flash-attn on` with native KV cache quantization (`--cache-type-k` / `--cache-type-v`, e.g., `q8_0`); ensure clean deterministic CUDA binary provisioning (no runaway release loops, refuse silent CPU-only execution); and propagate live `/props` + `/v1/models` truth (`n_ctx`, slots, placement).
    4. **Fail-Fast Integrity & Clean Runtime Release (§3.5):** Surface verbatim native engine diagnostics immediately on true physical incompatibility and cleanly invoke `runtime.unassign()` on fatal automated exits.
    5. **Synchronized Notebook & Bundle Artifacts:** Regenerate and AST-verify `notebooks/serve_sandcastle_vllm.ipynb` cleanly from live generators, and keep `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` & `bin/platodoom.mjs`) synchronized if any new module is introduced.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do **NOT** implement FS-032 Part 1 (§2 / §6.1 — interactive startup Manual-vs-Background Colab launch prompt or manual browser connection UX). Do **NOT** edit `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..031*.mts`, `.sandcastle/scan-plan-implement-fs032-part1.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits across `curation/colab_server.py`, `platodoom/catalog.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/session.py`, `curation/api_client.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, and verification tests.
- **Runtime Verification Hygiene:** Verify all §6.2 criteria with real isolated subprocess + loopback HTTP tests (verifying zero residual hand-rolled memory/context math & zero crash-scrape-0.85x retry loops, `vLLM` native flag synthesis + capability probing + live `/v1/models` readback, `llama-server` native `--fit on` + `--kv-unified` + `--ctx-size 0` + `--fit-ctx` + `--flash-attn on` + KV quant + live `/props` readback, hardware-adaptive A100-40GB/A100-80GB/H100/G4 routing, fail-fast verbatim diagnostics, notebook regeneration parity, and full existing FS-015/FS-025/FS-029/Qwen4 pytest suites). Never mutate live `~/.platodoom/sessions/` and leave zero stray processes.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification (Part 2 ONLY): `functional_specification_032.md`
- Refined Specification & Codebase Map: `wayfinder/20261224T222642-702-uswa/refined-specification.md`, `wayfinder/20261224T222642-702-uswa/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261224T222642-702-uswa/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-032 Part 2 of 2 (Engine-Native `vLLM` & `llama.cpp` Memory and Context Sizing)

**Document ID:** `architecture-and-dag-fs032-part2`  
**Run ID:** `20261224T222642-702-uswa`  
**Branch:** `agent/architecture-planner-20261224T222642-702-uswa` (based on `1e0ac9c`, post FS-032 Part 1 merge `5cfab1b`)  
**Planner Role:** `architecture-planner` (sole active Stage 2 planner; zero application code written)  
**Stage 3 Implementer:** `architecture-implementer` (sole Stage 3 owner across all Part 2 files; zero merge collisions)  
**Governing Standards:** `functional_specification_032.md` (§3, §6.2, §7, Part 2 rows of §4–§5), `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`), and `RULE[user_global]`.

---

## 1. Scope Boundaries, Anti-Band-Aid Invariants & Empirical Grounding (§7)

### 1.1 Strict Scope Boundaries (Part 2 ONLY)
- **IN SCOPE:**
  1. Complete elimination of all residual hand-rolled memory/context math, VRAM/RAM headroom subtraction equations (`- 1.5`, `+ 4.0`, `- 6.0`, `- 2.0`), arbitrary `0.85x` crash-scrape retry multipliers, `tot * 0.85` RAM fabrication, hardcoded `32768` / `16384` context placeholders, hardcoded VRAM thresholds (`< 70.0`, `< 88.0`), and static `allowed_gpus` GPU-rejection allow-lists across `platodoom/catalog.py`, `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `curation/api_client.py`, `platodoom/session.py`, and `notebooks/serve_sandcastle_vllm.ipynb`.
  2. Hardware-adaptive routing across any capable leased Colab GPU (`A100` 40GB / 77.8 GiB RAM, `A100-80GB` / 155.5 GiB RAM, `H100` / 155.5 GiB RAM, `G4` / 180 GiB RAM, plus `L4` / `T4` / `v6e-1` / `v5e-1`) with 100% parity across local routing, Cell 2 hardware routing, and Cell 4 supervisor routing.
  3. Native `vLLM` delegation: cached spawn-time CLI capability probing, single-pass `--max-model-len auto` / `-1` (zero 2-pass crash-retry loop), native `--gpu-memory-utilization`, native High-RAM host offloading (`--kv-offloading-size` + `--kv-offloading-backend native` for uniform-KV models; native Engram CPU PLE + optional `--engram-config '{"disk_offload":true}'` for Qwen4), ISA-safe KV cache dtypes across `sm_75`/`sm_80`/`sm_89`/`sm_90`/`sm_120`, verbatim explicit `--max-model-len` overrides, and authoritative live `/v1/models` readback.
  4. Native `llama.cpp` (`llama-server`) delegation: cached spawn-time CLI capability probing, `--fit on`, `--fit-target 1024`, `--ctx-size 0`, context-preserving `--fit-ctx 32768` floor (omitted when user supplies explicit `--ctx-size`), `--kv-unified`, demand-aligned `--parallel <agent_count>` (solo `1`, never hardcoded `2`), `--flash-attn on`, native KV cache quantization (`--cache-type-k q8_0 --cache-type-v q8_0`), deterministic single-release CUDA binary provisioning in Cell 2 matching Cell 4's sentinel schema (`cuda_verified: True`), refusal of silent CPU-only execution, and authoritative live `/props` + `/v1/models` readback (strictly never substituting training `meta.n_ctx_train` for fitted active `n_ctx`).
  5. Fail-fast verbatim root-cause diagnostics and active `google.colab.runtime.unassign()` on fatal Colab exits, preserving FS-029's zero-boot-timer lifecycle invariant.
  6. Deterministic regeneration and AST verification of `notebooks/serve_sandcastle_vllm.ipynb` from `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`, maintaining exact 177-file `RUNTIME_BUNDLE_MANIFEST` parity (zero new runtime source files required).
- **STRICTLY OUT OF SCOPE (DO NOT TOUCH):**
  - FS-032 Part 1 interactive launch UX (`platodoom/cli.py`, `platodoom/repl.py`), `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, `.sandcastle/*.mts`, and stock `.sandcastle/*.md`.

### 1.2 Empirical Pre-Implementation Findings Grounding This Architecture (FS-032 §7)
Every upstream flag, version pin, and hardware ISA constraint below was verified against primary sources (`docs/qwen4_a100_feasibility_research.md`, upstream `vLLM` / `llama.cpp` documentation & release metadata, and direct codebase inspection):

1. **Upstream `vLLM` Distribution Alignment (§3.3(5), §7(1)):**
   - **Standard `vLLM` (`/opt/vllm-venv`):** Currently pinned to `vllm==0.33.0` + `compressed-tensors==0.17.0`. Upstream `vllm==0.34.0` introduced extensible/dynamic KV caching and critical stabilization fixes for `--max-model-len auto`, and **`vllm==0.35.0`** (Dec 8, 2026) is the current stable PyPI release with `compressed-tensors` declared as a core PyPI dependency. **Decision:** Align `VLLM_STANDARD_RUNTIME["vllm_spec"]` from `vllm==0.33.0` to **`vllm==0.35.0`**, remove the rigid `compressed-tensors==0.17.0` pin so `vllm==0.35.0` resolves its exact compatible `compressed-tensors`, and verify `vllm_spec` equality in `/opt/vllm-venv/.platodoom_vllm_ready.json` so stale `0.33.0` venvs automatically upgrade.
   - **Qwen4 Isolated `vLLM` (`/opt/vllm-qwen4-venv`):** Pinned wheel `vllm-0.35.0rc1.dev448+g54d590dfe` (`54d590dfea08569e5b366ac52fa78aea37015697`) already supports `--max-model-len auto`, `sm_80` Triton QSA, Marlin/Humming W4A16 & W8A16 (`min_cap=75`), and default CPU-offloaded Engram PLE (`EngramConfig.cpu_offload=True`) + `--engram-config '{"disk_offload":true}'`. Retain this verified HTTP-200 wheel pin.
   - **Mandatory Runtime CLI Capability Probe:** Even with aligned pins, `_default_spawn_vllm_process_slot()` MUST probe `[vllm_bin, "serve", "--help"]` once per binary path (O(1) cached) before building spawn argv, verifying exact support for `--max-model-len auto` vs `-1`, `--kv-offloading-size`, `--kv-offloading-backend`, `--engram-config`, and `--attention-config.indexer_kv_dtype`. If a live binary lacks `--max-model-len auto`/`-1` when auto-sizing is requested, **fail fast immediately** with `VLLMStartupError(error_code="unsupported_vllm_auto_context")` rather than silently re-introducing custom memory math.
2. **ISA-Safe KV Cache Dtype Across NVIDIA Compute Capabilities (§3.3(4), §7(1)):**
   - **Root-cause bug identified at `curation/colab_server.py:2922-2927`:** Current code sets `kv_cache_dtype = "nvfp4"` and `indexer_kv_dtype = "fp8"` whenever `is_qwen4 and cc_int >= 89`. NVIDIA L4 is **`sm_89` (Ada Lovelace)**, which lacks native FP4 tensor core / Hopper+ XQA NVFP4 KV cache paths (`nvfp4` KV cache requires `sm_90`/`sm_100`/`sm_120`).
   - **Corrected ISA Rule (zero byte math):**
     - `sm_75` (T4), `sm_80` (A100-40GB / A100-80GB), `sm_89` (L4): `--kv-cache-dtype auto` and omit `--attention-config.indexer_kv_dtype` (defaults safely to lossless `bf16`/`auto`, avoiding `sm_80` `NotImplementedError` on `nvfp4`, `sm_80` `ValueError` on `fp8` indexer, `sm_80` Issue `#74381` FP8 coding degradation, and `sm_89` Ada `nvfp4` failure).
     - `sm_90` (H100), `sm_100`, `sm_120` (G4 Blackwell) for Qwen4: `--kv-cache-dtype nvfp4` and (when capability-verified) `--attention-config.indexer_kv_dtype fp8` (matches official vLLM Qwen4 Hopper/Blackwell recipe).
     - All non-Qwen4 models on all GPUs: `--kv-cache-dtype auto`.
3. **Native Host-RAM Offloading in `vLLM` Without Hybrid-Model Crashes (§3.3(3)):**
   - Upstream vLLM's `OffloadingConnector` (`--kv-offloading-size <GiB> --kv-offloading-backend native`) requires uniform KV block layouts; hybrid Mamba/GatedDeltaNet/Qwen4 architectures use heterogeneous KV cache groups (`HybridMemoryArchitecture`) that can fail layout validation under `OffloadingConnector`. Meanwhile, Qwen4 architectures already natively offload `19.07–38.15 GiB` of Engram/PLE tables to host RAM (`EngramConfig.cpu_offload=True`).
   - **Clean architectural split:**
     - **Pure-attention transformer models** (`not is_hybrid_vlm`) on Colab High-RAM VMs (`host_ram_total_gib >= 48.0`, e.g., L4/A100-40GB/A100-80GB/H100/G4) when live `vllm` supports `--kv-offloading-size`: emit `--kv-offloading-size <16 or 32>` + `--kv-offloading-backend native` (declarative High-RAM tier: `16` GiB on `48..119 GiB` RAM, `32` GiB on `>= 120 GiB` RAM; overrideable via `PLATODOOM_VLLM_KV_OFFLOAD_GIB`, `0` disables).
     - **Qwen4 models (`is_qwen4`):** Rely natively on `EngramConfig.cpu_offload=True` (default host-RAM PLE offload) and `--engram-config '{"disk_offload":true}'` when explicitly enabled or when measured total host RAM is physically smaller than the PLE table (zero `+ 4.0 GiB` fudge subtraction!).
4. **`llama-server` Native Auto-Fit & Unified KV Mechanics (§3.4, §7(2)):**
   - `llama-server` (`>= b5420`, Qwen4 `qwen4exp` PR `#33626`) supports `--fit on`, `--fit-target 1024`, `--ctx-size 0` (start from model's native GGUF context ceiling), `--fit-ctx 32768` (minimum context floor before `llama_params_fit` shrinks context below 32K, forcing layer/MoE offloading into Colab High-RAM first instead of collapsing to `llama.cpp`'s `4096` default!), `--kv-unified` (single shared KV pool across slots), `--parallel <N>` aligned strictly to `agent_count` (solo `1`, never hardcoded `2`), `--flash-attn on`, and `--cache-type-k q8_0 --cache-type-v q8_0` (~2x KV capacity per GiB VRAM natively).
   - When the user passes an explicit `--max-model-len <N>`, pass `--ctx-size <N>` verbatim and omit `--fit-ctx` so user overrides are never altered or conflicted.
   - Live `/props` returns `default_generation_settings.n_ctx` (or top-level `n_ctx`), `total_slots`, and `modalities.vision`. **`meta.n_ctx_train` from `/v1/models` is the model's training ceiling, NOT the runtime fitted context window, and MUST NEVER be substituted for active `n_ctx`.**
5. **Factual Physical Routing Rules (Zero Arbitrary Subtraction Math):**
   - Replace all four arbitrary headroom constants (`- 1.5`, `+ 4.0`, `- 6.0`, `- 2.0`), static `allowed_gpus`, and `< 70.0` / `< 88.0` thresholds with pure factual physical boundaries:
     - **`vLLM` pool boundary (auto selection):** `resident_gpu_weights_gib < vram_total_gib * VLLM_DEFAULT_GPU_MEMORY_UTILIZATION` (`0.90` — the literal `--gpu-memory-utilization` pool passed to `vllm serve`), where `resident_gpu_weights_gib = gpu_weights_gib + (mtp_weights_gib if has_mtp else 0.0) + (vision_weights_gib if enable_vision else 0.0)`. When the operator explicitly pins BOTH `--engine vllm` AND `@PRECISION`, allow any variant with `gpu_weights_gib < vram_total_gib` to proceed to `vllm serve` so `vLLM` itself reports exact OOM diagnostics verbatim if VRAM is tight.
     - **`vLLM` PLE host-RAM boundary:** `ple_host_ram_gib < host_ram_cap_gib` (raw physical RAM comparison; zero `+ 4.0` fudge constant; falls back to native `--engram-config '{"disk_offload":true}'` if enabled, else fails fast).
     - **`llama.cpp` GGUF physical boundary:** `estimated_total_gib < (vram_total_gib + host_ram_cap_gib)` (raw physical combined VRAM + host RAM ceiling; zero `- 6.0` subtraction; `llama-server --fit on` computes exact GPU/CPU placement and context!).
     - **Colab Ephemeral Disk Discipline (§4):** `disk_gib + DISK_SAFETY_MARGIN_GIB <= disk_free_gib` (`15.0 GiB` OS/tmp disk safety margin; strictly 1 checkpoint format downloaded per run).
   - **Adaptive `qwen4-35b-official` on `A100-40GB` (§3.2, §6.2(10)):** Add `MXFP4_ONLINE` variant to `_VARIANTS_QWEN4_OFFICIAL` (backed by official `Qwen/Qwen4-35B-A3B` using identical verified `mxfp4` MoE-only config as `OBLITERATUS`) and remove `allowed_gpus` from all Qwen4 variants. All 3 Qwen4 models (`qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`) now adapt cleanly across all 4 big Colab GPUs (`A100-40GB`, `A100-80GB`, `H100`, `G4`) with zero false VRAM-mismatch aborts.

---

## 2. System Architecture, Dataflow & Project Logic

### 2.1 End-to-End Architecture & Dataflow Diagram

```mermaid
flowchart TD
    subgraph LocalControlPlane["Local Control Plane (Mac / Host)"]
        CLI["CLI / PlatoSession<br/>(platodoom/session.py)"]
        CAT["Declarative SSOT Catalog & Router<br/>(platodoom/catalog.py)<br/>Zero allowed_gpus / Zero -1.5,+4,-6,-2"]
        PROV["Notebook Synthesizer & Provisioner<br/>(scripts/provision_colab_serving.py)"]
        API["Live HTTP Prober & Registry<br/>(curation/api_client.py)<br/>Zero fake 16384 defaults"]
        OMP["omp Adapter<br/>(scripts/omp_qwen_adapter.py)"]
    end

    subgraph ColabNotebook["Google Colab Runtime (Any Leased GPU: A100-40GB / A100-80GB / H100 / G4 / L4 / T4)"]
        C1["Cell 1: Lightweight Bootstrap<br/>Injects PLATODOOM_CATALOG_PAYLOAD (v2)<br/>Defines _colab_fail_and_unassign()"]
        C2["Cell 2: Real Hardware Measurement<br/>CUDA VRAM/SM + /proc/meminfo + Disk<br/>Zero-Math Router + Single-Engine Install<br/>(vllm==0.35.0 | Qwen4 wheel | CUDA llama.cpp)"]
        C3["Cell 3: Single-Format Staging<br/>safetensors OR GGUF (+mmproj)<br/>Drive MyDrive/platodoom_models -> HF"]
        C4["Cell 4: Port-8000 Supervisor<br/>(curation/colab_server.py)<br/>BatchedQwen35ServingEngine"]
        CAP["Spawn-Time CLI Capability Probers<br/>_detect_vllm_serve_capabilities()<br/>_detect_llama_server_capabilities()"]
        VLLM["Child: vllm serve (127.0.0.1:8001)<br/>--gpu-memory-utilization 0.90<br/>--max-model-len auto (single pass)<br/>--kv-offloading-size (High-RAM std)<br/>ISA-safe --kv-cache-dtype"]
        LLAMA["Child: llama-server (127.0.0.1:8001)<br/>--fit on --fit-target 1024<br/>--ctx-size 0 --fit-ctx 32768<br/>--kv-unified --parallel <agent_count><br/>--flash-attn on --cache-type-k/v q8_0"]
        META["_query_live_engine_metadata()<br/>vLLM: GET /v1/models -> max_model_len<br/>llama: GET /props -> n_ctx, slots, vision<br/>+ log -> memory_placement"]
    end

    CLI -->|"resolve & route"| CAT
    CAT -->|"export_colab_catalog_payload(v2)"| PROV
    PROV -->|"Synthesize 7-cell .ipynb (Manual or Bg)"| C1
    C1 --> C2 --> C3 --> C4
    C4 -->|"route on real hw"| CAP
    CAP -->|"vllm path (1 pass)"| VLLM
    CAP -->|"llama.cpp path (1 pass)"| LLAMA
    VLLM -->|"GET /health 200 -> GET /v1/models"| META
    LLAMA -->|"GET /health 200 -> GET /props + log"| META
    META -->|"Bind true active_context_length & placement"| C4
    C4 -->|"GET /health & GET /v1/models (HTTPS Tunnel)"| API
    API -->|"register_colab_qwen_endpoint (live only)"| CLI
    API -->|"live active_context_length"| OMP
    CLI -->|"POST /v1/internal/switch-model (explicit precision only)<br/>POST /v1/internal/load-stack"| C4
```

### 2.2 Hardware-Adaptive Routing Matrix Across All Capable Colab GPUs (Mode: `engine_preference="auto"`)

All three routers (`platodoom/catalog.py::select_engine_and_artifact`, `scripts/provision_colab_serving.py` Cell 2, and `curation/colab_server.py::select_colab_engine_and_artifact`) execute the **exact same 3-rule decision algorithm**:

1. **Pre-Checks (Factual Capability Only):**
   - Image modality (`modality == "image"`) -> `engine="diffusion"`.
   - Vision requested (`enable_vision=True`) on text-only model -> fail fast `code="vision_unsupported_model"`, HTTP `400`.
   - TPU runtime (`v5e-1` / `v6e-1`): reject CUDA-only models (`cuda_only` / `is_qwen4_family`) or `--engine llama.cpp` immediately; otherwise check TPU HBM weight fit.
2. **Rule 1 — Explicit `llama.cpp` / GGUF (`engine_preference == "llama.cpp"` or `--gguf-repo`/`--gguf-file` supplied):**
   - Never silently switch to `vLLM`.
   - Select matching GGUF candidate (explicit repo/file first, else declared `gguf_artifacts` sorted standalone-first then smallest disk).
   - Enforce `mmproj_filename` presence if `enable_vision=True` (fail fast `code="missing_mmproj"`).
   - Enforce ephemeral disk safety (`disk_gib + 15.0 <= disk_free_gib`) and raw physical combined memory ceiling (`estimated_total_gib <= vram_total_gib + host_ram_cap_gib`, zero `- 6.0` fudge constant).
   - Emit `engine="llama.cpp"`; initial pre-boot `memory_placement = "hybrid_gpu_cpu_offload"` if `is_ple_q4 or estimated_total_gib >= vram_total_gib` else `"gpu_resident"` (always replaced by live `llama-server` startup log readback after `--fit on` finishes!).
3. **Rule 2 — Explicit `vLLM` (`engine_preference == "vllm"`):**
   - Never silently switch to `llama.cpp` or PyTorch/bitsandbytes.
   - Evaluate vLLM variants (including online-quantized variants like `MXFP4_ONLINE`):
     - If user explicitly requested `@PRECISION`: allow when `gpu_weights_gib < vram_total_gib` (raw physical VRAM bound so `vLLM` itself reports exact OOM if tight), PLE RAM fits (or disk offload enabled), and disk fits.
     - If no explicit `@PRECISION`: evaluate in deterministic quality order (`default_precision_by_gpu[tier]`, `FP8`, `NVFP4`, `Q4`, `BF16`, `FP16`, `MXFP4_ONLINE`, `FP8_ONLINE`), requiring `resident_gpu_weights_gib < vram_total_gib * 0.90` (`VLLM_DEFAULT_GPU_MEMORY_UTILIZATION`), PLE RAM fits (or disk offload), and disk fits.
4. **Rule 3 — Automatic (`engine_preference == "auto"`):**
   - If explicit `@PRECISION` names a declared GGUF variant (not in `precision_variants`), route via Rule 1 (`llama.cpp`).
   - If explicit `@PRECISION` names a vLLM variant, enforce strictly via Rule 2 (zero silent precision swap).
   - Otherwise (fully automatic):
     - **Step 3.1:** Try pre-quantized / native `vLLM` variants (`online_quantization is None`) in deterministic quality order (`default_precision_by_gpu[tier]` first, then `FP8 -> NVFP4 -> Q4 -> BF16 -> FP16`), checking `resident_gpu_weights_gib < vram_total_gib * 0.90`, PLE RAM, and disk.
     - **Step 3.2:** If no pre-quantized `vLLM` variant fits the `0.90` GPU pool, try declared `llama.cpp` GGUF artifacts (respecting `enable_vision` `mmproj` requirement, disk, and raw `vram_total_gib + host_ram_cap_gib`).
     - **Step 3.3:** If no GGUF artifact fits (or vision excluded projector-less GGUFs, e.g. `qwen4-obliteratus-35b --vision` on A100-40GB, or `qwen4-35b-official` on A100-40GB), try online-quantized `vLLM` variants (`MXFP4_ONLINE`, `FP8_ONLINE`).
     - **Fail-Fast:** If none fit physically, fail fast with exact measured hardware telemetry (`tier`, `vram_total_gib`, `host_ram_cap_gib`, `disk_free_gib`) and actionable remedies.

**Verified Adaptive Outcomes for Qwen4 & Oversized Models Across All 4 Big Colab GPUs:**

| Model (`auto`, text-only) | `A100` (39.5 GiB VRAM / 77.8 GiB RAM, `sm_80`) | `A100-80GB` (79.25 GiB / 155.5 GiB, `sm_80`) | `H100` (79.25 GiB / 155.5 GiB, `sm_90`) | `G4` (95.0 GiB / 180 GiB, `sm_120`) |
|---|---|---|---|---|
| `qwen4-35b-official` | `vllm` (`MXFP4_ONLINE`, `21.20 GiB` GPU + `38.15 GiB` PLE, `--max-model-len auto`, `auto` KV) | `vllm` (`FP8`, `35.27 GiB` + `19.07 GiB` PLE, `--max-model-len auto`, `auto` KV) | `vllm` (`FP8`, `--max-model-len auto`, `nvfp4` KV + `fp8` idx) | `vllm` (`FP8`, `--max-model-len auto`, `nvfp4` KV + `fp8` idx) |
| `qwen4-35b-official@BF16` | Fails fast (`65.26 GiB > 39.50 GiB` VRAM) | `vllm` (`BF16`, `--max-model-len auto`, `auto` KV) — **no longer falsely blocked!** | `vllm` (`BF16`, `--max-model-len auto`, `nvfp4` KV) — **no longer falsely blocked!** | `vllm` (`BF16`, `--max-model-len auto`, `nvfp4` KV) |
| `qwen4-cyberfrost-35b` | `vllm` (`NVFP4`, `22.14 GiB` + `19.07 GiB` PLE, `--max-model-len auto`, `auto` KV) | `vllm` (`FP8`, `--max-model-len auto`, `auto` KV) | `vllm` (`FP8`, `--max-model-len auto`, `nvfp4` KV + `fp8` idx) | `vllm` (`FP8`, `--max-model-len auto`, `nvfp4` KV + `fp8` idx) |
| `qwen4-obliteratus-35b` | `llama.cpp` (`Q4_K_M`, `--fit on --ctx-size 0 --fit-ctx 32768 --kv-unified --parallel 1 --flash-attn on --cache-type-k/v q8_0`) | `vllm` (`BF16`, `65.26 GiB` + `38.15 GiB` PLE, `--max-model-len auto`, `auto` KV) | `vllm` (`BF16`, `--max-model-len auto`, `nvfp4` KV + `fp8` idx) | `vllm` (`BF16`, `--max-model-len auto`, `nvfp4` KV + `fp8` idx) |
| `qwen4-obliteratus-35b` (`--vision`) | `vllm` (`MXFP4_ONLINE`, skips projector-less GGUF, keeps FS-025 invariant) | `vllm` (`BF16`, `--limit-mm-per-prompt`) | `vllm` (`BF16`, `--limit-mm-per-prompt`) | `vllm` (`BF16`, `--limit-mm-per-prompt`) |
| `qwen-122b-moe` | `llama.cpp` (`Q4_K_M`, `72.13 GiB < 117.3 GiB`, hybrid GPU+RAM via `--fit on`) | `vllm` (`Q4`, `67.65 GiB < 71.33 GiB`, `--max-model-len auto`) | `vllm` (`Q4`, `--max-model-len auto`) | `vllm` (`Q4`, `--max-model-len auto`) |

### 2.3 Single-Pass Spawn & Live Telemetry State Machine

1. **Hardware Snapshot:** `BatchedQwen35ServingEngine.get_live_hardware_snapshot()` measures live CUDA VRAM, compute capability, `/proc/meminfo` host RAM (total + available), and `/content` free disk.
2. **Route & Stage:** `select_colab_engine_and_artifact()` chooses engine + single artifact format (`safetensors` OR `GGUF`). `stage_checkpoint_to_disk()` stages strictly that format (zero dual-format disk waste).
3. **Provision On Demand (if absent):** `_ensure_target_vllm_venv_installed()` or `_ensure_llama_cpp_installed()` verifies/installs strictly the active engine with sentinel parity.
4. **Spawn-Time CLI Capability Probe:**
   - `vLLM`: `_detect_vllm_serve_capabilities(resolved_bin)` -> checks `--max-model-len auto`/`-1`, `--kv-offloading-size`, `--kv-offloading-backend`, `--engram-config`, `--attention-config.indexer_kv_dtype`. Fails fast if live binary lacks auto-context when `max_model_len is None`.
   - `llama.cpp`: `_detect_llama_server_capabilities(resolved_bin)` -> checks `--fit`, `--fit-ctx`, `--fit-target`, `--kv-unified`, `--flash-attn`, `--cache-type-k`, `--cache-type-v`. Fails fast if live binary lacks `--fit`.
5. **Single Subprocess Launch (Strictly 1 Pass):**
   - `subprocess.Popen(argv, env=env, stdout=log_fp, stderr=STDOUT, start_new_session=True)` — zero `for attempt in (1, 2)` retry loop, zero `0.85x` error-scrape loop, zero wall-clock boot timers (FS-029).
6. **Health Wait + Authoritative Telemetry Readback:**
   - `_wait_for_vllm_slot_health()` polls child `GET /health` until HTTP `200`, failing fast immediately (`<= 10s`) with verbatim `extract_vllm_root_cause_diagnostic()` on non-zero child exit.
   - Immediately upon HTTP `200`, `_query_live_engine_metadata(host, port, engine=...)` runs (up to 3 bounded retries at `0.2s` interval if child metadata endpoint lags `/health` momentarily):
     - **`vLLM`:** `GET /v1/models` -> `data[0].max_model_len` (or `context_length`).
     - **`llama.cpp`:** `GET /props` -> `default_generation_settings.n_ctx` (or `n_ctx`), `total_slots`, `modalities.vision`; `GET /v1/models` -> ONLY `max_model_len` / `context_length` (STRICTLY NEVER `meta.n_ctx_train`!). Plus `_detect_llama_server_memory_placement(log_path)` inspects real `llama-server` layer/tensor placement logs (`offloaded X/Y layers`, `CPU_Mapped`, `CUDA_Host`, `per_layer_tok_embd` on CPU) to set truthful `gpu_resident` vs `hybrid_gpu_cpu_offload`.
7. **Propagate Without Fabrication:**
   - Supervisor binds `slot.active_context_length` / `slot.max_model_len` strictly to live readback (or `explicit_max_model_len` if user pinned it; `None`/omitted if genuinely unavailable — NEVER `32768`).
   - Port-8000 `GET /health` & `GET /v1/models` publish exact live values.
   - `curation/api_client.py` & `scripts/provision_colab_serving.py` register ONLY live engine-measured `active_context_length` / `max_model_len` (NEVER defaulting to `16384`).
   - `PlatoSession._ingest_live_telemetry()` updates session state across `ensure_endpoint()`, `connect_manual_endpoint()`, `switch_model()`, `configure_stack()`, and `configure_multi_model_agents()`.

---

## 3. Discrete Modules & Function Responsibilities

Zero new runtime source files are introduced, preserving exact 177-file parity in `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs::RUNTIME_BUNDLE_MANIFEST`.

### Module 1: `platodoom/catalog.py` (Declarative SSOT & Local Dual-Engine Router)

| Symbol / Function | Action | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `VLLM_DEFAULT_GPU_MEMORY_UTILIZATION: float = 0.90` | **Add constant** | Single authoritative default `--gpu-memory-utilization` constant shared across local routing and exported `vllm_standard_runtime` / `qwen4_runtime` metadata (eliminates `- 1.5` magic headroom subtraction). |
| `VLLM_STANDARD_RUNTIME` | **Modify** | Update `"vllm_spec": "vllm==0.35.0"` and `"runtime_packages": ["ninja", "pillow", "hf_transfer", "fastsafetensors"]` (drop conflicting `compressed-tensors==0.17.0` pin; `vllm==0.35.0` declares its own exact `compressed-tensors` dependency). |
| `_VARIANTS_QWEN4_OFFICIAL`, `_VARIANTS_QWEN4_CYBERFROST`, `_VARIANTS_QWEN4_OBLITERATUS` | **Modify** | Remove static `"allowed_gpus"` keys from all variants. Add `"MXFP4_ONLINE"` variant to `_VARIANTS_QWEN4_OFFICIAL` (`hf_repo_id: "Qwen/Qwen4-35B-A3B"`, `quant_method: "mxfp4"`, `online_quantization: "mxfp4"`, `online_quantization_config: {"linear":{"activation":null,"weight":null},"moe":{"weight":"mxfp4","activation":null}}`, `gpu_weights_gib: 21.20`, `ple_host_ram_gib: 38.15`, `vision_weights_gib: 0.83`, `mtp_weights_gib: 1.60`, `disk_gib: 105.84`, `has_mtp: True`, `bits: 4`). |
| `BUILTIN_MODEL_CATALOG` | **Modify** | (1) Update `"qwen4-35b-official"`: include `"A100"` in `supported_hardware_tiers`/`supported_gpus`/`compatible_gpus`/`compatible_gpu_tiers`, set `min_gpu_tier: "A100"`, add `"A100": "MXFP4_ONLINE"` to `default_precision_by_gpu`/`precision_by_gpu`, add `"MXFP4_ONLINE": "Qwen/Qwen4-35B-A3B"` to `quantized_repo_ids`, and add `{"alias": "qwen4-35b-official", "precision": "MXFP4_ONLINE"}` to `HARDWARE_STACK_PRESETS["A100"]["solo_options"]`. (2) Align `"max_model_len"` on all 14 non-Qwen4 text models to match their factual `"native_max_position_embeddings"` (eliminating artificial `16384`/`32768` placeholders). |
| `_variant_resident_gpu_weights_gib(var: Mapping[str, Any], *, enable_vision: bool = False) -> float` | **Add helper** | Pure factual weight sum: `float(var.get("gpu_weights_gib", var.get("weights_gb", 0.0))) + (float(var.get("mtp_weights_gib", 0.0)) if var.get("has_mtp") else 0.0) + (float(var.get("vision_weights_gib", 0.0)) if enable_vision else 0.0)`. Zero fudge factors. |
| `_compute_supported_hardware_tiers(variants, gguf_artifacts=None, *, cuda_only=False) -> List[str]` | **Modify** | Remove `allowed_gpus`, `vram - 1.5`, `ple_ram + 4.0`, and `vram + ram - 6.0`. Use factual bounds: `vllm_fits` iff `_variant_resident_gpu_weights_gib(var) < vram * VLLM_DEFAULT_GPU_MEMORY_UTILIZATION` and `(ple_ram == 0.0 or ple_ram < ram)`; `gguf_fits` iff `est_tot > 0.0 and est_tot < (vram + ram)`. |
| `_match_gguf_artifact(gguf_artifacts, *, requested_precision=None, vram_total_gib, host_ram_avail_gib, disk_free_gib, require_mmproj=False) -> Tuple[Optional[Dict], List[str]]` | **Modify** | Remove `combined_budget = vram + ram - 6.0`. Check raw physical ceiling `est_total <= (vram_total_gib + host_ram_avail_gib)` (plus disk `disk_gib + 15.0 <= disk_free_gib` and `require_mmproj`). Preserves exact return tuple. |
| `select_engine_and_artifact(...) -> Dict[str, Any]` | **Modify** | Remove `allowed_gpus` checks, `eff_vram - 1.5`, `ple_g + 4.0`, `eff_vram - 2.0`, and `supported_hardware_tiers` block inside `_evaluate_llama_cpp`. Use `_variant_resident_gpu_weights_gib(var, enable_vision=enable_vision) < eff_vram * VLLM_DEFAULT_GPU_MEMORY_UTILIZATION` in auto selection (and raw `gpu_w < eff_vram` when caller pinned both explicit `vllm` + explicit `@PRECISION`), raw `ple_g < eff_ram` (else native `engram_disk_offload=True` if disk fits), and raw `est_tot <= (eff_vram + eff_ram)` for GGUF. Pre-boot GGUF `memory_placement = "hybrid_gpu_cpu_offload"` if `is_ple_q4 or est_tot <= 0.0 or eff_vram <= 0.0 or est_tot >= eff_vram` else `"gpu_resident"`. Preserves all return keys (`compatible`, `code`, `engine`, `memory_placement`, `alias`, `tier`, `selected_precision`, `selected_repo`, `gpu_weights_gib`, `disk_gib`, `ple_host_ram_gib`, `engram_disk_offload`, `variant`, `gguf_artifact`, `recommended_gpu`, `diagnostic`) for all callers (`cli.py`, `session.py`, `swarm.py`, `standby.py`, `provision_colab_serving.py`). |
| `_check_hardware_tier_and_precision_eligibility(profile, variant_info, gpu_tier) -> Optional[str]` | **Modify** | Enforce strictly factual accelerator eligibility (e.g., `cuda_only` models rejected on TPU tiers). Remove static `supported_hardware_tiers` and `allowed_gpus` rejections that block capable CUDA GPUs before engine fit check. |
| `route_gpu_for_model_alias(...)`, `select_optimal_gpu_tier(...)` | **Modify** | Remove `allowed_gpus` lookup and `req_w + 1.5` headroom math; select lowest-rank CUDA tier satisfying `_variant_resident_gpu_weights_gib(var) < usable_vram_gib * VLLM_DEFAULT_GPU_MEMORY_UTILIZATION`. |
| `verify_stack_vram_compatibility(...)`, `resolve_multi_model_agent_allocation(...)` | **Modify** | Keep solo (`x_active == 1`) delegation directly to `select_engine_and_artifact()`. For co-resident stacks (`2 <= x_active <= 3`), replace `avail_mem - 1.5` with `total_weights_gb < avail_mem * VLLM_DEFAULT_GPU_MEMORY_UTILIZATION` (matching the exact `0.90 / n_active` multi-slot vLLM pool). |
| `export_colab_catalog_payload(config=None) -> Dict[str, Any]` | **Modify** | Stop exporting `"allowed_gpus"` on precision variants; export `"vllm_default_gpu_memory_utilization": VLLM_DEFAULT_GPU_MEMORY_UTILIZATION` and updated `vllm_standard_runtime` (`vllm==0.35.0`). Keep `schema_version = 2`. |

---

### Module 2: `curation/colab_server.py` (Single-Sourced Port-8000 Dual-Engine Colab Supervisor)

All changes live inside `# === BEGIN_COLAB_SUPERVISOR_CORE === .. # === END_COLAB_SUPERVISOR_CORE ===` so `get_cell4_supervisor_source()` automatically propagates them into Cell 4.

| Symbol / Function | Action | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `_VLLM_ESTIMATED_MAX_LEN_RE`, `parse_vllm_reported_max_model_len()` | **DELETE** | Eliminate regex log scraper and 2-pass `0.85x` retry helper completely (§3.1, §3.3(2), §6.2(7)). |
| `DEFAULT_VLLM_SPEC = "vllm==0.35.0"`, `VLLM_DEFAULT_GPU_MEMORY_UTILIZATION = 0.90`, `QWEN4_DEFAULT_MAX_NUM_SEQS = 32`, `LLAMA_DEFAULT_FIT_TARGET_MIB = 1024`, `LLAMA_FIT_CTX_MIN_FLOOR = 32768`, `LLAMA_DEFAULT_KV_CACHE_TYPE = "q8_0"`, `VLLM_HIGH_RAM_MIN_GIB = 48.0` | **Add / Update constants** | Single authoritative declarative engine-delegation constants. Update `_ensure_target_vllm_venv_installed()` to install `DEFAULT_VLLM_SPEC` (`vllm==0.35.0`, dropping conflicting `compressed-tensors==0.17.0`) and check/write `/opt/vllm-venv/.platodoom_vllm_ready.json` with `{"vllm_spec": DEFAULT_VLLM_SPEC, "ts": ...}`. |
| `_VLLM_CAPABILITIES_CACHE: Dict[str, Dict[str, Any]]`, `_detect_vllm_serve_capabilities(vllm_bin: str, *, force_refresh: bool = False) -> Dict[str, Any]` | **Add** | O(1)-cached CLI capability detector inspecting `[vllm_bin, "serve", "--help"]` (`timeout=25.0`) when `os.path.isfile(vllm_bin)`. Returns `{probed: bool, vllm_bin: str, supports_max_model_len_auto: bool, max_model_len_auto_token: Optional[str], supports_kv_offloading_size: bool, supports_kv_offloading_backend: bool, supports_engram_config: bool, supports_indexer_kv_dtype: bool, probe_error: Optional[str]}`. Parses `--max-model-len` help section to prefer `"auto"` if documented, else `"-1"` if documented, else `None`. When `not os.path.isfile(vllm_bin)` (offline synthesis), returns `probed=False` with modern `vLLM 0.35` defaults (`supports_max_model_len_auto=True`, `max_model_len_auto_token="auto"`, etc.). |
| `_LLAMA_CAPABILITIES_CACHE: Dict[str, Dict[str, Any]]`, `_detect_llama_server_capabilities(llama_server_bin: str, *, force_refresh: bool = False) -> Dict[str, Any]` | **Add** | O(1)-cached CLI capability detector inspecting `[llama_server_bin, "--help"]` (`timeout=15.0`) with `_llama_cpp_env_for_dir()` when `os.path.isfile(llama_server_bin)`. Returns `{probed: bool, llama_server_bin: str, supports_fit: bool, supports_fit_ctx: bool, supports_fit_target: bool, supports_kv_unified: bool, supports_flash_attn: bool, supports_cache_type_k: bool, supports_cache_type_v: bool, probe_error: Optional[str]}`. |
| `select_colab_engine_and_artifact(...) -> Dict[str, Any]` | **Modify** | Mirror Module 1's exact zero-math 3-rule router: remove `allowed_gpus`, `vram_total - 1.5`, `ple_ram + 4.0`, `vram_total + eff_ram_avail - 6.0`, and `vram_total - 2.0`. Compute `eff_ram_cap = host_ram_total_gib or host_ram_avail_gib or tier_ram` (zero arbitrary subtraction). Use `_variant_resident_gpu_weights_gib(var, enable_vision=enable_vision) < vram_total * 0.90` in auto mode (and raw `gpu_w < vram_total` when explicit `vllm` + explicit `@PRECISION`), raw `ple_ram < eff_ram_cap` (or `use_ple_disk_offload`), raw `est_tot <= vram_total + eff_ram_cap` for GGUF, and `disk_g + 15.0 <= eff_disk_free`. |
| `_check_host_ram_for_ple_offload(...) -> Dict[str, Any]` | **Modify** | Remove hardcoded `+ 4.0` GiB headroom subtraction! Compare `eff_ple_gib` directly against physical `host_ram_total_gib` (falling back to `host_available_ram_gb` only if total is `None`). Only raise `RuntimeError` when `eff_ple_gib >= eff_ram_cap` and `not allow_disk_offload`; if `allow_disk_offload=True`, set `use_ple_disk_offload=True`. |
| `build_vllm_serve_args(..., vllm_capabilities: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` | **Modify** | Pure deterministic synthesizer (zero hidden subprocess calls): <br>1. **Auto-context:** If `max_model_len` explicit (`> 0`), emit `["--max-model-len", str(int(max_model_len))]` verbatim. Else inspect `caps`: if `caps.get("probed") and not caps.get("supports_max_model_len_auto")`, raise `VLLMStartupError(..., error_code="unsupported_vllm_auto_context", http_status=500)`; otherwise emit `["--max-model-len", str(caps.get("max_model_len_auto_token") or "auto")]`.<br>2. **ISA-safe KV cache dtype:** `if is_qwen4 and cc_int >= 90:` emit `--kv-cache-dtype nvfp4` (+ `--attention-config.indexer_kv_dtype fp8` when supported); else `--kv-cache-dtype auto` (fixes `sm_89` Ada bug!).<br>3. **Native High-RAM KV offloading:** For non-hybrid models (`not is_hybrid_vlm`) when `caps.get("supports_kv_offloading_size", True)`: honor explicit `PLATODOOM_VLLM_KV_OFFLOAD_GIB` env var (`0` disables), else on High-RAM VMs (`eff_host_ram_tot >= 48.0`) emit `--kv-offloading-size` (`32` if `>= 120.0` GiB RAM else `16`) and `--kv-offloading-backend native` (when supported).<br>4. **Remove hardcoded VRAM thresholds:** Delete `q4_cap` `< 70.0` / `< 88.0` branching (use flat `QWEN4_DEFAULT_MAX_NUM_SEQS = 32` cap for `vllm#72161` safety, honoring smaller explicit `max_num_seqs`) and delete `tight_qwen4_bf16` `< 88.0` `--enforce-eager` / MTP suppression.<br>5. **Zero placeholder context lengths:** Set `resolved_flags["max_model_len"] = int(max_model_len)` if explicit else `None`; `resolved_flags["max_model_len_mode"] = "explicit"` or `"auto"`; `resolved_flags["native_max_position_embeddings"] = native_max_pos` (informational only); `resolved_flags["kv_offloading_size_gib"] = kv_offload_gib`. |
| `build_llama_server_args(..., agent_count: int = 1, parallel_slots: Optional[int] = None, fit_ctx: Optional[int] = None, fit_target_mib: int = 1024, kv_cache_type: str = "q8_0", llama_capabilities: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` | **Modify** | Pure deterministic synthesizer: <br>1. If `caps.get("probed") and not caps.get("supports_fit")`, raise `VLLMStartupError(..., error_code="unsupported_llama_fit", engine="llama.cpp", http_status=500)`.<br>2. Align `--parallel`: `eff_parallel = max(1, int(parallel_slots))` if `parallel_slots is not None and int(parallel_slots) > 0` else `max(1, int(agent_count or 1))` (solo session -> `--parallel 1`, never hardcoded `2`!).<br>3. Emit `--fit on`, `--fit-target <fit_target_mib>`, `--kv-unified` (when supported), `--parallel <eff_parallel>`, `--flash-attn on`, `--cache-type-k <kv_cache_type>`, `--cache-type-v <kv_cache_type>`, `--jinja`, `--reasoning-format auto`, `--metrics`.<br>4. **Context sizing:** If `max_model_len` explicit (`> 0`), emit `--ctx-size <explicit>` verbatim (omit `--fit-ctx`). Else emit `--ctx-size 0` AND `--fit-ctx <eff_fit_ctx>` (default `LLAMA_FIT_CTX_MIN_FLOOR = 32768`, overrideable via `PLATODOOM_LLAMA_FIT_CTX` or `fit_ctx` arg).<br>5. Emit `--mmproj <eff_mmproj>` when `enable_vlm=True`.<br>6. Set `resolved_flags["max_model_len"] = int(max_model_len)` if explicit else `None` (never `0` or `32768` masquerading as live context), `resolved_flags["fit_ctx"]`, `resolved_flags["kv_unified"] = True`, `resolved_flags["kv_cache_type"] = kv_cache_type`. |
| `VLLMStartupError`, `extract_vllm_root_cause_diagnostic()` | **Modify** | Remove `reported_max_model_len` attribute/field and `parse_vllm_reported_max_model_len()` call. Preserve verbatim root-cause diagnostic extraction for OOM, invalid args (`unrecognized arguments`), failed fit, and crashes. |
| `_query_live_engine_metadata(host: str, port: int, *, engine: str = "vllm", retries: int = 3, retry_delay_sec: float = 0.2) -> Dict[str, Any]` | **Modify** | Bounded retry readback with warning logs on HTTP/JSON failure (zero silent `except: pass`).<br>- For `llama.cpp`: query `GET /props` FIRST for `default_generation_settings.n_ctx` (or `n_ctx`), `total_slots`, `modalities.vision`; query `GET /v1/models` SECOND for `max_model_len`/`context_length` ONLY if `/props` lacked `n_ctx`, and **STRICTLY DELETE** the `meta.n_ctx_train` fallback (never report training ceiling as fitted runtime context!).<br>- For `vllm`: query `GET /v1/models` for `data[0].max_model_len` / `context_length`. |
| `_default_spawn_vllm_process_slot(...) -> EngineProcessSlot` | **Modify** | **Preserve exact FS-029 signature invariants (no `health_timeout_sec`, `cancel_event=None`).** Delete `allow_context_retry` and the `for attempt in (1, 2): ... * 0.85` retry loop -> strictly **1 single spawn pass**.<br>Sequence: resolve binary -> provision venv if needed -> probe `_detect_vllm_serve_capabilities(resolved_bin)` -> `build_vllm_serve_args(..., vllm_capabilities=caps)` -> `Popen(..., start_new_session=True)` -> `_wait_for_vllm_slot_health()` -> `_query_live_engine_metadata(host, port, engine="vllm")` -> bind live `active_context_length` / `max_model_len` (initialize pre-health slot fields to `explicit_max_model_len or 0`, never `32768`!). On any failure: `_terminate_slot_process_group(..., poll_vram=True)` and surface verbatim `VLLMStartupError`. |
| `_default_spawn_llama_server_process_slot(...) -> EngineProcessSlot` | **Modify** | **Preserve exact FS-029 signature invariants.** Change default `parallel_slots: Optional[int] = None` (falls back to `agent_count`, default `1`). Resolve/install CUDA `llama-server` -> probe `_detect_llama_server_capabilities(resolved_bin)` -> `build_llama_server_args(..., agent_count=agent_count, parallel_slots=parallel_slots, llama_capabilities=caps)` -> `Popen(..., start_new_session=True)` -> `_wait_for_vllm_slot_health()` -> `_query_live_engine_metadata(host, port, engine="llama.cpp")` -> `_detect_llama_server_memory_placement(log_path)`. Remove hardcoded `or 32768` fallback (initialize to `explicit_max_model_len or 0`, populate from live `/props` `n_ctx`). |
| `EngineProcessSlot`, `LoadedModelSlot`, `BatchedQwen35ServingEngine`, `_spawn_for_selection()`, `_bind_engine_process_slot()`, `load_model_stack()`, `build_openai_request_handler()` | **Modify** | 1. In `_spawn_for_selection()`: forward `"parallel_slots": max(1, int(agent_count or 1))` to `_llama_spawner`, and forward `host_ram_gb=hw.get("host_ram_total_gib")`, `host_available_ram_gb=hw.get("host_ram_available_gib")` to `_vllm_spawner` so `--kv-offloading-size` sees live Colab host RAM!<br>2. Change default `EngineProcessSlot.max_model_len = 0`, `LoadedModelSlot.max_model_len = 0`, `LoadedModelSlot.active_context_length = 0`, and `self.config["max_model_len"] = int(max_model_len) if (max_model_len and int(max_model_len) > 0) else None`.<br>3. Remove all `or 32768` fallbacks in `_bind_engine_process_slot()` and `load_model_stack()`.<br>4. In `GET /health` and `GET /v1/models`: report `active_context_length` and `max_model_len` strictly from the live slot (`int(slot.active_context_length)` when `> 0`, else `None` — never fabricating `32768`). |

---

### Module 3: `scripts/provision_colab_serving.py` (Notebook Synthesizer, Cell 2 Deduplication & Registry Hygiene)

| Symbol / Function | Action | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `DEFAULT_VLLM_SPEC = "vllm==0.35.0"` | **Update constant** | Match Module 1 & Module 2 SSOT (`vllm==0.35.0`). |
| `_build_cell2_hardware_code(env_bootstrap, expected_tier, expected_mem_gb) -> str` | **Modify** | 1. **`_c2_read_host_ram_gib()`:** Delete fabricated `avail = tot * 0.85` fallback! Read `MemTotal`, `MemAvailable`, plus `MemFree`/`Buffers`/`Cached` as kernel-backed fallback if `MemAvailable` is absent, returning `(round(tot, 2), round(avail, 2))` honestly.<br>2. **Zero-Math Inline Router Parity:** Remove `allowed_gpus`, `vram_gb - 1.5`, `ple + 4.0`, `vram_gb + host_ram_avail_gib - 6.0`, `vram_gb - 2.0`, and stack `_tot_w > (vram_gb - 1.5)`. Use the exact same factual physical rules as Module 1 & Module 2 (`VLLM_UTIL = 0.90`, resident GPU weights `< vram_gb * 0.90` in auto / `< vram_gb` for explicit `vllm` + `@PRECISION`, `ple < host_ram_total_gib`, GGUF `tot_g <= vram_gb + host_ram_total_gib`, stack `_tot_w < vram_gb * 0.90`).<br>3. **Standard `vLLM` Provisioning:** Align fallback `_v_spec = _std_rt.get('vllm_spec') or 'vllm==0.35.0'`, remove `compressed-tensors==0.17.0`, and check sentinel `sdata.get('vllm_spec') == _v_spec` so upgraded specs reinstall cleanly.<br>4. **Fix Runaway `llama.cpp` Release Loop & Sentinel Bug (§3.4(5)):** In the `ACTIVE_ENGINE == 'llama.cpp'` installer:<br>&nbsp;&nbsp;- Match `'cuda'`, `'cu12'`, `'cu13'` in Ubuntu x64 release tarballs.<br>&nbsp;&nbsp;- Once the latest release with `_cuda_bins` is found, try its ranked tarballs (+ companion `cudart-*`), then **`break` unconditionally out of `for _rel in _rels`** so it NEVER loops across 10 older release archives!<br>&nbsp;&nbsp;- Verify BOTH `[str(_lc_bin), '--version']` AND `[str(_lc_bin), '--list-devices']` (refusing silent CPU-only execution).<br>&nbsp;&nbsp;- Write `{'server_bin': str(_lc_bin), 'release_tag': ..., 'cuda_version': _cu_ver, 'version_output': ..., 'devices_output': _dev_out, 'cuda_verified': True, 'ts': time.time()}` to `/opt/llama-cpp/.platodoom_llama_cpp_ready.json` and check `sdata.get('cuda_verified') is True` on cache hit (100% parity with `colab_server.py::_is_llama_cpp_sentinel_ready()`!). |
| `register_colab_qwen_endpoint(...)`, `read_registered_endpoint(...)`, `ensure_colab_serving_endpoint(...)` | **Modify** | Stop stamping hardcoded `"max_model_len": MAX_MODEL_LEN` (`16384`), `"max_parallel_agents": MAX_PARALLEL_AGENTS`, `"max_num_seqs": MAX_PARALLEL_AGENTS`, `"max_num_batched_tokens": MAX_NUM_BATCHED_TOKENS` as defaults in registered endpoint records when live metadata did not report them! Populate `"max_model_len"` / `"active_context_length"` strictly from live `metadata` (default `None` if absent). Update error message at `ensure_colab_serving_endpoint()` (`L8735`) to omit hardcoded `MAX_MODEL_LEN=16384`. |

---

### Module 4: `curation/api_client.py` (Pooled Prober & Endpoint Registry)

| Symbol / Function | Action | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `MAX_MODEL_LEN` constant | **Preserve export** | Keep module-level symbol for backward import compatibility (`scripts/qwen_worktree_agent.py`), with clear comment marking it as legacy local compaction fallback only — NEVER written into live endpoint registries. |
| `register_colab_qwen_endpoint(...)` (`L1040-1043`) | **Modify** | Replace hardcoded `"max_model_len": MAX_MODEL_LEN` / `"max_parallel_agents"` / `"max_num_seqs"` / `"max_num_batched_tokens"` defaults with `None` (only set when supplied by live `metadata` from `/v1/models` or `/health`). Keep `0o600` secret permission logic and atomic write intact. |
| `_extract_primary_live_telemetry(...)` (`L1497-1526`) | **Verify / Preserve** | Ensure `active_context_length` returns positive integer `int(val)` if reported by `/health` or `/v1/models`, else `None` (never `0` or `16384`). |

---

### Module 5: `platodoom/session.py` (Interactive / One-Shot Session Control Plane)

| Symbol / Function | Action | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `connect_manual_endpoint(...)` (`L3808-3809, L3876`) | **Modify** | Register and return `"active_context_length": self.active_context_length` and `"max_model_len": self.active_context_length` (REMOVE `or self.max_model_len` fallback so pre-boot guessed context length never leaks into Manual Colab registry or status output). |
| `configure_stack(...)` (`L4864-4880`) & `configure_multi_model_agents(...)` (`L5052-5070`) | **Modify** | Pass `fetch_health=True` to `probe_colab_qwen_endpoint(...)` after stack load and immediately call `self._ingest_live_telemetry(post_probe)` so `active_context_length`, `active_engine`, `memory_placement`, `gpu_tier`, `vram_total_gb`, `host_ram_total_gib`, and `warm_vision_enabled` reflect live server truth. |
| `switch_model(...)` (`L5624-5625`) | **Modify** | Forward `req_body["precision"]` ONLY when the operator explicitly supplied a precision (`precision` argument or inline `model@PRECISION`), NEVER injecting locally-inferred `vram_check["selected_precision"]` into remote Colab switch requests (allows remote Colab supervisor on any leased GPU to adapt natively!). |
| `_resolve_effective_max_model_len(...)` (`L724-746`) | **Audit / Harden** | All catalog text models now expose factual `native_max_position_embeddings`; preserve strictly for pre-connection local prompt compaction and never write its return value into `self.active_context_length` or endpoint registry JSON. |

---

### Module 6: `notebooks/serve_sandcastle_vllm.ipynb` & Bundle Manifest Sync

| Artifact | Action | Exact Responsibility & Verification |
|---|---|---|
| `notebooks/serve_sandcastle_vllm.ipynb` | **Regenerate** | Run `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()` and write byte-identically to `notebooks/serve_sandcastle_vllm.ipynb`. Must have 7 cells (1 markdown + 6 code cells), all 6 code cells AST-parse cleanly, Cell 1 SSOT matches live `export_colab_catalog_payload()`, Cell 2 has zero duplicated math + single-release CUDA `llama.cpp` installer + `cuda_verified: True` sentinel, Cell 4 embeds updated `curation/colab_server.py` with zero `0.85x` retry loop + native `vLLM`/`llama.cpp` flags, and zero leaked secrets. |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | **Verify parity (0 additions expected)** | Confirm both `RUNTIME_BUNDLE_MANIFEST` lists remain identical (177 entries) and `bootstrap_directory_platodoom_runtime()` materializes updated `catalog.py`, `colab_server.py`, `provision_colab_serving.py`, `api_client.py`, `session.py`, and `serve_sandcastle_vllm.ipynb` cleanly. |

---

### Module 7: Test Suite Updates & New FS-032 Part 2 Verification Suite

1. **Update Superseded Assertions in Existing Test Suites (strictly where tests pinned removed FS-015/Qwen4 legacy behavior):**
   - `tests/test_fs015_colab_dual_engine.py`:
     - Extend `test_zero_forbidden_math_and_shadow_symbols_across_slice_b_files` with FS-032 Part 2 forbidden symbols (`parse_vllm_reported_max_model_len`, `_VLLM_ESTIMATED_MAX_LEN_RE`, `reported_max_model_len`, `allow_context_retry`, `tight_qwen4_bf16`, `tot * 0.85`).
     - Update `test_vllm_serve_args_allows_nvfp4_on_sm80_uses_lossless_kv_and_omits_forced_max_len` -> assert `["--max-model-len", "auto"]` IS present when `max_model_len=None`, explicit override passes verbatim, and `sm_89` uses `auto` KV (not `nvfp4`).
     - Replace `test_vllm_bounded_retry_on_estimated_max_model_len` & `test_vllm_no_retry_when_estimated_max_len_below_4096` with **single-pass native `--max-model-len auto` boot test** (strictly 1 `Popen` call, live `/v1/models` readback) + **single-pass fail-fast verbatim error test** (strictly 1 `Popen` call, zero retry on OOM).
     - Update `test_llama_server_args_and_multishard_gguf_staging` & `test_llama_server_live_props_n_ctx_readback` -> assert `--ctx-size 0`, `--fit-ctx 32768`, `--kv-unified`, `--parallel 1` (solo), `--flash-attn on`, `--cache-type-k q8_0`, `--cache-type-v q8_0`, explicit `--ctx-size 65536` (omitting `--fit-ctx`), and live `/props` `n_ctx` readback ignoring `meta.n_ctx_train`.
   - `tests/test_fs015_local_control_plane.py`:
     - Update `r_off_a100` assertion in `test_dual_engine_router_rules_across_tiers`: `qwen4-35b-official` on `A100` (40GB) in `auto` mode now adapts cleanly to `vllm` `MXFP4_ONLINE` (while explicit `--engine llama.cpp` on `qwen4-35b-official` still fails fast, and `T4`/`L4` still reject `qwen4-35b-official`).
   - `tests/test_qwen4_catalog_and_colab_serving.py`:
     - Update `test_01` & `test_02`: remove `allowed_gpus` assertions; verify `qwen4-35b-official@BF16` passes on `G4`, `H100`, `A100-80GB` and fails on `A100`/`T4`; verify `qwen4-35b-official` auto adapts on `A100-40GB` (`MXFP4_ONLINE`) and fails on `T4`/`L4`/TPU.
     - Update `test_06`: assert `parse_vllm_reported_max_model_len` and `_VLLM_ESTIMATED_MAX_LEN_RE` are deleted (`assertFalse(hasattr(colab_server, ...))`).
     - Update `test_08`, `test_10`, `test_11`, `test_12`: assert `--max-model-len auto` in auto mode, `vllm==0.35.0` in static Cell 2, and clean live slot context binding in `test_12`.
2. **Add Dedicated FS-032 Part 2 End-to-End Verification Suite (`tests/test_fs032_part2_engine_native_sizing.py`):**
   - Covers every §6.2 acceptance criterion (#7–#11), §4 operational budget, and §5 Part 2 edge case using **real spawned subprocesses** (executable fake `vllm` / `llama-server` scripts validating CLI `--help` capability probing + single-pass launch + non-zero crash fail-fast) and **real loopback `ThreadingHTTPServer`** (`/health`, `/v1/models`, `/props`), with zero mutation of `~/.platodoom/sessions/` and zero stray child processes!

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module Dependency Graph

```mermaid
flowchart TD
    M1["M1: platodoom/catalog.py<br/>Declarative SSOT & Zero-Math Router"]
    M2["M2: curation/colab_server.py<br/>Capability Probers, Single-Pass vLLM,<br/>Native llama-server, Live Readback"]
    M3["M3: scripts/provision_colab_serving.py<br/>Cell 2 Router + Single-Release llama.cpp<br/>+ Sentinel Parity + Registry Defaults"]
    M4["M4: curation/api_client.py<br/>Registry Default Cleanup"]
    M5["M5: platodoom/session.py<br/>Switch Precision, Stack Telemetry,<br/>Manual Context Truthfulness"]
    M6["M6: notebooks/serve_sandcastle_vllm.ipynb<br/>Single-Source Regeneration + AST Audit"]
    M7["M7: Test Suites & Live Loopback Verification<br/>FS-032 Part 2 + FS-015/025/029/032-P1/Qwen4"]

    M1 --> M2
    M1 --> M3
    M1 --> M5
    M4 --> M3
    M4 --> M5
    M2 --> M6
    M3 --> M6
    M1 --> M6
    M2 --> M7
    M3 --> M7
    M5 --> M7
    M6 --> M7
```

### 4.2 Execution DAG (Sequential Waves vs. Parallelizable Work)

Because `architecture-implementer` is the single Stage 3 owner in one worktree, the DAG below defines strict topological wave ordering while highlighting independent edits and parallelizable verification suites:

- **Wave 1 (Foundational SSOT — Sequential Prerequisite):**
  - **Node 1A:** Implement Module 1 (`platodoom/catalog.py`): upgrade `VLLM_STANDARD_RUNTIME` to `vllm==0.35.0`, add `VLLM_DEFAULT_GPU_MEMORY_UTILIZATION = 0.90`, add `qwen4-35b-official@MXFP4_ONLINE`, delete all static `allowed_gpus` and `- 1.5`/`+ 4.0`/`- 6.0`/`- 2.0` math, align text model `max_model_len` to `native_max_position_embeddings`, and update `export_colab_catalog_payload()`.
  - **Node 1B (Parallel with 1A — zero shared symbols):** Implement Module 4 (`curation/api_client.py`): stop stamping hardcoded `MAX_MODEL_LEN = 16384` / `MAX_PARALLEL_AGENTS` defaults in `register_colab_qwen_endpoint()`.
- **Wave 2 (Core Serving Engines & Control Plane — Depends on Wave 1; 2A, 2B, 2C have disjoint file ownership):**
  - **Node 2A:** Implement Module 2 (`curation/colab_server.py`): delete `parse_vllm_reported_max_model_len` / `_VLLM_ESTIMATED_MAX_LEN_RE` / 2-pass `0.85x` retry loop; add `_detect_vllm_serve_capabilities()` & `_detect_llama_server_capabilities()`; refactor `select_colab_engine_and_artifact()`, `_check_host_ram_for_ple_offload()`, `build_vllm_serve_args()`, `build_llama_server_args()`, `_query_live_engine_metadata()`, `_default_spawn_vllm_process_slot()`, `_default_spawn_llama_server_process_slot()`, `_spawn_for_selection()`, and `EngineProcessSlot`/`LoadedModelSlot`/HTTP `/health` & `/v1/models` zero-placeholder readback.
  - **Node 2B:** Implement Module 3 (`scripts/provision_colab_serving.py`): deduplicate Cell 2 router to match Module 1 & Module 2 zero-math rules, fix `_c2_read_host_ram_gib()` (`tot * 0.85` removal), align `vllm==0.35.0`, fix runaway 10-release `llama.cpp` download loop + `cu13` + `--version` + `cuda_verified: True` sentinel parity, and stop stamping `16384` registry defaults.
  - **Node 2C:** Implement Module 5 (`platodoom/session.py`): fix `switch_model()` explicit-only `precision` forwarding, add `fetch_health=True` + `_ingest_live_telemetry()` in `configure_stack()` & `configure_multi_model_agents()`, and remove `or self.max_model_len` fallback in `connect_manual_endpoint()`.
- **Wave 3 (Generated Artifacts & Parity Sync — Strictly Sequential After Wave 2):**
  - **Node 3A:** Regenerate `notebooks/serve_sandcastle_vllm.ipynb` via `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`, AST-parse all 6 code cells, and verify zero secrets + exact SSOT catalog snapshot parity + standalone Cell 1+Cell 4 execution without `platodoom` installed.
  - **Node 3B:** Verify `platodoom/bundle.py` & `bin/platodoom.mjs` 177-file `RUNTIME_BUNDLE_MANIFEST` parity and isolated runtime materialization.
- **Wave 4 (Test Suite Alignment & New FS-032 Part 2 Suite — Depends on Wave 3):**
  - **Node 4A:** Update superseded assertions in `tests/test_fs015_colab_dual_engine.py`, `tests/test_fs015_local_control_plane.py`, and `tests/test_qwen4_catalog_and_colab_serving.py`.
  - **Node 4B:** Author `tests/test_fs032_part2_engine_native_sizing.py` with isolated subprocess & loopback HTTP tests covering every §6.2 acceptance criterion.
- **Wave 5 (Full Isolated Verification Gate — Parallel Test Execution):**
  - Run `pytest` across all affected and regression test suites in one pass:
    - `tests/test_fs032_part2_engine_native_sizing.py` (new)
    - `tests/test_fs015_colab_dual_engine.py`
    - `tests/test_fs015_local_control_plane.py`
    - `tests/test_qwen4_catalog_and_colab_serving.py`
    - `tests/test_fs025_multimodal_vision.py`
    - `tests/test_fs029_native_engine_lifecycle_no_timers.py`
    - `tests/test_fs032_part1_manual_colab_launch.py`
    - `tests/test_qwen4_cli_session_vision.py`
    - `tests/test_colab_drive_notebook_sync.py`
  - Confirm `0` failures, `0` skipped critical tests, `0` leaked child processes, and `git diff --stat` strictly inside Part 2 scope.

---

## 5. Objectively Measurable `{correct required outputs}` Verification Matrix (§6.2)

Implementation is **`{sufficient}`** iff every row below is verified with live automated checks:

| FS-032 §6.2 Criterion | Concrete Verification Test & Exact Required Output |
|---|---|
| **#7 Zero Residual Hand-Rolled Math** | Static AST & regex scan across `platodoom/catalog.py`, `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `curation/api_client.py`, `platodoom/session.py`, and `notebooks/serve_sandcastle_vllm.ipynb` returns `0` matches for: `parse_vllm_reported_max_model_len`, `_VLLM_ESTIMATED_MAX_LEN_RE`, `reported_max_model_len`, `allow_context_retry`, `tight_qwen4_bf16`, `tot * 0.85`, `allowed_gpus`, `vram - 1.5`, `vram_gb - 1.5`, `vram_total - 1.5`, `ple_ram + 4.0`, `ple + 4.0`, `ple_g + 4.0`, `- 6.0`, `vram_total - 2.0`, `vram_gb - 2.0`, `eff_vram - 2.0`, and `or 32768`. |
| **#8 Native `vLLM` Single-Pass Auto-Sizing & Capability Probing** | Real spawned fake `vllm` executable + loopback HTTP server verifies: (a) `[vllm_bin, "serve", "--help"]` is probed once (cached), (b) auto mode emits `--max-model-len auto` (or `-1` when binary only advertises `-1`), (c) High-RAM non-hybrid model emits `--kv-offloading-size 16/32 --kv-offloading-backend native`, (d) `sm_80` & `sm_89` Qwen4 emit `--kv-cache-dtype auto` (no `nvfp4`) while `sm_90`/`sm_120` emit `--kv-cache-dtype nvfp4`, (e) strictly **1** `Popen` boot pass reaches `/health` HTTP `200`, (f) live `/v1/models` `max_model_len` (e.g. `196608`) propagates identically to supervisor `/health`, `/v1/models`, endpoint registry JSON, and `PlatoSession.active_context_length`, (g) explicit `--max-model-len 65536` passes verbatim, and (h) a legacy fake `vllm` binary lacking `--max-model-len auto`/`-1` fails fast with `error_code="unsupported_vllm_auto_context"` and `0` subprocess spawns. |
| **#9 Native `llama.cpp` Auto-Fit, Unified KV, Solo Slot & Provisioning** | Real spawned fake `llama-server` executable + loopback HTTP server verifies: (a) auto mode emits `--fit on --fit-target 1024 --ctx-size 0 --fit-ctx 32768 --kv-unified --parallel 1 --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0 --jinja --reasoning-format auto --metrics`, (b) multi-agent `agent_count=3` emits `--parallel 3 --kv-unified`, (c) explicit `--max-model-len 65536` emits `--ctx-size 65536` and omits `--fit-ctx`, (d) live `/props` `default_generation_settings.n_ctx=98304` + `total_slots=1` overrides `/v1/models` `meta.n_ctx_train=1048576` (never reporting `1048576` or `32768`), (e) startup log `offloaded 28/40 layers to GPU` sets `memory_placement="hybrid_gpu_cpu_offload"`, and (f) Cell 2 `llama.cpp` installer stops after evaluating strictly `1` GitHub release (never looping 10 releases), verifies `--version` + `--list-devices`, refuses silent CPU-only execution, and writes `"cuda_verified": True` matching `_is_llama_cpp_sentinel_ready()`. |
| **#10 Adaptive Boot Across Neighboring Big GPUs** | Cross-router parity test executes `catalog.select_engine_and_artifact()`, `colab_server.select_colab_engine_and_artifact()`, AND Cell 2's generated Python code (via `exec()`) for a notebook generated for `H100`/`G4` when Colab actually leases `A100` (39.5 GiB / 77.8 GiB RAM), `A100-80GB` (79.25 GiB / 155.5 GiB), `H100` (79.25 GiB / 155.5 GiB), and `G4` (95.0 GiB / 180 GiB): all three routers agree 100% and cleanly boot `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`, and `qwen-122b-moe` across all 4 GPUs with `0` false VRAM-mismatch aborts; `PlatoSession.switch_model()` omits locally-guessed `precision` unless explicitly requested. |
| **#11 Fail-Fast Truthfulness & Clean Runtime Release** | Real spawned crashing engine child process verifies: (a) strictly `1` spawn attempt (zero retry), (b) verbatim engine error surfaces immediately (`<= 5s`) via `VLLMStartupError` with PGID cleanly terminated (`0` orphan processes), (c) explicit incompatible engine (`--engine llama.cpp` on no-GGUF model; `--engine vllm` on 400B model) never silently cross-falls back or falls back to CPU-only, and (d) Cell 2 / Cell 4 fatal exits emit `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` and invoke `google.colab.runtime.unassign()`. |
| **Artifact & Regression Parity** | `notebooks/serve_sandcastle_vllm.ipynb` is byte-identical to `render_checked_in_serve_notebook_bytes()`, all 6 code cells AST-parse cleanly, `RUNTIME_BUNDLE_MANIFEST` stays 177-file identical between Python and `.mjs`, and all FS-015 / FS-025 / FS-029 / FS-032 Part 1 / Qwen4 pytest suites pass 100%. |

