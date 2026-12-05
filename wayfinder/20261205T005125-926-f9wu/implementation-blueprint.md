# Implementation Blueprint (Auto-Bridged for Run `20261205T005125-926-f9wu`)

## Strict Stage 3 Disjoint File-Ownership Partition (Zero Merge Overlap — MANDATORY)
Before editing any file, every active Stage 3 implementer MUST claim its owned paths on the Stage 3 Blackboard and post/verify shared exported function signatures and JSON payload field names so zero files overlap across worktrees:
- **`architecture-implementer` (Exclusive Owner of SSH Server Mac Backend API, Cloudflare Tunnel Helper & Starter GCS Asset Seeder under `server/**`):** Exclusively owns `server/**` (lightweight Python API reusing `platodoom/person_ortho.py`, `platodoom/gcs_storage.py`, `platodoom/batch_queue.py`, and `platodoom/gemini_compiler.py`: immediate selfie ortho preview/approve into shared GCS `refs/people/`, authoritative `ffprobe` hard `<= 15.0s` video upload cap into `refs/videos/`, hard `<= 9` visual / `<= 3` voice / `<= 15s` Custom Scene cap validation, strictly `1`-character + required target-character Character Swap validation, FIFO queue enqueueing + live job status endpoint, strict GitHub Pages HTTPS CORS, free Cloudflare Tunnel helper/runbook, starter reference character/video GCS seeder) and `requirements.txt`. Must NOT edit any file under `web/**` or `.github/**`.
- **`visual-implementer` (Exclusive Owner of GitHub Pages Static TikTok-Style Website under `web/**` & Deploy Workflow):** Exclusively owns `web/**` (standalone mobile-first vertical video static app realizing the approved Y2K Winamp/Headspace x graffiti-tagged Greco-Roman ruin visual direction anchored by `docs/design_references/platodoom_ui_concept_01.jpg` and canonical `platodoom/assets/platodoom_logo.png`, with zero bundled secrets, sculpted brushed-pewter 3-tab bottom hardware dock `[FEED | + CREATE | CHANNELS]` with raised crimson `+ CREATE` pod, direct GCS `feeds/catalog.json` & `web_*.mp4` streaming that stays 100% playable even if the SSH Server Mac is offline, non-repeating session shuffle on Random Feed, Channel vertical feed with persistent top-left sculpted `Back to Channels` button, synchronized blurred-background uncropped playback for `16:9` videos, zero-sign-in `+ Create` console framed by weathered stone columns with curved CRT ortho preview/retry viewport, recessed phosphor-cyan LCD `X/9` visual & `Y/3` voice counters, simple custom scenario or pre-made channel auto-seed, `9:16` default / `16:9` rocker toggle, starter Character Swap single-select + client-side `<= 15.0s` duration pre-check + required target-character prompt, and live submission status card) and `.github/workflows/deploy-web.yml`. Must NOT edit any file under `server/**` or `platodoom/**`.

## Refined Specification
# Refined Specification (Auto-Bridged for Run `20261205T005125-926-f9wu`)

## Seed Specification (`functional_specification_005.md`)
# Functional Specification 005: Public TikTok-Style Vertical Video Showcase & Creation Website (GitHub Pages + SSH Server Mac API)

**Status:** Approved Requirements — Locked After `/grill-me` & Visual Direction Alignment (`DO NOT CODE YET`)  
**Target Product:** Standalone Public TikTok-Style Vertical Video Web App (GitHub Pages Static Frontend + SSH Server Mac Lightweight Backend over Free HTTPS Cloudflare Tunnel)  
**Approved Visual References:** `docs/design_references/platodoom_ui_concept_01.jpg` (3-screen UI concept mockup) & `platodoom/assets/platodoom_logo.png` (canonical transparent `PLATODOOM` master wordmark)  
**Prerequisite Specifications:** Consumes the shared GCS storage, `9:16`/`16:9` aspect rules, web playback copies, and `feeds/catalog.json` metadata defined in `functional_specification_003.md`, and submits into the automated FIFO Colab batch queues defined in `functional_specification_004.md`  
**Evaluation Taxonomy:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Executive Summary, Hosting Topology & Lean Solo-Dev Mandate

### 1.1 Desired `{functionality}`
Deliver a standalone, public-facing, mobile-first **TikTok-style vertical video web application** completely separate from the localhost `platodoom films` studio, enabling anyone to swipe through generated videos, browse dedicated channels, upload selfies and videos directly into the shared cloud library, and submit new Custom Scene and Character Swap batch jobs.

Specifically, the website MUST provide:
1. **Free, Resilient Three-Part Hosting Topology:**
   - **Static Frontend on GitHub Pages:** Hosts the visual web application free at a public HTTPS URL with **zero embedded secrets** (never bundling Gemini API keys, GCS service-account credentials, or private tokens into static assets).
   - **Lightweight Backend API on the Separate SSH Server Mac (over Free HTTPS Cloudflare Tunnel):** Safely holds the Gemini API key and GCS write credentials on the operator's separate always-on SSH Server Mac, handling immediate Gemini frontal-orthographic selfie processing, authoritative `15.0s` video duration validation, shared GCS uploads, Gemini API prompt compilation (Spec 004), and GCS FIFO queue submissions.
   - **Direct Media Streaming from GCS:** Serves the public feed catalog (`feeds/catalog.json`), poster thumbnails (`poster_*.jpg`), web-optimized videos (`web_*.mp4`), and shared reference thumbnails **directly from the GCS bucket** to viewers' phones and browsers so the SSH Server Mac's home internet upload bandwidth is never choked by video playback—and so video feeds remain **100% browsable and playable even if the SSH Server Mac is temporarily offline or rebooting**.
2. **TikTok-Style Vertical Feed with 3-Tab Bottom Navigation Bar (`[Random Feed | + Create | Channels]`):**
   - **Left Tab (Random Feed):** Full-viewport vertical swipe feed showcasing a randomized, non-repeating sequence of all visible videos across all channels.
   - **Middle Tab (`+ Create`):** Centered creation button opening the unified Selfie Upload, Custom Scene, and Character Swap submission interface.
   - **Right Tab (Channels):** Channel directory where selecting any channel opens a dedicated vertical video feed for that channel with a persistent **"Back to Channels"** button fixed in the **top-left**.
   - **Uncropped Blurred-Background Playback for `16:9` Videos:** Native `9:16` videos play edge-to-edge vertically, while any `16:9` (or landscape) video plays cleanly centered in full frame over a **softly blurred background** of itself.
3. **Full-Featured, Guardrailed `+ Create` Experience:**
   - **Immediate Selfie Ortho Preview & Shared Cloud Storage:** Uploading a selfie runs the Gemini frontal-orthographic pipeline right away, shows a quick **Preview & Retry** confirmation, and saves the approved portrait straight into the shared GCS `refs/people/` pool (immediately visible to both the website and `platodoom films`).
   - **Custom Scene Submissions (`1` Clip · Highest Quality · Hard MiniMax-H3 Caps):** Full shared library picker (`people`, `props`, `weapons`, `vehicles`, `sets`, `voices`, `music`) strictly capped at **9 visual references** and **3 voice references (`<= 15.0s` total)**, simple custom scenario box OR pre-made channel selection (automatically drawing a random Seed Bank scenario behind the scenes), **`9:16` default with `16:9` toggle**, always **`1` clip per upload**, and always rendered at **highest quality (`realism_30step`)**.
   - **Character Swap Submissions (Strictly `1` Character · `<= 15s` Video Cap · Required Target Selection · Highest Quality):** Pre-populated with starter reference characters and starter reference videos, allowing selection or upload of **strictly `1` character reference** and **1 source video (hard `15.0s` max cap on all uploaded videos)**, explicitly prompting the visitor to specify **which character in the video to swap**, and always rendered at **highest quality (`swap_hero_30step`)**.

### 1.2 Explicit Lean Solo-Dev Mandate (Zero Overengineering)
- **No Sign-In or Auth Walls:** Do **not** build user accounts, OAuth sign-in screens, password flows, CAPTCHA/Turnstile walls, billing tiers, or multi-tenant permission systems.
- **No Speed/Quality Pickers on the Website:** Visitors NEVER see Fast/Turbo vs. Realism toggles or multi-clip episode count pickers on the website; website submissions are strictly single-clip (Custom Scenes) or `<= 15s` (Character Swaps) rendered at the highest available quality in automated batches.
- **Strict Separation from `platodoom films`:** This public website is an independent web application and MUST NOT mutate, slow down, or couple to the localhost `platodoom films` server on the developer's workstation.

---

## 2. Visual Identity & Aesthetic Direction (Y2K Media-Deck Hardware × Graffiti-Tagged Greco-Roman Ruins)

### 2.1 Approved Visual Reference Anchor
The visual identity of the website MUST faithfully realize the approved 3-screen aesthetic mockup stored at **`docs/design_references/platodoom_ui_concept_01.jpg`** alongside the canonical transparent dark-maroon organic **`PLATODOOM`** wordmark packaged at **`platodoom/assets/platodoom_logo.png`**.
- **Anti-Generic Mandate:** The site MUST NOT look like a flat generic social app, minimalist SaaS dashboard, or plain utility card UI. Every primary navigation deck, console housing, toggle, readout strip, and channel cartridge MUST embody a cohesive, tangible skin.
- **Canonical Logo Fidelity:** Wherever the `PLATODOOM` wordmark appears (Channels pediment header, splash/loading state, or subtle branding), the site MUST display the real canonical `platodoom/assets/platodoom_logo.png` asset with subtle phosphor CRT rim illumination—never distorted or replaced with generic fallback text.

### 2.2 Core Aesthetic Fusion Pillars
1. **Y2K Media-Player Hardware Skins (*Winamp* & *Windows Media Player `Headspace`*):**
   - **Sculpted Organic-Industrial Chrome:** Asymmetrical curved brushed-pewter and weathered titanium housings with beveled edges, riveted metallic corners, recessed seams, and physical raised/depressed button depth (clearly showing pressed-in active states).
   - **Tactile Deck Controls & Rocker Switches:** Chunky hardware rocker switches, circular brushed-metal action pods, and glowing indicator LEDs (phosphor cyan for active/approve states, arterial `PLATODOOM` crimson/maroon for create/submit/retry actions).
   - **Recessed Dark LCD Telemetry Displays:** Sunken dark glass readout slits illuminated with crisp pale phosphor-cyan condensed/pixel-tech telemetry (e.g., `CH: KNIGHTCORE // SCENE // 9:16`, `VISUAL REFS [03/09]  VOICES [0/3]  30-STEP HQ`, `QUEUE POS #04`).
2. **Nocturnal Graffiti-Tagged Greco-Roman Ruins (`PLATODOOM` World):**
   - **Palette & Atmospheric Lighting:** Deep moonlit forest-abyss slate-teal shadows (`#070D10`–`#0D181C`), cold pale cyan moonlight mist (`#172C33`–`#3A6470`), weathered cracked marble and granite stone (`#3E4C4E`, `#6B7B78`, `#9BA8A2`) veined with damp olive moss patina (`#4B5F35`), cut sharply by raw underground street graffiti accents—arterial `PLATODOOM` maroon/crimson (`#6E0F1A` / `#9E1B2A`), spray-paint red (`#C92832`), electric cobalt tag-blue (`#2658B8`), charcoal outlines, and luminous phosphor cyan (`#7BD8E6`) LCD readouts.
   - **Architectural & Vandalism Motifs:** Cracked fluted Greco-Roman column rails, fractured carved temple pediments, subtle creeping moss crevices, and raw aerosol graffiti tags/drips layered across the weathered stone headers, column edges, and metallic dock bevels—contrasting timeless ruined classical stone with gritty underground Y2K hardware.

### 2.3 Screen-by-Screen Aesthetic & Readability Contract
- **Persistent Bottom Hardware Dock (`[FEED | + CREATE | CHANNELS]`):**
  - Sculpted asymmetrical Y2K Winamp/`Headspace` brushed-pewter hardware dock anchored cleanly across the bottom of all primary views, featuring beveled `FEED` (left) and `CHANNELS` (right) deck buttons with glowing cyan active LEDs flanking a prominent raised dark-maroon/crimson illuminated **`+ CREATE`** centerpiece pod, accented with weathered bevels and subtle crimson graffiti tagging.
- **Vertical Video Feeds (`Random Feed` & `Channel Feed`):**
  - **Video Stays Unobstructed:** Playing footage takes center stage; do NOT place an oversized logo blocking the top third of active feed videos (keep feed-top branding absent or compact/unobtrusive so `9:16` and `16:9` frames breathe cleanly).
  - **Compact Y2K HUD Overlay:** Lower-left sunken dark LCD telemetry strip displaying channel badge, video kind, aspect ratio, and short title/tags in crisp phosphor-cyan lettering; lower-right circular brushed-pewter `MUTE` and `SHARE` hardware buttons; top-left sculpted brushed-pewter/stone **`BACK TO CHANNELS`** hardware tab inside Channel feeds.
  - **Desktop Outer Theater Frame:** On wide desktop viewports where the vertical mobile-aspect stage sits centered, the flanking outer backdrop renders the nocturnal misty moonlit ruined-temple forest atmosphere bordered by subtle weathered stone pillars—turning desktop viewing into a cohesive Y2K temple media deck rather than flat empty black margins.
- **`+ Create` Creation Deck Console:**
  - Framed cleanly between cracked moss-veined fluted Greco-Roman column rails and a graffiti-tagged weathered stone pediment top bar.
  - Chunky brushed-pewter Y2K hardware rocker switches for **`CUSTOM SCENE` / `CHARACTER SWAP`** and **`9:16` / `16:9`** aspect selection.
  - Immediate Selfie Ortho preview rendered inside a **recessed curved CRT monitor viewport** showing the photorealistic full-color frontal-ortho portrait above tactile beveled **`APPROVE`** (glowing cyan) and **`RETRY`** (glowing crimson) hardware buttons.
  - Recessed glowing phosphor-cyan LCD status/cap strip (`VISUAL REFS [X/9]  VOICES [Y/3]  30-STEP HQ`, or `CHAR [1/1]  MAX 15.0S  30-STEP HQ` for Character Swap), riveted metal/stone reference picker slots, dark recessed text input wells for scenario / target-character prompts, and an illuminated dark-maroon/crimson **`SUBMIT TO QUEUE`** hardware button.
- **`Channels` Directory:**
  - Cracked carved Greco-Roman pediment header cradling the canonical `platodoom_logo.png` wordmark backlit by misty cyan moonlight and edged with subtle crimson/cobalt graffiti accents.
  - Channel entries styled as collectible Y2K weathered brushed-pewter **media-cartridge cards** with metallic corner rivets, vertical glowing cyan status bars, recessed dark video poster viewports, clear uppercase carved/architectural channel titles, video counts, and weathered column framing with restrained graffiti drips along the stone borders.
- **Typography, Contrast & Mobile Performance Guardrails:**
  - **Type Hierarchy:** Crisp architectural/classical uppercase headers paired with clean condensed Y2K pixel/monospace LCD readouts and restrained visual graffiti accents—every interactive label, input, and LCD readout MUST maintain clear legibility (`>= WCAG AA` contrast) over dark stone/metal surfaces.
  - **Smooth 60 fps Performance:** All visual materiality (bevels, stone patina, graffiti overlays, mist backdrop, CRT viewport frame) MUST rely on lightweight optimized visual assets and GPU-friendly compositing—never heavy real-time WebGL shaders or bloated uncompressed textures that compromise mobile `60 fps` swipe fluidity or exceed the `<= 2.0 s` initial load budget.

---

## 3. Navigation, Feed Discovery & Vertical Video Player Behavior

### 3.1 Persistent 3-Tab Bottom Navigation Bar
Every primary view anchors a clean, thumb-friendly **Bottom Navigation Bar** containing exactly three controls in left-to-right order:
1. **Left Tab — Random Feed:** Primary landing view on initial page load.
2. **Middle Tab — `+ Create`:** Visually prominent center button positioned strictly between the left and right tabs; opens the creation workspace.
3. **Right Tab — Channels:** Opens the Channels directory page.

### 3.2 Left Tab — Randomized Vertical Video Feed
- **Feed Sourcing & Metadata Filtering:** Loads `feeds/catalog.json` directly from GCS and filters strictly to visible entries (`hidden == false`).
- **Non-Repeating Session Shuffle:** Randomizes playback order across all eligible videos from all channels so a viewer does not encounter duplicate videos within the same session until every visible video has been shown (at which point a fresh reshuffle cycles cleanly without consecutive repeats across the boundary).
- **Vertical Snap-Scroll Playback:** Full-viewport vertical paging (`1` video per screen) supporting touch vertical swipe on mobile and scroll wheel / Up-Down arrow keys on desktop (centered in a clean vertical theater viewport on wide desktop screens).
- **Compact Non-Intrusive Metadata Overlay:** Displays lightweight video metadata cleanly over the bottom-left/edge without obstructing the action: channel badge (tappable to jump into that channel's feed), short title/premise snippet, video kind badge (`Scene` / `Swap`), optional lightweight tags, and quick mute/unmute & copy-link controls.

### 3.3 Right Tab — Channels Directory & Channel Vertical Feed
- **Channels Directory View:** Lists every active channel present in GCS (`knightcore`, `character-swap`, and any custom channels created in `platodoom films`) with each channel's display title, brief description/vibe, visible video count, and a representative poster preview thumbnail.
- **Selecting a Channel:** Tapping any channel card transitions immediately into a full-viewport **Channel Vertical Video Feed** displaying strictly the visible (`hidden == false`) videos belonging to that channel (ordered newest-first by default, supporting smooth vertical swipe navigation).
- **Top-Left "Back to Channels" Control:** While inside a Channel Vertical Video Feed, a clearly visible, persistent **"Back to Channels"** button MUST remain fixed at the **top-left** of the viewport; tapping it cleanly pauses the active channel video and returns the user to the Channels directory.

### 3.4 Vertical Video Player & `16:9` Blurred-Background Treatment
- **Native `9:16` Portrait Videos:** Fill the vertical stage smoothly with crisp aspect preservation.
- **Mandatory `16:9` (and Landscape) Blurred-Background Framing:** Whenever the active feed item has a `16:9` (or wider-than-tall) aspect ratio, the player MUST render the full uncropped video centered cleanly on screen **over a softly blurred, full-bleed background layer derived from the video itself**—never brutally center-cropping the sides of a `16:9` scene and never leaving harsh plain letterbox bars.
- **Instant Playback & Mobile Browser Reliability:**
  - Streams `web_<id>.mp4` directly from GCS with `poster_<id>.jpg` displayed instantaneously before the first decoded video frame appears.
  - Plays inline (`playsinline`, never forcing fullscreen takeover on iOS Safari), loops smoothly on completion, supports tap-to-pause/resume, and handles browser autoplay rules cleanly (starting muted on initial load if required by the browser, persisting the user's unmuted preference across subsequent swiped videos once unmuted).
  - Keeps only the immediate neighborhood of videos active/preloaded (previous, active, next) and pauses/releases off-screen videos so mobile browsers never exhaust memory during long swipe sessions.

---

## 4. Middle `+ Create` Tab — Selfie Upload, Custom Scene & Character Swap Flows

Opening the middle **`+ Create`** tab presents a clean, mobile-friendly creation workspace with a clear mode selector: **Custom Scene** vs. **Character Swap** (plus shared inline selfie upload usable by both).

### 4.1 Immediate Selfie Upload & Gemini Frontal-Ortho Preview/Retry
Whenever a visitor uploads a selfie (in either Custom Scene or Character Swap mode):
1. **Supported Input & Client Check:** Accepts PNG, JPEG, or WebP up to `25 MiB` (supporting both mobile camera/photo roll and desktop file picker).
2. **Immediate Ortho Execution:** Uploads the photo to the SSH Server Mac backend, which runs the exact same Gemini frontal-orthographic normalization pipeline used in `platodoom films` (producing a sharp, full-color, head-to-toe `1024×1024` white-background frontal portrait validated by single-person topology, framing, and full-color chroma gates).
3. **Interactive Preview & Confirm Step:** Displays the generated frontal-ortho portrait clearly to the visitor with two explicit choices:
   - **Approve & Use:** Persists the normalized portrait directly into the shared GCS `refs/people/` library (making it immediately available in the website's library picker AND in `platodoom films` on the developer's Mac) and automatically selects it for the visitor's active submission.
   - **Retry / Upload Different Photo:** Discards the unapproved staged preview (leaving `refs/people/` untouched) and lets the visitor re-run ortho or pick a clearer photo.

### 4.2 Custom Scene Creation Flow (`1` Clip · Highest Quality · Full Library Picker with Hard Caps)
1. **Channel Selection:** Visitor selects a pre-made channel (e.g., `knightcore` or any Ref2VA channel from GCS).
2. **Full Shared Library Picker with Strict MiniMax-H3 Reference Caps:**
   - Exposes all shared GCS reference categories cleanly (organized into compact tabs/sections so mobile screens stay uncluttered while giving full access):
     - **People** (including the visitor's just-approved ortho selfie + all shared portraits in `refs/people/`).
     - **Props, Weapons & Vehicles** (`refs/assets/{props,weapons,vehicles}/`).
     - **Sets / Locations** (`channels/<channel_id>/sets/`).
     - **Voices** (`refs/voices/`, with quick inline audio preview and duration badge).
     - **Music Bed** (`channels/<channel_id>/music/`, optional single track selection with quick audio preview).
   - **Mandatory Reference Context Caps (Enforced in Both UI and SSH Server Mac Backend):**
     - **Visual References (`people` + `props`/`weapons`/`vehicles` + `sets`):** Minimum **`1`**, hard maximum **`9`** per submission. Displays an always-visible live counter (`Visual Refs: X / 9`), disables additional selections once `9` is reached with clear feedback, and rejects `> 9` server-side (`HTTP 400`).
     - **Voice References (`voices`):** Hard maximum **`3`** voices AND **`<= 15.0s`** combined audio duration (`+0.25s` tolerance). Displays a live counter (`Voices: Y / 3`) and rejects violations server-side (`HTTP 400`).
     - **Combined Mixed References (`visual + voice`):** Hard maximum **`12`**.
3. **Scenario Input (Custom Scenario Box OR Pre-Made Channel Auto-Seed):**
   - Presents a **simple plain-English scenario text box** where the visitor can describe what happens in their custom scene.
   - **Pre-Made Channel Option (Zero Extra Choices):** If the visitor selects a pre-made channel and leaves the custom scenario box blank (or taps the simple "Surprise Me with Channel Preset" option), the system accepts the submission with zero extra scenario menus and automatically draws a random enabled scenario from that channel's Seed Bank behind the scenes during compilation (Spec 004).
4. **Aspect Ratio Toggle (`9:16` Default / `16:9` Option):**
   - Defaults to **`9:16` Vertical (`768×1344`)** with a clear toggle to switch to **`16:9` Landscape (`1344×768`)**.
5. **Fixed Single-Clip & Highest-Quality Invariants:**
   - Every website Custom Scene submission generates **strictly `1` clip (~5 seconds)** and is permanently locked to the **highest quality render profile (`realism_30step`)**. Neither a multi-clip count selector nor a Fast/Turbo quality toggle is exposed.

### 4.3 Character Swap Creation Flow (Strictly `1` Character · `<= 15s` Video Cap · Required Target Prompt · Highest Quality)
1. **Included Starter Content:** The shared GCS library MUST include a curated starter set of ready-to-use **reference characters** and **reference videos** (`<= 15s`) so any visitor can immediately try Character Swap on their first visit without having to supply both files from scratch.
2. **Step A — Reference Character (Strictly `1` Character at a Time):**
   - Visitor selects **exactly `1`** character from the starter/shared `refs/people/` library **OR** uploads a selfie through the immediate Gemini ortho preview/retry flow (Section 4.1).
   - **Hard Single-Character Invariant:** Selecting a different character atomically replaces the currently selected one (single-select behavior—never allowing 2+ characters to be attached). The SSH Server Mac backend MUST reject any Character Swap submission with `!= 1` character reference (`HTTP 400`).
3. **Step B — Source Video (Hard `15.0`-Second Upload Cap):**
   - Visitor selects **exactly `1`** video from the starter/shared `refs/videos/` library (playable inline preview with duration badge) **OR** uploads their own video file (`.mp4` or `.mov`) directly from their phone or computer into shared GCS `refs/videos/`.
   - **Mandatory `15.0`-Second Cap on ALL Uploaded Videos:**
     - **Client-Side Pre-Check:** The browser immediately inspects the chosen video's duration BEFORE uploading; any video longer than **`15.0` seconds** is rejected immediately with a clear plain-English message (`"Videos must be 15 seconds or shorter — this clip is X.Xs"`) so the user never wastes time uploading an oversized file.
     - **Authoritative Server-Side Verification:** The SSH Server Mac backend independently validates every uploaded video's real media duration via media probe (`ffprobe`) before accepting it into GCS or enqueueing a swap job, rejecting any video `> 15.0s` (with tight `<= 0.1s` container rounding tolerance) with `HTTP 400` so the cap can never be bypassed.
4. **Step C — Required Target Character Specification (Who to Swap):**
   - The visitor MUST be explicitly prompted to specify **which character in the video should be swapped** (e.g., *"Which person in the video should be replaced? e.g. 'man in red hoodie on the left' or 'the person dancing'"*).
   - Required non-empty input before Submit is enabled (starter reference videos MAY supply an editable default description while still displaying the prompt clearly so the user confirms or modifies it; user-uploaded videos MUST require the user to specify the target character explicitly).
   - Passed directly into `sam_config.target_description` for automated SAM 3.1 masking during FIFO batch rendering (Spec 004).
5. **Fixed Highest-Quality Invariant:**
   - Every website Character Swap submission is permanently locked to the **highest quality swap profile (`swap_hero_30step`)** and automated `full_swap` execution—no speed/quality toggle or SAM technical slider clutter exposed.

### 4.4 Submission Confirmation & Live Queue Status
- Clicking **Submit** sends the validated payload to the SSH Server Mac backend, which persists the job into the appropriate GCS FIFO queue (`queue/episodes/` or `queue/swap/`), triggers Gemini API prompt compilation (Spec 004), and immediately returns a clean job ID and queue position.
- Displays a clear confirmation screen with live polling status (`Queued — #N in line` → `Preparing Prompt` → `Rendering in Batch` → `Live in Feed!`), plus a direct **"Watch Video"** button once `COMPLETED` and a **"Create Another"** button.

---

## 5. Operational & Performance Budgets

| Operation / Resource | Mandatory Budget / Envelope | Physical & Architectural Basis |
|---|---|---|
| **Static Website Initial Load (GitHub Pages)** | `<= 2.0 s` First Contentful Paint on 4G mobile | Lightweight static bundle served globally from GitHub Pages CDN with zero server-side rendering latency. |
| **Feed Catalog Fetch (`feeds/catalog.json`)** | `<= 500 ms` directly from GCS | Single compact JSON read (`<= 256 KiB` for up to 500 videos); zero dependency on the SSH Server Mac for browsing feeds. |
| **Vertical Video Time-to-First-Frame** | `<= 1.5 s` from GCS web proxy (`poster_*.jpg` visible in `<= 250 ms`) | Streams compact faststart `web_*.mp4` (~`1–6 MiB`) directly from GCS via HTTP byte-range `206` instead of archival `CRF 14` masters or Mac upload bandwidth. |
| **Mobile Feed Memory & Scroll Fluidity** | `60 fps` vertical snap-scrolling; strictly `<= 3` active `<video>` decoders mounted at once | Prevents mobile Safari/Chrome tab crashes during long swipe sessions. |
| **Immediate Selfie Ortho Roundtrip** | Target `<= 12 s`, hard timeout `<= 45 s` (end-to-end upload → Gemini ortho → preview) | Matches `person_ortho` Gemini generation envelope + upload; fails fast on Gemini auth/billing errors (`401`/`402`/`403`). |
| **Client-Side `15s` Video Cap Check** | `<= 500 ms` local browser duration probe before network upload starts | Prevents wasted mobile upload bandwidth on rejected `> 15s` clips. |
| **Server-Side Media Probe & Upload Hygiene** | `<= 1.5 s` probe; `<= 16 MiB` steady-state RAM buffer per upload; guaranteed `0o600` temp-file cleanup | Protects the SSH Server Mac from heap spikes or leaked temp files during concurrent uploads. |
| **Zero Secret Exposure in GitHub Pages Build** | `0` API keys, private keys, or GCP credentials anywhere in static output | Enforced strictly via architecture (all privileged operations route through the SSH Server Mac HTTPS tunnel). |

---

## 6. Edge Cases, Validation Rules & Deterministic Failure Modes

Every invalid input, network interruption, or browser quirk MUST surface clear, plain-English feedback and fail cleanly—never freezing the UI, silently dropping caps, or leaking credentials.

- **SSH Server Mac or Cloudflare Tunnel Temporarily Offline:**
  - **Browsing Resilience:** Both the **Random Feed** (left tab) and **Channels** (right tab) MUST continue loading and playing videos normally straight from GCS without errors!
  - **Creation Fail-Fast:** Opening **`+ Create`** checks backend health cleanly and displays a clear banner (*"Creation server is temporarily offline—video browsing still works; please try again shortly"*) rather than hanging indefinitely or showing cryptic network stack traces.
- **Empty Feed or Channel with Zero Videos:** Displays a clean empty-state screen with a direct button jumping to **`+ Create`** rather than a blank black screen or console error.
- **Invalid / Oversized Media Uploads:**
  - Videos `> 15.0s`, zero-byte files, corrupt/unplayable containers, or unsupported formats are rejected with explicit plain-English guidance both client-side and server-side (`HTTP 400`).
  - Images `> 25 MiB`, corrupt files, or unsupported formats are rejected cleanly before calling Gemini.
- **Gemini Ortho Quality/Topology Rejection:** If Gemini produces an unusable ortho candidate (e.g. multiple people or cropped head) or encounters a transient error, surface a clear plain-English retry prompt preserving the rest of the visitor's `+ Create` form state.
- **MiniMax-H3 Context Cap Enforcement:**
  - Custom Scene: `0` visual refs, `> 9` visual refs, `> 3` voice refs, `> 15.0s` combined voice duration, or `> 12` combined refs MUST be prevented in UI and rejected with `HTTP 400` on the SSH Server Mac backend.
  - Character Swap: `0` or `> 1` characters, missing source video, `> 15.0s` source video, or empty/whitespace-only target-character description MUST be prevented in UI and rejected with `HTTP 400` on the backend.
- **Mixed Aspect Ratios in Continuous Swipe Feed:** Swiping rapidly back and forth between native `9:16` vertical videos and `16:9` landscape videos MUST transition smoothly with the blurred-background layer accurately synchronized to each `16:9` video and completely absent on `9:16` videos (no stuck background frames leaking between adjacent videos).
- **Hidden / Deleted Videos Mid-Session:** If the operator hides or deletes a video in `platodoom films`, refreshed feed sessions immediately omit it; if a stale session encounters a `404` on a deleted video URL, the feed smoothly skips to the next valid video rather than stranding the viewer on a broken player.
- **CORS & HTTPS Tunnel Hygiene:** The SSH Server Mac backend MUST configure explicit HTTPS CORS strictly permitting the deployed GitHub Pages origin (plus localhost development), rejecting malformed cross-origin preflights cleanly.

---

## 7. Verification & `{correct required outputs}` Acceptance Matrix

Implementation is `{sufficient}` ONLY when ALL criteria below are verified end-to-end against live runtime reality (deployed/served static frontend communicating over HTTPS with the real SSH Server Mac backend, real Gemini ortho & prompt compilation, real GCS bucket in project `986841091516`, and real mobile + desktop browser testing—zero mocked APIs or fake video feeds):

1. **Visual Identity & Aesthetic Fidelity (`{correctness}` & `{correct required outputs}`):**
   - Live browser screenshots captured across mobile (`390×844`) and desktop (`1440×900`) viewports on all three tabs (`Random Feed`, `+ Create`, `Channels`) and inside a Channel feed confirm cohesive execution of the approved Y2K Winamp/`Headspace` × graffiti-tagged Greco-Roman ruin identity anchored by `docs/design_references/platodoom_ui_concept_01.jpg`: sculpted brushed-pewter bottom hardware dock with raised crimson `+ CREATE` pod, recessed phosphor-cyan LCD readouts, weathered stone/column framing with restrained crimson/cobalt graffiti accents, curved CRT ortho preview viewport, riveted media-cartridge channel cards, desktop misty temple theater backdrop, authentic rendering of canonical `platodoom/assets/platodoom_logo.png`, unobstructed video playback, readable high-contrast labels, and `60 fps` swipe responsiveness.
2. **Navigation, Random Feed & Channel Feeds (`{functionality}` & `{correctness}`):**
   - Bottom navigation bar displays `[Random Feed | + Create | Channels]` cleanly across mobile (`390×844` class) and desktop viewports with zero sign-in prompts.
   - Left tab (**Random Feed**) plays a shuffled sequence of visible GCS videos with zero repeats within a full pass over the catalog and strictly excludes any video marked `hidden: true` in `platodoom films`.
   - Right tab (**Channels**) lists active channels; selecting a channel opens that channel's dedicated vertical video feed with a working top-left **"Back to Channels"** button returning to the Channels directory.
   - Native `9:16` videos play edge-to-edge while `16:9` videos render centered in full uncropped view over a smoothly synchronized **blurred background** of the video itself.
3. **Resilience & Security Hygiene (`{correct required outputs}`):**
   - Inspecting the compiled GitHub Pages static bundle confirms **zero** Gemini API keys, GCS credentials, or private tokens anywhere in client assets.
   - Stopping the SSH Server Mac backend confirms both Random Feed and Channels tabs continue streaming videos smoothly straight from GCS while `+ Create` displays a clean offline notice.
4. **Shared Selfie Upload + Immediate Gemini Ortho (`{functionality}`):**
   - Uploading a raw selfie in `+ Create` invokes Gemini frontal-ortho immediately on the SSH Server Mac, displays the normalized photorealistic portrait inside the curved CRT preview viewport, allows retrying cleanly, and upon **Approve & Use** writes the portrait directly into `gs://<bucket>/refs/people/` where it immediately appears in BOTH the website picker and `platodoom films`.
5. **Custom Scene Submission & Hard MiniMax-H3 Caps (`{correctness}`):**
   - Submitting a Custom Scene with a custom scenario and submitting a second Custom Scene with a pre-made channel (blank scenario → automatic random Seed Bank draw) both compile cleanly on the SSH Server Mac via Gemini API into `1`-clip `realism_30step` manifests honoring the chosen `9:16` (default) or `16:9` aspect ratio and appear in `queue/episodes/` for Spec 004 batch draining.
   - UI disables further picks and backend returns `HTTP 400` when attempting `> 9` visual refs, `> 3` voice refs, or `> 15.0s` combined voice duration.
6. **Character Swap Submission, Single-Character Cap, `15s` Cap & Target Prompt (`{correctness}`):**
   - Starter reference characters and starter reference videos appear cleanly on first visit.
   - Character picker strictly enforces `1` character at a time (UI single-select + `HTTP 400` server check for `!= 1`).
   - Uploading a `16s`–`20s` test video is blocked client-side in `< 500 ms` AND rejected with `HTTP 400` when sent directly to the SSH Server Mac backend; uploading a valid `<= 15.0s` clip succeeds into shared `gs://<bucket>/refs/videos/`.
   - Submitting without specifying which character in the video to swap is blocked in UI and rejected with `HTTP 400` server-side; submitting with a target description enqueues a valid `swap_hero_30step` job into `queue/swap/` with `sam_config.target_description` populated accurately.
7. **End-to-End Closed Loop (`{functionality}` under Runtime Reality, `{errors}` = zero):**
   - A selfie + Custom Scene submission and a Character Swap submission created on the public GitHub Pages frontend drain through the Spec 004 Colab FIFO batch workers and automatically appear playable (with fast `web_*.mp4` playback, non-black `poster_*.jpg`, blurred background if `16:9`, and metadata tags) inside both the Random Feed and their respective Channel feeds with zero `{errors}`.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 005

**Branch:** `agent/codebase-mapper-20261205T005125-926-f9wu`  
**Run ID:** `20261205T005125-926-f9wu`  
**Target Spec:** `functional_specification_005.md` (Public TikTok-Style Vertical Video Showcase & Creation Website: GitHub Pages Static Frontend + SSH Server Mac Lightweight Backend over HTTPS Cloudflare Tunnel + Direct GCS Streaming)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).

---

## 1. Current Project Shape & Entry Points

### 1.1 Existing Repository Layout
- **Python Backend & Libraries (`platodoom/`):**
  - `platodoom/cli.py`: Main CLI entrypoint (`main()`, `build_arg_parser()`), dispatching `films`, `batch`/`batch-run`, `standby`, `watchdog`, etc.
  - `platodoom/gcs_storage.py`: `{GCS Single Source of Truth}` client (`FilmsGCSStore`), bucket initialization & CORS setup, atomic CAS JSON updates, streaming uploads/downloads, and `{Web Delivery Packaging}` (`package_rendered_video_for_web`, `curate_catalog_video`).
  - `platodoom/channels.py`: Channel & reference library management (`ChannelGCSStore`), miniMax-H3 cap validation (`validate_clip_reference_caps`), aspect ratio resolution (`resolve_aspect_ratio_dimensions`), Seed Bank & prompt formatting.
  - `platodoom/person_ortho.py`: Gemini frontal-orthographic selfie pipeline (`synthesize_frontal_person_ortho`, `validate_input_image_bytes`, `GeminiImageGovernor`).
  - `platodoom/character_swap.py`: Character Swap validation & prompt compilation (`inspect_video_file_with_ffprobe`, `normalize_sam_config`, `validate_swap_job_manifest`, `resolve_character_swap_profile`).
  - `platodoom/batch_queue.py`: GCS sharded FIFO batch queue (`BatchQueueStore`, `enqueue_website_submission_job`, `list_batch_queue_jobs`, `resolve_batch_job_location`).
  - `platodoom/gemini_compiler.py`: Spec 004/005 Gemini API submission compiler (`compile_website_custom_scene_submission`, `compile_website_swap_submission`, `select_website_auto_seed_and_costar`, `sweep_pending_compile_jobs`, `_bridge_raw_submissions_to_pending_queue`).
  - `platodoom/batch_orchestrator.py` & `scripts/batch_cron_orchestrator.py`: SSH Server Mac cron orchestrator that sweeps `PENDING_COMPILE` website jobs and conditionally launches Colab FIFO batch notebooks (`MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`).
  - `platodoom/films.py`: Localhost-only `platodoom films` Studio HTTP server (`_QuietThreadingHTTPServer` on `127.0.0.1`). **Per Spec 005 §1.2, the public website & SSH Server Mac API MUST NOT couple to or mutate `platodoom/films.py`.**
- **Canonical Visual & Brand Assets:**
  - `docs/design_references/platodoom_ui_concept_01.jpg` (831 KiB): Approved 3-screen Y2K media-deck × graffiti-tagged Greco-Roman ruins UI concept mockup.
  - `platodoom/assets/platodoom_logo.png` (233 KiB): Canonical transparent `PLATODOOM` master wordmark (also synced to GCS `studio_assets/platodoom_logo.png` by `FilmsGCSStore.initialize_bucket_backbone`).
- **Channel Aesthetics:**
  - `channels/knightcore/aesthetics.md`: Built-in `knightcore` channel aesthetic definition.
- **Missing Components (Greenfield for Spec 005):**
  - **No static web frontend exists** (zero `.html`, `.css`, `.js`/`.ts` web app files or `.github/workflows/` GitHub Pages deployment workflow).
  - **No public SSH Server Mac HTTP API server exists** (no CORS-enabled public API server module or `platodoom web-api` / `scripts/web_api_server.py` entrypoint for Cloudflare Tunnel exposure).

---

## 2. End-to-End Dataflow & Storage

### 2.1 `{GCS Single Source of Truth}` (`gs://<bucket>/` in GCP Project `986841091516`)
- **Public Feed Catalog:** `feeds/catalog.json` (`CATALOG_OBJECT_PATH`)
  - Written atomically via `gcs.cas_update_json` by `package_rendered_video_for_web()` and `curate_catalog_video()`.
  - Schema: `{ schema_version: 1, updated_at, channels: { <cid>: { channel_id, display_title, video_count, total_video_count } }, entries: [ ... ] }`.
  - Each entry contains: `video_id`, `channel_id`, `channel_title`, `video_kind` (`"scene"` | `"swap"`), `source` (`"studio"` | `"website"`), `aspect_ratio` (`"9:16"` | `"16:9"`), `width`, `height`, `duration_sec`, `fps`, `watermarked`, `title`, `tags`, `hidden` (bool), `created_at`, `updated_at`, `web_video_path`, `poster_path`, `master_video_path`, `watermarked_video_path`, `meta_path`.
  - Direct GCS public URL pattern: `https://storage.googleapis.com/<bucket>/<object_path>` (`GCS_PUBLIC_HOST` in `platodoom/gcs_storage.py`).
  - Bucket CORS: `FilmsGCSStore.initialize_bucket_backbone()` configures `origin: ["*"]`, `method: ["GET", "HEAD", "OPTIONS"]`, `responseHeader: ["Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "ETag", "Cache-Control", "Range", "If-Range"]`.
- **Shared Reference Pools:**
  - `refs/people/`: Approved frontal-ortho portraits (`1024×1024` `#FFFFFF` RGB PNG).
  - `refs/assets/{props,weapons,vehicles}/`: Shared props, weapons, and vehicles.
  - `refs/voices/`: Shared voice audio clips (`<= 15.0s` total per clip).
  - `refs/videos/`: Shared Character Swap source videos (`<= 15.0s` for website uploads).
  - `channels/<cid>/sets/` & `channels/<cid>/music/`: Per-channel sets and music beds.
  - `channels/<cid>/channel.json`: Channel manifest including `display_title`, `channel_kind`, `aspect_ratio`, `seed_bank`, etc.
- **Submission & FIFO Batch Queues:**
  - `submissions/`: Optional raw staging prefix (`_bridge_raw_submissions_to_pending_queue`).
  - `queue/episodes/<batch_job_id>.json` & `queue/swap/<batch_job_id>.json`: Live FIFO batch job records.
  - State progression: `PENDING_COMPILE` (created by `enqueue_website_submission_job`) → `QUEUED` (after `compile_website_*` + `transition_compiled_job_to_queued`) → `CLAIMED` / `RUNNING` (Colab batch drainer) → `COMPLETED` (triggers `package_rendered_video_for_web`, updating `feeds/catalog.json`).

### 2.2 Intended Spec 005 Runtime Dataflow
1. **Feed Browsing (Zero SSH Server Mac Dependency):**
   - GitHub Pages static app fetches `https://storage.googleapis.com/<bucket>/feeds/catalog.json`, filters `hidden == false`, shuffles without repeats for **Random Feed**, groups by `channel_id` for **Channels**, and streams `web_*.mp4` + `poster_*.jpg` directly from GCS (`9:16` full-bleed or `16:9` centered over synchronized blurred background).
2. **Selfie Ortho Preview & Approval (`+ Create` → SSH Server Mac API → GCS):**
   - Browser uploads selfie (`PNG`/`JPEG`/`WebP`, `<= 25 MiB`) to SSH Server Mac API (`POST /api/web/ortho/preview`).
   - Backend calls `synthesize_frontal_person_ortho(...)` and returns temporary preview image/ID (without writing to `refs/people/`).
   - On **Approve & Use** (`POST /api/web/ortho/approve`), backend writes the `1024×1024` PNG to `gs://<bucket>/refs/people/<name>.png` and returns the GCS object metadata + `public_url`.
   - On **Retry** (`POST /api/web/ortho/cancel`), backend discards the staged temp preview.
3. **Custom Scene & Character Swap Submission (`+ Create` → SSH Server Mac API → GCS FIFO Queue):**
   - Browser fetches shared library & channel list from SSH Server Mac API (`GET /api/web/library` / `GET /api/web/channels`, or directly from GCS if public) with `public_url` for thumbnails/audio/video previews.
   - For Character Swap video upload (`POST /api/web/upload/video`): browser pre-checks `duration <= 15.0s` locally (`<= 500 ms`); backend streams upload to a `0o600` temp file (`<= 16 MiB` buffer), runs `inspect_video_file_with_ffprobe(...)`, rejects `> 15.0s` (`+ 0.1s` tolerance) with `HTTP 400`, and uploads valid clips to `gs://<bucket>/refs/videos/`.
   - On **Submit** (`POST /api/web/submit/scene` or `POST /api/web/submit/swap`): backend validates all MiniMax-H3 caps (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined) or Swap invariants (`== 1` character, `1` video `<= 15.0s`, non-empty `target_description`), enqueues `PENDING_COMPILE` via `enqueue_website_submission_job(...)`, invokes `compile_website_custom_scene_submission(...)` / `compile_website_swap_submission(...)` + `transition_compiled_job_to_queued(...)` (or falls back to `sweep_pending_compile_jobs` if async), and returns `batch_job_id` + queue position.
   - Browser polls `GET /api/web/jobs/<batch_job_id>` for live status (`Queued — #N in line` → `Preparing Prompt` → `Rendering in Batch` → `Live in Feed!`) and links to watch the newly published video once `COMPLETED`.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Signature | Purpose & Return Contract |
|---|---|---|
| `platodoom/gcs_storage.py` | `resolve_gcs_runtime_config(config=None, env=None) -> Dict[str, Any]` | Resolves GCS bucket (`bucket`), project (`986841091516`), and credentials path. |
| `platodoom/gcs_storage.py` | `FilmsGCSStore(bucket=..., project_id=..., credentials_path=...)` | Thread-safe GCS REST client: `head_object`, `list_objects`, `get_bytes`, `get_json`, `put_bytes`, `put_file_streaming`, `put_json`, `cas_update_json`. |
| `platodoom/gcs_storage.py` | `GCS_PUBLIC_HOST`, `CATALOG_OBJECT_PATH`, `STUDIO_LOGO_OBJECT_PATH`, `encode_object_id(object_path)` | Canonical public GCS host (`https://storage.googleapis.com`), catalog path (`feeds/catalog.json`), logo path (`studio_assets/platodoom_logo.png`). |
| `platodoom/channels.py` | `ChannelGCSStore(gcs_store=...)` | `read_catalog()`, `list_channels()`, `list_reference_files(category=..., include_videos=..., include_voices=..., include_asset_subfolders=...)`, `list_channel_assets(channel_id)`. Note: `_item_from_gcs_ref_meta` emits `thumbnail_url`/`media_url` as `/api/gcs/...` relative paths—enrich with `public_url` for GitHub Pages. |
| `platodoom/channels.py` | `validate_clip_reference_caps(visual_refs, voice_refs=()) -> Dict[str, Any]` | Enforces `1..9` visual, `0..3` voice `<= 15.0s` (`+0.25s` tol), `<= 12` combined; raises `FilmsValidationError` (`HTTP 400`). |
| `platodoom/channels.py` | `validate_channel_id(channel_id: str) -> str`, `resolve_aspect_ratio_dimensions(raw_aspect, strict=True)` | Validates channel slug and resolves `"9:16"` (`768×1344`) / `"16:9"` (`1344×768`). |
| `platodoom/person_ortho.py` | `validate_input_image_bytes(data: bytes, filename: str, label: str) -> Dict[str, Any]` | Validates PNG/JPEG/WebP magic bytes, EXIF orientation, `>= 64×64` dims, monochrome detection. |
| `platodoom/person_ortho.py` | `synthesize_frontal_person_ortho(*, front_image_bytes, front_filename, pose="standing_neutral", api_key=None, output_dir=None, ...) -> Dict[str, Any]` | Runs Gemini frontal-ortho pipeline with single-person topology & full-color chroma gates; returns `{output_path, pose, resolution, size_bytes, output_sha256, latency_ms, attempts, ...}`. Raises `FatalGeminiAuthOrBillingError` / `TopologyValidationError`. |
| `platodoom/character_swap.py` | `inspect_video_file_with_ffprobe(file_path, filename="video.mp4", *, max_bytes=..., extract_thumbnail=True) -> Dict[str, Any]` | Validates `.mp4`/`.mov` magic bytes on disk (`<= 64 B` RAM) + runs `ffprobe` for `duration_sec`, `width`, `height`, `fps`, `has_audio`, `aspect_ratio`, `first_frame_jpeg`. |
| `platodoom/batch_queue.py` | `enqueue_website_submission_job(gcs, *, queue_kind, channel_id, submission_payload, submission_id=None) -> Dict[str, Any]` | Idempotently creates `PENDING_COMPILE` job in `queue/episodes/` or `queue/swap/` with `source="website"`, returning `{ok, created, batch_job_id, queue_kind, object_path, gcs_uri, job}`. |
| `platodoom/batch_queue.py` | `transition_compiled_job_to_queued(store, batch_job_id, *, queue_kind, compiled_manifest)` | Atomically transitions `PENDING_COMPILE` → `QUEUED` with compiled manifest attached. |
| `platodoom/batch_queue.py` | `resolve_batch_job_location(gcs, batch_job_id, *, queue_kind=None) -> Tuple[QueueKind, str]` & `list_batch_queue_jobs(gcs, ...)` | Locates a job in `queue/episodes/` or `queue/swap/` and lists FIFO positions/counts with generation-keyed LRU caching. |
| `platodoom/gemini_compiler.py` | `compile_website_custom_scene_submission(store, submission, *, channel_id=None, ...)` & `compile_website_swap_submission(store, submission, *, channel_id="character-swap", ...)` | Validates caps/duration, draws random Seed Bank scenario if blank, compiles `realism_30step` (`1` clip) or `swap_hero_30step` (`full_swap`, `sam_config.target_description`) via Gemini API. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 New Backend Module: SSH Server Mac Public Web API (`platodoom/web_api.py` + `scripts/web_api_server.py` + CLI hook)
- **Standalone `ThreadingHTTPServer` (`platodoom/web_api.py`):**
  - Completely independent of `platodoom/films.py` (`platodoom films` stays untouched on localhost).
  - Strict CORS middleware (`OPTIONS` preflight + `Access-Control-Allow-Origin` allowlist for the deployed GitHub Pages origin + `http://localhost:*` / `http://127.0.0.1:*` dev origins, rejecting disallowed origins cleanly).
  - Streaming multipart/raw upload handler using `0o600` temp files and `<= 16 MiB` RAM buffers with guaranteed `finally` cleanup.
  - Endpoints:
    - `GET /api/web/health`: Fast liveness & Gemini/GCS readiness check (used by `+ Create` to fail fast with offline banner).
    - `GET /api/web/channels` & `GET /api/web/library`: Wraps `ChannelGCSStore.list_channels`, `list_reference_files`, and `list_channel_assets`, enriching every item with `public_url` (`https://storage.googleapis.com/<bucket>/<object_path>`) so thumbnails/audio/video stream directly from GCS.
    - `POST /api/web/ortho/preview`, `GET /api/web/ortho/preview/<id>`, `POST /api/web/ortho/approve`, `POST /api/web/ortho/cancel`: Uses `person_ortho.validate_input_image_bytes` + `synthesize_frontal_person_ortho` (`<= 25 MiB` cap) and writes approved `1024×1024` PNG to `gs://<bucket>/refs/people/`.
    - `POST /api/web/upload/video`: Streams `.mp4`/`.mov` to `0o600` temp file, runs `inspect_video_file_with_ffprobe`, enforces **`duration_sec <= 15.0 + 0.1`** (`HTTP 400` if exceeded), and uploads to `gs://<bucket>/refs/videos/` with `public_url`.
    - `POST /api/web/submit/scene` & `POST /api/web/submit/swap`: Enforces all Spec 005 caps (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined; or `== 1` character, `1` video `<= 15.0s`, non-empty `target_description`), calls `enqueue_website_submission_job`, compiles via `compile_website_custom_scene_submission` / `compile_website_swap_submission` + `transition_compiled_job_to_queued` (leaving `PENDING_COMPILE` for cron sweep on transient compiler delay), and returns `batch_job_id` + `queue_position`.
    - `GET /api/web/jobs/<batch_job_id>`: Reads job state from `BatchQueueStore` / `resolve_batch_job_location` and computes live FIFO `queue_position` + `outputs` (`web_video_path`, `poster_path`) for the "Watch Video" button.
- **CLI & Runner:**
  - `scripts/web_api_server.py` (standalone runner for Cloudflare Tunnel / `launchd` on the SSH Server Mac) and optional `platodoom web-api` subcommand in `platodoom/cli.py`.

### 4.2 New Static Frontend: GitHub Pages Web App (e.g. `web/` + `.github/workflows/deploy-pages.yml`)
- **Zero Secrets:** Static HTML/CSS/ES-module JS (no API keys, no GCP service account JSON, no tokens). Configurable public GCS bucket name + public Cloudflare Tunnel API base URL.
- **Visual Identity (`docs/design_references/platodoom_ui_concept_01.jpg` & `platodoom/assets/platodoom_logo.png`):**
  - Copy `platodoom/assets/platodoom_logo.png` into static web assets so the Channels pediment header & splash state render the canonical wordmark.
  - Persistent 3-tab brushed-pewter hardware bottom dock (`[Random Feed | + Create | Channels]`) with raised dark-maroon/crimson `+ CREATE` pod and glowing cyan active LEDs.
  - Desktop nocturnal misty temple-forest outer theater backdrop; mobile `390×844` `60 fps` vertical snap-scroll with `<= 3` active `<video>` decoders mounted at once.
  - Uncropped `16:9` blurred-background video layer synchronized per slide and absent on `9:16` slides.
  - `+ Create` deck with curved CRT ortho preview viewport (`APPROVE` / `RETRY`), hardware rocker switches (`CUSTOM SCENE` / `CHARACTER SWAP`, `9:16` / `16:9`), live LCD cap counters, client-side `< 500 ms` `15.0s` video duration pre-check, required Character Swap target prompt, and live job status polling.
- **GitHub Pages Deployment:**
  - `.github/workflows/deploy-pages.yml` deploying the static `web/` directory to GitHub Pages.

### 4.3 Starter Content & Bucket Readiness
- **GCS Starter Pool (`refs/people/` & `refs/videos/`):** Ensure starter reference characters and `<= 15.0s` starter reference videos exist in the GCS bucket for first-time Character Swap visitors (Spec 005 §4.3.1), and ensure `feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`, and `refs/` are publicly readable (`allUsers` `roles/storage.objectViewer` or equivalent) for direct GCS streaming.



## Planning Artifact: `architecture-and-dag.md`
# System Architecture, Dataflow & Execution DAG — Functional Specification 005

**Author:** `architecture-planner`  
**Run ID:** `20261205T005125-926-f9wu`  
**Target Specification:** `functional_specification_005.md` (`wayfinder/20261205T005125-926-f9wu/refined-specification.md`)  
**Codebase Map:** `wayfinder/20261205T005125-926-f9wu/codebase-map.md`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).

---

## 1. System Architecture, Hosting Topology & Dataflow

### 1.1 Three-Part Zero-Secret Hosting Topology & Trust Boundaries
Per `functional_specification_005.md` §1.1–§1.2, the `{Public TikTok-Style Website}` separates static presentation, direct media streaming, and privileged AI/GCS writes across three decoupled tiers:

```text
+-----------------------------------------------------------------------------------+
| 1. PUBLIC STATIC FRONTEND — GitHub Pages (HTTPS, Global CDN)                      |
|    `web/` (index.html, config.js, css/*, js/*, assets/platodoom_logo.png)         |
|    - ZERO secrets (0 Gemini API keys, 0 GCP service accounts, 0 bearer tokens)    |
|    - Direct public read-only GCS streaming for Feeds, Posters, Channels & Refs    |
|    - Calls SSH Server Mac API ONLY for `+ Create` actions & live job status       |
+-------------------+---------------------------------------------+-----------------+
                    | Direct HTTPS GET / Range 206                | HTTPS CORS API
                    | (Zero SSH Server Mac dependency)            | (Cloudflare Tunnel)
                    v                                             v
+---------------------------------------+   +---------------------------------------+
| 2. {GCS Single Source of Truth}       |   | 3. SSH SERVER MAC BACKEND             |
|    `gs://<bucket>/` (Proj 986841091516)|   |    `platodoom/web_api.py`             |
|    - Public READ (`allUsers` viewer)  |<--|    `scripts/web_api_server.py`        |
|      + Bucket CORS (`GET,HEAD,OPTIONS`)|   |    - Holds Gemini Key & GCS Creds     |
|    - `feeds/catalog.json`             |   |    - `ThreadPool`/Streaming uploads   |
|    - `channels/<cid>/{episodes,jobs}/`|   |      (<=16 MiB RAM, 0o600 temp files) |
|      `web_<id>.mp4`, `poster_<id>.jpg`|   |    - `person_ortho` Gemini pipeline   |
|    - `refs/{people,assets,voices,     |   |    - `ffprobe` 15.0s hard duration    |
|            videos}/`                  |   |    - `gemini_compiler` + `batch_queue`|
|    - `queue/{episodes,swap}/`         |   +-------------------+-------------------+
+-------------------+-------------------+                       |
                    ^                                           | Sweeps PENDING_COMPILE
                    | {FIFO Batch Notebook} (Colab Pro+)        | & launches Colab
                    +-------------------------------------------+
                       `platodoom/batch_orchestrator.py` + `scripts/batch_cron_orchestrator.py`
```

### 1.2 Strict Separation & Non-Coupling Invariants
1. **Zero Coupling to `platodoom/films.py` Server:** `platodoom/web_api.py` MUST run its own independent `ThreadingHTTPServer` and MUST NOT start, mutate, import routes from, or share mutable runtime state with `platodoom/films.py` (`_QuietThreadingHTTPServer` on `127.0.0.1`). Both servers converge solely through `{GCS Single Source of Truth}` (`gs://<bucket>/`) and shared domain modules (`gcs_storage.py`, `channels.py`, `person_ortho.py`, `character_swap.py`, `batch_queue.py`, `gemini_compiler.py`).
   - *Implementation note:* Because `FilmsValidationError` / `FilmsError`, `inspect_image_payload`, and `sanitize_reference_filename` currently reside in `platodoom/films.py` and are already imported by `platodoom/channels.py`, `platodoom/character_swap.py`, and `platodoom/gemini_compiler.py`, `platodoom/web_api.py` may import those pure exception/validation symbols without touching any server/GUI/Drive classes in `films.py`.
2. **Browsing Resilience (Offline SSH Server Mac Tolerance):** Both **Random Feed** (left tab) and **Channels** (right tab) fetch `https://storage.googleapis.com/<bucket>/feeds/catalog.json` and stream `web_*.mp4`, `poster_*.jpg`, and `studio_assets/platodoom_logo.png` directly from `GCS_PUBLIC_HOST` (`https://storage.googleapis.com`). If the SSH Server Mac or Cloudflare Tunnel is offline, browsing and playback continue with zero errors; only `+ Create` fails fast via `GET /api/web/health` and displays the offline notice.
3. **Zero Speed/Quality/Auth Clutter:** No sign-in/OAuth/CAPTCHA/Turnstile walls, no Fast/Turbo vs. Realism toggles, and no multi-clip count pickers. Every Custom Scene is locked to `1` clip + `realism_30step`; every Character Swap is locked to `1` character + `<= 15.0s` source video + `full_swap` + `swap_hero_30step`.

### 1.3 End-to-End Runtime Dataflows

#### Flow A — Feed Discovery, Non-Repeating Shuffle & `16:9` Blurred Playback
1. On page load, `web/js/app.js` triggers `fetchCatalog()` directly against `https://storage.googleapis.com/<bucket>/feeds/catalog.json` (bypassing browser stale cache on catalog metadata via `cache: "no-store"` or `?t=<minute_bucket>` while keeping immutable `web_*.mp4` / `poster_*.jpg` cacheable) and asynchronously runs non-blocking `checkHealth()` against `API_BASE_URL/api/web/health`.
2. `web/js/gcs-feed.js` filters `catalog.entries` strictly to `entry.hidden !== true` and validates required playback paths (`web_video_path` and `poster_path`).
3. **Random Feed (`view-feed`):** Builds a Fisher-Yates shuffled deck of all visible entries. Advancing past the end of the deck reshuffles without repeating the last-played `video_id` first on the new pass.
4. **Channels Directory & Channel Feed (`view-channels`):** Groups visible entries by `channel_id` (enriched with `catalog.channels` metadata and, when the SSH Server Mac is online, optional channel metadata from `GET /api/web/channels`, falling back gracefully to `catalog.channels` when offline so Channels remain 100% browsable offline!). Selecting a channel opens a dedicated vertical feed sorted newest-first (`created_at` descending) with a fixed top-left **"Back to Channels"** button.
5. **Virtualized `<video>` Pool (`<= 3` Active Decoders) & `16:9` Blurred Background:**
   - `FeedPlayerController` keeps at most `3` slide DOM nodes mounted with `<video>` elements (`activeIndex - 1`, `activeIndex`, `activeIndex + 1`). Slides outside `[activeIndex - 1, activeIndex + 1]` strip `<video>` `src` and call `.load()` to release hardware media decoders.
   - For `aspect_ratio === "9:16"` (or `height >= width`): renders a single `<video class="fg-video" playsinline loop preload="metadata" poster="...">` filling the vertical stage edge-to-edge.
   - For `aspect_ratio === "16:9"` (or `width > height`): renders a **dual-layer synchronized container** per slide:
     - Background layer: `<video class="bg-blur-video" muted playsinline loop aria-hidden="true">` (`object-fit: cover; filter: blur(24px) saturate(1.15) brightness(0.55); transform: scale(1.15)`) using the exact same `web_*.mp4` URL, strictly scoped to that slide element so zero stale background frames leak onto adjacent `9:16` slides.
     - Foreground layer: `<video class="fg-video fg-contain" playsinline loop poster="...">` (`object-fit: contain`) centered uncropped above the blur layer.
     - Frame sync: `bg-blur-video` mirrors `play()`/`pause()`, `playbackRate`, and seeks if `|bg.currentTime - fg.currentTime| > 0.18s` on `seeked`/`timeupdate`.
   - Unmute state (`state.isMuted`) starts muted only if browser autoplay rejects unmuted `play()`, and once unmuted by user tap, persists across all subsequent swipes.
   - Mid-session `404` / `MEDIA_ERR_SRC_NOT_SUPPORTED`: if a video was deleted in `platodoom films` mid-session, the player catches `error`, marks that `video_id` unavailable in session state, and auto-advances smoothly to the next slide.

#### Flow B — Immediate Selfie Upload + Gemini Frontal-Ortho Preview / Approve / Retry
1. Visitor selects a selfie (`PNG`/`JPEG`/`WebP`) in either Custom Scene or Character Swap mode inside `+ Create`.
2. Client validates file extension/MIME and `file.size <= 25 * 1024 * 1024` (`25 MiB`) immediately before upload.
3. Client POSTs `multipart/form-data` (`front_image`, optional `pose="standing_neutral"`) to `POST /api/web/ortho/preview`.
4. `WebApiHTTPHandler` streams the upload into an isolated `0o600` temp file using bounded `<= 16 MiB` RAM chunks (total request body cap `27 MiB`, guaranteeing `finally` unlink).
5. `WebApiService.create_ortho_preview`:
   - Calls `person_ortho.validate_input_image_bytes(...)` (raises `400` on invalid/corrupt/<64px image).
   - Calls `person_ortho.synthesize_frontal_person_ortho(..., output_dir=staged_dir)` (hard timeout envelope `<= 45s`, `max_attempts=3`, single-person topology + `#FFFFFF` + full-color chroma audit, `1024×1024` RGB PNG output).
   - Raw selfie temp file is deleted immediately (`person_ortho` deletes `raw_input_paths` and handler deletes upload temp file); **nothing is written to `refs/people/` yet**.
   - Registers the staged PNG in `WebOrthoPreviewStore` (TTL = `1200s` / max `64` staged items with oldest/expired eviction so abandoned browser tabs never leak `/tmp` disk on the SSH Server Mac).
   - Returns `{ ok: true, preview_id, preview_url: "/api/web/ortho/preview/<id>", target_filename, resolution, latency_ms }`.
6. Frontend displays `GET {API_BASE_URL}/api/web/ortho/preview/{preview_id}` inside the recessed curved CRT monitor viewport with **Approve & Use** and **Retry / Upload Different Photo** buttons:
   - **Approve & Use (`POST /api/web/ortho/approve`):** Reads staged `1024×1024` PNG from `WebOrthoPreviewStore`, uploads via `gcs.put_file_streaming("refs/people/<target_filename>", tmp_path, content_type="image/png", conflict_policy="unique_suffix", custom_metadata={"category": "people", "width": "1024", "height": "1024", "ortho_normalized": "true", "source": "website"})`, cleans up temp staging, refreshes picker state, and **auto-selects** the new `refs/people/` item in the active form (or atomically replaces `character_image` in Character Swap mode).
   - **Retry (`POST /api/web/ortho/cancel`):** Deletes the staged preview workspace cleanly, preserves all other form selections, and returns the ortho uploader to ready state.

#### Flow C — Custom Scene Creation (`1` Clip · `realism_30step` · MiniMax-H3 Caps)
1. Frontend fetches `GET /api/web/channels` and `GET /api/web/library?channel_id=<cid>`.
   - Backend wraps `ChannelGCSStore.list_channels()`, `list_reference_files(include_videos=True, include_voices=True, include_asset_subfolders=True)`, and `list_channel_assets(cid)`, enriching every returned item with `public_url = f"{GCS_PUBLIC_HOST}/{bucket}/{quoted_object_path}"`.
2. Visitor chooses:
   - Channel (`ref2va` channels, default `knightcore`). Switching channel reloads `sets` and `music` for that channel.
   - Visual references (`people` + `props`/`weapons`/`vehicles` + `sets`): UI enforces `1 <= visual_count <= 9` (disabling unchecked items at `9` with clear feedback), `0 <= voice_count <= 3`, combined voice duration `<= 15.0s` (`+0.25s` tol), and `visual_count + voice_count <= 12`.
   - Optional `music` track (`channels/<cid>/music/`).
   - Optional custom scenario text (blank = automatic random Seed Bank draw + co-star fill if needed during Gemini compilation).
   - Aspect ratio toggle: `"9:16"` (default, `768×1344`) or `"16:9"` (`1344×768`).
3. `POST /api/web/submit/scene`:
   - Backend validates `channel_id` (`validate_channel_id`), aspect ratio (`resolve_aspect_ratio_dimensions(..., strict=True)`), and reference caps (`validate_clip_reference_caps(visual_refs, voice_refs)` — returning `HTTP 400` on any violation).
   - Enforces `clip_count = 1` and `render_profile = "realism_30step"` unconditionally (ignoring any tampered client fields).
   - Calls `enqueue_website_submission_job(gcs, queue_kind="episodes", channel_id=cid, submission_payload=...)` to persist `PENDING_COMPILE` atomically in `queue/episodes/<batch_job_id>.json`.
   - Immediately attempts inline compilation via `compile_website_custom_scene_submission(ch_store, submission_payload, channel_id=cid)` + `transition_compiled_job_to_queued(ch_store, batch_job_id, queue_kind="episodes", compiled_manifest=...)`:
     - If inline compile succeeds → job transitions to `QUEUED` immediately and returns `state: "QUEUED"` + `queue_position`.
     - If inline compile hits a structural validation error (`FilmsValidationError` e.g. missing GCS asset) → transitions job to `FAILED` (`retryable=False`) and returns `HTTP 400`.
     - If inline compile hits a transient Gemini timeout / rate limit / `FatalGeminiAuthOrBillingError` → leaves job safely in `PENDING_COMPILE` (so `scripts/batch_cron_orchestrator.py` retries on sweep) and still returns `202` / `200` with `state: "PENDING_COMPILE"` and diagnostic note.

#### Flow D — Character Swap Creation (`== 1` Character · `<= 15.0s` Video Cap · Required Target Prompt · `swap_hero_30step`)
1. Starter content readiness: `refs/people/` and `refs/videos/` (`<= 15.0s` starter clips) are listed from `GET /api/web/library` so first-time visitors can run a swap immediately without uploading files.
2. **Client `<= 500 ms` Video Pre-Check (`web/js/create-deck.js`):**
   - When visitor selects an `.mp4`/`.mov` file from disk/camera roll, browser creates an offscreen `<video preload="metadata">` bound to `URL.createObjectURL(file)`, awaits `loadedmetadata` (timeout `500 ms`), immediately checks `video.duration <= 15.0` (and `> 0.5`), and revokes the object URL.
   - If `duration > 15.0s`: rejects locally with **zero bytes uploaded** (`"Videos must be 15 seconds or shorter — this clip is X.Xs"`).
3. **Authoritative Server Video Upload (`POST /api/web/upload/video`):**
   - Streams upload to `0o600` temp file (`<= 16 MiB` RAM chunks, max `250 MiB` `MAX_VIDEO_UPLOAD_FILE_BYTES`).
   - Runs `character_swap.inspect_video_file_with_ffprobe(temp_path, filename=clean_name, extract_thumbnail=False)` (`<= 1.5s` probe).
   - Independently rejects `duration_sec > 15.0 + 0.1` (`WEBSITE_SWAP_MAX_DURATION_SEC + 0.1`) with `HTTP 400` (`SWAP_DURATION_EXCEEDED`), deleting temp file in `finally`.
   - Streams valid clip to `gs://<bucket>/refs/videos/<clean_name>` with `custom_metadata` (`category="videos"`, `width`, `height`, `duration_sec`, `fps`, `aspect_ratio`, `has_audio`, `source="website"`), returning the enriched item (`object_path`, `public_url`, `duration_sec`, `aspect_ratio`, etc.).
4. **Submission (`POST /api/web/submit/swap`):**
   - Backend enforces:
     - `character_image` is present and strictly `1` character (rejects `extra_pictures` or `characters` array with `len != 1` with `HTTP 400` `SINGLE_CHARACTER_PASS_ONLY`).
     - `source_video` is present; verifies `duration_sec <= 15.1` (and probes from GCS via `compile_website_swap_submission` if `duration_sec` omitted).
     - `target_description` (stripped) is non-empty (`HTTP 400` `MISSING_SAM_TARGET_DESCRIPTION` if blank).
     - Locks `render_profile = "swap_hero_30step"`, `execution_mode = "full_swap"`, `swap_style = "meld"`.
   - Enqueues via `enqueue_website_submission_job(gcs, queue_kind="swap", channel_id="character-swap", ...)` and runs `compile_website_swap_submission` + `transition_compiled_job_to_queued` with the same graceful `PENDING_COMPILE` fallback on transient Gemini failure.

#### Flow E — Live Job Status Polling & Closed-Loop Playback
1. Confirmation screen polls `GET /api/web/jobs/<batch_job_id>` every `4s` (exponential backoff up to `12s` while queued/rendering; stops on `COMPLETED`, `FAILED`, or `CANCELLED`).
2. `WebApiService.get_job_status(batch_job_id)` resolves the job via `resolve_batch_job_location` + `list_batch_queue_jobs(gcs, queue_kind=qkind, include_completed=True)` to return:
   - `state` (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`)
   - Human stage label (`"Queued — #N in line"`, `"Preparing Prompt"`, `"Rendering in Batch"`, `"Live in Feed!"`)
   - `queue_position` (1-based FIFO position among active/queued/pending jobs in that queue) and `queued_ahead`
   - `outputs`: when `COMPLETED`, includes `video_id`, `channel_id`, `web_video_path`, `poster_path`, and resolved `public_web_video_url` / `public_poster_url` so the **"Watch Video"** button opens the newly published video immediately (and refreshes `feeds/catalog.json`).

---

## 2. Discrete Modules & Function Responsibilities

### 2.1 Backend Modules (Python — SSH Server Mac)

| Module | Status | Responsibility |
|---|---|---|
| `platodoom/web_api.py` | **New** | Standalone CORS-protected public HTTP API server (`ThreadingHTTPServer`) for `+ Create`, ortho preview/approve, `<= 15.0s` video upload, library/channel listing with `public_url`, and queue submission/status. Zero coupling to `platodoom/films.py` server. |
| `scripts/web_api_server.py` | **New** | Standalone executable entrypoint for `launchd` / Cloudflare Tunnel on the SSH Server Mac. |
| `platodoom/cli.py` | **Modify** | Add `web-api` subcommand dispatch forwarding to `platodoom.web_api.run_web_api_cli`. |
| `platodoom/gcs_storage.py` | **Reuse** (optional additive IAM check) | `FilmsGCSStore`, `GCS_PUBLIC_HOST`, `CATALOG_OBJECT_PATH`, `STUDIO_LOGO_OBJECT_PATH`, `encode_object_id`, `resolve_gcs_runtime_config`. Note: check with `storage-planner` on public-read bucket IAM helper (`ensure_public_read_iam`) if needed in `init-gcs`. |
| `platodoom/channels.py` | **Reuse** | `ChannelGCSStore`, `validate_clip_reference_caps`, `validate_channel_id`, `resolve_aspect_ratio_dimensions`. |
| `platodoom/person_ortho.py` | **Reuse** | `validate_input_image_bytes`, `synthesize_frontal_person_ortho`, `FatalGeminiAuthOrBillingError`, `TopologyValidationError`. |
| `platodoom/character_swap.py` | **Reuse** | `inspect_video_file_with_ffprobe`, `resolve_character_swap_profile`, `normalize_sam_config`. |
| `platodoom/batch_queue.py` | **Reuse** | `enqueue_website_submission_job`, `transition_compiled_job_to_queued`, `resolve_batch_job_location`, `list_batch_queue_jobs`, `validate_batch_job_id`. |
| `platodoom/gemini_compiler.py` | **Reuse** | `compile_website_custom_scene_submission`, `compile_website_swap_submission`, `resolve_compiler_gemini_api_key`. |

#### Detailed Function Contracts for `platodoom/web_api.py`
1. `resolve_web_api_config(env=None, host=None, port=None, bucket=None, allowed_origins=None) -> Dict[str, Any]`
   - **Inputs:** Optional overrides + `os.environ` (`PLATODOOM_WEB_API_HOST` default `"127.0.0.1"`, `PLATODOOM_WEB_API_PORT` default `8787`, `PLATODOOM_WEB_API_CORS_ORIGINS` comma-separated allowlist, `PLATODOOM_GCS_BUCKET`).
   - **Outputs:** `{ host: str, port: int, bucket: Optional[str], allowed_origins: List[str], max_image_bytes: int (25 MiB), max_video_bytes: int (250 MiB), max_video_duration_sec: float (15.0), video_duration_tolerance_sec: float (0.1) }`.
2. `is_origin_allowed(origin: Optional[str], allowed_origins: Sequence[str]) -> bool`
   - **Responsibility:** Strictly validates `Origin` header against configured GitHub Pages origin(s) (`https://*.github.io` or explicit configured origin) plus `http://localhost:*` / `http://127.0.0.1:*` dev origins; rejects unknown/malformed origins cleanly (`403` on non-empty disallowed `Origin` or omits `Access-Control-Allow-Origin`).
3. `stream_multipart_file_to_temp(rfile, content_type: str, content_length: int, *, max_bytes: int, chunk_size: int = 1048576) -> Tuple[Path, str, Dict[str, str], int]`
   - **Responsibility:** Incrementally parses `multipart/form-data` (streaming boundary scan in `<= 16 MiB` RAM buffers, never `rfile.read()` unbounded into RAM) and writes the uploaded file field directly to a `0o600` temp file on disk. Rejects `content_length > max_bytes + 2 MiB` or missing `Content-Length` with `413`/`400`. Caller guarantees `finally` unlink.
4. `WebOrthoPreviewStore`
   - `create_preview(*, raw_filename: str, front_image_bytes: bytes, pose: str = "standing_neutral", api_key: Optional[str] = None, generator_fn=None) -> Dict[str, Any]`
   - `get_preview_bytes(preview_id: str) -> Tuple[bytes, Dict[str, Any]]`
   - `pop_preview(preview_id: str) -> Optional[Tuple[bytes, Dict[str, Any]]]`
   - `discard_preview(preview_id: str) -> bool`
   - `sweep_expired(now_monotonic: Optional[float] = None) -> int` (evicts previews older than `1200s` or above `64` active slots, deleting temp dirs).
5. `enrich_public_gcs_item(item: Mapping[str, Any], bucket: str) -> Dict[str, Any]`
   - **Responsibility:** Computes `public_url = f"{GCS_PUBLIC_HOST}/{bucket}/{urllib.parse.quote(object_path, safe='/')}"`. For `media_kind == "image"`, sets `public_thumbnail_url = public_url`. For `media_kind in ("video", "audio")`, sets `public_media_url = public_url` (never overwriting `public_thumbnail_url` with an `.mp4` URL).
6. `WebApiService`
   - `get_health() -> Dict[str, Any]`: Checks GCS bucket config (`head_object(CATALOG_OBJECT_PATH)` or fast config check) and Gemini API key presence (`resolve_compiler_gemini_api_key`). Returns `{ ok: True, status: "ready" | "degraded", bucket, gcs_configured, gemini_configured, max_swap_video_sec: 15.0, timestamp }`.
   - `list_channels() -> Dict[str, Any]`: Calls `ChannelGCSStore.list_channels()` and attaches catalog counts/representative `public_poster_url` from `read_catalog()`.
   - `get_library(channel_id: Optional[str] = None) -> Dict[str, Any]`: Calls `ChannelGCSStore.list_reference_files(include_videos=True, include_voices=True, include_asset_subfolders=True)` + optional `ChannelGCSStore.list_channel_assets(cid)` for `sets` and `music`, enriches every item via `enrich_public_gcs_item`, and returns `{ ok, bucket, channel_id, people, assets: { props, weapons, vehicles }, sets, voices, music, videos }`.
   - `create_ortho_preview(...)` / `get_ortho_preview(preview_id)` / `approve_ortho_preview(preview_id, filename=None)` / `cancel_ortho_preview(preview_id)`.
   - `upload_swap_video(temp_path: Path, filename: str, file_size: int) -> Dict[str, Any]`: Runs `inspect_video_file_with_ffprobe(temp_path, filename=clean_name, extract_thumbnail=False)`, enforces `duration_sec <= 15.0 + 0.1` (`400` `SWAP_DURATION_EXCEEDED`), uploads to `gs://<bucket>/refs/videos/<clean_name>`, returns enriched item with `public_url`.
   - `submit_custom_scene(payload: Mapping[str, Any]) -> Dict[str, Any]`: Validates `1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined, forces `clip_count=1` and `render_profile="realism_30step"`, calls `enqueue_website_submission_job`, attempts inline `compile_website_custom_scene_submission` + `transition_compiled_job_to_queued`, computes initial `queue_position`, returns job summary.
   - `submit_character_swap(payload: Mapping[str, Any]) -> Dict[str, Any]`: Validates strictly `1` `character_image`, `1` `source_video` (`<= 15.1s`), non-empty `target_description`, forces `swap_hero_30step` + `full_swap`, calls `enqueue_website_submission_job`, attempts inline `compile_website_swap_submission` + `transition_compiled_job_to_queued`, returns job summary.
   - `get_job_status(batch_job_id: str) -> Dict[str, Any]`: Resolves job via `resolve_batch_job_location`, hydrates queue order via `list_batch_queue_jobs`, computes `queue_position`, `status_label`, and `outputs` with `public_web_video_url` & `public_poster_url`.

#### HTTP Endpoint Contract (`platodoom/web_api.py`)
- `OPTIONS /api/web/*` → CORS preflight (`204 No Content`, strict origin allowlist).
- `GET /api/web/health` → `200 OK` `{ ok, status, gcs_configured, gemini_configured, bucket }`.
- `GET /api/web/channels` → `200 OK` `{ ok, channels: [...] }`.
- `GET /api/web/library?channel_id=<cid>` → `200 OK` `{ ok, people, assets, sets, voices, music, videos }`.
- `POST /api/web/ortho/preview` (`multipart/form-data`: `front_image`) → `200 OK` `{ ok, preview_id, preview_url, target_filename, resolution, latency_ms }`.
- `GET /api/web/ortho/preview/<preview_id>` → `200 OK` `image/png` (`Cache-Control: no-store`).
- `POST /api/web/ortho/approve` (`application/json`: `{ preview_id, filename? }`) → `200 OK` `{ ok, approved: true, item: { object_path, public_url, ... } }`.
- `POST /api/web/ortho/cancel` (`application/json`: `{ preview_id }`) → `200 OK` `{ ok, cancelled: true, discarded }`.
- `POST /api/web/upload/video` (`multipart/form-data`: `video`) → `200 OK` `{ ok, item: { object_path, public_url, duration_sec, aspect_ratio, ... } }` (or `400` `SWAP_DURATION_EXCEEDED`).
- `POST /api/web/submit/scene` (`application/json`) → `200 OK` / `202 Accepted` `{ ok, batch_job_id, queue_kind: "episodes", state, queue_position, job }`.
- `POST /api/web/submit/swap` (`application/json`) → `200 OK` / `202 Accepted` `{ ok, batch_job_id, queue_kind: "swap", state, queue_position, job }`.
- `GET /api/web/jobs/<batch_job_id>` → `200 OK` `{ ok, batch_job_id, queue_kind, state, status_label, queue_position, queued_ahead, outputs, error }`.

---

### 2.2 Static Frontend Modules (`web/` on GitHub Pages)

Zero build step required (pure static HTML5 + modular CSS + ES2020 modules) so initial FCP stays well under `<= 2.0s` on 4G mobile and `.github/workflows/deploy-pages.yml` deploys `web/` directly with zero bundler secrets.

| File | Responsibility & Exports |
|---|---|
| `web/index.html` | Root HTML document, responsive meta tags, loads `web/css/*` and `type="module"` `web/js/app.js`; hosts `[Random Feed | + Create | Channels]` dock, theater backdrop, and 3 primary view containers. |
| `web/config.js` | Exports `resolvePublicConfig()` returning `{ gcsBucket, gcsPublicHost, apiBaseUrl }` (zero secrets; reads `<meta>` or `window.__PLATODOOM_PUBLIC_CONFIG__` or query override for dev). |
| `web/assets/platodoom_logo.png` | Byte-exact copy of `platodoom/assets/platodoom_logo.png` for Channels pediment & splash branding. |
| `web/css/tokens.css`, `shell.css`, `feed.css`, `create.css`, `channels.css` | Visual system tokens & component styles (brushed pewter Y2K dock, crimson `+ CREATE` pod, Greco-Roman stone/columns, CRT preview frame, media-cartridge channel cards, `9:16` / `16:9` dual-layer video blur). |
| `web/js/state.js` | Reactive store (`createStore`, `getState`, `setState`, `subscribe`) tracking `activeTab`, `catalog`, `shuffleDeck`, `activeChannelId`, `muted`, `backendHealth`, `createMode`, `orthoState`, `sceneDraft`, `swapDraft`, `activeJob`. |
| `web/js/gcs-feed.js` | `fetchPublicCatalog(config)` → filters `hidden !== true`; `buildShuffledDeck(entries, avoidFirstId)` → non-repeating Fisher-Yates cycle; `buildChannelDirectory(catalog)` → channel cards with counts & representative `posterUrl`; `resolvePublicObjectUrl(config, objectPath)`. |
| `web/js/api-client.js` | `createApiClient(config)` → `checkHealth()`, `fetchChannels()`, `fetchLibrary(channelId)`, `uploadOrthoPreview(file)`, `approveOrthoPreview(previewId)`, `cancelOrthoPreview(previewId)`, `uploadSwapVideo(file)`, `submitCustomScene(payload)`, `submitCharacterSwap(payload)`, `pollJobStatus(batchJobId)`. |
| `web/js/player.js` | `FeedPlayerController(containerEl, opts)`: manages virtualized `<= 3` mounted `<video>` slides, touch swipe / wheel / `ArrowUp`/`ArrowDown` snap navigation, `16:9` dual-video blur synchronization, `poster_*.jpg` pre-frame display, tap-to-pause, persisted mute state, share link copy, and `404` broken-video auto-skip. |
| `web/js/create-deck.js` | `CreateDeckController(rootEl, apiClient, store)`: backend health gate + offline notice, Custom Scene vs Character Swap rocker switch, `9:16` vs `16:9` rocker switch, selfie upload + CRT ortho preview (`APPROVE` / `RETRY`), library picker with hard MiniMax-H3 cap enforcement (`1..9` visual, `0..3` voice `<= 15s`, `<= 12` total), `<video>` local `<= 500 ms` `15.0s` duration pre-check (`probeVideoFileDuration(file)`), single-character swap replacement, required `target_description` validation, submission & live polling panel. |
| `web/js/channels-view.js` | `ChannelsViewController(rootEl, store, onOpenChannel)`: renders pediment header (`platodoom_logo.png`), collectible channel cartridge grid, and launches Channel Vertical Feed with fixed top-left `"Back to Channels"` button. |
| `web/js/app.js` | Bootstraps `state`, `gcs-feed`, `api-client`, `player`, `create-deck`, `channels-view`, deep-link query restoration (`?v=` / `?ch=`), and bottom dock tab switching (pausing active feed videos whenever switching to `+ Create` or Channels directory). |
| `.github/workflows/deploy-pages.yml` | GitHub Actions workflow (`actions/configure-pages`, `actions/upload-pages-artifact` on `path: web`, `actions/deploy-pages`). |

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph
```text
web/js/app.js
 ├── web/config.js
 ├── web/js/state.js
 ├── web/js/gcs-feed.js ----------> GCS Public HTTPS (`feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`)
 ├── web/js/player.js ------------> GCS Public HTTPS (Direct Range 206 media)
 ├── web/js/channels-view.js -----> web/js/player.js + web/js/gcs-feed.js
 └── web/js/create-deck.js -------> web/js/api-client.js
                                         | (HTTPS over Cloudflare Tunnel)
                                         v
scripts/web_api_server.py & platodoom/cli.py (`web-api`)
 └── platodoom/web_api.py
      ├── platodoom/gcs_storage.py      (`FilmsGCSStore`, `GCS_PUBLIC_HOST`)
      ├── platodoom/channels.py         (`ChannelGCSStore`, `validate_clip_reference_caps`, `validate_channel_id`, `resolve_aspect_ratio_dimensions`)
      ├── platodoom/person_ortho.py     (`validate_input_image_bytes`, `synthesize_frontal_person_ortho`)
      ├── platodoom/character_swap.py   (`inspect_video_file_with_ffprobe`)
      ├── platodoom/batch_queue.py      (`enqueue_website_submission_job`, `transition_compiled_job_to_queued`, `resolve_batch_job_location`, `list_batch_queue_jobs`)
      └── platodoom/gemini_compiler.py  (`compile_website_custom_scene_submission`, `compile_website_swap_submission`)
```

### 3.2 Implementation & Verification Execution DAG (Parallel vs. Sequential)

```text
STAGE 0 (Sequential Gate — Storage & Bucket Readiness):
  [T0] Verify/configure GCS bucket public-read (`allUsers` objectViewer) + CORS + starter `refs/people/` & <=15s `refs/videos/`
        |
        +-----------------------------------+-----------------------------------+
        | (Parallel Track A: Backend)       | (Parallel Track B: Visual/CSS)    | (Parallel Track C: Frontend Core)
        v                                   v                                   v
  [T1a] Implement `platodoom/web_api.py`  [T1b] Copy `platodoom_logo.png` to   [T1c] Implement `web/config.js`,
        (CORS, streaming multipart,             `web/assets/` & build CSS            `web/js/state.js`, `web/js/gcs-feed.js`,
         WebOrthoPreviewStore,                  design tokens/skins (`web/css/*`)    `web/js/api-client.js`
         WebApiService, HTTPServer)             + `web/index.html` shell
        |                                   |                                   |
        v                                   |                                   v
  [T2a] Add `scripts/web_api_server.py`     |                             [T2c] Implement `web/js/player.js`
        & `platodoom web-api` in `cli.py`   |                                   (<=3 videos, 16:9 blur sync, shuffle)
        |                                   |                                   + `web/js/channels-view.js`
        |                                   |                                   + `web/js/create-deck.js`
        +-----------------+-----------------+-----------------------------------+
                          |
                          v (Sequential Integration Gate)
  [T3] Wire `web/js/app.js` + `.github/workflows/deploy-pages.yml`
       (Configure public GCS bucket & Cloudflare Tunnel base URL in `web/config.js`)
                          |
                          v (Sequential Verification Gate)
  [T4] Live End-to-End Runtime Verification:
       - Backend unit + integration tests (`platodoom/web_api.py`: CORS, 400 caps, >15s ffprobe reject, ortho preview/approve/cancel, submit scene/swap, job poll)
       - Browser Playwright verification at `390x844` & `1440x900` against live `web/` + live `web_api.py` + real GCS + real Gemini:
         * Zero secrets in `web/` bundle
         * Offline backend resilience (Random Feed & Channels play; `+ Create` shows offline banner)
         * `16:9` blurred-bg vs `9:16` full-bleed transitions & `<=3` mounted `<video>` nodes
         * `<500ms` client `>15s` video rejection + server `HTTP 400` enforcement
         * Real selfie ortho -> approve -> Custom Scene & Character Swap -> Spec 004 batch drain -> live playable video in Feed
```

### 3.3 Runtime Request Execution DAGs (Hot Paths)

#### Runtime DAG 1: Initial Page Boot (Target: `<= 2.0s` FCP, `<= 500ms` Catalog)
- **Parallel at `t=0`:**
  - `fetchPublicCatalog()` → `GET https://storage.googleapis.com/<bucket>/feeds/catalog.json` (`<= 500ms`, zero Mac dependency)
  - `checkHealth()` → `GET <API_BASE_URL>/api/web/health` (non-blocking; `3s` timeout; updates `backendHealth` store without delaying feed render)
- **Sequential after `fetchPublicCatalog` resolves:**
  - Filter `hidden !== true` → `buildShuffledDeck()` → mount `[0, 1]` slides → render `poster_0.jpg` (`<= 250ms`) + start `web_0.mp4` range `206` playback (`<= 1.5s`).

#### Runtime DAG 2: Character Swap Video Upload (`<= 500ms` Client Gate → `<= 1.5s` Server Probe)
- **Sequential Gate 1 (Browser):** File selected → `probeVideoFileDuration(file)` (`<= 500ms`) → if `duration > 15.0s`, halt immediately (`0` bytes sent).
- **Sequential Gate 2 (SSH Server Mac):** `POST /api/web/upload/video` → `stream_multipart_file_to_temp()` (`0o600`, `<= 16 MiB` RAM) → `inspect_video_file_with_ffprobe(..., extract_thumbnail=False)` → if `duration_sec > 15.1`, return `HTTP 400` and unlink temp file → else `gcs.put_file_streaming("refs/videos/...")` → unlink temp file in `finally` → return `{ ok, item }` with `public_url`.

#### Runtime DAG 3: Submission → Gemini Compile → Spec 004 Batch Drain
- **Sequential Gate 1 (Request):** Validate caps/invariants → `enqueue_website_submission_job` (`PENDING_COMPILE` written to GCS `queue/{episodes,swap}/<id>.json`).
- **Sequential Gate 2 (Inline Compile with Cron Fallback):** `compile_website_*_submission` (`<= 45s` timeout) → `transition_compiled_job_to_queued` (`QUEUED`). If Gemini temporarily fails/times out, job remains `PENDING_COMPILE` for `scripts/batch_cron_orchestrator.py` sweep.
- **Asynchronous Closed Loop:** `batch_orchestrator.py` wakes/boots Colab `{FIFO Batch Notebook}` → renders `realism_30step` / `swap_hero_30step` → runs `{Web Delivery Packaging}` (`web_*.mp4`, `poster_*.jpg`, `video_meta.json`, atomic `feeds/catalog.json` CAS update) → `complete_batch_job` (`COMPLETED`) → frontend poll detects `COMPLETED` and enables **"Watch Video"**.


## Planning Artifact: `visual-taste-direction.md`
# Visual Taste & Creative Direction — Spec 005 (`PLATODOOM` Public Web App)

**Branch:** `agent/visual-planner-20261205T005125-926-f9wu`  
**Run ID:** `20261205T005125-926-f9wu`  
**Reference Anchors:**
- Approved 3-screen aesthetic concept: [`docs/design_references/platodoom_ui_concept_01.jpg`](../../docs/design_references/platodoom_ui_concept_01.jpg) (`1376×768`)
- Canonical `PLATODOOM` master wordmark: [`platodoom/assets/platodoom_logo.png`](../../platodoom/assets/platodoom_logo.png) (`944×355` RGBA)
- Domain alignment: `LANGUAGE.md` (`{Public TikTok-Style Website}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{sufficient}`)

---

## 1. Medium-Calibrated Aesthetic Thesis

The target medium is a **mobile-first (`390×844` class) interactive DOM + `<video>` vertical media deck wrapped in a desktop (`1440×900`) atmospheric theater frame**, deployed as zero-secret static assets on GitHub Pages (`web/`).

- **Aesthetic Fusion ("Y2K Media-Deck Hardware × Graffiti-Tagged Greco-Roman Ruins"):**
  - **Tactile Hardware Materiality (*Winamp* / Windows Media Player *Headspace*):** Sculpted asymmetrical brushed-pewter chassis, riveted metallic cartridge plates, raised/depressed bevel depth (`inset 0 1px 1px rgba(255,255,255,0.45)` + deep bottom drop shadows), recessed dark glass LCD telemetry wells (`#060E12`), and physical luminous LED states (phosphor cyan `#7BD8E6` for active/approve states, arterial `PLATODOOM` crimson `#6E0F1A`–`#9E1B2A` for `+ CREATE` / `RETRY` / `SUBMIT TO QUEUE`).
  - **Nocturnal Ruined Temple Framing:** Cracked, olive-moss-veined (`#4B5F35`) Greco-Roman fluted column rails, fractured stone lintels and triangular pediment headers, and raw crimson (`#C92832`) + electric cobalt (`#2658B8`) aerosol graffiti tags framing the creation console and channel directory—set on desktop inside a deep moonlit pine-forest ruin theater (`#070D10`–`#3A6470`).
- **Performance-Conscious Materiality (`<= 2.0 s` 4G FCP & `60 fps` Mobile Swipe):**
  - **Zero WebGL shaders or heavy SVG `<feTurbulence>` filters on scrolling layers.** Surface grain is delivered via two tiny tileable `128×128` WebP overlays (`visual-planner-pewter-grain.webp` `2.9 KiB` and `visual-planner-stone-patina.webp` `3.6 KiB`) plus 4 compact `preserveAspectRatio="none"` vector architectural SVGs (`2.4–5.0 KiB` each). Total core UI asset payload before fonts/logo is **`19.8 KiB`**.
  - **Desktop-Only Theater Backdrop:** `visual-planner-temple-backdrop.webp` (`111 KiB`, `1376×768`) MUST ONLY be requested at `@media (min-width: 768px)` inside `web/css/shell.css`, so 4G mobile devices never download it during initial FCP.

---

## 2. Production-Ready Visual Asset Manifest & Copy Targets

All verified visual assets generated for this run live in `assets/20261205T005125-926-f9wu/` and MUST be copied into `web/assets/` alongside the canonical wordmark:

| Source Asset | Target Path in `web/` | Size | Usage & CSS Rule |
|---|---|---:|---|
| `platodoom/assets/platodoom_logo.png` | `web/assets/platodoom_logo.png` | `233 KiB` | Canonical transparent master wordmark inside Channels pediment tympanum & splash/loading badge (never replaced by fallback text). |
| `assets/20261205T005125-926-f9wu/visual-planner-temple-backdrop.webp` | `web/assets/temple-backdrop.webp` | `111 KiB` | Desktop (`@media (min-width: 768px)`) outer theater backdrop behind centered `416px` media deck. |
| `assets/20261205T005125-926-f9wu/visual-planner-dock-shell.svg` | `web/assets/dock-shell.svg` | `3.0 KiB` | Asymmetrical sculpted Y2K pewter silhouette + corner louvers + rivets + crimson lip tag for `.hw-dock`. |
| `assets/20261205T005125-926-f9wu/visual-planner-pediment-header.svg` | `web/assets/pediment-header.svg` | `5.0 KiB` | Cracked mossy Greco-Roman triangular pediment + crimson/cobalt tags framing `platodoom_logo.png` in `Channels`. |
| `assets/20261205T005125-926-f9wu/visual-planner-create-lintel.svg` | `web/assets/create-lintel.svg` | `2.9 KiB` | Cracked mossy stone top lintel with crimson & cobalt tags framing `+ Create`. |
| `assets/20261205T005125-926-f9wu/visual-planner-column-rail.svg` | `web/assets/column-rail.svg` | `2.4 KiB` | Tileable (`repeat-y`) fluted Greco-Roman column rail (`20px` wide) flanking `+ Create` & `Channels` (`transform: scaleX(-1)` on right rail). |
| `assets/20261205T005125-926-f9wu/visual-planner-pewter-grain.webp` | `web/assets/pewter-grain.webp` | `2.9 KiB` | Seamless `128×128` brushed-pewter metallic grain overlay (`background-repeat: repeat`). |
| `assets/20261205T005125-926-f9wu/visual-planner-stone-patina.webp` | `web/assets/stone-patina.webp` | `3.6 KiB` | Seamless `128×128` weathered stone & mineral patina overlay (`background-repeat: repeat`). |

> **SVG Scaling Invariant:** All four `.svg` assets include `preserveAspectRatio="none"` so they stretch cleanly edge-to-edge across `360px`, `390px`, and `416px` theater widths without centering gaps.

---

## 3. Design System Tokens (`web/css/tokens.css`)

```css
:root {
  /* Nocturnal Forest & Moonlight Mist */
  --pd-abyss: #070d10;
  --pd-void: #0d181c;
  --pd-mist-dark: #172c33;
  --pd-mist-mid: #284954;
  --pd-mist-glow: #3a6470;

  /* Weathered Greco-Roman Stone & Olive Moss */
  --pd-stone-dark: #252e2f;
  --pd-stone-mid: #3e4c4e;
  --pd-stone-light: #6b7b78;
  --pd-stone-rim: #9ba8a2;
  --pd-moss: #4b5f35;
  --pd-moss-bright: #657d46;

  /* Y2K Brushed Pewter Hardware */
  --pd-pewter-hi: #94a3a8;
  --pd-pewter-mid: #576469;
  --pd-pewter-lo: #2c3438;
  --pd-pewter-shadow: #14191c;

  /* Arterial Crimson & Graffiti Accents */
  --pd-crimson-dark: #4c0b13;
  --pd-crimson: #6e0f1a;
  --pd-crimson-bright: #9e1b2a;
  --pd-spray-red: #c92832;
  --pd-cobalt: #2658b8;

  /* Phosphor Cyan LCD & Active LEDs */
  --pd-cyan: #7bd8e6;
  --pd-cyan-hot: #b8f5ff;
  --pd-cyan-glow: rgba(94, 224, 245, 0.72);
  --pd-lcd-bg: #060e12;

  /* Typography (Google Fonts swap + fast local fallbacks) */
  --font-arch: 'Cinzel', Georgia, serif;
  --font-ui: 'Chakra Petch', system-ui, -apple-system, sans-serif;
  --font-lcd: 'Share Tech Mono', ui-monospace, SFMono-Regular, Menlo, monospace;

  /* Shell Geometry */
  --dock-h: 80px;
  --rail-w: 20px;
}
```

### Typography & Contrast Rules (`>= WCAG AA`)
- Load `Cinzel:wght@700;800`, `Chakra Petch:wght@600;700`, and `Share Tech Mono` via `<link rel="stylesheet" ... &display=swap>` so first paint never blocks on font download.
- **Architectural / Cartridge Titles:** `var(--font-arch)`, uppercase, `letter-spacing: 0.08em–0.1em`, dark `#0B1214` engraved over light brushed pewter `#758387` (`contrast > 5.5:1`) with subtle `0 1px 0 rgba(226,240,244,0.45)` highlight bevel.
- **Hardware Buttons:** `var(--font-ui)`, `font-weight: 700`, uppercase. Active cyan pills use dark `#04151A` text on `#71DCED`–`#D6FEFF` (`contrast > 10:1`); crimson pods use `#F9ECEE` / `#FFFFFF` text on `#6E0F1A`–`#9F1C2B` (`contrast > 7:1`).
- **LCD Telemetry & Inputs:** `var(--font-lcd)`, `#7BD8E6` phosphor cyan over `#060E12` recessed LCD well (`contrast > 11:1`).

---

## 4. Shell, Responsive Geometry & Overflow Guardrails (`web/css/shell.css`)

Verified live via Chromium CDP across `390×844` (mobile, `deviceScaleFactor: 2`) and `1440×900` (desktop):
1. **Desktop Outer Theater (`>= 768px`):**
   - `.theater-root` centers `.deck-shell` (`width: 416px; height: min(856px, calc(100dvh - 28px)); border-radius: 24px; border: 2px solid rgba(155,168,162,0.28)`) over `temple-backdrop.webp` darkened gently with a radial vignette (`rgba(4,8,10,0.72)` outer falloff) so the ruined temple flanks frame the vertical hardware deck without distracting from active video.
2. **Mobile Full-Bleed (`< 768px`):**
   - `.deck-shell` fills `100vw × 100dvh` cleanly (`border-radius: 0`).
3. **Mandatory Zero-Overflow Flex/Grid Guards:**
   - Every flex/grid container holding text or `<select>` MUST declare `min-width: 0` (`.lcd-hud-strip`, `.lcd-well`, `.temple-scroll-well`, `.channel-select-ctrl`, `.prompt-well`, `.dock-btn`) and `.submit-row` MUST use `grid-template-columns: minmax(0, 1fr) 104px`.
   - `.dock-btn` MUST use `flex: 1; min-width: 0; padding: 0 6px; font-size: clamp(10.5px, 2.9vw, 12px); white-space: nowrap` so `[FEED | + CREATE | CHANNELS]` never clips on `360px–390px` phones.
4. **Persistent Bottom Hardware Dock (`.hw-dock`):**
   - Height `var(--dock-h)` (`80px` + `env(safe-area-inset-bottom)`), positioned flush at bottom (`z-index: 20`), using `pewter-grain.webp` + `dock-shell.svg`.
   - Left: `FEED` (`is-active` glows phosphor cyan when in Random Feed or Channel Feed).
   - Center: `+ CREATE` (`flex: 1.15; height: 41px; margin-top: -5px`, raised arterial dark-maroon pod with intensified crimson glow when active).
   - Right: `CHANNELS` (`is-active` glows phosphor cyan when in Channels directory).

---

## 5. Screen-by-Screen Visual & Behavioral Spec

### 5.1 Vertical Video Feeds (`web/css/feed.css` + `web/js/player.js`)
- **Unobstructed Video Stage:** Do NOT place a large `PLATODOOM` logo over the top third of feed videos (per Spec 005 §2.3).
- **Channel Feed Back Control:** When viewing a specific channel feed, show `.back-channels-btn` fixed at `top: max(12px, env(safe-area-inset-top)); left: 12px`—a sculpted brushed-pewter pill (`BACK TO CHANNELS`) with a glowing cyan status dot (`#7BD8E6`).
- **Native `9:16` vs. Uncropped `16:9` Blurred-Background Treatment (Budget-Safe `<= 3` Decoders):**
  - `9:16` slides render a single `<video class="slide-media-9x16" playsinline loop preload="metadata" poster="...">` (`width: 100%; height: 100%; object-fit: cover`).
  - `16:9` (or `width > height`) slides MUST render the uncropped foreground `<video class="slide-media-16x9">` centered (`aspect-ratio: 16 / 9; object-fit: contain`) over a softly blurred full-bleed background (`filter: blur(24px) brightness(0.52) saturate(1.18); transform: scale(1.06)`):
    - **Decoder Budget Guardrail:** To strictly satisfy `<= 3` mounted `<video>` decoders (`prev`, `active`, `next`) AND avoid playback drift between foreground and background layers, render the `16:9` blurred background using:
      1. `poster_<id>.jpg` `<img class="slide-bg-blur">` instantaneously at `t = 0` (`<= 250 ms`), plus
      2. A lightweight `160×90` `<canvas class="slide-bg-blur">` mirrored from the single foreground `<video crossorigin="anonymous">` on `requestAnimationFrame` (~15–20 fps while playing; falls back gracefully to blurred `poster_<id>.jpg` if canvas tainting ever occurs). **Never mount 2 `<video>` elements per slide** (which would hit `6` decoders across 3 mounted slides).
    - **Zero Bleed Across Slides:** The blur layer MUST live strictly inside the `16:9` `.feed-slide` container (`overflow: hidden`) and be completely absent on `9:16` slides.
- **Lower HUD Overlay (Above Dock Crest):**
  - Lower-left (`bottom: calc(var(--dock-h) + 10px)`): Beveled metallic `.lcd-hud-strip` enclosing a `.lcd-well` showing `CH: <CHANNEL> // <SCENE|SWAP> // <9:16|16:9>` in phosphor cyan `#7BD8E6` (tappable channel jump in Random Feed) + 1-line title/tags below in `#C7D9DC`.
  - Lower-right: Two stacked `38×38` circular domed pewter buttons (`MUTE` / `UNMUTE` with cyan active ring when unmuted, and `SHARE` copying deep link with brief LCD toast `"LINK COPIED"`).
- **Empty / Offline States:** If `catalog.json` yields 0 visible videos (or a channel has 0 clips), display a centered recessed dark LCD slate card inside the temple/abyss stage with a glowing crimson `+ CREATE FIRST CLIP` CTA button.

### 5.2 `+ Create` Creation Deck (`web/css/create.css` + `web/js/create-deck.js`)
- **Architectural Framing:** Top `52px` `.create-lintel` (`create-lintel.svg` + `stone-patina.webp`) and left/right `20px` `.column-rail` (`column-rail.svg` + `stone-patina.webp`).
- **Offline Fail-Fast Banner:** When `/api/web/health` fails, display a high-contrast recessed amber/crimson LCD warning strip directly below the lintel (*"CREATION SERVER OFFLINE — VIDEO BROWSING STILL WORKS"*) and disable submission controls cleanly without freezing.
- **Top Hardware Controls:**
  - Left: Stacked `.hw-pill-btn` mode rockers (`CUSTOM SCENE` / `CHARACTER SWAP`), active button glowing cyan.
  - Right: `.aspect-rocker-box` (`9:16` default / `16:9` toggle + vertical metallic slider track). In `CHARACTER SWAP` mode, aspect selector is hidden or displays source-locked indicator cleanly so no misleading control appears.
  - Below: `.channel-select-row` (`CH PRESET:` dark LCD `<select>` listing active GCS channels for Custom Scene).
- **Curved CRT Selfie Ortho Viewport (`.crt-housing` → `.crt-bezel` → `.crt-screen`):**
  - Displays `"TAP TO UPLOAD SELFIE"` dashed cyan target inside the curved CRT glass before upload, a pulsing cyan scanline `"RUNNING GEMINI ORTHO..."` state during the `<= 12 s` / `45 s` max roundtrip, and the normalized `1024×1024` full-color portrait framed inside `.crt-ortho-frame` (soft vignette + `2px` scanline overlay at `12%` dark / `0%` transparent so `#FFFFFF` backgrounds integrate seamlessly into the dark CRT monitor).
  - Directly below CRT: `APPROVE` (cyan glow) and `RETRY` (crimson glow) hardware pills.
- **LCD Cap Strip & Reference Picker:**
  - `.lcd-cap-bar` updates live:
    - Custom Scene: `VISUAL REFS [0X/09]   VOICES [Y/3]   30-STEP HQ` (turns warning amber/crimson flash if user attempts `10th` visual or `4th` voice / `> 15.0s` audio).
    - Character Swap: `CHAR [1/1]   VIDEO <= 15.0S   SWAP HERO 30-STEP HQ`.
  - `.picker-tabs`: `PEOPLE | PROPS | SETS | VOICES | MUSIC` in Custom Scene; `CHARACTER (1) | SOURCE VIDEO (<= 15S)` in Character Swap.
  - `.ref-tray`: `4`-column riveted pewter thumbnail grid; audio items (`VOICES`, `MUSIC`) show waveform/speaker glyph + duration badge (`4.2s`) + inline play button; `+ UPLOAD` tile triggers file picker (`<= 25 MiB` selfie or `<= 15.0s` `.mp4`/`.mov` with `< 500 ms` client duration pre-check).
- **Prompt Well & Submit / Live Queue Confirmation:**
  - `.prompt-well` dark recessed textarea (`SCENARIO PROMPT (OR BLANK FOR CHANNEL PRESET)` in Scene mode; required `WHICH CHARACTER IN THE VIDEO SHOULD BE SWAPPED?` in Swap mode) paired with glowing crimson `.submit-pod` (`SUBMIT TO QUEUE`).
  - After submit, swap deck body cleanly to a recessed CRT/LCD **Queue Telemetry Card** showing `JOB ID`, live polling badge (`QUEUED — #N IN LINE` → `PREPARING PROMPT` → `RENDERING IN BATCH` → `LIVE IN FEED!`), plus **`WATCH VIDEO`** (jumps straight to the newly live clip) and **`CREATE ANOTHER`** buttons.

### 5.3 `Channels` Directory (`web/css/channels.css` + `web/js/channels-view.js`)
- **Pediment Header (`.channels-pediment`):** `148px` tall cracked Greco-Roman triangular pediment (`pediment-header.svg` + `stone-patina.webp`) cradling `web/assets/platodoom_logo.png` (`width: 212px`, `filter: drop-shadow(0 0 12px rgba(123,216,230,0.36)) drop-shadow(0 4px 10px rgba(0,0,0,0.85))`).
- **Media-Cartridge Channel Cards (`.channel-cartridge`):**
  - Framed between `20px` `.column-rail` strips.
  - Brushed-pewter metallic plate (`pewter-grain.webp`), 4 radial corner rivets (`.rivet.tl/tr/bl/br`), left vertical glowing phosphor-cyan LED bar (`.cartridge-led`), carved `Cinzel` uppercase title + LCD clip count pill (`14 CLIPS`), and recessed `16:9` dark-beveled poster viewport (`object-fit: cover` displaying representative `poster_*.jpg` or clean fallback abyss gradient when a channel has 0 clips).

---

## 6. Visual Verification Summary (Prototype Render Audit)

1. **Prototype Rendered & Audited via Chromium CDP (`390×844` mobile & `1440×900` desktop):**
   - Initial `390×844` capture surfaced SVG aspect letterboxing on `pediment-header.svg` and potential flex-child horizontal overflow on narrow screens.
   - Added `preserveAspectRatio="none"` to architectural SVGs, darkened graffiti tag strokes for legibility, added `min-width: 0` + `clamp()` dock sizing across all containers, and added the `CH PRESET` selector bar in `+ Create`.
   - Re-verified across all 7 views (`feed`, `feed16`, `create`, `channels`, `channel-feed`, desktop `channels`, desktop `create`): **`innerW === docScrollW === shellW === 390`** on mobile and **`1440`** on desktop (`416px` centered theater deck), zero clipping, high-contrast LCD & hardware labels, and faithful execution of `docs/design_references/platodoom_ui_concept_01.jpg`.


## Planning Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 005

**Branch:** `agent/codebase-mapper-20261205T005125-926-f9wu`  
**Run ID:** `20261205T005125-926-f9wu`  
**Target Spec:** `functional_specification_005.md` (Public TikTok-Style Vertical Video Showcase & Creation Website: GitHub Pages Static Frontend + SSH Server Mac Lightweight Backend over HTTPS Cloudflare Tunnel + Direct GCS Streaming)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).

---

## 1. Current Project Shape & Entry Points

### 1.1 Existing Repository Layout
- **Python Backend & Libraries (`platodoom/`):**
  - `platodoom/cli.py`: Main CLI entrypoint (`main()`, `build_arg_parser()`), dispatching `films`, `batch`/`batch-run`, `standby`, `watchdog`, etc.
  - `platodoom/gcs_storage.py`: `{GCS Single Source of Truth}` client (`FilmsGCSStore`), bucket initialization & CORS setup, atomic CAS JSON updates, streaming uploads/downloads, and `{Web Delivery Packaging}` (`package_rendered_video_for_web`, `curate_catalog_video`).
  - `platodoom/channels.py`: Channel & reference library management (`ChannelGCSStore`), miniMax-H3 cap validation (`validate_clip_reference_caps`), aspect ratio resolution (`resolve_aspect_ratio_dimensions`), Seed Bank & prompt formatting.
  - `platodoom/person_ortho.py`: Gemini frontal-orthographic selfie pipeline (`synthesize_frontal_person_ortho`, `validate_input_image_bytes`, `GeminiImageGovernor`).
  - `platodoom/character_swap.py`: Character Swap validation & prompt compilation (`inspect_video_file_with_ffprobe`, `normalize_sam_config`, `validate_swap_job_manifest`, `resolve_character_swap_profile`).
  - `platodoom/batch_queue.py`: GCS sharded FIFO batch queue (`BatchQueueStore`, `enqueue_website_submission_job`, `list_batch_queue_jobs`, `resolve_batch_job_location`).
  - `platodoom/gemini_compiler.py`: Spec 004/005 Gemini API submission compiler (`compile_website_custom_scene_submission`, `compile_website_swap_submission`, `select_website_auto_seed_and_costar`, `sweep_pending_compile_jobs`, `_bridge_raw_submissions_to_pending_queue`).
  - `platodoom/batch_orchestrator.py` & `scripts/batch_cron_orchestrator.py`: SSH Server Mac cron orchestrator that sweeps `PENDING_COMPILE` website jobs and conditionally launches Colab FIFO batch notebooks (`MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`).
  - `platodoom/films.py`: Localhost-only `platodoom films` Studio HTTP server (`_QuietThreadingHTTPServer` on `127.0.0.1`). **Per Spec 005 §1.2, the public website & SSH Server Mac API MUST NOT couple to or mutate `platodoom/films.py`.**
- **Canonical Visual & Brand Assets:**
  - `docs/design_references/platodoom_ui_concept_01.jpg` (831 KiB): Approved 3-screen Y2K media-deck × graffiti-tagged Greco-Roman ruins UI concept mockup.
  - `platodoom/assets/platodoom_logo.png` (233 KiB): Canonical transparent `PLATODOOM` master wordmark (also synced to GCS `studio_assets/platodoom_logo.png` by `FilmsGCSStore.initialize_bucket_backbone`).
- **Channel Aesthetics:**
  - `channels/knightcore/aesthetics.md`: Built-in `knightcore` channel aesthetic definition.
- **Missing Components (Greenfield for Spec 005):**
  - **No static web frontend exists** (zero `.html`, `.css`, `.js`/`.ts` web app files or `.github/workflows/` GitHub Pages deployment workflow).
  - **No public SSH Server Mac HTTP API server exists** (no CORS-enabled public API server module or `platodoom web-api` / `scripts/web_api_server.py` entrypoint for Cloudflare Tunnel exposure).

---

## 2. End-to-End Dataflow & Storage

### 2.1 `{GCS Single Source of Truth}` (`gs://<bucket>/` in GCP Project `986841091516`)
- **Public Feed Catalog:** `feeds/catalog.json` (`CATALOG_OBJECT_PATH`)
  - Written atomically via `gcs.cas_update_json` by `package_rendered_video_for_web()` and `curate_catalog_video()`.
  - Schema: `{ schema_version: 1, updated_at, channels: { <cid>: { channel_id, display_title, video_count, total_video_count } }, entries: [ ... ] }`.
  - Each entry contains: `video_id`, `channel_id`, `channel_title`, `video_kind` (`"scene"` | `"swap"`), `source` (`"studio"` | `"website"`), `aspect_ratio` (`"9:16"` | `"16:9"`), `width`, `height`, `duration_sec`, `fps`, `watermarked`, `title`, `tags`, `hidden` (bool), `created_at`, `updated_at`, `web_video_path`, `poster_path`, `master_video_path`, `watermarked_video_path`, `meta_path`.
  - Direct GCS public URL pattern: `https://storage.googleapis.com/<bucket>/<object_path>` (`GCS_PUBLIC_HOST` in `platodoom/gcs_storage.py`).
  - Bucket CORS: `FilmsGCSStore.initialize_bucket_backbone()` configures `origin: ["*"]`, `method: ["GET", "HEAD", "OPTIONS"]`, `responseHeader: ["Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "ETag", "Cache-Control", "Range", "If-Range"]`.
- **Shared Reference Pools:**
  - `refs/people/`: Approved frontal-ortho portraits (`1024×1024` `#FFFFFF` RGB PNG).
  - `refs/assets/{props,weapons,vehicles}/`: Shared props, weapons, and vehicles.
  - `refs/voices/`: Shared voice audio clips (`<= 15.0s` total per clip).
  - `refs/videos/`: Shared Character Swap source videos (`<= 15.0s` for website uploads).
  - `channels/<cid>/sets/` & `channels/<cid>/music/`: Per-channel sets and music beds.
  - `channels/<cid>/channel.json`: Channel manifest including `display_title`, `channel_kind`, `aspect_ratio`, `seed_bank`, etc.
- **Submission & FIFO Batch Queues:**
  - `submissions/`: Optional raw staging prefix (`_bridge_raw_submissions_to_pending_queue`).
  - `queue/episodes/<batch_job_id>.json` & `queue/swap/<batch_job_id>.json`: Live FIFO batch job records.
  - State progression: `PENDING_COMPILE` (created by `enqueue_website_submission_job`) → `QUEUED` (after `compile_website_*` + `transition_compiled_job_to_queued`) → `CLAIMED` / `RUNNING` (Colab batch drainer) → `COMPLETED` (triggers `package_rendered_video_for_web`, updating `feeds/catalog.json`).

### 2.2 Intended Spec 005 Runtime Dataflow
1. **Feed Browsing (Zero SSH Server Mac Dependency):**
   - GitHub Pages static app fetches `https://storage.googleapis.com/<bucket>/feeds/catalog.json`, filters `hidden == false`, shuffles without repeats for **Random Feed**, groups by `channel_id` for **Channels**, and streams `web_*.mp4` + `poster_*.jpg` directly from GCS (`9:16` full-bleed or `16:9` centered over synchronized blurred background).
2. **Selfie Ortho Preview & Approval (`+ Create` → SSH Server Mac API → GCS):**
   - Browser uploads selfie (`PNG`/`JPEG`/`WebP`, `<= 25 MiB`) to SSH Server Mac API (`POST /api/web/ortho/preview`).
   - Backend calls `synthesize_frontal_person_ortho(...)` and returns temporary preview image/ID (without writing to `refs/people/`).
   - On **Approve & Use** (`POST /api/web/ortho/approve`), backend writes the `1024×1024` PNG to `gs://<bucket>/refs/people/<name>.png` and returns the GCS object metadata + `public_url`.
   - On **Retry** (`POST /api/web/ortho/cancel`), backend discards the staged temp preview.
3. **Custom Scene & Character Swap Submission (`+ Create` → SSH Server Mac API → GCS FIFO Queue):**
   - Browser fetches shared library & channel list from SSH Server Mac API (`GET /api/web/library` / `GET /api/web/channels`, or directly from GCS if public) with `public_url` for thumbnails/audio/video previews.
   - For Character Swap video upload (`POST /api/web/upload/video`): browser pre-checks `duration <= 15.0s` locally (`<= 500 ms`); backend streams upload to a `0o600` temp file (`<= 16 MiB` buffer), runs `inspect_video_file_with_ffprobe(...)`, rejects `> 15.0s` (`+ 0.1s` tolerance) with `HTTP 400`, and uploads valid clips to `gs://<bucket>/refs/videos/`.
   - On **Submit** (`POST /api/web/submit/scene` or `POST /api/web/submit/swap`): backend validates all MiniMax-H3 caps (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined) or Swap invariants (`== 1` character, `1` video `<= 15.0s`, non-empty `target_description`), enqueues `PENDING_COMPILE` via `enqueue_website_submission_job(...)`, invokes `compile_website_custom_scene_submission(...)` / `compile_website_swap_submission(...)` + `transition_compiled_job_to_queued(...)` (or falls back to `sweep_pending_compile_jobs` if async), and returns `batch_job_id` + queue position.
   - Browser polls `GET /api/web/jobs/<batch_job_id>` for live status (`Queued — #N in line` → `Preparing Prompt` → `Rendering in Batch` → `Live in Feed!`) and links to watch the newly published video once `COMPLETED`.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Signature | Purpose & Return Contract |
|---|---|---|
| `platodoom/gcs_storage.py` | `resolve_gcs_runtime_config(config=None, env=None) -> Dict[str, Any]` | Resolves GCS bucket (`bucket`), project (`986841091516`), and credentials path. |
| `platodoom/gcs_storage.py` | `FilmsGCSStore(bucket=..., project_id=..., credentials_path=...)` | Thread-safe GCS REST client: `head_object`, `list_objects`, `get_bytes`, `get_json`, `put_bytes`, `put_file_streaming`, `put_json`, `cas_update_json`. |
| `platodoom/gcs_storage.py` | `GCS_PUBLIC_HOST`, `CATALOG_OBJECT_PATH`, `STUDIO_LOGO_OBJECT_PATH`, `encode_object_id(object_path)` | Canonical public GCS host (`https://storage.googleapis.com`), catalog path (`feeds/catalog.json`), logo path (`studio_assets/platodoom_logo.png`). |
| `platodoom/channels.py` | `ChannelGCSStore(gcs_store=...)` | `read_catalog()`, `list_channels()`, `list_reference_files(category=..., include_videos=..., include_voices=..., include_asset_subfolders=...)`, `list_channel_assets(channel_id)`. Note: `_item_from_gcs_ref_meta` emits `thumbnail_url`/`media_url` as `/api/gcs/...` relative paths—enrich with `public_url` for GitHub Pages. |
| `platodoom/channels.py` | `validate_clip_reference_caps(visual_refs, voice_refs=()) -> Dict[str, Any]` | Enforces `1..9` visual, `0..3` voice `<= 15.0s` (`+0.25s` tol), `<= 12` combined; raises `FilmsValidationError` (`HTTP 400`). |
| `platodoom/channels.py` | `validate_channel_id(channel_id: str) -> str`, `resolve_aspect_ratio_dimensions(raw_aspect, strict=True)` | Validates channel slug and resolves `"9:16"` (`768×1344`) / `"16:9"` (`1344×768`). |
| `platodoom/person_ortho.py` | `validate_input_image_bytes(data: bytes, filename: str, label: str) -> Dict[str, Any]` | Validates PNG/JPEG/WebP magic bytes, EXIF orientation, `>= 64×64` dims, monochrome detection. |
| `platodoom/person_ortho.py` | `synthesize_frontal_person_ortho(*, front_image_bytes, front_filename, pose="standing_neutral", api_key=None, output_dir=None, ...) -> Dict[str, Any]` | Runs Gemini frontal-ortho pipeline with single-person topology & full-color chroma gates; returns `{output_path, pose, resolution, size_bytes, output_sha256, latency_ms, attempts, ...}`. Raises `FatalGeminiAuthOrBillingError` / `TopologyValidationError`. |
| `platodoom/character_swap.py` | `inspect_video_file_with_ffprobe(file_path, filename="video.mp4", *, max_bytes=..., extract_thumbnail=True) -> Dict[str, Any]` | Validates `.mp4`/`.mov` magic bytes on disk (`<= 64 B` RAM) + runs `ffprobe` for `duration_sec`, `width`, `height`, `fps`, `has_audio`, `aspect_ratio`, `first_frame_jpeg`. |
| `platodoom/batch_queue.py` | `enqueue_website_submission_job(gcs, *, queue_kind, channel_id, submission_payload, submission_id=None) -> Dict[str, Any]` | Idempotently creates `PENDING_COMPILE` job in `queue/episodes/` or `queue/swap/` with `source="website"`, returning `{ok, created, batch_job_id, queue_kind, object_path, gcs_uri, job}`. |
| `platodoom/batch_queue.py` | `transition_compiled_job_to_queued(store, batch_job_id, *, queue_kind, compiled_manifest)` | Atomically transitions `PENDING_COMPILE` → `QUEUED` with compiled manifest attached. |
| `platodoom/batch_queue.py` | `resolve_batch_job_location(gcs, batch_job_id, *, queue_kind=None) -> Tuple[QueueKind, str]` & `list_batch_queue_jobs(gcs, ...)` | Locates a job in `queue/episodes/` or `queue/swap/` and lists FIFO positions/counts with generation-keyed LRU caching. |
| `platodoom/gemini_compiler.py` | `compile_website_custom_scene_submission(store, submission, *, channel_id=None, ...)` & `compile_website_swap_submission(store, submission, *, channel_id="character-swap", ...)` | Validates caps/duration, draws random Seed Bank scenario if blank, compiles `realism_30step` (`1` clip) or `swap_hero_30step` (`full_swap`, `sam_config.target_description`) via Gemini API. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 New Backend Module: SSH Server Mac Public Web API (`platodoom/web_api.py` + `scripts/web_api_server.py` + CLI hook)
- **Standalone `ThreadingHTTPServer` (`platodoom/web_api.py`):**
  - Completely independent of `platodoom/films.py` (`platodoom films` stays untouched on localhost).
  - Strict CORS middleware (`OPTIONS` preflight + `Access-Control-Allow-Origin` allowlist for the deployed GitHub Pages origin + `http://localhost:*` / `http://127.0.0.1:*` dev origins, rejecting disallowed origins cleanly).
  - Streaming multipart/raw upload handler using `0o600` temp files and `<= 16 MiB` RAM buffers with guaranteed `finally` cleanup.
  - Endpoints:
    - `GET /api/web/health`: Fast liveness & Gemini/GCS readiness check (used by `+ Create` to fail fast with offline banner).
    - `GET /api/web/channels` & `GET /api/web/library`: Wraps `ChannelGCSStore.list_channels`, `list_reference_files`, and `list_channel_assets`, enriching every item with `public_url` (`https://storage.googleapis.com/<bucket>/<object_path>`) so thumbnails/audio/video stream directly from GCS.
    - `POST /api/web/ortho/preview`, `GET /api/web/ortho/preview/<id>`, `POST /api/web/ortho/approve`, `POST /api/web/ortho/cancel`: Uses `person_ortho.validate_input_image_bytes` + `synthesize_frontal_person_ortho` (`<= 25 MiB` cap) and writes approved `1024×1024` PNG to `gs://<bucket>/refs/people/`.
    - `POST /api/web/upload/video`: Streams `.mp4`/`.mov` to `0o600` temp file, runs `inspect_video_file_with_ffprobe`, enforces **`duration_sec <= 15.0 + 0.1`** (`HTTP 400` if exceeded), and uploads to `gs://<bucket>/refs/videos/` with `public_url`.
    - `POST /api/web/submit/scene` & `POST /api/web/submit/swap`: Enforces all Spec 005 caps (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` combined; or `== 1` character, `1` video `<= 15.0s`, non-empty `target_description`), calls `enqueue_website_submission_job`, compiles via `compile_website_custom_scene_submission` / `compile_website_swap_submission` + `transition_compiled_job_to_queued` (leaving `PENDING_COMPILE` for cron sweep on transient compiler delay), and returns `batch_job_id` + `queue_position`.
    - `GET /api/web/jobs/<batch_job_id>`: Reads job state from `BatchQueueStore` / `resolve_batch_job_location` and computes live FIFO `queue_position` + `outputs` (`web_video_path`, `poster_path`) for the "Watch Video" button.
- **CLI & Runner:**
  - `scripts/web_api_server.py` (standalone runner for Cloudflare Tunnel / `launchd` on the SSH Server Mac) and optional `platodoom web-api` subcommand in `platodoom/cli.py`.

### 4.2 New Static Frontend: GitHub Pages Web App (e.g. `web/` + `.github/workflows/deploy-pages.yml`)
- **Zero Secrets:** Static HTML/CSS/ES-module JS (no API keys, no GCP service account JSON, no tokens). Configurable public GCS bucket name + public Cloudflare Tunnel API base URL.
- **Visual Identity (`docs/design_references/platodoom_ui_concept_01.jpg` & `platodoom/assets/platodoom_logo.png`):**
  - Copy `platodoom/assets/platodoom_logo.png` into static web assets so the Channels pediment header & splash state render the canonical wordmark.
  - Persistent 3-tab brushed-pewter hardware bottom dock (`[Random Feed | + Create | Channels]`) with raised dark-maroon/crimson `+ CREATE` pod and glowing cyan active LEDs.
  - Desktop nocturnal misty temple-forest outer theater backdrop; mobile `390×844` `60 fps` vertical snap-scroll with `<= 3` active `<video>` decoders mounted at once.
  - Uncropped `16:9` blurred-background video layer synchronized per slide and absent on `9:16` slides.
  - `+ Create` deck with curved CRT ortho preview viewport (`APPROVE` / `RETRY`), hardware rocker switches (`CUSTOM SCENE` / `CHARACTER SWAP`, `9:16` / `16:9`), live LCD cap counters, client-side `< 500 ms` `15.0s` video duration pre-check, required Character Swap target prompt, and live job status polling.
- **GitHub Pages Deployment:**
  - `.github/workflows/deploy-pages.yml` deploying the static `web/` directory to GitHub Pages.

### 4.3 Starter Content & Bucket Readiness
- **GCS Starter Pool (`refs/people/` & `refs/videos/`):** Ensure starter reference characters and `<= 15.0s` starter reference videos exist in the GCS bucket for first-time Character Swap visitors (Spec 005 §4.3.1), and ensure `feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`, and `refs/` are publicly readable (`allUsers` `roles/storage.objectViewer` or equivalent) for direct GCS streaming.

