# Implementation Blueprint (Auto-Bridged Stage 2 for FS-037 Part 1 Run `20261226T051655-201-oqfy`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_037.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T051655-201-oqfy/refined-specification.md`, `wayfinder/20261226T051655-201-oqfy/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T051655-201-oqfy/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-037 Part 1 of 2 (`Qwen/Qwen-Image-2.1` Image Studio Core Backend, GCS Store, Tracked Colab Worker Notebook & Isolated Auto-Run)

**Run ID:** `20261226T051655-201-oqfy`  
**Branch:** `agent/architecture-planner-20261226T051655-201-oqfy`  
**Owner:** `architecture-planner` (Sole Active Stage 2 Planner; handoff to sole Stage 3 implementer `architecture-implementer`)  
**Target Spec:** `functional_specification_037.md` — **Part 1 of 2 Scope** (§2, §3.1, §4.1, §4.3, §5, engine/notebook/GCS rows of §6, §7.1, §7.2, and local-verifiable §7.4)  
**Domain Vocabulary (`LANGUAGE.md`):** `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`.

---

## 0. Governance, Scope Boundaries & First-Principles Invariants

### 0.1 Non-Negotiable Full Standard Model & Zero-Fabrication Mandate
1. **Model & Pipeline:** Exclusively loads and executes the full, unquantized `bfloat16` **`Qwen/Qwen-Image-2.1`** standard checkpoint (`33.2 GB`) via official Hugging Face `diffusers` **`QwenImage21Pipeline`** (`dtype=torch.bfloat16`, default `num_inference_steps=40`, `true_cfg_scale=1.0`, `use_kv_cache=True`).
2. **Strictly Forbidden:** `Qwen/Qwen-Image-2.1-Turbo`, GGUF/INT8/FP8/NF4 community quants, `Comfy-Org/Qwen-Image-2.1`, ComfyUI graphs, `ngrok`/`cloudflared` tunnels, silent LLM prompt rewriting, or fabricated pipeline kwargs (`QwenImage21Pipeline` has **NO** `mask_image` kwarg and **NO** `guidance_scale` kwarg — it accepts `true_cfg_scale` and passes any mask/annotated image inside `image=[...]`).
3. **Zero Silent Fallbacks (`RULE[user_global]`):** Missing GCS bucket, missing Drive write scope on `open_tab` (never `#create=true`), missing Selenium/browser/Colab profile on `autorun`, insufficient GPU VRAM (`< 21.0 GiB`), insufficient host RAM for CPU offload (`< 48.0 GiB` when VRAM `< 70.0 GiB`), insufficient NVMe disk (`< 45.0 GiB`), `> 10` references, non-multiple-of-32 raw dimensions, area `> 4,300,800`, `condition_resolution > 1024` with `>= 4` refs, half-configured CFG, path traversal, or secret leakage MUST fail fast with explicit structured error codes.

### 0.2 Strict Part 1 File Ownership vs. Out-of-Scope Boundaries
| Category | Exact Files | Rule |
|---|---|---|
| **NEW Files (Part 1)** | `platodoom/image_studio.py`<br>`notebooks/Qwen_Image_2_1_Studio.ipynb`<br>`tests/test_fs037_part1_image_studio_engine.py` | Created from scratch in Part 1. |
| **MODIFIED Files (Part 1)** | `platodoom/gcs_storage.py`<br>`platodoom/films_colab.py`<br>`platodoom/bundle.py`<br>`bin/platodoom.mjs`<br>`package.json`<br>5 manifest-length tests (`tests/test_fs015_local_control_plane.py`, `tests/test_fs026_part1_afk_foundation.py`, `tests/test_fs026_part2_afk_factory_e2e.py`, `tests/test_fs032_part1_manual_colab_launch.py`, `tests/test_fs032_part2_engine_native_sizing.py`) | Minimal, surgical, zero-regression edits only. |
| **READ-ONLY / DEFERRED to Part 2 (`DO NOT TOUCH`)** | `platodoom/films.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py` | Part 1 imports read-only symbols from `platodoom/films.py` and `platodoom/channels.py`; Part 2 wires `/api/image-studio/*`, 3rd UI tab, and `FILMS_MODES_REGISTRY["image"]`. |
| **PERMANENTLY UNTOUCHED (`DO NOT TOUCH`)** | `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/web_api.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/` | Strict subsystem isolation; zero MiniMax-H3 or web regressions. |

### 0.3 First-Principles Physical & Operational Budget Verification
| Dimension | Verified Physical Model | Architectural Guarantee |
|---|---|---|
| **Cold Import Latency** | Empirical measurement: `platodoom.gcs_storage` = `197 ms`, `platodoom.films` = `235 ms`, `platodoom.films_colab` = `146 ms`. | `platodoom/image_studio.py` uses pure Python stdlib + lazy `films_colab` import inside session-launch methods (zero eager `PIL`, `torch`, `numpy`, `selenium`, `google.*`). |
| **In-Memory Read Cap** | `FilmsGCSStore.get_bytes()` defaults `max_bytes = 16 MiB`, whereas FS-037 uploads/outputs allow up to **`25 MiB`** (`MAX_UPLOAD_FILE_BYTES`). | Every `image_studio.py` call to `gcs.get_bytes()` explicitly passes `max_bytes=MAX_UPLOAD_FILE_BYTES` (`25 * 1024 * 1024`). |
| **Weights & NVMe Budget** | `text_encoder` (`17.5 GB`) + `transformer` (`14.3 GB`) + `vae` (`1.4 GB`) = **`33.2 GB`** BF16 on NVMe. | Cell 1 enforces `>= 45.0 GiB` free NVMe BEFORE downloading; Cell 3 caches under `/content/hf_cache/Qwen--Qwen-Image-2.1` and skips re-download on warm VM re-run. |
| **VRAM & Host RAM Budget** | **A100 80GB (`>= 70 GiB`):** `33.2 GB` resident + `5–14 GB` KV/act = `38–47 GiB` peak.<br>**A100 40GB / L4 24GB (`21.0–69.9 GiB`):** `enable_model_cpu_offload()` + `vae.enable_tiling()` caps peak VRAM at `19–25 GiB` and peak host RAM at `36–42 GiB`. | Cell 1 fails fast on `< 21.0 GiB` VRAM (`INSUFFICIENT_GPU_VRAM`) or `< 48.0 GiB` host RAM when VRAM `< 70.0 GiB` (`INSUFFICIENT_HOST_RAM`), writing `active.json` `state="error"` before raising. Variations `2..4` run sequentially (`batch_size=1`) for flat `1.0×` VRAM. |
| **GCS Polling & RTT Cost** | Idle worker: `1.5s` inbox+control poll + `5s` heartbeat (`~3,120` ops/hr = `< $0.005/hr`). Active step progress + cancel check combined into a **single** `cas_update_json` every 4 steps or `>= 2.0s`. | `inbox/` stays `O(waiting + running)` (never scanning historical completed jobs). `list_jobs(limit=50)` uses `delimiter="/"` (1 list RTT + bounded parallel `get_json` on top `limit` newest job IDs). |
| **Linearizable Crash/Cancel Safety** | Distributed local studio + remote Colab worker without tunnels. | Worker deletes `inbox/<job_id>.json` **ONLY AFTER** committing terminal `job.json` (`completed`/`cancelled`/`failed`). Both `cancel_job` and worker claim/progress use OCC CAS (`ifGenerationMatch`). `active.json` heartbeats assert `(session_id, worker_token)` ownership on every CAS write. |

---

## 1. System Architecture, End-to-End Dataflow & Project Logic

### 1.1 Subsystem Context & Acyclic Module Dependency Architecture
Part 1 integrates cleanly into existing `platodoom/` layers with a **strictly acyclic import graph** so Part 2 can lazily import `platodoom.image_studio` inside `platodoom/films.py` HTTP/CLI handlers with zero circular imports:

```text
Tier 0 (Storage):     platodoom/gcs_storage.py  [EDIT: add "image_studio/" prefix + wipe protection/audit]
                             ▲
Tier 1 (Read-Only):   platodoom/films.py        [READ-ONLY in Part 1: FilmsError, FilmsValidationError,
                      platodoom/channels.py      inspect_image_payload, sanitize_reference_filename,
                             ▲                   VALID_REF_CATEGORIES, MAX_UPLOAD_FILE_BYTES, VALID_ASSET_SUBFOLDERS]
                             │
Tier 2 (Colab):       platodoom/films_colab.py  [EDIT: add strictly isolated Image Studio staging, Drive sync,
                             ▲                   and receipt-first Selenium Auto-Run (`films_image_studio`)]
                             │  (lazy import inside session methods)
Tier 3 (Domain+GCS):  platodoom/image_studio.py [NEW: pure-stdlib Qwen/Qwen-Image-2.1 contracts + ImageStudioGCSStore]
                             ▲
Tier 4 (Packaging):   platodoom/bundle.py + bin/platodoom.mjs + package.json  [EDIT: 177 -> 179 manifest sync]
                             │
Remote Worker:        notebooks/Qwen_Image_2_1_Studio.ipynb                   [NEW: 4-cell live no-tunnel GCS worker]
```

### 1.2 `{GCS Single Source of Truth}` Namespace Layout (`gs://<bucket>/image_studio/`)
Strictly isolated from `refs/`, `channels/`, `feeds/catalog.json`, `queue/{episodes,swap}/`, `submissions/`, and `platodoomsocial/`. Guaranteed untouched by `wipe_all_generated_videos()`.

| GCS Object Path | Writer(s) | Concurrency / Ordering Contract | Purpose |
|---|---|---|---|
| `image_studio/session/active.json` | Colab Worker (Cells 1, 3, 4 + 5s HB) | OCC CAS (`ifGenerationMatch`). Claim overwrites stale/prior record with fresh `(session_id, worker_token)`. All subsequent updates fence on matching `(session_id, worker_token)` — aborting as `superseded` on mismatch. `Cache-Control: no-cache, max-age=0`. | Authoritative live worker telemetry, hardware mode, heartbeat timestamp (`45s` staleness cutoff), and `unassign_invoked` / `stop_reason`. |
| `image_studio/session/control.json` | Local `ImageStudioGCSStore.request_shutdown()` | Atomic `put_json` (`Cache-Control: no-cache, max-age=0`) with `{session_id, action: "shutdown", requested_at}`. | Remote GPU shutdown command polled every `1.5s` (idle) and inside `callback_on_step_end` (running). Ignored by newer sessions when `session_id` mismatches or `requested_at < session_started_at`. |
| `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb` | Local `stage_image_studio_colab_notebook()` | `put_bytes(..., conflict_policy="replace")`. Zero secrets verified before write. | Latest GCS backup copy of stamped launcher notebook. |
| `image_studio/uploads/<upload_id>/<sanitized_filename>` | Local `ImageStudioGCSStore.upload_reference_image()` | Raw verified PNG/JPEG/WebP bytes (`<= 25 MiB`), RGBA intact, custom metadata `{platodoom_width, platodoom_height, platodoom_has_alpha, platodoom_format}`. | Staged direct reference/edit uploads. |
| `image_studio/jobs/<job_id>/job.json` | Local (`create_job`, `cancel_job`, `reconcile`) + Colab Worker (Cell 4) | **Written BEFORE `inbox/<job_id>.json`**. All state transitions (`queued -> running -> completed/cancelled/failed`) use OCC CAS (`ifGenerationMatch`). | Immutable validated request + mutable status, `cancel_requested`, live `progress`, `outputs`, `timings`, and `error`. |
| `image_studio/jobs/<job_id>/outputs/out_<NN>.png` | Colab Worker (Cell 4) | **Written BEFORE committing `status="completed"` in `job.json`**. Lossless PNG preserving RGBA, with custom metadata `{platodoom_width, platodoom_height, platodoom_has_alpha, platodoom_seed_used}`. | Generated/edited full-resolution lossless PNG outputs (`out_01.png` .. `out_04.png`). |
| `image_studio/inbox/<job_id>.json` | Created by local `create_job()`; deleted by Colab Worker after terminal commit (or by `cancel_job` if `queued` / `delete_job` / stale recovery) | **Created SECOND (after `job.json`)**, **deleted LAST (after terminal `job.json`)**. Keeps inbox scan `O(waiting + running)` and enables `O(waiting + running)` dead-job discovery on worker crash. | Lightweight FIFO dispatch pointer `{job_id, job_object_path, created_at}` sorted lexicographically by UTC-prefixed `job_id`. |
| `refs/{people,scenes,assets/<sub_folder>,styles}/<file>.png` | Local `promote_output_to_reference_library()` | Server-side GCS `rewriteTo` via `gcs.copy_or_move_object(..., delete_source=False, conflict_policy=...)`. | Bridge into shared Reference Library (zero download/re-upload, preserves RGBA, immediately visible to MiniMax-H3). |

### 1.3 End-to-End State Transitions & Dataflow Logic

#### A. Boot & Session Fencing Flow (`boot_session` → Cells 1–3 → `ready`)
1. **Local Stage & Launch:** `ImageStudioGCSStore.boot_session(mode, idle_timeout_min, session_soft_limit_sec, headless)` generates `session_id = img_sess_<YYYYMMDD_HHMMSS>_<hex6>` and calls `films_colab.launch_image_studio_on_colab(...)`.
   - `open_tab`: stamps 5 `@param`s in memory (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`), runs `_assert_notebook_has_no_hardcoded_secrets`, writes `0o600` local `.ipynb` + GCS backup (`image_studio/launchers/Qwen_Image_2_1_Studio.ipynb`), syncs lightweight shell to Google Drive `PLATODOOM_COLAB_LAUNCHERS/` via `sync_notebook_shell_to_drive`, returns `https://colab.research.google.com/drive/<file_id>` + `download_url = "/api/image-studio/notebook/Qwen_Image_2_1_Studio.ipynb"`. Fails fast with `DRIVE_AUTH_REQUIRED` (HTTP `401`, carrying `download_url`) if Drive write scope is absent — NEVER returns `#create=true`.
   - `autorun`: zero Drive API calls; pre-flights Selenium, Chromium/Brave binary, and `~/.mcp-colab/chrome_profiles/colab_auth_mock` synchronously (HTTP `503` if missing); spawns daemon thread with isolated `_IMAGE_STUDIO_AUTORUN_STATE` and dedicated browser profile `films_image_studio`; uploads stamped local `.ipynb`, triggers `Run All`, auto-confirms trust dialogs, pings keepalive every `20s`, and parses `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` BEFORE checking `dialogErrors`.
2. **Remote Hardware Gate & Claim (Cell 1):** Initializes thread-safe `HeadlessGCSColabClient`, evaluates hardware gates (`gpu_vram_gb >= 21.0`, `host_ram_gb >= 48.0` if `gpu_vram_gb < 70.0`, `nvme_free_gb >= 45.0`).
   - On failure: writes `active.json` `state="error"` + diagnostic `error` message, then raises `RuntimeError` BEFORE Cell 2/3.
   - On pass: claims `active.json` via CAS (`state="booting"`, `session_id`, `worker_token`, `execution_mode`), and starts `SessionHeartbeatThread` (`5s` interval) so long installs/downloads NEVER trip the `45s` staleness cutoff.
3. **Dependencies & Full BF16 Warm Load (Cells 2–3):**
   - Cell 2 verifies `torch>=2.4.0`, `transformers>=5.17`, `diffusers>=0.43.0` (`from diffusers import QwenImage21Pipeline` check with `git+https://github.com/huggingface/diffusers` fallback only if absent), `accelerate`, `pillow`, `huggingface_hub[hf_transfer]`.
   - Cell 3 updates heartbeat state to `downloading_model`, resolves `HF_TOKEN` from runtime/Colab Secrets/env (never hardcoded), downloads full unquantized BF16 `Qwen/Qwen-Image-2.1` (`33.2 GB`) into `/content/hf_cache/Qwen--Qwen-Image-2.1` (skipping network transfer if already cached on the same VM), updates state to `loading_pipeline`, loads `QwenImage21Pipeline.from_pretrained(..., dtype=torch.bfloat16, local_files_only=True)`, applies `.to("cuda")` (`a100_80gb_resident`) OR `pipe.enable_model_cpu_offload()` + `pipe.vae.enable_tiling()` (`cpu_offload_vae_tiling`), and transitions to **`ready`**.

#### B. Job Enqueue, FIFO Execution, Live Progress, Cancel & Error Isolation Flow
1. **Local Enqueue (`create_job`):** Validates every §2 contract fail-fast, verifies all `0..10` reference GCS objects exist under `image_studio/` or `refs/` and resolves exact `(width, height, has_alpha)` (inspecting headers if not cached in GCS custom metadata), computes explicit multiple-of-32 `(width, height)` (never allowing `QwenImage21Pipeline` to silently infer from `image[-1]`), constructs `effective_prompt` (applying official RGBA wrapper iff `transparent_background=True`), writes **`image_studio/jobs/<job_id>/job.json` FIRST**, and **`image_studio/inbox/<job_id>.json` SECOND**. Works seamlessly even when Colab is `offline`/`downloading_model` (queue-before-boot).
2. **Remote FIFO Pickup & Execution (Cell 4):** Polls `control.json` and `image_studio/inbox/` every `1.5s`.
   - Lists inbox items, sorts lexicographically by `job_id` (oldest first), inspects `job.json`:
     - If `status in ("completed", "cancelled", "failed")`: deletes orphaned inbox pointer and continues.
     - If `status == "running"` AND `claimed_by_session_id != current_session_id`: reconciles dead job to `status="failed"` (`code="WORKER_LOST"`) via CAS, deletes stale inbox pointer, and continues.
     - If `status == "queued"`: atomically claims via CAS (`status="running"`, `claimed_by_session_id=session_id`, `started_at=now_iso`, initial `progress`). If CAS sees it was cancelled in the race window, deletes inbox pointer and continues.
   - Downloads `0..10` references to NVMe cache (`/content/image_studio_cache/`), loading with strict RGBA preservation (`"RGBA"` for any alpha/transparent mode; `"RGB"` otherwise).
   - Executes `for img_idx in range(num_images_per_prompt)` sequentially (`num_images_per_prompt=1` per call, `seed_used = (seed + img_idx) % (2**31)`, `torch.Generator(device="cpu").manual_seed(seed_used)`), passing ONLY verified `QwenImage21Pipeline.__call__` kwargs (`prompt`, `image` when `N>=1`, `width`, `height`, `num_inference_steps`, `num_images_per_prompt=1`, `output_resolution=condition_resolution`, `use_kv_cache=True`, `true_cfg_scale`, `negative_prompt` only when `true_cfg_scale > 1.0`, `generator`, `callback_on_step_end`).
   - **Throttled Step Callback & Cancellation (`callback_on_step_end`):** On step 1, final step, every 4th step, or `>= 2.0s` since last sync: checks `heartbeat.superseded_event` and `control.json`, and performs **one** CAS update on `job.json` that both reads `cancel_requested` AND writes `progress` (`step_current`, `step_total`, `image_index`, `image_total`, `elapsed_sec`, `message`). If `cancel_requested`, `superseded`, or `shutdown` is set, sets `pipe._interrupt = True` immediately; after `pipe(...)` returns early, skips output upload, commits `status="cancelled"`, deletes `inbox/<job_id>.json`, clears CUDA cache, and returns to `ready` (or exits cleanly if shutdown/superseded).
   - **Atomic Output Commit:** Saves each output PNG losslessly (`out_img.save(path, format="PNG")`, never flattening alpha), uploads `image_studio/jobs/<job_id>/outputs/out_<NN>.png` FIRST, commits `job.json` (`status="completed"`, `outputs`, `timings`, `finished_at`) SECOND, deletes `image_studio/inbox/<job_id>.json` THIRD, clears VRAM (`gc.collect()`, `torch.cuda.empty_cache()`), increments `jobs_completed`, resets idle timer, and sets `active.json` back to `ready`.
   - **Job-Scoped Error Isolation:** Catches per-job OOM/runtime exceptions, writes `status="failed"` + `{code, message}` to `job.json`, deletes `inbox/<job_id>.json`, clears VRAM, and stays `ready` (only terminating the session if CUDA reports unrecoverable device-side assert / illegal memory access).

#### C. Staleness Detection (`45s`), Dead-Job Recovery (`WORKER_LOST`), Shutdown & `runtime.unassign()`
1. **Local Staleness & Recovery (`get_session_status`):** Reads `image_studio/session/active.json`. If `state` is a live state (`booting`, `downloading_model`, `loading_pipeline`, `ready`, `generating`, `shutting_down`) and `now - updated_at > 45.0s`:
   - Marks response `is_stale=True`, `is_live=False`, `effective_state="stale"` (display state `"offline"` / `"stale"` so UI unlocks Boot buttons immediately).
   - Inspects `active_job_id` + all `image_studio/inbox/*.json` pointers (`O(waiting + running)`) and reconciles any job with `status == "running"` and `claimed_by_session_id == stale_session_id` via CAS to `status="failed"`, `error={"code": "WORKER_LOST", "message": ...}`, `finished_at=now_iso`, deleting its inbox pointer.
2. **Clean Worker Exit (`user_shutdown` / `idle_timeout` / `soft_limit` / `superseded`):**
   - Stops `SessionHeartbeatThread`.
   - If `stop_reason != "superseded"`: updates `active.json` via fenced CAS to `state="offline"`, `active_job_id=None`, `idle_remaining_sec=0`, `unassign_invoked=True`, `stop_reason`, `updated_at=now_iso`.
   - Prints `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<compact_json>` (`flush=True` + `sys.stdout.flush()` + `time.sleep(0.5)`).
   - Calls `google.colab.runtime.unassign()`.

---

## 2. Discrete Modules, Data Schemas & Exact Function Responsibilities

### 2.1 Module 1 (EDIT): `platodoom/gcs_storage.py`
Surgical edits preserving 100% compatibility with all existing callers and tests (`tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`):

| Location | Required Change | Contract / Verification |
|---|---|---|
| `CANONICAL_GCS_PREFIXES` (L52–L60) | Append `"image_studio/"` to the canonical prefix tuple. | Enables `validate_gcs_object_path()` and `_validate_gcs_prefix()` for all `image_studio/...` operations across `FilmsGCSStore`. |
| `_is_safe_wipe_target(object_path: str) -> bool` (L3678–L3690) | Add `"image_studio/"` to `protected_prefixes`: `("refs/", "studio_assets/", "feeds/", "queue/", "submissions/", "image_studio/")`. | Guarantees `_is_safe_wipe_target("image_studio/...")` is ALWAYS `False` (belt-and-suspenders alongside `_WIPE_DELETABLE_PATH_RE`). |
| `_audit_preserved_counts(gcs, channel_ids)` (L3693–L3718) | Add `counts["image_studio/"] = len((gcs.list_objects("image_studio/", max_results=100000).get("items") or []))` alongside `refs/` and `studio_assets/`. | Proves `preserved_counts_before["image_studio/"] == preserved_counts_after["image_studio/"]` in `wipe_all_generated_videos()` receipts. |

---

### 2.2 Module 2 (EDIT): `platodoom/films_colab.py`
Strictly additive section at the end of `platodoom/films_colab.py` — **ZERO edits** to `_AUTORUN_STATE`, `_AUTORUN_LOCK`, `_BATCH_AUTORUN_STATE`, `_BATCH_AUTORUN_LOCK`, `launch_episode_on_colab`, `launch_swap_on_colab`, or `launch_conditional_batch_on_colab`.

#### Constants & Isolated Globals
```python
IMAGE_STUDIO_NOTEBOOK_NAME: str = "Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_BACKING_NOTEBOOK: str = "notebooks/Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_BROWSER_PROFILE_SLUG: str = "films_image_studio"
IMAGE_STUDIO_GCS_LAUNCHER_PATH: str = "image_studio/launchers/Qwen_Image_2_1_Studio.ipynb"
IMAGE_STUDIO_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:(\{[^\r\n]+\})")

DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN: int = 30
MIN_IMAGE_STUDIO_IDLE_TIMEOUT_MIN: int = 5
MAX_IMAGE_STUDIO_IDLE_TIMEOUT_MIN: int = 180
DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC: int = 28800
MIN_IMAGE_STUDIO_SOFT_LIMIT_SEC: int = 60
MAX_IMAGE_STUDIO_SOFT_LIMIT_SEC: int = 86400

_IMAGE_STUDIO_AUTORUN_LOCK = threading.Lock()
_IMAGE_STUDIO_CANCEL_EVENT: Optional[threading.Event] = None
_IMAGE_STUDIO_WORKER_THREAD: Optional[threading.Thread] = None
_IMAGE_STUDIO_AUTORUN_STATE: Dict[str, Any] = {
    "run_id": "",
    "session_id": "",
    "active": False,
    "state": "idle",          # "idle"|"opened"|"launching"|"opening"|"triggering"|"running"|"stopping"|"offline"|"stopped"|"failed"
    "mode": "",               # ""|"open_tab"|"autorun"
    "notebook_name": IMAGE_STUDIO_NOTEBOOK_NAME,
    "colab_url": "",
    "download_url": "",
    "idle_timeout_min": DEFAULT_IMAGE_STUDIO_IDLE_TIMEOUT_MIN,
    "session_soft_limit_sec": DEFAULT_IMAGE_STUDIO_SOFT_LIMIT_SEC,
    "cell_current": 0,
    "cell_total": 0,
    "kernel_state": "",
    "message": "Idle — click Boot & Open in Colab or Boot & Auto-Run to start Qwen-Image-2.1.",
    "error": None,
    "error_code": None,
    "output_tail": "",
    "receipt": None,
    "stop_reason": None,
    "started_at": "",
    "updated_at": "",
    "finished_at": "",
}
```

#### Functions & Exact Signatures

| Function | Signature | Exact Responsibility & I/O Contract |
|---|---|---|
| `generate_image_studio_session_id` | `() -> str` | Returns `f"img_sess_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"`. |
| `validate_image_studio_session_params` | `(*, idle_timeout_min: Any = 30, session_soft_limit_sec: Any = 28800) -> Tuple[int, int]` | Rejects `bool`/non-int/out-of-range values with `FilmsValidationError("INVALID_IDLE_TIMEOUT", status_code=400)` (`[5, 180]`) and `FilmsValidationError("INVALID_SESSION_SOFT_LIMIT", status_code=400)` (`[60, 86400]`). |
| `build_configured_image_studio_notebook_dict` | `(*, gcs_bucket: str, gcs_project_id: str = DEFAULT_GCS_PROJECT_ID, session_id: str, idle_timeout_min: int = 30, session_soft_limit_sec: int = 28800, repo_dir: Optional[Path \| str] = None, env: Optional[Mapping[str, str]] = None) -> Tuple[Dict[str, Any], str, str]` | Validates non-empty `gcs_bucket` (`GCS_NOT_CONFIGURED`, 400), `session_id` (`MISSING_SESSION_ID`, 400), and numeric bounds. Resolves `notebooks/Qwen_Image_2_1_Studio.ipynb` via `_resolve_notebook_template_path()`, deep-copies JSON, stamps exact 5 `@param`s (`GCS_BUCKET`, `GCS_PROJECT_ID`, `SESSION_ID`, `IDLE_TIMEOUT_MIN`, `SESSION_SOFT_LIMIT_SEC`) via `_stamp_param_line()`, fails fast (`NOTEBOOK_STAMP_FAILED`, 500) if any of the 5 keys are missing, runs `_assert_notebook_has_no_hardcoded_secrets(nb, nb_name)` (`NOTEBOOK_SECRET_LEAK`, 500), preserves `metadata.colab.gpuType="A100"` & `machine_shape="hm"`. Returns `(nb_dict, IMAGE_STUDIO_NOTEBOOK_NAME, str(template_path))`. Zero disk mutation of tracked template. |
| `resolve_staged_image_studio_notebook_path` | `(filename: str = IMAGE_STUDIO_NOTEBOOK_NAME, *, env: Optional[Mapping[str, str]] = None) -> Path` | Strictly validates `filename` has no `/`, `\`, `..`, or control chars and ends with `.ipynb` (`INVALID_FILENAME`, 400). Returns `(<PLATODOOM_HOME> / "staged_notebooks" / "image_studio" / filename).resolve()`. Safe for direct reuse by Part 2's `GET /api/image-studio/notebook/<filename>`. |
| `write_local_configured_image_studio_notebook` | `(notebook_obj: Mapping[str, Any], *, filename: str = IMAGE_STUDIO_NOTEBOOK_NAME, env: Optional[Mapping[str, str]] = None) -> Path` | Atomically writes UTF-8 JSON with `0o600` file perms and `0o700` parent dirs (`os.open(..., 0o600)` + `fsync` + `os.replace`), cleaning temp files on error. |
| `stage_image_studio_colab_notebook` | `(gcs: Any, *, session_id: Optional[str] = None, idle_timeout_min: int = 30, session_soft_limit_sec: int = 28800, sync_to_drive: bool = False, drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None, config: Optional[Mapping[str, Any]] = None, repo_dir: Optional[Path \| str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]` | Requires configured bucket (`gcs.require_bucket()`). Stamps notebook via `build_configured_image_studio_notebook_dict()`, writes `0o600` local `.ipynb` (`Qwen_Image_2_1_Studio.ipynb`), uploads GCS backup copy to `image_studio/launchers/Qwen_Image_2_1_Studio.ipynb` (`application/x-ipynb+json`, `conflict_policy="replace"`). Sets `download_url = "/api/image-studio/notebook/Qwen_Image_2_1_Studio.ipynb"`. If `sync_to_drive=True`: calls `drive_sync_fn or sync_notebook_shell_to_drive(nb_bytes, drive_filename=_build_drive_launcher_filename(nb_name, "image_studio", sid), config=config, env=eff_env)`. Attaches `{session_id, notebook_name, download_url, local_notebook_path, gcs_notebook_uri}` to any `FilmsError` (preserving `DRIVE_AUTH_REQUIRED` 401); rejects missing/`#create=true` `colab_url` with `DRIVE_NOTEBOOK_SYNC_FAILED` (502). Returns full staging dict. |
| `parse_image_studio_receipt_from_output` | `(combined_output: str) -> Optional[Dict[str, Any]]` | Scans `IMAGE_STUDIO_RECEIPT_SENTINEL_RE` matches in reverse order and parses the latest valid JSON dict emitted before `runtime.unassign()`, or `None`. |
| `get_image_studio_colab_autorun_status` | `() -> Dict[str, Any]` | Acquires `_IMAGE_STUDIO_AUTORUN_LOCK` and returns `copy.deepcopy(_IMAGE_STUDIO_AUTORUN_STATE)`. |
| `_update_image_studio_autorun_state` | `(run_id: str, **updates: Any) -> bool` | Acquires `_IMAGE_STUDIO_AUTORUN_LOCK`; updates `_IMAGE_STUDIO_AUTORUN_STATE` iff `run_id` matches (preventing stale worker overwrites) + sets `updated_at`. |
| `stop_image_studio_colab_autorun` | `(*, wait_sec: float = 0.0) -> Dict[str, Any]` | Sets `_IMAGE_STUDIO_CANCEL_EVENT`, marks `state="stopping"` if active, optionally joins `_IMAGE_STUDIO_WORKER_THREAD` up to `wait_sec`, returns `get_image_studio_colab_autorun_status()`. Touches ZERO `_AUTORUN_STATE` or `_BATCH_AUTORUN_STATE` globals. |
| `_run_selenium_colab_image_studio_worker` | `(run_id: str, cancel_event: threading.Event, staged: Mapping[str, Any], *, headless: bool = False, repo_dir: Optional[Path \| str] = None, max_runtime_sec: float = 30600.0, keepalive_interval_sec: float = 20.0, state_callback: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]` | Isolated Selenium runner modeled directly on `run_selenium_colab_batch_worker`: uses `session_slug=IMAGE_STUDIO_BROWSER_PROFILE_SLUG` (`"films_image_studio"`), uploads `local_notebook_path`, waits for `codeCells >= 4`, triggers `pcs.COLAB_RUN_ALL_JS`, auto-confirms trust dialogs (`COLAB_AUTO_CONFIRM_DIALOGS_JS`), sends `pcs.COLAB_KEEPALIVE_PING_JS` every `20s`. **Receipt-First Unassign Handling:** calls `parse_image_studio_receipt_from_output(combined_out)` **BEFORE** checking `dialogErrors` or browser disconnects; when receipt is present + disconnect/completion/3s grace, transitions cleanly to `active=False, state="offline", error=None, error_code=None, receipt=observed_receipt, stop_reason=observed_receipt.get("stop_reason")` (returning `ok=True`). On pre-receipt cell/session/outage/dialog errors -> fails fast (`state="failed"`). Always quits `driver` in `finally`. |
| `launch_image_studio_on_colab` | `(gcs: Any, *, mode: str = "open_tab", session_id: Optional[str] = None, idle_timeout_min: int = 30, session_soft_limit_sec: int = 28800, headless: bool = False, config: Optional[Mapping[str, Any]] = None, repo_dir: Optional[Path \| str] = None, env: Optional[Mapping[str, str]] = None, worker_fn: Optional[Callable[..., Any]] = None, drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None) -> Dict[str, Any]` | Validates `mode in ("open_tab", "autorun")` (`INVALID_COLAB_MODE`, 400), session params, and `gcs.require_bucket()`. For `mode="autorun"` (when `worker_fn is None`), runs `_preflight_autorun_environment()` synchronously FIRST (HTTP 503 if Selenium/browser/auth missing). Calls `stage_image_studio_colab_notebook(..., sync_to_drive=(mode == "open_tab"))`. On `open_tab`, updates `_IMAGE_STUDIO_AUTORUN_STATE` (if not active) to `state="opened"` and returns staged URLs + `autorun`. On `autorun`, stops prior Image Studio Auto-Run thread only, sets `_IMAGE_STUDIO_AUTORUN_STATE` `active=True, state="launching"`, spawns daemon thread `films-image-studio-<run_id>` with `max_runtime_sec = float(session_soft_limit_sec) + 1800.0`, and returns `{ok: True, mode: "autorun", session_id, run_id, ..., autorun: get_image_studio_colab_autorun_status()}`. |

---

### 2.3 Module 3 (NEW): `platodoom/image_studio.py`
Pure-stdlib domain validator & `{GCS Single Source of Truth}` orchestrator (`<= 500 ms` cold import; zero `PIL`, `numpy`, `torch`, `selenium`).

#### Domain Constants
```python
IMAGE_STUDIO_SCHEMA_VERSION: str = "1.0"
QWEN_IMAGE_MODEL_ID: str = "Qwen/Qwen-Image-2.1"

IMAGE_STUDIO_PREFIX: str = "image_studio/"
SESSION_ACTIVE_PATH: str = "image_studio/session/active.json"
SESSION_CONTROL_PATH: str = "image_studio/session/control.json"
INBOX_PREFIX: str = "image_studio/inbox/"
JOBS_PREFIX: str = "image_studio/jobs/"
UPLOADS_PREFIX: str = "image_studio/uploads/"
LAUNCHERS_PREFIX: str = "image_studio/launchers/"
ALLOWED_MEDIA_PROXY_PREFIXES: Tuple[str, ...] = ("image_studio/", "refs/")

DIM_MULTIPLE: int = 32
MIN_SIDE_PX: int = 512
MAX_SIDE_PX: int = 2752
MAX_PIXEL_AREA: int = 4_300_800  # Exact 2400 x 1792 official 2K ceiling

OFFICIAL_2K_ASPECT_RATIOS: Dict[str, Tuple[int, int]] = {
    "1:1":  (2048, 2048),
    "4:3":  (2400, 1792),
    "3:4":  (1792, 2400),
    "3:2":  (2528, 1696),
    "2:3":  (1696, 2528),
    "16:9": (2752, 1536),
    "9:16": (1536, 2752),
}
OFFICIAL_1K_ASPECT_RATIOS: Dict[str, Tuple[int, int]] = {
    "1:1":  (1024, 1024),
    "4:3":  (1184, 896),
    "3:4":  (896, 1184),
    "3:2":  (1248, 832),
    "2:3":  (832, 1248),
    "16:9": (1376, 768),
    "9:16": (768, 1376),
}
VALID_RESOLUTION_TIERS: Tuple[str, ...] = ("2k", "1k")
MAX_REFERENCE_IMAGES: int = 10
VALID_CONDITION_RESOLUTIONS: Tuple[int, ...] = (1024, 1536, 2048)
DEFAULT_CONDITION_RESOLUTION: int = 1024
MULTI_REF_COND_RES_THRESHOLD: int = 4

MIN_INFERENCE_STEPS: int = 10
MAX_INFERENCE_STEPS: int = 60
DEFAULT_INFERENCE_STEPS: int = 40
MIN_TRUE_CFG_SCALE: float = 1.0
MAX_TRUE_CFG_SCALE: float = 10.0
DEFAULT_TRUE_CFG_SCALE: float = 1.0
MIN_NUM_IMAGES: int = 1
MAX_NUM_IMAGES: int = 4
DEFAULT_NUM_IMAGES: int = 1
MAX_SEED_VALUE: int = (2 ** 31) - 1  # 2_147_483_647

RGBA_PROMPT_PREFIX: str = "This is an RGBA image with transparency."
RGBA_PROMPT_SUFFIX: str = "The image has alpha channel and the background is transparent."

SESSION_STALE_AFTER_SEC: float = 45.0
LIVE_SESSION_STATES: Tuple[str, ...] = (
    "booting",
    "downloading_model",
    "loading_pipeline",
    "ready",
    "generating",
    "shutting_down",
)
TERMINAL_SESSION_STATES: Tuple[str, ...] = ("offline", "error")
VALID_JOB_STATUSES: Tuple[str, ...] = ("queued", "running", "completed", "cancelled", "failed")
TERMINAL_JOB_STATUSES: Tuple[str, ...] = ("completed", "cancelled", "failed")
VALID_REFERENCE_SOURCE_KINDS: Tuple[str, ...] = ("library_ref", "studio_upload", "job_output")
```

#### Pure Validation & Domain Helper Functions

| Function | Exact Signature | Responsibility, Inputs, Outputs & Fail-Fast Error Codes |
|---|---|---|
| `detect_image_has_alpha` | `(data: bytes, fmt: str) -> bool` | Pure-stdlib lossless alpha channel detection: **JPEG** -> `False`; **PNG** -> `True` if IHDR `color_type in (4, 6)` (`data[25]`) OR a `tRNS` chunk appears before `IDAT`/`IEND` during bounded chunk walk; **WEBP** -> `VP8X` `bool(data[20] & 0x10)`, `VP8L` `bool((struct.unpack("<I", data[21:25])[0] >> 28) & 1)`, `VP8 ` -> `False`. Never mutates bytes. |
| `inspect_studio_image_payload` | `(data: bytes, filename: str = "upload.png", *, max_bytes: int = MAX_UPLOAD_FILE_BYTES) -> Dict[str, Any]` | Calls `platodoom.films.inspect_image_payload(data, filename, max_bytes=max_bytes)` (reusing exact magic-byte, corrupt, unsupported HEIC/PDF/SVG/GIF/BMP/TIFF, and `<= 25 MiB` validation), computes `has_alpha = detect_image_has_alpha(bytes(data), info["format"])`, returns enriched dict `{ok, filename, format, mime_type, size_bytes, width, height, short_edge, is_grayscale, has_alpha}`. |
| `format_rgba_effective_prompt` | `(prompt: str, transparent_background: bool) -> str` | Strips `prompt`. If `not transparent_background`: returns stripped prompt verbatim. If `transparent_background`: prevents double-wrapping if already wrapped (case-insensitive prefix/suffix check); ensures single period between user text and suffix so `"A sword"` and `"A sword."` both yield `"This is an RGBA image with transparency. A sword. The image has alpha channel and the background is transparent."`. |
| `compute_match_image_dimensions` | `(src_width: int, src_height: int, resolution_tier: str = "2k") -> Tuple[int, int]` | Validates positive integer `src_width`/`src_height` (`INVALID_DIMENSIONS`, 400) and `resolution_tier in ("2k", "1k")` (`INVALID_RESOLUTION_TIER`, 400). Computes `R = 2048 if tier == "2k" else 1024`, `ratio = src_width / src_height`, `w = round(math.sqrt((R * R) * ratio) / 32.0) * 32`, `h = round((w / ratio) / 32.0) * 32`, clamps `w = max(512, min(2752, int(w)))`, `h = max(512, min(2752, int(h)))`, and while `w * h > 4_300_800` decrements the larger side by `32` (never `< 512`). Returns `(w, h)`. |
| `validate_explicit_dimensions` | `(width: Any, height: Any) -> Tuple[int, int]` | Strictly validates raw explicit `(width, height)` with ZERO silent clamping: rejects `bool`/non-int, rejects `< 512` or `> 2752`, rejects `width % 32 != 0` or `height % 32 != 0`, rejects `width * height > 4_300_800` -> `FilmsValidationError("INVALID_DIMENSIONS", status_code=400)`. |
| `resolve_and_validate_dimensions` | `(*, width: Any = None, height: Any = None, aspect_ratio_spec: Optional[str] = None, resolution_tier: str = "2k", references: Sequence[Mapping[str, Any]] = ()) -> Tuple[int, int, str, str]` | Validates `resolution_tier` (`"2k"`/`"1k"`). **Strict Precedence:** (1) If either `width` or `height` is non-None: BOTH must be provided and pass `validate_explicit_dimensions(width, height)` (no silent rounding!); if `aspect_ratio_spec` is omitted, defaults to `"custom"`; if provided as fixed preset or `match_image_K`, validates syntax cleanly. (2) If both `width` and `height` are `None`: resolves `spec = (aspect_ratio_spec or ("1:1" if len(references) == 0 else "match_image_1")).strip().lower()`. If `spec` in preset table -> looks up `OFFICIAL_2K_ASPECT_RATIOS` or `OFFICIAL_1K_ASPECT_RATIOS`. If `spec` matches `^match_image_([1-9]|10)$` -> verifies `1 <= k <= len(references)` (`INVALID_DIMENSIONS` if out of range or `N==0`), computes `compute_match_image_dimensions(ref_k["width"], ref_k["height"], tier)`. Any other spec -> `INVALID_DIMENSIONS` (400). Returns `(width, height, tier, spec)`. |
| `validate_media_proxy_path` | `(object_path: str) -> str` | Fails fast (`INVALID_MEDIA_PATH`, HTTP `400` on empty/traversal/`..`/control chars/backslashes/leading or trailing `/`; HTTP `403` `FORBIDDEN_MEDIA_PATH` if valid path syntax falls outside `("image_studio/", "refs/")`). Used both by `read_media_bytes()` and by `create_job()` reference validation (and reused directly by Part 2's `GET /api/image-studio/media`). |
| `derive_reference_source_kind` | `(gcs_object_path: str, explicit_kind: Optional[str] = None) -> str` | Maps `refs/...` -> `"library_ref"`, `image_studio/uploads/...` -> `"studio_upload"`, `image_studio/jobs/...` -> `"job_output"`. Rejects any other path (`INVALID_REFERENCE_PATH`, 400) or explicit `source_kind` mismatch (`INVALID_REFERENCE_SOURCE_KIND`, 400). |
| `validate_job_id` | `(job_id: str) -> str` | Enforces `^[a-z0-9][a-z0-9_-]{3,79}$` -> else `FilmsValidationError("INVALID_JOB_ID", status_code=400)`. |
| `generate_job_id` | `() -> str` | Returns `f"img_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"` (strictly UTC lexicographically sortable for FIFO inbox dispatch and newest-first gallery listing). |
| `generate_upload_id` | `() -> str` | Returns `f"upl_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"`. |
| `validate_job_request` | `(payload: Mapping[str, Any], *, resolved_references: Optional[Sequence[Mapping[str, Any]]] = None) -> Dict[str, Any]` | Pure, side-effect-free validator enforcing ALL §2 contracts fail-fast:<br>- `model_id`: default `"Qwen/Qwen-Image-2.1"`; any other value -> `UNSUPPORTED_MODEL_ID` (400).<br>- `prompt`: non-empty string -> `EMPTY_PROMPT` (400).<br>- `references`: list length `0..10` -> `> 10` raises `TOO_MANY_REFERENCE_IMAGES` (400); derives `mode = "t2i" if N == 0 else ("single_edit" if N == 1 else "multi_ref")` and assigns deterministic `slot = 1..N`, `tag = f"<image{slot}>"`.<br>- `width`/`height`/`aspect_ratio_spec`/`resolution_tier`: via `resolve_and_validate_dimensions(...)` (`INVALID_DIMENSIONS`, `INVALID_RESOLUTION_TIER`, 400).<br>- `condition_resolution`: default `1024`; must be in `(1024, 1536, 2048)` (`INVALID_CONDITION_RESOLUTION`, 400); if `N >= 4 and condition_resolution > 1024` -> `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF` (400).<br>- `transparent_background`: strict bool (default `False`), computes `effective_prompt = format_rgba_effective_prompt(prompt, transparent_background)`.<br>- `num_inference_steps`: int in `[10, 60]` (default `40`) -> `INVALID_STEPS` (400).<br>- `true_cfg_scale` & `negative_prompt`: default `1.0` & `None`; range `[1.0, 10.0]`; strict pairing (`(cfg > 1.0) != (negative_prompt is not None)` -> `INVALID_CFG_CONFIGURATION`, 400).<br>- `num_images_per_prompt`: int in `[1, 4]` (default `1`) -> `INVALID_NUM_IMAGES` (400).<br>- `seed`: `None`/`"random"`/`""` -> random `0..2^31-1`; explicit int in `[0, 2^31-1]` -> else `INVALID_SEED` (400).<br>- `use_kv_cache`: default `True`; explicit `False` -> `INVALID_KV_CACHE_SETTING` (400).<br>Returns normalized validated parameter dictionary ready for `job.json` persistence. |

#### Class `ImageStudioGCSStore`
Wraps `FilmsGCSStore` cleanly (accepting either an injected `FilmsGCSStore` instance for loopback/unit testing or constructing one from `config`/`env` on demand).

| Method | Exact Signature | Exact Behavior, GCS Operations & Return Structure |
|---|---|---|
| `__init__` | `(self, gcs: Optional[FilmsGCSStore] = None, *, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, now_fn: Optional[Callable[[], float]] = None)` | Stores injectable `gcs`, `config`, `env`, and `now_fn` (default `time.time`, injectable for deterministic `45s` staleness tests). Zero eager network calls on init. |
| `_gcs` | `(self) -> FilmsGCSStore` | Returns injected or lazily constructed `FilmsGCSStore(env=self._env)`. |
| `get_session_status` | `(self, *, reconcile_stale_jobs: bool = True) -> Dict[str, Any]` | 1. Checks `gcs.configured`: if unconfigured, returns structured `configured: False, state: "offline", is_live: False` + Drive auth + local autorun status.<br>2. Reads `image_studio/session/active.json` (`default=None`).<br>3. Computes `age_sec` against `now_fn()`. If `raw_state in LIVE_SESSION_STATES` and `age_sec > 45.0`: sets `is_stale = True`, `is_live = False`, `state = "stale"`, `effective_state = "stale"`; if `reconcile_stale_jobs=True`, calls `_reconcile_lost_worker_jobs(stale_session_id, active_job_id)` returning `reconciled_job_ids`.<br>4. Merges `get_image_studio_colab_autorun_status()` and `inspect_colab_drive_auth_status(config=self._config, env=self._env)` (lazy import from `platodoom.films_colab`).<br>5. Counts waiting inbox items (`len(list_objects(INBOX_PREFIX)["items"])`) for instant queue visibility.<br>6. Returns `{ok: True, configured: True, bucket, state, raw_state, effective_state, is_live, is_stale, age_sec, stale_after_sec: 45.0, session: active_doc_or_none, inbox_count, reconciled_job_ids, autorun, drive_auth}`. |
| `_reconcile_lost_worker_jobs` | `(self, dead_session_id: str, active_job_id: Optional[str] = None) -> List[str]` | Collects candidate `job_id`s from `active_job_id` + `list_objects(INBOX_PREFIX)` (`O(waiting + running)`). For each candidate, runs `cas_update_json(f"image_studio/jobs/{jid}/job.json", mutator)`: if `status == "running"` AND `claimed_by_session_id == dead_session_id`, transitions `status = "failed"`, `error = {"code": "WORKER_LOST", "message": f"Colab session '{dead_session_id}' stopped reporting heartbeats (>45s) while running this job. Boot a new session and retry."}`, `finished_at = now_iso`, `updated_at = now_iso`, then deletes `image_studio/inbox/<jid>.json`. Returns list of reconciled `job_id`s. |
| `boot_session` | `(self, *, mode: str = "open_tab", idle_timeout_min: int = 30, session_soft_limit_sec: int = 28800, headless: bool = False, repo_dir: Optional[Path \| str] = None, worker_fn: Optional[Callable[..., Any]] = None, drive_sync_fn: Optional[Callable[..., Dict[str, Any]]] = None) -> Dict[str, Any]` | Lazily imports and delegates to `films_colab.launch_image_studio_on_colab(self._gcs(), mode=mode, idle_timeout_min=idle_timeout_min, session_soft_limit_sec=session_soft_limit_sec, headless=headless, config=self._config, repo_dir=repo_dir, env=self._env, worker_fn=worker_fn, drive_sync_fn=drive_sync_fn)`. |
| `request_shutdown` | `(self, *, session_id: Optional[str] = None, stop_autorun: bool = True) -> Dict[str, Any]` | Resolves target `session_id`: explicit param -> else `active.json["session_id"]` if present -> else `"*"`. Writes `image_studio/session/control.json` via `gcs.put_json(..., payload={"session_id": target_sid, "action": "shutdown", "requested_at": now_iso}, cache_control="no-cache, max-age=0")`. If `stop_autorun=True` and local Image Studio Auto-Run is active, signals stop (`stop_image_studio_colab_autorun(wait_sec=0.0)` — or lets receipt finish if requested; note: `stop_autorun=False` by default? Wait — think carefully! If operator clicks `Shut Down GPU` while Auto-Run is running, we want the Colab worker to receive `control.json`, mark `active.json` `offline`, emit its receipt, and call `runtime.unassign()` BEFORE Chrome is killed! So default `stop_autorun: bool = False` — writing `control.json` triggers graceful remote `runtime.unassign()` which cleanly finishes the Auto-Run Selenium monitor via receipt-first handling, while `stop_autorun=True` explicitly force-closes the local Auto-Run browser when requested via `"Stop Auto-Run Browser"`!). Returns `{ok: True, session_id: target_sid, action: "shutdown", control_path: SESSION_CONTROL_PATH, requested_at: now_iso, autorun_stopped: bool}`. |
| `upload_reference_image` | `(self, data: bytes, filename: str) -> Dict[str, Any]` | Validates via `inspect_studio_image_payload(data, filename, max_bytes=MAX_UPLOAD_FILE_BYTES)` (preserving exact raw RGBA PNG/WebP/JPEG bytes). Generates `upload_id = generate_upload_id()`, builds `object_path = f"image_studio/uploads/{upload_id}/{info['filename']}"`, uploads raw bytes via `gcs.put_bytes(object_path, bytes(data), content_type=info["mime_type"], custom_metadata={"platodoom_width": str(info["width"]), "platodoom_height": str(info["height"]), "platodoom_has_alpha": "true" if info["has_alpha"] else "false", "platodoom_format": info["format"]}, conflict_policy="replace")`. Returns `{ok: True, upload_id, source_kind: "studio_upload", gcs_object_path: object_path, gcs_uri: meta["gcs_uri"], filename: info["filename"], format: info["format"], mime_type: info["mime_type"], size_bytes: info["size_bytes"], width: info["width"], height: info["height"], has_alpha: info["has_alpha"]}`. |
| `_resolve_and_verify_references` | `(self, raw_references: Sequence[Mapping[str, Any]], *, need_dimensions: bool = True) -> List[Dict[str, Any]]` | Rejects `> 10` refs (`TOO_MANY_REFERENCE_IMAGES`, 400). For each reference item: validates `gcs_object_path` via `validate_media_proxy_path()`, validates/derives `source_kind` via `derive_reference_source_kind()`, calls `gcs.head_object(path)` -> raises `FilmsValidationError("REFERENCE_NOT_FOUND", status_code=400)` if absent. Resolves `(width, height, has_alpha)` from (1) GCS custom metadata `platodoom_width`/`platodoom_height`/`platodoom_has_alpha`, (2) caller-provided valid positive ints + bool (when present), or (3) `gcs.get_bytes(path, max_bytes=MAX_UPLOAD_FILE_BYTES)` + `inspect_studio_image_payload()` fallback (guaranteed exact for legacy `refs/` library images). Builds exact §4.1 reference schema `{slot, tag, source_kind, gcs_object_path, filename, width, height, has_alpha}`. |
| `create_job` | `(self, payload: Mapping[str, Any]) -> Dict[str, Any]` | 1. Fast pre-check on `payload` before any GCS I/O (`prompt` non-empty, `len(references) <= 10`, `model_id`, `steps`, `cfg`, `num_images`, `condition_resolution`, explicit dims if provided).<br>2. Calls `_resolve_and_verify_references(raw_refs)` to verify every GCS reference exists and extract exact `(width, height, has_alpha)`.<br>3. Runs `validate_job_request(payload, resolved_references=resolved_refs)`.<br>4. Builds complete §4.1 `job.json` document (`schema_version: "1.0"`, `job_id: generate_job_id()`, `status: "queued"`, `cancel_requested: False`, `claimed_by_session_id: None`, initial `progress`, `outputs: []`, `timings: {}`, `error: None`, `created_at/updated_at`, `started_at: None`, `finished_at: None`).<br>5. **Topological Write Order:** Writes `image_studio/jobs/<job_id>/job.json` **FIRST** (`put_json(..., if_generation_match=0)`), and `image_studio/inbox/<job_id>.json` **SECOND** (`{job_id, job_object_path, created_at}`).<br>6. Returns `{ok: True, job: job_doc, job_object_path, inbox_object_path}`. |
| `get_job` | `(self, job_id: str) -> Dict[str, Any]` | Validates `job_id`; reads `image_studio/jobs/<job_id>/job.json` -> raises `FilmsError("JOB_NOT_FOUND", status_code=404)` if missing. Returns `{ok: True, job: doc}`. |
| `list_jobs` | `(self, *, limit: int = 50) -> Dict[str, Any]` | Clamps `limit` to `[1, 200]`. Lists `image_studio/jobs/` with `delimiter="/"` (single GCS RTT!), extracts job IDs from virtual directory prefixes, sorts reverse-lexicographically, takes top `limit`, fetches `job.json` concurrently (`ThreadPoolExecutor(max_workers=8)`, `default=None`), sorts newest-first by `(created_at, job_id)`. Returns `{ok: True, jobs: [...], count: len(jobs), limit}`. |
| `cancel_job` | `(self, job_id: str) -> Dict[str, Any]` | Validates `job_id`. Runs `gcs.cas_update_json(f"image_studio/jobs/{job_id}/job.json", _cancel_mut)`:<br>- Missing doc -> raises `FilmsError("JOB_NOT_FOUND", status_code=404)`.<br>- `status == "queued"` -> transitions `status = "cancelled"`, `cancel_requested = True`, `finished_at = now_iso`, `updated_at = now_iso`; after CAS succeeds, deletes `image_studio/inbox/<job_id>.json` (`ignore_missing=True`).<br>- `status == "running"` -> sets `cancel_requested = True`, `updated_at = now_iso` (leaves `inbox/<job_id>.json` for Colab worker to clean up upon `pipe._interrupt = True`).<br>- `status == "cancelled"` -> idempotent no-op.<br>- `status in ("completed", "failed")` -> raises `FilmsError("JOB_ALREADY_TERMINAL", status_code=409)`.<br>Returns `{ok: True, job: updated_doc, cancelled_immediately: bool}`. |
| `delete_job` | `(self, job_id: str) -> Dict[str, Any]` | Validates `job_id` and verifies `job.json` exists (`JOB_NOT_FOUND`, 404). **Reverse-topological delete:** (1) deletes `image_studio/inbox/<job_id>.json` (`ignore_missing=True`); (2) lists all objects strictly under `f"image_studio/jobs/{job_id}/"` (asserting prefix guard on every key so `refs/` and `uploads/` can NEVER be touched); (3) deletes outputs first, `job.json` last. Returns `{ok: True, job_id, deleted_count, deleted_objects}`. |
| `promote_output_to_reference_library` | `(self, job_id: str, *, output_index: int = 0, category: str, asset_subfolder: Optional[str] = None, filename: Optional[str] = None, conflict_policy: str = DEFAULT_CONFLICT_POLICY) -> Dict[str, Any]` | Validates `job_id`, `category in VALID_REF_CATEGORIES` (`INVALID_CATEGORY`, 400), `conflict_policy in VALID_CONFLICT_POLICIES` (`INVALID_CONFLICT_POLICY`, 400). For `category == "assets"`: resolves `sub = (asset_subfolder or "props").strip().lower()`, validating `sub in VALID_ASSET_SUBFOLDERS` (`("props", "weapons", "vehicles")`, else `INVALID_ASSET_SUBFOLDER`, 400) -> target dir `f"refs/assets/{sub}"`. For other categories: rejects non-empty `asset_subfolder` (`INVALID_ASSET_SUBFOLDER`, 400) -> target dir `f"refs/{category}"`. Loads `job.json` (`JOB_NOT_FOUND`, 404), locates output matching `output_index` (`OUTPUT_NOT_FOUND`, 404), verifies `src_path` starts with `f"image_studio/jobs/{job_id}/outputs/"`. Sanitizes `filename` (default `f"{job_id}_{out_filename}"`) via `sanitize_reference_filename(..., expected_ext=".png")` and requires `.png` extension (`INVALID_FILENAME`, 400). Executes **server-side GCS `rewriteTo` copy** `gcs.copy_or_move_object(src_path, f"{target_dir}/{clean_name}", delete_source=False, conflict_policy=conflict_policy)`. Returns `{ok: True, job_id, output_index, category, asset_subfolder: sub_or_none, source_gcs_path: src_path, destination_gcs_path: copied["object_path"], filename, gcs_uri: copied["gcs_uri"], conflict_mode: copied.get("mode"), size_bytes, has_alpha}`. |
| `read_media_bytes` | `(self, object_path: str) -> Tuple[bytes, Dict[str, Any]]` | Validates `valid_path = validate_media_proxy_path(object_path)` (rejects traversal with `400`, foreign prefixes outside `image_studio/` & `refs/` with `403`). Calls `gcs.get_bytes(valid_path, max_bytes=MAX_UPLOAD_FILE_BYTES)` (25 MiB ceiling, never 16 MiB default). Returns `(raw_bytes, meta)`. |

---

### 2.4 Module 4 (NEW): `notebooks/Qwen_Image_2_1_Studio.ipynb`
Valid `nbformat: 4`, `nbformat_minor: 5`.  
Top-level metadata:
```json
{
  "accelerator": "GPU",
  "colab": {
    "name": "Qwen_Image_2_1_Studio.ipynb",
    "gpuType": "A100",
    "machine_shape": "hm",
    "provenance": []
  },
  "kernelspec": { "display_name": "Python 3", "language": "python", "name": "python3" },
  "language_info": { "name": "python" }
}
```

#### Cell-by-Cell Specification (1 Markdown + 4 Code Cells — Zero Hardcoded Secrets)

1. **Cell 0 (Markdown):** Operator overview explaining full unquantized BF16 `Qwen/Qwen-Image-2.1` warm GCS worker, A100/High-RAM recommendation, `HF_TOKEN` via Colab Secrets, and `Runtime -> Run all` workflow.
2. **Cell 1 (Code) — `@title 1. Connect Headless GCS Backbone, Verify GPU/RAM/NVMe Gates & Claim Session`:**
   - **Exact 5 Stamped `@param` Fields (top of cell):**
     ```python
     GCS_BUCKET = ""  #@param {type:"string"}
     GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}
     SESSION_ID = ""  #@param {type:"string"}
     IDLE_TIMEOUT_MIN = 30  #@param {type:"integer"}
     SESSION_SOFT_LIMIT_SEC = 28800  #@param {type:"integer"}
     ```
   - **Pure/Testable Core Classes & Helpers (designed so `pytest` can `exec` Cell 1 in a test namespace and exercise every branch cleanly!):**
     - `MIN_VRAM_GB = 21.0`, `RESIDENT_VRAM_GB = 70.0`, `MIN_OFFLOAD_HOST_RAM_GB = 48.0`, `MIN_NVME_FREE_GB = 45.0`, `QWEN_IMAGE_MODEL_ID = "Qwen/Qwen-Image-2.1"`.
     - `class SessionSupersededError(RuntimeError)` and `class HardwareGateError(RuntimeError)` (with `.code`).
     - `class HeadlessGCSColabClient`: thread-safe (`threading.Lock`) zero-Drive-popup GCS client adapted from `MiniMax_H3_Episode_Batch.ipynb` (using `("private" + "_key")` string concatenation so static secret guards never false-positive!), adding:
       - `delete_object(object_path, ignore_missing=True) -> bool`
       - `cacheControl: "no-cache, max-age=0"` in `put_json` metadata
       - `headers={"Cache-Control": "no-cache, no-store"}` + generation-pinned reads in `get_json`
       - `cas_update_json`, `list_objects`, `head_object`, `download_to_path`, `download_cached`, `upload_file` (with `custom_metadata`).
     - `evaluate_image_studio_hardware_gates(*, gpu_name: str, gpu_vram_gb: float, host_ram_gb: float, nvme_free_gb: float) -> dict`:
       - `< 21.0 GiB` VRAM -> raises `HardwareGateError("INSUFFICIENT_GPU_VRAM", ...)`.
       - `>= 70.0 GiB` VRAM -> `execution_mode = "a100_80gb_resident"`.
       - `21.0 <= vram < 70.0 GiB` -> requires `host_ram_gb >= 48.0` (else `HardwareGateError("INSUFFICIENT_HOST_RAM", ...)`), sets `execution_mode = "cpu_offload_vae_tiling"`.
       - `< 45.0 GiB` NVMe -> raises `HardwareGateError("INSUFFICIENT_NVME_SPACE", ...)`.
       - Returns `{gpu_name, gpu_vram_gb, host_ram_gb, nvme_free_gb, execution_mode}`.
     - `detect_colab_hardware() -> dict`: probes `torch.cuda` (gracefully reporting `0.0 GiB` if CUDA unavailable), `/proc/meminfo` / `os.sysconf` for host RAM, `shutil.disk_usage("/content")` (fallback `/`) for free NVMe.
     - `claim_image_studio_session(gcs, *, session_id, worker_token, hw_info, idle_timeout_min, session_soft_limit_sec) -> dict`: OCC CAS write to `image_studio/session/active.json` (`state="booting"`).
     - `record_hardware_gate_failure(gcs, *, session_id, worker_token, hw_probe, err_code, err_msg) -> None`: writes `state="error"`, `stop_reason="error"`, `error=f"{err_code}: {err_msg}"` to `image_studio/session/active.json` BEFORE raising so `platodoom films` surfaces the exact diagnostic instantly.
     - `class SessionHeartbeatThread`: `5.0s` daemon heartbeat with thread-safe `set_state(...)`, fenced CAS update checking `curr["session_id"] == self.session_id and curr["worker_token"] == self.worker_token` (setting `self.superseded_event` on mismatch WITHOUT overwriting the newer session!).
     - `check_shutdown_requested(gcs, *, session_id: str, session_started_epoch: float) -> bool`: reads `image_studio/session/control.json` (`default=None`); returns `True` iff `action == "shutdown"` AND (`target_sid == session_id` OR (`target_sid == "*"` AND `requested_epoch >= session_started_epoch - 1.0`)).
     - `emit_image_studio_receipt_and_unassign(gcs, *, session_id, worker_token, stop_reason, jobs_completed, jobs_failed, invoke_unassign=True, unassign_fn=None) -> dict`:
       1. If `stop_reason != "superseded"`: updates `image_studio/session/active.json` via fenced CAS (`state="offline"`, `active_job_id=None`, `idle_remaining_sec=0`, `unassign_invoked=bool(invoke_unassign)`, `stop_reason=stop_reason`).
       2. Builds receipt dict `{schema_version: "1.0", session_id, worker_token, stop_reason, jobs_completed, jobs_failed, unassign_invoked: bool(invoke_unassign), finished_at}`.
       3. Prints `f"PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:{json.dumps(receipt, separators=(',', ':'))}"` with `flush=True`, `sys.stdout.flush()`, `time.sleep(0.5)`.
       4. Invokes `unassign_fn()` or `google.colab.runtime.unassign()` when `invoke_unassign=True`.
   - **Guarded Top-Level Execution:** Wrap side-effecting Colab runtime boot under `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):` so `pytest` can safely import/execute helper definitions in Cell 1 AND Cell 4 without connecting to real GCS or real CUDA, while live Google Colab executes top-to-bottom automatically!

3. **Cell 2 (Code) — `@title 2. Install & Verify Official QwenImage21Pipeline Runtime Dependencies (Idempotent)`:**
   - Guarded by `if not os.environ.get("PLATODOOM_NOTEBOOK_IMPORT_ONLY"):`.
   - Updates heartbeat message (`"Verifying torch, transformers, diffusers QwenImage21Pipeline..."`).
   - Checks current versions (`torch >= 2.4.0`, `transformers >= 5.17`, `diffusers >= 0.43.0`, `accelerate`, `PIL`, `huggingface_hub`, `hf_transfer`) and attempts `from diffusers import QwenImage21Pipeline`.
   - Installs only missing/outdated packages via `pip install -q --upgrade ...`.
   - If `from diffusers import QwenImage21Pipeline` still fails after PyPI `diffusers>=0.43.0`, falls back to `pip install -q --upgrade git+https://github.com/huggingface/diffusers`, then re-verifies `from diffusers import QwenImage21Pipeline` (failing fast if still unimportable).

4. **Cell 3 (Code) — `@title 3. Download Full BF16 Qwen/Qwen-Image-2.1 (33.2 GB) to Local NVMe & Load Pipeline`:**
   - Sets `os.environ["HF_HUB_DISABLE_XET"] = "1"` and `os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"` BEFORE importing `huggingface_hub`.
   - Defines `resolve_runtime_hf_token() -> tuple[str | None, str]` checking `/tmp/.platodoom_colab_runtime.json` -> Colab Secrets (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`) -> env (`HF_TOKEN`, `PLATODOOM_HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN`) -> `(None, "anonymous")`. Never logs or stores secret values.
   - Defines `download_and_load_qwen_image_21_pipeline(...)`:
     - Transitions `active.json` -> `state="downloading_model"`.
     - Checks `/content/hf_cache/Qwen--Qwen-Image-2.1` warm NVMe cache (`model_index.json` + local_files_only validation); skips network download if already complete on VM!
     - Otherwise runs `snapshot_download("Qwen/Qwen-Image-2.1", local_dir=str(local_dir), token=hf_token)` with `HF_HUB_ENABLE_HF_TRANSFER="0"` fallback retry on transient transfer error.
     - Transitions `active.json` -> `state="loading_pipeline"`.
     - Loads `pipe = QwenImage21Pipeline.from_pretrained(str(local_dir), dtype=torch.bfloat16, local_files_only=True)`.
     - Placement:
       - `execution_mode == "a100_80gb_resident"` -> `pipe.to("cuda")`
       - `execution_mode == "cpu_offload_vae_tiling"` -> `pipe.enable_model_cpu_offload(); pipe.vae.enable_tiling()`
     - Transitions `active.json` -> `state="ready"`.

5. **Cell 4 (Code) — `@title 4. Live No-Tunnel GCS Worker Loop, Step Progress, Cancellation & Clean Unassign`:**
   - Defines clean, testable helper functions:
     - `load_reference_pil_preserving_rgba(local_path: Path) -> PIL.Image.Image`: preserves alpha channel (`RGBA`/`LA`/`PA` or palette with `transparency` -> `.convert("RGBA")`; else `.convert("RGB")`).
     - `build_qwen_pipeline_call_kwargs(job: dict, pil_refs: list, *, seed_used: int, step_callback, torch_mod) -> dict`: constructs exact verified `QwenImage21Pipeline.__call__` kwargs (ZERO `mask_image`, ZERO `guidance_scale`; `image=pil_refs` only when `len(pil_refs) >= 1`; `negative_prompt` only when `true_cfg_scale > 1.0`; `num_images_per_prompt=1`; `output_resolution=condition_resolution`; `use_kv_cache=True`; `generator=torch_mod.Generator(device="cpu").manual_seed(seed_used)`).
     - `execute_single_image_studio_job(gcs, pipe, job, *, session_id, session_started_epoch, heartbeat, work_dir, cache_dir, torch_mod, pil_image_mod) -> tuple[str, bool]`: executes one claimed job end-to-end (reference download, sequential `batch_size=1` variation loop, throttled `callback_on_step_end` progress + cancel/shutdown check setting `pipe._interrupt = True`, lossless PNG save preserving alpha, GCS output upload BEFORE `job.json` commit, inbox delete AFTER commit, CUDA cleanup, per-job error isolation returning `("completed"|"cancelled"|"failed", should_exit_worker)`).
     - `run_image_studio_worker_loop(gcs, pipe, *, session_id, worker_token, session_started_epoch, idle_timeout_sec, soft_limit_sec, heartbeat, poll_interval_sec=1.5, work_dir=..., cache_dir=..., invoke_unassign=True, unassign_fn=None, torch_mod=None, pil_image_mod=None, max_iterations=None) -> dict`:
       - Polls `heartbeat.superseded_event`, `check_shutdown_requested(...)`, `soft_limit_sec`, `idle_timeout_sec`, and `image_studio/inbox/` every `1.5s`.
       - Reconciles orphaned terminal inbox pointers and stale `running` jobs from old `session_id`s (`WORKER_LOST`).
       - Atomically claims oldest sorted `queued` job via CAS (`status="running"`, `claimed_by_session_id=session_id`), executes `execute_single_image_studio_job`, restores `state="ready"`, and updates `idle_remaining_sec`.
       - In `finally`: stops `heartbeat` and calls `emit_image_studio_receipt_and_unassign(...)` so EVERY termination path (`user_shutdown`, `idle_timeout`, `soft_limit`, `superseded`, fatal CUDA error) emits the receipt and releases the Colab GPU cleanly.

---

### 2.5 Module 5 (EDIT): Packaging Manifest Parity & Existing Test Updates
| File | Exact Change |
|---|---|
| `platodoom/bundle.py` | Insert `"platodoom/image_studio.py"` directly after `"platodoom/gemini_compiler.py"` and `"notebooks/Qwen_Image_2_1_Studio.ipynb"` directly after `"notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb"` in `RUNTIME_BUNDLE_MANIFEST` (`177 -> 179`). |
| `bin/platodoom.mjs` | Insert the exact same two entries in the **exact same indices** in `RUNTIME_BUNDLE_MANIFEST` (`177 -> 179`). |
| `package.json` | Add `"notebooks/Qwen_Image_2_1_Studio.ipynb"` to `"files"` array directly after `"notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb"`. |
| 5 Manifest Length Tests | Update exact count assertions `177` -> `179` in:<br>1. `tests/test_fs015_local_control_plane.py:130`<br>2. `tests/test_fs026_part1_afk_foundation.py:1432`<br>3. `tests/test_fs026_part2_afk_factory_e2e.py:704`<br>4. `tests/test_fs032_part1_manual_colab_launch.py:440`<br>5. `tests/test_fs032_part2_engine_native_sizing.py:310` |

---

### 2.6 Module 6 (NEW): Comprehensive Part 1 Verification Suite (`tests/test_fs037_part1_image_studio_engine.py`)
Runs against an isolated linearizable loopback fake GCS HTTP server (supporting `GET/PUT/POST rewriteTo/DELETE`, `ifGenerationMatch` HTTP `412` OCC CAS, `x-goog-generation`, `custom_metadata`, and `delimiter="/"` listing — matching `tests/test_fs033_wipe_and_metadata.py`):

1. **§2 Contract & Validation Matrix:**
   - `0` refs (`t2i`, default `2048x2048`, `steps=40`, `true_cfg_scale=1.0`, `use_kv_cache=True`), `1` ref (`single_edit`, `match_image_1`), `2..10` refs (`multi_ref`, `<image1>..<image10>`), `11` refs -> `TOO_MANY_REFERENCE_IMAGES`.
   - All 7 official 2K & 1K presets + `compute_match_image_dimensions` across square, wide, portrait, extreme ratios (always `% 32 == 0`, `[512, 2752]`, `<= 4_300_800`).
   - Raw non-multiple-of-32 dims, `< 512`, `> 2752`, area `> 4_300_800` -> fail-fast `INVALID_DIMENSIONS`.
   - `condition_resolution` in `{1024, 1536, 2048}`; `> 1024` with `4` refs -> `CONDITION_RES_TOO_HIGH_FOR_MULTI_REF`.
   - Strict CFG pairing (`true_cfg_scale=4.0` without `negative_prompt`, and `true_cfg_scale=1.0` with `negative_prompt`) -> `INVALID_CFG_CONFIGURATION`.
   - `num_inference_steps` bounds `[10, 60]`, `num_images_per_prompt` bounds `[1, 4]`, `seed` resolution, `model_id` non-standard rejection (`UNSUPPORTED_MODEL_ID`), `use_kv_cache=False` rejection.
   - `format_rgba_effective_prompt` exact verbatim output + double-wrap idempotency + period hygiene.
   - `detect_image_has_alpha` & `inspect_studio_image_payload` on real generated PNG RGBA, PNG RGB, PNG indexed+tRNS, WebP VP8X/VP8L, JPEG, and rejection of HEIC/PDF/SVG/GIF/corrupt/`> 25 MiB`.
2. **GCS Store Lifecycle & Security (`ImageStudioGCSStore`):**
   - Upload RGBA PNG preserving exact byte-for-byte alpha channel; verify `read_media_bytes` supports `> 16 MiB` up to `25 MiB` and rejects `..` (`400`) and `channels/...` (`403`).
   - Topological `create_job` (`job.json` written before `inbox/<job_id>.json`), `list_jobs` newest-first, `get_job`, `cancel_job` (queued -> immediate cancel + inbox delete; running -> `cancel_requested=True`; completed -> `409`), `delete_job` (removes inbox + `image_studio/jobs/<id>/*`, preserves promoted `refs/`).
   - Server-side `promote_output_to_reference_library` via GCS `rewriteTo` into `refs/people/`, `refs/scenes/`, `refs/assets/{props,weapons,vehicles}/`, `refs/styles/` with `unique_suffix` / `replace` / `ask` conflict handling and lossless RGBA preservation.
   - `get_session_status` with injectable `now_fn`: live within `45s`, stale at `> 45s` triggering `WORKER_LOST` CAS recovery on stuck `running` job + inbox cleanup.
   - `wipe_all_generated_videos(..., confirm_wipe=True)` wipes `channels/*/episodes/*` while proving `preserved_counts_before["image_studio/"] == preserved_counts_after["image_studio/"] > 0` and all `image_studio/` + `refs/` objects remain intact.
3. **Colab Staging, Secret Guard & Isolated Auto-Run (`platodoom/films_colab.py`):**
   - `build_configured_image_studio_notebook_dict` stamps all 5 `@param`s without mutating tracked `notebooks/Qwen_Image_2_1_Studio.ipynb`, preserves `gpuType="A100"` & `machine_shape="hm"`, and fails fast on injected `hf_`/`AIzaSy`/`PRIVATE KEY` (`NOTEBOOK_SECRET_LEAK`).
   - `launch_image_studio_on_colab(mode="open_tab")`: real Drive Colab URL + `0o600` local `.ipynb` + GCS launcher backup; missing Drive write auth -> HTTP `401 DRIVE_AUTH_REQUIRED` with `download_url` (never `#create=true`).
   - `launch_image_studio_on_colab(mode="autorun")`: runs concurrently while `_AUTORUN_STATE` and `_BATCH_AUTORUN_STATE` are active with zero cross-state mutation, uses profile slug `films_image_studio`, and recognizes `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON:<json>` BEFORE `dialogErrors` as clean `state="offline"`.
4. **Notebook JSON, AST & Simulated Execution (`notebooks/Qwen_Image_2_1_Studio.ipynb`):**
   - Valid `nbformat: 4`, 1 Markdown + 4 Code cells, every code cell passes `ast.parse()`, passes `_assert_notebook_has_no_hardcoded_secrets`, contains zero forbidden patterns (`Qwen-Image-2.1-Turbo`, `mask_image=`, `guidance_scale=`, `ngrok`, `cloudflared`, `Comfy-Org`).
   - Loads Cell 1 & Cell 4 helpers with `PLATODOOM_NOTEBOOK_IMPORT_ONLY=1` against the loopback fake GCS server and executes:
     - All 5 Cell 1 hardware gate scenarios: T4 `16 GiB` (`INSUFFICIENT_GPU_VRAM` + `active.json` `state="error"`), A100-40GB `< 48 GiB` RAM (`INSUFFICIENT_HOST_RAM`), A100-40GB `83.5 GiB` RAM (`cpu_offload_vae_tiling`), A100-80GB (`a100_80gb_resident`), `< 45 GiB` NVMe (`INSUFFICIENT_NVME_SPACE`).
     - Live Cell 4 worker loop with fake `QwenImage21Pipeline` verifying exact verified kwargs (no `mask_image`/`guidance_scale`), T2I + single edit + multi-ref (`N=2`, RGBA preserved!), native RGBA output with `alpha < 255`, sequential `num_images_per_prompt=2` incremented seeds, mid-step cancellation via `pipe._interrupt = True` returning to `ready`, per-job CUDA OOM recovery returning to `ready`, superseded session detection, `idle_timeout`, and `user_shutdown` (`control.json` -> `active.json` `offline` + `PLATODOOM_IMAGE_STUDIO_RECEIPT_JSON` + `unassign_fn` invoked!).
5. **Packaging Parity & Anti-Regression:**
   - Exact `179`-entry tuple equality between `platodoom/bundle.py` and `bin/platodoom.mjs`, all 179 paths exist on disk, `package.json` includes `notebooks/Qwen_Image_2_1_Studio.ipynb`, and `platodoom/films.py` has zero git diff.
   - Re-run existing suites: `tests/test_colab_drive_notebook_sync.py`, `tests/test_fs033_wipe_and_metadata.py`, and the 5 updated manifest-count test files.

---

## 3. Dependency Graph & Execution DAG

### 3.1 Runtime Module & Dataflow Dependency Graph
```mermaid
flowchart TD
    GCS["platodoom/gcs_storage.py\n(CANONICAL_GCS_PREFIXES + wipe guard)"]
    FILMS["platodoom/films.py & channels.py\n(READ-ONLY in Part 1)"]
    COLAB["platodoom/films_colab.py\n(Isolated Image Studio staging + Auto-Run)"]
    STUDIO["platodoom/image_studio.py\n(Qwen-2.1 Contracts + ImageStudioGCSStore)"]
    NB["notebooks/Qwen_Image_2_1_Studio.ipynb\n(4-Cell Warm BF16 Worker)"]
    BUNDLE["platodoom/bundle.py +\nbin/platodoom.mjs + package.json"]

    GCS --> FILMS
    FILMS --> COLAB
    GCS --> STUDIO
    FILMS --> STUDIO
    COLAB -. "lazy import" .-> STUDIO
    NB -. "stamped in memory by" .-> COLAB
    NB <--> |"No-Tunnel GCS:\nactive.json, control.json,\ninbox/, jobs/, uploads/"| GCS
    STUDIO --> BUNDLE
    NB --> BUNDLE
```

### 3.2 Implementation & Verification Execution DAG (Sequential vs. Parallel Paths)
Although Stage 3 runs in a single worktree (`architecture-implementer`), tasks decompose cleanly into ordered waves where independent nodes within a wave have zero shared state:

```mermaid
flowchart LR
    subgraph W1["Wave 1 — Storage Foundation (Sequential Gate)"]
        T1["1. Edit platodoom/gcs_storage.py\n(+image_studio/ prefix & wipe audit)"]
    end

    subgraph W2["Wave 2 — Independent Core Artifacts (Parallelizable)"]
        T2["2A. Create notebooks/Qwen_Image_2_1_Studio.ipynb\n(Cells 0..4, hardware gates, worker loop)"]
        T3["2B. Create platodoom/image_studio.py\n(Qwen-2.1 validators + ImageStudioGCSStore)"]
    end

    subgraph W3["Wave 3 — Colab Staging & Isolation (Depends on T1, T2)"]
        T4["3. Edit platodoom/films_colab.py\n(stage/launch/Auto-Run films_image_studio)"]
    end

    subgraph W4["Wave 4 — Bundle Parity & Manifest Tests (Depends on T2, T3)"]
        T5["4A. Edit platodoom/bundle.py,\nbin/platodoom.mjs, package.json (177->179)"]
        T6["4B. Update 5 manifest-count tests (177->179)"]
    end

    subgraph W5["Wave 5 — Live Verification & Regression Gate (Sequential)"]
        T7["5. Create & run tests/test_fs037_part1_image_studio_engine.py\n+ regression suites + git diff boundary check"]
    end

    T1 --> T2
    T1 --> T3
    T2 --> T4
    T3 --> T4
    T2 --> T5
    T3 --> T5
    T5 --> T6
    T4 --> T7
    T6 --> T7
```

#### Execution Wave Checklist for `architecture-implementer`
1. **Wave 1 (Sequential Foundation):** Edit `platodoom/gcs_storage.py` (`CANONICAL_GCS_PREFIXES`, `_is_safe_wipe_target`, `_audit_preserved_counts`). Verify `validate_gcs_object_path("image_studio/session/active.json")` passes.
2. **Wave 2 (Independent Core Modules — Parallelizable):**
   - **2A:** Author `notebooks/Qwen_Image_2_1_Studio.ipynb` (4 code cells + 1 markdown cell, exact 5 `@param`s, `gpuType: "A100"`, `machine_shape: "hm"`, `PLATODOOM_NOTEBOOK_IMPORT_ONLY` guard on side-effecting entrypoints, zero hardcoded secrets).
   - **2B:** Author `platodoom/image_studio.py` (pure-stdlib validators, alpha detector, dimension math, `ImageStudioGCSStore` with lazy `films_colab` calls).
3. **Wave 3 (Colab Integration):** Edit `platodoom/films_colab.py` to append the strictly isolated Image Studio constants, `_IMAGE_STUDIO_AUTORUN_STATE`, staging, Drive sync, and receipt-first Selenium worker (`films_image_studio`).
4. **Wave 4 (Hermetic Bundle & Packaging Sync):** Update `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, and the 5 hardcoded `177 -> 179` manifest-count tests.
5. **Wave 5 (Runtime Reality Verification Gate):**
   - Create `tests/test_fs037_part1_image_studio_engine.py` covering every item in §2.6 above.
   - Execute `pytest`:
     - `pytest tests/test_fs037_part1_image_studio_engine.py`
     - `pytest tests/test_colab_drive_notebook_sync.py tests/test_fs033_wipe_and_metadata.py`
     - `pytest tests/test_fs015_local_control_plane.py tests/test_fs026_part1_afk_foundation.py tests/test_fs026_part2_afk_factory_e2e.py tests/test_fs032_part1_manual_colab_launch.py tests/test_fs032_part2_engine_native_sizing.py tests/test_batch_architecture_and_ui.py`
   - Verify `git diff --name-only` contains **ZERO** out-of-scope files (`platodoom/films.py`, `platodoom/session.py`, `platodoom/repl.py`, `platodoom/cli.py`, `web/`, `notebooks/MiniMax_H3_*.ipynb`, etc. untouched).
   - Verify cold import latency `python3 -c "import time; t0=time.perf_counter(); import platodoom.image_studio; print((time.perf_counter()-t0)*1000)"` stays `<= 500 ms`.

