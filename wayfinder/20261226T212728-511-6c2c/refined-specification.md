# Refined Specification (Auto-Bridged Stage 1 for FS-040 Part 1 Run `20261226T212728-511-6c2c`)

## Active FS-040 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T212728-511-6c2c/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261226T212728-511-6c2c/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/image_studio.py`, and Part 1 pytest verification suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261226T212728-511-6c2c` for human review and merge before running `scan-plan-implement-fs040-part2.mts`.

## FS-040 PART 1 OF 2 Governance, ComfyUI Worker Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`). Apply first-principles modeling, root-cause architectural ownership, fail-fast execution, and runtime-reality verification.
- **NON-NEGOTIABLE OPTION B (NATIVE COMFYUI) & ZERO-CUSTOM-VRAM-MATH MANDATE (§1.2, §2):**
  - Replace raw `diffusers` `QwenImage21Pipeline` + `enable_model_cpu_offload()` in `notebooks/Qwen_Image_2_1_Studio.ipynb` with a **headless local ComfyUI (`127.0.0.1:8188`) daemon** running official **`Comfy-Org/Qwen-Image-2.1`** single-file checkpoints.
  - Delegate ALL layer/weight offloading strictly to ComfyUI's native `comfy.model_management` (default dynamic VRAM mode on `< 70.0 GiB` GPUs — NEVER `--highvram` on L4/A100-40GB; `--highvram` ONLY when VRAM `>= 70.0 GiB`) and ALL prefix KV-cache VRAM<->RAM spilling & async prefetching strictly to native **`QwenImage21Cache(device='auto', dtype=...)`**.
  - Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` in the ComfyUI daemon environment BEFORE PyTorch initializes.
  - ZERO hand-rolled per-job VRAM/token/KV-byte rejection formulas anywhere in `platodoom/image_studio.py` or the notebook.
- **STRICT PART 1 SCOPE ONLY (Part 2 Prompt Compiler, Linter & `films.py` API/UI Deferred to `scan-plan-implement-fs040-part2.mts`):**
  - **IN SCOPE:**
    1. **Rebuilt 4-Cell ComfyUI Colab Worker Notebook `notebooks/Qwen_Image_2_1_Studio.ipynb` (§2, §4.3, §5.1, §6):**
       - Preserve Colab metadata (`accelerator: 'GPU'`, `colab.gpuType: 'A100'`, `colab.machine_shape: 'hm'`), Cell 1 `HeadlessGCSColabClient`, OCC CAS session fencing, `5.0s` background `SessionHeartbeatThread`, `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:` marker, and `google.colab.runtime.unassign()`.
       - Add 6th Cell 1 `@param`: `WEIGHT_PRECISION = "bf16"  #@param ["bf16", "int8_convrot", "auto"]` alongside `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`. Zero hardcoded secrets.
       - **Cell 1 Coarse Hardware Gates:** VRAM `< 21.0 GiB` -> `INSUFFICIENT_GPU_VRAM`; host RAM `< 48.0 GiB` (for `bf16` on `< 70 GiB` GPUs) or `< 28.0 GiB` (for `int8_convrot`) -> `INSUFFICIENT_HOST_RAM`; NVMe free `< 45.0 GiB` (`bf16`) or `< 26.0 GiB` (`int8_convrot`) -> `INSUFFICIENT_NVME_SPACE`. Publish `backend: 'comfyui'`, `precision`, `execution_mode` (`comfyui_highvram` | `comfyui_dynamic_vram`), `comfyui_version`, `comfy_kitchen_cuda_ready` into `image_studio/session/active.json`.
       - **Cell 2 Idempotent ComfyUI Setup & Empirical `comfy-kitchen` Kernel Probe:** Clone/update `Comfy-Org/ComfyUI` to `/content/ComfyUI`, verify `comfy_extras/nodes_qwen.py` (`TextEncodeQwenImage21`, `QwenImage21Cache`) & `comfy/text_encoders/qwen_image21.py`, install dependencies (`huggingface_hub[hf_transfer]`, `websocket-client`, etc.), empirically probe `torch.version.cuda >= (13, 0)` + active `comfy-kitchen` CUDA INT8 kernels: explicit `int8_convrot` without CUDA kernels MUST fail fast with `QUANT_KERNEL_UNAVAILABLE` (`active.json` `state='error'`); `auto` resolves to `bf16` on `>= 70 GiB` VRAM or whenever CUDA INT8 kernels are absent, else `int8_convrot`.
       - **Cell 3 Official `Comfy-Org/Qwen-Image-2.1` Weight Download & Headless ComfyUI Launch:** Download ONLY the 3 required safetensors (`diffusion_models/qwen_image_2.1_{bf16|int8_convrot}.safetensors`, `text_encoders/qwen3vl_8b_{bf16|int8_convrot}.safetensors`, `vae/qwen_image_2.1_vae_bf16.safetensors`) with `HF_TOKEN` from Colab Secrets/env (warm NVMe skip if already present), kill stale port 8188 listeners, export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, launch `main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch` (+ `--highvram` ONLY when VRAM `>= 70.0 GiB`), verify ALL 11 required nodes via `GET /object_info` (`UNETLoader`, `CLIPLoader`, `VAELoader`, `QwenImage21Cache`, `TextEncodeQwenImage21`, `EmptyLatentImage`, `KSampler`, `VAEDecode`, `SaveImage`, `LoadImage`, `JoinImageWithAlpha`), and mark `active.json` `state='ready'`.
       - **Cell 4 ComfyUI Graph Builder, WebSocket Progress, `/interrupt` Cancel & `/free` Recovery:** Build deterministic API prompt graphs wiring `UNETLoader` -> `QwenImage21Cache(device, dtype)` -> `KSampler(euler, simple, cfg=true_cfg_scale, steps, seed, denoise=1.0)`, `CLIPLoader(type='qwen_image')` + `VAELoader` -> `TextEncodeQwenImage21(prompt=effective_prompt, negative_prompt, resolution=condition_resolution, images.image_1..image_N)` (explicitly NEVER `TextEncodeQwenImageEdit`/`TextEncodeQwenImageEditPlus`!), **mandatory `LoadImage` -> `JoinImageWithAlpha` -> `TextEncodeQwenImage21` whenever a reference has alpha (`has_alpha == True` or inspected RGBA)**, `EmptyLatentImage(width, height, 1)` -> `KSampler` -> `VAEDecode` -> `SaveImage` (lossless PNG/RGBA). Stream step progress over local WebSocket (`ws://127.0.0.1:8188/ws?clientId=...`) to `job.json` at throttled cadence; honor `cancel_requested`, `control.json` shutdown, and `superseded` via `POST /interrupt` + `POST /queue`; handle non-fatal ComfyUI `execution_error` / `CUDA_OOM` via `POST /free` (`unload_models=True` on OOM) returning cleanly to `ready`; detect ComfyUI child crash (`COMFYUI_PROCESS_CRASHED`); clean per-job ComfyUI `input/` & `output/` scratch files in `finally`; terminate ComfyUI child cleanly (`SIGTERM` -> wait -> `SIGKILL`) before `active.json` `offline` + receipt + `runtime.unassign()`.
    2. **`WEIGHT_PRECISION` Stamping in `platodoom/films_colab.py` (§4.2, §4.3):**
       - Validate and stamp optional `precision: str = 'bf16'` (`bf16` | `int8_convrot` | `auto`, invalid -> `INVALID_WEIGHT_PRECISION` HTTP 400) into `WEIGHT_PRECISION` `@param` in `build_configured_image_studio_notebook_dict`, `stage_image_studio_colab_notebook`, and `launch_image_studio_on_colab` while keeping all existing callers backward-compatible, enforcing `_assert_notebook_has_no_hardcoded_secrets`, and preserving isolated `films_image_studio` Selenium Auto-Run & Drive launcher sync.
    3. **Zero-Custom-VRAM-Math Domain & Schema Evolution in `platodoom/image_studio.py` (§2.3, §4.1, §4.2, §6):**
       - Retire `MULTI_REF_COND_RES_THRESHOLD` / `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` completely.
       - Extend `VALID_CONDITION_RESOLUTIONS = (0, 1024, 1536, 2048)` (`0` = Native Size, no upscaling).
       - Add `VALID_KV_CACHE_DEVICES = ('auto', 'gpu', 'cpu', 'off')` (default `'auto'`), `VALID_KV_CACHE_DTYPES = ('default', 'int8')` (default `'default'`), `VALID_WEIGHT_PRECISIONS = ('bf16', 'int8_convrot', 'auto')` (default `'bf16'`), `VALID_PROMPT_MODES = ('compiled', 'raw')` (default `'raw'` when omitted by legacy raw API callers), and `sampler_name = 'euler'`, `scheduler = 'simple'`.
       - Preserve backward compatibility with legacy `use_kv_cache` boolean (`True` -> `kv_cache_device='auto'`, `False` -> `kv_cache_device='off'` when `kv_cache_device` is not explicitly provided; reject contradictory `use_kv_cache=False` + `kv_cache_device='gpu'`).
       - Persist additive backward-compatible fields on `job.json` (`raw_prompt`, `compiled_prompt`, `prompt_mode`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `kv_cache_device`, `kv_cache_dtype`, `sampler_name`, `scheduler`) while keeping `prompt` + `effective_prompt` + historical FS-037 `job.json` compatibility 100% intact.
       - Thread `precision` cleanly through `ImageStudioGCSStore.boot_session(..., precision='bf16')`.
       - Keep cold import strictly pure-stdlib (`<= 500 ms`; zero eager `PIL`/`numpy`/`torch`/`selenium` imports).
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do **NOT** create `platodoom/image_prompt_compiler.py`; do **NOT** edit `platodoom/films.py`, `platodoom/session.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `platodoom/gcs_storage.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..039*.mts`, `.sandcastle/scan-plan-implement-fs040-part2.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 files and verification suites.
- **Runtime Verification Hygiene:** Write and execute comprehensive `pytest` tests (`tests/test_fs040_part1_comfyui_worker_and_store.py`) verifying: (1) `image_studio.py` cold import `<= 500 ms`, `condition_resolution=0` & `2048` with `4..10` refs accepted (zero `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`), `kv_cache_device`/`kv_cache_dtype` validation & legacy `use_kv_cache` mapping, backward-compatible reading of historical FS-037 `job.json`, additive prompt-metadata fields, and `precision` validation; (2) `films_colab.py` 6-param stamping (`WEIGHT_PRECISION`) + zero-secret guard + existing `tests/test_colab_drive_notebook_sync.py`; (3) `notebooks/Qwen_Image_2_1_Studio.ipynb` JSON/AST syntax check + simulated execution of Cell 1 coarse hardware gates (`< 21 GiB` fail, `bf16` vs `int8_convrot` RAM/NVMe gates), Cell 2 `comfy-kitchen` CUDA `< 13.0` kernel probe (`int8_convrot` fail-fast `QUANT_KERNEL_UNAVAILABLE`, `auto` -> `bf16`), Cell 3 `/object_info` 11-node verification & `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` + `--highvram` gate, Cell 4 ComfyUI graph builder (T2I, single edit, 3-ref & 10-ref multi-ref, `JoinImageWithAlpha` strictly inserted for RGBA refs, zero legacy `TextEncodeQwenImageEdit*` nodes, `QwenImage21Cache` wiring, `condition_resolution=0` & `1024`), mocked local ComfyUI HTTP + WebSocket end-to-end loop (live step progress, mid-step `/interrupt` cancel, non-fatal `CUDA_OOM` `/free` recovery returning to `ready`, ComfyUI crash detection, and clean shutdown + `runtime.unassign()`); and update/run `tests/test_fs037_part1_image_studio_engine.py` so zero regressions remain.

## Seed Specification (`functional_specification_040.md`)
# Functional Specification 040: ComfyUI-Backed `Qwen/Qwen-Image-2.1` Image Studio Runtime & Authoritative Prompt Compilation

**Document ID:** `functional_specification_040`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` — `platodoom films image` (`Image Studio` Local UI & Loopback HTTP API, Local Authoritative Prompt Compiler & Syntax Linter, Colab Launcher Staging & Auto-Run Lifecycle, `{GCS Single Source of Truth}` `image_studio/` Namespace, and Tracked Colab Live Worker Notebook `notebooks/Qwen_Image_2_1_Studio.ipynb`)  
**Supersedes / Evolves:**
- [functional_specification_037.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_037.md) (Replaces the `diffusers` `QwenImage21Pipeline` worker execution backend and verbatim-only prompting constraint with native ComfyUI execution + authoritative Qwen-Image-2.1 prompt compilation, while preserving FS-037's no-tunnel GCS control plane, UI workspace isolation, and Reference Library promotion workflows)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Utility-Only Studio UI Layout)
- [functional_specification_036.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_036.md) (Proven Headless ComfyUI Colab Execution & Empirical `comfy-kitchen` Kernel Verification Pattern)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Verified Primary Sources & Empirical Evidence:**
- Live Colab failure telemetry (`gs://platodoom-films/image_studio/session/active.json` & `jobs/img_20261226_205000_77ec29/job.json`) — NVIDIA L4 (`22.03 GiB` VRAM, `52.96 GiB` host RAM) `CUDA_OOM` at Step 0 (`19.61 GiB` allocated + `1.92 GiB` reserved-unallocated + `0.23 GiB` CUDA context = `21.76 GiB` / `22.03 GiB` failing on a `386.00 MiB` SwiGLU MLP allocation).
- Full cited primary-source research record: [qwen_image_2_1_prompt_syntax_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/qwen_image_2_1_prompt_syntax_research.md) (synthesizing `QwenLM/Qwen-Image-2.1` `system_prompt_t2i.txt`, `system_prompt_edit.txt`, `pe_core.py`, `README.md`; `Comfy-Org/ComfyUI` `comfy/text_encoders/qwen_image21.py`, `comfy_extras/nodes_qwen.py`, `comfy_extras/nodes_compositing.py`, `comfy/quant_ops.py`, `comfy/sample.py`; `Comfy-Org/workflow_templates` `image_qwen_image_2_1_{t2i,image_edit}.json`; `Comfy-Org/Qwen-Image-2.1` weight catalog; and `huggingface/diffusers` `pipeline_qwenimage21.py`).

---

## 1. Non-Negotiable Mandate, Empirical Root-Cause Context & Preserved Boundaries

### 1.1 Empirically Verified Failure of the Prior `diffusers` Backend
Under FS-037, the Colab Image Studio worker ran raw Hugging Face `diffusers` `QwenImage21Pipeline` with whole-model `enable_model_cpu_offload()` and GPU-pinned `use_kv_cache=True`. Live execution on an **NVIDIA L4 (`22.03 GiB` VRAM, `52.96 GiB` host RAM)** succeeded on a 1-reference 2K job (`~18.8 GiB` peak) but deterministically crashed at Step 0 on a 3-reference 1K (`832×1248`) job due to four compounding architectural defects:

1. **Whole-Model Transformer Pinning (`13.25 GiB`):** `enable_model_cpu_offload()` loads all 32 DiT blocks simultaneously onto GPU, leaving `< 9 GiB` of total headroom on a 22 GiB L4.
2. **Upstream `diffusers` Offload-Sequence Bug (`+1.26 GiB` Stranded VAE):** `QwenImage21Pipeline` declares `model_cpu_offload_seq = "text_encoder->transformer->vae"`. When reference images are attached, execution actually runs `text_encoder` → `vae.encode()` → `transformer`; entering `transformer` offloads `text_encoder` but leaves the `1.26 GiB` VAE pinned in VRAM for the entire 40-step loop.
3. **Unbounded GPU-Only Prefix KV Cache (`~2.00 GiB` per 1024-px Reference):** Because `Qwen-Image-2.1` uses a `16×` spatial VAE with unpatched `patch_size = 1`, each reference resized to `1024²` pixel area (including tiny inputs like `224×368` upscaled `12.7×` to `800×1312`) produces `~4,096` prefix tokens and `~2.00 GiB` of persistent GPU KV cache across 32 layers (`~6.06 GiB` for 3 references → `~22.47 GiB` unfragmented peak > `22.03 GiB` L4 capacity; `~20.05 GiB` KV cache for 10 references → `~40.22 GiB`, overflowing even an A100 40GB).
4. **CUDA Allocator Fragmentation (`1.92 GiB` Wasted):** Interleaving persistent `~97 MiB` per-layer K/V tensors with transient `386 MiB` SwiGLU MLP tensors without `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` fragmented `1.92 GiB` into unusable gaps.

Simultaneously, FS-037 passed raw casual prompts verbatim, causing silent reference misalignment when operators naturally wrote malformed tags (e.g., `<image 1>` with a space instead of `<image1>`) or failed to follow Qwen-Image-2.1's distinct T2I-vs-Edit prompt conventions.

### 1.2 Core Architectural Mandate
1. **Strictly Implementation-Free Requirements:** This specification defines desired `{functionality}`, external data/API/GCS/UI/ComfyUI contracts, operational budgets, edge cases, failure modes, and measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper designs, and mechanical diffs.
2. **Delegate All Memory & KV Management to Native ComfyUI (Zero Custom Context/VRAM Math):**
   - Replace the `diffusers` worker inside `notebooks/Qwen_Image_2_1_Studio.ipynb` with a **headless local ComfyUI (`127.0.0.1:8188`) execution engine** — matching the exact proven headless ComfyUI Colab daemon architecture already used by MiniMax-H3 notebooks.
   - **Prohibition on Custom VRAM/Token Formulas:** `platodoom-cli` MUST NOT calculate per-job token budgets, KV cache byte estimates, or artificial multi-reference resolution caps (FS-037's `MULTI_REF_COND_RES_THRESHOLD = 4` restriction MUST be retired). All model/layer streaming and dynamic VRAM/RAM offloading are delegated strictly to ComfyUI's native `comfy.model_management` and native **`QwenImage21Cache`** node (`device="auto"`).
3. **Authoritative Qwen-Image-2.1 Prompt Compilation & Deterministic Syntax Guardrails:**
   - Provide a first-class **Qwen-Image-2.1 Prompt Compiler** grounded directly in `QwenLM/Qwen-Image-2.1`'s official `system_prompt_t2i.txt` and `system_prompt_edit.txt` contracts, paired with an instant zero-LLM **Raw / Verbatim** mode and a fast deterministic **Syntax Linter** so operators never waste GPU minutes on malformed tags (`<image 1>`, `Picture 1`, out-of-range `<imageK>`).
4. **Strict Preservation of Existing `{GCS Single Source of Truth}` & Subsystem Boundaries:**
   - Preserve FS-037's entire no-tunnel `{GCS Single Source of Truth}` control plane (`gs://<bucket>/image_studio/`), loopback `/api/image-studio/*` API, `platodoom films image` / `/films image` dispatch, isolated `films_image_studio` Selenium Auto-Run & Drive launcher shell sync, Output Gallery, and server-side GCS Reference Library promotion (`refs/{people,scenes,assets,styles}/`).
   - Keep MiniMax-H3 `Channels Studio` (`ref2va`, `character_swap`), `{Direct Studio Notebook}`s, `{FIFO Batch Notebook}`s (`queue/{episodes,swap}/`), `feeds/catalog.json`, `platodoomsocial/`, and `{Public TikTok-Style Website}` **100% untouched**.
5. **Fail Fast, Never Mask Failures:**
   - Missing ComfyUI nodes (`TextEncodeQwenImage21`, `QwenImage21Cache`, `JoinImageWithAlpha`), missing `comfy-kitchen` CUDA kernels when `int8_convrot` is explicitly requested, insufficient coarse hardware (VRAM `< 21.0 GiB`, host RAM or NVMe below weight-profile floor), unavailable/malformed prompt-compiler responses in Compiled mode, or ComfyUI execution failures MUST fail immediately with structured, actionable error codes — never silently degrading or hanging.

### 1.3 Surface Impact Matrix

| Surface | Changed in FS-040? | Scope Summary |
|---|---|---|
| **Colab Worker Notebook (`notebooks/Qwen_Image_2_1_Studio.ipynb`)** | **REPLACED ENGINE** | Switches Cells 2–4 from `diffusers` `QwenImage21Pipeline` to headless ComfyUI (`127.0.0.1:8188`) running official `Comfy-Org/Qwen-Image-2.1` weights, `TextEncodeQwenImage21`, `JoinImageWithAlpha` (for RGBA refs), `QwenImage21Cache(device="auto")`, `KSampler`, `VAEDecode`, `SaveImage`, live WebSocket step progress, and `POST /interrupt` cancellation. Keeps Cell 1 GCS auth, session fencing, 5s heartbeat, and clean `runtime.unassign()`. |
| **Image Studio Domain Engine (`image_studio` backend)** | **EXTENDED** | Retires custom multi-ref VRAM resolution clamp; adds `condition_resolution = 0` (native size), `kv_cache_device` (`auto`/`gpu`/`cpu`/`off`), `kv_cache_dtype` (`default`/`int8`), `precision` (`bf16`/`int8_convrot`/`auto`), `prompt_mode` (`compiled`/`raw`), deterministic syntax linter, and local multimodal Qwen-Image-2.1 prompt compiler (`agy-local` default + optional `gemini` backend). |
| **Colab Notebook Staging (`films_colab` Image Studio helpers)** | **EXTENDED** | Stamps optional `WEIGHT_PRECISION` `@param` alongside existing 5 `@param` fields while keeping isolated `films_image_studio` Selenium Auto-Run & Drive launcher sync unchanged. |
| **Local `platodoom films` → `Image Studio` UI & Loopback API** | **EXTENDED** | Adds `POST /api/image-studio/compile-prompt` & `POST /api/image-studio/lint-prompt`; adds Prompt Mode toggle (`Compiled` / `Raw`), `Compile Prompt` + editable Compiled Prompt preview, inline Syntax Lint banner with 1-click tag fix, `Native (0)` condition resolution option, KV Cache options, and Boot Weight Precision selector. |
| **Reference Library, MiniMax-H3 Channels, Batch Queues, Website** | **UNTOUCHED** | Zero regressions; `wipe-videos` continues preserving `image_studio/` and `refs/`. |

---

## 2. Native ComfyUI Worker Engine Contracts (Option B)

### 2.1 Official `Comfy-Org/Qwen-Image-2.1` Weight Profiles & Empirical Kernel Gate
The Colab worker MUST pull weights exclusively from the official **`Comfy-Org/Qwen-Image-2.1`** Hugging Face repository (repackaged first-party weights linked directly from `QwenLM/Qwen-Image-2.1`) and store them under standard ComfyUI model directories on local Colab NVMe (`/content/ComfyUI/models/`):

| Weight Profile (`precision`) | Diffusion Model (`models/diffusion_models/`) | Text Encoder (`models/text_encoders/`) | VAE (`models/vae/`) | Total Disk Footprint | Eligibility & Kernel Gate |
|---|---|---|---|---:|---|
| **`bf16`** *(Default)* | `qwen_image_2.1_bf16.safetensors` (`13.25 GiB`) | `qwen3vl_8b_bf16.safetensors` (`16.33 GiB`) | `qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`) | **`30.21 GiB`** | Works on **all** supported CUDA GPUs (`>= 21.0 GiB` VRAM: L4, A100 40GB/80GB) on CUDA 12.x and 13.x with zero quantization kernel requirements. Preserves full unquantized BF16 fidelity. |
| **`int8_convrot`** *(Optional Fast / Compact)* | `qwen_image_2.1_int8_convrot.safetensors` (`6.76 GiB`) | `qwen3vl_8b_int8_convrot.safetensors` (`8.71 GiB`) | `qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`) | **`16.10 GiB`** | **Mandatory Empirical Kernel Gate:** Verified in `Comfy-Org/ComfyUI` `comfy/quant_ops.py` that `comfy-kitchen` disables its CUDA backend whenever `torch.version.cuda < (13, 0)`. Therefore, `int8_convrot` MUST run a pre-download live probe confirming active CUDA `comfy-kitchen` INT8 kernels; if unavailable, fail fast with `QUANT_KERNEL_UNAVAILABLE` when explicitly requested. |
| **`auto`** *(Optional Operator Choice)* | Resolves deterministically at boot | Resolves deterministically at boot | `qwen_image_2.1_vae_bf16.safetensors` | `16.10` or `30.21 GiB` | Resolves to **`bf16`** on `>= 70.0 GiB` VRAM (A100 80GB) or whenever live `comfy-kitchen` CUDA INT8 kernels are unavailable; resolves to **`int8_convrot`** on `21.0–69.9 GiB` GPUs ONLY when live CUDA `comfy-kitchen` INT8 kernels pass empirical verification. |

- **Prohibited Substitutions:** Do NOT download unverified third-party community GGUF/NF4 repacks or silently substitute `Qwen-Image-2.1-Turbo` when standard 40-step `Qwen-Image-2.1` was requested.
- **Warm NVMe Cache Reuse:** Re-running the notebook on the same warm Colab VM MUST detect complete existing safetensors files on NVMe (non-zero expected files present) and skip redundant 16–30 GiB network downloads.

### 2.2 Headless ComfyUI Server Lifecycle & Startup Verification
1. **Environment Configuration Before Server Boot:**
   - Export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` in the ComfyUI subprocess environment prior to importing PyTorch.
   - Clean up any stale process bound to loopback port `8188` before starting.
2. **VRAM Mode Delegation (Zero Custom Offload Hooks):**
   - Launch ComfyUI on loopback `127.0.0.1:8188` (`--listen 127.0.0.1 --port 8188 --disable-auto-launch`).
   - On `< 70.0 GiB` VRAM GPUs (L4 22 GiB, A100 40GB): run ComfyUI's **default dynamic VRAM mode** (NEVER pass `--highvram`, which defeats automatic layer streaming and causes OOMs).
   - On `>= 70.0 GiB` VRAM GPUs (A100 80GB): `--highvram` MAY be enabled so all BF16 weights remain GPU-resident for maximum throughput.
3. **Fail-Fast Startup Node Probe (`GET http://127.0.0.1:8188/object_info`):**
   - Before transitioning `image_studio/session/active.json` to `ready`, the worker MUST verify that the live ComfyUI daemon exposes ALL 11 required native nodes:
     - `UNETLoader`, `CLIPLoader`, `VAELoader`, `QwenImage21Cache`, `TextEncodeQwenImage21`, `EmptyLatentImage`, `KSampler`, `VAEDecode`, `SaveImage`, `LoadImage`, `JoinImageWithAlpha`.
   - If any required node is absent (e.g., stale ComfyUI commit) or the daemon exits prematurely, record `state = "error"` with `COMFYUI_STARTUP_FAILED` / `MISSING_REQUIRED_COMFY_NODES` in `active.json` and fail fast.
   - **Explicit Prohibition:** NEVER route Qwen-Image-2.1 jobs through legacy Qwen-Image 1.0 nodes (`TextEncodeQwenImageEdit` or `TextEncodeQwenImageEditPlus`), which inject incompatible `Picture 1:` prefixes and Qwen2.5-VL assumptions.

### 2.3 Canonical ComfyUI Execution Graph Contract
For each claimed job (and each sequential variation `img_idx = 0 .. num_images_per_prompt - 1` at `batch_size = 1`), the Colab worker constructs and submits a deterministic ComfyUI API prompt graph obeying these exact contracts:

1. **Model Loading & Native KV Cache Wiring:**
   - `UNETLoader` loads the active session's diffusion checkpoint (`weight_dtype = "default"`).
   - `CLIPLoader` loads the active session's `qwen3vl_8b` encoder with **`type = "qwen_image"`** (which ComfyUI dispatches to `QwenImage21TEModel` / `QwenImage21Tokenizer` with final RMSNorm disabled, verified in `comfy/text_encoders/qwen_image21.py`).
   - `VAELoader` loads `qwen_image_2.1_vae_bf16.safetensors`.
   - `QwenImage21Cache` wraps the `UNETLoader` model with:
     - `device`: job's `kv_cache_device` (`"auto"` default — uses spare VRAM first, automatically spills and asynchronously prefetches from host RAM; also accepts `"gpu"`, `"cpu"`, or `"off"`).
     - `dtype`: job's `kv_cache_dtype` (`"default"` lossless BF16 default, or `"int8"`).
2. **Ordered Reference Staging & Mandatory Lossless RGBA Preservation:**
   - Download each of the `0..10` referenced GCS objects to a content-addressed local NVMe cache (keyed by `object_path + generation`), then stage into ComfyUI's `input/` directory with unique per-job filenames.
   - Wire each reference slot `k = 1..N` strictly in 1-based order into `TextEncodeQwenImage21`'s `images.image_1` .. `images.image_10` inputs.
   - **Mandatory Alpha Re-Attachment Invariant:** Because ComfyUI's `LoadImage` splits a 4-channel PNG into 3-channel RGB (`IMAGE`) + inverted alpha (`MASK`), every reference image that carries an alpha channel (`has_alpha == true`, or verified at staging time) MUST route `LoadImage[0]` (`IMAGE`) and `LoadImage[1]` (`MASK`) through **`JoinImageWithAlpha`** before connecting to `TextEncodeQwenImage21.images.image_k`. This guarantees `TextEncodeQwenImage21` receives a genuine 4-channel RGBA tensor for `vae.encode` while internally compositing alpha over white for `qwen3vl_8b` vision encoding.
3. **Condition Encoding & Resolution Contract (`TextEncodeQwenImage21`):**
   - `prompt`: receives the job's `effective_prompt` (exact compiled or raw prompt, plus RGBA wrapper if `transparent_background == true`).
   - `negative_prompt`: receives the job's `negative_prompt` when `true_cfg_scale > 1.0`, else empty string `""`.
   - `vae`: connected whenever `N >= 1` reference images are attached (omitted/unconnected for pure T2I `N == 0`).
   - `resolution`: receives the job's `condition_resolution`:
     - **`0`**: Keep each reference at its own native pixel size rounded to a multiple of `32` (zero artificial upscaling of small references).
     - **`1024`** *(default)*, **`1536`**, or **`2048`**: Target total pixel area (`resolution²`) preserving each reference's aspect ratio at multiples of `32`.
4. **Target Canvas Latent Contract:**
   - Always pass explicit verified multiple-of-32 `(width, height)` (`512 <= side <= 2752`, `width * height <= 4,300,800`) via `EmptyLatentImage(width, height, batch_size=1)` into `KSampler.latent_image` (ComfyUI's `fix_empty_latent_channels` automatically adapts the empty zero latent to Qwen-Image-2.1's 64-channel `16×` spatial latent format — verified in official `image_qwen_image_2_1_{t2i,image_edit}.json`), EXCEPT when `aspect_ratio_spec == "match_image_1"` AND `width, height` exactly equal `TextEncodeQwenImage21`'s emitted `image_1` latent dimensions, in which case either source produces an identical `(1, 64, height // 16, width // 16)` zero latent.
5. **Sampling & Lossless PNG Output Contract:**
   - `KSampler`: `seed = (base_seed + img_idx) % 2^31`, `steps = num_inference_steps` (`10..60`, default `40`), `cfg = true_cfg_scale` (`1.0` default = CFG OFF; `(1.0, 10.0]` paired strictly with non-empty `negative_prompt`), `sampler_name = "euler"`, `scheduler = "simple"`, `denoise = 1.0`.
   - `VAEDecode` → `SaveImage` (`filename_prefix = f"qwen21_{job_id}_{img_idx + 1:02d}"`): produces a lossless PNG (4-channel RGBA whenever the 4-channel VAE emits alpha, RGB otherwise).
   - Output PNG is uploaded atomically to `image_studio/jobs/<job_id>/outputs/out_<NN>.png` with GCS custom metadata (`platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_seed_used`), then per-job staged input/output scratch files in ComfyUI's `input/` and `output/` directories are cleaned up deterministically in `finally`.

### 2.4 Real-Time Step Progress, Mid-Step Cancellation & OOM Self-Healing
1. **WebSocket Progress Telemetry:** The Colab worker maintains a local WebSocket connection (`ws://127.0.0.1:8188/ws?clientId=<id>`) while executing a submitted prompt, receiving native ComfyUI `progress` (`value / max`), `executing`, `executed`, and `execution_error` events, and syncing progress to `image_studio/jobs/<job_id>/job.json` via OCC CAS at bounded cadence (step 1, final step, every 4 steps, or `>= 2.0s` elapsed) without flooding GCS.
2. **Real Mid-Step Cancellation (`POST /interrupt`):** At each progress update (and on a `<= 2.0s` timer during slow prefill/encoding phases), the worker checks `job.json`'s `cancel_requested` flag, `image_studio/session/control.json` shutdown signals, and `HEARTBEAT.superseded_event`. On cancel/shutdown/supersede:
   - Calls ComfyUI `POST http://127.0.0.1:8188/interrupt` (and deletes any queued prompt via `POST /queue`).
   - Marks `job.json` as `cancelled` via OCC CAS, removes `inbox/<job_id>.json`, and keeps the warm ComfyUI daemon alive for the next job (unless shutting down/superseded).
3. **Non-Fatal Job Error & Memory Recovery (`POST /free`):** If a single ComfyUI execution fails with an `execution_error` (including a transient OOM on an extreme edge workload):
   - Extracts the exact ComfyUI node type + exception message into `job.json` (`status = "failed"`, `error = {code, message}` — classifying `"out of memory"` as `CUDA_OOM`, else `COMFYUI_EXECUTION_ERROR`).
   - Calls `POST http://127.0.0.1:8188/free` (`{"unload_models": false, "free_memory": true}`, escalating to `unload_models: true` on `CUDA_OOM`) so the warm worker recovers cleanly and returns to `ready` instead of dying or leaking VRAM into subsequent jobs!
   - If the ComfyUI server process itself crashes (`poll() is not None`), records `COMFYUI_PROCESS_CRASHED` and exits cleanly with receipt + `runtime.unassign()` rather than silently spinning in a broken zombie state.

---

## 3. Authoritative Qwen-Image-2.1 Prompt Compilation & Syntax Linting Contracts

### 3.1 Dual Prompting Modes (Compiled Default + Instant Raw Pass-Through)
Mirroring the proven ergonomics of MiniMax-H3's `{Custom Clip Builder}`, `platodoom films image` provides two explicit, operator-controlled prompting modes:

1. **`Compiled (Qwen 2.1 Rules)` (`prompt_mode = "compiled"`, Default):**
   - Transforms the operator's concise natural-language request + ordered attached reference images (`0..10`) into a precision prompt strictly conforming to `QwenLM/Qwen-Image-2.1`'s official prompt contracts (`system_prompt_t2i.txt` for `N = 0`, `system_prompt_edit.txt` for `N >= 1`).
   - **Transparent Preview-Before-Render Workflow:** Clicking **`Compile Prompt`** invokes `POST /api/image-studio/compile-prompt` locally (zero Colab GPU cost), displays the resulting compiled prompt in an **editable Compiled Prompt field**, and surfaces any recommended aspect ratio / canvas-follow (`wh_ratio` or `ratio_follow`). Clicking **`Generate Image` / `Run Edit`** while in Compiled mode either submits the already-compiled (and possibly operator-tweaked) prompt OR compiles synchronously first before enqueueing the GCS job.
   - **Zero Silent Degradation:** If compilation fails (backend missing, auth failure, timeout, malformed JSON, or failed post-compile syntax invariant), the request MUST fail fast with a structured error (`AGY_UNAVAILABLE`, `GEMINI_NOT_CONFIGURED`, `PROMPT_COMPILE_TIMEOUT`, `PROMPT_COMPILE_FAILED`, `INVALID_COMPILED_PROMPT`) and NEVER silently dispatch the uncompiled raw prompt behind the user's back.
2. **`Raw / Verbatim` (`prompt_mode = "raw"`):**
   - Instant zero-LLM pass-through (`< 50 ms`) transmitting the operator's exact prompt string verbatim (plus optional RGBA wrapper if toggled ON).
   - Paired with live, non-destructive **Deterministic Syntax Linting** in the UI (and warning metadata in the API response) so operators immediately see tag mistakes (like `<image 1>` with a space) and can click **Fix Tags** before submitting.

### 3.2 Exact Authoritative Qwen-Image-2.1 Syntax Rules Enforced
Every compiled prompt (and every syntax-lint check) MUST strictly honor the primary-source specifications verified from `QwenLM/Qwen-Image-2.1` ([qwen_image_2_1_prompt_syntax_research.md](file:///Users/diesel/desktop/platodoom-cli/docs/qwen_image_2_1_prompt_syntax_research.md)):

| Mode (`N` Refs) | Authoritative Ruleset | Mandatory Structural & Syntactic Invariants |
|---|---|---|
| **Text-to-Image (`N = 0`)** | Official `system_prompt_t2i.txt` | • Present-tense, third-person **declarative observer** prose reporting what is in the finished frame.<br>• Single continuous English paragraph (~180–500 words; multi-paragraph ONLY for multi-panel/card layouts).<br>• Opens with medium noun + style + subject + background/palette; walks the frame spatially (background → top → body → bottom, or subject walk) using concrete positional phrases; includes an explicit lighting sentence and a single closing composition sentence.<br>• Modified color names (`deep navy`, `warm terracotta`), explicit materials/textures, enumerated counts, life-stage people descriptions (never exact age numbers).<br>• Any visible text enclosed in straight double quotes `"..."` in its target script.<br>• **FORBIDDEN:** Imperative commands (`"create"`, `"make sure"`, `"you"`), quality buzzwords (`"8K"`, `"masterpiece"`, `"highly detailed"`, `"award-winning"`), and aspect-ratio/resolution text (`"16:9"`, `"2K"`, `"2048x2048"`). |
| **Single-Image Edit (`N = 1`)** | Official `system_prompt_edit.txt` | • Direct **imperative editing instruction** leading with the action verb (`"Change..."`, `"Replace..."`, `"Remove..."`).<br>• **FORBIDDEN TAG:** MUST NOT use `<image1>` — refer naturally to `"the image"`, `"the person"`, `"the background"`.<br>• **Attribute Disentanglement:** Concretely specify ONLY the attribute(s) being edited at unmistakable strength; preserve untouched content via a concise abstract blanket preservation clause by role/position (e.g., `"keep the person's facial identity, pose, outfit, and background unchanged"`). **MUST NOT** verbally re-describe preserved faces, garments, or backgrounds.<br>• Single continuous paragraph with **zero newline (`\n`) characters**.<br>• Affirmative preservation phrasing (`"keep X unchanged"`); exact visible text in straight double quotes `"..."` obeying the dual-language rule.<br>• **FORBIDDEN:** Resolution or aspect-ratio strings (`"16:9"`, `"2K"`, `"4K"`, `"2048x2048"`). |
| **Multi-Ref Edit / Composition (`N = 2..10`)** | Official `system_prompt_edit.txt` + ComfyUI `TextEncodeQwenImage21` | • **MANDATORY ZERO-SPACE TAGS:** MUST reference attached images strictly as **`<image1>`**, **`<image2>`**, ..., **`<imageN>`** matching exact 1-based slot order.<br>• **FORBIDDEN:** Spaced tags (`<image 1>`), capitalized/bracketed variants (`<Image1>`, `[image1]`), legacy tags (`Picture 1`, `<Picture 1>`), natural ordinals (`"the first image"`, `"image A"`), or out-of-range tags (`<imageK>` where `K > N`).<br>• Explicitly declare each referenced image's role individually (which image is the **canvas** whose layout/background survives, and which subject/garment/style/object transfers from each other `<imageK>`).<br>• Anchor human/product identity strictly by `<imageK>` tag pointer — **NEVER** verbally re-describe preserved facial features.<br>• For no-canvas multi-subject scenes (e.g., placing subjects from `<image1>`..`<imageN>` into a brand-new setting), actively construct the new scene, lighting, composition, and poses while anchoring each identity strictly via `<image1>`..`<imageN>`.<br>• Single continuous paragraph (`\n`-free), exact quoted text `"..."`, ZERO ratio/resolution strings. |
| **Transparent Background (`transparent_background = true`)** | Official `Qwen/Qwen-Image-2.1` README | • Applied **post-compile** (or post-raw) idempotently without double-wrapping:<br>`This is an RGBA image with transparency. <prompt>. The image has alpha channel and the background is transparent.`<br>• Raw and compiled prompts remain stored clean without the wrapper so iterative editing stays uncluttered. |

### 3.3 Local Multimodal Compiler Architecture & Structured Output Contract
1. **Zero Extra Colab GPU Downloads:** Prompt compilation runs **strictly locally** on the operator's machine (reusing the exact compiler-backend philosophy of `{Custom Clip Builder}` — zero downloading of 8.8–17.6 GiB `Qwen-Image-2.1-PE-*` weights onto Colab by default).
2. **Multimodal Reference Inspection (Eliminating Blind Hallucination on Edits):**
   - Because `system_prompt_edit.txt` mandates *"Anchor on the image... inventing nothing"*, whenever `N >= 1` reference images are attached, the local compiler MUST download the referenced GCS image(s) into an isolated `0o700` temporary directory, downscale any image exceeding `1024 × 1024` total pixels (matching `pe_core.py`'s `IMAGE_MAX_PIXELS = 1_048_576`) strictly in temp scratch while preserving aspect ratio, supply the ordered slot mapping (`slot 1 = <image1> -> file_1`, ..., `slot N = <imageN> -> file_N`) to the multimodal compiler, and purge the temp directory deterministically in `try/finally`.
3. **Supported Local Compiler Backends:**
   - **`agy-local` (Default):** Plain local headless `agy` binary (zero MCP probing, zero `craft-lookup` dependency), invoked with strict `--json-schema` enforcement and `--add-dir <isolated_0o700_temp_dir>` so `agy` can directly inspect the staged reference image(s) when `N >= 1`.
   - **`gemini` (Optional Direct Backend):** Direct multimodal Gemini API call (reusing existing `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key` config resolution) passing the downscaled reference image bytes inline alongside the exact same verbatim official Qwen system prompt and structured JSON schema.
4. **Structured Compiler JSON Contract (Exact Parity with Qwen `pe_core.py`):**
   - Both backends MUST return a strict JSON object with:
     - `rewritten_prompt`: non-empty string
     - `wh_ratio`: string (`"1:1"`, `"4:3"`, `"3:4"`, `"3:2"`, `"2:3"`, `"16:9"`, `"9:16"`, or `""`)
     - `ratio_follow`: string (`""` for T2I; `"<image1>"`..`"<imageN>"` or `""` for Edit)
   - **Mutual Exclusivity Invariant:** `wh_ratio` and `ratio_follow` MUST be mutually exclusive (at most one non-empty); `ratio_follow` MUST be `""` when `N == 0`, and when non-empty MUST match `^<image([1-9]|10)>$` with `K <= N`.
5. **Post-Compile Verification & Deterministic Single-Pass Repair:**
   - Every compiled prompt runs through the deterministic **Syntax Linter & Structural Validator** before returning:
     - Normalizes accidental leading/trailing whitespace and collapses accidental `\n` breaks in Edit mode.
     - Rejects out-of-range `<imageK>` (`K > N`), missing `<image1>`..`<imageN>` coverage when the user's raw instruction explicitly referenced multiple slots, stray `<image1>` in `N == 1` mode, or leaked resolution strings (`2048x2048`, `16:9`, `2K`, `4K`, `8K`).
     - If a hard post-compile invariant fails, performs at most **1 bounded repair retry** feeding the exact validation error back to the compiler; if still invalid, fails fast with HTTP `502` (`INVALID_COMPILED_PROMPT`) rather than emitting a broken prompt.

### 3.4 Deterministic Syntax Linter (`POST /api/image-studio/lint-prompt` & Pre-Flight Checks)
Runs in **`< 5 ms`** with zero LLM or network I/O, returning structured `warnings` (each with `code`, `severity`, `message`, and optional `suggested_prompt` for 1-click auto-fix):

| Lint Code | Trigger Condition | Mode & Behavior |
|---|---|---|
| `SPACED_IMAGE_TAG` | Matches `<image 1>`, `<Image 2>`, `[image1]`, or `Picture 1` / `<Picture 1>` when `N >= 1` | Warning + deterministic 1-click `suggested_prompt` rewriting to `<image1>`, `<image2>`, ... (zero spaces) when `N >= 2`, or natural phrasing alert when `N == 1`. |
| `OUT_OF_RANGE_IMAGE_TAG` | Matches `<imageK>` where `K > N` (or `N == 0`) | Error/blocking warning in UI (`INVALID_IMAGE_TAG_RANGE` on compiled output) — prevents referencing non-existent slots. |
| `UNREFERENCED_MULTI_REF_SLOTS` | `N >= 2` and prompt contains zero `<imageK>` tags or omits attached slots | Advisory warning highlighting which `<imageK>` slots are attached but unmentioned. |
| `SINGLE_EDIT_EXPLICIT_TAG` | `N == 1` and prompt explicitly contains `<image1>` | Advisory warning in Raw mode (and rejected in Compiled mode) per Qwen's `system_prompt_edit.txt` rule. |
| `RATIO_OR_RES_IN_PROMPT` | Prompt contains explicit dimensions/ratios (`16:9`, `2048x2048`, `4K`, `8K`) | Advisory warning reminding operator that size is controlled exclusively via the Aspect Ratio / Resolution selectors. |

### 3.5 Canvas Aspect-Ratio Resolution (`Auto` vs Explicit Operator Lock)
- The UI Aspect Ratio selector adds **`Auto (Compiler Recommended)`** when `prompt_mode = "compiled"` alongside all 7 official fixed ratios (`1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16`) and explicit `Match <imageK>`.
- **Precedence Rule:**
  1. If the operator explicitly selects a fixed ratio (`16:9`, `1:1`, etc.) or explicit `Match <imageK>`, that operator selection **ALWAYS wins**; the compiler's `wh_ratio`/`ratio_follow` is recorded strictly as advisory metadata (`compiler_ratio_suggestion`).
  2. If the operator leaves sizing on `Auto`, `ratio_follow` (`<imageK>`) maps deterministically to `match_image_K` and `wh_ratio` maps to the nearest official preset (or exact multiple-of-32 area calculation within `[512, 2752]` and `<= 4,300,800` pixels).

---

## 4. External Data, GCS Schema, API & UI Contracts

### 4.1 Backward-Compatible `{GCS Single Source of Truth}` Schema Extensions (`gs://<bucket>/image_studio/`)
All existing FS-037 object prefixes (`session/active.json`, `session/control.json`, `uploads/`, `inbox/`, `jobs/`, `launchers/`) remain unchanged. Existing FS-037 JSON keys remain strictly backward-compatible, with the following additive fields:

1. **`image_studio/session/active.json` additions:**
   - `backend`: `"comfyui"` (replaces implicit diffusers; existing readers treat missing field gracefully)
   - `precision`: `"bf16" | "int8_convrot"` (resolved active weight precision on the live VM)
   - `execution_mode`: `"comfyui_highvram" | "comfyui_dynamic_vram"` (honest live ComfyUI VRAM strategy replacing `a100_80gb_resident` / `cpu_offload_vae_tiling`)
   - `comfyui_version`: string (short git SHA or release tag of the live ComfyUI checkout)
   - `comfy_kitchen_cuda_ready`: boolean (empirical kernel probe result)
2. **`image_studio/jobs/<job_id>/job.json` additions & contract updates:**
   - `raw_prompt`: string (operator's original unmodified input text)
   - `compiled_prompt`: string | null (compiled Qwen-Image-2.1 prompt when `prompt_mode == "compiled"`, else `null`)
   - `prompt`: string (active pre-RGBA prompt: equals `compiled_prompt` when compiled, else `raw_prompt` — preserves 100% backward compatibility with gallery display and legacy readers)
   - `effective_prompt`: string (exact prompt delivered to `TextEncodeQwenImage21`, including RGBA wrapper iff `transparent_background == true`)
   - `prompt_mode`: `"compiled" | "raw"` (default `"raw"` on raw API callers that omit it so existing automated API callers remain 100% backward compatible; UI defaults to `"compiled"`)
   - `compiler_backend`: `"agy-local" | "gemini" | null`
   - `compiler_ratio_suggestion`: `{wh_ratio: string, ratio_follow: string}` | null
   - `syntax_warnings`: array of `{code, severity, message}` (empty array if clean)
   - `condition_resolution`: integer in **`{0, 1024, 1536, 2048}`** (default `1024`; **`0` = Native Size, no upscaling**; **NO `N >= 4` multi-ref rejection cap**)
   - `kv_cache_device`: `"auto" | "gpu" | "cpu" | "off"` (default `"auto"`; legacy `use_kv_cache: false` maps cleanly to `"off"` and `use_kv_cache: true` maps to `"auto"`)
   - `kv_cache_dtype`: `"default" | "int8"` (default `"default"`)
   - `sampler_name`: `"euler"` (default)
   - `scheduler`: `"simple"` (default)

### 4.2 Local Loopback HTTP API Contracts (`/api/image-studio/*`)
All endpoints remain strictly bound to `127.0.0.1` with existing session cookie + `X-Platodoom-CSRF` protection on every mutating route:

| Method & Route | Purpose | Contract & Validation |
|---|---|---|
| `POST /api/image-studio/compile-prompt` *(NEW)* | Compile user prompt + `0..10` ordered GCS refs into Qwen-Image-2.1 syntax | Accepts `{prompt, references?: [...], transparent_background?: bool, resolution_tier?: "2k"\|"1k", backend?: "agy-local"\|"gemini"}`. Verifies referenced GCS objects exist, stages downscaled copies (`<= 1024×1024`) to `0o700` scratch dir, executes multimodal compilation with official `system_prompt_t2i` / `system_prompt_edit`, validates & optionally repairs once, cleans up scratch dir in `try/finally`, and returns `{ok, mode, raw_prompt, compiled_prompt, effective_prompt, wh_ratio, ratio_follow, recommended_dimensions, syntax_warnings, compiler_backend, elapsed_ms}`. Zero GCS mutations. |
| `POST /api/image-studio/lint-prompt` *(NEW)* | Instant deterministic prompt syntax lint | Accepts `{prompt, reference_count: 0..10}` (`< 5 ms`, zero LLM/GCS I/O). Returns `{ok, valid, warnings: [...], suggested_prompt: string\|null}`. |
| `POST /api/image-studio/session/boot` *(UPDATED)* | Stage & boot ComfyUI Qwen-Image-2.1 Colab worker | Accepts existing `{mode, idle_timeout_min, session_soft_limit_sec, headless}` plus optional `precision?: "bf16"\|"int8_convrot"\|"auto"` (default `"bf16"`). Stamps `WEIGHT_PRECISION` `@param` into Cell 1 of `notebooks/Qwen_Image_2_1_Studio.ipynb`. |
| `POST /api/image-studio/jobs` *(UPDATED)* | Validate & enqueue ComfyUI image job | Retires `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`; accepts `condition_resolution` in `{0, 1024, 1536, 2048}`, `kv_cache_device` in `{"auto","gpu","cpu","off"}`, `kv_cache_dtype` in `{"default","int8"}`, `prompt_mode` in `{"compiled","raw"}`, optional `raw_prompt`, `compiled_prompt`, `compiler_backend`, `auto_compile?: bool` (if `prompt_mode == "compiled"` and `compiled_prompt` is omitted, compiles locally first before writing `job.json` + `inbox/<job_id>.json`). Retains all FS-037 fail-fast validations (non-empty prompt, `0..10` existing GCS refs, multiple-of-32 dims within `[512, 2752]` & `<= 4,300,800` px, `10 <= steps <= 60`, valid CFG pairing, `1 <= num_images <= 4`). |
| `GET /api/image-studio/status` *(UPDATED)* | Live session + compiler backend readiness | Includes existing `session`, `inbox_count`, `autorun`, `drive_auth`, plus `compiler_backends` availability summary (`agy-local`, `gemini`) and active session `backend`/`precision`/`execution_mode`. |
| All other FS-037 `/api/image-studio/*` routes | Unchanged | `session/shutdown`, `uploads`, `jobs` (`GET`), `jobs/<id>` (`GET`/`DELETE`), `jobs/<id>/cancel`, `jobs/<id>/promote`, `media`, `notebook/<filename>` preserved 100% intact. |

### 4.3 Tracked Colab Notebook Contract (`notebooks/Qwen_Image_2_1_Studio.ipynb`)
- **Colab Hardware Metadata:** Preserves `accelerator: "GPU"`, `colab.gpuType: "A100"`, `colab.machine_shape: "hm"` (High-RAM).
- **Cell 1 Stamped `@param` Fields:**
  - `GCS_BUCKET = ""` `#@param {type:"string"}`
  - `GCS_PROJECT_ID = "986841091516"` `#@param {type:"string"}`
  - `SESSION_ID = ""` `#@param {type:"string"}`
  - `IDLE_TIMEOUT_MIN = 30` `#@param {type:"integer"}`
  - `SESSION_SOFT_LIMIT_SEC = 28800` `#@param {type:"integer"}`
  - `WEIGHT_PRECISION = "bf16"` `#@param ["bf16", "int8_convrot", "auto"]`
- **Clean 4-Cell Notebook Architecture:**
  1. **Cell 1 — Headless GCS Backbone, Coarse Hardware Gate, Session Fencing & Heartbeat:** Connects `HeadlessGCSColabClient`, enforces coarse pre-flight hardware gates (VRAM `>= 21.0 GiB`, host RAM & NVMe thresholds for resolved precision), claims `image_studio/session/active.json`, and starts the 5s fenced background heartbeat thread.
  2. **Cell 2 — Install/Verify Headless ComfyUI & Probe `comfy-kitchen` Kernels (Idempotent):** Clones/updates `Comfy-Org/ComfyUI` to `/content/ComfyUI` (skips reinstall on warm VM re-run), verifies `nodes_qwen.py` (`TextEncodeQwenImage21` & `QwenImage21Cache`) and `qwen_image21.py`, installs requirements (`huggingface_hub[hf_transfer]`, `websocket-client`, etc.), and empirically probes CUDA + `comfy-kitchen` to finalize effective `WEIGHT_PRECISION` (`bf16` vs `int8_convrot`).
  3. **Cell 3 — Download Official `Comfy-Org/Qwen-Image-2.1` Weights to NVMe & Start Headless ComfyUI Daemon:** Updates `active.json` to `downloading_model`, downloads only the 3 required safetensors files (`diffusion_models/`, `text_encoders/`, `vae/`) from `Comfy-Org/Qwen-Image-2.1` with `HF_TOKEN` from Colab Secrets/env (never hardcoded!) and warm-cache skip, exports `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, starts `main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch` (adding `--highvram` ONLY when VRAM `>= 70.0 GiB`), verifies all 11 required nodes via `GET /object_info`, and transitions `active.json` to **`ready`**.
  4. **Cell 4 — Live No-Tunnel GCS FIFO Worker Loop, ComfyUI WebSocket Progress, `/interrupt` Cancel & Clean Unassign:** Polls `image_studio/session/control.json` and `image_studio/inbox/` every `1.5s`, claims oldest waiting job via OCC CAS, stages references (routing RGBA refs through `JoinImageWithAlpha`), submits ComfyUI workflow graph, streams WebSocket step progress to `job.json`, honors `cancel_requested` via `POST /interrupt`, uploads lossless output PNG(s) + metadata atomically to GCS, deletes `inbox/<job_id>.json`, cleans per-job ComfyUI temp files, and on shutdown / idle timeout / soft limit / supersede terminates the ComfyUI subprocess cleanly, writes `active.json` `offline` (`unassign_invoked: true`), prints `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:...`, and executes `google.colab.runtime.unassign()`.

### 4.4 `platodoom films` Image Studio UI Refinements (Utility-Only per FS-034)
- **Top Session Bar:** Displays live `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)` telemetry pill and adds a compact `Weights` selector (`BF16` default / `INT8` / `Auto`) beside `Idle Timeout` when offline.
- **Prompt Composer:**
  - Compact segmented mode switch: **`Compiled (Qwen 2.1)`** *(default)* | **`Raw / Verbatim`**.
  - When `Compiled`: shows a **`Compile Prompt`** button (plus compiler backend badge `Local agy` / `Gemini`), and once compiled reveals an **editable Compiled Prompt preview textarea** + recommended ratio chip (if any), allowing the operator to inspect or tweak the exact prompt sent to ComfyUI before clicking **`Generate Image` / `Run Edit`**.
  - **Live Inline Syntax Lint Bar:** Runs continuously as the operator types or attaches/reorders references; immediately highlights typos like `<image 1>` or out-of-range `<image4>` with a **1-click `Fix Tags`** button.
- **Collapsible Advanced Drawer:**
  - `Condition Image Resolution`: **`1024 px (Default)`**, **`Native (0 — No Upscale)`**, **`1536 px`**, **`2048 px`** (no artificial lock when `N >= 4`!).
  - `KV Cache Device`: **`Auto (VRAM + RAM Spill)`** *(default)*, **`GPU Only`**, **`System RAM`**, **`Off (Recompute)`**.
  - `KV Cache Precision`: **`Lossless (BF16)`** *(default)*, **`INT8 (Half Size)`**.
- **Output Gallery Cards:** Retain existing prompt preview, badges, lightbox, `Edit This Image` (loads raw prompt or clean edit composer with output in `<image1>`), `Add as Reference`, `Save to Reference Library`, `Download PNG`, and `Delete Job`; add a compact collapsible toggle on compiled jobs to inspect both the **Raw Prompt** and the **Compiled Prompt** actually rendered.

---

## 5. Operational & Performance Budgets

### 5.1 Colab Hardware, Storage & Memory Budgets (ComfyUI Dynamic VRAM + `QwenImage21Cache`)

| Colab GPU Tier | Weight Profile | ComfyUI VRAM Mode | Static Disk Needed (NVMe Gate) | Host RAM Gate | Peak VRAM Behavior |
|---|---|---|---|---|---|
| **NVIDIA L4 (22.03 GiB VRAM, ~53 GiB High-RAM)** | `bf16` (`30.21 GiB`) | Default Dynamic VRAM + `QwenImage21Cache(device="auto")` | `>= 45.0 GiB` free | `>= 48.0 GiB` | ComfyUI dynamically streams layers & spills KV cache to system RAM with async prefetch; 0–10 refs at 1K/2K complete without CUDA OOM. |
| **NVIDIA L4 (22.03 GiB VRAM, ~53 GiB High-RAM)** | `int8_convrot` (`16.10 GiB`, only when CUDA 13 + `comfy-kitchen` verified) | Default Dynamic VRAM + `QwenImage21Cache(device="auto")` | `>= 26.0 GiB` free | `>= 28.0 GiB` | ~2× faster download & lower RAM pressure (`~16 GiB` weights). |
| **NVIDIA A100 40GB (~39.5 GiB VRAM, 83.5 GiB High-RAM)** | `bf16` (`30.21 GiB`) | Default Dynamic VRAM + `QwenImage21Cache(device="auto")` | `>= 45.0 GiB` free | `>= 48.0 GiB` | Fast layer residency + automatic RAM spill for heavy 6–10 ref KV caches (fixing FS-037's 40.2 GiB 10-ref A100-40GB OOM). |
| **NVIDIA A100 80GB (~79.2 GiB VRAM, 167 GiB High-RAM)** | `bf16` (`30.21 GiB`) | `--highvram` + `QwenImage21Cache(device="auto")` | `>= 45.0 GiB` free | `>= 48.0 GiB` | Full resident BF16 weights + full GPU KV cache; maximum throughput. |
| **NVIDIA T4 (15–16 GiB VRAM) or Low-RAM VM** | Any | **Blocked at Cell 1** | N/A | N/A | Hard fail fast (`INSUFFICIENT_GPU_VRAM` / `INSUFFICIENT_HOST_RAM`) before downloading weights. |

### 5.2 Latency, Throughput & Resource Hygiene Budgets
- **Local `platodoom films` Server Cold Boot:** `<= 500 ms` (zero eager heavy imports of `PIL`, `numpy`, `torch`, `selenium`, or `google.*` at module import time).
- **Deterministic Syntax Linter (`POST /api/image-studio/lint-prompt`):** `<= 5 ms` P99 (pure stdlib regex/parsing, zero network/disk I/O).
- **Raw / Verbatim Job Enqueue (`POST /api/image-studio/jobs`, `prompt_mode="raw"`):** `<= 50 ms` local validation overhead plus bounded GCS reference `HEAD` + 2 JSON PUTs (`job.json`, `inbox/<id>.json`).
- **Local Multimodal Prompt Compilation (`POST /api/image-studio/compile-prompt`):**
  - Reference download & downscale staging (`<= 1024×1024` per ref, max 10 refs): bounded concurrency (`<= 4` threads), `0o700` temp dir, strictly cleaned up in `try/finally` (`0` leaked files on success, timeout, or exception).
  - Compiler invocation timeout: hard ceiling **`60s`** (typical `3–12s` for `agy-local` or `gemini`), with at most **1** bounded repair retry inside the same request budget if post-compile syntax validation catches a rule violation.
- **Colab Boot-to-Ready Envelope:**
  - Cold VM (`bf16`, `30.21 GiB` via `hf_transfer` + ComfyUI install): `~3–6 minutes`; `int8_convrot` (`16.10 GiB`): `~2–4 minutes`.
  - Warm VM re-run (cached NVMe weights + existing `/content/ComfyUI`): `<= 45 seconds` to `ready`.
- **Progress & Heartbeat Cadence:**
  - Worker heartbeat (`active.json`): every `5.0s` (background thread unaffected by blocking ComfyUI calls; stale threshold `45.0s`).
  - Job step telemetry (`job.json`): synced from ComfyUI WebSocket at step 1, final step, every 4 steps, or `>= 2.0s` intervals.
  - Cancel / Shutdown response latency: `<= 3.0s` from `POST /cancel` or `POST /shutdown` to ComfyUI `POST /interrupt`.

---

## 6. Edge Cases, Failure Modes & Deterministic Recovery

1. **Transparent RGBA PNG Reference Uploaded to ComfyUI:**
   - *Risk:* ComfyUI's `LoadImage` strips the 4th alpha channel into `MASK`, causing `TextEncodeQwenImage21` to receive RGB instead of RGBA.
   - *Required Behavior:* Whenever an attached reference image has `has_alpha == true`, the worker MUST wire `LoadImage` → `JoinImageWithAlpha` → `TextEncodeQwenImage21.images.image_k` and verify 4-channel output PNG preservation via `SaveImage`.
2. **Small Reference Images Upscaled Unnecessarily:**
   - *Risk:* A `224×368` reference resized at `condition_resolution = 1024` inflates `12.7×` in pixel area (`800×1312`).
   - *Required Behavior:* Operators can select `condition_resolution = 0` (`Native — No Upscale`), which `TextEncodeQwenImage21` rounds cleanly to a multiple of `32` (`224×384`) without inflating tokens or degrading crisp small screenshots.
3. **Explicit `int8_convrot` Requested on CUDA `< 13.0` Colab VM:**
   - *Risk:* `comfy/quant_ops.py` disables `comfy-kitchen` CUDA backend when `torch.version.cuda < (13, 0)`.
   - *Required Behavior:* Cell 2 empirically probes `comfy-kitchen` CUDA availability before downloading weights. If `WEIGHT_PRECISION == "int8_convrot"` and CUDA kernels are unavailable, fail fast with `QUANT_KERNEL_UNAVAILABLE` and record `state = "error"` in `active.json`; if `WEIGHT_PRECISION == "auto"`, deterministically resolve to `"bf16"` and log the exact reason.
4. **Spaced or Out-of-Range Tags (`<image 1>`, `Picture 1`, `<image5>` with 3 refs):**
   - *Required Behavior:* Caught instantaneously by the deterministic syntax linter (`SPACED_IMAGE_TAG`, `OUT_OF_RANGE_IMAGE_TAG`). In Compiled mode, invalid/out-of-range tags trigger bounded 1-retry repair or fail fast (`INVALID_COMPILED_PROMPT`); in Raw mode, UI warns inline with 1-click `Fix Tags` while blocking out-of-range tag typos from silently passing unflagged.
5. **Compiler Unavailable, Unauthenticated, or Timed Out:**
   - *Required Behavior:* `POST /api/image-studio/compile-prompt` (and `POST /api/image-studio/jobs` with `auto_compile=true`) fails fast with HTTP `503` (`AGY_UNAVAILABLE` / `GEMINI_NOT_CONFIGURED`), `504` (`PROMPT_COMPILE_TIMEOUT`), or `502` (`PROMPT_COMPILE_FAILED`), surfacing an actionable suggestion to fix auth or explicitly switch to **`Raw / Verbatim`** mode — NEVER silently falling back to an uncompiled prompt.
6. **Stale / Crashed ComfyUI Process or Transient Job Execution Error:**
   - *Required Behavior:* On a job-level ComfyUI `execution_error`, record the exact node and error in `job.json` (`status = "failed"`), delete `inbox/<job_id>.json`, invoke `POST /free` to reclaim GPU memory, purge per-job `input/`/`output/` files, and return the worker cleanly to `ready`. If the ComfyUI process itself has exited (`poll() is not None`), mark `active.json` `state = "error"` (`COMFYUI_PROCESS_CRASHED`), stop heartbeat, emit receipt, and invoke `runtime.unassign()`.
7. **Mid-Step Cancel vs. Remote Shutdown / Idle Timeout / Session Superseded:**
   - *Required Behavior:* Cancel interrupts only the active ComfyUI prompt (`POST /interrupt`), marks the job `cancelled`, leaves ComfyUI warm (`ready`). Remote shutdown / idle timeout / soft limit / superseded interrupts any active prompt, marks an in-flight job `cancelled`, terminates the ComfyUI child process cleanly (`SIGTERM` → bounded wait → `SIGKILL`), updates `active.json` to `offline` (`unassign_invoked: true`), prints `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:...`, and calls `google.colab.runtime.unassign()`.
8. **Backward Compatibility with Historical FS-037 Jobs in GCS:**
   - *Required Behavior:* Previously completed or failed FS-037 `job.json` records (which lack `raw_prompt`, `compiled_prompt`, `prompt_mode`, `kv_cache_device`, `kv_cache_dtype`) MUST continue rendering cleanly in the Output Gallery, supporting `Edit This Image`, `Add as Reference`, `Save to Reference Library`, `Download PNG`, and `Delete Job` with zero schema crash.

---

## 7. Measurable Acceptance Criteria (`{correct required outputs}`)

A coding assistant implementation is considered `{sufficient}` and complete ONLY when ALL of the following objectively measurable outcomes pass — verified via automated contract tests **AND** live runtime execution against real GCS + a real Google Colab GPU runtime:

### 7.1 Automated Contract & Structural Verification
1. **Cold Import & Linter Latency:**
   - Importing `platodoom.image_studio` and booting `platodoom films --no-open --json` completes in `<= 500 ms` with zero eager imports of `torch`, `PIL`, `numpy`, or `selenium`.
   - `POST /api/image-studio/lint-prompt` completes in `<= 5 ms` and deterministically detects `SPACED_IMAGE_TAG` (`<image 1>` → suggests `<image1>`), `OUT_OF_RANGE_IMAGE_TAG`, `UNREFERENCED_MULTI_REF_SLOTS`, `SINGLE_EDIT_EXPLICIT_TAG`, and `RATIO_OR_RES_IN_PROMPT`.
2. **Zero Custom Multi-Ref VRAM Clamp & Schema Extensions:**
   - `POST /api/image-studio/jobs` accepts `condition_resolution = 0` (native size) and `condition_resolution = 2048` with `4..10` references without raising `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, while still rejecting invalid dimensions (non-multiple-of-32, `< 512`, `> 2752`, area `> 4,300,800`), `> 10` references, invalid CFG pairing, and invalid `kv_cache_device`/`kv_cache_dtype`.
   - `POST /api/image-studio/session/boot` stamps all 6 `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`, `WEIGHT_PRECISION`) cleanly into an in-memory copy of `notebooks/Qwen_Image_2_1_Studio.ipynb` with zero hardcoded secrets.
3. **Authoritative Prompt Compiler Contracts:**
   - T2I (`N = 0`) compilation outputs declarative present-tense English prose with zero commands/buzzwords/ratio leaks and `ratio_follow == ""`.
   - Single-Edit (`N = 1`) compilation outputs a single-paragraph (`\n`-free) imperative edit with **no `<image1>` tag** and mutually exclusive `wh_ratio` / `ratio_follow`.
   - Multi-Ref (`N = 2..10`) compilation outputs a single-paragraph edit using strictly zero-space `<image1>`..`<imageN>` tags with zero out-of-range tags; malformed compiler output triggers bounded 1-retry repair and fails fast (`502 INVALID_COMPILED_PROMPT`) if still broken.
   - Compiler temp staging directory (`0o700`) contains zero leftover files after both successful and failing compilations.
4. **ComfyUI Graph & RGBA Wiring Contract:**
   - Generated ComfyUI API prompt JSON wires `UNETLoader` → `QwenImage21Cache(device, dtype)` → `KSampler`, `CLIPLoader(type="qwen_image")` + `VAELoader` → `TextEncodeQwenImage21`, NEVER uses `TextEncodeQwenImageEdit` / `TextEncodeQwenImageEditPlus`, and inserts `JoinImageWithAlpha` between `LoadImage` and `TextEncodeQwenImage21` for every reference with `has_alpha == true`.
5. **Non-Regression:**
   - All existing FS-037 gallery/promotion/cancel/delete/stale-reconcile tests, MiniMax-H3 channel/compiler tests, `wipe-videos` preservation tests, and historical FS-037 `job.json` rendering remain 100% green.

### 7.2 Mandatory Live End-to-End Runtime Verification (Real GCS + Real Colab GPU)
1. **Exact Regression Reproduction on NVIDIA L4 (22.03 GiB VRAM, ~53 GiB RAM):**
   - Boot `notebooks/Qwen_Image_2_1_Studio.ipynb` on an **NVIDIA L4** (`bf16`, `QwenImage21Cache device="auto"`).
   - Verify Cell 3 `/object_info` probe confirms all 11 ComfyUI nodes and `active.json` reaches `state = "ready"` (`backend = "comfyui"`, `precision = "bf16"`, `execution_mode = "comfyui_dynamic_vram"`).
   - Submit the exact **3-reference multi-image edit** scenario that previously crashed with `CUDA_OOM` at `21.76 GiB / 22.03 GiB` (including a small `224×368` RGBA screenshot), compiled via `POST /api/image-studio/compile-prompt` (confirming exact `<image1>`, `<image2>`, `<image3>` zero-space tags).
   - **Required Output:** Job streams live WebSocket step progress (`step_current` advancing `1..40`) to `job.json`, completes with `status = "completed"` and **zero `CUDA_OOM`**, uploads a valid lossless PNG to `gs://<bucket>/image_studio/jobs/<job_id>/outputs/out_01.png`, and returns the worker to `ready`.
2. **RGBA Transparent Roundtrip:**
   - Generate a transparent PNG (`transparent_background = true`) → verify `has_alpha == true` in GCS metadata & PNG IHDR/bands; then click **`Edit This Image`** to pass that transparent PNG back as `<image1>` → verify `JoinImageWithAlpha` preserves 4-channel RGBA input and output without flattening transparency.
3. **Mid-Step Cancellation & Clean Shutdown:**
   - Cancel an in-flight job mid-sampling → verify ComfyUI `/interrupt` aborts within `<= 3s`, `job.json` commits `status = "cancelled"`, and a follow-up job succeeds immediately on the same warm ComfyUI server.
   - Click **`Shut Down GPU`** → verify ComfyUI terminates cleanly, `active.json` commits `state = "offline"` (`unassign_invoked = true`, `stop_reason = "user_shutdown"`), `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` is emitted, and `google.colab.runtime.unassign()` releases the GPU.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-040 Part 1 of 2 (`Qwen/Qwen-Image-2.1` Native ComfyUI Worker Cutover, `WEIGHT_PRECISION` Staging & Zero-Custom-VRAM-Math `image_studio.py` Schema Evolution)

**Run ID:** `20261226T212728-511-6c2c`  
**Authoritative Spec:** `functional_specification_040.md` (§1, §2, §4.1, §4.3, §5.1, ComfyUI/notebook/GCS rows of §6, §7.1 #1–#2/#4–#5, §7.2 backend contracts ONLY)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Primary-Source Research Reference:** `docs/qwen_image_2_1_prompt_syntax_research.md` (plus live empirical verification against `Comfy-Org/ComfyUI` `master`, `Comfy-Org/workflow_templates` `main`, and Hugging Face `Comfy-Org/Qwen-Image-2.1` tree API).

> **PART 1 SCOPE BOUNDARY (LOCKED BY BLACKBOARD `seq=#1`):**
> - **IN SCOPE (Part 1):**
>   1. `notebooks/Qwen_Image_2_1_Studio.ipynb` (replace `diffusers` `QwenImage21Pipeline` engine in Cells 2–4 with native headless ComfyUI `127.0.0.1:8188`, `Comfy-Org/Qwen-Image-2.1` weights, empirical `comfy-kitchen` CUDA >= 13 kernel gate, `TextEncodeQwenImage21`, `QwenImage21Cache`, `JoinImageWithAlpha`, WebSocket step progress, `/interrupt` cancel, `/free` OOM self-healing, and update Cell 1 hardware gates + `WEIGHT_PRECISION` `@param` + `active.json` fields while preserving Cell 1 GCS backbone/fencing/heartbeat/receipt/unassign).
>   2. `platodoom/films_colab.py` (wire optional `precision` / `WEIGHT_PRECISION` (`bf16` | `int8_convrot` | `auto`) validation and stamping into Image Studio staging & launch helpers without touching MiniMax states or `films_image_studio` isolation).
>   3. `platodoom/image_studio.py` (retire `MULTI_REF_COND_RES_THRESHOLD` / `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, add `condition_resolution=0` native size, add `kv_cache_device`/`kv_cache_dtype` + legacy `use_kv_cache` mapping, add §4.1 `job.json` schema fields, wire optional `precision` into `ImageStudioGCSStore.boot_session`, maintain 100% backward compatibility with historical FS-037 GCS records and untouched `platodoom/films.py` callers, preserve `<= 500 ms` cold import).
>   4. Automated verification tests (`tests/test_fs037_part1_image_studio_engine.py`, targeted update to `tests/test_fs037_part2_films_api_and_ui.py:710-718`, plus any new FS-040 Part 1 contract tests).
> - **STRICTLY DEFERRED TO PART 2 (`scan-plan-implement-fs040-part2.mts`):**
>   - `functional_specification_040.md` §3, §4.2 (`/api/image-studio/compile-prompt`, `/api/image-studio/lint-prompt`, `boot` precision route wiring), §4.4 (`platodoom/films.py` UI controls).
>   - Do **NOT** create `platodoom/image_prompt_compiler.py`.
>   - Do **NOT** edit `platodoom/films.py`, `platodoom/session.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/repl.py`, `platodoom/cli.py`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, or `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Relevant Repository Files & Roles
| File | Lines | Role in Image Studio Pipeline | Part 1 Status |
|---|---:|---|---|
| `notebooks/Qwen_Image_2_1_Studio.ipynb` | 1,921 (5 cells: 1 md + 4 code) | Tracked Colab GPU worker notebook (`A100` / High-RAM metadata). Currently runs `diffusers` `QwenImage21Pipeline` with whole-model CPU offload + GPU-only KV cache. | **MODIFY (Engine Cutover)** |
| `platodoom/image_studio.py` | 1,642 | Pure-stdlib domain validation (`validate_job_request`, dimension math, alpha detection) and `ImageStudioGCSStore` orchestrator for `gs://<bucket>/image_studio/`. Cold import `< 500 ms`. | **MODIFY (Schema & Zero-VRAM-Clamp Evolution)** |
| `platodoom/films_colab.py` | 5,272 (Image Studio block: L4128–L5272; shared helpers: L955–L1005) | In-memory `@param` notebook stamping, secret leak guard, `0o600` local + GCS + Drive launcher shell staging, and isolated `films_image_studio` Selenium Auto-Run monitor. | **MODIFY (Add `WEIGHT_PRECISION` Stamping)** |
| `platodoom/films.py` | 23,744 (Image Studio routes: L22775–L23035; UI JS: L18085–L18160, L19060–L19150) | Upstream caller of `ImageStudioGCSStore` and `films_colab` helpers for `platodoom films image` loopback API & UI. | **READ-ONLY IN PART 1** (callers MUST NOT break!) |
| `platodoom/gcs_storage.py` | 3,700+ (L60, L3688–L3699) | `{GCS Single Source of Truth}` client (`FilmsGCSStore`), `CANONICAL_GCS_PREFIXES` (includes `"image_studio/"`), and `wipe_all_generated_videos` (preserves `"image_studio/"` and `"refs/"`). | **READ-ONLY (Preserved)** |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | 2,514 (6 cells) | Proven headless ComfyUI Colab reference implementation: ComfyUI clone/reuse, `probe_minimax_quant_kernels`, `hf_hub_download` retry with `HF_HUB_DISABLE_XET=1`, `127.0.0.1:8188` startup + `/object_info/<node>` verification, `input/` staging, `/prompt` + `/history`. | **READ-ONLY REFERENCE** |
| `platodoom/bundle.py` & `bin/platodoom.mjs` & `package.json` | 179-entry manifest | Already include `platodoom/image_studio.py` and `notebooks/Qwen_Image_2_1_Studio.ipynb`. No new runtime files are added in Part 1, so the 179-entry manifest stays intact. | **READ-ONLY (Preserved)** |
| `tests/test_fs037_part1_image_studio_engine.py` | 1,583 | Unit & loopback-GCS integration suite for `image_studio.py`, `films_colab.py`, and simulated execution of `Qwen_Image_2_1_Studio.ipynb` Cells 1–4. | **MODIFY (Update to FS-040 Contracts)** |
| `tests/test_fs037_part2_films_api_and_ui.py` | 953 | Loopback HTTP API & UI verification suite for `platodoom/films.py` `/api/image-studio/*`. Contains **1 broken assertion** at L710–L718 (`CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`). | **TARGETED TEST UPDATE (L710–L718)** |

### 1.2 Local Python Test Runtime Discovery
- `/opt/homebrew/bin/python3` (Python 3.14) runs `tests/test_fs037_part1_image_studio_engine.py` cleanly (pure stdlib) but lacks `pydantic` needed to import `platodoom.session` in `tests/test_fs037_part2_films_api_and_ui.py`.
- `/opt/homebrew/opt/python@3.13/bin/python3.13` (also backing `/opt/homebrew/bin/pytest`) has all dependencies installed: baseline run of BOTH `tests/test_fs037_part1_image_studio_engine.py` and `tests/test_fs037_part2_films_api_and_ui.py` passed **28/28 tests in 10.65s**.

---

## 2. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 2.1 GCS Namespace (`gs://<bucket>/image_studio/`)
All control-plane state flows strictly through GCS JSON objects with `Cache-Control: no-cache, max-age=0` and linearizable OCC CAS (`ifGenerationMatch`) — **zero tunnels (`ngrok`/`cloudflared`) and zero Google Drive media mounts**:
- `image_studio/session/active.json` — Live session state, hardware telemetry, 5s fenced heartbeat (`session_id` + `worker_token`), active job pointer, and shutdown receipt state.
- `image_studio/session/control.json` — Remote shutdown command (`{"session_id": "<sid>|*", "action": "shutdown", "requested_at": "<iso>"}`).
- `image_studio/uploads/<upload_id>/<filename>` — Lossless PNG/JPEG/WebP studio uploads (`<= 25 MiB`) with GCS custom metadata (`platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_format`).
- `image_studio/jobs/<job_id>/job.json` — Authoritative job manifest, parameters, live step progress, outputs metadata, timings, and errors. Written **FIRST** (`ifGenerationMatch=0`).
- `image_studio/jobs/<job_id>/outputs/out_<NN>.png` — Lossless output PNGs (RGB or 4-channel RGBA) with GCS custom metadata (`platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_seed_used`).
- `image_studio/inbox/<job_id>.json` — Lightweight FIFO queue pointer (`{"job_id", "job_object_path", "created_at"}`). Written **SECOND** after `job.json`, deleted **LAST** after job completion/cancellation/failure.
- `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb` — Stamped notebook backup copy (`application/x-ipynb+json`).
- `refs/{people,scenes,assets/<sub_folder>,styles}/<file>.png` — Reference Library target for server-side GCS `rewriteTo` output promotion (zero local download; preserved by `delete_job` and `wipe_all_generated_videos`).

### 2.2 Current End-to-End Lifecycle Dataflow
1. **Session Boot (`POST /api/image-studio/session/boot` → `ImageStudioGCSStore.boot_session` → `films_colab.launch_image_studio_on_colab`):**
   - Validates `idle_timeout_min` (`5..180`, default `30`), `session_soft_limit_sec` (`60..86400`, default `28800`), and *(NEW in Part 1)* `precision` (`bf16` | `int8_convrot` | `auto`, default `bf16`).
   - Loads tracked `notebooks/Qwen_Image_2_1_Studio.ipynb` into memory without mutating disk, stamps `@param` lines via `_stamp_param_line()`, runs `_assert_notebook_has_no_hardcoded_secrets()`, preserves `accelerator="GPU"`, `colab.gpuType="A100"`, `colab.machine_shape="hm"`.
   - Atomically writes `0o600` local copy under `<PLATODOOM_HOME>/staged_notebooks/image_studio/Qwen_Image_2_1_Studio.ipynb` and uploads backup to `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb`.
   - `mode="open_tab"`: syncs ONLY the lightweight `.ipynb` shell to Google Drive `PLATODOOM_COLAB_LAUNCHERS/` via `sync_notebook_shell_to_drive()` (failing fast with HTTP `401 DRIVE_AUTH_REQUIRED` + `download_url`, never `#create=true`).
   - `mode="autorun"`: launches isolated Selenium worker (`session_slug="films_image_studio"`, `_IMAGE_STUDIO_AUTORUN_LOCK`/`_IMAGE_STUDIO_AUTORUN_STATE` — completely isolated from MiniMax `_AUTORUN_STATE` and `_BATCH_AUTORUN_STATE`). Checks `codeCells >= 4` during hydration, triggers `Run All`, polls DOM with **Receipt-First Unassign Handling** (`PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:{...}` checked BEFORE `dialogErrors`).
2. **Job Creation (`POST /api/image-studio/jobs` → `ImageStudioGCSStore.create_job`):**
   - Runs fast in-memory validation (`_validate_non_reference_fields`, `validate_explicit_dimensions`, `_normalize_single_reference_record`) before GCS RTTs.
   - Verifies `0..10` references exist in GCS (`head_object` + fallback byte inspection up to 25 MiB for legacy `refs/` lacking custom metadata) to populate `(width, height, has_alpha)`.
   - Resolves explicit multiple-of-32 `(width, height)` (`[512, 2752]`, area `<= 4,300,800`), formats `effective_prompt` via `format_rgba_effective_prompt(prompt, transparent_background)`.
   - Writes `image_studio/jobs/<job_id>/job.json` FIRST, then `image_studio/inbox/<job_id>.json` SECOND.
3. **Colab Worker Execution (`notebooks/Qwen_Image_2_1_Studio.ipynb` — Cells 1–4):**
   - **Cell 1 (Preserved Backbone + Updated Gates):** Connects `HeadlessGCSColabClient`, detects GPU/RAM/NVMe, runs fail-fast hardware gates (recording `state="error"` in `active.json` on failure), claims `active.json`, starts 5s fenced `SessionHeartbeatThread`.
   - **Cells 2–4 (CURRENTLY BROKEN `diffusers` BACKEND — TO BE REPLACED WITH NATIVE COMFYUI):**
     - Currently installs `diffusers` `QwenImage21Pipeline` (Cell 2), downloads 33.2 GB HF diffusers repo and calls `pipe.enable_model_cpu_offload()` + `pipe.vae.enable_tiling()` (Cell 3), and calls `pipe(**call_kwargs)` with GPU-pinned `use_kv_cache=True` and `callback_on_step_end` (Cell 4).
     - **Root-Cause Failure:** Deterministically OOMs on L4 22.03 GiB at Step 0 with 3 references (`13.25 GiB` pinned DiT + `1.26 GiB` stranded VAE + `6.06 GiB` GPU-only prefix KV cache + `1.92 GiB` allocator fragmentation = `21.76 / 22.03 GiB`).
   - **FS-040 Part 1 Target Flow (Cells 2–4):**
     - **Cell 2:** Clones/verifies `/content/ComfyUI` (`nodes_qwen.py` + `qwen_image21.py`), installs requirements (`huggingface_hub[hf_transfer]`, `websocket-client`, `Pillow`), runs empirical `comfy-kitchen` CUDA >= 13 kernel probe (`probe_qwen_quant_kernels`), resolves `WEIGHT_PRECISION` (`bf16` | `int8_convrot` | `auto`), fails fast with `QUANT_KERNEL_UNAVAILABLE` if explicit `int8_convrot` lacks CUDA kernels, and re-validates RAM/NVMe for resolved precision.
     - **Cell 3:** Downloads ONLY the 3 official `Comfy-Org/Qwen-Image-2.1` safetensors files into `/content/ComfyUI/models/` with warm NVMe cache skip, exports `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, launches headless `main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch` (adding `--highvram` ONLY when VRAM `>= 70.0 GiB`), verifies all 11 required nodes via `GET /object_info`, transitions `active.json` to `ready`.
     - **Cell 4:** Polls `control.json` and `inbox/` every 1.5s, claims oldest `queued` job via OCC CAS, downloads references to content-addressed cache (`gcs.download_cached`), stages into `/content/ComfyUI/input/`, wires `JoinImageWithAlpha` for RGBA refs into `TextEncodeQwenImage21` (`images.image_1..N`), connects `QwenImage21Cache(device, dtype)`, streams live WebSocket (`ws://127.0.0.1:8188/ws?clientId=...`) progress to `job.json`, honors mid-step `cancel_requested`/shutdown/supersede via `POST /interrupt` + `POST /queue`, recovers from job-level `execution_error` / OOM via `POST /free`, detects crashed ComfyUI via `proc.poll()`, uploads lossless PNGs + custom metadata to GCS, cleans per-job `input/`/`output/` files, and on exit terminates ComfyUI subprocess cleanly, updates `active.json` `offline`, emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:...`, and calls `google.colab.runtime.unassign()`.
4. **Status, Staleness, Cancel, Promote, Delete (Preserved in `ImageStudioGCSStore`):**
   - `get_session_status()` detects `> 45.0s` stale heartbeats, reconciles stuck `running` jobs claimed by the dead session to `failed` (`WORKER_LOST`), and deletes stale inbox pointers.
   - `cancel_job()` cancels `queued` immediately or sets `cancel_requested=True` on `running` (409 on terminal).
   - `promote_output_to_reference_library()` executes zero-download server-side `rewriteTo` into `refs/...`.
   - `delete_job()` removes inbox + objects strictly under `image_studio/jobs/<job_id>/`, never touching `refs/` or `uploads/`.

---

## 3. Existing Modules & Functions to Reuse / Extend

### 3.1 `platodoom/image_studio.py`
| Symbol & Location | Current Signature / Value | Reuse / Extend Notes |
|---|---|---|
| `VALID_CONDITION_RESOLUTIONS` (L86) | `(1024, 1536, 2048)` | Extend to `(0, 1024, 1536, 2048)` (`0` = native size, no upscale). |
| `MULTI_REF_COND_RES_THRESHOLD` (L88) | `4` | **RETIRE** (remove clamp enforcement in `_validate_non_reference_fields` L629–L635). |
| `detect_image_has_alpha(data, fmt)` (L144) | Pure-stdlib PNG IHDR/tRNS + WebP VP8X/VP8L detector | Reuse intact; also mirrors lightweight PNG IHDR/tRNS inspection needed in notebook Cell 4. |
| `inspect_studio_image_payload(data, filename, *, max_bytes=MAX_UPLOAD_FILE_BYTES)` (L207) | Validates magic bytes, size `<= 25 MiB`, returns dims + `has_alpha` | Reuse intact. |
| `format_rgba_effective_prompt(prompt, transparent_background)` (L234) | Idempotent official Qwen RGBA wrapper | Reuse intact; update docstring (ComfyUI `TextEncodeQwenImage21` instead of `QwenImage21Pipeline`). |
| `compute_match_image_dimensions(src_width, src_height, resolution_tier="2k")` (L268) | Multiple-of-32 ratio math in `[512, 2752]`, `<= 4,300,800` | Reuse intact. |
| `validate_explicit_dimensions(width, height)` (L322) | Zero-clamping fail-fast dimension validator | Reuse intact. |
| `resolve_and_validate_dimensions(*, width, height, aspect_ratio_spec, resolution_tier, references)` (L363) | Resolves `(width, height, tier, spec)` | Reuse intact. |
| `_validate_non_reference_fields(payload, ref_count)` (L589) | Validates scalar job fields | **EXTEND:** remove `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`; allow `condition_resolution=0`; add `kv_cache_device` (`auto`/`gpu`/`cpu`/`off`, default `auto`) with legacy `use_kv_cache: false` -> `"off"` & `true` -> `"auto"`; add `kv_cache_dtype` (`default`/`int8`, default `default`); add `prompt_mode` (`compiled`/`raw`, default `raw`), `raw_prompt`, `compiled_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `sampler_name` (`euler`), `scheduler` (`simple`). |
| `validate_job_request(payload, *, resolved_references=None)` (L744) | Pure side-effect-free job validator | **EXTEND** return dict with all additive §4.1 fields while retaining all existing keys (including backward-compatible `prompt`, `effective_prompt`, `use_kv_cache`). |
| `ImageStudioGCSStore.boot_session(self, *, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None)` (L1016) | Calls `films_colab.launch_image_studio_on_colab(...)` | **EXTEND:** add optional `precision: str = DEFAULT_WEIGHT_PRECISION` (`"bf16"`) and forward to `launch_image_studio_on_colab(..., precision=precision)`. Default ensures untouched `platodoom/films.py:22805` keeps working! |
| `ImageStudioGCSStore.create_job(self, payload)` (L1239) | Validates, verifies refs, writes `job.json` then `inbox/<id>.json` | **EXTEND:** persist all new §4.1 fields into `job_doc`, keeping topological write order and all legacy keys intact. |
| `ImageStudioGCSStore.get_job` (L1354), `list_jobs` (L1363), `get_session_status` (L922), `request_shutdown` (L1044), `cancel_job` (L1408), `delete_job` (L1464), `promote_output_to_reference_library` (L1506), `read_media_bytes` (L1634) | Core GCS store operations | Preserve 100% intact; ensure historical FS-037 `job.json` records (missing new §4.1 keys) read cleanly without error. |

### 3.2 `platodoom/films_colab.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extend Notes |
|---|---|---|
| `_stamp_param_line(line, name, py_literal)` (L955) | Regex replaces `<NAME> = <old> #@param ...` preserving `#@param` suffix (works for both `{type:"..."}` AND `["bf16", "int8_convrot", "auto"]`!) | Reuse directly for `WEIGHT_PRECISION`. |
| `_assert_notebook_has_no_hardcoded_secrets(nb_obj, notebook_name)` (L969) | Blocks `hf_`, `AIzaSy`, `ya29.`, PEM private keys, `client_secret` | Reuse directly. |
| `validate_image_studio_session_params(*, idle_timeout_min=30, session_soft_limit_sec=28800)` (L4177) | Returns `(int, int)` | Keep return arity `(int, int)` intact so existing callers do not break; add sibling `validate_image_studio_weight_precision(precision="bf16") -> str` raising `FilmsValidationError("INVALID_PRECISION", ..., status_code=400)` (consistent with MiniMax precision validation at L1554 & L2897). |
| `build_configured_image_studio_notebook_dict(*, gcs_bucket, gcs_project_id, session_id, idle_timeout_min, session_soft_limit_sec, repo_dir, env)` (L4212) | Stamps 5 `@param` keys in memory, preserves `gpuType="A100"` & `machine_shape="hm"` | **EXTEND:** add optional `precision: str = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION` (`"bf16"`), stamp 6th `@param` key `"WEIGHT_PRECISION": json.dumps(eff_precision)` and add `"WEIGHT_PRECISION"` to `required_keys`. |
| `stage_image_studio_colab_notebook(gcs, *, session_id, idle_timeout_min, session_soft_limit_sec, sync_to_drive, drive_sync_fn, config, repo_dir, env)` (L4400) | Stages local `0o600` + GCS launcher + optional Drive shell | **EXTEND:** add optional `precision: str = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION`, forward to `build_configured_image_studio_notebook_dict`, include `"precision": eff_precision` in return dict. |
| `launch_image_studio_on_colab(gcs, *, mode, session_id, idle_timeout_min, session_soft_limit_sec, headless, config, repo_dir, env, worker_fn, drive_sync_fn)` (L5113) | Launches `open_tab` or isolated `films_image_studio` `autorun` | **EXTEND:** add optional `precision: str = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION`, validate & pass to `stage_image_studio_colab_notebook`, record `"precision": eff_precision` in `_IMAGE_STUDIO_AUTORUN_STATE`. |
| `_run_selenium_colab_image_studio_worker(...)` (L4587), `parse_image_studio_receipt_from_output` (L4526), `get_image_studio_colab_autorun_status` (L4544), `stop_image_studio_colab_autorun` (L4560), `resolve_staged_image_studio_notebook_path` (L4330) | Isolated Selenium Auto-Run monitor (`codeCells >= 4`, receipt-first unassign) | **PRESERVE 100% UNTOUCHED.** Note: notebook MUST retain exactly 4 code cells (Cells 1–4) so `code_cell_count >= 4` hydration check (L4724, L4734) continues to pass! |

### 3.3 `notebooks/Qwen_Image_2_1_Studio.ipynb` (Preserve vs. Replace)
- **Preserve in Cell 1:** `HeadlessGCSColabClient` (all auth tiers, CAS OCC, `download_cached`, `upload_file` with custom metadata), `SessionSupersededError`, `HardwareGateError`, `_CASAbort`, `_utc_iso_now`, `_parse_utc_epoch`, `detect_colab_hardware`, `SessionHeartbeatThread`, `check_shutdown_requested`, `emit_image_studio_receipt_and_unassign`, `PLATODOOM_NOTEBOOK_IMPORT_ONLY` import guard.
- **Extend in Cell 1:**
  - Add 6th `@param`: `WEIGHT_PRECISION = "bf16"  #@param ["bf16", "int8_convrot", "auto"]`
  - Update `evaluate_image_studio_hardware_gates(..., requested_precision="bf16")`:
    - VRAM `< 21.0 GiB` → `INSUFFICIENT_GPU_VRAM`
    - VRAM `>= 70.0 GiB` → `execution_mode = "comfyui_highvram"`
    - `21.0 <= VRAM < 70.0 GiB` → `execution_mode = "comfyui_dynamic_vram"`
    - Precision-aware coarse RAM & NVMe gates per §5.1:
      - `bf16`: Host RAM `>= 48.0 GiB`, NVMe free `>= 45.0 GiB`
      - `int8_convrot`: Host RAM `>= 28.0 GiB`, NVMe free `>= 26.0 GiB`
      - `auto`: Cell 1 enforces `int8_convrot` floor (`>= 28.0 GiB` RAM, `>= 26.0 GiB` NVMe) so `auto` isn't prematurely blocked on a VM where `int8_convrot` is valid, and Cell 2 re-enforces `bf16` floor (`>= 48.0 GiB` RAM, `>= 45.0 GiB` NVMe) if `auto` resolves to `bf16`!
  - Extend `claim_image_studio_session` & `record_hardware_gate_failure` payloads with §4.1 `active.json` fields: `"backend": "comfyui"`, `"precision"`, `"execution_mode"`, `"comfyui_version": ""`, `"comfy_kitchen_cuda_ready": False`.
- **Replace Cell 2 (`diffusers` install → Headless ComfyUI install + Empirical `comfy-kitchen` Kernel Gate):**
  - Modeled on `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` Cell 2, adapted for `Comfy-Org/ComfyUI` + `Qwen-Image-2.1` + `PLATODOOM_NOTEBOOK_IMPORT_ONLY` testability.
  - Verifies `/content/ComfyUI/comfy_extras/nodes_qwen.py` (contains `TextEncodeQwenImage21` & `QwenImage21Cache`) and `/content/ComfyUI/comfy/text_encoders/qwen_image21.py`.
  - Installs ComfyUI requirements + `huggingface_hub[hf_transfer]`, `hf_transfer`, `websocket-client`, `Pillow`.
  - **CRITICAL EMPIRICAL KERNEL PROBE GOTCHA (Verified from `Comfy-Org/ComfyUI/master/comfy/quant_ops.py:22-29`):**
    - `comfy/quant_ops.py` executes `ck.registry.disable("cuda")` on import whenever `torch.version.cuda is None` or `tuple(map(int, str(torch.version.cuda).split("."))) < (13,)`.
    - In the older `MiniMax_H3_Prompt_Lab_Turbo8.ipynb:76-97`, `probe_minimax_quant_kernels()` inspected `ck.list_backends()` *before* importing `comfy.quant_ops`, which risks a false-positive `cuda_avail=True` on CUDA 12.x Colab VMs!
    - **Required Fix in `Qwen_Image_2_1_Studio.ipynb` Cell 2 (`probe_qwen_quant_kernels`):**
      1. Explicitly check `torch.version.cuda` parsed tuple `>= (13, 0)` AND `sm_major >= 8`.
      2. Import `comfy.quant_ops` *first* (with `COMFY_DIR` on `sys.path`), then inspect `comfy_kitchen.list_backends()["cuda"]` confirming `available == True` and `not disabled`, plus verify `TensorWiseINT8Layout` / `int8_tensorwise` (or `quantize_per_tensor_int8` / `scaled_mm` / `apply_int8_linear`).
      3. Only set `comfy_kitchen_cuda_ready = True` when ALL checks pass.
  - **Precision Resolution (`resolve_qwen_weight_precision`):**
    - `bf16` → always `bf16`.
    - `int8_convrot` → if `not comfy_kitchen_cuda_ready`, record `state="error"` (`QUANT_KERNEL_UNAVAILABLE`) in `active.json` and fail fast before downloading!
    - `auto` → `bf16` if `gpu_vram_gb >= 70.0` or `not comfy_kitchen_cuda_ready`, else `int8_convrot`.
  - Re-verify RAM/NVMe gate for resolved precision (`48 / 45 GiB` for `bf16`, `28 / 26 GiB` for `int8_convrot`); record `state="error"` on failure.
- **Replace Cell 3 (`diffusers` download/load → Official `Comfy-Org/Qwen-Image-2.1` 3-File Download + ComfyUI `127.0.0.1:8188` Startup + 11-Node `/object_info` Probe):**
  - **Empirically Verified Exact Hugging Face Repo Paths (`Comfy-Org/Qwen-Image-2.1` tree API):**
    - `bf16` (`30.21 GiB`):
      - `diffusion_models/qwen_image_2.1_bf16.safetensors` (`13.25 GiB`)
      - `text_encoders/qwen3vl_8b_bf16.safetensors` (`16.33 GiB`)
      - `vae/qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`)
    - `int8_convrot` (`16.10 GiB`):
      - `diffusion_models/qwen_image_2.1_int8_convrot.safetensors` (`6.76 GiB`)
      - `text_encoders/qwen3vl_8b_int8_convrot.safetensors` (`8.71 GiB`)
      - `vae/qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`)
    - These relative paths mirror `/content/ComfyUI/models/` 1-to-1 (`hf_hub_download(repo_id="Comfy-Org/Qwen-Image-2.1", filename=rel_path, local_dir=comfy_models_root, token=hf_token)`).
  - Reuse `resolve_runtime_hf_token()`, `HF_HUB_DISABLE_XET="1"`, `HF_HUB_ENABLE_HF_TRANSFER="1"` with bounded resumable HTTP retry fallback and warm NVMe cache skip (checking existing files `>= min_size_bytes`).
  - Kill any stale process on port `8188`, export `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` in child env, launch `[sys.executable, f"{COMFY_DIR}/main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"]` (+ `["--highvram"]` **ONLY** when `execution_mode == "comfyui_highvram"`).
  - Poll `GET http://127.0.0.1:8188/object_info` (or `/object_info/<node>`) while checking `proc.poll() is None` until **all 11 required nodes** are confirmed:
    `UNETLoader`, `CLIPLoader`, `VAELoader`, `QwenImage21Cache`, `TextEncodeQwenImage21`, `EmptyLatentImage`, `KSampler`, `VAEDecode`, `SaveImage`, `LoadImage`, `JoinImageWithAlpha`.
  - Fail fast with `COMFYUI_STARTUP_FAILED` or `MISSING_REQUIRED_COMFY_NODES` recorded to `active.json` (`state="error"`). On success, update `active.json` to `state="ready"`.
- **Replace Cell 4 (`diffusers` loop → Native ComfyUI Graph Builder, WebSocket Progress, `/interrupt` Cancel, `/free` Recovery & Clean Subprocess Teardown):**
  - **Empirically Verified Exact ComfyUI Node Inputs/Outputs (`Comfy-Org/ComfyUI` `master` + `image_qwen_image_2_1_image_edit.json`):**
    1. `UNETLoader`: `{"unet_name": "<basename>", "weight_dtype": "default"}` → `[0] MODEL`
    2. `QwenImage21Cache`: `{"model": [unet_id, 0], "device": "<auto|gpu|cpu|off>", "dtype": "<default|int8>"}` → `[0] MODEL`
    3. `CLIPLoader`: `{"clip_name": "<basename>", "type": "qwen_image", "device": "default"}` → `[0] CLIP`
    4. `VAELoader`: `{"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}` → `[0] VAE`
    5. `LoadImage` (per ref `k = 1..N`): `{"image": "<staged_name_in_comfy_input>"}` → `[0] IMAGE` (RGB), `[1] MASK` (inverted alpha `1 - a`)
    6. `JoinImageWithAlpha` (inserted for EVERY ref with `has_alpha == True` OR detected alpha channel on staged bytes): `{"image": [load_id, 0], "alpha": [load_id, 1]}` → `[0] IMAGE` (4-channel RGBA; `nodes_compositing.py:236` applies `1.0 - alpha` to restore native alpha polarity!)
    7. `TextEncodeQwenImage21`:
       - `"clip": [clip_id, 0]`
       - `"prompt": effective_prompt`
       - `"negative_prompt": negative_prompt if cfg > 1.0 else ""`
       - `"resolution": 1024 if job.get("condition_resolution") is None else int(job["condition_resolution"])` (**CRITICAL FALSY-ZERO TRAP:** DO NOT use `int(job.get("condition_resolution") or 1024)`, which would silently corrupt `0` into `1024`!)
       - `"vae": [vae_id, 0]` (connected ONLY when `N >= 1`)
       - `"images.image_1"` .. `"images.image_N"`: `[join_or_load_id, 0]` (verified exact ComfyUI v3 `io.Autogrow` flattened key format!)
       - Outputs: `[0] positive`, `[1] negative`, `[2] latent`
    8. `EmptyLatentImage`: `{"width": int(width), "height": int(height), "batch_size": 1}` → `[0] LATENT`
    9. `KSampler`: `{"model": [cache_id, 0], "positive": [enc_id, 0], "negative": [enc_id, 1], "latent_image": [latent_id, 0], "seed": seed_used, "steps": steps, "cfg": cfg, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}` → `[0] LATENT`
    10. `VAEDecode`: `{"samples": [ksampler_id, 0], "vae": [vae_id, 0]}` → `[0] IMAGE`
    11. `SaveImage`: `{"images": [vaedecode_id, 0], "filename_prefix": f"qwen21_{job_id}_{img_idx + 1:02d}"}`
  - **NEVER** use legacy `TextEncodeQwenImageEdit` or `TextEncodeQwenImageEditPlus`.
  - **WebSocket + HTTP Control Contract:**
    - Connect `ws://127.0.0.1:8188/ws?clientId=<client_id>` (with `<= 1.0–2.0s` socket recv timeout) **before** `POST /prompt` (`{"prompt": graph, "client_id": client_id}`).
    - Process `progress` (`value`, `max`), `executing` (`node is None` matching `prompt_id`), `executed`, `execution_interrupted`, `execution_error`.
    - Sync progress to `job.json` via OCC CAS at step 1, final step, every 4 steps, or `>= 2.0s` elapsed.
    - Poll `job.json.cancel_requested`, `check_shutdown_requested`, `heartbeat.superseded_event`, and `comfy_proc.poll()` every `<= 2.0s` (including while waiting in prefill/VAE encoding).
    - On cancel/shutdown/supersede: `POST /interrupt` + `POST /queue` (`{"delete": [prompt_id]}`), commit `cancelled`, delete `inbox/<job_id>.json`, keep ComfyUI warm on cancel.
    - On `execution_error`: extract node type + exception message; classify `"out of memory"` → `CUDA_OOM`, else `COMFYUI_EXECUTION_ERROR`; commit `failed`, delete `inbox/<job_id>.json`, call `POST /free` (`{"unload_models": is_oom, "free_memory": True}`), return to `ready`.
    - On `comfy_proc.poll() is not None`: mark `active.json` `state="error"` (`COMFYUI_PROCESS_CRASHED`), fail in-flight job, exit cleanly → receipt + `runtime.unassign()`.
    - Fetch output PNG path from `GET /history/<prompt_id>` (or `executed` WS event `output.images[0]`), inspect PNG width/height/alpha losslessly, upload to `image_studio/jobs/<job_id>/outputs/out_<NN>.png` with custom metadata, clean up per-job staged `input/` & `output/` files in `finally`.
    - On worker loop exit (`finally`): terminate `comfy_proc` (`terminate()` → wait → `kill()`), stop heartbeat, emit receipt + `runtime.unassign()`.

---

## 4. Required Code Edits, Callers & Downstream Consumers (Part 1 Matrix)

### 4.1 Files to Edit in Part 1
1. **`platodoom/image_studio.py`**:
   - Update module docstring and constants: `VALID_CONDITION_RESOLUTIONS = (0, 1024, 1536, 2048)`, retire `MULTI_REF_COND_RES_THRESHOLD`, add `VALID_KV_CACHE_DEVICES`, `DEFAULT_KV_CACHE_DEVICE`, `VALID_KV_CACHE_DTYPES`, `DEFAULT_KV_CACHE_DTYPE`, `VALID_WEIGHT_PRECISIONS`, `DEFAULT_WEIGHT_PRECISION`, `VALID_PROMPT_MODES`, `DEFAULT_PROMPT_MODE`, `DEFAULT_SAMPLER_NAME`, `DEFAULT_SCHEDULER`.
   - Update `_validate_non_reference_fields`, `validate_job_request`, `ImageStudioGCSStore.boot_session`, and `ImageStudioGCSStore.create_job` per §4.1 & §7.1 #2.
   - Ensure `get_job` / `list_jobs` / `get_session_status` remain 100% backward-compatible with historical FS-037 GCS objects.
2. **`platodoom/films_colab.py`**:
   - Add `VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS = ("bf16", "int8_convrot", "auto")`, `DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION = "bf16"`, and `validate_image_studio_weight_precision(...)`.
   - Extend `build_configured_image_studio_notebook_dict`, `stage_image_studio_colab_notebook`, `launch_image_studio_on_colab`, and `_IMAGE_STUDIO_AUTORUN_STATE` to accept, validate, stamp, and report optional `precision` (`WEIGHT_PRECISION`).
3. **`notebooks/Qwen_Image_2_1_Studio.ipynb`**:
   - Update Cell 0 markdown, Cell 1 (`WEIGHT_PRECISION` `@param`, ComfyUI hardware gates, `active.json` §4.1 fields), and replace Cells 2–4 with the native ComfyUI worker engine while preserving `PLATODOOM_NOTEBOOK_IMPORT_ONLY`, 4 code cells, A100/High-RAM metadata, secret hygiene, and receipt/unassign invariants.
4. **`tests/test_fs037_part1_image_studio_engine.py`**:
   - Update superseded FS-037 assertions (`CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, `use_kv_cache=False` error, `Comfy-Org` forbidden string, `a100_80gb_resident`/`cpu_offload_vae_tiling`, `diffusers` Cell 3/4 harness) to verify the new FS-040 ComfyUI contracts, `WEIGHT_PRECISION` stamping, `condition_resolution=0`, `kv_cache_device`/`kv_cache_dtype`, empirical `comfy-kitchen` CUDA 13 gate, ComfyUI graph + `JoinImageWithAlpha` RGBA wiring, WebSocket progress, `/interrupt`, `/free` OOM recovery, `COMFYUI_PROCESS_CRASHED`, and backward compatibility with historical FS-037 `job.json` records.
5. **`tests/test_fs037_part2_films_api_and_ui.py`** *(Targeted 1-assertion update ONLY)*:
   - Line 710–718 currently asserts `POST /api/image-studio/jobs` with 4 refs + `condition_resolution=2048` returns `400 CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`. Update this assertion so the full FS-037 Part 2 suite stays 100% green after retiring the custom multi-ref VRAM clamp in Part 1!

### 4.2 Upstream Callers & Downstream Consumers Verified (Read-Only Compatibility Matrix)
| Caller / Consumer | Exact Call Site | Compatibility Invariant for Part 1 |
|---|---|---|
| `platodoom/films.py` (`POST /api/image-studio/session/boot`) | L22805–L22812 | Calls `boot_session(mode=..., idle_timeout_min=..., session_soft_limit_sec=..., headless=..., worker_fn=..., drive_sync_fn=...)` **without** `precision`. Adding optional `precision="bf16"` preserves 100% compatibility! |
| `platodoom/films.py` (`POST /api/image-studio/jobs` & UI JS) | L19096–L19102, L22934 | UI JS currently sends `use_kv_cache: true` without `kv_cache_device`, `kv_cache_dtype`, or `prompt_mode`. Defaulting `prompt_mode="raw"`, mapping `use_kv_cache=True` → `kv_cache_device="auto"`, and emitting `"use_kv_cache": True` in `job.json` preserves 100% compatibility with untouched `platodoom/films.py` and `tests/test_fs037_part2_films_api_and_ui.py:649`! |
| `platodoom/films.py` (`GET /api/image-studio/status` & UI session bar) | L18113, L22782 | Reads `sess.execution_mode`, `sess.jobs_completed`, `sess.idle_remaining_sec`, `sess.message`, `sess.error`. New values `"comfyui_dynamic_vram"` / `"comfyui_highvram"` render cleanly. |
| `platodoom/films.py` (`_enrich_image_studio_job`) | L19678–L19697 | Enriches `job["references"]` and `job["outputs"]` using `gcs_object_path`. Unchanged output schema keeps lightbox, download, and promote working identically. |
| `platodoom/gcs_storage.py` (`wipe_all_generated_videos`) | L3688–L3699 | Preserves `image_studio/` and `refs/` untouched. |
| `platodoom/bundle.py` & `bin/platodoom.mjs` & `package.json` | 179-entry manifest | No new files added to runtime bundle in Part 1; parity test in `tests/test_fs037_part1_image_studio_engine.py:1547` remains green. |

---

## 5. High-Risk Engineering Traps Identified During Discovery
1. **Python Falsy-Zero Bug on `condition_resolution = 0`:** In the prior notebook (`Qwen_Image_2_1_Studio.ipynb` Cell 4 L48), `int(job.get("condition_resolution") or 1024)` evaluated `0 or 1024 == 1024`. Both `platodoom/image_studio.py` and the new ComfyUI graph builder MUST check `is None` explicitly so `condition_resolution = 0` passes `0` cleanly to `TextEncodeQwenImage21.resolution`.
2. **`comfy/quant_ops.py` CUDA `< 13.0` Disabling Import Order:** Checking `comfy_kitchen.list_backends()` before importing `comfy.quant_ops` (or ignoring `torch.version.cuda < (13, 0)`) can falsely report INT8 kernel readiness on CUDA 12.x Colab VMs. Probe MUST enforce `torch.version.cuda >= (13, 0)` AND import `comfy.quant_ops` prior to checking `comfy_kitchen.list_backends()["cuda"]`.
3. **Alpha Polarity on `LoadImage` → `JoinImageWithAlpha`:** Confirmed directly from `Comfy-Org/ComfyUI` `comfy_extras/nodes_compositing.py:236` (`alpha = 1.0 - resize_mask(...)`): wiring `LoadImage[0]` (`IMAGE`) → `JoinImageWithAlpha.image` and `LoadImage[1]` (`MASK`) → `JoinImageWithAlpha.alpha` un-inverts the mask into genuine 4-channel RGBA without any extra `InvertMask` node.
4. **ComfyUI v3 `io.Autogrow` Input Keys:** Confirmed directly from `image_qwen_image_2_1_image_edit.json` and `nodes_qwen.py:132-139`: `TextEncodeQwenImage21` expects flattened keys `"images.image_1"` .. `"images.image_10"` in the `/prompt` API inputs dict (NOT `"image_1"` or nested `"images": {...}`).
5. **Selenium Auto-Run 4-Code-Cell Hydration Gate:** `platodoom/films_colab.py:4724` waits for `codeCells >= 4`. Keep `notebooks/Qwen_Image_2_1_Studio.ipynb` at exactly 1 markdown cell (Cell 0) + 4 code cells (Cells 1–4).
6. **Backward Compatibility of `use_kv_cache` + `kv_cache_device`:** Existing `films.py:19102` and `test_fs037_part2_films_api_and_ui.py:649` pass/assert `use_kv_cache: True`. Map omitted `kv_cache_device` + `use_kv_cache=False` → `"off"`, `use_kv_cache=True` → `"auto"`, reject contradictory combinations or non-boolean `use_kv_cache`, and always emit both `kv_cache_device` and boolean `use_kv_cache = (kv_cache_device != "off")` in `job.json`.

