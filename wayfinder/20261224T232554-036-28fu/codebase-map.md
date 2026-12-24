# Codebase & Dataflow Map — Functional Specification 033 (Run 1 of 3)

**Scope:** Full Generated Video Wipe (`gs://platodoom-films`) & Canonical Human Video Metadata (`Creator`, `Title`, `Description`) Across `platodoom films`, `{Web Delivery Packaging}`, All 5 Colab Rendering Notebooks, Server Mac Public Web API, and Platodoom Social (`{Public TikTok-Style Website}`).  
**Domain Glossary Alignment:** Strictly aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).  
**Strict Scope Boundary:** Run 1 (`functional_specification_033.md`) ONLY. Strictly excludes Run 2 (`functional_specification_034.md`: `platodoom films` UI declutter, retiring `Stop Server`/`Batch Queue`/`Colab Render Runner`, collapsible Recent panels, thumbnails & hover previews) and Run 3 (`functional_specification_035.md`: full `platodoom films` control parity in Social `+ Create`, `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` namespace, Server Mac on-demand Colab runner).

---

## 1. Current Project Shape & Entry Points

### 1.1 Relevant Directory Structure
```text
platodoom-cli/
├── LANGUAGE.md                                  # Authoritative evaluation & PLATODOOM // FILMS glossary
├── functional_specification_033.md              # Run 1 requirements specification
├── bin/platodoom.mjs                            # Node CLI launcher + RUNTIME_BUNDLE_MANIFEST
├── platodoom/
│   ├── bundle.py                                # Runtime bundle manifest (enumerates bundled Python modules)
│   ├── cli.py                                   # Top-level CLI router (`platodoom films ...`, `platodoom web-api ...`)
│   ├── config.py                                # `~/.platodoom/config.json` schema & env resolution
│   ├── gcs_storage.py                           # GCS JSON API v1 client, OCC CAS, web delivery packaging, curation
│   ├── channels.py                              # Channel domain model, `validate_episode_manifest`, `ChannelGCSStore`
│   ├── character_swap.py                        # Swap V1.5 domain model, `validate_swap_job_manifest`, prompt refiner
│   ├── episode_compiler.py                      # Ref2VA multi-clip & single custom clip compiler (`episode.json` draft)
│   ├── films_colab.py                           # Colab notebook staging, manifest profile alignment, direct/batch launch
│   ├── watermark.py                             # 3s CRT watermark engine & `apply_watermark_on_gcs_object`
│   ├── batch_queue.py                           # GCS FIFO batch queue (`queue/{episodes,swap}/`), OCC claiming/leases
│   ├── gemini_compiler.py                       # Server Mac Gemini API compiler for website Custom Scene & Swap submissions
│   ├── web_api.py                               # Standalone SSH Server Mac HTTP API (`/api/web/*`) for Platodoom Social
│   └── films.py                                 # Local Studio server, REST API (`/api/channels/*`), embedded SPA HTML/JS, `run_films_cli`
├── server/
│   └── app.py                                   # Thin delegating entrypoint (`python3 -m server.app` -> `platodoom.web_api`)
├── scripts/
│   ├── web_api_server.py                        # Executable wrapper for `launchd`/Cloudflare Tunnel -> `run_web_api_cli`
│   └── migrate_drive_to_gcs.py                  # Migration & web-package backfill caller of `package_rendered_video_for_web`
├── notebooks/
│   ├── MiniMax_H3_Episode_Engine.ipynb          # {Direct Studio Notebook}: 30-step Realism / Base Ref2VA renderer
│   ├── MiniMax_H3_Prompt_Lab_Turbo8.ipynb       # {Direct Studio Notebook}: 8-step Turbo Ref2VA renderer
│   ├── MiniMax_H3_Episode_Batch.ipynb           # {FIFO Batch Notebook}: warm Ref2VA episode queue drainer
│   ├── MiniMax_H3_Character_Swap.ipynb          # {Direct Studio Notebook}: Character Swap V1.5 renderer
│   └── MiniMax_H3_Character_Swap_Batch.ipynb    # {FIFO Batch Notebook}: warm Character Swap queue drainer
├── web/                                         # {Public TikTok-Style Website} (GitHub Pages static SPA)
│   ├── index.html                               # Static shell & `<meta name="platodoom-gcs-bucket">` (currently drifted!)
│   ├── config.js                                # Public runtime config resolver (query > window > meta > default)
│   ├── css/{tokens,shell,feed,create,channels}.css
│   └── js/
│       ├── app.js                               # Bootstraps direct GCS catalog + non-blocking `/api/web/health`
│       ├── state.js                             # Lightweight reactive store
│       ├── gcs-feed.js                          # Direct GCS `feeds/catalog.json` loader, entry normalizer, channel builder
│       ├── player.js                            # Virtualized vertical feed player (`<= 3` `<video>` decoders, HUD overlay)
│       ├── channels-view.js                     # Channels cartridge directory renderer
│       ├── create-deck.js                       # `+ Create` UI (Custom Scene + Character Swap + Gemini Ortho preview)
│       └── api-client.js                        # Browser HTTP client for `/api/web/*`
├── .github/workflows/deploy-web.yml             # GitHub Pages deploy (injects optional `PUBLIC_GCS_BUCKET` / `PUBLIC_API_BASE_URL` into `web/index.html`)
└── tests/
    ├── test_web_api.py                          # Full fake GCS HTTP server (`_FullGCSServerState`) + Web API / frontend tests
    ├── test_batch_architecture_and_ui.py        # `LinearizableFakeGCSStore` + `FakeChannelStore` + Studio UI tests
    ├── test_batch_storage_and_compiler.py       # `_LinearizableGCSState` + batch queue / Gemini compiler tests
    └── test_scenes_sets_unification.py          # Channel sets + shared scenes unification tests
```

### 1.2 Active Entry Points & Runtime Configuration
1. **CLI Routing (`platodoom/cli.py:765-777`, `864-882`):**
   - `platodoom films <args...>` bypasses main REPL parser immediately at `platodoom/cli.py:765-768` and calls `platodoom.films.run_films_cli(raw_argv[1:])`.
   - `platodoom films` currently dispatches `open`, `swap`, `status`, `stop`, `modes`, `init-gcs`, `migrate-gcs` (`platodoom/films.py:20500-20795`).
   - `platodoom web-api <args...>` dispatches directly to `platodoom.web_api.run_web_api_cli(raw_argv[1:])` (`platodoom/cli.py:770-773`).
2. **Local Studio HTTP Server (`platodoom/films.py:17168-20218`):**
   - `FilmsLocalServer` runs a loopback `ThreadingHTTPServer` (`_QuietThreadingHTTPServer`) with CSRF + session cookie protection, serving the embedded single-page studio HTML (`_render_studio_html`, `platodoom/films.py:4256-16844`) and REST API routes under `/api/channels/<cid>/...`, `/api/files/...`, `/api/watermark/...`, `/api/batch/...`.
   - Pure-stdlib import invariant: `gcs_storage.py` and `watermark.py` avoid eager heavy imports to preserve `<= 500 ms` local cold boot.
3. **Standalone Server Mac Web API (`platodoom/web_api.py:1810-2420`):**
   - `WebApiHTTPServer` (default `127.0.0.1:8787`, exposed over HTTPS Cloudflare Tunnel) serves `/api/web/{health,channels,library,ortho/*,upload/video,submit/scene,submit/swap,jobs/<id>}` with strict CORS allowlist (`https://*.github.io` + localhost). Zero coupling to `platodoom/films.py`.
4. **Static GitHub Pages Frontend (`web/index.html`, `web/config.js`, `web/js/app.js`):**
   - Boots directly against public GCS (`https://storage.googleapis.com/<bucket>/feeds/catalog.json`) with zero SSH Server Mac dependency.
   - **Verified Bucket Drift Bug:** `web/index.html:9` hardcodes `<meta name="platodoom-gcs-bucket" content="platodoom-films-media" />`, whereas `web/config.js:9` declares `DEFAULT_GCS_BUCKET = 'platodoom-films'`. Because `web/config.js:46` resolves `queryBucket || winCfg.gcsBucket || metaBucket || DEFAULT_GCS_BUCKET`, the stale meta tag overrides the default unless `?bucket=...` or `.github/workflows/deploy-web.yml` (`vars.PLATODOOM_GCS_BUCKET`) overrides it.
5. **Runtime Bundle Constraint (`platodoom/bundle.py:129-181`, `bin/platodoom.mjs:117-169`):**
   - Both files maintain explicit `RUNTIME_BUNDLE_MANIFEST` lists of Python files copied into global runtime templates. Placing new canonical metadata helpers and the GCS wipe engine inside existing bundled module `platodoom/gcs_storage.py` avoids bundle manifest drift.

### 1.3 Live Empirical GCS Telemetry Snapshot (`gs://platodoom-films`, Read-Only Probe)
Verified directly against live `gs://platodoom-films` (project `drive-mcp-511223`, CORS configured = `true`):
- **`feeds/catalog.json`** (generation `1798099772524248`): **10 entries** across 3 channels:
  - `ice` (`display_title: "Ice-1"`): 1 video (`ep_20261224071934`, `title: "ep_20261224071934"`, `tags: ["ice", "scene", "9:16"]`, no `creator`, no `description`).
  - `knightcore` (`display_title: "knightcore — Candid Late-Night Physical Comedy"`): 5 videos.
  - `character-swap` (`display_title: "character-swap — Video-to-Video Character Swap (V1.5)"`): 4 videos.
- **Objects in Strict Deletion Scope (`98` total generated objects — well within `<= 500` / `<= 30s` budget):**
  - `channels/character-swap/jobs/`: **47 objects**
  - `channels/ice/episodes/`: **7 objects**
  - `channels/knightcore/episodes/`: **44 objects**
- **Objects in Strict Preservation Invariant (`21` non-generated objects + `feeds/catalog.json` atomic reset):**
  - `refs/`: **13 objects**
  - `studio_assets/`: **1 object** (`studio_assets/platodoom_logo.png`)
  - `channels/character-swap/channel.json`: **1 object**
  - `channels/character-swap/MiniMax_H3_Character_Swap.ipynb`: **1 object** (staged template directly under channel prefix — MUST be preserved!)
  - `channels/ice/channel.json`: **1 object**
  - `channels/ice/sets/`: **1 object**
  - `channels/knightcore/channel.json`: **1 object**
  - `channels/knightcore/sets/`: **2 objects**
  - `queue/`: **0 objects**, `submissions/`: **0 objects**

---

## 2. End-to-End Dataflow & Storage

### 2.1 Current Runtime Dataflows & Exact Leakage/Drop Points

#### Flow A — `platodoom films` Ref2VA Episode Creation → Colab → Packaging → Social Feed
1. **Studio UI (`platodoom/films.py`):**
   - **Custom Clip Builder:** `compileAndAddCustomClip()` (`L10067-10220`) calls `POST /api/channels/<cid>/clips/compile` and initializes `kcState.draft` (`L10135-10190`). Currently captures NO `creator`, `title`, or `description`.
   - **Seed Bank Montage:** `compileKcEpisode()` (`L13743-13845`) calls `POST /api/channels/<cid>/compile` -> `platodoom/episode_compiler.py:compile_episode_prompts()` -> `_validate_and_hydrate_compiled_clips()` (`L2675-2736`). Currently captures NO `creator`, `title`, or `description`.
   - **Publish / Direct Colab / Batch Enqueue:**
     - `kcPublishBtn` (`L14680-14705`) -> `POST /api/channels/<cid>/episodes/publish` (`L19382-19392`) -> `ChannelGCSStore.publish_episode_manifest()` (`platodoom/channels.py:8947-8984`).
     - `launchKcColabRun` (`L11767-11905`) -> `POST /api/channels/<cid>/colab/launch` (`L19616-19660`) -> `launch_episode_on_colab()` -> `stage_episode_colab_notebook()` (`platodoom/films_colab.py:1251-1340`) -> `store.publish_episode_manifest()`.
     - `enqueueKcEpisodeToBatch` (`L16614-16657`) -> `POST /api/channels/<cid>/batch/enqueue` (`L19687-19760`) -> `enqueue_studio_episode_job()` (`platodoom/batch_queue.py:849-942`) -> `store.publish_episode_manifest()`.
   - **Choke Point Drop:** `validate_episode_manifest()` (`platodoom/channels.py:5006-5670`) constructs a brand-new `out_ep` dict from an explicit whitelist of keys, silently stripping any unmodeled fields like `creator`, `title`, `description` before writing `channels/<cid>/episodes/<ep_id>/episode.json`.
2. **Colab Rendering Notebooks:**
   - `MiniMax_H3_Episode_Engine.ipynb` (Cell 6 `L610-622`), `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cell 5 `L731-744`), and `MiniMax_H3_Episode_Batch.ipynb` (Cell 5 `L679-693`) call their inline `package_and_publish_web_delivery(...)` passing `title=str(episode.get("premise") or ep_id)` (leaking raw premise / `[1] kc-seed-...` / `ep_...` ID!) and technical `auto_tags` (`["turbo8"]`, `[rp_id]`), with NO `creator` or `description`.
   - Inside each notebook's `package_and_publish_web_delivery(...)` (Cell 1): injects `raw_tags = [channel_id, video_kind, eff_aspect] + list(auto_tags or [])`, falls back `title` to `video_id`, writes `video_meta.json`, and projects to `feeds/catalog.json` without `creator` or `description`.

#### Flow B — `platodoom films` Character Swap Studio → Colab → Packaging → Social Feed
1. **Studio UI (`platodoom/films.py`):**
   - `buildSwapJobPayload()` (`L15410-15475`) builds `swap_job.json` payload for `publishSwapJobOnly()` (`POST /api/channels/<cid>/swap/jobs`, `L19444`), `launchSwapColab()` (`POST /api/channels/<cid>/colab/launch`), and `enqueueSwapJobToBatch()` (`POST /api/channels/<cid>/batch/enqueue`). Currently carries NO `creator`, `title`, or `description`.
   - `reloadSwapJobIntoComposer()` (`L15575-15621`) hydrates settings from a prior swap job (needs to preserve/hydrate metadata fields as well).
   - **Choke Point Drop:** `validate_swap_job_manifest()` (`platodoom/character_swap.py:1641-1906`) constructs a brand-new `out_manifest` dict from an explicit whitelist of keys, stripping any `creator`, `title`, or `description` before writing `channels/<cid>/jobs/<job_id>/swap_job.json`.
2. **Colab Rendering Notebooks:**
   - `MiniMax_H3_Character_Swap.ipynb` (Cell 5 `L1146-1158`) and `MiniMax_H3_Character_Swap_Batch.ipynb` (Cell 5 `L673-686`) call inline `package_and_publish_web_delivery(...)` passing `title=str(JOB_MANIFEST.get("raw_instruction") or JOB_MANIFEST.get("prompt") or ACTIVE_JOB_ID)[:160]` (leaking raw swap prompts!) and `auto_tags=[SWAP_STYLE, PROFILE_ID]`, with NO `creator` or `description`.

#### Flow C — Platodoom Social `+ Create` → Server Mac Web API → Gemini Compiler → Batch Queue
1. **Browser (`web/js/create-deck.js`, `web/js/api-client.js`):**
   - `CreateDeckController` (`create-deck.js:116-135`, `680-740`, `900-1080`) maintains `sceneDraft` and `swapDraft` without `creator`, `title`, or `description` fields/inputs.
   - `api-client.js:190-221` (`submitCustomScene`, `submitCharacterSwap`) posts JSON without `creator`, `title`, or `description`.
2. **Server Mac Web API (`platodoom/web_api.py`):**
   - `POST /api/web/submit/scene` (`L2229-2233`) -> `WebApiService.submit_custom_scene()` -> `_normalize_scene_submission_payload()` (`L1501-1584`): strips unknown keys, does not pass `creator`/`title`/`description`.
   - `POST /api/web/submit/swap` (`L2235-2239`) -> `WebApiService.submit_character_swap()` -> `_normalize_swap_submission_payload()` (`L1651-1725`): strips unknown keys, does not pass `creator`/`title`/`description`.
   - Enqueues `PENDING_COMPILE` job in `queue/{episodes,swap}/<batch_job_id>.json` (`batch_queue.py:enqueue_website_submission_job`), then invokes inline compilation (`gemini_compiler.py`) and `transition_compiled_job_to_queued()` (`batch_queue.py:1163-1285`).
3. **Gemini Compiler (`platodoom/gemini_compiler.py`):**
   - `compile_website_custom_scene_submission()` (`L530-750`) and `compile_website_swap_submission()` (`L753-928`) construct `raw_manifest` without `creator`, `title`, or `description` before passing to `validate_episode_manifest()` / `validate_swap_job_manifest()`.

#### Flow D — Retroactive Curation & On-Demand Watermark (`platodoom films` + GCS)
1. **Studio Listing (`platodoom/channels.py`):**
   - `ChannelGCSStore.list_episodes()` (`L8688-8818`) merges `channels/<cid>/episodes/` listing with `feeds/catalog.json` (falling back to `video_meta.json`). Currently returns `title`, `tags`, `hidden`, `video_meta` — does NOT surface `creator` or `description` at top level.
   - `ChannelGCSStore.list_swap_jobs()` (`L8986-9170`) merges `channels/<cid>/jobs/` listing with `feeds/catalog.json`, `video_meta.json`, `swap_job.json`, and `run_receipt.json`. Currently returns `hidden`, `tags`, `video_meta` — does NOT surface `creator`, `title`, or `description` at top level.
2. **Studio Curation UI & API (`platodoom/films.py` + `platodoom/gcs_storage.py`):**
   - `buildFeedCurationBar()` (`platodoom/films.py:11909-12024`) rendered inside both `renderKcEpisodes()` (`L12142`) and `renderSwapJobs()` (`L15889`) currently exposes only `Visible/Hidden`, `Tags`, and `Delete Video` — NO display or inline editor for `Creator`, `Title`, `Description`.
   - Backend routes (`platodoom/films.py:19158-19215`) expose only:
     - `POST /api/channels/<cid>/videos/<vid>/visibility`
     - `POST /api/channels/<cid>/videos/<vid>/tags`
     - `DELETE /api/channels/<cid>/videos/<vid>?video_kind=...`
   - `curate_catalog_video()` (`platodoom/gcs_storage.py:2915-3047`) supports only `action in ("set_visibility", "set_tags", "delete")`.
3. **On-Demand Watermark Re-Run (`platodoom/watermark.py`):**
   - `apply_watermark_on_gcs_object()` (`L1230-1269`) reads `existing_video_meta`, extracts only `eff_title`, and calls `package_rendered_video_for_web(..., title=eff_title)` without passing or preserving `creator` or `description`.
4. **Catalog Channel Summary Edge Case (`platodoom/gcs_storage.py:2662-2696`):**
   - `_recompute_catalog_channels()` currently drops every channel where `total_video_count == 0` (`if val["total_video_count"] > 0`). When `entries` is emptied (`[]`), `_recompute_catalog_channels()` returns `{}` instead of retaining active channels at `video_count: 0`, which causes Platodoom Social's Channels directory (`web/js/gcs-feed.js:145-167`) to show "NO ACTIVE CHANNELS" when the Server Mac backend is offline.

#### Flow E — Platodoom Social Feed Playback & Overlay (`web/`)
1. `fetchPublicCatalog()` (`web/js/gcs-feed.js:83-122`) fetches `https://storage.googleapis.com/<bucket>/feeds/catalog.json` directly from public GCS.
2. `normalizeCatalogEntry()` (`web/js/gcs-feed.js:41-81`) forces `title: String(raw.title || videoId).trim()` and omits `creator` and `description`.
3. `FeedPlayerController._buildSlideShell()` (`web/js/player.js:205-263`) renders:
   - Line 1 (`.lcd-channel-jump`): `` `CH: ${chLabel} // ${kindLabel} // ${aspectLabel}` ``
   - Line 2 (`.lcd-title-line`): `` `${entry.title || entry.video_id}${tagsPart}` `` where `tagsPart` concatenates ` · #tag1 #tag2 #tag3`.
   - No Creator line, no Description line, no suppression of technical IDs or raw prompt strings in legacy titles.

---

## 3. Existing Modules & Functions to Reuse

### 3.1 `platodoom/gcs_storage.py` (Single Source of Truth Storage, Packaging & Curation)
- **`FilmsGCSStore`** (`L851-2207`):
  - `list_objects(prefix: str, *, delimiter: Optional[str] = None, max_results: int = 1000) -> Dict[str, Any]` (`L1401-1444`): Returns `{"items": [...], "prefixes": [...]}` with strong global consistency and full pagination. **Reuse** for channel discovery (`list_objects("channels/", delimiter="/")`) and generated-object enumeration (`channels/<cid>/episodes/`, `channels/<cid>/jobs/`).
  - `get_json(object_path: str, *, default: Any = _MISSING_SENTINEL) -> Tuple[Dict[str, Any], str]` (`L1486-1514`): Returns `(parsed_dict, generation_str)`.
  - `put_json(object_path: str, payload: Mapping[str, Any], *, if_generation_match=None, custom_metadata=None, cache_control="no-cache, max-age=0") -> Dict[str, Any]` (`L2064-2084`).
  - `cas_update_json(object_path: str, mutator_fn: Callable[[Optional[Dict[str, Any]]], Dict[str, Any]], *, max_retries: int = 5, ...) -> Tuple[Dict[str, Any], str]` (`L2086-2148`): Enforces `ifGenerationMatch` OCC with truncated exponential backoff + jitter (`<= 5` retries / `409 CATALOG_CONCURRENCY_CONFLICT`). **Reuse** for atomic `feeds/catalog.json` wipe reset, `video_meta.json` metadata updates, and `episode.json`/`swap_job.json` metadata sync.
  - `delete_object(object_path: str, *, ignore_missing: bool = True) -> bool` (`L2150-2158`): Idempotent object deletion. **Reuse** for generated-video wipe.
- **`_build_catalog_entry_from_meta(meta: Mapping[str, Any], *, meta_path: str) -> Dict[str, Any]`** (`L2636-2659`): Projects `video_meta.json` fields into `feeds/catalog.json` entry. **Extend** with `creator`, `title`, `description`.
- **`_recompute_catalog_channels(entries, existing_channels=None) -> Dict[str, Dict[str, Any]]`** (`L2662-2696`): Recomputes per-channel `video_count` and `total_video_count`. **Extend** with an option (e.g. `preserve_empty_channels: bool = False`) and clear stale video-specific poster keys (`poster_path`, `public_poster_url`) when `video_count == 0`.
- **`_project_meta_into_catalog(gcs, meta_snapshot, *, meta_path) -> Tuple[Dict[str, Any], str]`** (`L2705-2745`): Atomic CAS upsert of single entry into `feeds/catalog.json`. **Reuse** unchanged once `_build_catalog_entry_from_meta` includes `creator`, `title`, `description`.
- **`package_rendered_video_for_web(gcs, *, local_master_or_active_mp4, channel_id, channel_title, video_id, video_kind, master_object_path, watermarked_object_path=None, watermarked=False, source="studio", title="", auto_tags=(), custom_tags=(), aspect_ratio=None, created_at=None) -> Dict[str, Any]`** (`L2765-2912`): Full topological packaging pipeline. **Extend** with `creator` & `description`, remove auto-tag injection and `video_id` title fallback, and preserve existing operator-edited metadata on re-package/watermark.
- **`curate_catalog_video(gcs, *, channel_id, video_id, video_kind, action, hidden=None, tags=None) -> Dict[str, Any]`** (`L2915-3047`): Single-writer CAS curation engine. **Extend** with `action="set_metadata"` accepting `creator`, `title`, `description` (plus optional manifest sync).

### 3.2 `platodoom/channels.py` & `platodoom/character_swap.py` (Manifest Validators & Domain Store)
- **`validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None) -> Dict[str, Any]`** (`platodoom/channels.py:5006-5670`): Canonical normalizer/validator for `episode.json`. **Extend** to validate & persist `creator`, `title`, `description`.
- **`ChannelGCSStore.list_episodes(channel_id)`** (`platodoom/channels.py:8688-8818`) and **`ChannelGCSStore.list_swap_jobs(channel_id)`** (`platodoom/channels.py:8986-9170`): Return episode/swap summaries for `platodoom films`. **Extend** to surface top-level `creator`, `title`, `description`.
- **`validate_swap_job_manifest(manifest, *, channel_id=None, refs_root_name=..., gcs_bucket=None) -> Dict[str, Any]`** (`platodoom/character_swap.py:1641-1906`): Canonical normalizer/validator for `swap_job.json`. **Extend** to validate & persist `creator`, `title`, `description`.

### 3.3 `platodoom/watermark.py`
- **`apply_watermark_on_gcs_object(gcs, *, source_object_path, ...) -> Dict[str, Any]`** (`L1055-1293`): Reads `existing_video_meta` at `L1136-1140` and calls `package_rendered_video_for_web()` at `L1252-1264`. **Extend** to pass through `creator`, `title`, `description` verbatim from `existing_video_meta`.

### 3.4 `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`
- **`_validate_and_hydrate_compiled_clips(...)` / `compile_episode_prompts(...)` / `compile_verbatim_episode(...)`** (`platodoom/episode_compiler.py:2675-3310`): Pass optional `creator`, `title`, `description` from `request` into compiled `episode.json` draft.
- **`WebApiService._normalize_scene_submission_payload()`** (`platodoom/web_api.py:1501-1584`) and **`_normalize_swap_submission_payload()`** (`L1651-1725`): Extract, validate (HTTP 400 on length overflow), and include `creator`, `title`, `description` in normalized submission payload.
- **`compile_website_custom_scene_submission()`** (`platodoom/gemini_compiler.py:530-750`) and **`compile_website_swap_submission()`** (`L753-928`): Propagate `creator`, `title`, `description` from `submission` into `raw_manifest`.

### 3.5 `platodoom/films.py` & `platodoom/cli.py`
- **`FilmsLocalServer._build_handler_class()`** (`platodoom/films.py:19158-19215`): Existing `/api/channels/<cid>/videos/<vid>/{visibility,tags}` and `DELETE /api/channels/<cid>/videos/<vid>` handlers. **Extend** with sibling `POST /api/channels/<cid>/videos/<vid>/metadata` route.
- **`buildFeedCurationBar(opts)`** (`platodoom/films.py:11909-12024`): Shared curation bar used by both `renderKcEpisodes()` (`L12142`) and `renderSwapJobs()` (`L15889`). **Extend** in one place so both Episode cards and Swap Job cards gain inline metadata viewing and editing!
- **`run_films_cli(argv, ...)`** (`platodoom/films.py:20500-20795`): Existing `init-gcs` / `migrate-gcs` CLI command handler (already dispatched by `platodoom/cli.py:765-768`). **Extend** with `wipe-videos` action (dry-run by default; requires explicit `--confirm-wipe`).

### 3.6 Platodoom Social Static Web App (`web/`)
- **`web/index.html:9`** & **`web/config.js:8-72`**: Reuse existing config cascade (`query > window > meta > default`), fixing meta tag default to `platodoom-films`.
- **`web/js/gcs-feed.js`**: Reuse `normalizeCatalogEntry()` (`L41-81`), `fetchPublicCatalog()` (`L83-122`), and `buildChannelDirectory()` (`L145-240`).
- **`web/js/player.js`**: Reuse `escapeHtml()` (`L47-54`), `FeedPlayerController._buildSlideShell()` (`L205-296`), and existing playback/mute/share/channel-jump/virtualization logic (`<= 3` decoders, `16:9` blurred canvas).
- **`web/js/create-deck.js`** & **`web/js/api-client.js`**: Reuse `CreateDeckController`, `submitCustomScene()`, and `submitCharacterSwap()`.

### 3.7 Existing Test Fixtures to Reuse
- `tests/test_web_api.py` (`_FullGCSServerState`, `L59`): In-memory GCS JSON API HTTP mock supporting `list_objects`, `get_json`, `put_json`, `ifGenerationMatch` CAS, `delete_object`, and full `WebApiHTTPServer` integration tests.
- `tests/test_batch_architecture_and_ui.py` (`LinearizableFakeGCSStore`, `L41`, `FakeChannelStore`, `L554`): Linearizable CAS fake GCS store + `FilmsLocalServer` HTTP/HTML test harness.
- `tests/test_batch_storage_and_compiler.py` (`_LinearizableGCSState`, `L63`): Fake GCS + `gemini_compiler` end-to-end test harness.

---

## 4. Required Code Edits, Additions & Callers

### 4.1 Genuinely Missing Components (New Additions)
1. **Canonical Human Video Metadata Helper (add to `platodoom/gcs_storage.py`):**
   - Constants: `MAX_VIDEO_CREATOR_LEN = 80`, `MAX_VIDEO_TITLE_LEN = 140`, `MAX_VIDEO_DESCRIPTION_LEN = 1000`, `DEFAULT_DISPLAY_CREATOR = "Anonymous"`, `DEFAULT_DISPLAY_DESCRIPTION = "No description available"`.
   - `normalize_video_metadata_field(field_name, raw_value, *, max_len, allow_newlines=False, strict=True) -> str` and `normalize_video_metadata(raw_or_kwargs, *, strict=True) -> Dict[str, str]`:
     - Trims leading/trailing whitespace; strips control characters (retaining `\n` and normalizing `\r\n`/`\r` -> `\n` only for `description`).
     - In `strict=True` mode: fails fast with `GCSStorageError("INVALID_VIDEO_METADATA", ..., status_code=400, details={"field": ..., "max_length": ..., "actual_length": ...})` if length exceeds limit (`80` / `140` / `1000`).
     - Rejects/cleans raw technical prompt/ID patterns when checking auto-generated fallback (never auto-populating `title` from `video_id`, `<Video 1>`, `<Picture 1>`, or `[1] kc-seed-...`).
     - Stores `""` (empty string) when omitted/whitespace-only.
2. **Operator-Safe Full Generated Video Wipe Engine (add to `platodoom/gcs_storage.py` + wire into `platodoom/films.py:run_films_cli`):**
   - `wipe_all_generated_videos(gcs: FilmsGCSStore, *, confirm_wipe: bool = False) -> Dict[str, Any]`:
     - **Dry-run by default (`confirm_wipe=False`):** Enumerates channels & deletable targets, counts preserved objects, and performs **`0` GCS mutations**.
     - **Strict Safety Allowlist Guard:** Every candidate deletion path MUST match `^channels/[a-z0-9][a-z0-9_-]*/(?:episodes|jobs)/.+` AND MUST NOT touch `refs/`, `studio_assets/`, `channels/<cid>/channel.json`, `channels/<cid>/sets/`, `channels/<cid>/music/`, or `channels/<cid>/*.ipynb`.
     - **Reverse-Topological Execution (`confirm_wipe=True`):**
       1. Discover all channel IDs (merging `feeds/catalog.json` `channels` + `channels/*/channel.json` via `list_objects("channels/", delimiter="/")`) and preserve clean channel metadata (`channel_id`, `display_title`, `video_count: 0`, `total_video_count: 0`, clearing stale video-specific `poster_path`/`public_poster_url`).
       2. **First (Atomic CAS):** Reset `feeds/catalog.json` via `cas_update_json()` to `{"schema_version": 1, "updated_at": ..., "channels": <reset_channels>, "entries": []}` — guaranteeing `0 ms` window of dangling catalog links.
       3. **Second (Idempotent Delete):** List and delete every object under `channels/<cid>/episodes/` for every discovered channel and every object under `channels/<cid>/jobs/` (including `channels/character-swap/jobs/`). Use bounded concurrency (e.g. `ThreadPoolExecutor(max_workers=8)`) or clean sequential deletion so `~100-500` objects complete well inside the `<= 30s` budget.
       4. Return deterministic audit receipt (`ok`, `dry_run`, `bucket`, `catalog_reset`, `catalog_generation`, `deleted_count`, `deleted_by_prefix`, `preserved_counts`, `elapsed_sec`). Second run returns `deleted_count: 0`, `ok: True`.
   - CLI wiring in `platodoom/films.py:run_films_cli()`:
     - Support `platodoom films wipe-videos [--bucket <name>] [--project <id>] [--credentials <path>] [--confirm-wipe] [--dry-run] [--json]`.
     - Note: Live execution against `gs://platodoom-films` with `--confirm-wipe` is a mandatory Run 1 deliverable (FS-033 §2.1.3 & §5.1) once verified!
3. **Retroactive Metadata Edit Endpoint & Inline Editor:**
   - Backend route `POST /api/channels/<cid>/videos/<vid>/metadata` in `platodoom/films.py` calling `curate_catalog_video(..., action="set_metadata", creator=..., title=..., description=...)`.
   - Inline metadata display + Edit/Save controls inside `buildFeedCurationBar()` in `platodoom/films.py`.

### 4.2 Required Modifications Across Existing Files & Every Upstream/Downstream Caller

| File | Exact Functions / Locations | Required Modifications & Caller Impact |
| :--- | :--- | :--- |
| `platodoom/gcs_storage.py` | `normalize_video_metadata*` (new), `wipe_all_generated_videos` (new), `_build_catalog_entry_from_meta` (`L2636`), `_recompute_catalog_channels` (`L2662`), `package_rendered_video_for_web` (`L2765`), `curate_catalog_video` (`L2915`) | 1. Add strict metadata normalizer/validator (`80`/`140`/`1000` chars, HTTP 400 on overflow, `""` when blank).<br>2. Add `creator`, `description` params to `package_rendered_video_for_web` (use `Optional[str] = None` so `None` preserves existing `video_meta.json` values on re-package/watermark while `""` initializes blank). Stop auto-injecting `[channel_id, kind_norm, eff_aspect, *auto_tags]` (`auto_tags: []`, `tags: custom_tags`). Never fallback `title` to `video_id`.<br>3. Include `creator`, `title`, `description` in `video_meta.json` and `_build_catalog_entry_from_meta()`.<br>4. Extend `curate_catalog_video()` with `action="set_metadata"`: fail-fast `404` if `video_meta.json` missing; CAS update `video_meta.json`; CAS project into `feeds/catalog.json`; update `episode.json` / `swap_job.json` if present (**Roundtrip Budget Note:** `get_json()` currently calls `head_object()` + `GET ?alt=media`; to keep metadata edit `<= 3` GCS JSON roundtrips & p95 `<= 1.5s` per FS-033 §3.2, minimize redundant `head_object` calls and/or run manifest update cleanly alongside `feeds/catalog.json` projection).<br>5. Add `wipe_all_generated_videos()` and ensure `_recompute_catalog_channels()` can preserve active channels at `video_count: 0` with stale poster fields cleared. |
| `platodoom/watermark.py` | `apply_watermark_on_gcs_object` (`L1230-1269`) | Extract `creator`, `title`, `description` from `existing_video_meta` (or pass `None` if `existing_video_meta` absent) into `package_rendered_video_for_web(...)` so watermark re-runs preserve all 3 human fields verbatim in `video_meta.json` and `feeds/catalog.json` (FS-033 §4.7). |
| `platodoom/channels.py` | `validate_episode_manifest` (`L5006-5670`), `ChannelGCSStore.list_episodes` (`L8688-8818`), `ChannelGCSStore.list_swap_jobs` (`L8986-9170`) | 1. Validate & store `creator`, `title`, `description` in `validate_episode_manifest()` (converting `GCSStorageError` to `FilmsValidationError` HTTP 400 if over length cap).<br>2. Surface top-level `creator`, `title`, `description` in `list_episodes()` (from `video_meta` / catalog entry, with `episode.json` fallback if needed) and `list_swap_jobs()` (from `video_meta` / catalog entry falling back to `job_manifest`). |
| `platodoom/character_swap.py` | `validate_swap_job_manifest` (`L1641-1906`) | Validate & store `creator`, `title`, `description` in `out_manifest` (fail-fast HTTP 400 `FilmsValidationError` on overflow; `""` when blank). |
| `platodoom/episode_compiler.py` | `_validate_and_hydrate_compiled_clips` (`L2675-2736`), `compile_verbatim_episode` (`L2740-2925`), `compile_episode_prompts` (`L3044-3295`) | Forward optional `creator`, `title`, `description` from `request` into the compiled episode draft manifest passed to `validate_episode_manifest()`. |
| `platodoom/films.py` | `_render_studio_html` (`L6380-6860`, `L9095-9300`, `L10067-10220`, `L11767-12160`, `L13743-13845`, `L14674-14715`, `L15410-15900`, `L16614-16710`), `_build_handler_class` (`L19158-19220`), `run_films_cli` (`L20500-20795`) | 1. **Creation-time inputs:** Add optional `Title`, `Creator`, `Description` fields in Ref2VA Episode Studio (shared cleanly across Custom Clip Builder & Seed Bank Montage, persisted in `kcState`, synced into `kcState.draft` before `kcPublishBtn`, `launchKcColabRun`, `enqueueKcEpisodeToBatch`, cleared on `kcResetDraftBtn`) and in Character Swap Studio (persisted in `swapState`, serialized in `buildSwapJobPayload()`, hydrated in `reloadSwapJobIntoComposer()`).<br>2. **Retroactive viewing & inline editing:** Render `Creator` (visual fallback `Anonymous`), `Title`, `Description` (visual fallback `No description available`) via safe DOM `textContent` (zero XSS) on Episode & Swap Job cards; add inline **Edit Metadata** / **Save Metadata** UI in `buildFeedCurationBar()` calling `POST /api/channels/<cid>/videos/<vid>/metadata` while preserving `Visible/Hidden` and `Delete Video`.<br>3. **API route:** Add `POST /api/channels/<cid>/videos/<vid>/metadata` calling `curate_catalog_video(..., action="set_metadata")`.<br>4. **CLI wipe command:** Add `wipe-videos` action in `run_films_cli()` (`--confirm-wipe`, `--dry-run`, `--bucket`, `--json`). |
| `platodoom/web_api.py` | `_normalize_scene_submission_payload` (`L1501-1584`), `_normalize_swap_submission_payload` (`L1651-1725`) | Extract, strictly validate (`<= 80` / `<= 140` / `<= 1000` -> HTTP 400 `WebApiValidationError`), and persist `creator`, `title`, `description` into normalized submission payloads (stored in `queue/{episodes,swap}/<id>.json` `submission_payload` and forwarded to `gemini_compiler.py`). |
| `platodoom/gemini_compiler.py` | `compile_website_custom_scene_submission` (`L530-750`), `compile_website_swap_submission` (`L753-928`) | Propagate `creator`, `title`, `description` from `submission` into `raw_manifest` so validated `episode.json` / `swap_job.json` preserves them into GCS & Colab batch rendering. |
| `web/index.html` | Line `9` | Change `<meta name="platodoom-gcs-bucket" content="platodoom-films-media" />` to `content="platodoom-films"`. (`.github/workflows/deploy-web.yml` continues honoring `inputs.gcs_bucket` / `vars.PLATODOOM_GCS_BUCKET` overrides.) |
| `web/js/gcs-feed.js` | `normalizeCatalogEntry` (`L41-81`) | Extract `creator: String(raw.creator || '').trim()`, `description: String(raw.description || '').trim()`, `title: String(raw.title || '').trim()` (do NOT default blank `title` to `videoId`). |
| `web/js/player.js` & `web/css/feed.css` | `_buildSlideShell` (`L205-263`) + HUD styles (`web/css/feed.css:202-270`) | 1. Strip `CH: <CHANNEL> // <KIND> // <ASPECT>` and `#<tag>` concatenations completely.<br>2. Render clean clickable Channel Pill (clean channel display name only — note: strip subtitle suffix after ` — ` if needed or use clean channel display name, e.g., `KNIGHTCORE`), **Creator** line (fallback `Anonymous`), **Title** line (omitted if blank or matches raw `video_id`, `ep_...`/`swap_...`, `<Video 1>`, `<Picture 1>`, `[1] kc-seed-`), and **Description** line (fallback `No description available`, readable contrast + clean overflow).<br>3. Strictly escape all metadata via `escapeHtml()` (zero XSS). Keep Mute, Share, tap-to-pause, snap-scroll, `<= 3` `<video>` decoders, and `16:9` blurred background intact. |
| `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css` | `CreateDeckController` (`L116-135`, `680-750`, `900-1080`, `1400-1549`), `submitCustomScene` (`L190-209`), `submitCharacterSwap` (`L211-221`) | Add optional `Creator` (`maxlength=80`), `Title` (`maxlength=140`), and `Description` (`maxlength=1000`) inputs to both `Custom Scene` and `Character Swap` modes; include them in `/api/web/submit/scene` and `/api/web/submit/swap` payloads; reset cleanly when starting a new clip. |
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | Cell 1 (`L569-820`), Cell 6 (`L610-622`) | Update inline `package_and_publish_web_delivery()` to accept & sanitize `creator`, `title`, `description`, write them to `video_meta.json` + `feeds/catalog.json`, preserve existing metadata on re-run, stop injecting technical `auto_tags` (`[channel_id, video_kind, eff_aspect]`), and never fallback `title` to `video_id`. Update Cell 6 call site to pass `creator`/`title`/`description` from `ACTIVE_EPISODE` (not `premise` or `ep_id`). |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | Cell 1 (`L493-744`), Cell 5 (`L731-744`) | Same `package_and_publish_web_delivery()` upgrade; update Cell 5 call site to pass `creator`/`title`/`description` from `episode` (not `premise` or `ep_id`) and drop `auto_tags=["turbo8"]`. |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | Cell 1 (`L1365-1618`), Cell 5 (`L679-693`) | Same `package_and_publish_web_delivery()` upgrade; update Cell 5 call site to pass `creator`/`title`/`description` from `episode_doc` (not `premise` or `ep_id`) and drop `auto_tags=[rp_id]`. |
| `notebooks/MiniMax_H3_Character_Swap.ipynb` | Cell 1 (`L496-745`), Cell 5 (`L1146-1158`) | Same `package_and_publish_web_delivery()` upgrade; update Cell 5 call site to pass `creator`/`title`/`description` from `JOB_MANIFEST` (not `raw_instruction`/`prompt`/`ACTIVE_JOB_ID`) and drop `auto_tags=[SWAP_STYLE, PROFILE_ID]`. |
| `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | Cell 1 (`L1363-1615`), Cell 5 (`L673-686`) | Same `package_and_publish_web_delivery()` upgrade; update Cell 5 call site to pass `creator`/`title`/`description` from `swap_manifest` (not `raw_instruction`/`active_swap_job_id`) and drop `auto_tags=[swap_style, profile_id]`. |
| `scripts/migrate_drive_to_gcs.py` | `run_drive_to_gcs_migration` (`L943-975`) | Update secondary caller of `package_rendered_video_for_web()` to read `creator`, `title`, `description` from `m_doc` instead of falling back to `premise`/`raw_instruction`/`prompt`/`vid`. |

### 4.3 Subtle Edge Cases & Callers to Watch
1. **Channel Pill Display Name Formatting:** Live `feeds/catalog.json` stores `channel_title` as `"knightcore — Candid Late-Night Physical Comedy"` and `"character-swap — Video-to-Video Character Swap (V1.5)"`, while custom channel `ice` stores `"Ice-1"`. In `web/js/player.js`, formatting the clickable channel pill from `entry.channel_title` by stripping any ` — <subtitle>` descriptor (or uppercasing the clean name before `—`, falling back to `entry.channel_id`) produces `KNIGHTCORE`, `CHARACTER-SWAP`, `ICE-1` cleanly without technical subtitles.
2. **Existing Tests & Backward Compatibility:** `grep` across `tests/` confirmed zero tests hardcoding `platodoom-films-media`, `CH: `, `// SCENE`, `// SWAP`, or `auto_tags`, so updating those behaviors will not break legacy assertions. Existing `set_visibility`, `set_tags`, and `delete` endpoints/actions must remain fully functional.
3. **Zero Unintended Edits Outside Run 1:** Do NOT modify `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, or begin Run 2 (`FS-034`) / Run 3 (`FS-035`) features.
