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

