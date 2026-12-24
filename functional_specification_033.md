# Functional Specification 033: Full Generated Video Wipe & Clean Human Video Metadata (`Creator`, `Title`, `Description`) Across `platodoom films` and Platodoom Social

**Document ID:** `functional_specification_033`  
**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Sandcastle Execution Scope:** Run 1 of 3 (Precedes `functional_specification_034` and `functional_specification_035`)  
**Target Product:** `platodoom-cli` (`{GCS Single Source of Truth}` media & feed catalog, `platodoom films` Local Studio UI & API, `{Web Delivery Packaging}` pipeline, Colab rendering notebooks' catalog publication, and `{Public TikTok-Style Website}` / Platodoom Social scroll feed & channels view)  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Executive Summary, Scope Boundaries & Non-Negotiable Mandates

### 1.1 Business & Operator Objective
The live Platodoom Social feed (`gs://platodoom-films/feeds/catalog.json`) currently contains legacy test episodes and character swap renders whose displayed text consists of internal identifiers, raw AI generation prompts, seed-bank labels, and technical render tags (e.g., `CH: KNIGHTCORE // SCENE // 9:16`, `ep_20261224071934`, `Replace the selected person in <Video 1>...`, `#scene`, `#9:16`, `#true_replace`, `#swap_hero_30step`). Meanwhile, neither `platodoom films` nor Platodoom Social provides first-class human-facing `Creator`, `Title`, or `Description` fields.

This specification establishes two clean, foundational outcomes for **Run 1**:
1. **Complete Live Wipe of All Generated Videos (Clean Slate for Seeding):** Permanently delete every generated episode and character swap job currently stored in the live GCS bucket (`gs://platodoom-films`) and reset `feeds/catalog.json` to an empty feed (`entries: []`), leaving all reference assets (`refs/`), channel definitions (`channel.json`), channel sets (`sets/`), channel music (`music/`), and studio assets (`studio_assets/`) completely intact so the operator can immediately seed Platodoom Social fresh with curated starter clips.
2. **First-Class Human Video Metadata (`Creator`, `Title`, `Description`) & Clean Social Overlay:**
   - Support optional `Creator`, `Title`, and `Description` metadata on every generated episode and character swap clip—captured at creation time, persisted canonically across manifests, `{Web Delivery Packaging}` metadata, and `feeds/catalog.json`, editable retroactively from `platodoom films`, and surfaced cleanly on **both** `platodoom films` and Platodoom Social.
   - Strip all technical jargon, raw prompts, internal IDs, and auto-generated technical hashtags from the Platodoom Social video overlay, replacing them with a clean channel badge, `Creator`, `Title`, and `Description` with deterministic human fallbacks (`Anonymous` when Creator is blank; `No description available` when Description is blank).
   - Resolve the live public bucket mismatch in the static web app metadata (`platodoom-films-media` → `platodoom-films`) so Platodoom Social points consistently to the authoritative GCS bucket out of the box.

### 1.2 Empirical Root Causes Addressed
Live inspection of `gs://platodoom-films` and the integrated publishing/playback call graph verified four root defects:
1. **No `creator` or `description` Schema Fields:** Existing `episode.json`, `swap_job.json`, `video_meta.json`, and `feeds/catalog.json` records carry no `creator` or `description` fields; every live entry in `feeds/catalog.json` currently evaluates `creator: null` and `description: null`.
2. **Raw Prompt / ID Leakage into `title`:** Current packaging defaults fall back to raw internal episode IDs (`ep_20261224071934`), verbatim swap prompts (`Replace the selected person in <Video 1>...`), or raw seed-bank lines (`[1] kc-seed-13-parking-lot-cart-joust: ...`).
3. **Technical Clutter Baked Into Social Feed Overlay & Auto-Tags:** `{Web Delivery Packaging}` injects internal technical tags (`scene`, `swap`, `9:16`, `16:9`, `true_replace`, `swap_hero_30step`, `swap_turbo_8step`), and Platodoom Social's feed HUD hardcodes `CH: <CHANNEL> // <KIND> // <ASPECT>` plus `#<tag>` concatenations directly over the video.
4. **Public Bucket Meta Tag Drift:** `web/index.html` declares `platodoom-films-media` while `web/config.js` and the live operational bucket use `platodoom-films`, risking silent empty-feed reads when deployed without an explicit workflow variable override.

### 1.3 Strict Prohibitions & Scope Boundaries (`DO NOT CODE YET`)
- **Zero Implementation Instructions:** This document defines strictly **what** the system MUST do, the canonical data contracts, operational budgets, edge cases, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal helper designs, DOM/CSS class blueprints, and mechanical edit steps.
- **Strict Run 1 Boundary:**
  - **IN SCOPE (Run 1):** Live wipe capability + actual live wipe execution against `gs://platodoom-films`; canonical `creator`, `title`, and `description` metadata contract across creation, packaging, catalog projection, Colab notebook publication, `platodoom films` create/edit flows, and Platodoom Social display/overlay; removal of technical clutter from Platodoom Social video overlays; default public bucket alignment (`platodoom-films`).
  - **OUT OF SCOPE (Deferred to Run 2 — `functional_specification_034`):** `platodoom films` UI declutter, removal of `Stop Server` / `Batch Queue` / `Colab Render Runner`, collapsible `Recent Swap Jobs` & `Recent GCS Episodes`, thumbnail screenshots, and hover-over video previews.
  - **OUT OF SCOPE (Deferred to Run 3 — `functional_specification_035`):** Full `platodoom films` control parity inside Platodoom Social `+ Create` (stylization, retention dropdown, render profile selector, dialogue toggle), `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` GCS namespace & `metadata.json`, and Server Mac on-demand Colab runner.

---

## 2. Desired Functional Behavior (`{functionality}` & State Transitions)

### 2.1 Full Generated Video Wipe (Command & Live Execution)

#### 2.1.1 Strict Deletion Scope (What MUST Be Deleted)
Executing the full generated-video wipe against `{GCS Single Source of Truth}` (`gs://platodoom-films`) MUST follow reverse-topological safety ordering so live public viewers never hit broken media links during deletion:
1. **Catalog Reset First (Atomic CAS):** Atomically reset `feeds/catalog.json` so `entries` is `[]`, every channel entry in `channels` reflects `video_count: 0` (and clears stale video-specific poster references pointing to deleted episodes/swaps), and `updated_at` reflects the wipe timestamp.
2. **All Generated Episodes Across Every Channel:** Permanently delete all objects under `channels/<channel_id>/episodes/` for **every** channel present in the bucket (including `knightcore`, `ice`, and any custom Ref2VA channel—covering `episode.json`, `video_meta.json`, clip renders, master MP4s, watermarked MP4s, `web_*.mp4`, `poster_*.jpg`, and auxiliary artifacts).
3. **All Generated Character Swap Jobs:** Permanently delete all objects under `channels/character-swap/jobs/` (covering `swap_job.json`, `video_meta.json`, mask previews, full swap renders, watermarked MP4s, `web_*.mp4`, `poster_*.jpg`, and auxiliary artifacts).

#### 2.1.2 Strict Preservation Invariant (What MUST NEVER Be Deleted)
The wipe operation MUST unconditionally preserve 100% of non-generated studio data:
- Everything under `refs/` (`people/`, `scenes/`, `assets/{props,weapons,vehicles}/`, `styles/`, `videos/`, `voices/`)
- Every channel manifest `channels/<channel_id>/channel.json`
- Every channel's curated set images `channels/<channel_id>/sets/`
- Every channel's curated music beds `channels/<channel_id>/music/`
- Everything under `studio_assets/` (including `platodoom_logo.png`)
- Any staged notebook templates residing directly under `channels/<channel_id>/*.ipynb` (unless explicitly outside `episodes/` and `jobs/`)

#### 2.1.3 Operator-Safe Wipe Interface & Live Execution Requirement
- Expose an explicit, idempotent wipe operation (accessible via CLI with a dry-run preview option and an explicit confirmation flag so automated unit/integration tests NEVER accidentally target or erase live production objects).
- **Mandatory Live Wipe Execution for Run 1:** Once the wipe tool and metadata contracts are verified, execute the live wipe against `gs://platodoom-films` as part of Run 1 completion so the existing legacy videos are removed and Platodoom Social renders its clean empty-feed state, ready to accept the operator's starter clips.
- Running the wipe a second time when `0` generated videos remain MUST succeed cleanly as a deterministic no-op (`deleted_count: 0`, `feeds/catalog.json` remains valid with `entries: []`).

---

### 2.2 Canonical Human Video Metadata Contract (`Creator`, `Title`, `Description`)

#### 2.2.1 Canonical Fields & Validation Rules
Every generated episode (Ref2VA scene) and character swap clip MUST support three optional human-authored metadata fields across its full lifecycle:

| Field | Required? | Constraints & Normalization | Display Fallback When Blank / Absent |
| :--- | :--- | :--- | :--- |
| `creator` | Optional | UTF-8 plain text; leading/trailing whitespace trimmed; control characters stripped; maximum `80` characters. Stored as `""` (empty string) when omitted so absence is distinguishable from a literal name. | **`Anonymous`** |
| `title` | Optional | UTF-8 plain text; leading/trailing whitespace trimmed; control characters stripped; maximum `140` characters. NEVER auto-populated with raw MiniMax-H3 prompts, `<Video 1>` / `<Picture 1>` template strings, or `[1] kc-seed-...` seed headers. | Clean, non-technical display fallback (e.g., `Untitled` or clean user-entered name; never a raw `ep_...` / `swap_...` technical ID or prompt dump on the public social HUD). |
| `description` | Optional | UTF-8 plain text (multi-line permitted); leading/trailing whitespace trimmed; control characters (other than newline) stripped; maximum `1000` characters. Stored as `""` when omitted. | **`No description available`** |

#### 2.2.2 Single Source of Truth Propagation Across All Persistence Layers
The `creator`, `title`, and `description` fields MUST flow losslessly and deterministically across every layer of the pipeline without silent truncation, overwrite, or fallback to raw prompts:
1. **Creation Manifests:** Persisted on `episode.json` (Ref2VA episodes) and `swap_job.json` (Character Swap jobs) when drafted, compiled, published, or queued.
2. **Web Delivery Packaging (`video_meta.json`):** Persisted canonically in `video_meta.json` alongside `video_id`, `channel_id`, `channel_title`, `video_kind`, `web_video_path`, `poster_path`, `aspect_ratio`, `hidden`, `created_at`, and `updated_at`.
   - Re-packaging or watermarking an existing video MUST preserve existing operator-edited `creator`, `title`, and `description` values unless explicitly updated.
3. **Colab Rendering Notebooks:** All rendering notebooks that publish `{Web Delivery Packaging}` artifacts (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`) MUST read `creator`, `title`, and `description` from the input `episode.json` / `swap_job.json` manifest and propagate them verbatim into `video_meta.json` and `feeds/catalog.json`—never substituting the raw compiled video prompt or raw seed text into `title` or `description`.
4. **Public Feed Index (`feeds/catalog.json`):** Every projected entry in `feeds/catalog.json` MUST include `creator`, `title`, and `description` alongside existing playback fields (`video_id`, `channel_id`, `channel_title`, `video_kind`, `aspect_ratio`, `width`, `height`, `duration_sec`, `fps`, `hidden`, `created_at`, `updated_at`, `web_video_path`, `poster_path`, public URLs).
5. **Elimination of Auto-Generated Technical Tags:** `{Web Delivery Packaging}` and notebook publishers MUST stop auto-injecting technical system tags (`scene`, `swap`, `9:16`, `16:9`, `1.83:1`, `true_replace`, `meld`, `swap_hero_30step`, `swap_turbo_8step`, channel slug duplicates) into public feed entries.

---

### 2.3 `platodoom films` UI & API Behavior for `Creator`, `Title`, and `Description`

#### 2.3.1 Entry at Creation Time
- **Ref2VA Episode Studio (both `{Custom Clip Builder}` and Seed Bank Montage):** Provide clean, optional input fields for **`Title`**, **`Creator`**, and **`Description`** before publishing/launching an episode. Values persist in the draft state, are written into `episode.json` on publish/open/auto-run/batch-queue, and reset cleanly when resetting a draft.
- **Character Swap Studio:** Provide the same clean, optional input fields for **`Title`**, **`Creator`**, and **`Description`** before publishing/launching a swap job. Values are written into `swap_job.json` and propagated through packaging into the public catalog.

#### 2.3.2 Retroactive Viewing & Editing of Existing Rendered Videos
- In `platodoom films` (on both published episode curation cards and published swap job curation cards), display the clip's current `Creator`, `Title`, and `Description` (showing `Anonymous` / `No description available` visually as placeholder/fallback when blank, without corrupting empty stored fields into literal strings unless edited).
- Provide an inline **Edit Metadata** / save flow on each published video that allows the operator to update `creator`, `title`, and `description` on any already-rendered video at any time.
- **Atomic Persistence Guarantee:** Saving metadata edits MUST execute an optimistic concurrency (CAS) update on `video_meta.json` (and update `episode.json` / `swap_job.json` if present) followed immediately by atomic CAS projection into `feeds/catalog.json`, so changes appear immediately on Platodoom Social on the next catalog refresh without re-rendering or re-uploading media.
- Preserve existing `Visible / Hidden` and `Delete Video` curation actions cleanly alongside metadata editing.

---

### 2.4 Platodoom Social (`{Public TikTok-Style Website}`) Display & Submission Behavior

#### 2.4.1 Clean Video Feed Overlay (Random Feed & Channel Feed)
Every slide in both the Random Feed and dedicated Channel Feeds MUST eliminate all technical clutter and display strictly clean, human-readable social metadata:
- **Removed Completely from Overlay:**
  - `CH: <CHANNEL> // SCENE // 9:16` / `// SWAP // 16:9` technical header strings
  - Auto-generated technical hashtags (`#knightcore`, `#scene`, `#swap`, `#9:16`, `#16:9`, `#true_replace`, `#swap_hero_30step`, `#swap_turbo_8step`)
  - Raw internal IDs (`ep_20261224...`, `swap_20261223...`) and raw MiniMax-H3 prompt dumps
- **Displayed Cleanly on Overlay:**
  - **Clickable Channel Pill:** Clean channel display name only (e.g., `KNIGHTCORE`) — clicking it in Random Feed still jumps to that channel's dedicated feed.
  - **Creator Line:** Displays the clip's `creator` (formatted cleanly, e.g., `@<creator>` or creator name), falling back strictly to **`Anonymous`** whenever `creator` is absent or whitespace-only.
  - **Title Line (when present):** Displays the clip's human `title` cleanly (omitted cleanly rather than showing a raw `ep_...` / `swap_...` ID if blank).
  - **Description Line:** Displays the clip's `description` cleanly (with graceful overflow handling / readable contrast over video), falling back strictly to **`No description available`** whenever `description` is absent or whitespace-only.
- **Preserved Controls:** Mute/Unmute, Share link copy, tap-to-pause/resume, vertical snap-scroll, `<= 3` mounted video decoder budget, and blurred-background uncropped `16:9` playback remain 100% intact.

#### 2.4.2 Platodoom Social `+ Create` Metadata Inputs (Baseline for Run 1)
- Both existing creation modes on Platodoom Social (`Custom Scene` and `Character Swap`) MUST expose optional **`Creator`**, **`Title`**, and **`Description`** inputs and transmit them in the submission payload to the Server Mac Web API (`/api/web/submit/scene` and `/api/web/submit/swap`), which MUST persist them cleanly into the compiled episode/swap manifest so rendered clips carry them into the live feed.
- (Full `platodoom films` control parity, `platodoomsocial/<date>/<episode>/` folder routing, and on-demand Server Mac rendering build directly on this metadata contract in `functional_specification_035`.)

#### 2.4.3 Public Bucket Alignment
- The static frontend default bucket configuration MUST align consistently on `platodoom-films` (fixing the stale `platodoom-films-media` default meta tag in `web/index.html`) while continuing to honor explicit query-parameter (`?bucket=...`) and deployment workflow variable overrides.

---

## 3. Operational & Performance Budgets

1. **Wipe Safety & Speed:**
   - Reverse-topological ordering (`feeds/catalog.json` atomic reset FIRST, followed by `episodes/` and `jobs/` deletion) guarantees **0 ms** window where public viewers can observe a catalog entry pointing to a deleted object.
   - Live wipe across all current generated objects (`<= 500` objects) MUST complete in **`<= 30 seconds`** wall-clock time with deterministic per-object deletion count reporting.
2. **Metadata Edit Latency (`platodoom films`):**
   - Updating `creator`, `title`, and `description` on an existing published video MUST require **0 media downloads, 0 transcoding, and `<= 3` GCS JSON roundtrips** (target p95 **`<= 1.5 seconds`**).
3. **Public Feed Boot & Playback:**
   - Platodoom Social catalog fetch & first-frame boot remains **100% direct from public GCS** with zero dependency on the SSH Server Mac (`<= 500 ms` catalog load on warm connection) and strictly **`<= 3` mounted `<video>` decoders** at all times.
4. **Payload & Input Bounds:**
   - `creator`: `<= 80` chars; `title`: `<= 140` chars; `description`: `<= 1000` chars. Inputs exceeding hard length limits MUST fail fast with HTTP `400` and a clear field-specific validation message (never silently mangled or crashed).
5. **Security & Rendering Safety:**
   - All user-supplied `creator`, `title`, and `description` strings MUST be strictly HTML-escaped before rendering in both `platodoom films` and Platodoom Social (zero XSS execution from `<script>`, quotes, or HTML tags in metadata).

---

## 4. Edge Cases, Failure Modes & Deterministic Recovery

1. **Legacy / Partial Catalog Entries Missing `creator` or `description`:**
   - If a catalog entry has `creator: null`, `""`, or whitespace-only, the UI MUST render **`Anonymous`**.
   - If a catalog entry has `description: null`, `""`, or whitespace-only, the UI MUST render **`No description available`**.
   - If a legacy entry's `title` equals its raw `video_id` (`ep_...` / `swap_...`) or contains raw prompt markers (`<Video 1>`, `<Picture 1>`, `[1] kc-seed-`), the Social overlay MUST NOT display that technical string.
2. **Concurrent Metadata Edits (GCS CAS Contention):**
   - Concurrent metadata updates to the same `video_meta.json` or `feeds/catalog.json` MUST use GCS optimistic concurrency (`if_generation_match`) with bounded retry (`<= 5` attempts) so neither edit is silently lost.
3. **Partial Wipe Interruption:**
   - Because `feeds/catalog.json` is atomically cleared first and object deletion is idempotent, re-running the wipe after a transient network interruption MUST finish removing any remaining objects under `channels/*/episodes/` and `channels/character-swap/jobs/` without error.
4. **Refusing Accidental Live Wipe in Automated Tests:**
   - The wipe operation MUST require an explicit non-default confirmation flag (e.g., `--confirm-wipe`) to mutate GCS; invoking it without confirmation MUST default to dry-run inspection only and modify `0` GCS objects.
5. **Empty Feed State After Wipe:**
   - With `feeds/catalog.json` containing `entries: []`, Platodoom Social MUST cleanly display its empty-feed state (`+ CREATE FIRST CLIP` / zero console errors / zero infinite loading spinner) and Channels view MUST show active channels cleanly with `0` videos rather than crashing.
6. **Non-Existent Video on Metadata Edit:**
   - Attempting to edit metadata for a deleted or missing `video_id` MUST fail fast with HTTP `404` and a clear diagnostic error rather than creating an orphan `video_meta.json`.
7. **Watermark Re-Run Preservation:**
   - Running On-Demand Watermark on an existing video MUST preserve its `creator`, `title`, and `description` verbatim in both `video_meta.json` and `feeds/catalog.json`.

---

## 5. Objectively Measurable `{correct required outputs}` & Verification Gate

Run 1 is `{sufficient}` and complete ONLY when all of the following are verified against live runtime reality (in addition to passing automated unit/API/frontend tests):

1. **Live GCS Wipe Verified on `gs://platodoom-films`:**
   - Listing `channels/*/episodes/` across all channels returns **`0` objects**.
   - Listing `channels/character-swap/jobs/` returns **`0` objects**.
   - `gs://platodoom-films/feeds/catalog.json` exists, is valid JSON, and contains `"entries": []`.
   - `refs/`, `channels/*/channel.json`, `channels/*/sets/`, `channels/*/music/`, and `studio_assets/` remain **100% intact** (verified by pre-wipe vs post-wipe object counts).
2. **End-to-End Metadata Flow Verified Across Both UIs & Packaging:**
   - Creating/packaging a clip with `creator: "Diesel"`, `title: "Night Patrol"`, `description: "Armor test in the rain"` persists all three fields verbatim into `episode.json`/`swap_job.json`, `video_meta.json`, and `feeds/catalog.json`, with **zero** auto-generated technical tags (`9:16`, `scene`, `swap_hero_30step`, etc.) injected.
   - Creating/packaging a clip with blank `creator` and blank `description` stores `""` canonically and renders **`Anonymous`** and **`No description available`** in both `platodoom films` and Platodoom Social.
   - Editing `creator`, `title`, and `description` inline via `platodoom films` updates `video_meta.json` and `feeds/catalog.json` atomically (`HTTP 200`) and reflects immediately in Platodoom Social upon reload.
3. **Platodoom Social Clean Overlay Verified in Live Browser:**
   - Rendered video slides contain **zero** occurrences of `CH: `, `// SCENE //`, `// SWAP //`, `#9:16`, `#16:9`, `#scene`, `#swap_hero_30step`, or raw `<Video 1>` / `ep_...` IDs.
   - Clicking the channel pill still navigates cleanly to the channel feed; Mute/Unmute, Share, and `16:9` blurred playback continue working with zero console `{errors}`.
   - HTML special characters (`<script>alert(1)</script>`) supplied in `creator`, `title`, or `description` render strictly as inert escaped text.
4. **Public Bucket Alignment Verified:**
   - Opening Platodoom Social without query overrides fetches `https://storage.googleapis.com/platodoom-films/feeds/catalog.json` cleanly (`HTTP 200`).
