# System Architecture, Module Contracts & Execution DAG — `functional_specification_003.md`

**Run ID:** `20261204T185859-592-vnt0`  
**Authoring Role:** `architecture-planner`  
**Peer Alignment:** Synchronized with `storage-planner` (`wayfinder/20261204T185859-592-vnt0/storage-architecture.md`, Blackboard `seq=#1` & `seq=#2`)  
**Target GCP Project:** `986841091516` (`gs://<bucket>/`)  
**Governing Vocabulary:** [`LANGUAGE.md`](../../LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Executive Architectural Overview & Root-Cause Baseline Reconciliation

### 1.1 Architectural Objective
Transition **PLATODOOM // FILMS** (`platodoom films`, `platodoom films swap`, and all three `{Direct Studio Notebook}` templates) from a Google Drive API v3 + Drive FUSE architecture to `{GCS Single Source of Truth}` inside GCP project `986841091516`, while introducing:
1. **Zero-Drive Runtime & Headless Colab GCS Access:** Direct GCS REST/SDK operations locally and inside Google Colab with zero interactive Drive mount OAuth popups, zero embedded credentials in `.ipynb` files, and zero live dual-storage mirroring.
2. **Idempotent Read-Only Drive → GCS Migration:** Non-destructive transfer of `PLATODOOM_FILMS_REFS/*`, `PLATODOOM_FILMS/.assets/platodoom_logo.png`, and `PLATODOOM_FILMS/channels/*`, manifest URI rewriting (`drive_rel_path` / `drive_file_id` → `gcs_uri` + `object_path`), automatic backfill of `{Web Delivery Packaging}`, and deterministic verification receipts.
3. **Vertical `9:16` Default & `9:16 | 16:9` Selector:** Changing the Ref2VA default resolution from `1344×768` (`16:9`) to **`768×1344` (`9:16`)** (and `544×960` for 8-Step Turbo drafts), persisted per channel and per episode manifest while preserving pre-existing `16:9` episodes untouched.
4. **Automatic `{Web Delivery Packaging}` & Studio Feed Curation:** Deterministic generation of faststart H.264/AAC `web_<id>.mp4` (`<= 25%` of CRF 14 master size), non-black `poster_<id>.jpg` (`<= 150 KiB`, sampled strictly prior to the final 3.0s CRT collapse), `video_meta.json`, and optimistic-CAS `feeds/catalog.json`, paired with Studio **Visible/Hidden**, **Quick Tag Edit**, and reverse-topological **Delete** controls.
5. **Seed-Bank-Free `{Custom Clip Builder}` (`1..24` Independent Clips):** Clean workspace mode switcher (`Custom Clip Builder` vs. `Seed Bank Montage`) supporting independent clip-by-clip authoring (`1..9` visual refs, `0..3` voice refs `<= 15.0s`, `<= 12` combined refs, plain English situation, optional frame count & camera style) compiled via plain local headless `agy` (or `<= 200 ms` Verbatim bypass) with **all `craft-lookup` MCP preflights, queries, and UI labels completely removed** and zero cross-clip continuity state bloat.

### 1.2 Critical Root-Cause Baseline Reconciliation (Spec 001 & Spec 002 Working-Tree Hydration)
Empirical inspection of the host repository revealed why `codebase-map.md` reported Spec 001 (Character Swap V1.5 + SAM 3.1) and Spec 002 (3.0s Animated CRT Glitch `PLATODOOM` Watermark & Shutdown) missing in the Sandcastle git worktree:
- Worktrees are branched from committed `HEAD` (`1336143`), whereas **complete, verified Spec 001, Spec 002, and `voices/` category implementations already exist as uncommitted working-tree files in `/Users/diesel/Desktop/platodoom-cli/`**:
  - `/Users/diesel/Desktop/platodoom-cli/platodoom/character_swap.py` (1,702 lines)
  - `/Users/diesel/Desktop/platodoom-cli/platodoom/watermark.py` (1,031 lines)
  - `/Users/diesel/Desktop/platodoom-cli/platodoom/assets/platodoom_logo.png` (238,881 bytes RGBA PNG)
  - `/Users/diesel/Desktop/platodoom-cli/notebooks/MiniMax_H3_Character_Swap.ipynb` (6 cells, 96 KB)
  - Updated Spec 001/002 versions of `platodoom/channels.py` (5,982 lines, including `voices` validation & swap job manifests), `platodoom/episode_compiler.py` (2,950 lines, including `<Audio 1..3>` voice compilation), `platodoom/films_colab.py` (1,676 lines, including `stage_swap_colab_notebook` & `launch_swap_on_colab`), `platodoom/films.py` (15,560 lines, including Character Swap UI, `voices` library tab, and on-demand watermark job manager), `platodoom/session.py`, `platodoom/config.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, and `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`.
- **Mandatory DAG Phase 0 Rule:** Neither Stage 3 implementer may reinvent Spec 001 or Spec 002 from scratch. In Phase 0, each implementer hydrates **only its exclusively owned files** from `/Users/diesel/Desktop/platodoom-cli/` into its worktree before applying Spec 003 GCS, `9:16`, `{Web Delivery Packaging}`, and `{Custom Clip Builder}` changes.

### 1.3 First-Principles Physical & Arithmetic Budget Verification

| Budget Target | Spec Limit | Physical Model & Architectural Guarantee |
|---|---|---|
| **Server Cold Boot (`platodoom films`)** | `<= 500 ms` | `platodoom/films.py` imports stdlib only at module load (`~60–95 ms`). `google.cloud.storage`, `google.auth`, `PIL`, `numpy`, `selenium`, and `google.genai` are lazy-imported strictly inside worker/request methods. |
| **Single-Clip `agy` Compile** | `<= 25 s` target (`<= 55 s` hard cap) | Eliminating `check_agy_and_craft_lookup_preflight()` removes 2 subprocess spawns (`agy mcp list` + MCP JSON-RPC `tools/list` = `~1.5–4.0 s` dead latency). Single-clip prompt/output tokens are `~6×` smaller than 6-clip montage compilation (`~900` total tokens → `~8–18 s` decode, hard `timeout=55.0`). |
| **Single-Clip Verbatim Bypass** | `<= 200 ms` (`0` LLM calls) | Deterministic in-process regex parsing, `<Subject 1..K>` / `<Audio 1..M>` bijection check, and `r34l1sm` profile enforcement execute in `< 5 ms`. |
| **GCS Catalog & Prefix Listing** | `<= 1.5 s` warm (`<= 3.0 s` cold) | `feeds/catalog.json` (`<= 256 KiB` for 500 entries @ ~500 B/entry) loads in 1 HTTPS GET (`~90–180 ms`). Reference listing uses 1 GCS prefix list (`prefix="refs/"`) instead of 8 Drive folder-ID graph queries (`~120–300 ms`). `ThumbnailLRUCache` (`64 MiB` / `512` items, keyed by `(bucket, object_path, generation)`) serves warm thumbnails in `< 1 ms`. |
| **Colab Headless GCS Asset Fetch** | `<= 3.0 s` / clip (`0` OAuth popups) | Max `12` refs/clip (`<= 25 MiB`) fetched over GCP-internal Colab→GCS network (`200–800 MB/s`) via 8-thread `ThreadPoolExecutor` (`~0.2–0.6 s`) with VM-local `/content/gcs_cache/` deduplication and headless Colab Secret / scoped token auth. |
| **`9:16` vs `16:9` GPU Parity** | `0%` VRAM delta | `768 × 1344 = 1,032,192 px` (`24×32` by `42×32`) == `1344 × 768`; Turbo `544 × 960 = 522,240 px` (`17×32` by `30×32`) == `960 × 544`. Identical 3D latent token count (`T × H/8 × W/8`). |
| **Web Proxy + Poster Packaging** | `<= 3 s` (5s clip), `<= 8 s` (30s ep); `<= 25%` master size; poster `<= 150 KiB` | Single `libx264 -preset veryfast -crf 26` pass with dynamic `maxrate = min(1500k, floor(master_kbps * 0.22))` + 48 kHz AAC + `-movflags +faststart` encodes at `~200+ fps` (`~0.6 s` for 5s, `~3.2 s` for 30s) and guarantees `web_size <= 0.25 * master_size`. Poster samples `< duration - 3.1s` with luma check (`mean_luma >= 12`) to avoid black CRT shutdown frames. |
| **Streaming RAM Envelope** | `<= 16 MiB` steady-state RAM | Uploads, Range media streaming (`64 KiB` chunks), migration, and on-demand watermarking stream through `0o600` temp files (`8 MiB` GCS resumable chunks) with `try/finally` + `atexit` cleanup. |

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 System Architecture Diagram

```mermaid
flowchart TB
    subgraph Studio["Localhost Studio & CLI (platodoom films / migrate-gcs)"]
        CLI["platodoom/cli.py -> films.run_films_cli"]
        SRV["FilmsLocalServer (ThreadingHTTPServer)\nplatodoom/films.py"]
        UI["Studio SPA (_render_studio_html)\n• 9:16 | 16:9 Toggle\n• Custom Clip Builder | Seed Bank Montage\n• Feed Curation (Hide / Tags / Delete)\n• Character Swap & On-Demand Watermark"]
        CH["Channel & Manifest Domain\nplatodoom/channels.py + character_swap.py"]
        COMP["Prompt Compiler (Plain Headless agy)\nplatodoom/episode_compiler.py"]
        CLB["Headless Colab Stager & Auto-Run\nplatodoom/films_colab.py"]
        WM["CRT Watermark & Web Packager\nplatodoom/watermark.py + gcs_storage.py"]
        MIG["Read-Only Drive -> GCS Migrator\nscripts/migrate_drive_to_gcs.py"]
    end

    subgraph GCS["Unified GCS Bucket: gs://<bucket>/ (Project 986841091516)"]
        ASSETS["studio_assets/platodoom_logo.png"]
        REFS["refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/"]
        CHANS["channels/<cid>/\n• channel.json\n• sets/, music/\n• episodes/<ep_id>/{episode.json, clip_*, master_*, web_*, poster_*, video_meta.json}\n• jobs/<job_id>/{swap_job.json, sam_mask_preview_*, swap_*, web_*, poster_*, run_receipt.json, video_meta.json}"]
        CATALOG["feeds/catalog.json\n(OCC ifGenerationMatch CAS <= 5 retries)"]
        RESERVED["queue/{episodes,swap}/ (Spec 004)\nsubmissions/ (Spec 005)"]
    end

    subgraph Colab["Direct Studio Notebooks (Google Colab GPU)"]
        NB_EP["MiniMax_H3_Episode_Engine.ipynb\n(30-Step Realism, 9:16/16:9, 1..24 Clips)"]
        NB_TB["MiniMax_H3_Prompt_Lab_Turbo8.ipynb\n(8-Step Turbo Draft, 544x960 / 960x544)"]
        NB_SW["MiniMax_H3_Character_Swap.ipynb\n(Swap V1.5 + H3 Relay 2.0 + SAM 3.1)"]
    end

    DRV["Legacy Google Drive\n(Read-Only Source During One-Time Migration)"]

    CLI --> SRV
    CLI --> MIG
    UI <-->|"REST + HTTP 206 Range"| SRV
    SRV --> CH
    SRV --> COMP
    SRV --> CLB
    SRV --> WM
    CH -->|"platodoom/gcs_storage.py"| REFS
    CH -->|"platodoom/gcs_storage.py"| CHANS
    CH -->|"CAS Projection"| CATALOG
    WM -->|"platodoom/gcs_storage.py"| ASSETS
    WM --> CHANS
    WM --> CATALOG
    DRV -->|"Read-Only Stream + Checksum Skip"| MIG
    MIG -->|"Rewrite URIs + Backfill Web/Poster/Catalog"| GCS
    CLB -->|"Direct Local .ipynb Upload (Zero Drive API)"| Colab
    Colab <-->|"Headless Scoped Token / Colab Secret\n(Zero Drive Mount OAuth)"| GCS
```

### 2.2 End-to-End Runtime Dataflows

#### Flow A: GCS Configuration, Guided Initialization & Studio Media Streaming
1. **Boot & Lazy Config Resolution:** `platodoom films` boots `FilmsLocalServer` (`<= 500 ms`) reading `~/.platodoom/config.json` (`storage.gcs_bucket`, `storage.gcs_project_id` defaulting to `"986841091516"`, `storage.gcs_credentials_path`) plus `PLATODOOM_GCS_BUCKET` / `PLATODOOM_GCS_PROJECT` env overrides.
2. **Fail-Fast Readiness & Guided Setup (`GET /api/status`, `POST /api/config/gcs`, `POST /api/gcs/init`):**
   - Never silently falls back to Google Drive. If `gcs_bucket` or GCP credentials are missing/unreachable, `/api/status` returns explicit `gcs_ready: false` with `error_code` (`GCS_NOT_CONFIGURED` | `GCS_AUTH_REQUIRED` | `GCS_UNREACHABLE`) and Studio renders a clean GCS Bucket & Credentials setup banner.
   - `POST /api/gcs/init` verifies bucket existence in project `986841091516`, verifies authenticated read/write probe access, configures/verifies browser CORS (`GET`, `HEAD`, `OPTIONS` with `Range`, `Content-Range`, `Accept-Ranges`, `ETag` exposed headers for direct HTML5 media playback), ensures `studio_assets/platodoom_logo.png` and empty `feeds/catalog.json` (`ifGenerationMatch=0` if absent) exist, and returns structured diagnostics.
3. **Reference Upload & Seekable Byte-Range Streaming:**
   - Uploads to `people` (with optional `OrthoPreviewStagingStore` + `synthesize_frontal_person_ortho`), `scenes`, `assets/{props,weapons,vehicles}`, `videos` (`<= 250 MiB`, validated locally via `ffprobe` + 1st-frame JPEG cached), and `voices` (`2.0–15.0s`, `<= 25 MiB`, validated via `inspect_voice_audio_payload`) stream through `0o600` temp files to `gs://<bucket>/refs/<category>/...` honoring `conflict_policy` (`unique_suffix` default, `replace`, `ask` via `ifGenerationMatch=0`).
   - `GET /api/files/<url_encoded_object_path>/media` parses `Range: bytes=start-end` and `If-Range`, executes a single bounded GCS range GET (`open_range_stream`), and streams `64 KiB` chunks back with `HTTP 206 Partial Content`, `Accept-Ranges: bytes`, `Content-Range`, and `ETag` (`generation`).

#### Flow B: One-Time Idempotent Drive → GCS Migration (`platodoom films migrate-gcs`)
1. **Read-Only Source Discovery:** Uses existing `FilmsDriveClient` and `ChannelDriveStore` strictly in read-only mode (never calling Drive delete, trash, update, or create) to enumerate:
   - `PLATODOOM_FILMS/.assets/platodoom_logo.png` → `studio_assets/platodoom_logo.png`
   - `PLATODOOM_FILMS_REFS/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/*` → `refs/...`
   - `PLATODOOM_FILMS/channels/<cid>/{channel.json, sets/*, music/*, episodes/<ep_id>/*, jobs/<job_id>/*}` → `channels/<cid>/...`
2. **Idempotent Checksum/Size Transfer:** Compares Drive `(size, md5Checksum)` against GCS `(size, md5_hash)` via `head_object`. Identical objects are skipped with zero Drive download egress; missing/changed objects stream through a `0o600` temp file (`<= 16 MiB` RAM) to GCS and verify post-upload byte size + hash.
3. **Deterministic Manifest Rewriting:** After binary assets are verified in GCS, rewrites `drive_file_id` / `drive_rel_path` fields inside `channel.json`, `episode.json`, and `swap_job.json` to canonical `{ "gcs_uri": "gs://<bucket>/<object_path>", "object_path": "<object_path>", "generation": "<gen>" }`. Any Drive reference pointing to a missing/trashed Drive file is logged in `receipt.unresolvable_references` (never fabricating a broken `gs://` URI).
4. **Showcase Backfill:** For every migrated episode (`master_<ep_id>.mp4` or `draft_master_<ep_id>.mp4`) and swap job (`swap_<job_id>.mp4`) lacking `web_*.mp4`, `poster_*.jpg`, or `video_meta.json`, streams the archival master locally, executes `package_rendered_video_for_web(...)`, uploads companion artifacts, and projects into `feeds/catalog.json` via CAS.
5. **Receipt & Exit Code:** Writes machine-readable JSON receipt (`--receipt-out` / `.platodoom/migration_receipt_<ts>.json`) + human summary (`migrated_count`, `skipped_count`, `rewritten_manifests`, `backfilled_videos`, `unresolvable_references`, `errors`) and exits `0` iff `len(errors) == 0 and len(unresolvable_references) == 0` (non-zero on any verification failure).

#### Flow C: `{Custom Clip Builder}` (`1..24` Clips) & `9:16` Default Authoring
1. **Aspect Ratio Selection & Persistence:**
   - New channels and `knightcore` default to `aspect_ratio = "9:16"`:
     - `realism_30step`: **`768 × 1344`** (`1,032,192 px`)
     - `turbo_8step`: **`544 × 960`** (`522,240 px`)
   - Selecting `16:9` switches to **`1344 × 768`** (`realism_30step`) / **`960 × 544`** (`turbo_8step`).
   - Persists in `~/.platodoom/config.json` and `gs://<bucket>/channels/<cid>/channel.json`, and stamps `aspect_ratio`, `width`, `height` into `episode.json.video_spec`. Pre-existing `16:9` `episode.json` manifests load and re-roll at `1344 × 768` without forced mutation.
2. **Workspace Mode Switcher (`Custom Clip Builder` | `Seed Bank Montage`):**
   - In `Custom Clip Builder` mode, the Seed Bank drawer is completely hidden. Switching modes prompts for confirmation ONLY if unsaved/compiled clips in the active draft would be discarded, otherwise preserving authored clips intact.
3. **Independent Single-Clip Loop (`POST /api/channels/<cid>/clips/compile`):**
   - Operator picks references directly from GCS (`people`, `assets/{props,weapons,vehicles}`, `sets`, `voices`) with live ordered slot badges (`<Subject 1..K>`, `<Voice 1..M>`) and live counters (`X / 9` visual, `Y / 3` voice, `Z.Zs / 15.0s` voice duration, `T / 12` total).
   - UI blocks adding a 10th visual ref, 4th voice ref, `> 15.0s` (`+0.25s` tolerance) voice audio, or 13th total ref; backend enforces identical hard `HTTP 400` validation (`REF_CONTEXT_OVERFLOW` / `VOICE_DURATION_EXCEEDED`).
   - Operator enters plain-English `situation` for **this clip alone** (plus optional `num_frames` in `(56, 73, 90, 107, 124)` defaulting to `124`, optional `camera_style_id`, and `verbatim` toggle).
   - `compile_single_custom_clip(...)` runs plain local headless `agy` (`check_plain_agy_preflight` — zero `craft-lookup` MCP probing!) with channel `aesthetics.md`, `render_profile`, `dialogue_mode`, `music_mode`, and this clip's exact references (`<= 25 s` target, `<= 55 s` hard timeout; or `< 200 ms` in `Verbatim` mode).
   - Returns a validated clip dict appended to the draft Clip-List Review (`1..24` clips) and resets the single-clip composer cleanly for the next clip (zero cross-clip continuity state or carry-over toggles).
   - Inline clip edits, single-clip re-rolls, Move Up / Move Down reordering, and Delete deterministically re-index `clip_index = 1..N` while keeping each clip's `<Subject 1..K>` / `<Picture 1..K>` slots self-contained. When `N > 8`, UI displays a non-blocking Colab wall-clock estimate banner.

#### Flow D: Headless Direct Colab Staging & Execution (Zero Drive API / Zero OAuth Popups)
1. **Staging (`stage_episode_colab_notebook` / `stage_swap_colab_notebook`):**
   - Publishes/verifies `episode.json` or `swap_job.json` on GCS and verifies all referenced GCS objects exist via `head_object`.
   - Idempotently ensures `gs://<bucket>/studio_assets/platodoom_logo.png` is uploaded when watermark is enabled.
   - Stamps `@param` fields in memory (`GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID` / `JOB_ID`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION` / `ASPECT_RATIO`), enforces `_assert_notebook_has_no_hardcoded_secrets(...)` (scanning for `private_key`, `client_secret`, `ya29.`, `AIzaSy`, `hf_`), writes `0o600` local `.ipynb` to `.platodoom/colab_staged/<cid>/<id>/<nb_name>`, and uploads the `.ipynb` record to GCS (`channels/<cid>/episodes/<ep_id>/<nb_name>` or `channels/<cid>/<nb_name>`). **Zero Google Drive API calls are made.**
2. **Execution (`Open in Colab ↗` & `Auto-Run ▶`):**
   - `Auto-Run ▶`: Launches Brave/Chromium via Selenium with the authenticated Colab profile, uploads the stamped local `.ipynb` directly via `pcs._upload_local_notebook_in_colab_browser(driver, local_nb_path)` (`https://colab.research.google.com/#create=true`), optionally injects a short-lived (`<= 3600s`) `devstorage.read_write`-scoped access token + HF token into ephemeral `/tmp/.platodoom_colab_runtime.json` (`0o600` in Colab VM RAM, never in `.ipynb`!) if Colab Secrets are not set, triggers `Run All`, and streams progress with zero Drive mount dialogs.
   - `Open in Colab ↗`: Opens `https://colab.research.google.com/#create=true` (Upload Notebook modal) and surfaces a 1-click download / local file path for the stamped `.ipynb`, reading credentials headlessly from Colab Secrets (`PLATODOOM_GCS_SA_JSON` / `GCP_SA_JSON` / `PLATODOOM_GCS_ACCESS_TOKEN` and `HF_TOKEN`).

#### Flow E: Automatic `{Web Delivery Packaging}`, On-Demand Watermarking & Feed Curation
1. **Post-Render Packaging (Colab Notebooks & On-Demand Watermark):**
   - Follows `storage-architecture.md` topological commit order:
     `1. archival master/swap MP4` → `2. web_<id>.mp4 + poster_<id>.jpg` → `3. video_meta.json (CAS)` → `4. feeds/catalog.json (CAS <= 5 retries)`.
2. **Studio Feed Curation (`platodoom films`):**
   - **Visible / Hidden Toggle (`POST /api/channels/<cid>/videos/<vid>/visibility`):** Updates `hidden` in `video_meta.json` via `ifGenerationMatch` CAS, then projects the winning `video_meta.json` into `feeds/catalog.json` via CAS without touching archival/web MP4s.
   - **Quick Tag Editor (`POST /api/channels/<cid>/videos/<vid>/tags`):** Sanitizes tags (lowercase/slugged, deduplicated, max 24 tags × 32 chars), commits to `video_meta.json` via CAS, and projects to `feeds/catalog.json` via CAS.
   - **Delete (`DELETE /api/channels/<cid>/videos/<vid>`):** Executes reverse-topological deletion: `1. Remove entry from feeds/catalog.json via CAS` → `2. Delete video_meta.json` → `3. Delete web_<id>.mp4, poster_<id>.jpg, master_<id>.mp4 / swap_<id>.mp4, and *_watermarked.mp4`.
3. **On-Demand GCS Watermark (`POST /api/watermark/apply`):**
   - Lists GCS episode masters, swap outputs, and `refs/videos/*`; enforces double-watermark guard (`_watermarked.mp4` suffix or `video_meta.watermarked == true` / MP4 container comment `platodoom_watermark_v1`).
   - Streams source from GCS to `0o600` temp file (`<= 16 MiB` buffer), runs Spec 002 3.0s CRT glitch + Y-axis 3D rotation + full-frame CRT shutdown + subtle CRT audio pass, validates via `ffprobe`, uploads `<stem>_watermarked.mp4` non-destructively alongside source, and (for episode/swap renders) refreshes `web_<id>.mp4`, non-black `poster_<id>.jpg`, `video_meta.json` (`watermarked: true`, `watermarked_video_path`), and `feeds/catalog.json`.

---

## 3. Disjoint Module Ownership & Exact Function Specifications

### 3.1 Stage 3 Strict Disjoint File-Ownership Partition (Intersection = `∅`)

| Implementer | Exclusively Owned Files (Create / Hydrate from Parent Repo / Modify) | Forbidden Files |
|---|---|---|
| **`storage-implementer`** | • `platodoom/gcs_storage.py` *(new)*<br>• `scripts/migrate_drive_to_gcs.py` *(new)*<br>• `platodoom/config.py` *(hydrate + modify)*<br>• `platodoom/watermark.py` *(hydrate from parent + extend)*<br>• `platodoom/assets/platodoom_logo.png` *(hydrate from parent)*<br>• `notebooks/MiniMax_H3_Episode_Engine.ipynb` *(hydrate + modify)*<br>• `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` *(hydrate + modify)*<br>• `notebooks/MiniMax_H3_Character_Swap.ipynb` *(hydrate + modify)* | `channels.py`, `character_swap.py`, `episode_compiler.py`, `films_colab.py`, `films.py`, `session.py`, `bundle.py`, `bin/platodoom.mjs`, `package.json`, `requirements.txt` |
| **`architecture-implementer`** | • `platodoom/character_swap.py` *(hydrate from parent + GCS URI support)*<br>• `platodoom/channels.py` *(hydrate + GCS store, `9:16`, `1..24` clips)*<br>• `platodoom/episode_compiler.py` *(hydrate + plain `agy`, single-clip compile)*<br>• `platodoom/films_colab.py` *(hydrate + headless GCS staging)*<br>• `platodoom/films.py` *(hydrate + GCS routes/UI, Custom Clip Builder, curation, CLI subcommands)*<br>• `platodoom/session.py` *(hydrate `/films swap` shortcut)*<br>• `platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `requirements.txt` | `gcs_storage.py`, `migrate_drive_to_gcs.py`, `config.py`, `watermark.py`, `platodoom_logo.png`, `notebooks/*.ipynb` |

---

### 3.2 Module Specifications (`storage-implementer` Stream)

#### Module 1: `platodoom/config.py`
- **Responsibility:** 5-level user/env config schema for GCS project/bucket/credentials and vertical `9:16` channel defaults.
- **Schema & Function Updates:**
  - `DEFAULT_GCP_PROJECT_ID = "986841091516"`
  - `DEFAULT_USER_CONFIG_SCHEMA["storage"]`: `"gcs_bucket": None`, `"gcs_project_id": "986841091516"`, `"gcs_credentials_path": None`, `"gcs_models_prefix": "models/"`, `"gdrive_models_dir": "/content/drive/MyDrive/platodoom_models"`.
  - `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]`: add `"aspect_ratio": "9:16"`, `"watermark_enabled": True`, and support `"episode_mode": "custom_clip_builder" | "multi_scenario_montage" | "continuous_narrative"`. Add pre-registered `"character-swap"` channel defaults from Spec 001/002 parent `config.py`.
  - `_FORBIDDEN_PROJECT_SECRET_KEYS`: include `"gcs_credentials_path"`, `"gcs_service_account_json"`, `"gcs_access_token"` so secrets never land in workspace `.platodoom.json`.
  - Env resolution in `resolve_platodoom_config`: honor `PLATODOOM_GCS_BUCKET` / `GCS_BUCKET_NAME`, `PLATODOOM_GCS_PROJECT` / `GCP_PROJECT_ID` (defaulting to `"986841091516"`), and `PLATODOOM_GCS_CREDENTIALS` / `GOOGLE_APPLICATION_CREDENTIALS`.

#### Module 2: `platodoom/gcs_storage.py` *(LOCKED CROSS-AGENT CONTRACT)*
- **Responsibility:** Lazy-imported unified GCS storage client, canonical path sanitizer, scoped credential resolver, HTTP `206` byte-range streaming, `{Web Delivery Packaging}` transcode/poster engine, and OCC `ifGenerationMatch` CAS catalog/metadata operations. **Zero top-level imports of `google.*`, `PIL`, or `numpy`.**
- **Exported Constants & Exceptions:**
  - `DEFAULT_GCP_PROJECT_ID = "986841091516"`
  - `CANONICAL_GCS_PREFIXES = ("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/")`
  - `CATALOG_OBJECT_PATH = "feeds/catalog.json"`
  - `STUDIO_LOGO_OBJECT_PATH = "studio_assets/platodoom_logo.png"`
  - `MAX_CAS_RETRIES = 5`
  - `STREAM_CHUNK_BYTES = 256 * 1024`, `RESUMABLE_CHUNK_BYTES = 8 * 1024 * 1024`, `MEDIA_RANGE_CHUNK_BYTES = 64 * 1024`
  - `class GCSStorageError(RuntimeError)`: attributes `code: str`, `message: str`, `status_code: int`, `details: Dict[str, Any]`, method `to_payload() -> Dict[str, Any]`. Standard codes: `GCS_NOT_CONFIGURED` (`400`), `GCS_AUTH_REQUIRED` (`401`), `GCS_FORBIDDEN` (`403`), `GCS_NOT_FOUND` (`404`), `DUPLICATE_CONFLICT` (`409`), `CATALOG_CONCURRENCY_CONFLICT` (`409`), `GCS_RANGE_NOT_SATISFIABLE` (`416`), `GCS_UNREACHABLE` (`503`).
- **Exported Functions & Classes (Consumed by `channels.py`, `films.py`, `films_colab.py`, `watermark.py`, `migrate_drive_to_gcs.py`):**
  1. `validate_gcs_object_path(object_path: str, *, allowed_prefixes: Sequence[str] = CANONICAL_GCS_PREFIXES) -> str`
     - Rejects empty strings, leading `/`, `\`, null bytes, `..` segments, or paths outside `allowed_prefixes`.
  2. `build_gcs_uri(bucket: str, object_path: str) -> str` & `parse_gcs_uri(uri: str) -> Tuple[str, str]`
     - Converts cleanly between `(bucket, object_path)` and `"gs://<bucket>/<object_path>"`.
  3. `encode_object_id(object_path: str) -> str` & `decode_object_id(encoded_id: str) -> str`
     - URL-safe identifier encoding for `/api/files/<id>/...` routes, validating via `validate_gcs_object_path`.
  4. `resolve_gcs_runtime_config(*, env: Optional[Mapping[str, str]] = None, bucket_override: Optional[str] = None, project_override: Optional[str] = None) -> Dict[str, Any]`
     - Returns `{"bucket": Optional[str], "project_id": str, "credentials_path": Optional[str], "configured": bool, "auth_source": Optional[str]}`.
  5. `mint_scoped_gcs_access_token(*, env: Optional[Mapping[str, str]] = None, scopes: Sequence[str] = ("https://www.googleapis.com/auth/devstorage.read_write",)) -> Tuple[str, int]`
     - Returns `(bearer_token, expires_in_sec)` using `0o600` configured service-account / authorized-user JSON, `PLATODOOM_GCS_ACCESS_TOKEN`, or local ADC (`google.auth.default` / `~/.config/gcloud/application_default_credentials.json`). Fails fast with `GCS_AUTH_REQUIRED` if unavailable.
  6. `class FilmsGCSStore`:
     - `__init__(self, *, bucket: Optional[str] = None, project_id: Optional[str] = None, credentials_path: Optional[str] = None, env: Optional[Mapping[str, str]] = None)`
     - `get_status(self, *, probe_remote: bool = False) -> Dict[str, Any]` -> `{"configured": bool, "ready": bool, "bucket": str, "project_id": str, "auth_source": str, "cors_configured": bool, "error_code": Optional[str], "message": Optional[str]}`
     - `initialize_bucket_backbone(self, *, logo_local_path: Optional[Path] = None, configure_cors: bool = True) -> Dict[str, Any]` -> Verifies bucket in `project_id`, sets/verifies browser CORS (`GET`/`HEAD`/`OPTIONS`, exposing `Content-Range`, `Accept-Ranges`, `Content-Length`, `ETag`), uploads `studio_assets/platodoom_logo.png` if missing/changed, and initializes `feeds/catalog.json` (`if_generation_match=0`) if absent.
     - `head_object(self, object_path: str) -> Optional[Dict[str, Any]]` -> Returns `None` on `404`, or `{"object_path": str, "gcs_uri": str, "size": int, "content_type": str, "generation": str, "etag": str, "md5_hash": Optional[str], "crc32c": Optional[str], "updated_at": str, "metadata": Dict[str, str]}`.
     - `list_objects(self, prefix: str, *, delimiter: Optional[str] = None, max_results: int = 1000) -> Dict[str, Any]` -> Returns `{"items": List[Dict[str, Any]], "prefixes": List[str]}` in single/paginated GCS JSON v1 list call.
     - `get_bytes(self, object_path: str, *, max_bytes: Optional[int] = None) -> Tuple[bytes, Dict[str, Any]]` -> Returns `(payload_bytes, metadata_dict)`.
     - `get_json(self, object_path: str) -> Tuple[Dict[str, Any], str]` -> Returns `(parsed_dict, generation_str)` (`generation_str="0"` raises `GCS_NOT_FOUND` unless `default` provided).
     - `download_to_path(self, object_path: str, dest_path: Path, *, chunk_bytes: int = STREAM_CHUNK_BYTES) -> Dict[str, Any]` -> Streams object in bounded `<= 16 MiB` memory to `0o600` staging file then `os.replace` to `dest_path`.
     - `open_range_stream(self, object_path: str, *, range_header: Optional[str] = None, if_range: Optional[str] = None) -> Dict[str, Any]` -> Returns `{"status_code": 200|206, "headers": Dict[str, str], "stream": Iterator[bytes], "close": Callable[[], None], "meta": Dict[str, Any]}` supporting RFC 9110 byte ranges (`bytes=start-end`, `bytes=start-`, `bytes=-suffix`), `ETag`/`If-Range`, and `416 Range Not Satisfiable`.
     - `put_bytes(self, object_path: str, data: bytes, *, content_type: str, if_generation_match: Optional[Union[int, str]] = None, custom_metadata: Optional[Mapping[str, str]] = None, conflict_policy: str = "replace") -> Dict[str, Any]`
     - `put_file_streaming(self, object_path: str, source_path: Path, *, content_type: str, conflict_policy: str = "unique_suffix", if_generation_match: Optional[Union[int, str]] = None, custom_metadata: Optional[Mapping[str, str]] = None) -> Dict[str, Any]` -> Uses multipart (`<= 5 MiB`) or GCS resumable `8 MiB` chunked upload (`> 5 MiB`), honoring `unique_suffix` (`<stem>_N.<ext>` with `ifGenerationMatch=0` retry), `ask` (`ifGenerationMatch=0` -> `409 DUPLICATE_CONFLICT`), or `replace`.
     - `put_json(self, object_path: str, payload: Mapping[str, Any], *, if_generation_match: Optional[Union[int, str]] = None) -> Dict[str, Any]`
     - `cas_update_json(self, object_path: str, mutator_fn: Callable[[Optional[Dict[str, Any]]], Dict[str, Any]], *, max_retries: int = MAX_CAS_RETRIES) -> Tuple[Dict[str, Any], str]` -> Implements OCC read-modify-write with `ifGenerationMatch` (`0` when absent) and truncated exponential backoff + jitter (`min(1.6, 0.1 * 2**attempt) + uniform(0, 0.05)`), raising `GCSStorageError("CATALOG_CONCURRENCY_CONFLICT", ..., status_code=409)` on exhaustion.
     - `delete_object(self, object_path: str, *, ignore_missing: bool = True) -> bool`
     - `copy_or_move_object(self, src_path: str, dst_path: str, *, delete_source: bool = False, conflict_policy: str = "unique_suffix") -> Dict[str, Any]`
  7. `extract_non_black_poster_jpeg(video_path: Path, dest_jpg_path: Path, *, duration_sec: float, watermarked: bool = False, max_bytes: int = 150 * 1024) -> Dict[str, Any]`
     - Samples strictly before the 3.0s CRT shutdown window (`candidates = [min(1.0, (duration_sec - 3.2) * 0.35), (duration_sec - 3.2) * 0.5, 0.25]` when `duration_sec > 3.5`, else `[max(0.05, duration_sec * 0.30), max(0.05, duration_sec * 0.15)]`), verifies non-black mean luma (`>= 12.0`, picking brightest candidate if all dark), preserves native aspect ratio, and steps JPEG quality (`82 -> 72 -> 60`) so output size `<= 150 KiB`.
  8. `transcode_web_faststart_mp4(source_mp4_path: Path, dest_web_mp4_path: Path, *, duration_sec: float, has_audio: bool, master_size_bytes: int) -> Dict[str, Any]`
     - Encodes H.264 (`-pix_fmt yuv420p -preset veryfast -crf 26`, dynamic `-maxrate` capped at `min(1500k, max(250k, floor(master_kbps * 0.22)))`) + 48 kHz stereo AAC (`anullsrc` synthesized if `has_audio == False`) + `-movflags +faststart`, validates via `ffprobe`, and re-encodes at tighter target bitrate if `web_size > 0.25 * master_size_bytes` (for masters `>= 512 KiB`).
  9. `package_rendered_video_for_web(gcs: FilmsGCSStore, *, local_master_or_active_mp4: Path, channel_id: str, channel_title: str, video_id: str, video_kind: str, master_object_path: str, watermarked_object_path: Optional[str] = None, watermarked: bool = False, source: str = "studio", title: str = "", auto_tags: Sequence[str] = (), custom_tags: Sequence[str] = (), aspect_ratio: Optional[str] = None, created_at: Optional[str] = None) -> Dict[str, Any]`
     - Generates `web_<video_id>.mp4` and `poster_<video_id>.jpg` in a `0o700` temp dir, uploads both to the episode/job GCS prefix, commits `video_meta.json` via `cas_update_json` (preserving existing `hidden` and operator `custom_tags` on re-render/watermark!), then projects the winning `video_meta.json` snapshot into `feeds/catalog.json` via `cas_update_json`.
  10. `curate_catalog_video(gcs: FilmsGCSStore, *, channel_id: str, video_id: str, video_kind: str, action: str, hidden: Optional[bool] = None, tags: Optional[Sequence[str]] = None) -> Dict[str, Any]`
      - Supports `action in ("set_visibility", "set_tags", "delete")`:
        - `"set_visibility"` / `"set_tags"`: single-writer authority CAS on `channels/<cid>/{episodes|jobs}/<vid>/video_meta.json`, followed by CAS projection into `feeds/catalog.json`.
        - `"delete"`: reverse-topological delete (`1. remove from feeds/catalog.json via CAS` → `2. delete video_meta.json` → `3. delete web_*, poster_*, master_*/swap_*, *_watermarked.mp4, sam_mask_preview_*, clip_*, draft_clip_*, episode.json/swap_job.json`).

#### Module 3: `platodoom/watermark.py` + `platodoom/assets/platodoom_logo.png` *(LOCKED CROSS-AGENT CONTRACT)*
- **Responsibility:** Hydrate Spec 002 deterministic 3.0s Animated CRT Glitch `PLATODOOM` Watermark + Y-axis 3D rotation + full-frame CRT shutdown + subtle 48 kHz CRT audio engine from parent repo, and add GCS streaming on-demand watermark helper.
- **Added Exported Function (Consumed by `films.py`):**
  - `apply_watermark_on_gcs_object(gcs: FilmsGCSStore, *, source_object_path: str, conflict_policy: str = "unique_suffix", channel_id: Optional[str] = None, channel_title: Optional[str] = None, video_id: Optional[str] = None, video_kind: Optional[str] = None, progress_cb: Optional[Callable[[str, str], None]] = None, cancel_event: Optional[threading.Event] = None, repo_dir: Optional[Path] = None) -> Dict[str, Any]`
    - Enforces double-watermark guard (`is_watermarked_filename` + GCS custom metadata / `ffprobe` comment `platodoom_watermark_v1` + `video_meta.watermarked`), raising `WatermarkError("WATERMARK_ALREADY_APPLIED", ..., status_code=409)`.
    - Streams `source_object_path` from GCS to `0o600` temp file (`<= 16 MiB` RAM), runs `apply_platodoom_watermark(...)` (scaling dynamically to both `768×1344` portrait `9:16` and `1344×768` landscape `16:9` with zero logo clipping), uploads `<stem>_watermarked.mp4` non-destructively into the same GCS prefix, and if `video_kind in ("scene", "swap")` calls `package_rendered_video_for_web(...)` so `web_<id>.mp4`, non-black `poster_<id>.jpg`, `video_meta.json` (`watermarked=True`, `watermarked_video_path`), and `feeds/catalog.json` update atomically. Guarantees temp cleanup in `finally`.

#### Module 4: `scripts/migrate_drive_to_gcs.py` *(LOCKED CROSS-AGENT CONTRACT)*
- **Responsibility:** Idempotent, non-destructive Google Drive → GCS migrator, manifest URI rewriter, `{Web Delivery Packaging}` backfiller, and CLI runner.
- **Exported Functions (Consumed by `platodoom films migrate-gcs` in `films.py` and standalone `python -m scripts.migrate_drive_to_gcs`):**
  - `run_drive_to_gcs_migration(*, gcs: Optional[FilmsGCSStore] = None, drive_client: Optional[Any] = None, bucket: Optional[str] = None, project_id: Optional[str] = None, studio_root_name: Optional[str] = None, refs_root_name: Optional[str] = None, dry_run: bool = False, skip_web_backfill: bool = False, receipt_path: Optional[Path] = None, env: Optional[Mapping[str, str]] = None, progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]`
    - Returns receipt dict `{"ok": bool, "dry_run": bool, "bucket": str, "project_id": str, "started_at": str, "finished_at": str, "migrated_objects": int, "skipped_identical_objects": int, "rewritten_manifests": int, "backfilled_web_packages": int, "unresolvable_references": List[Dict[str, Any]], "errors": List[Dict[str, Any]], "receipt_path": str}`.
  - `main(argv: Optional[Sequence[str]] = None) -> int` (exits `0` iff `receipt["ok"]` else `1`).

#### Module 5: Direct Studio Notebooks (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`)
- **Responsibility:** Hydrate Spec 001/002 notebooks from `/Users/diesel/Desktop/platodoom-cli/notebooks/` and replace all Google Drive FUSE (`google.colab.drive.mount`) I/O with headless GCS I/O, `9:16` / `16:9` dynamic geometry, `1..24` clip assembly, and automatic `{Web Delivery Packaging}`.
- **Locked `@param` Signatures (Stamped by `platodoom/films_colab.py`):**
  - **All 3 Notebooks (Cell 1):**
    - `GCS_BUCKET = ""  #@param {type:"string"}`
    - `GCS_PROJECT_ID = "986841091516"  #@param {type:"string"}`
    - `CHANNEL_ID = "knightcore"` (or `"character-swap"`) `#@param {type:"string"}`
    - `PRECISION = ...  #@param ...`
  - **`MiniMax_H3_Episode_Engine.ipynb` (Cell 5):**
    - `EPISODE_ID = ""  #@param {type:"string"}`
    - `REROLL_CLIP = 0  #@param {type:"integer"}`
    - `PRODUCTION_STEPS = 30  #@param {type:"integer"}`
    - `REALISM_LORA_STRENGTH = 0.75  #@param {type:"number"}`
  - **`MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (Cell 5):**
    - `EPISODE_ID = ""  #@param {type:"string"}`
    - `DRAFT_RESOLUTION = "auto"  #@param ["auto", "544x960", "960x544", "768x1344", "1344x768"]` *(when `"auto"`, reads `aspect_ratio` from `episode.json` -> `544×960` for `9:16` or `960×544` for `16:9`)*
    - `STEPS = 8`, `SHIFT_VIDEO = 6.0`, `SHIFT_AUDIO = 3.0`, `SAMPLER = "euler"`, `SCHEDULER = "simple"`, `TURBO_STRENGTH = 1.0`
  - **`MiniMax_H3_Character_Swap.ipynb` (Cell 1):**
    - `JOB_ID = ""  #@param {type:"string"}`
    - `HERO_STEPS_OVERRIDE = 0  #@param {type:"integer"}`
- **Mandatory Notebook Behavioral Invariants:**
  - **Headless GCS Credential Chain (Cell 1):** Checks (1) `/tmp/.platodoom_colab_runtime.json` or `PLATODOOM_GCS_ACCESS_TOKEN` / `GOOGLE_APPLICATION_CREDENTIALS`, (2) `google.colab.userdata.get("PLATODOOM_GCS_SA_JSON")` / `"GCP_SA_JSON"` / `"PLATODOOM_GCS_ACCESS_TOKEN"`, (3) non-interactive `google.auth.default()`. **Zero `google.colab.drive.mount`, zero `google.colab.auth.authenticate_user()` popups, zero hardcoded keys.** Reads `HF_TOKEN` from env / runtime file / `google.colab.userdata`.
  - **Parallel Reference Fetch & Per-Clip Checkpointing:** Downloads `episode.json` / `swap_job.json`, `studio_assets/platodoom_logo.png`, and clip references in parallel (`ThreadPoolExecutor(max_workers=8)`, `<= 3 s`), renders using `episode.json.video_spec.{width, height}` (default `768×1344`), validates each `clip_NN.mp4` via `ffprobe`, and checkpoints immediately to GCS.
  - **Relaxed `1..24` Assembly & Packaging:** `Episode_Engine` Cell 6 and `Prompt_Lab_Turbo8` Cell 5 support `1 <= clip_count <= 24` (skipping `xfade`/`acrossfade` cleanly when `clip_count == 1`), apply Spec 002 3.0s CRT watermark when `watermark.enabled == true`, and emit `master_<id>.mp4` (or `draft_master_<id>.mp4` / `swap_<id>.mp4`) → `web_<id>.mp4` → non-black `poster_<id>.jpg` → `video_meta.json` → `feeds/catalog.json` (with `if_generation_match` retry loop `<= 5`).

---

### 3.3 Module Specifications (`architecture-implementer` Stream)

#### Module 6: `platodoom/character_swap.py`
- **Responsibility:** Hydrate Spec 001 Character Swap V1.5 domain model, `ffprobe` validator, H3 Relay 2.0 window calculator, LoRA SHA-256 / no-`r34l1sm` safety guards, and 6-section `[video editing + reference generation]` refiner from `/Users/diesel/Desktop/platodoom-cli/platodoom/character_swap.py`.
- **Spec 003 Updates:**
  - Update `validate_swap_job_manifest(...)` so `<Video 1>` (`source_video`) and `<Picture 1>` (`character_image`) normalize and validate canonical GCS fields (`gcs_uri`, `object_path`, `generation`) as primary identifiers while retaining backward-compatible normalization for migrated manifests.
  - Remove any `craft-lookup` dependency in Character Swap prompt compilation (`compile_character_swap_prompt` already uses single-turn structured `agy-local` / warm `qwen3.8-27b` / instant `Verbatim`).

#### Module 7: `platodoom/channels.py`
- **Responsibility:** Hydrate Spec 001/002 + `voices/` channel domain logic from `/Users/diesel/Desktop/platodoom-cli/platodoom/channels.py`, switch default geometry to `9:16` (`768×1344`), relax episode clip bounds to `1..24`, add `custom_clip_builder` mode, and adapt `ChannelDriveStore` into a GCS-backed channel/episode/swap store (`ChannelGCSStore`, aliased as `ChannelStore` while preserving `ChannelDriveStore` read-only methods for `migrate_drive_to_gcs.py`).
- **Constants & Geometry Contracts:**
  - `DEFAULT_ASPECT_RATIO = "9:16"`
  - `VALID_ASPECT_RATIOS = ("9:16", "16:9")`
  - `ASPECT_RATIO_PRESETS = { "9:16": {"production": (768, 1344), "turbo_draft": (544, 960)}, "16:9": {"production": (1344, 768), "turbo_draft": (960, 544)} }`
  - `CLIP_WIDTH = 768`, `CLIP_HEIGHT = 1344` (updated from `1344 × 768`).
  - `MIN_EPISODE_CLIPS = 1` (lowered from `3`), `MAX_EPISODE_CLIPS = 24` (raised from `8`), `SEED_BANK_MONTAGE_MIN_CLIPS = 3`, `SEED_BANK_MONTAGE_MAX_CLIPS = 8`.
  - `VALID_EPISODE_MODES = ("custom_clip_builder", "multi_scenario_montage", "continuous_narrative")`.
  - Hard per-clip reference constants: `MAX_REFS_PER_CLIP = 9` (visual: `people + assets + sets`, min `1`), `MAX_VOICE_REFS_PER_CLIP = 3`, `MAX_TOTAL_VOICE_DURATION_SEC = 15.0` (`VOICE_DURATION_TOLERANCE_SEC = 0.25`), `MAX_MIXED_REFS_PER_CLIP = 12`.
- **Discrete Functions:**
  - `resolve_aspect_ratio_dimensions(aspect_ratio: Any = DEFAULT_ASPECT_RATIO, *, render_profile: Any = None, strict: bool = True) -> Dict[str, Any]`
    - Validates `"9:16"` or `"16:9"`, checks `width % 32 == 0 and height % 32 == 0`, returns `{"aspect_ratio": str, "width": int, "height": int, "draft_width": int, "draft_height": int}`. Raises `FilmsValidationError("INVALID_ASPECT_RATIO", ..., status_code=400)` on invalid input.
  - `validate_clip_reference_caps(visual_refs: Sequence[Mapping[str, Any]], voice_refs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]`
    - Enforces `1 <= len(visual_refs) <= 9`, `0 <= len(voice_refs) <= 3`, `sum(voice_durations) <= 15.25`, and `len(visual_refs) + len(voice_refs) <= 12`. Raises `FilmsValidationError("REF_CONTEXT_OVERFLOW" | "VOICE_DURATION_EXCEEDED" | "MISSING_VISUAL_REFS", ..., status_code=400)`.
  - `validate_episode_manifest(manifest: Mapping[str, Any], ...) -> Dict[str, Any]`
    - Accepts `1 <= clip_count <= 24` with contiguous `clip_index == 1..N`.
    - Validates `video_spec.{aspect_ratio, width, height}` (32px alignment, supporting both `9:16` `768×1344`/`544×960` and pre-existing `16:9` `1344×768`/`960×544` without mutating existing `16:9` episodes).
    - Validates per-clip `references` and `voice_references` via `validate_clip_reference_caps` + `<Picture 1..K>` / `<Subject 1..K>` bijection.
  - `get_channel_preferences` / `save_channel_preferences` / `build_default_channel_manifest`:
    - Persist and return `aspect_ratio` (default `"9:16"`), `episode_mode`, `watermark`, `render_profile`, `dialogue_mode`, and `music_mode`.
  - `class ChannelGCSStore`:
    - Wraps `FilmsGCSStore` (`platodoom/gcs_storage.py`) exposing identical domain methods consumed by `films.py` and `films_colab.py`: `list_channels`, `create_channel`, `read_or_init_channel_manifest`, `write_channel_manifest`, `list_channel_assets`, `upload_channel_set_image`, `upload_channel_music_track`, `delete_channel_asset`, `list_episodes` (enriched with `video_meta.json` / `feeds/catalog.json` status, `web_video_url`, `poster_url`, `hidden`, `tags`), `publish_episode_manifest`, `validate_episode_assets_on_gcs`, `list_swap_jobs` ( noting `sam_mask_preview_<job_id>.mp4` / `.png` + `video_meta.json`), `read_swap_job_manifest`, `publish_swap_job_manifest`, `validate_swap_job_assets_on_gcs`, and `sync_watermark_logo_to_gcs`.

#### Module 8: `platodoom/episode_compiler.py`
- **Responsibility:** Hydrate Spec 001/002 + `<Audio 1..3>` compiler from `/Users/diesel/Desktop/platodoom-cli/platodoom/episode_compiler.py`, strip all `craft-lookup` MCP Coupling, and add independent single-clip compilation for `{Custom Clip Builder}`.
- **Removals & Replacements (Anti-Bloat / Spec 003 §4.2):**
  - Remove `craft-lookup` requirement from preflight: replace `check_agy_and_craft_lookup_preflight` with `check_plain_agy_preflight(*, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]` (verifies only `_resolve_agy_binary(env)` exists and is executable; zero `agy mcp list` subprocess, zero `_execute_stdio_jsonrpc_pure_stdlib`, zero `_query_craft_lookup_for_qwen`, zero `CRAFT_LOOKUP_*` error gates). Keep a thin alias if imported anywhere internally, delegating strictly to `check_plain_agy_preflight` with zero MCP calls.
  - Update `get_compiler_capabilities` so status payloads report plain `agy-local` (`label: "Local Headless agy"`) with zero `craft_lookup` fields/warnings.
- **New & Updated Functions:**
  1. `compile_single_custom_clip(*, channel_id: str, visual_references: Sequence[Mapping[str, Any]], voice_references: Sequence[Mapping[str, Any]] = (), situation: str = "", raw_prompt: str = "", verbatim: bool = False, num_frames: int = 124, camera_style_id: Optional[str] = None, camera_styles_bank: Optional[Sequence[Mapping[str, Any]]] = None, render_profile: Any = None, dialogue_mode: str = "non_verbal_only", music_mode: str = "external_bed_only", aesthetic_vibe: Optional[str] = None, clip_index: int = 1, seed: Optional[int] = None, compiler_backend: str = "agy-local", timeout_sec: float = 55.0, repo_dir: Optional[Path] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`
     - **Validation Gate (`HTTP 400`):** Calls `validate_clip_reference_caps(visual_references, voice_references)`. Requires non-empty `situation` (when `verbatim=False`) or non-empty `raw_prompt` (when `verbatim=True`); never falls back to Seed Bank or injects unrequested references.
     - **Slot Binding:** Deterministically binds `visual_references` in exact operator selection order to `<Subject 1>..<Subject K>` (`<Picture 1>..<Picture K>`) and `voice_references` to `<Voice 1>..<Voice M>` (`<Audio 1>..<Audio M>`).
     - **Verbatim Mode (`<= 200 ms`, `0` LLM calls):** Hydrates/validates 6-section Ref2VA prompt (or wraps raw situation/prompt cleanly with exact `subject_definitions:` + `retention_analysis:` bijection and `r34l1sm` trigger compliance for `realism_30step`) and returns immediately.
     - **Plain Headless `agy` Mode (`<= 25 s` target, `timeout_sec <= 55.0`):** Builds a focused single-clip prompt (channel `aesthetics.md`, camera style, dialogue/music rules, exact `<Subject 1..K>` / `<Voice 1..M>` definitions, and `situation` — **zero prior-clip narrative context**), invokes `_invoke_headless_agy(..., timeout_sec=min(55.0, timeout_sec))`, extracts JSON, enforces realism trigger token (`r34l1sm` iff `use_realism_lora`), validates 6-section bijection via `validate_ref2va_prompt` + `validate_picture_tokens`, and returns `{"ok": True, "clip": clip_dict, "compile_ms": int, "compiler_backend": str, "verbatim": bool}`. Raises explicit `503` (`AGY_UNAVAILABLE`) or `504` (`AGY_TIMEOUT`) on failure without mutating existing draft clips.
  2. `reindex_custom_clips(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]`
     - Deterministically renumbers `clip_index = 1..len(clips)` after delete/reorder while preserving each clip's internal `<Subject 1..K>`, `references`, `voice_references`, `num_frames`, `prompt`, and `seed`.
  3. Update `compile_episode_prompts` and `compile_verbatim_episode` clip-count validation bounds to allow `1..24` clips when `episode_mode == "custom_clip_builder"` while keeping `3..8` default auto-draw behavior intact for `Seed Bank Montage`.

#### Module 9: `platodoom/films_colab.py`
- **Responsibility:** Hydrate Spec 001/002 Colab launcher from `/Users/diesel/Desktop/platodoom-cli/platodoom/films_colab.py` and replace Google Drive `.ipynb` staging + Drive mount auto-clicking with GCS-backed direct staging.
- **Function Signatures & Updates:**
  - `build_configured_episode_notebook_dict(*, channel_id: str, episode_id: str, gcs_bucket: str, gcs_project_id: str = "986841091516", aspect_ratio: str = "9:16", render_profile: Any = None, reroll_clip: int = 0, repo_dir: Optional[Path] = None, env: Optional[Mapping[str, str]] = None) -> Tuple[Dict[str, Any], Dict[str, Any], str, str]`
    - Stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, and (`REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH` for `Episode_Engine`, or `DRAFT_RESOLUTION` (`"544x960"` for `9:16` / `"960x544"` for `16:9`) for `Prompt_Lab_Turbo8`).
  - `build_configured_swap_notebook_dict(*, channel_id: str, job_id: str, gcs_bucket: str, gcs_project_id: str = "986841091516", render_profile: Any = None, precision: str = "auto", hero_steps_override: int = 0, ...)`
    - Stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`.
  - `_assert_notebook_has_no_hardcoded_secrets(nb_obj: Mapping[str, Any], notebook_name: str) -> None`
    - Expanded regex denylist: `hf_[A-Za-z0-9]{20,}`, `AIzaSy[A-Za-z0-9_-]{20,}`, `ya29\.[A-Za-z0-9._-]{25,}`, `"private_key"\s*:\s*"-----BEGIN`, `"client_secret"\s*:\s*"[^"]+`.
  - `stage_episode_colab_notebook` & `stage_swap_colab_notebook`:
    - Publish/verify manifest on `ChannelGCSStore`, idempotently sync `studio_assets/platodoom_logo.png` to GCS, write `0o600` local `.ipynb` via `write_local_configured_episode_notebook`, upload `.ipynb` copy to GCS (`channels/<cid>/...`), and return `colab_url = "https://colab.research.google.com/#create=true"`, `local_notebook_path`, `download_url = f"/api/channels/{cid}/notebooks/{target_id}/{nb_name}"`, and `gcs_notebook_uri` (**zero Google Drive API calls**).
  - `_run_selenium_colab_episode_worker`:
    - Uploads `local_notebook_path` directly into Colab via `pcs._upload_local_notebook_in_colab_browser(driver, local_nb)` as the primary path (instead of opening a Drive URL!).
    - Removes `"connect to google drive"` and Drive OAuth popup prompts from `COLAB_AUTO_CONFIRM_DIALOGS_JS` (retaining only Colab's `"run anyway"` trust dialog if shown).
    - Updates completion status strings from `"saved to Google Drive"` to `"saved to GCS & published to feed catalog"`.

#### Module 10: `platodoom/films.py` + `platodoom/session.py`
- **Responsibility:** Hydrate Spec 001/002 `platodoom/films.py` and `platodoom/session.py` from `/Users/diesel/Desktop/platodoom-cli/platodoom/`, rewire `FilmsLocalServer` from `FilmsDriveClient` to `FilmsGCSStore` + `ChannelGCSStore` (retaining `FilmsDriveClient` class solely for read-only import by `scripts/migrate_drive_to_gcs.py`), expose new Spec 003 HTTP endpoints & CLI subcommands, and update `_render_studio_html`.
- **CLI Subcommands (`run_films_cli` in `platodoom/films.py`):**
  - `platodoom films` -> Starts/focuses `FilmsLocalServer` on Ref2VA / active channel.
  - `platodoom films swap` (and `/films swap` in `session.py`) -> Starts/focuses `FilmsLocalServer` directly on active Character Swap channel (`character-swap`).
  - `platodoom films init-gcs [--bucket <name>] [--project <id>] [--credentials <path>] [--json]` -> Configures and runs `FilmsGCSStore.initialize_bucket_backbone(...)`.
  - `platodoom films migrate-gcs [--bucket <name>] [--project <id>] [--dry-run] [--skip-web-backfill] [--receipt-out <path>] [--json]` -> Lazily imports `scripts.migrate_drive_to_gcs.run_drive_to_gcs_migration` and prints human/JSON receipt, exiting non-zero on any error.
- **HTTP API Route Table (`FilmsLocalServer`):**

| Method & Route | Request / Query Contract | Response / Behavior Contract |
|---|---|---|
| `GET /api/status` | — | Returns `gcs_configured`, `gcs_ready`, `gcs_bucket`, `gcs_project_id` (`986841091516`), `cors_configured`, `compiler_capabilities` (plain `agy-local`, zero `craft-lookup`), `gemini_configured`, `hf_token_configured`. |
| `POST /api/config/gcs` | `{"gcs_bucket": str, "gcs_project_id"?: str, "gcs_credentials_path"?: str}` | Validates permissions (`0o600` copy if JSON key pasted/uploaded to `~/.platodoom/gcs_credentials.json`), saves to `~/.platodoom/config.json`, probes bucket. |
| `POST /api/gcs/init` | `{"configure_cors"?: bool}` | Runs `FilmsGCSStore.initialize_bucket_backbone`, ensures `studio_assets/platodoom_logo.png` & `feeds/catalog.json`. |
| `GET /api/files` | `?category=...&include_videos=1&include_voices=1&include_asset_subfolders=1` | Lists `gs://<bucket>/refs/...` in `<= 1.5 s` warm / `<= 3.0 s` cold; returns items keyed by URL-encoded `object_path` + `gcs_uri` + `generation` + `thumbnail_url` + `media_url`. |
| `POST /api/files/upload` | Multipart (`category` in `people\|scenes\|assets\|videos\|voices`, `subfolder`?, `conflict_policy`?) | Local magic-byte/`ffprobe`/audio check -> streams `0o600` temp file -> GCS `put_file_streaming` (`<= 16 MiB` RAM). |
| `GET /api/files/<id>/thumbnail` | `?v=<generation>` | Serves from `ThumbnailLRUCache((bucket, object_path, generation))` or fetches/generates thumbnail. |
| `GET /api/files/<id>/media` | `Range` + `If-Range` headers | Streams `HTTP 206 Partial Content` (`64 KiB` chunks) with `Accept-Ranges: bytes`, `Content-Range`, `ETag`. |
| `POST /api/channels/<cid>/settings` | `{"aspect_ratio"?: "9:16"\|"16:9", "episode_mode"?: str, "watermark_enabled"?: bool, "render_profile"?: str, ...}` | Validates `aspect_ratio` (`9:16` default -> `768×1344` / `544×960`; `16:9` -> `1344×768` / `960×544`), persists to local config + GCS `channel.json`. |
| `POST /api/channels/<cid>/clips/compile` | `{"visual_references": [...], "voice_references"?: [...], "situation"?: str, "raw_prompt"?: str, "verbatim"?: bool, "num_frames"?: int, "camera_style_id"?: str, "clip_index"?: int, "seed"?: int}` | Invokes `compile_single_custom_clip(...)`; enforces `1..9` visual, `0..3` voice (`<= 15.0s`), `<= 12` total (`HTTP 400` on overflow, `503`/`504` on `agy` failure). |
| `POST /api/channels/<cid>/episodes/publish` | `{"manifest": {...}}` | Validates `1 <= clip_count <= 24`, `aspect_ratio`/`width`/`height` 32px alignment, and GCS asset existence; writes `channels/<cid>/episodes/<ep_id>/episode.json`. |
| `GET /api/channels/<cid>/notebooks/<target_id>/<nb_name>` | — | Downloads the `0o600` locally staged `.ipynb` for 1-click manual upload when using `Open in Colab ↗`. |
| `GET /api/feeds/catalog` | `?channel_id=<cid>&include_hidden=1` | Reads `gs://<bucket>/feeds/catalog.json` in 1 GET (`<= 256 KiB`). |
| `POST /api/channels/<cid>/videos/<vid>/visibility` | `{"hidden": bool, "video_kind": "scene"\|"swap"}` | Calls `curate_catalog_video(..., action="set_visibility")` (`video_meta.json` CAS -> `feeds/catalog.json` CAS). |
| `POST /api/channels/<cid>/videos/<vid>/tags` | `{"tags": [str, ...], "video_kind": "scene"\|"swap"}` | Calls `curate_catalog_video(..., action="set_tags")` (`video_meta.json` CAS -> `feeds/catalog.json` CAS). |
| `DELETE /api/channels/<cid>/videos/<vid>` | `?video_kind=scene\|swap` | Calls `curate_catalog_video(..., action="delete")` (reverse-topological CAS catalog removal -> media delete). |
| `GET /api/watermark/videos` & `POST /api/watermark/apply` | `{"object_path": str, "conflict_policy"?: str}` | Lists GCS masters/swaps/`refs/videos/*` with `already_watermarked` badge; runs async `apply_watermark_on_gcs_object` (`<= 2` concurrent jobs) + updates web package/catalog. |

- **Studio UI (`_render_studio_html`) Required Controls & Removals:**
  1. **Remove all `craft-lookup` strings/badges:** Delete stale `"craft-lookup MCP"` labels and preflight warning banners so compiler status displays `"Local Headless agy"`.
  2. **GCS Header & Setup Panel:** Replace `"Google Drive Connected"` copy/links with `"GCS Connected · gs://<bucket>"` (and `"Open in GCS Console ↗"` / inline GCS Bucket + Credentials setup card when unconfigured).
  3. **Aspect Ratio Segmented Toggle (`Ref2VA Episode Studio`):** Prominent **`9:16 Vertical (768×1344)`** | **`16:9 Landscape (1344×768)`** toggle (updating live Turbo badge to `544×960` / `960×544`), defaulting to `9:16` and persisting per channel.
  4. **Workspace Mode Switcher (`Custom Clip Builder` | `Seed Bank Montage`):**
     - Hides Seed Bank drawer completely when `Custom Clip Builder` is active; confirms before discarding unsaved clips if switching away when needed.
     - **Single-Clip Composer Card:** Visual picker (`people`, `assets/{props,weapons,vehicles}`, `sets`) + Voice picker (`voices`), live ordered slot pills (`<Subject 1>`, `<Subject 2>`, ..., `<Voice 1>`) with remove buttons, live cap meters (`Visual: X / 9`, `Voices: Y / 3 · Z.Zs / 15.0s`, `Total: T / 12`) disabling selection at cap, plain-English `Situation` textarea, `Frames` selector (`56/73/90/107/124`, default `124`), `Camera Style` dropdown (`Auto` or channel bank), `Verbatim` toggle, and **`Compile & Add Clip`** button (resetting composer cleanly after append — zero carry-over/continuity toggles).
     - **Independent Clip-List Review (`1..24` Clips):** Displays attached reference thumbnails, inline-editable 6-section prompt, frame count, seed, **`↑` / `↓` Reorder**, **`Re-Roll Clip`**, and **`Remove Clip`** (renumbering `1..N` live), plus non-blocking runtime estimate banner when `N > 8`, and enables **Publish to GCS / Open in Colab ↗ / Auto-Run ▶** as soon as `clip_count >= 1`.
  5. **Feed Curation Controls on Rendered Episode & Swap Cards:**
     - **Visible / Hidden** pill toggle (`hidden: false` ↔ `true`), inline **Tag Editor** (add/remove tag chips + Save), and **Delete Video** button (with confirmation modal).

#### Module 11: Hermetic Packaging & Dependencies (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `requirements.txt`)
- Register in **both** `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`):
  - `"platodoom/character_swap.py"`
  - `"platodoom/gcs_storage.py"`
  - `"platodoom/watermark.py"`
  - `"platodoom/assets/platodoom_logo.png"`
  - `"scripts/migrate_drive_to_gcs.py"`
  - `"notebooks/MiniMax_H3_Character_Swap.ipynb"`
- Update `bin/platodoom.mjs` `defaultCfg` (`storage.gcs_project_id: "986841091516"`, `films.channels.knightcore.aspect_ratio: "9:16"`).
- Update `package.json` `files` array to include `"notebooks/MiniMax_H3_Character_Swap.ipynb"`.
- Update `requirements.txt` to add `google-cloud-storage>=2.14.0`.

---

## 4. Module Dependency Graph & Stage 3 Execution DAG

### 4.1 Acyclic Python Module Dependency Graph (Cold-Boot Safe)

```mermaid
graph TD
    CFG["platodoom/config.py\n(stdlib only)"]
    SEC["platodoom/security.py\n(stdlib only)"]
    GCS["platodoom/gcs_storage.py\n(stdlib top-level; lazy google.auth / storage / ffmpeg / PIL)"]
    WM["platodoom/watermark.py\n(stdlib top-level; lazy PIL / numpy / ffmpeg)"]
    CS["platodoom/character_swap.py\n(stdlib + ffprobe)"]
    CH["platodoom/channels.py\n(stdlib + ChannelGCSStore)"]
    EC["platodoom/episode_compiler.py\n(stdlib + plain headless agy subprocess)"]
    FC["platodoom/films_colab.py\n(stdlib top-level; lazy selenium)"]
    FLM["platodoom/films.py\n(stdlib HTTP server; lazy route handlers)"]
    MIG["scripts/migrate_drive_to_gcs.py\n(CLI/on-demand import only)"]

    GCS --> CFG
    GCS --> SEC
    WM --> GCS
    CS --> CFG
    CH --> CFG
    CH --> GCS
    CH --> CS
    CH --> WM
    EC --> CH
    FC --> CH
    FC --> CS
    FC --> GCS
    FLM --> CFG
    FLM -.->|"lazy on request"| GCS
    FLM -.->|"lazy on request"| CH
    FLM -.->|"lazy on request"| CS
    FLM -.->|"lazy on request"| EC
    FLM -.->|"lazy on request"| FC
    FLM -.->|"lazy on request"| WM
    FLM -.->|"lazy on migrate-gcs"| MIG
    MIG --> GCS
    MIG --> CH
    MIG --> FLM
```

> [!IMPORTANT]
> **Circular-Import & Cold-Boot Guard:** `platodoom/gcs_storage.py` MUST NOT import `platodoom/films.py` or `platodoom/channels.py`. `platodoom/films.py` lazy-imports heavy domain/cloud modules inside request handlers and CLI subcommands, guaranteeing `platodoom films` server cold boot stays `< 150 ms` (`<= 500 ms` mandatory budget) with zero circular imports.

### 4.2 Stage 3 Sequential vs. Parallel Execution DAG

```mermaid
flowchart LR
    subgraph P0["Phase 0: Baseline Hydration & Claim Gate (Sequential, ~2 min)"]
        C0["Both implementers read Blackboard & claim disjoint file sets"]
        H_S["storage-implementer hydrates owned Spec 001/002 files\nfrom /Users/diesel/Desktop/platodoom-cli/\n(config.py, watermark.py, platodoom_logo.png, 3 notebooks)"]
        H_A["architecture-implementer hydrates owned Spec 001/002 files\nfrom /Users/diesel/Desktop/platodoom-cli/\n(character_swap.py, channels.py, episode_compiler.py,\nfilms_colab.py, films.py, session.py, bundle manifests)"]
        C0 --> H_S
        C0 --> H_A
    end

    subgraph P1["Phase 1: Shared Signature Lock (Sequential Sync Point)"]
        LOCK["storage-implementer posts exact platodoom/gcs_storage.py,\nwatermark.py & migrate_drive_to_gcs.py signatures on Blackboard;\narchitecture-implementer acknowledges"]
    end

    subgraph P2S["Phase 2A: Storage Stream (Parallel — storage-implementer)"]
        S1["1. Update platodoom/config.py\n(986841091516 default + 9:16 channel schema)"]
        S2["2. Implement platodoom/gcs_storage.py\n(FilmsGCSStore, HTTP 206 Range, CAS catalog,\nweb_* faststart + non-black poster_* + curate_catalog_video)"]
        S3["3. Extend platodoom/watermark.py\n(apply_watermark_on_gcs_object + web re-packaging)"]
        S4["4. Implement scripts/migrate_drive_to_gcs.py\n(read-only Drive scan, md5/size skip, URI rewrite, backfill, receipt)"]
        S5["5. Upgrade all 3 Direct Colab Notebooks\n(headless GCS auth, 9:16/16:9 dynamic dims, 1..24 clips, web/catalog emit)"]
        S1 --> S2 --> S3 --> S4 --> S5
    end

    subgraph P2A["Phase 2B: Architecture Stream (Parallel — architecture-implementer)"]
        A1["1. Update character_swap.py & channels.py\n(ChannelGCSStore, 9:16 768x1344 default, 1..24 clips,\n1..9 visual / 0..3 voice <=15s / <=12 total caps)"]
        A2["2. Refactor episode_compiler.py\n(remove craft-lookup MCP, add check_plain_agy_preflight &\ncompile_single_custom_clip + <=200ms Verbatim)"]
        A3["3. Refactor films_colab.py\n(GCS @param stamping, secret guard, direct .ipynb upload, zero Drive API)"]
        A4["4. Refactor films.py & session.py\n(GCS routes + HTTP 206, 9:16|16:9 UI, Custom Clip Builder UI,\nHide/Tag/Delete curation UI, init-gcs & migrate-gcs CLI)"]
        A5["5. Update bundle.py, bin/platodoom.mjs,\npackage.json & requirements.txt"]
        A1 --> A2 --> A3 --> A4 --> A5
    end

    subgraph P3["Phase 3: Self-Verification & Clean Disjoint Commit (Sequential)"]
        V_S["storage-implementer verifies cold-import <100ms,\nnotebook JSON/secret audit, CAS & FFmpeg web/poster packaging"]
        V_A["architecture-implementer verifies <=500ms server boot,\nbundle digest parity, API/UI Playwright checks & 1..24 clip validation"]
    end

    H_S --> LOCK
    H_A --> LOCK
    LOCK --> S1
    LOCK --> A1
    S5 --> V_S
    A5 --> V_A
```

### 4.3 Explicit Sequential vs. Parallel Execution Rules
1. **Sequential Gate 1 (Phase 0 → Phase 1):** Both implementers MUST claim their disjoint file lists on the Blackboard and lock the exact exported names in Section 3.2 (`FilmsGCSStore`, `GCSStorageError`, `validate_gcs_object_path`, `encode_object_id`, `decode_object_id`, `package_rendered_video_for_web`, `curate_catalog_video`, `apply_watermark_on_gcs_object`, `run_drive_to_gcs_migration`) before writing callers.
2. **Parallel Execution (Phase 2A ∥ Phase 2B):** Because `storage-implementer` and `architecture-implementer` share **zero files** and bind strictly against the locked signatures in Section 3.2, Phase 2A and Phase 2B execute 100% in parallel across isolated git worktrees with zero merge conflicts when joined onto `agent/plan-20261204T185859-592-vnt0`.
3. **Sequential Verification Gate (Phase 3):**
   - `storage-implementer` validates valid `.ipynb` JSON structure across all 3 notebooks, zero Drive mount calls, zero secret patterns, `ffprobe`-verified `web_<id>.mp4` (`<= 25%` master size, `+faststart`, stereo 48 kHz AAC even on silent inputs) and non-black `poster_<id>.jpg` (`<= 150 KiB`), and `ifGenerationMatch` CAS conflict handling.
   - `architecture-implementer` validates ` RUNTIME_BUNDLE_MANIFEST` exact parity between `platodoom/bundle.py` and `bin/platodoom.mjs`, `<= 500 ms` `platodoom films` cold boot, zero `craft-lookup` references in UI/compiler preflight, `HTTP 400` server + UI rejection on `> 9` visual / `> 3` voice / `> 15.0s` voice / `> 12` combined refs, `9:16` (`768×1344`) default + `16:9` (`1344×768`) toggle persistence, and Playwright DOM/console verification (`{errors}` = zero).
