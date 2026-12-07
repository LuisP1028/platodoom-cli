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

