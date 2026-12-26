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
