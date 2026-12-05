# System Architecture, Dataflow & Execution DAG — Functional Specification 005

**Author:** `architecture-planner`  
**Run ID:** `20261205T005125-926-f9wu`  
**Target Specification:** `functional_specification_005.md` (`wayfinder/20261205T005125-926-f9wu/refined-specification.md`)  
**Codebase Map:** `wayfinder/20261205T005125-926-f9wu/codebase-map.md`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).

---

## 1. System Architecture, Hosting Topology & Dataflow

### 1.1 Three-Part Zero-Secret Hosting Topology & Trust Boundaries
Per `functional_specification_005.md` §1.1–§1.2, the `{Public TikTok-Style Website}` separates static presentation, direct media streaming, and privileged AI/GCS writes across three decoupled tiers:

```text
+-----------------------------------------------------------------------------------+
| 1. PUBLIC STATIC FRONTEND — GitHub Pages (HTTPS, Global CDN)                      |
|    `web/` (index.html, config.js, css/*, js/*, assets/platodoom_logo.png)         |
|    - ZERO secrets (0 Gemini API keys, 0 GCP service accounts, 0 bearer tokens)    |
|    - Direct public read-only GCS streaming for Feeds, Posters, Channels & Refs    |
|    - Calls SSH Server Mac API ONLY for `+ Create` actions & live job status       |
+-------------------+---------------------------------------------+-----------------+
                    | Direct HTTPS GET / Range 206                | HTTPS CORS API
                    | (Zero SSH Server Mac dependency)            | (Cloudflare Tunnel)
                    v                                             v
+---------------------------------------+   +---------------------------------------+
| 2. {GCS Single Source of Truth}       |   | 3. SSH SERVER MAC BACKEND             |
|    `gs://<bucket>/` (Proj 986841091516)|   |    `platodoom/web_api.py`             |
|    - Public READ (`allUsers` viewer)  |<--|    `scripts/web_api_server.py`        |
|      + Bucket CORS (`GET,HEAD,OPTIONS`)|   |    - Holds Gemini Key & GCS Creds     |
|    - `feeds/catalog.json`             |   |    - `ThreadPool`/Streaming uploads   |
|    - `channels/<cid>/{episodes,jobs}/`|   |      (<=16 MiB RAM, 0o600 temp files) |
|      `web_<id>.mp4`, `poster_<id>.jpg`|   |    - `person_ortho` Gemini pipeline   |
|    - `refs/{people,assets,voices,     |   |    - `ffprobe` 15.0s hard duration    |
|            videos}/`                  |   |    - `gemini_compiler` + `batch_queue`|
|    - `queue/{episodes,swap}/`         |   +-------------------+-------------------+
+-------------------+-------------------+                       |
                    ^                                           | Sweeps PENDING_COMPILE
                    | {FIFO Batch Notebook} (Colab Pro+)        | & launches Colab
                    +-------------------------------------------+
                       `platodoom/batch_orchestrator.py` + `scripts/batch_cron_orchestrator.py`
```

### 1.2 Strict Separation & Non-Coupling Invariants
1. **Zero Coupling to `platodoom/films.py` Server:** `platodoom/web_api.py` MUST run its own independent `ThreadingHTTPServer` and MUST NOT start, mutate, import routes from, or share mutable runtime state with `platodoom/films.py` (`_QuietThreadingHTTPServer` on `127.0.0.1`). Both servers converge solely through `{GCS Single Source of Truth}` (`gs://<bucket>/`) and shared domain modules (`gcs_storage.py`, `channels.py`, `person_ortho.py`, `character_swap.py`, `batch_queue.py`, `gemini_compiler.py`).
   - *Implementation note:* Because `FilmsValidationError` / `FilmsError`, `inspect_image_payload`, and `sanitize_reference_filename` currently reside in `platodoom/films.py` and are already imported by `platodoom/channels.py`, `platodoom/character_swap.py`, and `platodoom/gemini_compiler.py`, `platodoom/web_api.py` may import those pure exception/validation symbols without touching any server/GUI/Drive classes in `films.py`.
2. **Browsing Resilience (Offline SSH Server Mac Tolerance):** Both **Random Feed** (left tab) and **Channels** (right tab) fetch `https://storage.googleapis.com/<bucket>/feeds/catalog.json` and stream `web_*.mp4`, `poster_*.jpg`, and `studio_assets/platodoom_logo.png` directly from `GCS_PUBLIC_HOST` (`https://storage.googleapis.com`). If the SSH Server Mac or Cloudflare Tunnel is offline, browsing and playback continue with zero errors; only `+ Create` fails fast via `GET /api/web/health` and displays the offline notice.
3. **Zero Speed/Quality/Auth Clutter:** No sign-in/OAuth/CAPTCHA/Turnstile walls, no Fast/Turbo vs. Realism toggles, and no multi-clip count pickers. Every Custom Scene is locked to `1` clip + `realism_30step`; every Character Swap is locked to `1` character + `<= 15.0s` source video + `full_swap` + `swap_hero_30step`.

### 1.3 End-to-End Runtime Dataflows

#### Flow A — Feed Discovery, Non-Repeating Shuffle & `16:9` Blurred Playback
1. On page load, `web/js/app.js` triggers `fetchCatalog()` directly against `https://storage.googleapis.com/<bucket>/feeds/catalog.json` (bypassing browser stale cache on catalog metadata via `cache: "no-store"` or `?t=<minute_bucket>` while keeping immutable `web_*.mp4` / `poster_*.jpg` cacheable) and asynchronously runs non-blocking `checkHealth()` against `API_BASE_URL/api/web/health`.
2. `web/js/gcs-feed.js` filters `catalog.entries` strictly to `entry.hidden !== true` and validates required playback paths (`web_video_path` and `poster_path`).
3. **Random Feed (`view-feed`):** Builds a Fisher-Yates shuffled deck of all visible entries. Advancing past the end of the deck reshuffles without repeating the last-played `video_id` first on the new pass.
4. **Channels Directory & Channel Feed (`view-channels`):** Groups visible entries by `channel_id` (enriched with `catalog.channels` metadata and, when the SSH Server Mac is online, optional channel metadata from `GET /api/web/channels`, falling back gracefully to `catalog.channels` when offline so Channels remain 100% browsable offline!). Selecting a channel opens a dedicated vertical feed sorted newest-first (`created_at` descending) with a fixed top-left **"Back to Channels"** button.
5. **Virtualized `<video>` Pool (`<= 3` Active Decoders) & `16:9` Blurred Background:**
   - `FeedPlayerController` keeps at most `3` slide DOM nodes mounted with `<video>` elements (`activeIndex - 1`, `activeIndex`, `activeIndex + 1`). Slides outside `[activeIndex - 1, activeIndex + 1]` strip `<video>` `src` and call `.load()` to release hardware media decoders.
   - For `aspect_ratio === "9:16"` (or `height >= width`): renders a single `<video class="fg-video" playsinline loop preload="metadata" poster="...">` filling the vertical stage edge-to-edge.
   - For `aspect_ratio === "16:9"` (or `width > height`): renders a **dual-layer synchronized container** per slide:
     - Background layer: `<video class="bg-blur-video" muted playsinline loop aria-hidden="true">` (`object-fit: cover; filter: blur(24px) saturate(1.15) brightness(0.55); transform: scale(1.15)`) using the exact same `web_*.mp4` URL, strictly scoped to that slide element so zero stale background frames leak onto adjacent `9:16` slides.
     - Foreground layer: `<video class="fg-video fg-contain" playsinline loop poster="...">` (`object-fit: contain`) centered uncropped above the blur layer.
     - Frame sync: `bg-blur-video` mirrors `play()`/`pause()`, `playbackRate`, and seeks if `|bg.currentTime - fg.currentTime| > 0.18s` on `seeked`/`timeupdate`.
   - Unmute state (`state.isMuted`) starts muted only if browser autoplay rejects unmuted `play()`, and once unmuted by user tap, persists across all subsequent swipes.
   - Mid-session `404` / `MEDIA_ERR_SRC_NOT_SUPPORTED`: if a video was deleted in `platodoom films` mid-session, the player catches `error`, marks that `video_id` unavailable in session state, and auto-advances smoothly to the next slide.

#### Flow B — Immediate Selfie Upload + Gemini Frontal-Ortho Preview / Approve / Retry
1. Visitor selects a selfie (`PNG`/`JPEG`/`WebP`) in either Custom Scene or Character Swap mode inside `+ Create`.
2. Client validates file extension/MIME and `file.size <= 25 * 1024 * 1024` (`25 MiB`) immediately before upload.
3. Client POSTs `multipart/form-data` (`front_image`, optional `pose="standing_neutral"`) to `POST /api/web/ortho/preview`.
4. `WebApiHTTPHandler` streams the upload into an isolated `0o600` temp file using bounded `<= 16 MiB` RAM chunks (total request body cap `27 MiB`, guaranteeing `finally` unlink).
5. `WebApiService.create_ortho_preview`:
   - Calls `person_ortho.validate_input_image_bytes(...)` (raises `400` on invalid/corrupt/<64px image).
   - Calls `person_ortho.synthesize_frontal_person_ortho(..., output_dir=staged_dir)` (hard timeout envelope `<= 45s`, `max_attempts=3`, single-person topology + `#FFFFFF` + full-color chroma audit, `1024×1024` RGB PNG output).
   - Raw selfie temp file is deleted immediately (`person_ortho` deletes `raw_input_paths` and handler deletes upload temp file); **nothing is written to `refs/people/` yet**.
   - Registers the staged PNG in `WebOrthoPreviewStore` (TTL = `1200s` / max `64` staged items with oldest/expired eviction so abandoned browser tabs never leak `/tmp` disk on the SSH Server Mac).
   - Returns `{ ok: true, preview_id, preview_url: "/api/web/ortho/preview/<id>", target_filename, resolution, latency_ms }`.
6. Frontend displays `GET {API_BASE_URL}/api/web/ortho/preview/{preview_id}` inside the recessed curved CRT monitor viewport with **Approve & Use** and **Retry / Upload Different Photo** buttons:
   - **Approve & Use (`POST /api/web/ortho/approve`):** Reads staged `1024×1024` PNG from `WebOrthoPreviewStore`, uploads via `gcs.put_file_streaming("refs/people/<target_filename>", tmp_path, content_type="image/png", conflict_policy="unique_suffix", custom_metadata={"category": "people", "width": "1024", "height": "1024", "ortho_normalized": "true", "source": "website"})`, cleans up temp staging, refreshes picker state, and **auto-selects** the new `refs/people/` item in the active form (or atomically replaces `character_image` in Character Swap mode).
   - **Retry (`POST /api/web/ortho/cancel`):** Deletes the staged preview workspace cleanly, preserves all other form selections, and returns the ortho uploader to ready state.

#### Flow C — Custom Scene Creation (`1` Clip · `realism_30step` · MiniMax-H3 Caps)
1. Frontend fetches `GET /api/web/channels` and `GET /api/web/library?channel_id=<cid>`.
   - Backend wraps `ChannelGCSStore.list_channels()`, `list_reference_files(include_videos=True, include_voices=True, include_asset_subfolders=True)`, and `list_channel_assets(cid)`, enriching every returned item with `public_url = f"{GCS_PUBLIC_HOST}/{bucket}/{quoted_object_path}"`.
2. Visitor chooses:
   - Channel (`ref2va` channels, default `knightcore`). Switching channel reloads `sets` and `music` for that channel.
   - Visual references (`people` + `props`/`weapons`/`vehicles` + `sets`): UI enforces `1 <= visual_count <= 9` (disabling unchecked items at `9` with clear feedback), `0 <= voice_count <= 3`, combined voice duration `<= 15.0s` (`+0.25s` tol), and `visual_count + voice_count <= 12`.
   - Optional `music` track (`channels/<cid>/music/`).
   - Optional custom scenario text (blank = automatic random Seed Bank draw + co-star fill if needed during Gemini compilation).
   - Aspect ratio toggle: `"9:16"` (default, `768×1344`) or `"16:9"` (`1344×768`).
3. `POST /api/web/submit/scene`:
   - Backend validates `channel_id` (`validate_channel_id`), aspect ratio (`resolve_aspect_ratio_dimensions(..., strict=True)`), and reference caps (`validate_clip_reference_caps(visual_refs, voice_refs)` — returning `HTTP 400` on any violation).
   - Enforces `clip_count = 1` and `render_profile = "realism_30step"` unconditionally (ignoring any tampered client fields).
   - Calls `enqueue_website_submission_job(gcs, queue_kind="episodes", channel_id=cid, submission_payload=...)` to persist `PENDING_COMPILE` atomically in `queue/episodes/<batch_job_id>.json`.
   - Immediately attempts inline compilation via `compile_website_custom_scene_submission(ch_store, submission_payload, channel_id=cid)` + `transition_compiled_job_to_queued(ch_store, batch_job_id, queue_kind="episodes", compiled_manifest=...)`:
     - If inline compile succeeds → job transitions to `QUEUED` immediately and returns `state: "QUEUED"` + `queue_position`.
     - If inline compile hits a structural validation error (`FilmsValidationError` e.g. missing GCS asset) → transitions job to `FAILED` (`retryable=False`) and returns `HTTP 400`.
     - If inline compile hits a transient Gemini timeout / rate limit / `FatalGeminiAuthOrBillingError` → leaves job safely in `PENDING_COMPILE` (so `scripts/batch_cron_orchestrator.py` retries on sweep) and still returns `202` / `200` with `state: "PENDING_COMPILE"` and diagnostic note.

#### Flow D — Character Swap Creation (`== 1` Character · `<= 15.0s` Video Cap · Required Target Prompt · `swap_hero_30step`)
1. Starter content readiness: `refs/people/` and `refs/videos/` (`<= 15.0s` starter clips) are listed from `GET /api/web/library` so first-time visitors can run a swap immediately without uploading files.
2. **Client `<= 500 ms` Video Pre-Check (`web/js/create-deck.js`):**
   - When visitor selects an `.mp4`/`.mov` file from disk/camera roll, browser creates an offscreen `<video preload="metadata">` bound to `URL.createObjectURL(file)`, awaits `loadedmetadata` (timeout `500 ms`), immediately checks `video.duration <= 15.0` (and `> 0.5`), and revokes the object URL.
   - If `duration > 15.0s`: rejects locally with **zero bytes uploaded** (`"Videos must be 15 seconds or shorter — this clip is X.Xs"`).
3. **Authoritative Server Video Upload (`POST /api/web/upload/video`):**
   - Streams upload to `0o600` temp file (`<= 16 MiB` RAM chunks, max `250 MiB` `MAX_VIDEO_UPLOAD_FILE_BYTES`).
   - Runs `character_swap.inspect_video_file_with_ffprobe(temp_path, filename=clean_name, extract_thumbnail=False)` (`<= 1.5s` probe).
   - Independently rejects `duration_sec > 15.0 + 0.1` (`WEBSITE_SWAP_MAX_DURATION_SEC + 0.1`) with `HTTP 400` (`SWAP_DURATION_EXCEEDED`), deleting temp file in `finally`.
   - Streams valid clip to `gs://<bucket>/refs/videos/<clean_name>` with `custom_metadata` (`category="videos"`, `width`, `height`, `duration_sec`, `fps`, `aspect_ratio`, `has_audio`, `source="website"`), returning the enriched item (`object_path`, `public_url`, `duration_sec`, `aspect_ratio`, etc.).
4. **Submission (`POST /api/web/submit/swap`):**
   - Backend enforces:
     - `character_image` is present and strictly `1` character (rejects `extra_pictures` or `characters` array with `len != 1` with `HTTP 400` `SINGLE_CHARACTER_PASS_ONLY`).
     - `source_video` is present; verifies `duration_sec <= 15.1` (and probes from GCS via `compile_website_swap_submission` if `duration_sec` omitted).
     - `target_description` (stripped) is non-empty (`HTTP 400` `MISSING_SAM_TARGET_DESCRIPTION` if blank).
     - Locks `render_profile = "swap_hero_30step"`, `execution_mode = "full_swap"`, `swap_style = "meld"`.
   - Enqueues via `enqueue_website_submission_job(gcs, queue_kind="swap", channel_id="character-swap", ...)` and runs `compile_website_swap_submission` + `transition_compiled_job_to_queued` with the same graceful `PENDING_COMPILE` fallback on transient Gemini failure.

#### Flow E — Live Job Status Polling & Closed-Loop Playback
1. Confirmation screen polls `GET /api/web/jobs/<batch_job_id>` every `4s` (exponential backoff up to `12s` while queued/rendering; stops on `COMPLETED`, `FAILED`, or `CANCELLED`).
2. `WebApiService.get_job_status(batch_job_id)` resolves the job via `resolve_batch_job_location` + `list_batch_queue_jobs(gcs, queue_kind=qkind, include_completed=True)` to return:
   - `state` (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`)
   - Human stage label (`"Queued — #N in line"`, `"Preparing Prompt"`, `"Rendering in Batch"`, `"Live in Feed!"`)
   - `queue_position` (1-based FIFO position among active/queued/pending jobs in that queue) and `queued_ahead`
   - `outputs`: when `COMPLETED`, includes `video_id`, `channel_id`, `web_video_path`, `poster_path`, and resolved `public_web_video_url` / `public_poster_url` so the **"Watch Video"** button opens the newly published video immediately (and refreshes `feeds/catalog.json`).

---

## 2. Discrete Modules & Function Responsibilities

### 2.1 Backend Modules (Python — SSH Server Mac)

| Module | Status | Responsibility |
|---|---|---|
| `platodoom/web_api.py` | **New** | Standalone CORS-protected public HTTP API server (`ThreadingHTTPServer`) for `+ Create`, ortho preview/approve, `<= 15.0s` video upload, library/channel listing with `public_url`, and queue submission/status. Zero coupling to `platodoom/films.py` server. |
| `scripts/web_api_server.py` | **New** | Standalone executable entrypoint for `launchd` / Cloudflare Tunnel on the SSH Server Mac. |
| `platodoom/cli.py` | **Modify** | Add `web-api` subcommand dispatch forwarding to `platodoom.web_api.run_web_api_cli`. |
| `platodoom/gcs_storage.py` | **Reuse** (optional additive IAM check) | `FilmsGCSStore`, `GCS_PUBLIC_HOST`, `CATALOG_OBJECT_PATH`, `STUDIO_LOGO_OBJECT_PATH`, `encode_object_id`, `resolve_gcs_runtime_config`. Note: check with `storage-planner` on public-read bucket IAM helper (`ensure_public_read_iam`) if needed in `init-gcs`. |
| `platodoom/channels.py` | **Reuse** | `ChannelGCSStore`, `validate_clip_reference_caps`, `validate_channel_id`, `resolve_aspect_ratio_dimensions`. |
| `platodoom/person_ortho.py` | **Reuse** | `validate_input_image_bytes`, `synthesize_frontal_person_ortho`, `FatalGeminiAuthOrBillingError`, `TopologyValidationError`. |
| `platodoom/character_swap.py` | **Reuse** | `inspect_video_file_with_ffprobe`, `resolve_character_swap_profile`, `normalize_sam_config`. |
| `platodoom/batch_queue.py` | **Reuse** | `enqueue_website_submission_job`, `transition_compiled_job_to_queued`, `resolve_batch_job_location`, `list_batch_queue_jobs`, `validate_batch_job_id`. |
| `platodoom/gemini_compiler.py` | **Reuse** | `compile_website_custom_scene_submission`, `compile_website_swap_submission`, `resolve_compiler_gemini_api_key`. |

#### Detailed Function Contracts for `platodoom/web_api.py`
1. `resolve_web_api_config(env=None, host=None, port=None, bucket=None, allowed_origins=None) -> Dict[str, Any]`
   - **Inputs:** Optional overrides + `os.environ` (`PLATODOOM_WEB_API_HOST` default `"127.0.0.1"`, `PLATODOOM_WEB_API_PORT` default `8787`, `PLATODOOM_WEB_API_CORS_ORIGINS` comma-separated allowlist, `PLATODOOM_GCS_BUCKET`).
   - **Outputs:** `{ host: str, port: int, bucket: Optional[str], allowed_origins: List[str], max_image_bytes: int (25 MiB), max_video_bytes: int (250 MiB), max_video_duration_sec: float (15.0), video_duration_tolerance_sec: float (0.1) }`.
2. `is_origin_allowed(origin: Optional[str], allowed_origins: Sequence[str]) -> bool`
   - **Responsibility:** Strictly validates `Origin` header against configured GitHub Pages origin(s) (`https://*.github.io` or explicit configured origin) plus `http://localhost:*` / `http://127.0.0.1:*` dev origins; rejects unknown/malformed origins cleanly (`403` on non-empty disallowed `Origin` or omits `Access-Control-Allow-Origin`).
3. `stream_multipart_file_to_temp(rfile, content_type: str, content_length: int, *, max_bytes: int, chunk_size: int = 1048576) -> Tuple[Path, str, Dict[str, str], int]`
   - **Responsibility:** Incrementally parses `multipart/form-data` (streaming boundary scan in `<= 16 MiB` RAM buffers, never `rfile.read()` unbounded into RAM) and writes the uploaded file field directly to a `0o600` temp file on disk. Rejects `content_length > max_bytes + 2 MiB` or missing `Content-Length` with `413`/`400`. Caller guarantees `finally` unlink.
4. `WebOrthoPreviewStore`
   - `create_preview(*, raw_filename: str, front_image_bytes: bytes, pose: str = "standing_neutral", api_key: Optional[str] = None, generator_fn=None) -> Dict[str, Any]`
   - `get_preview_bytes(preview_id: str) -> Tuple[bytes, Dict[str, Any]]`
   - `pop_preview(preview_id: str) -> Optional[Tuple[bytes, Dict[str, Any]]]`
   - `discard_preview(preview_id: str) -> bool`
   - `sweep_expired(now_monotonic: Optional[float] = None) -> int` (evicts previews older than `1200s` or above `64` active slots, deleting temp dirs).
5. `enrich_public_gcs_item(item: Mapping[str, Any], bucket: str) -> Dict[str, Any]`
   - **Responsibility:** Computes `public_url = f"{GCS_PUBLIC_HOST}/{bucket}/{urllib.parse.quote(object_path, safe='/')}"`. For `media_kind == "image"`, sets `public_thumbnail_url = public_url`. For `media_kind in ("video", "audio")`, sets `public_media_url = public_url` (never overwriting `public_thumbnail_url` with an `.mp4` URL).
6. `WebApiService`
   - `get_health() -> Dict[str, Any]`: Checks GCS bucket config (`head_object(CATALOG_OBJECT_PATH)` or fast config check) and Gemini API key presence (`resolve_compiler_gemini_api_key`). Returns `{ ok: True, status: "ready" | "degraded", bucket, gcs_configured, gemini_configured, max_swap_video_sec: 15.0, timestamp }`.
   - `list_channels() -> Dict[str, Any]`: Calls `ChannelGCSStore.list_channels()` and attaches catalog counts/representative `public_poster_url` from `read_catalog()`.
   - `get_library(channel_id: Optional[str] = None) -> Dict[str, Any]`: Calls `ChannelGCSStore.list_reference_files(include_videos=True, include_voices=True, include_asset_subfolders=True)` + optional `ChannelGCSStore.list_channel_assets(cid)` for `sets` and `music`, enriches every item via `enrich_public_gcs_item`, and returns `{ ok, bucket, channel_id, people, assets: { props, weapons, vehicles }, sets, voices, music, videos }`.
   - `create_ortho_preview(...)` / `get_ortho_preview(preview_id)` / `approve_ortho_preview(preview_id, filename=None)` / `cancel_ortho_preview(preview_id)`.
   - `upload_swap_video(temp_path: Path, filename: str, file_size: int) -> Dict[str, Any]`: Runs `inspect_video_file_with_ffprobe(temp_path, filename=clean_name, extract_thumbnail=False)`, enforces `duration_sec <= 15.0 + 0.1` (`400` `SWAP_DURATION_EXCEEDED`), uploads to `gs://<bucket>/refs/videos/<clean_name>`, returns enriched item with `public_url`.
   - `submit_custom_scene(payload: Mapping[str, Any]) -> Dict[str, Any]`: Validates `1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined, forces `clip_count=1` and `render_profile="realism_30step"`, calls `enqueue_website_submission_job`, attempts inline `compile_website_custom_scene_submission` + `transition_compiled_job_to_queued`, computes initial `queue_position`, returns job summary.
   - `submit_character_swap(payload: Mapping[str, Any]) -> Dict[str, Any]`: Validates strictly `1` `character_image`, `1` `source_video` (`<= 15.1s`), non-empty `target_description`, forces `swap_hero_30step` + `full_swap`, calls `enqueue_website_submission_job`, attempts inline `compile_website_swap_submission` + `transition_compiled_job_to_queued`, returns job summary.
   - `get_job_status(batch_job_id: str) -> Dict[str, Any]`: Resolves job via `resolve_batch_job_location`, hydrates queue order via `list_batch_queue_jobs`, computes `queue_position`, `status_label`, and `outputs` with `public_web_video_url` & `public_poster_url`.

#### HTTP Endpoint Contract (`platodoom/web_api.py`)
- `OPTIONS /api/web/*` → CORS preflight (`204 No Content`, strict origin allowlist).
- `GET /api/web/health` → `200 OK` `{ ok, status, gcs_configured, gemini_configured, bucket }`.
- `GET /api/web/channels` → `200 OK` `{ ok, channels: [...] }`.
- `GET /api/web/library?channel_id=<cid>` → `200 OK` `{ ok, people, assets, sets, voices, music, videos }`.
- `POST /api/web/ortho/preview` (`multipart/form-data`: `front_image`) → `200 OK` `{ ok, preview_id, preview_url, target_filename, resolution, latency_ms }`.
- `GET /api/web/ortho/preview/<preview_id>` → `200 OK` `image/png` (`Cache-Control: no-store`).
- `POST /api/web/ortho/approve` (`application/json`: `{ preview_id, filename? }`) → `200 OK` `{ ok, approved: true, item: { object_path, public_url, ... } }`.
- `POST /api/web/ortho/cancel` (`application/json`: `{ preview_id }`) → `200 OK` `{ ok, cancelled: true, discarded }`.
- `POST /api/web/upload/video` (`multipart/form-data`: `video`) → `200 OK` `{ ok, item: { object_path, public_url, duration_sec, aspect_ratio, ... } }` (or `400` `SWAP_DURATION_EXCEEDED`).
- `POST /api/web/submit/scene` (`application/json`) → `200 OK` / `202 Accepted` `{ ok, batch_job_id, queue_kind: "episodes", state, queue_position, job }`.
- `POST /api/web/submit/swap` (`application/json`) → `200 OK` / `202 Accepted` `{ ok, batch_job_id, queue_kind: "swap", state, queue_position, job }`.
- `GET /api/web/jobs/<batch_job_id>` → `200 OK` `{ ok, batch_job_id, queue_kind, state, status_label, queue_position, queued_ahead, outputs, error }`.

---

### 2.2 Static Frontend Modules (`web/` on GitHub Pages)

Zero build step required (pure static HTML5 + modular CSS + ES2020 modules) so initial FCP stays well under `<= 2.0s` on 4G mobile and `.github/workflows/deploy-pages.yml` deploys `web/` directly with zero bundler secrets.

| File | Responsibility & Exports |
|---|---|
| `web/index.html` | Root HTML document, responsive meta tags, loads `web/css/*` and `type="module"` `web/js/app.js`; hosts `[Random Feed | + Create | Channels]` dock, theater backdrop, and 3 primary view containers. |
| `web/config.js` | Exports `resolvePublicConfig()` returning `{ gcsBucket, gcsPublicHost, apiBaseUrl }` (zero secrets; reads `<meta>` or `window.__PLATODOOM_PUBLIC_CONFIG__` or query override for dev). |
| `web/assets/platodoom_logo.png` | Byte-exact copy of `platodoom/assets/platodoom_logo.png` for Channels pediment & splash branding. |
| `web/css/tokens.css`, `shell.css`, `feed.css`, `create.css`, `channels.css` | Visual system tokens & component styles (brushed pewter Y2K dock, crimson `+ CREATE` pod, Greco-Roman stone/columns, CRT preview frame, media-cartridge channel cards, `9:16` / `16:9` dual-layer video blur). |
| `web/js/state.js` | Reactive store (`createStore`, `getState`, `setState`, `subscribe`) tracking `activeTab`, `catalog`, `shuffleDeck`, `activeChannelId`, `muted`, `backendHealth`, `createMode`, `orthoState`, `sceneDraft`, `swapDraft`, `activeJob`. |
| `web/js/gcs-feed.js` | `fetchPublicCatalog(config)` → filters `hidden !== true`; `buildShuffledDeck(entries, avoidFirstId)` → non-repeating Fisher-Yates cycle; `buildChannelDirectory(catalog)` → channel cards with counts & representative `posterUrl`; `resolvePublicObjectUrl(config, objectPath)`. |
| `web/js/api-client.js` | `createApiClient(config)` → `checkHealth()`, `fetchChannels()`, `fetchLibrary(channelId)`, `uploadOrthoPreview(file)`, `approveOrthoPreview(previewId)`, `cancelOrthoPreview(previewId)`, `uploadSwapVideo(file)`, `submitCustomScene(payload)`, `submitCharacterSwap(payload)`, `pollJobStatus(batchJobId)`. |
| `web/js/player.js` | `FeedPlayerController(containerEl, opts)`: manages virtualized `<= 3` mounted `<video>` slides, touch swipe / wheel / `ArrowUp`/`ArrowDown` snap navigation, `16:9` dual-video blur synchronization, `poster_*.jpg` pre-frame display, tap-to-pause, persisted mute state, share link copy, and `404` broken-video auto-skip. |
| `web/js/create-deck.js` | `CreateDeckController(rootEl, apiClient, store)`: backend health gate + offline notice, Custom Scene vs Character Swap rocker switch, `9:16` vs `16:9` rocker switch, selfie upload + CRT ortho preview (`APPROVE` / `RETRY`), library picker with hard MiniMax-H3 cap enforcement (`1..9` visual, `0..3` voice `<= 15s`, `<= 12` total), `<video>` local `<= 500 ms` `15.0s` duration pre-check (`probeVideoFileDuration(file)`), single-character swap replacement, required `target_description` validation, submission & live polling panel. |
| `web/js/channels-view.js` | `ChannelsViewController(rootEl, store, onOpenChannel)`: renders pediment header (`platodoom_logo.png`), collectible channel cartridge grid, and launches Channel Vertical Feed with fixed top-left `"Back to Channels"` button. |
| `web/js/app.js` | Bootstraps `state`, `gcs-feed`, `api-client`, `player`, `create-deck`, `channels-view`, deep-link query restoration (`?v=` / `?ch=`), and bottom dock tab switching (pausing active feed videos whenever switching to `+ Create` or Channels directory). |
| `.github/workflows/deploy-pages.yml` | GitHub Actions workflow (`actions/configure-pages`, `actions/upload-pages-artifact` on `path: web`, `actions/deploy-pages`). |

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph
```text
web/js/app.js
 ├── web/config.js
 ├── web/js/state.js
 ├── web/js/gcs-feed.js ----------> GCS Public HTTPS (`feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`)
 ├── web/js/player.js ------------> GCS Public HTTPS (Direct Range 206 media)
 ├── web/js/channels-view.js -----> web/js/player.js + web/js/gcs-feed.js
 └── web/js/create-deck.js -------> web/js/api-client.js
                                         | (HTTPS over Cloudflare Tunnel)
                                         v
scripts/web_api_server.py & platodoom/cli.py (`web-api`)
 └── platodoom/web_api.py
      ├── platodoom/gcs_storage.py      (`FilmsGCSStore`, `GCS_PUBLIC_HOST`)
      ├── platodoom/channels.py         (`ChannelGCSStore`, `validate_clip_reference_caps`, `validate_channel_id`, `resolve_aspect_ratio_dimensions`)
      ├── platodoom/person_ortho.py     (`validate_input_image_bytes`, `synthesize_frontal_person_ortho`)
      ├── platodoom/character_swap.py   (`inspect_video_file_with_ffprobe`)
      ├── platodoom/batch_queue.py      (`enqueue_website_submission_job`, `transition_compiled_job_to_queued`, `resolve_batch_job_location`, `list_batch_queue_jobs`)
      └── platodoom/gemini_compiler.py  (`compile_website_custom_scene_submission`, `compile_website_swap_submission`)
```

### 3.2 Implementation & Verification Execution DAG (Parallel vs. Sequential)

```text
STAGE 0 (Sequential Gate — Storage & Bucket Readiness):
  [T0] Verify/configure GCS bucket public-read (`allUsers` objectViewer) + CORS + starter `refs/people/` & <=15s `refs/videos/`
        |
        +-----------------------------------+-----------------------------------+
        | (Parallel Track A: Backend)       | (Parallel Track B: Visual/CSS)    | (Parallel Track C: Frontend Core)
        v                                   v                                   v
  [T1a] Implement `platodoom/web_api.py`  [T1b] Copy `platodoom_logo.png` to   [T1c] Implement `web/config.js`,
        (CORS, streaming multipart,             `web/assets/` & build CSS            `web/js/state.js`, `web/js/gcs-feed.js`,
         WebOrthoPreviewStore,                  design tokens/skins (`web/css/*`)    `web/js/api-client.js`
         WebApiService, HTTPServer)             + `web/index.html` shell
        |                                   |                                   |
        v                                   |                                   v
  [T2a] Add `scripts/web_api_server.py`     |                             [T2c] Implement `web/js/player.js`
        & `platodoom web-api` in `cli.py`   |                                   (<=3 videos, 16:9 blur sync, shuffle)
        |                                   |                                   + `web/js/channels-view.js`
        |                                   |                                   + `web/js/create-deck.js`
        +-----------------+-----------------+-----------------------------------+
                          |
                          v (Sequential Integration Gate)
  [T3] Wire `web/js/app.js` + `.github/workflows/deploy-pages.yml`
       (Configure public GCS bucket & Cloudflare Tunnel base URL in `web/config.js`)
                          |
                          v (Sequential Verification Gate)
  [T4] Live End-to-End Runtime Verification:
       - Backend unit + integration tests (`platodoom/web_api.py`: CORS, 400 caps, >15s ffprobe reject, ortho preview/approve/cancel, submit scene/swap, job poll)
       - Browser Playwright verification at `390x844` & `1440x900` against live `web/` + live `web_api.py` + real GCS + real Gemini:
         * Zero secrets in `web/` bundle
         * Offline backend resilience (Random Feed & Channels play; `+ Create` shows offline banner)
         * `16:9` blurred-bg vs `9:16` full-bleed transitions & `<=3` mounted `<video>` nodes
         * `<500ms` client `>15s` video rejection + server `HTTP 400` enforcement
         * Real selfie ortho -> approve -> Custom Scene & Character Swap -> Spec 004 batch drain -> live playable video in Feed
```

### 3.3 Runtime Request Execution DAGs (Hot Paths)

#### Runtime DAG 1: Initial Page Boot (Target: `<= 2.0s` FCP, `<= 500ms` Catalog)
- **Parallel at `t=0`:**
  - `fetchPublicCatalog()` → `GET https://storage.googleapis.com/<bucket>/feeds/catalog.json` (`<= 500ms`, zero Mac dependency)
  - `checkHealth()` → `GET <API_BASE_URL>/api/web/health` (non-blocking; `3s` timeout; updates `backendHealth` store without delaying feed render)
- **Sequential after `fetchPublicCatalog` resolves:**
  - Filter `hidden !== true` → `buildShuffledDeck()` → mount `[0, 1]` slides → render `poster_0.jpg` (`<= 250ms`) + start `web_0.mp4` range `206` playback (`<= 1.5s`).

#### Runtime DAG 2: Character Swap Video Upload (`<= 500ms` Client Gate → `<= 1.5s` Server Probe)
- **Sequential Gate 1 (Browser):** File selected → `probeVideoFileDuration(file)` (`<= 500ms`) → if `duration > 15.0s`, halt immediately (`0` bytes sent).
- **Sequential Gate 2 (SSH Server Mac):** `POST /api/web/upload/video` → `stream_multipart_file_to_temp()` (`0o600`, `<= 16 MiB` RAM) → `inspect_video_file_with_ffprobe(..., extract_thumbnail=False)` → if `duration_sec > 15.1`, return `HTTP 400` and unlink temp file → else `gcs.put_file_streaming("refs/videos/...")` → unlink temp file in `finally` → return `{ ok, item }` with `public_url`.

#### Runtime DAG 3: Submission → Gemini Compile → Spec 004 Batch Drain
- **Sequential Gate 1 (Request):** Validate caps/invariants → `enqueue_website_submission_job` (`PENDING_COMPILE` written to GCS `queue/{episodes,swap}/<id>.json`).
- **Sequential Gate 2 (Inline Compile with Cron Fallback):** `compile_website_*_submission` (`<= 45s` timeout) → `transition_compiled_job_to_queued` (`QUEUED`). If Gemini temporarily fails/times out, job remains `PENDING_COMPILE` for `scripts/batch_cron_orchestrator.py` sweep.
- **Asynchronous Closed Loop:** `batch_orchestrator.py` wakes/boots Colab `{FIFO Batch Notebook}` → renders `realism_30step` / `swap_hero_30step` → runs `{Web Delivery Packaging}` (`web_*.mp4`, `poster_*.jpg`, `video_meta.json`, atomic `feeds/catalog.json` CAS update) → `complete_batch_job` (`COMPLETED`) → frontend poll detects `COMPLETED` and enables **"Watch Video"**.
