# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261225T000849-652-vd54`)

## FS-034 (Run 2 of 3) Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-034 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/films.py`, supporting episode-listing fields in `platodoom/channels.py` / `platodoom/gcs_storage.py` if needed, bundle manifest sync if any new module is added, and comprehensive unit/UI tests).
- **Mandatory FS-034 Functional & Operational Contracts (§2–§5):**
  1. **Complete 26-Item Utility-Only Declutter (§2.1):** Remove every display-only item cataloged in FS-034 §2.1 across Header/Nav/Footer, Reference Library, Channels/Ref2VA Studio, and Character Swap Studio—PLUS retire `Stop Server`, both `Batch Queue (E: 0 | S: 0)` buttons (plus studio `Add to Batch Queue` / per-row `+ Queue`), and both static `Google Colab Render Runner` panels—while keeping 100% of working creative controls (toggles, selectors, inputs, uploaders, FS-028/030/031/033 controls, and primary `Publish & Open in Colab` / `Auto-Run` buttons) fully functional with ZERO JS null-dereference errors.
  2. **Streamlined Colab Launch Feedback (§2.2):** Replace verbose Colab sync banners and static runner panels with a brief toast; if a popup blocker catches the new tab, surface a persistent clickable `Open Colab ↗` link in the toast; if Drive OAuth is required, keep `Connect Google Drive` actionable in the alert/toast bar; allow cancelling an active `Auto-Run` cleanly inline.
  3. **Collapsible History Panels Closed by Default (§2.3):** Make both `Recent GCS Episodes & Feed Curation` and `Recent Swap Jobs & In-App Review` keyboard-accessible collapsible accordions starting **closed (`aria-expanded="false"`)** on page load and channel switch (`0` thumbnail/video fetches while collapsed). Clicking `Refresh Jobs` inside `Recent Swap Jobs` header MUST NOT toggle collapse state.
  4. **Human Episode Names, Small Thumbnails & Hover Video Previews (§2.4):** Inside `Recent GCS Episodes & Feed Curation`, replace `ep_20261201_223246_9e79 · clips: 3 · master: READY · 16:9 · Web MP4 OK` with each episode's human `Title` (or clean human fallback like `Untitled — <date>`, never raw `ep_...` slugs), show a small fixed-size `poster_*.jpg` thumbnail for rendered episodes (`loading="lazy"`), and play a muted looping `web_*.mp4` preview on pointer hover (`~120-180 ms` hover-intent debounce, strictly `<= 1` active preview `<video>` decoder at a time, immediate pause/unmount on mouse-leave or accordion collapse, graceful fallback on missing/pending media).
- **Runtime Verification Hygiene:** Run `node --check` on extracted inline JS, run unit/API/UI test suites (`pytest`), AND boot a real isolated local `FilmsLocalServer` with rendered + pending sample episodes to verify via scoped `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_click`, `browser_hover`, `browser_take_screenshot`, `browser_console_messages`): `0` leaked §2.1 clutter items, `0` console errors, both accordions collapsed by default (`0` eager thumbnail/video requests), human episode names rendered, thumbnail screenshots visible on expand, muted hover video preview playing on `browser_hover` and immediately unmounting when unhovered, and popup-fallback Colab toast behavior. Close the browser and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.
- **Strict Out-of-Scope Protection:** Do NOT modify `web/`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `server/`, `notebooks/*.ipynb`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..033*.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_034.md`
- Refined Specification & Codebase Map: `wayfinder/20261225T000849-652-vd54/refined-specification.md`, `wayfinder/20261225T000849-652-vd54/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261225T000849-652-vd54/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-034 (`platodoom films` Studio UI Utility-Only Declutter, Collapsible History Panels, Human Episode Naming & Hover Video Previews)

**Run ID:** `20261225T000849-652-vd54`  
**Owner:** `architecture-planner` (Unified Stage 2 Plan for single-owner Stage 3 `architecture-implementer`)  
**Specification:** [functional_specification_034.md](file:///Users/diesel/Desktop/platodoom-cli/functional_specification_034.md) (Run 2 of 3; builds on FS-033, precedes FS-035)  
**Discovery Map:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T000849-652-vd54/wayfinder/20261225T000849-652-vd54/codebase-map.md)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. System Architecture, Dataflow & First-Principles Operational Model

### 1.1 Architectural Scope & Hard Protection Boundaries
FS-034 transforms the local `platodoom films` Studio Web UI (`_render_studio_html` in [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/films.py)) and its episode-listing projection (`ChannelGCSStore` in [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/channels.py)) without introducing any new Python files or altering any out-of-scope subsystem:

- **In-Scope Application Files (Strictly 2):**
  1. [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/channels.py) — Covering-index `custom_metadata` on `episode.json` in `publish_episode_manifest()` + fast parallel metadata/preview projection (`preview_video_url`, `created_at`, `is_rendered`, zero-binary fallback) in `list_episodes()`.
  2. [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/films.py) — `_render_studio_html()` CSS/HTML/JS declutter (all 26 items in §2.1 + 9 unguarded JS dereference fixes), streamlined toast + popup-blocker link + Drive OAuth action + inline `Stop Auto-Run`, collapsed-by-default keyboard-accessible history accordions, human episode naming, lazy poster thumbnails, single-decoder hover-intent video preview controller, and CLI exit message trim (`L21208`).
- **In-Scope Test Files (3 total: 2 targeted updates + 1 new FS-034 suite):**
  1. [tests/test_batch_architecture_and_ui.py](file:///Users/diesel/Desktop/platodoom-cli/tests/test_batch_architecture_and_ui.py) (`L1262-L1266` only — assert retired studio Batch Queue DOM IDs are absent; preserve all `/api/batch/*` backend HTTP, bundle parity, and V8 syntax checks).
  2. [tests/test_colab_drive_notebook_sync.py](file:///Users/diesel/Desktop/platodoom-cli/tests/test_colab_drive_notebook_sync.py) (`L531-L533` only — assert unified `connectDriveColabBtn` / `Connect Google Drive` and absence of retired runner panels; preserve all Drive OAuth & `DRIVE_AUTH_REQUIRED` backend checks).
  3. `tests/test_fs034_studio_declutter_and_previews.py` (new comprehensive unit + HTTP + JS V8 syntax + real-media proxy suite).
- **Strictly Untouched / Protected Modules (DO NOT MODIFY):**
  - `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py` (Run 3 / FS-035 CLI & Server Mac FIFO orchestration).
  - Backend HTTP routes `/api/batch/*`, `/api/channels/<cid>/batch/enqueue`, and `/api/server/stop` in `platodoom/films.py` (only studio HTML/JS chrome is retired).
  - `platodoom/gcs_storage.py` (already supports `custom_metadata` on `put_json()`, HTTP 206 `open_range_stream()`, and FS-033 `curate_catalog_video()`).
  - `platodoom/films_colab.py` (direct Colab launch & Drive OAuth responses remain unchanged).
  - `platodoom/bundle.py`, `bin/platodoom.mjs` (0 new Python files -> bundle parity stays green untouched).
  - `web/`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `server/`, `notebooks/*.ipynb`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`.
  - `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs033_wipe_and_metadata.py` (MUST stay 100% green untouched).

---

### 1.2 End-to-End Runtime Dataflow

```mermaid
flowchart TD
    subgraph Storage["{GCS Single Source of Truth} (gs://<bucket>/)"]
        EPJ["channels/<cid>/episodes/<ep_id>/episode.json\n(+ covering custom_metadata: ep_meta_v, title, creator, description, created_at, aspect_ratio)"]
        VMJ["channels/<cid>/episodes/<ep_id>/video_meta.json"]
        CAT["feeds/catalog.json"]
        POSTER["poster_<ep_id>.jpg (<= 150 KiB)"]
        WEBMP4["web_<ep_id>.mp4 (faststart)"]
        MASTER["master_<ep_id>.mp4 / *_watermarked.mp4"]
    end

    subgraph Backend["Local Server (FilmsLocalServer + ChannelGCSStore)"]
        PUB["publish_episode_manifest()\nwrites episode.json + custom_metadata"]
        LIST["list_episodes(cid)\n1. Concurrent list_objects + read_catalog\n2. Bounded parallel JSON fallback (max_workers=8)\n3. Zero binary media downloads"]
        THUMB["GET /api/files/<id>/thumbnail?v=<gen>\nThumbnailLRUCache + Cache-Control: 300s"]
        MEDIA["GET/HEAD /api/files/<id>/media?v=<gen>\nHTTP 206 Range Stream + abort-safe"]
        COLAB["POST /api/channels/<cid>/colab/launch\n+ /colab/status + /colab/stop"]
    end

    subgraph Frontend["Studio Browser UI (_render_studio_html)"]
        BOOT["Boot / Channel Switch\n0 /api/batch/queue calls\nepisodesOpen=false, jobsOpen=false"]
        TOAST["#alertBanner Toast\nBrief status | Popup-blocked Open Colab ↗ |\nDRIVE_AUTH_REQUIRED Connect Google Drive"]
        APPROVE["Approve Bar Actions\nPublish | Open in Colab ↗ | Auto-Run ▶ |\nInline Stop Auto-Run (only when active)"]
        ACC_EP["Recent GCS Episodes Accordion\nClosed by default -> 0 DOM imgs/videos"]
        ACC_SW["Recent Swap Jobs Accordion\nClosed by default -> 0 DOM videos/imgs\nRefresh Jobs stops propagation"]
        HOVER["epHoverPreview Singleton\n150ms debounce | <= 1 <video muted loop>\nImmediate pause+detach on leave/collapse/error"]
    end

    PUB --> EPJ
    EPJ --> LIST
    VMJ --> LIST
    CAT --> LIST
    POSTER -.->|"path+gen only (no bytes)"| LIST
    WEBMP4 -.->|"path+gen only (no bytes)"| LIST
    MASTER -.->|"path+gen only (no bytes)"| LIST

    LIST -->|"GET /api/channels/<cid>\nGET /api/channels/<cid>/episodes"| BOOT
    BOOT -->|"Header count (N) only"| ACC_EP
    BOOT -->|"Header count (N) only"| ACC_SW
    ACC_EP -->|"On Expand: lazy <img loading='lazy'>"| THUMB
    THUMB --> POSTER
    ACC_EP -->|"On Pointer Hover (150ms)"| HOVER
    HOVER -->|"1 active Range stream"| MEDIA
    MEDIA --> WEBMP4
    MEDIA -.->|"fallback if web_*.mp4 absent"| MASTER
    APPROVE --> COLAB
    COLAB --> TOAST
```

---

### 1.3 First-Principles Performance & Physical Budget Verification

| Budget Target (FS-034 §3) | Architectural Design | Mathematical / Physical Bound |
| :--- | :--- | :--- |
| **0 media requests while collapsed** (§3.1) | Both accordions default to `open = false`, `body.hidden = true`, AND `renderKcEpisodes()` / `renderSwapJobs()` return early after updating `(N)` badge without appending any DOM nodes (also clearing DOM on collapse). Boot `refreshBatchQueue(true)` is removed. | Initial load & channel switch: **`0`** `/thumbnail` poster fetches, **`0`** `/media` video fetches, **`0`** `/api/batch/queue` calls. |
| **`GET /api/channels/<cid>/episodes` `<= 1.5 s` p95 for `N <= 50` episodes, 0 binary downloads** (§3.2) | Concurrent `list_objects(prefix, max_results=1000)` + `read_catalog()` (`1` parallel RTT `~100-150 ms`). Rendered episodes hydrate from `catalog_by_vid` (`0` extra GETs). Newly published pending episodes hydrate from `episode.json` covering `custom_metadata` (`ep_meta_v="1"`) returned inside `list_objects` (`0` extra GETs). Legacy episodes lacking both `catalog_by_vid` and `ep_meta_v` fetch JSON only via `ThreadPoolExecutor(max_workers=8)`. `poster_url` is NEVER pointed at an `.mp4` (avoiding `_get_gcs_thumbnail`'s full-video download + ffmpeg path). | Steady-state 50 episodes: **`~150-250 ms` (2 GCS calls, 0 binary downloads)**. Worst-case 50 legacy pre-FS-034 uncataloged episodes: `150 ms + ceil(50/8) * 80 ms ≈ 710 ms` **`<= 1,500 ms`**. |
| **0 eager video downloads on expand** (§2.4.2) | Expanding `Recent GCS Episodes` renders ONLY `<img loading="lazy">` pointing to `poster_<id>.jpg` (`<= 150 KiB` cached via `ThumbnailLRUCache` + `Cache-Control: private, max-age=300`) or a neutral inline SVG icon when `poster_url` is absent. Zero `<video>` elements exist in the expanded DOM until hover. | Expand of 50 rows: `<= visible_viewport_rows` poster `<img>` GETs, **`0`** `<video>` media requests. |
| **Hover video start `<= 800 ms` & `<= 1` active decoder** (§2.4.2, §3.2) | `epHoverPreview` singleton enforces `150 ms` hover-intent debounce + strictly `<= 1` mounted `<video muted loop playsinline preload="auto">` element. `preview_video_url` prioritizes faststart `web_<ep_id>.mp4` (`moov` atom at byte 0) streamed over loopback HTTP 206 (`_stream_gcs_media_to_handler`). `stop()` calls `pause()`, `removeAttribute("src")`, `load()`, and `.remove()` immediately on `pointerleave`, row switch, accordion collapse, channel switch, workspace switch, or `error`. | Warm loopback start: `150 ms` debounce + `~100-200 ms` HTTP 206 header/first GOP = **`~250-350 ms <= 800 ms`**. Active decoders: **`<= 1`** while hovering, **`0`** when idle/collapsed. |
| **0 uncaught JS runtime `{errors}`** (§1.2, §3.3) | All 9 unguarded JS dereference landmines (`stopServerBtn`, `modesStripItems`, `uploadFormatHint`, `stickyBadgeTop/Name/Lora`, `kcTurboGuardNote`, `kcApprovePath/Meta`, `kcDraftHealthBadge`, `kc*RandMetric` x3, `kcCompilerTelemetry`) eliminated alongside their removed DOM nodes. Extracted `<script>` verified via `node --check` AND live Playwright console inspection. | **`0`** `TypeError` / `ReferenceError` / unhandled promise rejections across all views and journeys. |

---

## 2. Discrete Modules & Exact Function Specifications

### 2.1 Module 1: [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/channels.py)

#### Function 1.1: `_build_episode_custom_metadata(manifest: Mapping[str, Any]) -> Dict[str, str]` (New Module Helper)
- **Responsibility:** Builds a compact, GCS-safe covering-index metadata dictionary stored on `episode.json` so `list_objects()` delivers human metadata for pending/unrendered episodes in **0 extra GCS GETs**.
- **Inputs:** `manifest` — normalized dict output from `validate_episode_manifest()`.
- **Output:**
  ```python
  {
      "ep_meta_v": "1",
      "title": str(manifest.get("title") or "").strip()[:140],
      "creator": str(manifest.get("creator") or "").strip()[:80],
      "description": " ".join(str(manifest.get("description") or "").split())[:240],
      "created_at": str(manifest.get("created_at") or "").strip()[:40],
      "aspect_ratio": str(manifest.get("aspect_ratio") or "").strip()[:16],
  }
  ```
- **Invariants:** Total serialized metadata `< 600` bytes (well under GCS 8 KiB limit). `"ep_meta_v": "1"` acts as an explicit covering-index sentinel so intentionally blank `title=""` episodes never trigger redundant `episode.json` fallback GETs.

#### Function 1.2: `ChannelGCSStore.publish_episode_manifest(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]` (`L8963-L9000`)
- **Change:** Pass `custom_metadata=_build_episode_custom_metadata(normalized)` into `gcs.put_json(obj_path, normalized, custom_metadata=...)`.
- **Backward Compatibility:** Return payload and validation rules remain 100% identical.

#### Function 1.3: `ChannelGCSStore.list_episodes(self, channel_id: str = KNIGHTCORE_CHANNEL_ID) -> List[Dict[str, Any]]` (`L8702-L8834`)
- **Responsibility:** Returns sorted episode list for `GET /api/channels/<cid>` (`list_channel_assets`) and `GET /api/channels/<cid>/episodes` with human metadata, `created_at`, `poster_url`, and `preview_video_url` within `<= 1.5 s` p95 and **0 binary downloads**.
- **Execution Logic:**
  1. **Concurrent Base Queries:** Use `concurrent.futures.ThreadPoolExecutor(max_workers=2)` to execute:
     - `gcs.list_objects(f"channels/{cid}/episodes/", max_results=1000)` (fail-fast if this raises).
     - `self.read_catalog()` (catch exceptions -> empty `catalog_by_vid`, preserving existing resilience).
  2. **Object Grouping:** Group items by `ep_id` into `grouped[ep_id][fname] = dict(meta)` (identical prefix parsing to existing code).
  3. **Targeted Parallel Fallback JSON Fetch:**
     - Build `fetch_targets: List[Tuple[str, str, str]]` of `(ep_id, kind, object_path)`:
       - If `video_meta_file` exists and `ep_id not in catalog_by_vid`: add `(ep_id, "video_meta", video_meta_file["object_path"])`.
       - Else if `ep_id not in catalog_by_vid` and `video_meta_file is None` and `manifest_meta is not None`:
         - Check `manifest_custom = manifest_meta.get("metadata") or {}`.
         - If `str(manifest_custom.get("ep_meta_v") or "") != "1"`: add `(ep_id, "manifest", manifest_meta["object_path"])`.
     - If `fetch_targets` is non-empty, fetch them via `ThreadPoolExecutor(max_workers=min(8, len(fetch_targets)))` calling `gcs.get_json(path, default=None)`. Store dict results into `fetched_vm[ep_id]` / `fetched_manifest[ep_id]`.
     - Secondary edge guard: if a `video_meta_file` fetch returned `None`/non-dict AND `manifest_meta` exists without `ep_meta_v == "1"`, also read `manifest_meta["object_path"]` so corrupt/missing `video_meta.json` still resolves human metadata from `episode.json` (FS-034 §4.6).
  4. **Deterministic Field Assembly (per `ep_id`):**
     - `video_meta = catalog_by_vid.get(ep_id) or fetched_vm.get(ep_id)`
     - `manifest_doc = fetched_manifest.get(ep_id)`
     - `manifest_custom = dict(manifest_meta.get("metadata") or {}) if manifest_meta else {}`
     - `meta_src = video_meta if isinstance(video_meta, Mapping) else (manifest_doc if isinstance(manifest_doc, Mapping) else manifest_custom)`
     - `title = str((meta_src or {}).get("title") or "").strip()`
     - `creator = str((meta_src or {}).get("creator") or "").strip()`
     - `description = str((meta_src or {}).get("description") or "").strip()`
     - `aspect_ratio = str((video_meta or {}).get("aspect_ratio") or (manifest_doc or {}).get("aspect_ratio") or manifest_custom.get("aspect_ratio") or "").strip()`
     - `created_at`: first non-empty string among:
       1. `(video_meta or {}).get("created_at")`
       2. `(manifest_doc or {}).get("created_at")`
       3. `manifest_custom.get("created_at")`
       4. `(manifest_meta or {}).get("created_at")`
       5. Earliest non-empty `m.get("created_at")` across `names.values()`
       6. `latest_mtime`
     - `poster_url = self._build_thumb_url(poster_path, poster_gen) if poster_path else None` (**NEVER** pass an `.mp4` path!)
     - `web_video_url = self._build_media_url(web_path, web_gen) if web_path else None`
     - `watermarked_media_url = self._build_media_url(wm_path, wm_gen) if wm_path else None`
     - `master_media_url = self._build_media_url(m_path, m_gen) if m_path else None`
     - `preview_video_url = web_video_url or watermarked_media_url or master_media_url`
     - `is_rendered = bool(preview_video_url)`
  5. **Output Schema:** Preserves 100% of existing keys (`episode_id`, `video_id`, `channel_id`, `video_kind`, `object_prefix`, `gcs_uri`, `web_view_link`, `gcs_console_url`, `modified_time`, `has_manifest`, `manifest_object_path`, `rendered_clips`, `rendered_clip_count`, `has_master`, `master_*`, `has_watermarked_master`, `watermarked_*`, `has_web_video`, `web_video_*`, `has_poster`, `poster_*`, `video_meta`, `hidden`, `tags`, `creator`, `title`, `description`, `aspect_ratio`, `watermarked`, `notebook_*`, `colab_url`, `drive_rel_path`) AND adds `"created_at"`, `"preview_video_url"`, and `"is_rendered"`.
- **Callers (zero caller signature changes):**
  - `ChannelGCSStore.list_channel_assets()` (`channels.py` `L9429`) -> `GET /api/channels/<cid>` (`films.py` `L18976`).
  - `GET /api/channels/<cid>/episodes` (`films.py` `L19796`).

---

### 2.2 Module 2: [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/films.py) — `_render_studio_html()` & CLI Banner

> **Critical Python F-String Invariant:** `_render_studio_html(csrf_token, port)` renders via a Python `f"""..."""` literal. Every literal `{` and `}` in CSS and JavaScript MUST be doubled (`{{` / `}}`). Always validate the rendered `<script>` with `node --check`.

#### Section 2.2.1: Complete 26-Item Utility-Only Declutter + 9 Crash-Landmine Elimination

| # | Removed / Trimmed Element | HTML / CSS Removal | JS Fix (Null-Safety & Dead Code Removal) | Retained Working Controls |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Header `.brand-badge` (`Multi-Channel Ref2VA Studio`) | Remove `L5647`, CSS `.brand-badge` `L4312-L4316` | None | Brand mark `P`, `PLATODOOM // FILMS`, topbar controls |
| 2 | Header `.brand-sub` (`Reference Library (people ortho...)`) | Remove `L5649`, CSS `.brand-sub` `L4317` | None | Same |
| 3 | Version pills (`#wsVersionTag`, `#chHeroVersion`) | Remove `L5692`, `L6051`, CSS `.ws-pill-tag`, `.version-pill` | Remove `kcState.styleBibleVersion` (`L9220`, `L13567`, `L17197`) and writes at `L9581-L9583`, `L9591` | `#wsActiveChannelSlug`, `#chHeroTitle`, `#chHeroSlug` |
| 4 | `#stickyBadgeTop` (`Sticky Render Profile` readout) | Remove `L5698-L5704`, CSS `.sticky-*` `L4588-L4598`; change `L6121` `aria-label` to `"Render Profile"` | **Landmine #4:** Remove unguarded writes at `L10389-L10394` & `L10442-L10448` | Clickable `#kcProfileGrid` and `#swapProfileGrid` |
| 5 | All Batch Queue Studio UI (`#batchQueueTopBtn`, `#batchQueueHeroBtn`, `#batchQueuePanel`, `#kcAddToBatchBtn`, `#swapAddToBatchBtn`, per-row `+ Queue`) | Remove `L5694-L5696`, `L5707-L5755`, `L6035`, `L6648`, `L6926`, CSS `L5569-L5632` | Remove `L10546-L10547`, `L12384-L12392`, `L15739`, entire batch UI controller `L16717-L17163` (including boot `refreshBatchQueue(true)`) | Backend `/api/batch/*` routes, `batch_queue.py`, `batch_orchestrator.py` |
| 6 | Entire `<footer>` (`Loopback Isolated`, GCS bucket path, `#stopServerBtn`) | Remove `L7100-L7106`, CSS `.footer` `L5633-L5637`; trim `L21208` CLI print to `Press Ctrl+C to exit.` | **Landmine #1:** Remove `L7207` (`footerRootName`) & unguarded top-level `$("stopServerBtn").addEventListener(...)` (`L8471-L8478`) | Backend `POST /api/server/stop` route (`L20558`) |
| 7 | Read-only `#modesStrip` (`Studio Modes:`) | Remove `L6018-L6021`, CSS `.modes-strip`, `.mode-chip` `L4451-L4456` | **Landmine #2:** Remove unguarded `$("modesStripItems")` block (`L7297-L7308`) in `updateGeminiAndModesUI()` | Gemini & HF status indicators in `updateGeminiAndModesUI()` |
| 8 | `#uploadFormatHint` (`PNG · JPEG · WebP ≤ 25 MiB`) | Remove `L5878` | **Landmine #3:** Remove unguarded `$("uploadFormatHint").textContent = ...` (`L7715-L7717`) in `setActiveCategory()` | Upload dropzone, category tabs, file validation |
| 9 | `.ortho-hint` (`Orthographic pass active: ...`) | Remove `L5908-L5910`, CSS `.ortho-hint` `L4430` | None | `#uploadAsIsToggle`, `#orthoPoseSelect`, `#orthoFaceInput` |
| 10 | `#assetSubfolderTargetPath` & `.ortho-guard-notice` (`Target GCS Path:`, `Direct Object Upload (Ortho Bypass):`) | Remove `L5928-L5933`, CSS `.ortho-guard-notice` `L4615-L4620` | Remove `L7676-L7677` in `setActiveAssetSubfolder()` | `#refAssetSubfolderSelect`, `#assetSubfolderPills` |
| 11 | `.channel-kicker` / `#chHeroKicker` (`CHANNEL PACK · channels/<slug>/channel.json (GCS)`) | Remove `L6044-L6047`, CSS `.channel-kicker` `L4656` | Remove `L9584-L9588` in `renderChannelIdentityAndSettings()` | Channel switcher, `+ New Channel`, `Edit Aesthetic & Vibe`, `Sync GCS Pack` |
| 12 | `#chHeroMetaStrip` (read-only channel metadata chip strip) | Remove `L6056-L6061`, CSS `.channel-meta-strip` `L4660` | Remove `L9613-L9658` in `renderChannelIdentityAndSettings()` | `#chAestheticEditorDrawer`, Visual Style bar, Aspect Ratio bar |
| 13 | Profile card `.profile-card-sub` (4x) & `#kcTurboGuardNote` | Remove `L6127`, `L6135`, `L6139-L6142`, `L6161`, `L6169`, CSS `.profile-card-sub`, `.turbo-guard-note*` | **Landmine #9:** Remove `L9544-L9546`, `subEl` writes (`L10376-L10386`), and unguarded `$("kcTurboGuardNote").classList.toggle(...)` (`L10395`). Keep concise `.profile-card-title` + `.profile-card-eta` updates (`30-Step Realism LoRA` / `~10-12m/clip`, `30-Step Base Model (Zero LoRA)` / `~10-12m/clip`, `8-Step Turbo` / `~45s/clip`, `8-Step FL2V Turbo` / `~1-2m/win`, `30-Step Un-Distilled Hero` / `~7-9m/win`). | Clickable `#kcProfileGrid` and `#swapProfileGrid` cards, `#kcBaseStepsGroup`, `#kcVisualStyleBar` |
| 14 | Left-rail `.panel-sub-tag` paths (6x: people, assets, sets, styles, voices, music) | Remove `L6262`, `L6295`, `L6319`, `L6359`, `L6375`, `L6398` | Remove `L9593-L9594` (`kcSetsSubTag`, `kcMusicSubTag`) | All 6 rail panels, count badges, pickers, uploaders |
| 15 | `< 10 ms · 0 tok` chips (3x: `#kcKnightRandMetric`, `#kcSetRandMetric`, `#kcSeedRandMetric`) | Remove `L6279`, `L6329`, `L6530`, CSS `.rand-metric` `L4893` | **Landmine #7:** Remove all 3 unguarded assignments (`L14414`, `L14433`, `L14462`) | `#kcRandomizeKnightsBtn`, `#kcRandomizeSetBtn`, `#kcRandomSeedBtn` |
| 16 | Idle compiler telemetry strips (`#ccTelemetryLine`, `#kcCompilerTelemetry`, `#swapCompilerTelemetry`) | Empty initial content & hide by default (`style="display:none;"`; CSS `.compiler-telemetry { display: none; }`, `.compiler-telemetry.error { display: flex; }`); remove `#kcTermChips` idle shell | **Landmine #8:** Update `compileAndAddCustomClip`, `compileKcEpisode`, `kcL2OffBtn`, `compileSwapPrompt` so all 3 strips stay hidden/empty on idle & success and render ONLY on compile error (preserving `Switch to Verbatim` recovery button on `AGY_UNAVAILABLE`/`AGY_TIMEOUT`/swap refiner errors) | Compile buttons, Verbatim toggles, backend selectors, error recovery |
| 17 | `#kcDraftHealthBadge` (`6-Section Ref2VA · 100% Bijection · 0 Ghost Refs`) | Remove `L6629`; simplify `L6626` title to `Clip-List Review` | **Landmine #6 + FS-031 Compatibility:** Remove unguarded `$("kcDraftHealthBadge")` writes at `L12912-L12913` & `L12956-L12958`. Retain `function refreshKcDraftHealthBadge() {}` as an empty no-op (removing the retired string at `L9497`) so `tests/test_fs031_per_clip_dialogue_controls.py:164` remains untouched & green! | Per-clip guard chips, FS-030 retention selectors, FS-031 dialogue toggles |
| 18 | Ref2VA `.approve-summary` (`#kcApprovePath`, `#kcApproveMeta`) | Remove `L6641-L6644`, CSS `.approve-summary` `L5203-L5204`; set `.approve-bar { justify-content: flex-end; }` | **Landmine #5:** Remove unguarded `$("kcApprovePath")` (`L10512`) and `$("kcApproveMeta")` (`L10542`) writes in `updateKcApproveBar()` | `#kcResetDraftBtn`, `#kcPublishBtn`, `#kcOpenColabTabBtn`, `#kcAutorunColabBtn` + new inline `#kcStopColabAutorunBtn` |
| 19 | Static `#kcColabRunPanel` (`Google Colab Render Runner`) | Remove `L6655-L6676`, CSS `.colab-runner-*`, `.colab-status-pill*`, `.colab-output-tail*` `L4715-L4743` | Refactor `renderKcColabRunner()` & `launchKcColabRun()` (see §2.2.2) | Primary Colab launch buttons + streamlined toast + inline `Stop Auto-Run` |
| 20 | `#kcEpisodesSubTag` (`Open Colab, Auto-Run, Watermark...`) | Remove `L6681` | Convert panel to collapsed-by-default accordion (see §2.2.3) | All per-episode working actions except retired `+ Queue` |
| 21 | Swap `.panel-sub-tag` technical subtitles (4x: `L6695`, `L6722`, `L6772`, `L6812`) | Remove all 4 spans | Remove `L15577-L15581` (`swapPromptSubTag`) in `updateSwapPromptModeUI()` | All Character Swap controls & inputs |
| 22 | Mask toggle helper span (`Unchecked = Full Character Swap...`) | Remove `L6887`; simplify `#swapMaskPreviewOnlyCheck` label to `Mask Preview Only` | None | `#swapMaskPreviewOnlyCheck` checkbox & state |
| 23 | Swap watermark verbose label `(Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown)` & `#swapWatermarkHint` (+ same phrase in `#wmOnDemandPanel` `L6178`) | Shorten `L6892` label to `PLATODOOM Watermark`; remove `L6894` (`#swapWatermarkHint`); remove verbose sub-tag span at `L6178` | Remove `L14767-L14770` and `L16408-L16411` (`swapWatermarkHint` writes) | `#swapWatermarkCheck` checkbox, `#wmOnDemandPanel` working controls |
| 24 | Swap `.approve-summary` (`#swapApprovePath`, `#swapApproveMeta`) | Remove `L6920-L6923` | Remove `L15724-L15736` in `updateSwapApproveBar()`; keep disabled state on `#swapPublishBtn`, `#swapOpenColabBtn`, `#swapAutorunColabBtn` with concise `title` tooltip when video/character missing | `#swapPublishBtn`, `#swapOpenColabBtn`, `#swapAutorunColabBtn` + new inline `#swapStopColabAutorunBtn` |
| 25 | Static `#swapColabRunPanel` (`Google Colab Character Swap Runner`) | Remove `L6933-L6954` | Refactor `applySwapProfileUI()`, `renderKcColabRunner()`, `launchSwapColab()` (see §2.2.2) | Primary Swap Colab launch buttons + toast + inline `Stop Auto-Run` |
| 26 | `#swapJobsSubTag` (`Built-in Video Player (HTTP 206) · ...`) | Remove `L6960` | Convert panel to collapsed-by-default accordion (see §2.2.3) | `#swapRefreshJobsBtn` + full in-app swap review controls on expand |

#### Section 2.2.2: Streamlined Colab Launch Feedback, Popup-Blocker Fallback, Drive OAuth & Inline `Stop Auto-Run`
1. **Topbar Drive Connect Button (`#connectDriveColabBtn`):**
   - Placed in `#authBox` (`style="display:none;"`):
     `<button id="connectDriveColabBtn" class="btn-xs btn-amber" type="button" style="display:none;">Connect Google Drive</button>`
   - Click handler: `beginGoogleSignIn(false)`.
   - `updateAuthUI()` toggles `#connectDriveColabBtn` visible ONLY when `state.status?.colab_drive_auth?.ready === false`.
2. **Upgraded Toast / Alert Bar (`#alertBanner` + `showAlert(msg, kind, opts)`):**
   - HTML:
     ```html
     <div id="alertBanner" class="banner" role="status" aria-live="polite">
       <span id="alertText"></span>
       <div id="alertActions" class="banner-actions"></div>
       <button id="alertDismissBtn" class="btn-sm btn-ghost" type="button">Dismiss</button>
     </div>
     ```
   - Function `showAlert(msg, kind = "info", opts = {})`:
     - Inputs: `msg: string`, `kind: "info"|"success"|"warn"|"error"`, `opts: { linkUrl?: string, linkLabel?: string, actionLabel?: string, onAction?: () => void, persistent?: boolean, autoHideMs?: number }`.
     - Cancels any prior auto-hide timer; clears `#alertActions`.
     - Populates `#alertText` via `textContent`.
     - If `opts.linkUrl`: appends `<a class="btn-xs btn-colab" target="_blank" rel="noopener noreferrer" data-action="toast-open-colab">` with `href = opts.linkUrl`, `textContent = opts.linkLabel || "Open Colab ↗"`.
     - If `opts.actionLabel && typeof opts.onAction === "function"`: appends `<button type="button" class="btn-xs btn-amber" data-action="toast-action">` wired to `opts.onAction`.
     - Sets `banner.className = "banner show " + kind`.
     - Auto-hide discipline: NEVER auto-dismisses when `opts.persistent === true`, `kind === "error"`, `opts.linkUrl` is present, or `opts.actionLabel` is present. Only sets a cancellable `autoHideMs` timer when explicitly requested for routine non-blocking status toasts (e.g., `autoHideMs: 6000` on `"Opened in Colab"` / `"Auto-Run started"`).
3. **Helper `openColabTabWithFallback(colabUrl, preopenedTab) -> boolean`:**
   - If `!colabUrl`: closes `preopenedTab` if open, returns `false`.
   - If `preopenedTab && !preopenedTab.closed`: navigates `preopenedTab.location.href = colabUrl`, returns `true`.
   - Else calls `const w = window.open(colabUrl, "_blank", "noopener,noreferrer"); return Boolean(w && !w.closed);`.
4. **Refactored `launchKcColabRun(mode, opts)` & `launchSwapColab(mode, opts)`:**
   - Removes all `#kcColabRunPanel` / `#swapColabRunPanel` DOM mutations and verbose `Synced <notebook> ... for ep_... to Google Drive and opened in Colab!` text.
   - On `open_tab` success:
     - `const opened = openColabTabWithFallback(colabUrl, preopenedTab);`
     - If `opened`: `showAlert("Opened in Colab", "success", { autoHideMs: 6000 });`
     - If `!opened`: `showAlert("Popup blocked — click Open Colab to continue.", "warn", { linkUrl: colabUrl, linkLabel: "Open Colab ↗", persistent: true });`
   - On `autorun` success:
     - `showAlert("Auto-Run started", "success", { autoHideMs: 6000 });`
     - `pollKcColabStatus();`
   - On `DRIVE_AUTH_REQUIRED` error:
     - Shows `#connectDriveColabBtn` in topbar.
     - Calls `showAlert("Connect Google Drive to open notebooks in Colab.", "warn", { actionLabel: "Connect Google Drive", onAction: () => beginGoogleSignIn(false), persistent: true })`.
   - On other errors: `showAlert(errMsg, "error", { persistent: true });`.
5. **Inline `Stop Auto-Run` & Refactored `renderKcColabRunner(status)`:**
   - Place `#kcStopColabAutorunBtn` (`style="display:none;"`) in Ref2VA `.approve-bar` next to `#kcAutorunColabBtn`, and `#swapStopColabAutorunBtn` (`style="display:none;"`) in `#swapApproveBar` next to `#swapAutorunColabBtn`.
   - `renderKcColabRunner(status)`:
     - Sets `kcState.colabStatus = s`.
     - Shows `#kcStopColabAutorunBtn` and `#swapStopColabAutorunBtn` iff `Boolean(s.active)`; disables them when `s.state === "stopping"`.
     - Updates `#kcAutorunColabBtn` / `#swapAutorunColabBtn` label to `"Auto-Run Active..."` (or normal label via `updateKcApproveBar()` / `updateSwapApproveBar()` when inactive).
   - `stopKcColabAutorun()`: disables both `#kcStopColabAutorunBtn` and `#swapStopColabAutorunBtn`, posts `POST ${chApi("/colab/stop")}`, updates via `renderKcColabRunner()`, shows concise `"Stopping Auto-Run..."` toast, and polls status.

#### Section 2.2.3: Collapsible History Accordions (Closed by Default, Zero Media Overhead)
1. **State:** Add `episodesOpen: false` to `kcState` and `jobsOpen: false` to `swapState`.
2. **Accordion HTML:**
   - `#kcEpisodesAccordion`:
     - Header `<button id="kcEpisodesToggleBtn" type="button" class="accordion-trigger" aria-expanded="false" aria-controls="kcEpisodesBody">` containing `.accordion-chevron` (`▸`), `.panel-title` (`Recent GCS Episodes & Feed Curation`), and `#kcEpisodesCountBadge` (`(0)`).
     - Body `<div id="kcEpisodesBody" class="accordion-body" hidden><div id="kcEpisodesList" class="panel-body ep-list-body"></div></div>`.
   - `#swapJobsAccordion`:
     - Header containing `<button id="swapJobsToggleBtn" type="button" class="accordion-trigger" aria-expanded="false" aria-controls="swapJobsBody">` (chevron `▸`, `Recent Swap Jobs & In-App Review`, `#swapJobsCountBadge` `(0)`) AND sibling `<button id="swapRefreshJobsBtn" type="button" class="btn-xs">Refresh Jobs</button>`.
     - Body `<div id="swapJobsBody" class="accordion-body" hidden><div id="swapJobsList" class="panel-body"></div></div>`.
3. **Accordion Controllers:**
   - `setKcEpisodesAccordionOpen(open: boolean)`:
     - Updates `kcState.episodesOpen = Boolean(open)`.
     - Syncs `#kcEpisodesToggleBtn` `aria-expanded`, chevron (`▾` / `▸`), and `#kcEpisodesBody.hidden = !kcState.episodesOpen`.
     - On close (`!open`): immediately invokes `epHoverPreview.stop()` and clears `#kcEpisodesList.textContent = ""` (zero DOM media elements).
     - On open (`open`): invokes `renderKcEpisodes()`.
   - `setSwapJobsAccordionOpen(open: boolean)`:
     - Updates `swapState.jobsOpen = Boolean(open)`.
     - Syncs `#swapJobsToggleBtn` `aria-expanded`, chevron (`▾` / `▸`), and `#swapJobsBody.hidden = !swapState.jobsOpen`.
     - On close (`!open`): pauses & clears `src` on every `<video>` inside `#swapJobsList` (`v.pause(); v.removeAttribute("src"); v.load();`), then clears `#swapJobsList.textContent = ""`.
     - On open (`open`): invokes `renderSwapJobs()`.
   - `refreshSwapJobsOnly()` (new click handler for `#swapRefreshJobsBtn`):
     - Calls `ev.stopPropagation()`.
     - Fetches `GET ${chApi("/swap/jobs")}`, assigns `swapState.jobs = res.swap_jobs || []`, and calls `renderSwapJobs()` WITHOUT modifying `swapState.jobsOpen`!
   - **Channel Switch & Workspace Switch Reset:**
     - In `loadKnightcoreChannel(targetChannelId, opts)`: track `const prevChannelId = kcState.channelId; const isChannelChange = !prevLoaded || Boolean(opts.clearDraft) || (prevChannelId !== cid);`. When `isChannelChange` is `true`, explicitly call `setKcEpisodesAccordionOpen(false)` and `setSwapJobsAccordionOpen(false)`.
     - In `setStudioWorkspace(mode)`: always call `epHoverPreview.stop()`.

#### Section 2.2.4: Human Episode Naming, Small Poster Thumbnail & Singleton Hover Video Preview Controller
1. **Helper `isRawEpisodeSlugJS(raw: string) -> boolean`:**
   - Returns `/^ep_\d{8,14}(?:_[a-z0-9]+)?$/i.test(String(raw || "").trim())`.
2. **Helper `formatEpisodeHumanTitle(ep: Object) -> string`:**
   - Priority 1: `const title = String(ep.title || (ep.video_meta && ep.video_meta.title) || "").trim();` -> if non-empty and `!isRawEpisodeSlugJS(title)`, return `title`.
   - Priority 2: `const desc = String(ep.description || (ep.video_meta && ep.video_meta.description) || "").trim();` -> extract first non-empty line, clean whitespace, truncate to `<= 72` chars at word boundary with `"…"` if longer; if non-empty and `!isRawEpisodeSlugJS(phrase)`, return `phrase`.
   - Priority 3: `const ts = ep.created_at || (ep.video_meta && ep.video_meta.created_at) || ep.modified_time || ""; const d = fmtDate(ts);` -> if `d`, return `` `Untitled — ${d}` ``.
   - Priority 4: return `"Untitled"`.
3. **Helper `formatEpisodeCreatorLine(ep: Object) -> string`:**
   - `const c = String(ep.creator || (ep.video_meta && ep.video_meta.creator) || "").trim();`
   - Returns `c || "Anonymous"`.
4. **Singleton `epHoverPreview` Controller:**
   - **Properties:** `intentTimer: null`, `pendingBox: null`, `activeBox: null`, `activeVideo: null`, `HOVER_INTENT_MS: 150`.
   - **`schedule(boxEl, previewUrl)`:**
     - Guards: returns if `!previewUrl || !kcState.episodesOpen`. Returns if `this.activeBox === boxEl && this.activeVideo`.
     - Clears any existing `intentTimer`.
     - If `this.activeBox && this.activeBox !== boxEl`, calls `this.stop()` immediately (`<= 1` active decoder invariant).
     - Sets `this.pendingBox = boxEl` and schedules `this.intentTimer = setTimeout(() => this._mount(boxEl, previewUrl), this.HOVER_INTENT_MS)`.
   - **`_mount(boxEl, previewUrl)`:**
     - Guards: aborts if `!kcState.episodesOpen || !boxEl.isConnected || this.pendingBox !== boxEl`.
     - Calls `this.stop()` defensively.
     - Creates `<video class="ep-thumb-video" muted loop playsinline autoplay preload="auto" aria-hidden="true">`.
     - Binds `onerror` -> silent `this.stop()` (zero uncaught exceptions; restores static poster cleanly).
     - Binds `playing` / `canplay` -> `boxEl.classList.add("is-playing")`.
     - Sets `vid.src = previewUrl`, appends `vid` to `boxEl`, stores `this.activeBox = boxEl; this.activeVideo = vid`.
     - Invokes `const playPromise = vid.play(); if (playPromise && typeof playPromise.catch === "function") playPromise.catch(() => {});`.
   - **`cancel(boxEl)`:**
     - If `this.pendingBox === boxEl`, cancels `intentTimer` and clears `pendingBox`.
     - If `this.activeBox === boxEl`, calls `this.stop()`.
   - **`stop()`:**
     - Cancels `intentTimer`, clears `pendingBox`.
     - If `this.activeVideo`: clears `onerror`/`onplaying`/`oncanplay`, calls `pause()`, `removeAttribute("src")`, `load()`, `.remove()`, sets `activeVideo = null`.
     - If `this.activeBox`: removes `.is-playing`, sets `activeBox = null`.
   - Also bind `mouseleave` on `#kcEpisodesList` -> `epHoverPreview.stop()`.
5. **Upgraded `renderKcEpisodes()`:**
   - Always updates `#kcEpisodesCountBadge.textContent = "(" + kcState.episodes.length + ")"`.
   - Always calls `epHoverPreview.stop()` before mutating `#kcEpisodesList`.
   - If `!kcState.episodesOpen`: sets `#kcEpisodesList.textContent = ""` and returns immediately!
   - If `!kcState.episodes.length`: renders `<div class="ep-empty-msg">No episodes yet.</div>` and returns.
   - Iterates `kcState.episodes.slice(0, 50)`:
     - Determines `previewUrl = ep.preview_video_url || ep.web_video_url || ep.watermarked_media_url || ep.master_media_url || ""` and `isRendered = Boolean(previewUrl || ep.has_web_video || ep.has_master)`.
     - Builds compact `.ep-thumb-box` (`68px × 68px`, `flex-shrink: 0`, `background: #07080c`, `border-radius: 6px`, `overflow: hidden`, `position: relative`, `data-episode-id`, `data-rendered`):
       - **Rendered + `ep.poster_url`:** `<img class="ep-thumb-img" src="${ep.poster_url}" alt="${humanTitle}" loading="lazy" decoding="async">` + tiny play indicator badge `.ep-thumb-play-cue`. On `img.onerror`, replaces with neutral inline SVG film placeholder (zero broken `<img>`).
       - **Rendered + no `ep.poster_url`:** neutral inline SVG film placeholder + `.ep-thumb-play-cue`.
       - **Pending (`!isRendered`):** `.ep-thumb-placeholder.is-pending` showing crisp `Pending` (zero `<img>`, zero hover listeners).
     - If `isRendered && previewUrl`:
       - Adds `.has-preview`, binds `pointerenter`/`mouseenter` -> `epHoverPreview.schedule(thumbBox, previewUrl)` and `pointerleave`/`mouseleave` -> `epHoverPreview.cancel(thumbBox)`.
     - Builds `.ep-info`:
       - Primary `.ep-title` (`textContent = formatEpisodeHumanTitle(ep)`).
       - Secondary `.ep-subline`: `<span class="ep-creator">${formatEpisodeCreatorLine(ep)}</span>` + (ONLY when `!isRendered`: `<span class="ep-pending-pill">Pending Render</span>`).
     - Preserves all working row actions (`Open in Colab (<profile>) ↗`, `Auto-Run ▶`, `.ipynb ↓`, `Watermark 3s` / `Re-Watermark 3s`, `Watermarked ↗`, `GCS ↗`) while **OMITTING** retired `+ Queue`.
     - Appends `buildFeedCurationBar(...)` when `ep.has_master || ep.has_web_video || ep.video_meta`, and wires `onMutated(patch)` to live-update `titleEl.textContent = formatEpisodeHumanTitle(ep)` and `creatorEl.textContent = formatEpisodeCreatorLine(ep)` immediately!

---

## 3. Dependency Graph & Execution DAG

### 3.1 Dependency Graph (Mermaid)

```mermaid
flowchart TD
    T1["T1: Backend Episode Listing & Covering Metadata\n(platodoom/channels.py)"]
    T2["T2: Studio HTML/CSS Declutter & Crash-Landmine Purge\n(platodoom/films.py — §2.1 #1-#26)"]
    T3["T3: Streamlined Colab Toast, Popup Fallback, Drive Connect & Inline Stop\n(platodoom/films.py — §2.2)"]
    T4["T4: Collapsible History Accordions + Swap Lazy Mount\n(platodoom/films.py — §2.3)"]
    T5["T5: Human Episode Naming, Lazy Poster Thumbnails & epHoverPreview\n(platodoom/films.py — §2.4)"]
    T6["T6: JS Syntax Check (node --check) & Existing Test Parity Updates\n(test_batch_architecture_and_ui.py, test_colab_drive_notebook_sync.py)"]
    T7["T7: New FS-034 Automated Test Suite\n(tests/test_fs034_studio_declutter_and_previews.py)"]
    T8["T8: Full Regression Suite (pytest across FS-028/030/031/033/batch/colab/FS-034)"]
    T9["T9: Live Browser Runtime Verification via Playwright MCP\n(Isolated FilmsLocalServer + real JPEG/MP4 media + hover/collapse/toast/0-clutter audit)"]
    T10["T10: Clean Shutdown, Artifact Hygiene (.playwright-mcp removed) & Final Commit"]

    T1 --> T5
    T2 --> T3
    T2 --> T4
    T4 --> T5
    T3 --> T6
    T5 --> T6
    T1 --> T7
    T6 --> T7
    T7 --> T8
    T8 --> T9
    T9 --> T10
```

### 3.2 Execution Schedule (Sequential Gates vs. Parallelizable Paths)

Because Stage 3 runs with a **single owner (`architecture-implementer`)** in one worktree, tasks follow this exact dependency-respecting execution order with clear batching boundaries:

| Stage / Phase | Task IDs | Mode | Concrete Scope & Exit Gate (`{correct required outputs}`) |
| :--- | :---: | :---: | :--- |
| **Phase 1 — Backend Metadata & Preview Contract** | `T1` | Independent (can run before or alongside `T2`) | Edit [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/channels.py): add `_build_episode_custom_metadata()`, pass `custom_metadata` in `publish_episode_manifest()`, upgrade `list_episodes()` with concurrent `list_objects` + `read_catalog`, bounded parallel JSON fallback (`max_workers=8`), `created_at`, `preview_video_url`, `is_rendered`, and strict zero-binary-download invariant. |
| **Phase 2 — Studio UI Declutter & JS Safety** | `T2` | Sequential base for `T3`/`T4` | Edit [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/platodoom/films.py): remove all 26 §2.1 clutter items (HTML/CSS/JS), eliminate all 9 unguarded JS dereference landmines, remove dead studio Batch Queue controller & boot `refreshBatchQueue(true)`, keep `function refreshKcDraftHealthBadge() {}` no-op, update `L21208` CLI print. |
| **Phase 3 — Colab Feedback & Collapsible Accordions** | `T3`, `T4` | Logical siblings in `platodoom/films.py` | Implement `showAlert(msg, kind, opts)` with `#alertActions`, `#connectDriveColabBtn` in `#authBox`, `openColabTabWithFallback()`, inline `#kcStopColabAutorunBtn` / `#swapStopColabAutorunBtn`, slimmed `renderKcColabRunner()`, and both collapsed-by-default keyboard-accessible accordions (`#kcEpisodesAccordion`, `#swapJobsAccordion`) with `refreshSwapJobsOnly()`. |
| **Phase 4 — Episode Naming, Thumbnails & Hover Preview** | `T5` | Depends on `T1` & `T4` | Implement `isRawEpisodeSlugJS()`, `formatEpisodeHumanTitle()`, `formatEpisodeCreatorLine()`, `epHoverPreview` singleton (`150 ms` debounce, `<= 1` decoder, silent error recovery, immediate stop on leave/collapse/switch), `.ep-thumb-box` CSS & 3-state rendering, and live `onMutated` row title/creator updates in `renderKcEpisodes()`. |
| **Phase 5 — Syntax Gate & Test Suite Updates** | `T6`, `T7` | Sequential after `T5` | 1. Run `node --check` on extracted inline `<script>` (exit 0).<br>2. Update strictly `tests/test_batch_architecture_and_ui.py` (`L1262-L1266`) and `tests/test_colab_drive_notebook_sync.py` (`L531-L533`).<br>3. Write `tests/test_fs034_studio_declutter_and_previews.py` covering:<br>   - Zero occurrences of all §2.1 & §5 banned strings/IDs in rendered studio HTML.<br>   - `list_episodes()` returns `title`, `creator`, `description`, `created_at`, `poster_url`, `preview_video_url` for: cataloged rendered, uncataloged rendered, missing-`video_meta.json` rendered, new FS-034 pending (`0` extra GETs), and legacy pre-FS-034 pending episodes (parallel bounded GETs, `<= 1.5 s` for 50 episodes, `0` binary media downloads).<br>   - `poster_url` is `None` when `poster_*.jpg` absent (never points at `.mp4`).<br>   - `preview_video_url` falls back `web_*.mp4` -> `*_watermarked.mp4` -> `master_*.mp4` -> `None`.<br>   - Backend `/api/batch/*` and `/api/server/stop` routes remain functional. |
| **Phase 6 — Full Automated Regression Gate** | `T8` | Sequential gate | Run `pytest` on `tests/test_fs034_studio_declutter_and_previews.py`, `tests/test_batch_architecture_and_ui.py`, `tests/test_colab_drive_notebook_sync.py`, `tests/test_fs028_visual_styles_and_zero_lora.py`, `tests/test_fs030_visual_retention_controls.py`, `tests/test_fs031_per_clip_dialogue_controls.py`, `tests/test_fs033_wipe_and_metadata.py` — **100% pass, 0 regressions**. |
| **Phase 7 — Live Browser Runtime Verification (Playwright MCP)** | `T9` | Final empirical gate | Boot an isolated `FilmsLocalServer(port=0)` against a local instrumented GCS server seeded with real tiny valid JPEG posters + real tiny valid faststart MP4 clips (generated via `ffmpeg`) covering rendered-with-title, rendered-blank-title, rendered-no-poster, pending-episode, and swap-job states. Verify via `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_click`, `browser_hover`, `browser_take_screenshot`, `browser_console_messages`):<br>1. **0 console `{errors}`** across Reference Library, Channels Studio, Character Swap Studio.<br>2. **0 leaked §2.1/§5 clutter items** in live rendered DOM across all 3 views.<br>3. **Both accordions start `aria-expanded="false"`** with **`0`** episode thumbnail fetches, **`0`** episode/swap video fetches, and **`0`** `/api/batch/queue` requests on boot & channel switch.<br>4. **Swap `Refresh Jobs`** updates jobs without toggling collapsed state.<br>5. **Expanding `Recent GCS Episodes`**: renders human episode titles (0 raw `ep_...` slugs), displays visible non-broken `poster_*.jpg` (`naturalWidth > 0`) for rendered rows, neutral placeholder for no-poster row, and `Pending Render` badge for pending row — with **`0`** video fetches before hover.<br>6. **Hovering (`browser_hover`) a rendered thumbnail**: mounts and plays **`1`** muted looping `<video>` decoder (`<= 800 ms`, `<= 1` total `<video>` in DOM); unhovering / collapsing accordion immediately unmounts it (`0` active `<video>` decoders).<br>7. **Popup-blocked Colab launch & Drive OAuth missing**: toast surfaces persistent clickable `Open Colab ↗` link and actionable `Connect Google Drive` button.<br>8. **Working creative controls spot-check**: toggle upload as-is, switch visual style, select render profile, edit metadata inline -> verify live row title updates immediately. |
| **Phase 8 — Cleanup & Handoff** | `T10` | Sequential final | Call `browser_close`, stop temporary local servers, verify `git status` contains ZERO `.playwright-mcp/`, scratch artifacts, or out-of-scope edits, and commit cleanly. |

---

## 4. Verification Checklist of `{correct required outputs}` (FS-034 §5 Alignment)

Implementation is `{sufficient}` ONLY when ALL of the following objectively measurable outputs are observed:
1. **Zero Clutter Leak:** Automated HTML test AND live Playwright DOM audit confirm **0** occurrences of every retired §2.1 / §5 string and element ID across Reference Library, Channels/Ref2VA Studio, and Character Swap Studio.
2. **Zero Runtime `{errors}`:** `node --check` exits `0` AND Playwright `browser_console_messages` reports `0` JS errors across all views and interactions.
3. **Zero Idle Media / Batch Network Overhead:** Server request telemetry confirms `0` `/api/files/*/thumbnail` (for history items), `0` `/api/files/*/media`, and `0` `/api/batch/queue` requests on fresh page load and channel switch while accordions are collapsed.
4. **Accordion Integrity:** Both `Recent GCS Episodes & Feed Curation` and `Recent Swap Jobs & In-App Review` render with `aria-expanded="false"`, toggle smoothly on click/keyboard, reset closed on channel switch, and keep `Refresh Jobs` independent of collapse state.
5. **Human Naming & Visual Preview Fidelity:** Expanded episodes show human `Title` (or clean `description` / `Untitled — <date>` fallback, zero `ep_...` slugs), non-broken lazy `poster_*.jpg` thumbnails, muted looping hover `<video>` starting within `<= 800 ms` with strictly `<= 1` active decoder on hover and `0` on unhover/collapse.
6. **Streamlined Colab Launch Recovery:** Normal Colab launch shows concise toast (`Opened in Colab` / `Auto-Run started`); popup-blocked launch displays a persistent clickable `Open Colab ↗` link; missing Drive OAuth displays an actionable `Connect Google Drive` control; active Auto-Run exposes an inline `Stop Auto-Run` button.
7. **Zero Regressions:** All FS-028, FS-030, FS-031, FS-033, Colab Drive Sync, Batch API, and Bundle Parity tests pass 100%, with zero edits to out-of-scope files.

