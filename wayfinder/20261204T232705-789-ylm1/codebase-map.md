# Codebase & Dataflow Map — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Branch:** `agent/codebase-mapper-20261204T232705-789-ylm1`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

The repository is a Python + Node.js CLI and local Studio server (`platodoom-cli`) with tracked Google Colab notebooks. There is **no existing batch queue worker, Gemini API prompt compiler, SSH Server Mac cron orchestrator, or `*_Batch.ipynb` notebook** yet—only the direct single-job studio infrastructure.

- **CLI & Packaging Entry Points:**
  - `bin/platodoom.mjs` & `src/index.mjs` — Node.js wrapper launching Python `platodoom/cli.py`.
  - `package.json` — `"files"` array explicitly enumerates `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.
  - `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`, lines 28–73) — Hermetic `.platodoom/` runtime bundler manifest; also explicitly enumerates the 4 existing `.ipynb` files.
  - `platodoom/cli.py` (`build_arg_parser` L676, `main` L730) — Dispatches `platodoom films`, `platodoom auth`, `platodoom config`, etc.
- **Studio Server & UI:**
  - `platodoom/films.py` (17,551 lines) — Localhost HTTP server + single-page HTML/JS Studio UI (`<= 500 ms` cold boot). Routes under `/api/channels/<cid>/...` handle Ref2VA episodes (`compile`, `clips/compile`, `reroll-clip`, `episodes/publish`, `colab/launch`), Character Swap (`swap/compile`, `swap/jobs`, `colab/launch`), and watermarks (`/api/watermark/*`).
- **Direct Studio Colab Notebooks (Must Remain Untouched for Direct-Run Isolation):**
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells; `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `PRECISION`; no `runtime.unassign()`).
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (8-step Turbo v1.1 Ref2VA direct notebook).
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` (6 cells; `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`; no `runtime.unassign()`).
- **Supporting Core Modules:**
  - `platodoom/config.py` — 5-level hierarchical config (`colab.max_concurrent_sessions=3`, `colab.keepalive_interval_sec=20`, `storage.gcs_bucket`, `storage.gcs_project_id="986841091516"`, `storage.gcs_credentials_path`, `films.gemini_api_key`, `films.channels`).
  - `platodoom/gcs_storage.py` — Pure-stdlib GCS JSON/Upload API client (`<= 500 ms` import), OCC CAS (`cas_update_json`), streaming upload/download, FFmpeg web delivery packaging (`package_rendered_video_for_web`).
  - `platodoom/channels.py` — Channel manifests, Seed Bank (`draw_random_seed`), `validate_episode_manifest`, `ChannelGCSStore` (GCS asset validation & manifest publishing).
  - `platodoom/episode_compiler.py` — Ref2VA prompt compiler (`compile_episode_prompts`, `compile_single_custom_clip`, `reroll_single_clip`). Currently supports `agy-local` (headless `agy` CLI, zero `craft-lookup`), `verbatim`, and `qwen3.8-27b`—**does not yet have a Gemini API backend**.
  - `platodoom/character_swap.py` — Character Swap prompt compiler (`compile_character_swap_prompt`) & manifest validator (`validate_swap_job_manifest`).
  - `platodoom/films_colab.py` — Direct notebook `@param` stamping, secret guard (`_assert_notebook_has_no_hardcoded_secrets`), local `0o600` staging, and Selenium/Brave upload + `Run All` + shadow-DOM `"Run anyway"` auto-confirm + keepalive (`launch_episode_on_colab`, `launch_swap_on_colab`).
  - `platodoom/person_ortho.py` — Existing `google-genai` (`genai.Client`) integration with `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key` and fatal `401`/`402`/`403` error classification (`_classify_gemini_fatal_error`).
  - `platodoom/watermark.py` — 3.0-second CRT watermark & shutdown (`apply_platodoom_watermark`, `apply_watermark_on_gcs_object`).
  - `scripts/provision_colab_serving.py` — Shared Selenium/Brave helpers (`_sync_headless_browser_profile`, `_detect_chromium_browser_binary`, `_resolve_chromedriver_executable`, `_upload_local_notebook_in_colab_browser`, `COLAB_RUN_ALL_JS`).

---

## 2. End-to-End Dataflow & Storage

### Current Direct Studio Dataflow
1. **Prompt Compilation (Local):**
   - Ref2VA: `films.py` -> `episode_compiler.compile_episode_prompts` or `compile_single_custom_clip` (headless `agy` or verbatim) -> produces validated `episode.json` structure.
   - Swap: `films.py` -> `character_swap.compile_character_swap_prompt` + `validate_swap_job_manifest` -> produces `swap_job.json`.
2. **GCS Publish (`{GCS Single Source of Truth}`):**
   - `ChannelGCSStore.publish_episode_manifest` verifies all referenced `refs/` / `channels/` objects exist in GCS (`validate_episode_assets_on_gcs`), writes `channels/<cid>/episodes/<ep_id>/episode.json`, and syncs `studio_assets/platodoom_logo.png` if watermark enabled.
   - `ChannelGCSStore.publish_swap_job_manifest` verifies `<Video 1>` + `<Picture 1>` in GCS (`validate_swap_job_assets_on_gcs`) and writes `channels/<cid>/jobs/<job_id>/swap_job.json`.
3. **Direct Colab Execution:**
   - `films_colab.launch_episode_on_colab` / `launch_swap_on_colab` stamps `@param` values into a `0o600` local `.ipynb` copy (`open_tab` returns `colab_url` + `download_url`; `autorun` runs `_run_selenium_colab_episode_worker` using `scripts/provision_colab_serving.py` helpers).
   - Notebook connects headlessly to GCS, installs ComfyUI + models to local NVMe, renders clips / swap, applies optional CRT watermark, produces `web_<id>.mp4` + `poster_<id>.jpg` + `video_meta.json`, and updates `feeds/catalog.json` via CAS.

### GCS Storage Layout (`platodoom/gcs_storage.py` L51–60)
`CANONICAL_GCS_PREFIXES` already permits:
- `studio_assets/` (`studio_assets/platodoom_logo.png`)
- `refs/` (shared visual/voice/video references)
- `channels/` (`channels/<cid>/episodes/<ep_id>/episode.json`, `channels/<cid>/jobs/<job_id>/swap_job.json`, rendered outputs)
- `feeds/` (`feeds/catalog.json`)
- `queue/` (**prefix already whitelisted in `gcs_storage.py` L56 and `channels.py` L735/L6396, currently unused**)
- `submissions/` (website staging prefix for Spec 005)

---

## 3. Existing Modules & Functions to Reuse

| Module & Symbol | Signature / Key Params | Returns / Behavior | Reuse in Spec 004 |
|---|---|---|---|
| `platodoom/gcs_storage.py` `FilmsGCSStore` | `get_json(object_path, default=...)`, `put_json(object_path, payload, if_generation_match=...)`, `cas_update_json(object_path, mutator_fn, max_retries=5)`, `list_objects(...)`, `head_object(...)`, `put_file_streaming(...)`, `download_to_path(...)` | `(doc, generation)` or `{"generation", "size", "gcs_uri"}`; HTTP `412` on generation mismatch | **Reuse directly** for atomic FIFO queue job claiming (`if_generation_match`), lease heartbeat updates, `PENDING_COMPILE` sweeps, and per-clip checkpoint uploads. |
| `platodoom/gcs_storage.py` `package_rendered_video_for_web` | `(gcs, *, local_master_or_active_mp4, channel_id, channel_title, video_id, video_kind, master_object_path, watermarked_object_path=None, watermarked=False, source="studio", title="", auto_tags=(), custom_tags=(), aspect_ratio=None, created_at=None)` | `{"ok": True, "web_video_path", "poster_path", "video_meta", "catalog_entry", ...}` | **Reuse contract** in batch post-processing (or invoke directly when `platodoom` is installed in Colab/local) for `{Web Delivery Packaging}` and atomic `feeds/catalog.json` CAS update. |
| `platodoom/person_ortho.py` `_classify_gemini_fatal_error` | `(exc: BaseException) -> Optional[Tuple[int, str]]` | `(401/402/403, "GEMINI_AUTH_FAILED" \| "GEMINI_BILLING_REQUIRED")` or `None` | **Reuse** for fail-fast Gemini API auth/billing error detection on the SSH Server Mac compiler. |
| `platodoom/channels.py` `ChannelGCSStore` | `validate_episode_assets_on_gcs(manifest)`, `publish_episode_manifest(cid, manifest)`, `validate_swap_job_assets_on_gcs(manifest)`, `publish_swap_job_manifest(cid, manifest)` | `{"ok": True, "verified_count", ...}` | **Reuse** for pre-queue asset verification before transitioning jobs to `QUEUED`. |
| `platodoom/channels.py` `validate_episode_manifest`, `draw_random_seed`, `load_channel_aesthetics_markdown` | `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=...)`; `draw_random_seed(seed_bank, ...)` | Normalized `episode.json` dict; selected seed dict | **Reuse** in Gemini API website compiler for pre-queue schema validation and behind-the-scenes Seed Bank selection. |
| `platodoom/character_swap.py` `validate_swap_job_manifest`, `validate_character_swap_prompt` | `validate_swap_job_manifest(manifest, channel_id=..., gcs_bucket=...)` | Normalized `swap_job.json` dict (enforces 1 video, 1 char ref, no `r34l1sm`) | **Reuse** in Gemini API swap compiler and batch queue enqueue gate. |
| `platodoom/films_colab.py` | `_stamp_param_line`, `_assert_notebook_has_no_hardcoded_secrets`, `_preflight_autorun_environment`, `COLAB_CELL_COUNT_JS`, `COLAB_AUTO_CONFIRM_DIALOGS_JS`, `_import_provision_colab_helpers` | Stamped `0o600` `.ipynb`, Selenium driver upload + `Run All` + keepalive | **Reuse & extend** for staging/launching `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`. |
| `platodoom/watermark.py` | `apply_platodoom_watermark(...)`, `extract_watermark_enabled(...)` | 3.0s CRT watermark + shutdown | **Reuse** in batch post-processing when `watermark_enabled=True`. |

---

## 4. Required Code Edits, Additions & Callers

### A. New Components Required
1. **Canonical GCS FIFO Queue & Lease Manager** (e.g., `platodoom/batch_queue.py` or extension in `platodoom/gcs_storage.py` / `channels.py`):
   - Manages dual independent queues under `queue/episodes/` and `queue/swap/`.
   - Implements deterministic state machine (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`).
   - Implements strict FIFO ordering by `queued_at` ascending, atomic claiming via `if_generation_match` precondition, lease heartbeat (`<= 60 s`) & stale-lease reclamation (`<= 15 min`), and bounded retries (`2` automatic retries for transient failures; immediate `FAILED` for structural/validation errors).
   - Provides queue inspection (`list_batch_jobs`, queue depth counts), studio enqueue (`enqueue_episode_job`, `enqueue_swap_job`), `cancel_batch_job`, and `retry_batch_job`.
2. **Gemini API Prompt Compiler (SSH Server Mac — Zero `agy`, Zero `craft-lookup`):**
   - Add `gemini` compiler backend (in `platodoom/episode_compiler.py` & `platodoom/character_swap.py` or a dedicated compiler module) using `google-genai` (`genai.Client(api_key=..., vertexai=False)`), reusing `films.gemini_api_key` / `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY`.
   - Compiles `PENDING_COMPILE` website submissions:
     - Custom Scene: strictly `1` clip, `realism_30step`, `9:16` (`768×1344`) or `16:9` (`1344×768`), `1–9` visual / `0–3` voice (`<= 15.0s`), custom scenario OR auto-drawn Seed Bank + co-star fill from `people/` -> validated `episode.json`.
     - Character Swap: `swap_hero_30step`, `execution_mode="full_swap"`, `<Picture 1>` + `<= 15.0s` `<Video 1>`, `sam_config.target_description` mapped from user input -> validated `swap_job.json`.
   - Fails fast on `401`/`402`/`403` via `_classify_gemini_fatal_error` without blocking already-`QUEUED` jobs.
3. **SSH Server Mac Cron Orchestrator & CLI/Script Entry Point:**
   - New module/CLI command (e.g., `platodoom batch-run` / `scripts/batch_cron_orchestrator.py`):
     - Exclusive local file lock (`fcntl.flock`) to prevent overlapping cron ticks.
     - Step 1: Compile sweep for any `PENDING_COMPILE` jobs via Gemini API.
     - Step 2: Conditional queue inspection (`<= 3 s`, `0` GPU if both empty).
     - Step 3: Launches ONLY the needed `{FIFO Batch Notebook}`(s) within `colab.max_concurrent_sessions`, runs headless Selenium/Brave automation, monitors until `runtime.unassign()` / completion / error, writes structured run log, and guarantees WebDriver cleanup.
4. **Two Dedicated Warm `{FIFO Batch Notebook}`s:**
   - `notebooks/MiniMax_H3_Episode_Batch.ipynb`: Single warm ComfyUI + MiniMax-H3 setup (`>= 21.0 GiB` VRAM, Realism LoRA + conditional Turbo LoRA), strict FIFO claim loop on `queue/episodes/`, per-clip GCS checkpointing (`clip_01.mp4..clip_NN.mp4`) & resume, dynamic `9:16`/`16:9` & `1..N` clip support, FFmpeg assembly + optional CRT watermark + `{Web Delivery Packaging}`, NVMe per-job scratch cleanup (`>= 15 GiB` free), graceful session wall-clock ceiling, and mandatory `runtime.unassign()` within `<= 30 s` of empty queue.
   - `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`: Single warm ComfyUI + H3 Relay 2.0 + SAM 3.1 + Character Swap V1.5 LoRA (SHA-256 verified, zero `r34l1sm`, conditional FL2V Turbo LoRA), strict FIFO claim loop on `queue/swap/`, `SAM_TARGET_NOT_FOUND` fail-fast on zero-mask, `full_swap` vs `mask_preview_only`, `{Web Delivery Packaging}`, NVMe cleanup, and `runtime.unassign()`.

### B. Existing Files Requiring Edits & Upstream/Downstream Callers
- `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST` L28–73) & `package.json` (`"files"` L15–29): Add `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, and any new `platodoom/*.py` or `scripts/*.py` modules.
- `platodoom/films_colab.py`: Add batch notebook staging & conditional launch helpers (`stage_batch_notebook`, `launch_batch_on_colab`) without altering `launch_episode_on_colab` / `launch_swap_on_colab` direct-run behavior.
- `platodoom/films.py`:
  - Add `/api/batch/queue` (`GET` list/depths, `POST` enqueue), `/api/batch/jobs/<id>/cancel` (`POST`), `/api/batch/jobs/<id>/retry` (`POST`), `/api/batch/launch` (`POST` conditional `"Run Batch"`), `/api/batch/status` (`GET`).
  - Add **"Add to Batch Queue"** buttons in Ref2VA Episode Studio and Character Swap Studio UI, plus the **Live Batch Queue Panel** (queue depths, FIFO order, source badge, live state, Cancel/Retry, Open Batch in Colab / Auto-Run Batch).
  - Preserve `<= 500 ms` cold boot (no eager heavy imports).
- `platodoom/cli.py`: Optionally expose `platodoom batch` subcommand for SSH Server Mac cron invocation (`build_arg_parser`, `main`).
- `platodoom/config.py`: Optionally add default `batch` / `cron` config keys (e.g., `stale_lease_sec`, `heartbeat_interval_sec`, `session_soft_limit_sec`) while preserving existing `colab` and `films` schemas.
