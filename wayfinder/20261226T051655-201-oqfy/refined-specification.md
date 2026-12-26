# Refined Specification (Auto-Bridged Stage 1 for FS-037 Part 1 Run `20261226T051655-201-oqfy`)

## Active FS-037 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T051655-201-oqfy/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261226T051655-201-oqfy/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/image_studio.py`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films_colab.py`, `platodoom/gcs_storage.py` wipe-preservation check, `platodoom/bundle.py`, `bin/platodoom.mjs`, and Part 1 pytest verification suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261226T051655-201-oqfy` for human review and merge before running `scan-plan-implement-fs037-part2.mts`.

## FS-037 PART 1 OF 2 Governance, Upstream Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`). Apply first-principles modeling, root-cause architectural ownership, fail-fast execution, and runtime-reality verification.
- **NON-NEGOTIABLE FULL STANDARD MODEL & ZERO-FABRICATION MANDATE (§1, §2):**
  - Load and run ONLY the **full unquantized `bfloat16` `Qwen/Qwen-Image-2.1`** standard model (`num_inference_steps = 40` default) via official Hugging Face `diffusers` **`QwenImage21Pipeline`** (`dtype=torch.bfloat16`).
  - Strictly FORBIDDEN: `Qwen/Qwen-Image-2.1-Turbo`, GGUF/INT8/FP8/NF4 community quants, `Comfy-Org/Qwen-Image-2.1` ComfyUI workflows, `ngrok`/`cloudflared` tunnels, or invented pipeline args (`QwenImage21Pipeline` has NO `mask_image` and NO `guidance_scale` — it uses `true_cfg_scale` and passes any mask/annotated image inside `image=[...]`).
- **STRICT PART 1 SCOPE ONLY (Part 2 Deferred to `scan-plan-implement-fs037-part2.mts`):**
  - **IN SCOPE:**
    1. **New Pure-Stdlib Module `platodoom/image_studio.py` (§2, §3.1, §4.1, §6):**
       - Enforce EVERY verified `Qwen/Qwen-Image-2.1` contract fail-fast: non-empty prompt (`EMPTY_PROMPT`), `0 <= N <= 10` ordered references (`TOO_MANY_REFERENCE_IMAGES`, tags `<image1>..<image10>`, mode `t2i` / `single_edit` / `multi_ref`), explicit multiple-of-32 `width`/`height` within `[512, 2752]` and pixel area `<= 4,300,800` (`INVALID_DIMENSIONS`), official 2K & 1K preset tables + deterministic `Match <imageK>` calculator (`calculate_dimensions`), `condition_resolution` in `{1024, 1536, 2048}` capped at `<= 1024` when `N >= 4` (`CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`), native RGBA alpha preservation & official transparent-background prompt wrapper (`This is an RGBA image with transparency. <prompt>. The image has alpha channel and the background is transparent.`), `num_inference_steps` in `[10, 60]` (default `40`), strict CFG pairing (`true_cfg_scale > 1.0` requires non-empty `negative_prompt` and vice versa -> `INVALID_CFG_CONFIGURATION`, default `1.0` / `None`), `num_images_per_prompt` in `[1, 4]` (default `1`), deterministic 32-bit `seed`, fixed `use_kv_cache = True`.
       - Implement the `{GCS Single Source of Truth}` `ImageStudioGCSStore` under `image_studio/` (`session/active.json` with OCC CAS fencing & `45s` staleness detection + `WORKER_LOST` dead-job recovery, `session/control.json` shutdown signaling, `uploads/<upload_id>/<filename>` RGBA-preserving direct staging, `inbox/<job_id>.json` O(waiting) FIFO dispatch, `jobs/<job_id>/job.json` CRUD/cancel/delete, strictly scoped `image_studio/` & `refs/` media path validation rejecting traversal, and server-side GCS `copy_or_move_object` promotion into `refs/{people,scenes,assets,styles}/` with conflict handling).
    2. **New Tracked Colab Notebook `notebooks/Qwen_Image_2_1_Studio.ipynb` (§2, §3.1, §4.3, §5):**
       - Metadata: `accelerator: 'GPU'`, `colab.gpuType: 'A100'`, `colab.machine_shape: 'hm'`. Stamped `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`. Zero hardcoded secrets.
       - **Cell 1:** `HeadlessGCSColabClient` (zero Drive OAuth popups), hardware pre-flight gates (GPU VRAM `< 21.0 GiB` -> hard fail `INSUFFICIENT_GPU_VRAM`; `>= 70.0 GiB` -> `a100_80gb_resident`; `21.0–69.9 GiB` -> `cpu_offload_vae_tiling` with mandatory `>= 48.0 GiB` host RAM -> hard fail `INSUFFICIENT_HOST_RAM`; NVMe `< 45.0 GiB` free -> hard fail `INSUFFICIENT_NVME_SPACE`), OCC CAS claim of `image_studio/session/active.json` (`state: 'booting'`).
       - **Cell 2:** Idempotent install/check of `torch>=2.4.0`, `transformers>=5.17`, `diffusers>=0.43.0` (verifying `from diffusers import QwenImage21Pipeline`, falling back to `git+https://github.com/huggingface/diffusers` only if missing), `accelerate`, `pillow`, `huggingface_hub[hf_transfer]`.
       - **Cell 3:** Resolve `HF_TOKEN` from Colab Secrets / env (never hardcoded), download full BF16 `Qwen/Qwen-Image-2.1` (`33.2 GB`) to `/content/hf_cache` (skipping if already cached on VM), load `QwenImage21Pipeline.from_pretrained('Qwen/Qwen-Image-2.1', dtype=torch.bfloat16)`, apply `.to('cuda')` (`>= 70 GiB`) or `pipe.enable_model_cpu_offload()` + `pipe.vae.enable_tiling()` (`< 70 GiB`), mark `active.json` `state: 'ready'`.
       - **Cell 4:** Background `5s` heartbeat thread (detecting session superseding), `1.5s` poll loop on `session/control.json` and `inbox/`, FIFO claim by sorted `job_id`, RGBA-preserving reference download, sequential `batch_size=1` variation loop with deterministic incremented seeds, `callback_on_step_end` throttled GCS progress (`Step k/N`) + `cancel_requested` check setting `pipe._interrupt = True`, lossless PNG RGBA output upload + atomic `job.json` completion + inbox delete + `gc.collect()`/`torch.cuda.empty_cache()`, per-job error isolation returning to `ready`, and clean `active.json` `offline` (`unassign_invoked: true`) + deterministic unassign receipt marker + `google.colab.runtime.unassign()` on user shutdown, `idle_timeout`, `soft_limit`, or `superseded`.
    3. **Isolated Colab Staging & Auto-Run in `platodoom/films_colab.py` (§3.1, §4.3, §6):**
       - Add `build_configured_image_studio_notebook_dict`, `stage_image_studio_colab_notebook`, `launch_image_studio_on_colab`, `get_image_studio_colab_autorun_status`, and `stop_image_studio_colab_autorun` reusing `_stamp_param_line`, `_assert_notebook_has_no_hardcoded_secrets`, `sync_notebook_shell_to_drive` (`open_tab` failing fast on `DRIVE_AUTH_REQUIRED`), and a dedicated isolated `_IMAGE_STUDIO_AUTORUN_STATE` + browser profile slug `films_image_studio` with deterministic `runtime.unassign()` receipt recognition (zero interference with MiniMax `_AUTORUN_STATE` / `_BATCH_AUTORUN_STATE`).
    4. **`wipe-videos` Safety & Bundle Manifest Sync:** Verify `wipe_all_generated_videos` in `platodoom/gcs_storage.py` strictly preserves `image_studio/` and `refs/`, and sync `platodoom/image_studio.py` + `notebooks/Qwen_Image_2_1_Studio.ipynb` into `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do **NOT** edit `platodoom/films.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..036*.mts`, `.sandcastle/scan-plan-implement-fs037-part2.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 files and verification suites.
- **Runtime Verification Hygiene:** Write and execute comprehensive `pytest` tests (`tests/test_fs037_part1_image_studio_engine.py`) verifying: every §2 validation/error-code rule (`0..10` refs, `11` rejected, `<image1>..<image10>`, 2K/1K/Match-`<imageK>` multiple-of-32 math, `condition_resolution > 1024` with `>= 4` refs rejected, RGBA alpha preservation & prompt wrapper, strict CFG pairing, `steps`/`num_images`/`seed`), full GCS store lifecycle with real in-memory/mock GCS HTTP/CAS backend (`active.json` fencing, `45s` staleness -> `WORKER_LOST`, `inbox/` FIFO, cancel, delete, server-side `refs/` promotion, traversal rejection, `wipe-videos` preservation), notebook JSON/AST syntax check + simulated execution of Cell 1 hardware gates (`< 21 GiB` T4 fail, A100-40GB `< 48 GiB` RAM fail, A100-40GB High-RAM `cpu_offload_vae_tiling`, A100-80GB `a100_80gb_resident`, `< 45 GiB` NVMe fail) & Cell 4 worker loop (T2I, single edit, multi-ref, RGBA output, mid-step cancel via `pipe._interrupt`, per-job OOM recovery, shutdown/idle/superseded `runtime.unassign()`), `films_colab.py` `open_tab` Drive sync + `DRIVE_AUTH_REQUIRED` fail-fast + zero-secret guard + isolated `films_image_studio` Auto-Run concurrency with MiniMax `_AUTORUN_STATE`, bundle manifest parity, plus existing regression suites (`tests/test_colab_drive_notebook_sync.py`, `tests/test_fs033_wipe_and_metadata.py`).

## Seed Specification (`functional_specification_037.md`)
# Functional Specification 037: Live Interactive `Qwen/Qwen-Image-2.1` Image Studio in `platodoom films` (No-Tunnel GCS-Backed Warm Colab Worker)

**Document ID:** `functional_specification_037`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio UI & Loopback HTTP API, CLI/REPL `/films image` Mode Dispatch, Colab Notebook Staging & Isolated Auto-Run Lifecycle, `{GCS Single Source of Truth}` Image Studio Namespace, and Dedicated Tracked Colab Live Worker Notebook `notebooks/Qwen_Image_2_1_Studio.ipynb`)  
**Builds On:**
- [functional_specification_024.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_024.md) (Local Studio Modes & CLI Dispatch)
- [functional_specification_032.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_032.md) (Manual 1-Click Google Drive Launcher Shell Sync & Isolated Selenium Auto-Run)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Studio UI Utility-Only Layout)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`) and `RULE[user_global]`.

**Verified Authoritative Primary Sources:**
- `Qwen/Qwen-Image-2.1` (Official Hugging Face Repository):
  - `README.md` (Unified text-to-image, single/multi-image editing up to `10` reference images, native RGBA transparency prompt format, official 2K aspect-ratio presets, `40`-step default, `enable_model_cpu_offload()`)
  - `model_index.json` (`QwenImage21Pipeline`, `Qwen3VLProcessor`, `FlowMatchEulerDiscreteScheduler`, `Qwen3VLForConditionalGeneration`, `QwenImage21Transformer2DModel`, `AutoencoderKLQwenImage21`)
  - `text_encoder/config.json` (Qwen3-VL 8B `bfloat16`, 36 layers, `hidden_size: 4096`, 4 shards totaling `17.5 GB`)
  - `transformer/config.json` (7.1B 32-layer single-stream DiT `bfloat16`, `in_channels: 64`, `causal_condition: true`, 2 shards totaling `14.3 GB`)
  - `vae/config.json` (64-channel RGBA VAE, `in_channels: 4`, `out_channels: 4`, `scale_factor_spatial: 16`, `1.4 GB`)
  - `scheduler/scheduler_config.json` (`FlowMatchEulerDiscreteScheduler`, `use_dynamic_shifting: true`, `shift_terminal: 0.02`)
  - `LICENSE` (Qwen Research License Agreement, Sept 20, 2026 — Non-Commercial / research & evaluation only)
- `QwenLM/Qwen-Image-2.1` (Official GitHub Repository):
  - `README.md` (Installation `torch>=2.4.0`, `transformers>=5.17`, `diffusers`, `accelerate`, `pillow`; prefix KV cache reuse; local/circle/mask editing conventions)
  - `prompt_rewrite/prompts/system_prompt_edit.txt` (Mandatory `<image1>`, `<image2>`, ... tagging for `N >= 2` inputs; natural phrasing with zero tags for `N == 1`; identity preservation via reference pointer rather than verbal face re-description; exclusion of pixel dimensions/aspect ratios from prompt text)
  - `prompt_rewrite/prompts/system_prompt_t2i.txt` (Declarative frame descriptions, double-quoted literal text rendering, exclusion of aspect ratios/quality buzzwords)
- `huggingface/diffusers` (`src/diffusers/pipelines/qwenimage21/pipeline_qwenimage21.py` & `docs/source/en/api/pipelines/qwenimage21.md`):
  - Exact `QwenImage21Pipeline.__call__` contract (`prompt`, `image`, `negative_prompt`, `true_cfg_scale=1.0`, `height`, `width`, `num_inference_steps=40`, `num_images_per_prompt=1`, `generator`, `callback_on_step_end`, `output_resolution=1024`, `use_kv_cache=True`)
  - Exact internal vision-prompt prefix injection (`<image1><|vision_start|><|image_pad|><|vision_end|> <image2>...`)
  - Dual-path RGBA preprocessing (4-channel RGBA to VAE; alpha composited over white `(255, 255, 255)` for Qwen3-VL vision encoder)
  - `output_resolution` resize behavior (controls condition-image resizing AND default output ratio inheritance from `image[-1]` when `width`/`height` are omitted)
  - `transformers >= 5.0` final-RMSNorm neutralization hook inside `QwenImage21Pipeline`
  - Step-level interruption support (`interrupt` flag checked per denoising step)

---

## 1. Non-Negotiable Mandate, Scope Boundaries & Preserved Invariants

> **READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Strictly Implementation-Free Requirements:** This specification exhaustively defines desired `{functionality}`, external model/API/GCS/UI/CLI contracts, state transitions, operational budgets, edge cases, failure modes, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal function implementations, and mechanical diffs.
> 2. **Full Official Standard Model Only (Zero Shortcuts, Zero Fabrication):**
>    - The Colab worker MUST load and execute the **full, unquantized `bfloat16` `Qwen/Qwen-Image-2.1` checkpoint** directly via Hugging Face's official **`diffusers` `QwenImage21Pipeline`** (`num_inference_steps = 40` default).
>    - Do **NOT** substitute `Qwen/Qwen-Image-2.1-Turbo`, GGUF quants, INT8/FP8/NF4 community repacks, or ComfyUI repackaged weights (`Comfy-Org/Qwen-Image-2.1`).
>    - Do **NOT** invent unsupported pipeline arguments (e.g., `QwenImage21Pipeline` has **no** `mask_image` kwarg and **no** `guidance_scale` kwarg — it uses `true_cfg_scale` and passes any separate mask/annotated image inside `image=[...]`).
> 3. **Warm On-Demand Notebook Architecture (Boot Once → Use Live via `platodoom films` UI → Shut Down Cleanly):**
>    - Because downloading `33.2 GB` of full BF16 weights from Hugging Face to Colab NVMe takes `~2.5–4.5 minutes` while a single A100 generation takes `~15–45 seconds`, the system MUST operate as a **live, boot-once interactive Colab worker** rather than booting a fresh Colab VM for each individual image prompt.
>    - All communication between the local `platodoom films` Studio UI and the live Colab GPU worker MUST flow **exclusively through `{GCS Single Source of Truth}` (`gs://<bucket>/`, GCP project `986841091516`) with ZERO network tunnels** (no `ngrok`, no `cloudflared`, no exposed public HTTP endpoints, no tunnel auth tokens, no copy/pasting URLs).
> 4. **Strict Subsystem Isolation & Zero Regression:**
>    - Image generation/editing produces **still PNG/RGBA assets**, NOT 24 FPS MP4 videos with audio tracks, CRT video watermarks, or vertical feed catalog entries. Therefore, `Qwen/Qwen-Image-2.1` MUST live in its own **3rd top-level workspace tab (`Image Studio`)** inside `platodoom films` and its own dedicated GCS prefix (`image_studio/`), keeping video `channels/`, `feeds/catalog.json`, MiniMax-H3 `{Direct Studio Notebook}`s, `{FIFO Batch Notebook}`s (`queue/{episodes,swap}/`), and `{Public TikTok-Style Website}` (`web/` + SSH Server Mac Web API) **100% untouched**.
> 5. **Fail Fast, Never Mask Failures:**
>    - Missing GCS configuration, missing/expired Drive write auth on `open_tab`, insufficient GPU VRAM (`< 21 GiB`), insufficient host RAM for CPU-offloaded BF16 weights (`< 48 GiB` when VRAM `< 70 GiB`), invalid/corrupt reference images, `> 10` reference images, non-multiple-of-32 dimensions on strict API calls, or stale/dead Colab worker sessions MUST fail loudly with actionable structured error codes — NEVER silently falling back to a blank `#create=true` Colab tab, silently truncating references, silently flattening RGBA alpha channels, or silently hanging on a dead worker.

### 1.1 Exact Feature Surface Matrix

| Surface | Included in FS-037? | Scope Summary |
|---|---|---|
| **Local `platodoom films` → `Image Studio` (3rd Top-Level Tab)** | **YES** | Live Colab session lifecycle (`Boot & Open in Colab ↗`, `Boot & Auto-Run ▶`, live status/GPU/VRAM/step readout, `Shut Down GPU`), Prompt + `0..10` Reference Image / Edit composer, Aspect Ratio & 2K/1K sizing, Native RGBA Transparency toggle, Live Progress + Cancel, In-App Output Gallery, `Edit This Image`, `Use as Reference`, `Save to Reference Library` (`people`/`scenes`/`assets`/`styles`) |
| **Local `platodoom films` → `Reference Library` Tab** | **BRIDGE ONLY** | Unchanged layout; reads/receives newly promoted PNGs from Image Studio (`refs/{people,scenes,assets,styles}/`) and exposes existing library images to Image Studio's picker |
| **CLI / REPL Shortcut (`platodoom films image` / `/films image`)** | **YES** | Registered in `FILMS_MODES_REGISTRY` (`platodoom films modes`); opens `platodoom films` directly to the `Image Studio` tab (`?workspace=image`) |
| **Tracked Colab Notebook (`notebooks/Qwen_Image_2_1_Studio.ipynb`)** | **YES** | Headless GCS auth, `HF_TOKEN` authenticated download of full `Qwen/Qwen-Image-2.1` BF16 to local NVMe, VRAM-aware A100-80GB resident vs. A100-40GB CPU-offload + VAE tiling, no-tunnel GCS live worker loop, per-step progress + cancellation, atomic PNG + metadata publish, clean `runtime.unassign()` on shutdown or idle timeout |
| **MiniMax-H3 `Channels Studio` (`ref2va`, `character_swap`)** | **UNTOUCHED** | Zero changes to channels, episode/swap notebooks, `_AUTORUN_STATE`, or `feeds/catalog.json` |
| **`{FIFO Batch Notebook}` Drainers (`queue/{episodes,swap}/`)** | **UNTOUCHED** | Zero changes to overnight FIFO batch drainers |
| **`{Public TikTok-Style Website}` (`web/` + `web_api.py`)** | **OUT OF SCOPE** | Strictly local `platodoom films` Studio only (also respects Qwen's Non-Commercial Research License) |

---

## 2. Authoritative `Qwen/Qwen-Image-2.1` Upstream Input & Execution Contracts

Every validation rule, UI default, GCS job payload, and Colab notebook invocation MUST honor the exact verified contracts of `Qwen/Qwen-Image-2.1` and `diffusers` `QwenImage21Pipeline`:

### 2.1 Unified Modes & Reference Slot Contract (`0..10` Images)
A single unified pipeline handles all three user intents seamlessly based on the ordered `references` list (`0 <= N <= 10`):

| Mode | `references` Count (`N`) | What `QwenImage21Pipeline` Receives | Official Prompt Tagging Convention (`system_prompt_edit.txt`) |
|---|---:|---|---|
| **Text-to-Image (Create)** | `0` | `image=None` | Declarative English description of what is in the finished frame; exact visible text wrapped in straight double quotes `"..."`; zero resolution/aspect-ratio text in the prompt. |
| **Single-Image Edit** | `1` | `image=[pil_1]` | Direct editing instruction (`"Change..."`, `"Replace..."`); refer to the image naturally (`"the image"`), **NOT** `<image1>`. State preserved elements cleanly by role without verbally re-describing preserved faces. |
| **Multi-Reference Generation / Multi-Image Edit** | `2..10` | `image=[pil_1, ..., pil_N]` | **Mandatory `<image1>`, `<image2>`, ..., `<imageN>` tags** matching exact 1-based slot order (`pipeline_qwenimage21.py` automatically prepends `<image1><|vision_start|><|image_pad|><|vision_end|> <image2>...` before the prompt). Order matters due to block-causal attention. |

- **Hard Reference Cap:** `0 <= N <= 10`. Any request supplying `N > 10` MUST fail fast with HTTP `400` (`TOO_MANY_REFERENCE_IMAGES`).
- **Local / Targeted Edits:** Because `QwenImage21Pipeline` accepts **no separate `mask_image` parameter**, local edits operate natively through:
  1. Spatial natural-language targeting on `<image1>` (or the single input image),
  2. Uploading a circle-annotated / painted-markup image directly into Slot 1 and describing edits inside each marked region (instructing removal of the markings), or
  3. Attaching a separate mask image as an additional ordered slot (e.g., `<image2>`) and referencing both `<image1>` and `<image2>` in the prompt.
- **Verbatim User Prompt Integrity:** The system MUST transmit the operator's prompt **verbatim** to `QwenImage21Pipeline` (except for the explicit user-opted RGBA wrapper in §2.3 when toggled ON). Zero silent LLM rewriting or unrequested prompt mutation; zero loading of the separate 9B `PE-T2I`/`PE-I2I` rewriter checkpoints onto the image worker GPU.

### 2.2 Explicit Dimension, Aspect Ratio & `output_resolution` Contract
Because `QwenImage21Pipeline.__call__` defaults `output_resolution = 1024` (which silently downscales omitted dimensions to 1K, silently inherits aspect ratio from **`image[-1]` (the LAST image)**, and resizes every condition image to `output_resolution²` total pixels), `platodoom films` MUST eliminate all implicit sizing ambiguity:

1. **Mandatory Multiple-of-32 Enforcement:** Every target `(width, height)` MUST be strictly positive integers divisible by **`32`** (`vae_scale_factor * 2 = 16 * 2 = 32`), within `[512, 2752]` per side and total pixel area `<= 4,300,000` (`~2048×2048` 2K ceiling, e.g., `2400×1792 = 4,300,800` → exact ceiling `4,300,800` pixels). Any raw API submission supplying non-multiple-of-32 dimensions or dimensions exceeding the official 2K envelope MUST fail fast with HTTP `400` (`INVALID_DIMENSIONS`).
2. **Official Resolution Tier & Aspect-Ratio Preset Table:**

| Aspect Ratio | **2K Native (Default — Official Qwen Table)** | **1K Fast Draft (1024-Area Equivalents, Mult. of 32)** |
|---|---|---|
| **`1:1`** *(T2I default)* | **`2048 × 2048`** | `1024 × 1024` |
| **`4:3`** | **`2400 × 1792`** | `1184 × 896` |
| **`3:4`** | **`1792 × 2400`** | `896 × 1184` |
| **`3:2`** | **`2528 × 1696`** | `1248 × 832` |
| **`2:3`** | **`1696 × 2528`** | `832 × 1248` |
| **`16:9`** | **`2752 × 1536`** | `1376 × 768` |
| **`9:16`** | **`1536 × 2752`** | `768 × 1376` |

3. **Explicit Canvas Aspect-Ratio Inheritance (`match_image` Mode for Edits):**
   - When `N >= 1` reference images are attached, the UI offers **`Match <imageK>`** (defaulting automatically to **`Match <image1>`** when entering Edit mode from a single image or clicking **Edit This Image**, and selectable across `<image1>..<imageN>` when `N >= 2`) alongside the 7 fixed aspect ratios above.
   - `platodoom films` deterministically computes exact multiple-of-32 `(width, height)` from the chosen image's inspected dimensions using the pipeline's exact area formula:
     $$\text{width} = \operatorname{round}\!\left(\frac{\sqrt{R^2 \cdot (w_0 / h_0)}}{32}\right) \times 32, \qquad \text{height} = \operatorname{round}\!\left(\frac{\text{width} / (w_0 / h_0)}{32}\right) \times 32$$
     where $R = 2048$ for **2K Native** and $R = 1024$ for **1K Fast** (clamped so `width >= 512`, `height >= 512`, and `width * height <= 4,300,800`).
   - Explicit `width` and `height` are ALWAYS written into the job manifest and passed to `QwenImage21Pipeline`, so the pipeline NEVER unexpectedly inherits the aspect ratio of `image[-1]`.
4. **Condition-Image Encoding Resolution (`condition_resolution` → Pipeline `output_resolution`):**
   - Explicitly persisted in the job manifest (`1024` default; optional `1536` or `2048` selector for single-image high-detail 2K edits).
   - **Memory-Safety Guardrail:** When `N >= 4` reference images are attached, `condition_resolution` MUST be capped at **`1024`** (rejected with HTTP `400` `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` if `> 1024` is submitted raw with `>= 4` images) so multi-reference prefix KV cache + Qwen3-VL vision tokens stay bounded within A100 40GB VRAM headroom.

### 2.3 Native Transparency (RGBA) Contract
- **Input Preservation:** Every reference image uploaded to or read from GCS for Image Studio MUST preserve its native alpha channel (PNG/WebP RGBA MUST NOT be flattened to RGB prior to GCS storage or VAE encoding; `QwenImage21Pipeline` internally feeds all 4 RGBA channels to the VAE and composites over white `(255, 255, 255)` exclusively for the Qwen3-VL vision encoder).
- **Output Preservation:** All generated images MUST be saved as **lossless PNG** preserving 4-channel RGBA whenever the VAE outputs transparency (or full RGB/RGBA PNG otherwise).
- **Transparent Background Toggle (`transparent_background: boolean`, default `false`):**
  - When enabled by the operator, the effective prompt sent to the model wraps the user's description using Qwen's verbatim official format (avoiding duplicate wrapping if the user already wrote it):
    > `This is an RGBA image with transparency. <user_prompt>. The image has alpha channel and the background is transparent.`
  - The raw user prompt and the effective formatted prompt are both recorded in job metadata so **Re-run / Edit** preserves the user's clean text.

### 2.4 Exact Sampling, Guidance, Seeding & Progress Contract
- **`num_inference_steps`:** Integer in `[10, 60]`, default **`40`** (official standard checkpoint recommendation).
- **`true_cfg_scale` & `negative_prompt`:**
  - Default: **`true_cfg_scale = 1.0`**, **`negative_prompt = null`** (CFG **OFF** — Qwen-Image-2.1's official trained default).
  - Advanced CFG mode activates ONLY when the operator explicitly supplies **`true_cfg_scale > 1.0`** (bounded `(1.0, 10.0]`) **AND** a non-empty `negative_prompt`. If a raw API request sends `true_cfg_scale > 1.0` without `negative_prompt` (or vice versa with `true_cfg_scale <= 1.0` and a non-empty `negative_prompt`), the API MUST either fail fast with HTTP `400` (`INVALID_CFG_CONFIGURATION`) so the operator is never silently fooled into thinking CFG ran when it didn't.
  - UI clearly notes that enabling CFG (`true_cfg_scale > 1.0`) doubles inference time per step.
- **`num_images_per_prompt`:** Integer in **`[1, 4]`**, default **`1`** (bounded to prevent single-job VRAM OOM on 2K multi-ref runs; when `num_images_per_prompt > 1`, the notebook MAY execute sequentially with incrementing deterministic seeds `seed, seed+1, ...` inside one job to keep peak VRAM constant at `batch_size = 1`!).
- **`seed`:** Explicit non-negative integer (`0 .. 2^31 - 1`), or `null` / `"random"` which resolves deterministically to a random 32-bit integer recorded in the job manifest and output metadata for exact reproducibility.
- **`use_kv_cache`:** Fixed **`true`** (matches `causal_condition: true` in checkpoint config; guarantees prefix KV reuse and deterministic seed reproducibility).
- **Live Step Telemetry & Cancellation:** The Colab worker passes a step callback (`callback_on_step_end`) to `QwenImage21Pipeline` that:
  1. Updates the job's live GCS progress status every few steps (e.g., every 4 steps or `>= 2.0s` cadence: `step_current`, `step_total`, `image_index`, `image_total`, `elapsed_sec`) without flooding GCS on fast steps.
  2. Checks for a GCS cancel signal for the active `job_id` at each progress checkpoint and sets `pipe._interrupt = True` immediately upon cancellation, aborting cleanly and marking the job `cancelled` without crashing or unloading the warm pipeline!

---

## 3. Desired Functional Behavior (`{functionality}` & State Transitions)

### 3.1 Live Colab Image Worker Session Lifecycle (No-Tunnel GCS Architecture)
The Colab notebook (`notebooks/Qwen_Image_2_1_Studio.ipynb`) behaves as a **persistent, warm, single-session GPU worker** controlled entirely through `{GCS Single Source of Truth}` (`gs://<bucket>/image_studio/`):

#### Session State Machine
```text
[offline]
   │  (Operator clicks "Boot & Open in Colab ↗" or "Boot & Auto-Run ▶")
   ▼
[booting] ──(Colab Cell 1 connects GCS & verifies GPU/RAM)──▶ [downloading_model]
                                                                      │
                                   (HF download of 33.2 GB BF16 done) ▼
                                                              [loading_pipeline]
                                                                      │
                                       (QwenImage21Pipeline warmed)   ▼
                                               ┌──────────────────▶ [ready] ◀──┐
                                               │                      │        │
                  (Job finished/cancelled/err) │  (Claims next job)   ▼        │ (Idle heartbeat every 5s)
                                               └──────────────── [generating]  │
                                                                      │        │
      (Operator clicks "Shut Down GPU" OR idle timeout OR soft limit) ▼        │
                                                               [shutting_down] │
                                                                      │
                                         (Emits unassign receipt &    ▼
                                          calls runtime.unassign()) [offline]
```

#### Behavioral Requirements of the Session Lifecycle
1. **Single-Session Fencing (No Split-Brain Workers):**
   - Each boot generates a fresh `session_id` (e.g., `img_sess_<YYYYMMDD_HHMMSS>_<hex6>`) and unique `worker_token`.
   - At startup, the Colab worker atomically claims `image_studio/session/active.json` via GCS OCC CAS (`ifGenerationMatch`), superseding any stale/expired prior session record.
   - If a newer `session_id` claims `active.json` while an older Colab tab is still running, the older worker detects the mismatch on its next heartbeat/poll, logs that it has been superseded, and exits cleanly (`runtime.unassign()`) rather than competing for jobs.
2. **Continuous Heartbeat & Staleness Detection:**
   - While in `downloading_model`, `loading_pipeline`, `ready`, or `generating`, the Colab worker refreshes `image_studio/session/active.json` periodically (every **`5s`** when idle/ready; every **`5–10s`** during download/load/generation via a lightweight background heartbeat thread so long weight-loading or denoising calls NEVER falsely look dead!).
   - Heartbeat payload reports exact live telemetry: `session_id`, `state`, `gpu_name`, `gpu_vram_gb`, `host_ram_gb`, `execution_mode` (`"a100_80gb_resident"` vs. `"cpu_offload_vae_tiling"`), `model_id` (`"Qwen/Qwen-Image-2.1"`), `active_job_id`, `jobs_completed`, `idle_timeout_sec`, `idle_remaining_sec`, `started_at`, `updated_at`, and `message`.
   - Local `platodoom films` treats a session whose `updated_at` is older than **`45 seconds`** (3× worst-case heartbeat interval) as **`stale` / `offline`** (displaying a clear `"Colab session disconnected or timed out"` indicator and re-enabling the Boot buttons — never trapping the user in a phantom `"Ready"` state).
3. **Automatic Re-Discovery Across Local Studio Restarts:**
   - Because `image_studio/session/active.json` and `image_studio/jobs/` live in `{GCS Single Source of Truth}`, restarting `platodoom films` locally immediately detects an already-running warm Colab session on the first status poll and resumes live generating/editing with **zero Colab reboot**.
4. **Two Launch Modes — Identical to MiniMax-H3, Zero Collision:**
   - **`Boot & Open in Colab ↗`** (`mode="open_tab"`):
     - Stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, and `SESSION_SOFT_LIMIT_SEC` into an in-memory copy of `notebooks/Qwen_Image_2_1_Studio.ipynb`, enforces `_assert_notebook_has_no_hardcoded_secrets`, writes a `0o600` local `.ipynb` + GCS backup (`image_studio/launchers/<notebook_name>`), syncs ONLY the lightweight `.ipynb` shell to Google Drive (`PLATODOOM_COLAB_LAUNCHERS/` via `sync_notebook_shell_to_drive`), and returns the real `https://colab.research.google.com/drive/<file_id>` URL + 1-click `.ipynb` download URL.
     - Fails fast with `DRIVE_AUTH_REQUIRED` if Drive write permission is missing/expired (never opening `#create=true`).
     - Operator clicks `Runtime -> Run all` in the opened tab; within seconds `platodoom films`'s status pill flips automatically from `Booting...` → `Downloading Model...` → `Loading Pipeline...` → `Ready (A100)` with zero URLs to paste back.
   - **`Boot & Auto-Run ▶`** (`mode="autorun"`):
     - Zero Google Drive API calls. Pre-flights Selenium, Chromium/Brave binary, and saved Colab browser login profile (`~/.mcp-colab/chrome_profiles/colab_auth_mock`) synchronously before starting.
     - Uses its own **dedicated, isolated Image Studio Auto-Run state lock and browser profile slug (`films_image_studio`)** — completely separate from MiniMax's direct-run `_AUTORUN_STATE` and `_BATCH_AUTORUN_STATE` — so running Qwen-Image-2.1 NEVER kills or interferes with an active MiniMax-H3 episode or character swap render!
     - Uploads the stamped local `.ipynb` directly into Colab, triggers `Run All`, auto-confirms trust dialogs (`Run anyway`), sends Colab keepalive pings every `20s`, and deterministically recognizes clean `runtime.unassign()` shutdown receipts as `offline`/`stopped` (never reporting a false browser-disconnect error after an intentional shutdown).
5. **Deterministic Remote Shutdown & Zero-Idle Cost Protection:**
   - Clicking **`Shut Down GPU`** in `platodoom films` writes an atomic shutdown request (`image_studio/session/control.json` referencing `session_id` + `action: "shutdown"`).
   - If the worker is currently `generating`, it interrupts cleanly (or finishes aborting the active step via `pipe._interrupt = True`), marks the cancelled job cleanly, updates `active.json` to `state: "offline"`, emits a deterministic unassign receipt marker (`unassign_invoked: true`), and immediately executes `google.colab.runtime.unassign()` to release the Colab A100 GPU.
   - **Automatic Idle Shutdown Safety Net:** Configurable `IDLE_TIMEOUT_MIN` (default **`30` minutes**, range `5..180` minutes). If zero new jobs arrive for `IDLE_TIMEOUT_MIN` minutes while `ready`, the worker automatically updates `active.json` to `offline` (`stop_reason: "idle_timeout"`) and calls `runtime.unassign()`.
   - **Hard Session Soft Limit:** Configurable `SESSION_SOFT_LIMIT_SEC` (default **`28800`s / 8 hours**), checked between jobs, guaranteeing bounded runtime even under heavy usage.

### 3.2 Prompting, Referencing, Editing & Gallery Workflows Inside `platodoom films`
Inside the new **`Image Studio`** top-level workspace tab (located directly beside `Reference Library` and `Channels Studio` in the studio workspace nav bar):

1. **Top Session Control Bar (Compact, Utility-Only per FS-034):**
   - Live Session Status Pill: `Offline` / `Booting` / `Downloading Model (33.2 GB)` / `Loading Pipeline` / `Ready · <GPU> (<VRAM> GB)` / `Generating (Step k/40)` / `Shutting Down`.
   - Action Buttons:
     - When `offline` / `stale`: **`Boot & Open in Colab ↗`** and **`Boot & Auto-Run ▶`** (+ idle timeout selector, default `30m`), plus a 1-click `.ipynb` download link once staged.
     - When live (`booting`..`generating`): **`Shut Down GPU`** (plus **`Open Colab Tab ↗`** if opened via Drive launcher, and **`Stop Auto-Run Browser`** if launched via Selenium).
   - Compact non-blocking governance pill/tooltip: `Qwen/Qwen-Image-2.1 · Full BF16 · 40 Steps · Non-Commercial Research License`.

2. **Reference & Edit Image Tray (`0..10` Ordered Slots):**
   - Displays attached images in strict numbered order: **`<image1>`**, **`<image2>`**, ..., **`<image10>`** (showing thumbnails, pixel dimensions, RGBA badge if transparent, and filename).
   - **Two frictionless ways to add images:**
     - **Pick from Reference Library:** Inline category-filtered picker (`People`, `Scenes`, `Assets`, `Styles`) pulling directly from `{GCS Single Source of Truth}` (`refs/...`) — zero duplicate upload required!
     - **Direct Upload / Drag-and-Drop:** Upload PNG, JPEG, or WebP files (`<= 25 MiB` each, validated fail-fast via `inspect_image_payload`, preserving alpha transparency untouched) directly into the slot tray (stored under `image_studio/uploads/<upload_id>/<filename>` or `image_studio/jobs/<job_id>/inputs/`).
   - **Ordering & Tag Ergonomics:**
     - Move Left / Move Right (or drag-reorder) updates slot numbers (`<image1>`..`<imageN>`) instantaneously.
     - Clicking a slot's `<imageN>` chip inserts `<imageN>` at the cursor position in the prompt box whenever `N >= 2`.
     - Contextual 1-line inline hint dynamically adapts to `N`:
       - `N = 0`: *"Text-to-Image mode — describe what is in the frame; wrap exact text in `"quotes"`."*
       - `N = 1`: *"Single-Image Edit mode — describe your edit naturally (no `<image1>` tag needed)."*
       - `N >= 2`: *"Multi-Reference mode (`N/10`) — refer to images in your prompt as `<image1>`, `<image2>`, ..."*

3. **Prompt & Generation Controls Panel:**
   - **Prompt textarea** (required, non-empty).
   - **Resolution Tier Toggle:** **`2K Native`** *(default)* vs. **`1K Fast`**.
   - **Aspect Ratio Selector:**
     - Fixed official presets: `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16` (displaying exact computed pixel dimensions, e.g. `2048×2048`, `2752×1536`).
     - Dynamic **`Match <imageK>`** option(s) whenever `N >= 1` reference images are attached (auto-selected to `Match <image1>` when editing an image unless the user manually picked a fixed ratio).
   - **Transparent Background (RGBA) Checkbox** (default `OFF`): clearly shows that it uses Qwen's official RGBA prompt format and saves a transparent PNG.
   - **Variations Count (`1..4`, default `1`)** and **Seed** (`Random` default or explicit integer).
   - **Collapsible Advanced Drawer (keeps UI clean per FS-034):**
     - `Steps` (`10..60`, default **`40`**).
     - `Classifier-Free Guidance (CFG)`: `true_cfg_scale` (`1.0` default = OFF; `> 1.0` enables `Negative Prompt` textarea with clear `2× render time` note).
     - `Condition Image Resolution` (`1024` default; `1536` / `2048` available only when `1 <= N <= 3`).
   - **Primary Submit Button (`Generate Image` / `Run Edit`):**
     - Enqueues a job immediately to `image_studio/jobs/<job_id>/job.json` + `image_studio/inbox/<job_id>.json` in `{GCS Single Source of Truth}`.
     - If the Colab session is `ready` or `generating`, jobs process automatically in strict FIFO order (and multiple jobs can be queued back-to-back while earlier ones finish!).
     - If the Colab session is `offline`, submitting a job is still permitted OR clearly prompts to boot (queue-before-boot works seamlessly: once Colab finishes loading the model, it immediately picks up any waiting `queued` inbox job without the user re-submitting!).
   - **Active Job Progress Banner:** Shows `Queued` → `Running (Image 1/1 · Step 16/40 · 14s elapsed)` with a **`Cancel Job`** button.

4. **Output Gallery & Iterative Editing / Library Promotion:**
   - Lists recent Image Studio jobs in reverse-chronological order (persisted in GCS `image_studio/jobs/`), showing output PNG thumbnails (checkered backdrop behind transparent RGBA regions so transparency is visually unmistakable!), prompt, dimensions, seed, step count, generation duration, and status (`queued`, `running`, `completed`, `cancelled`, `failed`).
   - Clicking any output opens a crisp full-size in-app lightbox preview.
   - **Per-Output One-Click Actions:**
     - **`Edit This Image`:** Loads the output PNG into Slot 1 (`<image1>`), clears any unrelated prior slots, sets aspect ratio to `Match <image1>`, focuses the prompt box so the operator can immediately describe edits in an iterative loop.
     - **`Add as Reference`:** Appends the output PNG to the next available reference slot (`<= 10`) without clearing existing slots (ideal for multi-image composition chains!).
     - **`Save to Reference Library`:** Lets the operator choose target category (`people`, `scenes`, `assets` + subfolder `props`/`weapons`/`vehicles`, or `styles`) and filename, then executes a **server-side GCS object copy** directly from `image_studio/jobs/<job_id>/outputs/<file>` to `refs/<category>/<filename>` (zero download/re-upload roundtrip, preserves PNG transparency, handles duplicate conflict policy, and immediately refreshes the Reference Library so MiniMax-H3 channels can use the asset!).
     - **`Download PNG`:** Direct browser download of the lossless full-resolution PNG.
     - **`Delete Job`:** Removes the job record and its job-scoped output/input objects from GCS (never touching any image already promoted to `refs/`).

### 3.3 CLI & REPL Mode Integration
- Register `"image"` in `FILMS_MODES_REGISTRY` (alongside `"default"` and `"swap"`):
  - CLI: `platodoom films image [--port <n>] [--no-open] [--json]`
  - REPL: `/films image`
  - Backing notebook: `notebooks/Qwen_Image_2_1_Studio.ipynb`
  - Opens `platodoom films` directly on the `Image Studio` workspace tab (`/?workspace=image`).
- Existing `platodoom films`, `platodoom films swap`, `platodoom films modes`, `platodoom films status`, `platodoom films stop`, `init-gcs`, `migrate-gcs`, and `wipe-videos` remain 100% intact (and `wipe-videos` MUST preserve `image_studio/` and `refs/` untouched!).

---

## 4. External Data, GCS Layout & API Contracts

### 4.1 `{GCS Single Source of Truth}` Namespace (`gs://<bucket>/image_studio/`)
Strictly isolated from `refs/`, `channels/`, `feeds/catalog.json`, `queue/{episodes,swap}/`, and `platodoomsocial/`:

- **`image_studio/session/active.json`** — Current live worker session heartbeat & fencing record (updated via OCC CAS at claim time and periodically during execution):
  - `schema_version`: `"1.0"`
  - `session_id`: string
  - `worker_token`: string (opaque per-session fencing ID; never a secret credential)
  - `state`: `"booting" | "downloading_model" | "loading_pipeline" | "ready" | "generating" | "shutting_down" | "offline" | "error"`
  - `model_id`: `"Qwen/Qwen-Image-2.1"`
  - `gpu_name`: string (e.g., `"NVIDIA A100-SXM4-40GB"` / `"NVIDIA A100-SXM4-80GB"`)
  - `gpu_vram_gb`: number
  - `host_ram_gb`: number
  - `execution_mode`: `"a100_80gb_resident" | "cpu_offload_vae_tiling"`
  - `active_job_id`: string | null
  - `jobs_completed`: integer
  - `idle_timeout_sec`: integer
  - `idle_remaining_sec`: integer | null
  - `session_soft_limit_sec`: integer
  - `unassign_invoked`: boolean
  - `stop_reason`: string | null (`"user_shutdown" | "idle_timeout" | "soft_limit" | "superseded" | "error" | null`)
  - `message`: string
  - `error`: string | null
  - `started_at`, `updated_at`: UTC ISO-8601 strings
- **`image_studio/session/control.json`** — Operator control signal written by `platodoom films`:
  - `session_id`: target session ID (or `"*"` for any active session)
  - `action`: `"shutdown"`
  - `requested_at`: UTC ISO-8601 string
- **`image_studio/uploads/<upload_id>/<sanitized_filename>`** — Direct user-uploaded reference/edit images staged in GCS prior to job submission (preserving PNG/WebP RGBA bytes).
- **`image_studio/inbox/<job_id>.json`** — Lightweight FIFO dispatch pointer (`{job_id, job_object_path, created_at}`) deleted atomically by the Colab worker once claimed/finalized so idle inbox scanning stays `O(waiting_jobs)` instead of scanning historical completed jobs!
- **`image_studio/jobs/<job_id>/job.json`** — Authoritative immutable request + mutable live status & output record:
  - `schema_version`: `"1.0"`
  - `job_id`: string (sortable UTC timestamp prefix `img_<YYYYMMDD_HHMMSS>_<hex6>` for deterministic FIFO ordering)
  - `status`: `"queued" | "running" | "completed" | "cancelled" | "failed"`
  - `cancel_requested`: boolean (set by Studio `Cancel Job`; polled by Colab worker step callback)
  - `model_id`: `"Qwen/Qwen-Image-2.1"`
  - `mode`: `"t2i" | "single_edit" | "multi_ref"` (derived deterministically from `len(references)`: `0` → `"t2i"`, `1` → `"single_edit"`, `2..10` → `"multi_ref"`)
  - `prompt`: string (raw user prompt)
  - `effective_prompt`: string (equals `prompt`, or wrapped with official RGBA template when `transparent_background == true`)
  - `negative_prompt`: string | null
  - `transparent_background`: boolean
  - `references`: ordered array (`0..10` items), each with:
    - `slot`: integer `1..10`
    - `tag`: `"<image1>" .. "<image10>"`
    - `source_kind`: `"library_ref" | "studio_upload" | "job_output"`
    - `gcs_object_path`: string (exact GCS path inside the same bucket; validated to exist before enqueue!)
    - `filename`: string
    - `width`, `height`: integer
    - `has_alpha`: boolean
  - `width`, `height`: integers (explicit, verified multiples of `32`)
  - `resolution_tier`: `"2k" | "1k"`
  - `aspect_ratio_spec`: string (e.g., `"1:1"`, `"16:9"`, `"match_image_1"`)
  - `condition_resolution`: integer (`1024` | `1536` | `2048`)
  - `num_inference_steps`: integer (`10..60`, default `40`)
  - `true_cfg_scale`: number (`1.0` default; `(1.0, 10.0]` when CFG enabled with non-empty `negative_prompt`)
  - `num_images_per_prompt`: integer (`1..4`, default `1`)
  - `seed`: integer (`0 .. 2^31 - 1`)
  - `use_kv_cache`: boolean (fixed `true`)
  - `claimed_by_session_id`: string | null
  - `progress`: `{step_current, step_total, image_index, image_total, elapsed_sec, message}`
  - `outputs`: array of `{index, filename, gcs_object_path, width, height, size_bytes, has_alpha, seed_used}` (written under `image_studio/jobs/<job_id>/outputs/out_<NN>.png`)
  - `timings`: `{download_refs_sec, inference_sec, upload_outputs_sec, total_sec}`
  - `error`: `{code, message}` | null
  - `created_at`, `started_at`, `updated_at`, `finished_at`: UTC ISO-8601 strings
- **`image_studio/launchers/Qwen_Image_2_1_Studio.ipynb`** — Latest GCS backup copy of the parameter-stamped launcher notebook.

### 4.2 Local `platodoom films` Loopback HTTP API Endpoints (`/api/image-studio/*`)
All endpoints run strictly on loopback `127.0.0.1` and inherit `platodoom films`'s existing session cookie + CSRF header (`X-Platodoom-CSRF`) protection on every mutating route (`POST` / `DELETE`):

| Method & Route | Purpose | Required Behavior / Validation |
|---|---|---|
| `GET /api/image-studio/status` | Live worker session + Auto-Run + Drive auth + recent summary | Reads `image_studio/session/active.json` from GCS, computes staleness (`> 45s` → `stale`/`offline`), merges local isolated `films_image_studio` Auto-Run status and Drive Colab auth readiness. |
| `POST /api/image-studio/session/boot` | Stage & launch `Qwen_Image_2_1_Studio.ipynb` | Accepts `{mode: "open_tab" | "autorun", idle_timeout_min?: 5..180, session_soft_limit_sec?: int, headless?: bool}`. Stamps notebook in memory, enforces zero hardcoded secrets, syncs launcher shell to Drive (`open_tab`) or pre-flights & starts isolated Selenium worker (`autorun`). Fails fast on missing GCS config, missing Drive write auth (`open_tab`), or missing Selenium/Chrome/auth (`autorun`). |
| `POST /api/image-studio/session/shutdown` | Clean remote GPU shutdown | Writes `image_studio/session/control.json` (`action: "shutdown"`) for the active `session_id` (and signals local Auto-Run stop if active). |
| `POST /api/image-studio/uploads` | Upload direct reference/edit image | Multipart/raw image upload (`<= 25 MiB`, PNG/JPEG/WebP), validates magic bytes/dimensions via `inspect_image_payload`, preserves RGBA alpha bytes untouched, uploads to `image_studio/uploads/<upload_id>/<filename>`, returns metadata + preview URL. |
| `GET /api/image-studio/jobs` | List Image Studio jobs | Returns recent jobs (sorted newest-first, bounded limit e.g. default `50`) with proxied local preview/download URLs for inputs and outputs. |
| `POST /api/image-studio/jobs` | Validate & enqueue generate/edit job | Enforces ALL §2 contracts fail-fast (prompt non-empty, `0..10` existing GCS references, multiple-of-32 dims within 2K ceiling, `condition_resolution <= 1024` when `N >= 4`, `10 <= steps <= 60`, valid CFG pairing, `1 <= num_images <= 4`), writes `image_studio/jobs/<job_id>/job.json` AND `image_studio/inbox/<job_id>.json`. |
| `GET /api/image-studio/jobs/<job_id>` | Poll single job status & progress | Returns full `job.json` including live `progress` (`step_current/step_total`) and output proxy URLs. |
| `POST /api/image-studio/jobs/<job_id>/cancel` | Cancel queued or running job | If `queued`, removes inbox pointer and marks `cancelled` immediately; if `running`, sets `cancel_requested: true` on `job.json` so Colab worker's step callback interrupts via `pipe._interrupt = True`. |
| `DELETE /api/image-studio/jobs/<job_id>` | Delete job & job-scoped outputs | Deletes `image_studio/inbox/<job_id>.json` (if present) and objects under `image_studio/jobs/<job_id>/` (never deletes promoted `refs/` library files). |
| `POST /api/image-studio/jobs/<job_id>/promote` | Save output to Reference Library | Accepts `{output_index, category: "people"|"scenes"|"assets"|"styles", asset_subfolder?: "props"|"weapons"|"vehicles", filename?, conflict_policy?}`. Performs server-side GCS copy to `refs/<category>/...` preserving lossless RGBA PNG bytes. |
| `GET /api/image-studio/media?path=<gcs_object_path>` | Authenticated loopback image proxy | Strictly scoped to `image_studio/` and `refs/` prefixes (rejects path traversal or arbitrary prefixes with HTTP `400`/`403`); streams bytes with proper `Content-Type` and `Cache-Control`. |
| `GET /api/image-studio/notebook/<filename>` | 1-click download of locally staged `.ipynb` | Serves the `0o600` locally staged `Qwen_Image_2_1_Studio.ipynb` for manual fallback download. |

### 4.3 Tracked Colab Notebook Contract (`notebooks/Qwen_Image_2_1_Studio.ipynb`)
- **Colab Hardware Metadata:** `accelerator: "GPU"`, `colab.gpuType: "A100"`, `colab.machine_shape: "hm"` (High-RAM).
- **Stamped `@param` Fields (Cell 1):**
  - `GCS_BUCKET = ""` `#@param {type:"string"}`
  - `GCS_PROJECT_ID = "986841091516"` `#@param {type:"string"}`
  - `SESSION_ID = ""` `#@param {type:"string"}`
  - `IDLE_TIMEOUT_MIN = 30` `#@param {type:"integer"}`
  - `SESSION_SOFT_LIMIT_SEC = 28800` `#@param {type:"integer"}`
- **Cell Structure (Clean 4-Cell Architecture):**
  1. **Cell 1 — Headless GCS Backbone, Session Fencing & Hardware Gate:** Reuses `HeadlessGCSColabClient` (zero Drive OAuth popups), validates GPU VRAM (`>= 21.0 GiB` minimum; selects `a100_80gb_resident` for `>= 70.0 GiB` vs. `cpu_offload_vae_tiling` for `21.0–69.9 GiB`), verifies host RAM (`>= 48.0 GiB` mandatory whenever CPU offload is active so 33.2 GB BF16 weights never OOM host RAM), verifies NVMe free disk (`>= 45.0 GiB` free for full 33.2 GB weights + cache), and claims `image_studio/session/active.json` (`state: "booting"`).
  2. **Cell 2 — Install Official Runtime Dependencies (Idempotent):** Installs/verifies `torch >= 2.4.0`, `transformers >= 5.17`, `diffusers >= 0.43.0` (verifying `from diffusers import QwenImage21Pipeline` imports cleanly; falls back to `git+https://github.com/huggingface/diffusers` ONLY if installed `diffusers` lacks `QwenImage21Pipeline`), `accelerate`, `pillow`, and `huggingface_hub[hf_transfer]`. Skips reinstall if already satisfied on warm VM re-run.
  3. **Cell 3 — Download Full `Qwen/Qwen-Image-2.1` BF16 Weights to Local NVMe & Warm Load Pipeline:** Updates `active.json` to `downloading_model`, resolves `HF_TOKEN` from Colab Secrets (`HF_TOKEN` / `PLATODOOM_HF_TOKEN`) or env (never hardcoded!), downloads `Qwen/Qwen-Image-2.1` to local NVMe cache (`/content/hf_cache` — skipped automatically if already cached on the same VM!), updates `active.json` to `loading_pipeline`, loads `QwenImage21Pipeline.from_pretrained("Qwen/Qwen-Image-2.1", dtype=torch.bfloat16)`, applies `.to("cuda")` on A100-80GB (`>= 70 GiB`) OR `pipe.enable_model_cpu_offload()` + `pipe.vae.enable_tiling()` on A100-40GB / L4 (`< 70 GiB`), and transitions `active.json` to **`ready`**.
  4. **Cell 4 — Live No-Tunnel GCS Worker Loop & Clean `runtime.unassign()`:** Starts background heartbeat daemon (`5s` interval), polls `image_studio/session/control.json` and `image_studio/inbox/` every **`1.5s`** (with `O(waiting_jobs)` listing, zero full-history scan):
     - Claims oldest waiting inbox job deterministically by sorted `job_id`, validates reference objects exist, downloads referenced images to local NVMe cache (preserving native RGBA!), executes `QwenImage21Pipeline` with `callback_on_step_end` progress updates + cancel-check (`pipe._interrupt = True`), saves lossless PNG(s) + metadata atomically to `image_studio/jobs/<job_id>/outputs/out_<NN>.png` and `job.json`, deletes the inbox pointer, clears per-job GPU cache (`torch.cuda.empty_cache()`), and returns immediately to `ready`!
     - On `shutdown` command, `idle_timeout`, `soft_limit`, or `superseded` detection: updates `active.json` to `offline` (`unassign_invoked: true`), prints a deterministic unassign receipt marker, and invokes `google.colab.runtime.unassign()`.

---

## 5. Operational & Performance Budgets

### 5.1 Hardware, Storage & Memory Budgets (Empirically Modeled for Full BF16 `Qwen/Qwen-Image-2.1`)
- **Full Checkpoint Footprint on NVMe:** `33.2 GB` (`text_encoder` `17.5 GB` + `transformer` `14.3 GB` + `vae` `1.4 GB`). Mandatory pre-flight NVMe gate: **`>= 45.0 GiB` free disk** (leaves headroom for Hugging Face download blobs + reference/output scratch files).
- **GPU VRAM & Host RAM Budgets:**
  - **A100 80GB (`>= 70.0 GiB` VRAM):** Full resident BF16 `.to("cuda")` — `33.2 GB` static weights + `~5–14 GB` KV cache & activations at 2K / up to 10 references = `~38–47 GiB` peak VRAM (`> 30 GiB` safety margin).
  - **A100 40GB (`35.0–69.9 GiB` VRAM, `83.5 GiB` Colab High-RAM):** Mandatory `enable_model_cpu_offload()` + `vae.enable_tiling()` — max resident component on GPU is `17.5 GB` (Qwen3-VL pass) or `14.3 GB + ~4–10 GB` KV/activations = **`~19–25 GiB` peak VRAM** (`> 14 GiB` safety margin) + `~36–42 GiB` peak host RAM (`> 40 GiB` safety margin).
  - **L4 24GB (`21.0–34.9 GiB` VRAM with `>= 48.0 GiB` High-RAM):** Supported via the same `enable_model_cpu_offload()` + `vae.enable_tiling()` path (`1024` condition resolution recommended).
  - **T4 16GB (`< 21.0 GiB` VRAM) OR Low-RAM (`< 48.0 GiB` host RAM when VRAM `< 70 GiB`):** **Hard fail fast at Cell 1** with an actionable hardware error (`INSUFFICIENT_GPU_VRAM` / `INSUFFICIENT_HOST_RAM`) — never starts a 33 GB download doomed to OOM.
- **Sequential Variations Memory Cap:** When `num_images_per_prompt` is `2..4`, running sequential `batch_size = 1` loops with deterministic incremented seeds keeps peak VRAM flat (`1.0×` single-image footprint) regardless of variation count.

### 5.2 Latency, Polling & Cost Budgets
- **Local Studio Validation & Job Enqueue:** `<= 150 ms` local validation + single GCS JSON PUT (`<= 1.0s` total excluding new reference upload time).
- **Cold Colab Boot (Paid Once Per Session):**
  - Cell 1–2 (GCS auth + pip install): `~30–60s`.
  - Cell 3 (33.2 GB HF download with `hf_transfer` + pipeline load): `~2.0–4.5 minutes` (re-runs on same VM skip download in `~15–30s`).
- **Warm Per-Job Pickup Latency (No-Tunnel GCS Polling):** Worker polls `image_studio/inbox/` every **`1.5s`** → average **`~0.75s` pickup latency** (`< 2%` overhead on a 40-step generation).
- **Warm 40-Step Generation Latency on A100:**
  - `1K` (`1024×1024`, CFG OFF): `~12–25s`.
  - `2K` (`2048×2048`, CFG OFF, prefix KV cache ON): `~25–60s` (slightly longer on A100-40GB CPU offload due to `~2–4s` text-encoder ↔ transformer PCIe transfer once per job, NOT per step!).
  - CFG ON (`true_cfg_scale > 1.0`): `~2.0×` denoising time.
- **GCS Polling Operational Cost:** At `1.5s` inbox polling + `5s` heartbeat (`~3,120` Class B/A ops per idle hour), GCS API cost is **`< $0.005/hour`** (less than half a cent per hour).
- **UI Polling Cadence:** Local `platodoom films` polls `/api/image-studio/status` every `3s` while the `Image Studio` tab is active (and `/api/image-studio/jobs/<id>` every `2s` while a job is `queued` or `running`), pausing automatically when the user switches to `Reference Library` or `Channels Studio` so zero idle background polling wastes resources.

---

## 6. Edge Cases, Failure Modes & Deterministic Recovery Requirements

| # | Edge Case / Failure Mode | Required Deterministic Behavior (`{correctness}` / Fail-Fast) |
|---|---|---|
| 1 | Operator clicks `Boot & Open in Colab ↗` without Drive write OAuth token (`drive.file`) | Fails fast with HTTP `401` (`DRIVE_AUTH_REQUIRED`) + 1-click local `.ipynb` download URL and `"Connect Google Drive"` action — NEVER opens a blank `#create=true` Colab tab. |
| 2 | Operator clicks `Boot & Auto-Run ▶` while a MiniMax-H3 Episode or Character Swap Auto-Run is active | Succeeds cleanly with **zero interference** because Image Studio uses its own isolated worker state and Selenium browser profile (`films_image_studio`). |
| 3 | Colab runtime is assigned a T4 (`< 21 GiB` VRAM), standard non-High-RAM VM (`< 48 GiB` RAM on `< 70 GiB` GPU), or low disk (`< 45 GiB` free NVMe) | Cell 1 fails fast immediately BEFORE downloading weights, writes `state: "error"` + clear diagnostic `error` message to `image_studio/session/active.json`, and stops so `platodoom films` surfaces the exact hardware requirement instantly. |
| 4 | Colab browser tab is closed abruptly or Colab preempts/reclaims the A100 mid-session | Worker stops updating `active.json`; after `45s` staleness window, `platodoom films` automatically transitions the status pill to `Offline (Session Lost)` and marks any stuck `running` job belonging to that dead `session_id` with a clear retryable `WORKER_LOST` error (never stuck at `Generating...` forever). |
| 5 | Operator submits a job BEFORE booting Colab (or while Colab is still in `downloading_model` / `loading_pipeline`) | Job validates and enqueues cleanly as `queued` in `image_studio/inbox/`; as soon as Colab enters `ready`, it automatically claims and executes queued jobs in strict FIFO order. |
| 6 | Operator attaches `> 10` reference images, a corrupt/unsupported file (HEIC/PDF/SVG/GIF), or an empty prompt | Fails fast with HTTP `400` (`TOO_MANY_REFERENCE_IMAGES`, `UNSUPPORTED_IMAGE_FORMAT`, `CORRUPT_IMAGE`, or `EMPTY_PROMPT`) before writing any GCS object. |
| 7 | Raw API submits non-multiple-of-32 `width`/`height`, dimensions `> 2752` or pixel area `> 4,300,800`, or `condition_resolution > 1024` with `>= 4` references | Fails fast with HTTP `400` (`INVALID_DIMENSIONS` / `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`) — never silently clamps an out-of-contract API payload. |
| 8 | Raw API sets `true_cfg_scale > 1.0` with empty `negative_prompt`, OR sets `negative_prompt` with `true_cfg_scale <= 1.0` | Fails fast with HTTP `400` (`INVALID_CFG_CONFIGURATION`) explaining that Qwen-Image-2.1 requires BOTH `true_cfg_scale > 1.0` AND non-empty `negative_prompt` to activate CFG. |
| 9 | Uploaded PNG/WebP reference has transparent pixels (RGBA), or operator enables `Transparent Background (RGBA)` | Alpha channel is preserved end-to-end on upload, Colab download, VAE encoding, PNG output saving, UI gallery preview (checkered backdrop), `Edit This Image`, and `Save to Reference Library`. |
| 10 | Operator clicks `Cancel Job` mid-generation (e.g., at Step 14/40) | Studio sets `cancel_requested: true` on `job.json`; Colab worker detects it in `callback_on_step_end`, sets `pipe._interrupt = True`, aborts remaining denoising steps cleanly within `<= 1` step cycle, removes the inbox pointer, marks job `cancelled`, and stays **`ready`** (warm weights kept in memory!). |
| 11 | CUDA OOM or unexpected inference exception occurs on a single pathological job | Worker catches the job-scoped exception, logs full traceback, writes `status: "failed"` + actionable error message to `job.json`, removes the inbox pointer, runs `gc.collect()` + `torch.cuda.empty_cache()`, and returns to **`ready`** for subsequent jobs (only exits the session if the GPU context itself is unrecoverable). |
| 12 | Two Colab tabs accidentally run `Qwen_Image_2_1_Studio.ipynb` at the same time | Second worker atomically takes ownership of `image_studio/session/active.json` with a new `session_id`/`worker_token`; first worker detects mismatch on next poll, logs `superseded`, and calls `runtime.unassign()` cleanly. |
| 13 | Operator forgets to shut down Colab after finishing | After `IDLE_TIMEOUT_MIN` (default `30` min) with zero active/queued jobs, worker updates `active.json` to `offline` (`stop_reason: "idle_timeout"`, `unassign_invoked: true`) and executes `google.colab.runtime.unassign()`. |
| 14 | Operator runs `platodoom films wipe-videos --confirm-wipe` | Video wipe strictly preserves `image_studio/` and `refs/` untouched (zero accidental deletion of generated images or reference assets). |
| 15 | Operator restarts local `platodoom films` server while Colab A100 is still warm | On startup, `GET /api/image-studio/status` reads live `image_studio/session/active.json` from GCS, immediately shows `Ready · A100`, and continues dispatching jobs with zero Colab restart. |
| 16 | Security check: accidental secret injection in `.ipynb` or path traversal in `/api/image-studio/media?path=...` | Stager hard-aborts (`NOTEBOOK_SECRET_LEAK`) if any `hf_`, `AIzaSy`, `ya29.`, `PRIVATE KEY`, or `client_secret` pattern appears in `.ipynb`; media proxy rejects `..` or any prefix outside `image_studio/` and `refs/` with HTTP `400`/`403`. |

---

## 7. Objectively Measurable `{correct required outputs}` & Verification Criteria

Implementation MUST NOT be declared complete until **all** of the following live, end-to-end verifiable `{correct required outputs}` pass with zero `{errors}`:

1. **Notebook Staging, Security & Isolation Verification:**
   - `notebooks/Qwen_Image_2_1_Studio.ipynb` exists, parses as valid `.ipynb` JSON with `gpuType: "A100"` / `machine_shape: "hm"`, stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC` in memory without mutating the tracked file on disk, and passes `_assert_notebook_has_no_hardcoded_secrets`.
   - `POST /api/image-studio/session/boot` with `mode="open_tab"` returns a real `https://colab.research.google.com/drive/<file_id>` URL + 1-click `download_url` (and returns HTTP `401 DRIVE_AUTH_REQUIRED` when Drive write scope is absent).
   - `POST /api/image-studio/session/boot` with `mode="autorun"` uses its own isolated state and `films_image_studio` browser profile without modifying or cancelling MiniMax's `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`.
   - `platodoom films modes --json` includes the `"image"` mode pointing to `notebooks/Qwen_Image_2_1_Studio.ipynb`, and `platodoom films image --no-open --json` resolves `?workspace=image` cleanly within `<= 500 ms`.

2. **Strict Input Contract & Validation Verification:**
   - Validating/submitting jobs verifies all contract rules:
     - `0` refs → `mode = "t2i"`, default `2048×2048`, `steps = 40`, `true_cfg_scale = 1.0`, `use_kv_cache = true`.
     - `1` ref → `mode = "single_edit"`; `Match <image1>` computes exact multiple-of-32 dimensions matching input aspect ratio at target area (`2K` or `1K`).
     - `2..10` refs → `mode = "multi_ref"` with ordered `<image1>..<imageN>` tags; `11` refs returns HTTP `400 TOO_MANY_REFERENCE_IMAGES`.
     - `transparent_background = true` populates `effective_prompt` with the exact official Qwen RGBA prompt wrapper while preserving raw `prompt`.
     - Non-multiple-of-32 dimensions, `> 4,300,800` pixels, `condition_resolution > 1024` with `>= 4` refs, or half-configured CFG (`true_cfg_scale > 1.0` without `negative_prompt`) all fail fast with HTTP `400` and exact structured error codes.

3. **Studio UI & Reference Library Bridge Verification:**
   - Opening `platodoom films` displays the 3rd top-level workspace tab **`Image Studio`** without regressing `Reference Library` or `Channels Studio` (`ref2va` and `character_swap`).
   - Direct upload of an RGBA PNG preserves alpha channel intact in GCS; picking an existing image from `Reference Library` (`people`/`scenes`/`assets`/`styles`) attaches it in zero extra uploads; reordering updates `<image1>..<imageN>` badges deterministically.
   - `POST /api/image-studio/jobs/<job_id>/promote` copies a completed output PNG server-side in GCS directly into `refs/{people,scenes,assets,styles}/` preserving RGBA transparency, and the promoted asset immediately appears in the Reference Library and MiniMax-H3 channel pickers.
   - `platodoom films wipe-videos --confirm-wipe` deletes zero objects under `image_studio/` and `refs/`.

4. **Live End-to-End Colab A100 Verification (Full Standard `Qwen/Qwen-Image-2.1` BF16, Zero Tunnels):**
   - **Boot & Warm Ready Proof:** Booting `Qwen_Image_2_1_Studio.ipynb` on a live Colab A100 logs exact GPU VRAM (`40 GB` or `80 GB`), host RAM, NVMe free space, selected execution mode (`a100_80gb_resident` vs. `cpu_offload_vae_tiling`), downloads the full `Qwen/Qwen-Image-2.1` BF16 checkpoint (`33.2 GB`), loads `QwenImage21Pipeline` without OOM, and flips `platodoom films`'s status pill to **`Ready`** automatically with zero tunnels.
   - **Live T2I Proof (Warm Session #1):** Submitting a text-to-image prompt (`2048×2048`, `40` steps, CFG OFF) from `platodoom films` is picked up within `<= 3s`, streams live step progress (`Step k/40`), writes a valid `2048×2048` PNG to GCS, and renders it in-app.
   - **Live Single-Image Edit Proof (Same Warm Session, Zero Re-Download):** Clicking **`Edit This Image`** on the previous output and submitting an edit instruction executes immediately on the already-warm pipeline (zero model re-download, zero Colab reboot), preserving aspect ratio and producing the edited PNG in-app.
   - **Live Multi-Reference Composition Proof (`N >= 2`, `<image1>` + `<image2>`):** Selecting two images from `Reference Library` and prompting with `<image1>` and `<image2>` tags produces a valid composite PNG on the same warm session.
   - **Live Native RGBA Proof:** Submitting a prompt with `Transparent Background (RGBA)` ON produces a valid 4-channel RGBA PNG containing genuine non-opaque alpha pixels (`alpha < 255`), displayed over a checkered preview backdrop in-app and preserved when promoted to `refs/assets/`.
   - **Live Mid-Job Cancel & Clean Remote Shutdown Proof:**
     - Clicking **`Cancel Job`** during an active 40-step run interrupts denoising cleanly (`status: "cancelled"`) and returns the worker to **`ready`** without unloading the model.
     - Clicking **`Shut Down GPU`** writes `control.json`, causes the Colab worker to mark `active.json` `offline` (`unassign_invoked: true`, `stop_reason: "user_shutdown"`), invokes `google.colab.runtime.unassign()`, and cleanly returns `platodoom films` to **`Offline`**.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-037 Part 1 of 2 (`Qwen/Qwen-Image-2.1` Image Studio Core Backend, GCS Store, Tracked Colab Worker Notebook & Isolated Auto-Run)

**Run ID:** `20261226T051655-201-oqfy`  
**Target Spec:** `functional_specification_037.md` — **Part 1 of 2 Scope Override** (§2, §3.1, §4.1, §4.3, §5, engine/notebook/GCS rows of §6, §7.1, §7.2, and local-verifiable §7.4 ONLY).  
**Deferred to Part 2 (`scan-plan-implement-fs037-part2.mts`):** §3.2 (Image Studio HTML/CSS/JS tab UI), §3.3 (`FILMS_MODES_REGISTRY["image"]` / `/films image` CLI & REPL wiring), §4.2 (`/api/image-studio/*` HTTP routes in `platodoom/films.py`). **Do NOT modify `platodoom/films.py` or `platodoom/session.py` in Part 1.**  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Current Project Shape & Entry Points (Part 1 Scope)

`platodoom-cli` is a dual Node/Python runtime package (`bin/platodoom.mjs` bootstraps a hermetic `<workspace>/.platodoom/runtime/` bundle verified by SHA-256 digest over `RUNTIME_BUNDLE_MANIFEST`, then spawns `python3 -m platodoom.cli`). Core studio subsystems relevant to Part 1 live under `platodoom/` and `notebooks/`:

```text
platodoom-cli/
├── LANGUAGE.md                                  # Authoritative domain & evaluation glossary
├── functional_specification_037.md              # Target specification (435 lines)
├── package.json                                 # npm "files" list (explicitly lists tracked notebooks/*.ipynb)
├── bin/
│   └── platodoom.mjs                            # Node launcher & JS copy of RUNTIME_BUNDLE_MANIFEST (177 entries)
├── platodoom/
│   ├── __init__.py                              # Lazy export map (__version__ = "1.6.1")
│   ├── bundle.py                                # Python authoritative RUNTIME_BUNDLE_MANIFEST (177 entries) + digest sync
│   ├── config.py                                # 5-level hierarchical config, DEFAULT_GCP_PROJECT_ID = "986841091516"
│   ├── gcs_storage.py                           # FilmsGCSStore (GCS JSON API v1, OCC CAS, rewriteTo, wipe_all_generated_videos)
│   ├── films.py                                 # [READ-ONLY IN PART 1] Local studio HTTP/CLI, FilmsError/FilmsValidationError,
│   │                                            # inspect_image_payload, sanitize_reference_filename, VALID_REF_CATEGORIES
│   ├── films_colab.py                           # Notebook @param stamping, secret guard, Drive launcher sync, Selenium Auto-Run
│   │                                            # (_AUTORUN_STATE for Direct Studio, _BATCH_AUTORUN_STATE for FIFO Batch)
│   └── image_studio.py                          # [NEW IN PART 1] Qwen/Qwen-Image-2.1 domain validation & ImageStudioGCSStore
├── notebooks/
│   ├── MiniMax_H3_Character_Swap.ipynb          # [READ-ONLY REFERENCE] Cell 1 HeadlessGCSColabClient, Cell 3 HF_TOKEN lookup
│   ├── MiniMax_H3_Episode_Batch.ipynb           # [READ-ONLY REFERENCE] Cell 1 thread-safe HeadlessGCSColabClient,
│   │                                            # BatchLeaseHeartbeat, emit_batch_receipt_and_unassign sentinel
│   ├── MiniMax_H3_Episode_Engine.ipynb          # [UNTOUCHED]
│   ├── MiniMax_H3_Character_Swap_Batch.ipynb    # [UNTOUCHED]
│   ├── MiniMax_H3_Prompt_Lab_Turbo8.ipynb       # [UNTOUCHED]
│   ├── serve_sandcastle_vllm.ipynb              # [UNTOUCHED]
│   └── Qwen_Image_2_1_Studio.ipynb              # [NEW IN PART 1] Live no-tunnel GCS warm BF16 QwenImage21Pipeline worker
└── scripts/
    └── provision_colab_serving.py               # [READ-ONLY REUSE] Selenium Chrome/Brave profile sync, upload, DOM inspect JS
```

**Runtime Configuration & Import Budget:**
- `platodoom/gcs_storage.py` enforces pure-stdlib fast cold import (`<= 500 ms`; zero eager imports of `google.*`, `PIL`, `numpy`, `selenium`, or `torch`).
- `platodoom/films.py` imports `platodoom/films_colab.py` lazily inside handlers/functions, whereas `platodoom/films_colab.py` imports `FilmsError, FilmsValidationError` from `platodoom.films` at top level. `platodoom/image_studio.py` should follow the exact same pure-stdlib import discipline so Part 2 can lazily import `platodoom.image_studio` inside `platodoom/films.py` handlers with zero circular imports.

---

## 2. End-to-End Dataflow & Storage (Current vs. Part 1 Target)

### 2.1 Existing `{GCS Single Source of Truth}` Dataflow (`platodoom/gcs_storage.py`)
1. **Prefix Enforcement (`CANONICAL_GCS_PREFIXES`, L52–L60):**
   Currently restricted to:
   ```python
   ("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/", "platodoomsocial/")
   ```
   Every method on `FilmsGCSStore` calls `validate_gcs_object_path()` (L225) or `_validate_gcs_prefix()` (L271), both of which default `allowed_prefixes=CANONICAL_GCS_PREFIXES` and fail fast with `GCSStorageError("INVALID_OBJECT_PATH", status_code=400)` if a path falls outside those prefixes.
   - **Critical Gap:** `"image_studio/"` is NOT yet in `CANONICAL_GCS_PREFIXES`. Without adding it, every `FilmsGCSStore` operation on `image_studio/...` will fail fast with `INVALID_OBJECT_PATH`.
2. **Generated-Video Wipe Safety (`wipe_all_generated_videos`, L3678–L3911):**
   - `_WIPE_DELETABLE_PATH_RE = re.compile(r"^channels/[a-z0-9][a-z0-9_-]*/(?:episodes|jobs)/.+$")` (L105).
   - `_is_safe_wipe_target(object_path)` (L3678) blocks `protected_prefixes = ("refs/", "studio_assets/", "feeds/", "queue/", "submissions/")` and requires full regex match.
   - `_audit_preserved_counts(gcs, channel_ids)` (L3693) counts `refs/`, `studio_assets/`, and per-channel `channel.json`, `sets/`, `music/`, `*.ipynb` before and after wipe to prove `preserved_before == preserved_after`.
   - **Required Hardening:** Add `"image_studio/"` to `protected_prefixes` in `_is_safe_wipe_target()` and audit `counts["image_studio/"]` inside `_audit_preserved_counts()` (verified compatible with `tests/test_fs033_wipe_and_metadata.py`, which asserts `preserved_counts_before == preserved_counts_after` without hardcoding dict keys).
3. **In-Memory Read Cap Nuance (`MAX_IN_MEMORY_READ_BYTES`):**
   - `FilmsGCSStore.get_bytes(object_path, *, max_bytes=None)` defaults `max_bytes` to `MAX_IN_MEMORY_READ_BYTES = 16 * 1024 * 1024` (16 MiB, L81).
   - FS-037 permits direct image uploads up to `25 MiB` (`MAX_UPLOAD_FILE_BYTES = 25 * 1024 * 1024` in `platodoom/films.py:56`). Any `image_studio.py` call that reads uploaded/output PNG bytes into memory MUST explicitly pass `max_bytes=MAX_UPLOAD_FILE_BYTES` (25 MiB) or stream via `open_range_stream` / `download_to_path`.

### 2.2 Existing Colab Staging, Drive Sync & Selenium Auto-Run Dataflow (`platodoom/films_colab.py`)
1. **In-Memory Parameter Stamping & Secret Guard:**
   - `_resolve_notebook_template_path()` locates `notebooks/<name>.ipynb` across `repo_dir`, `PLATODOOM_RUNTIME_ROOT`, package root, and `cwd`.
   - `_stamp_param_line(line, name, py_literal)` rewrites `<NAME> = <old>  #@param ...` in memory on a `copy.deepcopy()` of the parsed `.ipynb` JSON — tracked files on disk are NEVER mutated.
   - `_assert_notebook_has_no_hardcoded_secrets(nb_obj, notebook_name)` scans serialized JSON + concatenated cell sources for `hf_*`, `AIzaSy*`, `ya29.*`, `-----BEGIN ... PRIVATE KEY-----`, `"private_key":"-----BEGIN`, and `"client_secret":"..."`, raising `FilmsError("NOTEBOOK_SECRET_LEAK", status_code=500)`.
2. **Two Launch Modes:**
   - **`open_tab`:** Writes `0o600` local `.ipynb` + uploads GCS backup copy + calls `sync_notebook_shell_to_drive(nb_bytes, drive_filename=...)` to `My Drive/PLATODOOM_COLAB_LAUNCHERS/` (`application/vnd.google.colaboratory`), returning `https://colab.research.google.com/drive/<file_id>` + local `download_url`. Fails fast with `FilmsError("DRIVE_AUTH_REQUIRED", status_code=401)` (attaching `download_url` in `details`) if Drive write scope (`drive.file` or `drive`) is absent/expired — NEVER falls back to `#create=true`.
   - **`autorun`:** Zero Drive API calls. Runs `_preflight_autorun_environment()` synchronously (checks `selenium`, Chromium/Brave binary via `pcs._detect_chromium_browser_binary()`, saved Colab browser profile `~/.mcp-colab/chrome_profiles/colab_auth_mock` via `pcs._has_colab_auth_mock_profile()`). Spawns daemon thread using an isolated Chrome profile directory via `pcs._sync_headless_browser_profile(project_root, session_slug=...)`, uploads local `.ipynb` via `pcs._upload_local_notebook_in_colab_browser()`, waits for `COLAB_CELL_COUNT_JS`, runs `pcs.COLAB_RUN_ALL_JS`, auto-confirms trust dialogs (`COLAB_AUTO_CONFIRM_DIALOGS_JS`), sends `pcs.COLAB_KEEPALIVE_PING_JS` every `20s`, and inspects DOM (`pcs.COLAB_DOM_INSPECT_JS`).
3. **Comparison of Existing Auto-Run Isolation (`_AUTORUN_STATE` vs `_BATCH_AUTORUN_STATE`):**
   - **Direct Studio (`_AUTORUN_STATE`, L1866–L1927):** Single-slot lock `_AUTORUN_LOCK`, `_ACTIVE_CANCEL_EVENT`, `_ACTIVE_WORKER_THREAD`, profile slug `films_<channel_id>`. Does NOT check an unassign receipt sentinel (assumes direct notebooks run all cells and stop without `runtime.unassign()`).
   - **FIFO Batch (`_BATCH_AUTORUN_STATE`, L2621–L2849 & `run_selenium_colab_batch_worker`, L3256–L3778):** Completely separate `_BATCH_AUTORUN_LOCK`, `_BATCH_CANCEL_EVENTS`, `_BATCH_WORKER_THREADS`, per-queue profile slug `films_batch_<queue_kind>`. Critically implements **Receipt-First Unassign Handling**: parses `PLATODOOM_BATCH_RECEIPT_JSON:<json>` via `parse_batch_receipt_from_output(combined_out)` **BEFORE** evaluating `dialogErrors` or browser disconnect exceptions, so Colab's `"Runtime disconnected"` modal caused by `google.colab.runtime.unassign()` transitions deterministically to clean completion rather than false failure.
   - **Target Part 1 Image Studio Auto-Run:** Must follow the `_BATCH_AUTORUN_STATE` isolation and receipt-first pattern with its own dedicated globals (`_IMAGE_STUDIO_AUTORUN_LOCK`, `_IMAGE_STUDIO_CANCEL_EVENT`, `_IMAGE_STUDIO_WORKER_THREAD`, `_IMAGE_STUDIO_AUTORUN_STATE`), dedicated profile slug `films_image_studio`, and dedicated sentinel `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>`, ensuring **zero interference** with either `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`.

### 2.3 Target Part 1 No-Tunnel GCS Live Worker Dataflow (`image_studio/`)
```text
Local platodoom/image_studio.py                 {GCS Single Source of Truth}               notebooks/Qwen_Image_2_1_Studio.ipynb
───────────────────────────────                 ────────────────────────────               ─────────────────────────────────────
1. boot_session(mode="open_tab"|"autorun")
   └─ stamps Qwen_Image_2_1_Studio.ipynb ──PUT──▶ image_studio/launchers/Qwen_Image_2_1_Studio.ipynb
   └─ open_tab: Drive sync; autorun: Selenium     (plus local 0o600 copy)
                                                                                           2. Cell 1: HeadlessGCSColabClient + GPU/RAM/NVMe gates
                                                image_studio/session/active.json ◀──CAS──    claims session_id + worker_token (state="booting")
                                                                                           3. Cell 2-3: install/verify diffusers QwenImage21Pipeline;
                                                image_studio/session/active.json ◀──CAS──    downloading_model -> loading_pipeline -> ready (5s HB)
4. upload_reference_image(bytes, name) ────PUT──▶ image_studio/uploads/<uid>/<file>
5. create_job(prompt, refs, dims, ...) ────PUT──▶ image_studio/jobs/<jid>/job.json
   (topological order: job.json FIRST)   ──PUT──▶ image_studio/inbox/<jid>.json
                                                                                           6. Cell 4: polls inbox/ & control.json every 1.5s
                                                image_studio/inbox/<jid>.json ───READ───▶    claims oldest job_id, downloads refs (RGBA intact),
                                                image_studio/jobs/<jid>/job.json ◀──CAS──    streams step_current/step_total via callback_on_step_end,
                                                                                             checks cancel_requested -> pipe._interrupt = True
                                                image_studio/jobs/<jid>/outputs/out_0N.png ◀─ writes lossless RGBA/RGB PNGs FIRST
                                                image_studio/jobs/<jid>/job.json ◀──CAS──    marks completed + outputs + timings
                                                image_studio/inbox/<jid>.json ◀──DELETE──    removes inbox pointer, returns to ready
7. cancel_job(jid):
   - queued -> DELETE inbox + CAS cancelled
   - running -> CAS cancel_requested=True
8. promote_output_to_reference_library() ─REWRITE─▶ refs/{people,scenes,assets/<sub>,styles}/<file> (server-side GCS copy)
9. request_shutdown() ────────────────────PUT──▶ image_studio/session/control.json
                                                                                           10. Cell 4 detects control.json (or idle/soft_limit/superseded):
                                                image_studio/session/active.json ◀──CAS──    state="offline", unassign_invoked=True, stop_reason
                                                                                             prints PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>
                                                                                             executes google.colab.runtime.unassign()
```

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 3.1 `platodoom/gcs_storage.py` (`FilmsGCSStore` & Helpers)
| Symbol & Location | Exact Signature | Behavior / Return Contract |
|---|---|---|
| `DEFAULT_GCP_PROJECT_ID` (`platodoom/config.py:21`, re-imported `gcs_storage.py:42`) | `"986841091516"` | Authoritative GCP project ID. |
| `GCSStorageError` (`gcs_storage.py:173`) | `GCSStorageError(code: str, message: str, *, status_code: int = 400, details: Optional[Dict[str, Any]] = None)` | `.to_payload()` returns `{ok, error, error_code, code, status_code, message, details?}`. |
| `validate_gcs_object_path` (`gcs_storage.py:225`) | `(object_path: str, *, allowed_prefixes: Sequence[str] = CANONICAL_GCS_PREFIXES) -> str` | Rejects empty, control chars, `\`, leading/trailing `/`, `.`/`..`, and disallowed prefixes (`INVALID_OBJECT_PATH`, HTTP 400). |
| `FilmsGCSStore.__init__` (`gcs_storage.py:880`) | `(*, bucket=None, project_id=None, credentials_path=None, env=None, http_opener=None, api_base=None, upload_api_base=None)` | Supports injectable `http_opener` and local mock `api_base`/`upload_api_base` for deterministic unit/live-loopback testing. |
| `FilmsGCSStore.configured` / `require_bucket` (`gcs_storage.py:915-928`) | `configured -> bool`; `require_bucket() -> str` | Raises `GCSStorageError("GCS_NOT_CONFIGURED", status_code=400)` if unconfigured. |
| `FilmsGCSStore.head_object` (`gcs_storage.py:1421`) | `(object_path: str) -> Optional[Dict[str, Any]]` | Returns formatted metadata dict (`object_path`, `name`, `bucket`, `gcs_uri`, `size`, `size_bytes`, `content_type`, `generation`, `etag`, `updated_at`, `metadata`, `public_url`, `console_url`) or `None` on 404. |
| `FilmsGCSStore.list_objects` (`gcs_storage.py:1432`) | `(prefix: str, *, delimiter: Optional[str] = None, max_results: int = 1000) -> Dict[str, Any]` | Returns `{"items": [meta_dict, ...], "prefixes": [str, ...]}` with pagination. |
| `FilmsGCSStore.get_bytes` (`gcs_storage.py:1481`) | `(object_path: str, *, max_bytes: Optional[int] = None) -> Tuple[bytes, Dict[str, Any]]` | Generation-pinned read (`head_object` -> `GET ?alt=media&generation=G`). Default `max_bytes=16 MiB`; **pass `max_bytes=25*1024*1024` for Image Studio uploads/outputs**. |
| `FilmsGCSStore.get_json` (`gcs_storage.py:1520`) | `(object_path: str, *, default: Any = _MISSING_SENTINEL) -> Tuple[Dict[str, Any], str]` | Single-RTT `GET ?alt=media` reading `x-goog-generation` (falls back to generation-pinned `get_bytes` if header absent). Returns `(dict, generation_str)`, or `(deepcopy(default), "0")` on 404 when `default` supplied. |
| `FilmsGCSStore.put_bytes` (`gcs_storage.py:2045`) | `(object_path: str, data: bytes, *, content_type: str = "", if_generation_match=None, custom_metadata=None, cache_control=None, conflict_policy: str = "replace") -> Dict[str, Any]` | Multipart upload supporting `conflict_policy` (`"replace"`, `"unique_suffix"`, `"ask"`, `"skip"`) and OCC `if_generation_match`. |
| `FilmsGCSStore.put_json` (`gcs_storage.py:2125`) | `(object_path: str, payload: Mapping[str, Any], *, if_generation_match=None, custom_metadata=None, cache_control: Optional[str] = "no-cache, max-age=0") -> Dict[str, Any]` | UTF-8 JSON upload with default edge-bypass `Cache-Control: no-cache, max-age=0`. |
| `FilmsGCSStore.cas_update_json` (`gcs_storage.py:2148`) | `(object_path: str, mutator_fn: Callable[[Optional[Dict]], Dict], *, max_retries: int = 5, custom_metadata=None, metadata_fn=None) -> Tuple[Dict[str, Any], str]` | Full OCC CAS loop (`get_json` -> `mutator_fn` -> `put_json(if_generation_match=gen)`) retrying HTTP `412` with exponential backoff + jitter; raises `CATALOG_CONCURRENCY_CONFLICT` (409) when exhausted. |
| `FilmsGCSStore.delete_object` (`gcs_storage.py:2213`) | `(object_path: str, *, ignore_missing: bool = True) -> bool` | Returns `True` if deleted, `False` if 404 and `ignore_missing=True`. |
| `FilmsGCSStore.copy_or_move_object` (`gcs_storage.py:2222`) | `(src_path: str, dst_path: str, *, delete_source: bool = False, conflict_policy: str = "unique_suffix") -> Dict[str, Any]` | Server-side GCS `rewriteTo` copy (zero download/re-upload) supporting `conflict_policy` (`"unique_suffix"`, `"replace"`, `"ask"`, `"skip"`). Direct match for FS-037 `promote` to `refs/`. |

### 3.2 `platodoom/films.py` — Read-Only Import Surfaces (**DO NOT EDIT IN PART 1**)
| Symbol & Location | Exact Signature / Value | Reuse Notes & Gap Handling |
|---|---|---|
| `VALID_REF_CATEGORIES` (`films.py:46`) | `("people", "scenes", "assets", "styles")` | Exact allowed promotion categories for `promote_output_to_reference_library`. |
| `MAX_UPLOAD_FILE_BYTES` (`films.py:56`) | `25 * 1024 * 1024` (25 MiB) | Exact direct upload ceiling required by FS-037 §3.2 #2 & §4.2. |
| `VALID_CONFLICT_POLICIES` / `DEFAULT_CONFLICT_POLICY` (`films.py:103-104`) | `("unique_suffix", "replace", "ask")` / `"unique_suffix"` | Exact promotion conflict policy contract. |
| `FilmsError` (`films.py:182`) | `FilmsError(code: str, message: str, *, status_code: int = 400, details: Optional[Dict[str, Any]] = None)` | Structured error base class with `.to_payload()`. |
| `FilmsValidationError` (`films.py:211`) | `class FilmsValidationError(FilmsError)` | Fail-fast HTTP 400 validation exception used across all `/films` domain modules. |
| `sanitize_reference_filename` (`films.py:650`) | `(raw_name: str, expected_ext: Optional[str] = None) -> str` | Strips directories/control chars, bounds to 180 chars, raises `FilmsValidationError("INVALID_FILENAME")` on empty/unsafe names. |
| `inspect_image_payload` (`films.py:800`) | `(data: bytes, filename: str = "upload.png", *, max_bytes: int = MAX_UPLOAD_FILE_BYTES) -> Dict[str, Any]` | Pure-stdlib fail-fast validator accepting verified PNG/JPEG/WebP `<= max_bytes`, rejecting HEIC/PDF/SVG/GIF/BMP/TIFF/corrupt/oversized payloads (`EMPTY_FILE`, `FILE_TOO_LARGE`, `UNSUPPORTED_IMAGE_FORMAT`, `CORRUPT_IMAGE`, `MAGIC_BYTE_MISMATCH`). Returns `{ok, filename, format, mime_type, size_bytes, width, height, short_edge, is_grayscale, short_edge_warning, advisories}`. **Note:** Does NOT return `has_alpha` — `platodoom/image_studio.py` must add a lossless pure-stdlib alpha detector alongside calling `inspect_image_payload` without modifying `films.py`. |

*(Also `VALID_ASSET_SUBFOLDERS = ("props", "weapons", "vehicles")` exists at `platodoom/channels.py:147` — can be mirrored or imported read-only without touching `channels.py`.)*

### 3.3 `platodoom/films_colab.py` — Reusable Colab Helpers
| Symbol & Location | Exact Signature | Reuse Purpose |
|---|---|---|
| `DEFAULT_GCS_PROJECT_ID` (`films_colab.py:73`) | `"986841091516"` | Default `GCS_PROJECT_ID` `@param`. |
| `DRIVE_COLAB_LAUNCHERS_FOLDER_NAME` (`films_colab.py:74`) | `"PLATODOOM_COLAB_LAUNCHERS"` | Target Drive folder for `open_tab` launcher shell sync. |
| `COLAB_CELL_COUNT_JS` / `COLAB_AUTO_CONFIRM_DIALOGS_JS` (`films_colab.py:96, 109`) | JS strings | Cell hydration probe & Shadow DOM `"Run anyway"` auto-confirm. |
| `_resolve_platodoom_home` (`films_colab.py:148`) | `(env: Optional[Mapping[str, str]] = None) -> Path` | Root for local `0o600` staged notebooks (`<PLATODOOM_HOME>/colab_staged/`). |
| `inspect_colab_drive_auth_status` (`films_colab.py:359`) | `(*, config=None, env=None) -> Dict[str, Any]` | Zero-network readiness check for Drive write token (`ready`, `source`, `account`, `scopes`, `oauth_client_configured`, `reason`). |
| `_build_drive_launcher_filename` (`films_colab.py:622`) | `(notebook_name: str, scope_key: str, target_id: str) -> str` | Generates non-colliding per-session Drive filename `Qwen_Image_2_1_Studio__image_studio__<session_id>.ipynb`. |
| `sync_notebook_shell_to_drive` (`films_colab.py:688`) | `(nb_bytes: bytes, *, drive_filename: str, folder_name=DRIVE_COLAB_LAUNCHERS_FOLDER_NAME, config=None, env=None, http_opener=None, ...) -> Dict[str, Any]` | Uploads lightweight `.ipynb` shell with `application/vnd.google.colaboratory` MIME type; returns `{file_id, colab_url, ...}` or raises `FilmsError("DRIVE_AUTH_REQUIRED", status_code=401)`. |
| `_resolve_notebook_template_path` (`films_colab.py:917`) | `(backing_notebook: str, *, repo_dir=None, env=None) -> Path` | Resolves `notebooks/Qwen_Image_2_1_Studio.ipynb` across repo/runtime/cwd. |
| `_stamp_param_line` (`films_colab.py:955`) | `(line: str, name: str, py_literal: str) -> Tuple[str, bool]` | Stamps `<NAME> = <lit>  #@param ...` in memory preserving `#@param` metadata. |
| `_assert_notebook_has_no_hardcoded_secrets` (`films_colab.py:969`) | `(nb_obj: Mapping[str, Any], notebook_name: str) -> None` | Fail-fast `NOTEBOOK_SECRET_LEAK` (HTTP 500) guard before local/GCS/Drive writes. |
| `resolve_staged_local_notebook_path` / `write_local_configured_episode_notebook` (`films_colab.py:1160, 1175`) | Local `0o600` staged `.ipynb` writer pattern | Reuse atomic `0o600` temp-file + `os.replace` pattern from `_write_local_configured_batch_notebook` (`films_colab.py:3013`). |
| `_import_provision_colab_helpers` / `_preflight_autorun_environment` (`films_colab.py:1928, 1942`) | `() -> Any` / `() -> Tuple[Any, str]` | Synchronous fail-fast check for `selenium`, Chromium/Brave binary, and `~/.mcp-colab/chrome_profiles/colab_auth_mock` (raises HTTP 503 on missing prereqs). |
| `scripts/provision_colab_serving.py` helpers (accessed via `_import_provision_colab_helpers()`) | `_sync_headless_browser_profile(project_root, session_slug=...)`, `_detect_chromium_browser_binary()`, `_resolve_chromedriver_executable()`, `_upload_local_notebook_in_colab_browser(driver, local_nb, timeout_sec=...)`, `COLAB_RUN_ALL_JS`, `COLAB_DOM_INSPECT_JS`, `COLAB_KEEPALIVE_PING_JS` | Proven browser profile isolation (`session_slug="films_image_studio"`), direct local `.ipynb` upload, Run All trigger, 20s keepalive, and DOM polling. |

### 3.4 Read-Only Reference Notebook Contracts (`notebooks/MiniMax_H3_*.ipynb`)
1. **`notebooks/MiniMax_H3_Character_Swap.ipynb`:**
   - **Metadata (`nbformat: 4`):** `accelerator: "GPU"`, `colab: {name, gpuType: "A100", provenance: []}` (for Image Studio, also add `"machine_shape": "hm"` per FS-037 §4.3).
   - **Cell 1 `HeadlessGCSColabClient` + `_resolve_effective_gcs_bucket` + `_mint_sa_bearer_token`:** Zero Drive OAuth popups; resolves credentials from `/tmp/.platodoom_colab_runtime.json` -> env vars (`PLATODOOM_GCS_ACCESS_TOKEN`, `PLATODOOM_GCS_SA_JSON`, `GCP_SA_JSON`, `PLATODOOM_GCS_CREDENTIALS`, `GOOGLE_APPLICATION_CREDENTIALS`) -> Colab Secrets (`PLATODOOM_GCS_SA_JSON`, `GCP_SA_JSON`, `PLATODOOM_GCS_ACCESS_TOKEN`) -> `google.auth.default()`. Note: uses `("private" + "_key")` string concatenation so static secret guards never false-positive.
   - **Cell 3 `resolve_runtime_hf_token()` + HF transfer settings:** Sets `os.environ["HF_HUB_DISABLE_XET"] = "1"` and `os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"` BEFORE importing `huggingface_hub`; resolves `HF_TOKEN` from `/tmp/.platodoom_colab_runtime.json` -> Colab Secrets (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`) -> env (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN`) -> anonymous fallback; retries download with `HF_HUB_ENABLE_HF_TRANSFER="0"` fallback on transient errors.
2. **`notebooks/MiniMax_H3_Episode_Batch.ipynb`:**
   - **Cell 1 thread-safe `HeadlessGCSColabClient` (L226–L540):** Adds `self._tok_lock = threading.Lock()` (essential because Image Studio runs a background heartbeat daemon alongside the main worker loop!), `list_objects(prefix, delimiter=None)`, `get_json()`, `put_json()`, `cas_update_json()`, `download_to_path()`, `download_cached()`, `download_many_parallel()`, `upload_file()`.
   - **Additions required in `Qwen_Image_2_1_Studio.ipynb`'s `HeadlessGCSColabClient`:**
     - Add `delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool` (not present in Batch notebook, required for deleting `image_studio/inbox/<job_id>.json`).
     - Add `"cacheControl": "no-cache, max-age=0"` in `put_json` metadata and `headers={"Cache-Control": "no-cache, no-store"}` + `&generation={gen}` in `get_json` to guarantee strict linearizability and zero edge-cache staleness on `active.json`, `control.json`, and `job.json`.
   - **Cell 1 `BatchLeaseHeartbeat` (L767–L824):** Proven background daemon thread (`threading.Event` stop flag + `daemon=True` thread) pattern to adapt for Image Studio's `5s` `active.json` heartbeat & superseded-session detection.
   - **Cell 1 `emit_batch_receipt_and_unassign` (L979–L1018):** Prints single-line JSON receipt sentinel (`flush=True` + `sys.stdout.flush()` + `time.sleep(0.5)`) **BEFORE** calling `google.colab.runtime.unassign()` so Selenium Auto-Run reliably captures `unassign_invoked: True` before Colab tears down the kernel/modal.

---

## 4. Required Code Edits, Additions & Callers (Part 1 of 2 ONLY)

### 4.1 Existing Files Requiring Modification
| File | Exact Required Edits | Upstream Callers / Downstream Impact |
|---|---|---|
| `platodoom/gcs_storage.py` | 1. Add `"image_studio/"` to `CANONICAL_GCS_PREFIXES` (L52–L60).<br>2. Add `"image_studio/"` to `protected_prefixes` in `_is_safe_wipe_target()` (L3687).<br>3. Add `counts["image_studio/"] = len((gcs.list_objects("image_studio/", max_results=100000).get("items") or []))` in `_audit_preserved_counts()` (L3693–L3718). | Enables all `FilmsGCSStore` methods on `image_studio/...`; guarantees `platodoom films wipe-videos --confirm-wipe` preserves `image_studio/` and proves it in `preserved_counts_before/after`. Existing callers: `platodoom/films.py:21129`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`. |
| `platodoom/films_colab.py` | Add strictly isolated Image Studio notebook staging, Drive sync, and Selenium Auto-Run helpers (ZERO edits to `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`):<br>- Constants: `IMAGE_STUDIO_NOTEBOOK_NAME = "Qwen_Image_2_1_Studio.ipynb"`, `IMAGE_STUDIO_BACKING_NOTEBOOK = "notebooks/Qwen_Image_2_1_Studio.ipynb"`, `IMAGE_STUDIO_BROWSER_PROFILE_SLUG = "films_image_studio"`, `IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")`.<br>- Isolated state: `_IMAGE_STUDIO_AUTORUN_LOCK`, `_IMAGE_STUDIO_CANCEL_EVENT`, `_IMAGE_STUDIO_WORKER_THREAD`, `_IMAGE_STUDIO_AUTORUN_STATE`.<br>- Functions: `build_configured_image_studio_notebook_dict`, `resolve_staged_image_studio_notebook_path`, `write_local_configured_image_studio_notebook`, `stage_image_studio_colab_notebook`, `parse_image_studio_receipt_from_output`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `_run_selenium_colab_image_studio_worker` (with `session_slug="films_image_studio"`, `max_runtime_sec >= session_soft_limit_sec + 1800`, 20s keepalive, receipt-first unassign detection before `dialogErrors`), `launch_image_studio_on_colab`. | Called by `platodoom/image_studio.py` (`boot_session`, `get_session_status`, `request_shutdown`) and later by Part 2 HTTP handlers in `platodoom/films.py`. Zero regression to `launch_episode_on_colab`, `launch_swap_on_colab`, `launch_conditional_batch_on_colab`. |
| `platodoom/bundle.py` | Add `"platodoom/image_studio.py"` (alphabetical after `"platodoom/gemini_compiler.py"`) and `"notebooks/Qwen_Image_2_1_Studio.ipynb"` (alphabetical after `"notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb"`) to `RUNTIME_BUNDLE_MANIFEST` (`177 -> 179` entries). | Consumed by `compute_bundle_digest`, `bootstrap_directory_platodoom_runtime`, `sync_global_platodoom_template`, and manifest parity tests. |
| `bin/platodoom.mjs` | Add the exact same two entries (`"platodoom/image_studio.py"`, `"notebooks/Qwen_Image_2_1_Studio.ipynb"`) in the **exact same order** to `RUNTIME_BUNDLE_MANIFEST` (`177 -> 179` entries). | Enforced by exact-order tuple equality assertions in `tests/test_batch_architecture_and_ui.py`, `tests/test_fs029_*`, `tests/test_fs030_*`, `tests/test_fs031_*`, `tests/test_omp_harness_rpc_cutover.py`, etc. |
| `package.json` | Add `"notebooks/Qwen_Image_2_1_Studio.ipynb"` to `"files"` array (L20–L26) alongside the other tracked notebooks. | Ensures npm distribution includes the tracked Image Studio notebook. |
| Existing manifest-count tests (5 files) | Update hardcoded `177` length assertions to `179` in:<br>1. `tests/test_fs015_local_control_plane.py:130`<br>2. `tests/test_fs026_part1_afk_foundation.py:1432`<br>3. `tests/test_fs026_part2_afk_factory_e2e.py:704`<br>4. `tests/test_fs032_part1_manual_colab_launch.py:440`<br>5. `tests/test_fs032_part2_engine_native_sizing.py:310` | Prevents regression failures in existing test suite when `RUNTIME_BUNDLE_MANIFEST` grows from 177 to 179 entries. |

### 4.2 New Files to Create in Part 1
1. **`platodoom/image_studio.py`** — Pure-stdlib core domain engine & `{GCS Single Source of Truth}` `image_studio/` store:
   - **Domain Constants & Contracts (§2):**
     - `QWEN_IMAGE_MODEL_ID = "Qwen/Qwen-Image-2.1"`, `OFFICIAL_2K_ASPECT_RATIOS` (`1:1 -> 2048x2048`, `4:3 -> 2400x1792`, `3:4 -> 1792x2400`, `3:2 -> 2528x1696`, `2:3 -> 1696x2528`, `16:9 -> 2752x1536`, `9:16 -> 1536x2752`), `OFFICIAL_1K_ASPECT_RATIOS` (`1:1 -> 1024x1024`, `4:3 -> 1184x896`, `3:4 -> 896x1184`, `3:2 -> 1248x832`, `2:3 -> 832x1248`, `16:9 -> 1376x768`, `9:16 -> 768x1376`), `DIM_MULTIPLE = 32`, `MIN_SIDE_PX = 512`, `MAX_SIDE_PX = 2752`, `MAX_PIXEL_AREA = 4_300_800`, `MAX_REFERENCE_IMAGES = 10`, `VALID_CONDITION_RESOLUTIONS = (1024, 1536, 2048)`, `SESSION_STALE_AFTER_SEC = 45.0`.
   - **Fail-Fast Validation Helpers (§2 & §6):**
     - `detect_image_has_alpha(data: bytes, fmt: str) -> bool` (lossless pure-stdlib PNG IHDR `color_type in (4, 6)` + `tRNS` chunk; WebP `VP8X` bit `0x10` / `VP8L` alpha bit; JPEG `False`).
     - `inspect_studio_image_payload(data: bytes, filename: str)` — delegates to `platodoom.films.inspect_image_payload(...)` and enriches with `has_alpha` without mutating bytes.
     - `format_rgba_effective_prompt(prompt: str, transparent_background: bool) -> str` — applies exact official Qwen RGBA wrapper without double-wrapping.
     - `compute_match_image_dimensions(src_w: int, src_h: int, resolution_tier: str = "2k") -> Tuple[int, int]` — exact §2.2 area formula rounded to multiples of 32 and clamped within `[512, 2752]` & area `<= 4,300,800`.
     - `resolve_and_validate_dimensions(...)` — strict fail-fast `INVALID_DIMENSIONS` for raw non-multiple-of-32 or out-of-envelope dimensions.
     - `validate_job_request(...)` — enforces `EMPTY_PROMPT`, `TOO_MANY_REFERENCE_IMAGES` (`> 10`), `INVALID_DIMENSIONS`, `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` (`condition_resolution > 1024` when `N >= 4`), `INVALID_STEPS` (`not 10..60`), `INVALID_CFG_CONFIGURATION` (half-configured `true_cfg_scale > 1.0` vs empty `negative_prompt` or vice versa, or `> 10.0`), `INVALID_NUM_IMAGES` (`not 1..4`), `INVALID_SEED`, derives `mode` (`t2i`/`single_edit`/`multi_ref`), pins `use_kv_cache=True`.
     - `validate_media_proxy_path(object_path: str) -> str` — strictly restricts reads to `image_studio/` and `refs/` prefixes (HTTP `400`/`403` on traversal or foreign prefixes per §6 #16).
   - **GCS Store & Lifecycle Orchestrator (`ImageStudioGCSStore` — §3.1, §4.1):**
     - `get_session_status(...)`: reads `image_studio/session/active.json`, detects `> 45s` staleness -> `stale`/`offline`, reconciles stuck `running` jobs for dead `session_id` to `failed` (`WORKER_LOST`), merges `get_image_studio_colab_autorun_status()` + `inspect_colab_drive_auth_status()`.
     - `boot_session(...)`: creates `session_id = img_sess_<YYYYMMDD_HHMMSS>_<hex6>`, calls `launch_image_studio_on_colab(...)`, returns `colab_url`, `download_url`, `session_id`, `autorun`.
     - `request_shutdown(...)`: writes `image_studio/session/control.json` (`action: "shutdown"`) and optionally stops local `films_image_studio` Auto-Run.
     - `upload_reference_image(data, filename)`: validates via `inspect_studio_image_payload`, uploads raw RGBA-preserved bytes to `image_studio/uploads/<upload_id>/<sanitized_filename>`.
     - `create_job(...)`: validates referenced GCS objects exist, writes `image_studio/jobs/<job_id>/job.json` FIRST and `image_studio/inbox/<job_id>.json` SECOND (topological ordering).
     - `list_jobs(limit=50)` / `get_job(job_id)` / `cancel_job(job_id)` / `delete_job(job_id)`.
     - `promote_output_to_reference_library(...)`: server-side `gcs.copy_or_move_object(..., delete_source=False)` directly from `image_studio/jobs/<job_id>/outputs/<file>` to `refs/{people,scenes,assets/<sub_folder>,styles}/<sanitized_png>`.
     - `read_media_bytes(object_path)`: validates proxy path scope (`image_studio/` or `refs/`) and reads with `max_bytes=MAX_UPLOAD_FILE_BYTES`.
2. **`notebooks/Qwen_Image_2_1_Studio.ipynb`** — Dedicated tracked Colab live worker notebook (§4.3, §5):
   - Valid `nbformat: 4`, metadata `accelerator: "GPU"`, `colab.gpuType: "A100"`, `colab.machine_shape: "hm"`.
   - Cell 0 (Markdown overview) + 4 clean Code Cells:
     - **Cell 1:** Exact 5 `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`); thread-safe `HeadlessGCSColabClient` (with `delete_object`, `cas_update_json`, `no-cache` headers); fail-fast GPU/RAM/NVMe hardware gate (`>= 21.0 GiB` VRAM, `a100_80gb_resident` for `>= 70.0 GiB` else `cpu_offload_vae_tiling` requiring `>= 48.0 GiB` host RAM, and `>= 45.0 GiB` free NVMe — recording `state: "error"` to `active.json` before raising!); OCC CAS claim of `image_studio/session/active.json` (`state: "booting"` + `worker_token`); `5s` background heartbeat daemon + `emit_image_studio_receipt_and_unassign()`.
     - **Cell 2:** Idempotent install/verify of `torch>=2.4.0`, `transformers>=5.17`, `diffusers>=0.43.0` (`QwenImage21Pipeline` import check with `git+https://github.com/huggingface/diffusers` fallback only if absent), `accelerate`, `pillow`, `huggingface_hub[hf_transfer]`.
     - **Cell 3:** `active.json` -> `downloading_model`; `resolve_runtime_hf_token()` (Colab Secrets `HF_TOKEN` / `PLATODOOM_HF_TOKEN` / ephemeral runtime / env — zero hardcoded tokens); downloads full unquantized BF16 `Qwen/Qwen-Image-2.1` to local NVMe `/content/hf_cache` (skipped if cached); `active.json` -> `loading_pipeline`; loads `QwenImage21Pipeline` in `torch.bfloat16`; applies `.to("cuda")` (`a100_80gb_resident`) OR `enable_model_cpu_offload()` + `vae.enable_tiling()` (`cpu_offload_vae_tiling`); transitions `active.json` -> `ready`.
     - **Cell 4:** Live no-tunnel GCS worker loop polling `control.json` and `image_studio/inbox/` every `1.5s`; fencing check (`session_id`/`worker_token`); claims oldest sorted `job_id`; downloads references preserving RGBA; executes `QwenImage21Pipeline` sequentially (`batch_size=1`, deterministic `seed + idx`) with `callback_on_step_end` updating `job.json` progress and setting `pipe._interrupt = True` on `cancel_requested` or `control.json` shutdown; saves lossless PNGs preserving alpha -> uploads outputs -> commits `job.json` -> deletes `inbox/<job_id>.json` -> clears VRAM cache -> returns to `ready`; catches job-scoped errors cleanly; emits `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` + marks `active.json` `offline` (`unassign_invoked: True`) before `google.colab.runtime.unassign()` on `user_shutdown`, `idle_timeout`, `soft_limit`, or `superseded`.
3. **New Part 1 Test Suite (e.g., `tests/test_fs037_part1_image_studio_backend.py`)** covering §7.1, §7.2, and local-verifiable §7.4 (notebook JSON/AST/stamping/secret-guard, Drive `open_tab` vs `DRIVE_AUTH_REQUIRED`, isolated `films_image_studio` Auto-Run state & receipt-first unassign without touching `_AUTORUN_STATE`/`_BATCH_AUTORUN_STATE`, all §2 input contracts & error codes, RGBA alpha preservation end-to-end, topological inbox/job enqueue + cancel + delete + server-side `promote` to `refs/`, stale worker recovery, `wipe_all_generated_videos` preserving `image_studio/`, and `RUNTIME_BUNDLE_MANIFEST` 179-entry parity across `bundle.py`, `bin/platodoom.mjs`, and `package.json`).

### 4.3 Explicitly Deferred / Out-of-Scope Files (DO NOT TOUCH in Part 1)
- **Deferred to FS-037 Part 2:** `platodoom/films.py` (routes `/api/image-studio/*`, 3rd UI tab, `FILMS_MODES_REGISTRY["image"]`, CLI subcommand), `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`.
- **Permanently Out of Scope:** `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/afk/`, `platodoom/rsi/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.

