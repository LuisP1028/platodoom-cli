# Refined Specification (Auto-Bridged Stage 1 for FS-039 Part 1 Run `20261226T205821-257-sy9u`)

## Active FS-039 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261226T205821-257-sy9u/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261226T205821-257-sy9u/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all Part 1 edits across `web/index.html`, `web/config.js`, `web/js/api-client.js`, `.github/workflows/deploy-web.yml`, `platodoom/web_api.py`, `server/cloudflare_tunnel.py`, `server/README.md`, and Part 1 tests).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261226T205821-257-sy9u` for human review & live Phase 1 domain cutover before running `scan-plan-implement-fs039-part2.mts`.

## FS-039 PART 1 OF 3 Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Public TikTok-Style Website}`). Apply first-principles modeling, root-cause architectural ownership, fail-fast execution (zero silent fallbacks), and runtime-reality verification.
- **STRICT PART 1 SCOPE ONLY (Part 2 SQLite Auth/Quotas/Attribution & Part 3 4-Tab Profile UI Deferred):**
  - **IN SCOPE:**
    1. **`PLATODOOM WORLD` Branding & Public Runtime Config (`web/index.html`, `web/config.js`, `.github/workflows/deploy-web.yml` — §2.2):**
       - Update `<title>` in `web/index.html` to exact `PLATODOOM WORLD` and align `<meta name="description">` and shell `aria-label` text cleanly to `PLATODOOM WORLD` while preserving `<meta name="platodoom-gcs-bucket" content="platodoom-films" />` and all existing DOM IDs/assets.
       - Add non-secret `<meta name="platodoom-google-client-id" content="" />` in `web/index.html` and resolve `googleClientId` in `web/config.js` (precedence: query param `googleClientId` -> `window.__PLATODOOM_PUBLIC_CONFIG__.googleClientId` -> meta tag -> `''`).
       - Update `.github/workflows/deploy-web.yml` to support optional `google_client_id` dispatch input / `vars.PLATODOOM_GOOGLE_CLIENT_ID` injection into `web/index.html`, and extend the zero-secret audit script to also reject Google OAuth client secrets (`GOCSPX-[0-9A-Za-z\-_]{16,}`).
    2. **Same-Site Credentialed Fetch Defaults (`web/js/api-client.js` — §2.2, §4.3):**
       - Include `credentials: 'include'` and header `'X-Platodoom-Request': '1'` on API fetch calls in `web/js/api-client.js` so Part 2's host-only `pd_session` cookie and CSRF defense work cleanly over `world.platodoom.com` -> `api.platodoom.com` (and localhost dev).
    3. **Credentialed Strict HTTPS CORS & Authoritative Client IP Extraction (`platodoom/web_api.py` — §2.2, §5.1):**
       - Define clean configurable production frontend origin default (`https://world.platodoom.com`) alongside `https://*.github.io` in `resolve_web_api_config` and `WebApiHTTPServer` defaults (preserving explicit `PLATODOOM_WEB_API_CORS_ORIGINS` / `--cors-origin` override semantics and keeping existing `is_origin_allowed(..., ['https://*.github.io'])` unit tests 100% green).
       - Update `_write_cors_and_security_headers`: when `validated_origin` is present, emit exact non-wildcard `Access-Control-Allow-Origin: <validated_origin>`, `Access-Control-Allow-Credentials: true`, `Vary: Origin`, `Access-Control-Allow-Methods: GET, POST, PATCH, DELETE, OPTIONS`, `Access-Control-Allow-Headers: Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request`. Never emit wildcard `*` with `Access-Control-Allow-Credentials: true`.
       - Reject non-localhost HTTP origins (e.g., `http://world.platodoom.com`) and unlisted origins with `HTTP 403 ORIGIN_NOT_ALLOWED` and zero `Access-Control-Allow-Origin` header.
       - Add clean, reusable authoritative client IP resolution & IPv6 `/64` normalization helper in `platodoom/web_api.py` (trusting valid `CF-Connecting-IP` ONLY when peer socket is loopback `127.0.0.1`/`::1`, never trusting spoofable `X-Forwarded-For`, normalizing IPv6 to `/64` prefix and IPv4 to canonical dotted-quad) ready for Part 2 rate limiting.
    4. **Named Persistent Cloudflare Tunnel & Runbook (`server/cloudflare_tunnel.py`, `server/README.md` — §2.1, §2.2):**
       - Support clean named-tunnel + custom-hostname runbook & `launchd` generation targeting `api.platodoom.com` (tunnel route) and `https://world.platodoom.com` (`--cors-origin`), explicitly documenting DNS-only (grey cloud) Cloudflare `CNAME` `world -> luisp1028.github.io` for GitHub Pages TLS provisioning and strict `127.0.0.1:8787` loopback binding.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT create `platodoom/social_auth.py` or SQLite DBs; do NOT add `/api/web/auth/*`, `/api/web/profile*`, `/api/web/users/*`, or rate-limit enforcement yet (deferred to Part 2); do NOT touch `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/*.ipynb`, `web/css/*`, `web/js/app.js`, `web/js/player.js`, `web/js/create-deck.js`, `web/js/gcs-feed.js`, `requirements.txt`, `platodoom/films.py`, `platodoom/afk/`, `platodoom/rsi/`, GCS bucket names / `platodoomsocial/` prefixes, existing `.sandcastle/scan-plan-implement-fs003..038*.mts`, `.sandcastle/scan-plan-implement-fs039-part2.mts`, `.sandcastle/scan-plan-implement-fs039-part3.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and verification suites.
- **Runtime Verification Hygiene:** Run `node --check` on `web/config.js` and `web/js/api-client.js`, execute the workflow zero-secret audit logic on `web/` (including negative test proving `GOCSPX-...` fails), write and run comprehensive `tests/test_fs039_part1_domain_cors_and_tunnel.py` testing real loopback `WebApiHTTPServer` credentialed CORS (`https://world.platodoom.com` `204`/`200` + `Access-Control-Allow-Credentials: true`, `http://world.platodoom.com` & `https://evil.example.com` `403` with zero ACAO header), `CF-Connecting-IP` loopback trust + non-loopback anti-spoof + IPv6 `/64` normalization, `web/index.html` `PLATODOOM WORLD` title & `platodoom-google-client-id` meta tag, `web/config.js` ESM resolution via Node, and `server/cloudflare_tunnel.py` `launchd` plist generation with `https://world.platodoom.com`; also re-run `tests/test_web_api.py` and `tests/test_fs033_wipe_and_metadata.py` to prove 0 regressions.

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
# Codebase & Runtime Dataflow Map — FS-039 Part 1 of 3 (`PLATODOOM WORLD` Subdomain, Branding, Named Cloudflare Tunnel, Credentialed Strict HTTPS CORS & `CF-Connecting-IP` Foundation)

**Run ID:** `20261226T205821-257-sy9u`  
**Branch:** `agent/codebase-mapper-20261226T205821-257-sy9u`  
**Specification:** `functional_specification_039.md` (§2, §5.1 [IP extraction & normalization], §11.1 ONLY — per Blackboard `[seq=#1]` Scope Override)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{Public TikTok-Style Website}`, `{GCS Single Source of Truth}`, `{Web Delivery Packaging}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

> **Scope Boundary (Locked by Blackboard `seq=#1`):**
> - **IN SCOPE (Part 1 of 3):** `web/index.html`, `web/config.js`, `web/js/api-client.js`, `.github/workflows/deploy-web.yml`, `platodoom/web_api.py`, `server/cloudflare_tunnel.py`, `server/README.md`, `server/__init__.py`, `server/app.py`, `tests/test_web_api.py` (plus new FS-039 Part 1 tests if desired).
> - **STRICTLY DEFERRED (Part 2 & Part 3):** Do NOT create `platodoom/social_auth.py`; do NOT add `/api/web/auth/*`, `/api/web/profile*`, `/api/web/users/*`, or `/api/web/avatars/*` routes; do NOT edit `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/*.ipynb`, `web/css/*`, `web/js/app.js`, `web/js/player.js`, `web/js/create-deck.js`, or `web/js/gcs-feed.js`.
> - **OUT OF SCOPE:** `platodoom/afk/`, `platodoom/rsi/`, `platodoom/films.py`, `platodoom/episode_compiler.py`, `platodoom/channels.py`, `platodoom/cli.py`, `platodoom/session.py`, `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape, Entry Points & Verified Local Toolchain

### 1.1 Relevant Directory Structure
```text
.
├── .github/
│   └── workflows/
│       └── deploy-web.yml           # GitHub Actions Pages deploy (`actions/deploy-pages@v4`, <meta> injection + zero-secret audit)
├── LANGUAGE.md                      # Authoritative domain & evaluation glossary
├── functional_specification_039.md  # Target specification (394 lines)
├── package.json                     # npm CLI package (`web/` intentionally omitted from `"files"`)
├── platodoom/
│   └── web_api.py                   # Standalone SSH Server Mac HTTP backend (2,908 lines; zero coupling to films.py)
├── scripts/
│   └── web_api_server.py            # Executable wrapper -> platodoom.web_api.run_web_api_cli() (used by launchd)
├── server/
│   ├── __init__.py                  # Re-exports public symbols from platodoom.web_api
│   ├── app.py                       # Direct runnable wrapper (`python3 server/app.py` -> run_web_api_cli())
│   ├── cloudflare_tunnel.py         # `cloudflared` runner + macOS launchd plist generator (351 lines)
│   ├── README.md                    # SSH Server Mac backend & Cloudflare Tunnel operator runbook (77 lines)
│   └── seed_starter_assets.py       # GCS starter people/videos seeder (imports build_public_gcs_url)
├── tests/
│   ├── test_web_api.py              # Primary HTTP/CORS/tunnel/CLI test suite (967 lines, 8 tests)
│   ├── test_fs033_wipe_and_metadata.py  # Contains static checks on web/index.html & `node --check web/js/api-client.js`
│   ├── test_fs035_social_full_parity.py # Imports WebApiHTTPServer, WebApiService, build_launchd_plists
│   └── test_fs036_long_clips_keyframes_chaining.py # Imports WebApiHTTPServer, WebApiService
└── web/
    ├── index.html                   # Static SPA shell, <meta> endpoints, 3-tab dock (151 lines; NO web/CNAME file)
    ├── config.js                    # Zero-secret public runtime config resolver (72 lines)
    ├── assets/                      # Static SVG/WebP/PNG assets (all referenced via relative `./assets/...`)
    ├── css/                         # Deferred (Part 3)
    └── js/
        ├── api-client.js            # Fetch wrapper for /api/web/* (321 lines)
        └── app.js                   # Read-only caller of resolvePublicConfig() & createApiClient(config) (Deferred)
```

### 1.2 Active Entry Points & Runtime Configuration
| Surface | Entry Point | Runtime Configuration Mechanism |
|---|---|---|
| **Static Frontend Deploy** | `.github/workflows/deploy-web.yml` (`push` to `main` on `web/**` / workflow file, or `workflow_dispatch`) | GitHub repo variables `vars.PLATODOOM_GCS_BUCKET`, `vars.PLATODOOM_WEB_API_URL` (missing `vars.PLATODOOM_GOOGLE_CLIENT_ID`); workflow injects `<meta>` tags into `web/index.html` and deploys `web/` via `actions/configure-pages@v5` + `actions/upload-pages-artifact@v3` + `actions/deploy-pages@v4`. Note: repo uses `build_type: workflow`, so no `web/CNAME` file exists in `web/` (custom domain is set in GitHub Pages settings after DNS verification). |
| **Browser Runtime Bootstrap** | `web/index.html` → `web/js/app.js` → `web/config.js` + `web/js/api-client.js` | Precedence in `resolvePublicConfig()`: URL query params (`?bucket`, `?gcsHost`, `?api`, `?catalogUrl`) > `window.__PLATODOOM_PUBLIC_CONFIG__` > `<meta name="platodoom-*">` > built-in defaults (`platodoom-films`, `https://storage.googleapis.com`, and `http://127.0.0.1:8787` on loopback). |
| **SSH Server Mac Web API** | `scripts/web_api_server.py`, `server/app.py`, or `platodoom web-api` (`platodoom/cli.py:771,875`) → `platodoom.web_api.run_web_api_cli()` | CLI flags (`--host`, `--port`, `--bucket`, `--cors-origin`) > env vars (`PLATODOOM_WEB_API_HOST`, `PLATODOOM_WEB_API_PORT`, `PLATODOOM_GCS_BUCKET`, `PLATODOOM_WEB_API_CORS_ORIGINS`, `PLATODOOM_GCS_PUBLIC_HOST`) > `~/.platodoom/config.json` (via `resolve_gcs_runtime_config`). Defaults: `127.0.0.1:8787`, `allowed_origins=["https://*.github.io"]` (missing `https://world.platodoom.com`). |
| **Cloudflare Tunnel & `launchd`** | `server/cloudflare_tunnel.py` (`main()`) | CLI flags (`--host`, `--port`, `--bucket`, `--cors-origin`, `--tunnel-name`, `--url-file`, `--print-launchd`, `--install-launchd`, `--check`) + env `PLATODOOM_CLOUDFLARE_TUNNEL_TOKEN`. Installs 3 LaunchAgents into `~/Library/LaunchAgents/`: `com.platodoom.web-api.plist`, `com.platodoom.cloudflared.plist`, `com.platodoom.social-safety-check.plist` (logs in `~/.platodoom/logs/`). |

### 1.3 Empirically Verified Local Test & Toolchain Baseline
- **Python Runtimes (CRITICAL for downstream implementers/verifiers):**
  - Default `python3` on PATH is `/opt/homebrew/bin/python3` (Python 3.14), which lacks `PIL`, `numpy`, `scipy` (causing `test_04_selfie_ortho_preview_cancel_approve_and_ttl_eviction` in `tests/test_web_api.py` to fail with HTTP 500).
  - `/Users/diesel/.platodoom/venv/bin/python3` also currently lacks `PIL`.
  - `/opt/anaconda3/bin/python` (Python 3.12) has `PIL`, `numpy`, and `scipy` installed and is auto-selected by `server/cloudflare_tunnel.py:_resolve_preferred_python_bin()`.
  - Verified baseline command: `PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_web_api.py -v` → **8/8 tests PASS** in 7.56s.
- **Node.js & `cloudflared`:**
  - `/opt/homebrew/bin/node` `v24.9.0` (`node --check web/config.js web/js/api-client.js` → PASS).
  - `/opt/homebrew/bin/cloudflared` `version 2026.10.5` installed on host.

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Deployment & Frontend-to-API Dataflow (Current vs Target Part 1)
```text
1. Static Deployment (GitHub Actions -> GitHub Pages):
   .github/workflows/deploy-web.yml
     -> reads vars.PLATODOOM_GCS_BUCKET, vars.PLATODOOM_WEB_API_URL [, MISSING: vars.PLATODOOM_GOOGLE_CLIENT_ID]
     -> re.sub() injects <meta name="platodoom-*"> in web/index.html
     -> runs zero-secret regex audit on web/ [MISSING: GOCSPX-* OAuth client secret check]
     -> actions/upload-pages-artifact@v3 (path: web) -> actions/deploy-pages@v4
     -> served at https://world.platodoom.com (DNS CNAME world -> luisp1028.github.io, DNS-only grey cloud)
        with GitHub Pages 301 redirect from https://luisp1028.github.io/platodoom-cli/

2. Browser Runtime:
   web/index.html (<title>, <meta> endpoints)
     -> web/js/app.js calls resolvePublicConfig() [web/config.js]
        - Direct GCS feed reads: https://storage.googleapis.com/platodoom-films/feeds/catalog.json (0 API roundtrips)
        - Backend API calls: createApiClient(config) [web/js/api-client.js]
          -> fetch(url, { method, mode: 'cors', cache: 'no-store', headers, signal })
             [MISSING: credentials: 'include' AND X-Platodoom-Request: '1' on mutating calls]

3. Cloudflare Edge -> Named Tunnel -> SSH Server Mac Web API:
   Browser (Origin: https://world.platodoom.com)
     -> Cloudflare Edge (api.platodoom.com CNAME -> <tunnel-uuid>.cfargotunnel.com)
        injects authoritative CF-Connecting-IP header
     -> cloudflared daemon (com.platodoom.cloudflared.plist -> `cloudflared tunnel --no-autoupdate run <name>`)
     -> http://127.0.0.1:8787 (com.platodoom.web-api.plist -> scripts/web_api_server.py)
     -> WebApiHTTPServer (ThreadingHTTPServer) -> WebApiHTTPHandler
        a. _verify_cors_origin() -> is_origin_allowed(origin, self.server.allowed_origins)
           [MISSING: default https://world.platodoom.com; non-localhost http:// explicit origin check]
        b. [MISSING: extract_client_ip(self.client_address[0], self.headers) + normalize_ip_key(ip)]
        c. _write_cors_and_security_headers(validated_origin)
           [MISSING: Access-Control-Allow-Credentials: true, PATCH/DELETE methods, X-Platodoom-Request header]
        d. WebApiService -> GCS (gs://platodoom-films/) / WebOrthoPreviewStore (/tmp 0700) / Gemini compiler
```

### 2.2 Current Storage & Persistence Locations (Part 1 Scope)
- **Public GCS Bucket (`gs://platodoom-films/`):** `feeds/catalog.json`, `refs/`, `channels/`, `platodoomsocial/`, `studio_assets/` — **ZERO changes in Part 1**; hard security boundary prohibits secrets or PII.
- **Local Server Mac Transient Stage:** `WebOrthoPreviewStore` uses `tempfile.mkdtemp(prefix="platodoom_web_ortho_stage_")` (`0o700`, TTL `1200s`, max `64` items); streaming uploads use `0o600` temp files unlinked in `finally`.
- **Local Server Mac Daemon & Tunnel Configs:**
  - `~/Library/LaunchAgents/com.platodoom.{web-api,cloudflared,social-safety-check}.plist`
  - `~/.platodoom/logs/{web_api,cloudflared,social_safety_check}.{out,err}.log`
  - `~/.cloudflared/config.yml` & `~/.cloudflared/<tunnel-uuid>.json` (operator-managed named tunnel credentials on SSH Server Mac).
- **Private SQLite DB (`~/.platodoom/social_auth.db`):** Strictly deferred to Part 2.

---

## 3. Existing Modules & Functions to Reuse / Extend

### 3.1 `platodoom/web_api.py`
| Symbol & Location | Exact Signature | Current Behavior / Return Structure | Reuse / Extension Action |
|---|---|---|---|
| Constants `L83-L102` | `DEFAULT_WEB_API_HOST = "127.0.0.1"`, `DEFAULT_WEB_API_PORT = 8787`, `_GITHUB_PAGES_ORIGIN_RE`, `_LOCAL_DEV_ORIGIN_RE`, `_EXPLICIT_ORIGIN_RE` | `_EXPLICIT_ORIGIN_RE` uses `https?://` (overly permissive for non-localhost HTTP). No default `https://world.platodoom.com` constant. | Add `DEFAULT_PRODUCTION_WEB_ORIGIN = "https://world.platodoom.com"` and `DEFAULT_ALLOWED_CORS_ORIGINS = (DEFAULT_PRODUCTION_WEB_ORIGIN, "https://*.github.io")`. Tighten `_EXPLICIT_ORIGIN_RE` to `^https://[a-z0-9.-]+(?::\d{1,5})?$` (strictly HTTPS for non-localhost). |
| `_normalize_origin_token` `L178-L187` | `_normalize_origin_token(raw_origin: str) -> str` | Parses via `urlsplit`, strips path/query/fragment/`@`, returns lowercase `scheme://netloc` or `""`. | Reuse as-is inside `is_origin_allowed()` and `resolve_web_api_config()`. |
| `resolve_web_api_config` `L190-L252` | `resolve_web_api_config(env=None, host=None, port=None, bucket=None, allowed_origins=None) -> Dict[str, Any]` | Returns dict with `host`, `port`, `bucket`, `project_id`, `credentials_path`, `gcs_public_host`, `allowed_origins`, byte/duration/ttl caps. Defaults `allowed_origins` to `["https://*.github.io"]` when `allowed_origins is None` and `PLATODOOM_WEB_API_CORS_ORIGINS` is empty. | Default `raw_origins` to `list(DEFAULT_ALLOWED_CORS_ORIGINS)` (`["https://world.platodoom.com", "https://*.github.io"]`). Reject wildcard `"*"` and non-localhost `http://` entries (or fail fast with `WebApiValidationError` on invalid non-loopback bind host like `0.0.0.0` per §2.2 #5 — check carefully against callers). |
| `is_origin_allowed` `L255-L282` | `is_origin_allowed(origin: Optional[str], allowed_origins: Sequence[str] = ("https://*.github.io",)) -> bool` | Allows `_LOCAL_DEV_ORIGIN_RE` first; then checks `"https://*.github.io"` via `_GITHUB_PAGES_ORIGIN_RE` or explicit match via `_EXPLICIT_ORIGIN_RE`. | Update default arg to `DEFAULT_ALLOWED_CORS_ORIGINS`; enforce strict `https://` on all non-localhost explicit rules; explicitly reject `"*"` and `http://world.platodoom.com`. |
| `WebApiService.get_health` `L1106-L1135` | `get_health(self) -> Dict[str, Any]` | Returns `{ok, status, bucket, gcs_public_host, gcs_configured, gcs_reachable, gemini_configured, ffprobe_available, max_swap_video_sec, max_image_upload_bytes, max_video_upload_bytes, timestamp}`. | Reuse and extend carefully (see §4.2 architectural note on `auth_enabled` truthfulness in Part 1 vs Part 2). |
| `WebApiHTTPServer` `L2445-L2469` | `WebApiHTTPServer(server_address, service, *, allowed_origins=("https://*.github.io",), quiet=False)` | Subclasses `ThreadingHTTPServer`; stores `self.service`, `self.allowed_origins`, `self.quiet`. | Update default `allowed_origins=DEFAULT_ALLOWED_CORS_ORIGINS`. |
| `WebApiHTTPHandler._verify_cors_origin` `L2505-L2521` | `_verify_cors_origin(self) -> Optional[str]` | Returns `None` if no `Origin`, normalized origin if allowed, or raises `WebApiValidationError("ORIGIN_NOT_ALLOWED", ..., status_code=403)`. | Update fallback default `getattr(self.server, "allowed_origins", DEFAULT_ALLOWED_CORS_ORIGINS)`. |
| `WebApiHTTPHandler._write_cors_and_security_headers` `L2523-L2534` | `_write_cors_and_security_headers(self, validated_origin: Optional[str]) -> None` | Always emits `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Vary: Origin`. When `validated_origin` is truthy: emits `ACAO`, `ACAM: GET, POST, OPTIONS`, `ACAH: Content-Type, Accept, X-Upload-Filename, X-Requested-With`, `ACMA: 3600`. | When `validated_origin and validated_origin != "*"`: emit `Access-Control-Allow-Origin: <validated_origin>`, **`Access-Control-Allow-Credentials: true`**, `Access-Control-Allow-Methods: GET, POST, PATCH, DELETE, OPTIONS`, `Access-Control-Allow-Headers: Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request`, `Access-Control-Max-Age: 3600`. |
| `WebApiHTTPHandler.do_OPTIONS` `L2595-L2604` | `do_OPTIONS(self) -> None` | Calls `_verify_cors_origin()`, returns `204` with CORS headers, or delegates `403` to `_handle_exception(exc, None)` (omitting `ACAO` and `ACAC`). | Reuse; behavior automatically inherits updated `_write_cors_and_security_headers()`. |
| `build_web_api_arg_parser` & `run_web_api_cli` `L2811-L2904` | `build_web_api_arg_parser() -> ArgumentParser`, `run_web_api_cli(argv=None) -> int` | Parses `--host`, `--port`, `--bucket`, `--cors-origin`, `--init-bucket`, `--seed-starters`, `--check`, `--json`, `--quiet`; starts `WebApiHTTPServer`. | Update CLI description & `--cors-origin` help text to reference `PLATODOOM WORLD` and `https://world.platodoom.com`. |

### 3.2 `server/cloudflare_tunnel.py`
| Symbol & Location | Exact Signature | Current Behavior / Return Structure | Reuse / Extension Action |
|---|---|---|---|
| `find_cloudflared_binary` `L39-L50` | `find_cloudflared_binary(explicit_path: Optional[str] = None) -> str` | Checks explicit path, `shutil.which("cloudflared")`, `/opt/homebrew/bin/cloudflared`, `/usr/local/bin/cloudflared`. | Reuse as-is. |
| `build_cloudflared_command` `L53-L68` | `build_cloudflared_command(*, local_url=..., tunnel_name=None, tunnel_token=None, cloudflared_bin=None) -> List[str]` | Builds `[binary, "tunnel", "--no-autoupdate", ...]` using `run --token`, `run <name>`, or `--url <local_url>`. | Extend with optional `tunnel_config: Optional[str] = None` (injects `["--config", path]` before `run <name>` when provided for named tunnels). |
| `build_launchd_plists` `L133-L228` | `build_launchd_plists(*, repo_root=None, python_bin=None, host="127.0.0.1", port=8787, bucket=None, cors_origins=None, tunnel_name=None, log_dir=None) -> Dict[str, bytes]` | Generates XML plist bytes for `com.platodoom.web-api.plist`, `com.platodoom.cloudflared.plist`, `com.platodoom.social-safety-check.plist`. Currently omits `--cors-origin` if `cors_origins is None`; does not enforce loopback `host`; does not support `tunnel_config`/`tunnel_token`. | Validate `host` is loopback (reject `0.0.0.0` per §2.2 #5); default `cors_origins` to `DEFAULT_ALLOWED_CORS_ORIGINS` when `None` (emitting `--cors-origin https://world.platodoom.com --cors-origin https://*.github.io`); support optional `tunnel_config` & `tunnel_token` and `EnvironmentVariables` (`PATH`) on `com.platodoom.cloudflared.plist`. |
| `main` `L274-L348` | `main(argv: Optional[Sequence[str]] = None) -> int` | CLI for `--check`, `--print-launchd`, `--install-launchd`, or foreground tunnel execution. | Add optional `--tunnel-config` and `--print-tunnel-config` (with `--hostname` default `api.platodoom.com`) to emit deterministic `~/.cloudflared/config.yml` ingress config for `api.platodoom.com -> http://127.0.0.1:8787`. |

### 3.3 `web/` & `.github/workflows/deploy-web.yml`
| File & Symbol | Exact Signature / Anchor | Current Behavior | Reuse / Extension Action |
|---|---|---|---|
| `web/index.html` `L7-L12, L30, L35, L38, L87` | `<title>`, `<meta name="description">`, `<meta name="platodoom-*">`, `aria-label` / `alt` | Title is `PLATODOOM // Vertical Video Showcase & Creation Deck`; missing `<meta name="platodoom-google-client-id" content="" />`. | Retitle to `<title>PLATODOOM WORLD</title>`, update description & accessible labels to `PLATODOOM WORLD`, add `<meta name="platodoom-google-client-id" content="" />`. Keep `<meta name="platodoom-gcs-bucket" content="platodoom-films" />`, all element IDs, 3-tab dock, and `./` asset paths intact. |
| `web/config.js` `L27-L72` | `export function resolvePublicConfig()` | Reads query params, `window.__PLATODOOM_PUBLIC_CONFIG__`, and `<meta>` tags (`platodoom-gcs-bucket`, `platodoom-gcs-host`, `platodoom-api-base`). Returns 13 config fields. | Read `<meta name="platodoom-google-client-id">` (plus `winCfg.googleClientId` / optional `?googleClientId=`) and include `googleClientId` (`""` when unset) in returned config object. Preserve all 13 existing keys verbatim. |
| `web/js/api-client.js` `L46-L108` | `requestJson(path, { method = 'GET', body = null, headers = {}, timeoutMs = 15000 } = {})` inside `createApiClient(config)` | Sets `mode: 'cors'`, `cache: 'no-store'`; omits `credentials` and `X-Platodoom-Request`. | Add `credentials: 'include'` to `fetchOpts` for all requests; add `'X-Platodoom-Request': '1'` header on mutating methods (`method.toUpperCase() !== 'GET' && method.toUpperCase() !== 'HEAD'`) so JSON and `FormData` uploads satisfy CSRF defense-in-depth without adding unnecessary preflights on `GET`. |
| `.github/workflows/deploy-web.yml` `L10-L101` | `workflow_dispatch.inputs`, `Inject optional non-secret public endpoints`, `Verify zero secrets in static web/ bundle` | Injects `platodoom-gcs-bucket` & `platodoom-api-base`; checks 4 secret regexes (`AIza...`, PEM, `service_account`, `Bearer ...`). | Add `google_client_id` input + `PUBLIC_GOOGLE_CLIENT_ID: ${{ inputs.google_client_id || vars.PLATODOOM_GOOGLE_CLIENT_ID || '' }}` injection for `platodoom-google-client-id`. Add OAuth Client Secret regex (`GOCSPX-[0-9A-Za-z\-_]{16,}`) to the zero-secret audit. |

---

## 4. Required Code Edits, New Components & Caller Impact Analysis

### 4.1 Genuinely Missing Components (Part 1 Only)
1. **Authoritative Client IP Extraction & `/64` Normalization (`platodoom/web_api.py` + re-exports in `server/__init__.py`, `server/app.py`):**
   - Uses stdlib `ipaddress` (zero external dependencies):
   - `extract_client_ip(remote_addr: Optional[str], headers: Optional[Mapping[str, str]] = None) -> str`:
     - Parses `remote_addr` (handles IPv4, IPv6, and IPv4-mapped IPv6 `::ffff:127.0.0.1`).
     - ONLY when `remote_addr` is loopback (`is_loopback`) AND `CF-Connecting-IP` (case-insensitive lookup) parses cleanly as a single valid IPv4/IPv6 address (rejecting comma-separated chains/garbage): returns canonical IP string (unwrapping IPv4-mapped IPv6 to IPv4).
     - NEVER reads or trusts `X-Forwarded-For`.
     - Otherwise returns canonical `remote_addr`.
   - `normalize_ip_key(ip_str: str) -> str`:
     - IPv4 (including unwrapped `::ffff:a.b.c.d`) → exact canonical dotted-quad (`a.b.c.d`).
     - IPv6 → canonical `/64` prefix (`str(ipaddress.IPv6Network((ip_obj, 64), strict=False))`, e.g., `2001:db8:abcd:12::/64`) so IPv6 privacy address rotation cannot bypass rate limits.
     - Fails fast (`ValueError` / `WebApiValidationError`) on unparseable inputs.
   - `WebApiHTTPHandler._get_client_ip(self) -> str` and `WebApiHTTPHandler._get_client_ip_key(self) -> str`: thin handler helpers calling `extract_client_ip(self.client_address[0], self.headers)` and `normalize_ip_key(...)` so Part 2 rate-limiting & session logging plug directly in.
2. **Named Cloudflare Tunnel Ingress Config Builder (`server/cloudflare_tunnel.py`):**
   - `build_cloudflared_ingress_config(*, tunnel_id_or_name: str, hostname: str = "api.platodoom.com", local_url: str = "http://127.0.0.1:8787", credentials_file: Optional[str] = None) -> str` returning canonical `~/.cloudflared/config.yml` YAML mapping `hostname` to `local_url` with mandatory `- service: http_status:404` catch-all.

### 4.2 Architectural Nuances & Guardrails for Downstream Planner/Implementer
1. **`GET /api/web/health` `auth_enabled` Field (Part 1 Truthfulness vs §11.1 #1):**
   - `functional_specification_039.md` §11.1 #1 mentions `"auth_enabled": true`, while Blackboard `[seq=#1]` strictly defers SQLite auth (`platodoom/social_auth.py` and `/api/web/auth/*`) to **Part 2**.
   - Per `RULE[user_global]` (*Fail Fast, Never Mask Failures*), Part 1 MUST NOT hardcode `"auth_enabled": True` while `/api/web/auth/*` routes do not exist. Instead, `WebApiService.get_health()` should expose `"auth_enabled": False` (derived from `bool(getattr(self, "auth_store", None))`) in Part 1 so the response schema is established truthfully and flips automatically to `True` in Part 2 once SQLite auth is wired.
2. **Loopback-Only Bind Invariant (§2.2 #5):**
   - `DEFAULT_WEB_API_HOST` is already `"127.0.0.1"`. Rejecting non-loopback bind hosts (such as `0.0.0.0` or `::`) in `resolve_web_api_config()` / `build_launchd_plists()` prevents accidental exposure that would bypass Cloudflare Tunnel and make `CF-Connecting-IP` bypassable. Verified across all tests (`test_web_api.py`, `test_fs035`, `test_fs036`): every test binds to `127.0.0.1`.
3. **Strict `https://` for Non-Localhost CORS Origins (§2.2 #6):**
   - Tightening `_EXPLICIT_ORIGIN_RE` in `platodoom/web_api.py` from `https?://` to `https://` ensures even misconfigured `PLATODOOM_WEB_API_CORS_ORIGINS=http://world.platodoom.com` cannot permit insecure cross-origin credentialed requests; loopback origins remain handled by `_LOCAL_DEV_ORIGIN_RE` (preserving `test_fs036`'s `http://127.0.0.1:*` test).
4. **No `web/CNAME` File Needed:**
   - `LuisP1028/platodoom-cli` deploys via `actions/deploy-pages@v4` (`build_type: workflow`), where custom domain (`world.platodoom.com`) and `https_enforced: true` are configured in GitHub Pages settings strictly *after* Cloudflare DNS `CNAME` (`world` → `luisp1028.github.io`, **DNS only / grey cloud**) propagates. Document this ordering prominently in `server/README.md`.

### 4.3 Complete File Edit & Upstream/Downstream Caller Matrix
| File | Edit Type | Upstream Callers / Downstream Consumers Checked |
|---|---|---|
| `web/index.html` | Edit (branding, `<title>PLATODOOM WORLD</title>`, `<meta name="platodoom-google-client-id">`) | Consumed by `.github/workflows/deploy-web.yml` (`re.sub` meta injection), `web/config.js` (`readMeta`), `web/js/app.js` (DOM IDs — untouched), `tests/test_fs033_wipe_and_metadata.py:1277` (asserts `<meta name="platodoom-gcs-bucket" content="platodoom-films" />`!). |
| `web/config.js` | Edit (add `googleClientId` resolution) | Imported by `web/js/app.js:12` (`const config = resolvePublicConfig()`). All existing 13 return properties must remain unchanged. |
| `web/js/api-client.js` | Edit (`credentials: 'include'`, `X-Platodoom-Request: '1'` on mutating requests) | Imported by `web/js/app.js:15` (`createApiClient(config)`). Checked by `tests/test_fs033_wipe_and_metadata.py:1283` (`node --check web/js/api-client.js`). |
| `.github/workflows/deploy-web.yml` | Edit (`PLATODOOM_GOOGLE_CLIENT_ID` injection + `GOCSPX-` secret regex) | Triggered by GitHub Actions on `main` pushes touching `web/**` or this workflow, or manual `workflow_dispatch`. |
| `platodoom/web_api.py` | Edit (CORS defaults/strict HTTPS/credentials/methods/headers, loopback check, `extract_client_ip`, `normalize_ip_key`, truthful `auth_enabled` in `get_health`, CLI help) | Imported by `scripts/web_api_server.py:16`, `server/app.py:16`, `server/__init__.py:11`, `server/cloudflare_tunnel.py:34`, `server/seed_starter_assets.py:40`, `platodoom/cli.py:771,875` (lazy `run_web_api_cli` — no edit to `cli.py` needed), and 5 test suites (`test_web_api.py`, `test_fs033`, `test_fs035`, `test_fs036`, `test_scenes_sets_unification.py`). |
| `server/__init__.py` & `server/app.py` | Edit (re-export new public constants/helpers from `platodoom.web_api`) | Keeps `server` package re-export surface in sync with `platodoom.web_api`. |
| `server/cloudflare_tunnel.py` | Edit (default production CORS origins, loopback validation, `--tunnel-config` / ingress YAML builder, `launchd` `EnvironmentVariables`) | Imported by `tests/test_web_api.py:44` (`build_cloudflared_command`, `build_launchd_plists`, `extract_trycloudflare_url`) and `tests/test_fs035_social_full_parity.py:77,835` (`build_launchd_plists(bucket=..., tunnel_name=...)`). |
| `server/README.md` | Edit (full `PLATODOOM WORLD` DNS/TLS/Pages/named tunnel `api.platodoom.com` & verification runbook) | Operator runbook for SSH Server Mac deployment and Phase 1 cutover verification (§2.1, §2.2, §11.1, E15). |
| `tests/test_web_api.py` | Edit / Extend (credentialed CORS, `world.platodoom.com` & `http://` rejection, `CF-Connecting-IP` & IPv6 `/64` tests, named tunnel & plist tests, static `web/` + `deploy-web.yml` contract checks) | Run with `PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_web_api.py -v` alongside regression runs of `test_fs033_wipe_and_metadata.py`, `test_fs035_social_full_parity.py`, and `test_fs036_long_clips_keyframes_chaining.py`. |

