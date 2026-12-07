# Implementation Blueprint (Auto-Bridged for Run `20261207T203601-005-c2mz`)

## Strict Stage 3 Disjoint File-Ownership Partition (Zero Merge Overlap — MANDATORY)
Before editing any file, every active Stage 3 implementer MUST claim its owned paths on the Stage 3 Blackboard and post/verify shared exported function signatures and JSON payload field names so zero files overlap across worktrees:
- **`architecture-implementer` (Exclusive Owner of Local CLI, Interactive `Vision? [y/N]` Prompt, Session Lifecycle & `omp` Adapter):** Exclusively owns `platodoom/cli.py` (`--vision` / `--no-vision` overrides, `platodoom models` table and `--json` output showing exact official-author HF repo IDs, GPU-resident weights, and host-RAM PLE offload figures, and automatic prompt skipping for non-TTY / `-p` / `--non-interactive` / `--json` / `--dry-run` / `--no-colab` runs), `platodoom/repl.py` (universal interactive `Vision? [y/N]:` prompt defaulting to `No`/text-only across all 8 vision-capable LLMs with clean re-prompt on invalid input and clean exit with zero provisioning/leases on `Ctrl+C`/`EOF`, `/model` menu listing for the 3 Qwen4 aliases and pre-boot/reload vision prompt triggering, and live warm/active GPU vision-mode status display), `platodoom/session.py` (`qwen4_moe` family recognition, `1,048,576`-token `/v1/models` context propagation without clamping to legacy `16K`/`32K` fallbacks, `enable_thinking`/`reasoning_effort` & streaming reasoning delta compatibility, end-to-end `enable_vision` / `SANDCASTLE_VLLM_ENABLE_VISION` propagation into Colab boot and `/model` hot-swaps, and warm-GPU attachment inheriting live vision state while failing fast or explicitly reloading if `--vision` mismatches a text-only warm GPU), `scripts/omp_qwen_adapter.py` (`1,048,576`-token context propagation without legacy clamping and `qwen4_moe` metadata compatibility), and `tests/test_qwen4_cli_session_vision.py`. Must NOT edit `platodoom/catalog.py`, `platodoom/cache_model.py`, `scripts/provision_colab_serving.py`, or `notebooks/serve_sandcastle_vllm.ipynb`.
- **`optimization-implementer` (Exclusive Owner of Model Catalog SSOT, PLE/Hybrid-KV Memory Solver, Isolated Qwen4 Colab Provisioning & Static Notebook Parity):** Exclusively owns `platodoom/catalog.py` (registering `qwen4-35b-official`, `qwen4-cyberfrost-35b`, and `qwen4-obliteratus-35b` with exact official-author HF repositories, precision variants `FP8`/`BF16`/`NVFP4`, strict 80 GB+ Colab GPU eligibility [`G4`/`H100`/`A100-80GB` for `FP8`; `G4` only for `BF16`, `NVFP4`, and `qwen4-obliteratus-35b`] with zero changes to existing default models or stack presets, `qwen4_moe` family classification, `<= 50 ms` safetensors header-only scan excluding CPU-offloaded `*ple_embedding.ngram_embedding*` tensors from GPU VRAM while tracking host-RAM PLE offload separately, 40-layer hybrid DeltaNet [30 layers] + QSA [10 layers] KV memory solver across `nvfp4`/`fp8`/`bfloat16`, host-RAM PLE fail-fast validation, `qwen4` reasoning/tool-call parser resolution, `supports_vision` metadata across all 8 multimodal LLMs, MTP weight presence metadata, and `*.gguf`/`gguf/*.gguf` download ignore patterns preserving all Qwen4 tokenizer/processor `.py` files and `tokenizer-compat/`), `platodoom/cache_model.py` (only if fallback alias metadata needs Qwen4 entries), `scripts/provision_colab_serving.py` (preserving `/opt/vllm-venv` `vllm==0.33.0` 100% untouched for all non-Qwen4 models with `0 s` overhead, provisioning isolated `/opt/vllm-qwen4-venv` on demand with pinned Qwen4-capable vLLM pre-release wheel + `transformers>=5.27.0` + `tiktoken` + `ninja`/`pillow`/`hf_transfer`/`fastsafetensors`, per-model engine binary routing and clean `os.killpg` cross-generation hot-swapping across Qwen3/3.5/3.8 ↔ Qwen4, Cell 3 `*.gguf`/`gguf/*.gguf` exclusion saving `94.6 GB` on `OBLITERATUS`, host-RAM & GPU-VRAM validation, Qwen4 `vllm serve` synthesis with `--trust-remote-code`, `--reasoning-parser qwen4`, `--tool-call-parser qwen4`, `--disable-flashinfer-autotune`, `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100`/`G4` falling back to `--kv-cache-dtype auto` on `A100-80GB`, `1M`/`auto` target context, `--language-model-only` toggle + `preprocessor_config.json`/headroom fail-fast, checkpoint-aware MTP detection omitting `--speculative-config` when `0` `mtp.*` tensors exist as on `qwen4-obliteratus-35b`, and warm-GPU vision-mode probe metadata), `notebooks/serve_sandcastle_vllm.ipynb` (exact static Cell 1–6 parity with `scripts/provision_colab_serving.py`), and `tests/test_qwen4_catalog_and_colab_serving.py`. Must NOT edit `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`, or `scripts/omp_qwen_adapter.py`.
- **Shared Cross-Slice Contract Gate (Lock in Stage 2 & Confirm on Stage 3 Blackboard Before Editing):** Both implementers MUST confirm exact shared field names on the Stage 3 Blackboard before writing code—specifically catalog profile keys (`supports_vision`, GPU-resident weight GB vs. host-RAM PLE GB, `qwen4_moe` family identifiers) and the existing Colab vision contract (`--vision`/`--no-vision`, `SANDCASTLE_VLLM_ENABLE_VISION`, `enable_vision`, and probe `vision` boolean).

## Refined Specification
# Refined Specification (Auto-Bridged for Run `20261207T203601-005-c2mz`)

## Seed Specification (`functional_specification_006.md`)
# Functional Specification 006: Qwen4 Colab GPU Model Support & Interactive Pre-Boot Vision Prompt

**Status:** Approved Requirements — Locked After `/grilling` Alignment (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` Colab GPU Serving Stack & Interactive Terminal Launch Flow  
**Scope:** Native support for three official-author Qwen4 35B-A3B MoE models on capable 80 GB+ Google Colab GPUs, isolated Qwen4 serving engine provisioning on Colab, and a universal interactive `Vision? [y/N]` pre-boot terminal prompt across all vision-capable models  
**Evaluation Taxonomy:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Executive Summary, Scope & Zero-Hack Mandate

### 1.1 Desired `{functionality}`
Extend `platodoom-cli` so operators can select, provision, and run three newly released Qwen4 35B-A3B Mixture-of-Experts models on Google Colab GPUs—using each model strictly from its official author repository as published, with zero custom workarounds—while also upgrading the interactive terminal experience so `platodoom-cli` asks whether to enable vision before booting a GPU for any vision-capable model.

Specifically, the updated system MUST deliver four cohesive capabilities:
1. **Three Official-Author Qwen4 Catalog Entries:** Register **`qwen4-35b-official`**, **`qwen4-cyberfrost-35b`**, and **`qwen4-obliteratus-35b`** in `platodoom`'s model catalog, CLI model listings, and Colab GPU provisioning flow—using exclusively official-author Hugging Face repositories and published precision checkpoints, without altering any existing default models or multi-model stack presets.
2. **Strict 80 GB+ Colab GPU Eligibility & Native Serving:** Allow Qwen4 models to run exclusively on the Google Colab GPU tiers that physically and architecturally support them (**`G4` 96 GB**, **`H100` 80 GB**, and **`A100-80GB` 80 GB** for `FP8`; **`G4` 96 GB only** for `BF16` and `NVFP4`), serving them through vLLM's standard upstream Qwen4 configuration with full native **`1M` / `auto`** context window, native Qwen4 reasoning and tool-call parsing, and accurate VRAM accounting for vLLM's CPU-offloaded N-gram embedding table.
3. **Isolated Qwen4 Runtime Environment on Colab (Zero Regression Boundary):** Preserve the existing proven `vLLM 0.33.0` Colab environment completely untouched for all non-Qwen4 models, and install the newer Qwen4-capable vLLM pre-release environment into an isolated location **only** when a Qwen4 model is selected.
4. **Interactive Pre-Boot `Vision? [y/N]` Terminal Prompt:** Replace the flag-only vision workflow in interactive terminal sessions by prompting **`Vision? [y/N]:`** (defaulting to `No` / text-only) right before booting a Colab GPU (or reloading a model via `/model`) whenever the selected model supports vision, while automatically skipping the prompt for text-only models, warm-GPU re-attachment, and non-interactive/scripted runs.

### 1.2 Explicit Zero-Hack & Out-of-Scope Boundaries
- **No Underpowered-GPU Hacks:** Do **not** build workarounds, off-label quantization gymnastics, or custom memory tricks to cram Qwen4 onto `T4` (15 GB), `L4` (23.5 GB), `A100` (40 GB), or Colab TPUs (`v5e-1`, `v6e-1`). Under-provisioned hardware MUST fail fast through `platodoom`'s existing tier/VRAM checks.
- **No New Serving Backends:** Do **not** add `llama.cpp`, GGUF servers, or SGLang backends. All Qwen4 serving runs natively through vLLM.
- **No Third-Party Community Quants or Custom Quantization:** Do **not** point any Qwen4 catalog entry at third-party community-quantized repositories and do **not** introduce custom local/Colab quantization pipelines. `qwen4-obliteratus-35b` uses its official author `BF16` repository exclusively.
- **No Unsolicited Feature Additions or Stack Overengineering:** Do **not** change existing default models or hardware stack presets, do **not** create new Qwen4 multi-model swarm presets, and do **not** add custom sampling UIs or experimental draft-model integrations (e.g., DFlash2).

---

## 2. Qwen4 Model Catalog Additions & Official Repository Matrix

### 2.1 Canonical Model Aliases & Author Repositories
All three models share the `Qwen4MoeForConditionalGeneration` (`model_type: qwen4_moe`) hybrid architecture (40 layers: 30 Gated DeltaNet linear-attention layers + 10 Qwen Sparse Attention layers, 256 routed experts with 8 active / ~3.8B active parameters per token, native `1,048,576`-token context window, 20.5B Per-Layer N-gram Embedding [PLE] table, and multimodal vision encoder).

The catalog MUST register the following exact canonical aliases and official-author Hugging Face repositories:

| Canonical Alias | Precision Variant | Official Hugging Face Repository | Disk Size (Safetensors) | GPU-Resident Weights | Host-RAM Offload (PLE) | Native MTP Weights | Allowed Colab GPUs | Default Tier Precision |
|---|---|---|---:|---:|---:|---|---|---|
| **`qwen4-35b-official`** | `FP8` *(default)* | `Qwen/Qwen4-35B-A3B-FP8` | `60.2 GB` | `~39.7 GiB` | `~20.5 GB` | Present | `G4`, `H100`, `A100-80GB` | Default on `H100`, `A100-80GB`, `G4` |
| **`qwen4-35b-official`** | `BF16` | `Qwen/Qwen4-35B-A3B` | `113.7 GB` | `~72.7 GiB` | `~41.0 GB` | Present | `G4` only | Explicit `BF16` on `G4` |
| **`qwen4-cyberfrost-35b`** | `FP8` *(default)* | `Blackfrost-AI/Cyber-Frost-35B-FP8` | `61.0–61.8 GB` | `~36.0 GiB` | `~20.5 GB` | Present | `G4`, `H100`, `A100-80GB` | Default on `H100`, `A100-80GB`, `G4` |
| **`qwen4-cyberfrost-35b`** | `NVFP4` | `Blackfrost-AI/Cyber-Frost-35B-NVFP4` | `46.9–47.7 GB` | `~27.9 GiB` | `~20.5 GB` | Present | `G4` only *(Blackwell `sm_120`)* | Explicit `NVFP4` on `G4` |
| **`qwen4-cyberfrost-35b`** | `BF16` | `Blackfrost-AI/Cyber-Frost-35B` | `113.7–114.4 GB` | `~67.0 GiB` | `~41.0 GB` | Present | `G4` only | Explicit `BF16` on `G4` |
| **`qwen4-obliteratus-35b`** | `BF16` *(only)* | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` | `111.9 GB` *(excluding bundled GGUFs)* | `~72.0 GiB` | `~41.0 GB` | **Absent (`0` tensors)** | **`G4` only** | Default & only precision on `G4` |

### 2.2 Hardware Eligibility & Menu Placement Rules
- **Preferred & Minimum GPU Tiers:**
  - `qwen4-35b-official` and `qwen4-cyberfrost-35b`: Eligible on `A100-80GB`, `H100`, and `G4`; preferred GPU tier is `H100` (or `G4` when `BF16` or `NVFP4` is requested).
  - `qwen4-obliteratus-35b`: Eligible **strictly** on `G4` (96 GB VRAM, 180 GB host RAM); preferred and minimum GPU tier is `G4`.
- **Clean Rejection of Incompatible Hardware:** Selecting any Qwen4 model on `T4`, `L4`, `A100` (40 GB), `v5e-1`, or `v6e-1`—or requesting `BF16` / `NVFP4` on `H100` or `A100-80GB`, or requesting `qwen4-obliteratus-35b` on any GPU below `G4`—MUST be rejected upfront before GPU launch or hot-swap with a clear, actionable diagnostic naming the required GPU tier(s) and precision options.
- **Catalog Listings & Zero Default Disruption:**
  - All three aliases MUST appear in `platodoom models`, the interactive model picker (`/model`), and the `G4` solo option list (`qwen4-35b-official` and `qwen4-cyberfrost-35b` MUST also appear in `H100` and `A100-80GB` solo option lists).
  - Every existing default model (including `qwen3.8-27b` globally and existing solo/stack defaults on `G4`, `H100`, `A100-80GB`, `A100`, `L4`, `T4`, and TPUs) MUST remain completely unchanged.

---

## 3. Isolated Colab Engine Provisioning & Download Hygiene

### 3.1 Separate Qwen4 Runtime Environment on Colab
Because `platodoom`'s current Colab serving runtime (`vLLM 0.33.0` + `transformers >= 4.49.0`) predates Qwen4 and lacks `Qwen4MoeForConditionalGeneration`, `qwen4` parsers, and `tiktoken`, Colab provisioning MUST maintain strict runtime separation:
- **Existing Proven Environment Preserved:** Non-Qwen4 sessions (all existing Qwen3, Qwen3.5, Qwen3.8, DeepSeek, and diffusion models) MUST continue provisioning and running strictly inside the existing proven `vLLM 0.33.0` environment with zero dependency changes, zero version bumps, and zero extra install time.
- **On-Demand Isolated Qwen4 Environment:** When a Qwen4 model is requested (at initial Colab boot or upon hot-swapping to a Qwen4 model in a warm session), Colab MUST provision a **separate isolated Python virtual environment** dedicated to Qwen4 containing:
  - A pinned upstream Qwen4-capable vLLM pre-release wheel (from the official vLLM nightly wheel index—or stable `vLLM >= 0.35.0` once officially released—supporting `Qwen4MoeForConditionalGeneration`, `qwen4` reasoning/tool parsers, native PLE CPU offload, and native NVFP4 KV cache).
  - `transformers >= 5.27.0` (matching the checkpoint requirement of all three Qwen4 repositories).
  - `tiktoken` (required by Qwen4's official reference tokenizer/processor).
  - Standard serving runtime dependencies required on Colab (`ninja`, `pillow`, `hf_transfer`, `fastsafetensors`).
- **Per-Model Engine Routing:** The Colab serving supervisor MUST launch non-Qwen4 models using the existing `vLLM 0.33.0` binary and launch Qwen4 models using the isolated Qwen4 vLLM binary, without cross-contaminating Python packages between the two environments.

### 3.2 Checkpoint Download Hygiene & Disk Safety
- **Mandatory Non-Safetensors Exclusion:** When downloading Hugging Face checkpoints onto Colab ephemeral disk, all `*.gguf` files (including nested paths such as `gguf/*.gguf`) MUST remain strictly excluded. This is mandatory because `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` bundles `94.6 GB` of GGUF files alongside its `111.9 GB` BF16 safetensors (`206.55 GB` total); pulling the GGUF files would exhaust Colab's ephemeral disk and double download time.
- **Unnecessary Auxiliary Artifact Exclusion:** Auxiliary non-serving artifacts not needed by vLLM (such as bundled training recipes or standalone alternate draft-engine folders, if safe to omit without breaking config/tokenizer files) SHOULD avoid consuming disk unnecessarily while ALWAYS preserving all required checkpoint config, tokenizer/processor `.py` files (`encoding_qwen4.py`, `tokenization_qwen4.py`, `processing_qwen4.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/`), preprocessor configs, and safetensors shards.

---

## 4. Native Qwen4 vLLM Serving Contract & Accurate Memory Accounting

### 4.1 Standard Upstream vLLM Qwen4 Serving Behavior
When launching any of the three Qwen4 models via vLLM on Colab, the serving supervisor MUST follow vLLM's official Qwen4 serving recipe cleanly without hacky overrides:
- **Context Window (`1M` / `auto`):** Target Qwen4's full native **`1,048,576`-token (`1M`)** context window by default, scaling down automatically only when physical free GPU VRAM (e.g., on `A100-80GB` with BF16 KV cache or a tighter memory envelope) requires a lower limit so startup never OOMs.
- **Tokenizer & Remote Code:** Always enable `--trust-remote-code` so Qwen4's official `tiktoken`-backed reference tokenizer/processor loads cleanly.
- **Native Parsers:** Configure vLLM with Qwen4's official reasoning parser (`qwen4`) and automatic tool-calling parser (`qwen4`) so thinking traces and tool calls parse natively through `platodoom`'s OpenAI-compatible SSE client.
- **Hardware-Appropriate KV Cache Precision:**
  - On **`H100` (`sm_90`)** and **`G4` (`sm_120`)**: Use Qwen4's native quantized KV cache (`nvfp4` main KV cache with `fp8` QSA indexer KV cache), reducing full-context KV cache memory by ~3.6× versus BF16 (`~6.0 GiB` per 1M-token sequence).
  - On **`A100-80GB` (`sm_80`)**: Because vLLM's QSA NVFP4 KV cache requires `sm >= 8.9`, automatically fall back to `auto` (`bfloat16`) KV cache rather than crashing at startup.
- **Startup Stability Flag:** Pass `--disable-flashinfer-autotune` per vLLM's official NVIDIA Qwen4 recipe to prevent prolonged autotune stalls during Colab cold boot.
- **Checkpoint-Aware Speculative Decoding (MTP):**
  - Enable Qwen4's built-in MTP speculative decoding (`method: mtp`, `num_speculative_tokens: 3`, index sharing enabled) **only** when the loaded checkpoint actually contains `mtp.*` weights (e.g., `qwen4-35b-official` and `qwen4-cyberfrost-35b`, and only when compatible with the active serving mode).
  - **Mandatory Safety Gate for `qwen4-obliteratus-35b`:** Because `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` declares `mtp_num_hidden_layers: 1` in `config.json` yet ships **`0` `mtp.*` weight tensors**, the supervisor MUST detect the absence of `mtp.*` tensors (or checkpoint metadata declaring MTP unavailable) and **omit** `--speculative-config` so vLLM boots cleanly instead of crashing on missing tensors.
- **Multimodal Vision vs. Text-Only Mode:**
  - When Vision is **OFF** (default): Launch with `--language-model-only` so the vision encoder weights and multimodal activation buffers do not consume VRAM.
  - When Vision is **ON** (chosen via the pre-boot `Vision?` prompt or explicit `--vision` flag): Omit `--language-model-only`, verify `preprocessor_config.json` and sufficient remaining KV headroom exist, and apply image prompt limits cleanly (preserving existing fail-fast rejection rather than silently dropping vision if memory is insufficient).

### 4.2 Accurate VRAM & Host-RAM Accounting (PLE CPU-Offload Awareness)
vLLM natively offloads Qwen4's ~20.5B Per-Layer N-gram Embedding (PLE) table (`*ple_embedding.ngram_embedding*` tensors: `~20.5 GB` in FP8/NVFP4 checkpoints, `~41.0 GB` in BF16 checkpoints) to **host system RAM**, NOT GPU VRAM.
- **Local Checkpoint Footprint Inspection:** `platodoom`'s safetensors header inspector MUST distinguish CPU-offloaded PLE N-gram tensors from GPU-resident tensors so:
  - GPU-resident weight estimates accurately reflect real VRAM usage (`~36–39.7 GiB` for FP8, `~27.9 GiB` for NVFP4, `~67–72.7 GiB` for BF16) instead of falsely inflating GPU usage by `20.5–41.0 GiB` and triggering erroneous OOM rejections or context-length clamping.
  - Host-RAM PLE requirements (`~20.5 GB` or `~41.0 GB`) are tracked and validated against available Colab host system RAM (with runtime OS/process headroom) so insufficient host RAM fails fast with a clear diagnostic.
- **Hybrid KV + Linear-State Footprint Model:** Memory budgeting for `qwen4_moe` MUST reflect Qwen4's real 40-layer hybrid geometry (30 constant-memory Gated DeltaNet layers at `~61.4 MiB/seq` + 10 QSA full-attention layers with `2` KV heads × `256` head dim + 4×-compressed indexer KV) scaled by the active KV cache dtype (`nvfp4`, `fp8`, or `bfloat16`), ensuring the memory solver neither under-allocates context (e.g., artificially clamping 1M down to 32K) nor over-commits VRAM.
- **Client Context & Thinking Compatibility:** `platodoom`'s session/adapter layer MUST recognize the `qwen4_moe` family so:
  - Live `/v1/models` context windows up to `1,048,576` tokens propagate cleanly to the harness without clamping to legacy `16K`/`32K` fallbacks.
  - Thinking/reasoning controls (`enable_thinking` / `reasoning_effort`) and streaming reasoning deltas work cleanly alongside existing Qwen3/3.5/3.8 models.

---

## 5. Interactive Pre-Boot `Vision? [y/N]` Terminal Prompt

### 5.1 Desired User Experience (Universal Across All Vision-Capable Models)
Instead of requiring the operator to remember or type a CLI flag to enable image understanding, `platodoom-cli` MUST interactively ask whether to enable vision right before booting a Colab GPU whenever a vision-capable model is selected.

- **Prompt Wording & Input Handling:**
  - Display a concise, clear terminal prompt: **`Vision? [y/N]: `**
  - Pressing **Enter** (empty input), **`n`**, or **`no`** (case-insensitive) selects **Vision OFF** (text-only mode).
  - Entering **`y`** or **`yes`** (case-insensitive) selects **Vision ON** (multimodal image-input mode).
  - Entering any unrecognized value re-prompts cleanly with a short hint (`Please enter y or n (Enter for No)`) without crashing or starting a GPU prematurely.
- **Vision-Capable Model Coverage:** The prompt applies uniformly to **every vision-capable LLM** in the catalog—both existing multimodal models (`qwen-9b`, `qwen-27b`, `qwen3.8-27b`, `qwen-35b-moe`, `qwen-122b-moe`) and the three new Qwen4 models (`qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`).

### 5.2 Smart Triggering & Auto-Skip Rules
To keep interactive usage fast and prevent hanging automated scripts:
1. **Trigger Before GPU Boot or Model Reload:**
   - Ask **`Vision? [y/N]:`** in an interactive TTY immediately prior to provisioning a new Colab GPU (whether triggered on first turn, at startup auto-provision, or with `--new-gpu`) AND when switching to a vision-capable model via `/model <alias>` if that switch will boot a new GPU or reload the model on the active GPU.
2. **Automatic Skip (Defaulting Silently to `No` / Text-Only):**
   - **Text-Only Models & Diffusion Models:** Never prompt for models without a vision encoder (e.g., `r1-7b`, `r1-14b`, `r1-32b`, `qwen-4b`, `qwen-8b`, `qwen-14b`, `qwen-30b-moe`, `qwen-coder-30b-moe`, `deepseek-v2-lite`, `flux-*`, `z-image-turbo`).
   - **Attaching to an Already-Running Warm GPU:** When `platodoom-cli` attaches to an existing warm Colab endpoint without booting or reloading the model, skip the prompt and inherit the warm endpoint's live vision state (displaying it in session status).
   - **Non-Interactive / Scripted Execution:** Automatically skip the prompt (defaulting to `No`) when stdin is not a TTY, `--non-interactive` is set, `--json` is set, `--dry-run` is set, `--no-colab` is set, or `-p` / `--prompt` one-shot mode is invoked non-interactively.
   - **Explicit CLI Override:** If the operator explicitly passes `--vision` or `--no-vision` on the command line (supported as optional convenience overrides for scripts or power users), honor that explicit choice directly and skip the prompt.
3. **End-to-End Propagation:** The operator's `Vision? [y/N]` choice MUST propagate cleanly from the CLI/REPL into the active session, into Colab GPU provisioning (`SANDCASTLE_VLLM_ENABLE_VISION` / notebook launch configuration), and into `/model` hot-swaps so the launched vLLM server starts in the exact mode chosen.

---

## 6. Operational & Performance Budgets

| Resource / Operation | Mandatory Budget / Envelope | Physical & Architectural Basis |
|---|---|---|
| **GPU VRAM — `FP8` (`qwen4-35b-official`, `qwen4-cyberfrost-35b`)** | Weights `<= 40.5 GiB` + Runtime/CUDAGraph `<= 6.5 GiB` → **`>= 32 GiB` free VRAM on `H100` (`79.2 GiB`) and `>= 48 GiB` free on `G4` (`95.0 GiB`)** | Enables native `1M`-token context (`~6.0 GiB/seq` with NVFP4 KV cache) plus comfortable headroom on `H100` and `G4`. |
| **GPU VRAM — `NVFP4` (`qwen4-cyberfrost-35b` on `G4`)** | Weights `<= 29.0 GiB` + Runtime/CUDAGraph `<= 6.5 GiB` → **`>= 59 GiB` free VRAM on `G4` (`95.0 GiB`)** | Native Blackwell (`sm_120`) W4A4 experts + NVFP4 KV cache. |
| **GPU VRAM — `BF16` (`qwen4-obliteratus-35b` & `BF16` variants on `G4`)** | Weights `<= 73.5 GiB` + Runtime/CUDAGraph `<= 6.0 GiB` → **`>= 15.5 GiB` free VRAM on `G4` (`95.0 GiB`)** | Fits `1M` context (`~6.0 GiB/seq` with NVFP4 KV cache) cleanly on `G4` without OOM; explicitly blocked on 80 GB GPUs. |
| **Colab Host System RAM (PLE Offload + OS)** | `<= 32 GB` total host RAM for `FP8`/`NVFP4` (`20.5 GB` PLE + runtime); `<= 55 GB` total for `BF16` (`41.0 GB` PLE + runtime) | Fits well inside Colab's `167 GB` (`H100`/`A100-80GB`) and `180 GB` (`G4`) host RAM with `> 100 GB` margin. |
| **Colab Ephemeral Disk Footprint** | Isolated Qwen4 venv `<= 12 GB`; `FP8` download `<= 63 GB`; `NVFP4` download `<= 49 GB`; `BF16` download `<= 116 GB` (with `*.gguf` strictly excluded) | Fits safely within Colab Pro+ `~200–235 GB` ephemeral `/content` volume for any single active Qwen4 checkpoint. |
| **Checkpoint Header VRAM Inspection Latency** | `<= 50 ms` local header scan with zero network I/O and zero tensor-body reads | Preserves existing startup latency budget while accurately excluding CPU-offloaded PLE shards. |
| **Isolated Qwen4 Venv Provisioning Overhead** | **`0 s`** overhead for all non-Qwen4 sessions; bounded cold-install envelope (`<= 180 s`) for first Qwen4 boot on a fresh Colab VM | Non-Qwen4 sessions never install or touch the Qwen4 venv; Qwen4 sessions install only once per VM lifetime. |
| **Interactive `Vision? [y/N]` Prompt Overhead** | Immediate (`<= 50 ms` render prior to GPU boot); `0 ms` non-blocking skip in non-TTY / scripted / text-only flows | Zero lag for interactive operators; zero hang risk in CI, cron, or scripted runs. |
| **Existing Model Zero-Regression Invariant** | `0` behavioral changes, `0` package changes in `/opt/vllm-venv`, and `0` default/preset mutations for all 14 existing text models and 3 diffusion models | Protects the operator's currently working Colab serving stack. |

---

## 7. Edge Cases, Validation Rules & Deterministic Failure Modes

Every invalid configuration, hardware mismatch, or runtime anomaly MUST fail fast with explicit, plain-English diagnostic context—never silently falling back to a different model, silently disabling requested vision, or leaving zombie vLLM processes behind:

1. **Underpowered GPU Selection (`T4`, `L4`, `A100` 40 GB, TPUs):** Selecting any of the three Qwen4 models with an incompatible GPU tier MUST fail before Colab provisioning begins, clearly stating the GPU's memory/architecture limitation and listing valid tiers (`G4` / `H100` / `A100-80GB` for `qwen4-35b-official` and `qwen4-cyberfrost-35b`; `G4` only for `qwen4-obliteratus-35b`).
2. **Precision/GPU Mismatch (`BF16` or `NVFP4` on `H100` / `A100-80GB`):** Explicitly requesting `qwen4-35b-official@BF16`, `qwen4-cyberfrost-35b@BF16`, `qwen4-cyberfrost-35b@NVFP4`, or `qwen4-obliteratus-35b` on an 80 GB GPU (`H100` or `A100-80GB`) MUST fail fast stating that `G4` (96 GB Blackwell) is required, rather than silently downgrading precision or attempting an OOM boot.
3. **`OBLITERATUS` Missing MTP Weights & Bundled GGUFs:**
   - Downloading `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` MUST skip `gguf/*.gguf` (`94.6 GB`) so disk usage stays at `~112 GB`.
   - Launching `qwen4-obliteratus-35b` MUST detect the absence of `mtp.*` tensors and omit MTP speculative decoding cleanly rather than crashing vLLM on missing MTP weights.
4. **Vision Requested on Tight VRAM Headroom:** If the operator answers `y` to `Vision? [y/N]` (for example on `qwen4-obliteratus-35b` BF16 or an existing tight-VRAM model) and remaining post-weight KV headroom falls below the multimodal safety floor (or `preprocessor_config.json` is absent), provisioning MUST fail fast with a clear explanation rather than silently booting in text-only mode.
5. **Cancellation (`Ctrl+C` / `EOF`) During `Vision? [y/N]` Prompt:** Pressing `Ctrl+C` or sending `EOF` at the `Vision? [y/N]` prompt MUST exit cleanly with no Colab browser window launched, no orphan leases acquired, and no half-initialized session state written.
6. **Hot-Swapping Across Engine Generations (Qwen3/3.5/3.8 ↔ Qwen4) on One Colab VM:** Switching from an already-running non-Qwen4 model to a Qwen4 model (or vice versa) on an eligible 80 GB+ warm VM MUST cleanly terminate the previous `vllm serve` process group, verify GPU VRAM release, provision the target venv on demand if not yet present on that VM, and start the new model with its matching vLLM binary—never attempting to load Qwen4 with `vLLM 0.33.0`.
7. **Warm GPU Vision-Mode Visibility:** When attaching to an existing warm GPU (skipping the `Vision?` prompt), session status MUST reflect whether the attached warm GPU is running with vision enabled or text-only; if the operator explicitly requests `--vision` while the warm GPU is text-only, `platodoom` MUST fail fast or reload explicitly rather than silently sending image payloads to a `--language-model-only` server.
8. **Upstream Pre-Release Wheel / Dependency Failure:** If the pinned Qwen4 vLLM wheel URL or `transformers` / `tiktoken` installation fails during Colab Cell 1 (network outage, removed nightly artifact, or ABI mismatch), Cell 1 MUST fail immediately with the exact failing command and stderr tail—never silently falling back to `vLLM 0.33.0` (which would inevitably crash later on `qwen4_moe`).
9. **Insufficient Host System RAM for PLE Offload:** If a Colab VM allocates unexpectedly low host RAM below the checkpoint's PLE offload footprint plus runtime headroom (`< 28 GB` for FP8/NVFP4 or `< 48 GB` for BF16), startup MUST fail fast with a clear host-RAM diagnostic before vLLM triggers a Linux OOM-killer crash during weight loading.

---

## 8. Verification & `{correct required outputs}` Acceptance Matrix

Implementation is `{sufficient}` ONLY when ALL criteria below pass end-to-end against both automated contract checks and real runtime execution on Google Colab (zero mocked Colab inference, zero skipped live checks):

1. **Catalog, Naming & Tier-Gating `{correctness}`:**
   - `platodoom models` (both human-readable table and `--json`) lists `qwen4-35b-official`, `qwen4-cyberfrost-35b`, and `qwen4-obliteratus-35b` with exact official-author repository IDs, accurate GPU-resident weight and host-RAM PLE figures, and unchanged existing defaults/presets.
   - Dry-run / preflight checks confirm:
     - `qwen4-35b-official` and `qwen4-cyberfrost-35b` pass on `G4`, `H100`, and `A100-80GB` (`FP8` default), allow `BF16` (and `NVFP4` for `qwen4-cyberfrost-35b`) strictly on `G4`, and fail cleanly on `T4`, `L4`, `A100` (40 GB), and TPUs.
     - `qwen4-obliteratus-35b` passes strictly on `G4` (`BF16`) and fails cleanly on `H100`, `A100-80GB`, `A100` (40 GB), `L4`, `T4`, and TPUs.
2. **PLE Offload Memory Accounting & Download Hygiene `{correct required outputs}`:**
   - Local safetensors footprint inspection on Qwen4 shard headers reports GPU-resident weights excluding `*ple_embedding.ngram_embedding*` (`~36–40 GiB` for FP8, `~28 GiB` for NVFP4, `~67–73 GiB` for BF16) and reports offloaded PLE host-RAM size separately within `<= 50 ms`.
   - Download filter verification confirms `gguf/*.gguf` files in `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` are excluded while all safetensors, `config.json`, `tiktoken.model`, and Qwen4 remote-code tokenizer/processor `.py` files are preserved.
3. **Engine Isolation & Zero-Regression `{correctness}`:**
   - Generated Colab Cell 1 notebook source for any non-Qwen4 model (e.g., `qwen3.8-27b`, `qwen-35b-moe`) remains pinned to `/opt/vllm-venv` (`vllm==0.33.0`) with zero Qwen4 nightly install steps.
   - Generated Colab Cell 1 notebook source for any Qwen4 model provisions `/opt/vllm-qwen4-venv` (pinned Qwen4-capable vLLM wheel + `transformers >= 5.27.0` + `tiktoken`) and launches `vllm serve` from that isolated binary.
   - Existing unit/integration test suites for non-Qwen4 models pass with zero regressions.
4. **Qwen4 vLLM Command Synthesis `{correct required outputs}`:**
   - Synthesized `vllm serve` launch arguments include `--trust-remote-code`, `--reasoning-parser qwen4`, `--tool-call-parser qwen4`, `--disable-flashinfer-autotune`, `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100`/`G4` (falling back to `--kv-cache-dtype auto` on `A100-80GB`), full `1M` / `auto` target context, `--language-model-only` when vision is off (omitted when vision is on), and `--speculative-config` MTP **present** for `qwen4-35b-official` / `qwen4-cyberfrost-35b` and **absent** for `qwen4-obliteratus-35b`.
5. **Interactive `Vision? [y/N]` Pre-Boot Prompt `{functionality}`:**
   - Interactive TTY launch of a vision-capable model (tested on both an existing model such as `qwen3.8-27b` and a new Qwen4 model) prompts `Vision? [y/N]:` prior to GPU provisioning; answering `Enter` or `n` boots text-only, answering `y` boots with vision enabled, invalid input re-prompts cleanly, and `Ctrl+C` exits without provisioning.
   - Non-vision models (`r1-14b`, `qwen-8b`), warm-GPU re-attachments, explicit `--vision` / `--no-vision` overrides, and non-TTY / `-p` / `--non-interactive` invocations skip the prompt automatically without blocking.
6. **Live Runtime Reality Verification on Google Colab (`{functionality}`, `{errors}` = zero):**
   - Live Colab boot of **`qwen4-35b-official`** (`FP8` on `H100` or `G4`) completes health check, reports full context via `/v1/models`, and completes a real `platodoom-cli` prompt verifying clean streaming text, separated reasoning traces, and tool calling with zero `{errors}`.
   - Live Colab boot of **`qwen4-cyberfrost-35b`** (`FP8` or `NVFP4` on `G4`) and **`qwen4-obliteratus-35b`** (`BF16` on `G4`, verifying `*.gguf` skipped and MTP omitted cleanly) pass `/health` and produce coherent end-to-end responses in `platodoom-cli`.
   - Live verification with `Vision? [y/N]` answered **`y`** boots without `--language-model-only` and successfully processes an image input; answered **`n`** boots text-only with lower VRAM usage.
   - Live sanity check of an existing non-Qwen4 model (e.g., `qwen3.8-27b`) confirms zero regression on `/opt/vllm-venv` (`vllm==0.33.0`).


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 006

**Run ID:** `20261207T203601-005-c2mz`  
**Target Spec:** `functional_specification_006.md` (Qwen4 Colab GPU Model Support & Interactive Pre-Boot `Vision? [y/N]` Prompt)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a Python + Node/ESM CLI wrapper (`bin/platodoom.mjs` -> `src/index.mjs` -> `platodoom/cli.py`) that orchestrates local/Colab LLM & diffusion serving, session state, and agentic tool execution.

### Active Entry Points for Spec 006
- **CLI Entry Point:** `platodoom/cli.py` (`main`, `_cmd_models`, `_build_arg_parser`)
  - Parses `--model`, `--gpu`, `--stack`, `--vision`/`--no-vision` (missing on `platodoom` CLI today; currently only on `scripts/provision_colab_serving.py`), `--non-interactive`, `--json`, `--dry-run`, `--no-colab`, `--new-gpu`, `--prompt`/`-p`.
  - Resolves config via `platodoom/config.py`, instantiates `PlatoSession` (`platodoom/session.py`), optionally attaches to a warm endpoint (`try_attach_warm_endpoint`), and either executes a one-shot prompt (`session.run_turn`) or launches `run_interactive_repl(session)` (`platodoom/repl.py`).
- **Interactive Terminal REPL:** `platodoom/repl.py` (`run_interactive_repl`, `render_startup_model_table`, `PRIMARY_MENU_MODELS`)
  - Handles interactive user turns (triggering `session.ensure_endpoint(...)` on first turn or on startup when `auto_provision_on_start=True`) and slash commands including `/model [<alias>]`.
- **Session & Endpoint Lifecycle:** `platodoom/session.py` (`PlatoSession`)
  - Manages `active_model`, `gpu_tier`, `endpoint_url`, `bearer_token`, `ensure_endpoint`, `switch_model`, `handle_slash_command`, and `run_turn`.
- **Colab Provisioning & Notebook Synthesis:** `scripts/provision_colab_serving.py`
  - Synthesizes an in-memory Colab `.ipynb` from `notebooks/serve_sandcastle_vllm.ipynb` via `synthesize_colab_notebook_json(...)`, building:
    - Cell 1 (`_build_cell1_setup_code`): provisions `/opt/vllm-venv` (`vllm==0.33.0`) on CUDA or `TPU_SAFE_SERVING_PACKAGES` on TPU.
    - Cell 3 (`_build_cell3_dual_source_code`): downloads checkpoints via `huggingface_hub.snapshot_download` with `ignore_patterns`.
    - Cell 4 (`_build_cell4_unified_server_code`): embeds `curation/colab_server.py` (`get_cell4_supervisor_source`) as the port-8000 supervisor.
    - Cell 5/6: tunnel publication and readiness verification (`/v1/models`, `/v1/chat/completions`).
- **Colab Supervisor & vLLM Launcher:** `curation/colab_server.py`
  - Runs on Colab port `8000` (`ThreadingHTTPServer`), manages child `vllm serve` processes on `127.0.0.1:8001+`, inspects checkpoints, computes physical VRAM budgets (`compute_physical_vllm_memory_budget`), synthesizes `vllm serve` CLI flags (`build_vllm_serve_args`), and handles in-place hot-swaps (`switch_model`).
- **OpenAI/OMP Client Adapter:** `scripts/omp_qwen_adapter.py`
  - Resolves live `/v1/models` context windows (`max_model_len`, `context_length`, `contextWindow`), `vision` capability, and `resolve_omp_model_compat` / `resolve_model_context_profile` for `omp`.

---

## 2. End-to-End Dataflow & Storage

### Model Selection -> GPU Boot / Hot-Swap -> vLLM Serving Flow
1. **Catalog & Compatibility Resolution (`platodoom/catalog.py`):**
   - `get_model_catalog()` / `resolve_model_profile()` resolves alias -> `BUILTIN_MODEL_CATALOG[alias]` (with `precision_variants`, `default_precision_by_gpu`, `supported_hardware_tiers`, `model_type`, `architecture`, `max_model_len`, `max_model_len_a100`).
   - `route_gpu_for_model_alias()` and `verify_vram_compatibility()` / `validate_model_gpu_compatibility()` / `select_optimal_gpu_tier()` determine target GPU tier, precision, and repo ID.
2. **CLI / REPL Pre-Boot & Session Setup (`platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`):**
   - `PlatoSession` stores `active_model`, `gpu_tier`, `endpoint_url`, `max_model_len` (persisted under `~/.platodoom/sessions/`).
   - Currently, `PlatoSession` has **no** `enable_vision` attribute and **no** interactive `Vision? [y/N]:` prompt prior to `ensure_endpoint()` or `/model` reloads.
   - `cli.py` passes `no_colab`, `new_gpu`, `endpoint_url`, `gpu_tier`, `stack_preset` to `PlatoSession`, which forwards them to `ensure_colab_serving_endpoint(...)` in `scripts/provision_colab_serving.py`.
3. **Colab Provisioning (`scripts/provision_colab_serving.py`):**
   - `ensure_colab_serving_endpoint(..., enable_vision=...)` already accepts `enable_vision: Optional[bool]` and sets `SANDCASTLE_VLLM_ENABLE_VISION='1'|'0'` in Cell 1 & `env_bootstrap` when provided.
   - Cell 1 currently hardcodes `PLATODOOM_VLLM_BIN='/opt/vllm-venv/bin/vllm'` and installs `vllm==0.33.0` + `transformers>=4.49.0` for all CUDA models.
   - Cell 3 downloads the HF repo into `/content/models/<slug>` using `ignore_patterns=['*.gguf', '*.bin', 'original/*']` (when not GGUF).
4. **Colab Supervisor & `vllm serve` (`curation/colab_server.py`):**
   - `build_vllm_serve_args(...)` inspects `ckpt_path/config.json`, calls `inspect_local_checkpoint_footprint_gib(...)` on safetensors headers, calls `estimate_model_kv_and_state_footprint(...)` and `compute_physical_vllm_memory_budget(...)`, resolves `vllm_bin`, sets `--kv-cache-dtype`, `--language-model-only` vs `--limit-mm-per-prompt`, `--reasoning-parser`, `--tool-call-parser`, `--speculative-config`, and spawns `vllm serve`.
   - `switch_model(...)` on the supervisor evicts the running `vllm serve` process group (`_evict_loaded_model()`), verifies VRAM compatibility, stages the new checkpoint, and calls `_vllm_spawner` (`_default_spawn_vllm_process_slot`).
5. **Client Context & Streaming (`scripts/omp_qwen_adapter.py`, `platodoom/session.py`):**
   - Queries `/v1/models` to read live `max_model_len` and `vision` metadata, applies `resolve_omp_model_compat` and `resolve_model_context_profile`, and streams SSE `reasoning_delta` / `token_delta` / `tool_call` events.

---

## 3. Existing Modules & Functions to Reuse

| Module | Function / Symbol | Signature / Role | Reuse / Extension Strategy |
|---|---|---|---|
| `platodoom/catalog.py` | `BUILTIN_MODEL_CATALOG`, `PRIORITY_TEXT_MODELS`, `PRIMARY_MENU_MODELS`, `HARDWARE_STACK_PRESETS` | Authoritative model & tier preset registries | Add `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`; add to `PRIORITY_TEXT_MODELS` and `G4`/`H100`/`A100-80GB` `solo_options`; keep all existing defaults/presets untouched. |
| `platodoom/catalog.py` | `PRECISION_TIERS`, `normalize_precision_code`, `resolve_model_precision_variant` | Precision normalization & variant lookup | Add `NVFP4` precision support (for `qwen4-cyberfrost-35b` on `G4`) without breaking existing `_build_precision_variants` callers. |
| `platodoom/catalog.py` | `verify_vram_compatibility`, `validate_model_gpu_compatibility`, `select_optimal_gpu_tier` | Hardware & VRAM gating | Extend to enforce per-model/per-precision `supported_hardware_tiers` & CUDA-only/SM-arch gating (block `T4`, `L4`, `A100` 40GB, TPUs, and `BF16`/`NVFP4` on `H100`/`A100-80GB`). |
| `platodoom/catalog.py` | `_read_safetensors_header_tensor_bytes`, `inspect_local_checkpoint_footprint_gib` | Fast `<= 50 ms` local safetensors header inspector | Extend to detect `*ple_embedding.ngram_embedding*` tensors, exclude them from GPU-resident weights, and report `offloaded_ple_host_ram_gib` separately. |
| `platodoom/catalog.py` | `estimate_model_kv_and_state_footprint` | Hybrid GDN + attention KV footprint estimator | Extend for `qwen4_moe` (30 Gated DeltaNet + 10 QSA sparse attention layers, `nvfp4`/`fp8`/`bfloat16` KV cache + 4x-compressed indexer KV). |
| `platodoom/catalog.py` | `resolve_vllm_model_parser_spec`, `resolve_omp_model_compat`, `resolve_model_context_profile` | Parser & client compat resolution | Add `qwen4_moe` / Qwen4 branch (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`, `supports_enable_thinking=True`, `language_model_only=True`). |
| `platodoom/catalog.py` | `resolve_download_ignore_patterns`, `resolve_required_runtime_packages` | Download filter & Cell 1 package closure | Ensure `*.gguf` and `gguf/*` are strictly excluded for non-GGUF/Qwen4 repos; route Qwen4 away from `vllm==0.33.0`. |
| `scripts/provision_colab_serving.py` | `_build_cell1_setup_code`, `_build_cell3_dual_source_code`, `ensure_colab_serving_endpoint`, `switch_colab_model` | Colab notebook synthesis & remote provisioning | Isolate Qwen4 into `/opt/vllm-qwen4-venv` in Cell 1 while keeping `/opt/vllm-venv` (`vllm==0.33.0`) untouched for non-Qwen4; propagate `enable_vision`. |
| `curation/colab_server.py` | `_SUPERVISOR_MODEL_SPECS`, fallback helpers (L900–1305), `compute_physical_vllm_memory_budget`, `build_vllm_serve_args`, `switch_model` | Standalone Colab Cell 4 supervisor | Mirror Qwen4 catalog/PLE/KV/parser logic; synthesize `--trust-remote-code`, `--disable-flashinfer-autotune`, `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` (`H100`/`G4`) or `auto` (`A100-80GB`), checkpoint-aware MTP (`mtp.*` tensor check), and on-demand `/opt/vllm-qwen4-venv` provisioning during hot-swap. |
| `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` | `main`, `run_interactive_repl`, `PlatoSession.ensure_endpoint`, `PlatoSession.switch_model`, `PlatoSession.handle_slash_command` | CLI, REPL, and session orchestration | Add `--vision` / `--no-vision` CLI flags, `enable_vision` on `PlatoSession`, and interactive `Vision? [y/N]:` prompt + smart auto-skip rules before GPU boot or `/model` reload. |

---

## 4. Required Code Edits, Additions & Callers

### A. Qwen4 Catalog, Precision, Tier Gating & Memory Accounting
1. **`platodoom/catalog.py`:**
   - Add `"NVFP4"` to `PRECISION_TIERS` and `_PRECISION_CODE_ALIASES`.
   - Register `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b` in `BUILTIN_MODEL_CATALOG`, `PRIORITY_TEXT_MODELS`, repo alias map, and `HARDWARE_STACK_PRESETS` (`G4` `solo_options` for all 3; `H100` & `A100-80GB` `solo_options` for `qwen4-35b-official` and `qwen4-cyberfrost-35b`).
   - Update `verify_vram_compatibility` / `validate_model_gpu_compatibility` to reject incompatible tiers (`T4`, `L4`, `A100` 40GB, `v5e-1`, `v6e-1`) and tier-invalid precisions (`BF16` / `NVFP4` on `H100` / `A100-80GB`, any non-`G4` for `qwen4-obliteratus-35b`) with clear diagnostics.
   - Update `_read_safetensors_header_tensor_bytes` & `inspect_local_checkpoint_footprint_gib` to separate `*ple_embedding.ngram_embedding*` host-RAM offload from GPU-resident weights (`<= 50 ms`, zero network I/O).
   - Update `estimate_model_kv_and_state_footprint` for `qwen4_moe` (30 GDN + 10 QSA, `nvfp4` KV + indexer KV).
   - Update `resolve_vllm_model_parser_spec` for `qwen4_moe` (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`).
   - Update `resolve_download_ignore_patterns` (strictly exclude `*.gguf`, `gguf/*`, and safe non-serving aux folders while preserving `*.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/`, configs, safetensors) and `resolve_required_runtime_packages`.
   - **Callers:** `platodoom/cli.py` (`_cmd_models`), `platodoom/session.py` (`DEFAULT_MODEL_CATALOG` / `classify_model_family` if mirrored), `scripts/omp_qwen_adapter.py` (`resolve_omp_model_compat`, `resolve_model_context_profile`), `curation/colab_server.py`.

2. **`platodoom/session.py` (mirror/classifier):**
   - Update `classify_model_family` (L359+) so `qwen4_moe` / `Qwen4MoeForConditionalGeneration` is classified cleanly without falling back to `16K`/`32K` or `qwen3_5`.

### B. Isolated Colab Environment & Native Qwen4 vLLM Serving
3. **`scripts/provision_colab_serving.py`:**
   - Update `_build_cell1_setup_code` (L2141+): keep `/opt/vllm-venv` (`vllm==0.33.0`, `transformers>=4.49.0`) **100% untouched** for non-Qwen4 models; when a Qwen4 model is selected, provision `/opt/vllm-qwen4-venv` (pinned Qwen4-capable vLLM wheel + `transformers>=5.27.0` + `tiktoken` + `ninja`, `pillow`, `hf_transfer`, `fastsafetensors`) and set `PLATODOOM_VLLM_BIN=/opt/vllm-qwen4-venv/bin/vllm`. Fail fast on Cell 1 install error with zero fallback to `0.33.0`.
   - Update `_build_cell3_dual_source_code` (L2076+): ensure `gguf/*.gguf` and `*.gguf` are always excluded for Qwen4 checkpoints.

4. **`curation/colab_server.py`:**
   - Sync `_SUPERVISOR_MODEL_SPECS` and fallback helpers (L900–1305) with `platodoom/catalog.py` (Qwen4 entries, PLE header inspection, `qwen4_moe` KV/GDN/QSA footprint, `qwen4` parsers, `gguf` ignore patterns).
   - Update `build_vllm_serve_args` (L3581+):
     - Select `/opt/vllm-qwen4-venv/bin/vllm` for Qwen4 vs `/opt/vllm-venv/bin/vllm` for non-Qwen4.
     - Recognize `nvfp4` as pre-quantized; handle `qwen4_moe` hybrid VLM (`--language-model-only` when vision off, `--limit-mm-per-prompt` + `preprocessor_config.json` + KV headroom check when vision on).
     - Set `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100`/`G4`, falling back to `--kv-cache-dtype auto` on `A100-80GB`.
     - Add `--trust-remote-code` and `--disable-flashinfer-autotune` for Qwen4.
     - Checkpoint-aware MTP: inspect local safetensors/index for `mtp.*` tensors; pass `--speculative-config '{"method":"mtp","num_speculative_tokens":3,...}'` ONLY when `mtp.*` tensors exist (omitting it cleanly for `qwen4-obliteratus-35b`).
     - Validate Colab host system RAM against PLE offload + OS headroom (`>= 28 GB` FP8/NVFP4, `>= 48 GB` BF16) and fail fast if insufficient.
   - Update `switch_model` / `_default_spawn_vllm_process_slot` so hot-swapping non-Qwen4 <-> Qwen4 on a warm 80 GB+ VM terminates the old `vllm serve` process group, provisions `/opt/vllm-qwen4-venv` on demand if missing, and launches the matching binary.

### C. Interactive Pre-Boot `Vision? [y/N]:` Terminal Prompt
5. **`platodoom/cli.py`:**
   - Add `--vision` / `--no-vision` flags to `_build_arg_parser()` (`default=None`).
   - Pass `enable_vision=args.enable_vision` into `PlatoSession`.
   - When `enable_vision is None`, interactive TTY, not `--non-interactive`/`--json`/`--dry-run`/`--no-colab`/`-p`, and not attaching to an already-warm GPU, prompt `Vision? [y/N]:` before GPU boot (only if selected model is vision-capable). Handle `Enter`/`n`/`no`, `y`/`yes`, invalid input re-prompt, and `Ctrl+C`/`EOF` clean exit with zero GPU launch or lease acquisition.

6. **`platodoom/repl.py` & `platodoom/session.py`:**
   - Add `PRIMARY_MENU_MODELS` sync (or import from `platodoom.catalog`) and `/model` interactive vision prompt in `repl.py` / `session.py` when switching to a vision-capable model will boot a new GPU or reload the active GPU.
   - Store `enable_vision: Optional[bool]` on `PlatoSession`, propagate it into `ensure_endpoint()` -> `ensure_colab_serving_endpoint(..., enable_vision=...)` and `switch_model(..., enable_vision=...)`, and display live warm-GPU vision state in session status (failing fast or explicitly reloading if `--vision` is requested on a text-only warm GPU).

### D. Verification & Tests
7. **`tests/`:**
   - Add targeted unit/contract tests covering Qwen4 catalog/tier gating, `NVFP4` normalization, PLE safetensors header inspection (`<= 50 ms`), `gguf/*.gguf` download filtering, Cell 1 venv isolation (`/opt/vllm-venv` vs `/opt/vllm-qwen4-venv`), `build_vllm_serve_args` (including `qwen4-obliteratus-35b` MTP omission and `A100-80GB` KV cache fallback), and interactive `Vision? [y/N]:` prompt + auto-skip rules.



## Planning Artifact: `architecture-and-dag.md`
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


## Planning Artifact: `suggested-optimizations.md`
# Cross-Domain Performance & Efficiency Optimizations — Functional Specification 006

**Run ID:** `20261207T203601-005-c2mz`  
**Author:** `optimization-planner`  
**Scope:** Qwen4 35B-A3B MoE (`qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`), Isolated Colab Runtime (`/opt/vllm-qwen4-venv`), Hybrid QSA+GDN Memory Accounting, and Universal `Vision? [y/N]:` Flow  
**Note:** Pragmatic, bottleneck-driven baseline recommendations grounded in live codebase inspection; not a rigid SSOT.

---

## 1. Bottleneck & Optimization Overview Matrix

| ID | Optimization | Domain | Target Files / Symbols | Primary Bottleneck Addressed | Tradeoff / Guardrail |
|---|---|---|---|---|---|
| **O1** | Single-pass safetensors header + index scan for PLE & `mtp.*` | Algorithmic & Memory | `platodoom/catalog.py` (`inspect_local_checkpoint_footprint_gib`), `curation/colab_server.py` (`build_vllm_serve_args`, L964) | Eliminates redundant `config.json` reads, full-glob shard rescans, and separate `mtp.*` scans (stays `<= 15 ms` vs `50 ms` cap) | Relies on `model.safetensors.index.json` `weight_map` when present; falls back to single shard-header pass |
| **O2** | First-principles `qwen4_moe` QSA + GDN + `nvfp4` KV memory model | Algorithmic & Memory | `platodoom/catalog.py` (`estimate_model_kv_and_state_footprint`), `curation/colab_server.py` (`compute_physical_vllm_memory_budget`) | Prevents 4× `nvfp4` KV overestimate & `qwen3_5` `aligned_block_gib` inflation (`~24.8 GiB` vs true `~6.06 GiB/1M seq`) that would clamp `1M` context on `G4` BF16 | Separate `qwen4_moe` branch keeps `qwen3_5` `mamba_cache_mode='align'` math untouched |
| **O3** | O(1) `/proc/meminfo` `MemAvailable` host-RAM gate for PLE offload | Algorithmic & Memory | `curation/colab_server.py` (`_default_spawn_vllm_process_slot`, `build_vllm_serve_args`) | Prevents Linux OOM-killer crash mid-load on `20.5–41.0 GB` host-RAM PLE tables | Must use `MemAvailable` (includes reclaimable page cache after 60–114 GB download), never `MemFree` |
| **O4** | Precision-aware LRU disk pruning & evict-before-stage fallback | Data Throughput & Storage | `curation/colab_server.py` (`switch_model` L6281–6350, `_prune_model_cache_lru`) | Fixes hardcoded `weights_q4_gb` (`6.0 GB`) disk check and `60 GB + 112 GB` `ENOSPC` collision on `200–235 GB` Colab disk | Evicting active slot before downloading `BF16` trades hot-swap rollback safety for disk feasibility |
| **O5** | Fix cross-venv `fastsafetensors` detection & raise download concurrency | Data Throughput & I/O | `curation/colab_server.py` (`build_vllm_serve_args` L3669, `stage_checkpoint_to_disk` L2918) | System Python `find_spec("fastsafetensors")` falsely returns `None` even when installed in `/opt/vllm*-venv` | Gate `fastsafetensors` on target venv compatibility with Qwen4 PLE offload; use `max_workers=12..16` + `HF_XET_HIGH_PERFORMANCE=1` |
| **O6** | Automatic checkpoint-aware MTP speculative decoding (`k=3`) | Serving Throughput | `curation/colab_server.py` (`build_vllm_serve_args` L3599, L3881) | `enable_speculative` currently defaults `False` and is never passed by spawner, leaving ~1.8–2.5× decode speedup off | Enable only when `mtp.*` tensors exist (`qwen4-35b-official`, `qwen4-cyberfrost-35b`), `agent_count <= 8`, and KV headroom permits |
| **O7** | `nvfp4` pre-quant recognition + tier-native `nvfp4`/`fp8` KV cache | Fidelity & Scaling | `curation/colab_server.py` (`build_vllm_serve_args` L3683, L3725), `platodoom/catalog.py` | Prevents `nvfp4` from falling into `bitsandbytes`/`fp8` re-quant path; yields ~3.6× KV savings on `H100`/`G4` | Automatically falls back to `kv_cache_dtype="auto"` (`bfloat16`) on `A100-80GB` (`sm_80`) |
| **O8** | Unclamped `1M` context & `max_output_tokens` propagation | Fidelity & Scaling | `platodoom/session.py` (`classify_model_family`), `scripts/omp_qwen_adapter.py`, `curation/colab_server.py` | Prevents fallback to `16K`/`32K` client windows on `qwen4_moe` | Honors live `/v1/models` `max_model_len` cleanly |
| **O9** | Conditional single-venv Cell 1 + sentinel stamp + fail-fast import check | Work Elimination | `scripts/provision_colab_serving.py` (`_build_cell1_setup_code` L2141) | Saves `60–120 s` & `~12 GB` disk on Qwen4 initial boot; `0 s` impact on non-Qwen4; catches broken wheels before 114 GB download | Defers `/opt/vllm-venv` install on Qwen4-only boots until a cross-generation `/model` swap requires it |
| **O10** | Unified `gguf/*` & non-serving artifact ignore patterns | Work Elimination | `platodoom/catalog.py` (`resolve_download_ignore_patterns`), `scripts/provision_colab_serving.py` (L2082), `curation/colab_server.py` (L1076) | Eliminates `94.6 GB` redundant GGUF download on `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` | Must strictly preserve `*.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/`, configs, and safetensors |
| **O11** | O(1) in-memory `Vision? [y/N]:` gate & zero-extra-RTT warm attach | Work Elimination | `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` | Guarantees `<= 50 ms` interactive render and `0 ms` skip in non-TTY / text-only / warm-attach flows | Reads `vision` / `input_modalities` directly from existing `/v1/models` probe (`scripts/provision_colab_serving.py:733`) |
| **O12** | `--disable-flashinfer-autotune` & cross-generation hot-swap lifecycle | Serving Topology | `curation/colab_server.py` (`build_vllm_serve_args`, `switch_model`) | Avoids `60–180 s` FlashInfer JIT autotune stalls on `H100`/`G4` cold boot and ensures clean `0.33.0 <-> Qwen4` switching | Terminates old `vllm serve` process group before launching target venv binary |

---

## 2. Algorithmic & Memory Efficiency

### O1. Single-Pass Safetensors Header + Index Inspection (`<= 15 ms`) & Combined PLE/MTP Detection
- **Observed Bottleneck:**
  - In `curation/colab_server.py:3614-3617`, `build_vllm_serve_args` globs `ckpt_path.glob("*.safetensors")` and parses `config.json`, then calls `inspect_local_checkpoint_footprint_gib(ckpt_path, ...)` (`platodoom/catalog.py:5136`, mirrored at `curation/colab_server.py:964`), which re-reads `config.json` (`L5162`), parses `model.safetensors.index.json` (`L5178`), and reads every shard's JSON header (`_read_safetensors_header_tensor_bytes`, `L5104`).
  - Furthermore, the standalone fallback in `curation/colab_server.py:997` skips `model.safetensors.index.json` completely and does an unindexed `cp.glob("*.safetensors")`, and neither implementation yet isolates `*ple_embedding.ngram_embedding*` tensors or detects `mtp.*` tensors. Adding a separate scan for `mtp.*` tensors (mandatory for `qwen4-obliteratus-35b`, which declares `mtp_num_hidden_layers: 1` in `config.json` while shipping `0` `mtp.*` weights) would double I/O over 16–32 shard headers.
- **Optimization:**
  1. **Unified Single-Pass Header Tuple:** Extend `_read_safetensors_header_tensor_bytes` to return `(total_bytes, non_lm_bytes, ple_bytes, has_mtp_tensor)` in one dictionary pass per shard header (`for t_name, meta in hdr_obj.items()`). Normalize `t_low = t_name.lower()` once per tensor key.
  2. **Index `weight_map` Fast-Path for MTP:** When `model.safetensors.index.json` is present, check `has_mtp_weights = any(k.lower().startswith(("mtp.", "model.mtp.")) for k in weight_map)` in O(N_tensors) memory (~1–2 ms) during the exact same `json.loads(index_file)` already performed by `inspect_local_checkpoint_footprint_gib`.
  3. **Pass Pre-Parsed `config.json` & Reuse Footprint Dict:** Allow `inspect_local_checkpoint_footprint_gib(..., parsed_config=meta)` so `build_vllm_serve_args` does not parse `config.json` twice, and read `has_mtp_weights` + `offloaded_ple_host_ram_gib` directly from the returned `local_fp` dict.
- **Expected Impact:** Keeps total local checkpoint inspection at `~5–15 ms` for 32-shard BF16 checkpoints (`> 3×` under the `50 ms` Spec 006 §6 budget) with zero redundant file opens.

### O2. First-Principles `qwen4_moe` Hybrid KV + Linear-State Memory Solver
- **Observed Bottleneck:**
  - `estimate_model_kv_and_state_footprint` (`platodoom/catalog.py:5307`) computes `elem_bytes = 1.0 if (kv_dtype_norm.startswith("fp8") and not is_mla) else 2.0`. Passing `kv_cache_dtype="nvfp4"` falls through to `elem_bytes = 2.0` (`bfloat16`), **overestimating Qwen4 KV cache bytes per token by ~4×** (`~24.5 GiB` per 1M sequence instead of `~6.0 GiB`).
  - Worse, `compute_physical_vllm_memory_budget` (`curation/colab_server.py:3434,3450-3455,3467-3480`) uses `qwen3_5`'s `mamba_cache_mode='align'` uniform block formula (`(n_full + n_linear) * aligned_page_bytes`). Because Qwen4 has 30 GDN layers (`~61.4 MiB/seq` total = `~2.05 MiB/layer`) and 10 QSA layers with `nvfp4` KV + 4×-compressed `fp8` indexer KV (`~640 B/tok/layer`), `unified_aligned_block_bytes` under the naive `qwen3_5` formula becomes `40 * 2.05 MiB ≈ 82 MiB` per `~3,392`-token block. Multiplying `blocks_for_req_len * aligned_block_gib` (`310 * 0.080 GiB = 24.8 GiB`) **over-allocates single-sequence 1M context memory by ~4×**, which would either fail `G4` BF16 (`~15.5–17 GiB` free VRAM) or falsely clamp `max_model_len` down from `1M` to `~512K`!
- **Optimization:**
  1. **Add `nvfp4` KV Element Sizing:** In `estimate_model_kv_and_state_footprint`, recognize `nvfp4` (`0.5` bytes/elem main KV) + `qwen4_moe` QSA indexer KV (`fp8` 4×-compressed: `~0.25` × QSA main KV or explicit head/index term), matching Qwen4's physical `~6.0 GiB` per 1M-token sequence on `H100`/`G4` and `~21–24 GiB` (`bfloat16` `auto`) on `A100-80GB`.
  2. **Separate `qwen4_moe` Block/Sequence Sizing in `compute_physical_vllm_memory_budget`:** For `qwen4_moe`, compute `single_seq_full_gib = kv_gb_per_seq_at_max_len + gdn_gb_per_seq` (`~6.06 GiB` at `1M` in `nvfp4`) rather than inflating all 40 layers by `qwen3_5` aligned Mamba blocks, and cap `profiling_kv_gib` for `qwen4_moe` to realistic startup profiling blocks (`~1.5–2.5 GiB`) so `G4` BF16 (`>= 15.5 GiB` free VRAM) clears `compile_required_headroom_gib` cleanly without unnecessary `--enforce-eager` slowdown.
- **Tradeoff:** Preserves `qwen3_5` alignment math untouched while preventing artificial context clamping and CUDA Graph disabling on Qwen4.

### O3. O(1) `/proc/meminfo` `MemAvailable` Host-RAM Pre-Flight for PLE Offload
- **Observed Bottleneck:** Neither `curation/colab_server.py` nor `platodoom/catalog.py` currently reads `/proc/meminfo` (confirmed via repo-wide search). Because Qwen4 offloads `~20.5 GB` (`FP8`/`NVFP4`) or `~41.0 GB` (`BF16`) of PLE N-gram tensors to host RAM, an undersized VM would suffer a silent Linux OOM-killer crash minutes into weight loading.
- **Optimization:** Add an O(1) `< 1 ms` `/proc/meminfo` parser in `curation/colab_server.py` before spawning `vllm serve` (and in preflight):
  - Validate **`MemTotal`** against the VM floor (`>= 28 GiB` for `FP8`/`NVFP4`; `>= 48 GiB` for `BF16`).
  - Validate **`MemAvailable`** (NOT `MemFree`, because downloading 60–114 GB of safetensors immediately fills clean, reclaimable Linux page cache!) against `offloaded_ple_host_ram_gib + 6.0 GiB` runtime headroom.
  - Fail fast with an actionable diagnostic naming exact `MemTotal` / `MemAvailable` vs required PLE offload GiB.

---

## 3. Data-Intensive Throughput & Concurrency

### O4. Precision-Aware LRU Disk Pruning & Evict-Before-Download Fallback on Hot-Swap
- **Observed Bottleneck:**
  - `curation/colab_server.py:6281` computes required disk space using `weights_q4_gb` (falling back to `6.0 GB` if absent!).
  - `switch_model` (`L6285`, `L6311`, `L6350`) protects the active model directory from LRU pruning and stages the new checkpoint **before** evicting the running model. On a `200–235 GB` Colab `/content` disk (`~12 GB` `/opt/vllm-qwen4-venv` + `~12 GB` `/opt/vllm-venv` + `~60 GB` active `FP8` model + `~112 GB` incoming `qwen4-obliteratus-35b` `BF16` = `~196 GB` + OS), `6.0 GB` triggers zero LRU pruning, causing `ENOSPC` mid-download!
- **Optimization:**
  1. Resolve `req_gb` in `switch_model` from the **target precision's on-disk safetensors footprint** (`~63 GB` FP8, `~49 GB` NVFP4, `~116 GB` BF16) plus `8.0 GB` download/extraction headroom.
  2. Prune stale `.cache/huggingface/download` temp artifacts inside `cache_root` prior to `disk_usage` checks.
  3. **Evict-Before-Download Fallback when Disk Is Tight:** If `_prune_model_cache_lru(..., protected_dirs=active_dirs)` still reports insufficient free space AND evicting the active non-protected checkpoint would satisfy `req_gb`, evict the active `vllm serve` process group (`_evict_loaded_model()`), delete the old inactive checkpoint dir on disk, and then download the new `112–114 GB` checkpoint.
- **Tradeoff:** Preserves "stage-before-evict" zero-downtime safety whenever disk headroom is sufficient, while preventing guaranteed `ENOSPC` crashes on `BF16` hot-swaps inside Colab's `~200–235 GB` volume.

### O5. Fix Cross-Venv `fastsafetensors` Detection & Maximize HF Shard Concurrency
- **Observed Bottleneck:**
  - `build_vllm_serve_args` (`curation/colab_server.py:3669`) runs `importlib.util.find_spec("fastsafetensors")` in the **Colab notebook/system Python**, whereas `fastsafetensors` is installed inside `/opt/vllm-venv` (and `/opt/vllm-qwen4-venv`). Unless `PLATODOOM_ENABLE_FASTSAFETENSORS=1` is explicitly exported, `has_fst` resolves to `False`, forcing slower default shard loading across `60–114 GB` checkpoints.
  - `stage_checkpoint_to_disk` (`curation/colab_server.py:2918`) calls `snapshot_download(...)` without `max_workers` and without setting `HF_XET_HIGH_PERFORMANCE=1`.
- **Optimization:**
  1. Determine `fastsafetensors` availability by probing the **target `vllm_bin` Python** (cached once per `vllm_bin` path) or setting `PLATODOOM_ENABLE_FASTSAFETENSORS=1` in Cell 1; for `qwen4_moe`, verify whether upstream `fastsafetensors` supports PLE CPU-offloaded tensors cleanly (if not, default `--load-format auto` for Qwen4 while keeping `fastsafetensors` for supported models).
  2. In `stage_checkpoint_to_disk` (`curation/colab_server.py:2909-2923`) and Cell 3 (`scripts/provision_colab_serving.py:2089`), ensure `HF_HUB_ENABLE_HF_TRANSFER=1`, `HF_XET_HIGH_PERFORMANCE=1`, and `max_workers=12` (up from `8` / default) to saturate Colab Pro+ network bandwidth across 16–32 shards.

### O6. Automatic Checkpoint-Aware MTP Speculative Decoding (`num_speculative_tokens: 3`)
- **Observed Bottleneck:** `build_vllm_serve_args` (`curation/colab_server.py:3599,3881`) defaults `enable_speculative: bool = False`, and `_default_spawn_vllm_process_slot` (`L4384`) never passes `enable_speculative=True`. Thus Qwen4's native Multi-Token Prediction (`mtp.*`), which delivers ~1.8–2.5× interactive decode speedups on MoE active-3.8B models, would remain dormant.
- **Optimization:**
  - Default Qwen4 speculative decoding **ON** when all four conditions hold: (a) `local_fp["has_mtp_weights"]` is `True` (from O1; automatically `False` for `qwen4-obliteratus-35b` and whenever `mtp.*` is absent), (b) `int(agent_count) <= 8` (speculative verification loses efficiency at high batch concurrency), (c) remaining KV headroom stays above safety floor (`net_kv_pool_gib >= 8.0`), and (d) `enable_vlm` is compatible (or follow vLLM upstream Qwen4 MTP recipe).
  - Emit `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'` (with index sharing per upstream Qwen4 recipe).

---

## 4. Fidelity & Representation Scaling

### O7. Tier-Native `nvfp4` KV Cache + `NVFP4` Pre-Quant Recognition & Vision Encoder Stripping
- **Observed Bottleneck:**
  - `curation/colab_server.py:3683` omits `"nvfp4"` and `"modelopt"` from `is_prequant`. `Blackfrost-AI/Cyber-Frost-35B-NVFP4` would fall into the `else` branch (`L3699`) and risk being launched with `--quantization bitsandbytes` or `--quantization fp8`!
  - `curation/colab_server.py:3725` hardcodes `kv_cache_dtype = "fp8"` for `cc_int >= 89`.
- **Optimization:**
  - Add `"nvfp4"`, `"fp4"`, and `"modelopt"` to `is_prequant` so `Blackfrost-AI/Cyber-Frost-35B-NVFP4` launches natively on `G4` (`sm_120`) with zero extra quantization flags.
  - For `qwen4_moe`: set `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100` (`sm_90`) and `G4` (`sm_120`) (~3.6× KV savings vs BF16, `~6.0 GiB` per 1M sequence), and fall back cleanly to `--kv-cache-dtype auto` (`bfloat16`) on `A100-80GB` (`sm_80`, since QSA NVFP4 KV requires `sm >= 8.9`).
  - Keep Vision **OFF** (`--language-model-only`) by default (`Vision? [y/N]:` defaults to `N`), saving `~1–2 GiB` of ViT weights + multimodal activation buffers until explicitly requested.

### O8. Full `1M` Context & Output Budget Propagation
- Update `platodoom/session.py:classify_model_family` (`L359+`), `platodoom/catalog.py:resolve_vllm_model_parser_spec` (`L5446+`), `scripts/omp_qwen_adapter.py`, and `curation/colab_server.py:_slot_model_capabilities` (`L7549+`) for `qwen4_moe` (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`, `supports_enable_thinking=True`) so live `/v1/models` `1,048,576` context windows flow end-to-end without falling back to `16K`/`32K`.

---

## 5. Work Elimination

### O9. Conditional Single-Venv Cell 1 + Sentinel Stamp + Early Import Gate
- **Observed Bottleneck:** `_build_cell1_setup_code` (`scripts/provision_colab_serving.py:2230-2248`) unconditionally installs `/opt/vllm-venv` (`vllm==0.33.0`) + `vllm download-kernels`. Installing `/opt/vllm-venv` when a user boots Qwen4 wastes `~60–120 s` and `~12 GB` of ephemeral disk!
- **Optimization:**
  1. **Model-Aware Cell 1 Branching:** When `effective_model` is non-Qwen4, run the existing `/opt/vllm-venv` path untouched (`0 s` extra work, `0` Qwen4 downloads). When `effective_model` is Qwen4, **skip `/opt/vllm-venv` completely** and install ONLY `/opt/vllm-qwen4-venv` (pinned Qwen4 vLLM wheel + `transformers>=5.27.0` + `tiktoken` + `ninja`, `pillow`, `hf_transfer`, `fastsafetensors`), deferring `/opt/vllm-venv` to on-demand hot-swap only if the user later runs `/model` to a non-Qwen4 model.
  2. **O(1) Sentinel Stamp (`< 5 ms` Re-Entry):** Write `/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json` (recording pinned wheel spec & package versions) after verifying `/opt/vllm-qwen4-venv/bin/python -c "import vllm, transformers, tiktoken"` succeeds (`< 1 s`). Subsequent hot-swaps or cell re-runs validate the sentinel in `< 5 ms` instead of repeating `uv pip install`.
  3. **Fail-Fast Before Cell 3:** Verifying `vllm` + `tiktoken` + `transformers >= 5.27.0` inside Cell 1 prevents wasting 2–4 minutes downloading 60–114 GB of weights in Cell 3 if a nightly wheel or ABI breaks.

### O10. Unified Download Ignore Patterns (`94.6 GB` GGUF Elimination)
- Synchronize `resolve_download_ignore_patterns` across `platodoom/catalog.py:5843`, `scripts/provision_colab_serving.py:2082`, and `curation/colab_server.py:1076`:
  - Always exclude `["*.gguf", "gguf/*", "*.bin", "original/*", "*.msgpack", "*.h5", "*.pth", "consolidated*"]` for non-GGUF / Qwen4 checkpoints (eliminating `94.6 GB` of bundled GGUFs on `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`, keeping disk at `~112 GB`).
  - Strictly preserve `*.py` (`encoding_qwen4.py`, `tokenization_qwen4.py`, `processing_qwen4.py`), `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/**`, `*.json`, and `*.safetensors`.

### O11. O(1) In-Memory `Vision? [y/N]:` Gate & Zero-Extra-RTT Warm Attach
- Evaluate `is_vision_capable(model_alias)` purely from in-memory `BUILTIN_MODEL_CATALOG` (`< 0.1 ms`, zero disk/network I/O) before prompting `Vision? [y/N]:`.
- Auto-skip immediately (`0 ms` overhead) for text-only/diffusion models, non-TTY / `--non-interactive` / `--json` / `--dry-run` / `--no-colab` / `-p`, explicit `--vision`/`--no-vision`, and warm-GPU re-attachments.
- On warm attach, read `vision` and `input_modalities` directly from the existing `GET /v1/models` probe response (`scripts/provision_colab_serving.py:733`, `curation/colab_server.py:7609`) with **zero extra HTTP roundtrips**.

---

## 6. Serving & Delivery Topologies

### O12. `--disable-flashinfer-autotune` & Clean `0.33.0 <-> Qwen4` Hot-Swap Topology
- **Cold-Boot Stall Elimination:** Always pass `--disable-flashinfer-autotune` in `build_vllm_serve_args` for `qwen4_moe` launches (`H100`, `G4`, `A100-80GB`), avoiding `60–180 s` JIT autotune stalls during Colab cold boot.
- **Cross-Generation Hot-Swap (`curation/colab_server.py:switch_model`):**
  1. Resolve target binary (`/opt/vllm-qwen4-venv/bin/vllm` for `qwen4_moe`, `/opt/vllm-venv/bin/vllm` for non-Qwen4).
  2. Evict old `vllm serve` process group (`_evict_loaded_model()`) and confirm VRAM release before provisioning/spawning the new engine (avoiding dual-process host RAM + VRAM contention).
  3. Provision target venv on demand (checking O9 sentinel first) only if missing on that VM, then launch `vllm serve` from that isolated venv.


## Planning Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 006

**Run ID:** `20261207T203601-005-c2mz`  
**Target Spec:** `functional_specification_006.md` (Qwen4 Colab GPU Model Support & Interactive Pre-Boot `Vision? [y/N]` Prompt)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a Python + Node/ESM CLI wrapper (`bin/platodoom.mjs` -> `src/index.mjs` -> `platodoom/cli.py`) that orchestrates local/Colab LLM & diffusion serving, session state, and agentic tool execution.

### Active Entry Points for Spec 006
- **CLI Entry Point:** `platodoom/cli.py` (`main`, `_cmd_models`, `_build_arg_parser`)
  - Parses `--model`, `--gpu`, `--stack`, `--vision`/`--no-vision` (missing on `platodoom` CLI today; currently only on `scripts/provision_colab_serving.py`), `--non-interactive`, `--json`, `--dry-run`, `--no-colab`, `--new-gpu`, `--prompt`/`-p`.
  - Resolves config via `platodoom/config.py`, instantiates `PlatoSession` (`platodoom/session.py`), optionally attaches to a warm endpoint (`try_attach_warm_endpoint`), and either executes a one-shot prompt (`session.run_turn`) or launches `run_interactive_repl(session)` (`platodoom/repl.py`).
- **Interactive Terminal REPL:** `platodoom/repl.py` (`run_interactive_repl`, `render_startup_model_table`, `PRIMARY_MENU_MODELS`)
  - Handles interactive user turns (triggering `session.ensure_endpoint(...)` on first turn or on startup when `auto_provision_on_start=True`) and slash commands including `/model [<alias>]`.
- **Session & Endpoint Lifecycle:** `platodoom/session.py` (`PlatoSession`)
  - Manages `active_model`, `gpu_tier`, `endpoint_url`, `bearer_token`, `ensure_endpoint`, `switch_model`, `handle_slash_command`, and `run_turn`.
- **Colab Provisioning & Notebook Synthesis:** `scripts/provision_colab_serving.py`
  - Synthesizes an in-memory Colab `.ipynb` from `notebooks/serve_sandcastle_vllm.ipynb` via `synthesize_colab_notebook_json(...)`, building:
    - Cell 1 (`_build_cell1_setup_code`): provisions `/opt/vllm-venv` (`vllm==0.33.0`) on CUDA or `TPU_SAFE_SERVING_PACKAGES` on TPU.
    - Cell 3 (`_build_cell3_dual_source_code`): downloads checkpoints via `huggingface_hub.snapshot_download` with `ignore_patterns`.
    - Cell 4 (`_build_cell4_unified_server_code`): embeds `curation/colab_server.py` (`get_cell4_supervisor_source`) as the port-8000 supervisor.
    - Cell 5/6: tunnel publication and readiness verification (`/v1/models`, `/v1/chat/completions`).
- **Colab Supervisor & vLLM Launcher:** `curation/colab_server.py`
  - Runs on Colab port `8000` (`ThreadingHTTPServer`), manages child `vllm serve` processes on `127.0.0.1:8001+`, inspects checkpoints, computes physical VRAM budgets (`compute_physical_vllm_memory_budget`), synthesizes `vllm serve` CLI flags (`build_vllm_serve_args`), and handles in-place hot-swaps (`switch_model`).
- **OpenAI/OMP Client Adapter:** `scripts/omp_qwen_adapter.py`
  - Resolves live `/v1/models` context windows (`max_model_len`, `context_length`, `contextWindow`), `vision` capability, and `resolve_omp_model_compat` / `resolve_model_context_profile` for `omp`.

---

## 2. End-to-End Dataflow & Storage

### Model Selection -> GPU Boot / Hot-Swap -> vLLM Serving Flow
1. **Catalog & Compatibility Resolution (`platodoom/catalog.py`):**
   - `get_model_catalog()` / `resolve_model_profile()` resolves alias -> `BUILTIN_MODEL_CATALOG[alias]` (with `precision_variants`, `default_precision_by_gpu`, `supported_hardware_tiers`, `model_type`, `architecture`, `max_model_len`, `max_model_len_a100`).
   - `route_gpu_for_model_alias()` and `verify_vram_compatibility()` / `validate_model_gpu_compatibility()` / `select_optimal_gpu_tier()` determine target GPU tier, precision, and repo ID.
2. **CLI / REPL Pre-Boot & Session Setup (`platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`):**
   - `PlatoSession` stores `active_model`, `gpu_tier`, `endpoint_url`, `max_model_len` (persisted under `~/.platodoom/sessions/`).
   - Currently, `PlatoSession` has **no** `enable_vision` attribute and **no** interactive `Vision? [y/N]:` prompt prior to `ensure_endpoint()` or `/model` reloads.
   - `cli.py` passes `no_colab`, `new_gpu`, `endpoint_url`, `gpu_tier`, `stack_preset` to `PlatoSession`, which forwards them to `ensure_colab_serving_endpoint(...)` in `scripts/provision_colab_serving.py`.
3. **Colab Provisioning (`scripts/provision_colab_serving.py`):**
   - `ensure_colab_serving_endpoint(..., enable_vision=...)` already accepts `enable_vision: Optional[bool]` and sets `SANDCASTLE_VLLM_ENABLE_VISION='1'|'0'` in Cell 1 & `env_bootstrap` when provided.
   - Cell 1 currently hardcodes `PLATODOOM_VLLM_BIN='/opt/vllm-venv/bin/vllm'` and installs `vllm==0.33.0` + `transformers>=4.49.0` for all CUDA models.
   - Cell 3 downloads the HF repo into `/content/models/<slug>` using `ignore_patterns=['*.gguf', '*.bin', 'original/*']` (when not GGUF).
4. **Colab Supervisor & `vllm serve` (`curation/colab_server.py`):**
   - `build_vllm_serve_args(...)` inspects `ckpt_path/config.json`, calls `inspect_local_checkpoint_footprint_gib(...)` on safetensors headers, calls `estimate_model_kv_and_state_footprint(...)` and `compute_physical_vllm_memory_budget(...)`, resolves `vllm_bin`, sets `--kv-cache-dtype`, `--language-model-only` vs `--limit-mm-per-prompt`, `--reasoning-parser`, `--tool-call-parser`, `--speculative-config`, and spawns `vllm serve`.
   - `switch_model(...)` on the supervisor evicts the running `vllm serve` process group (`_evict_loaded_model()`), verifies VRAM compatibility, stages the new checkpoint, and calls `_vllm_spawner` (`_default_spawn_vllm_process_slot`).
5. **Client Context & Streaming (`scripts/omp_qwen_adapter.py`, `platodoom/session.py`):**
   - Queries `/v1/models` to read live `max_model_len` and `vision` metadata, applies `resolve_omp_model_compat` and `resolve_model_context_profile`, and streams SSE `reasoning_delta` / `token_delta` / `tool_call` events.

---

## 3. Existing Modules & Functions to Reuse

| Module | Function / Symbol | Signature / Role | Reuse / Extension Strategy |
|---|---|---|---|
| `platodoom/catalog.py` | `BUILTIN_MODEL_CATALOG`, `PRIORITY_TEXT_MODELS`, `PRIMARY_MENU_MODELS`, `HARDWARE_STACK_PRESETS` | Authoritative model & tier preset registries | Add `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`; add to `PRIORITY_TEXT_MODELS` and `G4`/`H100`/`A100-80GB` `solo_options`; keep all existing defaults/presets untouched. |
| `platodoom/catalog.py` | `PRECISION_TIERS`, `normalize_precision_code`, `resolve_model_precision_variant` | Precision normalization & variant lookup | Add `NVFP4` precision support (for `qwen4-cyberfrost-35b` on `G4`) without breaking existing `_build_precision_variants` callers. |
| `platodoom/catalog.py` | `verify_vram_compatibility`, `validate_model_gpu_compatibility`, `select_optimal_gpu_tier` | Hardware & VRAM gating | Extend to enforce per-model/per-precision `supported_hardware_tiers` & CUDA-only/SM-arch gating (block `T4`, `L4`, `A100` 40GB, TPUs, and `BF16`/`NVFP4` on `H100`/`A100-80GB`). |
| `platodoom/catalog.py` | `_read_safetensors_header_tensor_bytes`, `inspect_local_checkpoint_footprint_gib` | Fast `<= 50 ms` local safetensors header inspector | Extend to detect `*ple_embedding.ngram_embedding*` tensors, exclude them from GPU-resident weights, and report `offloaded_ple_host_ram_gib` separately. |
| `platodoom/catalog.py` | `estimate_model_kv_and_state_footprint` | Hybrid GDN + attention KV footprint estimator | Extend for `qwen4_moe` (30 Gated DeltaNet + 10 QSA sparse attention layers, `nvfp4`/`fp8`/`bfloat16` KV cache + 4x-compressed indexer KV). |
| `platodoom/catalog.py` | `resolve_vllm_model_parser_spec`, `resolve_omp_model_compat`, `resolve_model_context_profile` | Parser & client compat resolution | Add `qwen4_moe` / Qwen4 branch (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`, `supports_enable_thinking=True`, `language_model_only=True`). |
| `platodoom/catalog.py` | `resolve_download_ignore_patterns`, `resolve_required_runtime_packages` | Download filter & Cell 1 package closure | Ensure `*.gguf` and `gguf/*` are strictly excluded for non-GGUF/Qwen4 repos; route Qwen4 away from `vllm==0.33.0`. |
| `scripts/provision_colab_serving.py` | `_build_cell1_setup_code`, `_build_cell3_dual_source_code`, `ensure_colab_serving_endpoint`, `switch_colab_model` | Colab notebook synthesis & remote provisioning | Isolate Qwen4 into `/opt/vllm-qwen4-venv` in Cell 1 while keeping `/opt/vllm-venv` (`vllm==0.33.0`) untouched for non-Qwen4; propagate `enable_vision`. |
| `curation/colab_server.py` | `_SUPERVISOR_MODEL_SPECS`, fallback helpers (L900–1305), `compute_physical_vllm_memory_budget`, `build_vllm_serve_args`, `switch_model` | Standalone Colab Cell 4 supervisor | Mirror Qwen4 catalog/PLE/KV/parser logic; synthesize `--trust-remote-code`, `--disable-flashinfer-autotune`, `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` (`H100`/`G4`) or `auto` (`A100-80GB`), checkpoint-aware MTP (`mtp.*` tensor check), and on-demand `/opt/vllm-qwen4-venv` provisioning during hot-swap. |
| `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` | `main`, `run_interactive_repl`, `PlatoSession.ensure_endpoint`, `PlatoSession.switch_model`, `PlatoSession.handle_slash_command` | CLI, REPL, and session orchestration | Add `--vision` / `--no-vision` CLI flags, `enable_vision` on `PlatoSession`, and interactive `Vision? [y/N]:` prompt + smart auto-skip rules before GPU boot or `/model` reload. |

---

## 4. Required Code Edits, Additions & Callers

### A. Qwen4 Catalog, Precision, Tier Gating & Memory Accounting
1. **`platodoom/catalog.py`:**
   - Add `"NVFP4"` to `PRECISION_TIERS` and `_PRECISION_CODE_ALIASES`.
   - Register `qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b` in `BUILTIN_MODEL_CATALOG`, `PRIORITY_TEXT_MODELS`, repo alias map, and `HARDWARE_STACK_PRESETS` (`G4` `solo_options` for all 3; `H100` & `A100-80GB` `solo_options` for `qwen4-35b-official` and `qwen4-cyberfrost-35b`).
   - Update `verify_vram_compatibility` / `validate_model_gpu_compatibility` to reject incompatible tiers (`T4`, `L4`, `A100` 40GB, `v5e-1`, `v6e-1`) and tier-invalid precisions (`BF16` / `NVFP4` on `H100` / `A100-80GB`, any non-`G4` for `qwen4-obliteratus-35b`) with clear diagnostics.
   - Update `_read_safetensors_header_tensor_bytes` & `inspect_local_checkpoint_footprint_gib` to separate `*ple_embedding.ngram_embedding*` host-RAM offload from GPU-resident weights (`<= 50 ms`, zero network I/O).
   - Update `estimate_model_kv_and_state_footprint` for `qwen4_moe` (30 GDN + 10 QSA, `nvfp4` KV + indexer KV).
   - Update `resolve_vllm_model_parser_spec` for `qwen4_moe` (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`).
   - Update `resolve_download_ignore_patterns` (strictly exclude `*.gguf`, `gguf/*`, and safe non-serving aux folders while preserving `*.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/`, configs, safetensors) and `resolve_required_runtime_packages`.
   - **Callers:** `platodoom/cli.py` (`_cmd_models`), `platodoom/session.py` (`DEFAULT_MODEL_CATALOG` / `classify_model_family` if mirrored), `scripts/omp_qwen_adapter.py` (`resolve_omp_model_compat`, `resolve_model_context_profile`), `curation/colab_server.py`.

2. **`platodoom/session.py` (mirror/classifier):**
   - Update `classify_model_family` (L359+) so `qwen4_moe` / `Qwen4MoeForConditionalGeneration` is classified cleanly without falling back to `16K`/`32K` or `qwen3_5`.

### B. Isolated Colab Environment & Native Qwen4 vLLM Serving
3. **`scripts/provision_colab_serving.py`:**
   - Update `_build_cell1_setup_code` (L2141+): keep `/opt/vllm-venv` (`vllm==0.33.0`, `transformers>=4.49.0`) **100% untouched** for non-Qwen4 models; when a Qwen4 model is selected, provision `/opt/vllm-qwen4-venv` (pinned Qwen4-capable vLLM wheel + `transformers>=5.27.0` + `tiktoken` + `ninja`, `pillow`, `hf_transfer`, `fastsafetensors`) and set `PLATODOOM_VLLM_BIN=/opt/vllm-qwen4-venv/bin/vllm`. Fail fast on Cell 1 install error with zero fallback to `0.33.0`.
   - Update `_build_cell3_dual_source_code` (L2076+): ensure `gguf/*.gguf` and `*.gguf` are always excluded for Qwen4 checkpoints.

4. **`curation/colab_server.py`:**
   - Sync `_SUPERVISOR_MODEL_SPECS` and fallback helpers (L900–1305) with `platodoom/catalog.py` (Qwen4 entries, PLE header inspection, `qwen4_moe` KV/GDN/QSA footprint, `qwen4` parsers, `gguf` ignore patterns).
   - Update `build_vllm_serve_args` (L3581+):
     - Select `/opt/vllm-qwen4-venv/bin/vllm` for Qwen4 vs `/opt/vllm-venv/bin/vllm` for non-Qwen4.
     - Recognize `nvfp4` as pre-quantized; handle `qwen4_moe` hybrid VLM (`--language-model-only` when vision off, `--limit-mm-per-prompt` + `preprocessor_config.json` + KV headroom check when vision on).
     - Set `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100`/`G4`, falling back to `--kv-cache-dtype auto` on `A100-80GB`.
     - Add `--trust-remote-code` and `--disable-flashinfer-autotune` for Qwen4.
     - Checkpoint-aware MTP: inspect local safetensors/index for `mtp.*` tensors; pass `--speculative-config '{"method":"mtp","num_speculative_tokens":3,...}'` ONLY when `mtp.*` tensors exist (omitting it cleanly for `qwen4-obliteratus-35b`).
     - Validate Colab host system RAM against PLE offload + OS headroom (`>= 28 GB` FP8/NVFP4, `>= 48 GB` BF16) and fail fast if insufficient.
   - Update `switch_model` / `_default_spawn_vllm_process_slot` so hot-swapping non-Qwen4 <-> Qwen4 on a warm 80 GB+ VM terminates the old `vllm serve` process group, provisions `/opt/vllm-qwen4-venv` on demand if missing, and launches the matching binary.

### C. Interactive Pre-Boot `Vision? [y/N]:` Terminal Prompt
5. **`platodoom/cli.py`:**
   - Add `--vision` / `--no-vision` flags to `_build_arg_parser()` (`default=None`).
   - Pass `enable_vision=args.enable_vision` into `PlatoSession`.
   - When `enable_vision is None`, interactive TTY, not `--non-interactive`/`--json`/`--dry-run`/`--no-colab`/`-p`, and not attaching to an already-warm GPU, prompt `Vision? [y/N]:` before GPU boot (only if selected model is vision-capable). Handle `Enter`/`n`/`no`, `y`/`yes`, invalid input re-prompt, and `Ctrl+C`/`EOF` clean exit with zero GPU launch or lease acquisition.

6. **`platodoom/repl.py` & `platodoom/session.py`:**
   - Add `PRIMARY_MENU_MODELS` sync (or import from `platodoom.catalog`) and `/model` interactive vision prompt in `repl.py` / `session.py` when switching to a vision-capable model will boot a new GPU or reload the active GPU.
   - Store `enable_vision: Optional[bool]` on `PlatoSession`, propagate it into `ensure_endpoint()` -> `ensure_colab_serving_endpoint(..., enable_vision=...)` and `switch_model(..., enable_vision=...)`, and display live warm-GPU vision state in session status (failing fast or explicitly reloading if `--vision` is requested on a text-only warm GPU).

### D. Verification & Tests
7. **`tests/`:**
   - Add targeted unit/contract tests covering Qwen4 catalog/tier gating, `NVFP4` normalization, PLE safetensors header inspection (`<= 50 ms`), `gguf/*.gguf` download filtering, Cell 1 venv isolation (`/opt/vllm-venv` vs `/opt/vllm-qwen4-venv`), `build_vllm_serve_args` (including `qwen4-obliteratus-35b` MTP omission and `A100-80GB` KV cache fallback), and interactive `Vision? [y/N]:` prompt + auto-skip rules.

