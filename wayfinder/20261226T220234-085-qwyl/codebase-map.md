# FS-039 Part 3 of 3 — Codebase & Dataflow Map (`PLATODOOM WORLD` Frontend Profile Platform)

**Run ID:** `20261226T220234-085-qwyl`  
**Branch:** `agent/codebase-mapper-20261226T220234-085-qwyl` (built on merged Part 1 & Part 2 commit `2544086`)  
**Target Specification Scope:** `functional_specification_039.md` **Part 3 of 3 ONLY** — §8 (4-Tab `PROFILE` Hardware UI, Google GIS & Native Auth Deck, Signed-In Dashboard, Clickable Public Creator Profiles `?u=<handle>`, Offline GCS Fallback, `+ Create` Account/Quota Banner & Draft Preservation), §9 [frontend operational budgets], §10 E10/E13, and §11.2 #5/#6 (Verified Attribution & Public Profiles Browser E2E + Zero Regressions).  
**Authoritative Glossary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).  
**Strict Backend Boundary:** **DO NOT** re-architect merged Part 1 or Part 2 backend/notebook/server modules (`platodoom/social_auth.py`, `platodoom/web_api.py`, `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/*.ipynb`, `server/*`) unless a tiny non-breaking bug fix is empirically proven necessary during live Playwright E2E.

---

## 1. Current Project Shape, Entry Points & Runtime Environment

### 1.1 Active Frontend Workspace (`web/` — `604 KB` total; budget `<= 1.5 MiB`)
Vanilla HTML5 + CSS3 + ES Modules (`<script type="module">`), **zero bundler**, relative `./` and `../` paths throughout, deployed via `.github/workflows/deploy-web.yml` (`actions/deploy-pages@v4`) with automated `<meta>` injection and zero-secret audit.

```text
web/
├── index.html                  # Entry HTML: PLATODOOM WORLD title/meta, 3-view stack, 3-tab .hw-dock
├── config.js                   # Zero-secret runtime config resolver (query > window > <meta> > defaults)
├── assets/                     # Static visual chrome (~375 KB total)
│   ├── column-rail.svg         # Greco-Roman stone side columns (20px rails)
│   ├── create-lintel.svg       # + Create top lintel header (54px)
│   ├── dock-shell.svg          # Sculpted pewter bottom hardware dock silhouette (viewBox 420x92)
│   ├── pediment-header.svg     # Channels pediment header (150px)
│   ├── pewter-grain.webp       # Y2K brushed metal overlay texture
│   ├── platodoom_logo.png      # Canonical PLATODOOM wordmark (238 KB)
│   ├── stone-patina.webp       # Weathered temple stone multiply texture
│   └── temple-backdrop.webp    # Desktop (>=768px only) theater backdrop (114 KB)
├── css/
│   ├── tokens.css              # Design tokens (--pd-*, --dock-h: 80px, --rail-w: 20px, bevels/shadows)
│   ├── shell.css               # Theater frame, .temple-body-frame, .temple-scroll-well, .hw-dock, .dock-btn
│   ├── feed.css                # Virtualized feed slides, 16:9 blur stage, .lcd-hud-strip, .lcd-creator-line
│   ├── create.css              # + Create console plate, CRT ortho viewport, ref tray, metadata inputs, submit pod
│   └── channels.css            # Channels pediment + riveted media-cartridge cards
└── js/
    ├── app.js                  # Entry module: boot(), store, players, tab switching, deep-link routing
    ├── state.js                # Lightweight reactive store (`createStore`)
    ├── gcs-feed.js             # Direct GCS catalog fetch, `normalizeCatalogEntry`, shuffle, channel directory
    ├── api-client.js           # Credentialed CORS HTTP client (`credentials: 'include'`, `X-Platodoom-Request: 1`)
    ├── player.js               # Virtualized `FeedPlayerController` (strictly <= 3 <video> decoders)
    ├── channels-view.js        # `ChannelsViewController` cartridge directory renderer
    └── create-deck.js          # `CreateDeckController` (Custom Scene + Character Swap + CRT ortho + job poll)
```

### 1.2 Verified Local Execution & Browser Verification Runtime
Empirical environment probes established:
- **Node.js:** `/opt/homebrew/bin/node` (`v24.9.0`) — used for `node --check` syntax checks and direct ESM unit testing (`node --input-type=module -e ...`).
- **Python + Playwright + Part 2 Crypto Deps:** `/opt/anaconda3/bin/python` (`Python 3.12`) has `playwright`, `PyJWT` (`jwt`), `cryptography`, `Pillow` (`PIL`), and `PyYAML` installed! (Note: `/opt/homebrew/bin/python3` lacks `jwt` and `playwright`; `~/.platodoom/venv/bin/python` lacks `playwright`.)
- **Cached Playwright Chromium Binaries:** Present locally at `~/Library/Caches/ms-playwright/` (`chromium-1260`, `chromium_headless_shell-1260`, `ffmpeg-1013`), enabling offline-capable live headless Chromium mobile Playwright E2E across `320px`, `375px`, `390px`, and `430px` viewports without downloading browsers.
- **Unittest Invocation:** `tests/` has no `__init__.py`; run via `/opt/anaconda3/bin/python -m unittest discover -s tests -p "test_*.py" -v`.

### 1.3 Deployment & Zero-Secret CI Contract (`.github/workflows/deploy-web.yml`)
- Injects optional non-secret `<meta>` values into `web/index.html` using exact regex:
  `(<meta\s+name="<meta_name>"\s+content=")[^"]*(")` for:
  1. `platodoom-gcs-bucket`
  2. `platodoom-api-base`
  3. `platodoom-google-client-id`
  **Invariant:** Preserve all 3 `<meta>` tags in `web/index.html` with exact attribute ordering (`name="..." content="..."`), or CI fails fast (`count != 1`).
- Scans every non-media file under `web/` for `AIza...`, PEM private keys, GCP service account JSON, `Bearer <24+>`, and `GOCSPX-...` (`Google OAuth Client Secret`). Zero secrets may ever appear in `web/`.

---

## 2. Merged Part 2 Backend Wire Contract (Read-Only Alignment)

Inspected directly in `platodoom/web_api.py` (L1442–1730, L2432–3010, L3240–3900) and `platodoom/social_auth.py` (L1–230, L320–420, L1140–1240, L1555–2560).

### 2.1 CORS, Cookies, and CSRF Rules (`WebApiHTTPHandler`)
- **CORS:** Echoes exact allowlisted `Access-Control-Allow-Origin` + `Access-Control-Allow-Credentials: true` + `Vary: Origin`. Allows `GET, POST, PATCH, DELETE, OPTIONS` and headers `Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request`. Default origins: `https://world.platodoom.com`, `https://*.github.io`, plus loopback `http://localhost:*` / `http://127.0.0.1:*`.
- **Session Cookie (`pd_session`):** Host-only (zero `Domain=`), `HttpOnly; SameSite=Lax; Path=/api/web/; Max-Age=2592000`, plus `Secure` when HTTPS / non-loopback.
  - **CRITICAL Local Playwright E2E Same-Site Requirement:** In Chromium, `http://127.0.0.1:<web_port>` and `http://127.0.0.1:<api_port>` are **same-site** (both IP `127.0.0.1`), and `_is_https_request()` returns `False` so `Secure` is omitted and `SameSite=Lax` cookies persist across all `GET`/`POST`/`PATCH` fetches! Conversely, mixing `localhost` and `127.0.0.1` is cross-site and will drop `SameSite=Lax` cookies on `POST`/`PATCH`. **Always bind both static frontend server and `WebApiHTTPServer` to `127.0.0.1` in local Playwright tests.**
- **CSRF Gates (`_enforce_csrf_for_mutation`, L3286–3326):**
  - Any cookie-bearing mutation (`POST`/`PATCH`/`DELETE`) requires a valid allowlisted `Origin` header (`403 CSRF_ORIGIN_REQUIRED`).
  - JSON routes require `Content-Type: application/json` (logout/logout-all also accept `X-Platodoom-Request: 1` with empty body; passing `body: {}` satisfies both).
  - Authenticated multipart uploads (`POST /api/web/profile/avatar`, `ortho/preview`, `upload/video`) require `X-Platodoom-Request: 1` (`403 CSRF_HEADER_REQUIRED`). `web/js/api-client.js` already sends `credentials: 'include'` and `'X-Platodoom-Request': '1'` on every request.

### 2.2 Complete Endpoint Matrix & Exact JSON DTOs

| Method & Route | Request Body / Params | Success Status & Exact JSON Payload | Error Statuses & Machine Codes |
|---|---|---|---|
| `GET /api/web/health` | — | `200`: `{ ok, status, bucket, gcs_public_host, gcs_configured, gcs_reachable, gemini_configured, ffprobe_available, auth_enabled: true, google_auth_enabled: bool, anon_render_limit: int, anon_render_window_sec: int, max_swap_video_sec, max_image_upload_bytes, max_video_upload_bytes, timestamp }` | `403 ORIGIN_NOT_ALLOWED` |
| `GET /api/web/auth/me` | Optional `pd_session` cookie | `200`: `{ ok: true, authenticated: bool, user: PrivateUser \| null, quota: QuotaSummary }` | `403 ORIGIN_NOT_ALLOWED` |
| `POST /api/web/auth/register` | `{ username, password, display_name? }` | `201` + `Set-Cookie`: `{ ok: true, user: PrivateUser }` *(does NOT include `quota`; call `/auth/me` after)* | `400 INVALID_USERNAME`, `400 RESERVED_USERNAME`, `400 WEAK_PASSWORD`, `400 VALIDATION_ERROR`, `409 USERNAME_TAKEN`, `429 REGISTRATION_RATE_LIMITED` |
| `POST /api/web/auth/login` | `{ username, password }` | `200` + `Set-Cookie`: `{ ok: true, user: PrivateUser }` | `401 INVALID_CREDENTIALS`, `403 ACCOUNT_DISABLED`, `429 LOGIN_RATE_LIMITED` |
| `POST /api/web/auth/google` | `{ id_token }` | `200`: either `{ ok: true, status: "authenticated", user: PrivateUser }` (+ `Set-Cookie`) OR `{ ok: true, status: "needs_username", pending_token, suggested_username, suggested_display_name }` (no cookie) | `400 GOOGLE_AUTH_UNCONFIGURED`, `401 INVALID_GOOGLE_TOKEN`, `403 ACCOUNT_DISABLED`, `429 RATE_LIMITED` |
| `POST /api/web/auth/google/complete` | `{ pending_token, username, display_name? }` | `201` + `Set-Cookie`: `{ ok: true, user: PrivateUser }` *(note: `409 USERNAME_TAKEN` does NOT consume `pending_token`, allowing retry)* | `400 INVALID_USERNAME`, `400 RESERVED_USERNAME`, `401 PENDING_TOKEN_INVALID_OR_EXPIRED`, `409 USERNAME_TAKEN`, `409 IDENTITY_ALREADY_LINKED`, `429 RATE_LIMITED` |
| `POST /api/web/auth/logout` | `{}` | `200` + clears cookie (`Max-Age=0`): `{ ok: true }` | `403 CSRF_ORIGIN_REQUIRED` |
| `POST /api/web/auth/logout-all` | `{}` (cookie req) | `200` + clears cookie: `{ ok: true, revoked_count: int }` | `401 AUTH_REQUIRED`, `403 CSRF_ORIGIN_REQUIRED` |
| `POST /api/web/auth/link/google` | `{ id_token }` (cookie req) | `200`: `{ ok: true, providers: string[] }` | `400 GOOGLE_AUTH_UNCONFIGURED`, `401 AUTH_REQUIRED`, `401 INVALID_GOOGLE_TOKEN`, `409 IDENTITY_ALREADY_LINKED`, `429 RATE_LIMITED` |
| `POST /api/web/auth/link/password` | `{ password }` (cookie req) | `200`: `{ ok: true, providers: string[] }` | `401 AUTH_REQUIRED`, `400 WEAK_PASSWORD`, `409 PASSWORD_ALREADY_SET` |
| `PATCH /api/web/profile` | `{ display_name?, bio? }` (cookie req; MUST NOT include `username`) | `200`: `{ ok: true, user: PrivateUser }` | `400 VALIDATION_ERROR`, `401 AUTH_REQUIRED`, `404 USER_NOT_FOUND`, `429 RATE_LIMITED` |
| `POST /api/web/profile/avatar` | `multipart/form-data` field `avatar` (`<= 5 MiB`, JPG/PNG/WebP) + `X-Platodoom-Request: 1` | `200`: `{ ok: true, avatar_url: "/api/web/avatars/av_<32hex>.webp", user: PrivateUser }` | `400 INVALID_IMAGE`, `413 PAYLOAD_TOO_LARGE`, `401 AUTH_REQUIRED`, `429 RATE_LIMITED` |
| `GET /api/web/avatars/<id>.webp` | Public | `200` `image/webp` (`Cache-Control: public, max-age=86400, immutable`, `X-Content-Type-Options: nosniff`) | `404 AVATAR_NOT_FOUND` |
| `GET /api/web/profile/jobs?limit=20` | Cookie req (`limit` `1..50`) | `200`: `{ ok: true, jobs: UserJobSummary[] }` (active jobs hydrated with live GCS `status`, `status_label`, `queue_position`, `progress`, `outputs`, `error`) | `401 AUTH_REQUIRED` |
| `GET /api/web/users/<handle>` | Public (case-insensitive, `@` stripped) | `200`: `{ ok: true, profile: PublicUser }` | `404 USER_NOT_FOUND` |
| `POST /api/web/submit/{scene,swap}` | Existing FS-035/036 payload (server overrides `creator`/`creator_handle`/`creator_user_id` from session or `""`/`null`) | `200` (inline compile) or `202` (deferred): existing payload + `creator_handle`, `creator_user_id`, `quota_remaining` | Existing `400`/`503` + `429 ANONYMOUS_QUOTA_EXCEEDED`, `429 USER_QUOTA_EXCEEDED`, `429 USER_ACTIVE_JOB_LIMIT` |

**Exact DTO Shapes:**
- **`PrivateUser` (8 keys):** `{ user_id, username, username_lower, display_name, bio, avatar_url, providers: ("password"|"google")[], created_at }`
- **`PublicUser` (7 keys — strict minimization):** `{ user_id, username, username_lower, display_name, bio, avatar_url, created_at }`
- **`QuotaSummary` (6 keys):** `{ scope: "user"|"anonymous", remaining: int, limit: int, window_sec: int, active_jobs: int, max_active_jobs: int }`
- **`UserJobSummary`:** `{ batch_job_id, episode_id, job_kind: "episodes"|"swap", channel_id, title, status, creator_handle, gcs_output_prefix, created_at, updated_at, status_label?, queue_position?, progress?, outputs?, error? }`
  - Backend active statuses (`ACTIVE_JOB_STATUSES`): `PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`.
  - Terminal statuses: `COMPLETED`, `FAILED`, `CANCELLED`.
- **Error Wire Envelope (`SocialAuthError.to_payload()` & `WebApiError`):** `{ ok: false, error, error_code, code, status_code, message, details?: { retry_after_sec?, limit?, remaining?, window_sec?, active_jobs?, max_active_jobs? } }`.
- **Relative Avatar URL Contract:** `avatar_url` is stored and returned as a **relative API path** (`"/api/web/avatars/av_<32hex>.webp"`). Because the frontend runs on `https://world.platodoom.com` (or `http://127.0.0.1:<web_port>`) while avatars are served by `https://api.platodoom.com` (or `http://127.0.0.1:<api_port>`), the frontend **MUST** resolve relative `/api/web/...` avatar paths against `apiClient.getBaseUrl()` (leaving full `https://` / `http://` / `blob:` URLs untouched, and returning `""` cleanly without throwing when `apiBaseUrl` is empty).

---

## 3. End-to-End Current Runtime Dataflow & Storage

1. **Boot (`web/js/app.js:boot()`, L216–303):**
   - Reads URL query params (`?v=`, `?ch=`, `?tab=`) and resolves zero-secret config via `resolvePublicConfig()` (`?bucket=`, `?gcsHost=`, `?api=`, `?catalogUrl=`, `?googleClientId=` > `window.__PLATODOOM_PUBLIC_CONFIG__` > `<meta>` > defaults).
   - Fires **in parallel at `t=0`**:
     - `fetchPublicCatalog(config)` directly against `{GCS Single Source of Truth}` (`feeds/catalog.json` or `?catalogUrl=`) — **0 Server Mac roundtrips**, never blocked by `api.platodoom.com`.
     - Non-blocking `apiClient.checkHealth()` → stores `backendHealth`, optionally reconciles bucket if not explicit, and loads `/api/web/channels` into `backendChannels`.
   - Hydrates `randomPlayer` (non-repeating Fisher-Yates shuffled deck via `buildShuffledDeck`) and `channelsView` (`buildChannelDirectory`), dismisses `#splash-overlay`, and activates the initial surface (`?ch=` > `?tab=create` > `?tab=channels` > `feed`).
   - **Gap:** Does not yet parse `?u=<handle>` or `?tab=profile`, does not fetch `GET /api/web/auth/me` in parallel at boot, has no `profilePlayer` or `ProfileViewController`, and does not manage `history.pushState`/`popstate`.

2. **Catalog Projection & Normalization (`web/js/gcs-feed.js`):**
   - Part 2 (`platodoom/gcs_storage.py:3171,3496,3696`) already writes `creator_user_id` (`string | null`) and `creator_handle` (`string`, canonical lowercase or `""`) onto every `feeds/catalog.json` entry alongside `creator`.
   - **Gap:** `normalizeCatalogEntry(raw, config)` (`web/js/gcs-feed.js:40–85`) does **NOT** yet copy `creator_user_id` or `creator_handle` onto normalized entries! Currently those fields are dropped at normalization time.

3. **Vertical Video Feed Playback (`web/js/player.js`):**
   - `FeedPlayerController` maintains strictly `<= 3` mounted `<video>` elements (`activeIndex - 1`, `activeIndex`, `activeIndex + 1`), native `9:16` edge-to-edge playback, and slide-scoped `16:9` blurred poster + `160x90` rAF canvas mirror.
   - `app.js` instantiates two controllers (`randomPlayer` in `#random-feed-stage`, `channelPlayer` in `#channel-feed-stage`) and calls `deactivate()` on both whenever switching tabs so only 1 surface plays at a time.
   - `_buildSlideShell(entry, idx)` (`player.js:244–295`) currently renders creator credit as a non-interactive `<span class="lcd-creator-line">` regardless of whether `creator_handle` is verified.
   - **Gap:** Needs verified `@handle` interactive `<button data-action="open-profile">` vs plain non-clickable text when `creator_handle` is empty, `onProfileOpen` callback, and `mode: 'profile'` support for profile video reels.

4. **`+ Create` Draft State & Submission (`web/js/create-deck.js`):**
   - `CreateDeckController` holds `this.sceneDraft` and `this.swapDraft` in memory on the controller instance (automatically surviving tab switches because `app.js` only hides `#view-create` and calls `stopAudioAudition()`).
   - Currently renders `#create-creator-input` (manual free-text creator box), displays no account/quota banner, does not subscribe to `store` auth/quota updates, and handles `429 ANONYMOUS_QUOTA_EXCEEDED` / `USER_QUOTA_EXCEEDED` / `USER_ACTIVE_JOB_LIMIT` only as a generic alert string with no 1-tap jump to `PROFILE` sign-in.

5. **State Storage Perimeter:**
   - **Client:** Reactive in-memory store (`web/js/state.js`) + browser-managed `HttpOnly` `pd_session` cookie (inaccessible to JS; zero `localStorage` tokens!).
   - **Public GCS:** `feeds/catalog.json` + media assets (public read-only, zero auth/PII).
   - **SSH Server Mac SQLite WAL:** `~/.platodoom/social_auth.db` + `~/.platodoom/avatars/` (private `0600`, accessed strictly via `api.platodoom.com`).

---

## 4. Existing Modules, Functions & Test Contracts to Reuse & Preserve

### 4.1 Reusable Frontend Primitives
| File | Symbol / Signature | Purpose & Reuse Guidance |
|---|---|---|
| `web/config.js` | `resolvePublicConfig()` (L27–79) | Already returns `googleClientId` alongside `gcsBucket`, `gcsPublicHost`, `apiBaseUrl`, `catalogUrl`, limits. Optionally add `maxAvatarBytes: 5 * 1024 * 1024` (non-breaking). |
| `web/js/state.js` | `createStore(initialState)` → `{ getState, setState, subscribe }` | Extend initial state in `app.js` with `auth`, `quota`, `viewingProfileHandle`, `profileFeedActive`, `previousTab`. |
| `web/js/api-client.js` | `ApiClientError(message, { status, code, details, offline })`, `createApiClient(config)` → `requestJson(path, { method, body, headers, timeoutMs })` | Reuse `requestJson` directly for all 13 new auth/profile/users endpoints (`credentials: 'include'`, `X-Platodoom-Request: '1'`, `Content-Type: application/json`, and `FormData` handling are already wired!). Add non-throwing `resolveAvatarUrl(path)`. |
| `web/js/gcs-feed.js` | `normalizeCatalogEntry(raw, config)` (L40–85), `fetchPublicCatalog(config)` (L87–128), `buildChannelDirectory(...)` | Extend `normalizeCatalogEntry` to expose `creator_user_id` & `creator_handle`; add exported `filterEntriesByCreator(entries, { userId, handle })` for both `My Videos Grid` and `?u=<handle>` public profile grids. |
| `web/js/player.js` | `FeedPlayerController(containerEl, opts)` (L76–671), `formatChannelPillLabel(entry)`, `resolveCleanDisplayTitle(rawTitle, videoId)` | Reuse `FeedPlayerController` directly as a 3rd instance (`profilePlayer`, `mode: 'profile'`) inside `#profile-feed-stage` with `#btn-back-profile` reusing `.back-channels-btn` styling! Keep module top-level DOM-free. |
| `web/css/shell.css` & `web/css/feed.css` | `.temple-body-frame`, `.column-rail`, `.temple-scroll-well`, `.back-channels-btn`, `.back-channels-dot`, `.lcd-toast` | Reuse exact Greco-Roman column framing + scroll well inside `#profile-main-panel` and exact `.back-channels-btn` hardware pill for `#btn-back-profile`. |
| `web/css/create.css` | `.console-plate`, `.hw-pill-btn`, `.hw-pill-btn.is-cyan`, `.hw-pill-btn.is-crimson`, `.create-meta-input`, `.create-meta-textarea`, `.create-inline-alert`, `.create-offline-banner`, `.queue-step-led` | Reuse or mirror these Y2K pewter + phosphor-cyan LCD primitives in `web/css/profile.css` so `PROFILE` matches the exact visual language with zero bloat. |

### 4.2 Existing Automated Test Contracts That MUST Remain 100% Green
1. **`tests/test_fs033_wipe_and_metadata.py::TestPlatodoomSocialWebStaticContracts` (L1275–1330):**
   - Asserts `<meta name="platodoom-gcs-bucket" content="platodoom-films" />` in `web/index.html`.
   - Runs `node --check` on `web/js/gcs-feed.js`, `web/js/player.js`, `web/js/create-deck.js`, `web/js/api-client.js`.
   - Imports `formatChannelPillLabel`, `resolveCleanDisplayTitle` from `web/js/player.js` and `normalizeCatalogEntry` from `web/js/gcs-feed.js` directly in **DOM-less Node ESM** and asserts `creator`, `title`, `description`.
2. **`tests/test_fs039_part1_domain_cors_and_tunnel.py::test_04_static_branding_and_node_esm_config_and_api_client` (L424–568):**
   - Asserts `<title>PLATODOOM WORLD</title>`, `<meta name="platodoom-gcs-bucket" content="platodoom-films" />`, `<meta name="platodoom-google-client-id" content="" />`, `aria-label="PLATODOOM WORLD Media Deck"`, `aria-label="Loading PLATODOOM WORLD"`, `alt="PLATODOOM WORLD"`, and DOM IDs `dock-btn-feed`, `dock-btn-create`, `dock-btn-channels` in `web/index.html`.
   - Imports `web/config.js` and `web/js/api-client.js` in Node ESM, asserting all 14 config fields and `credentials: 'include'` + `X-Platodoom-Request: '1'` across `checkHealth`, `approveOrthoPreview`, `uploadOrthoPreview`.
3. **`tests/test_fs039_part1_domain_cors_and_tunnel.py::test_05_deploy_web_workflow_meta_injection_and_zero_secret_audit` (L570–660):**
   - Executes verbatim `.github/workflows/deploy-web.yml` meta injection + zero-secret audit against `web/`.
4. **`tests/test_fs036_long_clips_keyframes_chaining.py::test_studio_and_public_js_v8_syntax_and_zero_public_chaining_ui` (L925–950):**
   - Runs `node --check` on **every** `web/js/*.js` file (including any new `web/js/profile-view.js`!).
   - Asserts `chain_from_previous` is absent and `data-action="scene-frames"` & `data-action="chip-role"` are present in `web/js/create-deck.js`.
5. **Existing Regression Suites (§11.2 #6):**
   - `tests/test_web_api.py`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`, `tests/test_fs036_long_clips_keyframes_chaining.py`, `tests/test_fs039_part1_domain_cors_and_tunnel.py`, `tests/test_fs039_part2_auth_quotas_and_attribution.py`.

---

## 5. Required Code Edits, New Components, Geometry Budgets & Callers

### 5.1 Modified Existing Files

| File | Required Changes | Upstream Callers / Downstream Consumers |
|---|---|---|
| **`web/index.html`** | 1. Link `<link rel="stylesheet" href="./css/profile.css" />`.<br>2. Add 4th `<section class="deck-view" id="view-profile" data-view="profile" aria-label="User Profile and Account" hidden>` containing `#profile-main-panel` (lintel/header + `.temple-body-frame` + `.column-rail.left` + `.temple-scroll-well#profile-view-root` + `.column-rail.right`) AND `#profile-feed-panel` (hidden, with `#btn-back-profile.back-channels-btn` labeled `BACK TO PROFILE` and `#profile-feed-stage.feed-stage`).<br>3. Expand `nav.hw-dock` to 4 buttons preserving existing IDs: `#dock-btn-feed`, `#dock-btn-create`, `#dock-btn-channels`, and **new `#dock-btn-profile`** (`data-tab="profile"`, `aria-pressed="false"`) with `<span class="dock-auth-dot" aria-hidden="true"></span><span>PROFILE</span>`.<br>4. Note on GIS script (§9 / §8.2): prefer lazy dynamic injection of `<script src="https://accounts.google.com/gsi/client" async defer>` from `profile-view.js` ONLY when `config.googleClientId` is non-empty and `window.google?.accounts?.id` is not already defined (prevents spurious offline/ad-block console errors when unconfigured while supporting live GIS and Playwright stubs). | `deploy-web.yml` meta injector & secret scan; `web/js/app.js`; `test_fs033` & `test_fs039_part1` static HTML assertions. |
| **`web/css/shell.css`** *(and optionally `web/assets/dock-shell.svg`)* | **4-Tab Dock Responsive Geometry (`320px`, `375px`, `390px`, `430px`):**<br>- Tighten `.hw-dock` horizontal padding to `8px` (`padding: 18px 8px calc(12px + var(--safe-bottom))`), `gap: 5px` (`6px` on `>=390px`), keeping `--dock-h: 80px` and single row (`flex-wrap: nowrap`).<br>- Adjust `.dock-btn` to `font-size: clamp(9.5px, 2.5vw, 11.5px)`, `letter-spacing: 0.04em` (`0.02em` at `<=350px`), `padding: 0 4px`, `height: 38px` (with expanded vertical hit zone `>=44px` via `::after` or padding), `white-space: nowrap`, `overflow: hidden`.<br>- Proportional flex weights so `CHANNELS` and `+ CREATE` never clip at `320px`: e.g., `#dock-btn-feed` (`flex: 0.85`), `.dock-btn-create` (`flex: 1.12`, `margin-top: -2px` or widened crest in `dock-shell.svg`), `#dock-btn-channels` (`flex: 1.13`), `#dock-btn-profile` (`flex: 1.0`).<br>- **First-principles 320px proof:** `320 - 16 (pad) - 15 (3×5px gaps) = 289px` → widths `~60px / ~79px / ~80px / ~70px`; `CHANNELS` (8 chars × ~6.3px = ~50.4px + 8px pad + 2px border ≈ `60.4px <= 80px`), `PROFILE` + `6px` dot + `4px` gap ≈ `59px <= 70px` → **0 wrapping, 0 clipping, 0 horizontal overflow**!<br>- Add `.dock-auth-dot` (hidden by default; visible phosphor-cyan LED glow when `#dock-btn-profile.is-authenticated`, high-contrast dark-ringed dot when also `.is-active`). | `web/index.html`; verified via live Playwright bounding-box & `scrollWidth <= clientWidth` checks at `320px`, `375px`, `390px`, `430px`. |
| **`web/js/gcs-feed.js`** | 1. In `normalizeCatalogEntry(raw, config)`: add `creator_user_id: String(raw.creator_user_id ?? '').trim()` and `creator_handle: String(raw.creator_handle ?? '').trim().replace(/^@+/, '').toLowerCase()`.<br>2. Export `filterEntriesByCreator(entries, { userId = '', handle = '' })` matching by `creator_user_id` first (if provided) or canonical lowercase `creator_handle`, returning newest-first sorted entries (`created_at` DESC, `video_id` ASC). | `web/js/player.js`, `web/js/profile-view.js`, `web/js/app.js`, `tests/test_fs033_wipe_and_metadata.py` (Node ESM). |
| **`web/js/api-client.js`** | Add 14 methods to `createApiClient(config)`: `fetchAuthMe()`, `registerNative({ username, password, display_name })`, `loginNative({ username, password })`, `authGoogle(idToken)`, `completeGoogleSignup({ pending_token, username, display_name })`, `logout()`, `logoutAll()`, `linkGoogle(idToken)`, `linkPassword(password)`, `updateProfile({ display_name, bio })`, `uploadAvatar(file)`, `fetchProfileJobs(limit = 20)`, `fetchPublicUser(handle)`, and non-throwing `resolveAvatarUrl(avatarUrl)`. | `web/js/app.js`, `web/js/profile-view.js`, `web/js/create-deck.js`, `tests/test_fs039_part1` (Node ESM). |
| **`web/js/player.js` & `web/css/feed.css`** | 1. Accept `onProfileOpen` callback and `mode: 'profile'` in `FeedPlayerController`.<br>2. In `_buildSlideShell(entry, idx)`: when `entry.creator_handle` is non-empty, render `<button type="button" class="lcd-creator-line lcd-creator-btn" data-action="open-profile" data-handle="${escapeHtml(entry.creator_handle)}">@${escapeHtml(displayHandle)}</button>` whose click stops propagation, pauses playback cleanly, and calls `this.onProfileOpen(entry.creator_handle)`. When `entry.creator_handle` is empty, render non-clickable `<span class="lcd-creator-line...">` (`Anonymous` or plain studio `creator` text).<br>3. In `_shareVideo(entry)`: strip stale `u` and `tab` params when building video share URL.<br>4. In `web/css/feed.css`: style `.lcd-creator-btn` (cyan interactive affordance, hover/focus highlight, single-line ellipsis). | `web/js/app.js` (`randomPlayer`, `channelPlayer`, `profilePlayer`), `tests/test_fs033_wipe_and_metadata.py` (Node ESM). |
| **`web/js/create-deck.js` & `web/css/create.css`** | 1. Accept `onOpenProfile` and `onAuthRefresh` callbacks in `CreateDeckController`; subscribe to `store` changes on `auth` / `quota` so re-renders stay live.<br>2. Render compact Account & Quota Banner at top of `.console-plate`:<br>&nbsp;&nbsp;- Signed in: `"POSTING AS @<username> · <remaining>/<limit> RENDERS LEFT TODAY"` (+ active jobs pill if `active_jobs > 0`).<br>&nbsp;&nbsp;- Guest: `"GUEST MODE: <remaining>/<limit> FREE RENDER AVAILABLE · SIGN IN FOR @HANDLE CREDIT & HIGHER LIMITS"` + 1-tap `SIGN IN` button (`data-action="open-auth"`).<br>3. Hide/remove manual free-text `#create-creator-input` (show read-only attribution badge `POSTING AS @<username>` when signed in, or `ANONYMOUS` + quick sign-in link when guest; expand `#create-title-input` cleanly across `.create-meta-row`).<br>4. On submit `200`/`202`: immediately update `store.quota` from `res.quota_remaining` and call `onAuthRefresh()`.<br>5. On `429 ANONYMOUS_QUOTA_EXCEEDED`: preserve `sceneDraft`/`swapDraft` in memory, refresh quota (`0/1`), and show inline CTA button `SIGN UP / CONTINUE WITH GOOGLE` → switches to `PROFILE` tab without wiping form inputs! Also show actionable messaging for `USER_QUOTA_EXCEEDED`, `USER_ACTIVE_JOB_LIMIT` (with `VIEW MY RENDERS` button), and guest ortho `429 RATE_LIMITED`.<br>6. Avoid resetting or wiping drafts when `open()` runs again after returning from `PROFILE` (skip flashing library reload if `this.libraryLoaded` is already true, while refreshing health + auth/quota). | `web/js/app.js`, `tests/test_fs036` static checks (`data-action="scene-frames"`, `data-action="chip-role"`, no `chain_from_previous`). |
| **`web/js/app.js`** | 1. Extend `store` initial state with `auth`, `quota`, `viewingProfileHandle`, `profileFeedActive`, `previousTab`.<br>2. Wire `#view-profile`, `#profile-main-panel`, `#profile-feed-panel`, `#btn-back-profile`, `#profile-feed-stage`, `#profile-view-root`, `#dock-btn-profile`.<br>3. Instantiate `profilePlayer` (`mode: 'profile'`) and `profileView` (`ProfileViewController`); wire `onProfileOpen` on `randomPlayer`, `channelPlayer`, AND `profilePlayer`.<br>4. Add non-blocking `refreshAuthSession()` at `boot()` (parallel with `fetchPublicCatalog()` and `checkHealth()`; catches offline cleanly with zero uncaught errors and zero blocking of GCS feed playback).<br>5. Support `?u=<handle>` and `?tab=profile` deep links at boot + `history.pushState` / `popstate` transitions **preserving** runtime override query params (`api`, `bucket`, `gcsHost`, `catalogUrl`, `googleClientId`).<br>6. Clicking `#dock-btn-profile` clears `viewingProfileHandle` and `profileFeedActive`, returning cleanly to own `My Profile` (or Auth Deck if signed out) and clearing `?u=` from URL.<br>7. Manage `profileView.setVisible(bool)` so Active Renders polling starts only when `PROFILE` dashboard is visible and stops immediately on tab switch or unload. | Entry module (`<script type="module" src="./js/app.js">`); orchestrates all 4 views and 3 feed players. |
| **`web/config.js`** *(optional)* | Optionally add `maxAvatarBytes: 5 * 1024 * 1024` alongside existing 14 keys (non-breaking with `test_fs039_part1`). | `web/js/profile-view.js`, `tests/test_fs039_part1`. |

### 5.2 Genuinely Missing New Files to Create

| New File | Purpose & Key Responsibilities |
|---|---|
| **`web/js/profile-view.js`** | `ProfileViewController` managing all 3 Profile states with strict HTML escaping (`escapeHtml`) on every user-supplied string (`username`, `display_name`, `bio`, `title`, `description`):<br>1. **Signed-Out Auth Deck:** Lazy GIS loader (`https://accounts.google.com/gsi/client`, `async defer`, graceful omission if unconfigured/ad-blocked/offline), `LOG IN` / `SIGN UP` segmented toggle (with `Confirm Password` match check + *"No email required — link Google in Profile if you want password recovery."* notice), 1-step Google `@username` onboarding (`needs_username` → `completeGoogleSignup`), offline banner (`"Account server temporarily offline — Feed & Channels browsing stay online"`), and Privacy Policy modal/link.<br>2. **Signed-In Dashboard (`My Profile`):** Avatar medallion/image (via `apiClient.resolveAvatarUrl` + initials fallback), `display_name`, `@username`, `bio`, published count, `Copy Profile Link` (`?u=<username_lower>`), `Edit Profile` panel (`display_name`, `bio`, avatar file upload with `<= 5 MiB` + raster check + preview, `Link Google` / `Add Password`, `Sign Out All Devices`), `Sign Out` button, **Active & Recent Renders Strip** (`GET /api/web/profile/jobs`, status pill mapping `PENDING_COMPILE`→`COMPILING`, `CLAIMED`/`RENDERING`/`POST_PROCESSING`→`RENDERING`, bounded `9 s` auto-poll ONLY while visible + `!document.hidden` + active jobs `> 0`, auto-refreshing catalog when a job reaches `COMPLETED`), and **My Videos Grid** (2/3-col `9:16` poster cartridges launching `#profile-feed-panel`).<br>3. **Public Creator Profile (`?u=<handle>`):** Parallel `apiClient.fetchPublicUser(handle)` + direct GCS `filterEntriesByCreator(catalog.entries, { handle })`; **Back** button returning to prior tab/feed; **Share Profile Link**; full profile when API is `200`; **Offline GCS Fallback** when API fails AND `>= 1` GCS videos match (shows `@handle` header + *"Extended profile details unavailable while server is offline"* badge + playable video grid); clean *"Creator `@<handle>` not found"* state when API `404` AND `0` GCS videos. |
| **`web/css/profile.css`** | Mobile-first Y2K hardware + Greco-Roman styles for auth deck, segmented log-in/sign-up rocker, GIS slot, Google handle onboarding card, identity header, circular avatar/initials medallion, edit panel, active render strip & pulsing LED status pills, 2-col (`<380px`) / 3-col (`>=380px`) `9:16` vertical poster cartridge grid, public profile header & offline badge, and privacy modal. |
| **`web/privacy.html`** *(optional, tiny `~2 KB`)* | Minimal static zero-secret Privacy Policy page at `https://world.platodoom.com/privacy.html` (and linked from the Profile Auth Deck) satisfying §4.2 #1 OAuth consent screen requirements. |
| **`tests/test_fs039_part3_profile_ui_and_e2e.py`** | Live automated verification suite run via `/opt/anaconda3/bin/python`:<br>1. Node ESM unit tests (`normalizeCatalogEntry` `creator_user_id`/`creator_handle` + `filterEntriesByCreator`, `api-client.js` auth/profile/users/avatar URL methods, `player.js` clickable vs non-clickable creator rendering contracts, zero-secret bundle & `<= 1.5 MiB` budget check).<br>2. **Live Headless Chromium Playwright Mobile E2E** against a real loopback static `web/` + mock-GCS HTTP server AND real loopback `WebApiHTTPServer` (both on `127.0.0.1` for real `SameSite=Lax` cookies, zero live GCP calls):<br>&nbsp;&nbsp;- 4-tab dock geometry proof at `320px`, `375px`, `390px`, and `430px` (`0` wrap, `0` clip, `0` horizontal overflow, height `>= 37px`).<br>&nbsp;&nbsp;- Full lifecycle: guest `+ Create` banner (`1/1`) → hit `429 ANONYMOUS_QUOTA_EXCEEDED` → draft preserved across switch to `PROFILE` → native sign-up (`@TestCreator`) → signed-in cyan dock dot & `+ Create` banner (`Posting as @TestCreator`, manual creator input hidden) → edit `display_name`/`bio` → upload valid PNG/JPEG avatar (renders `200 image/webp` via `/api/web/avatars/...`) → reject SVG avatar (`400 INVALID_IMAGE`) → view `Active Renders` strip → Google GIS mock (`window.google.accounts.id`) 1-step `needs_username` → `google/complete` flow → click verified `@handle` on feed slide to open `?u=<handle>` (while anonymous/unverified creator stays non-clickable!) → tap video in profile grid to open `#profile-feed-panel` & `BACK TO PROFILE` → **simulate API server shutdown/offline** and reload `?u=<handle>` proving GCS fallback video grid renders cleanly & plays with **zero uncaught JS/console errors**! |

---

## 6. Critical Edge Cases & Implementation Traps Identified

1. **Relative `avatar_url` Resolution Across Origins:** Backend returns `avatar_url: "/api/web/avatars/av_<32hex>.webp"`. Rendering `<img src="${user.avatar_url}">` directly on `world.platodoom.com` would 404 against GitHub Pages! Always route through `apiClient.resolveAvatarUrl(url)` (`https://api.platodoom.com/api/web/avatars/...`) with an `onerror` fallback to the stylized initials medallion (important when API is offline!).
2. **Preserving Query Overrides in `history.pushState`:** Updating the browser URL to `?u=<handle>` MUST clone `new URL(window.location.href)`, set `u`, delete only route params (`v`, `ch`, `tab`), and preserve runtime override params (`api`, `bucket`, `gcsHost`, `catalogUrl`, `googleClientId`). Otherwise reloading `?u=<handle>` in staging or local Playwright E2E breaks API/catalog routing.
3. **XSS Escape Discipline (§8.4):** `username`, `display_name`, `bio`, `title`, `description`, `creator`, `creator_handle`, and server error messages MUST pass through `escapeHtml()` before any `innerHTML` interpolation (and multiline `bio` uses CSS `white-space: pre-line` on escaped text rather than raw `<br>` injection).
4. **Polling Lifecycle Discipline (§8.2 #2):** `ProfileViewController`'s Active Renders timer MUST stop on `tab switch`, `logout`, `activeJobs.length === 0`, AND `document.visibilitychange` (`document.hidden === true`) — preventing background polling leaks.
5. **Single Active Video Decoder Budget (`<= 3` `<video>` elements):** When opening `#profile-feed-panel`, `deactivate()` `randomPlayer` and `channelPlayer`; when returning via `#btn-back-profile` or switching away from Profile, call `profilePlayer.deactivate()` and `profilePlayer.destroyVideos()`.
6. **Zero Console Errors in Offline / Ad-Blocked / Unconfigured GIS Modes:** Catch `apiClient.fetchAuthMe()` / `fetchPublicUser()` / `checkHealth()` failures cleanly inside UI state; load `https://accounts.google.com/gsi/client` lazily ONLY when `config.googleClientId` is configured (and `window.google?.accounts?.id` is absent) with silent `onerror` fallback.
7. **Post-Auth Quota Synchronization:** `POST /api/web/auth/register`, `login`, and `google/complete` return `{ ok: true, user }` without `quota`. Immediately call `refreshAuthSession()` (`GET /api/web/auth/me`) after any auth transition (login, register, Google complete, logout, logout-all) and after any `+ Create` submission so `store.quota` is always authoritative.
