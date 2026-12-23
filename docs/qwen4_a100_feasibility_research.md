# Qwen4-35B-A3B (`OBLITERATUS` & `Cyber-Frost`) on Google Colab High-RAM A100 — First-Principles Feasibility Research

**Status:** Research & First-Principles Feasibility Audit Only (no codebase modifications)  
**Target Models:**
- **"qwen4 ablit"** — `qwen4-obliteratus-35b` ([`OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`](https://huggingface.co/OBLITERATUS/Qwen4-35B-A3B-OBLITERATED) + official GGUF & community quantized variants)
- **"qwen 4blackfrost"** — `qwen4-cyberfrost-35b` ([`Blackfrost-AI/Cyber-Frost-35B-FP8`](https://huggingface.co/Blackfrost-AI/Cyber-Frost-35B-FP8), sibling official repos `Blackfrost-AI/Cyber-Frost-35B-NVFP4` & `Blackfrost-AI/Cyber-Frost-35B`, plus community quantized & GGUF variants)

**Target Hardware (Both Colab High-RAM A100 SKUs):**
- **Colab A100-40GB High-RAM:** `NVIDIA A100-SXM4-40GB` (`sm_80` Ampere, `39.50 GiB` usable VRAM, `~83.5 GB` / `77.77 GiB` host RAM, `~201–235 GB` ephemeral disk)
- **Colab A100-80GB High-RAM:** `NVIDIA A100-SXM4-80GB` (`sm_80` Ampere, `79.25 GiB` usable VRAM, `~167 GB` / `155.53 GiB` host RAM, `~201–235 GB` ephemeral disk)

**Evaluation Taxonomy:** Aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Pinned vLLM Commit Audited:** `vllm-project/vllm @ 54d590dfea08569e5b366ac52fa78aea37015697` (`vllm-0.35.0rc1.dev448+g54d590dfe`, pinned in [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L268-L272))

---

## 1. Executive Verdict

**Short Answer:**
- **On Colab A100-80GB High-RAM (`79.25 GiB` VRAM / `155.5 GiB` RAM): YES — BOTH models are physically and kernel-level feasible in vLLM on `sm_80`.**
  - **`qwen4-cyberfrost-35b` (`Blackfrost-AI/Cyber-Frost-35B-FP8`)** is **already eligible in `platodoom` today** and runs on `A100-80GB` with **~33–37 GiB of spare KV pool** — enough for its **full 1,048,576 (1M) native context even in lossless BF16 KV cache** (`20.625 GiB`), via Marlin/Humming W8A16 MoE dequantization on `sm_80`.
  - **`qwen4-obliteratus-35b` (`OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`, official BF16)** is currently **blocked only by hardcoded `platodoom` software gates**, NOT by hardware impossibility on `A100-80GB`. Its true binary GPU weight footprint is **`65.263 GiB`** (text-only, no MTP) / **`66.862 GiB`** (+MTP) / **`67.694 GiB`** (+Vision+MTP) — **not** the `72.0 GiB` figure hardcoded in `platodoom` (a decimal-GB vs binary-GiB unit `{errors}` bug). In native BF16 on `A100-80GB`, it fits with **bounded context (~215K–354K tokens in BF16 KV, or ~415K–687K tokens in FP8 KV)**. Even better: using pinned vLLM's built-in **online MoE quantization** (`fp8_per_block` or `mxfp4`) — or the community FP8 twin `sunkencity/Qwen4-35B-A3B-OBLITERATED-FP8-MTP` — drops GPU weights to `35.27 GiB` (FP8) or `21.20 GiB` (MXFP4) and unlocks the **full 1M context window** on `A100-80GB`.
- **On Colab A100-40GB High-RAM (`39.50 GiB` VRAM / `77.8 GiB` RAM): NO for both default checkpoints as-is — YES ONLY via 4-bit weights (vLLM W4A16 or `llama.cpp` GGUF).**
  - **`Blackfrost-AI/Cyber-Frost-35B-FP8`** is **arithmetically impossible** in vLLM on `A100-40GB` (`35.270 GiB` minimum GPU weights vs `37.13 GiB` at `u=0.94`, leaving `-0.14 GiB` to `-2.57 GiB` after eager workspace -> guaranteed CUDA OOM).
  - **`OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (native BF16)** is **arithmetically impossible** in vLLM on `A100-40GB` (`65.263 GiB` GPU weights > `39.50 GiB` VRAM -> `-30+ GiB` deficit).
  - **HOWEVER, BOTH models CAN physically run on Colab A100-40GB High-RAM if 4-bit weights are used:**
    1. **Official `Blackfrost-AI/Cyber-Frost-35B-NVFP4`** (`22.138 GiB` GPU text-only / `23.737 GiB` +MTP, `19.074 GiB` FP8 PLE in `77.8 GiB` RAM) **IS supported on `sm_80` (A100)** by pinned vLLM (`ModelOptMixedPrecisionConfig.get_min_capability() == 75` via Marlin/Humming W4A16), leaving **`+10.2 to +13.0 GiB` KV pool** (~500K–640K tokens in BF16 KV). It is currently blocked **solely** by `platodoom`'s false `cc_int < 120` Blackwell-only gate (`curation/colab_server.py:4390-4394`). Community `Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE` (`22.138 GiB` GPU) is an empirically Ampere-proven alternative.
    2. **Official `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`** can run on `A100-40GB` via **(a)** pinned vLLM **online MXFP4 MoE-only quantization** (`--quantization mxfp4 --quantization-config '{"linear":{"activation":null,"weight":null},"moe":{"weight":"mxfp4","activation":null}}'` -> **`21.201 GiB`** GPU weights via layerwise meta-device quantization + Marlin/Humming W4A16 on `sm_80`, `38.148 GiB` BF16 PLE in `77.8 GiB` RAM, leaving `~13.8 GiB` KV pool; *requires live Colab smoke test of layerwise shard streaming*), OR **(b)** **official bundled GGUF** (`OBLITERATUS/Qwen4-35B-A3B-OBLITERATED/gguf/Qwen4-35B-A3B-OBLITERATED-Q4_K_M.gguf`, `33.08 GiB` total incl. `IQ4_NL` PLE on CPU -> `~20–22 GiB` GPU VRAM) via `llama.cpp` (`qwen4exp` merged in PR `#33626`).

---

## 2. Executive Feasibility Matrix

> **Legend:** **YES** = physically & kernel-feasible with ample headroom; **YES (TIGHT)** = physically & kernel-feasible with capped `max_model_len` / eager mode; **BLOCKED (GATE)** = physically feasible, currently blocked by `platodoom` software gate; **NO (OOM)** = arithmetically impossible on VRAM (guaranteed CUDA OOM); **UNVERIFIED LIVE** = statically verified in pinned vLLM `54d590df` source, pending live Colab `sm_80` smoke run.

| Model & Variant / Runtime Path | Repo / Checkpoint | GPU Weights (Text / +MTP / +Vis+MTP) | PLE Host RAM | **Colab A100-40GB High-RAM** (`39.50 GiB` VRAM / `77.8 GiB` RAM) | **Colab A100-80GB High-RAM** (`79.25 GiB` VRAM / `155.5 GiB` RAM) |
|---|---|---:|---:|---|---|
| **`qwen4-cyberfrost-35b`** (default FP8, **as-is in `platodoom`**) | `Blackfrost-AI/Cyber-Frost-35B-FP8` | `35.27` / `36.87` / `37.70 GiB` | `19.07 GiB` | **NO (OOM)** — `-0.14` to `-2.57 GiB` KV deficit; also rejected by `colab_server.py:4449` (`< 70 GiB`) | **YES (WORKS TODAY)** — Eligible in `platodoom`; `+33.2–37.2 GiB` KV pool -> **full 1M context in BF16 KV** (`20.63 GiB`) |
| **`qwen4-cyberfrost-35b@NVFP4`** (official sibling, vLLM W4A16) | `Blackfrost-AI/Cyber-Frost-35B-NVFP4` | `22.14` / `23.74` / `24.57 GiB` | `19.07 GiB` | **YES (BLOCKED BY `platodoom` GATE)** — `sm_80` Marlin/Humming W4A16 (`min_cap=75`); `+10.2–13.0 GiB` KV (~500K–640K BF16 KV) | **YES (BLOCKED BY `platodoom` GATE)** — `+46–50 GiB` KV pool -> **full 1M context in BF16 KV** + high concurrency |
| **`qwen4-cyberfrost-35b@BF16`** (official sibling, native BF16) | `Blackfrost-AI/Cyber-Frost-35B` | `65.26` / `66.86` / `67.69 GiB` | `38.15 GiB` | **NO (OOM)** — `-28.1` to `-30.6 GiB` deficit | **YES (TIGHT; BLOCKED BY `platodoom` GATE)** — `+4.4–7.2 GiB` KV -> ~215K–354K BF16 KV (requires capped `max_model_len`) |
| **`Cyber-Frost` Community INT4 W4A16** (vLLM Marlin) | `Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE` | `22.14` / `22.66` / `23.49 GiB` | `19.07 GiB` | **YES (AMPERE-PROVEN)** — Verified on Ampere (2× RTX 3090); `+11.0–13.0 GiB` KV (~530K–640K BF16 KV) | **YES** — `+47–50 GiB` KV pool -> full 1M context in BF16 KV |
| **`Cyber-Frost` Community GGUF** (`llama.cpp` `qwen4exp`) | `freakyskittle/Cyber-Frost-35B-GGUF` (`Q4_K_M` / `Q8_0`) | `~19–21 GiB` (`Q4_K_M`) / `~36–39 GiB` (`Q8_0`) *(w/ PLE on CPU)* | `~11–20 GiB` | **YES (`Q4_K_M`)** — `31.20 GiB` total file; PLE on CPU -> `~15+ GiB` VRAM free (`Q8_0` too tight) | **YES (`Q4_K_M` & `Q8_0`)** — Both fit with large KV headroom (outside `platodoom`'s vLLM runtime) |
| **`qwen4-obliteratus-35b`** (official BF16, **as-is in `platodoom`**) | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` | `65.26` / `66.86` / `67.69 GiB` | `38.15 GiB` | **NO (OOM)** — `-28.1` to `-30.6 GiB` deficit; also rejected by `catalog.py:796` & `colab_server.py:4449-4454` | **YES (TIGHT; BLOCKED BY `platodoom` GATE)** — True weights `65.26 GiB` (not `72.0`!); `+4.4–7.2 GiB` KV -> ~215K–354K BF16 KV (eager/capped) |
| **`qwen4-obliteratus-35b` + vLLM Online `fp8_per_block` MoE** | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (quantized at load) | `35.27` / `36.87` / `37.70 GiB` | `38.15 GiB` | **NO (OOM)** — Same `-0.14` to `-2.57 GiB` deficit as Cyber-Frost FP8 | **YES (UNVERIFIED LIVE; BLOCKED BY GATE)** — Layerwise meta-device quant -> Marlin W8A16; `+33–37 GiB` KV -> **full 1M BF16 KV** |
| **`qwen4-obliteratus-35b` + vLLM Online `mxfp4` MoE-only** | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (quantized at load) | `21.20` / `21.86–22.80` / `22.69–23.63 GiB` | `38.15 GiB` | **YES (UNVERIFIED LIVE; BLOCKED BY GATE)** — Portable Triton `downcast_to_mxfp` + Marlin W4A16 (`sm_80`); `+11–13.9 GiB` KV (~530K–670K BF16 KV); `38.15 GiB` PLE fits `77.8 GiB` RAM | **YES (UNVERIFIED LIVE; BLOCKED BY GATE)** — `+47–51 GiB` KV pool -> **full 1M context in BF16 KV** |
| **`OBLITERATUS` Community FP8** (pre-quantized, vLLM W8A16) | `sunkencity/Qwen4-35B-A3B-OBLITERATED-FP8-MTP` | `35.27` / `36.12` / `36.95 GiB` | `19.07 GiB` | **NO (OOM)** — `-0.14` to `-1.82 GiB` KV deficit | **YES** — Byte-identical structure to `Qwen/Qwen4-35B-A3B-FP8`; `+34–37 GiB` KV -> **full 1M BF16 KV** |
| **`OBLITERATUS` Official GGUF** (`llama.cpp` `qwen4exp`) | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED/gguf/` (`Q4_K_M`, `Q8_0`) or `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF` | `~19–22 GiB` (`Q4_K_M`) / `~36–39 GiB` (`Q8_0`) *(w/ PLE on CPU)* | `~11–20 GiB` | **YES (`Q4_K_M`)** — `30.64–33.08 GiB` total; `IQ4_NL` PLE on CPU -> `~15+ GiB` VRAM free (`Q8_0` too tight) | **YES (`Q4_K_M` & `Q8_0`)** — Fits effortlessly (requires `llama.cpp`, outside `platodoom`'s vLLM runtime) |

---

## 3. Exact Primary-Source Weight, PLE, Vision & MTP Footprint Analysis

All figures below were computed **directly from live Hugging Face Hub `.safetensors` binary headers (HTTP `Range` reads), `model.safetensors.index.json`, and `/api/models/...?blobs=true`** — zero guesses or README approximations. Binary gibibytes (`1 GiB = 1024^3 B`) and decimal gigabytes (`1 GB = 10^9 B`) are explicitly separated because confusing them caused a material `{correctness}` defect in `platodoom`.

### 3.1 Shared Qwen4-35B-A3B Architecture Geometry
Verified from `config.json` across `Qwen/Qwen4-35B-A3B`, `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`, and `Blackfrost-AI/Cyber-Frost-35B-FP8`:
- **Model class / type:** `Qwen4MoeForConditionalGeneration` / `model_type: "qwen4_moe"` (text sub-config: `qwen4_moe_text`, `vocab_size = 248,320`, native `max_position_embeddings = 1,048,576`).
- **40 Decoder Layers (`hidden_size = 2048`):**
  - **30 Gated DeltaNet (`linear_attention`) layers:** `linear_num_key_heads = 16`, `linear_num_value_heads = 32`, `linear_key_head_dim = 128`, `linear_value_head_dim = 128`, `linear_conv_kernel_dim = 4`. Constant recurrent state per sequence regardless of context length: **`61.41 MiB/seq`** in FP32 SSM state (`30 × [32 × 128 × 128 × 4 B + conv_state]`), or **`31.41 MiB/seq`** in BF16 SSM state.
  - **10 Qwen Sparse Attention (`full_attention`) layers:** `num_attention_heads = 16`, `num_key_value_heads = 2`, `head_dim = 256`; Top-K sparse indexer (`indexer_heads = 4`, `indexer_kv_heads = 1`, `indexer_head_dim = 128`, `indexer_compress_ratio = 4`, `sparse_budget = 2048`).
- **MoE Structure (every layer):** `num_experts = 256`, `num_experts_per_tok = 8`, `moe_intermediate_size = 512`, plus 1 gated shared expert (`shared_expert_intermediate_size = 512`), plus 4-branch Hyper-Connections (`hc_count = 4`, `hc_lowrank = 256`).
  - **Routed expert parameters across 40 layers:** `40 × 256 × (2 × 512 × 2048 + 2048 × 512) = 32,212,254,720 params` (**`60.000 GiB`** exact in BF16, **`30.000 GiB`** in FP8, **`15.000 GiB`** packed FP4/INT4).
  - **Non-expert LM core (`embed_tokens`, `lm_head`, 30 GDN, 10 QSA, 40 shared experts, 40 HC, layer-2 PLE projections):** **`5.263 GiB`** (`5,650,704,920 B`) in BF16 across all repos (kept unquantized in BF16 in all FP8/NVFP4/W4A16 variants).
- **Per-Layer Embeddings (PLE / Engram N-gram Table) at Layer 1 (`layers.1.ple.ple_embedding.ngram_embedding`):** `10,000,000 × 2,048` (128 shards = `20.48B` params) — **`38.148 GiB`** (`40.961 GB`) in BF16, **`19.074 GiB`** (`20.480 GB`) in FP8. **CPU-offloaded by default in vLLM** (`EngramConfig.cpu_offload: bool = True`).
- **Multimodal Vision Tower (`model.visual.*`):** 27 layers, 333 BF16 tensors = **`0.832 GiB`** (`893,142,496 B`). Omitted from GPU when `--language-model-only` is passed.
- **MTP Speculative Head (`mtp.*`):** 1 hybrid layer (`mtp_num_hidden_layers = 1`): **`1.599 GiB`** (`1,717,249,536 B`, 31 tensors) in BF16; **`0.849 GiB`** (`912,139,776 B`, 1,565 tensors) in FP8; **`0.521 GiB`** in INT4.

### 3.2 Byte-Exact Tensor Inventory Across 9 Inspected Repositories

| Repository | Quant Scheme | Indexed Disk (GB / GiB) | LM Core GPU (No Vis, No MTP) | Vision (`model.visual.*`) | MTP (`mtp.*`) | GPU Total: Text + MTP | GPU Total: Vis + MTP | PLE Host RAM (CPU Offload) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`** *(official, rev `97480906`)* | BF16 (4 shards; excl. 94.6 GB GGUFs) | `113.65 GB` / `105.842 GiB` | **`65.263 GiB`** (`70,075,214,360 B`) | `0.832 GiB` | **`1.599 GiB`** *(restored Dec 12)* | **`66.862 GiB`** | **`67.694 GiB`** | **`38.148 GiB`** (`40.961 GB`, BF16) |
| **`Blackfrost-AI/Cyber-Frost-35B-FP8`** *(official)* | Block-FP8 `[128,128]` routed experts + BF16 non-expert + FP8 PLE | `60.97 GB` / `56.783 GiB` (33 shards) | **`35.270 GiB`** (`37,870,823,960 B`) | `0.832 GiB` | **`1.599 GiB`** *(BF16 MTP)* | **`36.869 GiB`** | **`37.701 GiB`** | **`19.074 GiB`** (`20.480 GB`, FP8) |
| **`Blackfrost-AI/Cyber-Frost-35B-NVFP4`** *(official)* | ModelOpt `MIXED_PRECISION`: NVFP4 `gs=16` experts (`15.00 GiB` U8 + `1.875 GiB` F8 scales) + BF16 non-expert + FP8 PLE | `46.88 GB` / `43.659 GiB` (11 shards) | **`22.138 GiB`** (`23,770,343,960 B`) | `0.832 GiB` | **`1.599 GiB`** *(BF16 MTP)* | **`23.737 GiB`** | **`24.569 GiB`** | **`19.074 GiB`** (`20.480 GB`, FP8) |
| **`Blackfrost-AI/Cyber-Frost-35B`** *(official)* | BF16 (33 shards) | `113.65 GB` / `105.842 GiB` | **`65.263 GiB`** | `0.832 GiB` | `1.599 GiB` | `66.862 GiB` | `67.694 GiB` | `38.148 GiB` (`40.961 GB`, BF16) |
| **`Qwen/Qwen4-35B-A3B-FP8`** *(official ref)* | Block-FP8 `[128,128]` + FP8 MTP + FP8 PLE | `60.17 GB` / `56.034 GiB` (33 shards) | **`35.270 GiB`** | `0.832 GiB` | `0.849 GiB` *(FP8 MTP)* | `36.119 GiB` | `36.951 GiB` | `19.074 GiB` (`20.480 GB`, FP8) |
| **`Qwen/Qwen4-35B-A3B`** *(official ref)* | BF16 (33 shards) | `113.65 GB` / `105.842 GiB` | **`65.263 GiB`** | `0.832 GiB` | `1.599 GiB` | `66.862 GiB` | `67.694 GiB` | `38.148 GiB` (`40.961 GB`, BF16) |
| **`sunkencity/Qwen4-35B-A3B-OBLITERATED-FP8-MTP`** *(community FP8)* | Block-FP8 `[128,128]` + grafted FP8 MTP + FP8 PLE | `60.17 GB` / `56.033 GiB` (20 shards) | **`35.270 GiB`** | `0.832 GiB` | `0.849 GiB` *(FP8 MTP)* | `36.119 GiB` | `36.951 GiB` | `19.074 GiB` (`20.480 GB`, FP8) |
| **`Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE`** *(community INT4)* | `compressed-tensors` INT4 `gs=32` (`15.00 GiB` I32 + `7.14 GiB` BF16/scales) + FP8 PLE | `45.72 GB` / `42.577 GiB` (34 shards) | **`22.138 GiB`** | `0.832 GiB` | `0.521 GiB` *(INT4 MTP)* | `22.659 GiB` | `23.491 GiB` | `19.074 GiB` (`20.480 GB`, FP8) |
| **`chimingw/Cyber-Frost-35B-GPTQ-MIX48-FP8PLE`** *(community GPTQ)* | Calibrated mixed INT4/INT8 (~5.47 bpw) + FP8 PLE | `49.60 GB` / `46.190 GiB` (34 shards) | **`25.764 GiB`** | `0.832 GiB` | `0.521 GiB` | `26.285 GiB` | `27.117 GiB` | `19.074 GiB` (`20.480 GB`, FP8) |

### 3.3 GGUF Ecosystem Verified on Hugging Face Hub
- **Official `OBLITERATUS` GGUFs:**
  - Bundled inside `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED/gguf/` (commit `f0e908cc`, `2026-12-05`): `Q4_K_M` = **`35.52 GB` (`33.08 GiB`)**, `Q8_0` = **`59.08 GB` (`55.02 GiB`)** (combined `94.6 GB` — correctly excluded by `platodoom`'s `ignore_patterns` in [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L6872)).
  - Standalone `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF`: `Q4_K_M` = **`32.90 GB` (`30.64 GiB`)** across 3 shards (text-only, no MTP/vision; per `GGUF-MANIFEST.json`, uses `IQ4_NL` for the 20.48B PLE table `~11–12 GiB` + `Q4_K` for MoE experts).
- **Community `Cyber-Frost` GGUFs:**
  - `freakyskittle/Cyber-Frost-35B-GGUF`: `Q4_K_M` = **`33.50 GB` (`31.20 GiB`)**, `Q8_0` = **`59.98 GB` (`55.87 GiB`)**, `mmproj-F16.gguf` = `0.84 GiB`.
  - `mradermacher/Cyber-Frost-35B-RR-i1-GGUF`: imatrix GGUF quant suite (`IQ4_XS` through `Q6_K`).

### 3.4 Three Material Data-Drift & Unit `{errors}` Found in `platodoom` / Spec 006
1. **Decimal-GB vs Binary-GiB Inflation (`+6.7 GiB` phantom overhead on BF16, `+5.8 GiB` on NVFP4):**
   - [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L725-L798) and [functional_specification_006.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_006.md#L48-L59) hardcode `OBLITERATUS` BF16 as `weights_gb: 72.0` (`min_vram_gb: 78.5`), `Qwen4-official` BF16 as `72.7`, `Qwen4-official` FP8 as `39.7`, and `Cyber-Frost` NVFP4 as `27.9` — treating decimal GB totals (including vision + MTP) as binary GiB!
   - The true binary text-only GPU footprints are **`65.263 GiB`** (BF16), **`35.270 GiB`** (FP8), and **`22.138 GiB`** (NVFP4). That `6.7 GiB` phantom overestimate is why Spec 006 assumed BF16 could not fit on `A100-80GB` (`79.25 GiB`).
2. **Stale `has_mtp: False` on `OBLITERATUS`:**
   - [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L797) and [functional_specification_006.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_006.md#L131-L133) state `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` ships 0 `mtp.*` tensors.
   - Commit **`97480906` (`2026-12-12T22:38:20Z`)** on Hugging Face Hub **restored all 31 BF16 MTP tensors** (`model-mtp.safetensors`, `1.599 GiB`) into `model.safetensors.index.json` (1,466/1,466 tensors). Once downloaded locally, `platodoom`'s dynamic safetensors header scanner ([_checkpoint_has_mtp_weights](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4051-L4075)) *will* detect `mtp.*` and enable MTP speculative decoding whenever `net_kv_pool_gib >= 8.0`.
3. **MTP Weight Undercount When `language_model_only=True`:**
   - [inspect_local_checkpoint_footprint_gib](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L6129-L6132) subtracts `non_lm_bytes` (both `model.visual.*` AND `mtp.*`) whenever `language_model_only=True`, even when [build_vllm_serve_command](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4682-L4691) subsequently turns on `method: "mtp"` — undercounting active GPU weights by `1.599 GiB` (BF16 MTP on Cyber-Frost/OBLITERATUS) or `0.849 GiB` (FP8 MTP on official Qwen4).

---

## 4. Layer A — Physical Hardware & Memory Arithmetic on Colab High-RAM A100

### 4.1 Exact KV Cache & State Equations on `sm_80`
Verified against `vllm/models/qwen4_exp/nvidia/qsa.py`, `qsa_indexer.py`, and [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L6235-L6275):
- **Main QSA KV elements/token/layer:** `2 (K+V) × 2 KV heads × 256 head_dim = 1,024 elements/tok/layer` across 10 full-attention layers.
- **QSA Indexer KV elements/token/layer:** `1 KV head × 128 head_dim / 4 compress_ratio = 32 elements/tok/layer` across 10 layers. On `sm_80`, indexer KV **must** be `bf16` (`64 B/tok/layer`, `640 B/tok` total; see §5.1).

| KV Cache Config on `sm_80` | Supported on A100 (`sm_80`)? | Bytes / Token (All 10 QSA Layers) | 128K Tokens | 256K Tokens | 512K Tokens | 1,048,576 (1M) Tokens | + GDN State per Active Seq (30 Layers) |
|---|---|---:|---:|---:|---:|---:|---:|
| **`auto` (`bf16` main + `bf16` indexer)** | **YES (recommended default)** | `21,120 B/tok` (`20.625 KiB`) | `2.578 GiB` | `5.156 GiB` | `10.313 GiB` | **`20.625 GiB`** | `+0.060 GiB` (FP32 SSM) / `+0.031 GiB` (BF16 SSM) |
| **`fp8` (`fp8_e4m3` uint8-stored main + `bf16` indexer)** | **YES** *(with coding-quality caveat `#74381`)* | `10,880 B/tok` (`10.625 KiB`) | `1.328 GiB` | `2.656 GiB` | `5.313 GiB` | **`10.625 GiB`** | `+0.060 GiB` (FP32 SSM) / `+0.031 GiB` (BF16 SSM) |
| **`nvfp4` main + `fp8` indexer** | **NO (`NotImplementedError` `< sm_89`)** | `6,080 B/tok` (`5.938 KiB`) | — | — | — | `5.938 GiB` *(Hopper/Blackwell only)* | — |

*(Note on minor `{correctness}` bug in [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L6255): `idx_elem_bytes` assumes `1.0` whenever `kv_dtype_norm.startswith("fp8")`, which undercounts `sm_80` FP8 KV by `320 B/tok` = `0.3125 GiB` at 1M because `sm_80` forces `bf16` indexer KV.)*

### 4.2 First-Principles VRAM Budgets — Colab A100-80GB High-RAM (`79.25 GiB` VRAM, `155.5 GiB` RAM)

Using `gpu_memory_utilization = 0.94` (`74.495 GiB` vLLM pool; leaves `4.75 GiB` for CUDA context / driver / allocator fragmentation), conservative runtime activation + MoE workspace `~2.0 GiB` (eager) or `~3.2 GiB` (bounded CUDA graphs, e.g. `-cc.cudagraph_capture_sizes` capped or default low concurrency):

| Scenario on **A100-80GB** (`74.50 GiB` @ `u=0.94`) | GPU Weights | Runtime Workspace (Eager / Graph) | Net KV Pool (`GiB`) | Max Single-Seq Context (`bf16` KV) | Max Single-Seq Context (`fp8` KV) | PLE Host RAM vs `155.5 GiB` | Physical Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| **`Cyber-Frost-35B-FP8`** (Text only, no MTP) | `35.270 GiB` | `2.0` / `3.2 GiB` | **`37.23`** / **`36.03 GiB`** | **1M** (`20.63 GiB`, `1.75×` spare) | **1M** (`10.63 GiB`, `3.4×` spare) | `19.07 GiB` (`136.4 GiB` free) | **YES — Ample headroom** |
| **`Cyber-Frost-35B-FP8`** (Text + BF16 MTP) | `36.869 GiB` | `2.0` / `3.2 GiB` | **`35.63`** / **`34.43 GiB`** | **1M** (`20.63 GiB`, `1.67×` spare) | **1M** (`10.63 GiB`, `3.2×` spare) | `19.07 GiB` (`136.4 GiB` free) | **YES — Ample headroom** |
| **`Cyber-Frost-35B-FP8`** (Vision ON + MTP) | `37.701 GiB` | `2.8` / `4.0 GiB` *(incl. ViT act)* | **`33.99`** / **`32.79 GiB`** | **1M** (`20.63 GiB`, `1.59×` spare) | **1M** (`10.63 GiB`, `3.1×` spare) | `19.07 GiB` (`136.4 GiB` free) | **YES — Ample headroom** |
| **`Cyber-Frost-35B-NVFP4`** (Text + MTP, W4A16) | `23.737 GiB` | `2.2` / `3.4 GiB` | **`48.56`** / **`47.36 GiB`** | **1M** (`20.63 GiB`, `2.3×` spare) | **1M** (`10.63 GiB`, `4.5×` spare) | `19.07 GiB` (`136.4 GiB` free) | **YES — Maximum headroom** |
| **`OBLITERATUS` BF16** (Text only, no MTP, `--enforce-eager`) | `65.263 GiB` | `2.0 GiB` *(eager)* | **`7.23 GiB`** | **~354K tokens** *(1M = OOM)* | **~687K tokens** *(1M = OOM)* | `38.15 GiB` (`117.4 GiB` free) | **YES (TIGHT) — Cap `max_model_len` <= 262K** |
| **`OBLITERATUS` BF16** (Text + BF16 MTP, bounded graphs) | `66.862 GiB` | `2.0` / `3.2 GiB` | **`5.63`** / **`4.43 GiB`** | **~273K** / **~215K tokens** | **~532K** / **~415K tokens** | `38.15 GiB` (`117.4 GiB` free) | **YES (TIGHT) — Cap `max_model_len` <= 131K–196K** |
| **`OBLITERATUS` BF16** (Vision ON + MTP, eager) | `67.694 GiB` | `2.8 GiB` *(eager + ViT)* | **`4.00 GiB`** | **~190K tokens** *(below `platodoom`'s 6.0 GiB VLM floor)* | **~370K tokens** | `38.15 GiB` (`117.4 GiB` free) | **MARGINAL (Eager only, tight VLM)** |
| **`OBLITERATUS` + Online `fp8_per_block` MoE** (Text + MTP) | `36.869 GiB` *(or `35.27` w/o MTP)* | `2.0` / `3.2 GiB` | **`35.63`** / **`34.43 GiB`** | **1M** (`20.63 GiB`) | **1M** (`10.63 GiB`) | `38.15 GiB` (`117.4 GiB` free) | **YES (Unverified live smoke)** |
| **`OBLITERATUS` + Online `mxfp4` MoE-only** (Text, no MTP) | **`21.201 GiB`** | `2.2` / `3.4 GiB` | **`51.09`** / **`49.89 GiB`** | **1M** (`20.63 GiB`, `2.4×` spare) | **1M** (`10.63 GiB`, `4.7×` spare) | `38.15 GiB` (`117.4 GiB` free) | **YES (Unverified live smoke)** |
| **`sunkencity/OBLITERATED-FP8-MTP`** (Text + FP8 MTP) | `36.119 GiB` | `2.0` / `3.2 GiB` | **`36.38`** / **`35.18 GiB`** | **1M** (`20.63 GiB`) | **1M** (`10.63 GiB`) | `19.07 GiB` (`136.4 GiB` free) | **YES — Drop-in FP8 twin** |

### 4.3 First-Principles VRAM Budgets — Colab A100-40GB High-RAM (`39.50 GiB` VRAM, `77.77 GiB` RAM)

At `gpu_memory_utilization = 0.94`, the maximum vLLM GPU pool is **`37.130 GiB`** (leaving `2.37 GiB` for CUDA driver/runtime):

| Scenario on **A100-40GB** (`37.13 GiB` @ `u=0.94`) | GPU Weights | Runtime Workspace (Eager / Graph) | Net KV Pool (`GiB`) | Max Single-Seq Context (`bf16` KV) | Max Single-Seq Context (`fp8` KV) | PLE Host RAM vs `77.8 GiB` | Physical Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| **`Cyber-Frost-35B-FP8`** (Text only, even w/o MTP) | `35.270 GiB` | `2.0 GiB` *(eager)* | **`-0.14 GiB`** | **0 (OOM)** | **0 (OOM)** | `19.07 GiB` (`58.7 GiB` free) | **NO — ARITHMETICALLY IMPOSSIBLE** |
| **`Cyber-Frost-35B-FP8`** (+MTP / +Vis+MTP) | `36.87` / `37.70 GiB` | `2.0–2.8 GiB` | **`-1.74`** / **`-3.37 GiB`** | **0 (OOM)** | **0 (OOM)** | `19.07 GiB` | **NO — ARITHMETICALLY IMPOSSIBLE** |
| **`OBLITERATUS` BF16** (native) | `65.263 GiB` | `2.0 GiB` | **`-30.13 GiB`** | **0 (OOM)** | **0 (OOM)** | `38.15 GiB` (`39.6 GiB` free) | **NO — ARITHMETICALLY IMPOSSIBLE** |
| **`OBLITERATUS` + Online `fp8_per_block` MoE** | `35.270 GiB` | `2.0 GiB` | **`-0.14 GiB`** | **0 (OOM)** | **0 (OOM)** | `38.15 GiB` | **NO — ARITHMETICALLY IMPOSSIBLE** |
| **`Cyber-Frost-35B-NVFP4`** (Text only, no MTP, W4A16) | **`22.138 GiB`** | `2.2` / `3.4 GiB` | **`+12.79`** / **`+11.59 GiB`** | **~630K** / **~570K tokens** | **1M** (`10.63 GiB`) | `19.07 GiB` (`58.7 GiB` free) | **YES — Fits cleanly on `sm_80` W4A16** |
| **`Cyber-Frost-35B-NVFP4`** (Text + BF16 MTP, W4A16) | **`23.737 GiB`** | `2.2` / `3.4 GiB` | **`+11.19`** / **`+9.99 GiB`** | **~550K** / **~490K tokens** | **~1M** / **~955K tokens** | `19.07 GiB` (`58.7 GiB` free) | **YES — Fits cleanly on `sm_80` W4A16** |
| **`Cyber-Frost-35B-NVFP4`** (Vision ON + MTP) | `24.569 GiB` | `3.0` / `4.2 GiB` | **`+9.56`** / **`+8.36 GiB`** | **~468K** / **~408K tokens** | **~915K** / **~795K tokens** | `19.07 GiB` (`58.7 GiB` free) | **YES — Exceeds 6.0 GiB VLM floor** |
| **`Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE`** (Text + INT4 MTP) | **`22.659 GiB`** | `2.2` / `3.4 GiB` | **`+12.27`** / **`+11.07 GiB`** | **~605K** / **~545K tokens** | **1M** (`10.63 GiB`) | `19.07 GiB` (`58.7 GiB` free) | **YES — Ampere-proven community INT4** |
| **`OBLITERATUS` + Online `mxfp4` MoE-only** (Text, no MTP) | **`21.201 GiB`** | `2.2` / `3.4 GiB` | **`+13.73`** / **`+12.53 GiB`** | **~675K** / **~615K tokens** | **1M** (`10.63 GiB`) | `38.15 GiB` (`39.6 GiB` free) | **YES (Unverified live smoke)** |
| **`OBLITERATUS` Official GGUF `Q4_K_M`** (`llama.cpp`, PLE on CPU) | **`~19–22 GiB`** *(LM core)* | `~1.5–2.0 GiB` | **`+13–16 GiB`** | **~500K+** *(w/ GGUF KV)* | **1M** *(Q8_0 KV)* | `~11–12 GiB` (`~66 GiB` free) | **YES — Via `llama.cpp` (non-vLLM)** |
| **`Cyber-Frost` Community GGUF `Q4_K_M`** (`llama.cpp`, PLE on CPU) | **`~19–21 GiB`** *(LM core)* | `~1.5–2.0 GiB` | **`+14–16 GiB`** | **~500K+** | **1M** *(Q8_0 KV)* | `~11–12 GiB` (`~66 GiB` free) | **YES — Via `llama.cpp` (non-vLLM)** |

### 4.4 Colab Ephemeral Disk Budget Check
- Standard Colab High-RAM A100 VMs provision **`~235.7 GB` total disk (`~195–205 GB` free** after OS + Python/CUDA + `/opt/vllm-qwen4-venv`).
- **`Cyber-Frost-35B-FP8` (`60.97 GB`)** and **`Cyber-Frost-35B-NVFP4` (`46.88 GB`)** fit comfortably with `>130 GB` free.
- **`OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (`113.65 GB` safetensors)** fits **ONLY IF** the `94.6 GB` `gguf/` subdirectory is excluded (`ignore_patterns=["*.gguf", "gguf/*"]`), which leaves `~80–90 GB` free. Downloading the full repo unfiltered (`208.3 GB`) risks exhausting Colab's ephemeral disk immediately! (`platodoom` already excludes `*.gguf` and `gguf/*` in [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L6872) and [scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L2153-L2169).)

---

## 5. Layer B — Serving Engine & NVIDIA Ampere (`sm_80`) Kernel Audit

Audited directly against the exact vLLM wheel pinned by `platodoom`: **`vllm-project/vllm @ 54d590dfea08569e5b366ac52fa78aea37015697`** (`vllm-0.35.0rc1.dev448+g54d590dfe`, committed `2026-12-07T20:08:17Z`).

### 5.1 Qwen4 Core Architecture Kernels on `sm_80` (Ampere)

| Subsystem | Pinned vLLM Primary Source | `sm_80` (A100) Compatibility & Exact Dispatch Path |
|---|---|---|
| **QSA Sparse Attention** | `vllm/models/qwen4_exp/nvidia/qsa.py`, `ops/qsa.py:66-67`, `ops/qsa_flashinfer.py:30`, `ops/qsa_fp8.py:30` | **SUPPORTED.** FlashInfer QSA (`qsa_flashinfer.py:30`) and native FP8 tensor-core QSA (`qsa_fp8.py:30`) are strictly gated to `sm_100` (Blackwell). `sm_80` cleanly selects `QWEN4_EXP_QSA_TRITON` (which explicitly contains an `_is_sm80()` helper; upstream PR `#73692` adds tuned `sm_80` split-K configs). |
| **QSA Main KV Cache Dtypes** | `vllm/models/qwen4_exp/nvidia/qsa.py:451-453`, `ops/qsa.py:31-40, 160, 223` | **`auto`/`bf16`: SUPPORTED.** **`fp8`/`fp8_e4m3`: SUPPORTED on `sm_80`** via `uint8` raw storage + inline PTX `e4m3 -> fp16` decode (no FP8 tensor cores needed), *but* upstream Issue `#74381` reports uncalibrated FP8 KV degrades 40K–65K coding trajectories on Ampere (`PR #74814` adds `int8_per_token_head`). **`nvfp4`: BLOCKED on `sm_80`** (`if cap < (8, 9): raise NotImplementedError`). |
| **QSA Indexer KV Cache** | `vllm/models/qwen4_exp/nvidia/qsa_indexer.py:168-186` | **`bf16` ONLY on `sm_80`.** Passing `"auto"` (or omitting `--attention-config.indexer_kv_dtype`) defaults cleanly to `bf16`. Explicitly passing `fp8` raises `ValueError("indexer_kv_dtype='fp8' requires SM89+...")`. |
| **Gated DeltaNet (30 Linear Layers)** | `vllm/models/qwen4_exp/nvidia/model.py:306-337`, `ops/fla` / Triton | **SUPPORTED.** Standard FLA/Triton chunked & recurrent GDN kernels run natively on `sm_80`. |
| **4-Branch Hyper-Connections** | `vllm/models/qwen4_exp/nvidia/hyperconnection.py:125, 166-171, 224, 247-248` | **SUPPORTED.** CuTe-DSL small-M kernels are gated to `sm_90`/`sm_100`/`sm_120`; `sm_80` cleanly falls back to Triton (`hc_up_gate_mix_triton` for `num_tokens >= 32`) and standard PyTorch ops. Zero `sm_89+` crash. |
| **PLE / Engram CPU & Disk Offload** | `vllm/config/engram.py:47-54, 226-241`; `vllm/models/qwen4_exp/common/ngram_embedding.py:245-273, 367-424, 664-678` | **SUPPORTED (BOTH BF16 & FP8 PLE ON `sm_80`!).** `cpu_offload=True` by default. `_lookup_ple_embedding_from_pinned_kernel` copies raw bytes over UVA specifically so **FP8 E4M3FN works below `sm_89`** without triggering Triton's `fp8e4nv` error, then `Qwen4ExpPLEFp8EmbeddingMethod.dequantize` executes standard PyTorch `embeddings.to(output_dtype) * weight_scale.to(output_dtype)`. Also supports `--engram-config '{"disk_offload":true}'` (`~0 GiB` RAM, `0 GiB` VRAM). Only multi-GPU `peer_group_size` requires `sm_89+` (`engram.py:233`). |

### 5.2 Quantized Weight & Online Quantization Kernels on `sm_80` (Ampere)

Because NVIDIA A100 (`sm_80`) lacks native FP8 (`sm_89+`) and FP4 (`sm_100+`) Tensor Core MMA instructions, **every 8-bit FP8 and 4-bit FP4/INT4 checkpoint runs on `sm_80` via weight-only W8A16 / W4A16 dequantization kernels** (Marlin or Humming — both of which explicitly support `cc >= (7, 5)`!).

| Quantization Path | Target Checkpoints | Pinned vLLM `54d590df` Source Proof | Runs on `sm_80` (A100)? | Exact Kernel Backend & Notes |
|---|---|---|---|---|
| **Pre-quantized Block-FP8 `[128,128]` MoE** | `Cyber-Frost-35B-FP8`, `Qwen4-35B-A3B-FP8`, `sunkencity/OBLITERATED-FP8-MTP` | `fp8.py:146-147` (`get_min_capability() == 75`); `oracle/fp8.py:449-625`; `marlin_moe.py:552, 573`; `fused_humming_moe.py:494, 561-567` | **YES** | **Marlin / Humming W8A16** (`kFp8Static128BlockSym`, `activation=None`). Confirmed live on `sm_80` (A800 in `vllm#75118`; CMP 170HX `sm_80` in `Beling86` README). |
| **Pre-quantized ModelOpt `MIXED_PRECISION` NVFP4** | `Blackfrost-AI/Cyber-Frost-35B-NVFP4` | `modelopt.py:2181-2189` (`ModelOptMixedPrecisionConfig.get_min_capability() == 75`, docstring: *"Validated end-to-end on a Tesla T4 (SM75) and A100 (SM80)"*); `marlin_utils_fp4.py:32-33` (`cc >= 75`); `marlin_moe.py:552, 578` (`kNvfp4Static`, `activation=None`); `fused_humming_moe.py:488, 566` | **YES** *(Contradicts `platodoom`'s `sm_120` gate!)* | **Marlin / Humming W4A16** on routed experts (`group_0` NVFP4 `gs=16`) + `Qwen4ExpPLEFp8EmbeddingMethod` on CPU-offloaded PLE (`group_1` FP8). Independently confirmed on Ampere (`sm_86`) in `vllm#71952`. *(Note: `PR #70464` only restricts W4A4 *emulation*, NOT Marlin/Humming W4A16.)* |
| **Pre-quantized `compressed-tensors` / GPTQ INT4 W4A16** | `Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE`, `chimingw/Cyber-Frost-35B-GPTQ-MIX48-FP8PLE` | `marlin_moe.py:552, 579-584` (`kInt4Static32`, `kInt4Static`); `fused_humming_moe.py:457, 566` | **YES** | **Marlin / Humming W4A16**. Live-verified on Ampere (2× RTX 3090, `sm_86`). |
| **Online `mxfp4` MoE-Only Quantization (of BF16)** | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (BF16) | `online/base.py:280-283` (`min_cap=75`); `online/moe_base.py:26-31` (`uses_meta_device=True`, layerwise processing); `online/mxfp4.py:155-196`; `mxfp4_utils.py:592-618` (portable Triton `downcast_to_mxfp`); `oracle/mxfp4.py:516-526`; `marlin_moe.py:552, 576` (`kMxfp4Static, None`); `common/ngram_embedding.py:267-273` (BF16 PLE fallback) | **YES (Statically verified; live smoke required)** | Quantizes the `60.0 GiB` BF16 routed experts layer-by-layer to **`15.938 GiB`** MXFP4 (`15.0 GiB` packed FP4 + `0.938 GiB` e8m0 `gs=32` scales) -> **`21.201 GiB`** total text-only GPU weights! Runs via **Marlin / Humming W4A16** on `sm_80`. Linear layers stay BF16 (`--quantization-config '{"linear":{"activation":null,"weight":null},"moe":{"weight":"mxfp4","activation":null}}'`). |
| **Online `fp8_per_block` MoE-Only Quantization (of BF16)** | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (BF16) | `online/base.py:280-283`; `online/fp8.py:573-618, 765-845`; `oracle/fp8.py:449-625`; `common/ngram_embedding.py:267-273` | **YES on A100-80GB** *(OOM on 40GB)* | Uses `OnlineQuantizationConfig` (avoids `Fp8Config(is_checkpoint_fp8_serialized=False)` PLE error at `common/ngram_embedding.py:263`), shrinks BF16 routed experts `60.0 -> 30.0 GiB` (`35.27 GiB` text-only GPU) via **Marlin / Humming W8A16**. *(Verify `per_block_cast_to_fp8` on `sm_80` during smoke test; `int8` per-channel via `Int8OnlineMoEMethod` -> Humming W8A16 is a second W8A16 option at `online/int8.py:45-62` & `oracle/int8.py:34, 189`.)* |
| **Online `int4_per_group_32` / `nvfp4` MoE** | BF16 | `online/int4.py:194-198`; `online/nvfp4.py:235-236` | **NO** | `Int4PerGroup32OnlineMoEMethod` is **ROCm-only** (`NotImplementedError` on CUDA); `Nvfp4OnlineMoEMethod` is **Blackwell `sm_100`-only** (`ValueError` on `sm_80`). |
| **Legacy `--quantization fp8` (Non-Online `Fp8Config`)** | BF16 | `common/ngram_embedding.py:261-265` | **NO (CRASHES)** | Explicitly raises `NotImplementedError("Qwen4Exp PLE embedding only supports serialized FP8 checkpoints")`. Must use `OnlineQuantizationConfig` (`fp8_per_block` / `mxfp4`) instead. |
| **vLLM BitsAndBytes (`--quantization bitsandbytes`)** | BF16 | `docs/features/quantization/bnb.md` | **NO** | Removed from in-tree vLLM 0.35 (moved to external `vllm-bnb-plugin`); incompatible with fused MoE weights. |

### 5.3 Critical Upstream vLLM Bugs & Operational Traps on `sm_80`
1. **Host-RAM Pinning Explosion with High `max_num_seqs` (`vllm-project/vllm#72161`):**
   - Pinned host-RAM staging buffers for Qwen4 PLE scale with `max_num_seqs`. Defaulting `max_num_seqs=128` or `256` can trigger excessive pinned memory allocation / Linux OOM-killer on constrained RAM hosts. **Mitigation:** Keep `--max-num-seqs <= 32` (and `<= 16` on A100-40GB / tight BF16 A100-80GB).
2. **Uncalibrated FP8 KV Degradation on Long Coding Trajectories (`vllm-project/vllm#74381`):**
   - Using `--kv-cache-dtype fp8` without calibrated KV scales degrades 40K–65K coding sessions on Ampere GPUs (`PR #74814` proposes `int8_per_token_head`). **Mitigation:** Default to **`--kv-cache-dtype auto` (lossless BF16 KV)** on `sm_80`; only opt into `fp8` KV if 500K–1M context is needed on A100-40GB.
3. **`sm_80` QSA Performance & `flashinfer` Autotune (`vllm#73692`, `vllm#75118`):**
   - Always pass `--disable-flashinfer-autotune` (already done by `platodoom` at [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4663-L4664)). Expect lower decode throughput on `sm_80` than on Hopper/Blackwell due to W8A16/W4A16 dequantization + Triton QSA rather than native FP8/FP4 Tensor Cores + FlashInfer QSA (`sm_100`).
4. **Online Quantization Peak RAM / Load Time on `OBLITERATUS`'s 49.9 GB Shards (Unverified Live Risk):**
   - `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` stores 113.65 GB across only **4 shards** (`~49.9 GB` each for shards 1–2, `~12.1 GB` shard 3, `1.7 GB` MTP shard). While `safetensors` mmaps files lazily and `OnlineMoEMethodBase` uses `uses_meta_device=True` (`online/moe_base.py:31`) + layerwise processing (`model_loader/reload/layerwise.py`), **actual peak RSS and wall-clock quantization time on Colab A100-40GB (`77.8 GiB` RAM) have NOT been measured live** — if Linux page cache plus `38.15 GiB` pinned BF16 PLE competes with online quantization buffers, `--engram-config '{"disk_offload":true}'` provides a zero-RAM PLE escape hatch.

### 5.4 Non-vLLM Fallback Engines Evaluated
1. **Hugging Face `transformers` + `bitsandbytes` (`NF4`/`INT8`) — NOT VIABLE (`{insufficient}`):**
   - Verified in `huggingface/transformers` PR `#51678` (`modeling_qwen4_moe.py:668`): routed MoE experts are stored as fused 3D `nn.Parameter` tensors (`self.gate_up_proj = nn.Parameter(...)`), **not** `nn.Linear` modules. `BitsAndBytesConfig` skips `nn.Parameter` tensors entirely, leaving `60.0 GiB` of BF16 experts unquantized on GPU! (Only `_no_placement_params = ["ple.ple_embedding.ngram_embedding.weight"]` at line 1002 keeps PLE off GPU.)
2. **`llama.cpp` (`qwen4exp`, PR `#33626` merged) — VIABLE FALLBACK FOR BOTH A100-40GB AND A100-80GB:**
   - Verified directly in `ggml-org/llama.cpp` `src/models/qwen4exp.cpp` and `src/llama-model.cpp`: full Qwen4 architecture support (GDN + QSA + 4-branch HC + PLE n-gram hash table with `llama_prefetch_rows` at `qwen4exp.cpp:1670-1674` and lazy CPU-backed prefetch at `llama-model.cpp:2027-2030`).
   - Offloading `per_layer_tok_embd` to CPU (`-ot "per_layer_tok_embd=CPU"` or default CPU placement) keeps the `~11–12 GiB` (`IQ4_NL`) PLE table in Colab's `77.8–155.5 GiB` system RAM while loading the remaining `~19–22 GiB` (`Q4_K_M`) LM core onto A100-40GB VRAM (`~15+ GiB` free for KV cache).
   - **Architectural boundary:** `platodoom` Spec 006 is strictly a native `vllm serve` runtime; adopting `llama.cpp` would require adding a separate non-vLLM serving backend.

---

## 6. Layer C — Audit of Hardcoded Software Gates in `platodoom`

To maintain root-cause architectural ownership, every gate currently blocking A100-40GB or A100-80GB execution in `platodoom` is isolated below from physical hardware reality:

| Gate Location | Exact Code / Rule Today | What It Blocks Today | Physical Reality on A100 (`sm_80`) |
|---|---|---|---|
| [platodoom/catalog.py:754-767](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L754-L767) | `_VARIANTS_QWEN4_CYBERFROST["NVFP4"]["allowed_gpus"] = ["G4"]`, `weights_gb: 27.9` | Blocks `qwen4-cyberfrost-35b@NVFP4` on **both** `A100` (40GB) and `A100-80GB` | **FALSE HARDWARE GATE + UNIT ERROR.** True weights = `22.14 GiB` (`23.74 GiB` +MTP); `sm_80` supported via Marlin/Humming W4A16 (`modelopt.py:2181-2189`). Physically fits **both A100-40GB & A100-80GB**! |
| [curation/colab_server.py:4385-4394](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4385-L4394) | `if is_nvfp4_ckpt and cc_int < 120: raise ValueError(...)` | Hard-crashes NVFP4 launch on A100 (`cc_int=80`) and even H100 (`cc_int=90`) | **FALSE KERNEL GATE.** Pinned vLLM `ModelOptMixedPrecisionConfig.get_min_capability() == 75` explicitly validates A100 (`sm_80`). |
| [platodoom/catalog.py:784-799](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L784-L799) & [L1774-1826](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L1774-L1826) | `qwen4-obliteratus-35b`: `allowed_gpus: ["G4"]`, `supported_hardware_tiers: ["G4"]`, `weights_gb: 72.0`, `min_vram_gb: 78.5`, `has_mtp: False` | Blocks `qwen4-obliteratus-35b` on **both** `A100-80GB` and `A100` (40GB) before launch | **INFLATED WEIGHT + OVERLY BROAD GATE ON A100-80GB.** True text-only weights = `65.263 GiB` (fits `A100-80GB` native BF16 w/ capped `max_model_len`, or full 1M via online `fp8_per_block`/`mxfp4`); MTP restored Dec 12 (`97480906`). Correctly rejects native BF16 on A100-40GB. |
| [curation/colab_server.py:4448-4458](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4448-L4458) | `if eff_total_vram < 70.0: raise ValueError(...)` (L4449); `if (resolved_precision == "BF16" or clean_alias == "qwen4-obliteratus-35b") and eff_total_vram < 88.0: raise ValueError(...)` (L4454) | **L4449** rejects ALL Qwen4 models on `A100-40GB` (`39.5 GiB < 70.0`). **L4454** rejects `qwen4-obliteratus-35b` and `Cyber-Frost@BF16` on `A100-80GB` (`79.2 GiB < 88.0`). | **L4449** accurately blocks FP8/BF16 on 40GB, but wrongly blocks 4-bit (`Cyber-Frost-NVFP4` / `W4A16` / online `mxfp4`). **L4454** wrongly blocks `OBLITERATUS` BF16 (with bounded context) and online-quantized `OBLITERATUS` on `A100-80GB`. |
| [curation/colab_server.py:4413-4417](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4413-L4417) | `elif is_qwen4: quantization_flag = None` | Disables online quantization (`fp8_per_block`, `mxfp4`) for Qwen4 BF16 checkpoints | Prevents `OBLITERATUS` BF16 from auto-quantizing online on A100-80GB (or A100-40GB via MXFP4). |
| [platodoom/catalog.py:4311-4333](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L4311-L4333) & [platodoom/session.py:745-752](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L745-L752) | `_check_hardware_tier_and_precision_eligibility()` & offline fallback catalog (`compatible_gpus: ["G4", "H100", "A100-80GB"]`) | Rejects `A100` (40GB) at CLI/session pre-flight for all Qwen4 models, and `A100-80GB` for `qwen4-obliteratus-35b` | Matches Spec 006 §1.2, not physical W4A16 / online-quant / bounded-BF16 capability. |
| [scripts/provision_colab_serving.py:2993-3044](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L2993-L3044) | Cell 2 GPU tier detection (`vram_gb >= 71.28 -> A100-80GB`, `>= 36.0 -> A100`) & `_c2_min_floor` check | Correctly classifies Colab `A100-80GB` vs `A100` (40GB); fails fast if catalog `min_vram_gb * 0.90` exceeds detected VRAM | Correctly catches Colab silent downgrades from 80GB to 40GB, but relies on inflated catalog `weights_gb`/`min_vram_gb`. |

> **Transparency Note on Referenced Sessions (`platodoom-chat-5b491cb3` & `platodoom-chat-213937fe`):** Those two session log directories were not present under `~/.platodoom/sessions/` on this host (newest local sessions there date from Nov 22–24), so their exact raw tracebacks were not read directly. However, their reported failure modes map 1-to-1 to the two hardcoded guards above: landing on `A100-80GB` (`79.2 GiB`) with `qwen4-obliteratus-35b` hits [curation/colab_server.py:4454-4458](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4454-L4458) (`eff_total_vram < 88.0`), while landing on `A100-40GB` (`39.5 GiB`) hits [curation/colab_server.py:4449-4453](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4449-L4453) (`eff_total_vram < 70.0`) and [platodoom/catalog.py:4311-4317](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L4311-L4317).

---

## 7. Concrete Serving Configurations & Verification Recommendations

All configurations below target the pinned Qwen4 vLLM wheel (`vllm-0.35.0rc1.dev448+g54d590dfe`, commit `54d590df`) on NVIDIA A100 (`sm_80`), omitting `--attention-config.indexer_kv_dtype` (defaults safely to `bf16`) and capping `--max-num-seqs` to prevent Issue `#72161` host-RAM spikes.

### 7.1 Colab A100-80GB High-RAM (`79.25 GiB` VRAM / `155.5 GiB` RAM)

1. **`qwen4-cyberfrost-35b` (Best Quality, Works Today in `platodoom`):**
   - Checkpoint: `Blackfrost-AI/Cyber-Frost-35B-FP8` (`36.87 GiB` GPU w/ MTP, `19.07 GiB` PLE RAM)
   - Key flags: `--dtype bfloat16 --kv-cache-dtype auto --gpu-memory-utilization 0.94 --max-model-len 1048576 --max-num-seqs 32 --mamba-ssm-cache-dtype auto --language-model-only --disable-flashinfer-autotune --trust-remote-code --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}'`
   - Outcome: Full 1M context in lossless BF16 KV (`20.63 GiB`) inside `~34.4 GiB` KV pool.

2. **`qwen4-obliteratus-35b` — Option A (Native BF16, Zero Quantization Loss, Bounded Context):**
   - Checkpoint: `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (`65.26 GiB` text-only w/o MTP; `38.15 GiB` PLE RAM; exclude `gguf/*`)
   - Key flags: `--dtype bfloat16 --kv-cache-dtype auto --gpu-memory-utilization 0.94 --max-model-len 262144 --max-num-seqs 16 --enforce-eager --mamba-ssm-cache-dtype auto --language-model-only --disable-flashinfer-autotune --trust-remote-code` *(omit `--speculative-config` to save `1.60 GiB` MTP weights and keep `~7.23 GiB` KV pool)*
   - Outcome: Lossless BF16 weights + lossless BF16 KV up to `262K` context (`5.16 GiB` KV).

3. **`qwen4-obliteratus-35b` — Option B (Full 1M Context via FP8 or Online MXFP4):**
   - **Pre-quantized community FP8:** `sunkencity/Qwen4-35B-A3B-OBLITERATED-FP8-MTP` (`36.12 GiB` GPU w/ FP8 MTP, `19.07 GiB` PLE RAM) — same flags as Cyber-Frost FP8 above -> **full 1M BF16 KV**.
   - **Official BF16 + vLLM Online `fp8_per_block` MoE:** add `--quantization fp8_per_block --quantization-config '{"linear":{"activation":null,"weight":null}}'` *(pending live `sm_80` smoke test of `per_block_cast_to_fp8`)* — or **Online `mxfp4` MoE-only:** `--quantization mxfp4 --quantization-config '{"linear":{"activation":null,"weight":null},"moe":{"weight":"mxfp4","activation":null}}'` (`21.20 GiB` GPU weights -> `~50 GiB` KV pool).

### 7.2 Colab A100-40GB High-RAM (`39.50 GiB` VRAM / `77.8 GiB` RAM)

1. **`qwen4-cyberfrost-35b` — Official `Blackfrost-AI/Cyber-Frost-35B-NVFP4` (vLLM W4A16):**
   - Footprint: `22.14 GiB` text-only (`23.74 GiB` w/ MTP), `19.07 GiB` FP8 PLE RAM.
   - Key flags: `--dtype bfloat16 --kv-cache-dtype auto --gpu-memory-utilization 0.94 --max-model-len 262144 --max-num-seqs 16 --mamba-ssm-cache-dtype auto --language-model-only --disable-flashinfer-autotune --trust-remote-code` (scales up to `~524K` in BF16 KV or `1M` if `--kv-cache-dtype fp8` is accepted).
   - Fallback if any unexpected ModelOpt edge case surfaces on Colab's specific `sm_80` driver: `Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE` (`22.66 GiB` GPU w/ INT4 MTP, already Ampere-proven).

2. **`qwen4-obliteratus-35b` — Official Repo on A100-40GB:**
   - **Path 1 (vLLM Native, Unverified Live Smoke):** `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (excluding `gguf/*`) with `--quantization mxfp4 --quantization-config '{"linear":{"activation":null,"weight":null},"moe":{"weight":"mxfp4","activation":null}}' --dtype bfloat16 --kv-cache-dtype auto --gpu-memory-utilization 0.94 --max-model-len 262144 --max-num-seqs 16 --language-model-only --disable-flashinfer-autotune --trust-remote-code`. *(Add `--engram-config '{"disk_offload":true}'` if peak host RAM during shard load + `38.15 GiB` BF16 PLE approaches `77.8 GiB`.)*
   - **Path 2 (`llama.cpp` GGUF, Proven Architecture):** `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF` (`Q4_K_M`, `30.64 GiB` total) or bundled `gguf/Qwen4-35B-A3B-OBLITERATED-Q4_K_M.gguf` (`33.08 GiB`) via `llama-server` (`ggml-org/llama.cpp` post-PR `#33626`) with PLE on CPU (`~19–22 GiB` GPU VRAM, `~15+ GiB` free for KV cache).

---

## 8. Sufficiency Assessment & Live Verification Gate (`LANGUAGE.md`)

Under [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md):
- **Static & Mathematical Feasibility Proof:** **`{sufficient}`** — Every byte count, KV equation, PLE host RAM requirement, `sm_80` kernel capability check, and `platodoom` software gate has been verified directly against primary sources (HF binary safetensors headers, pinned vLLM commit `54d590df` source lines, `llama.cpp` `qwen4exp.cpp`, `transformers` PR `#51678`, and `platodoom` source).
- **Live Colab `sm_80` Runtime Telemetry:** **`{insufficient}` until smoke-tested live** — Per *Runtime Reality & Infrastructure Ownership*, before relaxing `platodoom`'s catalog/supervisor gates in production code, execute three targeted live smoke checks on a real Colab A100 (`sm_80`) instance to measure `{correct required outputs}` (clean `200 OK` `/v1/chat/completions`, zero CUDA illegal-memory-access / OOM `{errors}`, measured peak VRAM, peak host RSS, and tokens/sec):
  1. `Blackfrost-AI/Cyber-Frost-35B-NVFP4` on `A100` (`sm_80`) confirming Marlin/Humming W4A16 dispatch + FP8 PLE UVA lookup.
  2. `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` native BF16 (`--enforce-eager --max-model-len 262144`) on `A100-80GB` confirming actual post-load free KV pool vs the `7.23 GiB` analytical model.
  3. `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` with online `--quantization mxfp4` (and `fp8_per_block`) confirming layerwise meta-device loading across the 49.9 GB shards does not spike VRAM or host RSS past A100-40GB / A100-80GB limits.

---

## 9. Primary Sources Cited

- **Local Repository (`platodoom-cli`):**
  - [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md)
  - [functional_specification_006.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_006.md#L1-L188)
  - [platodoom/catalog.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L265-L427) (pinned wheel & GPU tiers), [L720-L799](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L720-L799) (variant dicts), [L1654-L1827](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L1654-L1827) (Qwen4 catalog entries), [L4286-L4334](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L4286-L4334) (tier/precision eligibility), [L5999-L6275](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L5999-L6275) (safetensors header scanner & KV equations), [L6835-L6875](file:///Users/diesel/desktop/platodoom-cli/platodoom/catalog.py#L6835-L6875) (GGUF ignore filter)
  - [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L3655-L3856) (physical memory budget solver), [L4008-L4075](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4008-L4075) (PLE host-RAM guard & MTP detector), [L4385-L4474](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4385-L4474) (`sm_120` NVFP4 gate, `< 70 / < 88 GiB` Qwen4 gates, KV dtype dispatch), [L4616-L4692](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4616-L4692) (`vllm serve` argv assembly)
  - [scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L2153-L2169) (download filter), [L2980-L3091](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L2980-L3091) (Cell 2 hardware classifier)
  - [platodoom/session.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L427-L505), [L730-L804](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L730-L804)
- **Hugging Face Hub Primary Manifests & Safetensors Binary Headers (Inspected Live):**
  - `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` (commit `97480906`, `2026-12-12T22:38:20Z`) & `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF`
  - `Blackfrost-AI/Cyber-Frost-35B-FP8`, `Blackfrost-AI/Cyber-Frost-35B-NVFP4` (`modelopt 0.48.0`, `MIXED_PRECISION`), `Blackfrost-AI/Cyber-Frost-35B`
  - `Qwen/Qwen4-35B-A3B-FP8`, `Qwen/Qwen4-35B-A3B`
  - `sunkencity/Qwen4-35B-A3B-OBLITERATED-FP8-MTP`, `Tech2wild/Cyber-Frost-35B-W4A16-FP8PLE`, `chimingw/Cyber-Frost-35B-GPTQ-MIX48-FP8PLE`, `freakyskittle/Cyber-Frost-35B-GGUF`, `Beling86/Qwen4-35B-A3B-W8A8-INT8`
- **Upstream vLLM (`vllm-project/vllm @ 54d590dfea08569e5b366ac52fa78aea37015697`), Recipes, Transformers & llama.cpp:**
  - Official Recipe: `https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B.md`
  - Qwen4 kernels: `vllm/models/qwen4_exp/nvidia/{model.py,qsa.py,qsa_indexer.py,hyperconnection.py,ops/qsa.py,ops/qsa_flashinfer.py,ops/qsa_fp8.py}`, `vllm/models/qwen4_exp/common/ngram_embedding.py`, `vllm/config/engram.py`
  - Quantization & MoE oracles: `vllm/model_executor/layers/quantization/{fp8.py,modelopt.py,utils/marlin_utils_fp4.py,utils/mxfp4_utils.py,online/{base.py,moe_base.py,fp8.py,mxfp4.py,int8.py,int4.py,nvfp4.py}}`, `vllm/model_executor/layers/fused_moe/{oracle/{fp8.py,mxfp4.py,int8.py},experts/{marlin_moe.py,fused_humming_moe.py}}`, `docs/features/quantization/{online.md,bnb.md}`
  - Upstream GitHub Issues/PRs: `vllm-project/vllm` `#71952`, `#72161`, `#73692`, `#74381`, `#74814`, `#75118`, `#70464`; `huggingface/transformers` PR `#51678` (`modeling_qwen4_moe.py:668, 1002`); `ggml-org/llama.cpp` PR `#33626` (`src/models/qwen4exp.cpp`, `src/llama-model.cpp`)
