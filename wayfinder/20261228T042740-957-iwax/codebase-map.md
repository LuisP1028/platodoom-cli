# Codebase & Dataflow Map — FS-044 Part 6 of 6 (Domain 6 Local `platodoom films` Studio HTTP API, Unified Cross-Channel Batch Backlog Control Surface & Episode Studio Clip Card Voice/Dialogue UI Declutter)

**Run ID:** `20261228T042740-957-iwax`  
**Branch:** `agent/codebase-mapper-20261228T042740-957-iwax`  
**Scope Authority:** `functional_specification_044.md` (`§7.1` Studio authoring & history enqueue UX, `§7.2` Unified Cross-Channel Batch Backlog Control Surface, `§7.4` Episode Studio Clip Card Voice & Dialogue UI Declutter, `§8` Studio scale/poll/enqueue budgets, `§9` `EC-01..EC-04`, `EC-09..EC-11`, `EC-13..EC-16`, `§10` `#8`, `#9` UI controls, `#10` Playwright E2E) + Blackboard seq `#1` Scope Override.  
**Domain Glossary:** Strictly aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

> **STRICT PART 1–5 BOUNDARY LOCK (DO NOT VIOLATE):**
> - **IN SCOPE for Part 6 edits:** `platodoom/films.py`, new Part 6 verification suite (`tests/test_fs044_part6_studio_batch_backlog_and_declutter_ui.py`), and targeted test alignment in `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (line 1801 where FS-044 §7.4 / EC-15 supersedes FS-043's disabled `+ Attach Voice` button with complete hiding).
> - **READ-ONLY / DO NOT RE-ARCHITECT:** `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/channels.py`, `platodoom/gcs_storage.py`, `notebooks/*.ipynb`.
> - **OUT OF SCOPE / DO NOT TOUCH:** `curation/`, `scripts/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Entry Points & Runtime Configuration
- **`platodoom/films.py` (`31,040` lines):** Monolithic single-file local Studio HTTP server (`FilmsLocalServer`, `_QuietThreadingHTTPServer`), embedded HTML/CSS/single-`<script>` Studio frontend (`_render_studio_html(csrf_token, port)`), GCS media streaming (`/api/files/<id>/media`), and CLI/REPL launcher (`launch_films_studio`, `run_films_cli`).
  - **Security & Auth Model:** Loopback-only (`127.0.0.1`), `Host`/`Origin` verification, HttpOnly session cookie minted via `/launch?token=<bootstrap_token>`, `X-Platodoom-CSRF` header required on all mutating (`POST`/`PUT`/`PATCH`/`DELETE`) calls via JS `apiFetch()`.
  - **Deep-Link Launch URLs:** `FilmsLocalServer.build_launch_url(workspace=..., channel_id=...)` (`platodoom/films.py:26714–26728`), `/launch` redirect (`platodoom/films.py:26982–27012`), `/auth/callback` redirect (`platodoom/films.py:27015–27041`), and startup JS URL parsing (`platodoom/films.py:25084–25140`). Currently supports `refs`/`library`, `channels`/`knightcore`, `image`, and `voice` — **does NOT yet recognize `batch`/`backlog`**.
  - **Exception Handling:** `_dispatch` (`platodoom/films.py:30352–30363`) catches `FilmsError` AND any exception implementing `.to_payload()` + `.status_code` — which automatically covers `GCSStorageError` (`platodoom/gcs_storage.py:175–205`) and its subclass `BatchQueueError` (`platodoom/batch_queue.py:109`).
- **Merged Part 5 Backend Modules (Read-Only Dependencies to Reuse Directly):**
  - `platodoom/batch_queue.py` (`3,661` lines): Canonical GCS FIFO batch queue engine with 25-key covering metadata (`bj_*`, `< 650 B`), atomic duplicate protection, global FIFO ordering, status/channel filters, asset-revalidated retry, and cancel.
  - `platodoom/films_colab.py` (`7,852` lines): Conditional Colab batch launcher, single-supervisor mutex + POSIX `fcntl.flock`, continuous multi-session Auto-Continue supervisor, live Auto-Continue toggle, 3-strike zero-progress circuit breaker (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`), and live GCS-overlaid telemetry.
  - `platodoom/channels.py` (`13,115` lines): `ChannelGCSStore.publish_episode_manifest()` (`platodoom/channels.py:12434–12516`) automatically runs `ensure_episode_dialogue_tracks_assembled()` + `validate_episode_manifest(..., require_assembled_dialogue=True)` + `validate_episode_assets_on_gcs()` before writing `episode.json`.
- **Verified Local Verification Tooling:**
  - Node.js V8 syntax check: `/opt/homebrew/bin/node` (`v24.9.0`) supports `node --check`.
  - Playwright Headless Chromium: `/opt/anaconda3/bin/python3` has `playwright` installed (`sync_playwright` verified importable).

### 1.2 Current Studio Workspace & DOM Architecture (`platodoom/films.py`)
- **Top-Level Workspace Navigation Bar (`platodoom/films.py:6338–6348`):**
  - `<nav class="workspace-bar" aria-label="Studio Workspace Mode">` -> `<div class="ws-tabs" role="tablist">`:
    1. `#wsTabRefs` (`data-ws="refs"`) -> `#referenceLibraryView` (`line 6388`)
    2. `#wsTabKnightcore` (`data-ws="knightcore"`) -> `#knightcoreChannelView` (`line 6602`)
    3. `#wsTabImageStudio` (`data-ws="image"`) -> `#imageStudioView` (`line 7468`)
    4. `#wsTabVoiceStudio` (`data-ws="voice"`) -> `#voiceStudioView` (`line 7715`)
    - Closing `</main>` at `line 8100`.
    - Workspace switching controller: `setStudioWorkspace(mode)` (`lines 11837–11879`), click listeners (`lines 18269–18276`).
  - **Current Status of Batch UI:** Completely absent from Studio HTML/JS (earlier Spec-004 batch panel chrome was intentionally retired in FS-034; only `/api/batch/*` HTTP routes remained in Python).

---

## 2. End-to-End Dataflow & Storage

### 2.1 Storage Topology (`{GCS Single Source of Truth}`)
- **Episode Manifests & Assets:** `gs://<bucket>/channels/<channel_id>/episodes/<episode_id>/episode.json` (+ `dialogue_clip_<NN>_master_48k.wav`, `dialogue_clip_<NN>_guide_32k.wav`, `web_<episode_id>.mp4`, `poster_<episode_id>.jpg`, `master_<episode_id>.mp4`, `video_meta.json`).
- **Cross-Channel Episode FIFO Queue:** `gs://<bucket>/queue/episodes/<batch_job_id>.json` (studio) and `gs://<bucket>/platodoomsocial/queue/<batch_job_id>.json` (website/social), isolated from cold archives (`archive/<YYYY-MM>/`) via `delimiter="/"`.
- **Covering Metadata Index (`bj_*`):** Every queue object writes 25 inline GCS metadata keys (`bj_state`, `bj_queued_at`, `bj_channel`, `bj_target`, `bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title`, `bj_done_clips`, `bj_act_clip`, `bj_profile`, `bj_error_code`, etc.), allowing demand checks and progress snapshots in `0` media GETs and generation-keyed LRU caching (`_JOB_DOC_CACHE`) in `list_batch_queue_jobs()`.
- **Local Supervisor State:** In-process thread-safe singleton `_BATCH_AUTORUN_STATE` in `platodoom/films_colab.py` guarded by `_BATCH_AUTORUN_LOCK`, `_BATCH_LAUNCH_MUTEX`, and cross-process advisory POSIX `fcntl.flock` under `<PLATODOOM_HOME>/locks/batch_supervisor_<queue_kind>.lock`.

### 2.2 Current vs. Required Runtime Dataflows

1. **Episode Authoring -> Publish & Add to Batch Queue (`§7.1`):**
   - **Browser (`films.py`):** Operator authors clips in `#knightcoreChannelView` (`Custom Clip Builder` or `Seed Bank Montage`), attaches Voice Studio dialogue lines (optionally leaving them dirty/unassembled), sets profile/aspect/metadata, and clicks **Publish & Add to Batch Queue**.
   - **JS Preflight Sync:** Mirrors `kcPublishBtn` / `launchKcColabRun` (`syncDraftPromptsForProfile`, `syncKcDraftAssetsAndMusic`, `syncKcDraftDialogueMode`, `syncKcDraftMetadata`, watermark config) — strips `r34l1sm` on `voice_studio_locked` clips (`line 11974–11977`).
   - **HTTP API (`POST /api/channels/<cid>/batch/enqueue` or `POST /api/batch/enqueue`):**
     - Calls `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio", on_duplicate=...)`.
     - Inside `enqueue_studio_episode_job` (`batch_queue.py:1408–1640`):
       1. Acquires per-`(bucket, "episodes", cid, ep_id)` lock & checks `find_active_duplicate_job` BEFORE calling `publish_episode_manifest` -> if already `QUEUED`/`CLAIMED`/`RENDERING`/`POST_PROCESSING`, returns idempotently (`already_queued=True`, `duplicate=True`, existing `queue_position`, `0` GCS writes).
       2. Calls `ChannelGCSStore.publish_episode_manifest(cid, ep_manifest)` -> automatically assembles any dirty `voice_studio_locked` clip dialogue tracks into exact-sample 48 kHz master + 32 kHz guide WAVs via FFmpeg (`ensure_episode_dialogue_tracks_assembled`), validates `require_assembled_dialogue=True` (failing fast on `DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, etc.), validates all GCS assets (`MISSING_ASSET`, `DIALOGUE_AUDIO_MISSING`), writes `episode.json`, and syncs watermark logo.
       3. Atomically writes `queue/episodes/<batch_job_id>.json` (`ifGenerationMatch=0`) with 25-key covering metadata, reconciles concurrent cross-process races, and computes true 1-indexed global `queue_position` across all channels.
   - **Studio UI Response:** Displays non-blocking confirmation toast (`Queued #N in Batch Backlog — <channel_id>` or `Already in Batch Backlog (#N, <STATE>) — <channel_id>`) with quick link to open Batch Backlog, updates global top-nav badge count immediately, refreshes channel episode history, and keeps operator in Episode Studio ready for the next draft or channel switch.

2. **Published Episode History -> One-Click Enqueue (`§7.1 #4`):**
   - **Browser (`renderKcEpisodes`, `films.py:14926–15129`):** Clicking **Add to Batch Queue** on an episode row posts `{ episode_id: ep.episode_id }` to `POST /api/channels/<cid>/batch/enqueue` (WITHOUT overriding `render_profile` so the published manifest's profile & dialogue lock stay intact).
   - **Server (`films.py:28840–28850`):** Loads `channels/<cid>/episodes/<episode_id>/episode.json` from GCS (404 `EPISODE_NOT_FOUND` if missing), then runs `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio")` with full duplicate protection and pre-enqueue asset validation.

3. **Unified Cross-Channel Batch Backlog Control Surface (`§7.2`):**
   - **Global Badge Polling:** Lightweight background poll of `GET /api/batch/status?queue_kind=episodes` (or `/api/batch/queue` when Batch Backlog view is open) updates the persistent top-nav badge (`queued + running` across all channels) on Studio boot and after every enqueue/cancel/retry/launch/stop action.
   - **Backlog Listing & Filtering:** `GET /api/batch/queue?queue_kind=episodes&status=<active|failed|completed|all>&channel_id=<all|cid>&limit=200` returns:
     - Unfiltered cross-channel `counts` (`queued_count`, `active_leased_count`, `failed_count`, `completed_count`, `cancelled_count`, `eligible_gpu_count`) for the Summary Bar.
     - Filtered `episodes` array preserving true global `queue_position` (`#1..#K`) across all channels, enriched with `outputs` local playable URLs (`/api/files/<encode_object_id(path)>/media`) and GCS console links for `COMPLETED` items.
     - Distinct `channels` list for the channel filter dropdown.
     - Live `batch_autorun` supervisor status overlaid with live GCS active job progress (`get_batch_colab_autorun_status(gcs=gcs)`), including `remote_active_job` when Studio restarts mid-drain (`EC-13`).
     - Graceful degradation on transient GCS read errors: returns live `batch_autorun` + visible `gcs_warning` without resetting supervisor state (`§8`).
   - **Execution Controls:**
     - **Start Backlog Auto-Run:** `POST /api/batch/launch` `{ mode: "autorun", queue_kind: "episodes", auto_continue: <bool> }`.
     - **Auto-Continue Across Sessions Until Empty Toggle:** Updates client state AND sends `POST /api/batch/auto-continue` `{ auto_continue: <bool>, queue_kind: "episodes" }` when supervisor is active/cooling down so disarming wakes `COOLDOWN` immediately (`< 50 ms`).
     - **Open Batch Notebook in Colab (Manual Mode):** Synchronously opens `about:blank` tab inside click gesture, posts `POST /api/batch/launch` `{ mode: "open_tab", queue_kind: "episodes" }`, hands off via `openColabTabWithFallback()`, and prompts Google Drive connect on `DRIVE_AUTH_REQUIRED`.
     - **Stop Backlog Runner:** `POST /api/batch/stop` `{ queue_kind: "episodes" }` immediately disarms Auto-Continue and transitions supervisor to `STOPPED_BY_USER`.
     - **Per-Item Cancel / Retry:** `POST /api/batch/jobs/<batch_job_id>/cancel` (`QUEUED`/active items) and `POST /api/batch/jobs/<batch_job_id>/retry` (`FAILED`/`CANCELLED` items).

4. **Episode Studio Clip Card Voice/Dialogue UI (`§7.4`):**
   - **Single Primary Panel:** `renderClipDialogueTrackEditorJS()` (`films.py:16017–16725`) renders `details[data-clip-dialogue-editor="<n>"]` (`Dialogue Track (Voice Studio)`).
   - **When `isClipDialogueLocked === true` (`>= 1` Voice Studio dialogue line attached):**
     - Legacy `+ Attach Voice` button (`lines 17308–17321`) AND bottom legacy `Attach Voice & Re-Compact` bar (`lines 17386–17486`) are **completely hidden / omitted** from the clip card (`EC-15`), and `kcState.attachingVoiceClipIndex` is cleared.
     - Redundant locked-state status chips are eliminated so only the single canonical `Audio-Guided Dialogue Lock Active` badge (`data-audio-guided-lock-badge="<n>"`) appears in the Dialogue Track header (while preserving error chips if `dialogueLockErrors.length > 0`).
   - **When `isClipDialogueLocked === false` (`0` Voice Studio dialogue lines attached):**
     - Legacy `<Audio 1..3>` voice-timbre controls (`+ Attach Voice` / voice selector + `Attach Voice & Re-Compact`) are moved inside a single discreet, collapsed-by-default `<details>` disclosure (`Legacy Timbre Reference (Advanced)`), never occupying top-level button or bar real estate (`EC-16`).
   - **Preserved Controls:** Compact per-character `Voice:` dropdown (`createInlineCharVoiceBadgeJS`), single-row Dialogue Track add toolbar (`Speaker` -> `Voice` -> `Pick Existing Take` / `Generate Line Inline`), **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and verbatim prompt sync.

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 3.1 `platodoom/batch_queue.py` (Merged Part 5 — Reuse Directly, Do Not Edit)
| Function | Location | Exact Signature | Key Return Fields / Behavior |
|---|---|---|---|
| `enqueue_studio_episode_job` | `platodoom/batch_queue.py:1408` | `(store, channel_id, manifest, *, source="studio", batch_job_id=None, max_transient_retries=2, on_duplicate="return") -> Dict[str, Any]` | Validates & publishes manifest (auto-assembling dirty Voice Studio dialogue tracks + checking GCS assets fail-fast), duplicate-guards active `(channel_id, episode_id)`, returns `{ ok, already_queued, duplicate, batch_job_id, queue_kind, state, object_path, gcs_uri, generation, channel_id, episode_id, manifest_object_path, queue_position, fifo_position, message, job }`. Raises `BatchQueueError("DUPLICATE_ACTIVE_JOB", status_code=409)` only if `on_duplicate="raise"`. |
| `list_batch_queue_jobs` | `platodoom/batch_queue.py:1266` | `(gcs, *, queue_kind=None, include_completed=True, limit=200, now_epoch=None, queue_scope="all", status_filter=None, channel_id=None) -> Dict[str, Any]` | `status_filter` in `{"all","active","queued","running","failed","completed","cancelled","terminal"}` (invalid raises `BatchQueueError("INVALID_STATUS_FILTER", 400)`). Computes unfiltered global `counts` and 1-indexed `queue_position`/`fifo_position` BEFORE filtering. Returns `{ ok, queue_scope, elapsed_ms, episodes, swap, counts, channels, filters, any_pending_compile, any_gpu_demand }`. |
| `inspect_queues_demand` | `platodoom/batch_queue.py:1016` | `(gcs, *, now_epoch=None, queue_scope="all") -> Dict[str, Any]` | Zero `get_json` reads (covering metadata scan). Returns `{ ok, queue_scope, elapsed_ms, episodes: {...counts}, swap: {...counts}, any_pending_compile, any_gpu_demand }`. |
| `cancel_batch_job` | `platodoom/batch_queue.py:3211` | `(gcs, batch_job_id, *, queue_kind=None) -> Dict[str, Any]` | CAS-transitions non-terminal job to `CANCELLED`, clears lease. Raises `404` if missing, `409 CANNOT_CANCEL_COMPLETED_JOB` if already completed. Returns `{ ok, batch_job_id, queue_kind, object_path, generation, job }`. |
| `retry_batch_job` | `platodoom/batch_queue.py:3260` | `(gcs, batch_job_id, *, queue_kind=None, reset_checkpoints=False, channel_store=None, validate_assets=True) -> Dict[str, Any]` | Guards against active duplicate (`409 DUPLICATE_ACTIVE_JOB`), re-validates all episode GCS assets (`validate_episode_assets_on_gcs`), resets attempts/error/cancel, returns `{ ok, batch_job_id, queue_kind, object_path, generation, queue_position, fifo_position, job }`. |

### 3.2 `platodoom/films_colab.py` (Merged Part 5 — Reuse Directly, Do Not Edit)
| Function | Location | Exact Signature | Key Return Fields / Behavior |
|---|---|---|---|
| `launch_conditional_batch_on_colab` | `platodoom/films_colab.py:5002` | `(store, *, mode="autorun", queue_filter=None, headless=False, config=None, repo_dir=None, env=None, worker_fn=None, drive_sync_fn=None, auto_continue=False, cooldown_sec=None, max_zero_progress_sessions=None, cooldown_wait_fn=None) -> Dict[str, Any]` | Empty-queue returns `{ ok: True, noop: True, remote_active, launched: [], message, demand, batch_autorun }` with `0` launches. Duplicate active start returns `{ ok: True, already_running: True, batch_autorun }` idempotently. Active autorun returns `{ ok: True, mode: "autorun", noop: False, already_running: False, auto_continue, cooldown_sec, execution_plan, launched, staged, colab_url, download_url, demand, message, batch_autorun }`. |
| `get_batch_colab_autorun_status` | `platodoom/films_colab.py:3131` | `(*, gcs=None) -> Dict[str, Any]` | Returns deep snapshot with `active`, `state`, `supervisor_state` (`IDLE`, `LAUNCHING_SESSION`, `DRAINING_ACTIVE`, `COOLDOWN`, `COMPLETED_EMPTY`, `PAUSED_BACKLOG_REMAINING`, `STOPPED_BY_USER`, `HALTED_CIRCUIT_OPEN`), `auto_continue`, `session_number`, `session_started_at`, `session_elapsed_sec`, `session_soft_limit_sec` (`36000`), `episodes_completed_this_run`, `cumulative_episodes_completed`, `clips_rendered_this_run`, `cumulative_clips_rendered`, `consecutive_zero_progress`, `max_zero_progress_sessions` (`3`), `circuit_open`, `circuit_breaker_open`, `circuit_reason`, `circuit_breaker_code`, `last_failures`, `last_failure_causes`, `cooldown_sec`, `cooldown_remaining_sec`, `next_launch_at`, `active_channel_id`, `active_episode_id`, `active_clip_index`, `active_clip_total`, `remote_active_job` (when `gcs` passed and remote worker active), `workers`. |
| `set_batch_colab_auto_continue` | `platodoom/films_colab.py:3192` | `(enabled, *, queue_kind=None) -> Dict[str, Any]` | Atomically arms/disarms `auto_continue`; disarming during `COOLDOWN` wakes supervisor immediately (`< 50 ms`). Returns updated status snapshot. |
| `stop_batch_colab_autorun` | `platodoom/films_colab.py:3261` | `(*, queue_kind=None, wait_sec=0.0) -> Dict[str, Any]` | Disarms `auto_continue`, sets cancel & cooldown wake events, preserves GCS checkpoints & queued jobs. Returns updated status snapshot. |
| `_align_manifest_for_target_profile` | `platodoom/films_colab.py` (imported in `films.py:28856`) | `(manifest, resolved_profile) -> Dict[str, Any]` | Aligns manifest render profile and strips `r34l1sm` on `voice_studio_locked` clips cleanly. |

### 3.3 `platodoom/films.py` Existing Helpers to Reuse
- **Server-Side:**
  - `FilmsLocalServer._get_gcs_store()`, `FilmsLocalServer._get_channel_store()`, `FilmsLocalServer._get_gcs_status(probe_remote=False)`.
  - `FilmsLocalServer._stream_gcs_media_to_handler(...)` via `GET /api/files/<encode_object_id(object_path)>/media` (`platodoom/films.py:27437–27447`) — full HTTP 206 video playback for completed batch episodes!
  - `ChannelGCSStore.gcs_console_object_url(object_path)` (`platodoom/channels.py:10925`) & `encode_object_id(object_path)` (`platodoom/gcs_storage.py`).
  - `FilmsLocalServer._batch_worker_fn` & `FilmsLocalServer._drive_sync_fn` dependency-injection hooks (`platodoom/films.py:25861–25882`) already wired for live server tests!
- **Client-Side JS:**
  - `apiFetch(path, opts)` (`lines 8598+`) — automatically attaches `X-Platodoom-CSRF` header and parses structured `{ code, message, payload }` errors.
  - `showAlert(msg, kind, opts)` (`lines 8536–8577`) — supports `autoHideMs`, `persistent`, `linkUrl`/`linkLabel`, `actionLabel`/`onAction`.
  - `openColabTabWithFallback(colabUrl, preopenedTab)` (`lines 8588–8596`) — popup-blocker-safe Colab open helper.
  - `syncDraftPromptsForProfile`, `syncKcDraftAssetsAndMusic`, `syncKcDraftDialogueMode`, `syncKcDraftMetadata` — canonical draft pre-publish normalizers.
  - `createInlineCharVoiceBadgeJS(personRef)` (`lines 11127–11168`) — compact per-character `Voice:` dropdown.
  - `isDialogueTrackLockedJS(dt)` (`lines 10898+`) & `renderClipDialogueTrackEditorJS(...)` (`lines 16017–16725`).

---

## 4. Required Code Edits, Additions, Callers & Regression Constraints

### 4.1 `platodoom/films.py` — Python HTTP API Gaps & Required Edits
1. **`GET /api/batch/queue` & `GET /api/batch/status` (`platodoom/films.py:29070–29145`):**
   - **Gap 1:** Calls `get_batch_colab_autorun_status()` without `gcs=gcs`, missing live GCS active episode/clip progress and post-restart `remote_active_job` (`EC-13`).
   - **Gap 2:** Ignores `status`/`status_filter` and `channel_id`/`channel` query parameters and omits `channels` and `filters` from response JSON.
   - **Gap 3:** Executes redundant `inspect_queues_demand(gcs)` + `list_batch_queue_jobs(gcs)` (double GCS list roundtrip). Reuse `list_batch_queue_jobs`'s unfiltered `counts`, `any_pending_compile`, `any_gpu_demand`, `elapsed_ms` to build `demand` in a single scan (preserving backward-compatible `demand` dict shape!).
   - **Gap 4:** Does not catch transient `GCSStorageError` during polling — per `§8`, transient GCS read errors must return `gcs_warning` / `gcs_error` alongside the live intact `batch_autorun` snapshot without resetting local supervisor state!
   - **Gap 5:** Enrich `outputs` on `COMPLETED` jobs (`web_video_path`, `master_video_path`, `master_object_path`, `poster_path`) with playable local `/api/files/<encode_object_id(path)>/media` URLs (`web_video_url`, `master_video_url`, `poster_url`) and `gcs_console_url` so the Batch Backlog UI renders directly clickable/playable results (matching `MiniMax_H3_Episode_Batch.ipynb` outputs schema: `web_video_path`, `master_video_path`, `master_object_path`, `poster_path`, `video_meta_path`, `web_gcs_uri`, `master_gcs_uri`).
2. **`POST /api/channels/<id>/batch/enqueue` (`platodoom/films.py:28809–28881`) & `POST /api/batch/enqueue` (`platodoom/films.py:29147–29196`):**
   - Forward `on_duplicate=str(body.get("on_duplicate") or "return")` to `enqueue_studio_episode_job(...)`.
   - In `POST /api/batch/enqueue`, add `episode_id` GCS manifest lookup (matching lines `28840–28850` of `/api/channels/<id>/batch/enqueue`) so either endpoint can enqueue already-published episodes from history by `episode_id`.
3. **`POST /api/batch/jobs/<id>/cancel` & `/retry` (`platodoom/films.py:29197–29220`):**
   - Pass `channel_store=owner._get_channel_store()` and `reset_checkpoints=bool(body.get("reset_checkpoints", False))` to `retry_batch_job(...)` so GCS asset re-validation runs cleanly through the active store (and test fakes) before mutating queue state (`EC-11`).
4. **`POST /api/batch/launch` (`platodoom/films.py:29222–29237`):**
   - **CRITICAL MISSING WIRING:** Forward `auto_continue=bool(body.get("auto_continue", False))` (and optional `cooldown_sec` / `max_zero_progress_sessions` when explicitly provided) into `launch_conditional_batch_on_colab(...)`!
5. **NEW Route `POST /api/batch/auto-continue` (adjacent to `/api/batch/stop` at `platodoom/films.py:29247`):**
   - Calls `set_batch_colab_auto_continue(bool(body.get("auto_continue", body.get("enabled", False))), queue_kind=qkind)` and returns `{ ok: True, batch_autorun }`. Enables live arm/disarm of Auto-Continue while draining or cooling down (`§7.2 #4`).
6. **Deep-Link Support for `workspace="batch"` (`platodoom/films.py:26714–26728`, `26992–27041`, `25084–25106`):**
   - Add `"batch"` (and alias `"backlog"`) to `build_launch_url()`, `/launch`, `/auth/callback`, and startup JS `initialWsParam` handling.

### 4.2 `platodoom/films.py` — Studio HTML / CSS / JS Additions & Edits
1. **Top-Level Navigation & Persistent Badge (`platodoom/films.py:6338–6348`, `11837–11879`, `18269–18276`):**
   - Add persistent top-level tab `id="wsTabBatchBacklog"` (`data-ws="batch"`) with live counter badge `id="wsBatchBacklogBadge"` showing waiting + actively rendering episodes across all channels regardless of active tab.
   - Update `setStudioWorkspace("batch")` to display `#batchBacklogView`, start active backlog polling (`~3s` when visible, lightweight background badge refresh when GCS is ready), and pause active view polling when leaving.
2. **Episode Authoring Primary Action (`platodoom/films.py:7186–7193`, `13030–13049`, `19118–19152`):**
   - Add primary button `id="kcPublishQueueBtn"` (**Publish & Add to Batch Queue**) in `.approve-bar` next to `kcPublishBtn` / `kcOpenColabTabBtn` / `kcAutorunColabBtn`.
   - Enable/disable cleanly in `updateKcApproveBar()`.
   - Handler syncs draft prompts/assets/music/dialogue/metadata/watermark, posts to `POST /api/channels/<cid>/batch/enqueue` (auto-assembling dirty Voice Studio dialogue tracks on the server + failing fast before any GCS write on invalid/overflowing dialogue or missing assets), shows queue-position confirmation alert (`res.message`) with quick button to jump to Batch Backlog without navigating away or booting Colab, refreshes global backlog badge & channel episode list, and leaves authoring non-blocking.
3. **Published Episode History Enqueue (`renderKcEpisodes`, `platodoom/films.py:14926–15129`):**
   - Add 1-click **Add to Batch Queue** button (`data-action="enqueue-history-episode"`) on each episode card posting `{ episode_id: ep.episode_id }` to `POST /api/channels/<cid>/batch/enqueue`, handling duplicate/position feedback and badge refresh cleanly.
4. **Unified Cross-Channel Batch Backlog Control Surface (`<section id="batchBacklogView">` inserted before `</main>` at `line 8100` + CSS + JS controller):**
   - **Summary Bar:** Total `Queued`, `Running`, `Failed`, `Completed` counts across all channels + live worker state pill mapped cleanly from `supervisor_state` / `remote_active_job`:
     - `IDLE` (+ remote active -> `Draining (Remote Worker)`, else `Idle`)
     - `LAUNCHING_SESSION` -> `Booting Colab`
     - `DRAINING_ACTIVE` -> `Draining`
     - `COOLDOWN` -> `Cooling Down for Next Session`
     - `HALTED_CIRCUIT_OPEN` -> `Halted — Circuit Breaker`
     - `STOPPED_BY_USER` / `state === "stopping"` -> `Stopping` / `Stopped`
     - `COMPLETED_EMPTY` -> `Idle (Backlog Empty)`
     - `PAUSED_BACKLOG_REMAINING` -> `Paused (Backlog Remaining)`
   - **Transient GCS Warning Banner:** Displays visible warning when `gcs_warning` / poll error occurs while keeping the last known supervisor state intact (`§8`).
   - **Execution Controls Bar:**
     - **Start Backlog Auto-Run** (`id="batchBacklogStartBtn"`), refusing empty queue (`noop=True` alert, `0` launches) and handling idempotent `already_running=True` cleanly (`EC-01`, `EC-14`).
     - **Auto-Continue Across Sessions Until Empty** toggle (`id="batchBacklogAutoContinueCheck"`), wiring live changes via `POST /api/batch/auto-continue`.
     - **Open Batch Notebook in Colab** (`id="batchBacklogOpenColabBtn"`), manual Drive-synced mode using synchronous pre-opened tab + `openColabTabWithFallback` + `DRIVE_AUTH_REQUIRED` prompt.
     - **Stop Backlog Runner** (`id="batchBacklogStopBtn"`), calling `POST /api/batch/stop` (`EC-09`).
     - **Refresh** (`id="batchBacklogRefreshBtn"`).
   - **Active Render Telemetry Banner:** Shown whenever draining, launching, cooling down, circuit open, or remote worker active — renders current channel, episode ID/title, `Clip X / Y`, elapsed vs `10h 00m` soft limit, cumulative completed episodes, `Session #N`, cooldown countdown (`COOLDOWN`), and `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` + last 3 failure causes (`HALTED_CIRCUIT_OPEN`).
   - **Filter Bar & Windowed FIFO List (`1..200+` items across `1..20+` channels):**
     - Status filter (`Active`, `Failed`, `Completed`, `All`) + Channel filter (`All Channels` + dynamic distinct channels) passed directly to `GET /api/batch/queue?queue_kind=episodes&status=...&channel_id=...`.
     - Windowed pagination (e.g., 40–50 rows/page with Load More / page buttons) to keep DOM lightweight at 200+ jobs (`§8`).
     - Each FIFO row displays: `#pos` (or terminal timestamp), channel badge, episode ID + title/summary, clip count + visible duration, render profile + `Dialogue Lock` badge when `dialogue_lock_active`, lifecycle state badge, failure diagnostics (`error.code` + `error.message`) for `FAILED`, playable preview/link (`web_video_url` / `master_video_url` + inline `<video>` toggle + GCS link) for `COMPLETED`, **Cancel** button for `QUEUED`/active items (`EC-10`), and **Retry** button for `FAILED`/`CANCELLED` items (`EC-11`).
5. **Episode Studio Clip Card Voice & Dialogue UI Declutter (`platodoom/films.py:15595–15636`, `16017–16060`, `17015–17038`, `17247–17486`):**
   - **Hide Legacy Voice Controls When Dialogue Track Locked (`EC-15`):**
     - When `isClipDialogueLocked === true`, completely omit/hide `+ Attach Voice` (`lines 17308–17321`) and the bottom `Attach Voice & Re-Compact` bar (`lines 17386–17486`), and clear `kcState.attachingVoiceClipIndex` whenever dialogue lock activates.
   - **Tuck Legacy Voice Controls Under Collapsed Advanced Disclosure When Unlocked (`EC-16`):**
     - When `isClipDialogueLocked === false`, render legacy `<Audio 1..3>` voice-timbre controls inside a single collapsed-by-default `<details class="kc-legacy-timbre-disclosure" data-legacy-timbre-disclosure="<clip_index>"><summary>Legacy Timbre Reference (Advanced)</summary>...</details>` (expanding automatically only when user opens it or when legacy `clip.voice_references.length > 0`). Remove the top-level `+ Attach Voice` button from `.ref-pills` so it no longer competes with `Dialogue Track (Voice Studio)`.
   - **Eliminate Redundant Locked-State Chips (`§7.4 #3`):**
     - Keep the single canonical `Audio-Guided Dialogue Lock Active` badge (`data-audio-guided-lock-badge="<clip_index>"`) inside `Dialogue Track (Voice Studio)` `<summary>`.
     - Remove the duplicate `Audio-Guided Dialogue Lock OK` chip in `updateClipGuardChips()` (`lines 15628–15632`) while preserving error chips whenever `dialogueLockErrors.length > 0`.
     - Remove redundant right-side summary caption `"Legacy <Audio> bypassed · 48 kHz master"` (`line 16057`).
   - **Preserve Required Controls & Existing Selectors:**
     - Keep per-character `Voice:` dropdown (`createInlineCharVoiceBadgeJS`, `lines 11127–11168`, `17247–17249`).
     - Keep single-row `Dialogue Track (Voice Studio)` add bar (`Speaker` -> `Voice` -> `Pick Existing Take` / `Generate Line Inline`), **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and verbatim prompt sync.
     - Keep `details[data-clip-dialogue-editor="<n>"]` collapsed by default when `0` lines are attached (and open when `dtLocked` or user-expanded) so `tests/test_fs043_part3_studio_dialogue_bridge_ui.py:1777` (`dt_box.locator("summary").click()`) continues to expand rather than collapse it!

### 4.3 Critical Upstream/Downstream Test & Compatibility Callers
| File | Lines | Exact Assertion / Constraint | Required Handling in Part 6 |
|---|---|---|---|
| `tests/test_fs034_studio_declutter_and_previews.py` | `362–470` | `assertNotIn` for retired FS-034 IDs (`batchQueuePanel`, `batchQueueTopBtn`, `batchQueueHeroBtn`, `kcAddToBatchBtn`, `swapAddToBatchBtn`) and JS symbols (`refreshBatchQueue`, `enqueueKcEpisodeToBatch`, `enqueueSwapJobToBatch`). | **CRITICAL:** Use clean new FS-044 `BatchBacklog` DOM IDs & JS function names (`wsTabBatchBacklog`, `batchBacklogView`, `kcPublishQueueBtn`, `batchBacklogStartBtn`, `batchBacklogOpenColabBtn`, `batchBacklogStopBtn`, `loadBatchBacklog`, `publishAndEnqueueEpisode`, etc.) — avoids breaking any FS-034 test with zero regressions! |
| `tests/test_batch_architecture_and_ui.py` | `1262–1359` | `assertNotIn` for `batchQueuePanel`, `kcAddToBatchBtn`, `swapAddToBatchBtn`, `batchOpenColabBtn`, `batchAutorunColabBtn`; tests `/api/batch/launch` (empty noop + `open_tab`), `/api/channels/<id>/batch/enqueue`, `/api/batch/queue`, `/api/batch/jobs/<id>/(cancel|retry)`, `node --check`. | Preserved 100% by using clean FS-044 IDs and keeping backward-compatible `/api/batch/*` response keys (`demand`, `episodes`, `swap`, `batch_autorun`). |
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` | `1777`, `1800–1801` | Line `1777` clicks `details[data-clip-dialogue-editor="1"] summary` to expand; line `1800` waits for `[data-audio-guided-lock-badge="1"]`; **line `1801` asserts `button[data-action="attach-legacy-voice"].is_disabled()`**. | Keep `details[data-clip-dialogue-editor]` collapsed when 0 lines and keep `[data-audio-guided-lock-badge]`. **Update line `1801`** in lockstep with FS-044 §7.4 / EC-15 to assert `button[data-action="attach-legacy-voice"]` is hidden/absent (`count() == 0` or `not is_visible()`) when Audio-Guided Dialogue Lock is active! |
| `tests/test_fs042_part2_custom_clip_builder_ui.py` | `1044–1120` | Playwright E2E checks `#kcPublishBtn` and workspace tabs (`#wsTabVoiceStudio` -> `#voiceStudioView`). | Preserved 100%; `#kcPublishBtn` and existing tabs remain untouched. |
| `tests/test_fs044_part6_studio_batch_backlog_and_declutter_ui.py` | *(NEW)* | Comprehensive Part 6 live verification suite mirroring `test_fs043_part3_studio_dialogue_bridge_ui.py` + `test_batch_architecture_and_ui.py`: live HTTP `FilmsLocalServer` + linearizable HTTP GCS server + real FFmpeg dirty dialogue auto-assembly + `node --check` + Playwright Chromium E2E covering `§7.1`, `§7.2`, `§7.4`, `EC-01..EC-04`, `EC-09..EC-11`, `EC-13..EC-16`, `§10 #8/#9/#10` with `0` console/page errors. | New dedicated verification suite to create in Part 6. |
