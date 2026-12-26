# Implementation Blueprint (Auto-Bridged Stage 2 for FS-039 Part 3 Run `20261226T220234-085-qwyl`)

## FS-039 PART 3 OF 3 Governance, UI/UX Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Public TikTok-Style Website}`). Preserve the existing Y2K brushed-pewter hardware x Greco-Roman temple aesthetic, zero-bundler vanilla ESM, zero secrets in `web/`, strict HTML escaping against XSS, and 100% offline GCS video browsing.
- **STRICT PART 3 SCOPE ONLY (Builds on Merged Part 1 & Part 2):**
  - **IN SCOPE:**
    1. **4-Tab Sculpted Hardware Bottom Dock (`web/index.html`, `web/css/shell.css` — §8.1):**
       - Expand `.hw-dock` cleanly to `[ FEED | + CREATE | CHANNELS | PROFILE ]` (`id="dock-btn-profile"`, `data-tab="profile"`, `#view-profile`).
       - Single horizontal row with zero wrapping, zero horizontal overflow, and zero clipped text across `320px`, `375px`, `390px`, and `430px` mobile viewports (`min-width: 0`, compact gap `<= 6px`, side padding `<= 10px`, responsive font sizing, touch height `>= 37px`), plus a subtle phosphor-cyan LED dot on `PROFILE` when authenticated.
    2. **API Client & GCS Catalog Attribution (`web/js/api-client.js`, `web/js/gcs-feed.js` — §6.2, §7):**
       - Add clean methods to `web/js/api-client.js` for `fetchMe()`, `register()`, `login()`, `loginWithGoogle()`, `completeGoogleSignup()`, `logout()`, `logoutAll()`, `linkGoogle()`, `linkPassword()`, `updateProfile()`, `uploadAvatar()`, `fetchProfileJobs()`, and `fetchPublicUser(handle)` — all sending `credentials: 'include'` + `X-Platodoom-Request: 1`.
       - Normalize optional `creator_user_id` and `creator_handle` (lowercase) in `web/js/gcs-feed.js` (`normalizeCatalogEntry`), preserving 100% compatibility with legacy entries.
    3. **`PROFILE` Tab & Public Creator Profiles (`web/js/profile-view.js` [NEW], `web/css/profile.css` [NEW], `web/js/app.js`, `web/js/state.js` — §8.2, §8.3):**
       - Boot `fetchMe()` in parallel at `t=0` with `fetchPublicCatalog(config)` and `checkHealth()` (NEVER blocking feed playback!). Support `?tab=profile` and `?u=<handle>` deep links + browser back/forward history cleanly.
       - **Signed Out View:** Single hardware-framed auth deck inside `.temple-scroll-well`: non-blocking async GIS "Continue with Google" button (gracefully omitted if `googleClientId` empty or script blocked; zero console error), 1-step `@username` picker when `status === 'needs_username'`, native Log In / Sign Up segmented toggle with concise no-email recovery disclosure, minimal Privacy Policy modal (for Google OAuth consent compliance), and clear offline LCD state when API is unreachable.
       - **Signed In Dashboard (`My Profile`):** Avatar/initials medallion, `display_name`, `@username`, bio, published video count, **Copy Profile Link** (`?u=<handle>`), **Edit Profile** drawer (`display_name`, `bio`, avatar upload `<= 5 MiB` client check + preview), **Account Security** (Link Google / Set Password / Sign Out / Sign Out All Devices), **Active & Recent Renders** strip (tab-scoped `8-10s` polling ONLY while `PROFILE` visible and active jobs exist; stops on blur/idle), and **My Videos** `9:16` poster grid tapping into a dedicated vertical reel with `BACK TO PROFILE`.
       - **Public Creator Profile (`?u=<handle>`):** Back button, creator avatar/initials, `display_name`, `@username`, bio, video count, Share Profile Link, and published video grid -> dedicated vertical reel. **Offline GCS Fallback:** If `GET /api/web/users/<handle>` fails/times out while `feeds/catalog.json` has `>= 1` videos for `creator_handle === handle`, render `@handle` header + full playable video grid with a subtle offline badge; if both API `404` and `0` GCS videos, render a clean "Creator not found" state with Back to Feed.
    4. **Clickable Verified `@handle` on Feed & `+ Create` Account/Quota Banner (`web/js/player.js`, `web/js/create-deck.js`, `web/css/feed.css`, `web/css/create.css` — §8.3, §8.4):**
       - In `web/js/player.js`: render `@<creator>` as a clickable button (`data-action="open-profile"`) ONLY when `entry.creator_handle` is non-empty (pausing video and opening `?u=<handle>`). Keep `Anonymous` and unverified legacy studio credits as non-clickable plain text.
       - In `web/js/create-deck.js`: show top account/quota banner (`Posting as @<username> · X/Y renders left today` when signed in; `Guest mode: X/1 free render · Sign in for @handle credit` with 1-tap `PROFILE` jump when signed out), remove/hide free-text manual Creator spoofing input for web users, and **preserve all draft fields** (scenario/prompt, refs, title, description) across `+ Create` <-> `PROFILE` switches — especially when handling `429 ANONYMOUS_QUOTA_EXCEEDED`!
       - Escape ALL user-supplied strings (`username`, `display_name`, `bio`, `title`, `description`) everywhere before DOM insertion.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Keep `platodoom/social_auth.py`, `platodoom/web_api.py`, `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/*.ipynb`, `server/*`, `platodoom/films.py`, `platodoom/afk/`, `platodoom/rsi/`, existing `.sandcastle/scan-plan-implement-fs003..038*.mts`, `.sandcastle/scan-plan-implement-fs039-part1.mts`, `.sandcastle/scan-plan-implement-fs039-part2.mts`, and stock `.sandcastle/*.md` untouched (only minimal surgical API fix if a real integration defect surfaces during Playwright E2E).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 3 frontend edits and Playwright/Node/pytest verification.
- **Runtime Verification Hygiene:** Run `node --check` on EVERY `web/js/*.js` + `web/config.js`, verify zero secrets & `<= 1.5 MiB` total `web/` footprint, write and run `tests/test_fs039_part3_profile_ui_and_e2e.py` (Node ESM checks + Python static/contract checks) + re-run `tests/test_fs033_wipe_and_metadata.py`, AND boot a real local static HTTP server for `web/` + real `WebApiHTTPServer` backed by a temp SQLite WAL DB + mock GCS catalog server and live-verify via scoped `playwright` MCP (`0` JS console errors): (a) inspect 4-tab dock at `320px`, `390px`, and `430px` widths proving single-row layout with zero wrap/overflow/clip, (b) native Sign Up -> Edit Profile -> Bio/XSS escape check -> Sign Out -> Log In, (c) `+ Create` guest 1-render banner & draft preservation across tab jump to `PROFILE`, (d) click verified `@handle` on feed slide -> opens `?u=<handle>` public profile -> plays creator reel -> `BACK TO PROFILE`, and (e) stop API server and reload `?u=<handle>` proving offline GCS fallback renders creator video grid cleanly! Close browsers and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_039.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T220234-085-qwyl/refined-specification.md`, `wayfinder/20261226T220234-085-qwyl/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T220234-085-qwyl/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# FS-039 Part 3 of 3 — System Architecture, Dataflow, Module Design & Execution DAG (`PLATODOOM WORLD` Frontend Profile Platform)

**Document Path:** `wayfinder/20261226T220234-085-qwyl/architecture-and-dag.md`  
**Run ID:** `20261226T220234-085-qwyl`  
**Branch:** `agent/architecture-planner-20261226T220234-085-qwyl`  
**Author Role:** `architecture-planner` (Unified Stage 2 Planner — sole Stage 2 owner; hands off to single-owner Stage 3 `architecture-implementer`)  
**Scope:** `functional_specification_039.md` **Part 3 of 3 ONLY** — §8 (4-Tab Sculpted Hardware Bottom Dock, `PROFILE` Tab States, Google GIS & Native Auth Deck, Signed-In Dashboard, Clickable Public Creator Profiles `?u=<handle>` with Offline GCS Fallback, `+ Create` Account/Quota Banner & Draft Preservation), §6.2 (Frontend GCS Catalog Normalization), §7 (Frontend API Client Alignment), §9 (Frontend Operational Budgets), §10 (E10, E13), and §11.2 (#5, #6).  
**Authoritative Vocabulary:** Strictly aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Architectural Boundaries, First-Principles Budgets & Invariants

### 1.1 Strict Scope Perimeter (Zero Backend Re-Architecture)
Merged Part 1 (`PLATODOOM WORLD` branding, `deploy-web.yml`, credentialed CORS) and Part 2 (`platodoom/social_auth.py`, `platodoom/web_api.py`, `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/*.ipynb`, `server/*`) are **locked read-only upstream contracts**.
- **Modified Frontend Files (10):**
  1. `web/index.html`
  2. `web/config.js`
  3. `web/assets/dock-shell.svg`
  4. `web/css/shell.css`
  5. `web/css/feed.css`
  6. `web/css/create.css`
  7. `web/js/gcs-feed.js`
  8. `web/js/api-client.js`
  9. `web/js/player.js`
  10. `web/js/create-deck.js`
  11. `web/js/app.js`
  *(Note: `web/js/state.js` and `web/js/channels-view.js` and `web/css/tokens.css` and `web/css/channels.css` require zero modifications and are reused as-is.)*
- **New Files (4):**
  1. `web/js/profile-view.js` — `ProfileViewController` (Signed-Out Auth Deck, Google GIS 1-step onboarding, Signed-In Dashboard, Public Creator Profile `?u=<handle>`, Offline GCS Fallback, Privacy Policy modal).
  2. `web/css/profile.css` — Mobile-first Y2K brushed-pewter hardware × Greco-Roman temple styles for all Profile surfaces.
  3. `web/privacy.html` — Minimal static zero-secret Privacy Policy page at `https://world.platodoom.com/privacy.html` (satisfying §4.2 #1 Google OAuth production consent screen requirements).
  4. `tests/test_fs039_part3_profile_ui_and_e2e.py` — Automated Node ESM unit tests, static/zero-secret/footprint checks, and live headless Chromium mobile Playwright E2E suite against real loopback `WebApiHTTPServer` + local static `web/` + mock GCS server.
- **Hard Prohibition:** Do NOT modify `platodoom/*`, `notebooks/*`, `server/*`, `web/js/state.js` (unneeded), or prior `.sandcastle/*` pipelines unless a verified live integration bug is empirically proven during Playwright E2E (and if so, isolate as a minimal surgical fix with regression test).

### 1.2 Empirically Grounded Operational & Physical Budgets

| Dimension | Measured Baseline | Part 3 Projected Budget | Hard Ceiling / Invariant |
|---|---|---|---|
| **Static `web/` Bundle Footprint** | `575,360 B` (`562 KiB`, `604 KB` on disk) | `~645 KB` (`+~70 KB` across `profile-view.js`, `profile.css`, `privacy.html`, incremental edits) | `<= 1.5 MiB` (`1,572,864 B`); `0` secrets; zero bundler; relative `./` and `../` paths |
| **Feed / Channels / `?u=<handle>` Video Playback** | `0` SSH Server Mac roundtrips | **`0` SSH Server Mac roundtrips** | `100%` playable when `api.platodoom.com` is offline / `502` / `503` / timed out |
| **Boot Critical Path (`t = 0`)** | 1 GCS catalog fetch + 1 non-blocking `/health` | 1 GCS catalog fetch + 2 parallel non-blocking API calls (`/health`, `/auth/me`) | `/auth/me` and `/health` NEVER block splash dismissal or feed playback |
| **Global `<video>` Decoder Ceiling** | `<= 3` decoders (`prev`, `active`, `next`) | **`<= 3` decoders globally** across `randomPlayer`, `channelPlayer`, `profilePlayer` | Inactive players call `deactivate()` + `destroyVideos()` on surface transition |
| **Catalog Creator Filter Cost** | `O(N)` normalize (`< 5 ms` for `N = 10,000`) | `O(N + K log K)` filter + sort (`< 1 ms` for `N = 2,000`) | Pure in-memory projection over normalized `catalog.entries` |
| **Active Renders Poll Cost** | N/A | `1` request per `9,000 ms` ONLY when `PROFILE` dashboard visible ∧ `!document.hidden` ∧ `activeJobs > 0` | `0` requests when hidden, on another tab, viewing `?u=<handle>`, logged out, or `activeJobs === 0` |
| **4-Tab Dock Mobile Geometry** | 3 buttons in `80px` dock | 4 buttons (`FEED`, `+ CREATE`, `CHANNELS`, `PROFILE`) single horizontal row across `320px`, `375px`, `390px`, `430px` | `0` wrap, `0` horizontal overflow (`scrollWidth <= clientWidth`), `0` text clipping, height `>= 37px` (`>= 44px` effective tap zone) |
| **XSS & Credential Perimeter** | Zero `localStorage` tokens | `HttpOnly; SameSite=Lax` cookie (`pd_session`) managed exclusively by browser; `escapeHtml()` on every user-supplied string; strict URL scheme check on avatars | Zero tokens in JS storage; zero unescaped HTML interpolation; zero `javascript:`/`data:` avatar URLs |

### 1.3 First-Principles 4-Tab Dock Width Proof (`320px` Narrowest Viewport)
Inside `.hw-dock` (`box-sizing: border-box`, `display: flex`, `flex-wrap: nowrap`, `align-items: center`, `height: calc(var(--dock-h) + var(--safe-bottom))`):
- At `320px` viewport (`< 380px`):
  - Horizontal padding: `8px` left + `8px` right = `16px`.
  - Inter-button gaps: `3 × 5px = 15px`.
  - Available flex content width: `320 - 16 - 15 = 289px`.
  - Flex weights (`flex: <w> 1 0; min-width: 0; padding: 0 3px; border: 1px solid; font-size: clamp(9.5px, 2.5vw, 11.5px); letter-spacing: 0.03em;`):
    - `#dock-btn-feed`: `flex: 0.78 1 0` → `289 × 0.78 / 4.16 = 54.2px` (`FEED` ≈ `27px` + `8px` pad/border = `35px` → **`19.2px` margin**).
    - `#dock-btn-create`: `flex: 1.15 1 0` → `289 × 1.15 / 4.16 = 79.9px` (`+ CREATE` ≈ `51px` + `8px` pad/border = `59px` → **`20.9px` margin**).
    - `#dock-btn-channels`: `flex: 1.16 1 0` → `289 × 1.16 / 4.16 = 80.6px` (`CHANNELS` ≈ `54px` + `8px` pad/border = `62px` → **`18.6px` margin**).
    - `#dock-btn-profile`: `flex: 1.07 1 0` → `289 × 1.07 / 4.16 = 74.3px` (`6px` LED dot + `3px` gap + `PROFILE` ≈ `46px` + `8px` pad/border = `63px` → **`11.3px` margin**).
- At `>= 380px` (`390px`, `416px` desktop frame, `430px`):
  - Padding widens to `10px` sides, `gap: 6px`, `letter-spacing: 0.05em`, `padding: 0 5px`, giving `>= 22px` spare margin on every button.
- Touch target hygiene: visible height `37px` (`39px` on `.dock-btn-create`), plus `::after` transparent hit-box extension (`inset: -4px 0`) guaranteeing `>= 45px` vertical touch zone without altering visual proportions or overlapping neighbors.

---

## 2. System Architecture, State Model & End-to-End Dataflow

### 2.1 High-Level Component & Dataflow Topology

```text
                        ┌────────────────────────────────────────────────────────┐
                        │  {GCS Single Source of Truth}                          │
                        │  https://storage.googleapis.com/<bucket>/              │
                        │   • feeds/catalog.json (+ creator_user_id/handle)      │
                        │   • web_<id>.mp4, poster_<id>.jpg                      │
                        └──────────────────────────┬─────────────────────────────┘
                                                   │ Direct CORS GET (0 API roundtrips,
                                                   │ 100% offline-resilient)
                                                   ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                             PLATODOOM WORLD SPA (`web/`)                                        │
│                                                                                                 │
│  ┌──────────────┐     ┌───────────────────────┐     ┌────────────────────────────────────────┐  │
│  │  config.js   │────▶│        app.js         │◀───▶│             state.js (store)           │  │
│  │  (zero-sec)  │     │  • boot() parallel    │     │  activeTab, activeChannelId,           │  │
│  └──────────────┘     │  • URL router/history │     │  viewingProfileHandle,                 │  │
│                       │  • 4-tab dock sync    │     │  profileFeedActive, previousSurface,   │  │
│                       │  • decoder lifecycle  │     │  muted, catalog, backendHealth,        │  │
│                       └─┬───────┬──────┬────┬─┘     │  backendChannels, auth, quota          │  │
│                         │       │      │    │       └───────────────────┬────────────────────┘  │
│        ┌────────────────┘       │      │    └──────────────┐            │ reactive subscribe    │
│        ▼                        ▼      ▼                   ▼            ▼                       │
│  ┌───────────┐          ┌────────────┐ ┌──────────┐ ┌──────────────┐ ┌────────────────────────┐ │
│  │ player.js │          │ channels-  │ │ create-  │ │ profile-     │ │     api-client.js      │ │
│  │ ×3 inst:  │          │  view.js   │ │ deck.js  │ │  view.js     │ │ credentials: 'include' │ │
│  │ random,   │          │            │ │          │ │              │ │ X-Platodoom-Request: 1 │ │
│  │ channel,  │          │            │ │ • quota  │ │ • Auth Deck  │ │ resolveAvatarUrl()     │ │
│  │ profile   │          │            │ │   banner │ │ • GIS lazy   │ └───────────┬────────────┘ │
│  │           │          │            │ │ • draft  │ │ • Dashboard  │             │              │
│  │ @handle ─┼───openPublicProfile───▶│ │   kept   │ │ • ?u=handle  │             │              │
│  └───────────┘          └────────────┘ └────┬─────┘ │ • ActiveJobs │             │              │
│                                             │       └──────┬───────┘             │              │
└─────────────────────────────────────────────┼──────────────┼─────────────────────┼──────────────┘
                                              │              │                     │
                                              ▼              ▼                     ▼
                        ┌─────────────────────────────────────────────────────────────────────────┐
                        │  SSH Server Mac Web API (`https://api.platodoom.com` / 127.0.0.1:<p>)   │
                        │  • Same-site HttpOnly `pd_session` cookie (host-only, SameSite=Lax)     │
                        │  • Private SQLite WAL (`~/.platodoom/social_auth.db`, 0600)             │
                        │  • Sanitized WebP Avatars (`GET /api/web/avatars/av_<hex>.webp`)        │
                        │  • Authoritative creator attribution + atomic quota reservation         │
                        └─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Canonical Reactive Store Schema (`web/js/app.js` → `createStore(...)`)
Extend the existing `store` state object cleanly with zero breaking renames to existing keys:

```js
{
  // Existing Part 1 keys (preserved verbatim)
  activeTab: 'feed',                  // 'feed' | 'create' | 'channels' | 'profile'
  activeChannelId: null,              // null | string (canonical channel_id when channel feed open)
  muted: true,                        // boolean (persisted across swipes & all 3 players)
  catalog: {
    entries: [],                      // NormalizedCatalogEntry[] (now with creator_user_id, creator_handle)
    channels: {},
    updated_at: null,
    empty: true,
  },
  backendHealth: {
    ok: false,
    online: false,
    status: 'checking',               // 'checking' | 'ready' | 'degraded' | 'offline' | 'unconfigured'
    google_auth_enabled: false,
    anon_render_limit: 1,
    anon_render_window_sec: 86400,
  },
  backendChannels: [],

  // New Part 3 keys
  auth: {
    status: 'checking',               // 'checking' | 'authenticated' | 'anonymous' | 'offline'
    authenticated: false,
    user: null,                       // PrivateUser | null
    error: '',
  },
  quota: null,                        // QuotaSummary | null:
                                      // { scope: 'user'|'anonymous', remaining, limit, window_sec, active_jobs, max_active_jobs }
  viewingProfileHandle: null,         // null (own profile/auth deck) | string (canonical lowercase handle for ?u=<handle>)
  profileFeedActive: false,           // boolean (true when #profile-feed-panel vertical reel is open)
  previousSurface: {                  // Return target for Public Profile Back button
    tab: 'feed',                      // 'feed' | 'create' | 'channels' | 'profile'
    channelId: null,
  },
}
```

### 2.3 End-to-End Runtime Dataflows

#### Flow 1: Parallel Non-Blocking Boot (`t = 0`)
1. `resolvePublicConfig()` reads overrides (`query > window > <meta> > defaults`).
2. Parse initial URL route (`parseRouteFromLocation(window.location.search)`):
   - Precedence: `?u=<handle>` > `?ch=<channel_id>` > `?tab=profile` > `?tab=create` > `?tab=channels` > `feed` (`?v=<video_id>`).
3. Launch **3 independent parallel operations at `t = 0`**:
   - **A (Blocking only splash, Direct GCS):** `fetchPublicCatalog(config)` → normalizes entries including `creator_user_id` & `creator_handle`.
   - **B (Non-blocking background):** `apiClient.checkHealth()` → updates `store.backendHealth`, reconciles bucket if non-explicit, loads `apiClient.fetchChannels()`.
   - **C (Non-blocking background):** `refreshAuthSession()` → `apiClient.fetchMe()` → updates `store.auth` + `store.quota` + dock cyan auth LED dot. On network/offline/unconfigured error, transitions `store.auth` cleanly to `{ status: 'offline', authenticated: false, user: null }` with **zero uncaught errors**.
4. As soon as **A** completes:
   - Hydrate `randomPlayer` (`buildShuffledDeck`), `channelsView`, and dismiss `#splash-overlay`.
   - Activate initial surface from parsed route (`replaceState` to normalize state object without adding redundant history entry).
   - If `?u=<handle>`, `openPublicProfile(handle, { pushHistory: false })` renders matching GCS videos immediately while `apiClient.fetchPublicUser(handle)` resolves in parallel!

#### Flow 2: Verified `@handle` Feed Tap → Public Creator Profile (`?u=<handle>`) → Creator Video Reel → Back
1. User watches a slide in `randomPlayer`, `channelPlayer`, or `profilePlayer`.
2. If `entry.creator_handle` is non-empty, `player.js` renders `<button data-action="open-profile" data-handle="<handle>">@<displayHandle></button>`. If empty (anonymous or unverified legacy studio credit), renders inert `<span class="lcd-creator-line">`.
3. Tapping verified `@handle`:
   - Stops event propagation (does not toggle video play/pause).
   - Calls `player.pauseAll()` and invokes `onProfileOpen(entry.creator_handle)`.
   - `app.js::openPublicProfile(handle, { pushHistory: true })`:
     - Captures `previousSurface` (unless already inside a public profile, preserving original origin tab).
     - Deactivates & destroys decoders on `randomPlayer`, `channelPlayer`, and `profilePlayer`.
     - Updates store `{ activeTab: 'profile', activeChannelId: null, viewingProfileHandle: canonicalHandle, profileFeedActive: false }`.
     - Updates URL via `history.pushState` to `?u=<canonicalHandle>` (stripping `v`, `ch`, `tab` while **preserving** `api`, `bucket`, `gcsHost`, `catalogUrl`, `googleClientId`).
     - Calls `profileView.openPublicProfile(canonicalHandle)` which renders GCS videos immediately (`filterEntriesByCreator`) and resolves `GET /api/web/users/<canonicalHandle>` in parallel:
       - `200`: full avatar + `display_name` + `@username` + `bio` + GCS video grid.
       - Offline/network/`5xx` ∧ `>= 1` GCS video: `@handle` header + subtle offline badge + full playable GCS video grid.
       - `404` ∧ `0` GCS videos: clean *"Creator `@<handle>` not found"* card + Back to Feed.
4. Tapping any tile in the creator's `9:16` video grid:
   - `app.js::openProfileFeed(entries, startVideoId)`:
     - Sets `profileFeedActive: true`, pauses Profile polling, hides `#profile-main-panel`, reveals `#profile-feed-panel` (`#btn-back-profile` + `#profile-feed-stage`).
     - Calls `profilePlayer.setEntries(entries, { startVideoId })` + `profilePlayer.activate()`.
5. Tapping `#btn-back-profile` (`BACK TO PROFILE`):
   - Calls `profilePlayer.deactivate(); profilePlayer.destroyVideos();`, hides `#profile-feed-panel`, shows `#profile-main-panel`, sets `profileFeedActive: false`, resumes Profile polling if viewing own dashboard.
6. Tapping `BACK` on Public Profile header (`closePublicProfile()`):
   - Clears `viewingProfileHandle`, updates URL cleanly via `pushState` (never calls blind `history.back()` which could exit the app on direct `?u=<handle>` arrival), and restores `previousSurface`.
7. Tapping `#dock-btn-profile` in the bottom dock at any time:
   - Always clears `viewingProfileHandle` and `profileFeedActive`, destroys `profilePlayer` videos, updates URL to clear `?u=`, and shows own `My Profile` Dashboard (if signed in) or Auth Deck (if signed out).

#### Flow 3: Guest `+ Create` Quota Limit (`429`) → Draft Preservation → Sign Up / Google Auth → Immediate Submit
1. Guest opens `+ Create`: top banner reads `"GUEST MODE: 1/1 FREE RENDER AVAILABLE · SIGN IN FOR @HANDLE CREDIT & HIGHER LIMITS"` with 1-tap `SIGN IN` button; manual `#create-creator-input` is removed (read-only badge shows `ANONYMOUS`).
2. Guest fills out scene/swap draft (refs, prompt, title, description) — stored in `createDeck.sceneDraft` / `createDeck.swapDraft`.
3. If guest hits `429 ANONYMOUS_QUOTA_EXCEEDED`:
   - `createDeck` preserves `sceneDraft` / `swapDraft` untouched, updates `store.quota` (`remaining: 0`), invokes `onAuthRefresh()`, and renders an inline alert with CTA button `"SIGN UP / CONTINUE WITH GOOGLE"`.
4. Guest taps CTA (or `PROFILE` dock tab) → completes Native Sign Up (`POST /api/web/auth/register`) OR Google GIS Sign-In (`POST /api/web/auth/google` → optional 1-step `@username` via `POST /api/web/auth/google/complete`).
5. On auth completion:
   - `app.js::handleAuthSuccess(user)` immediately sets `store.auth = { status: 'authenticated', authenticated: true, user, error: '' }`, updates `#dock-btn-profile.is-authenticated`, and calls `refreshAuthSession()` (`GET /api/web/auth/me`) to hydrate authoritative `store.quota` (`10/10`, `max_active_jobs: 2`).
6. User taps `+ CREATE` (or `"RETURN TO + CREATE"` shortcut toast/banner if coming from Create):
   - `createDeck.open()` sees `this.libraryLoaded === true` → does NOT reset `sceneDraft` or `swapDraft`, updates the banner live to `"POSTING AS @<username> · 10/10 RENDERS LEFT TODAY"`, and user immediately submits with zero re-entry!
7. On `200`/`202` submit: `createDeck` updates `store.quota.remaining` from `res.quota_remaining` and calls `onAuthRefresh()`.

#### Flow 4: Signed-In Dashboard (`My Profile`), Avatar Upload, Account Security & Bounded Active Renders Polling
1. Opening own `PROFILE` while authenticated renders Identity Header + collapsible Edit Profile/Security drawer + Active & Recent Renders strip + My Videos Grid.
2. **Edit Profile (`PATCH /api/web/profile`):** Sends `{ display_name, bio }` (never `username`); updates `store.auth.user` immediately on `200`.
3. **Upload Avatar (`POST /api/web/profile/avatar`):** Client validates `size <= 5 MiB` and raster extension/MIME (PNG/JPEG/WebP, rejecting SVG/HTML); uploads `FormData` field `avatar`; on `200`, updates `store.auth.user` (`avatar_url: "/api/web/avatars/av_<hex>.webp"`), renders resolved URL via `apiClient.resolveAvatarUrl(user.avatar_url)` with cache-safe immutable URL. Server `400 INVALID_IMAGE` / `413 PAYLOAD_TOO_LARGE` renders cleanly in `#profile-edit-alert`.
4. **Account Security:**
   - Password-only user (`providers: ['password']`) can click `LINK GOOGLE` (mounts GIS button in `#gis-link-slot` when configured) → `POST /api/web/auth/link/google` → updates `user.providers`.
   - Google-only user (`providers: ['google']`) can submit `ADD PASSWORD` (`8..128` chars + confirm) → `POST /api/web/auth/link/password` → updates `user.providers`.
   - `SIGN OUT` → `POST /api/web/auth/logout` (`body: {}`) → clears `auth.user`, stops job polling, calls `refreshAuthSession()` to re-hydrate guest quota.
   - `SIGN OUT ALL DEVICES` → `POST /api/web/auth/logout-all` (`body: {}`) → revokes all server sessions, clears `auth.user`, stops job polling, refreshes guest quota.
5. **Active & Recent Renders Strip (`GET /api/web/profile/jobs?limit=20`):**
   - Loaded on dashboard view mount/auth transition.
   - Maps backend statuses (`PENDING_COMPILE` → `COMPILING`, `QUEUED` → `QUEUED`, `CLAIMED`/`RENDERING`/`POST_PROCESSING` → `RENDERING`, `COMPLETED` → `COMPLETED`, `FAILED`/`CANCELLED` → `FAILED`).
   - Schedules a single `9,000 ms` `setTimeout` ONLY when `isVisible && !viewingProfileHandle && !profileFeedActive && authenticated && !document.hidden && hasActiveJobs`.
   - When a previously active job transitions to `COMPLETED`, triggers `onCatalogRefresh()` + `onAuthRefresh()` so the published clip immediately populates `My Videos Grid`!

---

## 3. Discrete Modules, Exact Interfaces & Function Responsibilities

### 3.1 `web/config.js` (Minimal Non-Breaking Extension)
- **Existing Exports Preserved:** `resolvePublicConfig()` returns all 14 existing keys verbatim (`gcsBucket`, `gcsPublicHost`, `apiBaseUrl`, `catalogUrl`, `googleClientId`, `explicitBucket`, `maxImageBytes`, `maxVideoBytes`, `maxSwapVideoSec`, `maxVisualRefs`, `maxVoiceRefs`, `maxVoiceDurationSec`, `voiceDurationToleranceSec`, `maxCombinedRefs`).
- **Addition:** Add `maxAvatarBytes: 5 * 1024 * 1024` (`5,242,880` bytes, matching `platodoom/social_auth.py::MAX_AVATAR_UPLOAD_BYTES`).
- **Node ESM Compatibility:** Zero DOM calls at module import time; guards `typeof document === 'undefined'` and `typeof window === 'undefined'`.

### 3.2 `web/js/gcs-feed.js` (Verified Attribution Normalization & Creator Filter)
- **DOM-Free Pure Module:** Must import and execute cleanly under Node ESM (`tests/test_fs033_wipe_and_metadata.py`).
- **Modified Function: `normalizeCatalogEntry(raw, config)`**
  - **Input:** Raw catalog JSON entry object `raw`, public `config`.
  - **Output:** Existing normalized entry object **plus**:
    - `creator_user_id: String(raw.creator_user_id ?? '').trim()` (`""` when absent/null)
    - `creator_handle: String(raw.creator_handle ?? '').trim().replace(/^@+/, '').toLowerCase()` (`""` when absent/null)
  - **Invariant:** All existing fields (`video_id`, `channel_id`, `creator`, `title`, `description`, `video_url`, `poster_url`, etc.) remain 100% identical for legacy entries.
- **New Exported Function: `filterEntriesByCreator(entries, { userId = '', handle = '' } = {})`**
  - **Input:** `entries: NormalizedCatalogEntry[]`, filter criteria `{ userId, handle }`.
  - **Logic:**
    - `normUid = String(userId || '').trim()`
    - `normHandle = String(handle || '').trim().replace(/^@+/, '').toLowerCase()`
    - If `!normUid && !normHandle`, returns `[]`.
    - Keeps entry iff `(normUid && entry.creator_user_id === normUid) || (normHandle && entry.creator_handle === normHandle)`. **NEVER** matches unverified `entry.creator` free text!
    - Sorts deterministic newest-first: `created_at` DESC (`localeCompare`), tie-break `video_id` ASC.
  - **Output:** `NormalizedCatalogEntry[]` (fresh array, does not mutate input).

### 3.3 `web/js/api-client.js` (Complete Part 2 Wire-Contract Alignment)
- **DOM-Free Pure Module:** Must import and execute cleanly under Node ESM (`tests/test_fs039_part1_domain_cors_and_tunnel.py`).
- **Shared Transport Invariants (already in `requestJson`):** `mode: 'cors'`, `credentials: 'include'`, `cache: 'no-store'`, `'X-Platodoom-Request': '1'`, automatic `Content-Type: application/json` for plain objects, omitted `Content-Type` for `FormData`, structured `ApiClientError(message, { status, code, details, offline })`.
- **Existing Methods Preserved:** `getBaseUrl`, `resolveUrl`, `checkHealth`, `fetchChannels`, `fetchLibrary`, `uploadOrthoPreview`, `approveOrthoPreview`, `cancelOrthoPreview`, `uploadSwapVideo`, `submitCustomScene`, `submitCharacterSwap`, `pollJobStatus`.
- **14 New Methods on `createApiClient(config)` Return Object:**

| Method Signature | HTTP Method & Path | Payload / Headers | Timeout | Return / Error Contract |
|---|---|---|---|---|
| `resolveAvatarUrl(avatarUrl)` | *(pure sync helper)* | — | — | Returns `""` for empty/unsafe schemes (`javascript:`, `data:`); passes through `https://`, `http://`, `blob:`; prefixes relative `/api/web/...` paths with `getBaseUrl()` (returns `""` without throwing if `apiBaseUrl` is empty). |
| `fetchMe()` | `GET /api/web/auth/me` | Cookie optional | `5000 ms` | `{ ok: true, authenticated: bool, user: PrivateUser \| null, quota: QuotaSummary }` |
| `register({ username, password, display_name })` | `POST /api/web/auth/register` | JSON `{ username, password, ...(display_name ? { display_name } : {}) }` | `15000 ms` | `201`: `{ ok: true, user: PrivateUser }` (sets `pd_session` cookie) |
| `login({ username, password })` | `POST /api/web/auth/login` | JSON `{ username, password }` | `15000 ms` | `200`: `{ ok: true, user: PrivateUser }` (sets `pd_session` cookie) |
| `loginWithGoogle(idToken)` | `POST /api/web/auth/google` | JSON `{ id_token: idToken }` | `15000 ms` | `200`: `{ ok: true, status: "authenticated", user }` OR `{ ok: true, status: "needs_username", pending_token, suggested_username, suggested_display_name }` |
| `completeGoogleSignup({ pending_token, username, display_name })` | `POST /api/web/auth/google/complete` | JSON `{ pending_token, username, ...(display_name ? { display_name } : {}) }` | `15000 ms` | `201`: `{ ok: true, user: PrivateUser }` (sets `pd_session` cookie) |
| `logout()` | `POST /api/web/auth/logout` | JSON `{}` | `8000 ms` | `200`: `{ ok: true }` (clears cookie) |
| `logoutAll()` | `POST /api/web/auth/logout-all` | JSON `{}` | `10000 ms` | `200`: `{ ok: true, revoked_count: number }` |
| `linkGoogle(idToken)` | `POST /api/web/auth/link/google` | JSON `{ id_token: idToken }` | `15000 ms` | `200`: `{ ok: true, providers: string[] }` |
| `linkPassword(password)` | `POST /api/web/auth/link/password` | JSON `{ password }` | `15000 ms` | `200`: `{ ok: true, providers: string[] }` |
| `updateProfile({ display_name, bio })` | `PATCH /api/web/profile` | JSON containing ONLY defined `display_name` / `bio` (NEVER `username`) | `10000 ms` | `200`: `{ ok: true, user: PrivateUser }` |
| `uploadAvatar(file)` | `POST /api/web/profile/avatar` | `FormData` field `avatar` (`file`, filename) + header `X-Upload-Filename` | `25000 ms` | `200`: `{ ok: true, avatar_url: string, user: PrivateUser }` |
| `fetchProfileJobs(limit = 20)` | `GET /api/web/profile/jobs?limit=<1..50>` | Cookie required | `10000 ms` | `200`: `{ ok: true, jobs: UserJobSummary[] }` |
| `fetchPublicUser(handle)` | `GET /api/web/users/<encodeURIComponent(cleanHandle)>` | Public (`@` stripped, lowercased) | `5000 ms` | `200`: `{ ok: true, profile: PublicUser }` or throws `ApiClientError(status: 404, code: 'USER_NOT_FOUND')` |

### 3.4 `web/js/player.js` & `web/css/feed.css` (Verified Clickable `@handle` & Profile Reel Mode)
- **DOM-Free Module Top-Level:** Preserves Node ESM importability (`formatChannelPillLabel`, `resolveCleanDisplayTitle`, plus new `formatCreatorAttribution`).
- **New Exported Pure Function: `formatCreatorAttribution(entry)`**
  - **Input:** `entry: NormalizedCatalogEntry`
  - **Output:** `{ clickable: boolean, handle: string, label: string, isAnonymous: boolean }`
    - If `entry.creator_handle` is non-empty → `{ clickable: true, handle: lowercaseHandle, label: '@' + (cleanCreator || lowercaseHandle), isAnonymous: false }`.
    - Else if `entry.creator` is non-empty → `{ clickable: false, handle: '', label: rawCreator.startsWith('@') ? rawCreator : '@' + rawCreator, isAnonymous: false }`.
    - Else → `{ clickable: false, handle: '', label: 'Anonymous', isAnonymous: true }`.
- **`FeedPlayerController` Updates:**
  - Constructor accepts `opts.onProfileOpen` (callback `(handle: string) => void`) and `opts.mode` (`'random' | 'channel' | 'profile'`).
  - `setEntries()` sets `aria-label` cleanly for `'profile'` mode (`'Creator profile video feed'`) and appropriate empty message.
  - `_buildSlideShell(entry, idx)`:
    - Calls `formatCreatorAttribution(entry)`.
    - When `attr.clickable === true`: renders `<button type="button" class="lcd-creator-line lcd-creator-btn" data-action="open-profile" data-handle="${escapeHtml(attr.handle)}" title="View ${escapeHtml(attr.label)} profile">${escapeHtml(attr.label)}</button>`.
    - Click listener: `ev.stopPropagation(); this.pauseAll(); if (this.onProfileOpen) this.onProfileOpen(attr.handle);`.
    - When `attr.clickable === false`: renders non-clickable `<span class="lcd-creator-line${attr.isAnonymous ? ' is-anonymous' : ''}">${escapeHtml(attr.label)}</span>`.
    - Channel jump button (`[data-action="jump-channel"]`): enabled when `(this.mode === 'random' || this.mode === 'profile') && this.onChannelJump`.
  - `_shareVideo(entry)`: clones `window.location.href`, deletes `u` and `tab`, sets `v = entry.video_id`, sets/deletes `ch` per mode, preserves runtime overrides (`api`, `bucket`, `gcsHost`, `catalogUrl`, `googleClientId`).
- **`web/css/feed.css` Additions:**
  - `.lcd-creator-btn`: inline-flex button reset, phosphor-cyan interactive accent (`color: var(--pd-cyan-hot)`), subtle underline-on-hover (`text-decoration-color: rgba(123, 216, 230, 0.55)`), `border-radius: 4px`, `padding: 1px 4px`, `margin-left: -4px`, hover/active background `rgba(94, 224, 245, 0.14)`, single-line ellipsis (`max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;`).

### 3.5 `web/js/profile-view.js` & `web/css/profile.css` (New Profile Platform Controller)
- **Exported Pure Helpers (DOM-free for direct Node ESM unit tests):**
  - `escapeHtml(str)` — escapes `&`, `<`, `>`, `"`, `'`.
  - `normalizeHandleInput(raw)` — trims, strips leading `@`, returns `{ raw, lower, valid, error }`, validating `^[A-Za-z0-9_]{3,24}$` and `[A-Za-z0-9]` presence.
  - `extractInitials(displayName, username)` — deterministic 1–2 char uppercase medallion initials (e.g. `"Plato Doom"` → `"PD"`, `"testcreator"` → `"TE"`).
  - `mapJobStatusPill(status, queuePosition)` — deterministic mapping:
    - `PENDING_COMPILE` → `{ label: 'COMPILING', tone: 'active' }`
    - `QUEUED` → `{ label: queuePosition ? 'QUEUED #' + queuePosition : 'QUEUED', tone: 'active' }`
    - `CLAIMED` | `RENDERING` | `POST_PROCESSING` → `{ label: 'RENDERING', tone: 'active' }`
    - `COMPLETED` → `{ label: 'COMPLETED', tone: 'done' }`
    - `FAILED` | `CANCELLED` → `{ label: 'FAILED', tone: 'failed' }`
  - `validateAvatarFile(file, maxBytes)` — enforces `size > 0 && size <= maxBytes` (`5 MiB`) and rejects SVG/HTML/non-raster MIME or extensions (`png`/`jpg`/`jpeg`/`webp` only).
- **Exported Class: `ProfileViewController(rootEl, opts)`**
  - **Constructor Dependencies (`opts`):**
    - `apiClient`, `config`, `store`, `onToast(msg, isError)`
    - `onAuthSuccess(user)` — updates store, dock auth LED, triggers `refreshAuthSession()`
    - `onAuthCleared()` — clears auth user, refreshes guest quota
    - `onOpenProfileFeed(entries, startVideoId)` — opens `#profile-feed-panel`
    - `onBackFromPublicProfile()` — restores `previousSurface` and cleans URL
    - `onOpenCreate()` — jumps to `+ CREATE`
    - `onOpenFeed()` — jumps to `FEED`
    - `onOpenMyDashboard()` — clears `viewingProfileHandle` to own `My Profile`
    - `onCatalogRefresh()` — refreshes GCS catalog when an active job reaches `COMPLETED`
    - `onAuthRefresh()` — calls `GET /api/web/auth/me` to sync quota/user
  - **Internal State:**
    - `isVisible: boolean`
    - `authMode: 'login' | 'signup'`
    - `authBusy: boolean`, `authError: string`
    - `loginDraft: { username, password }`, `signupDraft: { username, displayName, password, confirm }` *(preserved across non-fatal errors; password fields cleared immediately on auth success/logout!)*
    - `pendingGoogle: null | { pending_token, suggested_username, suggested_display_name, username, displayName }`
    - `editOpen: boolean`, `editBusy: boolean`, `avatarBusy: boolean`, `securityBusy: boolean`, `editError: string`, `editSuccess: string`
    - `jobs: UserJobSummary[]`, `jobsLoaded: boolean`, `jobsError: string`, `jobsPollTimer: number | null`, `prevActiveJobIds: Set<string>`
    - `publicProfile: { handle: string, status: 'idle'|'loading'|'ready'|'offline'|'not_found', profile: PublicUser | null, error: string }`, `_publicLoadSeq: number`
    - `gisState: 'idle' | 'loading' | 'ready' | 'unavailable'`, `_gisInitialized: boolean`, `_gisIntent: 'signin' | 'link'`, `_renderSeq: number`
    - `privacyModalOpen: boolean`
  - **Key Lifecycle Methods:**
    - `setVisible(visible: boolean)`: manages `isVisible`, starts/stops `visibilitychange` listener and Active Renders polling; triggers `loadJobs()` when becoming visible on own signed-in dashboard; triggers `render()`.
    - `openPublicProfile(handle: string)`: sets `publicProfile = { handle, status: 'loading', profile: null, error: '' }`, stops own-jobs polling, renders immediately (showing GCS videos right away if present), fetches `apiClient.fetchPublicUser(handle)` guarded by `++this._publicLoadSeq`, transitions to `'ready'` / `'not_found'` / `'offline'`, re-renders.
    - `openOwnProfile()`: clears `publicProfile`, resets transient errors, triggers `loadJobs()` if signed in, renders.
    - `loadJobs({ silent = false } = {})`: calls `apiClient.fetchProfileJobs(20)`, detects any previously active job transitioning to `COMPLETED` → triggers `onCatalogRefresh()` + `onAuthRefresh()`, schedules next `9000 ms` poll iff `_shouldPollJobs()` is true.
    - `_shouldPollJobs()`: `Boolean(this.isVisible && !this.store.getState().viewingProfileHandle && !this.store.getState().profileFeedActive && this.store.getState().auth?.authenticated && (typeof document === 'undefined' || document.visibilityState !== 'hidden') && this.jobs.some((j) => ACTIVE_JOB_STATUSES.has(String(j.status || '').toUpperCase())))`.
    - `_stopJobsPolling()`: clears timeout deterministically.
    - `_ensureGisReady()`: lazy-loads `https://accounts.google.com/gsi/client` (`async defer`, `6 s` timeout, silent error catch) ONLY if `config.googleClientId` is non-empty and `window.google?.accounts?.id` is absent; immediately returns `'ready'` if `window.google?.accounts?.id` is already present (supports live GIS and Playwright E2E stubs identically).
    - `_mountGisSlot(slotEl, intent)`: sets `this._gisIntent = intent`, initializes `window.google.accounts.id.initialize({ client_id: config.googleClientId, callback: (resp) => this._handleGoogleCredential(resp), ux_mode: 'popup' })` once, calls `window.google.accounts.id.renderButton(slotEl, { theme: 'filled_black', size: 'large', shape: 'pill', text: intent === 'link' ? 'continue_with' : 'continue_with', width: Math.min(300, Math.max(220, slotEl.clientWidth || 260)) })`.
    - `_handleGoogleCredential(response)`: routes `response?.credential` to `apiClient.loginWithGoogle(idToken)` (when `intent === 'signin'`) or `apiClient.linkGoogle(idToken)` (when `intent === 'link'`). On `status === 'needs_username'`, populates `this.pendingGoogle` and renders the 1-step `@username` card.
    - `render()`: dispatches cleanly across:
      1. `viewingProfileHandle` → `_renderPublicProfile()`
      2. `auth.status === 'checking'` → `_renderCheckingCard()`
      3. `!auth.authenticated` → `pendingGoogle ? _renderGoogleOnboarding() : _renderAuthDeck()`
      4. `auth.authenticated` → `_renderSignedInDashboard()`
      Plus optional accessible `#profile-privacy-modal` overlay when `privacyModalOpen === true`.
      **Note on focus safety:** Store subscription only triggers `render()` when `isVisible === true` AND a relevant slice (`auth`, `quota`, `catalog`, `backendHealth.online`, `viewingProfileHandle`) changed — and skips clobbering active text input focus inside Edit Profile or Auth forms unless authentication status itself changed!
  - **Key Stable DOM IDs & `data-action` Contracts (for Accessibility & Playwright E2E):**
    - `#view-profile`, `#profile-main-panel`, `#profile-view-root`, `#profile-feed-panel`, `#btn-back-profile`, `#profile-feed-stage`
    - `#profile-auth-deck`, `#gis-signin-slot`, `#auth-mode-login`, `#auth-mode-signup`
    - `#auth-login-form`, `#auth-login-username`, `#auth-login-password`, `#btn-auth-login`
    - `#auth-signup-form`, `#auth-signup-username`, `#auth-signup-display-name`, `#auth-signup-password`, `#auth-signup-confirm`, `#btn-auth-signup`
    - `#google-onboarding-form`, `#google-onboarding-username`, `#google-onboarding-display-name`, `#btn-google-complete`
    - `#profile-dashboard`, `#profile-identity-card`, `#profile-avatar-img` / `#profile-avatar-initials`, `#profile-display-name`, `#profile-handle-label`, `#profile-bio-text`
    - `#btn-profile-copy-link`, `#btn-profile-edit-toggle`, `#btn-profile-logout`
    - `#profile-edit-panel`, `#profile-edit-form`, `#profile-avatar-input`, `#btn-profile-avatar-upload`, `#profile-edit-display-name`, `#profile-edit-bio`, `#btn-profile-save`, `#profile-edit-alert`
    - `#gis-link-slot`, `#profile-link-password-form`, `#btn-profile-logout-all`
    - `#profile-jobs-section`, `#profile-jobs-list`
    - `#profile-videos-grid`, `[data-action="play-profile-video"]`
    - `#public-profile-view`, `#btn-public-profile-back`, `#public-profile-offline-badge`, `#public-profile-not-found`
    - `#profile-privacy-modal`

### 3.6 `web/js/create-deck.js` & `web/css/create.css` (Account Banner, Anti-Spoofing & Draft Preservation)
- **Constructor Additions:** Accept `onOpenProfile` (`(opts?: { focusSection?: string }) => void`) and `onAuthRefresh` (`() => Promise<void>`) in `CreateDeckController(rootEl, opts)`.
- **Store Subscription:** Subscribe to `store`: when `state.auth !== prev.auth` or `state.quota !== prev.quota`, call `this._patchAccountUi()` (updates `#create-account-banner` and `#create-attribution-badge` in-place without resetting input focus or losing cursor position!).
- **Lifecycle `open()` Update (Draft Preservation):**
  - If `!this.libraryLoaded`: behaves as before (render, `checkHealth()`, `_loadChannelsAndLibrary()`).
  - If `this.libraryLoaded`: renders immediately (preserving 100% of `sceneDraft` and `swapDraft` in memory!), refreshes `checkHealth()` and `onAuthRefresh()` in background, and only reloads library if previously offline (`!prevOnline && health.online`).
- **New UI Regions in `render()`:**
  1. **`#create-account-banner`** (top of `.console-plate`):
     - Authenticated: cyan LED + `"POSTING AS @${user.username}"` + `"${quota.remaining}/${quota.limit} RENDERS LEFT TODAY"` + optional active-jobs chip `"${active}/${max} ACTIVE"` (`data-action="open-profile-jobs"`).
     - Guest: amber/cyan LED + `"GUEST MODE: ${remaining}/${limit} FREE RENDER${limit === 1 ? '' : 'S'} AVAILABLE · SIGN IN FOR @HANDLE CREDIT & HIGHER LIMITS"` (or `"GUEST LIMIT REACHED (0/${limit}) · SIGN IN TO KEEP CREATING"`) + button `<button type="button" class="create-banner-cta" data-action="open-auth">SIGN IN</button>`.
  2. **Metadata Box (`.create-meta-box`):**
     - Remove `<input id="create-creator-input">`!
     - Full-width `#create-title-input` + `#create-attribution-badge` (`"CREDIT: @<username> (VERIFIED)"` or `"CREDIT: ANONYMOUS · SIGN IN FOR @HANDLE"`).
     - Keep `#create-description-input` intact.
  3. **Actionable 429 Inline Alert (`this.inlineAlertAction`):**
     - When `_handleSubmit()` catches `ApiClientError`:
       - `err.code === 'ANONYMOUS_QUOTA_EXCEEDED'`: preserves draft untouched; sets `store.quota` remaining to `0`; triggers `onAuthRefresh()`; renders alert + `<button type="button" class="hw-pill-btn is-cyan" data-action="open-auth">SIGN UP / CONTINUE WITH GOOGLE</button>`.
       - `err.code === 'USER_ACTIVE_JOB_LIMIT'`: triggers `onAuthRefresh()`; renders alert + `<button type="button" class="hw-pill-btn is-cyan" data-action="open-profile-jobs">VIEW ACTIVE RENDERS</button>`.
       - `err.code === 'USER_QUOTA_EXCEEDED'`: triggers `onAuthRefresh()`; renders clear retry-window message.
     - When `_handleSelfieSelected()` catches `429 RATE_LIMITED`: displays sign-in CTA inside `.crt-error-box` (`data-action="open-auth"`).
  4. **Submission Payload & Post-Submit Quota Sync:**
     - Sends `creator: ''` (authoritatively overridden server-side).
     - On `200`/`202` response: if `typeof res.quota_remaining === 'number'`, patches `store.quota.remaining = res.quota_remaining` immediately and calls `onAuthRefresh()`.
  5. **FS-036 Contract Invariant:** Preserves `data-action="scene-frames"`, `data-action="chip-role"`, and keeps `chain_from_previous` completely absent.

### 3.7 `web/js/app.js` (4-Tab Orchestration, Auth Boot, Deep Links & History Router)
- **URL Routing Helpers:**
  - `PRESERVED_OVERRIDE_PARAMS = ['api', 'bucket', 'gcsHost', 'catalogUrl', 'googleClientId']`
  - `parseRouteFromSearch(searchStr)` → `{ u, ch, v, tab }` (canonicalizes `u` by stripping `@` and lowercasing).
  - `buildRouteUrl({ u = null, ch = null, v = null, tab = null } = {})` → clones `window.location.href`, deletes `['u', 'ch', 'v', 'tab']`, sets only requested route params, keeps all `PRESERVED_OVERRIDE_PARAMS` untouched!
  - `syncBrowserUrl(routeSpec, { mode = 'push' } = {})` → pushes or replaces history state only when the target URL string differs from `window.location.href`.
- **Auth Session Synchronization (`refreshAuthSession()`):**
  - Calls `apiClient.fetchMe()`.
  - On success: updates `store.setState({ auth: { status: res.authenticated ? 'authenticated' : 'anonymous', authenticated: Boolean(res.authenticated), user: res.user || null, error: '' }, quota: res.quota || null })` and calls `updateDockUi()`.
  - On `ApiClientError` (`offline` / `API_NOT_CONFIGURED` / network failure): updates `store.setState({ auth: { status: 'offline', authenticated: false, user: null, error: err.message } })` without throwing or logging console errors!
- **4-Tab Dock & View Orchestration:**
  - Wires `#view-profile`, `#profile-main-panel`, `#profile-feed-panel`, `#btn-back-profile`, `#profile-feed-stage`, `#profile-view-root`, `#dock-btn-profile`.
  - Instantiates `profilePlayer` (`mode: 'profile'`, `onChannelJump`, `onProfileOpen`, `onOpenCreate`, `onToast`) and `profileView` (`ProfileViewController`).
  - Wires `onProfileOpen: (handle) => openPublicProfile(handle)` onto `randomPlayer`, `channelPlayer`, AND `profilePlayer` (where clicking the currently open public handle closes the reel back to the profile card).
  - `updateDockUi()`:
    - Highlights active tab across all 4 buttons (`dockFeed`, `dockCreate`, `dockChannels`, `dockProfile`) with `aria-pressed`.
    - Toggles `els.dockProfile.classList.toggle('is-authenticated', Boolean(auth.authenticated))` to illuminate the phosphor-cyan LED dot when signed in.
  - **Decoder Lifecycle Invariant (`deactivateAllPlayers(destroyTargets)`):**
    - Switching to `feed`: `channelPlayer.deactivate(); channelPlayer.destroyVideos(); profilePlayer.deactivate(); profilePlayer.destroyVideos(); randomPlayer.activate();`
    - Switching to `create` or `channels` directory or `profile` main panel: deactivate all 3 players and destroy `channelPlayer` & `profilePlayer` videos (`randomPlayer` pauses cleanly; when entering `channel` feed or `profile` feed, `randomPlayer.destroyVideos()` too so global `<video>` count never exceeds `3`!).
  - **`window.addEventListener('popstate', ...)`:** Re-applies `parseRouteFromSearch(window.location.search)` with `{ historyMode: 'none' }` so browser Back/Forward works seamlessly across `?u=<handle>`, `?ch=<cid>`, `?tab=profile`, `?tab=create`, `?tab=channels`, and `feed`.

### 3.8 `web/index.html`, `web/assets/dock-shell.svg`, `web/css/shell.css`, `web/privacy.html`
- **`web/index.html`:**
  - Preserves ALL existing `<meta>` tags verbatim in exact attribute order (`platodoom-gcs-bucket`, `platodoom-gcs-host`, `platodoom-api-base`, `platodoom-google-client-id`) for `.github/workflows/deploy-web.yml` injection regex compatibility.
  - Preserves `<title>PLATODOOM WORLD</title>`, `aria-label="PLATODOOM WORLD Media Deck"`, `aria-label="Loading PLATODOOM WORLD"`, `alt="PLATODOOM WORLD"`, and IDs `dock-btn-feed`, `dock-btn-create`, `dock-btn-channels`.
  - Adds `<link rel="stylesheet" href="./css/profile.css" />`.
  - Adds `<section class="deck-view" id="view-profile" data-view="profile" aria-label="User Profile and Account" hidden>` with `#profile-main-panel` (`header.profile-lintel` + `.temple-body-frame` + `.column-rail.left` + `#profile-view-root.temple-scroll-well` + `.column-rail.right`) and `#profile-feed-panel` (`hidden`, `#btn-back-profile.back-channels-btn` labeled `BACK TO PROFILE` + `#profile-feed-stage.feed-stage`).
  - Adds 4th dock button `#dock-btn-profile` (`data-tab="profile"`, `aria-pressed="false"`) containing `<span class="dock-auth-dot" aria-hidden="true"></span><span>PROFILE</span>`.
- **`web/assets/dock-shell.svg`:**
  - Broadens the sculpted top metallic crest smoothly across the inner deck (`x=84..336`) so all 4 buttons sit symmetrically framed within the Y2K pewter bezel while preserving the exact Headspace palette, corner rivets, louver ribs, and bottom-right crimson graffiti tag.
- **`web/css/shell.css`:**
  - Implements the 4-tab responsive dock geometry proven in §1.3 (`flex-wrap: nowrap`, `gap: 5px` / `6px`, `padding: 18px 8px ...`, weighted flex bases, `clamp(9.5px, 2.5vw, 11.5px)`, `::after` `>= 44px` tap extension, `.dock-auth-dot` LED states).
- **`web/privacy.html`:**
  - Lightweight (~2.5 KB) static dark-temple styled Privacy Policy page describing zero-email native accounts, optional Google Sign-In (`openid`, `email`, `profile` used strictly for identity authentication on `api.platodoom.com`), host-only `HttpOnly` session cookies, private server-side storage (never published to public GCS), and public `@handle` profile fields (`username`, `display_name`, `bio`, `avatar`). Zero secrets, zero external scripts.

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module Dependency Graph (Strictly Acyclic)

```text
Level 0 (Zero-DOM Pure Foundations & Static Assets):
  web/config.js
  web/js/state.js                    (unchanged)
  web/assets/dock-shell.svg
  web/privacy.html

Level 1 (Data / Wire / Media Primitives — DOM-Free Imports):
  web/js/gcs-feed.js                 (depends on: config shape)
  web/js/api-client.js               (depends on: config shape)
  web/js/player.js                   (depends on: store, normalized entry shape)

Level 2 (Layout Chrome & View Styles):
  web/css/shell.css                  (depends on: tokens.css, dock-shell.svg)
  web/css/feed.css                   (depends on: tokens.css)
  web/css/create.css                 (depends on: tokens.css)
  web/css/profile.css                (depends on: tokens.css)
  web/index.html                     (depends on: all CSS files)

Level 3 (Feature View Controllers):
  web/js/create-deck.js              (depends on: api-client.js, config.js, store)
  web/js/profile-view.js             (depends on: api-client.js, gcs-feed.js, player.js [resolveCleanDisplayTitle], config.js, store)

Level 4 (SPA Entry Orchestrator):
  web/js/app.js                      (depends on: config.js, state.js, gcs-feed.js, api-client.js, player.js, channels-view.js, create-deck.js, profile-view.js, index.html DOM IDs)

Level 5 (Live Verification & Regression Suite):
  tests/test_fs039_part3_profile_ui_and_e2e.py
  Existing suites: test_fs033, test_fs035, test_fs036, test_web_api, test_fs039_part1, test_fs039_part2
```

### 4.2 Stage 3 Execution DAG (Sequential Phases vs Parallel Batches)

Because Stage 3 runs with a single owner (`architecture-implementer`), independent file writes within each phase can be batched in parallel turns while strictly respecting upstream contract dependencies between phases:

```text
[Phase A — Parallel Pure Foundations & Shell Assets]
  ├── A1: Update web/config.js (+ maxAvatarBytes)
  ├── A2: Update web/js/gcs-feed.js (creator_user_id/handle + filterEntriesByCreator)
  ├── A3: Update web/js/api-client.js (+ 14 auth/profile/users/avatar methods)
  ├── A4: Update web/assets/dock-shell.svg + web/css/shell.css (4-tab responsive dock)
  └── A5: Create web/privacy.html
              │
              ▼
[Phase B — Parallel Shell Markup, Feed Attribution & Profile Styling]
  ├── B1: Update web/index.html (4th #view-profile, #dock-btn-profile, profile.css link)
  ├── B2: Update web/js/player.js + web/css/feed.css (formatCreatorAttribution, clickable @handle, profile mode)
  └── B3: Create web/css/profile.css (auth deck, dashboard, edit drawer, jobs strip, 2/3-col 9:16 grid, public profile, privacy modal)
              │
              ▼
[Phase C — Parallel Feature View Controllers]
  ├── C1: Create web/js/profile-view.js (ProfileViewController + pure helpers + lazy GIS + bounded jobs poll + offline fallback)
  └── C2: Update web/js/create-deck.js + web/css/create.css (account/quota banner, remove manual creator input, 429 CTAs, draft preservation)
              │
              ▼
[Phase D — Sequential Entry Orchestration]
  └── D1: Update web/js/app.js (parallel auth/me boot, 4-tab state, profilePlayer + profileView wiring, ?u=/?tab=profile deep links, history pushState/popstate, <=3 decoder enforcement)
              │
              ▼
[Phase E — Fast Static, Syntax, Footprint & Zero-Secret Gate]
  └── E1: Run `node --check web/config.js web/js/*.js`, verify `web/` <= 1.5 MiB, run verbatim deploy-web.yml meta-injection + secret audit
              │
              ▼
[Phase F — Test Suite Creation & Live Runtime Verification]
  ├── F1: Write tests/test_fs039_part3_profile_ui_and_e2e.py (Node ESM unit tests + live loopback Playwright mobile E2E)
  ├── F2: Run `/opt/anaconda3/bin/python -m unittest tests/test_fs039_part3_profile_ui_and_e2e.py` (all live mobile viewports & offline fallback!)
  ├── F3: Run live Playwright MCP visual/DOM inspection across 320px, 375px, 390px, 430px against loopback web + WebApiHTTPServer + mock GCS (0 console errors; verify dock geometry, sign-up/edit/XSS/avatar/logout/login, guest 429 draft preservation, clickable @handle -> ?u= -> reel -> BACK TO PROFILE, API stop -> offline GCS fallback)
  └── F4: Run full zero-regression suite (test_fs033, test_fs035, test_fs036, test_web_api, test_fs039_part1, test_fs039_part2, test_fs039_part3) & clean up temp servers / `.playwright-mcp/`
```

---

## 5. Verification Plan & Objectively Measurable `{correct required outputs}`

Stage 3 implementation is `{sufficient}` ONLY when all of the following live checks pass with **zero `{errors}`** and **zero console errors**:

1. **Syntax, Bundle & Zero-Secret Hygiene:**
   - `node --check web/config.js web/js/*.js` exits `0`.
   - Total `web/` directory byte footprint `<= 1,572,864` bytes (`1.5 MiB`).
   - Verbatim `.github/workflows/deploy-web.yml` meta injection (`count == 1` for all 3 `<meta>` tags) and zero-secret scan pass `100%`.
2. **DOM-Free Node ESM Unit Verification (`tests/test_fs039_part3_profile_ui_and_e2e.py`):**
   - `gcs-feed.js`: `normalizeCatalogEntry` extracts `creator_user_id` & lowercase `creator_handle` (empty strings for legacy entries); `filterEntriesByCreator` matches strictly by verified `creator_user_id`/`creator_handle` (never unverified `creator`) and sorts newest-first.
   - `api-client.js`: all 14 new methods send exact HTTP verbs, routes, `credentials: 'include'`, `X-Platodoom-Request: '1'`, JSON/FormData headers; `resolveAvatarUrl` resolves relative `/api/web/...` against `apiBaseUrl`, preserves `https://`, rejects `javascript:`/`data:`, and returns `""` without throwing when unconfigured.
   - `player.js`: `formatCreatorAttribution` marks verified `creator_handle` clickable (`@handle`) and legacy/anonymous entries strictly non-clickable.
   - `profile-view.js`: `escapeHtml`, `normalizeHandleInput`, `mapJobStatusPill`, `validateAvatarFile` pass edge-case vectors (`<script>`, `___`, 25-char handles, `.svg` rejection, `> 5 MiB` rejection).
3. **Live Headless Chromium Mobile Playwright E2E (Both Loopback Servers Bound Strictly to `127.0.0.1` for Real `SameSite=Lax` Cookies):**
   - **4-Tab Dock Geometry (`320px`, `375px`, `390px`, `430px`):** All 4 buttons (`#dock-btn-feed`, `#dock-btn-create`, `#dock-btn-channels`, `#dock-btn-profile`) share a single horizontal row (`Math.abs(btnA.y - btnB.y) <= 6`), zero horizontal overflow (`document.documentElement.scrollWidth <= window.innerWidth`), zero button text clipping (`btn.scrollWidth <= btn.clientWidth + 1`), height `>= 37px`.
   - **Native Auth, Profile Edit, XSS Escape & Avatar Lifecycle:**
     - Sign Up (`@TestCreator`, password, confirm) → sets real `HttpOnly` `pd_session` cookie → `#dock-btn-profile.is-authenticated` cyan dot visible → Edit `display_name` & `bio` containing `<img src=x onerror=alert(1)>` → renders literally as escaped text (`0` script execution, `0` injected `<img>`) → Upload valid PNG avatar (`200 image/webp` rendered via resolved `/api/web/avatars/...`) → Reject SVG avatar cleanly → Active Renders strip renders live job statuses → Sign Out → Log In seamlessly.
   - **Google GIS 1-Step Onboarding Mock (`window.google.accounts.id`):**
     - Inject mock `window.google.accounts.id` + real backend RS256 test keypair (`?googleClientId=...`) → tap GIS trigger → backend returns `needs_username` → 1-step `@username` card confirms handle (`POST /api/web/auth/google/complete`) → authenticated session established with cookie.
   - **`+ Create` Guest Quota, Anti-Spoofing & Draft Preservation:**
     - Guest sees `1/1` free render banner and zero manual `#create-creator-input` → enters draft prompt/title/description → triggers `429 ANONYMOUS_QUOTA_EXCEEDED` → clicks CTA to `PROFILE` → signs up → switches back to `+ CREATE` → banner shows `POSTING AS @<username>` AND all draft fields remain 100% preserved!
   - **Clickable Verified `@handle`, Public Profile (`?u=<handle>`), Reel & Offline GCS Fallback:**
     - On Feed slide: verified video renders clickable `[data-action="open-profile"]`; anonymous/unverified legacy video renders non-clickable `<span>`.
     - Clicking verified `@handle` pauses feed, updates URL to `?u=<handle>` (preserving `?api=` and `?catalogUrl=` overrides), loads public profile, taps video tile to launch `#profile-feed-panel` (`<= 3` `<video>` elements globally), taps `BACK TO PROFILE` cleanly.
     - **Offline Resilience Proof:** Shut down loopback `WebApiHTTPServer` → reload `/?u=<handle>&api=...&catalogUrl=...` → `@handle` header + subtle offline badge + playable GCS video grid render cleanly with **zero uncaught JS exceptions and zero console errors**!
4. **Full Zero-Regression Suite (`/opt/anaconda3/bin/python -m unittest`):**
   - `tests/test_fs033_wipe_and_metadata.py`
   - `tests/test_fs035_social_full_parity.py`
   - `tests/test_fs036_long_clips_keyframes_chaining.py`
   - `tests/test_web_api.py`
   - `tests/test_fs039_part1_domain_cors_and_tunnel.py`
   - `tests/test_fs039_part2_auth_quotas_and_attribution.py`
   - `tests/test_fs039_part3_profile_ui_and_e2e.py`
   - Clean workspace: all temporary servers/browsers terminated, zero `.playwright-mcp/` files left behind.

