# Refined Specification (Auto-Bridged Stage 1 for Run `20261224T232554-036-28fu`)

## Active FS-033 (Run 1 of 3) Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261224T232554-036-28fu/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261224T232554-036-28fu/architecture-and-dag.md`) across all sections of `functional_specification_033.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-033 GCS wipe/packaging/metadata/films/notebook/web edits, live wipe execution, live browser verification, and isolated unit/integration tests).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261224T232554-036-28fu` for human review before merging.

## FS-033 (Run 1 of 3) Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-033 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (GCS storage/packaging/wipe, `platodoom films` creation & inline metadata editing, all 5 `MiniMax_H3_*.ipynb` catalog/meta writers, Platodoom Social `web/` overlay & baseline `+ Create` metadata inputs, `web_api.py`/`gemini_compiler.py` metadata passthrough, bundle manifest sync if any new module is added, and comprehensive tests).
- **Mandatory FS-033 Functional & Operational Contracts (§2–§5):**
  1. **Safe Wipe Tool + Live GCS Wipe Execution (§2.1):** Implement a deterministic, idempotent reverse-topological wipe command (dry-run by default; requires explicit confirmation flag such as `--confirm-wipe` so automated tests NEVER touch live GCS). It resets `feeds/catalog.json` to `entries: []` FIRST (clearing stale video poster refs and setting channel `video_count: 0`), then deletes all objects under `channels/*/episodes/` and `channels/character-swap/jobs/`, strictly preserving `refs/`, `channels/*/channel.json`, `channels/*/sets/`, `channels/*/music/`, `studio_assets/`, and channel-root `.ipynb` templates. After all tests pass, execute the live wipe against `gs://platodoom-films` as part of Run 1 completion and verify `0` objects remain in `episodes/`/`jobs/`, `feeds/catalog.json` has `entries: []`, and all preserved prefixes have identical pre/post object counts.
  2. **Canonical Optional `creator`, `title`, `description` Metadata (§2.2):** Support optional UTF-8 `creator` (`<= 80` chars), `title` (`<= 140` chars), and `description` (`<= 1000` chars) across `episode.json`, `swap_job.json`, `video_meta.json`, all 5 `MiniMax_H3_*.ipynb` notebooks, `feeds/catalog.json`, watermark re-runs, and fail-fast HTTP 400 validation on length violations. Store empty string `""` when omitted; NEVER auto-populate `title` or `description` with raw prompts, `<Video 1>`/`<Picture 1>`, or `[1] kc-seed-...` lines; stop auto-injecting technical system tags (`scene`, `swap`, `9:16`, `16:9`, `true_replace`, `swap_hero_30step`, `swap_turbo_8step`, etc.).
  3. **`platodoom films` Entry & Retroactive Inline Editing (§2.3):** Expose optional `Title`, `Creator`, and `Description` inputs in Ref2VA Episode Studio (Custom Clip Builder & Montage) and Character Swap Studio, plus inline viewing/editing on published episode and swap curation cards using atomic GCS CAS (`video_meta.json` -> `feeds/catalog.json`, `0` media downloads/re-encodes, HTTP `404` on missing video).
  4. **Clean Platodoom Social Overlay & Bucket Alignment (§2.4):** Remove all technical clutter (`CH: ... // SCENE // 9:16`, `#9:16`/`#scene`/`#swap_hero_30step`, raw prompts/IDs) from both Random Feed and Channel Feed overlays; display strictly clickable channel badge, `Creator` (fallback: `Anonymous`), `Title` (omitted if blank/technical ID), and `Description` (fallback: `No description available`) with strict HTML escaping (zero XSS). Add optional `Creator`, `Title`, and `Description` fields to Platodoom Social `+ Create` (Custom Scene & Character Swap) wired into `/api/web/submit/scene` and `/api/web/submit/swap`. Align `web/index.html`'s default `platodoom-gcs-bucket` meta tag to `platodoom-films`.
- **Runtime Verification Hygiene:** Run unit/API/packaging/CAS/XSS/notebook-metadata tests (`pytest`), `node --check` on all edited `web/` JS modules, AND boot real isolated local `platodoom films` and static `web/` servers to verify clean Social overlay, empty-feed post-wipe state, XSS escaping, and `platodoom films` metadata create/edit flows via scoped `playwright` MCP (`0` console errors). Close the browser and stop any temp servers cleanly before exiting, and NEVER leave `.playwright-mcp/` artifacts committed.
- **Strict Out-of-Scope Protection (Do NOT Leak Into Run 2 or Run 3):** Do NOT perform the FS-034 `platodoom films` UI declutter/collapsible-list work or the FS-035 `platodoomsocial/<date>/<episode>/` / on-demand Colab / full Social `+ Create` parity work in this run. Zero edits to `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..032*.mts`, or stock `.sandcastle/*.md` files.

## Seed Specification (`functional_specification_033.md`)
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


## Discovery Artifact: `codebase-map.md`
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

