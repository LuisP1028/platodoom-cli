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

