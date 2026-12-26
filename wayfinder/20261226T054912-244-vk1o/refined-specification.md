# Refined Specification (Auto-Bridged Stage 1 for FS-037 Part 2 Run `20261226T054912-244-vk1o`)

## Active FS-037 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T054912-244-vk1o/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261226T054912-244-vk1o/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all Part 2 `platodoom/films.py` + `platodoom/session.py` edits, pytest API/CLI/REPL suites, and live local Playwright UI verification).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261226T054912-244-vk1o` for human review and live Colab A100 smoke testing before merging to main.

## FS-037 PART 2 OF 2 Governance, API/UI/CLI Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`). Reuse Part 1 (`platodoom/image_studio.py` and `platodoom/films_colab.py`) cleanly rather than duplicating domain validators or GCS logic inside `platodoom/films.py`.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1):**
  - **IN SCOPE (§3.2, §3.3, §4.2, §6, §7.1–§7.3):**
    1. **Loopback HTTP API Routes (`/api/image-studio/*`) in `platodoom/films.py` (§4.2):**
       - Inherit existing loopback `127.0.0.1` session cookie + `X-Platodoom-CSRF` protection on every mutating route (`POST`, `DELETE`).
       - Wire all 12 specified routes cleanly onto Part 1's `ImageStudioGCSStore` & `films_colab` functions: `GET /api/image-studio/status`, `POST /api/image-studio/session/boot`, `POST /api/image-studio/session/shutdown`, `POST /api/image-studio/uploads` (preserving native RGBA PNG/WebP bytes, `<= 25 MiB`, fail-fast via `inspect_image_payload`), `GET /api/image-studio/jobs`, `POST /api/image-studio/jobs`, `GET /api/image-studio/jobs/<job_id>`, `POST /api/image-studio/jobs/<job_id>/cancel`, `DELETE /api/image-studio/jobs/<job_id>`, `POST /api/image-studio/jobs/<job_id>/promote`, `GET /api/image-studio/media?path=<gcs_object_path>` (strictly scoped to `image_studio/` and `refs/`, rejecting `..` or outside prefixes with HTTP `400`/`403`), and `GET /api/image-studio/notebook/<filename>` (serving `0o600` staged `.ipynb`).
    2. **3rd Top-Level Workspace Tab (`Image Studio`) in `platodoom/films.py` HTML/CSS/JS (§3.2):**
       - Add **`Image Studio`** tab alongside `Reference Library` and `Channels Studio` (`?workspace=image` deep link supported); keep layout crisp and utility-only per FS-034.
       - **Top Session Control Bar:** Live session status pill (`Offline` / `Booting` / `Downloading Model (33.2 GB)` / `Loading Pipeline` / `Ready · <GPU> (<VRAM> GB)` / `Generating (Step k/40)` / `Shutting Down`), `Boot & Open in Colab ↗`, `Boot & Auto-Run ▶`, idle timeout selector (`5..180m`, default `30m`), 1-click `.ipynb` download link once staged, `Shut Down GPU` (and `Open Colab Tab ↗` / `Stop Auto-Run Browser` when live), plus non-blocking `Qwen/Qwen-Image-2.1 · Full BF16 · 40 Steps · Non-Commercial Research License` badge/tooltip.
       - **Reference & Edit Image Tray (`0..10` Ordered Slots):** `<image1>..<image10>` numbered chips with thumbnails, dimensions, RGBA badge, move-left/move-right reorder controls updating tags immediately, click-to-insert `<imageN>` into prompt when `N >= 2`, inline Reference Library picker (`people`/`scenes`/`assets`/`styles`), drag-and-drop/file upload preserving RGBA, and contextual `N=0 / N=1 / N>=2` prompt guidance hint (never `<image1>` for single-image edits; mandatory `<image1>..<imageN>` for `N >= 2`).
       - **Prompt & Generation Controls:** Prompt textarea, `2K Native` (default) vs `1K Fast` toggle, official aspect ratios (`1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16` displaying exact pixel dims) + dynamic `Match <imageK>` option(s) when `N >= 1` (defaulting to `Match <image1>` on edit), `Transparent Background (RGBA)` toggle, Variations (`1..4`, default `1`), Seed (`Random` or explicit int), collapsible Advanced drawer (`Steps 10..60` default `40`, `true_cfg_scale` default `1.0` + `Negative Prompt` with `2x render time` note, `Condition Image Resolution` `1024`/`1536`/`2048` capped at `1024` when `N >= 4`), primary `Generate Image` / `Run Edit` button (supports queue-before-boot & FIFO queueing), and active job live progress banner (`Step k/N`) with `Cancel Job` button.
       - **Output Gallery & Iteration Loop:** Reverse-chronological job list with checkered backdrop behind transparent RGBA outputs, full-size lightbox preview, and per-output actions: **`Edit This Image`** (loads into Slot 1 + sets `Match <image1>` + focuses prompt), **`Add as Reference`** (appends up to 10 slots), **`Save to Reference Library`** (`people`/`scenes`/`assets`+subfolder/`styles`, filename + conflict policy, immediately refreshes Reference Library), **`Download PNG`**, and **`Delete Job`**.
       - **Tab-Scoped Polling Hygiene:** Poll `/api/image-studio/status` (`3s`) and active job progress (`2s`) ONLY while the `Image Studio` tab is active; pause cleanly when switching to `Reference Library` or `Channels Studio`.
    3. **CLI & REPL `/films image` Integration (`platodoom/films.py`, `platodoom/session.py`) (§3.3):**
       - Register `'image'` in `CANONICAL_MODE_ORDER` and `FILMS_MODES_REGISTRY` pointing to `notebooks/Qwen_Image_2_1_Studio.ipynb`.
       - Support `platodoom films image [--port <n>] [--no-open] [--json]` in `run_films_cli` and `/films image` in `platodoom/session.py`, launching directly to `?workspace=image` within `<= 500 ms` (`--no-open --json`), preserving all existing `/films` & `/films swap` behaviors.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT re-architect Part 1's notebook or GCS schemas (only tiny non-breaking import/export adjustments if genuinely required); zero edits to `web/`, `platodoom/web_api.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/repl.py`, `platodoom/cli.py`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..036*.mts`, `.sandcastle/scan-plan-implement-fs037-part1.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and verification suites.
- **Runtime Verification Hygiene:** Syntax-check embedded JS in `platodoom/films.py`, run comprehensive `pytest` suites (`tests/test_fs037_part2_films_api_and_ui.py` covering all 12 `/api/image-studio/*` routes, CSRF enforcement, traversal rejection, RGBA upload & promotion roundtrips, CLI `platodoom films image --no-open --json`, `platodoom films modes --json`, REPL `/films image`, plus regression `tests/test_fs034_studio_declutter_and_previews.py` and `tests/test_fs037_part1_image_studio_engine.py`), AND boot a real local `FilmsLocalServer` with an isolated fake/local GCS store to live-verify via scoped `playwright` MCP (`0` JS console errors): 3rd `Image Studio` tab rendering & `?workspace=image` deep link, session status/boot/shutdown controls, `0..10` reference slot tray + Reference Library picker + RGBA upload + reorder + `<imageN>` tag insertion + contextual hints, 2K/1K & `Match <imageK>` dimension updates, RGBA toggle & checkered output gallery preview, `Edit This Image` / `Add as Reference` / `Save to Reference Library`, and untouched `Reference Library` + `Channels Studio` tabs. Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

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
# Codebase & Runtime Dataflow Map — FS-037 Part 2 of 2 (`platodoom films` Image Studio API, 3rd Top-Level UI Tab, CLI/REPL `/films image` & Live Playwright UI Verification)

**Run ID:** `20261226T054912-244-vk1o`  
**Branch:** `agent/codebase-mapper-20261226T054912-244-vk1o`  
**Specification:** [functional_specification_037.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T054912-244-vk1o/functional_specification_037.md) (§3.2, §3.3, §4.2, UI/API/CLI rows of §6, and §7.1–§7.3)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261226T054912-244-vk1o/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`)

---

## 1. Current Project Shape & Entry Points

### 1.1 Merged Part 1 Foundation (Already on `main` via `df57c80` / `3c06bb2`)
Part 1 delivered the complete domain engine, `{GCS Single Source of Truth}` orchestrator, tracked Colab worker notebook, isolated Selenium Auto-Run worker, wipe protection, and bundle manifest updates:

| File | Role & Merged Status |
|---|---|
| `platodoom/image_studio.py` (1,642 lines) | Complete pure-stdlib `Qwen/Qwen-Image-2.1` validation engine (`validate_job_request`, `compute_match_image_dimensions`, `validate_explicit_dimensions`, `resolve_and_validate_dimensions`, `detect_image_has_alpha`, `inspect_studio_image_payload`, `format_rgba_effective_prompt`, `validate_media_proxy_path`, `validate_job_id`, `generate_job_id`) + `ImageStudioGCSStore` orchestrator covering every GCS operation under `image_studio/`. |
| `platodoom/films_colab.py` (L4125–L5272) | Dedicated isolated Image Studio notebook stager (`build_configured_image_studio_notebook_dict`, `resolve_staged_image_studio_notebook_path`, `write_local_configured_image_studio_notebook`, `stage_image_studio_colab_notebook`) and isolated Auto-Run worker (`launch_image_studio_on_colab`, `get_image_studio_colab_autorun_status`, `stop_image_studio_colab_autorun`, `parse_image_studio_receipt_from_output`) pinned to browser profile slug `films_image_studio` with its own `_IMAGE_STUDIO_AUTORUN_STATE` / `_IMAGE_STUDIO_AUTORUN_LOCK` (zero collision with MiniMax `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE`). |
| `notebooks/Qwen_Image_2_1_Studio.ipynb` (1,921 lines) | Tracked 4-cell A100 High-RAM (`gpuType: "A100"`, `machine_shape: "hm"`) live no-tunnel GCS worker notebook with stamped `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`). |
| `platodoom/gcs_storage.py` | Already includes `"image_studio/"` in `CANONICAL_GCS_PREFIXES` (L60), `_is_safe_wipe_target` `protected_prefixes` (L3688), and `_audit_preserved_counts` (L3699), guaranteeing `platodoom films wipe-videos --confirm-wipe` preserves `image_studio/` and `refs/` untouched. |
| `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json` | Already register `platodoom/image_studio.py` and `notebooks/Qwen_Image_2_1_Studio.ipynb` in the runtime bundle manifest. |
| `tests/test_fs037_part1_image_studio_engine.py` (1,583 lines) | Comprehensive Part 1 verification suite with pure-stdlib RGBA/RGB/JPEG/WebP generators and a linearizable loopback fake GCS HTTP server (`_LoopbackGCSState`, supporting `GET`/`HEAD`/`LIST(delimiter)`/`PUT(multipart + ifGenerationMatch 412)`/`POST(rewriteTo)`/`DELETE`). |

### 1.2 Active Part 2 Entry Points & Files to Modify
Only **two** production Python files require edits for Part 2 (plus new Part 2 tests):

1. **`platodoom/films.py` (21,274 lines)** — Hosts:
   - Mode registry (`CANONICAL_MODE_ORDER` L112, `FILMS_MODES_REGISTRY` L114–L177, `list_films_modes` L505, `resolve_films_mode` L585, `format_films_modes_text` L624).
   - Embedded Studio SPA HTML/CSS/JS (`_render_studio_html(csrf_token, port)` L4256–L17238).
   - Loopback HTTP server (`FilmsLocalServer` L17562–L20636) with host/origin/session-cookie/CSRF enforcement (`_guard_api` L18431–L18460), `/launch` handshake (L18469–L18494), `/auth/callback` (L18497–L18521), `/api/*` router (L18536–L20594), and `build_launch_url` (L18204–L18217).
   - Server lifecycle & CLI dispatcher (`ensure_films_server` L20732, `get_films_status` L20775, `stop_films_server` L20850, `format_films_status_text` L20886, `run_films_cli` L20925–L21274).
   - Note: `platodoom/cli.py` (L765–L768 & L864–L872) already forwards all `platodoom films ...` subcommands verbatim to `platodoom.films.run_films_cli(...)`, so **zero edits to `platodoom/cli.py`** are required.
2. **`platodoom/session.py` (9,483 lines)** — Hosts the interactive REPL `/films` slash-command parser & dispatcher (`if cmd == "/films":` L7643–L7798) and `/help` text (L7883).

### 1.3 Runtime & Verification Environment
- **Loopback security boundary:** `127.0.0.1` only; `Host` must be `127.0.0.1:<port>` or `localhost:<port>`; `Origin` must match loopback or be absent; `Sec-Fetch-Site` must be `same-origin` or `none`; all `/api/*` routes require `HttpOnly; SameSite=Strict` session cookie (`_SESSION_COOKIE_NAME`); all non-`GET`/`HEAD` `/api/*` routes require `X-Platodoom-CSRF` (`_CSRF_HEADER_NAME`, L91).
- **CSP header (`_send_html` L18373–L18381):**
  `default-src 'self' 'unsafe-inline' blob: data:; connect-src 'self'; img-src 'self' blob: data:; media-src 'self' blob: data:; frame-ancestors 'none'`
  — Supports inline CSS/JS, `blob:` object URLs for drag-drop previews, and same-origin `/api/image-studio/media?path=...` image tags cleanly without CSP changes.
- **Playwright runtime availability:** `/opt/anaconda3/bin/python3` has Playwright installed (`/opt/anaconda3/lib/python3.12/site-packages/playwright/__init__.py`) and `/opt/anaconda3/bin/playwright` is present on PATH; Node `node --check` is also available (required by `tests/test_fs034_studio_declutter_and_previews.py` L361).

---

## 2. End-to-End Dataflow & Storage

### 2.1 Existing `platodoom films` Server & UI Dataflow
```text
CLI (`platodoom films [open|swap|image|modes|status|stop]`)
  └─▶ platodoom/cli.py (passthrough) ─▶ platodoom/films.py:run_films_cli()
REPL (`/films [open|swap|image|modes|status|stop]`)
  └─▶ platodoom/session.py (L7643) ──▶ ensure_films_server(workspace=..., channel_id=...)
                                          │
                                          ▼
                         FilmsLocalServer (`127.0.0.1:<port>`)
                           ├─ GET /launch?token=<tok>&... ──▶ Sets HttpOnly session cookie, 302 to /?<workspace|ws>=...
                           ├─ GET /auth/callback ───────────▶ Completes Drive OAuth PKCE, 302 to /?auth_notice=...&<workspace|ws>=...
                           ├─ GET / ────────────────────────▶ Renders _render_studio_html(csrf_token, port) (single inline <script>)
                           ├─ GET /api/status ──────────────▶ GCS readiness, colab_drive_auth, gemini/hf status, list_films_modes()
                           ├─ GET /api/files?include_videos=1&include_voices=1&include_asset_subfolders=1
                           │     └─▶ ChannelGCSStore.list_reference_files() ──▶ state.library.{people,scenes,assets,styles,...}
                           └─ /api/image-studio/* (NEW IN PART 2)
                                 └─▶ FilmsLocalServer._get_image_studio_store()
                                       └─▶ platodoom.image_studio.ImageStudioGCSStore(self._get_gcs_store(), config=..., env=...)
                                             └─▶ FilmsGCSStore ──▶ gs://<bucket>/image_studio/... & refs/...
```

### 2.2 `{GCS Single Source of Truth}` Storage Layout (`gs://<bucket>/image_studio/`)
Managed entirely by Part 1's `ImageStudioGCSStore` and `notebooks/Qwen_Image_2_1_Studio.ipynb`:
- `image_studio/session/active.json` — Live worker heartbeat & fencing doc (`state`, `session_id`, `worker_token`, `gpu_name`, `gpu_vram_gb`, `host_ram_gb`, `execution_mode`, `active_job_id`, `jobs_completed`, `idle_timeout_sec`, `idle_remaining_sec`, `updated_at`, `message`, `error`). Staleness threshold: `> 45.0s` (`SESSION_STALE_AFTER_SEC`).
- `image_studio/session/control.json` — Remote shutdown command (`{session_id, action: "shutdown", requested_at}`).
- `image_studio/uploads/<upload_id>/<sanitized_filename>` — Direct user-uploaded reference/edit images (PNG/JPEG/WebP `<= 25 MiB`, lossless alpha preserved; GCS custom metadata stores `platodoom_width`, `platodoom_height`, `platodoom_has_alpha`, `platodoom_format`).
- `image_studio/jobs/<job_id>/job.json` — Authoritative job manifest, live step progress (`progress: {step_current, step_total, image_index, image_total, elapsed_sec, message}`), `cancel_requested`, `outputs`, `timings`, `error`.
- `image_studio/inbox/<job_id>.json` — Lightweight FIFO dispatch pointer (`O(waiting_jobs)` listing; written strictly AFTER `job.json`, deleted upon claim/cancel/reconcile).
- `image_studio/jobs/<job_id>/outputs/out_<NN>.png` — Lossless PNG/RGBA output assets written by the Colab worker.
- `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb` — Latest GCS backup copy of the parameter-stamped launcher notebook; local copy staged at `<PLATODOOM_HOME>/staged_notebooks/image_studio/Qwen_Image_2_1_Studio.ipynb` (`0o600`).
- `refs/{people,scenes,assets/{props,weapons,vehicles},styles}/<filename>.png` — Target destination for zero-download server-side GCS `rewriteTo` promotion (`promote_output_to_reference_library`).

---

## 3. Existing Modules & Functions to Reuse (Zero Duplication)

### 3.1 Part 1 Public Contracts in `platodoom/image_studio.py` (Delegate, Do Not Duplicate)
- **Constants:**
  - `OFFICIAL_2K_ASPECT_RATIOS`, `OFFICIAL_1K_ASPECT_RATIOS`, `MAX_REFERENCE_IMAGES` (`10`), `DIM_MULTIPLE` (`32`), `MIN_SIDE_PX` (`512`), `MAX_SIDE_PX` (`2752`), `MAX_PIXEL_AREA` (`4_300_800`), `VALID_CONDITION_RESOLUTIONS` (`(1024, 1536, 2048)`), `MULTI_REF_COND_RES_THRESHOLD` (`4`), `MIN_INFERENCE_STEPS` (`10`), `MAX_INFERENCE_STEPS` (`60`), `DEFAULT_INFERENCE_STEPS` (`40`), `MIN_TRUE_CFG_SCALE` (`1.0`), `MAX_TRUE_CFG_SCALE` (`10.0`), `MIN_NUM_IMAGES` (`1`), `MAX_NUM_IMAGES` (`4`), `SESSION_STALE_AFTER_SEC` (`45.0`), `QWEN_IMAGE_MODEL_ID` (`"Qwen/Qwen-Image-2.1"`).
- **`ImageStudioGCSStore(gcs=None, *, config=None, env=None, now_fn=None)`** (L819–L1642):
  - `get_session_status(*, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` (L911)
    - Returns `{ok, configured, bucket, state, raw_state, effective_state, is_live, is_stale, age_sec, stale_after_sec, session, inbox_count, reconciled_job_ids, autorun, drive_auth}`.
    - Automatically handles `> 45s` staleness detection and OCC CAS `WORKER_LOST` job reconciliation.
  - `boot_session(*, mode="open_tab", idle_timeout_min=30, session_soft_limit_sec=28800, headless=False, repo_dir=None, worker_fn=None, drive_sync_fn=None) -> Dict[str, Any]` (L996)
    - Delegates to `films_colab.launch_image_studio_on_colab(...)`.
    - Raises `FilmsError("DRIVE_AUTH_REQUIRED", ..., status_code=401, details={"session_id", "notebook_name", "download_url", "local_notebook_path", "gcs_notebook_uri"})` if Drive write auth is missing on `open_tab`.
    - Raises `FilmsValidationError` (`400`) on invalid `mode`, `idle_timeout_min`, `session_soft_limit_sec`, or unconfigured GCS.
    - Returns `{ok, mode, session_id, notebook_name, colab_url, download_url, drive_file_id, ..., autorun}` (plus `run_id` when `mode == "autorun"`).
  - `request_shutdown(*, session_id=None, stop_autorun=False) -> Dict[str, Any]` (L1020)
    - Writes `image_studio/session/control.json` (`action: "shutdown"`). Optionally stops local `films_image_studio` Auto-Run thread when `stop_autorun=True`.
    - Returns `{ok, session_id, action, control_path, requested_at, autorun_stopped}`.
  - `upload_reference_image(data: bytes, filename: str) -> Dict[str, Any]` (L1066)
    - Enforces magic bytes, `<= 25 MiB`, corrupt/unsupported format rejection (`UNSUPPORTED_IMAGE_FORMAT`, `CORRUPT_IMAGE`, `FILE_TOO_LARGE`) and lossless alpha detection (`has_alpha`).
    - Returns `{ok, upload_id, source_kind: "studio_upload", gcs_object_path, gcs_uri, filename, format, mime_type, size_bytes, width, height, has_alpha}`.
    - **HTTP glue note:** Does NOT attach `preview_url` — the HTTP handler MUST add `preview_url: f"/api/image-studio/media?path={urllib.parse.quote(res['gcs_object_path'], safe='')}"`.
  - `create_job(payload: Mapping[str, Any]) -> Dict[str, Any]` (L1200)
    - Enforces ALL §2 contracts fail-fast before GCS I/O (`EMPTY_PROMPT`, `TOO_MANY_REFERENCE_IMAGES`, `INVALID_DIMENSIONS`, `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`, `INVALID_STEPS`, `INVALID_CFG_CONFIGURATION`, `INVALID_NUM_IMAGES`, `INVALID_SEED`, `INVALID_KV_CACHE_SETTING`, `REFERENCE_NOT_FOUND`), resolves missing ref dims/alpha from GCS metadata or raw bytes, writes `job.json` FIRST and `inbox/<job_id>.json` SECOND.
    - Returns `{ok, job, job_object_path, inbox_object_path}`.
  - `list_jobs(*, limit: int = 50) -> Dict[str, Any]` (L1318)
    - Returns `{ok, jobs, count, limit}` sorted newest-first using a single `delimiter="/"` listing + bounded parallel reads.
  - `get_job(job_id: str) -> Dict[str, Any]` (L1309)
    - Returns `{ok, job}` or raises `404 JOB_NOT_FOUND` / `400 INVALID_JOB_ID`.
  - `cancel_job(job_id: str) -> Dict[str, Any]` (L1361)
    - OCC CAS cancel: immediate `cancelled` + inbox delete if `queued`; sets `cancel_requested=True` if `running`; idempotent if already `cancelled`; `409 JOB_ALREADY_TERMINAL` if `completed`/`failed`.
    - Returns `{ok, job, cancelled_immediately}`.
  - `delete_job(job_id: str) -> Dict[str, Any]` (L1416)
    - Deletes `inbox/<job_id>.json` and objects strictly under `image_studio/jobs/<job_id>/` (never touches `refs/` or `uploads/`).
    - Returns `{ok, job_id, deleted_count, deleted_objects}`.
  - `promote_output_to_reference_library(job_id, *, output_index=0, category, asset_subfolder=None, filename=None, conflict_policy=DEFAULT_CONFLICT_POLICY) -> Dict[str, Any]` (L1463)
    - Performs server-side GCS `rewriteTo` copy into `refs/{people,scenes,assets/<sub_folder>,styles}/<clean>.png`.
    - Returns `{ok, job_id, output_index, category, asset_subfolder, source_gcs_path, destination_gcs_path, filename, gcs_uri, conflict_mode, size_bytes, has_alpha}`.
  - `read_media_bytes(object_path: str) -> Tuple[bytes, Dict[str, Any]]` (L1634)
    - Enforces `validate_media_proxy_path` (`400 INVALID_MEDIA_PATH` on empty/traversal/bad chars, `403 FORBIDDEN_MEDIA_PATH` outside `image_studio/` and `refs/`), reads up to `25 MiB` via `gcs.get_bytes(valid_path, max_bytes=MAX_UPLOAD_FILE_BYTES)`, returns `(raw_bytes, meta)` where `meta` includes `content_type`, `generation`, `size`, `object_path`.

### 3.2 Part 1 Public Contracts in `platodoom/films_colab.py` (Reuse Directly)
- `IMAGE_STUDIO_NOTEBOOK_NAME = "Qwen_Image_2_1_Studio.ipynb"` (L4130)
- `IMAGE_STUDIO_BACKING_NOTEBOOK = "notebooks/Qwen_Image_2_1_Studio.ipynb"` (L4131)
- `IMAGE_STUDIO_GCS_LAUNCHER_PATH = "image_studio/launchers/Qwen_Image_2_1_Studio.ipynb"` (L4133)
- `resolve_staged_image_studio_notebook_path(filename=IMAGE_STUDIO_NOTEBOOK_NAME, *, env=None) -> Path` (L4341) — Validates filename (rejects `/`, `\`, `..`, control chars, non-`.ipynb` with `400 INVALID_FILENAME`) and returns `(<PLATODOOM_HOME> / "staged_notebooks" / "image_studio" / filename).resolve()`.
- `get_image_studio_colab_autorun_status() -> Dict[str, Any]` (L4544)
- `stop_image_studio_colab_autorun(*, wait_sec: float = 0.0) -> Dict[str, Any]` (L4560)

### 3.3 Existing Helpers in `platodoom/films.py` to Reuse
- **Upload streaming:** `_stream_upload_to_temp_files(rfile, content_type, content_length, *, max_body_bytes, max_file_bytes, fallback_filename)` (L3956–L4194) — Supports BOTH `multipart/form-data` and raw binary uploads in `<= 256 KiB` chunks into `0o600` temp files with strict size limits (`MAX_UPLOAD_BODY_BYTES`, `MAX_UPLOAD_FILE_BYTES`). Caller MUST unlink temp files in `finally:`.
- **MIME fallback:** `_infer_mime_from_bytes(data, fallback="image/png")` (L1873).
- **HTTP security & responses (inside `FilmsRequestHandler`):**
  - `_guard_api(require_csrf=(method not in ("GET", "HEAD")))` (L18431 & L18537) — Automatically wraps EVERY route under `if route.startswith("/api/"):`, enforcing Host, Origin, `Sec-Fetch-Site`, session cookie, and `X-Platodoom-CSRF` on `POST`/`DELETE`.
  - `_read_json_body()` (L18407), `_send_json(status, payload)` (L18361), `_send_bytes(status, body, content_type=..., extra_headers=...)` (L18344).
  - Automatic structured error translation at L20595–L20612 (`except FilmsError as exc` and duck-typed `to_payload()`/`status_code` for `GCSStorageError`).
- **Studio JS utilities (inside `_render_studio_html` L6870–L17238):**
  - `apiFetch(path, opts)` (L6988) — Automatically injects `X-Platodoom-CSRF` for non-GET/HEAD requests and throws structured `err` with `err.status`, `err.code`, `err.payload`.
  - `showAlert(msg, kind, opts)` (L6917) — Supports `opts.linkUrl`, `opts.linkLabel`, `opts.actionLabel`, `opts.onAction`, `opts.persistent`, `opts.autoHideMs`.
  - `openColabTabWithFallback(colabUrl, preopenedTab)` (L6972) — Handles synchronous tab pre-open + popup-blocker fallback toast.
  - `beginGoogleSignIn(selectAccount)` (L7999) — Initiates Drive OAuth flow (`/api/auth/start`).
  - `isGcsReady()` (L7014), `loadLibrary()` (L7180), `state.library` (`people`, `scenes`, `assets`, `styles`), `state.assetSubfolders` (`props`, `weapons`, `vehicles`), `fmtBytes(n)`, `fmtDate(iso)`.
- **FS-034 Utility-Only CSS Tokens & Classes (L4267–L5564):**
  - Variables: `--bg`, `--bg-elev`, `--bg-card`, `--bg-hover`, `--bg-inset`, `--border`, `--border-strong`, `--text`, `--text-dim`, `--text-muted`, `--crimson`, `--crimson-bright`, `--crimson-soft`, `--green`, `--green-soft`, `--amber`, `--amber-soft`, `--blue`, `--blue-soft`, `--violet`, `--violet-soft`, `--orange`, `--orange-soft`, `--xenon`, `--radius`, `--mono`, `--sans`.
  - Reusable classes: `.workspace-bar`, `.ws-tabs`, `.ws-tab`, `.panel`, `.panel-header`, `.panel-title`, `.panel-body`, `.studio-grid`, `.field`, `.btn`, `.btn-primary`, `.btn-ghost`, `.btn-danger`, `.btn-success`, `.btn-amber`, `.btn-blue`, `.btn-violet`, `.btn-colab`, `.btn-autorun`, `.btn-sm`, `.btn-xs`, `.status-pill`, `.dot`, `.dot.online`, `.dot.warn`, `.dot.tally`, `.badge`, `.meta-chip`, `.dropzone`, `.modal-backdrop`, `.modal-card`, `.modal-header`, `.modal-body`, `.modal-footer`, `.accordion-panel`, `.accordion-trigger`, `.empty-state`.

---

## 4. Required Code Edits, Additions & Callers

### 4.1 `platodoom/films.py` — Mode Registry, Deep-Link URL & CLI Integration (§3.3, §7.1)
1. **Mode Registry (L112–L177, L505–L645):**
   - Update `CANONICAL_MODE_ORDER = ("default", "swap", "image")`.
   - Add `"image"` entry to `FILMS_MODES_REGISTRY` pointing to `backing_notebook: "notebooks/Qwen_Image_2_1_Studio.ipynb"`, `notebook_name: "Qwen_Image_2_1_Studio.ipynb"`, `command: "/films image"`, `cli_command: "platodoom films image"`, 40-step Full BF16 `Qwen/Qwen-Image-2.1` sampling profile, `active_adapter_stack: []`, `sam_verification_required: False`.
   - Update `format_films_modes_text()` (L644) footer hint to mention `/films image` / `platodoom films image`.
   - Update `get_status_payload()` (L18280) to include `"image_studio_notebook": "notebooks/Qwen_Image_2_1_Studio.ipynb"` alongside the 4 MiniMax notebooks.
   - Update `format_films_status_text()` (L20906) to display workspace line when `status.get("workspace") == "image"`.
2. **Deep-Linking (`?workspace=image`) — Critical Subtlety Across 4 Places:**
   - `FilmsLocalServer.build_launch_url(workspace=..., channel_id=...)` (L18204–L18217): Currently only allows `("channels", "knightcore", "library")` and encodes `ws=`. Extend for `"image"`: when `ws == "image"`, emit `workspace=image` FIRST in query params (`http://127.0.0.1:<port>/launch?workspace=image&token=<tok>`) so `launch_url` literally contains `?workspace=image` (satisfying both substring and query-param checks in §7.1!) while keeping existing `ws=` behavior intact for `channels`/`knightcore`/`library`.
   - `GET /launch` handler (L18469–L18494): Read `ws_q = str(query.get("workspace") or query.get("ws") or "").strip().lower()`. If `ws_q == "image"`, redirect to `/?workspace=image` (setting session cookie). Keep `ws=` redirect for `("channels", "knightcore", "library")`.
   - `GET /auth/callback` handler (L18497–L18521): Accept `ret_ws == "image"` and append `("workspace", "image")` so completing `"Connect Google Drive"` from `Image Studio` lands back on the `Image Studio` tab!
   - Client JS startup (L17187–L17210) & `beginGoogleSignIn()` (L7999–L8015):
     - Read `const wsParam = (qs.get("workspace") || qs.get("ws") || "").trim().toLowerCase();` — if `wsParam === "image"`, call `setStudioWorkspace("image")` and return early!
     - Fix `beginGoogleSignIn()` (currently checks unset `state.workspace` and always sends `return_ws: "channels"`) to send `kcState.activeWorkspace === "image" ? "image" : (kcState.activeWorkspace === "knightcore" ? "channels" : "library")`.
3. **CLI Dispatch (`run_films_cli`, L20925–L21225):**
   - Recognize `"image"` token (`elif low == "image": action = "image"`).
   - When `action == "image"`, set `target_workspace = "image"` and pass to `ensure_films_server(..., workspace=target_workspace, channel_id=target_channel)`.
   - Existing `open`, `swap`, `modes`, `status`, `stop`, `init-gcs`, `migrate-gcs`, `wipe-videos` remain 100% unchanged; scripted `platodoom films image --no-open --json` already hits the fast return path at L21238 (`<= 500 ms`).

### 4.2 `platodoom/session.py` — REPL `/films image` Integration (§3.3)
- In `if cmd == "/films":` (L7643–L7798):
  - Parse `elif low_t == "image": films_action = "image"` inside the token loop (L7666).
  - Map `elif films_action == "image": target_workspace = "image"` alongside the `if films_action == "swap":` block (L7740–L7774).
  - Include `"workspace": target_workspace` in the return payload (L7791) alongside `"action": films_action`, `"channel_id": target_channel`, `"films": st`.
  - Update `/help` text (L7883) from `/films [open|swap|status|stop|modes]` to `/films [open|swap|image|status|stop|modes]`.

### 4.3 `platodoom/films.py` — `FilmsLocalServer` Wiring & All 12 `/api/image-studio/*` Routes (§4.2)
1. **`FilmsLocalServer` store/testability wiring (L17572–L17680):**
   - Accept optional `image_studio_worker_fn: Optional[Callable[..., Any]] = None` and `image_studio_now_fn: Optional[Callable[[], float]] = None` kwargs on `FilmsLocalServer.__init__` (mirroring `colab_worker_fn`, `batch_worker_fn`, `drive_sync_fn`).
   - Add lazy `_image_studio_store: Any = None` and `_get_image_studio_store() -> ImageStudioGCSStore` (lazy-importing `platodoom.image_studio.ImageStudioGCSStore`, passing `self._get_gcs_store()`, `config=self._config_override`, `env=self.env`, `now_fn=self._image_studio_now_fn`).
   - Clear `self._image_studio_store = None` inside `_reset_gcs_clients()` (L17673) so GCS bucket reconfiguration takes effect immediately.
   - Add a helper `_enrich_image_studio_job(job_doc: Mapping[str, Any]) -> Dict[str, Any]` that clones the job dict and injects proxied loopback URLs on every `references[i]` (`preview_url: /api/image-studio/media?path=<encoded>`) and every `outputs[i]` (`preview_url: /api/image-studio/media?path=<encoded>`, `download_url: /api/image-studio/media?path=<encoded>&download=1`).
   - **Important lifecycle note (`FilmsLocalServer.stop()`, L17629):** Do **NOT** force-shutdown the remote GCS Colab session on local server stop (preserves §3.1 #3 / §6 #15 automatic warm re-discovery across local Studio restarts). Only local `stop_episode_colab_autorun` is currently stopped; verify whether stopping local `films_image_studio` Auto-Run thread on server stop should happen or be left to explicit shutdown — note `worker_thread` is a daemon thread so server teardown stays `<= 1.0 s` either way.
2. **All 12 Authenticated `/api/image-studio/*` Routes (inside `if route.startswith("/api/"):` in `_dispatch`, L18536–L20594):**
   Every route automatically inherits `_guard_api(require_csrf=(method not in ("GET", "HEAD")))`:
   - **`GET /api/image-studio/status`** — Calls `owner._get_image_studio_store().get_session_status(reconcile_stale_jobs=True)` and returns `200`.
   - **`POST /api/image-studio/session/boot`** — Reads JSON body `{mode?, idle_timeout_min?, session_soft_limit_sec?, headless?}` and calls `store.boot_session(..., worker_fn=owner._image_studio_worker_fn, drive_sync_fn=owner._drive_sync_fn)`. Returns `200` (or structured `401 DRIVE_AUTH_REQUIRED` with `details.download_url`, or `400` validation error via `FilmsError`).
   - **`POST /api/image-studio/session/shutdown`** — Reads optional JSON body `{session_id?, stop_autorun?, stop_autorun_only?}`. If `stop_autorun_only` is True, calls `stop_image_studio_colab_autorun(wait_sec=1.0)` directly without writing `control.json`; otherwise calls `store.request_shutdown(session_id=..., stop_autorun=bool(body.get("stop_autorun", False)))` (and if `stop_autorun` is omitted while `autorun.active` is True, note §4.2 says "Writes `image_studio/session/control.json` (`action: 'shutdown'`) for the active `session_id` (and signals local Auto-Run stop if active)" — wait: leaving `stop_autorun` controllable via boolean with clean default ensures both clean `runtime.unassign()` receipt capture and immediate browser stop work cleanly!).
   - **`POST /api/image-studio/uploads`** — Streams multipart OR raw binary body via `_stream_upload_to_temp_files(..., max_body_bytes=MAX_UPLOAD_BODY_BYTES, max_file_bytes=MAX_UPLOAD_FILE_BYTES, fallback_filename=...)` (extracting filename from multipart part or `X-Platodoom-Filename` / `?filename=`), reads temp file bytes (unlinking in `finally:`), delegates to `store.upload_reference_image(raw_bytes, filename)`, attaches `preview_url: f"/api/image-studio/media?path={urllib.parse.quote(res['gcs_object_path'], safe='')}"`, returns `200`.
   - **`GET /api/image-studio/jobs`** — Parses optional `?limit=` int (default `50`), calls `store.list_jobs(limit=limit)`, enriches every job via `_enrich_image_studio_job`, returns `200`.
   - **`POST /api/image-studio/jobs`** — Reads JSON body, calls `store.create_job(body)`, enriches `res["job"]`, returns `200` (or `201` — note all other POST creation routes in `films.py` return `200` with `{"ok": True, ...}`, check client `resp.ok` which accepts both `200` and `201`).
   - **`GET /api/image-studio/jobs/<job_id>`** — Matches `r"/api/image-studio/jobs/([^/]+)"`, calls `store.get_job(jid)`, enriches `res["job"]`, returns `200`.
   - **`POST /api/image-studio/jobs/<job_id>/cancel`** — Matches `r"/api/image-studio/jobs/([^/]+)/cancel"`, calls `store.cancel_job(jid)`, enriches `res["job"]`, returns `200`.
   - **`DELETE /api/image-studio/jobs/<job_id>`** — Matches `r"/api/image-studio/jobs/([^/]+)"`, calls `store.delete_job(jid)`, returns `200`.
   - **`POST /api/image-studio/jobs/<job_id>/promote`** — Matches `r"/api/image-studio/jobs/([^/]+)/promote"`, reads JSON body `{output_index?, category, asset_subfolder?, filename?, conflict_policy?}`, calls `store.promote_output_to_reference_library(...)` (defaulting `conflict_policy` to `owner._get_default_conflict_policy()`), invalidates `owner.thumbnail_cache` for both `destination_gcs_path` and `encode_object_id(destination_gcs_path)`, attaches `thumbnail_url` / `preview_url`, returns `200`.
   - **`GET / HEAD /api/image-studio/media?path=<gcs_object_path>`** — Reads `query.get("path", "")`, calls `store.read_media_bytes(raw_path)` (enforcing `400 INVALID_MEDIA_PATH` / `403 FORBIDDEN_MEDIA_PATH`), determines `Content-Type` from `meta.get("content_type")` or `_infer_mime_from_bytes(raw_bytes, "image/png")`, sets `Cache-Control: private, max-age=300` (or `private, max-age=60` for `refs/`), and when `query.get("download") in ("1", "true", "yes")` sets `Content-Disposition: attachment; filename="<safe_name>"`.
   - **`GET /api/image-studio/notebook/<filename>`** — Matches `r"/api/image-studio/notebook/([^/]+)"`, validates via `resolve_staged_image_studio_notebook_path(fname, env=owner.env)`, reads local `0o600` file (with fallback to GCS `image_studio/launchers/<fname>` if absent locally, else `404 NOTEBOOK_NOT_FOUND`), sends bytes with `Content-Type: application/x-ipynb+json`, `Cache-Control: no-store`, `Content-Disposition: attachment; filename="<safe_name>"`.

### 4.4 `platodoom/films.py` — 3rd Top-Level `Image Studio` Workspace Tab UI (`_render_studio_html`, L4256–L17238)
1. **Top-Level `.workspace-bar` (L5611–L5619):**
   - Add 3rd tab button right beside `wsTabRefs` and `wsTabKnightcore`:
     ```html
     <button id="wsTabImageStudio" type="button" class="ws-tab" role="tab" aria-selected="false" data-ws="image">Image Studio</button>
     ```
2. **New Top-Level View Container `<section id="imageStudioView" ...>` (insert between `</section>` of `knightcoreChannelView` at L6737 and `</main>` at L6738, hidden by default `style="display:none;flex-direction:column;gap:16px;"`):**
   - **Top Session Control Bar:**
     - Live Session Status Pill (`Offline` / `Offline (Session Lost)` / `Booting` / `Downloading Model (33.2 GB)` / `Loading Pipeline` / `Ready · <GPU> (<VRAM> GB)` / `Generating (Step k/40)` / `Shutting Down`).
     - Idle timeout selector (`5..180` min, default `30m`), **`Boot & Open in Colab ↗`** (`btn-colab`), **`Boot & Auto-Run ▶`** (`btn-autorun`), 1-click `.ipynb` download link once staged, **`Shut Down GPU`** (`btn-danger`, visible when live), **`Open Colab Tab ↗`** (when opened via Drive), **`Stop Auto-Run Browser`** (when `autorun.active`).
     - Compact governance pill: `Qwen/Qwen-Image-2.1 · Full BF16 · 40 Steps · Non-Commercial Research License`.
   - **Reference & Edit Image Tray (`0..10` Ordered Slots):**
     - Displays numbered slots `<image1>`..`<image10>` with thumbnail (checkered backdrop for RGBA), pixel dimensions (`W×H`), `RGBA` badge when `has_alpha`, filename, Move Left / Move Right reorder buttons, Remove button, and clickable `<imageN>` tag chip that inserts `<imageN>` at the prompt textarea cursor whenever `N >= 2`.
     - **Pick from Reference Library** inline picker with category filter tabs (`People`, `Scenes`, `Assets`, `Styles`) reading directly from `state.library` (`GET /api/files` — zero duplicate upload!).
     - **Direct Upload / Drag-and-Drop** dropzone + file input posting to `POST /api/image-studio/uploads` (preserving RGBA alpha, displaying preview immediately).
     - Dynamic 1-line mode hint adapting to `N = 0` (T2I), `N = 1` (Single-Image Edit, no `<image1>` tag needed), `N >= 2` (Multi-Reference `N/10`, use `<image1>`, `<image2>`, ...).
   - **Prompt & Generation Controls Panel:**
     - Prompt textarea (required).
     - Resolution Tier toggle: **`2K Native`** (default) vs **`1K Fast`**.
     - Aspect Ratio selector: `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16` displaying exact pixel dimensions (from `OFFICIAL_2K_ASPECT_RATIOS` / `OFFICIAL_1K_ASPECT_RATIOS`), PLUS dynamic **`Match <imageK>`** options whenever `N >= 1` (auto-selected to `Match <image1>` when entering edit mode or clicking `Edit This Image`, with live JS dimension preview matching `compute_match_image_dimensions` formula!).
     - **`Transparent Background (RGBA)`** checkbox (default OFF, clearly indicating Qwen official RGBA format + transparent PNG).
     - Variations count (`1..4`, default `1`) and Seed input (`Random` default or explicit integer).
     - Collapsible **Advanced** drawer: `Steps` (`10..60`, default `40`), `true_cfg_scale` (`1.0` default = OFF; `> 1.0` enables `Negative Prompt` textarea with `2× render time` note), `Condition Image Resolution` (`1024` default; `1536`/`2048` enabled ONLY when `1 <= N <= 3`, auto-capped/disabled at `1024` when `N >= 4`).
     - Primary Submit button (`Generate Image` when `N === 0` / `Run Edit` when `N >= 1`) + Active Job Progress Banner (`Queued` / `Running · Image i/m · Step k/total · Xs elapsed` + **`Cancel Job`** button).
   - **Output Gallery & Iterative Editing / Library Promotion:**
     - Reverse-chronological list of recent jobs from `GET /api/image-studio/jobs`, showing output PNG thumbnails over a subtle **checkered transparency backdrop**, prompt, exact `W×H`, seed, steps, elapsed duration, and status badge (`queued`, `running`, `completed`, `cancelled`, `failed`).
     - Clicking any output opens a crisp full-size **in-app Lightbox Modal** (checkered backdrop for RGBA, Escape/backdrop click to close).
     - Per-output one-click actions:
       - **`Edit This Image`** — Loads output into Slot 1 (`<image1>`), clears prior slots, selects `Match <image1>`, focuses prompt box.
       - **`Add as Reference`** — Appends output to next available slot (`<= 10`) without clearing existing slots.
       - **`Save to Reference Library`** — Opens compact inline popover/modal to pick category (`people`, `scenes`, `assets` + `props`/`weapons`/`vehicles`, `styles`), optional filename, and conflict policy, calls `POST /api/image-studio/jobs/<job_id>/promote`, and immediately triggers `loadLibrary()` so `Reference Library` and `Channels Studio` reflect the new asset immediately!
       - **`Download PNG`** — Direct download link via `output.download_url` (`/api/image-studio/media?path=...&download=1`).
       - **`Delete Job`** — Calls `DELETE /api/image-studio/jobs/<job_id>` and refreshes gallery.
3. **Workspace Switching & Polling Lifecycle (`setStudioWorkspace(mode)` at L9498–L9515):**
   - Support 3 workspaces: `"refs"`, `"knightcore"` (alias `"channels"`), and `"image"`.
   - Toggle visibility of `referenceLibraryView`, `knightcoreChannelView`, and `imageStudioView` plus `.active` / `aria-selected` on `wsTabRefs`, `wsTabKnightcore`, and `wsTabImageStudio`.
   - Also fix L9512 (`state.status.connected` → `isGcsReady()`) so switching back to `Reference Library` always refreshes newly promoted images!
   - **Strict Polling Isolation (§5.2):**
     - Start Image Studio polling ONLY when `activeWorkspace === "image"`: poll `/api/image-studio/status` every `3000 ms` AND poll active `queued`/`running` job (`/api/image-studio/jobs/<id>`) every `2000 ms` (refreshing full job list when a job completes/cancels/fails).
     - Immediately `clearTimeout` / pause ALL Image Studio polling timers when switching away to `"refs"` or `"knightcore"`!
4. **FS-034 Regression Guardrails (MUST NOT BREAK `tests/test_fs034_studio_declutter_and_previews.py`!):**
   - Keep **exactly 1 `<script>` block** in `_render_studio_html`, valid under `node --check`.
   - NEVER include any literal banned string from `test_fs034_studio_declutter_and_previews.py` L368–L468 in the new Image Studio HTML or JS — in particular avoid `"PNG · JPEG · WebP"` (use e.g. `"PNG, JPEG, or WebP"`), `"Target GCS Path:"`, `"Studio Modes:"`, `"<footer"`, `"< 10 ms"`, etc.
   - Keep all 32 existing FS-034 required markers and existing `Reference Library` & `Channels Studio` controls 100% untouched.

### 4.5 Upstream Callers & Downstream Consumers
- **Upstream callers:**
  - `platodoom/cli.py` (`platodoom films image|modes|status|stop|open|swap`) → `platodoom.films.run_films_cli` (no edit needed).
  - `platodoom/session.py` (`/films image|modes|status|stop|open|swap`) → `platodoom.films.ensure_films_server`, `list_films_modes`, `format_films_modes_text` (edit required for `image`).
- **Downstream consumers:**
  - `platodoom/image_studio.py` (`ImageStudioGCSStore`) — consumed by `FilmsLocalServer` `/api/image-studio/*` routes.
  - `platodoom/films_colab.py` (`resolve_staged_image_studio_notebook_path`, `stop_image_studio_colab_autorun`, `launch_image_studio_on_colab`) — consumed by `ImageStudioGCSStore` and `/api/image-studio/notebook/<filename>`.
  - `platodoom/channels.py` (`ChannelGCSStore.list_reference_files`) — consumed unchanged by `GET /api/files` (Image Studio Reference Library picker reads `state.library`) and automatically picks up PNGs promoted to `refs/{people,scenes,assets,styles}/`.
  - `notebooks/Qwen_Image_2_1_Studio.ipynb` — consumes GCS `image_studio/inbox/<job_id>.json`, `image_studio/jobs/<job_id>/job.json`, and `image_studio/session/control.json`, and produces `image_studio/session/active.json` and `image_studio/jobs/<job_id>/outputs/out_<NN>.png`.

