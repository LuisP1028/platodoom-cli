# Codebase & Dataflow Map — Functional Specification 005

**Branch:** `agent/codebase-mapper-20261205T005125-926-f9wu`  
**Run ID:** `20261205T005125-926-f9wu`  
**Target Spec:** `functional_specification_005.md` (Public TikTok-Style Vertical Video Showcase & Creation Website: GitHub Pages Static Frontend + SSH Server Mac Lightweight Backend over HTTPS Cloudflare Tunnel + Direct GCS Streaming)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).

---

## 1. Current Project Shape & Entry Points

### 1.1 Existing Repository Layout
- **Python Backend & Libraries (`platodoom/`):**
  - `platodoom/cli.py`: Main CLI entrypoint (`main()`, `build_arg_parser()`), dispatching `films`, `batch`/`batch-run`, `standby`, `watchdog`, etc.
  - `platodoom/gcs_storage.py`: `{GCS Single Source of Truth}` client (`FilmsGCSStore`), bucket initialization & CORS setup, atomic CAS JSON updates, streaming uploads/downloads, and `{Web Delivery Packaging}` (`package_rendered_video_for_web`, `curate_catalog_video`).
  - `platodoom/channels.py`: Channel & reference library management (`ChannelGCSStore`), miniMax-H3 cap validation (`validate_clip_reference_caps`), aspect ratio resolution (`resolve_aspect_ratio_dimensions`), Seed Bank & prompt formatting.
  - `platodoom/person_ortho.py`: Gemini frontal-orthographic selfie pipeline (`synthesize_frontal_person_ortho`, `validate_input_image_bytes`, `GeminiImageGovernor`).
  - `platodoom/character_swap.py`: Character Swap validation & prompt compilation (`inspect_video_file_with_ffprobe`, `normalize_sam_config`, `validate_swap_job_manifest`, `resolve_character_swap_profile`).
  - `platodoom/batch_queue.py`: GCS sharded FIFO batch queue (`BatchQueueStore`, `enqueue_website_submission_job`, `list_batch_queue_jobs`, `resolve_batch_job_location`).
  - `platodoom/gemini_compiler.py`: Spec 004/005 Gemini API submission compiler (`compile_website_custom_scene_submission`, `compile_website_swap_submission`, `select_website_auto_seed_and_costar`, `sweep_pending_compile_jobs`, `_bridge_raw_submissions_to_pending_queue`).
  - `platodoom/batch_orchestrator.py` & `scripts/batch_cron_orchestrator.py`: SSH Server Mac cron orchestrator that sweeps `PENDING_COMPILE` website jobs and conditionally launches Colab FIFO batch notebooks (`MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`).
  - `platodoom/films.py`: Localhost-only `platodoom films` Studio HTTP server (`_QuietThreadingHTTPServer` on `127.0.0.1`). **Per Spec 005 §1.2, the public website & SSH Server Mac API MUST NOT couple to or mutate `platodoom/films.py`.**
- **Canonical Visual & Brand Assets:**
  - `docs/design_references/platodoom_ui_concept_01.jpg` (831 KiB): Approved 3-screen Y2K media-deck × graffiti-tagged Greco-Roman ruins UI concept mockup.
  - `platodoom/assets/platodoom_logo.png` (233 KiB): Canonical transparent `PLATODOOM` master wordmark (also synced to GCS `studio_assets/platodoom_logo.png` by `FilmsGCSStore.initialize_bucket_backbone`).
- **Channel Aesthetics:**
  - `channels/knightcore/aesthetics.md`: Built-in `knightcore` channel aesthetic definition.
- **Missing Components (Greenfield for Spec 005):**
  - **No static web frontend exists** (zero `.html`, `.css`, `.js`/`.ts` web app files or `.github/workflows/` GitHub Pages deployment workflow).
  - **No public SSH Server Mac HTTP API server exists** (no CORS-enabled public API server module or `platodoom web-api` / `scripts/web_api_server.py` entrypoint for Cloudflare Tunnel exposure).

---

## 2. End-to-End Dataflow & Storage

### 2.1 `{GCS Single Source of Truth}` (`gs://<bucket>/` in GCP Project `986841091516`)
- **Public Feed Catalog:** `feeds/catalog.json` (`CATALOG_OBJECT_PATH`)
  - Written atomically via `gcs.cas_update_json` by `package_rendered_video_for_web()` and `curate_catalog_video()`.
  - Schema: `{ schema_version: 1, updated_at, channels: { <cid>: { channel_id, display_title, video_count, total_video_count } }, entries: [ ... ] }`.
  - Each entry contains: `video_id`, `channel_id`, `channel_title`, `video_kind` (`"scene"` | `"swap"`), `source` (`"studio"` | `"website"`), `aspect_ratio` (`"9:16"` | `"16:9"`), `width`, `height`, `duration_sec`, `fps`, `watermarked`, `title`, `tags`, `hidden` (bool), `created_at`, `updated_at`, `web_video_path`, `poster_path`, `master_video_path`, `watermarked_video_path`, `meta_path`.
  - Direct GCS public URL pattern: `https://storage.googleapis.com/<bucket>/<object_path>` (`GCS_PUBLIC_HOST` in `platodoom/gcs_storage.py`).
  - Bucket CORS: `FilmsGCSStore.initialize_bucket_backbone()` configures `origin: ["*"]`, `method: ["GET", "HEAD", "OPTIONS"]`, `responseHeader: ["Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "ETag", "Cache-Control", "Range", "If-Range"]`.
- **Shared Reference Pools:**
  - `refs/people/`: Approved frontal-ortho portraits (`1024×1024` `#FFFFFF` RGB PNG).
  - `refs/assets/{props,weapons,vehicles}/`: Shared props, weapons, and vehicles.
  - `refs/voices/`: Shared voice audio clips (`<= 15.0s` total per clip).
  - `refs/videos/`: Shared Character Swap source videos (`<= 15.0s` for website uploads).
  - `channels/<cid>/sets/` & `channels/<cid>/music/`: Per-channel sets and music beds.
  - `channels/<cid>/channel.json`: Channel manifest including `display_title`, `channel_kind`, `aspect_ratio`, `seed_bank`, etc.
- **Submission & FIFO Batch Queues:**
  - `submissions/`: Optional raw staging prefix (`_bridge_raw_submissions_to_pending_queue`).
  - `queue/episodes/<batch_job_id>.json` & `queue/swap/<batch_job_id>.json`: Live FIFO batch job records.
  - State progression: `PENDING_COMPILE` (created by `enqueue_website_submission_job`) → `QUEUED` (after `compile_website_*` + `transition_compiled_job_to_queued`) → `CLAIMED` / `RUNNING` (Colab batch drainer) → `COMPLETED` (triggers `package_rendered_video_for_web`, updating `feeds/catalog.json`).

### 2.2 Intended Spec 005 Runtime Dataflow
1. **Feed Browsing (Zero SSH Server Mac Dependency):**
   - GitHub Pages static app fetches `https://storage.googleapis.com/<bucket>/feeds/catalog.json`, filters `hidden == false`, shuffles without repeats for **Random Feed**, groups by `channel_id` for **Channels**, and streams `web_*.mp4` + `poster_*.jpg` directly from GCS (`9:16` full-bleed or `16:9` centered over synchronized blurred background).
2. **Selfie Ortho Preview & Approval (`+ Create` → SSH Server Mac API → GCS):**
   - Browser uploads selfie (`PNG`/`JPEG`/`WebP`, `<= 25 MiB`) to SSH Server Mac API (`POST /api/web/ortho/preview`).
   - Backend calls `synthesize_frontal_person_ortho(...)` and returns temporary preview image/ID (without writing to `refs/people/`).
   - On **Approve & Use** (`POST /api/web/ortho/approve`), backend writes the `1024×1024` PNG to `gs://<bucket>/refs/people/<name>.png` and returns the GCS object metadata + `public_url`.
   - On **Retry** (`POST /api/web/ortho/cancel`), backend discards the staged temp preview.
3. **Custom Scene & Character Swap Submission (`+ Create` → SSH Server Mac API → GCS FIFO Queue):**
   - Browser fetches shared library & channel list from SSH Server Mac API (`GET /api/web/library` / `GET /api/web/channels`, or directly from GCS if public) with `public_url` for thumbnails/audio/video previews.
   - For Character Swap video upload (`POST /api/web/upload/video`): browser pre-checks `duration <= 15.0s` locally (`<= 500 ms`); backend streams upload to a `0o600` temp file (`<= 16 MiB` buffer), runs `inspect_video_file_with_ffprobe(...)`, rejects `> 15.0s` (`+ 0.1s` tolerance) with `HTTP 400`, and uploads valid clips to `gs://<bucket>/refs/videos/`.
   - On **Submit** (`POST /api/web/submit/scene` or `POST /api/web/submit/swap`): backend validates all MiniMax-H3 caps (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined) or Swap invariants (`== 1` character, `1` video `<= 15.0s`, non-empty `target_description`), enqueues `PENDING_COMPILE` via `enqueue_website_submission_job(...)`, invokes `compile_website_custom_scene_submission(...)` / `compile_website_swap_submission(...)` + `transition_compiled_job_to_queued(...)` (or falls back to `sweep_pending_compile_jobs` if async), and returns `batch_job_id` + queue position.
   - Browser polls `GET /api/web/jobs/<batch_job_id>` for live status (`Queued — #N in line` → `Preparing Prompt` → `Rendering in Batch` → `Live in Feed!`) and links to watch the newly published video once `COMPLETED`.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Signature | Purpose & Return Contract |
|---|---|---|
| `platodoom/gcs_storage.py` | `resolve_gcs_runtime_config(config=None, env=None) -> Dict[str, Any]` | Resolves GCS bucket (`bucket`), project (`986841091516`), and credentials path. |
| `platodoom/gcs_storage.py` | `FilmsGCSStore(bucket=..., project_id=..., credentials_path=...)` | Thread-safe GCS REST client: `head_object`, `list_objects`, `get_bytes`, `get_json`, `put_bytes`, `put_file_streaming`, `put_json`, `cas_update_json`. |
| `platodoom/gcs_storage.py` | `GCS_PUBLIC_HOST`, `CATALOG_OBJECT_PATH`, `STUDIO_LOGO_OBJECT_PATH`, `encode_object_id(object_path)` | Canonical public GCS host (`https://storage.googleapis.com`), catalog path (`feeds/catalog.json`), logo path (`studio_assets/platodoom_logo.png`). |
| `platodoom/channels.py` | `ChannelGCSStore(gcs_store=...)` | `read_catalog()`, `list_channels()`, `list_reference_files(category=..., include_videos=..., include_voices=..., include_asset_subfolders=...)`, `list_channel_assets(channel_id)`. Note: `_item_from_gcs_ref_meta` emits `thumbnail_url`/`media_url` as `/api/gcs/...` relative paths—enrich with `public_url` for GitHub Pages. |
| `platodoom/channels.py` | `validate_clip_reference_caps(visual_refs, voice_refs=()) -> Dict[str, Any]` | Enforces `1..9` visual, `0..3` voice `<= 15.0s` (`+0.25s` tol), `<= 12` combined; raises `FilmsValidationError` (`HTTP 400`). |
| `platodoom/channels.py` | `validate_channel_id(channel_id: str) -> str`, `resolve_aspect_ratio_dimensions(raw_aspect, strict=True)` | Validates channel slug and resolves `"9:16"` (`768×1344`) / `"16:9"` (`1344×768`). |
| `platodoom/person_ortho.py` | `validate_input_image_bytes(data: bytes, filename: str, label: str) -> Dict[str, Any]` | Validates PNG/JPEG/WebP magic bytes, EXIF orientation, `>= 64×64` dims, monochrome detection. |
| `platodoom/person_ortho.py` | `synthesize_frontal_person_ortho(*, front_image_bytes, front_filename, pose="standing_neutral", api_key=None, output_dir=None, ...) -> Dict[str, Any]` | Runs Gemini frontal-ortho pipeline with single-person topology & full-color chroma gates; returns `{output_path, pose, resolution, size_bytes, output_sha256, latency_ms, attempts, ...}`. Raises `FatalGeminiAuthOrBillingError` / `TopologyValidationError`. |
| `platodoom/character_swap.py` | `inspect_video_file_with_ffprobe(file_path, filename="video.mp4", *, max_bytes=..., extract_thumbnail=True) -> Dict[str, Any]` | Validates `.mp4`/`.mov` magic bytes on disk (`<= 64 B` RAM) + runs `ffprobe` for `duration_sec`, `width`, `height`, `fps`, `has_audio`, `aspect_ratio`, `first_frame_jpeg`. |
| `platodoom/batch_queue.py` | `enqueue_website_submission_job(gcs, *, queue_kind, channel_id, submission_payload, submission_id=None) -> Dict[str, Any]` | Idempotently creates `PENDING_COMPILE` job in `queue/episodes/` or `queue/swap/` with `source="website"`, returning `{ok, created, batch_job_id, queue_kind, object_path, gcs_uri, job}`. |
| `platodoom/batch_queue.py` | `transition_compiled_job_to_queued(store, batch_job_id, *, queue_kind, compiled_manifest)` | Atomically transitions `PENDING_COMPILE` → `QUEUED` with compiled manifest attached. |
| `platodoom/batch_queue.py` | `resolve_batch_job_location(gcs, batch_job_id, *, queue_kind=None) -> Tuple[QueueKind, str]` & `list_batch_queue_jobs(gcs, ...)` | Locates a job in `queue/episodes/` or `queue/swap/` and lists FIFO positions/counts with generation-keyed LRU caching. |
| `platodoom/gemini_compiler.py` | `compile_website_custom_scene_submission(store, submission, *, channel_id=None, ...)` & `compile_website_swap_submission(store, submission, *, channel_id="character-swap", ...)` | Validates caps/duration, draws random Seed Bank scenario if blank, compiles `realism_30step` (`1` clip) or `swap_hero_30step` (`full_swap`, `sam_config.target_description`) via Gemini API. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 New Backend Module: SSH Server Mac Public Web API (`platodoom/web_api.py` + `scripts/web_api_server.py` + CLI hook)
- **Standalone `ThreadingHTTPServer` (`platodoom/web_api.py`):**
  - Completely independent of `platodoom/films.py` (`platodoom films` stays untouched on localhost).
  - Strict CORS middleware (`OPTIONS` preflight + `Access-Control-Allow-Origin` allowlist for the deployed GitHub Pages origin + `http://localhost:*` / `http://127.0.0.1:*` dev origins, rejecting disallowed origins cleanly).
  - Streaming multipart/raw upload handler using `0o600` temp files and `<= 16 MiB` RAM buffers with guaranteed `finally` cleanup.
  - Endpoints:
    - `GET /api/web/health`: Fast liveness & Gemini/GCS readiness check (used by `+ Create` to fail fast with offline banner).
    - `GET /api/web/channels` & `GET /api/web/library`: Wraps `ChannelGCSStore.list_channels`, `list_reference_files`, and `list_channel_assets`, enriching every item with `public_url` (`https://storage.googleapis.com/<bucket>/<object_path>`) so thumbnails/audio/video stream directly from GCS.
    - `POST /api/web/ortho/preview`, `GET /api/web/ortho/preview/<id>`, `POST /api/web/ortho/approve`, `POST /api/web/ortho/cancel`: Uses `person_ortho.validate_input_image_bytes` + `synthesize_frontal_person_ortho` (`<= 25 MiB` cap) and writes approved `1024×1024` PNG to `gs://<bucket>/refs/people/`.
    - `POST /api/web/upload/video`: Streams `.mp4`/`.mov` to `0o600` temp file, runs `inspect_video_file_with_ffprobe`, enforces **`duration_sec <= 15.0 + 0.1`** (`HTTP 400` if exceeded), and uploads to `gs://<bucket>/refs/videos/` with `public_url`.
    - `POST /api/web/submit/scene` & `POST /api/web/submit/swap`: Enforces all Spec 005 caps (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined; or `== 1` character, `1` video `<= 15.0s`, non-empty `target_description`), calls `enqueue_website_submission_job`, compiles via `compile_website_custom_scene_submission` / `compile_website_swap_submission` + `transition_compiled_job_to_queued` (leaving `PENDING_COMPILE` for cron sweep on transient compiler delay), and returns `batch_job_id` + `queue_position`.
    - `GET /api/web/jobs/<batch_job_id>`: Reads job state from `BatchQueueStore` / `resolve_batch_job_location` and computes live FIFO `queue_position` + `outputs` (`web_video_path`, `poster_path`) for the "Watch Video" button.
- **CLI & Runner:**
  - `scripts/web_api_server.py` (standalone runner for Cloudflare Tunnel / `launchd` on the SSH Server Mac) and optional `platodoom web-api` subcommand in `platodoom/cli.py`.

### 4.2 New Static Frontend: GitHub Pages Web App (e.g. `web/` + `.github/workflows/deploy-pages.yml`)
- **Zero Secrets:** Static HTML/CSS/ES-module JS (no API keys, no GCP service account JSON, no tokens). Configurable public GCS bucket name + public Cloudflare Tunnel API base URL.
- **Visual Identity (`docs/design_references/platodoom_ui_concept_01.jpg` & `platodoom/assets/platodoom_logo.png`):**
  - Copy `platodoom/assets/platodoom_logo.png` into static web assets so the Channels pediment header & splash state render the canonical wordmark.
  - Persistent 3-tab brushed-pewter hardware bottom dock (`[Random Feed | + Create | Channels]`) with raised dark-maroon/crimson `+ CREATE` pod and glowing cyan active LEDs.
  - Desktop nocturnal misty temple-forest outer theater backdrop; mobile `390×844` `60 fps` vertical snap-scroll with `<= 3` active `<video>` decoders mounted at once.
  - Uncropped `16:9` blurred-background video layer synchronized per slide and absent on `9:16` slides.
  - `+ Create` deck with curved CRT ortho preview viewport (`APPROVE` / `RETRY`), hardware rocker switches (`CUSTOM SCENE` / `CHARACTER SWAP`, `9:16` / `16:9`), live LCD cap counters, client-side `< 500 ms` `15.0s` video duration pre-check, required Character Swap target prompt, and live job status polling.
- **GitHub Pages Deployment:**
  - `.github/workflows/deploy-pages.yml` deploying the static `web/` directory to GitHub Pages.

### 4.3 Starter Content & Bucket Readiness
- **GCS Starter Pool (`refs/people/` & `refs/videos/`):** Ensure starter reference characters and `<= 15.0s` starter reference videos exist in the GCS bucket for first-time Character Swap visitors (Spec 005 §4.3.1), and ensure `feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`, and `refs/` are publicly readable (`allUsers` `roles/storage.objectViewer` or equivalent) for direct GCS streaming.
