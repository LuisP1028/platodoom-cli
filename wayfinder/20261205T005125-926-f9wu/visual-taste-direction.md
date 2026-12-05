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
