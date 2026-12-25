# Refined Specification (Auto-Bridged Stage 1 for Run `20261225T000849-652-vd54`)

## Active FS-034 (Run 2 of 3) Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261225T000849-652-vd54/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261225T000849-652-vd54/architecture-and-dag.md`) across all sections of `functional_specification_034.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x6):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-034 `platodoom films` UI declutter, collapsible accordions, episode naming/thumbnail/hover previews, live Playwright browser + hover verification, and isolated tests).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261225T000849-652-vd54` for human review before merging.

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

## Seed Specification (`functional_specification_034.md`)
# Functional Specification 034: `platodoom films` Studio UI Utility-Only Declutter, Collapsible History Panels, Human Episode Naming & Hover Video Previews

**Document ID:** `functional_specification_034`  
**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Sandcastle Execution Scope:** Run 2 of 3 (Follows `functional_specification_033`; precedes `functional_specification_035`)  
**Target Product:** `platodoom-cli` (`platodoom films` Local Studio Web UI, Studio Backend Episode/Swap Listing APIs, and Local Media Preview Endpoints)  
**Builds On:** [functional_specification_033.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_033.md) (Canonical `Creator`, `Title`, `Description` Metadata)  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Executive Summary, Scope Boundaries & Non-Negotiable Mandates

### 1.1 Business & Operator Objective
The `platodoom films` local studio UI has accumulated substantial display-only diagnostic chrome, raw GCS path strings, version pills, token/latency counters, verbose instructional paragraphs, redundant status cards, and static panels that crowd out the working creative controls. Additionally, the two bottom history lists (`Recent GCS Episodes & Feed Curation` and `Recent Swap Jobs & In-App Review`) permanently occupy vertical screen real estate, and episode entries display incomprehensible technical slugs (`ep_20261201_223246_9e79 · clips: 3 · master: READY · 16:9 · Web MP4 OK`) with no visual preview.

This specification defines the complete **Run 2** `platodoom films` UI transformation under one guiding rule:
> **Keep every working toggle, selector, input, and action intact (except the three explicitly retired controls below); remove every display-only, "just for show" text block, badge, path string, and static panel.**

Specifically, Run 2 delivers four outcomes:
1. **Comprehensive Utility-Only Declutter** across Reference Library, Channels/Ref2VA Studio, and Character Swap Studio—removing every display-only item cataloged in §2.1 without breaking any underlying interactive control or JavaScript state update.
2. **Explicit Retirement of Three Controls:** Completely remove the **`Stop Server`** button (and entire footer text bar), both **`Batch Queue (E: 0 | S: 0)`** buttons (top navigation and channel bar), and both static **`Google Colab Render Runner`** panels (Ref2VA and Character Swap), while preserving **100%** of primary Colab launch actions (`Publish & Open in Colab ↗`, `Publish & Auto-Run ▶`, and per-row `Open in Colab ↗` / `Auto-Run ▶`) and surfacing only a concise toast (with a clickable Colab link if the browser blocks the popup).
3. **Collapsible History Sections (Closed by Default):** Make both **`Recent GCS Episodes & Feed Curation`** and **`Recent Swap Jobs & In-App Review`** collapsible accordions that start **closed (collapsed)** on page load.
4. **Visual Episode List Upgrade (`Recent GCS Episodes & Feed Curation`):** Replace unreadable `ep_... · clips: ... · master: READY · 16:9 · Web MP4 OK` strings with each episode's **human display name** (`Title` from FS-033, with clean non-ID fallback), and display a **small thumbnail screenshot** with an inline **hover-over muted video preview** for every rendered episode.

### 1.2 Strict Prohibitions & Scope Boundaries (`DO NOT CODE YET`)
- **Zero Implementation Instructions:** This specification strictly describes desired visible UI states, element removal/retention boundaries, interaction flows, operational budgets, edge cases, and measurable `{correct required outputs}`. It intentionally omits HTML/CSS/JS syntax, helper method architecture, and mechanical code diffs.
- **Zero Regression to Working Creative Controls:** All creative controls—upload dropzones, category tabs, `Just upload this reference as-is` toggle, ortho pose selector, optional face photo input, asset subfolder selector, `Already stylized` provenance toggle, channel switcher, `+ New Channel`, `Edit Aesthetic & Vibe`, `On-Demand Watermark`, `Sync GCS Pack`, Visual Style preset/custom input, Base Steps selector, clickable Render Profile cards (`30-Step Realism`, `30-Step Base / Non-Realism`, `8-Step Turbo`), Aspect Ratio selector, Cast/Assets/Sets/Styles/Voices/Music pickers, `{Custom Clip Builder}`, per-image Retention dropdown (FS-030), per-clip Dialogue toggle (FS-031), Seed Bank Montage, Clip-List Review, Character Swap inputs/SAM settings/slice/resolution/seed/`Mask Preview Only`/`PLATODOOM Watermark`, Metadata (`Creator`/`Title`/`Description`) inputs & inline editors (FS-033), and all primary Colab launch buttons—MUST remain 100% functional.
- **Zero Broken JS Null-Dereferences:** Removing display-only DOM elements or retired panels MUST NOT cause runtime `TypeError` / null-reference exceptions anywhere in the client UI lifecycle (on load, channel switch, draft compile, publish, Colab launch, swap compile, or refresh).

---

## 2. Desired Functional Behavior (`{functionality}` & Exact UI Contracts)

### 2.1 Complete Declutter Inventory (Display-Only Elements Removed)

Every item below MUST be removed from the rendered `platodoom films` UI across Reference Library, Channels/Ref2VA Studio, and Character Swap Studio:

#### A. Header, Navigation & Footer
1. Header brand badge: **`MULTI-CHANNEL REF2VA STUDIO`**
2. Header subtitle: **`Reference Library (people ortho, scenes, assets/{props,weapons,vehicles}, voices) & Multi-Channel Episode Engine`**
3. Version pills anywhere in nav tabs or channel headers (e.g., **`6.1.0-ref2va-style-coherence`**, **`5.0.0-aesthetic-profile`**)
4. **`STICKY RENDER PROFILE`** top-right display readout badge (e.g., `30-Step Base Model (Zero LoRA)` / `Realism OFF (Base Zero-LoRA)` / `Realism LoRA @ 0.75`) — this is display-only; the clickable render profile cards remain the active selector
5. Both **`Batch Queue (E: 0 | S: 0)`** buttons (top workspace bar and channel hero bar) and the associated slide-out Batch Queue panel trigger chrome
6. Entire bottom footer bar, including:
   - **`127.0.0.1:<port> · Loopback Isolated · Storage: Google Cloud Storage (GCS) · PLATODOOM // FILMS Studio`**
   - **`GCS Bucket: gs://platodoom-films/refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}`**
   - **`Stop Server`** button (retired completely; operators stop the local process via `Ctrl+C` in the terminal)
7. Read-only `Studio Modes` strip at the bottom of the Reference Library view (if display-only with zero interactive action)

#### B. Reference Library View
8. Upload panel format hint: **`PNG · JPEG · WebP ≤ 25 MiB`**
9. Verbose ortho helper paragraph: **`Orthographic pass active: synthesizes 1 full-color 1024×1024 #FFFFFF RGB frontal portrait locally for inline approval before uploading to GCS refs/people/. Raw photo is never uploaded.`** (keep the working `Just upload this reference as-is` checkbox, pose dropdown, and optional close-up face photo file input!)
10. Verbose asset subfolder path line (`Target GCS Path: refs/assets/props/`) and verbose ortho-bypass legalistic paragraph (`Direct Object Upload (Ortho Bypass): Human orthographic portrait synthesis is restricted strictly to people/...`) (keep the working `props/ / weapons/ / vehicles/` subfolder selector!)

#### C. Channels / Ref2VA Studio View
11. Channel hero kicker line: **`CHANNEL PACK · CHANNELS/<SLUG>/CHANNEL.JSON (GCS)`** (e.g., `CHANNELS/KNIGHTCORE/CHANNEL.JSON (GCS)`)
12. Channel hero read-only metadata summary chip strip:
    - **`Dialogue: OFF (Pure Foley)`**
    - **`Music: External Bed (-13 dB · non_diegetic_music: N/A)`**
    - **`Episode: Multi-Scenario Montage`**
    - **`Format: 768×1344 (9:16) · 56/73/90/107/124f @ 24fps · 6-Section Ref2VA`**
    - **`Visual Style: Claymation Stop-Motion (Base Zero-LoRA)`**
    *(All actual settings remain editable inside the `Edit Aesthetic & Vibe` drawer and the Visual Style / Aspect Ratio controls.)*
13. Verbose technical paragraphs inside the clickable Render Profile selector cards:
    - **`Runs MiniMax_H3_Prompt_Lab_Turbo8.ipynb · Turbo v1.1 LoRA (euler/simple, shift 6.0/3.0). Locks Realism LoRA OFF and strips r34l1sm.`**
    - **`Runs MiniMax_H3_Episode_Engine.ipynb · Pure Base Model (res_multistep/beta, shift 12.0/3.0, 0 Realism LoRA, r34l1sm OFF).`**
    - Equivalent verbose notebook/sampler subtext on the `30-Step Realism LoRA` card (and on Character Swap's `8-Step FL2V Turbo` and `30-Step Un-Distilled Hero` cards).
    *(Keep the clickable cards themselves clean, displaying strictly their concise human profile name and short ETA/speed label.)*
14. Left-rail technical path/tag subtitles under section titles:
    - **`<Picture 1..K> · people/`**
    - **`assets/{props,weapons,vehicles}`**
    - **`0..M · channels/<slug>/sets/ + refs/scenes/`**
    - **`refs/styles/ · attribute_transfer`**
    - **`<Audio 1..3> · voices/`**
    - **`channels/<slug>/music/`**
15. All **`< 10 ms · 0 tok`** randomization latency/token chips (Cast, Sets, and Seed Bank)
16. Idle compiler telemetry strip: **`Ready · Local Headless agy (Plain Ref2VA Prompt Compiler · 0 word/shot caps)`** (and equivalent idle telemetry line in `{Custom Clip Builder}` — surface compiler errors ONLY when a compile actually fails, never persistent idle boilerplate!)
17. Clip-List Review health badge: **`6-Section Ref2VA · 100% Bijection · 0 Ghost Refs`**
18. Approve-bar raw GCS path and technical summary text:
    - **`gs://platodoom-films/channels/<slug>/episodes/<episode_id>/episode.json`**
    - **`Profile: realism_30step (Realism LoRA @ 0.75 · MiniMax_H3_Episode_Engine.ipynb) · 9:16 · Refs: 1/9 img · 3 clip(s) (~10.5s est.) · Dialogue OFF · External Bed (No External Bed) · Watermark: ON (3s CRT)`**
19. Entire static **`GOOGLE COLAB RENDER RUNNER`** panel (`MiniMax_H3_Episode_Engine.ipynb`, `OPENED` / `IDLE` pill, `Synced MiniMax_H3_Episode_Engine.ipynb ... Opened in Colab — click Runtime -> Run all.`)
20. Subtitle under `Recent GCS Episodes & Feed Curation`: **`Open Colab, Auto-Run, Watermark, Toggle Visibility, Edit Tags, or Delete`**

#### D. Character Swap Studio View
21. Panel subtitles displaying raw template/path syntax (`<Video 1> · shared videos/ · strictly 1 clip`, `<Picture 1> · shared people/ · strictly 1 character`, `True Replace (Direct 1–2 Sentences · ref_image_size=max) · Zero r34l1sm`, `Native SAM 3.1 + H3 Relay 2.0 (Strict Upstream As-Is · Source Audio Preserved)`)
22. Mask toggle helper text: **`Unchecked = Full Character Swap + SAM Preview straight through`** (keep the working `Mask Preview Only` checkbox!)
23. Watermark verbose label & hint: strip **`(Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown)`** and **`ON · Applied automatically on Full Swap export`** — keep the working checkbox with a clean concise label (`PLATODOOM Watermark`)
24. Swap approve-bar raw path and verbose binding summary:
    - **`gs://platodoom-films/channels/character-swap/jobs/<new_job_id>/swap_job.json`**
    - **`Missing required input: <Video 1> and <Picture 1>. Bind 1 video + 1 character above.`**
    - **`<Video 1>: <file>.mp4 · <Picture 1>: <file>.png · SAM: "person" (largest, +64px) · 768p · Seed 42`**
    *(Primary launch buttons remain cleanly disabled until both a video and character are selected, with a concise tooltip/message only if needed.)*
25. Entire static **`GOOGLE COLAB CHARACTER SWAP RUNNER`** panel
26. Subtitle under `Recent Swap Jobs & In-App Review`: **`Built-in Video Player (HTTP 206) · SAM Mask Preview · Re-Run SAM · Reload & Tweak`**

---

### 2.2 Streamlined Colab Launch Feedback (Replacing Static Runner Panels)
- **Primary Launch Buttons Preserved:** `Publish & Open in Colab ↗`, `Publish & Auto-Run ▶`, and per-row `Open in Colab ↗` / `Auto-Run ▶` buttons remain prominent and work identically to before.
- **Concise Launch Toast Only:**
  - Replace verbose alert banners like `Synced MiniMax_H3_Episode_Engine.ipynb (30-Step Realism LoRA) for ep_20261224002847 to Google Drive and opened in Colab!` with a brief, non-intrusive toast (e.g., `Opened in Colab` or `Auto-Run started`).
  - If the browser's popup blocker prevents automatically opening the new Colab tab, the toast MUST include a direct clickable **`Open Colab ↗`** link (and if one-time Google Drive connection is required for Colab sync, surface a direct **`Connect Google Drive`** prompt action right in the toast/banner so the operator is never dead-ended).
  - During an active `Auto-Run ▶`, the launch button itself (or an adjacent inline `Stop Auto-Run` toggle) reflects active status and allows cancelling the run without reviving the retired static runner panel.

---

### 2.3 Collapsible History Sections (Closed by Default)

#### 2.3.1 `Recent GCS Episodes & Feed Curation`
- Rendered as a clean collapsible accordion panel with a clickable header bar showing:
  - Section title (`Recent GCS Episodes & Feed Curation`)
  - Compact episode count badge (e.g., `(4)` or `(0)`)
  - Clear expand/collapse chevron indicator (`▸` / `▾`)
- **Initial State:** Starts **closed (collapsed)** when `platodoom films` loads and when switching channels. Clicking the header expands or collapses the body smoothly; keyboard accessible (`Enter` / `Space` / proper `aria-expanded` state).

#### 2.3.2 `Recent Swap Jobs & In-App Review`
- Rendered with the exact same collapsible accordion pattern:
  - Header shows section title (`Recent Swap Jobs & In-App Review`), job count badge, expand/collapse chevron, and the `Refresh Jobs` action (clicking `Refresh Jobs` MUST NOT inadvertently toggle collapse state).
- **Initial State:** Starts **closed (collapsed)** when switching to Character Swap Studio. Expanding reveals the full existing review controls (built-in video player, SAM mask preview, Re-Run SAM, Reload & Tweak, visibility/metadata curation, and Delete).

---

### 2.4 `Recent GCS Episodes & Feed Curation` — Human Naming, Thumbnail Screenshot & Hover Video Preview

#### 2.4.1 Human Episode Names (Zero Raw Technical Slugs)
- Replace the current incomprehensible row label (`ep_20261201_223246_9e79 · clips: 3 · master: READY · 16:9 · Web MP4 OK`) with clean human information:
  - **Primary Display Name:** The episode's `title` (from `video_meta.json` / `episode.json`, per FS-033).
  - **Deterministic Fallback When `title` Is Blank:** Display a clean, human-readable fallback (e.g., `Untitled — Dec 24, 1:30 PM` derived from `created_at`, or the first clean phrase of `description` if non-empty)—**NEVER** display a raw `ep_YYYYMMDD_HHMMSS_xxxx` slug or technical status dump (`clips: 3 · master: READY · 16:9 · Web MP4 OK`) as the episode's visible name.
  - **Secondary Human Line:** Clean creator credit (falling back to `Anonymous` per FS-033) and a single compact status pill only when the episode is **unrendered / pending** (e.g., `Pending Render`) so rendered episodes stay visually crisp.

#### 2.4.2 Small Thumbnail Screenshot & Hover-Over Video Preview (Rendered Episodes)
For every episode in `Recent GCS Episodes & Feed Curation` that has rendered video media (`poster_*.jpg` and/or `web_*.mp4` / master MP4 in GCS):
1. **Small Static Thumbnail Screenshot:**
   - Display a compact fixed-size preview thumbnail box (e.g., `~56–72 px` wide in aspect-respecting framing, `9:16` or `16:9` with clean letterbox/cover framing so list rows stay compact and aligned) showing the episode's `poster_<id>.jpg` screenshot immediately upon expanding the accordion (`loading="lazy"`).
   - If an episode is rendered (`has_web_video` or `has_master`) and lacks a stored `poster_*.jpg`, show a clean neutral video placeholder icon rather than a broken-image box.
   - If an episode is **unrendered / pending** (`!has_web_video && !has_master`), display a clean muted placeholder frame (`Pending`) with no video preview trigger.
2. **Hover-Over Video Preview:**
   - Hovering the pointer over a rendered episode's thumbnail (or preview trigger) plays a smooth, **muted, looping** video preview using the episode's compact `web_<id>.mp4` (falling back to the streamed master MP4 via existing HTTP 206 range proxy only if `web_<id>.mp4` is unavailable).
   - **Resource & Playback Discipline:**
     - **Zero Eager Video Downloads on Expand:** Simply expanding the `Recent GCS Episodes` section MUST fetch ONLY lightweight poster thumbnails (`<= 150 KiB` each)—NEVER preload `<video>` streams for every row in the list.
     - **Single Active Preview Decoder:** At most **`1`** hover-preview `<video>` stream may be active at any instant across the entire episode list. Moving the pointer off the thumbnail (or onto another episode, or collapsing the accordion) MUST immediately pause, detach, and release the preview `<video>` element (`src` cleared) and restore the static thumbnail cleanly.
     - **Brief Hover Intent Debounce:** Apply a subtle hover-intent delay (`~120–180 ms`) so rapidly sweeping the mouse across rows does not fire spurious media requests.
     - **Graceful Broken-Media Handling:** If a preview video fails to load (404 / network glitch), fail silently back to the static poster screenshot without throwing uncaught exceptions or disrupting row actions.
3. **Preserved Per-Episode Actions:** All existing functional actions on each episode row (`Open in Colab ↗`, `Auto-Run ▶`, `.ipynb ↓`, `Watermark 3s`, `Visible / Hidden`, `Edit Metadata` from FS-033, and `Delete Video`) remain cleanly accessible. Consistent with retiring the Batch Queue UI in §2.1 #5, the studio per-row `+ Queue` button and approve-bar `Add to Batch Queue` button are retired as well so no orphaned queue controls remain in `platodoom films`.

---

## 3. Operational & Performance Budgets

1. **Zero Media Overhead While Collapsed:**
   - Because both `Recent GCS Episodes` and `Recent Swap Jobs` start **collapsed by default**, initial page load MUST issue **0 thumbnail image fetches** and **0 video fetches** for collapsed history rows.
2. **Thumbnail & Hover Preview Latency:**
   - Episode list metadata API response (`GET /api/channels/<cid>/episodes`) MUST return each episode's `title`, `creator`, `description`, `poster_url` (or local authenticated proxy URL), and `preview_video_url` in a single request (`<= 1.5 s` p95 for up to 50 episodes, zero N+1 per-episode binary downloads).
   - Hover-preview playback MUST start within **`<= 800 ms`** on a warm connection using faststart `web_*.mp4`, maintaining strictly **`<= 1`** active preview `<video>` decoder at all times.
3. **Client Runtime Integrity:**
   - Zero uncaught `TypeError` / `ReferenceError` console `{errors}` across all views (`Reference Library`, `Channels Studio`, `Character Swap Studio`) and across all user journeys (channel switch, draft compile, custom clip add, publish, Colab launch, expand/collapse history, hover preview, metadata edit, delete).
4. **Backend API Compatibility:**
   - Retiring the Batch Queue UI buttons in `platodoom films` MUST NOT break backend CLI/Server Mac batch orchestration modules (`batch_queue`, `batch_orchestrator`) required by Run 3 (`functional_specification_035`).

---

## 4. Edge Cases, Failure Modes & Deterministic Recovery

1. **Popup Blocker on `Publish & Open in Colab ↗`:**
   - With the static Colab Runner panel removed, if `window.open(...)` is blocked by the browser, the toast MUST display a persistent-until-dismissed clickable **`Open Colab ↗`** link so the user can open the staged notebook in one click without ever being stranded.
2. **First-Time Google Drive OAuth Required for Colab Sync:**
   - Previously the `Connect Google Drive for Colab` button lived inside the retired Colab Runner panel. If Drive auth is missing when the user clicks `Publish & Open in Colab ↗`, the UI MUST still surface an actionable **`Connect Google Drive`** button inside the alert/toast bar (and/or top-bar status) so Drive setup never becomes unreachable.
3. **Rapid Mouse Scrubbing Across Episode Thumbnails:**
   - Sweeping rapidly across 10+ rendered episode thumbnails MUST cancel pending hover-intent timers and leave **`<= 1`** `<video>` element mounted/playing (and **`0`** once the cursor leaves the list).
4. **Collapsing While a Hover Preview Is Playing:**
   - Collapsing `Recent GCS Episodes` while a preview video is active MUST immediately stop playback and release the media decoder.
5. **Unrendered / Pending Episodes Mixed With Rendered Episodes:**
   - Episodes that have `episode.json` published in GCS but have not finished rendering yet MUST display their human name (`title` or clean date fallback), a `Pending` badge/placeholder, zero broken `<img>` icons, and zero hover-video network requests.
6. **Episodes With Missing `video_meta.json` or Missing `title`:**
   - Must still render a clean human label (derived from `episode.json`'s `title` or formatted `created_at` date/time)—never falling back to the raw `ep_... · clips: ... · master: READY · 16:9 · Web MP4 OK` string.
7. **Empty Episode / Swap Lists:**
   - Expanding `Recent GCS Episodes` or `Recent Swap Jobs` when there are `0` items MUST show a single crisp empty message (`No episodes yet.` / `No swap jobs yet.`) and show `(0)` in the collapsed header.

---

## 5. Objectively Measurable `{correct required outputs}` & Verification Gate

Run 2 is `{sufficient}` and complete ONLY when all of the following are verified against a live running `platodoom films` instance in a real browser (plus automated tests):

1. **Complete Clutter Audit Passed (0 Leaked Items):**
   - Inspecting the live DOM across Reference Library, Channels/Ref2VA Studio, and Character Swap Studio confirms **0** occurrences of every retired text string and element listed in §2.1 (including `MULTI-CHANNEL REF2VA STUDIO`, `6.1.0-ref2va-style-coherence` / `5.0.0-aesthetic-profile`, `STICKY RENDER PROFILE`, `Batch Queue (E: 0 | S: 0)`, `Stop Server`, `Loopback Isolated`, `GOOGLE COLAB RENDER RUNNER`, `6-Section Ref2VA · 100% Bijection · 0 Ghost Refs`, `< 10 ms · 0 tok`, `PNG · JPEG · WebP ≤ 25 MiB`, `Orthographic pass active`, `CHANNELS/.../CHANNEL.JSON (GCS)`, `Unchecked = Full Character Swap`, `Built-in Video Player (HTTP 206)`, raw `gs://.../episode.json` and `gs://.../swap_job.json` approve-bar paths, and verbose profile card paragraphs).
2. **All Working Controls Verified Intact:**
   - Every retained toggle, selector, uploader, composer, retention dropdown, per-clip dialogue toggle, visual style selector, metadata editor, and primary `Publish & Open in Colab` / `Auto-Run` launch button works end-to-end with **zero** browser console `{errors}`.
   - Popup-blocked Colab launch surfaces a working clickable `Open Colab ↗` link in the toast.
3. **Collapsible Accordions Verified:**
   - On fresh page load, both `Recent GCS Episodes & Feed Curation` and `Recent Swap Jobs & In-App Review` render **collapsed** (`aria-expanded="false"`, body hidden, `0` thumbnail/video requests fired).
   - Clicking each header smoothly expands and collapses its content cleanly.
4. **Episode Naming, Thumbnail & Hover Preview Verified Against Rendered Episodes:**
   - Expanding `Recent GCS Episodes & Feed Curation` displays human episode names (zero `ep_... · clips: ... · master: READY · 16:9 · Web MP4 OK` strings).
   - Rendered episodes display visible non-broken `poster_*.jpg` thumbnails.
   - Hovering over a rendered episode's thumbnail plays a muted looping preview video within `<= 800 ms`; moving the pointer away immediately pauses and unmounts the `<video>` element (`0` active preview decoders when not hovering; `<= 1` when hovering).


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-034 (`platodoom films` Studio UI Utility-Only Declutter, Collapsible History Panels, Human Episode Naming & Hover Video Previews)

**Run ID:** `20261225T000849-652-vd54`  
**Branch:** `agent/codebase-mapper-20261225T000849-652-vd54`  
**Target Specification:** [functional_specification_034.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/functional_specification_034.md) (Run 2 of 3; builds on FS-033, precedes FS-035)  
**Domain Vocabulary:** Aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

---

## 1. Current Project Shape & Entry Points

### 1.1 Active In-Scope Modules
| File | Lines | Role in FS-034 |
| :--- | ---: | :--- |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py) | 21,243 | **Primary UI & Local Server file.** Contains `_render_studio_html(csrf_token, port)` (CSS `L4265-L5638`, HTML `<body>` `L5640-L7106`, embedded vanilla JS `<script>` `L7108-L17210`), `ThumbnailLRUCache` (`L1806-L1862`), `FilmsLocalServer` (`L17542-L20607`), HTTP route dispatch (`L18307-L20607`), `_get_gcs_thumbnail` (`L18032-L18078`), `_stream_gcs_media_to_handler` (`L18080-L18140`), and `run_films_cli` (`L20894-L21243`). |
| [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/channels.py) | 9,497 | **Episode/Swap listing & manifest storage.** Contains `validate_episode_manifest` (`L5006-L5645`), `ChannelDriveStore.list_episodes` (`L7017-L7105`), and `ChannelGCSStore` (`L7760-L9461`): `_build_media_url` (`L7834`), `_build_thumb_url` (`L7839`), `list_episodes` (`L8702-L8834`), `publish_episode_manifest` (`L8963-L9000`), `list_swap_jobs` (`L9002-L9195`), and `list_channel_assets` (`L9357-L9460`). |
| [platodoom/gcs_storage.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/gcs_storage.py) | 3,643 | **`{GCS Single Source of Truth}` client & metadata curation.** `FilmsGCSStore._format_object_meta` (`L940-L988`), `list_objects` (`L1426-L1474`), `open_range_stream` (`L1671-L1820`), `put_json` (`L2112-L2134` — already supports `custom_metadata`), `curate_catalog_video` (`L3168-L3408`). |
| [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films_colab.py) | 4,115 | **Direct Studio Notebook launch & Drive OAuth status.** `inspect_colab_drive_auth_status`, `launch_episode_on_colab`, `launch_swap_on_colab`, `get_episode_colab_autorun_status`, `stop_episode_colab_autorun`. Returns `colab_url`, `download_url`, `autorun`, and raises `DRIVE_AUTH_REQUIRED` when Drive write auth is missing. Read-only reference; no breaking changes required. |
| [platodoom/cli.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/cli.py) | 1,819 | **CLI entry point.** Dispatches `platodoom films` (`L765-L768`, `L864-L867`) to `run_films_cli`; operators stop the foreground server via `Ctrl+C` (`SIGINT`/`SIGTERM` handler in `films.py` `L21211`). |

### 1.2 Strictly Preserved / Out-of-Scope Modules (DO NOT MODIFY)
- **[platodoom/batch_queue.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/batch_queue.py)** & **[platodoom/batch_orchestrator.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/batch_orchestrator.py)**: Strictly untouched; required for Run 3 (`FS-035`) CLI / Server Mac FIFO batch orchestration. Neither file imports `_render_studio_html` or any UI symbol from `films.py`.
- **Backend HTTP endpoints in `platodoom/films.py`:** Keep `/api/batch/*`, `/api/channels/<cid>/batch/enqueue`, and `/api/server/stop` HTTP routes intact so CLI/Run-3/existing backend API tests continue passing (only the studio HTML/JS chrome is retired).
- **Bundle manifest:** No new Python source files are required for FS-034; therefore [platodoom/bundle.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/bundle.py) and `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST` remain untouched and parity tests remain green.
- **Out-of-scope trees skipped:** `web/`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `server/`, `notebooks/*.ipynb`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`.

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Studio Page Boot & Channel Switch Dataflow
1. `GET /launch?token=...` sets HttpOnly session cookie -> redirects to `/` -> `GET /` serves `_render_studio_html(csrf_token, port)` with single `<script>` IIFE (`L7108-L17210`).
2. On boot (`L17163-L17208`):
   - **Current leak to remove:** `refreshBatchQueue(true)` (`L17163`) fires `GET /api/batch/queue` unconditionally on page load even though the Batch Queue UI is retired.
   - `loadStatus()` (`L7311`) -> `GET /api/status` (`get_status_payload`, `L18199-L18276`) returns `gcs_ready`, `gcs_bucket`, `colab_drive_auth` (`{ready, reason}`), `gemini`, `hf`, `modes`, `channels`. Calls `updateAuthUI()`, `updateGeminiAndModesUI()`, and `loadLibrary()`.
   - `loadChannelList()` (`L13464`) -> `GET /api/channels` populates `#channelSwitcherSelect`.
   - Switching to Channels Studio (`setStudioWorkspace("knightcore")`) or changing channel (`#channelSwitcherSelect`) calls `loadKnightcoreChannel(cid)` (`L13479-L13665`) -> `GET /api/channels/<cid>` (`L18968-L19052`), which calls `ChannelGCSStore.list_channel_assets(cid)` (`channels.py` `L9357-L9460`).
3. **Current Eager Media Fetch Defect (Violates FS-034 §3.1):**
   - For Ref2VA channels, `loadKnightcoreChannel` populates `kcState.episodes = data.episodes` and immediately calls `renderKcEpisodes()` (`L13659`).
   - For Character Swap channels, `loadKnightcoreChannel` populates `swapState.jobs = data.swap_jobs` and immediately calls `renderSwapWorkspace()` -> `renderSwapJobs()` (`L16417`), which **eagerly inserts `<video preload="metadata" src="...">` and `<img src="...">` into the DOM** (`L16244-L16290`). Even inside a `display: none` collapsed container, browsers may still issue metadata/image fetches unless DOM mounting is deferred until accordion expansion.
   - **Fix required:** Track accordion expanded state (`kcState.episodesOpen = false`, `swapState.jobsOpen = false`), reset to `false` on load & channel switch, update ONLY the header count badge `(N)` while collapsed, and lazily render row DOM (with `<img loading="lazy">` and zero `<video>` on expand) ONLY when expanded. On collapse, stop/detach any active hover preview `<video>` and clear/hide body cleanly.

### 2.2 Episode Listing, Metadata Resolution & Local Media Proxy Dataflow
- **API Endpoints:**
  - `GET /api/channels/<cid>` (`films.py` `L18968`) -> `ChannelGCSStore.list_channel_assets()` -> includes `"episodes": self.list_episodes(cid)`.
  - `GET /api/channels/<cid>/episodes` (`films.py` `L19789-L19802`) -> returns `{"ok": True, "channel_id": cid, "episodes": owner._get_channel_store().list_episodes(cid)}`.
  - `GET /api/channels/<cid>/swap/jobs` (`films.py` `L19824-L19836`) -> returns `{"ok": True, "channel_id": cid, "swap_jobs": owner._get_channel_store().list_swap_jobs(cid)}`.
- **Storage Layout in `{GCS Single Source of Truth}` (`gs://<bucket>/`):**
  - Episode folder prefix: `channels/<cid>/episodes/<ep_id>/`
    - `episode.json` — manifest written by `publish_episode_manifest()` (`channels.py` `L8963-L9000`); validated by `validate_episode_manifest()` (`L5632-L5641`), which ALWAYS includes `"creator"`, `"title"`, `"description"`, `"created_at"`.
    - `video_meta.json` — canonical `{Web Delivery Packaging}` metadata written on render and updated via CAS by `curate_catalog_video()` (`gcs_storage.py` `L3168-L3316`).
    - `poster_<ep_id>.jpg` — non-black poster screenshot (`<= 150 KiB`).
    - `web_<ep_id>.mp4` — compact faststart MP4 (`moov` atom at front).
    - `master_<ep_id>.mp4` / `draft_master_<ep_id>.mp4` and optional `*_watermarked.mp4`.
  - Public catalog index: `feeds/catalog.json` — single JSON file containing projected `video_meta` entries for rendered videos.
- **Current `ChannelGCSStore.list_episodes()` (`channels.py` `L8702-L8834`) Analysis & Exact Gaps:**
  - **What ALREADY works well (Reuse!):**
    - Executes a single `gcs.list_objects(f"channels/{cid}/episodes/", max_results=1000)` call (each returned item already includes `object_path`, `name`, `size_bytes`, `generation`, `modified_time`, `created_at`, and `metadata` custom metadata from `_format_object_meta`, `gcs_storage.py` `L940-L988`).
    - Reads `feeds/catalog.json` once via `self.read_catalog()` to hydrate `video_meta` in memory (`catalog_by_vid`) with **0 per-episode GCS GETs** for cataloged episodes.
    - Builds local authenticated proxy URLs via `self._build_thumb_url(poster_path, poster_gen)` (`/api/files/<encoded_id>/thumbnail?v=<gen>`) and `self._build_media_url(web_path, web_gen)` (`/api/files/<encoded_id>/media?v=<gen>`).
  - **Gap 1 — Missing `preview_video_url` field (FS-034 §2.4.2 & §3.2):**
    - Currently returns `web_video_url`, `watermarked_media_url`, and `master_media_url`, but NOT `preview_video_url`.
    - Required: `preview_video_url = web_video_url or watermarked_media_url or master_media_url` (prefers compact faststart `web_<ep_id>.mp4`; falls back to HTTP 206 master MP4 only if `web_*.mp4` is absent; `None` if unrendered).
  - **Gap 2 — Missing `title` / `creator` / `description` / `created_at` for Unrendered/Pending Episodes & Episodes Missing `video_meta.json` (FS-034 §4.5 & §4.6):**
    - Currently `list_episodes()` ONLY reads `catalog_by_vid` or `video_meta.json` (`L8743-L8754`). If an episode has `episode.json` only (unrendered/pending) OR lacks `video_meta.json`, `list_episodes()` returns `title: ""`, `creator: ""`, `description: ""`, and omits `created_at` entirely!
    - Meanwhile `publish_episode_manifest()` (`L8976`) calls `gcs.put_json(obj_path, normalized)` WITHOUT `custom_metadata`, even though `gcs.put_json()` (`gcs_storage.py` `L2112`) already accepts `custom_metadata`.
    - **Recommended Zero-N+1 + Backward-Compatible Resolution:**
      1. In `publish_episode_manifest()` (`channels.py` `L8976`): pass `custom_metadata` on `episode.json` (`{"title": ..., "creator": ..., "description": ...[:240], "created_at": ...}` — ASCII/UTF-8 safe trimmed strings). Then `list_objects()` delivers pending episode metadata in **0 extra roundtrips**.
      2. In `list_episodes()` (`channels.py` `L8743-L8832`):
         - Resolve `created_at` from `video_meta.get("created_at")` -> `manifest_meta.get("metadata", {}).get("created_at")` -> `manifest_meta.get("created_at")` -> earliest object `created_at` -> `latest_mtime`.
         - When `video_meta` is `None` (pending/unrendered or missing `video_meta.json`), first check `manifest_meta.get("metadata")` (`title`, `creator`, `description`); if absent (legacy pre-FS-034 `episode.json` without custom metadata), collect those paths and fetch `episode.json` in parallel via bounded `ThreadPoolExecutor(max_workers=8)` (also parallelize uncataloged `video_meta.json` reads if multiple exist) so up to 50 episodes easily stay within `<= 1.5 s` p95 with **0 binary media downloads**.
         - Emit top-level `created_at` and `preview_video_url` alongside existing `title`, `creator`, `description`, `poster_url`, `web_video_url`, `master_media_url`.
  - **Critical Performance Guard on `poster_url`:**
    - `poster_url` MUST remain `self._build_thumb_url(poster_path, poster_gen) if poster_path else None`. NEVER point `poster_url` at an `.mp4` object path! `_get_gcs_thumbnail` (`films.py` `L18054-L18073`) downloads the ENTIRE video binary to temp disk and runs ffmpeg if given a video path, which would violate §3.2 ("zero N+1 per-episode binary downloads"). When `poster_path` is absent, the frontend displays a clean neutral video placeholder icon (FS-034 §2.4.2 #1).
- **Existing Local Media Proxy Routes (Reuse As-Is!):**
  - `GET /api/files/<encoded_id>/thumbnail?v=<gen>` (`films.py` `L18888-L18898` -> `_get_gcs_thumbnail` `L18032-L18078`): Uses `ThumbnailLRUCache` keyed by `(bucket, obj_path, generation)`, returns `Cache-Control: private, max-age=300`, handles `poster_*.jpg` directly via `gcs.get_bytes(obj_path)`.
  - `GET` / `HEAD /api/files/<encoded_id>/media?v=<gen>` (`films.py` `L18900-L18910` -> `_stream_gcs_media_to_handler` `L18080-L18140`): Streams via `gcs.open_range_stream` with full HTTP 206 `Range` / `If-Range` / `Accept-Ranges: bytes` / `416` handling and `Cache-Control: private, max-age=60`. Cleanly handles client abort (`BrokenPipeError` / `ConnectionResetError`) when hover preview `<video>` is detached mid-stream!

### 2.3 Colab Launch, Popup-Blocker Fallback, Drive OAuth & Auto-Run Cancel Dataflow
- **Endpoints (Preserved As-Is):**
  - `POST /api/channels/<cid>/colab/launch` (`films.py` `L20010-L20056`) -> calls `launch_episode_on_colab` / `launch_swap_on_colab`. Returns `{ok, mode, colab_url, download_url, notebook_name, episode_id|job_id, autorun}`. Raises HTTP 401/400 `code="DRIVE_AUTH_REQUIRED"` when Drive write OAuth token is missing.
  - `GET /api/channels/<cid>/colab/status` (`L20058-L20069`) -> returns `{ok, channel_id, autorun: {active, state, message, error, ...}}`.
  - `POST /api/channels/<cid>/colab/stop` (`L20071-L20079`) -> calls `stop_episode_colab_autorun`.
  - `POST /api/auth/start` (`beginGoogleSignIn` `L8195-L8218`) -> initiates Drive OAuth PKCE flow and redirects back to `/?auth_notice=connected`.
- **Current Client Gaps When Retiring `#kcColabRunPanel` & `#swapColabRunPanel`:**
  1. **Popup Blocker Ignored:** Both `launchKcColabRun` (`L11960-L11968`) and `launchSwapColab` (`L15924-L15931`) ignore the return value of fallback `window.open(colabUrl, "_blank", "noopener,noreferrer")`. If both `preopenedTab` and fallback `window.open` are blocked (`null`), and the static runner panel (`#kcColabUrlLink` / `#swapColabUrlLink`) is gone, the user is stranded!
     - **Required:** Capture whether a tab actually opened (`let opened = false; if (preopenedTab && !preopenedTab.closed) { preopenedTab.location.href = colabUrl; opened = true; } else { const w = window.open(colabUrl, "_blank", "noopener,noreferrer"); opened = Boolean(w); }`). If `!opened`, show a persistent toast with a direct clickable `<a href="${colabUrl}" target="_blank" rel="noopener noreferrer">Open Colab ↗</a>`.
  2. **Verbose Launch Alerts:** Replace `L11969-L11972` and `L15933-L15935` (`Synced MiniMax_H3_Episode_Engine.ipynb (30-Step Realism LoRA) for ep_... to Google Drive and opened in Colab!`) with concise toast copy (`Opened in Colab` or `Auto-Run started`, or `Popup blocked — click Open Colab ↗`).
  3. **`Connect Google Drive` Becomes Unreachable Without Replacement:** Currently `#kcConnectDriveColabBtn`, `#swapConnectDriveColabBtn`, and `#batchConnectDriveColabBtn` exist ONLY inside the 3 retired panels (`#kcColabRunPanel`, `#swapColabRunPanel`, `#batchQueuePanel`).
     - **Required (FS-034 §2.2 & §4.2):** Extend `#alertBanner` / `showAlert(msg, kind, opts)` with an action container (e.g., `#alertActions`) that renders safe DOM `<a class="btn-xs btn-colab">Open Colab ↗</a>` and/or `<button id="connectDriveColabBtn" class="btn-xs btn-amber">Connect Google Drive</button>` (wired to `beginGoogleSignIn(false)`), AND optionally show a compact `Connect Drive` button in the topbar `#authBox` ONLY when `state.status.colab_drive_auth.ready === false`.
  4. **`Stop Auto-Run` Becomes Unreachable Without Replacement:** Currently `#kcStopColabAutorunBtn` (`L6671`) and `#swapStopColabAutorunBtn` (`L6949`) live inside the retired runner panels.
     - **Required (FS-034 §2.2):** Place a compact inline `Stop Auto-Run` button (hidden unless `colabStatus.active` is true, wired to `stopKcColabAutorun()`) adjacent to `#kcAutorunColabBtn` in the Ref2VA approve bar and adjacent to `#swapAutorunColabBtn` in the Swap approve bar (and/or reflect active state on the launch button itself). Update `renderKcColabRunner(status)` to drive strictly those inline active/stop controls without touching any retired panel DOM.

---

## 3. Complete 26-Item Declutter Inventory & JS Reference Audit (`platodoom/films.py`)

### 3.1 Critical Runtime Crash Landmines (Unguarded JS Dereferences)
Removing HTML elements without fixing these **9 unguarded JS lines** will throw uncaught `TypeError` exceptions on page load or interaction:
1. **`L8471`** — `$("stopServerBtn").addEventListener("click", ...)` — **CRASHES ENTIRE SCRIPT ON PAGE LOAD** before any channel/swap/upload wiring runs!
2. **`L7297`** — `const strip = $("modesStripItems"); strip.textContent = "";` — **CRASHES `updateGeminiAndModesUI()` ON PAGE LOAD!**
3. **`L7715`** — `$("uploadFormatHint").textContent = ...` — **CRASHES `setActiveCategory()` ON UPLOAD CATEGORY CLICK!**
4. **`L10389-L10395`** — `const badge = $("stickyBadgeTop"); badge.className = ...; $("stickyBadgeName").textContent = ...; const loraEl = $("stickyBadgeLora"); loraEl.textContent = ...; $("kcTurboGuardNote").classList.toggle(...)` — **CRASHES `applyKcProfileUI()` ON CHANNEL LOAD & PROFILE SWITCH!**
5. **`L10512` & `L10542`** — `$("kcApprovePath").textContent = ...; $("kcApproveMeta").textContent = ...;` — **CRASHES `updateKcApproveBar()` ON CHANNEL LOAD & DRAFT RENDER!**
6. **`L12912-L12913` & `L12956-L12957`** — `$("kcDraftHealthBadge").className = ...; $("kcDraftHealthBadge").textContent = ...;` — **CRASHES `renderKcDraft()`!**
7. **`L14414`**, **`L14433`**, **`L14462`** — `$("kcKnightRandMetric").textContent = ...`, `$("kcSetRandMetric").textContent = ...`, `$("kcSeedRandMetric").textContent = ...` — **CRASHES Randomize Cast / Set / Seed clicks!**
8. **`L14065-L14140` & `L14719-L14721`** — `const tel = $("kcCompilerTelemetry"); tel.className = ...;` — **CRASHES `compileKcEpisode()` & Verbatim toggle if removed without guards!** (Keep container hidden when idle and null-guarded, showing ONLY on compile errors.)
9. **`L9544-L9546`** (guarded) vs **`L10395`** (unguarded `$("kcTurboGuardNote").classList.toggle`) — **CRASHES `applyKcProfileUI()` if `#kcTurboGuardNote` is removed!**

### 3.2 Exhaustive Item-by-Item Mapping (FS-034 §2.1 #1–#26)

| §2.1 # | Declutter Target | HTML Lines (`films.py`) | CSS Lines (`films.py`) | JS Call Sites (`films.py`) | Action & Retention Boundary |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **1** | Header badge `Multi-Channel Ref2VA Studio` | `L5647` (`.brand-badge`) | `L4312-L4316` | None | Remove `<span>` from `<header>`. Keep `PLATODOOM // FILMS` title & brand mark. |
| **2** | Header subtitle `Reference Library (people ortho...)` | `L5649` (`.brand-sub`) | `L4317` | None | Remove `<div class="brand-sub">`. |
| **3** | Version pills (`5.0.0-aesthetic-profile`, `6.1.0-...`, `V1.5 · Relay 2.0 + SAM 3.1`) | `L5692` (`#wsVersionTag`), `L6051` (`#chHeroVersion`) | `L4583-L4587`, `L4659` | `L9581-L9583`, `L9591` | Remove both `<span>` pills and JS writes. Keep `wsActiveChannelSlug`, `chHeroTitle`, `chHeroSlug`. |
| **4** | Top-right `Sticky Render Profile` badge | `L5698-L5704` (`#stickyBadgeTop`, `#stickyBadgeName`, `#stickyBadgeLora`) | `L4588-L4594`, `L4876` | `L10389-L10394` (**unguarded!**), `L10442-L10448` | Remove badge DOM & JS writes. Clickable `#kcProfileGrid` and `#swapProfileGrid` remain the active selectors. |
| **5** | Batch Queue UI (`Batch Queue (E: 0 \| S: 0)` x2, slide-out `#batchQueuePanel`, `Add to Batch Queue` x2, per-row `+ Queue`) | `L5694-L5696` (`#batchQueueTopBtn`), `L5707-L5755` (`#batchQueuePanel`), `L6035` (`#batchQueueHeroBtn`), `L6648` (`#kcAddToBatchBtn`), `L6926` (`#swapAddToBatchBtn`) | `L5570-L5632` | `L10546-L10547`, `L12384-L12392` (`+ Queue`), `L15739`, `L16717-L17163` (entire batch UI controller & boot `refreshBatchQueue(true)`) | Remove all studio Batch Queue HTML/JS chrome & stop boot `/api/batch/queue` fetch. **Preserve** backend `/api/batch/*` routes, `batch_queue.py`, `batch_orchestrator.py`. |
| **6** | Bottom `<footer>` bar (`Loopback Isolated`, raw GCS bucket path, `Stop Server` button) | `L7100-L7106` (`<footer>`, `#footerRootName`, `#stopServerBtn`) | `L5633-L5637` | `L7207` (`footerRootName`), `L8471-L8478` (**unguarded `stopServerBtn`!**) | Remove entire `<footer>` and JS listener. **Preserve** `POST /api/server/stop` backend route (`L20558`). |
| **7** | Read-only `Studio Modes:` strip | `L6018-L6021` (`#modesStrip`, `#modesStripItems`) | `L4451-L4456` | `L7297-L7308` (**unguarded!**) | Remove `<section id="modesStrip">` and JS builder in `updateGeminiAndModesUI()`. |
| **8** | Upload format hint `PNG · JPEG · WebP ≤ 25 MiB` | `L5878` (`#uploadFormatHint`) | None | `L7715-L7717` (**unguarded!**) | Remove `#uploadFormatHint` and its JS assignment in `setActiveCategory()`. Also verify concise upload dropzone text. |
| **9** | Verbose ortho helper paragraph (`Orthographic pass active: ...`) | `L5908-L5910` (`.ortho-hint`) | `L4430` | None | Remove `.ortho-hint` div. **Keep** `#uploadAsIsToggle`, `#orthoPoseSelect`, `#orthoFaceInput` intact. |
| **10** | Asset subfolder path line (`Target GCS Path:`) & ortho-bypass paragraph (`Direct Object Upload (Ortho Bypass): ...`) | `L5928-L5933` (`#assetSubfolderTargetPath`, `.ortho-guard-notice`) | `L4615-L4620` | `L7676-L7677` | Remove path line, `.ortho-guard-notice`, and JS update. **Keep** `#refAssetSubfolderSelect` & `#assetSubfolderPills`. |
| **11** | Channel hero kicker (`CHANNEL PACK · channels/<slug>/channel.json (GCS)`) | `L6044-L6047` (`.channel-kicker`, `#chHeroKicker`) | `L4656-L4658` | `L9584-L9588` | Remove `.channel-kicker` div and JS write. |
| **12** | Channel hero read-only metadata summary chip strip | `L6056-L6061` (`#chHeroMetaStrip`) | `L4660-L4662` | `L9613-L9658` | Remove `#chHeroMetaStrip` and its JS builder in `renderChannelIdentityAndSettings()`. All settings remain editable in `#chAestheticEditorDrawer` & controls. |
| **13** | Render profile card verbose technical subtext (`Runs MiniMax_H3_...`, sampler/LoRA prose) & `#kcTurboGuardNote` | `L6127`, `L6135`, `L6139-L6142` (`#kcTurboGuardNote`), `L6161`, `L6169` (`.profile-card-sub`) | `L4760` | `L9544-L9546`, `L10376-L10386`, `L10395` (**unguarded!**) | Remove `.profile-card-sub` from all 4 profile cards AND remove `#kcTurboGuardNote` + JS writes. **Keep** clickable cards with concise `.profile-card-title` + `.profile-card-eta` (updating title/eta cleanly when switching Realism <-> Base Zero-LoRA). |
| **14** | Left-rail technical path/tag subtitles under section titles (Cast, Assets, Sets, Styles, Voices, Music) | `L6262` (`<Picture 1..K> · people/`), `L6295` (`assets/{props,weapons,vehicles}`), `L6319` (`#kcSetsSubTag`), `L6359` (`refs/styles/ · attribute_transfer`), `L6375` (`<Audio 1..3> · voices/`), `L6398` (`#kcMusicSubTag`) | `L4885` | `L9593-L9594` | Remove all 6 `.panel-sub-tag` path spans and JS writes. **Keep** section titles, count badges, and all interactive pickers/uploaders. |
| **15** | `< 10 ms · 0 tok` randomization latency/token chips | `L6279` (`#kcKnightRandMetric`), `L6329` (`#kcSetRandMetric`), `L6530` (`#kcSeedRandMetric`) | `L4893` | `L14414`, `L14433`, `L14462` (**all 3 unguarded!**) | Remove all 3 spans and JS writes. **Keep** Randomize Cast / Set / Seed buttons working. |
| **16** | Idle compiler telemetry strips (`Ready · Local Headless agy ...`, `{Custom Clip Builder}` idle line, Swap idle line) | `L6520` (`#ccTelemetryLine`), `L6615-L6617` (`#kcCompilerTelemetry`, `#kcTermChips`), `L6797` (`#swapCompilerTelemetry`) | `L5126-L5132` | `L10188-L10196`, `L10306-L10315`, `L14065-L14149`, `L14719-L14721` (**unguarded!**), `L15649-L15706` | Remove idle boilerplate text and hide containers by default (`display:none`). Show ONLY on actual compile errors (with `Switch to Verbatim` recovery button when applicable); clear & hide on success/idle. |
| **17** | Clip-List Review health badge (`6-Section Ref2VA · 100% Bijection · 0 Ghost Refs`) | `L6629` (`#kcDraftHealthBadge`) | None | `L9491-L9512` (`refreshKcDraftHealthBadge`), `L12912-L12913`, `L12956-L12958` (**unguarded!**), `L13147`, `L13438` | Remove `#kcDraftHealthBadge` from HTML and remove the retired strings in JS (`L9497`, `L12913`, `L12957`). **IMPORTANT:** Keep the `refreshKcDraftHealthBadge` function symbol (null-safe no-op) because `tests/test_fs031_per_clip_dialogue_controls.py` `L164` asserts its presence in HTML! |
| **18** | Ref2VA approve-bar raw GCS path & technical summary text | `L6641-L6644` (`.approve-summary`, `#kcApprovePath`, `#kcApproveMeta`) | `L5203-L5204` | `L10512`, `L10542` (**both unguarded!**) | Remove `#kcApprovePath` & `#kcApproveMeta` (`.approve-summary`) and their JS text assignments. **Keep** `updateKcApproveBar()` button enable/disable & label updates for `#kcPublishBtn`, `#kcOpenColabTabBtn`, `#kcAutorunColabBtn`, `#kcResetDraftBtn`. |
| **19** | Entire static `Google Colab Render Runner` panel (Ref2VA) | `L6655-L6676` (`#kcColabRunPanel` and all children) | `L4715-L4743` | `L7255`, `L10426-L10427`, `L11701-L11824`, `L11859`, `L11908-L11922`, `L11986`, `L15058-L15059`, `L17139` | Remove entire `#kcColabRunPanel`. Replace with concise toast feedback (with popup-blocker `Open Colab ↗` & `Connect Google Drive` actions) + inline `Stop Auto-Run` button in approve bar when active. |
| **20** | Subtitle under `Recent GCS Episodes & Feed Curation` | `L6681` (`#kcEpisodesSubTag`) | None | None | Remove `#kcEpisodesSubTag` (`Open Colab, Auto-Run, Watermark, Toggle Visibility, Edit Tags, or Delete`). Convert panel into collapsed-by-default accordion. |
| **21** | Character Swap panel subtitles (raw `<Video 1>`, `<Picture 1>`, `True Replace`, `Native SAM 3.1`) | `L6695`, `L6722`, `L6772` (`#swapPromptSubTag`), `L6812` | None | `L15577-L15581` | Remove all 4 `.panel-sub-tag` spans and JS write to `#swapPromptSubTag`. |
| **22** | Mask toggle helper text (`Unchecked = Full Character Swap + SAM Preview straight through`) | `L6887` | None | None | Remove helper `<span>`. **Keep** working `#swapMaskPreviewOnlyCheck` checkbox & clean label (`Mask Preview Only`). |
| **23** | Swap watermark verbose label `(Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown)` & hint `#swapWatermarkHint` | `L6892`, `L6894` (`#swapWatermarkHint`); also check `L6178` (`wmOnDemandPanel` sub-tag containing same phrase!) | None | `L14767-L14770`, `L16408-L16411` | Shorten `#swapWatermarkCheck` label to `PLATODOOM Watermark`, remove `#swapWatermarkHint` and its JS writes; also trim `Last 3s Y-Axis CRT Glitch + Full-Frame CRT Shutdown` from `L6178` so global DOM audit finds 0 occurrences. |
| **24** | Swap approve-bar raw GCS path & verbose binding summary | `L6920-L6923` (`.approve-summary`, `#swapApprovePath`, `#swapApproveMeta`) | `L5203-L5204` | `L15724-L15736` | Remove `.approve-summary` (`#swapApprovePath`, `#swapApproveMeta`) and JS writes. Primary buttons (`#swapPublishBtn`, `#swapOpenColabBtn`, `#swapAutorunColabBtn`) remain cleanly disabled until both video & character are bound. |
| **25** | Entire static `Google Colab Character Swap Runner` panel | `L6933-L6954` (`#swapColabRunPanel` and all children) | `L4715-L4743` | `L7255`, `L10450-L10451`, `L11771-L11822`, `L15944`, `L16714`, `L17139` | Remove entire `#swapColabRunPanel`. Route status, popup-blocker link, Drive connect, and inline `Stop Auto-Run` through unified toast + inline approve-bar stop button. |
| **26** | Subtitle under `Recent Swap Jobs & In-App Review` | `L6960` (`#swapJobsSubTag`) | None | None | Remove `#swapJobsSubTag` (`Built-in Video Player (HTTP 206) · SAM Mask Preview · Re-Run SAM · Reload & Tweak`). Convert panel into collapsed-by-default accordion while keeping `#swapRefreshJobsBtn` working without toggling collapse! |

> **Additional subtle clutter check (non-breaking):** Also verify `#kcClipList` / `#kcDraftEpisodeId` (`L6627`) and left-rail verbose helper footers (`L6284`, `L6308`, `L6365`, `L6324` `#kcZeroSetBanner`) do not contradict §2.1, while strictly preserving every working creative control listed in FS-034 §1.2!

---

## 4. Existing Modules & Functions to Reuse / Extend

| Location | Function / Class Signature | Current Behavior | Required FS-034 Reuse / Extension |
| :--- | :--- | :--- | :--- |
| [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/channels.py#L8702-L8834) | `ChannelGCSStore.list_episodes(self, channel_id: str = KNIGHTCORE_CHANNEL_ID) -> List[Dict[str, Any]]` | Single `list_objects` + single `read_catalog()`, builds `poster_url` (`/api/files/.../thumbnail`), `web_video_url`, `master_media_url`, `title`, `creator`, `description`. Misses `preview_video_url`, `created_at`, and `episode.json` metadata fallback for pending/unrendered episodes or missing `video_meta.json`. | **Extend:** Add `preview_video_url` (`web_video_url or watermarked_media_url or master_media_url`), `created_at`, and fast zero-binary fallback to `episode.json` custom metadata -> bounded parallel `get_json` when `video_meta` is missing. |
| [platodoom/channels.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/channels.py#L8963-L9000) | `ChannelGCSStore.publish_episode_manifest(self, channel_id: str, manifest: Mapping[str, Any]) -> Dict[str, Any]` | Calls `gcs.put_json(obj_path, normalized)` with no `custom_metadata`. | **Extend:** Pass bounded `custom_metadata` (`title`, `creator`, `description` prefix, `created_at`) to `gcs.put_json` so newly published pending episodes need **0 extra GCS GETs** during `list_episodes()`. |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L18032-L18140) | `FilmsLocalServer._get_gcs_thumbnail(...)` & `_stream_gcs_media_to_handler(...)` | Local authenticated GCS thumbnail proxy (with `ThumbnailLRUCache` + `Cache-Control: private, max-age=300`) and HTTP 206 byte-range media streaming proxy (cleanly handles `BrokenPipeError`). | **Reuse as-is** for `poster_url` and `preview_video_url`! Never pass `.mp4` path to `_get_gcs_thumbnail`. |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L7153-L7161) | JS `showAlert(msg, kind = "info")` & `#alertBanner` (`L5681-L5684`) | Plain-text alert banner with Dismiss button. | **Extend:** Support optional `opts = { linkUrl, linkLabel, actionLabel, onAction, persistent }` so Colab popup-blocker `Open Colab ↗` links and `Connect Google Drive` buttons render cleanly inside the toast/banner without reviving static panels. |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L8195-L8218) | JS `beginGoogleSignIn(selectAccount = false)` | Calls `POST /api/auth/start` and redirects to Google Drive OAuth flow (`?auth_notice=connected`). | **Reuse** as the `onAction` handler for the new toast / top-bar `Connect Google Drive` button when `colab_drive_auth.ready === false` or `DRIVE_AUTH_REQUIRED`. |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L11701-L12012) & [L15858-L15968](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L15858-L15968) | JS `renderKcColabRunner`, `pollKcColabStatus`, `stopKcColabAutorun`, `launchKcColabRun`, `launchSwapColab` | Updates retired runner panels, ignores popup-blocker `null` return on fallback `window.open`, displays verbose alert text. | **Refactor:** Remove retired runner panel DOM manipulation; drive inline `Stop Auto-Run` buttons + button active state; detect popup-blocker failure and emit concise toast with clickable `Open Colab ↗`; surface `Connect Google Drive` action on `DRIVE_AUTH_REQUIRED`. |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L12021-L12471) | JS `buildFeedCurationBar(opts)` & `renderKcEpisodes()` | Renders `ep_YYYYMMDD_HHMMSS_xxxx · clips: N · master: READY · ...`, `+ Queue` button, eager list on load, slices to 12 items, no thumbnails/hover previews. | **Extend `renderKcEpisodes()` + Reuse `buildFeedCurationBar()`:** Wire to collapsed-by-default accordion; remove `+ Queue`; render human display name (`ep.title` -> clean `description` phrase -> `Untitled — <date>`, zero raw IDs), secondary creator credit (`Anonymous` fallback) + `Pending Render` badge only when unrendered; render small `poster_*.jpg` thumbnail (`loading="lazy"`) or neutral placeholder; attach single-decoder (`<= 1`) hover-intent (`~150ms`) muted looping `<video>` preview controller; live-update display name/creator in `onMutated` callback. |
| [platodoom/films.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/platodoom/films.py#L16019-L16380) | JS `renderSwapJobs()` | Eagerly builds swap job cards with `<video preload="metadata">` and `<img>` on load. | **Wrap in collapsed-by-default accordion:** Only update header count badge `(N)` while collapsed; render job cards & media lazily upon expansion; pause/release media on collapse; ensure `#swapRefreshJobsBtn` stops click propagation so it never toggles collapse state; render crisp `No swap jobs yet.` when empty. |

---

## 5. Required Code Edits, New Components & Callers

### 5.1 Backend Edits (`platodoom/channels.py`)
1. `ChannelGCSStore.publish_episode_manifest()` (`L8963-L9000`): attach bounded `custom_metadata` (`title`, `creator`, `description`, `created_at`) to `gcs.put_json(obj_path, normalized, custom_metadata=...)`.
2. `ChannelGCSStore.list_episodes()` (`L8702-L8834`):
   - Add `"preview_video_url"`: `web_video_url` if `web_path` else (`watermarked_media_url` if `wm_path` else `master_media_url`).
   - Add `"created_at"`: resolved from `video_meta`, `manifest_meta["metadata"]`, `manifest_meta["created_at"]`, or earliest object timestamp / `latest_mtime`.
   - Resolve `title`, `creator`, `description` with fallback chain: `video_meta` (from catalog or `video_meta.json`) -> `manifest_meta["metadata"]` -> bounded parallel `gcs.get_json(manifest_meta["object_path"])` for legacy `episode.json` objects without custom metadata (zero binary downloads).
   - Callers: `GET /api/channels/<cid>` (`films.py` `L18976` via `list_channel_assets` `L9429`), `GET /api/channels/<cid>/episodes` (`films.py` `L19796`), `tests/test_fs033_wipe_and_metadata.py` (`L1014`). All existing keys remain backward-compatible.

### 5.2 Frontend Edits (`platodoom/films.py` — `_render_studio_html`)
1. **Declutter pass (HTML + CSS + JS):** Remove all 26 targets in §3.2 and eliminate all 9 unguarded JS null-dereference landmines in §3.1. Remove dead Batch Queue studio UI code (`L16717-L17163`), keeping backend `/api/batch/*` routes untouched.
2. **Streamlined Colab Toast + Drive Connect + Inline Stop Auto-Run:**
   - Upgrade `#alertBanner` / `showAlert(msg, kind, opts)` to support clickable action links (`Open Colab ↗`) and buttons (`Connect Google Drive`).
   - Add optional compact `Connect Drive` button in `#authBox` (visible only when `colab_drive_auth.ready === false`) AND render `Connect Google Drive` inside the toast on `DRIVE_AUTH_REQUIRED`.
   - Add inline `Stop Auto-Run` buttons next to `#kcAutorunColabBtn` and `#swapAutorunColabBtn` (hidden unless `colabStatus.active`), driven by slimmed `renderKcColabRunner()`.
   - Update `launchKcColabRun()` and `launchSwapColab()` to emit concise toasts and detect popup blockers cleanly.
3. **Collapsible History Accordions (New UI pattern in `films.py`):**
   - `Recent GCS Episodes & Feed Curation`: clickable `<button>` header with title, count badge `(N)`, chevron `▸`/`▾`, `aria-expanded="false"`, `aria-controls="kcEpisodesBody"`. Starts closed on page load and channel switch.
   - `Recent Swap Jobs & In-App Review`: identical accordion header (`aria-expanded="false"`, `aria-controls="swapJobsBody"`) with `#swapRefreshJobsBtn` calling `ev.stopPropagation()` so refresh never toggles collapse.
4. **Episode Human Naming, Thumbnail & Single-Decoder Hover Preview Controller (New JS helper in `films.py`):**
   - `formatEpisodeHumanTitle(ep)`: returns trimmed `ep.title`, else clean first phrase of `ep.description`, else `Untitled — ${fmtDate(ep.created_at || ep.modified_time)}`, else `"Untitled"`. Strictly zero raw `ep_...` slugs.
   - Singleton hover preview controller (`epHoverPreview`): tracks `{ timerId, activeVideo, activeWrap }`; `~150ms` hover-intent debounce on `pointerenter`/`mouseenter`; mounts single `<video muted loop playsinline preload="auto" src="${ep.preview_video_url}">`; detaches/clears `src` & `.load()` on `pointerleave`, switching to another thumbnail, collapsing accordion, channel switch, or `error` event (silent fallback to static poster). Guarantees `<= 1` active decoder while hovering and `0` when idle/collapsed.

### 5.3 Existing Test Audit & Required Adjustments
| Test File | Assertions Affected by FS-034 | Action Required |
| :--- | :--- | :--- |
| [tests/test_batch_architecture_and_ui.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/tests/test_batch_architecture_and_ui.py#L1262-L1266) | Asserts retired Batch Queue studio DOM IDs (`batchQueuePanel`, `kcAddToBatchBtn`, `swapAddToBatchBtn`, `batchOpenColabBtn`, `batchAutorunColabBtn`). Backend `/api/batch/*` HTTP tests (`L1286-L1354`), bundle parity (`L1359-L1424`), and `node --check` (`L1426-L1444`) protect valid contracts. | **Update L1262-L1266** to assert retired Batch Queue UI chrome is absent from `studio_html` while keeping all backend `/api/batch/*` HTTP, bundle parity, and V8 syntax tests untouched. |
| [tests/test_colab_drive_notebook_sync.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/tests/test_colab_drive_notebook_sync.py#L531-L533) | Asserts retired panel Drive Connect button IDs (`kcConnectDriveColabBtn`, `swapConnectDriveColabBtn`, `batchConnectDriveColabBtn`). | **Update L531-L533** to assert the new unified `Connect Google Drive` button/toast hook in `studio_html` while keeping all Drive sync & `DRIVE_AUTH_REQUIRED` backend assertions intact. |
| [tests/test_fs031_per_clip_dialogue_controls.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/tests/test_fs031_per_clip_dialogue_controls.py#L156-L175) | Asserts `"refreshKcDraftHealthBadge"` string exists in rendered studio HTML alongside FS-031 dialogue markers & `node --check`. | **No test edit needed** if `films.py` retains `function refreshKcDraftHealthBadge()` as a null-safe no-op (without the retired `"6-Section Ref2VA · 100% Bijection · 0 Ghost Refs"` text). |
| [tests/test_fs028_visual_styles_and_zero_lora.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/tests/test_fs028_visual_styles_and_zero_lora.py#L1501-L1525) | Asserts working style-mismatch & provenance controls + `node --check`. | **Must stay 100% green untouched.** |
| [tests/test_fs030_visual_retention_controls.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/tests/test_fs030_visual_retention_controls.py#L657-L686) | Asserts working visual retention selectors (`ret-mode-select`, `updateClipRetentionLineInPlaceJS`, `updateSwapRetentionLineInPlaceJS`, `renderKcVoices` check) + `node --check`. | **Must stay 100% green untouched.** |
| [tests/test_fs033_wipe_and_metadata.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261225T000849-652-vd54/tests/test_fs033_wipe_and_metadata.py#L964-L1056) | Asserts metadata inputs (`kcVideo*Input`, `swapVideo*Input`), inline editor hooks (`toggle-edit-meta`, `save-meta`), live `POST /metadata`, and `list_episodes()`. | **Must stay 100% green untouched.** |
| New FS-034 test suite (e.g., `tests/test_fs034_studio_declutter_and_previews.py`) | Needed to verify §5 `{correct required outputs}`: 0 leaked §2.1 strings, JS syntax (`node --check`), `list_episodes()` (`preview_video_url`, `created_at`, `episode.json` pending metadata fallback, zero N+1 binary downloads), plus real-browser verification (Playwright) of collapsed-by-default zero-media-fetch, expand/collapse, human names, `poster_*.jpg`, and `<= 1` hover `<video>` decoder. | **Add in implementation/testing phase.** |

