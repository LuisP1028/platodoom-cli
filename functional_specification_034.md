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
