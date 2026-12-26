# Refined Specification (Auto-Bridged Stage 1 for FS-039 Part 2 Run `20261226T212312-140-iv62`)

## Active FS-039 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T212312-140-iv62/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261226T212312-140-iv62/architecture-and-dag.md`) covering SQLite WAL schema, auth/cookie/CSRF/quota logic, avatar sanitization, and end-to-end attribution propagation, and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `requirements.txt`, `platodoom/social_auth.py`, `platodoom/web_api.py`, `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, metadata-only edits in both Colab batch notebooks, and Part 2 tests).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261226T212312-140-iv62` for human review & merge before running `scan-plan-implement-fs039-part3.mts`.

## FS-039 PART 2 OF 3 Governance, Security Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`). Apply first-principles security modeling, fail-fast invariants (ZERO silent fallbacks, ZERO unverified JWT decoding, ZERO credentials or PII in public GCS `gs://platodoom-films/`), and real SQLite concurrency testing.
- **STRICT PART 2 SCOPE ONLY (Builds on Merged Part 1; Part 3 `web/` UI Deferred):**
  - **IN SCOPE:**
    1. **Private SQLite 3 WAL Auth & Quota Store (`platodoom/social_auth.py` [NEW] + `requirements.txt` — §3, §4, §5):**
       - Default path `~/.platodoom/social_auth.db` (configurable via `PLATODOOM_AUTH_DB_PATH` / `--auth-db`); enforce `0700` parent dir and `0600` DB file; fail fast if path is inside `web/` or cannot be secured.
       - Every connection configures `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON; PRAGMA temp_store=MEMORY;` (thread-safe per-thread or short-lived connections; NEVER share one connection unsafely across `ThreadingHTTPServer` threads).
       - Schema-versioned tables: `schema_meta`, `users` (`user_id`, `username`, `username_lower UNIQUE`, `display_name`, `bio`, `avatar_url`, `is_disabled`, `created_at`, `updated_at`), `auth_identities` (`identity_id`, `user_id`, `provider IN ('password','google')`, `provider_subject`, `password_hash`, `email_private`, `UNIQUE(provider, provider_subject)`), `sessions` (`token_hash` SHA-256 of 256-bit CSPRNG token only, `user_id`, `created_at`, `last_seen_at`, `expires_at`, `revoked_at`, `user_agent`, `ip_key`), `pending_google_signups` (TTL 10m), `rate_limits` (`bucket_key`, `count`, `window_start_epoch`, `window_sec`, `updated_at`), `user_jobs` (`batch_job_id`, `episode_id`, `user_id`, `creator_handle`, `ip_key`, `job_kind`, `channel_id`, `title`, `status`, `gcs_output_prefix`, `created_at`, `updated_at`).
       - Username validation (`^[A-Za-z0-9_]{3,24}$` with >=1 alphanumeric + full §4.1 reserved blocklist), immutable `@username` in v1, password length `8..128`, stdlib `hashlib.scrypt` (`n>=16384, r=8, p=1, dklen=32`, 16-byte CSPRNG salt, versioned format) executed strictly OUTSIDE SQLite write locks, constant-time compare + dummy `scrypt` verification on missing username (uniform `401 INVALID_CREDENTIALS`).
       - Local cryptographic RS256 Google ID Token verification against Google's JWKS (`https://www.googleapis.com/oauth2/v3/certs`, bounded in-memory TTL cache `[300s, 21600s]`, rate-limited single refresh on unknown `kid`, checking signature, `aud == PLATODOOM_GOOGLE_CLIENT_ID`, `iss`, `exp`, `iat`, immutable `sub`). Declare crypto JWT verifier package (`cryptography` / `PyJWT`) cleanly in `requirements.txt`, and fail fast on startup if `PLATODOOM_GOOGLE_CLIENT_ID` is set without the verifier installed.
       - Atomic `BEGIN IMMEDIATE` quota check-and-increment (`rate_limits`) with automatic rollback/refund helper on pre-enqueue `5xx` errors (and validation `400` BEFORE reservation): anonymous GPU render (`1 / 24h` rolling default, configurable via `PLATODOOM_ANON_RENDER_WINDOW_SEC`, `0` = lifetime), anonymous ortho preview (`5 / 24h`), native registration (`3 / 24h` per IP), login failure throttling (`10 / 15m` per IP & per username), Google auth (`20 / 15m`), authenticated user renders (`10 / 24h` AND `<= 2` active jobs), profile updates (`10 / 15m`).
       - Pillow avatar sanitizer (`<= 5 MiB`, JPEG/PNG/WebP only — strictly reject SVG/HTML/invalid files with `400 INVALID_IMAGE`, center-square crop + resize `<= 256x256`, EXIF/GPS stripped, stored privately under `~/.platodoom/avatars/` and served via safe `GET /api/web/avatars/<avatar_id>.webp` with `X-Content-Type-Options: nosniff`).
       - Online SQLite `.backup()` snapshot utility (`backup_auth_db`) refusing any target GCS bucket with public `allUsers` / `allAuthenticatedUsers` IAM, plus operator CLI password reset (`--reset-password <username>`).
    2. **HTTP API Routes, Host-Only Same-Site Cookies, CSRF & Authoritative Attribution (`platodoom/web_api.py` — §4.3, §5, §6, §7):**
       - Wire ALL §7 endpoints (`POST /api/web/auth/register`, `POST /api/web/auth/login`, `POST /api/web/auth/google`, `POST /api/web/auth/google/complete`, `GET /api/web/auth/me`, `POST /api/web/auth/logout`, `POST /api/web/auth/logout-all`, `POST /api/web/auth/link/google`, `POST /api/web/auth/link/password`, `PATCH /api/web/profile`, `POST /api/web/profile/avatar`, `GET /api/web/avatars/<avatar_id>`, `GET /api/web/profile/jobs`, `GET /api/web/users/<handle>`, plus extended `GET /api/web/health` and `do_PATCH`/`do_DELETE`).
       - Emit host-only `Set-Cookie: pd_session=<token>; HttpOnly; SameSite=Lax; Path=/api/web/; Max-Age=2592000` (+ `Secure` whenever HTTPS/non-loopback; NEVER set `Domain=`), throttle `last_seen_at` writes to once/hour, and enforce strict CSRF `Origin` validation on every cookie-bearing `POST`/`PATCH`/`DELETE` (`403 CSRF_ORIGIN_REQUIRED` if `Origin` missing/mismatched) plus `Content-Type: application/json` or `X-Platodoom-Request`.
       - Keep existing `tests/test_web_api.py` / `tests/test_fs035_social_full_parity.py` / `tests/test_fs036_long_clips_keyframes_chaining.py` green (note: test servers using temp auth DBs or configurable `anon_render_limit` where existing multi-submission anonymous unit tests run without breaking production's strict default `1` anonymous render per IP!).
       - On `POST /api/web/submit/scene`, `/api/submissions/scene`, and `POST /api/web/submit/swap`: enforce anonymous 1-render IP cap (keyed by Part 1's `CF-Connecting-IP` + IPv6 `/64` helper) and authenticated user quotas, stamp unspoofable server-side `creator_user_id` + `creator_handle` + `creator` for authenticated sessions (ignoring client `creator`), force `creator_user_id = None`, `creator_handle = ''`, `creator = ''` for anonymous submissions (anti-impersonation!), record row in `user_jobs`, and refund quota on pre-enqueue `5xx`.
    3. **Lossless End-to-End `creator_user_id` & `creator_handle` Propagation (`platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` — §6.2):**
       - Propagate optional `creator_user_id` and `creator_handle` losslessly through `write_social_metadata_json`, `package_web_delivery_artifacts`, `video_meta.json`, `feeds/catalog.json`, `mutate_video_metadata` (`set_metadata` preserves existing verified attribution unless explicitly cleared), `gemini_compiler.py` (`episode.json` / `swap_job.json`), and the catalog packaging helpers inside BOTH Colab batch notebooks (`MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`). Leave all GCS bucket names and `platodoomsocial/` object prefixes 100% untouched!
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Zero edits to ANY `web/` file (deferred to Part 3), zero edits to video generation / FFmpeg cells in notebooks, zero edits to `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/films.py`, `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/watermark.py`, `platodoom/afk/`, `platodoom/rsi/`, existing `.sandcastle/scan-plan-implement-fs003..038*.mts`, `.sandcastle/scan-plan-implement-fs039-part1.mts`, `.sandcastle/scan-plan-implement-fs039-part3.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and verification suites.
- **Runtime Verification Hygiene:** Validate both edited `.ipynb` files parse cleanly as JSON and every cell passes `ast.parse`; write and run comprehensive `tests/test_fs039_part2_auth_quotas_and_attribution.py` covering EVERY §11.2 #3-#5 backend contract against a REAL SQLite WAL DB (`0600`, `WAL`, `foreign_keys=1`) + REAL `WebApiHTTPServer`: (a) 20-way parallel `ThreadPoolExecutor` anonymous submissions from the same `CF-Connecting-IP` producing strictly `1` `HTTP 202` and `19` `HTTP 429 ANONYMOUS_QUOTA_EXCEEDED` with 0 SQLite lock errors, (b) `400` validation error & forced pre-enqueue GCS `503` refunding the anonymous slot, (c) IPv6 `/64` normalization blocking rotated host-IDs, (d) native registration (`username_lower` uniqueness, reserved blocklist, weak password rejection, 4th IP signup `429`), (e) uniform login failure & login brute-force `429`, (f) real RSA keypair RS256 Google ID Token signing + mocked local JWKS HTTP server verifying valid login, `needs_username` -> `google/complete`, `kid` rotation refresh, and rejection of tampered/expired/wrong-`aud` tokens, (g) host-only `pd_session` cookie (no `Domain=`), CSRF missing-`Origin` `403`, logout & logout-all revocation, (h) Pillow avatar EXIF-strip + SVG `400` rejection, (i) `<PublicUser>` strict data minimization (`GET /api/web/users/<handle>` leaks 0 private fields), (j) online `.backup()` snapshot & public-bucket refusal, (k) end-to-end `creator_user_id` + `creator_handle` propagation through `web_api`, `gemini_compiler`, `gcs_storage`, and extracted notebook catalog projection functions (plus anti-impersonation check), AND full regression run of `tests/test_fs039_part1_domain_cors_and_tunnel.py`, `tests/test_web_api.py`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`, and `tests/test_fs036_long_clips_keyframes_chaining.py`.

## Seed Specification (`functional_specification_039.md`)
# Functional Specification 039: PLATODOOM WORLD Custom Subdomain Architecture, Named Cloudflare Tunnel & Full User Account Platform

**Document ID:** `functional_specification_039`  
**Status:** Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` — `{Public TikTok-Style Website}` (**PLATODOOM WORLD**), SSH Server Mac Web API (`platodoom/web_api.py`, `server/`), `{GCS Single Source of Truth}` catalog/metadata projection (`platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`), `{FIFO Batch Notebook}` packaging (`MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`), and GitHub Pages deployment (`.github/workflows/deploy-web.yml`)  
**Builds On:**
- [functional_specification_033.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_033.md) (Canonical Human Video Metadata & Clean Feed HUD)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (Platodoom Social Full Films Control Parity, `platodoomsocial/` Storage & On-Demand Colab Rendering)
- [functional_specification_036.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_036.md) (Long Clips, Keyframe Bridging & Clip Chaining Parity)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

---

## 1. Executive Summary, Verified Baseline & Architectural Boundaries

### 1.1 Desired `{functionality}`
Transform the existing `{Public TikTok-Style Website}` from an unbranded GitHub Pages project URL (`https://luisp1028.github.io/platodoom-cli/`) paired with ephemeral `*.trycloudflare.com` tunnels into **PLATODOOM WORLD** — a branded, user-hosting vertical video platform operating cleanly under the `platodoom.com` domain with zero recurring hosting cost:

1. **Custom Subdomain & Branding Cutover (Phase 1):**
   - Host the static frontend on GitHub Pages (remaining inside `LuisP1028/platodoom-cli`) under the dedicated `platodoom.com` subdomain **`https://world.platodoom.com`**.
   - Expose the SSH Server Mac backend API over a persistent **Named Cloudflare Tunnel** under **`https://api.platodoom.com`** (eliminating ephemeral `*.trycloudflare.com` tunnel URLs).
   - Retitle the web application to **`PLATODOOM WORLD`**.
2. **User Accounts, Same-Site Sessions & Public Profiles (Phase 2):**
   - Support quick optional sign-up and sign-in via **Sign In with Google** (Google Identity Services ID Token flow, zero secrets in static frontend) OR **Native Username + Password** accounts.
   - Store all credentials, identities, sessions, job ownership indexes, and IP rate-limit records in a private **SQLite 3 WAL-mode database** on the SSH Server Mac (`~/.platodoom/social_auth.db`, strictly isolated from public GCS).
   - Leverage the shared `platodoom.com` registrable domain to authenticate browser sessions via **host-only same-site `HttpOnly; Secure; SameSite=Lax` cookies** (full iOS Safari ITP compatibility + XSS token-theft immunity).
   - Expand the mobile bottom hardware dock from 3 tabs to 4 tabs: **`[ FEED | + CREATE | CHANNELS | PROFILE ]`**.
   - Keep account creation **optional** while strictly enforcing a **1-request anonymous GPU submission cap per client IP** (using Cloudflare's authoritative `CF-Connecting-IP` header), paired with anti-bypass guards on native account creation and per-user render concurrency.
   - Stamp authoritative, unspoofable verified creator attribution (`creator_user_id` + `creator_handle`) on authenticated renders end-to-end into `feeds/catalog.json`, enabling clickable **`@creator` public profiles** (`?u=<handle>`) that degrade gracefully offline directly from public GCS.

### 1.2 Empirically Verified Live Infrastructure Baseline
Read-only probes of live DNS, GitHub API, local toolchain, and repository code established the following physical ground truth:

| Surface | Verified Current State | Architectural Implication |
|---|---|---|
| **Apex Domain (`platodoom.com`)** | Cloudflare DNS (`grannbo.ns.cloudflare.com`, `cory.ns.cloudflare.com`); DNS-only GitHub Pages `A` records (`185.199.108.153`–`111.153`); owned by project repo `LuisP1028/SkateAlley` (`cname: "platodoom.com"`). | `platodoom.com/` (`SkateAlley`) MUST remain 100% untouched. True subdomain (`world.platodoom.com`) works natively on GitHub Pages with zero reverse-proxy overhead and zero impact on `SkateAlley`. |
| **Social Frontend (`web/`)** | Deployed via `actions/deploy-pages@v4` (`build_type: workflow`) from `LuisP1028/platodoom-cli` to `https://luisp1028.github.io/platodoom-cli/`. Footprint: `604 KB` vanilla ESM; zero bundler; relative `./` and `../` paths throughout; omitted from npm `package.json` `"files"`. | Keep inside `platodoom-cli` monorepo so frontend, Web API, GCS catalog schema, Colab batch notebooks, and cross-layer tests evolve atomically without two-repo schema drift. |
| **Public GCS Bucket (`gs://platodoom-films/`)** | Bucket-level `allUsers` `roles/storage.objectViewer` IAM + `"origin": ["*"]` CORS (`GET, HEAD, OPTIONS`). | Direct video/poster/catalog playback works immediately from `*.platodoom.com` with zero GCS CORS edits. **HARD SECURITY BOUNDARY:** Never store password hashes, private emails, Google subjects, session tokens, or IP tables in `gs://platodoom-films/`. |
| **GCS Object Prefixes** | `platodoomsocial/<YYYY-MM-DD>/<episode_id>/`, `platodoomsocial/queue/`, `feeds/catalog.json`, `refs/`. | **Explicit Non-Goal / Invariant:** Leave all GCS bucket names and object prefixes completely unchanged. Zero GCS data migration. |
| **SSH Server Mac Web API (`platodoom/web_api.py`)** | `ThreadingHTTPServer` bound to `127.0.0.1:8787`; default CORS allows only `https://*.github.io` + localhost; no `Access-Control-Allow-Credentials`; `self.client_address` is always `127.0.0.1` behind `cloudflared`. | Must add `*.platodoom.com` frontend origin + credentialed CORS, read real client IP from `CF-Connecting-IP`, and coordinate `ThreadingHTTPServer` threads cleanly against SQLite WAL. |
| **Python Runtime Packages** | Stdlib `sqlite3` (`>= 3.45`) and `hashlib.scrypt` available natively; `Pillow` listed in `requirements.txt`; cryptographic JWT/RS256 verification package (`google-auth` / `cryptography` / `PyJWT`) is present in Anaconda Python but **NOT** yet declared in `requirements.txt` or `~/.platodoom/venv`. | Spec MUST mandate explicit packaging of a cryptographic RS256/JWKS verifier in `requirements.txt` and fail-fast startup verification whenever Google Sign-In is enabled. |

### 1.3 Non-Negotiable Architectural Mandates & Prohibitions
1. **Zero Secrets in `web/` or Public GCS:** Never embed Google OAuth client secrets, Gemini API keys, GCP service accounts, session signing secrets, password hashes, private emails, or raw user IPs in `web/` or `gs://platodoom-films/`. (The Google OAuth Web **Client ID** is explicitly public by design and safe in `web/config.js` / `<meta>`.)
2. **Offline Media Resilience Preserved:** `FEED`, `CHANNELS`, video playback, and published video grids on public creator profiles (`?u=<handle>`) MUST remain 100% viewable directly from `{GCS Single Source of Truth}` even when the SSH Server Mac is offline or rebooting. Only authentication mutations, profile mutations, live render job lists, and `+ Create` submissions depend on `api.platodoom.com`.
3. **Fail Fast, Never Mask Failures:** Missing Google JWT verifier dependencies when `GOOGLE_CLIENT_ID` is configured, invalid/forged tokens, unauthorized origins, SQLite schema/permission breaches, or quota exhaustions MUST fail deterministically with explicit machine-readable error codes and HTTP statuses — zero silent fallbacks.
4. **Domain Isolation from `SkateAlley` (`platodoom.com`):** Session cookies MUST be **host-only** on `api.platodoom.com` (NO `Domain=.platodoom.com` attribute), ensuring zero credential leakage to `https://platodoom.com/` or any unrelated subdomain.
5. **Implementation-Free Specification:** This document defines external interfaces, schemas, operational budgets, invariants, and verifiable outcomes only. It intentionally omits internal code syntax, helper implementations, and mechanical diffs.

---

## 2. Phase 1 — Custom Subdomain, Branding (`PLATODOOM WORLD`) & Persistent Cloudflare Tunnel

### 2.1 Domain & DNS Topology

| Logical Role | Canonical Production Hostname | Hosting / Routing Mechanism | DNS Record Requirement (Cloudflare Zone: `platodoom.com`) |
|---|---|---|---|
| **Apex Portfolio (Untouched)** | `https://platodoom.com` | GitHub Pages (`LuisP1028/SkateAlley`) | Existing DNS-only `A` records — **DO NOT MODIFY** |
| **PLATODOOM WORLD Web App** | `https://world.platodoom.com` | GitHub Pages (`LuisP1028/platodoom-cli`, `actions/deploy-pages@v4`) | `CNAME` `world` → `luisp1028.github.io`, **Proxy: DNS only (grey cloud)** so GitHub Pages automatically provisions and renews Let's Encrypt TLS |
| **SSH Server Mac Public API** | `https://api.platodoom.com` | Named Persistent Cloudflare Tunnel (`cloudflared`) → `http://127.0.0.1:8787` | Tunnel-managed proxied `CNAME` `api` → `<tunnel-uuid>.cfargotunnel.com` (via `cloudflared tunnel route dns`) |
| **Public Media & Catalog CDN** | `https://storage.googleapis.com/platodoom-films/...` | `{GCS Single Source of Truth}` | Unchanged |

### 2.2 Required Cutover & Deployment Behaviors
1. **DNS-First Cutover Ordering:** DNS `CNAME` propagation (`world.platodoom.com` → `luisp1028.github.io`) MUST be verified before enabling the custom domain on `LuisP1028/platodoom-cli` GitHub Pages settings (`https_enforced: true`).
2. **Legacy URL Continuity:** GitHub Pages MUST automatically issue a `301` redirect from `https://luisp1028.github.io/platodoom-cli/` (preserving query parameters such as `?v=...&ch=...`) to `https://world.platodoom.com/`.
3. **Zero-Secret Endpoint Injection (`deploy-web.yml`):**
   - The GitHub Actions Pages workflow MUST support injecting non-secret public runtime `<meta>` values at build/deploy time:
     - `platodoom-gcs-bucket` (default `platodoom-films`)
     - `platodoom-api-base` (from repo variable `PLATODOOM_WEB_API_URL`, e.g. `https://api.platodoom.com`)
     - `platodoom-google-client-id` (from repo variable `PLATODOOM_GOOGLE_CLIENT_ID`, public OAuth Web Client ID, optional — empty cleanly disables Google Sign-In button)
   - The existing zero-secret static bundle audit step MUST continue running on every deploy and MUST fail the build if any Google API key (`AIza...`), PEM private key, GCP service account JSON, OAuth client secret (`GOCSPX-...`), or bearer secret is detected in `web/`.
4. **Branding Updates (`web/index.html`):**
   - Document `<title>` MUST be **`PLATODOOM WORLD`**.
   - `<meta name="description">` and accessible shell labels MUST reflect **PLATODOOM WORLD** cleanly while keeping existing visual assets, Y2K hardware chrome, and Greco-Roman ruin theme intact.
5. **Named Tunnel & `launchd` Daemon Integration (`server/`):**
   - The SSH Server Mac backend MUST bind strictly to `127.0.0.1:8787` (never `0.0.0.0`) so all external internet traffic traverses Cloudflare's edge and carries an unforgeable `CF-Connecting-IP` header.
   - `server/cloudflare_tunnel.py` and `server/README.md` MUST document and generate reboot-persistent `launchd` agents (`com.platodoom.web-api`, `com.platodoom.cloudflared`, `com.platodoom.social-safety-check`) targeting the named Cloudflare Tunnel (`api.platodoom.com`) and the production frontend CORS origin (`https://world.platodoom.com`).
6. **Credentialed Strict HTTPS CORS Policy (`platodoom/web_api.py`):**
   - Default allowed origins MUST include the configured production frontend origin (`https://world.platodoom.com`), `https://*.github.io` (for legacy/preview continuity), and loopback development origins (`http://localhost:*`, `http://127.0.0.1:*`).
   - Exact non-wildcard `Access-Control-Allow-Origin: <validated_origin>` MUST be echoed alongside `Access-Control-Allow-Credentials: true` and `Vary: Origin`. Wildcard `*` MUST NEVER be returned with `Access-Control-Allow-Credentials: true`.
   - `Access-Control-Allow-Methods` MUST permit `GET, POST, PATCH, DELETE, OPTIONS`.
   - `Access-Control-Allow-Headers` MUST permit `Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request`.
   - Any non-localhost HTTP origin (e.g., `http://world.platodoom.com`) or unlisted origin MUST fail fast with `HTTP 403` (`ORIGIN_NOT_ALLOWED`) and zero `Access-Control-Allow-Origin` header.

---

## 3. Phase 2 — Private SQLite WAL Account, Session & Quota Persistence

### 3.1 Storage Perimeter & Database Configuration
- **Database Path:** Configurable via environment variable (`PLATODOOM_AUTH_DB_PATH`) or CLI flag; defaults to `~/.platodoom/social_auth.db`.
- **Filesystem Permissions:** Parent directory `0700`; database file (plus `-wal` and `-shm` companions on creation/init) `0600` (owner-read/write only). Startup MUST verify the file is outside `web/` and outside any public sync directory, logging an explicit error and aborting if permissions cannot be secured.
- **SQLite Engine Invariants (Required on Every Connection):**
  - `PRAGMA journal_mode = WAL;`
  - `PRAGMA synchronous = NORMAL;`
  - `PRAGMA busy_timeout = 5000;`
  - `PRAGMA foreign_keys = ON;`
  - `PRAGMA temp_store = MEMORY;`
- **Concurrency Discipline:**
  - `ThreadingHTTPServer` spawns one thread per request; connections MUST NOT be shared unsafely across threads.
  - All write transactions that perform check-then-act logic (registration uniqueness, login failure throttling, anonymous IP quota reservation, user active-job reservation) MUST open with `BEGIN IMMEDIATE` so concurrent threads serialize cleanly rather than throwing `SQLITE_BUSY` mid-transaction or racing past caps.
  - **Zero Network I/O Under DB Lock:** No SQLite write transaction may remain open during `scrypt` password hashing, Google JWKS HTTP fetches, Gemini API calls, or GCS uploads.
- **Disaster Recovery / Backup Contract:**
  - Provide an operator-invocable (and optionally scheduled) online backup operation using SQLite's native online backup API (`backup()`), NEVER raw `cp` of an active WAL database.
  - Backups MUST target local rotated private storage (`~/.platodoom/backups/social_auth_<timestamp>.db`, `0600`) and optionally a **separate private GCS bucket** (verified to have ZERO `allUsers` / `allAuthenticatedUsers` IAM bindings; fail fast if target backup bucket is public!).

### 3.2 Logical Data Model (5 Tables, Schema Versioned)

| Table | Purpose | Mandatory Columns & Constraints | Required Indexes |
|---|---|---|---|
| **`users`** | Canonical user profile & public identity | `user_id` (`TEXT PRIMARY KEY`, immutable UUIDv4), `username` (`TEXT NOT NULL`, original allowed casing), `username_lower` (`TEXT NOT NULL UNIQUE`, canonical lowercase `^[a-z0-9_]{3,24}$`), `display_name` (`TEXT NOT NULL`, `<= 60` chars), `bio` (`TEXT NOT NULL DEFAULT ''`, `<= 280` chars), `avatar_url` (`TEXT NOT NULL DEFAULT ''`, safe local/public HTTPS avatar URL), `is_disabled` (`INTEGER NOT NULL DEFAULT 0`), `created_at` (`TEXT NOT NULL`, UTC ISO-8601), `updated_at` (`TEXT NOT NULL`, UTC ISO-8601) | `UNIQUE(username_lower)` |
| **`auth_identities`** | Decoupled login providers (enables multi-provider linking without breaking video ownership) | `identity_id` (`TEXT PRIMARY KEY`, UUIDv4), `user_id` (`TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE`), `provider` (`TEXT NOT NULL CHECK (provider IN ('password', 'google'))`), `provider_subject` (`TEXT NOT NULL` — immutable Google `sub` for `'google'`, canonical `username_lower` for `'password'`), `password_hash` (`TEXT NULL` — versioned `scrypt` hash string; `NULL` for Google-only), `email_private` (`TEXT NULL` — private, never returned in public profile responses), `created_at` (`TEXT NOT NULL`), `updated_at` (`TEXT NOT NULL`) | `UNIQUE(provider, provider_subject)`, `INDEX(user_id)` |
| **`sessions`** | Revocable server-side login sessions | `token_hash` (`TEXT PRIMARY KEY` — lowercase hex `SHA-256` of 256-bit CSPRNG opaque token; raw token NEVER stored), `user_id` (`TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE`), `created_at` (`TEXT NOT NULL`), `last_seen_at` (`TEXT NOT NULL`), `expires_at` (`TEXT NOT NULL`), `revoked_at` (`TEXT NULL`), `user_agent` (`TEXT NOT NULL DEFAULT ''`, truncated `<= 256` chars), `ip_key` (`TEXT NOT NULL DEFAULT ''`) | `INDEX(user_id)`, `INDEX(expires_at)` |
| **`pending_google_signups`** | Short-lived onboarding bridge for first-time Google users picking a `@username` | `pending_token_hash` (`TEXT PRIMARY KEY`, `SHA-256` of 256-bit CSPRNG token), `google_sub` (`TEXT NOT NULL`), `email_private` (`TEXT NULL`), `suggested_display_name` (`TEXT NOT NULL DEFAULT ''`), `suggested_username` (`TEXT NOT NULL DEFAULT ''`), `picture_url` (`TEXT NOT NULL DEFAULT ''`), `created_at` (`TEXT NOT NULL`), `expires_at` (`TEXT NOT NULL`, TTL `10 min`), `consumed_at` (`TEXT NULL`) | `INDEX(expires_at)` |
| **`rate_limits`** | Atomic per-IP, per-account & anonymous quota tracking | `bucket_key` (`TEXT PRIMARY KEY`, e.g., `anon_render:<ip_key>`, `anon_ortho:<ip_key>`, `native_register:<ip_key>`, `login_fail_ip:<ip_key>`, `login_fail_user:<username_lower>`, `user_render:<user_id>`), `count` (`INTEGER NOT NULL`), `window_start_epoch` (`INTEGER NOT NULL`), `window_sec` (`INTEGER NOT NULL`, `0` = lifetime), `updated_at` (`TEXT NOT NULL`) | `PRIMARY KEY(bucket_key)`, `INDEX(updated_at)` |
| **`user_jobs`** | Fast owner index for in-flight & recent renders shown in `PROFILE` | `batch_job_id` (`TEXT PRIMARY KEY`), `episode_id` (`TEXT NOT NULL DEFAULT ''`), `user_id` (`TEXT NULL REFERENCES users(user_id) ON DELETE SET NULL`), `creator_handle` (`TEXT NOT NULL DEFAULT ''`), `ip_key` (`TEXT NOT NULL DEFAULT ''`), `job_kind` (`TEXT NOT NULL CHECK (job_kind IN ('episodes', 'swap'))`), `channel_id` (`TEXT NOT NULL DEFAULT ''`), `title` (`TEXT NOT NULL DEFAULT ''`), `status` (`TEXT NOT NULL`), `gcs_output_prefix` (`TEXT NOT NULL DEFAULT ''`), `created_at` (`TEXT NOT NULL`), `updated_at` (`TEXT NOT NULL`) | `INDEX(user_id, created_at DESC)`, `INDEX(ip_key, created_at DESC)` |

*(Note: A dedicated `schema_meta` single-row table storing `schema_version` MUST track migrations deterministically on startup.)*

---

## 4. Authentication, Sessions & Security Specification

### 4.1 Username & Password Rules
1. **Username (`@handle`) Contract:**
   - Length: `3..24` characters; character set: ASCII letters, digits, underscore (`^[A-Za-z0-9_]{3,24}$`). No leading/trailing whitespace; no consecutive `__` optional or allowed consistently (choose strictly `^[A-Za-z0-9_]{3,24}$` with at least one alphanumeric character so `___` is rejected).
   - Uniqueness is enforced **case-insensitively** via `username_lower`.
   - **Reserved Handle Blocklist (Rejected with `400 RESERVED_USERNAME`):** `anonymous`, `admin`, `administrator`, `root`, `system`, `support`, `help`, `platodoom`, `platodoomworld`, `world`, `social`, `official`, `staff`, `mod`, `moderator`, `api`, `auth`, `login`, `logout`, `signup`, `register`, `profile`, `settings`, `channels`, `feed`, `create`, `null`, `undefined`, `me`, `guest`.
   - **Immutability in v1:** Once chosen at account creation, `@username` is immutable (users may freely edit `display_name`, `bio`, and `avatar`) so historical `feeds/catalog.json` attributions remain permanently stable without distributed rewrites.
2. **Password Contract:**
   - Length: `8..128` characters (strict upper bound rejects oversized CPU-DoS inputs before hashing).
   - Hashing: Python stdlib `hashlib.scrypt` with per-user 16-byte CSPRNG salt, work parameters `n >= 2^14` (recommended `n = 2^14` or `2^15`, `r = 8`, `p = 1`, `dklen = 32`, `maxmem >= 64 MiB`), encoded in a self-describing versioned string (`scrypt$n$r$p$<b64salt>$<b64hash>`).
   - Verification MUST use constant-time comparison (`hmac.compare_digest`). When logging in with a non-existent username, the server MUST still run a dummy `scrypt` verification against a static dummy hash so response latency does not leak whether a username exists.
   - **No-Email Recovery Disclosure:** Because native sign-up intentionally collects zero email for frictionless onboarding, the Sign Up UI MUST state clearly: *"No email required — link Google in Profile if you want password recovery."* An operator-only CLI command on the SSH Server Mac (`platodoom web-api --reset-password <username>`) MUST exist for manual admin recovery.

### 4.2 Sign In with Google (GIS Client-Side ID Token Flow)
1. **GCP OAuth Configuration Prerequisites:**
   - OAuth 2.0 Web Client ID created in GCP project `986841091516`.
   - Authorized JavaScript origins: `https://world.platodoom.com` (plus `http://localhost:8000` / `http://127.0.0.1:8000` for local testing).
   - OAuth consent screen published to **In Production** using only non-sensitive scopes (`openid`, `email`, `profile`), referencing the live `PLATODOOM WORLD` homepage and a minimal static Privacy Policy modal/page hosted on `world.platodoom.com`.
2. **Server-Side Cryptographic Verification (`POST /api/web/auth/google`):**
   - Browser delivers `{ "id_token": "<JWT>" }` returned by Google Identity Services.
   - Server MUST verify the JWT **cryptographically locally** against Google's official JWKS endpoint (`https://www.googleapis.com/oauth2/v3/certs`):
     - Cache JWKS keys in memory respecting HTTP `Cache-Control: max-age` (clamped to `[300 s, 21600 s]`), refreshing once automatically if a token presents an unseen `kid` (rate-limited to avoid JWKS refresh amplification).
     - Validate RS256 signature, `aud == configured PLATODOOM_GOOGLE_CLIENT_ID`, `iss` in `{"accounts.google.com", "https://accounts.google.com"}`, `exp > now` (with `<= 60 s` clock skew tolerance), `iat <= now + 60 s`, and non-empty `sub`.
     - **Fail-Fast Requirement:** Never decode unverified JWT payloads; never fall back to skipping signature validation; fail server startup if `PLATODOOM_GOOGLE_CLIENT_ID` is set while the cryptographic RS256 verifier library is unavailable.
3. **Identity Resolution & 1-Step Handle Selection:**
   - Accounts are keyed **strictly on Google's immutable `sub`** (never mutable `email`).
   - **Returning `sub`:** Immediately creates a session, sets the `HttpOnly` cookie, and returns `{ "ok": true, "status": "authenticated", "user": ... }`.
   - **First-Time `sub`:** Stores a short-lived row in `pending_google_signups` (TTL `10 min`), generates a clean, collision-free suggested `@username` derived from the Google name/email prefix, and returns `{ "ok": true, "status": "needs_username", "pending_token": "...", "suggested_username": "...", "suggested_display_name": "..." }`.
   - User confirms or edits their `@username` in 1 tap → submits `POST /api/web/auth/google/complete` with `{ "pending_token", "username", "display_name?" }` → server atomically validates handle uniqueness, creates `users` + `auth_identities(provider='google')`, marks pending token consumed, issues the session cookie, and returns the authenticated user profile.
   - **Account Linking:** An already authenticated native user may call `POST /api/web/auth/link/google` (`{ "id_token" }`) to bind a Google `sub` (failing with `409 IDENTITY_ALREADY_LINKED` if that Google `sub` already belongs to another user). A Google-only user may call `POST /api/web/auth/link/password` (`{ "password" }`) to add password sign-in.

### 4.3 Session Transport, Cookies & CSRF Defense
1. **Opaque Server-Side Sessions:**
   - Generated with `32` bytes (`256` bits) of OS CSPRNG entropy, base64url-encoded; only `SHA-256(token)` is persisted in `sessions`.
   - Session lifetime: `30 days` (`2,592,000 s`) from creation.
   - `last_seen_at` updates MUST be throttled (only written to SQLite when existing `last_seen_at` is `> 3600 s` old) so read-only `GET /api/web/auth/me` requests do not incur SQLite write locks on every page load.
   - Expired or revoked sessions MUST be treated identically to unauthenticated requests and pruned periodically during writes or maintenance sweeps.
2. **Cookie Contract (`pd_session`):**
   - **Production HTTPS (`api.platodoom.com`):**
     - `Set-Cookie: pd_session=<opaque_token>; HttpOnly; Secure; SameSite=Lax; Path=/api/web/; Max-Age=2592000`
     - **CRITICAL:** MUST NOT include a `Domain=` attribute (host-only to `api.platodoom.com`), preventing cookie exposure to `platodoom.com` (`SkateAlley`) or other subdomains.
     - Works seamlessly across `https://world.platodoom.com` → `https://api.platodoom.com` in Chrome, Firefox, Desktop Safari, and iOS Safari because both share registrable site `platodoom.com` (`SameSite=Lax` permits same-site `GET` and `POST` fetch requests with `credentials: 'include'`).
   - **Local Loopback Dev (`http://127.0.0.1:*` / `http://localhost:*`):**
     - Omit `Secure` ONLY when the request is served on plain loopback HTTP without HTTPS termination (`X-Forwarded-Proto != https`); `HttpOnly; SameSite=Lax; Path=/api/web/` MUST still be enforced.
   - **Logout (`POST /api/web/auth/logout`):** Marks the current `token_hash` as `revoked_at = now` in SQLite and clears the cookie via `Max-Age=0`. **`POST /api/web/auth/logout-all`** revokes all active sessions for the current `user_id`.
3. **CSRF Defense-in-Depth:**
   - Every mutating endpoint (`POST`, `PATCH`, `DELETE`) MUST strictly validate the `Origin` header against the CORS allowlist.
   - Whenever a mutating request carries a `pd_session` cookie, a missing or non-matching `Origin` header MUST be rejected with `HTTP 403 CSRF_ORIGIN_REQUIRED`.
   - Mutating JSON endpoints MUST require `Content-Type: application/json` (or explicit `X-Platodoom-Request: 1` header on multipart uploads) so simple HTML `<form>` submissions cannot trigger state changes.

---

## 5. Access Control, Client IP Extraction & Rate-Limiting / Abuse Guards

### 5.1 Authoritative Client IP Resolution Behind Cloudflare Tunnel
- Because `platodoom/web_api.py` listens on `127.0.0.1:8787` behind `cloudflared`, `client_address[0]` is always `127.0.0.1` for real internet visitors.
- **Extraction Contract:**
  1. When `client_address[0]` is loopback (`127.0.0.1` or `::1`) AND `CF-Connecting-IP` is present and parses as a valid IPv4 or IPv6 address, use `CF-Connecting-IP` as the authoritative visitor IP.
  2. Otherwise (local development without Cloudflare Tunnel), use `client_address[0]`.
  3. Never trust arbitrary `X-Forwarded-For` header chains for rate-limiting decisions (spoofable if misconfigured).
- **IP Normalization for Rate-Limit Buckets (`ip_key`):**
  - IPv4: exact canonical dotted-quad (`a.b.c.d`).
  - IPv6: normalize to the `/64` network prefix (e.g., `2001:db8:abcd:0012::/64`) so client-side IPv6 privacy address rotation cannot trivially bypass the 1-request anonymous IP cap.

### 5.2 Complete Quota & Rate-Limiting Policy Matrix

| Action / Endpoint Group | Identity Scope | Default Limit (Operator-Configurable) | Window | On Exceeded Behavior |
|---|---|---|---|---|
| **Browse Feed / Channels / Public Profiles** (`GCS`, `GET /health`, `/channels`, `/library`, `/users/<h>`, `/jobs/<id>`) | All | No guest submission cap (normal transport hygiene only) | — | Never consumes the anonymous 1-render cap |
| **Anonymous GPU Submission** (`POST /api/web/submit/scene`, `/api/submissions/scene`, `POST /api/web/submit/swap`) | Unauthenticated (`user_id IS NULL`), keyed by `ip_key` | **Strictly `1` submission** | Rolling **`24 h`** (`86,400 s`) by default *(configurable to `0` = lifetime cap via `PLATODOOM_ANON_RENDER_WINDOW_SEC`)* | `HTTP 429` `ANONYMOUS_QUOTA_EXCEEDED` + `retry_after_sec` + actionable UI prompt to Sign Up / Continue with Google (preserving user's draft!) |
| **Anonymous Selfie Ortho Preview** (`POST /api/web/ortho/preview`) | Unauthenticated, keyed by `ip_key` | **`5` previews** (allows selfie retries before spending the 1 render, while bounding Gemini image API cost) | Rolling `24 h` | `HTTP 429` `RATE_LIMITED` + prompt to sign in |
| **Native Account Registration** (`POST /api/web/auth/register`) | Keyed by `ip_key` | **`3` new native accounts** *(anti-bypass guard preventing unlimited password-only account churn to circumvent the 1-render guest cap)* | Rolling `24 h` | `HTTP 429` `REGISTRATION_RATE_LIMITED` + `retry_after_sec` |
| **Native Login Failures** (`POST /api/web/auth/login`) | Keyed by `ip_key` AND `username_lower` | **`10` failed attempts** | Rolling `15 min` (`900 s`) | `HTTP 429` `LOGIN_RATE_LIMITED` + `retry_after_sec` |
| **Google Auth Attempts** (`POST /api/web/auth/google*`) | Keyed by `ip_key` | **`20` attempts** | Rolling `15 min` | `HTTP 429` `RATE_LIMITED` |
| **Authenticated GPU Submissions** (`POST /api/web/submit/{scene,swap}`) | Signed-in `user_id` | **`10` submissions / `24 h`** AND **`<= 2` active (`PENDING_COMPILE` / `QUEUED` / `RUNNING`) jobs simultaneously** *(protects single-Colab FIFO queue)* | Rolling `24 h` + live active check | `HTTP 429` `USER_QUOTA_EXCEEDED` or `USER_ACTIVE_JOB_LIMIT` with exact counts & retry info |
| **Profile / Avatar Updates** (`PATCH /api/web/profile`, `POST /api/web/profile/avatar`) | Signed-in `user_id` | **`10` updates / `15 min`** | Rolling `15 min` | `HTTP 429` `RATE_LIMITED` |

### 5.3 Atomic Quota Reservation & Rollback Invariant
For every anonymous (`1`-request) or authenticated GPU submission:
1. Validate payload schema and local preconditions **before** reserving quota (a malformed form with missing prompt returns `400` and MUST NOT consume the guest's 1 render!).
2. Reserve the quota slot atomically inside a `BEGIN IMMEDIATE` SQLite transaction (checks current window count, increments by `1`, commits and releases lock in `< 10 ms`).
3. Execute GCS staging writes, Gemini compilation / queue enqueue, and `trigger_ondemand_orchestrator()` completely **outside** any SQLite transaction.
4. **Automatic Failure Refund:** If GCS staging or initial enqueue fails with an infrastructure error (`5xx`) before a job is durably written to `platodoomsocial/queue/`, atomically decrement the reserved quota counter back by `1` so transient server errors never permanently burn a visitor's 1 free render.

---

## 6. Authoritative Creator Attribution & `{GCS Single Source of Truth}` Propagation

### 6.1 Anti-Impersonation Rules on `+ Create`
| Caller State | `creator_user_id` Written | `creator_handle` Written | `creator` Display Field Written | Client-Provided `creator` Field Behavior |
|---|---|---|---|---|
| **Authenticated User** | Session's immutable `user_id` | Session's canonical `username_lower` | Session's `username` (e.g., `PlatoDoom`) | **Ignored / overridden server-side** (zero impersonation possible) |
| **Anonymous Guest** | `null` (omitted) | `""` | `""` (rendered as `Anonymous`) | **Forced to `""`** (guests cannot type or spoof any `@handle` and cannot inject videos into any user's public profile) |
| **Local Studio (`platodoom films`)** | `null` (unless linked in future) | `""` | Existing optional human `creator` string (`<= 80` chars) | Existing FS-033 studio behavior preserved 100% |

### 6.2 End-to-End Lossless Metadata Schema Propagation
Two optional backwards-compatible fields — `creator_user_id` (string UUID or `null`) and `creator_handle` (canonical lowercase handle string `""`) — MUST flow losslessly across the entire rendering & packaging pipeline:

1. **Web API Submission Staging (`platodoom/web_api.py`):** Written into `platodoomsocial/queue/<batch_job_id>.json`, `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json`, and SQLite `user_jobs`.
2. **Gemini Compilation (`platodoom/gemini_compiler.py`):** Preserved into compiled `episode.json` and `swap_job.json` manifests.
3. **`{Web Delivery Packaging}` (`platodoom/gcs_storage.py`, `MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`):**
   - Preserved in `video_meta.json`, updated `metadata.json`, and CAS-projected `feeds/catalog.json` entries.
   - `set_metadata` edits from local Studio MUST NOT accidentally strip existing `creator_user_id` / `creator_handle` unless explicitly cleared by an operator.
4. **Frontend Catalog Normalization (`web/js/gcs-feed.js`):**
   - Exposes `entry.creator_user_id` (string or `""`) and `entry.creator_handle` (lowercase string or `""`) alongside `entry.creator`.
   - Legacy catalog entries without these fields normalize safely to `""` with zero runtime errors.

---

## 7. External HTTP API Contract (`https://api.platodoom.com/api/web/...`)

All endpoints return JSON (`Content-Type: application/json; charset=UTF-8`, `Cache-Control: no-store`) with deterministic error payloads `{ "ok": false, "error": "<ERROR_CODE>", "message": "<human-readable>", "details"?: { ... } }`.

| Method & Path | Auth | Request Payload | Success Response (`200` / `201`) | Key Error Codes |
|---|---|---|---|---|
| `GET /api/web/health` | Public | — | Existing health fields + `auth_enabled: true`, `google_auth_enabled: bool`, `anon_render_limit: int`, `anon_render_window_sec: int` | `403 ORIGIN_NOT_ALLOWED` |
| `POST /api/web/auth/register` | Public | `{ "username", "password", "display_name?" }` | `201` + `Set-Cookie: pd_session` + `{ "ok": true, "user": <PrivateUser> }` | `400 INVALID_USERNAME`, `400 RESERVED_USERNAME`, `400 WEAK_PASSWORD`, `409 USERNAME_TAKEN`, `429 REGISTRATION_RATE_LIMITED` |
| `POST /api/web/auth/login` | Public | `{ "username", "password" }` | `200` + `Set-Cookie: pd_session` + `{ "ok": true, "user": <PrivateUser> }` | `401 INVALID_CREDENTIALS` *(uniform)*, `403 ACCOUNT_DISABLED`, `429 LOGIN_RATE_LIMITED` |
| `POST /api/web/auth/google` | Public | `{ "id_token" }` | `200` either `{ "ok": true, "status": "authenticated", "user": <PrivateUser> }` (+ `Set-Cookie`) OR `{ "ok": true, "status": "needs_username", "pending_token", "suggested_username", "suggested_display_name" }` | `400 GOOGLE_AUTH_UNCONFIGURED`, `401 INVALID_GOOGLE_TOKEN`, `403 ACCOUNT_DISABLED`, `429 RATE_LIMITED` |
| `POST /api/web/auth/google/complete` | Public | `{ "pending_token", "username", "display_name?" }` | `201` + `Set-Cookie: pd_session` + `{ "ok": true, "user": <PrivateUser> }` | `400 INVALID_USERNAME`, `400 RESERVED_USERNAME`, `401 PENDING_TOKEN_INVALID_OR_EXPIRED`, `409 USERNAME_TAKEN` |
| `GET /api/web/auth/me` | Optional cookie | — | `200` `{ "ok": true, "authenticated": bool, "user": <PrivateUser \| null>, "quota": { "scope", "remaining", "limit", "window_sec", "active_jobs", "max_active_jobs" } }` | `403 ORIGIN_NOT_ALLOWED` |
| `POST /api/web/auth/logout` | Optional cookie | `{}` | `200` + clears `pd_session` cookie + `{ "ok": true }` | `403 CSRF_ORIGIN_REQUIRED` |
| `POST /api/web/auth/logout-all` | Required cookie | `{}` | `200` + revokes all user sessions + clears cookie + `{ "ok": true, "revoked_count": int }` | `401 AUTH_REQUIRED`, `403 CSRF_ORIGIN_REQUIRED` |
| `POST /api/web/auth/link/google` | Required cookie | `{ "id_token" }` | `200` `{ "ok": true, "providers": ["password", "google"] }` | `401 AUTH_REQUIRED`, `401 INVALID_GOOGLE_TOKEN`, `409 IDENTITY_ALREADY_LINKED` |
| `POST /api/web/auth/link/password` | Required cookie | `{ "password" }` | `200` `{ "ok": true, "providers": ["google", "password"] }` | `401 AUTH_REQUIRED`, `400 WEAK_PASSWORD`, `409 PASSWORD_ALREADY_SET` |
| `PATCH /api/web/profile` | Required cookie | `{ "display_name?", "bio?" }` | `200` `{ "ok": true, "user": <PrivateUser> }` | `400 VALIDATION_ERROR`, `401 AUTH_REQUIRED`, `429 RATE_LIMITED` |
| `POST /api/web/profile/avatar` | Required cookie | `multipart/form-data` (`avatar` image `<= 5 MiB`, JPEG/PNG/WebP only; SVG/HTML rejected) | `200` `{ "ok": true, "avatar_url": "...", "user": <PrivateUser> }` (Pillow re-encoded `<= 256×256` WebP/PNG, EXIF stripped, served safely via `GET /api/web/avatars/<avatar_id>.webp` or safe public asset path) | `400 INVALID_IMAGE`, `413 PAYLOAD_TOO_LARGE`, `401 AUTH_REQUIRED`, `429 RATE_LIMITED` |
| `GET /api/web/profile/jobs` | Required cookie | `?limit=20` (`<= 50`) | `200` `{ "ok": true, "jobs": [ <UserJobSummary> ] }` (live status hydrated for active jobs) | `401 AUTH_REQUIRED` |
| `GET /api/web/users/<handle>` | Public | — | `200` `{ "ok": true, "profile": <PublicUser> }` *(contains ONLY `user_id`, `username`, `username_lower`, `display_name`, `bio`, `avatar_url`, `created_at` — NEVER emails, hashes, providers, IPs, or session metadata!)* | `404 USER_NOT_FOUND` |
| `POST /api/web/submit/scene` & `POST /api/web/submit/swap` *(extended)* | Optional cookie | Existing FS-035/FS-036 payload | Existing `202` payload + `creator_handle`, `quota_remaining` | Existing validation errors + `429 ANONYMOUS_QUOTA_EXCEEDED`, `429 USER_QUOTA_EXCEEDED`, `429 USER_ACTIVE_JOB_LIMIT` |

*(Strict Data Minimization: `<PrivateUser>` returns `user_id`, `username`, `username_lower`, `display_name`, `bio`, `avatar_url`, `providers` (`['google']`, `['password']`, or both), and `created_at`. It NEVER returns `password_hash`, Google `sub`, or raw session tokens. `<PublicUser>` additionally omits `providers` and `email_private`.)*

---

## 8. Frontend UX, 4-Tab Hardware Layout & Public Profile Requirements (`web/`)

### 8.1 4-Tab Sculpted Hardware Bottom Dock
- Expand the persistent bottom dock (`web/index.html`, `web/css/shell.css`) from 3 tabs to 4 tabs:
  - **`FEED`** (`data-tab="feed"`)
  - **`+ CREATE`** (`data-tab="create"`)
  - **`CHANNELS`** (`data-tab="channels"`)
  - **`PROFILE`** (`data-tab="profile"`)
- **Responsive Mobile Geometry Budget (`320px`, `375px`, `390px`, `430px` viewports):**
  - All 4 buttons MUST sit on a single horizontal row inside `--dock-h: 80px` with zero wrapping, zero horizontal scrollbar, and zero clipped letters.
  - Tighten horizontal padding (`<= 10px` dock sides), inter-button gap (`<= 6px`), and responsive font sizing (`clamp(9.5px, 2.5vw, 11.5px)`, tighter letter-spacing on narrow screens) while keeping touch target height `>= 37px` (`>= 44px` effective tap zone).
  - When authenticated, display a subtle phosphor-cyan status dot on the `PROFILE` dock button; clicking `PROFILE` when viewing another user's public profile returns cleanly to the signed-in user's own profile (or sign-in view when signed out).

### 8.2 `PROFILE` Tab States
1. **Signed-Out Auth Deck:**
   - Fits seamlessly inside the existing Greco-Roman temple scroll well + Y2K brushed-pewter hardware styling.
   - Displays **"Continue with Google"** button at top (rendered via GIS when `googleClientId` is configured and `google.accounts.id` loads; gracefully omitted if unconfigured or blocked by ad-blocker with zero console crash).
   - Segmented **Log In / Sign Up** toggle for native username + password:
     - Sign Up collects: `@username`, optional `Display Name`, `Password`, `Confirm Password`, plus concise one-line notice that no email is collected (link Google after sign-up for recovery).
     - Log In collects: `Username`, `Password`.
   - First-time Google onboarding state (`status === "needs_username"`): shows a clean 1-step **"Choose your @username"** card pre-filled with `suggested_username` so the user can confirm in 1 tap.
   - Offline state: if `api.platodoom.com` is unreachable, clearly states *"Account server temporarily offline — Feed & Channels browsing stay online"* and disables form submits without throwing unhandled errors.
2. **Signed-In Dashboard (`My Profile`):**
   - **Identity Header:** Circular/framed avatar (or stylized initials medallion), `display_name`, `@username`, `bio`, published video count, **Copy Profile Link** button (`https://world.platodoom.com/?u=<username_lower>`), **Edit Profile** toggle, and **Sign Out** button.
   - **Edit Profile & Account Security Panel:** Edit `display_name`, `bio`, upload avatar (client-side `<= 5 MiB` check + preview), Link Google (if password-only) / Add Password (if Google-only), and **Sign Out All Devices**.
   - **Active & Recent Renders Strip:** Shows jobs from `GET /api/web/profile/jobs` (status pill `COMPILING` / `QUEUED` / `RENDERING` / `COMPLETED` / `FAILED`, title, timestamp, auto-polling active jobs every `8–10 s` while `PROFILE` tab is visible and stopping immediately when no active jobs remain or tab blurs).
   - **My Videos Grid:** 2- or 3-column vertical `9:16` poster cartridge grid filtered from `feeds/catalog.json` by `creator_user_id` (falling back to `creator_handle`). Tapping any video opens a dedicated vertical feed player starting at that video, with a clear **BACK TO PROFILE** pill button.

### 8.3 Clickable Public Creator Profiles (`?u=<handle>`)
1. **Feed Attribution Clickability (`web/js/player.js`):**
   - When a catalog video has a non-empty verified `entry.creator_handle`: render `@<creator>` in the LCD HUD strip as an interactive button (`data-action="open-profile"`). Tapping pauses playback cleanly and opens the **Public Profile View** for `entry.creator_handle`, updating browser history/URL to `?u=<creator_handle>`.
   - When `entry.creator_handle` is empty (anonymous or legacy studio string): render as non-clickable plain text (`Anonymous` or plain studio credit) — NEVER open a dead/404 profile screen.
2. **Public Profile View & Deep Linking (`?u=<handle>` & `?tab=profile`):**
   - Direct navigation to `https://world.platodoom.com/?u=<handle>` boots directly into that creator's public profile view.
   - Displays Back button (returns to prior tab/feed), avatar, `display_name`, `@username`, `bio`, video count, Share Profile Link button, and that creator's published video grid (tap any tile → plays their videos in a dedicated vertical reel).
   - **Offline Fallback Guarantee:** Fetches `GET /api/web/users/<handle>` in parallel with direct GCS `feeds/catalog.json`:
     - If API returns `200`: shows full profile (`display_name`, `bio`, `avatar_url`) + matching GCS videos.
     - If API is offline/unreachable AND GCS catalog contains `>= 1` videos with `creator_handle == handle`: renders the `@handle` profile header + full playable video grid with a subtle *"Extended profile details unavailable while server is offline"* badge.
     - If API returns `404` AND GCS catalog has `0` videos for `handle`: shows a clean *"Creator `@<handle>` not found"* empty state with a button back to Feed.

### 8.4 `+ Create` Tab Account & Quota Integration
- Display a compact account/quota banner at the top of `+ Create`:
  - **Signed In:** `"Posting as @<username> · <remaining>/<limit> renders left today"`; hides the manual free-text Creator input box so attribution is clearly automatic and unspoofable.
  - **Signed Out (Guest):** `"Guest mode: <remaining>/1 free render available · Sign in for @handle credit & higher limits"` with a 1-tap **"Sign In"** link to `PROFILE`; hides/disables manual Creator input (explicitly labelled `Anonymous`).
- **Draft Preservation:** Switching between `+ Create` and `PROFILE` (e.g., after hitting `429 ANONYMOUS_QUOTA_EXCEEDED`) MUST preserve the user's in-progress scenario/prompt, selected references, title, and description in memory so they can sign in and submit immediately without re-entering their work.
- **XSS Discipline:** All user-supplied strings (`username`, `display_name`, `bio`, `title`, `description`) MUST be HTML-escaped on every render path (zero raw unescaped interpolation into `innerHTML`).

---

## 9. Operational & Performance Budgets

| Operation / Surface | Target Budget | Measurement & Scale Condition |
|---|---|---|
| **Static Bundle (`web/`)** | `<= 1.5 MiB` total; `0` secrets; GIS script `async defer` | Zero blocking impact on First Contentful Paint or GCS feed playback |
| **Feed / Channels / `?u=<handle>` Video Playback** | **`0` Server Mac roundtrips** | Must remain `100%` playable when `api.platodoom.com` returns `502`/`503` or times out |
| **`GET /api/web/health`** | `p95 <= 30 ms` | Measured on loopback + Cloudflare Tunnel local overhead |
| **`GET /api/web/auth/me`** | `p95 <= 25 ms` | Single indexed `sessions.token_hash` join; zero SQLite writes when `last_seen_at` age `< 1 h` |
| **`GET /api/web/users/<handle>`** | `p95 <= 25 ms` | Indexed `users.username_lower` lookup |
| **`GET /api/web/profile/jobs`** | `p95 <= 35 ms` | Indexed `user_jobs(user_id, created_at DESC)` lookup |
| **`POST /api/web/auth/google` (Warm JWKS)** | `p95 <= 50 ms` | Local RS256 verification against in-memory cached Google JWKS (`<= 800 ms` on cold cache refresh) |
| **`POST /api/web/auth/login` & `register`** | `p95 <= 400 ms` | Intentional `~80–150 ms` `scrypt` CPU work performed strictly **outside** SQLite locks |
| **SQLite Write Lock Hold Time** | `<= 10 ms` per transaction | `WAL` + `busy_timeout=5000`; zero `database is locked` errors under `50` concurrent requests at `10,000` users / `50,000` sessions / `100,000` rate-limit rows |
| **Avatar Upload Processing** | `<= 250 ms` for `<= 5 MiB` image | Pillow decode + center-square crop + resize `<= 256×256` + EXIF strip + WebP/PNG re-encode |
| **HTTPS Cutover Availability** | `0 s` downtime on `https://platodoom.com/` (`SkateAlley`) | `SkateAlley` DNS & Pages config untouched |

---

## 10. Edge Cases, Security Threats & Deterministic Failure Modes

| # | Edge Case / Threat Vector | Required Deterministic System Behavior |
|---|---|---|
| **E1** | **Simultaneous double-click from same anonymous IP** attempting to submit 2 renders concurrently | `BEGIN IMMEDIATE` atomic check-and-increment in `rate_limits` allows strictly `1` submission (`202`) and rejects the second immediately with `429 ANONYMOUS_QUOTA_EXCEEDED`. |
| **E2** | **Anonymous guest submits malformed request (`400`) or hits transient GCS `503`** | Validation rejects `400` *before* quota reservation; infrastructure `5xx` before durable queue write atomically refunds the reserved slot so the guest does not lose their 1 free render. |
| **E3** | **Anonymous visitor switches IPv6 privacy address on same home network** | Rate-limit key normalizes IPv6 addresses to `/64` prefix, preserving the `1`-render cap across privacy address rotations. |
| **E4** | **Attacker bypasses anonymous 1-render cap by scripting unlimited native sign-ups** | `POST /api/web/auth/register` enforces per-IP registration cap (`3 / 24h`) returning `429 REGISTRATION_RATE_LIMITED`; every account is also bounded by per-user active-job (`<= 2`) and daily (`<= 10`) caps. |
| **E5** | **Client sends forged `creator` or `creator_handle` field in `+ Create` payload** | Server ignores client-supplied `creator` on web submissions: stamps verified session identity for signed-in users and `""` (`Anonymous`) for guests. |
| **E6** | **Username race condition or mixed-case collision (`Plato` vs `plato`)** | `UNIQUE(username_lower)` constraint in SQLite atomically rejects the losing insert with `409 USERNAME_TAKEN`. |
| **E7** | **Username enumeration via login error messages or response timing** | Missing username executes dummy `scrypt` verification and returns the exact same `401 INVALID_CREDENTIALS` (`"Invalid username or password."`) as wrong password. |
| **E8** | **Google ID token tampered, expired, wrong `aud`, wrong `iss`, or Google JWKS key rotated** | Wrong signature / `aud` / `iss` / `exp` rejected with `401 INVALID_GOOGLE_TOKEN`. Unknown `kid` triggers one bounded JWKS refresh before failing if still unrecognized. |
| **E9** | **User's Google email changes later on Google's side** | Account remains intact and logs in seamlessly because `auth_identities.provider_subject` keys strictly on immutable Google `sub`. |
| **E10** | **Safari / iOS Safari ITP blocking cross-site cookies** | Frontend (`world.platodoom.com`) and API (`api.platodoom.com`) share registrable domain `platodoom.com`, making `SameSite=Lax` host-only cookies first-party / same-site and permitted on iOS Safari. |
| **E11** | **Cross-site or cross-subdomain CSRF attempt (including from `platodoom.com`)** | Cookie is host-only on `api.platodoom.com` (never sent to `platodoom.com`), and every cookie-bearing mutating request requires exact `Origin == https://world.platodoom.com` + non-simple header/content-type, else `403`. |
| **E12** | **Malicious SVG/HTML or GPS-tagged photo uploaded as avatar** | Non-raster/SVG/HTML uploads rejected by Pillow image verification (`400 INVALID_IMAGE`); valid JPEG/PNG/WebP re-encoded to fresh pixels with all EXIF/GPS metadata stripped. |
| **E13** | **SSH Server Mac rebooting or offline while visitors use site** | `FEED`, `CHANNELS`, video streaming, and `?u=<handle>` video grids stay `100%` functional from public GCS; `PROFILE` and `+ Create` display clear offline status without uncaught JS exceptions. |
| **E14** | **SQLite database backed up while active requests write to WAL** | Backup utility uses SQLite online `.backup()` API (atomic consistent snapshot), never raw file copy; refuses to upload backups to any GCS bucket with public `allUsers` IAM. |
| **E15** | **Cloudflare DNS set to proxied (orange cloud) on `world.platodoom.com` during GitHub Pages cert issuance** | Runbook and verification explicitly require **DNS only (grey cloud)** for `world` CNAME so GitHub Pages completes ACME TLS provisioning cleanly. |

---

## 11. Objectively Measurable `{correct required outputs}` & Verification Plan

Implementation is considered `{sufficient}` and complete ONLY when every measurable output below passes against live runtime reality (not solely synthetic mocks):

### 11.1 Phase 1 Outputs (Domain, Branding & Persistent Tunnel)
1. **DNS & TLS:**
   - `dig +short CNAME world.platodoom.com` returns `luisp1028.github.io.`
   - `curl -sI https://world.platodoom.com/` returns `HTTP/2 200` with valid TLS certificate.
   - `curl -s https://world.platodoom.com/` contains `<title>PLATODOOM WORLD</title>` and zero secret patterns.
   - `curl -sI https://luisp1028.github.io/platodoom-cli/` returns `301` redirecting to `https://world.platodoom.com/`.
   - `curl -sI https://platodoom.com/` continues returning `HTTP/2 200` (`SkateAlley` completely unaffected).
   - `curl -s https://api.platodoom.com/api/web/health` returns `HTTP 200` JSON with `"ok": true`, `"auth_enabled": true`.
2. **Credentialed CORS:**
   - Preflight `OPTIONS` with `Origin: https://world.platodoom.com` returns `HTTP 204` with `Access-Control-Allow-Origin: https://world.platodoom.com` and `Access-Control-Allow-Credentials: true`.
   - Requests with `Origin: http://world.platodoom.com` or `Origin: https://evil.example.com` return `HTTP 403` (`ORIGIN_NOT_ALLOWED`) with zero `Access-Control-Allow-Origin` header.

### 11.2 Phase 2 Outputs (Accounts, Quotas, Profiles & Attribution)
3. **Private SQLite WAL Perimeter & Concurrency:**
   - `~/.platodoom/social_auth.db` initializes with file mode `0600`, `PRAGMA journal_mode` == `wal`, `PRAGMA foreign_keys` == `1`, and all required tables/indexes.
   - Zero auth/PII objects written to `gs://platodoom-films/`.
   - Live concurrency test firing `20` parallel requests from the same anonymous `CF-Connecting-IP` against `POST /api/web/submit/scene` produces **strictly `1` `HTTP 202`** and **`19` `HTTP 429 ANONYMOUS_QUOTA_EXCEEDED`** with zero SQLite lock errors.
   - Live refund test confirming a `400` validation failure or forced pre-enqueue GCS `503` leaves the guest's `1` render unconsumed.
4. **Native Auth, Google Auth & Session Isolation:**
   - Registering `@TestUser` creates lowercase canonical `testuser`, rejects duplicate `TESTUSER` (`409`), rejects reserved handles (`400`), rejects `< 8`-char passwords (`400`), and caps `4th` native sign-up from the same IP in `24h` (`429`).
   - Login sets `HttpOnly; SameSite=Lax; Path=/api/web/` cookie (plus `Secure` under HTTPS, **zero `Domain=` attribute**); wrong password and nonexistent user return identical `401 INVALID_CREDENTIALS`.
   - `POST /api/web/auth/google` cryptographically verifies signed RS256 ID token against JWKS, rejects tampered/expired/wrong-`aud` tokens (`401`), routes new `sub` through `needs_username` → `google/complete`, and logs returning `sub` straight in.
   - `POST /api/web/auth/logout` and `logout-all` immediately invalidate sessions in SQLite so subsequent `GET /api/web/auth/me` returns `authenticated: false`.
   - Mutating cookie request missing `Origin` header fails fast with `HTTP 403 CSRF_ORIGIN_REQUIRED`.
5. **Verified Attribution & Public Profiles End-to-End:**
   - Authenticated `+ Create` submission stamps authoritative `creator_user_id` + `creator_handle` (ignoring spoofed client `creator`) across `platodoomsocial/queue/`, `metadata.json`, compiled manifest, `video_meta.json`, and `feeds/catalog.json`; anonymous submission stamps `creator: ""`, `creator_handle: ""`, `creator_user_id: null`.
   - `GET /api/web/users/<handle>` returns strictly public fields (zero `password_hash`, `email_private`, `google_sub`, `ip_key`).
   - Browser verification (Playwright / live mobile viewports `320px`, `390px`, `430px`):
     - All 4 dock buttons (`FEED`, `+ CREATE`, `CHANNELS`, `PROFILE`) fit on a single row with zero wrap/overflow/clipping.
     - Signing up, editing bio/avatar, uploading valid avatar (rejecting SVG), viewing `Active Renders`, clicking verified `@handle` on a feed video to open `?u=<handle>`, and reloading `?u=<handle>` while simulating API offline (proving GCS fallback video grid renders cleanly) all pass with zero console errors.
6. **Zero Regression:**
   - All existing `tests/test_web_api.py`, `tests/test_fs033_wipe_and_metadata.py`, `tests/test_fs035_social_full_parity.py`, and `tests/test_fs036_long_clips_keyframes_chaining.py` suites pass 100% alongside new FS-039 unit, concurrency, and browser E2E tests.

---

## 12. Operator Confirmation Items Prior to Implementation

All defaults above are complete and `{sufficient}` for handoff; confirm or adjust these three operator preferences before implementation begins:

| # | Configurable Parameter | Default Locked in Spec | Operator Alternative |
|---|---|---|---|
| **1** | **Frontend Subdomain** | `https://world.platodoom.com` (API: `https://api.platodoom.com`) | Confirmed by operator (`PLATODOOM WORLD`) |
| **2** | **Anonymous 1-Render Window** | `1` render per IP per **`24 h` rolling window** (avoids permanent lockouts on shared Wi-Fi / CGNAT) | Lifetime cap (`PLATODOOM_ANON_RENDER_WINDOW_SEC=0`) or `7 d` rolling window |
| **3** | **Execution Order** | **Phase 1 first** (DNS + `PLATODOOM WORLD` title + GitHub Pages custom domain + named tunnel `api.platodoom.com`), then **Phase 2** (SQLite WAL auth, Google + native accounts, 4-tab `PROFILE`, `?u=<handle>`) | Single combined PR (still requires DNS + Google OAuth Client ID before live E2E) |


## Discovery Artifact: `codebase-map.md`
# Codebase & Runtime Dataflow Map — FS-039 Part 2 of 3

**Run ID:** `20261226T212312-140-iv62`  
**Branch:** `agent/codebase-mapper-20261226T212312-140-iv62` (based on merged FS-039 Part 1 commit `74781dd`)  
**Target Spec:** `functional_specification_039.md` — **PART 2 OF 3 Scope Override** (`§3..§7`, `§9 [backend]`, `§10 E1..E12/E14`, `§11.2 #3-#5` ONLY; Part 3 `web/` UI is strictly deferred).  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`.

---

## 1. Current Project Shape, Entry Points & Runtime Environment

### 1.1 Active Backend Entry Points & Relevant Modules

| Path | Lines | Current Role in FS-039 Part 2 | Status |
|---|---:|---|---|
| `platodoom/web_api.py` | 3,101 | Standalone SSH Server Mac HTTP backend (`WebApiHTTPServer`, `WebApiHTTPHandler`, `WebApiService`, `WebOrthoPreviewStore`, `run_web_api_cli`). Already has Part 1 credentialed HTTPS CORS, strict loopback bind guard, `CF-Connecting-IP` extraction, IPv6 `/64` normalization, and placeholder `auth_enabled` / `google_auth_enabled` checks in `get_health()`. | **Primary edit target** |
| `platodoom/social_auth.py` *(missing)* | — | Dedicated private SQLite WAL store, `scrypt` password hasher, Google JWKS RS256 verifier, opaque `pd_session` session manager, atomic `BEGIN IMMEDIATE` rate-limiter / quota reservation + rollback, `user_jobs` owner index, Pillow avatar sanitizer/store, and online SQLite `.backup()` + private GCS IAM guard. | **New module to create** |
| `platodoom/gcs_storage.py` | 3,913 | `{GCS Single Source of Truth}` JSON API client (`FilmsGCSStore`), `normalize_video_metadata`, `build_social_metadata_doc`, `write_social_metadata_json`, `package_rendered_video_for_web`, `_build_catalog_entry_from_meta`, `_project_meta_into_catalog`, `curate_catalog_video`, and bucket IAM helper `ensure_public_read_iam`. | **Edit target** (add lossless `creator_user_id` & `creator_handle` propagation + private backup bucket IAM check) |
| `platodoom/gemini_compiler.py` | 1,462 | Direct Gemini API prompt compiler (`compile_website_custom_scene_submission`, `compile_website_swap_submission`, `sweep_pending_compile_jobs`). | **Edit target** (preserve `creator_user_id` & `creator_handle` into compiled manifests) |
| `platodoom/batch_queue.py` | 2,540 | GCS FIFO queue records & CAS transitions (`_normalize_and_sync_job_record`, `enqueue_website_submission_job`, `transition_compiled_job_to_queued`, `resolve_batch_job_location`, `list_batch_queue_jobs`). | **Edit target** (preserve `creator_user_id` & `creator_handle` on queue records & guard published manifests against validator stripping) |
| `platodoom/config.py` | 1,075 | Shared configuration loader and `resolve_platodoom_home(env)` (`L329-L335`). | **Reuse only** (no edit required) |
| `scripts/web_api_server.py` | 20 | Standalone CLI wrapper invoking `platodoom.web_api.run_web_api_cli()`. | **Entrypoint** (auto-inherits new CLI flags) |
| `server/app.py` & `server/__init__.py` | 60 / 71 | Package entrypoints re-exporting `platodoom.web_api` public symbols and delegating `__main__` to `run_web_api_cli()`. | **Entrypoint** (re-export any new public auth symbols if appropriate) |
| `server/cloudflare_tunnel.py` & `server/README.md` | 542 / 175 | Part 1 named tunnel ingress generator (`api.platodoom.com -> 127.0.0.1:8787`) and macOS `launchd` plist builder (`com.platodoom.web-api`, `com.platodoom.cloudflared`, `com.platodoom.social-safety-check`). | **Reuse / optional env passthrough** |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | Cell 1 + Cell 5 | `{FIFO Batch Notebook}` for Ref2VA episodes. Contains inline `package_and_publish_web_delivery(...)` (Cell 1 `L1399-L1738`) and call site (Cell 5 `L1221-L1238`). | **Targeted edit ONLY** (catalog/metadata projection for `creator_user_id` & `creator_handle`; do NOT touch video/ComfyUI/FFmpeg) |
| `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | Cell 1 + Cell 5 | `{FIFO Batch Notebook}` for Character Swap. Contains inline `package_and_publish_web_delivery(...)` (Cell 1 `L1399-L1738`) and call site (Cell 5 `L704-L720`). | **Targeted edit ONLY** (catalog/metadata projection for `creator_user_id` & `creator_handle`; do NOT touch video/ComfyUI/FFmpeg) |
| `requirements.txt` | 10 | Python dependency manifest. Currently **missing** cryptographic RS256/JWKS verifier dependencies. | **Edit target** |

> **CLI Routing Note (Zero Edit Needed in Out-of-Scope `platodoom/cli.py`):** `platodoom/cli.py` (`L770-L773`, `L874-L882`) already forwards every `platodoom web-api <args...>` invocation verbatim into `platodoom.web_api.run_web_api_cli(...)`. Adding `--auth-db`, `--reset-password <username>`, `--backup-auth-db`, and `--backup-gcs-bucket` to `build_web_api_arg_parser()` in `platodoom/web_api.py` automatically wires `platodoom web-api --reset-password <username>` (FS-039 §4.1) without touching `platodoom/cli.py`.

> **Strictly Deferred / Skipped Surfaces (Per Scope Override):**
> - Do **NOT** edit any `web/` files (`web/index.html`, `web/css/*`, `web/js/*`, `web/config.js`) — deferred to Part 3.
> - Skip `platodoom/films.py`, `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/visual_styles.py`, `platodoom/watermark.py`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/cli.py`, `platodoom/session.py`, direct studio notebooks, and `/Users/diesel/desktop/mycastle`.

### 1.2 Empirically Verified Python Runtime & Crypto Packaging Baseline

Live read-only interpreter probes run in this workspace establish the exact installed package reality:

| Interpreter | Python | `sqlite3` | `hashlib.scrypt` | `PIL` (Pillow) | `jwt` (PyJWT) | `cryptography` | `google.auth` / `id_token` | `requests` / `httpx` |
|---|---|---|---|---|---|---|---|---|
| `/opt/anaconda3/bin/python` *(picked by `server/cloudflare_tunnel.py:_resolve_preferred_python_bin`)* | `3.12.7` | `3.45.3` | `True` | `10.4.0` | `2.15.1` | `43.0.0` | `2.62.0` (`id_token` OK) | `2.32.3` / `0.28.1` |
| `/opt/homebrew/bin/python3` *(default shell `python3`)* | `3.14.7` | `3.53.4` | `True` | `12.3.0` | **MISSING** | **MISSING** | **MISSING** | **MISSING** / **MISSING** |
| `~/.platodoom/venv/bin/python3` | `3.14.7` | `3.53.4` | `True` | **MISSING** | **MISSING** | **MISSING** | **MISSING** | **MISSING** / **MISSING** |
| `/usr/bin/python3` | `3.9.6` | `3.51.0` | `False` | **MISSING** | **MISSING** | **MISSING** | **MISSING** | **MISSING** / **MISSING** |

**Current `requirements.txt` (10 lines):**
`selenium==4.41.0`, `webdriver-manager==4.1.2`, `PyYAML==6.0.1`, `pydantic==2.14.1`, `httpx==0.28.1`, `google-genai>=1.0.0`, `Pillow>=10.0.0`, `numpy>=1.26.0`, `scipy>=1.11.0`, `google-cloud-storage>=2.14.0`.

**Critical Packaging Implications:**
1. `requirements.txt` MUST add explicit RS256/JWKS dependencies: `PyJWT>=2.8.0` and `cryptography>=42.0.0` (note: verifying Google RS256 JWTs via `PyJWT` + `cryptography` over stdlib `urllib.request` JWKS fetch avoids `google-auth` gRPC FutureWarnings and keeps full control over `Cache-Control: max-age` clamping `[300s, 21600s]` and bounded unseen-`kid` refresh per FS-039 §4.2 & E8).
2. Startup fail-fast invariant (FS-039 §1.3 #3 & §4.2): Whenever `PLATODOOM_GOOGLE_CLIENT_ID` is non-empty, `WebApiService` / `SocialAuthStore` MUST verify at initialization that `jwt` + `cryptography` (or configured RS256 backend) import cleanly and raise a fatal startup error if missing — NEVER silently disable verification or decode unverified JWT payloads.
3. Tests exercising live RS256 Google JWKS signing/verification must run with an interpreter that has `PyJWT` + `cryptography` (e.g., `/opt/anaconda3/bin/python` on this host, or after installing into active venv).

---

## 2. End-to-End Runtime Dataflow & Storage Architecture

### 2.1 Current HTTP Request Lifecycle (`platodoom/web_api.py`)

```
Browser (https://world.platodoom.com)
  │  fetch(..., { credentials: "include" })
  ▼
Cloudflare Edge (https://api.platodoom.com) — injects authoritative CF-Connecting-IP
  ▼
cloudflared Named Tunnel ──► 127.0.0.1:8787 (WebApiHTTPServer / ThreadingHTTPServer)
  │
  ▼
WebApiHTTPHandler (platodoom/web_api.py:2660-2965)
  ├── _verify_cors_origin()                [L2688-L2703] Validates Origin against allowed_origins; 403 ORIGIN_NOT_ALLOWED
  ├── _get_client_ip() / _get_client_ip_key() [L2681-L2686] Reads CF-Connecting-IP (loopback peer only) + IPv6 /64 norm
  ├── _write_cors_and_security_headers()   [L2705-L2715] Sets exact ACAO, ACAC: true, Vary: Origin, X-Content-Type-Options
  ├── do_OPTIONS()                         [L2804-L2814] Returns 204 preflight (allows GET, POST, PATCH, DELETE, OPTIONS)
  ├── do_GET()                             [L2816-L2860] Routes: /api/web/health, /channels, /library, /ortho/preview/<id>, /jobs/<id>
  ├── do_POST()                            [L2862-L2965] Routes: /api/web/ortho/{preview,approve,cancel}, /upload/video,
  │                                                              /submit/scene, /api/submissions/scene, /submit/swap
  └── [MISSING] do_PATCH(), Cookie parser, Set-Cookie emitter, CSRF origin/content-type gate, auth/profile/users/avatars routes
```

**Part 1 Foundations Already Merged in `platodoom/web_api.py` (Reuse Directly — Do Not Duplicate):**
- `ALLOWED_CORS_METHODS = "GET, POST, PATCH, DELETE, OPTIONS"` (`L92`)
- `ALLOWED_CORS_HEADERS = "Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request"` (`L93`)
- `DEFAULT_ALLOWED_CORS_ORIGINS = ("https://world.platodoom.com", "https://*.github.io")` (`L88-L91`)
- `is_loopback_host(host)` (`L202-L216`)
- `extract_client_ip(remote_addr, headers)` (`L255-L271`) — strictly ignores `X-Forwarded-For`, rejects duplicate `CF-Connecting-IP` headers via `_extract_single_header` (`L219-L252`)
- `normalize_ip_key(ip_str)` (`L274-L286`) — canonical IPv4 dotted-quad / IPv6 RFC 5952 `/64` prefix
- `resolve_client_ip_key(remote_addr, headers)` (`L289-L294`)
- `is_origin_allowed(origin, allowed_origins)` (`L418-L446`)
- `stream_multipart_file_to_temp(...)` (`L617-L889`) — bounded `<= 1 MiB` streaming multipart parser with `0o600` temp file (reusable for `POST /api/web/profile/avatar` with `max_bytes=5*1024*1024`, `expected_file_fields=("avatar", "file", "image")`)
- `WebApiService.get_health()` (`L1294-L1328`) — already checks `auth_enabled = bool(getattr(self, "auth_store", None))` and `google_auth_enabled = bool(auth_enabled and str(self._runtime_cfg.get("google_client_id") or "").strip())`!

### 2.2 Storage Perimeter Separation (Hard Security Boundary)

| Storage Surface | Contents | Visibility / Permissions | Rules |
|---|---|---|---|
| **Private SQLite WAL DB** (`~/.platodoom/social_auth.db` or `PLATODOOM_AUTH_DB_PATH` / `--auth-db`) | `schema_meta`, `users`, `auth_identities`, `sessions`, `pending_google_signups`, `rate_limits`, `user_jobs` | Local SSH Server Mac disk ONLY; parent dir `0700`; `.db`, `-wal`, `-shm` `0600` | Must refuse paths inside `web/` or public sync dirs. Zero auth/PII/IPs ever written to `gs://platodoom-films/`. |
| **Private Local Avatar Store** (`~/.platodoom/social_avatars/<avatar_id>.webp`) | Pillow-sanitized `<= 256x256` WebP/PNG avatars (EXIF/GPS stripped) | Local SSH Server Mac disk (`0700` dir, `0600` files); served read-only via `GET /api/web/avatars/<avatar_id>.webp` | Rejects SVG/HTML/non-raster (`400 INVALID_IMAGE`); strict `<avatar_id>` regex prevents path traversal. |
| **Private Local/GCS Backups** (`~/.platodoom/backups/social_auth_<ts>.db` + optional private GCS bucket) | Atomic SQLite online `.backup()` snapshots | Local `0600`; GCS backup bucket MUST have **ZERO** `allUsers` or `allAuthenticatedUsers` IAM bindings | Fail fast if target backup GCS bucket is public (`E14`). Never use raw file `cp` on active WAL DB. |
| **Public `{GCS Single Source of Truth}`** (`gs://platodoom-films/`) | `feeds/catalog.json`, `platodoomsocial/<YYYY-MM-DD>/<ep_id>/{metadata.json, episode.json|swap_job.json, video_meta.json, master_*.mp4, web_*.mp4, poster_*.jpg}`, `platodoomsocial/queue/<batch_job_id>.json`, `refs/` | Public `allUsers` `roles/storage.objectViewer` | Receives ONLY public verified attribution fields: `creator`, `creator_user_id` (UUID or `null`), `creator_handle` (canonical lowercase handle or `""`). NEVER receives emails, password hashes, Google `sub`, session tokens, or IPs. |

### 2.3 End-to-End Creator Attribution Dataflow (6 Hops + Critical Manifest Stripping Trap)

Tracing how `creator`, `creator_user_id`, and `creator_handle` move from `+ Create` submission to `feeds/catalog.json`:

```
[Hop 1] platodoom/web_api.py (POST /api/web/submit/scene | /api/submissions/scene | /api/web/submit/swap)
  ├── Validate payload + Gemini key gate BEFORE reserving quota (400/503 consumes 0 quota — E2)
  ├── Enforce FS-039 §6.1 Anti-Impersonation:
  │     • Authenticated session -> creator=user.username, creator_handle=user.username_lower, creator_user_id=user.user_id
  │     • Anonymous guest       -> creator="", creator_handle="", creator_user_id=None (ignore client payload["creator"]!)
  ├── BEGIN IMMEDIATE SQLite tx: check & reserve quota (anon 1/24h per ip_key OR user 10/24h + <=2 active jobs)
  ├── [Outside DB lock] Write platodoomsocial/<YYYY-MM-DD>/<ep_id>/metadata.json via write_social_metadata_json()
  ├── [Outside DB lock] Enqueue PENDING_COMPILE in platodoomsocial/queue/<batch_job_id>.json via enqueue_website_submission_job()
  │     └── If GCS staging/enqueue fails with 5xx BEFORE durable queue write -> atomic quota refund (-1) in SQLite!
  ├── Record owner row in SQLite `user_jobs` (batch_job_id, episode_id, user_id, creator_handle, ip_key, job_kind, channel_id, title, status, gcs_output_prefix)
  └── Inline Gemini compile + transition_compiled_job_to_queued() + update user_jobs status + _dispatch_ondemand_orchestrator()
        │
        ▼
[Hop 2] platodoom/gemini_compiler.py
  ├── compile_website_custom_scene_submission() [L593-L900] -> builds raw_manifest -> calls validate_episode_manifest() [L889]
  ├── compile_website_swap_submission()         [L903-L1087] -> builds raw_manifest -> calls validate_swap_job_manifest() [L1081]
  └── sweep_pending_compile_jobs()              [L1254-L1462] -> sweeps PENDING_COMPILE -> calls compile_website_* + transition_compiled_job_to_queued()
        │
        ▼
[Hop 3] platodoom/batch_queue.py
  ├── _normalize_and_sync_job_record()          [L307-L510] -> normalizes queue JSON record (currently drops top-level creator_user_id/creator_handle)
  ├── enqueue_website_submission_job()          [L1186-L1327] -> writes PENDING_COMPILE ticket (embeds submission_payload)
  └── transition_compiled_job_to_queued()       [L1333-L1463] -> calls store.publish_episode_manifest() / store.publish_swap_job_manifest()
        │
        ▼  ⚠️ CRITICAL ROOT-CAUSE TRAP DISCOVERED HERE (see Section 2.4!)
[Hop 4] Compiled Manifest on GCS (platodoomsocial/<YYYY-MM-DD>/<ep_id>/{episode.json | swap_job.json})
        │
        ▼
[Hop 5] Colab {FIFO Batch Notebook} Rendering & {Web Delivery Packaging}
  ├── notebooks/MiniMax_H3_Episode_Batch.ipynb:
  │     • Cell 5 [L1221-L1238] calls package_and_publish_web_delivery(...) passing creator=episode_doc.get("creator")
  │     • Cell 1 [L1399-L1738] package_and_publish_web_delivery():
  │         writes video_meta.json (CAS) -> updates metadata.json (CAS) -> projects feeds/catalog.json (CAS)
  └── notebooks/MiniMax_H3_Character_Swap_Batch.ipynb:
        • Cell 5 [L704-L720] calls package_and_publish_web_delivery(...) passing creator=swap_manifest.get("creator")
        • Cell 1 [L1399-L1738] package_and_publish_web_delivery():
            writes video_meta.json (CAS) -> updates metadata.json (CAS) -> projects feeds/catalog.json (CAS)
        │
        ▼
[Hop 6] Server-Side Packaging & Curation (platodoom/gcs_storage.py)
  ├── write_social_metadata_json()        [L2909-L2970] -> CAS-updates platodoomsocial/<date>/<ep>/metadata.json
  ├── package_rendered_video_for_web()    [L3169-L3405] -> CAS-updates video_meta.json, metadata.json, feeds/catalog.json
  ├── _build_catalog_entry_from_meta()    [L3030-L3071] -> builds feeds/catalog.json entry from video_meta.json
  └── curate_catalog_video(set_metadata)  [L3413-L3575] -> edits creator/title/description; MUST NOT strip creator_user_id / creator_handle!
```

### 2.4 Critical Root-Cause Trap Discovered: Manifest Validator & Publisher Key Stripping

Inspection of the exact call chain from `platodoom/gemini_compiler.py` → `platodoom/batch_queue.py` → `ChannelGCSStore` uncovered a silent data-loss hazard:

1. `validate_episode_manifest()` (`platodoom/channels.py:6995-7045`) and `validate_swap_job_manifest()` (`platodoom/character_swap.py:1885-1920`) construct brand-new fixed-key dicts (`out_ep` / `out_manifest`) that **omit `creator_user_id` and `creator_handle`** (just as they omit `source` and `gcs_output_prefix`).
2. `ChannelGCSStore.publish_episode_manifest()` (`platodoom/channels.py:10535-10590`) and `ChannelGCSStore.publish_swap_job_manifest()` (`platodoom/channels.py:10940-10995`) — both invoked by `transition_compiled_job_to_queued()` (`platodoom/batch_queue.py:1374, 1389`) — **re-invoke `validate_episode_manifest` / `validate_swap_job_manifest` internally** before calling `gcs.put_json(obj_path, normalized)`! They only manually copy `source` and `gcs_output_prefix` back onto `normalized`.
3. **Consequence:** If `gemini_compiler.py` alone re-attaches `creator_user_id` and `creator_handle` after `validate_*_manifest`, `publish_*_manifest` will **silently strip both fields** before writing `episode.json` / `swap_job.json` to GCS, causing the Colab batch notebooks to read `None` from the manifest!
4. **Zero-Scope-Violation Root-Cause Fix (Keeping `platodoom/channels.py` Untouched per Scope Override):**
   - In `platodoom/gemini_compiler.py`: re-attach normalized `creator_user_id` & `creator_handle` onto `validated_ep` (after `L889`) and `validated_swap` (after `L1081`).
   - In `platodoom/batch_queue.py`:
     - Preserve optional top-level `creator_user_id` & `creator_handle` in `_normalize_and_sync_job_record()` (`L307-L510`) and `enqueue_website_submission_job()` (`L1186-L1327`).
     - In `transition_compiled_job_to_queued()` (`L1374-L1405`), immediately after `pub = store.publish_episode_manifest(...)` / `store.publish_swap_job_manifest(...)`, resolve `(creator_user_id, creator_handle)` from `compiled_manifest` → `existing` → `existing["submission_payload"]`; if present and missing from `pub["episode"]` / `pub["job"]`, stamp both fields onto `norm_m` and re-persist `manifest_path` via `gcs.put_json(manifest_path, norm_m)`!
   - In BOTH batch notebooks (`Cell 5`), read `(creator_user_id, creator_handle)` with defensive fallback order: `manifest.get(...) or job_doc.get(...) or (job_doc.get("submission_payload") or {}).get(...)` and pass both into `package_and_publish_web_delivery(...)`.

---

## 3. Existing Modules & Functions to Reuse / Extend (Exact Signatures)

### 3.1 `platodoom/web_api.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Plan |
|---|---|---|
| `resolve_web_api_config(...)` (`L308-L415`) | `(env, host, port, bucket, allowed_origins) -> Dict[str, Any]` | Extend to resolve `auth_db_path` (`PLATODOOM_AUTH_DB_PATH` → `resolve_platodoom_home(env) / "social_auth.db"`), `avatars_dir`, `google_client_id` (`PLATODOOM_GOOGLE_CLIENT_ID`), `anon_render_limit` (default `1`), `anon_render_window_sec` (`PLATODOOM_ANON_RENDER_WINDOW_SEC`, default `86400`; `0` = lifetime), `anon_ortho_limit` (`5`), `native_register_limit` (`3`), `login_fail_limit` (`10`), `google_auth_limit` (`20`), `user_render_limit` (`10`), `user_max_active_jobs` (`2`), `profile_update_limit` (`10`). |
| `extract_client_ip`, `normalize_ip_key`, `resolve_client_ip_key` (`L255-L294`) | Loopback-gated `CF-Connecting-IP` + IPv6 `/64` key normalization | Reuse verbatim for every rate-limit / quota / session `ip_key` lookup. |
| `is_origin_allowed`, `_verify_cors_origin` (`L418-L446`, `L2688-L2703`) | Strict HTTPS origin validation; `403 ORIGIN_NOT_ALLOWED` | Reuse verbatim + compose into CSRF check (`403 CSRF_ORIGIN_REQUIRED` when cookie-authenticated mutation lacks `Origin`). |
| `stream_multipart_file_to_temp(...)` (`L617-L889`) | Streams multipart/raw upload to `0o600` temp file (`<= 16 MiB` RAM) | Reuse directly for `POST /api/web/profile/avatar` (`max_bytes=5 * 1024 * 1024`, `expected_file_fields=("avatar", "file", "image")`). |
| `WebApiService.__init__(...)` (`L1192-L1242`) | Accepts `gcs_store`, `channel_store`, `ortho_store`, `config`, `env`, `ortho_generator_fn`, `genai_client_fn`, `orchestrator_trigger_fn` | Add optional `auth_store: Optional[SocialAuthStore] = None` (auto-instantiated by default using `auth_db_path`, verifying RS256 deps fail-fast if `google_client_id` is configured) and optional `jwks_fetcher_fn` for deterministic testing. |
| `WebApiService.get_health()` (`L1294-L1328`) | Already emits `auth_enabled`, `google_auth_enabled` | Add `anon_render_limit: int` and `anon_render_window_sec: int` per FS-039 §7. |
| `WebApiService.create_ortho_preview(...)` (`L1562-L1578`) | `(*, temp_path, filename, pose="standing_neutral")` | Accept optional `user: Optional[Mapping[str, Any]] = None`, `ip_key: Optional[str] = None`; enforce anonymous `5 / 24h` quota (`429 RATE_LIMITED`) after basic image validation, refunding on pre-synthesis 5xx. |
| `WebApiService.submit_custom_scene(payload)` (`L2042-L2193`) | Validates payload, checks Gemini key, stages `metadata.json` + queue ticket, compiles inline, dispatches orchestrator | Accept optional `user: Optional[Mapping[str, Any]] = None`, `ip_key: Optional[str] = None`. Enforce §6.1 attribution override, §5.2/§5.3 atomic quota reservation & 5xx refund, `user_jobs` persistence, and return `creator_handle` & `quota_remaining` in response. |
| `WebApiService.submit_character_swap(payload)` (`L2302-L2460`) | Same topological flow for `queue_kind="swap"` | Same auth/quota/attribution/`user_jobs` integration as `submit_custom_scene`. |
| `WebApiService.get_job_status(batch_job_id, *, queue_kind=None)` (`L2507-L2625`) | Reads GCS queue + archive and returns clean status view | Reuse inside `GET /api/web/profile/jobs` to hydrate active jobs and sync terminal statuses (`COMPLETED`/`FAILED`/`CANCELLED`) back into SQLite `user_jobs`. |
| `WebApiHTTPHandler` (`L2660-L2965`) | `_send_json`, `_send_bytes`, `_read_json_body`, `do_OPTIONS`, `do_GET`, `do_POST` | Extend `_send_json` with optional `extra_headers` / `set_cookie`; add `_parse_session_cookie()`, `_is_https_request()`, `_build_session_cookie(...)`, `_enforce_csrf_mutation(...)`, `do_PATCH()`, and all FS-039 §7 routes. |
| `build_web_api_arg_parser()` & `run_web_api_cli()` (`L2993-L3099`) | CLI for `platodoom web-api` / `scripts/web_api_server.py` / `server/app.py` | Add `--auth-db`, `--google-client-id`, `--reset-password <username>`, `--backup-auth-db`, `--backup-gcs-bucket`. |

### 3.2 `platodoom/gcs_storage.py`
| Symbol & Location | Current Signature / Behavior | Reuse / Extension Plan |
|---|---|---|
| `normalize_video_metadata(...)` (`L2742-L2781`) | Returns exact 3-key dict `{"creator", "title", "description"}` | **KEEP 3-KEY RETURN UNCHANGED** (locked by `tests/test_fs033_wipe_and_metadata.py:322`). Add sibling helpers `normalize_creator_user_id(raw)` (`str | None`) and `normalize_creator_handle(raw)` (`str`, canonical lowercase or `""`). |
| `build_social_metadata_doc(...)` (`L2856-L2906`) & `write_social_metadata_json(...)` (`L2909-L2970`) | Builds / CAS-updates `platodoomsocial/<YYYY-MM-DD>/<ep_id>/metadata.json` | Preserve & normalize `creator_user_id` (`str | None`) and `creator_handle` (`""`) on create and across CAS updates (never wipe existing values when omitted from subsequent status updates). |
| `_build_catalog_entry_from_meta(meta, *, meta_path)` (`L3030-L3071`) | Projects `video_meta.json` into `feeds/catalog.json` entry dict | Add `"creator_user_id"` (`str | None`) and `"creator_handle"` (`""` or lowercase handle) to projected catalog entries. |
| `package_rendered_video_for_web(...)` (`L3169-L3405`) | Packages `web_*.mp4`, `poster_*.jpg`, CAS `video_meta.json`, CAS `metadata.json`, CAS `feeds/catalog.json` | Add optional keyword args `creator_user_id: Optional[str] = None`, `creator_handle: Optional[str] = None`; preserve prior values on re-package when omitted; propagate into `video_meta.json`, `social_updates`, and `_project_meta_into_catalog`. |
| `curate_catalog_video(...)` (`L3413-L3675`) | `set_visibility`, `set_tags`, `set_metadata`, `delete` | In `set_metadata`, explicitly preserve existing `creator_user_id` and `creator_handle` across `video_meta.json`, `feeds/catalog.json`, `episode.json`/`swap_job.json`, and `metadata.json` unless an explicit operator clear flag/value is supplied (FS-039 §6.2 #3). |
| `FilmsGCSStore.ensure_public_read_iam()` (`L1199-L1294`) | Reads `GET {api_base}/b/{bucket}/iam?optionsRequestedPolicyVersion=3` | Reuse exact `_gcs_request("GET", f"{b_url}/iam?optionsRequestedPolicyVersion=3")` pattern in a new `FilmsGCSStore.verify_bucket_is_private()` (or helper) rejecting any bucket containing `allUsers` or `allAuthenticatedUsers` in IAM bindings before uploading SQLite backups (`E14`). |

### 3.3 `platodoom/gemini_compiler.py` & `platodoom/batch_queue.py`
| Symbol & Location | Current Behavior | Required Extension |
|---|---|---|
| `compile_website_custom_scene_submission(...)` (`platodoom/gemini_compiler.py:593-900`) | Builds `raw_manifest` with `creator` (`L846`), calls `validate_episode_manifest()` (`L889`), re-attaches `source` & `gcs_output_prefix` (`L890-L892`). | Extract & normalize `creator_user_id` / `creator_handle` from `submission`, add to `raw_manifest`, and re-attach onto `validated_ep` after `L889`. |
| `compile_website_swap_submission(...)` (`platodoom/gemini_compiler.py:903-1087`) | Builds `raw_manifest` with `creator` (`L1057`), calls `validate_swap_job_manifest()` (`L1081`), re-attaches `source`, `compiler_backend`, `gcs_output_prefix` (`L1082-L1085`). | Extract & normalize `creator_user_id` / `creator_handle` from `submission`, add to `raw_manifest`, and re-attach onto `validated_swap` after `L1081`. |
| `sweep_pending_compile_jobs(...)` (`platodoom/gemini_compiler.py:1254-1462`) | Sweeps `PENDING_COMPILE` jobs and calls `compile_website_*` + `transition_compiled_job_to_queued` + `_sync_social_meta_status`. | Verify `_sync_social_meta_status` preserves `creator_user_id`/`creator_handle` (handled by `write_social_metadata_json` CAS preservation) and compiled manifests carry attribution through `transition_compiled_job_to_queued`. |
| `_normalize_and_sync_job_record(...)` (`platodoom/batch_queue.py:307-510`) | Normalizes queue job JSON record; keeps `submission_payload` intact but omits top-level `creator_user_id` / `creator_handle`. | Preserve optional top-level `creator_user_id` & `creator_handle` (hydrating from `doc` or `submission_payload`). |
| `enqueue_website_submission_job(...)` (`platodoom/batch_queue.py:1186-1327`) | Creates `PENDING_COMPILE` queue ticket from `submission_payload`. | Include `creator_user_id` & `creator_handle` at top level of `record` (and inside `submission_payload`). |
| `transition_compiled_job_to_queued(...)` (`platodoom/batch_queue.py:1333-1463`) | Calls `store.publish_episode_manifest` (`L1374`) or `store.publish_swap_job_manifest` (`L1389`), then CAS-transitions queue record to `QUEUED`. | **Mitigate Trap (§2.4):** After `publish_*_manifest`, if `creator_user_id`/`creator_handle` were present on `compiled_manifest` or `existing`/`submission_payload` and stripped from `norm_m`, re-attach and persist them onto `manifest_path` via `gcs.put_json(...)`. |

### 3.4 `{FIFO Batch Notebook}` Metadata/Catalog Projection Functions
| Notebook | Exact Cell & Line Range | Required Targeted Edit (Zero Video/FFmpeg Changes) |
|---|---|---|
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | Cell 1 `L1399-L1738` (`package_and_publish_web_delivery`) & Cell 5 `L1221-L1238` (call site) | Add `creator_user_id: str | None = None`, `creator_handle: str | None = None` params; persist in `video_meta.json` (`_mutate_meta`, `L1585-L1612`), `metadata.json` (`_mutate_social_meta`, `L1622-L1650`), and `feeds/catalog.json` (`cat_entry`, `L1653-L1678`). In Cell 5, resolve from `episode_doc` → `job_doc` → `job_doc.get("submission_payload")`. |
| `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | Cell 1 `L1399-L1738` (`package_and_publish_web_delivery`) & Cell 5 `L704-L720` (call site) | Identical projection update in `package_and_publish_web_delivery`. In Cell 5, resolve from `swap_manifest` → `job_doc` → `job_doc.get("submission_payload")`. |

---

## 4. Required New Components, Edits & Existing-Test Compatibility Matrix

### 4.1 New Backend Module to Create: `platodoom/social_auth.py`
Must implement all FS-039 §3, §4, §5, §7, §9, §10 (`E1..E12`, `E14`) backend primitives cleanly decoupled from HTTP transport:
1. **SQLite WAL Store (`SocialAuthStore`):**
   - Path resolution (`PLATODOOM_AUTH_DB_PATH` → `resolve_platodoom_home(env) / "social_auth.db"`), perimeter validation (reject paths inside `web/` or public directories), `0o700` parent dir, `0o600` DB + `-wal`/`-shm` files.
   - Every connection enables `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`, `PRAGMA busy_timeout = 5000`, `PRAGMA foreign_keys = ON`, `PRAGMA temp_store = MEMORY`. Per-operation/thread-local connections (never share one SQLite connection unsafely across `ThreadingHTTPServer` threads).
   - Schema-versioned DDL (`schema_meta` + 6 tables from FS-039 §3.2: `users`, `auth_identities`, `sessions`, `pending_google_signups`, `rate_limits`, `user_jobs`) and all mandatory unique/secondary indexes.
   - `BEGIN IMMEDIATE` transactions (`<= 10 ms` hold time) for registration, login failure throttling, quota reservation/refund, and Google onboarding completion — with **zero** `scrypt`, JWKS network fetches, Gemini calls, or GCS I/O held inside any SQLite lock.
2. **Username & Password Security (`§4.1`, `E6`, `E7`):**
   - Regex `^[A-Za-z0-9_]{3,24}$` with `>= 1` alphanumeric char; case-insensitive `username_lower`; full 30-entry reserved blocklist (`400 RESERVED_USERNAME`); immutable `@username` in v1.
   - Password length `8..128` (`400 WEAK_PASSWORD`); stdlib `hashlib.scrypt` (`n=2**14` or `2**15`, `r=8`, `p=1`, `dklen=32`, `maxmem >= 64 MiB`, 16-byte CSPRNG salt, encoded `scrypt$n$r$p$<b64salt>$<b64hash>`); constant-time `hmac.compare_digest`; dummy `scrypt` execution on missing username returning uniform `401 INVALID_CREDENTIALS`.
   - Operator password reset helper for `platodoom web-api --reset-password <username>` (revokes active sessions + updates/creates `'password'` identity).
3. **Google Identity Services RS256 / JWKS Verifier (`§4.2`, `E8`, `E9`):**
   - Local RS256 verification against `https://www.googleapis.com/oauth2/v3/certs` using `PyJWT` + `cryptography`.
   - In-memory JWKS cache honoring `Cache-Control: max-age` clamped to `[300 s, 21600 s]`, plus single rate-limited forced refresh on unknown `kid`.
   - Validates `aud == google_client_id`, `iss in {"accounts.google.com", "https://accounts.google.com"}`, `exp > now - 60`, `iat <= now + 60`, non-empty `sub`.
   - Returning `sub` → instant session; first-time `sub` → `pending_google_signups` (SHA-256 hashed 256-bit token, 10-min TTL, collision-free `suggested_username`) → `POST /api/web/auth/google/complete`.
   - Account linking: `link_google` (`409 IDENTITY_ALREADY_LINKED`) and `link_password` (`409 PASSWORD_ALREADY_SET`).
4. **Opaque Sessions & Cookie / CSRF Helpers (`§4.3`, `E10`, `E11`):**
   - 256-bit CSPRNG base64url token; only `SHA-256` hex stored in `sessions.token_hash`; 30-day TTL (`2,592,000 s`); throttled `last_seen_at` write (`> 3600 s` stale only, keeping `GET /api/web/auth/me` read-only on hot path); `logout` and `logout_all`; periodic expired-row pruning.
   - Host-only cookie `pd_session=<tok>; HttpOnly; SameSite=Lax; Path=/api/web/; Max-Age=2592000` (+ `; Secure` under HTTPS / `X-Forwarded-Proto: https`; NEVER emit `Domain=`).
5. **Atomic Quotas, Rate Limits & `user_jobs` (`§5.2`, `§5.3`, `E1..E4`):**
   - Buckets: `anon_render:<ip_key>` (`1 / 86400s`, configurable to `0` = lifetime), `anon_ortho:<ip_key>` (`5 / 86400s`), `native_register:<ip_key>` (`3 / 86400s`), `login_fail_ip:<ip_key>` & `login_fail_user:<username_lower>` (`10 / 900s`), `google_auth:<ip_key>` (`20 / 900s`), `user_render:<user_id>` (`10 / 86400s`), `profile_update:<user_id>` (`10 / 900s`), plus `user_jobs` live active check (`<= 2` active in `PENDING_COMPILE` / `QUEUED` / `CLAIMED` / `RENDERING` / `POST_PROCESSING`).
   - Atomic `reserve_render_quota(...)` + `refund_render_quota(...)` on pre-enqueue `5xx`.
6. **Avatar Sanitizer (`§7`, `E12`):**
   - Pillow decode & raster verification (`JPEG`/`PNG`/`WebP` only; reject SVG/HTML/corrupt `400 INVALID_IMAGE`; `<= 5 MiB` `413 PAYLOAD_TOO_LARGE`); center-square crop + resize `<= 256x256`; re-encode fresh RGB/RGBA pixels to WebP (stripping all EXIF/GPS metadata); write `0o600` file under `~/.platodoom/social_avatars/<avatar_id>.webp`; return `/api/web/avatars/<avatar_id>.webp`.
7. **Online SQLite Backup Utility (`§3.1`, `E14`):**
   - Uses `sqlite3.Connection.backup()` to `~/.platodoom/backups/social_auth_<YYYYMMDDTHHMMSSZ>.db` (`0o600`, rotated).
   - Optional upload to a separate private GCS bucket ONLY after verifying bucket IAM contains ZERO `allUsers` / `allAuthenticatedUsers` bindings (fail fast otherwise).

### 4.2 Existing-Test Compatibility & Spec Reconciliation Matrix (CRITICAL)

Inspecting the existing verification suites mandated by FS-039 §11.2 #6 uncovered **6 concrete collision points** that downstream planners and implementers MUST account for cleanly (without weakening production FS-039 invariants):

| # | Existing File & Exact Lines | Current Behavior / Assertion | Conflict with FS-039 Part 2 | Recommended Root-Cause Resolution |
|---|---|---|---|---|
| **1** | `tests/test_fs039_part1_domain_cors_and_tunnel.py:181` | `self.assertIs(health["auth_enabled"], False)` | Part 2 enables `SocialAuthStore` by default in `WebApiService`, so `health["auth_enabled"]` MUST be `True` (FS-039 §7 & §11.1 #1). | Update `test_fs039_part1_domain_cors_and_tunnel.py:181` to assert `health["auth_enabled"] is True` (and verify `anon_render_limit` / `anon_render_window_sec` keys; `google_auth_enabled` remains `False` when `PLATODOOM_GOOGLE_CLIENT_ID` is unset). |
| **2** | `tests/test_fs035_social_full_parity.py:501-555` | Submits `/api/web/submit/scene` with `"creator": "PS2Creator"` anonymously, asserts `meta_doc["creator"] == "PS2Creator"` (`L535`), then immediately submits `/api/web/submit/swap` anonymously from the same `127.0.0.1` IP (`L544`). | Violates FS-039 §6.1 (anonymous submissions MUST force `creator = ""`) AND §5.2 (`1` anon render / IP / 24h). | Update this test in `test_fs035_social_full_parity.py` to register/authenticate `@PS2Creator` via `/api/web/auth/register` and send the `pd_session` cookie (with `Origin` header) on both submissions — verifying verified attribution AND staying within the authenticated 10/24h quota! |
| **3** | `tests/test_web_api.py:788, 896, 911` | `test_06` and `test_07` share `cls.service` (`setUpClass`) and submit 3 anonymous jobs (`1` scene + `2` swaps) from `127.0.0.1`. | 2nd and 3rd anonymous submissions from `127.0.0.1` will hit `429 ANONYMOUS_QUOTA_EXCEEDED`. | Send distinct `CF-Connecting-IP` headers (e.g. `198.51.100.11`, `.12`, `.13`) or authenticate a test user in `test_06`/`test_07` of `test_web_api.py` (never weaken the default `1`-render guest cap!). |
| **4** | `tests/test_fs036_long_clips_keyframes_chaining.py:862-903` | Loops `for route in ("/api/web/submit/scene", "/api/submissions/scene"):` submitting 2 anonymous scenes from `127.0.0.1`. | 2nd loop iteration hits `429 ANONYMOUS_QUOTA_EXCEEDED`. | Send distinct `CF-Connecting-IP` per route iteration (e.g. `203.0.113.1` and `203.0.113.2`) in `test_fs036_long_clips_keyframes_chaining.py`. |
| **5** | `tests/test_fs033_wipe_and_metadata.py:322` | `self.assertEqual(normalize_video_metadata(...), {"creator": "", "title": "", "description": ""})` | Adding `creator_user_id`/`creator_handle` to `normalize_video_metadata()`'s return dict breaks this exact equality check. | Keep `normalize_video_metadata()` strictly 3-key; implement separate `normalize_creator_user_id()` & `normalize_creator_handle()` helpers in `platodoom/gcs_storage.py`. |
| **6** | `platodoom/web_api.py:2102, 2358` vs FS-039 §7 & §11.2 #3 | Existing `submit_custom_scene` / `submit_character_swap` return `HTTP 200` on inline Gemini compile (`QUEUED`) and `HTTP 202` on deferred compile (`PENDING_COMPILE`); `test_web_api.py:795`, `test_fs035_social_full_parity.py:516`, `test_fs036_long_clips_keyframes_chaining.py:898` assert `200` on inline `QUEUED` and `test_web_api.py:920` asserts `202` on deferred compile. | FS-039 §7 & §11.2 #3 informally describe accepted submit responses as `202`. | Preserve `200` (inline `QUEUED`) / `202` (deferred `PENDING_COMPILE`) in `web_api.py` so zero existing tests regress, and note `200`/`202` accepted semantics in FS-039 Part 2 concurrency tests (or verify both inline `200` and deferred `202` paths). |

---

## 5. Exact File Edit & Addition Summary for Downstream Planning

1. **Create:** `platodoom/social_auth.py` — Private SQLite WAL store, `scrypt` hashing, Google RS256/JWKS verifier, opaque sessions, atomic `BEGIN IMMEDIATE` quota/rate-limit engine, `user_jobs`, Pillow avatar sanitizer/store, online SQLite `.backup()` + private GCS IAM guard.
2. **Edit:** `requirements.txt` — Add `PyJWT>=2.8.0` and `cryptography>=42.0.0`.
3. **Edit:** `platodoom/web_api.py` — Integrate `SocialAuthStore` into `WebApiService`, `WebApiHTTPHandler` (`do_GET`, `do_POST`, new `do_PATCH`, cookie/CSRF helpers, all §7 auth/profile/users/avatars endpoints, quota/attribution hooks on ortho preview & scene/swap submits, extended `get_health`), `resolve_web_api_config`, and `build_web_api_arg_parser` / `run_web_api_cli` (`--auth-db`, `--google-client-id`, `--reset-password`, `--backup-auth-db`, `--backup-gcs-bucket`).
4. **Edit:** `server/__init__.py` & `server/app.py` — Re-export any new public auth/config symbols cleanly alongside existing Part 1 exports.
5. **Edit:** `platodoom/gcs_storage.py` — Add `normalize_creator_user_id` / `normalize_creator_handle`, propagate both losslessly in `build_social_metadata_doc`, `write_social_metadata_json`, `package_rendered_video_for_web`, `_build_catalog_entry_from_meta`, preserve on `curate_catalog_video(action="set_metadata")`, and add `FilmsGCSStore.verify_bucket_is_private()`.
6. **Edit:** `platodoom/gemini_compiler.py` — Propagate `creator_user_id` & `creator_handle` in `compile_website_custom_scene_submission` and `compile_website_swap_submission` (re-attached after `validate_*_manifest`).
7. **Edit:** `platodoom/batch_queue.py` — Preserve top-level `creator_user_id` & `creator_handle` in `_normalize_and_sync_job_record` and `enqueue_website_submission_job`; re-persist them onto published `episode.json` / `swap_job.json` inside `transition_compiled_job_to_queued` if stripped by `publish_*_manifest`.
8. **Edit (Targeted Metadata/Catalog Projection Only):** `notebooks/MiniMax_H3_Episode_Batch.ipynb` & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` — Propagate `creator_user_id` & `creator_handle` through `package_and_publish_web_delivery` (Cell 1) and its Cell 5 caller into `video_meta.json`, `metadata.json`, and `feeds/catalog.json`.
9. **Create / Update Tests:** Add comprehensive `tests/test_fs039_part2_auth_quotas_and_attribution.py` covering §11.2 #3-#5 (SQLite WAL `0600` perimeter, 20-thread concurrency cap, `400`/pre-enqueue `503` quota refund, IPv6 `/64`, native & RS256 Google JWKS auth, timing/enumeration parity, host-only cookies, CSRF `403`, Pillow avatar sanitization + SVG rejection, online backup + public bucket rejection, end-to-end verified attribution across GCS + notebook `package_and_publish_web_delivery`), and align the 4 legacy test assertions documented in §4.2.

