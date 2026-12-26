# Implementation Blueprint (Auto-Bridged Stage 2 for FS-040 Part 1 Run `20261226T212728-511-6c2c`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_040.md`
- Primary-Source Research Notes: `docs/qwen_image_2_1_prompt_syntax_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T212728-511-6c2c/refined-specification.md`, `wayfinder/20261226T212728-511-6c2c/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T212728-511-6c2c/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-040 Part 1 of 2 (`Qwen/Qwen-Image-2.1` Native ComfyUI Worker Cutover, `WEIGHT_PRECISION` Staging & Zero-Custom-VRAM-Math `image_studio.py` Schema Evolution)

**Run ID:** `20261226T212728-511-6c2c`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; single Stage 3 implementer `architecture-implementer`)  
**Authoritative Spec:** `wayfinder/20261226T212728-511-6c2c/refined-specification.md` & `functional_specification_040.md` (§1, §2, §4.1, §4.3, §5.1, ComfyUI/notebook/GCS rows of §6, §7.1 #1–#2/#4–#5, §7.2 backend contracts)  
**Authoritative Map:** `wayfinder/20261226T212728-511-6c2c/codebase-map.md`  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Public TikTok-Style Website}`)  

---

## 1. Governance Lock, Root-Cause Physics & Strict Part 1 Scope Boundary

### 1.1 Empirical Root-Cause Resolution (Option B Native ComfyUI Mandate)
FS-037's `diffusers` `QwenImage21Pipeline` worker deterministically suffered `CUDA_OOM` at Step 0 on NVIDIA L4 (`22.03 GiB` VRAM, `52.96 GiB` host RAM) with 3 references (`21.76 / 22.03 GiB`: `13.25 GiB` whole-DiT pinning + `1.26 GiB` stranded VAE offload bug + `6.06 GiB` GPU-only prefix KV cache + `1.92 GiB` allocator fragmentation). FS-040 Part 1 eliminates all four root causes at the architecture layer:

1. **Native Dynamic VRAM Streaming (`comfy.model_management`):** Replaces `diffusers` `QwenImage21Pipeline` + `enable_model_cpu_offload()` in `notebooks/Qwen_Image_2_1_Studio.ipynb` with a headless local **ComfyUI (`127.0.0.1:8188`)** daemon loading official **`Comfy-Org/Qwen-Image-2.1`** single-file checkpoints. On `< 70.0 GiB` GPUs (L4 22 GiB, A100 40GB), ComfyUI runs in its **default dynamic VRAM mode** (NEVER `--highvram`); `--highvram` is enabled **ONLY** on `>= 70.0 GiB` GPUs (A100 80GB).
2. **Native KV-Cache Spilling & Async Prefetch (`QwenImage21Cache`):** Delegates prefix KV-cache VRAM ↔ Host RAM placement strictly to ComfyUI's native `QwenImage21Cache(device="auto", dtype="default"|"int8")`.
3. **Zero Allocator Fragmentation:** Exports `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` in the ComfyUI child subprocess environment before Python/PyTorch initializes.
4. **Zero Custom VRAM/Token Math:** Retires `MULTI_REF_COND_RES_THRESHOLD` / `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` completely from `platodoom/image_studio.py` and adds `condition_resolution = 0` (`Native Size`, avoiding `12.7×` artificial upscaling of small references such as `224×368` screenshots).

### 1.2 Strict Part 1 File Ownership & Touch Boundaries

| Category | Exact Paths | Rule |
|---|---|---|
| **Runtime Files Modified (3)** | `platodoom/image_studio.py`, `platodoom/films_colab.py`, `notebooks/Qwen_Image_2_1_Studio.ipynb` | Solely owned by `architecture-implementer` in Stage 3. Zero new runtime files added (preserves 179-entry `RUNTIME_BUNDLE_MANIFEST` parity). |
| **Test Files Added / Updated (3)** | `tests/test_fs040_part1_comfyui_worker_and_store.py` *(NEW)*, `tests/test_fs037_part1_image_studio_engine.py` *(UPDATED)*, `tests/test_fs037_part2_films_api_and_ui.py` *(TARGETED L710–L718 ONLY)* | Must all pass under `/opt/homebrew/opt/python@3.13/bin/python3.13 -m pytest` alongside unmodified `tests/test_colab_drive_notebook_sync.py`. |
| **Strictly Out-of-Scope / Untouched** | `platodoom/image_prompt_compiler.py` *(DO NOT CREATE)*, `platodoom/films.py`, `platodoom/session.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `platodoom/gcs_storage.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/*`, `/Users/diesel/desktop/mycastle` | **READ-ONLY.** All existing call sites in `platodoom/films.py` (`boot_session` without `precision`, `create_job` with `use_kv_cache: true` and no `prompt_mode`/`kv_cache_device`) MUST continue working with zero breaking changes. |

### 1.3 Governing Specification Discrepancies & Empirical Traps Resolved Up Front
Every known trap discovered during mapping and primary-source verification is locked here so `architecture-implementer` has zero ambiguity:

1. **Canonical Error Code for Invalid Precision (`INVALID_WEIGHT_PRECISION`):** `refined-specification.md` (L25) explicitly mandates HTTP `400` with error code **`INVALID_WEIGHT_PRECISION`** (superseding the informal `INVALID_PRECISION` note in `codebase-map.md` §3.2). Both `platodoom/films_colab.py` (`validate_image_studio_weight_precision`) and `platodoom/image_studio.py` (`validate_weight_precision`) MUST raise `FilmsValidationError("INVALID_WEIGHT_PRECISION", ..., status_code=400)`.
2. **Falsy-Zero Trap on `condition_resolution = 0` & `seed = 0`:** NEVER use `int(job.get("condition_resolution") or 1024)` or `int(job.get("seed") or 0)`. ALWAYS test `is None` explicitly so `condition_resolution = 0` propagates literally as integer `0` to `TextEncodeQwenImage21.resolution`.
3. **`comfy/quant_ops.py` CUDA `< 13.0` Import-Order Trap:** `Comfy-Org/ComfyUI` `comfy/quant_ops.py` disables the `comfy-kitchen` CUDA backend on module import whenever `torch.version.cuda < (13, 0)`. `probe_qwen_quant_kernels()` MUST: (a) parse `torch.version.cuda >= (13, 0)` AND `sm_major >= 8`, (b) import `comfy.quant_ops` **BEFORE** calling `comfy_kitchen.list_backends()`, and (c) require `backends["cuda"]["available"] == True` AND `not backends["cuda"].get("disabled", False)` AND verified INT8 tensorwise layout/kernel presence.
4. **Alpha Polarity on `LoadImage` → `JoinImageWithAlpha`:** `Comfy-Org/ComfyUI` `LoadImage` emits `[0] IMAGE` (RGB) and `[1] MASK` (inverted `1 - alpha`), and `comfy_extras/nodes_compositing.py` `JoinImageWithAlpha` computes `alpha = 1.0 - resize_mask(alpha)`. Wire `LoadImage[0]` → `JoinImageWithAlpha.image` and `LoadImage[1]` → `JoinImageWithAlpha.alpha` directly (NO `InvertMask` node). Trigger whenever `ref["has_alpha"] == True` OR raw staged image header inspection detects PNG color type `4`/`6`/`tRNS` or WebP alpha.
5. **ComfyUI v3 `io.Autogrow` Flattened Input Keys:** `TextEncodeQwenImage21` requires flattened `/prompt` API input keys `"images.image_1"` .. `"images.image_10"` (NOT `"image_1"` or nested `"images": {...}`). Connect `"vae": [vae_id, 0]` ONLY when `N >= 1`; omit `"vae"` and `"images.image_*"` for pure T2I (`N == 0`). NEVER use legacy `TextEncodeQwenImageEdit` or `TextEncodeQwenImageEditPlus`.
6. **Selenium Auto-Run 4-Code-Cell Hydration Gate:** `platodoom/films_colab.py:4724` waits for `codeCells >= 4`. `notebooks/Qwen_Image_2_1_Studio.ipynb` MUST preserve exact structure: **1 markdown cell (Cell 0) + 4 code cells (Cells 1–4)**.
7. **Local Test Runtime Missing `websocket-client` (`websocket`):** Verified empirically on this host (`/opt/homebrew/opt/python@3.13/bin/python3.13`: `pytest`, `PIL`, `pydantic` installed; `websocket` NOT installed). On Colab, Cell 2 installs `websocket-client`; in Cell 4, include a compact pure-stdlib RFC 6455 loopback client (`_StdlibLoopbackWSClient`) as the automatic fallback when `websocket` is unavailable (plus injectable `ws_connect_fn`). This enables real TCP HTTP + RFC 6455 WebSocket end-to-end tests in pytest with zero host package changes.
8. **Backward Compatibility of `use_kv_cache` + Untouched `platodoom/films.py`:** Untouched `films.py:19102` sends `use_kv_cache: true` without `kv_cache_device`, `kv_cache_dtype`, or `prompt_mode`; untouched `films.py:22805` calls `boot_session(...)` without `precision`. Defaulting `precision="bf16"`, `prompt_mode="raw"`, `kv_cache_device="auto"` (when `use_kv_cache` is omitted or `True`), `kv_cache_device="off"` (when `use_kv_cache=False`), and always emitting both `kv_cache_device` and `use_kv_cache = (kv_cache_device != "off")` keeps 100% compatibility.

---

## 2. System Architecture, End-to-End Dataflow & Storage Contracts

### 2.1 End-to-End Component & Dataflow Diagram

```mermaid
flowchart LR
    subgraph LocalMac["Local Control Plane (platodoom-cli — Pure Stdlib <= 500 ms Cold Boot)"]
        FilmsAPI["platodoom/films.py (READ-ONLY in Part 1)<br/>/api/image-studio/*"]
        ImgStore["platodoom/image_studio.py<br/>validate_job_request(), validate_weight_precision(),<br/>ImageStudioGCSStore"]
        ColabStage["platodoom/films_colab.py<br/>validate_image_studio_weight_precision(),<br/>build/stage/launch (6 @params + films_image_studio)"]
        FilmsAPI --> ImgStore
        ImgStore --> ColabStage
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://&lt;bucket&gt;/image_studio/)"]
        ActiveJSON["session/active.json<br/>(OCC CAS + 5s fenced heartbeat)"]
        ControlJSON["session/control.json<br/>(remote shutdown signal)"]
        JobJSON["jobs/&lt;job_id&gt;/job.json<br/>(written 1st; live progress &amp; outputs)"]
        InboxJSON["inbox/&lt;job_id&gt;.json<br/>(written 2nd; deleted last)"]
        Uploads["uploads/&lt;id&gt;/&lt;file&gt;<br/>+ refs/{people,scenes,assets,styles}/"]
        Outputs["jobs/&lt;job_id&gt;/outputs/out_NN.png<br/>(lossless RGB/RGBA PNG)"]
        LauncherNB["launchers/Qwen_Image_2_1_Studio.ipynb"]
    end

    subgraph Colab["Google Colab GPU Worker (notebooks/Qwen_Image_2_1_Studio.ipynb — 4 Code Cells)"]
        Cell1["Cell 1: HeadlessGCSColabClient,<br/>Coarse HW Gates, Session Claim, 5s Heartbeat"]
        Cell2["Cell 2: ComfyUI Clone/Verify +<br/>Empirical comfy-kitchen CUDA&gt;=13 Probe +<br/>WEIGHT_PRECISION Resolution"]
        Cell3["Cell 3: Official Comfy-Org/Qwen-Image-2.1<br/>3-File NVMe Download + Launch 127.0.0.1:8188 +<br/>11-Node /object_info Gate"]
        Cell4["Cell 4: FIFO Poll (1.5s), Graph Builder,<br/>RGBA JoinImageWithAlpha, WS Progress,<br/>/interrupt Cancel, /free Recovery, Unassign"]
        ComfyDaemon["Headless ComfyUI Daemon (127.0.0.1:8188)<br/>PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True<br/>comfy.model_management + QwenImage21Cache"]
        Cell1 --> Cell2 --> Cell3 --> Cell4
        Cell3 -- "spawn + /object_info" --> ComfyDaemon
        Cell4 <-- "WS /ws + HTTP /prompt,/interrupt,/queue,/free,/history" --> ComfyDaemon
    end

    ColabStage -- "0o600 local + GCS backup + Drive shell / Selenium" --> LauncherNB
    ImgStore -- "PUT job.json (1st), PUT inbox (2nd), CAS cancel, rewriteTo promote" --> GCS
    Cell1 <-- "OCC CAS claim &amp; 5s heartbeat" --> ActiveJSON
    Cell4 <-- "Poll control &amp; inbox, CAS progress/complete/fail/cancel" --> GCS
```

### 2.2 Backward-Compatible `{GCS Single Source of Truth}` Schema Contracts

#### A. `image_studio/session/active.json` (FS-037 Base + FS-040 §4.1 Extensions)
| Field | Type | Contract |
|---|---|---|
| `schema_version`, `session_id`, `worker_token`, `state`, `model_id`, `gpu_name`, `gpu_vram_gb`, `host_ram_gb`, `active_job_id`, `jobs_completed`, `idle_timeout_sec`, `idle_remaining_sec`, `session_soft_limit_sec`, `unassign_invoked`, `stop_reason`, `message`, `error`, `started_at`, `updated_at` | Preserved FS-037 types | 100% preserved. `state` ∈ `{"booting","downloading_model","loading_pipeline","ready","generating","shutting_down","offline","error"}`. |
| `backend` *(NEW)* | `str` | Always `"comfyui"`. |
| `precision` *(NEW)* | `str` | Initially requested precision in Cell 1 (`"bf16"`, `"int8_convrot"`, or `"auto"`), finalized in Cell 2 to concrete `"bf16"` or `"int8_convrot"` before weight download. |
| `execution_mode` *(UPDATED VALUES)* | `str` | `"comfyui_highvram"` (`gpu_vram_gb >= 70.0`) or `"comfyui_dynamic_vram"` (`21.0 <= gpu_vram_gb < 70.0`). Replaces legacy `"a100_80gb_resident"` / `"cpu_offload_vae_tiling"`. |
| `comfyui_version` *(NEW)* | `str` | Short git SHA from `git -C /content/ComfyUI rev-parse --short HEAD` (empty string `""` in Cell 1 before Cell 2 runs). |
| `comfy_kitchen_cuda_ready` *(NEW)* | `bool` | Empirical probe output from Cell 2 (`False` in Cell 1; `True` iff CUDA `>= 13.0`, SM `>= 8.0`, `comfy.quant_ops` loaded, `comfy-kitchen` CUDA backend active & not disabled, and INT8 kernels verified). |

#### B. `image_studio/jobs/<job_id>/job.json` (FS-037 Base + FS-040 §4.1 Extensions)
| Field | Type | Default / Contract | Historical FS-037 Read Normalization |
|---|---|---|---|
| `schema_version`, `job_id`, `status`, `cancel_requested`, `model_id`, `mode`, `prompt`, `effective_prompt`, `negative_prompt`, `transparent_background`, `references`, `width`, `height`, `resolution_tier`, `aspect_ratio_spec`, `num_inference_steps`, `true_cfg_scale`, `num_images_per_prompt`, `seed`, `claimed_by_session_id`, `progress`, `outputs`, `timings`, `error`, `created_at`, `started_at`, `updated_at`, `finished_at` | Preserved FS-037 types | 100% preserved. `prompt` equals `compiled_prompt` when `prompt_mode == "compiled"`, else `raw_prompt`. | Preserved untouched. |
| `condition_resolution` *(EXTENDED)* | `int` | `0`, `1024` *(default)*, `1536`, or `2048`. Zero `N >= 4` multi-ref clamp. | Legacy integer (`1024`/`1536`/`2048`) preserved. |
| `raw_prompt` *(NEW)* | `str` | Original operator prompt text before compilation. | Defaults to `doc.get("prompt", "")`. |
| `compiled_prompt` *(NEW)* | `str \| None` | Non-empty string when `prompt_mode == "compiled"`, else `None`. | Defaults to `None`. |
| `prompt_mode` *(NEW)* | `str` | `"compiled"` or `"raw"` (defaults to `"raw"` for API callers omitting it). | Defaults to `"raw"`. |
| `compiler_backend` *(NEW)* | `str \| None` | `"agy-local"`, `"gemini"`, or `None`. | Defaults to `None`. |
| `compiler_ratio_suggestion` *(NEW)* | `dict \| None` | `{"wh_ratio": str, "ratio_follow": str}` or `None`. | Defaults to `None`. |
| `syntax_warnings` *(NEW)* | `list[dict]` | List of `{"code": str, "severity": str, "message": str}` (default `[]`). | Defaults to `[]`. |
| `kv_cache_device` *(NEW)* | `str` | `"auto"` *(default)*, `"gpu"`, `"cpu"`, or `"off"`. | `"auto"` if `doc.get("use_kv_cache", True)` else `"off"`. |
| `kv_cache_dtype` *(NEW)* | `str` | `"default"` *(default, lossless BF16)* or `"int8"`. | Defaults to `"default"`. |
| `use_kv_cache` *(PRESERVED COMPAT)* | `bool` | Derived deterministically as `kv_cache_device != "off"`. | Preserved (`True`/`False`). |
| `sampler_name` *(NEW)* | `str` | `"euler"` *(default)*. | Defaults to `"euler"`. |
| `scheduler` *(NEW)* | `str` | `"simple"` *(default)*. | Defaults to `"simple"`. |

### 2.3 First-Principles Hardware, Storage & Latency Budgets

| Tier / Precision | VRAM Gate | Host RAM Gate | NVMe Free Gate | ComfyUI Flags | Disk Weights (`Comfy-Org/Qwen-Image-2.1`) |
|---|---|---|---|---|---|
| `bf16` on `< 70.0 GiB` (L4 22 GiB, A100 40GB) | `>= 21.0 GiB` | `>= 48.0 GiB` | `>= 45.0 GiB` | Default dynamic VRAM (NO `--highvram`) | `13.25 + 16.33 + 0.63 = 30.21 GiB` |
| `bf16` on `>= 70.0 GiB` (A100 80GB) | `>= 70.0 GiB` | *(GPU-resident)* | `>= 45.0 GiB` | `--highvram` | `30.21 GiB` |
| `int8_convrot` (CUDA `>= 13.0` + `comfy-kitchen` verified) | `>= 21.0 GiB` | `>= 28.0 GiB` | `>= 26.0 GiB` | Default dynamic VRAM (`--highvram` only if `>= 70 GiB`) | `6.76 + 8.71 + 0.63 = 16.10 GiB` |
| `auto` on `>= 70.0 GiB` | `>= 70.0 GiB` | *(GPU-resident)* | `>= 45.0 GiB` | Resolves to `bf16` + `--highvram` | `30.21 GiB` |
| `auto` on `21.0–69.9 GiB` | `>= 21.0 GiB` | Cell 1 `>= 28.0 GiB`; Cell 2 re-gates `>= 48.0 GiB` if resolved `bf16` | Cell 1 `>= 26.0 GiB`; Cell 2 re-gates `>= 45.0 GiB` if resolved `bf16` | Default dynamic VRAM | `16.10 GiB` if CUDA INT8 verified, else `30.21 GiB` |
| T4 (`15–16 GiB`) or Low-RAM | `< 21.0 GiB` → **BLOCKED** | Below floor → **BLOCKED** | Below floor → **BLOCKED** | Fail-fast `active.json` `state="error"` in Cell 1/2 before download | `0 GiB` downloaded |

- **Local cold import budget (`platodoom.image_studio`):** `<= 500 ms` (pure stdlib; zero eager `PIL`, `numpy`, `torch`, `selenium`, `websocket`, `google.*`).
- **Heartbeat & progress cadence:** `5.0s` background `SessionHeartbeatThread` (`45.0s` stale threshold); WebSocket progress CAS sync on step 1, final step, every 4 steps, or `>= 2.0s` elapsed; `<= 2.0s` control polling during non-sampling phases (cancel/shutdown/supersede/process crash -> `<= 3.0s` response to `POST /interrupt`).
- **Warm NVMe re-run budget:** `<= 45s` to `ready` via existing `/content/ComfyUI` + pip sentinel stamp + existing complete safetensors detection.

---

## 3. Discrete Modules, Function Responsibilities & I/O Contracts

### 3.1 Module A: `platodoom/image_studio.py`

#### A.1 Constants (Added / Modified / Retired)
- **UPDATE:** `VALID_CONDITION_RESOLUTIONS: Tuple[int, ...] = (0, 1024, 1536, 2048)`
- **RETIRE (DELETE):** `MULTI_REF_COND_RES_THRESHOLD` (must NOT exist anywhere in `image_studio.py`).
- **ADD:**
  - `VALID_KV_CACHE_DEVICES: Tuple[str, ...] = ("auto", "gpu", "cpu", "off")`
  - `DEFAULT_KV_CACHE_DEVICE: str = "auto"`
  - `VALID_KV_CACHE_DTYPES: Tuple[str, ...] = ("default", "int8")`
  - `DEFAULT_KV_CACHE_DTYPE: str = "default"`
  - `VALID_WEIGHT_PRECISIONS: Tuple[str, ...] = ("bf16", "int8_convrot", "auto")`
  - `DEFAULT_WEIGHT_PRECISION: str = "bf16"`
  - `VALID_PROMPT_MODES: Tuple[str, ...] = ("compiled", "raw")`
  - `DEFAULT_PROMPT_MODE: str = "raw"`
  - `VALID_COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "gemini")`
  - `VALID_SAMPLER_NAMES: Tuple[str, ...] = ("euler",)`
  - `DEFAULT_SAMPLER_NAME: str = "euler"`
  - `VALID_SCHEDULERS: Tuple[str, ...] = ("simple",)`
  - `DEFAULT_SCHEDULER: str = "simple"`

#### A.2 Pure Functions & Validation Contracts

| Function | Exact Signature | Responsibility & Exact I/O / Error Contract |
|---|---|---|
| `validate_weight_precision` *(NEW)* | `(precision: Any = DEFAULT_WEIGHT_PRECISION) -> str` | `None` → `"bf16"`. Non-string (incl. `bool`/`int`) or stripped lower value not in `("bf16", "int8_convrot", "auto")` → raises `FilmsValidationError("INVALID_WEIGHT_PRECISION", ..., status_code=400)`. |
| `normalize_job_record_for_read` *(NEW)* | `(doc: Mapping[str, Any]) -> Dict[str, Any]` | Non-destructively copies a `job.json` dict and populates missing FS-040 additive keys on historical FS-037 records (`raw_prompt`, `compiled_prompt`, `prompt_mode`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `kv_cache_device` derived from legacy `use_kv_cache`, `kv_cache_dtype`, `sampler_name`, `scheduler`) while preserving all stored keys intact. |
| `_validate_non_reference_fields` *(UPDATED)* | `(payload: Mapping[str, Any], ref_count: int) -> Dict[str, Any]` | Validates all scalar fields fail-fast before GCS RTTs:<br>1. `model_id`: strictly `QWEN_IMAGE_MODEL_ID` (`UNSUPPORTED_MODEL_ID` 400).<br>2. `prompt_mode`: `None` → `"raw"`; else string in `("compiled", "raw")` (`INVALID_PROMPT_MODE` 400).<br>3. Prompt fields:<br>&nbsp;&nbsp;• `prompt_mode == "raw"`: `prompt` or `raw_prompt` must supply a non-empty string (`EMPTY_PROMPT` 400); `raw_prompt` = stripped `raw_prompt` if provided else stripped `prompt`; active `prompt` = stripped `prompt` if provided else `raw_prompt`; `compiled_prompt` must be `None`/omitted (if non-string → `INVALID_COMPILED_PROMPT` 400; normalized to `None`).<br>&nbsp;&nbsp;• `prompt_mode == "compiled"`: `compiled_prompt` MUST be a non-empty string (missing/empty → `MISSING_COMPILED_PROMPT` 400; non-string → `INVALID_COMPILED_PROMPT` 400). Active `prompt = compiled_prompt`. `raw_prompt` = stripped `raw_prompt` if provided and non-empty, else stripped `payload.get("prompt")` if non-empty, else `compiled_prompt`.<br>4. `transparent_background`: strict `bool` (`INVALID_TRANSPARENT_BACKGROUND` 400); `effective_prompt = format_rgba_effective_prompt(prompt, transparent_background)`.<br>5. `compiler_backend`: `None` or `""` → `None`; else string in `("agy-local", "gemini")` (`INVALID_COMPILER_BACKEND` 400).<br>6. `compiler_ratio_suggestion`: `None` → `None`; else `Mapping` with string `wh_ratio` (default `""`) & string `ratio_follow` (default `""`) (`INVALID_COMPILER_RATIO_SUGGESTION` 400).<br>7. `syntax_warnings`: `None` → `[]`; else list/tuple of `Mapping` items each with non-empty string `code`, `severity`, `message` (`INVALID_SYNTAX_WARNINGS` 400).<br>8. `condition_resolution`: `None` → `1024`; else non-bool `int` in `(0, 1024, 1536, 2048)` (`INVALID_CONDITION_RESOLUTION` 400). **ZERO `N >= 4` multi-ref rejection!**<br>9. `num_inference_steps` (`10..60`), `true_cfg_scale` (`1.0..10.0`) + `negative_prompt` strict pairing, `num_images_per_prompt` (`1..4`), `seed` (`0..2^31-1`): unchanged fail-fast rules.<br>10. KV cache resolution:<br>&nbsp;&nbsp;• Validate `use_kv_cache` if not `None` (must be `bool`, else `INVALID_KV_CACHE_SETTING` 400).<br>&nbsp;&nbsp;• Validate `kv_cache_device` if not `None` (must be `str` in `("auto", "gpu", "cpu", "off")`, else `INVALID_KV_CACHE_DEVICE` 400).<br>&nbsp;&nbsp;• If `kv_cache_device is None`: map `use_kv_cache=False` → `"off"`, `use_kv_cache=True` or `None` → `"auto"`.<br>&nbsp;&nbsp;• If both provided and contradictory (`use_kv_cache=False` with `kv_cache_device != "off"`, OR `use_kv_cache=True` with `kv_cache_device == "off"`) → `FilmsValidationError("INVALID_KV_CACHE_SETTING", ..., status_code=400)`.<br>&nbsp;&nbsp;• Emit `kv_cache_device` AND `use_kv_cache = (kv_cache_device != "off")`.<br>&nbsp;&nbsp;• Validate `kv_cache_dtype`: `None` → `"default"`; else `str` in `("default", "int8")` (`INVALID_KV_CACHE_DTYPE` 400).<br>11. `sampler_name`: `None` → `"euler"`, must be in `VALID_SAMPLER_NAMES` (`INVALID_SAMPLER_NAME` 400); `scheduler`: `None` → `"simple"`, must be in `VALID_SCHEDULERS` (`INVALID_SCHEDULER` 400). |
| `validate_job_request` *(UPDATED)* | `(payload: Mapping[str, Any], *, resolved_references: Optional[Sequence[Mapping[str, Any]]] = None) -> Dict[str, Any]` | Pure side-effect-free validator returning all preserved FS-037 keys + all new §4.1 keys (`raw_prompt`, `compiled_prompt`, `prompt_mode`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `kv_cache_device`, `kv_cache_dtype`, `sampler_name`, `scheduler`, plus `use_kv_cache`). |
| `format_rgba_effective_prompt`, `detect_image_has_alpha`, `inspect_studio_image_payload`, `compute_match_image_dimensions`, `validate_explicit_dimensions`, `resolve_and_validate_dimensions`, `validate_media_proxy_path`, `derive_reference_source_kind`, `validate_job_id`, `generate_job_id`, `generate_upload_id` | Unchanged signatures | 100% preserved (update docstrings referencing `QwenImage21Pipeline` → ComfyUI `TextEncodeQwenImage21`). |

#### A.3 `ImageStudioGCSStore` Method Updates
- **`boot_session(self, *, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, precision=DEFAULT_WEIGHT_PRECISION, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None) -> Dict[str, Any]`:**
  - Validates `eff_precision = validate_weight_precision(precision)` fail-fast before delegating.
  - Passes `precision=eff_precision` to `platodoom.films_colab.launch_image_studio_on_colab(...)`.
  - Default `precision="bf16"` preserves 100% compatibility with untouched `platodoom/films.py:22805`.
- **`create_job(self, payload: Mapping[str, Any]) -> Dict[str, Any]`:**
  - Persists all validated §4.1 fields (`raw_prompt`, `compiled_prompt`, `prompt`, `effective_prompt`, `prompt_mode`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `condition_resolution`, `kv_cache_device`, `kv_cache_dtype`, `use_kv_cache`, `sampler_name`, `scheduler`) into `job_doc`.
  - Preserves exact topological write order (`job.json` FIRST with `ifGenerationMatch=0`, `inbox/<job_id>.json` SECOND with `ifGenerationMatch=0`).
- **`get_job(self, job_id: str)` & `list_jobs(self, *, limit: int = 50)`:**
  - Wrap each fetched `job_doc` through `normalize_job_record_for_read(doc)` so historical FS-037 records in GCS seamlessly expose defaults for all new §4.1 fields.
- **`get_session_status`, `request_shutdown`, `upload_reference_image`, `cancel_job`, `delete_job`, `promote_output_to_reference_library`, `read_media_bytes`:**
  - 100% preserved (update `cancel_job` docstring to reference ComfyUI `POST /interrupt`).

---

### 3.2 Module B: `platodoom/films_colab.py`

#### B.1 Constants & State Updates (Strictly Isolated Image Studio Block L4128–L5272)
- **ADD:**
  - `VALID_IMAGE_STUDIO_WEIGHT_PRECISIONS: Tuple[str, ...] = ("bf16", "int8_convrot", "auto")`
  - `DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION: str = "bf16"`
- **UPDATE `_IMAGE_STUDIO_AUTORUN_STATE`:** Add `"precision": DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION` (NEVER touch MiniMax `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`).

#### B.2 Function Updates

| Function | Signature Changes | Exact Responsibility & Contract |
|---|---|---|
| `validate_image_studio_weight_precision` *(NEW)* | `(precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION) -> str` | `None` → `"bf16"`. Non-string or stripped lowercase value not in `("bf16", "int8_convrot", "auto")` → raises `FilmsValidationError("INVALID_WEIGHT_PRECISION", ..., status_code=400)`. Sibling to `validate_image_studio_session_params` (whose `(int, int)` return arity stays untouched). |
| `build_configured_image_studio_notebook_dict` *(EXTENDED)* | Add `precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION` | Validates `eff_precision = validate_image_studio_weight_precision(precision)`. Stamps 6th `@param` `"WEIGHT_PRECISION": json.dumps(eff_precision)` via existing `_stamp_param_line` (verified regex supports `#@param ["bf16", "int8_convrot", "auto"]`). Adds `"WEIGHT_PRECISION"` to `required_keys`. Preserves return tuple `(nb, nb_name, str(template_path))`, zero disk mutation, `_assert_notebook_has_no_hardcoded_secrets`, and `accelerator="GPU"`, `gpuType="A100"`, `machine_shape="hm"`. |
| `stage_image_studio_colab_notebook` *(EXTENDED)* | Add `precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION` | Validates `eff_precision`, passes `precision=eff_precision` to `build_configured_image_studio_notebook_dict`, adds `"precision": eff_precision` to return dict. Preserves `0o600` atomic local write, GCS backup upload, and Drive launcher shell sync (`DRIVE_AUTH_REQUIRED` 401 + `download_url`, zero `#create=true`). |
| `launch_image_studio_on_colab` *(EXTENDED)* | Add `precision: Any = DEFAULT_IMAGE_STUDIO_WEIGHT_PRECISION` | Validates `eff_precision`, forwards to `stage_image_studio_colab_notebook`, records `"precision": eff_precision` in `_IMAGE_STUDIO_AUTORUN_STATE` on both `open_tab` and `autorun` paths. Preserves isolated `films_image_studio` Selenium profile, receipt-first unassign handling, and MiniMax isolation. |
| `_run_selenium_colab_image_studio_worker`, `parse_image_studio_receipt_from_output`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `resolve_staged_image_studio_notebook_path` | **UNTOUCHED** | Zero changes; continues enforcing `codeCells >= 4` and receipt-first unassign. |

---

### 3.3 Module C: `notebooks/Qwen_Image_2_1_Studio.ipynb` (4-Code-Cell ComfyUI Worker)

Preserves `nbformat: 4`, `nbformat_minor: 5`, `metadata.accelerator = "GPU"`, `metadata.colab.gpuType = "A100"`, `metadata.colab.machine_shape = "hm"`, exact **5 cells** (1 markdown + 4 code cells), and `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` guards on all 4 code cells.

#### Cell 0 (Markdown): Operator Overview
- Updated to describe headless ComfyUI (`127.0.0.1:8188`) + official `Comfy-Org/Qwen-Image-2.1` (`bf16` / `int8_convrot` / `auto`) + native dynamic VRAM & `QwenImage21Cache` + `{GCS Single Source of Truth}` control plane.

#### Cell 1 (Code): Headless GCS Backbone, Coarse Hardware Gates, Session Fencing & Heartbeat
- **6 `@param` Declarations (Top of Cell 1):**
  ```python
  GCS_BUCKET = ""  #@param {type:"string"}
  GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}
  SESSION_ID = ""  #@param {type:"string"}
  IDLE_TIMEOUT_MIN = 30  #@param {type:"integer"}
  SESSION_SOFT_LIMIT_SEC = 28800  #@param {type:"integer"}
  WEIGHT_PRECISION = "bf16"  #@param ["bf16", "int8_convrot", "auto"]
  ```
- **Preserved Components:** `HeadlessGCSColabClient` (all credential sources, `head_object`, `list_objects`, `get_json`, `put_json`, `cas_update_json`, `delete_object`, `download_to_path`, `download_cached`, `upload_file`), `SessionSupersededError`, `HardwareGateError`, `_CASAbort`, `_utc_iso_now`, `_parse_utc_epoch`, `_read_colab_secret_quiet`, `_resolve_effective_gcs_bucket`, `_mint_sa_bearer_token`, `detect_colab_hardware`, `SessionHeartbeatThread`, `check_shutdown_requested`.
- **Extended Components:**
  - `WORKER_BACKEND = "comfyui"`, `VALID_WEIGHT_PRECISIONS = ("bf16", "int8_convrot", "auto")`, `MIN_VRAM_GB = 21.0`, `HIGHVRAM_THRESHOLD_GB = 70.0`, `MIN_HOST_RAM_GB_BF16 = 48.0`, `MIN_HOST_RAM_GB_INT8 = 28.0`, `MIN_NVME_FREE_GB_BF16 = 45.0`, `MIN_NVME_FREE_GB_INT8 = 26.0`.
  - **`evaluate_image_studio_hardware_gates(*, gpu_name, gpu_vram_gb, host_ram_gb, nvme_free_gb, requested_precision="bf16") -> dict`:**
    - Validates `requested_precision` ∈ `VALID_WEIGHT_PRECISIONS` (else `INVALID_WEIGHT_PRECISION`).
    - `gpu_vram_gb < 21.0` → `HardwareGateError("INSUFFICIENT_GPU_VRAM", ...)`.
    - `execution_mode = "comfyui_highvram"` if `gpu_vram_gb >= 70.0` else `"comfyui_dynamic_vram"`.
    - Coarse RAM/NVMe gates:
      - `bf16`: if `gpu_vram_gb < 70.0` and `host_ram_gb < 48.0` → `INSUFFICIENT_HOST_RAM`; if `nvme_free_gb < 45.0` → `INSUFFICIENT_NVME_SPACE`.
      - `int8_convrot`: if `host_ram_gb < 28.0` → `INSUFFICIENT_HOST_RAM`; if `nvme_free_gb < 26.0` → `INSUFFICIENT_NVME_SPACE`.
      - `auto`: if `gpu_vram_gb >= 70.0` (always resolves to `bf16`): enforce `nvme_free_gb >= 45.0`; else enforce `int8_convrot` floor (`host_ram_gb >= 28.0`, `nvme_free_gb >= 26.0`) in Cell 1, then Cell 2 re-runs this function with the concrete resolved precision!
    - Returns `{"gpu_name", "gpu_vram_gb", "host_ram_gb", "nvme_free_gb", "backend": "comfyui", "requested_precision", "precision", "execution_mode"}`.
  - **`record_hardware_gate_failure(...)`** and **`claim_image_studio_session(...)`:** Populate all §4.1 fields (`backend: "comfyui"`, `precision`, `execution_mode`, `comfyui_version: ""`, `comfy_kitchen_cuda_ready: False`).
  - **`emit_image_studio_receipt_and_unassign(..., final_state: str = "offline", error_message: str | None = None) -> dict`:**
    - Supports both clean `final_state="offline"` exits AND crash `final_state="error"` (`COMFYUI_PROCESS_CRASHED`, setting `curr["error"] = error_message`, `curr["unassign_invoked"] = bool(invoke_unassign)`) while preserving `superseded` non-clobbering, `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` printing, and `google.colab.runtime.unassign()`.

#### Cell 2 (Code): Idempotent ComfyUI Setup & Empirical `comfy-kitchen` Kernel Probe
| Function | Exact Signature | Responsibility & Exact I/O / Error Contract |
|---|---|---|
| `ensure_comfyui_installed` | `(comfy_dir: str = COMFY_DIR, *, heartbeat=None, subprocess_run=subprocess.run) -> dict` | Clones `https://github.com/Comfy-Org/ComfyUI.git` (`--depth 1`) if `main.py` absent; reuses warm checkout if `comfy_extras/nodes_qwen.py` (containing `"TextEncodeQwenImage21"` and `"QwenImage21Cache"`) and `comfy/text_encoders/qwen_image21.py` exist (else runs `git pull --ff-only`). Fails fast (`COMFYUI_SETUP_FAILED`) if either file or symbol is missing. Reads short SHA (`comfyui_version`). Installs `requirements.txt` + `huggingface_hub[hf_transfer]`, `hf_transfer`, `websocket-client`, `Pillow` only when `.platodoom_deps_installed_<sha>` sentinel is missing or core imports fail. Returns `{"comfy_dir", "comfyui_version", "warm_reused"}`. |
| `_parse_cuda_version_tuple` | `(raw_cuda: Any) -> tuple[int, int]` | Extracts `(major, minor)` from `"12.4"`, `"13.0"`, `"13.1.2"`, etc.; returns `(0, 0)` on `None`/unparseable. |
| `probe_qwen_quant_kernels` | `(comfy_dir: str = COMFY_DIR, *, torch_mod=None, import_module_fn=importlib.import_module) -> dict` | 1. Checks `torch.cuda.is_available()`, `cuda_tuple = _parse_cuda_version_tuple(torch.version.cuda) >= (13, 0)`, and `sm_major >= 8`.<br>2. Adds `comfy_dir` to `sys.path` if present.<br>3. **Imports `comfy.quant_ops` FIRST** so `comfy/quant_ops.py` applies its CUDA `< 13.0` backend disable gate.<br>4. Imports `comfy_kitchen`, checks `list_backends().get("cuda")` has `available == True` and `not disabled`.<br>5. Verifies INT8 tensorwise kernel availability (`TensorWiseINT8Layout` in `comfy_kitchen.tensor` or `"int8_tensorwise"` in `comfy.quant_ops.QUANT_ALGOS` or `quantize_per_tensor_int8`/`scaled_mm`/`apply_int8_linear`).<br>6. Sets `comfy_kitchen_cuda_ready = bool(cuda_available and cuda_ge_13 and sm_ok and cuda_backend_active and int8_kernel_ok)` + actionable `reason`. Returns structured probe dict. |
| `resolve_qwen_weight_precision` | `(*, requested_precision: str, gpu_vram_gb: float, kernel_probe: dict, hw_probe: dict | None = None, comfyui_version: str = "", heartbeat=None) -> str` | Resolves concrete precision:<br>• `"bf16"` → `"bf16"`.<br>• `"int8_convrot"` → if `not kernel_probe["comfy_kitchen_cuda_ready"]`: updates `active.json` `state="error"` (`QUANT_KERNEL_UNAVAILABLE`, `stop_reason="error"`, `comfy_kitchen_cuda_ready=False`) and raises `HardwareGateError("QUANT_KERNEL_UNAVAILABLE", ...)`.<br>• `"auto"` → `"bf16"` if `gpu_vram_gb >= 70.0` or `not kernel_probe["comfy_kitchen_cuda_ready"]`, else `"int8_convrot"`.<br>Re-runs `evaluate_image_studio_hardware_gates(..., requested_precision=resolved)` when `hw_probe` is provided (catching `auto` → `bf16` RAM `< 48 GiB` or NVMe `< 45 GiB` failures and recording `state="error"` in `active.json`). Updates `heartbeat` with resolved `precision`, `comfyui_version`, `comfy_kitchen_cuda_ready`. Returns `"bf16"` or `"int8_convrot"`. |

#### Cell 3 (Code): Official `Comfy-Org/Qwen-Image-2.1` Weight Download & Headless ComfyUI Launch (`127.0.0.1:8188`)
- **Constants:**
  - `COMFY_QWEN_HF_REPO = "Comfy-Org/Qwen-Image-2.1"`
  - `COMFY_URL = "http://127.0.0.1:8188"`
  - `COMFY_WEIGHT_PROFILES` mapping `"bf16"` (`qwen_image_2.1_bf16.safetensors`, `qwen3vl_8b_bf16.safetensors`, `qwen_image_2.1_vae_bf16.safetensors` — `30.21 GiB`) and `"int8_convrot"` (`qwen_image_2.1_int8_convrot.safetensors`, `qwen3vl_8b_int8_convrot.safetensors`, `qwen_image_2.1_vae_bf16.safetensors` — `16.10 GiB`).
  - `REQUIRED_QWEN_COMFY_NODES = ("UNETLoader", "CLIPLoader", "VAELoader", "QwenImage21Cache", "TextEncodeQwenImage21", "EmptyLatentImage", "KSampler", "VAEDecode", "SaveImage", "LoadImage", "JoinImageWithAlpha")` (exact 11 nodes).
- **Functions:**

| Function | Exact Signature | Responsibility & Exact I/O / Error Contract |
|---|---|---|
| `resolve_runtime_hf_token` | `() -> tuple[str | None, str]` | Reads `/tmp/.platodoom_colab_runtime.json` → Colab Secrets (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`) → env (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN`) → `(None, "anonymous")`. Never hardcodes tokens. |
| `download_qwen_comfy_weights` | `(*, precision: str, comfy_models_dir: Path | str, heartbeat=None, hf_hub_download_fn=None, hf_constants_mod=None, min_file_bytes: int | None = None) -> dict` | Validates `precision in ("bf16", "int8_convrot")`. Downloads ONLY the 3 profile files from `Comfy-Org/Qwen-Image-2.1` into `comfy_models_dir` (exact relative paths `diffusion_models/...`, `text_encoders/...`, `vae/...`). Skips any file already present on NVMe (`size >= threshold`, warm VM reuse). Uses `HF_HUB_DISABLE_XET="1"` + `HF_HUB_ENABLE_HF_TRANSFER="1"` with bounded resumable HTTP retry fallback on failure. Records `state="downloading_model"` before downloading, `state="error"` (`MODEL_DOWNLOAD_FAILED`) on exhausted retry. Returns `{"precision", "unet_name", "clip_name", "vae_name", "paths", "downloaded", "skipped"}`. |
| `build_comfyui_launch_command_and_env` | `(*, comfy_dir: str = COMFY_DIR, execution_mode: str = "comfyui_dynamic_vram", port: int = 8188, python_executable: str = sys.executable, base_env: dict | None = None) -> tuple[list[str], dict[str, str]]` | Pure builder: `[python_executable, "<comfy_dir>/main.py", "--listen", "127.0.0.1", "--port", "<port>", "--disable-auto-launch"]` + `["--highvram"]` **ONLY** when `execution_mode == "comfyui_highvram"`. Sets `env["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"` and `env["PYTHONUNBUFFERED"] = "1"`. |
| `probe_comfyui_required_nodes` | `(comfy_url: str = COMFY_URL, required_nodes: tuple[str, ...] = REQUIRED_QWEN_COMFY_NODES, *, timeout_sec: float = 5.0) -> tuple[bool, list[str], bool]` | Issues `GET {comfy_url}/object_info`; returns `(all_present, missing_nodes, server_reachable)`. Falls back to `/object_info/<node>` only if `/object_info` returns 404/405. |
| `start_headless_comfyui_server` | `(*, comfy_dir: str = COMFY_DIR, execution_mode: str = "comfyui_dynamic_vram", precision: str = "bf16", port: int = 8188, log_path: str | Path = "/content/comfyui_qwen_image_2_1.log", startup_timeout_sec: float = 180.0, poll_interval_sec: float = 1.5, heartbeat=None, popen_fn=subprocess.Popen, kill_stale_port_fn=None) -> dict` | Transitions `active.json` to `loading_pipeline`. Kills stale listener on `port` (`fuser -k -9 <port>/tcp`). Launches ComfyUI with `build_comfyui_launch_command_and_env()`. Polls `proc.poll()` and `probe_comfyui_required_nodes()`:<br>• Early exit → `active.json` `state="error"` (`COMFYUI_STARTUP_FAILED` + log tail) & raise.<br>• Server reachable on `/object_info` with missing node(s) after 1 confirmation check → terminates `proc`, writes `active.json` `state="error"` (`MISSING_REQUIRED_COMFY_NODES`) & raise.<br>• Timeout → terminates `proc`, writes `COMFYUI_STARTUP_FAILED` & raise.<br>• All 11 nodes verified → updates `active.json` to `state="ready"`. Returns `{"proc", "comfy_url", "log_path", "log_fp", "verified_nodes"}`. |
| `terminate_comfyui_server` | `(proc, *, log_fp=None, grace_sec: float = 8.0) -> None` | Cleanly terminates ComfyUI subprocess (`terminate()` → wait `grace_sec` → `kill()` if alive) and closes `log_fp`. |

#### Cell 4 (Code): ComfyUI Graph Builder, RGBA Staging, WebSocket Progress, `/interrupt`, `/free` & Worker Loop

##### Exact Deterministic ComfyUI API Prompt Graph Specification (`build_qwen_comfy_prompt_graph`)
```json
{
  "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "<unet_name>", "weight_dtype": "default"}},
  "2": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "<auto|gpu|cpu|off>", "dtype": "<default|int8>"}},
  "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "<clip_name>", "type": "qwen_image", "device": "default"}},
  "4": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
  "10": {"class_type": "LoadImage", "inputs": {"image": "<staged_ref_1_filename>"}},
  "11": {"class_type": "JoinImageWithAlpha", "inputs": {"image": ["10", 0], "alpha": ["10", 1]}},
  "5": {
    "class_type": "TextEncodeQwenImage21",
    "inputs": {
      "clip": ["3", 0],
      "prompt": "<effective_prompt>",
      "negative_prompt": "<negative_prompt iff cfg > 1.0 else ''>",
      "resolution": 0,
      "vae": ["4", 0],
      "images.image_1": ["11", 0]
    }
  },
  "6": {"class_type": "EmptyLatentImage", "inputs": {"width": 2048, "height": 2048, "batch_size": 1}},
  "7": {
    "class_type": "KSampler",
    "inputs": {
      "model": ["2", 0],
      "positive": ["5", 0],
      "negative": ["5", 1],
      "latent_image": ["6", 0],
      "seed": 1000,
      "steps": 40,
      "cfg": 1.0,
      "sampler_name": "euler",
      "scheduler": "simple",
      "denoise": 1.0
    }
  },
  "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["4", 0]}},
  "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "qwen21_<job_id>_01"}}
}
```
- **Exact Graph Invariants:**
  - Pure T2I (`len(staged_refs) == 0`): NO `LoadImage`, NO `JoinImageWithAlpha`, NO `"vae"` key on node `"5"`, NO `"images.image_*"` keys on node `"5"`.
  - References `k = 1..N`: allocate sequential numeric string IDs starting at `"10"`. For each ref `k`, add `LoadImage`; if `ref["has_alpha"] == True` (from metadata OR header byte inspection), immediately add `JoinImageWithAlpha` taking `[load_id, 0]` & `[load_id, 1]` and wire `[join_id, 0]` into `"images.image_{k}"`; otherwise wire `[load_id, 0]` directly.
  - `"resolution"` uses explicit `1024 if job.get("condition_resolution") is None else int(job["condition_resolution"])`.
  - `"device"` on `QwenImage21Cache` resolves `job.get("kv_cache_device")` else (`"auto"` if `job.get("use_kv_cache", True)` else `"off"`).
  - ZERO legacy `TextEncodeQwenImageEdit` / `TextEncodeQwenImageEditPlus` nodes anywhere in the graph or file.

##### Cell 4 Discrete Functions & Responsibilities
| Function / Class | Exact Signature | Responsibility & Exact I/O / Error Contract |
|---|---|---|
| `ComfyUIExecutionError` *(NEW)* | `(code: str, message: str, *, is_oom: bool = False, node_type: str = "")` | Non-fatal job-level ComfyUI execution error (`CUDA_OOM` or `COMFYUI_EXECUTION_ERROR` or `COMFYUI_PROMPT_REJECTED`); triggers `POST /free` recovery and returns worker to `ready`. |
| `ComfyUIProcessCrashedError` *(NEW)* | `(message: str)` | Fatal daemon crash (`comfy_proc.poll() is not None`); fails in-flight job, records `active.json` `state="error"` (`COMFYUI_PROCESS_CRASHED`), exits worker loop cleanly → receipt + `runtime.unassign()`. |
| `inspect_image_header_metadata` *(NEW)* | `(raw_bytes: bytes) -> tuple[int, int, bool]` | Pure-stdlib lossless header parser for PNG (`IHDR` + `tRNS`) and WebP (`VP8X`/`VP8L`) returning `(width, height, has_alpha)` without re-encoding or requiring Pillow. |
| `detect_staged_image_has_alpha` *(NEW)* | `(local_path: Path | str, *, ref_meta: dict | None = None) -> bool` | Returns `True` if `bool((ref_meta or {}).get("has_alpha"))` OR `inspect_image_header_metadata(Path(local_path).read_bytes())[2]` is `True`. |
| `_StdlibLoopbackWSClient` *(NEW)* | `(ws_url: str, *, timeout: float = 1.0)` | Compact pure-stdlib RFC 6455 client (`recv() -> str | bytes`, `close()`) used as automatic fallback when `websocket-client` is not installed (e.g., local macOS pytest). Supports HTTP 101 handshake, 7/16/64-bit payload lengths, Ping→masked Pong, Close, and `socket.timeout` (`TimeoutError`). |
| `_open_comfy_websocket` *(NEW)* | `(comfy_url: str, client_id: str, *, timeout: float = 1.0, ws_connect_fn=None)` | Opens `ws://<host>:<port>/ws?clientId=<client_id>`. Priority: explicit `ws_connect_fn` → `websocket.create_connection` (if installed) → `_StdlibLoopbackWSClient`. |
| `comfy_http_json` *(NEW)* | `(comfy_url: str, method: str, path: str, *, payload: dict | None = None, timeout_sec: float = 30.0) -> dict` | Stdlib HTTP helper for `/prompt`, `/interrupt`, `/queue`, `/free`, `/history/<id>`. Fails fast on non-2xx with actionable error text. |
| `comfy_interrupt_and_clear_queue` *(NEW)* | `(comfy_url: str, prompt_id: str | None = None) -> None` | Sends `POST /interrupt` and (if `prompt_id`) `POST /queue` (`{"delete": [prompt_id]}`). |
| `comfy_free_memory` *(NEW)* | `(comfy_url: str, *, unload_models: bool = False) -> None` | Sends `POST /free` (`{"unload_models": bool(unload_models), "free_memory": True}`) for non-fatal OOM/error recovery. |
| `build_qwen_comfy_prompt_graph` *(NEW)* | `(job: dict, *, staged_refs: list[dict], model_files: dict, seed_used: int, filename_prefix: str) -> dict` | Deterministic graph builder implementing the exact 11-node ComfyUI contract above. |
| `execute_comfy_prompt_variation` *(NEW)* | `(*, gcs, comfy_url: str, comfy_proc, graph: dict, job_id: str, job_path: str, img_idx: int, num_images: int, total_steps: int, t_job_start: float, session_id: str, session_started_epoch: float, heartbeat, ws_connect_fn=None, control_poll_sec: float = 1.5) -> tuple[dict | None, str | None]` | 1. Connects WS **BEFORE** `POST /prompt` (`client_id` matched).<br>2. Processes `progress` (throttled CAS sync at step 1, final, `% 4 == 0`, or `>= 2.0s`), `executed` (captures `SaveImage` output descriptor), `executing` (`node is None` → done), `execution_interrupted`, `execution_error` (`CUDA_OOM` vs `COMFYUI_EXECUTION_ERROR`).<br>3. Every `<= control_poll_sec` (even on WS `TimeoutError` during prefill): checks `comfy_proc.poll()` (crash → `ComfyUIProcessCrashedError`), `heartbeat.superseded_event`, `check_shutdown_requested`, and `job.json.cancel_requested` (on any abort: calls `comfy_interrupt_and_clear_queue`, returns `(None, abort_reason)`).<br>4. Resolves output image descriptor from WS `executed` event or `GET /history/<prompt_id>`. Returns `(output_image_info, None)` on completion. |
| `execute_single_image_studio_job` *(REPLACED ENGINE)* | `(gcs, *, comfy_url: str, comfy_proc, comfy_dir: Path | str, model_files: dict, job: dict, session_id: str, session_started_epoch: float, heartbeat, work_dir: Path, cache_dir: Path, ws_connect_fn=None, control_poll_sec: float = 1.5) -> tuple[str, bool, str | None, str | None]` | Orchestrates one claimed job across `num_images` sequential `batch_size=1` variations:<br>1. Downloads `0..10` refs to content-addressed `cache_dir`, stages unique filenames (`qwen21_ref_<job_id>_<slot>_<nonce><ext>`) into `<comfy_dir>/input/`, determines `has_alpha` via `detect_staged_image_has_alpha`.<br>2. Loops `img_idx = 0..num_images-1`: builds graph, executes via `execute_comfy_prompt_variation`, inspects output PNG from `<comfy_dir>/output/[subfolder/]<filename>` via `inspect_image_header_metadata`, uploads lossless PNG + custom metadata to `image_studio/jobs/<job_id>/outputs/out_<NN>.png`.<br>3. Commits `completed` / `cancelled` / `failed` via CAS and deletes `inbox/<job_id>.json` LAST.<br>4. On `ComfyUIExecutionError`: calls `comfy_free_memory(comfy_url, unload_models=exc.is_oom)`, checks `comfy_proc.poll()` (if dead, escalates to `COMFYUI_PROCESS_CRASHED`), returns `("failed", False, None, None)` so warm worker returns to `ready`.<br>5. On `ComfyUIProcessCrashedError`: commits `failed` (`COMFYUI_PROCESS_CRASHED`), returns `("failed", True, "comfyui_process_crashed", f"COMFYUI_PROCESS_CRASHED: {exc}")`.<br>6. `finally`: deterministically unlinks EVERY per-job staged input file in `<comfy_dir>/input/`, every uploaded/aborted output PNG in `<comfy_dir>/output/`, and `job_work_dir`. |
| `run_image_studio_worker_loop` *(REPLACED ENGINE)* | `(gcs, *, comfy_url: str, comfy_proc, comfy_log_fp=None, comfy_dir: Path | str, model_files: dict, session_id: str, worker_token: str, session_started_epoch: float, idle_timeout_sec: float, soft_limit_sec: float, heartbeat, poll_interval_sec: float = 1.5, work_dir=None, cache_dir=None, invoke_unassign: bool = True, unassign_fn=None, ws_connect_fn=None, control_poll_sec: float = 1.5, max_iterations: int | None = None, flush_sleep_sec: float = 0.5) -> dict` | FIFO `inbox/` polling loop (`1.5s`) preserving OCC CAS job claiming, dead-worker `WORKER_LOST` recovery, idle timeout, soft limit, remote shutdown, and superseded session fencing. Also checks `comfy_proc.poll() is not None` on every idle tick → exits immediately with `COMFYUI_PROCESS_CRASHED`. `finally`: ALWAYS terminates ComfyUI subprocess cleanly (`terminate_comfyui_server`), updates heartbeat, stops heartbeat, and invokes `emit_image_studio_receipt_and_unassign(..., final_state="error" if crashed else "offline", error_message=crash_error)`. |

---

## 4. Module Dependency Graph & Implementation Execution DAG

### 4.1 Module Dependency Graph

```mermaid
graph TD
    subgraph ExistingReadOnly["Preserved / Read-Only Modules"]
        GcsStorage["platodoom/gcs_storage.py"]
        Channels["platodoom/channels.py"]
        FilmsCore["platodoom/films.py (READ-ONLY)"]
        Bundle["platodoom/bundle.py + bin/platodoom.mjs (179-entry)"]
    end

    subgraph Part1Modules["Part 1 Target Implementation Modules"]
        Notebook["notebooks/Qwen_Image_2_1_Studio.ipynb<br/>(4-Cell Headless ComfyUI Worker + 6 @params)"]
        FilmsColab["platodoom/films_colab.py<br/>(WEIGHT_PRECISION validator + 6-param stamper)"]
        ImageStudio["platodoom/image_studio.py<br/>(Zero VRAM clamp + FS-040 schema + precision)"]
    end

    subgraph VerificationSuites["Part 1 Verification Suites"]
        NewTests["tests/test_fs040_part1_comfyui_worker_and_store.py (NEW)"]
        FS037Part1Tests["tests/test_fs037_part1_image_studio_engine.py (UPDATED)"]
        FS037Part2Tests["tests/test_fs037_part2_films_api_and_ui.py (L710-L718)"]
        DriveTests["tests/test_colab_drive_notebook_sync.py (UNCHANGED)"]
    end

    FilmsColab -- "loads & stamps 6 @params" --> Notebook
    ImageStudio -- "delegates boot_session(precision=)" --> FilmsColab
    ImageStudio --> GcsStorage
    ImageStudio --> Channels
    ImageStudio --> FilmsCore
    FilmsCore -. "read-only callers" .-> ImageStudio
    NewTests --> ImageStudio
    NewTests --> FilmsColab
    NewTests --> Notebook
    FS037Part1Tests --> ImageStudio
    FS037Part1Tests --> FilmsColab
    FS037Part1Tests --> Notebook
    FS037Part1Tests --> Bundle
    FS037Part2Tests --> FilmsCore
    FS037Part2Tests --> ImageStudio
    DriveTests --> FilmsColab
```

### 4.2 Staged Execution DAG (Sequential Gates vs. Parallel Workstreams)

```mermaid
flowchart TD
    S0["Gate 0: Pre-Edit Baseline Check<br/>Verify clean git status &amp; Python 3.13 pytest baseline"]

    subgraph Wave1["Wave 1 — Parallel Core Module Implementation (Independent Files)"]
        T1["T1: Edit notebooks/Qwen_Image_2_1_Studio.ipynb<br/>Cell 0 + Cell 1 (6 @params, HW gates, active.json)<br/>+ Cells 2-4 (ComfyUI install/probe/launch/WS worker)"]
        T2["T2: Edit platodoom/image_studio.py<br/>Retire MULTI_REF clamp, add condition_resolution=0,<br/>kv_cache_device/dtype, prompt metadata, precision"]
    end

    T3["T3 (Sequential after T1): Edit platodoom/films_colab.py<br/>Add validate_image_studio_weight_precision (INVALID_WEIGHT_PRECISION)<br/>+ stamp WEIGHT_PRECISION 6th @param across build/stage/launch"]

    subgraph Wave2["Wave 2 — Parallel Verification Suite Construction (After T1, T2, T3)"]
        T4["T4: Create tests/test_fs040_part1_comfyui_worker_and_store.py<br/>Full unit + loopback GCS + loopback HTTP/RFC6455 WS ComfyUI suite"]
        T5["T5: Update tests/test_fs037_part1_image_studio_engine.py<br/>Migrate superseded FS-037 diffusers assertions to FS-040 ComfyUI contracts"]
        T6["T6: Targeted Edit tests/test_fs037_part2_films_api_and_ui.py (L710-L718)<br/>Replace obsolete CONDITION_RES_TOO_HIGH_FOR_MULTI_REF 400 assertion"]
    end

    G1["Gate 1: Static & Structural Audits<br/>Notebook JSON/AST + zero secrets + zero forbidden strings +<br/>cold import <= 500 ms + git diff scope audit"]
    G2["Gate 2: Full Pytest Runtime Verification (Python 3.13)<br/>Run all 4 suites: FS-040 Part 1, FS-037 Part 1, FS-037 Part 2, Drive Sync"]
    G3["Gate 3: Commit & Handoff<br/>Verify zero out-of-scope edits, commit on branch, write handoff"]

    S0 --> T1
    S0 --> T2
    T1 --> T3
    T1 --> T4
    T2 --> T4
    T3 --> T4
    T1 --> T5
    T2 --> T5
    T3 --> T5
    T2 --> T6
    T4 --> G1
    T5 --> G1
    T6 --> G1
    G1 --> G2 --> G3
```

### 4.3 Explicit Step-by-Step Verification Criteria (`{correct required outputs}`)

Stage 3 (`architecture-implementer`) is `{sufficient}` and complete ONLY when ALL checks below pass with zero `{errors}`:

1. **Cold Import Latency & Pure-Stdlib Hygiene:**
   ```bash
   /opt/homebrew/opt/python@3.13/bin/python3.13 -c "import sys, time; t0=time.perf_counter(); import platodoom.image_studio; dt=(time.perf_counter()-t0)*1000; bad=[m for m in ('PIL','numpy','torch','selenium','websocket') if m in sys.modules]; print(f'import_ms={dt:.2f} bad={bad}'); assert dt <= 500.0 and not bad"
   ```
2. **Notebook JSON, 4-Code-Cell Count, AST & Forbidden Pattern Audit:**
   - `nb["nbformat"] == 4`, cell types `["markdown", "code", "code", "code", "code"]`, `metadata.accelerator == "GPU"`, `colab.gpuType == "A100"`, `colab.machine_shape == "hm"`.
   - `ast.parse` passes for Cells 1–4; `_assert_notebook_has_no_hardcoded_secrets` passes.
   - Zero occurrences of: `QwenImage21Pipeline`, `enable_model_cpu_offload`, `TextEncodeQwenImageEdit`, `TextEncodeQwenImageEditPlus`, `Qwen-Image-2.1-Turbo`, `mask_image=`, `guidance_scale=`, `ngrok`, `cloudflared`.
   - Zero occurrences of `MULTI_REF_COND_RES_THRESHOLD` or `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` in `platodoom/image_studio.py`.
3. **Comprehensive Automated Test Execution (`pytest` on Python 3.13):**
   ```bash
   /opt/homebrew/opt/python@3.13/bin/python3.13 -m pytest -v \
     tests/test_fs040_part1_comfyui_worker_and_store.py \
     tests/test_fs037_part1_image_studio_engine.py \
     tests/test_fs037_part2_films_api_and_ui.py \
     tests/test_colab_drive_notebook_sync.py
   ```
   - Required coverage inside `tests/test_fs040_part1_comfyui_worker_and_store.py`:
     - `image_studio.py`: cold import `<= 500 ms`; `condition_resolution=0` & `2048` accepted with `4..10` refs; `kv_cache_device` (`auto`/`gpu`/`cpu`/`off`), `kv_cache_dtype` (`default`/`int8`), legacy `use_kv_cache` mapping & contradiction rejection (`INVALID_KV_CACHE_SETTING`); historical FS-037 `job.json` readback; additive prompt-metadata fields + `MISSING_COMPILED_PROMPT`; `boot_session(precision=...)` validation (`INVALID_WEIGHT_PRECISION`).
     - `films_colab.py`: 6-param stamping (`WEIGHT_PRECISION`), `INVALID_WEIGHT_PRECISION` HTTP 400, zero disk mutation, zero-secret guard, isolated `films_image_studio` Auto-Run & Drive sync.
     - Notebook Cell 1: `< 21 GiB` VRAM fail (`INSUFFICIENT_GPU_VRAM`), `bf16` vs `int8_convrot` RAM/NVMe gates, `comfyui_dynamic_vram` vs `comfyui_highvram`, `active.json` §4.1 fields.
     - Notebook Cell 2: `comfy-kitchen` CUDA `< 13.0` probe (importing `comfy.quant_ops` BEFORE `list_backends()`), explicit `int8_convrot` fail-fast (`QUANT_KERNEL_UNAVAILABLE` + `active.json` `state="error"`), `auto` → `bf16` fallback + RAM/NVMe re-gate, CUDA `>= 13.0` `auto` → `int8_convrot` on L4 vs `bf16` on A100-80GB.
     - Notebook Cell 3: official 3-file `Comfy-Org/Qwen-Image-2.1` download + warm NVMe cache skip, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`, `--highvram` strictly gated to `>= 70.0 GiB`, `/object_info` 11-node verification (`ready` vs `MISSING_REQUIRED_COMFY_NODES` vs `COMFYUI_STARTUP_FAILED`).
     - Notebook Cell 4: ComfyUI graph builder (T2I, single edit, 3-ref & 10-ref multi-ref, `JoinImageWithAlpha` strictly inserted for RGBA refs including header-detected alpha, zero legacy `TextEncodeQwenImageEdit*`, `QwenImage21Cache`, literal `condition_resolution=0` & `1024`, CFG ON/OFF); real loopback HTTP + RFC 6455 WebSocket E2E worker loop (live step progress CAS sync, lossless RGBA output upload, per-job `input/` & `output/` scratch cleanup, mid-step `/interrupt` + `/queue` cancel keeping daemon warm, non-fatal `CUDA_OOM` `POST /free` (`unload_models=True`) returning cleanly to `ready` + completing follow-up job, ComfyUI crash detection `COMFYUI_PROCESS_CRASHED` -> `active.json` `state="error"` + receipt + `unassign`, and clean remote shutdown / idle / superseded teardown + `runtime.unassign()`).
4. **Strict Git Scope Audit:**
   - `git diff --name-only` confirms ONLY the 6 approved Part 1 files were touched/added; `platodoom/films.py`, `platodoom/image_prompt_compiler.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, and all MiniMax/website files remain untouched.

