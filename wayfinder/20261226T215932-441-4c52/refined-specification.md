# Refined Specification (Auto-Bridged Stage 1 for FS-040 Part 2 Run `20261226T215932-441-4c52`)

## Active FS-040 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T215932-441-4c52/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261226T215932-441-4c52/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/image_prompt_compiler.py`, `platodoom/films.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, pytest suites, and live local Playwright UI verification).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261226T215932-441-4c52` for human review and live Colab L4/A100 end-to-end verification before merging to main.

## FS-040 PART 2 OF 2 Governance, Prompt Compiler, API & UI Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Custom Clip Builder}`). Fail fast — NEVER silently fall back to an uncompiled raw prompt when `prompt_mode == 'compiled'` fails compilation or post-compile validation.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1):**
  - **IN SCOPE (§3, §4.2, §4.4, §5.2, §6, §7.1 #1/#3/#5):**
    1. **New Pure-Stdlib Module `platodoom/image_prompt_compiler.py` (§3, §5.2, §6):**
       - Zero eager heavy imports (`PIL`, `numpy`, `torch`, `google.*` imported lazily only inside image downscaling or Gemini calls so server cold boot stays `<= 500 ms`).
       - **`lint_qwen_image_prompt(prompt, reference_count)` (`<= 5 ms`, pure stdlib, zero I/O):** Detects `SPACED_IMAGE_TAG` (`<image 1>`, `<Image1>`, `[image1]`, `Picture 1`, `<Picture 1>`) with deterministic 1-click `suggested_prompt` rewriting to `<image1>..<imageN>` when `N >= 2`, `OUT_OF_RANGE_IMAGE_TAG` (`<imageK>` where `K > N` or `N == 0`), `UNREFERENCED_MULTI_REF_SLOTS` (`N >= 2` omitting attached slots), `SINGLE_EDIT_EXPLICIT_TAG` (`N == 1` containing `<image1>`), and `RATIO_OR_RES_IN_PROMPT` (`16:9`, `2048x2048`, `2K`, `4K`, `8K`).
       - **Authoritative Qwen-Image-2.1 System Prompts (`system_prompt_t2i` for `N == 0`, `system_prompt_edit` for `N >= 1`):** Faithfully enforce every rule verified in `docs/qwen_image_2_1_prompt_syntax_research.md`: declarative present-tense third-person observer prose for T2I (no commands, no quality buzzwords, no ratio/res leaks); direct imperative edit instruction for Single-Edit (`N == 1`, NO `<image1>`, strict Attribute Disentanglement with abstract blanket preservation clause and zero verbal face/garment re-description, single `\n`-free paragraph); mandatory zero-space `<image1>..<imageN>` tags with explicit canvas + per-image roles and tag-pointer identity preservation for Multi-Ref (`N = 2..10`); quoted visible text `"..."` obeying dual-language rules.
       - **Multimodal Vision Reference Staging (`N >= 1`):** Download attached GCS reference objects (`<= 4` bounded concurrent threads) into an isolated `0o700` temp directory, downscale any image exceeding `1024 * 1024` pixels (preserving aspect ratio) strictly in temp scratch, supply explicit ordered slot mapping (`slot 1 = <image1> -> file_1`, ...), and purge the temp directory deterministically in `try/finally` (`0` leaked files on success, timeout, or error).
       - **Local Compiler Backends:** `agy-local` (default — plain headless `agy` with `--json-schema` + `--add-dir <0o700_temp_dir>`, zero MCP / zero `craft-lookup`, hard `60s` timeout) and optional `gemini` (direct multimodal Gemini API sending inline resized image bytes + structured JSON schema, reusing `GEMINI_API_KEY` / `films.gemini_api_key`). Expose lightweight backend availability probe (`get_image_compiler_backends_status`).
       - **Strict JSON Contract & Bounded 1-Retry Repair:** Enforce `{rewritten_prompt, wh_ratio, ratio_follow}` with mutual exclusivity (`wh_ratio` vs `ratio_follow`; `ratio_follow == ''` when `N == 0`; valid `<imageK>` with `K <= N` when set). Run post-compile structural validation (rejecting out-of-range tags, stray `<image1>` on `N == 1`, missing `<image1>..<imageN>` coverage on multi-ref, leaked ratios/resolutions, newlines in edit prompts). On hard violation, run at most **1** bounded repair retry within the `60s` budget; if still invalid, fail fast with HTTP `502` (`INVALID_COMPILED_PROMPT`). Apply `format_rgba_effective_prompt` strictly post-compile when `transparent_background == true` and resolve `recommended_dimensions` for `Auto` aspect ratio cleanly.
    2. **Loopback HTTP API Extensions in `platodoom/films.py` (§4.2):**
       - Inherit `127.0.0.1` loopback + session cookie + `X-Platodoom-CSRF` on all mutating routes.
       - Add `POST /api/image-studio/compile-prompt` and `POST /api/image-studio/lint-prompt`.
       - Update `POST /api/image-studio/session/boot` to pass optional `precision` (`bf16` | `int8_convrot` | `auto`).
       - Update `POST /api/image-studio/jobs` to pass `condition_resolution` (`0|1024|1536|2048`), `kv_cache_device`, `kv_cache_dtype`, `prompt_mode`, `raw_prompt`, `compiled_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, and `auto_compile` (compiling synchronously via `image_prompt_compiler` before GCS enqueue when `prompt_mode == 'compiled'` and `compiled_prompt` is not supplied; failing fast on compiler error).
       - Update `GET /api/image-studio/status` to include `compiler_backends` availability summary alongside active session `backend`/`precision`/`execution_mode`.
    3. **Utility-Only Image Studio Tab UI Refinements in `platodoom/films.py` (§4.4):**
       - Top Session Bar: display `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)` status pill and compact `Weights` selector (`BF16` default / `INT8` / `Auto`) beside `Idle Timeout` when offline.
       - Prompt Composer: compact **`Compiled (Qwen 2.1)`** (default) | **`Raw / Verbatim`** mode switch, **`Compile Prompt`** button + compiler backend badge (`Local agy` / `Gemini`), editable **Compiled Prompt** preview textarea + recommended ratio chip when compiled, **`Auto (Compiler Recommended)`** option in Aspect Ratio selector when in Compiled mode (explicit operator ratio lock always wins), and real-time inline **Syntax Lint** bar highlighting `<image 1>` / `Picture 1` / out-of-range tags with 1-click **`Fix Tags`** button.
       - Advanced Drawer: add **`Native (0 — No Upscale)`** to `Condition Image Resolution` (remove the old `N >= 4` lock!), plus **`KV Cache Device`** (`Auto (VRAM + RAM Spill)` default / `GPU Only` / `System RAM` / `Off`) and **`KV Cache Precision`** (`Lossless (BF16)` default / `INT8`).
       - Output Gallery Cards: preserve all existing FS-037 controls and historical FS-037 job rendering; add a compact collapsible toggle on compiled jobs showing both **Raw Prompt** and **Compiled Prompt**.
    4. **Bundle Manifest Sync:** Register `platodoom/image_prompt_compiler.py` in `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT edit `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/image_studio.py` (unless a tiny backward-compatible export is strictly required), `platodoom/gcs_storage.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/channels.py`, `platodoom/batch_queue.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..039*.mts`, `.sandcastle/scan-plan-implement-fs040-part1.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py`; verify `RUNTIME_BUNDLE_MANIFEST` parity across `platodoom/bundle.py` & `bin/platodoom.mjs`; write and run comprehensive `pytest` suites (`tests/test_fs040_part2_prompt_compiler_api_and_ui.py` covering `< 5 ms` syntax linter all 5 warning codes + 1-click fix, T2I/Single-Edit/Multi-Ref compilation contracts + `wh_ratio`/`ratio_follow` exclusivity + bounded 1-retry repair + `502 INVALID_COMPILED_PROMPT` / `503 AGY_UNAVAILABLE` fail-fast + zero leaked `0o700` temp files + RGBA post-compile wrapper, `POST /api/image-studio/compile-prompt` & `/lint-prompt` CSRF enforcement, `POST /api/image-studio/jobs` with `condition_resolution=0`, `kv_cache_device`, `auto_compile`, and historical FS-037 `job.json` rendering), re-run `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs034_studio_declutter_and_previews.py`, and `tests/test_fs040_part1_comfyui_worker_and_store.py`; AND boot a real local `FilmsLocalServer` with an isolated fake GCS store + mocked compiler runner to live-verify via scoped `playwright` MCP (`0` JS console errors): `Compiled` vs `Raw` toggle, inline `Syntax Lint` `<image 1>` detection & 1-click `Fix Tags`, `Compile Prompt` editable preview + `Auto` ratio recommendation, `Native (0)` condition resolution with `>= 4` refs unlocked, `KV Cache` & `Weights` controls, `ComfyUI · BF16` session pill, Raw/Compiled gallery toggle, and untouched `Reference Library` & `Channels Studio` tabs. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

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
# Codebase & Runtime Dataflow Map — FS-040 Part 2 of 2

**Run ID:** `20261226T215932-441-4c52`  
**Branch:** `agent/codebase-mapper-20261226T215932-441-4c52`  
**Specification:** [functional_specification_040.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T215932-441-4c52/functional_specification_040.md) (§3, §4.2, §4.4, §5.2, prompt-compiler/linter/UI rows of §6, §7.1 #1/#3/#5)  
**Domain Vocabulary:** Aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T215932-441-4c52/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Custom Clip Builder}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Discovery Scope & Strict Architectural Boundaries

### 1.1 Part 2 of 2 Active Scope
FS-040 Part 1 (merged in commit `49bd8b6`) already delivered the native headless ComfyUI Colab worker (`notebooks/Qwen_Image_2_1_Studio.ipynb`), 6-`@param` `WEIGHT_PRECISION` notebook staging (`platodoom/films_colab.py`), and zero-custom-VRAM-math domain schema extensions (`platodoom/image_studio.py`).

Part 2 of 2 builds strictly on top of those merged Part 1 interfaces to deliver:
1. **New module `platodoom/image_prompt_compiler.py`**: Authoritative `Qwen/Qwen-Image-2.1` multimodal prompt compiler (`agy-local` default + optional direct multimodal `gemini`), `< 5 ms` pure-stdlib deterministic syntax linter, bounded 1-retry structural validator/repair, isolated `0o700` reference downscale staging (`<= 1,048,576` px), and `Auto` canvas aspect-ratio resolver (§3.1–§3.5, §5.2).
2. **Loopback HTTP API & UI updates in `platodoom/films.py`**:
   - New routes: `POST /api/image-studio/compile-prompt` and `POST /api/image-studio/lint-prompt`.
   - Extended routes: `GET /api/image-studio/status` (`compiler_backends`), `POST /api/image-studio/session/boot` (`precision`), and `POST /api/image-studio/jobs` (`auto_compile` + `aspect_ratio_spec="auto"` resolution).
   - Updated `#imageStudioView` HTML/CSS/JS controls: ComfyUI/precision status pill, `Weights` boot selector, `Compiled (Qwen 2.1)` vs `Raw / Verbatim` mode toggle, `Compile Prompt` + editable Compiled Prompt preview + ratio chip, live inline Syntax Lint bar with 1-click `Fix Tags`, `Auto (Compiler Recommended)` aspect ratio option, `Native (0 — No Upscale)` condition resolution (removing retired `N >= 4` multi-ref UI clamp and fixing JS falsy-`0` coercion), `KV Cache Device` + `KV Cache Precision` controls, and gallery Raw/Compiled prompt toggle (§4.2, §4.4).
3. **Runtime bundle manifest parity**: Synchronize `"platodoom/image_prompt_compiler.py"` into `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
4. **Automated contract tests + live Playwright UI verification** (§7.1 #1/#3/#5).

### 1.2 Preserved Part 1 & Out-of-Scope Boundaries (DO NOT MODIFY)
- **Part 1 Merged Modules (Leave Intact):** `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/image_studio.py`.
- **Read-Only Reference Compilers (Reuse/Mirror Only — Do Not Modify):** `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/person_ortho.py`, `platodoom/rsi/agy_runner.py`.
- **Out-of-Scope Subsystems:** `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/batch_queue.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/afk/`, `platodoom/rsi/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.

---

## 2. Current Project Shape, Entry Points & Verified Runtime Environment

### 2.1 Active Entry Points & Runtime Packaging
| Component | Path | Role |
|---|---|---|
| Node CLI bootstrapper | `bin/platodoom.mjs` | Computes SHA-256 digest over `RUNTIME_BUNDLE_MANIFEST` (`L16-L185`), syncs `.platodoom/runtime/`, spawns `python3 -m platodoom.cli`. |
| Python runtime bundler | `platodoom/bundle.py` | Authoritative `RUNTIME_BUNDLE_MANIFEST` (`L28-L197`); parity with `bin/platodoom.mjs` is strictly enforced by 6+ existing test suites. |
| Local Studio HTTP server + UI | `platodoom/films.py` | `FilmsLocalServer` (`L19700`), single-file studio HTML/CSS/JS renderer (`_render_studio_html`), `/api/image-studio/*` routes (`L22806-L23045`), `FILMS_MODES_REGISTRY["image"]` (`L177-L198`). |
| Image Studio GCS Domain Engine | `platodoom/image_studio.py` | Part 1 merged pure-stdlib validation + `ImageStudioGCSStore` (`L1066-L1931`) owning `gs://<bucket>/image_studio/`. |
| Primary-Source Prompt Research | `docs/qwen_image_2_1_prompt_syntax_research.md` | Verified `system_prompt_t2i.txt`, `system_prompt_edit.txt`, `pe_core.py`, and ComfyUI `TextEncodeQwenImage21` contracts. |
| Existing API/UI & Part 1 Tests | `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part1_comfyui_worker_and_store.py`, `tests/test_fs034_studio_declutter_and_previews.py` | Local loopback `FilmsLocalServer` + fake GCS server harness, JS `node --check` gate, FS-034 banned-markup audit, and Part 1 cold-import/schema tests. |

### 2.2 Empirically Probed Local Environment Baseline
- **Headless `agy` CLI:** Installed and executable at `/Users/diesel/.local/bin/agy`.
- **Python & Pillow:** Python `3.14.7`, Pillow (`PIL`) `12.3.0` available locally.
- **Cold Import Hygiene Baseline:** `platodoom.image_studio` + `platodoom.films` import with **`heavy loaded: []`** (zero eager `PIL`, `numpy`, `torch`, `selenium`, `google`, `websocket`). `tests/test_fs040_part1_comfyui_worker_and_store.py:598-624` enforces `import platodoom.image_studio <= 500 ms` with zero heavy imports; `tests/test_fs037_part2_films_api_and_ui.py:163-173` enforces `platodoom films image --no-open --json <= 500 ms`.
  - **Architectural Implication:** `platodoom/image_prompt_compiler.py` MUST be pure stdlib at module top level (lazy-importing `PIL` only inside its reference-downscaling function and `google.genai` only inside its Gemini backend) AND MUST be imported lazily inside `/api/image-studio/*` route handlers in `platodoom/films.py` so server cold boot pays `0 ms` overhead.
- **Playwright Runtime:** `playwright` Python/Node packages are not pre-installed in the default system Python/Node; live browser verification against local `FilmsLocalServer` should use the available Playwright browser harness / MCP server.

---

## 3. End-to-End Runtime Dataflow & `{GCS Single Source of Truth}` Storage

### 3.1 Existing Authenticated Loopback Request Path (`platodoom/films.py`)
```text
Browser UI (#imageStudioView in _render_studio_html)
  └─ apiFetch(url, opts)  [attaches HttpOnly session cookie + X-Platodoom-CSRF header]
       └─ FilmsLocalServer._build_handler_class() (films.py:20485)
            ├─ _guard_api(require_csrf=(method not in ("GET","HEAD"))) (L20591-L20616, L20697-L20700)
            │    ├─ Host == 127.0.0.1 / localhost        (403 FORBIDDEN_HOST)
            │    ├─ Origin matches loopback              (403 FORBIDDEN_ORIGIN)
            │    ├─ Sec-Fetch-Site in {same-origin,none} (403 FORBIDDEN_CROSS_SITE)
            │    ├─ Valid platodoom_films_session cookie (403 SESSION_REQUIRED)
            │    └─ Valid X-Platodoom-CSRF on mutations  (403 CSRF_MISMATCH)
            └─ /api/image-studio/* route dispatch (L22806-L23045)
                 └─ ImageStudioGCSStore (image_studio.py:1066) -> FilmsGCSStore -> gs://<bucket>/
                      ├─ image_studio/session/active.json   (Colab ComfyUI worker heartbeat/state)
                      ├─ image_studio/session/control.json  (remote shutdown signal)
                      ├─ image_studio/uploads/<id>/<file>   (direct RGBA-preserving uploads)
                      ├─ image_studio/jobs/<job_id>/job.json + outputs/out_<NN>.png
                      ├─ image_studio/inbox/<job_id>.json   (FIFO pointer written AFTER job.json)
                      ├─ image_studio/launchers/<file>.ipynb
                      └─ refs/{people,scenes,assets,styles}/ (shared Reference Library, read & promote target)
```
Error handling (`films.py:23060-23077`): `FilmsError` / `FilmsValidationError` automatically serialize via `exc.status_code` + `exc.to_payload()`; any custom error with `.status_code` + `.to_payload()` also maps cleanly. All new compiler/linter errors MUST raise `FilmsError` / `FilmsValidationError` with exact FS-040 HTTP codes (`400`, `502`, `503`, `504`).

### 3.2 Target Part 2 Dataflows (Additions & Extensions)
1. **Live Syntax Lint (`POST /api/image-studio/lint-prompt`):**
   - Pure stdlib regex/scanner (`<= 5 ms`, zero GCS/LLM/disk I/O) → returns `{ok, valid, warnings: [{code, severity, message, ...}], suggested_prompt}`.
   - Runs continuously on client prompt/tray changes (with client-side mirror or debounced call to `/api/image-studio/lint-prompt`) and renders inline warnings + 1-click `Fix Tags`.
2. **Local Multimodal Prompt Compilation (`POST /api/image-studio/compile-prompt`):**
   - Validates `prompt`, `references` (`0..10` validated via `validate_media_proxy_path`), `transparent_background`, `resolution_tier` (`"2k"`/`"1k"`), and `backend` (`"agy-local"` default or `"gemini"`).
   - Verifies referenced GCS objects exist via `ImageStudioGCSStore` / `FilmsGCSStore` (zero GCS writes/mutations).
   - When `N >= 1`: downloads reference bytes with bounded concurrency (`<= 4` threads) into an isolated `0o700` temp directory, downscales any image with `width * height > 1_048_576` (`1024 × 1024` pixel area) preserving aspect ratio (lazy `PIL`), and builds explicit slot mapping (`<image1> -> file_1`, ..., `<imageN> -> file_N`).
   - Invokes selected local backend (`agy-local` via `Popen` in isolated process group with `--output-format json --json-schema <path> --add-dir <0o700_dir>`, OR `gemini` with inline downscaled image parts + structured JSON schema) inside hard `60s` timeout budget.
   - Normalizes and validates JSON output (`rewritten_prompt`, `wh_ratio`, `ratio_follow`), runs deterministic syntax/structural checks, performs at most **1 bounded repair retry** on hard rule violation, fails fast with `502 INVALID_COMPILED_PROMPT` if still broken, purges `0o700` temp dir unconditionally in `try/finally`.
   - Computes `effective_prompt` via `format_rgba_effective_prompt(compiled_prompt, transparent_background)` and `recommended_dimensions` via `OFFICIAL_{2K,1K}_ASPECT_RATIOS` / `compute_match_image_dimensions`.
3. **Auto-Compile & Auto-Ratio Job Enqueue (`POST /api/image-studio/jobs`):**
   - Raw callers omitting `prompt_mode` stay 100% backward-compatible (`prompt_mode="raw"`).
   - If `prompt_mode == "compiled"` and `compiled_prompt` is missing/empty (or `auto_compile=True` without pre-compiled prompt): compiles locally first via `compile_qwen_image_prompt(...)`; fails fast on any compiler error WITHOUT writing `job.json` or `inbox/<id>.json`.
   - If `aspect_ratio_spec == "auto"`: resolves deterministically from `compiler_ratio_suggestion` (`ratio_follow` `"<imageK>"` → `"match_image_K"`; `wh_ratio` → preset or multiple-of-32 dims; fallback `"1:1"` if `N == 0` else `"match_image_1"` when both empty) BEFORE calling untouched `ImageStudioGCSStore.create_job(...)`.

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Cross-Module Contracts)

### 4.1 `platodoom/image_studio.py` (Part 1 Merged — Reuse Public Interfaces, DO NOT MODIFY)
| Symbol | Location | Exact Signature / Value | Reuse Role & Critical Contract |
|---|---|---|---|
| `OFFICIAL_2K_ASPECT_RATIOS`, `OFFICIAL_1K_ASPECT_RATIOS` | `L62-L81` | 7 presets each (`"1:1"`, `"4:3"`, `"3:4"`, `"3:2"`, `"2:3"`, `"16:9"`, `"9:16"`) | Reuse for compiler `wh_ratio` preset lookup and `recommended_dimensions`. |
| `VALID_RESOLUTION_TIERS`, `MAX_REFERENCE_IMAGES`, `DIM_MULTIPLE`, `MIN_SIDE_PX`, `MAX_SIDE_PX`, `MAX_PIXEL_AREA` | `L57-L83` | `("2k","1k")`, `10`, `32`, `512`, `2752`, `4_300_800` | Reuse for exact dimension bounds and ref-count validation. |
| `VALID_CONDITION_RESOLUTIONS`, `VALID_KV_CACHE_DEVICES`, `VALID_KV_CACHE_DTYPES`, `VALID_WEIGHT_PRECISIONS`, `VALID_PROMPT_MODES`, `VALID_COMPILER_BACKENDS` | `L84-L97` | `(0,1024,1536,2048)`, `("auto","gpu","cpu","off")`, `("default","int8")`, `("bf16","int8_convrot","auto")`, `("compiled","raw")`, `("agy-local","gemini")` | Authoritative enums already enforced by `create_job()` and `boot_session()`. |
| `RGBA_PROMPT_PREFIX`, `RGBA_PROMPT_SUFFIX`, `format_rgba_effective_prompt` | `L111-L112`, `L249-L280` | `format_rgba_effective_prompt(prompt: str, transparent_background: bool) -> str` | Reuse directly in `compile-prompt` for idempotent `effective_prompt`. |
| `compute_match_image_dimensions` | `L283-L327` | `compute_match_image_dimensions(src_width: int, src_height: int, resolution_tier: str = "2k") -> Tuple[int, int]` | Reuse directly for `ratio_follow` (`<imageK>`) and custom `wh_ratio` dimension calculation. |
| `validate_media_proxy_path`, `derive_reference_source_kind`, `inspect_studio_image_payload` | `L222-L246`, `L435-L497` | Validate `refs/` + `image_studio/` paths (`400`/`403`) & inspect width/height/format/alpha | Reuse in `compile-prompt` reference verification without re-implementing traversal guards. |
| `validate_weight_precision` | `L659-L678` | `validate_weight_precision(precision: Any = "bf16") -> str` | Already called inside `ImageStudioGCSStore.boot_session(...)`. |
| `ImageStudioGCSStore.boot_session` | `L1254-L1281` | `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, precision="bf16", headless=False, ...)` | Already accepts `precision` and forwards to `launch_image_studio_on_colab`; `films.py` just needs to pass `precision` from POST body! |
| `ImageStudioGCSStore.create_job` | `L1515-L1640` | `create_job(payload: Mapping[str, Any]) -> Dict[str, Any]` | Already validates & persists all FS-040 fields (`raw_prompt`, `compiled_prompt`, `prompt_mode`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`, `condition_resolution`, `kv_cache_device`, `kv_cache_dtype`, `sampler_name`, `scheduler`). |
| `ImageStudioGCSStore.get_session_status` | `L1162-L1252` | `get_session_status(*, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` | Returns `session` (including ComfyUI `backend`, `precision`, `execution_mode`), `inbox_count`, `autorun`, `drive_auth`. |
| `ImageStudioGCSStore.read_media_bytes` | `L1922-L1931` | `read_media_bytes(object_path: str) -> Tuple[bytes, Dict[str, Any]]` | Reuse to fetch reference bytes (`<= 25 MiB`) from GCS for multimodal compilation. |

> **CRITICAL INTEROP CONSTRAINTS IN UNTOUCHED `platodoom/image_studio.py`:**
> 1. **`compiled_prompt` Mandatory in `compiled` Mode (`L740-L762`):** `create_job()` raises `400 MISSING_COMPILED_PROMPT` if `prompt_mode == "compiled"` and `compiled_prompt` is omitted/empty. Therefore `POST /api/image-studio/jobs` in `films.py` MUST run `auto_compile` before calling `create_job()`.
> 2. **`aspect_ratio_spec == "auto"` Not Accepted by `create_job()` (`L398-L432`):** `resolve_and_validate_dimensions()` only accepts presets (`"1:1"`..`"9:16"`), `"custom"`, or `"match_image_1"`..`"match_image_10"`. Therefore `films.py` / `image_prompt_compiler.py` MUST resolve `"auto"` to a concrete `aspect_ratio_spec` (and optional explicit `(width, height)` for non-preset custom ratios) before calling `create_job()`.
> 3. **KV Cache Mutual Consistency Guard (`L927-L932`):** `create_job()` raises `400 INVALID_KV_CACHE_SETTING` if `use_kv_cache=True` is sent alongside `kv_cache_device="off"`. The UI MUST omit `use_kv_cache` or explicitly set `use_kv_cache: kvCacheDevice !== "off"`.
> 4. **Strict `syntax_warnings` Schema (`L796-L826`):** Each item in `job.json`'s `syntax_warnings` MUST be an object with non-empty string `code`, `severity`, and `message`.

### 4.2 `platodoom/episode_compiler.py` & `platodoom/rsi/agy_runner.py` (Read-Only Reference — DO NOT MODIFY)
| Symbol | Location | Exact Signature / Behavior | Reuse / Mirror Notes |
|---|---|---|---|
| `_resolve_agy_binary` | `episode_compiler.py:248-261` | `_resolve_agy_binary(env=None) -> Optional[str]` | Checks `PLATODOOM_AGY_BIN` → `shutil.which("agy")` → `~/.local/bin/agy`. Import and reuse directly. |
| `check_plain_agy_preflight` | `episode_compiler.py:267-290` | `check_plain_agy_preflight(*, env=None) -> Dict[str, Any]` | Zero MCP probing; raises `FilmsError("AGY_UNAVAILABLE", ..., status_code=503)`. Reuse directly (or wrap message for Image Studio Raw fallback). |
| `_extract_json_object_from_text` | `episode_compiler.py:389-450` | `_extract_json_object_from_text(raw_text: str) -> Dict[str, Any]` | Unwraps `agy --output-format json` (`structured_output` / `response`) and fenced JSON. Reuse directly (re-mapping `AGY_MALFORMED_OUTPUT` → `PROMPT_COMPILE_FAILED` where needed). |
| `DEFAULT_AGY_COMPILER_MODEL`, `DEFAULT_AGY_COMPILER_EFFORT` | `episode_compiler.py:122-123` | `"gemini-4-hydrogen-high"`, `"high"` | Reuse defaults + support `PLATODOOM_AGY_COMPILER_MODEL` / `PLATODOOM_AGY_COMPILER_EFFORT`. |
| `_invoke_headless_agy` CLI flags | `episode_compiler.py:495-520` | `[agy_bin, "--output-format", "json", "--json-schema", schema_path, "--disable-slash-commands", "--dangerously-skip-permissions", "--print-timeout", f"{N}s", "--add-dir", dir, "--print", prompt]` | Mirror exact flags in `image_prompt_compiler.py`. |
| `_terminate_process_gracefully` + `start_new_session` | `rsi/agy_runner.py:345-386, 458-470` | `subprocess.Popen(..., start_new_session=(os.name == "posix"))` + `os.killpg(pgid, SIGTERM)` → 3s wait → `os.killpg(pgid, SIGKILL)` | **CRITICAL IMPROVEMENT OVER `episode_compiler.py`:** `episode_compiler._invoke_headless_agy` uses `subprocess.run()` without process-group cleanup. Implement `Popen(..., start_new_session=(os.name == "posix"))` + `os.killpg` teardown in `image_prompt_compiler.py` on timeout (while honoring an injectable `subprocess_fn` for unit tests!). |

### 4.3 `platodoom/gemini_compiler.py` & `platodoom/person_ortho.py` (Read-Only Reference — DO NOT MODIFY)
| Symbol | Location | Exact Signature / Behavior | Reuse / Adaptation Notes |
|---|---|---|---|
| `resolve_compiler_gemini_api_key` | `gemini_compiler.py:80-108` | `resolve_compiler_gemini_api_key(*, api_key=None, config=None, env=None) -> Tuple[str, str]` | Reuse directly (`PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `config["films"]["gemini_api_key"]` → `~/.platodoom/config.json`). |
| `resolve_compiler_model_id` | `gemini_compiler.py:111-132` | `resolve_compiler_model_id(*, model_id=None, config=None, env=None) -> str` | Reuse directly (`PLATODOOM_GEMINI_COMPILER_MODEL` → `batch`/`films` config → `"gemini-2.5-flash"`). |
| `_sanitize_schema_for_legacy_genai`, `_extract_text_from_genai_response`, `GEMINI_REST_API_BASE` | `gemini_compiler.py:61, 135-171` | OpenAPI schema sanitizer, candidate text extractor, REST endpoint base | Reuse directly in `image_prompt_compiler.py`'s multimodal Gemini caller. |
| `FatalGeminiAuthOrBillingError`, `_classify_gemini_fatal_error` | `person_ortho.py:49-60`, `gemini_compiler.py:55` | Classifies 401/402/403 fatal auth/billing errors (`0` retries) | Reuse to fail fast; map missing key to `FilmsError("GEMINI_NOT_CONFIGURED", ..., status_code=503)` per FS-040 §3.1 & §6 #5. |
| **Multimodal Gap in `gemini_compiler.py`** | `gemini_compiler.py:174-350` | `invoke_gemini_structured_json` & `_call_gemini_rest_fallback` ONLY accept text `user_prompt` (zero image parts!) | **Do NOT call `invoke_gemini_structured_json` blindly for `N >= 1` edits!** Implement multimodal parts inside `image_prompt_compiler.py`: `google.genai.types.Part.from_bytes(data=img_bytes, mime_type=mime)` for SDK path and `{"inlineData": {"mimeType": mime, "data": b64_str}}` for stdlib HTTPS REST fallback, keeping `gemini_compiler.py` untouched. |

---

## 5. Required Code Additions, Edits, Callers & Regression Guardrails

### 5.1 New File: `platodoom/image_prompt_compiler.py`
- **Cold Import Rule:** Pure stdlib imports ONLY at top level (`base64`, `concurrent.futures`, `json`, `math`, `os`, `pathlib`, `re`, `signal`, `subprocess`, `tempfile`, `time`, `typing`, `urllib.*`). Lazy-import `PIL.Image` / `PIL.ImageOps` inside downscaler and `google.genai` inside Gemini path.
- **Public API Surface to Provide:**
  1. `QWEN_IMAGE_2_1_T2I_SYSTEM_PROMPT`, `QWEN_IMAGE_2_1_EDIT_SYSTEM_PROMPT`, `QWEN_IMAGE_2_1_COMPILE_JSON_SCHEMA`, `IMAGE_MAX_PIXELS = 1_048_576`, `HARD_IMAGE_COMPILE_TIMEOUT_SEC = 60.0`.
  2. `lint_qwen_image_prompt(prompt: str, reference_count: int = 0) -> Dict[str, Any]` (`<= 5 ms`, zero I/O):
     - Enforces all 5 FS-040 §3.4 lint rules: `SPACED_IMAGE_TAG` (matches `<image 1>`, `<Image 2>`, `[image1]`, `Picture 1`, `<Picture 1>` with 1-click `suggested_prompt` rewriting to `<image1>`..`<imageN>` for `N >= 2`), `OUT_OF_RANGE_IMAGE_TAG` (`<imageK>` where `K > N` or `N == 0`, severity `"error"`), `UNREFERENCED_MULTI_REF_SLOTS` (`N >= 2` with unmentioned slots), `SINGLE_EDIT_EXPLICIT_TAG` (`N == 1` containing `<image1>`), `RATIO_OR_RES_IN_PROMPT` (`16:9`, `2048x2048`, `2K`, `4K`, `8K`, etc.).
     - Returns `{ok: True, valid: bool, warnings: [...], suggested_prompt: Optional[str]}`.
  3. `get_image_prompt_compiler_backends(*, config=None, env=None) -> Dict[str, Any]`:
     - Fast (`< 50 ms`) availability check for `agy-local` (`_resolve_agy_binary`) and `gemini` (`resolve_compiler_gemini_api_key`), returning `{default_backend: "agy-local", backends: {"agy-local": {...}, "gemini": {...}}}`.
  4. `resolve_compiler_canvas_dimensions(*, wh_ratio: str, ratio_follow: str, resolution_tier: str, references: Sequence[Mapping[str, Any]]) -> Dict[str, Any]`:
     - Deterministic resolver for FS-040 §3.5: maps `ratio_follow` (`<imageK>`) → `aspect_ratio_spec = f"match_image_{k}"` + `compute_match_image_dimensions(...)`, or `wh_ratio` (`"16:9"`, etc., or arbitrary `"W:H"`) → preset / multiple-of-32 dimensions within `[512, 2752]` & `<= 4,300,800` px.
  5. `compile_qwen_image_prompt(...) -> Dict[str, Any]`:
     - Validates `prompt`, `references` (`0..10`), `transparent_background`, `resolution_tier`, `backend` (`"agy-local"` or `"gemini"`).
     - Resolves/downloads GCS references via `store` (`ImageStudioGCSStore` / `FilmsGCSStore`) with `<= 4` threads, stages downscaled copies (`<= 1,048,576` px) into `0o700` temp dir, purges temp dir unconditionally in `try/finally`.
     - Executes `agy-local` (with POSIX process-group timeout cleanup, `--json-schema`, `--add-dir <0o700_dir>`, zero MCP) OR `gemini` (multimodal inline image bytes + structured JSON schema), bounded to `<= 60.0s`.
     - Runs post-compile normalization & strict rule verification (T2I declarative / zero commands / zero buzzwords / zero ratio strings / `ratio_follow == ""`; Edit single-paragraph `\n`-free / no `<image1>` when `N == 1` / zero-space `<image1>..<imageN>` & no out-of-range tags when `N >= 2` / mutual exclusivity of `wh_ratio` & `ratio_follow`), runs at most **1 bounded repair retry** feeding exact violation back inside remaining timeout budget, fails fast with `FilmsError("INVALID_COMPILED_PROMPT", ..., status_code=502)` if still broken.
     - Returns `{ok, mode, raw_prompt, compiled_prompt, effective_prompt, wh_ratio, ratio_follow, recommended_dimensions, syntax_warnings, compiler_backend, elapsed_ms}`.

### 5.2 Edited File: `platodoom/films.py`
| Section & Exact Lines | Current State | Required Part 2 Edit |
|---|---|---|
| `FILMS_MODES_REGISTRY["image"]` (`L177-L198`) | Still describes `diffusers` `QwenImage21Pipeline` / `FlowMatchEulerDiscreteScheduler` / `Full BF16`. | Update `workflow_engine` / `sampling_profile` text to ComfyUI (`euler`, `simple`, `40` steps, `cfg: 1.0`, `bf16` / `int8_convrot`), while preserving every key asserted by `tests/test_fs037_part2_films_api_and_ui.py:130-149`. |
| `FilmsLocalServer.__init__` (`L19710-L19747`) | Accepts `agy_runner_fn`, `image_studio_worker_fn`, `image_studio_now_fn`, `config`, `env`, `gcs_store`. | Add optional `genai_client_fn: Optional[Callable[..., Any]] = None` attribute (`self._genai_client_fn`) so `POST /api/image-studio/compile-prompt` & `jobs` `auto_compile` are cleanly testable for both `agy-local` and `gemini` backends. |
| `GET /api/image-studio/status` (`L22806-L22810`) | Returns `store.get_session_status(reconcile_stale_jobs=True)` only. | Merge `compiler_backends` from lazy `get_image_prompt_compiler_backends(config=owner._config_override, env=owner.env)` and expose active session `backend`, `precision`, `execution_mode` cleanly (while keeping all existing FS-037 keys intact). |
| `POST /api/image-studio/session/boot` (`L22812-L22841`) | Passes `mode`, `idle_timeout_min`, `session_soft_limit_sec`, `headless`; **omits `precision`**. | Extract `precision = body.get("precision")` (when `"precision" in body` else default `"bf16"`) and pass `precision=precision` into `store.boot_session(...)`. |
| **NEW** `POST /api/image-studio/lint-prompt` (insert near `L22806`) | Missing. | Under existing `/api/` cookie + CSRF guard (`L20697`), parse JSON body (`prompt`, `reference_count`), validate types fail-fast (`400`), invoke `lint_qwen_image_prompt(...)` in `< 5 ms`, return `200`. |
| **NEW** `POST /api/image-studio/compile-prompt` (insert near `L22806`) | Missing. | Under existing `/api/` cookie + CSRF guard, parse JSON body (`prompt`, `references`, `transparent_background`, `resolution_tier`, `backend`), invoke `compile_qwen_image_prompt(...)` passing `owner._get_image_studio_store()`, `config=owner._config_override`, `env=owner.env`, `agy_runner_fn=owner._agy_runner_fn`, `genai_client_fn=owner._genai_client_fn`. Zero GCS mutations. |
| `POST /api/image-studio/jobs` (`L22932-L22938`) | Passes `body` raw to `store.create_job(body)`. | Support `auto_compile` (if `prompt_mode == "compiled"` and `compiled_prompt` omitted/empty, compile locally first via `compile_qwen_image_prompt` and populate `compiled_prompt`, `raw_prompt`, `compiler_backend`, `compiler_ratio_suggestion`, `syntax_warnings`); resolve `aspect_ratio_spec == "auto"` from `compiler_ratio_suggestion` into concrete preset / `match_image_K` / explicit `(width, height)` before calling `store.create_job(job_payload)`. Keep raw callers without `prompt_mode` 100% backward-compatible. |
| Image Studio CSS (`L5591-L5855`) | Styles session bar, ref tray, prompt panel, advanced drawer, gallery cards. | Add clean utility-only styles for prompt mode segmented switch, compiled prompt preview box, ratio recommendation chip, inline syntax lint bar (warn/error + `Fix Tags` button), and collapsible raw/compiled prompt disclosure on gallery cards. |
| Image Studio HTML (`L7032-L7230`) | Static `Full BF16` pill; no `Weights` selector; single prompt textarea; no prompt mode toggle / compile button / compiled preview / lint bar; `#imgConditionResSelect` lacks `0` and has `1-3 refs only` hint; lacks KV Cache Device & Precision controls. | Add `imgWeightPrecisionSelect` (`bf16`/`int8_convrot`/`auto`), Prompt Mode toggle (`Compiled (Qwen 2.1)` default / `Raw / Verbatim`), `Compile Prompt` button + compiler backend selector/badge, editable Compiled Prompt preview textarea + ratio chip, live Syntax Lint banner + `Fix Tags`, `Native (0 — No Upscale)` in `#imgConditionResSelect`, `KV Cache Device` (`auto`/`gpu`/`cpu`/`off`) & `KV Cache Precision` (`default`/`int8`) in `#imgAdvancedDrawer`. **Preserve all 35 DOM IDs tested in `test_fs037_part2_films_api_and_ui.py:893-931` and avoid ALL FS-034 banned markup strings (`test_fs034_studio_declutter_and_previews.py:362-425`, notably `< 10 ms`, `PNG · JPEG · WebP`, `<footer`).** |
| Image Studio JS Controller (`L17910-L19290`) | **4 existing defects to remediate for FS-040:**<br>1. `formatImgSessionLabel()` (`L18061-L18100`) hardcodes `"Downloading Model (33.2 GB)"` and doesn't display `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)`.<br>2. `bootImageStudioSession()` (`L18181-L18200`) does not send `precision`.<br>3. **Retired VRAM clamp + JS falsy-`0` bug:** `syncImgAfterRefMutation` (`L18310`), `renderImgAdvancedControls` (`L18631-L18649`), `submitImageStudioJob` (`L19081`: `Number(...) || 1024`), and `change` handler (`L19248`: `Number(val || 1024)`) both lock `N >= 4` to `1024` AND silently turn `condition_resolution = 0` (`Native`) into `1024`!<br>4. `submitImageStudioJob()` (`L19105`) hardcodes `use_kv_cache: true` without `kv_cache_device`/`kv_cache_dtype`/prompt-compiler fields. | 1. Render `ComfyUI · <PRECISION> · <GPU> (<VRAM> GiB)` in session pill & wire `precision` in boot.<br>2. Default `imgState.promptMode = "compiled"`, wire `Compile Prompt` → `/api/image-studio/compile-prompt`, editable Compiled Prompt preview, `Auto (Compiler Recommended)` in `#imgAspectSelect` (operator explicit selection always wins), and live syntax lint + 1-click `Fix Tags`.<br>3. Remove `N >= 4` multi-ref clamp completely; parse `conditionResolution` strictly (`parseInt(val, 10)` checking `Number.isInteger(n)`) so `0` stays `0`.<br>4. Wire `kv_cache_device`, `kv_cache_dtype`, and set `use_kv_cache: kvCacheDevice !== "off"` (avoiding `400 INVALID_KV_CACHE_SETTING`).<br>5. Add collapsible Raw/Compiled prompt toggle in `renderImgGallery()` (`L18898-L18901`), gracefully rendering historical FS-037 jobs without `compiled_prompt`; reset stale compiled preview in `editImageStudioOutput()`.<br>6. Keep single `<script>` block 100% valid under `node --check`. |

### 5.3 Edited Files: Runtime Bundle Manifests (Exact Parity Required)
- `platodoom/bundle.py` (`L133`): Add `"platodoom/image_prompt_compiler.py",` immediately before `"platodoom/image_studio.py",`.
- `bin/platodoom.mjs` (`L121`): Add `"platodoom/image_prompt_compiler.py",` at the exact same index before `"platodoom/image_studio.py",`.
- **Upstream Callers / Tests Checked:** `tests/test_batch_architecture_and_ui.py:1383`, `tests/test_fs029_native_engine_lifecycle_no_timers.py:225`, `tests/test_fs030_visual_retention_controls.py:150`, `tests/test_fs037_part1_image_studio_engine.py:1561` all assert exact list equality between `platodoom/bundle.py` and `bin/platodoom.mjs`.

### 5.4 Upstream Callers & Downstream Consumers Verified Unaffected
- `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`: Dispatch `platodoom films image` and `/films image` to `FilmsLocalServer` via `/?workspace=image` — requires zero edits.
- `platodoom/image_studio.py`: Already implements Part 1 job schema, `precision` forwarding, `condition_resolution = 0`, `kv_cache_device`/`kv_cache_dtype`, and `normalize_job_record_for_read` — requires zero edits.
- `notebooks/Qwen_Image_2_1_Studio.ipynb` & `platodoom/films_colab.py`: Already consume `effective_prompt`, `condition_resolution`, `kv_cache_device`, `kv_cache_dtype`, and `WEIGHT_PRECISION` — requires zero edits.
- Existing tests requiring zero regressions: `tests/test_fs037_part1_image_studio_engine.py`, `tests/test_fs037_part2_films_api_and_ui.py`, `tests/test_fs040_part1_comfyui_worker_and_store.py`, `tests/test_fs034_studio_declutter_and_previews.py`.

