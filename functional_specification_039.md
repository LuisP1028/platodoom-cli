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
