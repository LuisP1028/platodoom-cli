# Implementation Blueprint (Auto-Bridged for Run `20261204T185859-592-vnt0`)

## Strict Stage 3 Disjoint File-Ownership Partition (Zero Merge Overlap — MANDATORY)
Before editing any file, every active Stage 3 implementer MUST claim its owned paths on the Stage 3 Blackboard and post/verify shared exported function signatures and JSON payload field names so zero files overlap across worktrees:
- **`storage-implementer` (Exclusive Owner of GCS Backbone, Drive->GCS Migration, Config, Watermark Packaging & 3 Direct Notebooks):** Exclusively owns `platodoom/gcs_storage.py` (new unified GCS client, canonical bucket layout, scoped headless credentials, conflict policies, conditional optimistic-concurrency `feeds/catalog.json` & `video_meta.json` helpers, web proxy & non-black poster packaging), `scripts/migrate_drive_to_gcs.py` (new idempotent non-destructive Drive->GCS migrator + manifest path rewriter + catalog backfill), `platodoom/config.py` (GCS bucket/project config defaults & `9:16` channel defaults), `platodoom/watermark.py` (GCS-compatible on-demand watermarking + non-black poster helpers), and the 3 direct Colab notebooks (`notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`) updated for headless GCS I/O (zero Drive OAuth popups), dynamic `768x1344`/`1344x768` (`544x960`/`960x544`) dimensions, `1..N` clip assembly, and automatic `web_*.mp4`/`poster_*.jpg`/`video_meta.json`/`feeds/catalog.json` emission. Must NOT edit `films.py`, `channels.py`, `episode_compiler.py`, or `films_colab.py`.
- **`architecture-implementer` (Exclusive Owner of Studio Server, Channels, Compiler, Colab Launcher, Custom Clip Builder UI & Bundle Manifests):** Exclusively owns `platodoom/channels.py` (GCS-backed channel/episode/swap store consuming `platodoom/gcs_storage.py`, `9:16` default / `16:9` aspect validation, relaxed `1..N` clip bounds), `platodoom/episode_compiler.py` (single-clip `compile_single_clip` via plain local headless `agy` + Verbatim bypass, removing stale `craft-lookup` probes/labels), `platodoom/films_colab.py` (GCS-backed direct notebook staging without Drive OAuth popups), `platodoom/films.py` (GCS library/streaming/HTTP 206 playback, `9:16`/`16:9` toggle, Hide/Tag/Delete feed curation controls, Seed-Bank-Free Custom Clip Builder UI strictly capped at `<= 9` visual & `<= 3` voice / `<= 15s` refs with zero continuity/carry-over bloat, clean `agy` labels), and hermetic packaging manifests (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`, `requirements.txt`). Must NOT edit `gcs_storage.py`, `migrate_drive_to_gcs.py`, `config.py`, `watermark.py`, or `notebooks/*.ipynb`.

## Refined Specification
# Refined Specification (Auto-Bridged for Run `20261204T185859-592-vnt0`)

## Seed Specification (`functional_specification_003.md`)
# Functional Specification 003: Unified Google Cloud Storage (GCS) Backbone, Vertical 9:16 Default & Web Video Packaging, and Seed-Bank-Free Custom Clip Builder

**Status:** Approved Requirements — Locked After `/grill-me` Alignment (`DO NOT CODE YET`)  
**Target Product:** `platodoom films`, `platodoom films swap`, Direct Google Colab Video Notebooks, and Unified Cloud Asset Store  
**GCP Project Target:** `986841091516` (Single Dedicated GCS Bucket)  
**Downstream Dependencies:** Establishes the shared storage, aspect-ratio, and video-metadata contracts consumed by `functional_specification_004.md` (Automated Colab FIFO Batching) and `functional_specification_005.md` (Public TikTok-Style Vertical Video Website)  
**Evaluation Taxonomy:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Executive Summary, Scope & Non-Regression Boundary

### 1.1 Desired `{functionality}`
Evolve **PLATODOOM // FILMS** onto a unified cloud-native storage and authoring foundation that eliminates Google Drive bottlenecks, defaults to vertical-first video output, automatically packages finished renders for instant public web playback, and enables straightforward independent multi-clip authoring without relying on the Seed Bank.

Specifically, the system MUST deliver five cohesive capabilities:
1. **Single Source of Truth on Google Cloud Storage (GCS):**
   - Migrate `platodoom films`, `platodoom films swap`, and all three existing direct Google Colab video notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) from Google Drive to a **single GCS bucket** inside GCP project `986841091516`.
   - Ensure every reference asset uploaded via `platodoom films` (or later via the public website in Spec 005) resides in the exact same shared GCS reference library so both surfaces stay automatically synchronized with zero dual-storage mirroring or sync drift.
   - Eliminate interactive Google Drive mount OAuth popups during Google Colab notebook runs by accessing GCS directly with scoped credentials.
2. **Idempotent One-Time Drive → GCS Migration:**
   - Provide a safe, repeatable, non-destructive migration workflow that copies existing Google Drive studio assets (`PLATODOOM_FILMS_REFS/*`, `PLATODOOM_FILMS/channels/*`, `PLATODOOM_FILMS/.assets/*`, published manifests, rendered masters, and swap outputs) into the canonical GCS bucket structure and rewrites persisted manifest asset references to GCS URIs without deleting or altering any Google Drive originals.
3. **Vertical `9:16` Default with Clean `9:16` / `16:9` Toggle:**
   - Change the default Ref2VA episode aspect ratio to native vertical **`9:16` (`768×1344`)** while preserving full support for wide **`16:9` (`1344×768`)** (and matching `544×960` / `960×544` draft dimensions for 8-Step Turbo).
   - Expose a clean **`9:16` / `16:9`** selector inside `platodoom films` (persisted per channel and stamped into every `episode.json`) so the operator can switch freely between vertical and widescreen outputs without VRAM overhead.
4. **Automatic Web-Delivery Packaging, Lightweight Auto-Metadata & Feed Curation:**
   - Automatically generate three companion artifacts alongside every full-quality finished video render (Ref2VA episode masters, Turbo drafts when finalized, Character Swap outputs, and on-demand watermarked videos):
     - A **web-optimized playback copy** (compact faststart H.264/AAC MP4 designed for instant phone/browser loading and ~80% lower cloud egress than archival `CRF 14` masters).
     - A **poster frame thumbnail** (crisp JPEG image).
     - A **lightweight video metadata record** (channel, video kind `scene` vs. `swap`, aspect ratio `9:16` vs. `16:9`, duration, pixel dimensions, creation timestamp, premise/title snippet, auto-generated tags, optional operator tags, and visibility flag).
   - Auto-publish every newly finished video into a lightweight public GCS feed catalog (making it immediately visible to channel feeds and the randomized feed in Spec 005), while giving the operator simple **Hide / Show**, **Tag Edit**, and **Delete** controls directly inside `platodoom films`.
5. **Seed-Bank-Free Custom Clip Builder (`platodoom films`):**
   - Add a straightforward, uncluttered **Custom Clip Builder** mode alongside the existing Seed Bank Montage mode inside Ref2VA Episode Studio.
   - Allow the operator to build **`1` to `N` completely independent clips** (removing the artificial `3`-clip minimum floor and rigid `8`-clip ceiling): select that clip's exact references (capped strictly at MiniMax-H3's reference ceiling) → describe that clip's situation in plain English → compile that single clip via local headless `agy` (or Verbatim mode) → clip lands in the episode clip list → repeat independently for the next clip.
   - Remove stale `craft-lookup` labels and dead probes from the compiler UI and status displays so prompt compilation transparently reflects plain local headless `agy`.

### 1.2 Explicit Simplicity & Anti-Bloat Mandate
- **Independent Clips Only:** The Custom Clip Builder MUST stay dead simple. Do **not** add "story continuity" chaining, automatic "carry over previous clip references" toggles, multi-act narrative planners, or wizard step bloat. Each clip is authored independently and appended cleanly to the clip list.
- **No Dual-Storage Mirroring:** Once migrated to GCS, `platodoom films` MUST operate cleanly against GCS as the sole active storage backend rather than attempting live two-way synchronization with Google Drive.

### 1.3 Strict Non-Regression Boundary
All existing, working `platodoom films` capabilities MUST remain 100% functional after migrating to GCS:
- `Reference Library` categories (`people` with Gemini frontal-orthographic normalization default, `scenes`, `assets/{props,weapons,vehicles}`, `videos`, `voices`).
- Multi-channel switching (`knightcore`, `character-swap`, and custom Ref2VA or Character Swap channels) and sticky per-channel render profile persistence.
- Existing **Seed Bank Montage** workflow (`3–8` clip auto-draw, Seed Bank CRUD, Random Seed, single-clip re-roll, Verbatim mode).
- Complete **Character Swap (Video-to-Video)** workflow (`platodoom films swap`, SAM 3.1 `Mask Preview Only`, `Re-Run SAM`, `Proceed to Full Swap`, `Reload & Tweak`, 8-Step FL2V Turbo & 30-Step Un-Distilled Hero profiles, and all LoRA SHA-256 / no-`r34l1sm` safety invariants from Spec 001).
- Complete **3.0-second Animated CRT Glitch `PLATODOOM` Watermark & Shutdown** post-processing across all three notebooks plus on-demand watermarking (now reading/writing GCS videos non-destructively as `<stem>_watermarked.mp4` per Spec 002).
- **Direct Studio Run Isolation:** Launching any of the three existing notebooks from `platodoom films` (`Open in Colab ↗` or `Auto-Run ▶`) MUST continue executing the targeted job immediately with zero waiting behind any batch queue.

---

## 2. Canonical Unified GCS Storage Contract & Drive Migration

### 2.1 Logical Bucket Hierarchy (`gs://<bucket>/`)
All subsystems (`platodoom films`, direct Colab notebooks, Spec 004 FIFO batch notebooks & scheduler, and Spec 005 public website & SSH Server Mac API) MUST share one canonical GCS namespace:

```text
gs://<bucket>/
  studio_assets/
    platodoom_logo.png                        # Canonical transparent RGBA watermark asset
  refs/
    people/<filename>                         # Shared portraits (Studio + website ortho selfies)
    scenes/<filename>
    assets/
      props/<filename>
      weapons/<filename>
      vehicles/<filename>
    videos/<filename>                         # Shared source videos (Studio + website <=15s uploads)
    voices/<filename>                         # Shared voice samples (2-15s)
  channels/
    <channel_id>/
      channel.json                            # Channel manifest, aesthetics, aspect default, watermark, seed bank
      sets/<filename>                         # Channel-specific set references
      music/<filename>                        # Channel-specific external music beds
      episodes/<episode_id>/
        episode.json                          # Compiled episode manifest
        clip_01.mp4 ... clip_NN.mp4           # Unwatermarked individual clip checkpoints
        draft_clip_01.mp4 ...                 # Unwatermarked Turbo draft clip checkpoints
        master_<episode_id>.mp4               # Full-quality archival master (or draft_master_*.mp4)
        master_<episode_id>_watermarked.mp4   # Non-destructive on-demand watermark sibling (when applied)
        web_<episode_id>.mp4                  # Web-optimized faststart H.264/AAC playback copy
        poster_<episode_id>.jpg               # Video poster thumbnail
        video_meta.json                       # Canonical video metadata record
      jobs/<job_id>/
        swap_job.json                         # Compiled Character Swap manifest
        sam_mask_preview_<job_id>.mp4         # SAM 3.1 mask inspection overlay
        swap_<job_id>.mp4                     # Full-quality archival swap output
        swap_<job_id>_watermarked.mp4         # Non-destructive on-demand watermark sibling (when applied)
        web_<job_id>.mp4                      # Web-optimized faststart playback copy
        poster_<job_id>.jpg                   # Video poster thumbnail
        run_receipt.json                      # Execution & watermark telemetry receipt
        video_meta.json                       # Canonical video metadata record
  feeds/
    catalog.json                              # Lightweight public catalog index for instant website feeds
  queue/                                      # Reserved canonical FIFO queue namespace (governed by Spec 004)
    episodes/
    swap/
  submissions/                                # Reserved raw/staging submission namespace (governed by Spec 005)
```

### 2.2 GCS Configuration, Access Control & Security Hygiene
- **Bucket Configuration:** Configured once via `platodoom` user configuration (`storage.gcs_bucket`, `storage.gcs_project_id` defaulting to `986841091516`) or environment variables, with guided one-time bucket initialization/verification (confirming bucket existence, read/write access, and browser CORS headers for direct media playback).
- **Scoped Credentials & Zero Secret Leakage:**
  - Local credentials MUST be stored with strict owner-only permissions (`0o600`) and NEVER written to git-tracked files, `.platodoom.json`, logs, or embedded inside tracked `.ipynb` notebooks.
  - When staging a direct Colab notebook, GCS access MUST work headlessly (using Colab user-data secrets or short-lived scoped credentials—never hardcoding service-account private keys inside tracked or uploaded `.ipynb` files and never triggering interactive Drive mount OAuth popups).
- **Public Playback vs. Write Boundary:**
  - Only public playback objects (web proxies, poster thumbnails, feed catalog, and shared reference thumbnails needed by the public website) are readable by viewers via public read ACL or short-lived signed URLs; all write/delete operations MUST require authenticated server/studio credentials.
- **Conflict Hygiene & Atomic Finalization:**
  - Preserves existing filename sanitization and duplicate-filename conflict policies (`unique_suffix` default, optional overwrite/skip) across all reference, set, voice, music, and on-demand watermark uploads.
  - All notebook outputs and manifest updates MUST pass validation locally before uploading cleanly to GCS (never leaving half-written corrupt artifacts in canonical paths).

### 2.3 One-Time Google Drive → GCS Migration Contract
- **Scope:** Migrates all existing `PLATODOOM_FILMS_REFS` categories, `PLATODOOM_FILMS/.assets/platodoom_logo.png`, and every channel under `PLATODOOM_FILMS/channels/` (including `channel.json`, `sets/`, `music/`, `episodes/`, and `jobs/`).
- **Non-Destructive & Idempotent:**
  - NEVER deletes, trashes, or mutates any source file on Google Drive.
  - Running the migration multiple times skips already-migrated objects whose size/checksum match in GCS, resuming cleanly if interrupted mid-transfer.
- **Manifest Rewriting & Backfill:**
  - Rewrites legacy Drive file identifiers and Drive relative paths inside migrated `episode.json`, `swap_job.json`, and `channel.json` manifests to their canonical GCS object paths while preserving historical metadata.
  - Automatically backfills `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json` for already-rendered Drive masters/swaps so existing finished videos immediately appear in the showcase feed.
- **Migration Receipt:** Outputs a clear, machine-readable and human-readable summary listing total migrated objects, skipped duplicates, rewritten manifests, backfilled feed entries, and any errors (failing with a non-zero exit code if any object failed verification).

### 2.4 Localhost Studio Media Streaming & On-Demand Watermarking on GCS
- Inline thumbnails, audio previews, and HTML5 video playback inside `platodoom films` MUST stream cleanly from GCS with HTTP byte-range (`206 Partial Content`) seeking support and bounded local thumbnail caching.
- **On-Demand Watermark (GCS):** Lists rendered episode masters, rendered swap outputs, and shared `refs/videos/` objects from GCS, streams the source locally with bounded memory, applies the exact Spec 002 3.0-second CRT watermark & shutdown pass, uploads `<stem>_watermarked.mp4` non-destructively into the same GCS folder, generates an updated web proxy/poster/metadata record (preserving double-watermark guards), and cleans up all temporary local files on completion, error, or cancellation.

---

## 3. Vertical `9:16` Default, Aspect Ratio Selector & Web Media Packaging

### 3.1 Aspect Ratio Contract (`9:16` Default & `16:9` Option)
- **Supported Ref2VA Aspect Ratios:**
  - **`9:16` (New Default):** `768 × 1344` for 30-Step Realism production (`544 × 960` for 8-Step Turbo fast draft).
  - **`16:9` (Selectable Option):** `1344 × 768` for 30-Step Realism production (`960 × 544` for 8-Step Turbo fast draft).
  - Both targets are strictly 32-pixel aligned and share the exact same pixel budget (`1,032,192 px` at 768p; `522,240 px` at Turbo draft), guaranteeing zero VRAM regression and identical render speed between vertical and landscape modes.
- **Studio UI Selector & Persistence:**
  - `platodoom films` Ref2VA Episode Studio MUST display a clear **`9:16 Vertical` | `16:9 Landscape`** toggle defaulting to `9:16` on newly created channels and selectable per channel and per episode draft.
  - Persists the channel's preferred aspect ratio in local user config and `channel.json`, and snapshots exact `aspect_ratio`, `width`, and `height` into `episode.json`.
  - Existing pre-migration `16:9` episodes MUST remain 100% valid and re-playable/re-rollable at their original `1344×768` dimensions without forced mutation.
- **Notebook & Watermark Compliance:**
  - `MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` MUST read `width` and `height` dynamically from `episode.json` for generation, FFmpeg assembly, and 3.0-second CRT watermark scaling (guaranteeing zero logo clipping on `768×1344` portrait frames per Spec 002).
  - Character Swap channels continue preserving each source video's native aspect ratio (portrait, landscape, or square) per Spec 001.

### 3.2 Web-Delivery Packaging & Auto-Metadata Contract
Whenever a final video finishes rendering (Ref2VA master, Turbo draft master, Character Swap full output, or on-demand watermarked master):
1. **Archival Master Retained:** Full-quality archival MP4 remains untouched in GCS.
2. **Web-Optimized Playback Copy (`web_<id>.mp4`):**
   - Encoded as web-compatible H.264 (YUV 4:2:0) + 48 kHz stereo AAC with `faststart` container metadata placed at the beginning of the file for instant byte-range playback across mobile Safari, Android Chrome, and desktop browsers.
   - Tuned for crisp visual clarity at compact size (~`1–2 MiB` for a 5-second clip; ~`4–6 MiB` for a 30-second episode—an ~80% reduction in viewer egress vs. `CRF 14` archival masters).
3. **Poster Thumbnail (`poster_<id>.jpg`):**
   - Representative non-black frame extracted from the video (never taken from the final black CRT shutdown frames), encoded as clean JPEG (`<= 150 KiB`) preserving native aspect ratio.
4. **Canonical Per-Video Metadata (`video_meta.json`) & Feed Catalog (`feeds/catalog.json`):**
   - Every finished video writes a deterministic `video_meta.json` containing at minimum:
     - `video_id`, `channel_id`, `channel_title`, `video_kind` (`"scene"` or `"swap"`), `source` (`"studio"` or `"website"`).
     - `aspect_ratio` (`"9:16"`, `"16:9"`, or computed ratio), `width`, `height`, `duration_sec`, `fps`, `watermarked` (boolean).
     - `title` / short premise snippet, `tags` (auto-populated from channel slug, video kind, aspect ratio, and selected cast/scenario labels, plus operator-editable custom tags).
     - `hidden` (boolean, defaulting to `false` so finished videos auto-publish immediately to feeds).
     - `created_at` (UTC ISO-8601), plus canonical GCS paths for `web_video_path`, `master_video_path`, and `poster_path`.
   - Updating or completing a video atomically refreshes `feeds/catalog.json` (containing lightweight feed entries and channel summaries so public website feeds load in a single fast read).
5. **Studio Feed Curation Controls (`platodoom films`):**
   - Rendered Episode cards and Swap Job cards inside `platodoom films` MUST expose:
     - **Visible / Hidden toggle** (immediately hides or restores a video from `feeds/catalog.json` without deleting the GCS master).
     - **Quick tag editor** (add/remove lightweight tags persisted to `video_meta.json` and `feeds/catalog.json`).
     - **Delete action** (with confirmation; deletes the rendered video artifacts and removes the entry from `feeds/catalog.json`).

---

## 4. Seed-Bank-Free Custom Clip Builder (`platodoom films`)

### 4.1 Workspace Mode Switcher
Inside the Ref2VA Episode Studio of `platodoom films`, the composer MUST provide a clean two-mode switcher:
- **`Custom Clip Builder`:** Independent clip-by-clip authoring without touching or requiring the Seed Bank.
- **`Seed Bank Montage`:** Existing 1-click multi-scenario / continuous-narrative Seed Bank workflow preserved intact.

Switching between modes MUST NOT erase already-authored clips without confirmation, and the Seed Bank drawer MUST stay completely hidden/out of the way while in `Custom Clip Builder` mode.

### 4.2 Straightforward Independent Clip Authoring Loop (`1..N` Clips)
Each clip in `Custom Clip Builder` is authored independently via a single focused composer flow:
1. **Select This Clip's Exact References:**
   - Choose directly from the shared GCS library (`people`, `assets/{props,weapons,vehicles}`, `sets`, `voices`).
   - Display exact live slot assignments (`<Subject 1>`, `<Subject 2>`, ..., `<Voice 1>`) in the order selected so the operator knows precisely how references map into the clip.
   - **Hard MiniMax-H3 Context Caps (UI + Backend Enforced):**
     - Visual references (`people` + `assets` + `sets`): strictly **`1` to `9`** per clip (at least `1` visual reference required; attempting to add a 10th is blocked in UI with a live `X / 9` counter and rejected server-side with `HTTP 400`).
     - Voice references (`voices`): strictly **`0` to `3`** per clip, with combined voice duration **`<= 15.0s`** (`+0.25s` tolerance matching existing channel rules).
     - Combined mixed references (`visual + voice`): strictly **`<= 12`** per clip.
2. **Describe This Clip's Situation:**
   - Plain-English situation/action text box for this clip alone (required unless Verbatim raw prompt is provided).
   - Optional per-clip controls already native to `episode.json`: **frame count** (`56`, `73`, `90`, `107`, `124` on MiniMax-H3's `17k+5` ladder, defaulting to `124` / `5.0s`) and optional **camera style** (specific style from the channel's camera bank or automatic random draw).
   - **Zero Continuity Bloat:** No "story continuity" context injection from prior clips, no "keep previous references" state machinery—when starting the next clip, the composer starts fresh cleanly.
3. **Compile Clip via Local Headless `agy` (or Verbatim):**
   - Clicking **Compile & Add Clip** invokes local headless `agy` (using the channel's `aesthetics.md`, active render profile, dialogue/music settings, and this clip's exact references) to produce a single validated native 6-section MiniMax-H3 Ref2VA clip (`summary`, `detailed_description`, `overall_soundscape`, hydrated `<Subject 1..K>` / `<Picture 1..K>` bijection, realism trigger compliance).
   - Supports **Verbatim** bypass (`< 200 ms`, zero LLM call) when the operator prefers writing raw prompt text directly.
   - **No `craft-lookup`:** Prompt compilation MUST run strictly via plain headless `agy` with zero `craft-lookup` MCP probing, zero `craft-lookup` error gates, and all stale `craft-lookup` UI/telemetry labels removed.
4. **Independent Clip List Management (`1..N` Clips):**
   - Every compiled clip appends immediately to the episode's Clip-List Review below (`Clip 1`, `Clip 2`, ..., `Clip N`), showing its exact attached reference thumbnails, editable 6-section prompt, frame count, and deterministic seed.
   - Operator can **edit** prompt text inline, **re-roll** an individual clip independently, **reorder** clips (move up/down), or **remove** any clip, automatically keeping `clip_index` contiguous (`1..N`).
   - Repeat steps 1–3 for as many independent clips (`1` to `N`) as desired.
5. **Relaxed Clip-Count Bounds:**
   - Minimum clip count for valid Ref2VA episode manifests MUST be lowered from `3` to **`1`** across validation, compilation, publishing, and notebook assembly (`MiniMax_H3_Episode_Engine.ipynb` and `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`), enabling single-clip and 2-clip custom renders natively.
   - Remove the rigid `8`-clip upper wall in `Custom Clip Builder` (allowing `1..N` clips up to a sensible Colab-safe practical cap, e.g. `24` clips, with a non-blocking runtime estimate advisory when `N > 8` so the operator understands total Colab wall-clock time).
6. **Publish & Execute:**
   - Once `>= 1` clip is in the list (plus optional episode-wide music bed, aspect ratio `9:16` / `16:9`, and watermark ON/OFF toggle), the operator can **Publish to GCS**, **Publish & Open in Colab ↗**, or **Publish & Auto-Run ▶** (and in Spec 004, **Add to Batch Queue**).

---

## 5. Operational & Performance Budgets

| Operation / Resource | Mandatory Budget / Envelope | Physical & Architectural Basis |
|---|---|---|
| **Localhost Server Cold Boot (`platodoom films`)** | `<= 500 ms` | Preserves lazy-import startup invariant; GCS SDK and media libraries MUST NOT load eagerly at server boot. |
| **Single-Clip `agy` Compilation Latency** | Target `<= 25 s`, hard timeout `<= 55 s` | Compiling 1 clip instead of 6–8 simultaneously reduces prompt/output tokens by ~6× and keeps the clip-by-clip authoring loop responsive. |
| **Single-Clip Verbatim Bypass Latency** | `<= 200 ms` (`0` LLM calls) | Deterministic local hydration and bijection validation only. |
| **GCS Thumbnail & Catalog Listing** | `<= 1.5 s` warm listing (`<= 3 s` cold) | Single GCS prefix list + local LRU thumbnail cache; `feeds/catalog.json` kept compact (`<= 256 KiB` for up to 500 videos). |
| **Colab Headless GCS Asset Fetch** | `<= 3 s` per clip reference set (zero interactive OAuth dialogs) | GCP-internal GCS transfer replaces slow Drive FUSE mounts and eliminates manual Brave OAuth popup clicks. |
| **`9:16` vs. `16:9` GPU Parity** | `0%` VRAM increase (`768×1344` = `1,032,192 px` == `1344×768`) | Identical latent token count keeps A100/L4 render time and VRAM ceiling completely unchanged. |
| **Web Proxy Transcode + Poster Overhead** | `<= 3 s` for a 5s clip; `<= 8 s` for a 30s episode | Lightweight H.264/AAC pass producing ~`1–6 MiB` web proxy (`<= 25%` of archival `CRF 14` master size) and `<= 150 KiB` JPEG poster. |
| **Streaming Upload / Watermark Memory Ceiling** | `<= 16 MiB` steady-state transfer buffer (max `250 MiB` studio video) | Streaming GCS downloads/uploads with guaranteed `0o600` temp-file cleanup on success, error, or cancellation. |
| **Drive → GCS Migration Resilience** | 100% idempotent resume; zero Drive mutations | Checksum/size comparison skips already-transferred objects cleanly across interrupted runs. |

---

## 6. Edge Cases, Validation Rules & Deterministic Failure Modes

Every structural, storage, or validation failure MUST fail fast with explicit, actionable diagnostic context—never silently falling back to Google Drive, dropping references, or publishing corrupt metadata.

### 6.1 GCS & Migration Edge Cases
- **Unconfigured or Unreachable GCS Bucket:** Fail fast synchronously with a clear actionable error identifying the missing/invalid bucket configuration or missing GCP credentials (never silently reverting to Google Drive).
- **Interrupted Migration or Partial Upload:** Never mark an object or manifest migrated until GCS confirms full upload integrity; re-running the migration resumes cleanly from remaining objects without duplicating or overwriting valid files.
- **Legacy Drive Manifests During Transition:** Migrated manifests MUST have all asset paths rewritten cleanly to GCS URIs; if a migrated manifest references a missing/trashed Drive file that no longer exists, the migration MUST log it explicitly in the receipt as an unresolvable reference rather than silently fabricating broken GCS links.
- **Catalog Concurrency:** Updating `feeds/catalog.json` MUST use conditional generation preconditions (bounded optimistic retry `<= 5`) so concurrent finishes from two notebooks or Studio Hide/Delete actions never overwrite each other's catalog updates.

### 6.2 Aspect Ratio & Media Packaging Edge Cases
- **Invalid Dimensions / Non-32px Alignment:** Reject any Ref2VA manifest whose dimensions fail 32px alignment or violate supported `9:16` / `16:9` specifications (`HTTP 400`).
- **Single-Clip Assembly (`clip_count = 1`):** FFmpeg assembly MUST skip inter-clip crossfades cleanly when `clip_count == 1`, apply optional external music bed and optional 3.0-second CRT watermark cleanly, and emit valid `master_<id>.mp4`, `web_<id>.mp4`, `poster_<id>.jpg`, and `video_meta.json`.
- **All-Black Final Frames on Poster Extraction:** Because watermarked videos end in a pure-black CRT shutdown frame, poster frame extraction MUST sample from early/mid footage (before `duration - 3.0s` when `duration > 3.5s`, or midpoint for shorter clips) so thumbnails are never solid black.
- **Silent Source Videos (Character Swap):** Web proxy generation MUST preserve valid H.264/AAC container compliance whether or not the source video had an audio stream.

### 6.3 Custom Clip Builder Edge Cases
- **Reference Context Overflow:** Attempting to attach `> 9` visual references, `> 3` voice references, `> 15.0s` combined voice duration, or `> 12` combined visual+voice references to any single clip MUST be blocked in the UI and rejected with `HTTP 400` server-side.
- **Zero Visual References or Empty Situation:** Reject compilation immediately with explicit inline guidance (never silently injecting unrequested references or falling back to the Seed Bank).
- **Headless `agy` Missing or Timed Out:** Fail fast with explicit diagnostic status (`503` / `504`) preserving all already-compiled clips in the draft and letting the operator retry or switch to Verbatim mode without losing work.
- **Deleting or Reordering Clips:** Removing Clip `k` or reordering clips MUST deterministically renumber `clip_index` (`1..N`) and keep every clip's attached reference slots (`<Subject 1..K>`) intact.

---

## 7. Verification & `{correct required outputs}` Acceptance Matrix

Implementation is `{sufficient}` ONLY when ALL criteria below are verified against live runtime reality (real GCS bucket in GCP project `986841091516`, real headless `agy`, real FFmpeg media probing, and live Colab execution—zero mocked GCS pass-throughs):

1. **Unified GCS Storage & Zero-Drive Runtime (`{functionality}`):**
   - Uploading a person portrait (with Gemini ortho), prop, set, voice, music track, and source video in `platodoom films` stores each object cleanly under its canonical `gs://<bucket>/...` path, renders thumbnails and HTTP `206` seekable previews in the Studio UI, and completes with zero Google Drive API calls.
   - Staging and running all three direct Colab notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) reads inputs from GCS and writes outputs back to GCS headlessly with zero Drive mount OAuth popups and zero credentials embedded in any `.ipynb` file.
2. **Idempotent Drive → GCS Migration (`{correctness}`):**
   - Running the migration against existing Drive studio folders transfers all references, channels, episodes, swap jobs, and `platodoom_logo.png` cleanly to GCS without modifying Drive; running it a second time skips all identical objects with zero duplicates; migrated manifests load cleanly in `platodoom films`.
3. **Vertical `9:16` Default & Aspect Ratio Toggle (`{correct required outputs}`):**
   - Newly created/default Ref2VA channels default to `9:16` (`768×1344`), switching to `16:9` (`1344×768`) persists across restarts, and live rendered outputs in both orientations pass media-probe verification for exact resolution, valid audio/video streams, and properly scaled centered 3.0s CRT watermarks with zero clipping.
4. **Web Packaging, Auto-Metadata & Curation Controls (`{correct required outputs}`):**
   - Every completed render (and on-demand watermarked output) produces verified archival master MP4, compact faststart `web_*.mp4` (`<= 25%` of master size), non-black `poster_*.jpg`, valid `video_meta.json`, and updated `feeds/catalog.json` with `hidden: false`.
   - Toggling Hide/Show, editing tags, and deleting a video from `platodoom films` atomically updates `video_meta.json` and `feeds/catalog.json` without corrupting concurrent entries.
5. **Seed-Bank-Free Custom Clip Builder (`{functionality}` & `{correctness}`):**
   - Authoring a 1-clip custom video and a 4-clip independent custom episode in `Custom Clip Builder` (selecting distinct per-clip references and situations, compiling each via local headless `agy` with zero `craft-lookup` calls, reordering/deleting a clip, and publishing to GCS) produces a 100% valid `episode.json` with exact per-clip `<Subject 1..K>` bijection and assembles cleanly on Colab.
   - Attempting to exceed `9` visual refs, `3` voice refs, or `15.0s` voice audio is blocked in UI and fails fast (`HTTP 400`) on the server.
6. **Non-Regression & Budgets (`{errors}` = zero):**
   - `platodoom films` cold boot stays `<= 500 ms`.
   - Existing Seed Bank Montage, Character Swap (`platodoom films swap`), Gemini ortho, and Spec 002 watermark workflows pass end-to-end against GCS with zero `{errors}`.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — `functional_specification_003.md`

**Branch:** `agent/codebase-mapper-20261204T185859-592-vnt0`  
**Run ID:** `20261204T185859-592-vnt0`  
**Scope:** Existing `platodoom films` studio, config, prompt compiler, Colab launcher, and tracked MiniMax-H3 notebooks relative to `functional_specification_003.md` and `LANGUAGE.md`.

---

## 1. Current Project Shape & Entry Points

### Directory Layout & Distribution Manifests
- **Node/NPM CLI wrapper:**
  - `bin/platodoom.mjs` — Bootstraps Python venv/runtime and maintains `RUNTIME_BUNDLE_MANIFEST` (lines 16–50), which explicitly lists every distributed Python file, asset, channel file, and notebook.
  - `src/index.mjs`, `package.json` (`files` array, lines 15–28), `requirements.txt` (9 packages: `selenium`, `webdriver-manager`, `PyYAML`, `pydantic`, `httpx`, `google-genai`, `Pillow`, `numpy`, `scipy` — **no `google-cloud-storage` dependency currently listed**).
- **Python CLI & Core Package (`platodoom/`):**
  - `platodoom/cli.py` — `main()` (line 730) dispatches `subcmd == "films"` (line 787) to `platodoom.films.run_films_cli(...)`.
  - `platodoom/session.py` — Interactive REPL `/films [open|status|stop|modes|swap <mode>]` handler (lines 5117–5269).
  - `platodoom/config.py` — 5-level hierarchical configuration store (`DEFAULT_USER_CONFIG_SCHEMA`, lines 23–94; `load_user_config`, `save_user_config`, `set_user_config_value`, `get_user_config_value`, `atomic_write_json`). Already includes `storage.gcs_bucket`, `storage.gcs_project_id`, `storage.gcs_models_prefix`, `storage.gdrive_models_dir` (lines 35–41) and `films` defaults (lines 59–86).
  - `platodoom/films.py` (9,957 lines) — Localhost Studio HTTP server (`FilmsLocalServer`, `ThreadingHTTPServer`), embedded HTML/CSS/JS UI (`_render_studio_html`, line 3055), Google OAuth 2.0 PKCE (`FilmsAuthManager`, line 1236), Google Drive API v3 client (`FilmsDriveClient`, line 1865), thumbnail LRU cache (`ThumbnailLRUCache`, line 1788), ortho preview staging (`OrthoPreviewStagingStore`, line 1019), payload validators (`inspect_image_payload`, `inspect_video_payload`), and swap mode registry (`VALID_SWAP_MODES`, `resolve_films_swap_mode`).
  - `platodoom/channels.py` (4,225 lines) — Channel manifest & Seed Bank management, Ref2VA 6-section prompt formatting/validation (`format_ref2va_prompt`, `validate_ref2va_prompt`, `normalize_clip_picture_tokens`, `validate_picture_tokens`), render profile registry (`RENDER_PROFILE_REGISTRY`), audio payload inspection (`inspect_audio_payload`), episode validation (`validate_episode_manifest`), and Google Drive channel pack store (`ChannelDriveStore`, line 3027).
  - `platodoom/episode_compiler.py` (2,636 lines) — Local headless `agy` + `craft-lookup` MCP preflight (`check_agy_and_craft_lookup_preflight`, line 324), warm `qwen3.8-27b` fallback, Verbatim bypass (`compile_verbatim_episode`, line 1867), multi-clip compilation (`compile_episode_prompts`, line 2175), and single-clip re-roll (`reroll_single_clip`, line 2385).
  - `platodoom/films_colab.py` (1,078 lines) — In-memory `@param` stamping (`build_configured_episode_notebook_dict`, line 165), Drive `.ipynb` staging (`stage_episode_colab_notebook`, line 346), and Selenium Colab Auto-Run (`_run_selenium_colab_episode_worker`, line 617; `launch_episode_on_colab`, line 934).
  - `platodoom/person_ortho.py` (1,297 lines) — Gemini frontal-orthographic portrait normalization (`GeminiImageGovernor`, `synthesize_frontal_person_ortho`).
  - `platodoom/security.py` (968 lines) — Secret path denylist, redaction, and `0o600` credential hygiene.
  - `platodoom/bundle.py` (340 lines) — Runtime bundle file list (lines 41–60 include `platodoom/films.py`, `platodoom/films_colab.py`, and the two Ref2VA notebooks).
- **Channels & Tracked Notebooks:**
  - `channels/knightcore/aesthetics.md` — Visual Bible / aesthetics markdown loaded by `load_channel_aesthetics_markdown` (`platodoom/channels.py:232`).
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells) — 30-Step Realism LoRA production renderer.
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells) — 8-Step Turbo v1.1 LoRA fast draft renderer.
  - `notebooks/serve_sandcastle_vllm.ipynb` — vLLM serving notebook (unrelated to `films`).

### Critical Baseline Gap Observed (Spec 001 & Spec 002 Artifacts)
- `functional_specification_003.md` references prior Spec 001 (Character Swap UI, `swap_job.json`, `MiniMax_H3_Character_Swap.ipynb`, SAM 3.1 `Mask Preview Only`) and Spec 002 (3.0s Animated CRT Glitch `PLATODOOM` Watermark & Shutdown, `<stem>_watermarked.mp4`, on-demand watermark workflow).
- In the current repository state, **those Spec 001/002 implementations are not present**:
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` does not exist in `notebooks/`.
  - `platodoom/films.py` has `CHARACTER_SWAP_V15_FILENAME` (line 74) and `VALID_SWAP_MODES = ("fast", "final", "sam-fast", "sam-final")` (line 95), which currently map `fast`/`sam-fast` to `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` and `final`/`sam-final` to `MiniMax_H3_Episode_Engine.ipynb`.
  - No `swap_job.json`, `sam_mask_preview`, or `watermark` / CRT glitch implementation exists anywhere in `platodoom/` or `notebooks/`.

---

## 2. End-to-End Dataflow & Storage

### Current Runtime Dataflow (Google Drive-Coupled)
1. **CLI / Server Boot:**
   - `platodoom films` (`platodoom/cli.py:787` → `platodoom/films.py:9809`) starts `FilmsLocalServer` (`ThreadingHTTPServer` on loopback) with lazy imports so cold boot stays fast.
   - Authenticates via `FilmsAuthManager` (Google OAuth 2.0 PKCE + Drive `drive.file` scope) storing tokens in `~/.platodoom/` (`0o600`).
2. **Reference Library (`FilmsDriveClient`):**
   - Stores shared references in Google Drive under `PLATODOOM_FILMS_REFS/` (`people/`, `scenes/`, `assets/{props,weapons,vehicles}/`, `videos/`). Note: `voices/` is **not** currently a category in `VALID_STUDIO_CATEGORIES` (`platodoom/films.py:47`).
   - `people/` uploads optionally route through `OrthoPreviewStagingStore` + `platodoom/person_ortho.py` (`synthesize_frontal_person_ortho`).
   - Thumbnails and media are fetched via Drive API v3 and cached in `ThumbnailLRUCache` (`64 MiB`, `512` items).
3. **Channel & Episode Authoring (`ChannelDriveStore` + `episode_compiler.py`):**
   - Channels live in Google Drive under `PLATODOOM_FILMS/channels/<channel_id>/` (`channel.json`, `sets/`, `music/`, `episodes/<episode_id>/episode.json`).
   - UI (`_render_studio_html`) exposes Seed Bank Montage controls, `compile` (`POST /api/channels/<cid>/compile`), `reroll-clip` (`POST /api/channels/<cid>/reroll-clip`), and `publish` (`POST /api/channels/<cid>/episodes/publish`).
   - `compile_episode_prompts` enforces `MIN_EPISODE_CLIPS = 3` and `MAX_EPISODE_CLIPS = 8`, runs `check_agy_and_craft_lookup_preflight()` (requiring `craft-lookup` MCP enabled in `agy mcp list` and responding to JSON-RPC `tools/list`), then invokes headless `agy` (`_invoke_headless_agy`) to produce 6-section Ref2VA prompts.
   - `validate_episode_manifest` (`platodoom/channels.py:2632`) enforces `3 <= clip_count <= 8`, `1 <= len(references) <= 9` (no voice refs), and defaults `video_spec` to `CLIP_WIDTH = 1344`, `CLIP_HEIGHT = 768` (`16:9`).
4. **Colab Execution (`films_colab.py` + `notebooks/*.ipynb`):**
   - `stage_episode_colab_notebook` stamps `@param` values (`STUDIO_ROOT_NAME`, `REFS_ROOT_NAME`, `CHANNEL_ID`, `EPISODE_ID`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`) into the in-memory `.ipynb` and uploads it to the episode's Drive folder.
   - `launch_episode_on_colab` opens the Colab tab or runs Selenium Auto-Run (`COLAB_AUTO_CONFIRM_DIALOGS_JS` clicks `"Connect to Google Drive"` / `"Run anyway"` / `"OK"`).
   - Inside Colab, Cell 1 mounts Google Drive (`google.colab.drive.mount("/content/drive")`), Cell 5 reads `episode.json` and `drive_rel_path` assets from `/content/drive/MyDrive/...`, renders `clip_01.mp4 .. clip_NN.mp4` via ComfyUI, and Cell 6 (in `Episode_Engine`) assembles `master_<episode_id>.mp4` via FFmpeg (`xfade` / `acrossfade`, supporting `1..8` clips, already handling `clip_count == 1` at Cell 6 line 109). `Prompt_Lab_Turbo8` stitches `draft_master_<episode_id>.mp4` when `len > 1` or uses `draft_clip_01.mp4` directly when `len == 1`.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Function | Purpose & Reuse Strategy |
|---|---|---|
| `platodoom/config.py` | `DEFAULT_USER_CONFIG_SCHEMA`, `load_user_config`, `save_user_config`, `atomic_write_json` | Already has `storage.gcs_bucket` & `storage.gcs_project_id` keys; extend `films` channel schema with `aspect_ratio` default (`"9:16"`). |
| `platodoom/films.py` | `sanitize_reference_filename`, `inspect_image_payload`, `inspect_video_payload`, `ThumbnailLRUCache`, `OrthoPreviewStagingStore`, `FilmsLocalServer` | Reuse payload validation, filename sanitization, LRU thumbnail cache, ortho staging, and HTTP server/CSRF/session plumbing; swap Drive storage backend for GCS client. |
| `platodoom/channels.py` | `validate_channel_id`, `format_ref2va_prompt`, `validate_ref2va_prompt`, `normalize_clip_picture_tokens`, `validate_picture_tokens`, `inspect_audio_payload`, `snap_clip_num_frames`, `resolve_render_profile`, `validate_episode_manifest` | Reuse all Ref2VA prompt hydration/bijection validators, audio inspection (for `voices/` duration `<= 15.0s` checks), frame snapping, and render profile resolution. |
| `platodoom/episode_compiler.py` | `_resolve_agy_binary`, `_invoke_headless_agy`, `_extract_json_object_from_text`, `compile_verbatim_episode`, `_remap_episode_slots_to_clip_slots`, `_enforce_realism_trigger_in_prompt`, `_validate_and_hydrate_compiled_clips` | Reuse headless `agy` runner, JSON extraction, Verbatim bypass, slot remapping, and Ref2VA hydration for single-clip Custom Clip Builder compilation. |
| `platodoom/person_ortho.py` | `synthesize_frontal_person_ortho`, `GeminiImageGovernor` | Reuse unchanged for `people/` orthographic normalization. |
| `platodoom/films_colab.py` | `build_configured_episode_notebook_dict`, `_stamp_param_line`, `write_local_configured_episode_notebook`, `_run_selenium_colab_episode_worker`, `launch_episode_on_colab` | Reuse `@param` stamping and Selenium Auto-Run worker; update parameter stamping for GCS bucket/prefix instead of Drive root names, and remove Drive mount dialog clicking. |
| `platodoom/security.py` | `is_denylisted_secret_path`, `redact_env_secrets`, `strip_secrets_for_remote_sync` | Reuse for `0o600` GCS credential hygiene and preventing secret leakage into `.ipynb` or `.platodoom.json`. |

---

## 4. Required Code Edits, Additions & Callers

### A. New Modules & Artifacts Needed
1. **Unified GCS Storage Client** (e.g., `platodoom/gcs_store.py` or inside `platodoom/films.py`/`channels.py`):
   - Lazy-imported GCS operations (`<= 500 ms` server cold boot invariant) for `gs://<bucket>/` hierarchy (`studio_assets/`, `refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/`, `channels/<id>/...`, `feeds/catalog.json`).
   - HTTP `206 Partial Content` byte-range streaming for studio video/audio playback, `0o600` temp-file streaming (`<= 16 MiB` buffer), and conditional generation precondition updates (`<= 5` retries) for `feeds/catalog.json`.
   - Note: `google-cloud-storage` (or pure-stdlib/signed-JWT GCS JSON API) must be accounted for in `requirements.txt` if a third-party SDK is added.
2. **One-Time Idempotent Drive → GCS Migrator** (CLI subcommand `platodoom films migrate-gcs` or module `platodoom/drive_migrate.py`):
   - Reads `PLATODOOM_FILMS_REFS/*`, `PLATODOOM_FILMS/.assets/platodoom_logo.png`, and `PLATODOOM_FILMS/channels/*` from `FilmsDriveClient`/`ChannelDriveStore` read-only.
   - Skips matching size/checksum objects, rewrites `drive_rel_path` / Drive IDs in `channel.json`, `episode.json`, and `swap_job.json` to canonical GCS URIs, backfills `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json`, and emits machine/human receipt.
3. **Web-Delivery Packaging & Auto-Metadata Helper** (shared by Colab notebooks, migration backfill, and on-demand watermark):
   - Generates `web_<id>.mp4` (H.264 YUV420p + 48kHz stereo AAC + `-movflags +faststart`), non-black `poster_<id>.jpg` (`<= 150 KiB`, sampled before `duration - 3.0s`), `video_meta.json`, and atomic `feeds/catalog.json` update.
4. **Missing Spec 001 / Spec 002 Components** (if in scope for end-to-end verification in Section 7):
   - `notebooks/MiniMax_H3_Character_Swap.ipynb` + `swap_job.json` + SAM 3.1 UI/API in `platodoom/films.py`.
   - 3.0-second Animated CRT Glitch `PLATODOOM` Watermark & Shutdown pass + on-demand GCS watermark endpoint in `platodoom/films.py`.

### B. Existing Files Requiring Modification & Their Callers
- **`platodoom/config.py`**:
  - Add `aspect_ratio: "9:16"` default to `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` and channel defaults; ensure `storage.gcs_bucket` / `storage.gcs_project_id` (`"986841091516"`) are wired cleanly.
- **`platodoom/channels.py`**:
  - Change default `CLIP_WIDTH`/`CLIP_HEIGHT` from `1344`/`768` to `768`/`1344` (`9:16` default), add `ASPECT_RATIO_PRESETS` (`9:16` -> `768x1344` / `544x960`; `16:9` -> `1344x768` / `960x544`), validate 32px alignment.
  - Lower `MIN_EPISODE_CLIPS` from `3` to `1` and raise `MAX_EPISODE_CLIPS` from `8` to `24` (or mode-aware bounds) in `validate_episode_manifest`.
  - Add `voices` reference support (`0..3` voice refs, `<= 15.0s` combined duration via `inspect_audio_payload`, `<= 12` combined visual+voice, `1..9` visual refs).
  - Add `custom_clip_builder` to `VALID_EPISODE_MODES` and `aspect_ratio` persistence to `get_channel_preferences` / `save_channel_preferences` / `build_default_channel_manifest`.
  - Replace `ChannelDriveStore` Drive calls with GCS store calls (or compose GCS store) while preserving method contracts used by `platodoom/films.py` and `platodoom/films_colab.py`.
- **`platodoom/episode_compiler.py`**:
  - Remove `craft-lookup` MCP preflight (`check_agy_and_craft_lookup_preflight`), `_query_craft_lookup_for_qwen`, and all `craft-lookup` error gates/labels; run plain headless `agy`.
  - Add single-clip independent compilation function (e.g. `compile_single_custom_clip(...)`) supporting `1..9` visual refs, `0..3` voice refs (`<= 15.0s`), frame count, optional camera style, and Verbatim bypass (`<= 200 ms`), with zero cross-clip continuity injection.
  - Lower `MIN_EPISODE_CLIPS` check in `compile_episode_prompts` / `compile_verbatim_episode` from `3` to `1`.
- **`platodoom/films.py`**:
  - Wire `FilmsLocalServer` API routes (`/api/files*`, `/api/channels*`, new feed curation endpoints `hide`/`show`, `tags`, `delete`, GCS config/init endpoint, byte-range media streaming endpoint, single-clip compile endpoint, and on-demand watermark endpoint) to the GCS store instead of `FilmsDriveClient`.
  - Update `_render_studio_html`:
    - Remove `craft-lookup` UI labels (lines 4486, 4494, 7500–7502).
    - Add `9:16 Vertical` | `16:9 Landscape` aspect ratio toggle.
    - Add `Custom Clip Builder` | `Seed Bank Montage` workspace mode switcher (hiding Seed Bank drawer in Custom Clip Builder mode), live `X / 9` visual & `Y / 3` voice counters, `<Subject 1..K>` / `<Voice 1..M>` slot badges, independent clip authoring loop (`1..N` clips), reorder/delete/edit controls.
    - Add `voices` category tab & upload/preview support.
    - Add feed curation controls (Visible/Hidden toggle, quick tag editor, Delete with confirmation) on rendered Episode & Swap cards.
- **`platodoom/films_colab.py`**:
  - Update `build_configured_episode_notebook_dict` and `stage_episode_colab_notebook` to stamp `GCS_BUCKET` / GCS paths (and `ASPECT_RATIO` / `WIDTH` / `HEIGHT`) instead of `STUDIO_ROOT_NAME`/`REFS_ROOT_NAME` Drive folders, stage notebooks locally/GCS without Drive upload, and remove Drive mount dialog auto-clicking from Selenium worker.
- **`notebooks/MiniMax_H3_Episode_Engine.ipynb` & `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`**:
  - Replace Cell 1 `google.colab.drive.mount` with headless GCS credentialed access (Colab secrets / scoped token, zero hardcoded keys).
  - Read `episode.json` and `refs/` from GCS (`<= 3s` fetch), honor `width`/`height` dynamically from `episode.json` (defaulting `9:16` `768x1344` / `544x960`), relax `clip_count` upper check in `Episode_Engine` Cell 6 from `8` to `24`, and emit `web_<id>.mp4`, `poster_<id>.jpg`, `video_meta.json`, and atomic `feeds/catalog.json` update on completion.
- **`bin/platodoom.mjs`, `platodoom/bundle.py`, `package.json`, `requirements.txt`**:
  - Register any newly created Python modules, notebooks, and Python dependencies (`google-cloud-storage` if used) so CLI packaging/bundling remains intact.



## Planning Artifact: `architecture-and-dag.md`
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


## Planning Artifact: `storage-architecture.md`
# Storage & Consistency Architecture — `functional_specification_003.md`

**Run ID:** `20261204T185859-592-vnt0`  
**Role:** `storage-planner`  
**Target GCP Project:** `986841091516` (`gs://<bucket>/`)  
**Governing Vocabulary:** [`LANGUAGE.md`](../../LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Web Delivery Packaging}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Architectural Shift: Eliminating Google Drive Coupling

The current codebase persists all media and manifests across `FilmsDriveClient` (`platodoom/films.py:1865`) and `ChannelDriveStore` (`platodoom/channels.py:3027`), backed by opaque Google Drive `file_id`s, parent-folder graph queries, a local folder-ID cache (`~/.platodoom/films_drive_folders.json`), and interactive `google.colab.drive.mount("/content/drive")` FUSE mounts in Colab.

This architecture has three structural bottlenecks:
1. **O(N) Metadata Traversal & FUSE Stalls:** Listing episodes or resolving references requires multi-step Drive query trees (`_find_or_create_folder`, `_verify_folder_id`, `_list_folder_files` per episode) plus slow Drive FUSE synchronization inside Colab.
2. **Opaque ID Indirection:** Manifests (`episode.json`, `channel.json`) rely on mutable `drive_file_id` + `drive_rel_path` pairs, creating split-brain drift if files move or if multiple clients share a library.
3. **Interactive OAuth Gate:** Colab cannot run unattended without Selenium auto-clicking Drive mount dialogs (`COLAB_AUTO_CONFIRM_DIALOGS_JS` in `platodoom/films_colab.py:61`).

Replacing Drive with a **single GCS bucket** (`gs://<bucket>/` in project `986841091516`) unifies Studio (`platodoom films`), Direct Colab Notebooks, future Spec 004 FIFO Batch Workers, and future Spec 005 Public Website Readers on **path-addressed immutable objects** with strong global consistency. **Zero live dual-storage mirroring** is permitted after migration.

---

## 2. Storage Engine Physics & Access Patterns

Because `platodoom` spans local CLI control-plane state, high-throughput media blobs, and low-QPS catalog metadata, the persistence layer partitions data into **four distinct storage tiers** matched to their physical read/write access patterns rather than forcing an external RDBMS (PostgreSQL/SQLite) or Drive folder graph.

| Tier | Physical Medium & Data Structure | Access Pattern & Hot Path | Read / Write / Space Amplification |
|---|---|---|---|
| **Tier 1: Immutable Binary Media Blobs** (`refs/`, `studio_assets/`, `sets/`, `music/`, `clip_*.mp4`, `master_*.mp4`, `web_*.mp4`, `poster_*.jpg`, `swap_*.mp4`, `*_watermarked.mp4`) | GCS Distributed Object Store (immutable object versions indexed by lexicographical key prefix) | Write-once (upload/render), read-many via HTTP `Range` (`206 Partial Content`) or Colab batch fetch (`<= 3 s` per clip ref set) | **Write Amp = 1.0×** (single streaming resumable/multipart PUT with `<= 16 MiB` buffer). **Read Amp = 1.0×** (direct key GET / range slice; zero folder-ID resolution). **Space Amp:** `~1.0×` archival + `<= 25%` `web_*.mp4` proxy + `<= 150 KiB` `poster_*.jpg` (~80% viewer egress reduction). |
| **Tier 2: Public Feed Covering Index** (`feeds/catalog.json`) | Single compact JSON document in GCS (`<= 256 KiB` for up to 500 videos; ~500 B/entry), versioned by GCS `generation` | Read-heavy (`<= 1.5 s` warm / `<= 3 s` cold; single GET for all feeds). Low-QPS writes on render completion or Hide/Tag/Delete. | **Read Amp = O(1)** (1 GET replaces `O(channels × episodes)` prefix scans). **Write Amp = O(catalog_size)** (`<= 256 KiB` full-object CAS rewrite). *Scaling boundary:* valid up to ~2,000 entries (`~1 MiB`); beyond that, shard per-channel without changing `video_meta.json`. |
| **Tier 3: Per-Entity Authoritative Manifests** (`channel.json`, `episode.json`, `swap_job.json`, `video_meta.json`, `run_receipt.json`) | Prefix-partitioned JSON documents in GCS, versioned by GCS `generation` | Point GET/PUT by deterministic key (`channels/<cid>/...`). No multi-row joins. | **Read/Write Amp = 1.0×**. Eliminates Drive's N+1 parent queries (`list_episodes` drops from `1 + E` API calls to `1` prefix listing + optional metadata reads). |
| **Tier 4: Local Control Plane & Ephemeral Buffers** (`~/.platodoom/config.json`, `ThumbnailLRUCache`, `OrthoPreviewStagingStore`, `0o600` temp files) | Local POSIX file (`atomic_write_json`), in-memory `OrderedDict` LRU, and `0o700`/`0o600` `tempfile` scratch | Frequent local config reads (`<= 500 ms` server boot), thumbnail cache hits (`64 MiB` / `512` items), bounded `<= 16 MiB` transcode/watermark streaming | **Read Amp = 0 network calls** on warm thumbnail cache hit. Zero disk-backed SQLite/WAL bloat for transient previews. |

### 2.1 Why Object Prefix Partitioning + Covering Index Beats B+Tree / LSM RDBMS Here
- **No Always-On DB Daemon or Connection Pool:** `platodoom films` is an on-demand localhost CLI server (`<= 500 ms` cold boot) and Colab jobs run on ephemeral GCP VMs. Hosting Cloud SQL / Postgres or syncing a shared SQLite file over GCS introduces connection latency, VPC/auth complexity, or distributed-lock split-brain.
- **Immutability Eliminates Compaction & Page-Split Overhead:** Video files (`5–250 MiB`) are never mutated in place. GCS object generation atomicity replaces B+Tree page latches and LSM SSTable compaction for media blobs.
- **Deterministic Key Partitioning:**
  ```text
  gs://<bucket>/
    studio_assets/platodoom_logo.png
    refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/<filename>
    channels/<channel_id>/
      channel.json
      sets/<filename>
      music/<filename>
      episodes/<episode_id>/
        episode.json
        clip_01.mp4 ... clip_NN.mp4         (or draft_clip_01.mp4 ...)
        master_<episode_id>.mp4             (or draft_master_<episode_id>.mp4)
        master_<episode_id>_watermarked.mp4
        web_<episode_id>.mp4
        poster_<episode_id>.jpg
        video_meta.json
      jobs/<job_id>/
        swap_job.json
        sam_mask_preview_<job_id>.mp4
        swap_<job_id>.mp4
        swap_<job_id>_watermarked.mp4
        web_<job_id>.mp4
        poster_<job_id>.jpg
        run_receipt.json
        video_meta.json
    feeds/catalog.json
    queue/{episodes,swap}/                  (reserved Spec 004)
    submissions/                            (reserved Spec 005)
  ```
- **API Identifier Mapping (Backwards-Compatible Studio UI Keys):** Every API item returned to `platodoom films` replaces Drive `id` with the **URL-encoded canonical GCS object path** (e.g., `refs/people/knight_1.png` as `id` / `object_path`, plus `gcs_uri = "gs://<bucket>/refs/people/knight_1.png"` and `generation`). All path inputs MUST be validated against traversal (`..`, leading `/`, null bytes) and restricted to canonical prefixes (`refs/`, `channels/`, `studio_assets/`, `feeds/`).

---

## 3. Canonical Data & Manifest Schemas

### 3.1 Local Config (`~/.platodoom/config.json`)
Already defined in `platodoom/config.py:35-41` (`storage.gcs_bucket`, `storage.gcs_project_id` defaulting `"986841091516"`). Extend `films.channels.<cid>` (and `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]`):
- `aspect_ratio`: `"9:16"` (default) | `"16:9"`
- `episode_mode`: `"multi_scenario_montage"` | `"continuous_narrative"` | `"custom_clip_builder"`
- `default_clip_count`: integer (`1..24`; default `6` for montage, `1+` for custom builder)
- **Security rule (`0o600`):** Credentials/tokens remain strictly in `~/.platodoom/` (`0o600`) or ADC/Colab Secrets—never in project `.platodoom.json` or `.ipynb` templates.

### 3.2 `channel.json` (`channels/<channel_id>/channel.json`)
Extends `build_default_channel_manifest` (`platodoom/channels.py:2243`):
- `schema_version`: `2` (backward-compatible additive fields)
- `aspect_ratio`: `"9:16"` (new channel default) | `"16:9"`
- `width`, `height`: derived from `aspect_ratio` + active `render_profile` (`768×1344` or `544×960` for `9:16`; `1344×768` or `960×544` for `16:9`; strictly 32px-aligned)
- `min_clips`: `1` (lowered from `3`); `max_clips`: `24` (raised from `8`)
- `episode_mode`: supports `"custom_clip_builder"` alongside existing modes.

### 3.3 `episode.json` (`channels/<channel_id>/episodes/<episode_id>/episode.json`)
Normalized by `validate_episode_manifest` (`platodoom/channels.py:2632`):
- `clip_count`: `1 <= clip_count <= 24`, contiguous `clip_index == 1..N`.
- `video_spec`: `{ "aspect_ratio": "9:16"|"16:9", "width": int, "height": int, "fps": 24, "num_frames": 56|73|90|107|124, "clip_duration_sec": float, "video_crf": 14.0, "export_profile": "mp4_hq" }`.
  - Pre-migration `16:9` manifests (`1344×768`) remain valid without forced mutation.
- **Per-Clip Reference Contract (`clips[i].references`):**
  - Visual refs (`person`, `prop`, `weapon`, `vehicle`, `set`): `1 <= visual_count <= 9` (`<Subject 1..K>` / `<Picture 1..K>` bijection).
  - Voice refs (`voice`, from `refs/voices/`): `0 <= voice_count <= 3` (`<Voice 1..M>`), combined duration `<= 15.0s` (`+0.25s` tolerance, verified via `inspect_audio_payload`).
  - Combined refs: `visual_count + voice_count <= 12`.
  - Each reference object carries `{ "kind", "category", "name", "gcs_uri", "object_path", "generation" }` (migration preserves legacy `drive_rel_path`/`drive_file_id` only if unresolvable in receipt, rewriting valid ones to `gcs_uri` + `object_path`).
- `assets.music`: optional `{ "name", "gcs_uri", "object_path", "mix_config" }`.

### 3.4 `video_meta.json` & `feeds/catalog.json`
- **`video_meta.json` (authoritative per-video record):**
  ```json
  {
    "schema_version": 1,
    "video_id": "<episode_id_or_job_id>",
    "channel_id": "knightcore",
    "channel_title": "knightcore — Candid Late-Night Physical Comedy",
    "video_kind": "scene",
    "source": "studio",
    "aspect_ratio": "9:16",
    "width": 768,
    "height": 1344,
    "duration_sec": 15.0,
    "fps": 24,
    "watermarked": false,
    "title": "<short premise/title snippet>",
    "tags": ["knightcore", "scene", "9:16"],
    "hidden": false,
    "created_at": "2026-12-04T19:00:00Z",
    "updated_at": "2026-12-04T19:00:00Z",
    "master_video_path": "channels/knightcore/episodes/<id>/master_<id>.mp4",
    "watermarked_video_path": null,
    "web_video_path": "channels/knightcore/episodes/<id>/web_<id>.mp4",
    "poster_path": "channels/knightcore/episodes/<id>/poster_<id>.jpg"
  }
  ```
- **`feeds/catalog.json` (lightweight covering index):**
  ```json
  {
    "schema_version": 1,
    "updated_at": "2026-12-04T19:00:00Z",
    "channels": { "<channel_id>": { "channel_id": "...", "display_title": "...", "video_count": 12 } },
    "entries": [
      {
        "video_id": "...",
        "channel_id": "...",
        "channel_title": "...",
        "video_kind": "scene",
        "source": "studio",
        "aspect_ratio": "9:16",
        "width": 768,
        "height": 1344,
        "duration_sec": 15.0,
        "fps": 24,
        "watermarked": false,
        "title": "...",
        "tags": ["..."],
        "hidden": false,
        "created_at": "...",
        "web_video_path": "...",
        "poster_path": "...",
        "master_video_path": "...",
        "meta_path": "channels/.../video_meta.json"
      }
    ]
  }
  ```
  - Entries are sorted `created_at DESC, video_id ASC` deterministically. Note: `hidden` entries can either remain in `entries` with `"hidden": true` (filtered out by public website / visible feed views, immediately toggleable back to `false` by Studio without re-scanning) or be pruned only on `Delete`. Keeping `"hidden": true` in `catalog.json` allows `Show` in Studio to be an `O(1)` CAS flip without querying `video_meta.json`, while keeping payload `<= 256 KiB` for 500 videos.

---

## 4. Concurrency Control Protocols

Because writers span disconnected machines (localhost `platodoom films` `ThreadingHTTPServer`, direct Colab notebooks, and future Spec 004/005 workers) with zero shared lock daemon, **Optimistic Concurrency Control (OCC)** using GCS native object generations (`generation` + `ifGenerationMatch`) is the canonical concurrency protocol.

### 4.1 Optimistic CAS Loop for `feeds/catalog.json` and `video_meta.json`
1. **Read + Capture Generation:** Fetch object bytes and its `generation` integer from GCS metadata (`0` if HTTP `404` / object does not yet exist).
2. **Pure In-Memory Transform:** Parse JSON, validate schema, apply deterministic delta (`upsert_video`, `toggle_hidden`, `set_tags`, `remove_video`), recompute `channels` summary counts, and serialize compactly.
3. **Conditional Commit:** Upload with `ifGenerationMatch=<captured_generation>`.
4. **Bounded Retry on `412 Precondition Failed`:**
   - Retry up to **`MAX_CAS_RETRIES = 5`** (`6` total attempts) with truncated exponential backoff + jitter: `delay = min(1.6, 0.1 * (2 ** attempt)) + random.uniform(0, 0.05)`.
   - If attempt 6 fails with `412`, fail fast with `CATALOG_CONCURRENCY_CONFLICT` (`HTTP 409`) and actionable context—never silently overwrite.
5. **Why OCC Beats 2PL / Distributed Leases Here:**
   - **No Zombie Locks:** If a Colab GPU preempts mid-update, no lock stays held.
   - **Low Contention:** Render completions occur on minute timescales and Studio curation is human-paced (`P(collision) < 0.01`), yielding **1 RTT** in the 99%+ uncontended case.

### 4.2 Concurrent Reference Uploads & Filename Collision Resolution
- Studio `ThreadingHTTPServer` preserves `threading.BoundedSemaphore(MAX_CONCURRENT_UPLOADS = 3)` and per-category prefix `RLock`.
- **Atomic `create` vs `replace`:**
  - When `conflict_policy == "ask"`: list prefix; if absent, upload with `ifGenerationMatch=0`. If another thread/client raced and won, GCS returns `412`, which surfaces deterministically as `HTTP 409 DUPLICATE_CONFLICT`.
  - When `conflict_policy == "unique_suffix"`: resolve `<stem>_N.<ext>` and commit with `ifGenerationMatch=0`, advancing `N` if `412` occurs (`<= 5` retries).
  - When `conflict_policy == "replace"`: overwrite directly (or CAS on `generation` when updating metadata) and immediately invalidate `ThumbnailLRUCache` for `object_path`.

### 4.3 Idempotent Drive → GCS Migration Concurrency
- Single-operator CLI command (`platodoom films migrate-gcs`) processes objects sequentially/bounded-parallel (`<= 3` concurrent transfers, `<= 16 MiB` streaming buffer).
- **Content-Identity Skip Rule:** Before downloading from Drive, compare Drive file metadata `(size, md5Checksum)` against GCS blob metadata `(size, md5_hash)` (GCS stores base64 MD5 + CRC32C on every non-composite object; avoid composite multi-part objects that omit `md5Hash`, or compare `crc32c`/re-upload cleanly if `md5Hash` is absent). Exact match skips transfer with zero Drive download egress.

---

## 5. Isolation Levels & Anomaly Prevention

GCS guarantees **strong global read-after-write and read-after-metadata-update consistency** (linearizable single-object reads/writes and strongly consistent prefix listings). On top of single-object linearizability, multi-object state transitions enforce strict **topological commit ordering** and **Snapshot-Isolated CAS** to prevent cross-object anomalies:

| Anomaly | Concrete Failure Scenario | Prevention Mechanism |
|---|---|---|
| **Lost Update** | Colab A finishes `ep_01` and Colab B finishes `ep_02` (or Studio toggles `hidden=true`) simultaneously on `feeds/catalog.json`. | `ifGenerationMatch` CAS loop (`<= 5` retries) forces the losing writer to re-read the winning generation and merge its delta cleanly. |
| **Dirty Read / Corrupt Artifact** | Viewer or Colab reads `master_<id>.mp4`, `web_<id>.mp4`, or `clip_02.mp4` while an upload is mid-stream or failed transcode. | All outputs stage to local `*.part.*` files, pass local `ffprobe` / JSON schema validation first, and upload as a single atomic GCS object replacement (GCS never exposes uncommitted uploads). |
| **Dangling Pointer (Phantom/Broken FK)** | `feeds/catalog.json` lists a new video before `web_<id>.mp4` or `poster_<id>.jpg` exists, or stays listed after `Delete`. | **Create Commit Order:** `1. master/swap` → `2. web_* + poster_*` → `3. video_meta.json` → `4. feeds/catalog.json` CAS. **Delete Order (Reverse):** `1. feeds/catalog.json` CAS removal → `2. video_meta.json` + media objects delete. |
| **Cross-Document Write Skew** | Operator 1 edits `tags` while Operator 2 toggles `hidden` on the same video across `video_meta.json` and `feeds/catalog.json`. | **Single-Writer Authority Projection:** All metadata mutations (`tags`, `hidden`, `watermarked`) commit to `video_meta.json` via `ifGenerationMatch` CAS **first**, then project the *entire* winning `video_meta.json` snapshot into `feeds/catalog.json` via CAS. Neither field can overwrite the other's update. |
| **Stale Cache / Torn Range Read** | User replaces `refs/people/hero.png` (`conflict_policy="replace"`) or seeks an overwritten video via HTTP `206`. | `ThumbnailLRUCache` keys by `(bucket, object_path, str(generation))` (replacing Drive `(email, file_id, mtime)`). HTTP `206` responses emit GCS `ETag`/`generation` and honor `If-Range`, forcing fresh `200`/`206` fetch if object generation changed mid-playback. |

---

## 6. Durability & Crash Recovery Mechanics

### 6.1 Local Configuration & Staging Durability (`platodoom films`)
- **Config & Credential Files:** `atomic_write_json` (`platodoom/config.py:129`) writes to a same-directory `mkstemp` file, applies `os.fchmod(fd, 0o600)` for config/secrets, calls `handle.flush()` + `os.fsync(handle.fileno())`, and commits via `os.replace()`. Power loss or `SIGKILL` never leaves truncated `~/.platodoom/config.json`.
- **Bounded Streaming & Temp Cleanup:** On-demand watermarking and GCS byte-range/media operations stream in chunks (`<= 16 MiB` RAM ceiling, `<= 250 MiB` max video) into `0o700` temp dirs / `0o600` temp files (`mkstemp`), with guaranteed deletion in `try/finally`, cancellation handlers, and `atexit` hooks (`OrthoPreviewStagingStore` pattern).

### 6.2 Colab Per-Clip Checkpointing & Crash Recovery
With `Custom Clip Builder` raising the clip ceiling from `8` to `24` clips (24 × ~60–90s = 24–36 min wall time), Colab preemption recovery is mandatory:
1. **Local Render + Validate:** Each clip renders on Colab NVMe (`/content/work/<ep_id>/clip_NN.mp4.part.mp4`) and must pass local `ffprobe` (`video` stream present, `duration > 0.1s`, expected `width×height`).
2. **Immediate GCS Checkpoint Upload:** Validated `clip_NN.mp4` (or `draft_clip_NN.mp4`) is uploaded immediately to `gs://<bucket>/channels/<cid>/episodes/<ep_id>/clip_NN.mp4` before starting clip `N+1`.
3. **Deterministic Crash-Resume (`REROLL_CLIP == 0`):** On restart, Cell 5 checks GCS for `clip_NN.mp4`; if present and non-empty, downloads to `/content/work/`, verifies `ffprobe` integrity, and skips re-rendering (`[crash-resume]`). If corrupt/missing, re-renders cleanly.
4. **Targeted Re-Roll (`REROLL_CLIP > 0`):** Only `clip_<REROLL_CLIP:02d>.mp4` is re-rendered and overwritten in GCS; all other `clip_XX.mp4` checkpoints remain untouched, followed by full re-assembly (`master_*` → `web_*` → `poster_*` → `video_meta.json` → `feeds/catalog.json`).

### 6.3 On-Demand Watermark Non-Destructive Recovery & Double-Watermark Guard
- Reads `<stem>.mp4` from GCS in `<= 16 MiB` chunks to `0o600` temp file; rejects stems already ending in `_watermarked` or `video_meta.watermarked == true` unless explicitly allowed per Spec 002 double-watermark guard.
- Renders Spec 002 3.0s CRT watermark to `<stem>_watermarked.mp4.part.mp4`, validates via `ffprobe` (resolution, audio/video streams), uploads `<stem>_watermarked.mp4` non-destructively alongside `<stem>.mp4`, updates `web_<id>.mp4`, `poster_<id>.jpg` (sampled before `duration - 3.0s` when `duration > 3.5s` so the final CRT shutdown black frame is never picked), `video_meta.json` (`watermarked: true`, `watermarked_video_path`), and `feeds/catalog.json` via CAS.
- Any error or cancellation leaves the original `<stem>.mp4` untouched and purges local temp files.

### 6.4 Drive → GCS Migration Failure & Receipt Semantics
- Never mutates or deletes Google Drive files.
- If a Drive manifest (`episode.json`, `swap_job.json`, `channel.json`) references a missing/trashed Drive file ID, the migrator **fails to resolve that asset rather than fabricating a broken GCS URI**, records it explicitly in `unresolvable_references` in the migration receipt, and exits non-zero if any transfer or verification failed.
- Manifest rewriting commits `episode.json` / `swap_job.json` / `channel.json` and backfills `web_*`, `poster_*`, `video_meta.json`, and `feeds/catalog.json` **only after** referenced binary objects are verified in GCS.

### 6.5 Justified Relaxations of Strict Serializability
- **No Cross-Object Multi-Key 2PC:** Uploading `master_*.mp4`, `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json` spans 5 GCS objects without a distributed transaction coordinator. **Justification:** Objects `1–3` are keyed uniquely per `episode_id`/`job_id`, so concurrent jobs never collide on them, and topological commit ordering ensures `feeds/catalog.json` (the sole shared index) is only updated after steps `1–3` are durable.
- **No Disk-Backed Local Thumbnail DB:** `ThumbnailLRUCache` stays in-process RAM (`64 MiB` / `512` items). **Justification:** Preserves `<= 500 ms` cold boot, avoids local cache invalidation staleness across restarts, and GCS prefix reads + object fetches meet the `<= 1.5 s` warm / `<= 3 s` cold listing budget.

---

## 7. Implementation Contracts & Peer Handoff Notes

1. **Lazy-Loaded GCS Client (`<= 500 ms` Cold Boot Invariant):**
   - `platodoom/films.py` and `platodoom/cli.py` MUST NOT eagerly import `google.cloud.storage` or heavy HTTP/media SDKs at module import time.
   - GCS operations should be encapsulated in a dedicated lazy-imported store module (e.g., `platodoom/gcs_store.py`) supporting:
     - `if_generation_match` conditional reads/writes,
     - `Range` byte-range streaming (`206 Partial Content`, `<= 16 MiB` buffer, `ETag`/`generation` propagation),
     - prefix listing (`delimiter="/"` where needed),
     - `md5_hash` / `crc32c` / `size` inspection for migration idempotency,
     - explicit fail-fast errors (`GCS_NOT_CONFIGURED`, `GCS_AUTH_REQUIRED`, `GCS_UNREACHABLE`, `CATALOG_CONCURRENCY_CONFLICT`) with **zero silent fallback to Google Drive**.
2. **Note for `stack-planner` / `architecture-planner`:**
   - Decide between lazy-imported `google-cloud-storage` (requires adding `google-cloud-storage` to `requirements.txt`; already pre-installed in Google Colab) vs. pure-`httpx`/stdlib GCS JSON API (`storage.googleapis.com/storage/v1` + `/upload/storage/v1`). Either option MUST expose exact `generation` / `ifGenerationMatch`, `Range` byte-range streaming, and `0o600` credential loading without embedding keys in `.ipynb` files.
3. **Note for `optimization-planner`:**
   - Watch list-amplification in `list_channel_assets` / `list_episodes`: use a single prefix list on `channels/<cid>/episodes/` (or read `feeds/catalog.json` for rendered feed cards) and cache thumbnails by `(bucket, object_path, generation)` to keep warm Studio refresh `<= 1.5 s`.


## Planning Artifact: `codebase-map.md`
# Codebase & Dataflow Map — `functional_specification_003.md`

**Branch:** `agent/codebase-mapper-20261204T185859-592-vnt0`  
**Run ID:** `20261204T185859-592-vnt0`  
**Scope:** Existing `platodoom films` studio, config, prompt compiler, Colab launcher, and tracked MiniMax-H3 notebooks relative to `functional_specification_003.md` and `LANGUAGE.md`.

---

## 1. Current Project Shape & Entry Points

### Directory Layout & Distribution Manifests
- **Node/NPM CLI wrapper:**
  - `bin/platodoom.mjs` — Bootstraps Python venv/runtime and maintains `RUNTIME_BUNDLE_MANIFEST` (lines 16–50), which explicitly lists every distributed Python file, asset, channel file, and notebook.
  - `src/index.mjs`, `package.json` (`files` array, lines 15–28), `requirements.txt` (9 packages: `selenium`, `webdriver-manager`, `PyYAML`, `pydantic`, `httpx`, `google-genai`, `Pillow`, `numpy`, `scipy` — **no `google-cloud-storage` dependency currently listed**).
- **Python CLI & Core Package (`platodoom/`):**
  - `platodoom/cli.py` — `main()` (line 730) dispatches `subcmd == "films"` (line 787) to `platodoom.films.run_films_cli(...)`.
  - `platodoom/session.py` — Interactive REPL `/films [open|status|stop|modes|swap <mode>]` handler (lines 5117–5269).
  - `platodoom/config.py` — 5-level hierarchical configuration store (`DEFAULT_USER_CONFIG_SCHEMA`, lines 23–94; `load_user_config`, `save_user_config`, `set_user_config_value`, `get_user_config_value`, `atomic_write_json`). Already includes `storage.gcs_bucket`, `storage.gcs_project_id`, `storage.gcs_models_prefix`, `storage.gdrive_models_dir` (lines 35–41) and `films` defaults (lines 59–86).
  - `platodoom/films.py` (9,957 lines) — Localhost Studio HTTP server (`FilmsLocalServer`, `ThreadingHTTPServer`), embedded HTML/CSS/JS UI (`_render_studio_html`, line 3055), Google OAuth 2.0 PKCE (`FilmsAuthManager`, line 1236), Google Drive API v3 client (`FilmsDriveClient`, line 1865), thumbnail LRU cache (`ThumbnailLRUCache`, line 1788), ortho preview staging (`OrthoPreviewStagingStore`, line 1019), payload validators (`inspect_image_payload`, `inspect_video_payload`), and swap mode registry (`VALID_SWAP_MODES`, `resolve_films_swap_mode`).
  - `platodoom/channels.py` (4,225 lines) — Channel manifest & Seed Bank management, Ref2VA 6-section prompt formatting/validation (`format_ref2va_prompt`, `validate_ref2va_prompt`, `normalize_clip_picture_tokens`, `validate_picture_tokens`), render profile registry (`RENDER_PROFILE_REGISTRY`), audio payload inspection (`inspect_audio_payload`), episode validation (`validate_episode_manifest`), and Google Drive channel pack store (`ChannelDriveStore`, line 3027).
  - `platodoom/episode_compiler.py` (2,636 lines) — Local headless `agy` + `craft-lookup` MCP preflight (`check_agy_and_craft_lookup_preflight`, line 324), warm `qwen3.8-27b` fallback, Verbatim bypass (`compile_verbatim_episode`, line 1867), multi-clip compilation (`compile_episode_prompts`, line 2175), and single-clip re-roll (`reroll_single_clip`, line 2385).
  - `platodoom/films_colab.py` (1,078 lines) — In-memory `@param` stamping (`build_configured_episode_notebook_dict`, line 165), Drive `.ipynb` staging (`stage_episode_colab_notebook`, line 346), and Selenium Colab Auto-Run (`_run_selenium_colab_episode_worker`, line 617; `launch_episode_on_colab`, line 934).
  - `platodoom/person_ortho.py` (1,297 lines) — Gemini frontal-orthographic portrait normalization (`GeminiImageGovernor`, `synthesize_frontal_person_ortho`).
  - `platodoom/security.py` (968 lines) — Secret path denylist, redaction, and `0o600` credential hygiene.
  - `platodoom/bundle.py` (340 lines) — Runtime bundle file list (lines 41–60 include `platodoom/films.py`, `platodoom/films_colab.py`, and the two Ref2VA notebooks).
- **Channels & Tracked Notebooks:**
  - `channels/knightcore/aesthetics.md` — Visual Bible / aesthetics markdown loaded by `load_channel_aesthetics_markdown` (`platodoom/channels.py:232`).
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells) — 30-Step Realism LoRA production renderer.
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells) — 8-Step Turbo v1.1 LoRA fast draft renderer.
  - `notebooks/serve_sandcastle_vllm.ipynb` — vLLM serving notebook (unrelated to `films`).

### Critical Baseline Gap Observed (Spec 001 & Spec 002 Artifacts)
- `functional_specification_003.md` references prior Spec 001 (Character Swap UI, `swap_job.json`, `MiniMax_H3_Character_Swap.ipynb`, SAM 3.1 `Mask Preview Only`) and Spec 002 (3.0s Animated CRT Glitch `PLATODOOM` Watermark & Shutdown, `<stem>_watermarked.mp4`, on-demand watermark workflow).
- In the current repository state, **those Spec 001/002 implementations are not present**:
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` does not exist in `notebooks/`.
  - `platodoom/films.py` has `CHARACTER_SWAP_V15_FILENAME` (line 74) and `VALID_SWAP_MODES = ("fast", "final", "sam-fast", "sam-final")` (line 95), which currently map `fast`/`sam-fast` to `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` and `final`/`sam-final` to `MiniMax_H3_Episode_Engine.ipynb`.
  - No `swap_job.json`, `sam_mask_preview`, or `watermark` / CRT glitch implementation exists anywhere in `platodoom/` or `notebooks/`.

---

## 2. End-to-End Dataflow & Storage

### Current Runtime Dataflow (Google Drive-Coupled)
1. **CLI / Server Boot:**
   - `platodoom films` (`platodoom/cli.py:787` → `platodoom/films.py:9809`) starts `FilmsLocalServer` (`ThreadingHTTPServer` on loopback) with lazy imports so cold boot stays fast.
   - Authenticates via `FilmsAuthManager` (Google OAuth 2.0 PKCE + Drive `drive.file` scope) storing tokens in `~/.platodoom/` (`0o600`).
2. **Reference Library (`FilmsDriveClient`):**
   - Stores shared references in Google Drive under `PLATODOOM_FILMS_REFS/` (`people/`, `scenes/`, `assets/{props,weapons,vehicles}/`, `videos/`). Note: `voices/` is **not** currently a category in `VALID_STUDIO_CATEGORIES` (`platodoom/films.py:47`).
   - `people/` uploads optionally route through `OrthoPreviewStagingStore` + `platodoom/person_ortho.py` (`synthesize_frontal_person_ortho`).
   - Thumbnails and media are fetched via Drive API v3 and cached in `ThumbnailLRUCache` (`64 MiB`, `512` items).
3. **Channel & Episode Authoring (`ChannelDriveStore` + `episode_compiler.py`):**
   - Channels live in Google Drive under `PLATODOOM_FILMS/channels/<channel_id>/` (`channel.json`, `sets/`, `music/`, `episodes/<episode_id>/episode.json`).
   - UI (`_render_studio_html`) exposes Seed Bank Montage controls, `compile` (`POST /api/channels/<cid>/compile`), `reroll-clip` (`POST /api/channels/<cid>/reroll-clip`), and `publish` (`POST /api/channels/<cid>/episodes/publish`).
   - `compile_episode_prompts` enforces `MIN_EPISODE_CLIPS = 3` and `MAX_EPISODE_CLIPS = 8`, runs `check_agy_and_craft_lookup_preflight()` (requiring `craft-lookup` MCP enabled in `agy mcp list` and responding to JSON-RPC `tools/list`), then invokes headless `agy` (`_invoke_headless_agy`) to produce 6-section Ref2VA prompts.
   - `validate_episode_manifest` (`platodoom/channels.py:2632`) enforces `3 <= clip_count <= 8`, `1 <= len(references) <= 9` (no voice refs), and defaults `video_spec` to `CLIP_WIDTH = 1344`, `CLIP_HEIGHT = 768` (`16:9`).
4. **Colab Execution (`films_colab.py` + `notebooks/*.ipynb`):**
   - `stage_episode_colab_notebook` stamps `@param` values (`STUDIO_ROOT_NAME`, `REFS_ROOT_NAME`, `CHANNEL_ID`, `EPISODE_ID`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`) into the in-memory `.ipynb` and uploads it to the episode's Drive folder.
   - `launch_episode_on_colab` opens the Colab tab or runs Selenium Auto-Run (`COLAB_AUTO_CONFIRM_DIALOGS_JS` clicks `"Connect to Google Drive"` / `"Run anyway"` / `"OK"`).
   - Inside Colab, Cell 1 mounts Google Drive (`google.colab.drive.mount("/content/drive")`), Cell 5 reads `episode.json` and `drive_rel_path` assets from `/content/drive/MyDrive/...`, renders `clip_01.mp4 .. clip_NN.mp4` via ComfyUI, and Cell 6 (in `Episode_Engine`) assembles `master_<episode_id>.mp4` via FFmpeg (`xfade` / `acrossfade`, supporting `1..8` clips, already handling `clip_count == 1` at Cell 6 line 109). `Prompt_Lab_Turbo8` stitches `draft_master_<episode_id>.mp4` when `len > 1` or uses `draft_clip_01.mp4` directly when `len == 1`.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Function | Purpose & Reuse Strategy |
|---|---|---|
| `platodoom/config.py` | `DEFAULT_USER_CONFIG_SCHEMA`, `load_user_config`, `save_user_config`, `atomic_write_json` | Already has `storage.gcs_bucket` & `storage.gcs_project_id` keys; extend `films` channel schema with `aspect_ratio` default (`"9:16"`). |
| `platodoom/films.py` | `sanitize_reference_filename`, `inspect_image_payload`, `inspect_video_payload`, `ThumbnailLRUCache`, `OrthoPreviewStagingStore`, `FilmsLocalServer` | Reuse payload validation, filename sanitization, LRU thumbnail cache, ortho staging, and HTTP server/CSRF/session plumbing; swap Drive storage backend for GCS client. |
| `platodoom/channels.py` | `validate_channel_id`, `format_ref2va_prompt`, `validate_ref2va_prompt`, `normalize_clip_picture_tokens`, `validate_picture_tokens`, `inspect_audio_payload`, `snap_clip_num_frames`, `resolve_render_profile`, `validate_episode_manifest` | Reuse all Ref2VA prompt hydration/bijection validators, audio inspection (for `voices/` duration `<= 15.0s` checks), frame snapping, and render profile resolution. |
| `platodoom/episode_compiler.py` | `_resolve_agy_binary`, `_invoke_headless_agy`, `_extract_json_object_from_text`, `compile_verbatim_episode`, `_remap_episode_slots_to_clip_slots`, `_enforce_realism_trigger_in_prompt`, `_validate_and_hydrate_compiled_clips` | Reuse headless `agy` runner, JSON extraction, Verbatim bypass, slot remapping, and Ref2VA hydration for single-clip Custom Clip Builder compilation. |
| `platodoom/person_ortho.py` | `synthesize_frontal_person_ortho`, `GeminiImageGovernor` | Reuse unchanged for `people/` orthographic normalization. |
| `platodoom/films_colab.py` | `build_configured_episode_notebook_dict`, `_stamp_param_line`, `write_local_configured_episode_notebook`, `_run_selenium_colab_episode_worker`, `launch_episode_on_colab` | Reuse `@param` stamping and Selenium Auto-Run worker; update parameter stamping for GCS bucket/prefix instead of Drive root names, and remove Drive mount dialog clicking. |
| `platodoom/security.py` | `is_denylisted_secret_path`, `redact_env_secrets`, `strip_secrets_for_remote_sync` | Reuse for `0o600` GCS credential hygiene and preventing secret leakage into `.ipynb` or `.platodoom.json`. |

---

## 4. Required Code Edits, Additions & Callers

### A. New Modules & Artifacts Needed
1. **Unified GCS Storage Client** (e.g., `platodoom/gcs_store.py` or inside `platodoom/films.py`/`channels.py`):
   - Lazy-imported GCS operations (`<= 500 ms` server cold boot invariant) for `gs://<bucket>/` hierarchy (`studio_assets/`, `refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/`, `channels/<id>/...`, `feeds/catalog.json`).
   - HTTP `206 Partial Content` byte-range streaming for studio video/audio playback, `0o600` temp-file streaming (`<= 16 MiB` buffer), and conditional generation precondition updates (`<= 5` retries) for `feeds/catalog.json`.
   - Note: `google-cloud-storage` (or pure-stdlib/signed-JWT GCS JSON API) must be accounted for in `requirements.txt` if a third-party SDK is added.
2. **One-Time Idempotent Drive → GCS Migrator** (CLI subcommand `platodoom films migrate-gcs` or module `platodoom/drive_migrate.py`):
   - Reads `PLATODOOM_FILMS_REFS/*`, `PLATODOOM_FILMS/.assets/platodoom_logo.png`, and `PLATODOOM_FILMS/channels/*` from `FilmsDriveClient`/`ChannelDriveStore` read-only.
   - Skips matching size/checksum objects, rewrites `drive_rel_path` / Drive IDs in `channel.json`, `episode.json`, and `swap_job.json` to canonical GCS URIs, backfills `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json`, and emits machine/human receipt.
3. **Web-Delivery Packaging & Auto-Metadata Helper** (shared by Colab notebooks, migration backfill, and on-demand watermark):
   - Generates `web_<id>.mp4` (H.264 YUV420p + 48kHz stereo AAC + `-movflags +faststart`), non-black `poster_<id>.jpg` (`<= 150 KiB`, sampled before `duration - 3.0s`), `video_meta.json`, and atomic `feeds/catalog.json` update.
4. **Missing Spec 001 / Spec 002 Components** (if in scope for end-to-end verification in Section 7):
   - `notebooks/MiniMax_H3_Character_Swap.ipynb` + `swap_job.json` + SAM 3.1 UI/API in `platodoom/films.py`.
   - 3.0-second Animated CRT Glitch `PLATODOOM` Watermark & Shutdown pass + on-demand GCS watermark endpoint in `platodoom/films.py`.

### B. Existing Files Requiring Modification & Their Callers
- **`platodoom/config.py`**:
  - Add `aspect_ratio: "9:16"` default to `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` and channel defaults; ensure `storage.gcs_bucket` / `storage.gcs_project_id` (`"986841091516"`) are wired cleanly.
- **`platodoom/channels.py`**:
  - Change default `CLIP_WIDTH`/`CLIP_HEIGHT` from `1344`/`768` to `768`/`1344` (`9:16` default), add `ASPECT_RATIO_PRESETS` (`9:16` -> `768x1344` / `544x960`; `16:9` -> `1344x768` / `960x544`), validate 32px alignment.
  - Lower `MIN_EPISODE_CLIPS` from `3` to `1` and raise `MAX_EPISODE_CLIPS` from `8` to `24` (or mode-aware bounds) in `validate_episode_manifest`.
  - Add `voices` reference support (`0..3` voice refs, `<= 15.0s` combined duration via `inspect_audio_payload`, `<= 12` combined visual+voice, `1..9` visual refs).
  - Add `custom_clip_builder` to `VALID_EPISODE_MODES` and `aspect_ratio` persistence to `get_channel_preferences` / `save_channel_preferences` / `build_default_channel_manifest`.
  - Replace `ChannelDriveStore` Drive calls with GCS store calls (or compose GCS store) while preserving method contracts used by `platodoom/films.py` and `platodoom/films_colab.py`.
- **`platodoom/episode_compiler.py`**:
  - Remove `craft-lookup` MCP preflight (`check_agy_and_craft_lookup_preflight`), `_query_craft_lookup_for_qwen`, and all `craft-lookup` error gates/labels; run plain headless `agy`.
  - Add single-clip independent compilation function (e.g. `compile_single_custom_clip(...)`) supporting `1..9` visual refs, `0..3` voice refs (`<= 15.0s`), frame count, optional camera style, and Verbatim bypass (`<= 200 ms`), with zero cross-clip continuity injection.
  - Lower `MIN_EPISODE_CLIPS` check in `compile_episode_prompts` / `compile_verbatim_episode` from `3` to `1`.
- **`platodoom/films.py`**:
  - Wire `FilmsLocalServer` API routes (`/api/files*`, `/api/channels*`, new feed curation endpoints `hide`/`show`, `tags`, `delete`, GCS config/init endpoint, byte-range media streaming endpoint, single-clip compile endpoint, and on-demand watermark endpoint) to the GCS store instead of `FilmsDriveClient`.
  - Update `_render_studio_html`:
    - Remove `craft-lookup` UI labels (lines 4486, 4494, 7500–7502).
    - Add `9:16 Vertical` | `16:9 Landscape` aspect ratio toggle.
    - Add `Custom Clip Builder` | `Seed Bank Montage` workspace mode switcher (hiding Seed Bank drawer in Custom Clip Builder mode), live `X / 9` visual & `Y / 3` voice counters, `<Subject 1..K>` / `<Voice 1..M>` slot badges, independent clip authoring loop (`1..N` clips), reorder/delete/edit controls.
    - Add `voices` category tab & upload/preview support.
    - Add feed curation controls (Visible/Hidden toggle, quick tag editor, Delete with confirmation) on rendered Episode & Swap cards.
- **`platodoom/films_colab.py`**:
  - Update `build_configured_episode_notebook_dict` and `stage_episode_colab_notebook` to stamp `GCS_BUCKET` / GCS paths (and `ASPECT_RATIO` / `WIDTH` / `HEIGHT`) instead of `STUDIO_ROOT_NAME`/`REFS_ROOT_NAME` Drive folders, stage notebooks locally/GCS without Drive upload, and remove Drive mount dialog auto-clicking from Selenium worker.
- **`notebooks/MiniMax_H3_Episode_Engine.ipynb` & `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`**:
  - Replace Cell 1 `google.colab.drive.mount` with headless GCS credentialed access (Colab secrets / scoped token, zero hardcoded keys).
  - Read `episode.json` and `refs/` from GCS (`<= 3s` fetch), honor `width`/`height` dynamically from `episode.json` (defaulting `9:16` `768x1344` / `544x960`), relax `clip_count` upper check in `Episode_Engine` Cell 6 from `8` to `24`, and emit `web_<id>.mp4`, `poster_<id>.jpg`, `video_meta.json`, and atomic `feeds/catalog.json` update on completion.
- **`bin/platodoom.mjs`, `platodoom/bundle.py`, `package.json`, `requirements.txt`**:
  - Register any newly created Python modules, notebooks, and Python dependencies (`google-cloud-storage` if used) so CLI packaging/bundling remains intact.

