# Implementation Blueprint (Auto-Bridged Stage 2 for FS-039 Part 2 Run `20261226T212312-140-iv62`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_039.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T212312-140-iv62/refined-specification.md`, `wayfinder/20261226T212312-140-iv62/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T212312-140-iv62/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-039 Part 2 of 3

**Run ID:** `20261226T212312-140-iv62`  
**Owner:** `architecture-planner` (sole active Stage 2 planner)  
**Downstream Consumer:** `architecture-implementer` (sole Stage 3 implementer; single worktree, zero merge collision surface)  
**Target Scope:** `functional_specification_039.md` — **PART 2 OF 3** (`§3`..`§7`, `§9 [backend]`, `§10 E1..E12/E14`, `§11.2 #3–#5`, `§11.2 #6` regression parity). Part 1 (merged commit `74781dd`) is already live; Part 3 (`web/` UI) is strictly deferred.  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`.

---

## 1. Empirically Grounded Baseline & Architectural Mandates

### 1.1 Live Environment & First-Principles Benchmarks
Read-only runtime probes conducted in this workspace establish the physical parameters governing this design:

| Metric / Component | Empirically Measured Value | Architectural Consequence |
|---|---|---|
| **Preferred Runtime** (`/opt/anaconda3/bin/python`) | Python `3.12.7`, `sqlite3 3.45.3`, `hashlib.scrypt=True`, `Pillow 10.4.0` (`webp=True`), `PyJWT 2.15.1`, `cryptography 43.0.0` | Use `/opt/anaconda3/bin/python` for live RS256/JWKS verification suites; declare `PyJWT>=2.8.0` and `cryptography>=42.0.0` explicitly in `requirements.txt`. |
| **`hashlib.scrypt` (`r=8, p=1, dklen=32, maxmem=64 MiB`)** | `n=2**14` (`16384`): **`32.9 ms`**; `n=2**15` (`32768`): **`84.5 ms`** (memory cost `128*N*r = 32 MiB`) | Default to **`n=32768`** (`84.5 ms` — squarely inside FS-039 §9's `80–150 ms` target and well below `p95 <= 400 ms`), accepting `n >= 16384` on verification and configurable `scrypt_n` (`>= 16384`, power of 2) in `SocialAuthStore`. Execute strictly **outside** SQLite locks. |
| **20-Thread SQLite WAL `BEGIN IMMEDIATE` Probe** | `20` simultaneous threads contending on 1 anonymous IP slot: **`1` allowed, `19` denied, `0` lock errors, `max_ms = 51.12 ms`** | Use short-lived per-operation connections (`check_same_thread=True`, `isolation_level=None`, `timeout=5.0`), issuing **`PRAGMA busy_timeout = 5000` FIRST** before `journal_mode=WAL`, `synchronous=NORMAL`, `foreign_keys=ON`, `temp_store=MEMORY`, with explicit `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`. Zero FD leaks across `ThreadingHTTPServer`'s ephemeral per-request threads and zero `DEFERRED`-to-`WRITE` upgrade deadlocks. |
| **User Config Dir (`~/.platodoom`)** | Existing permissions `0700` (`drwx------`) | Private auth DB (`social_auth.db`, `0600`), private avatars (`avatars/`, `0700`, files `0600`), and private backups (`backups/`, `0700`, files `0600`) live strictly under `auth_db_path.parent` (default `~/.platodoom`). |

### 1.2 Hard Security & Scope Boundaries (Non-Negotiable)
1. **Storage Perimeter Isolation:** Zero password hashes, private emails, Google `sub`s, session tokens, `pending_google_signups`, or client IP keys (`ip_key`) may EVER be written to public `{GCS Single Source of Truth}` (`gs://platodoom-films/`) or placed under `web/` or any public cloud-sync directory.
2. **Fail-Fast Invariants:**
   - Missing `PyJWT` / `cryptography` when `PLATODOOM_GOOGLE_CLIENT_ID` is non-empty MUST fail fast at `SocialAuthStore` / `WebApiService` startup (`GOOGLE_JWT_DEPENDENCY_MISSING`) — NEVER silently disable Google verification or decode unverified JWT payloads.
   - Public GCS bucket IAM (`allUsers` / `allAuthenticatedUsers`) on a backup target MUST fail fast (`403 PUBLIC_BACKUP_BUCKET_FORBIDDEN`) BEFORE uploading a single byte.
   - Missing/mismatched `Origin` on any cookie-bearing mutating request (`POST`/`PATCH`/`DELETE`) MUST fail fast (`403 CSRF_ORIGIN_REQUIRED` / `403 ORIGIN_NOT_ALLOWED`).
   - Non-raster/SVG/HTML avatar uploads MUST fail fast (`400 INVALID_IMAGE`).
3. **Strict Part 2 Scope Guardrails (DO NOT TOUCH):**
   - **Zero edits** to any `web/` file (`web/index.html`, `web/css/*`, `web/js/*`, `web/config.js`) — deferred to Part 3.
   - **Zero edits** to `platodoom/channels.py`, `platodoom/character_swap.py`, `platodoom/films.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/watermark.py`, `platodoom/cli.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`.
   - **Zero edits** to direct studio notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`, `Qwen_Image_2_1_Studio.ipynb`), or to ComfyUI/FFmpeg/video generation cells in the two `{FIFO Batch Notebook}` files.
   - **Zero edits** to `.sandcastle/*`, GCS bucket names, or `platodoomsocial/` object prefixes.

---

## 2. System Architecture, End-to-End Dataflow & Project Logic

### 2.1 High-Level Component & Storage Topology

```mermaid
flowchart TB
    Browser["Browser (https://world.platodoom.com)<br/>credentials: 'include'"]
    CF["Cloudflare Edge + Named Tunnel<br/>(https://api.platodoom.com)<br/>Injects authoritative CF-Connecting-IP"]
    HTTP["WebApiHTTPServer / WebApiHTTPHandler<br/>(127.0.0.1:8787, ThreadingHTTPServer)<br/>CORS -> Cookie -> CSRF -> IP/64 -> Route"]
    SVC["WebApiService<br/>(platodoom/web_api.py)"]
    AUTH["SocialAuthStore<br/>(platodoom/social_auth.py)"]
    JWKS["GoogleIdTokenVerifier<br/>(PyJWT RS256 + Cached JWKS)"]
    AVATAR["AvatarSanitizer<br/>(Pillow RGB/RGBA <=256px WebP, 0 EXIF)"]
    SQLITE[("Private SQLite 3 WAL DB<br/>~/.platodoom/social_auth.db (0600)<br/>7 Tables, BEGIN IMMEDIATE")]
    AVDIR[("Private Avatar Store<br/>~/.platodoom/avatars/*.webp (0600)")]
    BKDIR[("Private Backups<br/>~/.platodoom/backups/*.db (0600)<br/>+ Optional Private-IAM GCS Bucket")]
    COMP["platodoom/gemini_compiler.py<br/>+ platodoom/batch_queue.py"]
    GCS[("Public GCS Single Source of Truth<br/>gs://platodoom-films/<br/>ONLY creator, creator_user_id, creator_handle")]
    NB["Colab FIFO Batch Notebooks<br/>Episode & Swap package_and_publish_web_delivery()"]

    Browser -->|HTTPS| CF -->|127.0.0.1| HTTP --> SVC
    SVC --> AUTH
    AUTH --> SQLITE
    AUTH --> JWKS
    AUTH --> AVATAR --> AVDIR
    AUTH -.->|online .backup()| BKDIR
    SVC --> COMP --> GCS
    GCS --> NB -->|CAS video_meta + metadata + catalog| GCS
```

### 2.2 HTTP Request Processing Pipeline (`platodoom/web_api.py`)

Every request entering `WebApiHTTPHandler` executes this deterministic ordered pipeline:

1. **CORS Origin Verification (`_verify_cors_origin()`):**
   - Validates `Origin` header (if present) against `self.server.allowed_origins` (`https://world.platodoom.com`, `https://*.github.io`, loopback dev). Disallowed origins fail fast with `403 ORIGIN_NOT_ALLOWED` (zero `Access-Control-Allow-Origin`).
2. **Authoritative Client IP & IPv6 `/64` Key (`_get_client_ip_key()`):**
   - Reuses Part 1's `extract_client_ip(peer, headers)` (reads single `CF-Connecting-IP` strictly when peer is loopback; ignores `X-Forwarded-For`; rejects duplicate `CF-Connecting-IP`) composed with `normalize_ip_key()` (IPv4 dotted-quad / IPv6 RFC 5952 `/64` prefix).
3. **Session Cookie Extraction (`_parse_session_cookie()`):**
   - Extracts opaque `pd_session` token from `Cookie` header safely (ignoring malformed sibling cookies).
4. **CSRF Defense-in-Depth (`_enforce_csrf_for_mutation()` on `POST`, `PATCH`, `DELETE`):**
   - **Rule A (Cookie-Bearing Mutations):** Whenever `pd_session` cookie is present on ANY `POST`/`PATCH`/`DELETE`, `validated_origin` MUST be non-`None` (i.e. a valid allowlisted `Origin` header MUST be present), else fail fast with **`403 CSRF_ORIGIN_REQUIRED`**.
   - **Rule B (Non-Simple Request Gate):**
     - All JSON mutating endpoints (`auth/*`, `PATCH /profile`, `submit/*`, `ortho/{approve,cancel}`) require `Content-Type` media type `application/json` (or `X-Platodoom-Request` on empty-body `logout`/`logout-all`), else fail fast with **`403 CSRF_CONTENT_TYPE_REQUIRED`** (prevents cross-site HTML `<form>` submissions).
     - Authenticated multipart upload (`POST /api/web/profile/avatar`) requires BOTH validated `Origin` AND a non-empty `X-Platodoom-Request` header (else **`403 CSRF_HEADER_REQUIRED`**).
     - Unauthenticated-capable multipart uploads (`POST /api/web/ortho/preview`, `POST /api/web/upload/video`) enforce `X-Platodoom-Request` when a `pd_session` cookie is attached while preserving compatibility for anonymous curl/unit test callers.
5. **Session Resolution (`_resolve_session_user()`):**
   - Computes `SHA-256(raw_token)` and performs an indexed read-only lookup in `sessions JOIN users`.
   - Rejects revoked, expired, or `is_disabled != 0` sessions identically to unauthenticated requests.
   - Updates `sessions.last_seen_at` ONLY when existing `last_seen_at` is `> 3600 s` stale (keeping hot-path `GET /api/web/auth/me` strictly read-only at `p95 <= 25 ms`).
6. **Response Serialization (`_send_json` / `_send_bytes` / `_handle_exception`):**
   - Emits `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Vary: Origin`, exact credentialed CORS headers (`ACAO`, `ACAC: true`), `Cache-Control: no-store` (or `public, max-age=86400, immutable` for content-addressed avatars).
   - Emits **host-only** `Set-Cookie` (NEVER `Domain=`) when issuing or clearing `pd_session`; appends `; Secure` whenever `_is_https_request()` is `True` (`X-Forwarded-Proto: https`, `CF-Visitor` HTTPS, `https://` `Origin`, or non-loopback `Host`), omitting `Secure` ONLY on plain loopback HTTP dev.
   - Automatically emits `Retry-After: <seconds>` HTTP header on `429` errors when `details.retry_after_sec > 0`.

### 2.3 Atomic Quota Reservation, Active-Job Reconciliation & Failure Rollback Dataflow

To eliminate both race conditions (double-click / 20-thread concurrency) AND stale active-job lockouts (when Colab completes a render asynchronously in GCS without touching local SQLite), GPU submissions (`POST /api/web/submit/scene`, `/api/submissions/scene`, `POST /api/web/submit/swap`) execute in this exact sequence:

```
[1] Validate Payload Schema + Bucket + Gemini API Key Gate (0 SQLite writes; 400 / 503 consumes 0 quota — E2)
       │
[2] Apply §6.1 Anti-Impersonation Attribution Override on normalized_sub:
       • Signed-in user  -> creator=user.username, creator_handle=user.username_lower, creator_user_id=user.user_id
       • Anonymous guest -> creator="", creator_handle="", creator_user_id=None
       │
[3] [Authenticated ONLY, OUTSIDE DB lock] If SQLite active_jobs(user_id) >= user_max_active_jobs (2):
       • Reconcile those <= 2 active user_jobs rows against GCS (get_job_status) and sync any terminal
         state (COMPLETED / FAILED / CANCELLED) back into SQLite user_jobs so completed Colab jobs free slots!
       │
[4] [SQLite BEGIN IMMEDIATE — hold time <= 10 ms] auth_store.reserve_render_quota(...):
       • Anonymous: check rate_limits["anon_render:<ip_key>"] < anon_render_limit (1 / window_sec)
                    -> if exceeded: ROLLBACK -> 429 ANONYMOUS_QUOTA_EXCEEDED (+ retry_after_sec)
                    -> else increment count + insert provisional user_jobs row (res_<hex>, status='PENDING_COMPILE')
       • Authenticated:
                    1. check rate_limits["user_render:<user_id>"] < user_render_limit (10 / 86400s)
                       -> if exceeded: ROLLBACK -> 429 USER_QUOTA_EXCEEDED (+ retry_after_sec)
                    2. check COUNT(active non-stale user_jobs WHERE user_id=?) < user_max_active_jobs (2)
                       -> if exceeded: ROLLBACK -> 429 USER_ACTIVE_JOB_LIMIT
                    3. increment user_render:<user_id> AND insert provisional user_jobs row (res_<hex>)
                       in the SAME atomic tx (prevents 2 concurrent requests from racing past active_jobs=2!)
       • COMMIT -> returns QuotaReservation(bucket_key, window_start_epoch, remaining, provisional_job_id)
       │
[5] [OUTSIDE SQLite lock] Durable GCS Staging & Queue Enqueue:
       • write_social_metadata_json(..., creator, creator_user_id, creator_handle, status="compiling")
       • enqueue_website_submission_job(..., submission_payload with creator_user_id & creator_handle)
       • ON ANY EXCEPTION BEFORE ENQUEUE SUCCEEDS:
           -> auth_store.refund_render_quota(reservation)  [atomic count-1 matching window_start_epoch + DELETE provisional row]
           -> re-raise (e.g. 503 GCS failure burns 0 quota — E2!)
       │
[6] [SQLite BEGIN IMMEDIATE — < 2 ms] auth_store.finalize_reserved_job(reservation, batch_job_id, episode_id, ...):
       • Replaces provisional res_<hex> row with final batch_job_id, episode_id, gcs_output_prefix, status='PENDING_COMPILE'
       │
[7] [OUTSIDE SQLite lock] Inline Gemini Compilation & Queue Transition:
       • Success -> transition_compiled_job_to_queued() -> update user_jobs.status = 'QUEUED' -> HTTP 200
       • Transient timeout / 5xx -> defer in PENDING_COMPILE -> keep user_jobs.status = 'PENDING_COMPILE' -> HTTP 202
       • FatalGeminiAuthOrBillingError (broken server key) -> mark queue FAILED -> refund_render_quota(reservation)
         + update user_jobs.status = 'FAILED' -> raise 401/403 (broken server API key never burns user's quota!)
       • FilmsValidationError / 4xx compile error -> mark queue FAILED -> update user_jobs.status = 'FAILED' -> raise 4xx
       │
[8] Return response payload enriched with:
       "creator_handle": normalized_sub["creator_handle"],
       "creator_user_id": normalized_sub["creator_user_id"],
       "quota_remaining": reservation.remaining
```

**Stale Provisional Row Safety Net:** If the Python process suffers an abrupt `SIGKILL` between step `[4]` and step `[5]`, active-job counting excludes provisional rows (`batch_job_id LIKE 'res_%'`) older than `120 s` (and prunes them opportunistically on write) so an ungraceful crash can never wedge a user's active-job slot.

**Anonymous Selfie Ortho Preview Quota (`POST /api/web/ortho/preview`):**
- Validate non-empty file and `<= 25 MiB` cap (`400`/`413`) BEFORE reserving quota.
- If `user is None`: atomically reserve `anon_ortho:<ip_key>` (`5 / 86400 s`; `429 RATE_LIMITED` on exceed).
- Run `ortho_store.create_preview(...)` OUTSIDE DB lock; if a `5xx` or pre-synthesis error occurs, refund the `anon_ortho` slot.

### 2.4 End-to-End 6-Hop Creator Attribution Dataflow & Root-Cause Stripping Mitigation

As discovered in `codebase-map.md §2.4`, out-of-scope `ChannelGCSStore.publish_episode_manifest()` and `publish_swap_job_manifest()` in `platodoom/channels.py` internally re-run fixed-key manifest validators that strip unknown keys. Our architecture eliminates this root-cause data loss cleanly across all 6 hops without modifying `platodoom/channels.py`:

| Hop | Module / Function | Exact Attribution Propagation Contract |
|---|---|---|
| **Hop 1** | `platodoom/web_api.py` (`submit_custom_scene`, `submit_character_swap`) | Server overrides `creator`, `creator_user_id`, `creator_handle` per §6.1. Writes all 3 to `metadata.json`, `submission_payload`, queue ticket, and SQLite `user_jobs`. |
| **Hop 2** | `platodoom/gemini_compiler.py` (`compile_website_custom_scene_submission`, `compile_website_swap_submission`) | Normalizes `creator_user_id` & `creator_handle` from `submission`, includes in `raw_manifest`, and **re-attaches both onto `validated_ep` / `validated_swap` immediately after `validate_*_manifest()`**. |
| **Hop 3** | `platodoom/batch_queue.py` (`_normalize_and_sync_job_record`, `enqueue_website_submission_job`, `transition_compiled_job_to_queued`) | 1. Preserves top-level `creator_user_id` & `creator_handle` on queue ticket JSON (hydrating from `doc` → `submission_payload`), leaving compact `bj_*` custom metadata (`< 450 B`) unchanged.<br/>2. **Root-Cause Trap Fix:** Immediately after `store.publish_episode_manifest()` / `store.publish_swap_job_manifest()` returns `(norm_m, manifest_path)`, resolves authoritative `(eff_uid, eff_handle)` from `compiled_manifest` → `existing` → `existing["submission_payload"]`. If `norm_m` dropped either field, stamps both onto `norm_m` and re-persists `manifest_path` via `gcs.put_json(manifest_path, norm_m)` BEFORE the queue record CAS-transitions to `QUEUED`! |
| **Hop 4** | Published Manifest on GCS (`episode.json` / `swap_job.json`) | Guaranteed to contain `creator`, `creator_user_id` (`str | None`), and `creator_handle` (`str`) atomically before Colab can claim the `QUEUED` job. |
| **Hop 5** | `notebooks/MiniMax_H3_Episode_Batch.ipynb` & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (Cell 1 + Cell 5) | Cell 5 resolves `(creator_user_id, creator_handle)` with defensive chain `manifest -> job_doc -> job_doc["submission_payload"]` and passes both to `package_and_publish_web_delivery()`. Cell 1 writes both into `video_meta.json`, `metadata.json`, and `feeds/catalog.json` (preserving prior values on re-package when omitted). |
| **Hop 6** | `platodoom/gcs_storage.py` (`write_social_metadata_json`, `package_rendered_video_for_web`, `_build_catalog_entry_from_meta`, `curate_catalog_video`) | Keeps `normalize_video_metadata()` strictly 3-key (`test_fs033` compatibility); propagates `creator_user_id` & `creator_handle` via new sibling normalizers across `video_meta.json`, `metadata.json`, and `feeds/catalog.json`; preserves existing verified attribution on `curate_catalog_video(action="set_metadata")` unless explicitly overridden/cleared. |

---

## 3. Discrete Modules, Schemas & Function Responsibilities

### 3.1 `requirements.txt` (Edit)
Add explicit RS256 / JWKS verification dependencies:
```text
PyJWT>=2.8.0
cryptography>=42.0.0
```
*(No existing dependency pins removed or weakened.)*

---

### 3.2 `platodoom/social_auth.py` (NEW Module)

Zero imports from `web_api`, `gcs_storage`, `batch_queue`, `gemini_compiler`, or `channels` (strictly acyclic leaf module depending only on stdlib, `platodoom.config.resolve_platodoom_home`, `PIL`, and `jwt`/`cryptography`).

#### 3.2.1 Constants & Exceptions
- `SCHEMA_VERSION: int = 1`
- `DEFAULT_SCRYPT_N: int = 32768`, `MIN_SCRYPT_N: int = 16384`, `MAX_SCRYPT_N: int = 262144`, `DEFAULT_SCRYPT_R: int = 8`, `DEFAULT_SCRYPT_P: int = 1`, `DEFAULT_SCRYPT_DKLEN: int = 32`, `SCRYPT_MAXMEM: int = 64 * 1024 * 1024`
- `SESSION_TTL_SEC: int = 30 * 24 * 3600` (`2_592_000`)
- `SESSION_LAST_SEEN_THROTTLE_SEC: int = 3600`
- `PENDING_GOOGLE_TTL_SEC: int = 600` (`10 min`)
- `PROVISIONAL_JOB_STALE_SEC: int = 120`
- `MAX_AVATAR_UPLOAD_BYTES: int = 5 * 1024 * 1024` (`5 MiB`)
- `AVATAR_MAX_DIMENSION: int = 256`
- `AVATAR_ID_RE = re.compile(r"^av_[a-f0-9]{32}$")`
- `USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,24}$")`
- `RESERVED_USERNAMES: FrozenSet[str]` — exact 30-entry set from FS-039 §4.1:
  `frozenset({"anonymous", "admin", "administrator", "root", "system", "support", "help", "platodoom", "platodoomworld", "world", "social", "official", "staff", "mod", "moderator", "api", "auth", "login", "logout", "signup", "register", "profile", "settings", "channels", "feed", "create", "null", "undefined", "me", "guest"})`
- `ACTIVE_JOB_STATUSES: Tuple[str, ...] = ("PENDING_COMPILE", "QUEUED", "CLAIMED", "RENDERING", "POST_PROCESSING")`
- `GOOGLE_JWKS_URL: str = "https://www.googleapis.com/oauth2/v3/certs"`
- `GOOGLE_VALID_ISSUERS: Tuple[str, ...] = ("accounts.google.com", "https://accounts.google.com")`
- `MIN_JWKS_TTL_SEC: int = 300`, `MAX_JWKS_TTL_SEC: int = 21600`, `DEFAULT_JWKS_TTL_SEC: int = 3600`, `DEFAULT_JWKS_REFRESH_COOLDOWN_SEC: float = 30.0`
- `FORBIDDEN_STORAGE_DIR_NAMES: FrozenSet[str] = frozenset({"web", "public_html", "www", "gh-pages", "dropbox", "google drive", "onedrive", "mobile documents"})`
- `class SocialAuthError(RuntimeError)`: structured error with `.code: str`, `.message: str`, `.status_code: int`, `.details: Dict[str, Any]`, and `.to_payload() -> Dict[str, Any]` (identical JSON wire format to `WebApiError`).
- `class SocialAuthConfigError(SocialAuthError)`: fatal startup/perimeter/dependency misconfiguration (`status_code=500`).

#### 3.2.2 Data Structures
- `@dataclass(frozen=True) class AuthQuotaConfig`:
  - `anon_render_limit: int = 1`
  - `anon_render_window_sec: int = 86400` (`0` = lifetime cap)
  - `anon_ortho_limit: int = 5`
  - `anon_ortho_window_sec: int = 86400`
  - `native_register_limit: int = 3`
  - `native_register_window_sec: int = 86400`
  - `login_fail_limit: int = 10`
  - `login_fail_window_sec: int = 900`
  - `google_auth_limit: int = 20`
  - `google_auth_window_sec: int = 900`
  - `user_render_limit: int = 10`
  - `user_render_window_sec: int = 86400`
  - `user_max_active_jobs: int = 2`
  - `profile_update_limit: int = 10`
  - `profile_update_window_sec: int = 900`
- `@dataclass(frozen=True) class QuotaReservation`:
  - `scope: str` (`"anonymous"` | `"user"` | `"anon_ortho"`)
  - `bucket_key: str`
  - `window_start_epoch: int`
  - `count: int`
  - `limit: int`
  - `remaining: int`
  - `window_sec: int`
  - `provisional_job_id: Optional[str] = None`
- **DTO Dict Contracts (Strict Data Minimization):**
  - `<PrivateUser>`: exact keys `{"user_id", "username", "username_lower", "display_name", "bio", "avatar_url", "providers", "created_at"}`. NEVER includes `password_hash`, `email_private`, `google_sub`, `token_hash`, or `ip_key`.
  - `<PublicUser>`: exact 7 keys `{"user_id", "username", "username_lower", "display_name", "bio", "avatar_url", "created_at"}`. NEVER includes `providers`, `email_private`, `password_hash`, `google_sub`, `is_disabled`, `ip_key`, or session fields.
  - `<UserJobSummary>`: `{"batch_job_id", "episode_id", "job_kind", "channel_id", "title", "status", "creator_handle", "gcs_output_prefix", "created_at", "updated_at"}` (enriched optionally with live `status_label`, `queue_position`, `progress`, `outputs`, `error` by `WebApiService`; NEVER includes `ip_key`).

#### 3.2.3 SQLite Schema DDL (`SCHEMA_VERSION = 1`)
Initialized atomically inside `SocialAuthStore._init_schema()` with `PRAGMA busy_timeout = 5000; PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL; PRAGMA foreign_keys = ON; PRAGMA temp_store = MEMORY;`:
- `schema_meta(id INTEGER PRIMARY KEY CHECK (id = 1), schema_version INTEGER NOT NULL, updated_at TEXT NOT NULL)`
- `users(user_id TEXT PRIMARY KEY, username TEXT NOT NULL, username_lower TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL, bio TEXT NOT NULL DEFAULT '', avatar_url TEXT NOT NULL DEFAULT '', is_disabled INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)`
- `auth_identities(identity_id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, provider TEXT NOT NULL CHECK (provider IN ('password', 'google')), provider_subject TEXT NOT NULL, password_hash TEXT NULL, email_private TEXT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(provider, provider_subject))` + `INDEX idx_auth_identities_user_id(user_id)`
- `sessions(token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE, created_at TEXT NOT NULL, last_seen_at TEXT NOT NULL, expires_at TEXT NOT NULL, revoked_at TEXT NULL, user_agent TEXT NOT NULL DEFAULT '', ip_key TEXT NOT NULL DEFAULT '')` + `INDEX idx_sessions_user_id(user_id)` + `INDEX idx_sessions_expires_at(expires_at)`
- `pending_google_signups(pending_token_hash TEXT PRIMARY KEY, google_sub TEXT NOT NULL, email_private TEXT NULL, suggested_display_name TEXT NOT NULL DEFAULT '', suggested_username TEXT NOT NULL DEFAULT '', picture_url TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, expires_at TEXT NOT NULL, consumed_at TEXT NULL)` + `INDEX idx_pending_google_signups_expires_at(expires_at)`
- `rate_limits(bucket_key TEXT PRIMARY KEY, count INTEGER NOT NULL, window_start_epoch INTEGER NOT NULL, window_sec INTEGER NOT NULL, updated_at TEXT NOT NULL)` + `INDEX idx_rate_limits_updated_at(updated_at)`
- `user_jobs(batch_job_id TEXT PRIMARY KEY, episode_id TEXT NOT NULL DEFAULT '', user_id TEXT NULL REFERENCES users(user_id) ON DELETE SET NULL, creator_handle TEXT NOT NULL DEFAULT '', ip_key TEXT NOT NULL DEFAULT '', job_kind TEXT NOT NULL CHECK (job_kind IN ('episodes', 'swap')), channel_id TEXT NOT NULL DEFAULT '', title TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, gcs_output_prefix TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)` + `INDEX idx_user_jobs_user_created(user_id, created_at DESC)` + `INDEX idx_user_jobs_ip_created(ip_key, created_at DESC)`

#### 3.2.4 Pure Validation, Crypto, JWKS & Avatar Functions

| Symbol | Exact Signature | Responsibility & Fail-Fast Behavior |
|---|---|---|
| `validate_private_storage_path` | `(path: Path, *, label: str) -> Path` | Resolves path; fails fast (`SocialAuthConfigError("INSECURE_STORAGE_PATH")`) if inside `<repo_root>/web` OR if any path segment matches `FORBIDDEN_STORAGE_DIR_NAMES` (catches both repo `web/` and test `tmp/web/social_auth.db`). |
| `ensure_private_dir_and_file_perms` | `(parent_dir: Path, file_paths: Sequence[Path] = ()) -> None` | Creates `parent_dir`, applies `os.chmod(0o700)` and verifies `(mode & 0o077) == 0`; for each existing file in `file_paths` (`.db`, `-wal`, `-shm`, `.webp`), applies `os.chmod(0o600)` and verifies `(mode & 0o077) == 0`; raises `SocialAuthConfigError("INSECURE_FILE_PERMISSIONS")` on failure. |
| `validate_username` | `(raw: Any) -> Tuple[str, str]` | Enforces `str`, no leading/trailing whitespace, `USERNAME_RE`, `>= 1` alphanumeric char (`400 INVALID_USERNAME`); checks `username_lower not in RESERVED_USERNAMES` (`400 RESERVED_USERNAME`); returns `(username, username_lower)`. |
| `validate_password` | `(raw: Any) -> str` | Enforces `str` and `8 <= len(pw) <= 128` (`400 WEAK_PASSWORD`). Upper bound checked BEFORE any hashing. |
| `validate_display_name` | `(raw: Any, *, fallback: Optional[str] = None, required: bool = False) -> str` | Strips control chars (`[\x00-\x1f\x7f]`) & trims; if blank uses `fallback` (unless `required=True` -> `400 VALIDATION_ERROR`); rejects `len > 60` (`400 VALIDATION_ERROR`). |
| `validate_bio` | `(raw: Any) -> str` | Strips NUL/non-newline control chars, normalizes `\r\n` -> `\n`, trims; rejects `len > 280` (`400 VALIDATION_ERROR`). |
| `hash_password` | `(password: str, *, n: int = DEFAULT_SCRYPT_N, r: int = 8, p: int = 1, dklen: int = 32) -> str` | Generates 16-byte `secrets.token_bytes(16)` salt, runs `hashlib.scrypt(..., maxmem=SCRYPT_MAXMEM)`, encodes `scrypt$n$r$p$<b64salt>$<b64dk>`. |
| `verify_password` | `(password: str, encoded_hash: str) -> bool` | Parses `scrypt$n$r$p$<salt>$<dk>`, validates bounds (`MIN_SCRYPT_N <= n <= MAX_SCRYPT_N`, power of 2, `1 <= r <= 16`, `1 <= p <= 4`), computes `hashlib.scrypt`, returns `hmac.compare_digest(computed, expected)`. |
| `run_dummy_password_verify` | `(password: str, *, n: int = DEFAULT_SCRYPT_N) -> None` | Executes `verify_password` against a static pre-formatted dummy hash with work factor `n` (zero import-time overhead; closes login timing side-channel for missing or Google-only accounts — `E7`). |
| `generate_opaque_token` & `hash_opaque_token` | `() -> Tuple[str, str]` / `(raw_token: str) -> str` | `secrets.token_urlsafe(32)` (256-bit CSPRNG) and lowercase hex `hashlib.sha256(raw_token.encode("utf-8")).hexdigest()`. |
| `ensure_rs256_jwt_backend_available` | `() -> Tuple[Any, Any]` | Imports `jwt` and `jwt.algorithms.RSAAlgorithm` (verifying `cryptography` RSA support); raises `SocialAuthConfigError("GOOGLE_JWT_DEPENDENCY_MISSING")` immediately if unavailable. |
| `GoogleIdTokenVerifier` | `__init__(client_id, *, jwks_url=GOOGLE_JWKS_URL, jwks_fetcher_fn=None, clock_fn=time.time, mono_fn=time.monotonic, refresh_cooldown_sec=30.0)` | Startup checks `ensure_rs256_jwt_backend_available()` when `client_id` is set. `verify_id_token(id_token: str) -> Dict[str, Any]` validates unverified header (`alg == "RS256"`, non-empty `kid`), looks up cached JWK (honoring `Cache-Control: max-age` clamped `[300, 21600]`), performs at most ONE rate-limited forced JWKS refresh on unknown `kid`, verifies RS256 signature + `aud == client_id` + `iss in GOOGLE_VALID_ISSUERS` + `exp > now - 60` + `iat <= now + 60` + non-empty `sub`; returns `{"sub", "email", "email_verified", "name", "picture"}`. Any failure raises `SocialAuthError("INVALID_GOOGLE_TOKEN", ..., status_code=401)`. |
| `sanitize_and_store_avatar` | `(raw_bytes: bytes, *, avatars_dir: Path, max_bytes: int = MAX_AVATAR_UPLOAD_BYTES, max_dim: int = AVATAR_MAX_DIMENSION) -> Tuple[str, Path]` | Validates size `1..max_bytes` (`413 PAYLOAD_TOO_LARGE` if `> max_bytes`; `400 INVALID_IMAGE` if empty), fast-rejects `<svg`/`<!doctype`/`<html`/`<script`, opens with Pillow (`format in ("JPEG", "PNG", "WEBP")`, catches `DecompressionBombError`/decode errors -> `400 INVALID_IMAGE`), applies `ImageOps.exif_transpose`, rebuilds clean RGB/RGBA image via fresh pixel buffer (`Image.frombytes` so ALL EXIF/GPS/XMP/ICC metadata is stripped), center-square crops + `LANCZOS` resizes to `<= 256x256`, encodes WebP (`quality=85`), writes atomically via `0o600` temp file + `os.replace` to `avatars_dir / f"{avatar_id}.webp"`, returns `(avatar_id, path)`. |
| `read_stored_avatar` | `(avatar_id_or_filename: str, *, avatars_dir: Path) -> Tuple[bytes, str]` | Strips optional `.webp` suffix, validates strictly against `AVATAR_ID_RE` (`^av_[a-f0-9]{32}$`), reads `avatars_dir / f"{avatar_id}.webp"`, returns `(webp_bytes, "image/webp")` or raises `SocialAuthError("AVATAR_NOT_FOUND", ..., status_code=404)`. |

#### 3.2.5 `SocialAuthStore` Methods (All Thread-Safe, Zero Network/CPU I/O Under SQLite Locks)

| Method | Signature & Transaction Discipline | Output / Error Codes |
|---|---|---|
| `__init__` | `(*, db_path: Path, avatars_dir: Optional[Path] = None, google_client_id: str = "", quota_config: Optional[AuthQuotaConfig] = None, scrypt_n: int = DEFAULT_SCRYPT_N, jwks_url: str = GOOGLE_JWKS_URL, jwks_fetcher_fn: Optional[Callable] = None, clock_fn: Callable[[], float] = time.time)` | Validates private perimeter paths, creates `0700` dirs, initializes WAL schema + `0600` perms on `.db`/`-wal`/`-shm`, fails fast if `schema_version > SCHEMA_VERSION` or if `google_client_id` set without `PyJWT`+`cryptography`. |
| `register_native` | `(*, username: str, password: str, display_name: Optional[str] = None, ip_key: str, user_agent: str = "") -> Tuple[str, Dict[str, Any]]` | Validates inputs -> read-only IP pre-check -> `hash_password()` OUTSIDE lock -> `BEGIN IMMEDIATE` (re-check `native_register:<ip_key>` `< 3/24h`, insert `users` + `auth_identities`, increment limit, create session) -> returns `(raw_token, <PrivateUser>)`. Errors: `400 INVALID_USERNAME`/`RESERVED_USERNAME`/`WEAK_PASSWORD`/`VALIDATION_ERROR`, `409 USERNAME_TAKEN`, `429 REGISTRATION_RATE_LIMITED`. |
| `login_native` | `(*, username: str, password: str, ip_key: str, user_agent: str = "") -> Tuple[str, Dict[str, Any]]` | Pre-checks `login_fail_ip:<ip_key>` & `login_fail_user:<username_lower>` (`< 10/15m`) -> read lookup -> `verify_password` OR `run_dummy_password_verify` OUTSIDE lock -> on fail: atomic increment of BOTH fail buckets + `401 INVALID_CREDENTIALS`; on disabled: `403 ACCOUNT_DISABLED`; on success: create session -> returns `(raw_token, <PrivateUser>)`. |
| `authenticate_google` | `(*, id_token: str, ip_key: str, user_agent: str = "") -> Dict[str, Any]` | Checks `google_client_id` (`400 GOOGLE_AUTH_UNCONFIGURED`) -> atomic `google_auth:<ip_key>` (`< 20/15m`, `429 RATE_LIMITED`) -> verifies RS256 token OUTSIDE lock (`401 INVALID_GOOGLE_TOKEN`) -> `BEGIN IMMEDIATE`: returning `sub` creates session + returns `{"status": "authenticated", "raw_token", "user": <PrivateUser>}` (or `403 ACCOUNT_DISABLED`); new `sub` creates `pending_google_signups` (10m TTL, collision-free `suggested_username`) + returns `{"status": "needs_username", "pending_token", "suggested_username", "suggested_display_name"}`. |
| `complete_google_signup` | `(*, pending_token: str, username: str, display_name: Optional[str] = None, ip_key: str, user_agent: str = "") -> Tuple[str, Dict[str, Any]]` | Checks `google_auth:<ip_key>` (`429 RATE_LIMITED`) -> validates username/display_name -> `BEGIN IMMEDIATE`: validates `pending_token_hash` not missing/consumed/expired (`401 PENDING_TOKEN_INVALID_OR_EXPIRED`), checks `google_sub` not already linked (`409 IDENTITY_ALREADY_LINKED`), inserts `users` (`409 USERNAME_TAKEN` without consuming pending token!) + `auth_identities(provider='google')`, marks `consumed_at`, creates session -> returns `(raw_token, <PrivateUser>)`. |
| `get_session_user` | `(raw_token: Optional[str]) -> Optional[Dict[str, Any]]` | Read-only indexed `token_hash` join; returns `None` if absent/revoked/expired/disabled; throttles `last_seen_at` UPDATE to `> 3600 s` stale only; returns `<PrivateUser>`. |
| `logout_session` | `(raw_token: Optional[str]) -> bool` | Marks `sessions.revoked_at = now` for `SHA-256(raw_token)` if active; returns `True` if revoked. |
| `logout_all_sessions` | `(user_id: str) -> int` | Atomically sets `revoked_at = now` for all active sessions of `user_id`; returns `revoked_count`. |
| `link_google_identity` | `(*, user_id: str, id_token: str, ip_key: str) -> List[str]` | Verifies `google_client_id` + rate limit + RS256 token OUTSIDE lock -> `BEGIN IMMEDIATE`: rejects if user already has Google or `sub` belongs to another user (`409 IDENTITY_ALREADY_LINKED`), inserts `'google'` identity -> returns `providers` list. |
| `link_password_identity` | `(*, user_id: str, password: str) -> List[str]` | Validates password (`400 WEAK_PASSWORD`) -> `hash_password()` OUTSIDE lock -> `BEGIN IMMEDIATE`: rejects if user already has `'password'` (`409 PASSWORD_ALREADY_SET`), inserts `'password'` identity -> returns `providers` list. |
| `update_profile` | `(*, user_id: str, display_name: Any = _UNSET, bio: Any = _UNSET) -> Dict[str, Any]` | Validates non-empty patch (`400 VALIDATION_ERROR`) -> `BEGIN IMMEDIATE`: enforces `profile_update:<user_id>` (`10/15m`, `429 RATE_LIMITED`), updates `users` -> returns `<PrivateUser>`. |
| `update_avatar` | `(*, user_id: str, raw_image_bytes: bytes) -> Dict[str, Any]` | Checks `profile_update:<user_id>` -> runs `sanitize_and_store_avatar()` OUTSIDE DB lock -> `BEGIN IMMEDIATE`: increments `profile_update:<user_id>`, updates `users.avatar_url = f"/api/web/avatars/{avatar_id}.webp"` -> best-effort unlinks old avatar file -> returns `{"avatar_url", "user": <PrivateUser>}`. |
| `get_public_user` | `(handle: str) -> Dict[str, Any]` | Indexed `username_lower` lookup; rejects missing or disabled (`404 USER_NOT_FOUND`); returns strict 7-key `<PublicUser>`. |
| `get_quota_summary` | `(*, user_id: Optional[str], ip_key: str) -> Dict[str, Any]` | Read-only indexed query returning `{"scope", "remaining", "limit", "window_sec", "active_jobs", "max_active_jobs"}` (zero DB writes!). |
| `reserve_render_quota` | `(*, user_id: Optional[str], ip_key: str, job_kind: str, channel_id: str, title: str, creator_handle: str) -> QuotaReservation` | Single `BEGIN IMMEDIATE` tx atomically checking & incrementing `anon_render:<ip_key>` OR (`user_render:<user_id>` AND active `user_jobs` count `< 2`) + inserting provisional `res_<hex>` row. Errors: `429 ANONYMOUS_QUOTA_EXCEEDED`, `429 USER_QUOTA_EXCEEDED`, `429 USER_ACTIVE_JOB_LIMIT`. |
| `refund_render_quota` | `(reservation: QuotaReservation) -> bool` | `BEGIN IMMEDIATE`: decrements `rate_limits.count` iff `window_start_epoch` matches and `count > 0`, AND deletes provisional `user_jobs` row if present. |
| `finalize_reserved_job` | `(reservation: QuotaReservation, *, batch_job_id: str, episode_id: str, gcs_output_prefix: str, status: str = "PENDING_COMPILE") -> None` | `BEGIN IMMEDIATE`: atomically replaces provisional `res_<hex>` row with durable `batch_job_id` row in `user_jobs`. |
| `update_user_job_status` | `(batch_job_id: str, *, status: str) -> bool` | Quick `BEGIN IMMEDIATE` update of `user_jobs.status` and `updated_at`. |
| `list_user_jobs` | `(user_id: str, *, limit: int = 20, active_only: bool = False) -> List[Dict[str, Any]]` | Indexed `SELECT` on `(user_id, created_at DESC)` returning `<UserJobSummary>` dicts (omitting `ip_key`). |
| `reserve_anon_ortho_quota` / `refund_rate_limit` | `(ip_key: str) -> QuotaReservation` / `(reservation: QuotaReservation) -> bool` | Atomic `anon_ortho:<ip_key>` (`5 / 24h`, `429 RATE_LIMITED`) + safe window-matched refund on pre-synthesis 5xx. |
| `admin_reset_password` | `(username: str, new_password: str) -> Dict[str, Any]` | Validates password (`8..128`), computes `scrypt` OUTSIDE lock, atomically upserts `'password'` identity for `username_lower` (or `404 USER_NOT_FOUND`) and revokes ALL existing sessions for that user. |
| `backup_database` | `(*, backup_dir: Optional[Path] = None, keep_last: int = 10, gcs_backup_store: Optional[Any] = None, backup_object_prefix: str = "backups/social_auth") -> Dict[str, Any]` | Online `sqlite3.Connection.backup()` to `0600` temp file -> `PRAGMA integrity_check` == `"ok"` -> atomic `os.replace` -> rotate keeping newest `keep_last` -> if `gcs_backup_store` given: calls `gcs_backup_store.verify_bucket_is_private()` FIRST (fail fast on public IAM!) before uploading. |

---

### 3.3 `platodoom/gcs_storage.py` (Edit)

1. **Preserve `normalize_video_metadata(...)` (`L2742-L2781`) strictly 3-key** (`{"creator", "title", "description"}`) to maintain 100% parity with `tests/test_fs033_wipe_and_metadata.py:322`.
2. **Add Sibling Attribution Normalizers:**
   - `normalize_creator_user_id(raw: Any) -> Optional[str]`: returns cleaned string (`<= 64` chars, `[A-Za-z0-9_-]`) or `None`.
   - `normalize_creator_handle(raw: Any) -> str`: strips whitespace & leading `@`, lowercases, validates `^[a-z0-9_]{3,24}$`, else `""`.
3. **Extend `build_social_metadata_doc(...)` (`L2856`) & `write_social_metadata_json(...)` (`L2909`):**
   - Add optional `creator_user_id: Optional[str] = None`, `creator_handle: Optional[str] = None`.
   - In `write_social_metadata_json._mutate(prev)`: preserve existing `prev_dict.get("creator_user_id")` and `prev_dict.get("creator_handle")` whenever omitted from `updates` (preventing status updates like `{"status": "queued"}` from erasing attribution!).
4. **Extend `_build_catalog_entry_from_meta(meta, *, meta_path)` (`L3030`):**
   - Emit `"creator_user_id": normalize_creator_user_id(meta.get("creator_user_id"))` and `"creator_handle": normalize_creator_handle(meta.get("creator_handle"))`.
5. **Extend `package_rendered_video_for_web(...)` (`L3169`):**
   - Add optional `creator_user_id: Optional[str] = None`, `creator_handle: Optional[str] = None`.
   - In `_mutate_meta(prev)`: resolve input if non-empty else preserve `prev_dict.get(...)`; store both in `video_meta.json`, propagate to `social_updates` (`write_social_metadata_json`), and project into `feeds/catalog.json` via `_project_meta_into_catalog`.
6. **Extend `curate_catalog_video(...)` (`L3413`, `action="set_metadata"`):**
   - Add optional `creator_user_id: Any = _MISSING_SENTINEL`, `creator_handle: Any = _MISSING_SENTINEL`.
   - When omitted during Studio `set_metadata`, explicitly preserve existing `prev.get("creator_user_id")` and `prev.get("creator_handle")` across `video_meta.json`, `feeds/catalog.json`, `episode.json`/`swap_job.json`, and `metadata.json`. When explicitly supplied (e.g. `None`/`""`), normalize and propagate.
7. **Add `FilmsGCSStore.verify_bucket_is_private(self, bucket: Optional[str] = None) -> Dict[str, Any]`:**
   - Queries `GET {self.api_base}/b/{b_enc}/iam?optionsRequestedPolicyVersion=3` via `self._gcs_request`.
   - Inspects every IAM binding's `members`; if ANY member (stripped, case-insensitive) is `allUsers` or `allAuthenticatedUsers`, raises `GCSStorageError("PUBLIC_BACKUP_BUCKET_FORBIDDEN", ..., status_code=403)` immediately!
   - Returns `{"ok": True, "bucket": target_bucket, "private": True, "binding_count": len(bindings)}`.

---

### 3.4 `platodoom/gemini_compiler.py` (Edit)

- **`compile_website_custom_scene_submission(...)` (`L840-L925`):**
  - Resolve `eff_creator_uid = normalize_creator_user_id(submission.get("creator_user_id"))` and `eff_creator_handle = normalize_creator_handle(submission.get("creator_handle"))`.
  - Include both in `raw_manifest` AND re-attach `validated_ep["creator_user_id"] = eff_creator_uid` and `validated_ep["creator_handle"] = eff_creator_handle` immediately after `validate_episode_manifest(...)`.
- **`compile_website_swap_submission(...)` (`L1090-L1140`):**
  - Same resolution, inclusion in `raw_manifest`, and re-attachment onto `validated_swap` immediately after `validate_swap_job_manifest(...)`.

---

### 3.5 `platodoom/batch_queue.py` (Edit)

- **`_normalize_and_sync_job_record(raw)` (`L307-L510`):**
  - Hydrate `creator_user_id` (`doc` → `submission_payload`) via `normalize_creator_user_id` and `creator_handle` (`doc` → `submission_payload`) via `normalize_creator_handle`, storing both at top level of the normalized queue record. (Keep `build_job_custom_metadata` compact `< 450 B` untouched.)
- **`enqueue_website_submission_job(...)` (`L1186-L1327`):**
  - Stamp `creator_user_id` and `creator_handle` from `submission_payload` at top level of `record`.
- **`transition_compiled_job_to_queued(...)` (`L1374-L1445`):**
  - **Root-Cause Trap Fix (§2.4):** Immediately after `store.publish_episode_manifest(...)` or `store.publish_swap_job_manifest(...)`, resolve `(eff_uid, eff_handle)` from `compiled_manifest` → `existing` → `existing.get("submission_payload")`.
  - If `(eff_uid is not None or eff_handle != "")` and `(norm_m.get("creator_user_id") != eff_uid or norm_m.get("creator_handle") != eff_handle)`:
    - Stamp `norm_m["creator_user_id"] = eff_uid` and `norm_m["creator_handle"] = eff_handle` and write `gcs.put_json(manifest_path, norm_m)` BEFORE CAS-transitioning the queue ticket to `QUEUED`!
  - Preserve `norm_curr["creator_user_id"] = eff_uid` and `norm_curr["creator_handle"] = eff_handle` inside `_mutate_to_queued`.

---

### 3.6 `platodoom/web_api.py` (Edit)

#### 3.6.1 Config & Cookie/CSRF Helpers
- **`resolve_web_api_config(...)` (`L308`):** Extend returned config dict with:
  - `auth_db_path`: `PLATODOOM_AUTH_DB_PATH` or `resolve_platodoom_home(env) / "social_auth.db"`
  - `avatars_dir`: `PLATODOOM_AVATARS_DIR` or `Path(auth_db_path).parent / "avatars"`
  - `google_client_id`: `PLATODOOM_GOOGLE_CLIENT_ID` (default `""`)
  - `anon_render_limit` (default `1`, env `PLATODOOM_ANON_RENDER_LIMIT`)
  - `anon_render_window_sec` (default `86400`, env `PLATODOOM_ANON_RENDER_WINDOW_SEC`, `0` = lifetime)
  - `anon_ortho_limit` (`5`), `native_register_limit` (`3`), `login_fail_limit` (`10`), `google_auth_limit` (`20`), `user_render_limit` (`10`), `user_max_active_jobs` (`2`), `profile_update_limit` (`10`)
- **`build_session_set_cookie_header(token: Optional[str], *, secure: bool, max_age: int = SESSION_TTL_SEC) -> str`:**
  - Host-only cookie (`pd_session=...; HttpOnly; SameSite=Lax; Path=/api/web/; Max-Age=...` + `; Secure` iff `secure`). **NEVER emits `Domain=`.**
- **`parse_cookie_value(cookie_header: Optional[str], name: str = "pd_session") -> Optional[str]`:**
  - Safe cookie parser resistant to malformed sibling cookies.

#### 3.6.2 `WebApiService` Extensions
- **`__init__(...)`:** Accept optional `auth_store: Optional[SocialAuthStore] = None` and `jwks_fetcher_fn: Optional[Callable] = None`. When `auth_store` is `None`, automatically instantiate `SocialAuthStore(db_path=..., avatars_dir=..., google_client_id=..., quota_config=..., jwks_fetcher_fn=...)` (failing fast on invalid perimeter/perms or missing RS256 deps if `google_client_id` is set).
- **`get_health()`:** Returns `auth_enabled: True`, `google_auth_enabled: bool(...)`, `anon_render_limit: int`, `anon_render_window_sec: int` alongside all existing keys.
- **Auth / Profile / Users / Avatar / Jobs Service Methods:**
  - `register_user(payload, *, ip_key, user_agent) -> Tuple[str, Dict]`
  - `login_user(payload, *, ip_key, user_agent) -> Tuple[str, Dict]`
  - `auth_google(payload, *, ip_key, user_agent) -> Tuple[Optional[str], Dict]`
  - `complete_google_signup(payload, *, ip_key, user_agent) -> Tuple[str, Dict]`
  - `get_auth_me(*, user, ip_key) -> Dict`
  - `logout_user(raw_token) -> Dict`
  - `logout_all_user_sessions(user) -> Dict`
  - `link_google_account(user, payload, *, ip_key) -> Dict`
  - `link_password_account(user, payload) -> Dict`
  - `update_user_profile(user, payload) -> Dict` (explicitly rejects `"username"` key with `400 VALIDATION_ERROR`)
  - `upload_user_avatar(user, *, temp_path, file_size) -> Dict`
  - `get_avatar_bytes(avatar_id) -> Tuple[bytes, str]`
  - `get_public_user_profile(handle) -> Dict`
  - `get_user_jobs(user, *, limit=20) -> Dict` (hydrates active `user_jobs` rows via `self.get_job_status(...)` and writes terminal status updates back to SQLite)
  - `_reconcile_user_active_jobs(user_id) -> None` (called outside DB locks when SQLite active jobs `>= max_active_jobs` before reserving a new render slot)
- **Quota & Attribution Integration on Existing Methods:**
  - `create_ortho_preview(*, temp_path, filename, pose="standing_neutral", user=None, ip_key=None)`
  - `submit_custom_scene(payload, *, user=None, ip_key=None)` (preserves `http_status=200` on inline `QUEUED` / `202` on deferred `PENDING_COMPILE`)
  - `submit_character_swap(payload, *, user=None, ip_key=None)` (same)

#### 3.6.3 `WebApiHTTPHandler` Complete Route Table & Methods
- Extend `_send_json(..., set_cookie: Optional[str] = None, extra_headers: Optional[Sequence[Tuple[str, str]]] = None)`
- Extend `_handle_exception` to handle `SocialAuthError` cleanly AND emit `Retry-After` header on `429` responses with `details.retry_after_sec > 0`.
- Add `do_PATCH()` and `do_DELETE()` alongside extended `do_GET()` and `do_POST()`.
- Full route coverage (every FS-039 §7 route):
  - `GET`: `/api/web/health`, `/api/web/channels`, `/api/web/library`, `/api/web/ortho/preview/<id>`, `/api/web/jobs/<id>`, `/api/web/auth/me`, `/api/web/profile/jobs`, `/api/web/users/<handle>`, `/api/web/avatars/<avatar_id>` (with or without `.webp`)
  - `POST`: `/api/web/auth/register` (`201`), `/api/web/auth/login` (`200`), `/api/web/auth/google` (`200`), `/api/web/auth/google/complete` (`201`), `/api/web/auth/logout` (`200`), `/api/web/auth/logout-all` (`200`), `/api/web/auth/link/google` (`200`), `/api/web/auth/link/password` (`200`), `/api/web/profile/avatar` (`200`, maps 413 `FILE_TOO_LARGE` -> `413 PAYLOAD_TOO_LARGE`), `/api/web/ortho/{preview,approve,cancel}`, `/api/web/upload/video`, `/api/web/submit/scene`, `/api/submissions/scene`, `/api/web/submit/swap`
  - `PATCH`: `/api/web/profile` (`200`)
  - `DELETE`: CORS + CSRF checked, structured JSON `404 ROUTE_NOT_FOUND`
- **`WebApiHTTPServer.server_close()`:** Close `self.service.auth_store.close()` alongside `ortho_store.close()`.
- **CLI (`build_web_api_arg_parser` & `run_web_api_cli`):**
  - Add `--auth-db <path>`, `--google-client-id <id>`, `--reset-password <username>` (reads `PLATODOOM_RESET_PASSWORD` or prompts via `getpass.getpass`), `--backup-auth-db`, and `--backup-gcs-bucket <bucket>`.

---

### 3.7 `server/__init__.py`, `server/app.py` & `server/cloudflare_tunnel.py` (Minimal Clean Updates)
- `server/__init__.py` & `server/app.py`: Re-export `SocialAuthConfigError`, `SocialAuthError`, `SocialAuthStore`, `build_session_set_cookie_header` cleanly alongside existing exports.
- `server/cloudflare_tunnel.py`: Add strictly optional backwards-compatible keyword args (`auth_db_path=None`, `google_client_id=None`, `anon_render_window_sec=None`) to `build_launchd_plists(...)` passing `PLATODOOM_AUTH_DB_PATH` / `PLATODOOM_GOOGLE_CLIENT_ID` / `PLATODOOM_ANON_RENDER_WINDOW_SEC` into `com.platodoom.web-api.plist` when explicitly provided (zero change to existing plist bytes when omitted).

---

### 3.8 `{FIFO Batch Notebook}` Metadata/Catalog Projection Edits ONLY
- **`notebooks/MiniMax_H3_Episode_Batch.ipynb`** (Cell 1 `L1399-L1678` & Cell 5 `L1221-L1238`)
- **`notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`** (Cell 1 `L1399-L1678` & Cell 5 `L704-L720`)
- Exact targeted changes (zero edits to ComfyUI/FFmpeg/rendering logic):
  1. Add `creator_user_id: str | None = None` and `creator_handle: str | None = None` kwargs to `package_and_publish_web_delivery(...)`.
  2. Normalize both cleanly inside Cell 1 and write `"creator_user_id"` & `"creator_handle"` into `video_meta.json` (`_mutate_meta`, preserving existing values if omitted on re-package), `metadata.json` (`_mutate_social_meta`), and `feeds/catalog.json` (`cat_entry`).
  3. In Cell 5 of each notebook, resolve from `episode_doc`/`swap_manifest` → `job_doc` → `job_doc.get("submission_payload")` and pass both kwargs into `package_and_publish_web_delivery(...)`.
  4. Verify both `.ipynb` files parse as valid JSON and every code cell passes `ast.parse`.

---

### 3.9 Verification & Regression Compatibility Plan

#### 3.9.1 New Comprehensive Test Suite: `tests/test_fs039_part2_auth_quotas_and_attribution.py`
Must run cleanly on `/opt/anaconda3/bin/python` (which has `PyJWT` + `cryptography` + `Pillow` + `sqlite3`) against a **REAL SQLite WAL DB** (`0600`), **REAL `WebApiHTTPServer`**, **REAL local JWKS HTTP server + real RSA-2048 keypairs**, and **REAL instrumented GCS HTTP server**:
1. **Perimeter, Permissions & Startup Fail-Fast:** `0700` dir, `0600` `.db`/`-wal`/`-shm`, `PRAGMA journal_mode == "wal"`, `PRAGMA foreign_keys == 1`, all 7 tables + indexes exist; refusal of `<tmp>/web/social_auth.db`; fail-fast when `PLATODOOM_GOOGLE_CLIENT_ID` is set and `jwt` import is absent; `GET /api/web/health` emits `auth_enabled: true`, `google_auth_enabled`, `anon_render_limit`, `anon_render_window_sec`.
2. **20-Thread Anonymous Concurrency Cap & Rollback (`E1`, `E2`, `E3`):**
   - `20`-thread `ThreadPoolExecutor` firing parallel anonymous `POST /api/web/submit/scene` with the same `CF-Connecting-IP` in deferred compile mode → strictly **`1` `HTTP 202`** and **`19` `HTTP 429 ANONYMOUS_QUOTA_EXCEEDED`** (with `Retry-After` header) and `0` SQLite lock errors.
   - Repeat in inline compile mode → strictly **`1` `HTTP 200`** and **`19` `HTTP 429 ANONYMOUS_QUOTA_EXCEEDED`**.
   - `400` validation failure consumes `0` quota; forced pre-enqueue GCS `503` atomically refunds the anonymous slot so the next valid request succeeds; `FatalGeminiAuthOrBillingError` also refunds the slot.
   - IPv6 `/64` normalization (`2001:db8:abcd:12::1` vs `2001:db8:abcd:12::beef`) blocks rotated host IDs with `429 ANONYMOUS_QUOTA_EXCEEDED`.
   - Lifetime window mode (`PLATODOOM_ANON_RENDER_WINDOW_SEC=0`) enforces permanent cap (`retry_after_sec == 0`).
   - Anonymous ortho preview cap (`5 / 24h`) allows 5 and blocks 6th with `429 RATE_LIMITED`.
3. **Native Auth, Timing Parity, Brute-Force & Account Caps (`E4`, `E6`, `E7`):**
   - Register `@TestUser` → `201`, canonical `testuser`; duplicate `TESTUSER` → `409 USERNAME_TAKEN`; reserved handles (`admin`, `platodoom`, `me`, `anonymous`) → `400 RESERVED_USERNAME`; `___` or whitespace → `400 INVALID_USERNAME`; 7-char or 129-char password → `400 WEAK_PASSWORD`; 4th signup from same IP in 24h → `429 REGISTRATION_RATE_LIMITED`.
   - Wrong password AND non-existent username return byte-for-byte identical `401 INVALID_CREDENTIALS` (`"Invalid username or password."`) and both execute `scrypt`; 11th failed login hits `429 LOGIN_RATE_LIMITED`.
   - Authenticated user active-job cap (`<= 2` concurrent active jobs, including 10-thread parallel race -> strictly `2` accepted and `8` `429 USER_ACTIVE_JOB_LIMIT`!), GCS completion reconciliation freeing an active slot, and `10 / 24h` daily cap (`429 USER_QUOTA_EXCEEDED`).
   - Operator `--reset-password` CLI resets password and immediately revokes all existing sessions.
4. **Google RS256 / JWKS Cryptographic Auth & Linking (`E8`, `E9`):**
   - Local HTTP JWKS server serving RSA keypair #1 (`kid="k1"`): valid signed ID token for new `sub` → `200 needs_username` (`suggested_username`) → `POST /api/web/auth/google/complete` → `201` + `pd_session` cookie; returning `sub` (even with changed `email` claim!) → instant `200 authenticated`.
   - Key rotation to RSA keypair #2 (`kid="k2"`) triggers ONE automatic JWKS refresh and succeeds.
   - Tampered signature, expired `exp`, future `iat`, wrong `aud`, wrong `iss`, `"alg": "none"`, and unknown `kid` after refresh all fail fast with `401 INVALID_GOOGLE_TOKEN`.
   - `link/google` (`409 IDENTITY_ALREADY_LINKED` on duplicate `sub`) and `link/password` (`409 PASSWORD_ALREADY_SET` on duplicate).
5. **Host-Only Cookies, Throttled `last_seen_at`, CSRF & Logout (`E10`, `E11`):**
   - `Set-Cookie` has `HttpOnly`, `SameSite=Lax`, `Path=/api/web/`, `Max-Age=2592000`, `Secure` under `X-Forwarded-Proto: https` (omitted on plain loopback HTTP), and **ZERO `Domain=` attribute**.
   - Hot-path `GET /api/web/auth/me` does not rewrite `last_seen_at` when `< 1 h` old.
   - Cookie-bearing `POST` / `PATCH` without `Origin` → `403 CSRF_ORIGIN_REQUIRED`; wrong `Content-Type: text/plain` → `403 CSRF_CONTENT_TYPE_REQUIRED`; avatar upload without `X-Platodoom-Request` → `403 CSRF_HEADER_REQUIRED`.
   - `logout` revokes single session; `logout-all` revokes all sessions (`revoked_count >= 2`) so subsequent `/auth/me` returns `authenticated: false`.
6. **Profile, Strict Data Minimization, Avatar Sanitization & Online Backup (`E12`, `E14`):**
   - `PATCH /api/web/profile` updates `display_name`/`bio` and rejects `username` change.
   - `GET /api/web/users/<handle>` returns EXACT 7 `<PublicUser>` keys (0 `providers`, 0 `email_private`, 0 `password_hash`, 0 `ip_key`).
   - `POST /api/web/profile/avatar` strips EXIF/GPS from a real EXIF-tagged JPEG, resizes to `<= 256x256` WebP (`0600`), serves via `GET /api/web/avatars/<id>.webp` with `X-Content-Type-Options: nosniff`, blocks `../` path traversal (`404`), rejects SVG/HTML (`400 INVALID_IMAGE`), and rejects `> 5 MiB` (`413 PAYLOAD_TOO_LARGE`).
   - `backup_database()` creates `0600` consistent SQLite snapshot passing `PRAGMA integrity_check` while concurrent writes occur; refuses upload to a public-IAM (`allUsers`) GCS bucket (`403 PUBLIC_BACKUP_BUCKET_FORBIDDEN`) and succeeds to a private-IAM GCS bucket.
7. **End-to-End 6-Hop Attribution & Zero PII in Public GCS (`E5`):**
   - Authenticated `+ Create` scene & swap submissions ignore forged client `creator`/`creator_handle`, stamp server `creator_user_id` & `creator_handle` across queue ticket, `metadata.json`, compiled `episode.json`/`swap_job.json`, `video_meta.json`, and `feeds/catalog.json`; anonymous submissions force `creator=""`, `creator_handle=""`, `creator_user_id=None`.
   - `curate_catalog_video(action="set_metadata")` preserves verified `creator_user_id` & `creator_handle`.
   - Extract and execute `package_and_publish_web_delivery` directly from BOTH edited `.ipynb` notebooks (confirming JSON + `ast.parse` validity AND lossless `creator_user_id`/`creator_handle` projection into `video_meta.json`, `metadata.json`, `feeds/catalog.json`).
   - Assert ZERO auth/PII keys (`password_hash`, `email_private`, `token_hash`, `ip_key`, `google_sub`) appear anywhere in the public GCS object store!

#### 3.9.2 Minimal Surgical Legacy Test Alignments (`codebase-map.md §4.2`)
1. `tests/test_fs039_part1_domain_cors_and_tunnel.py:181`: Update `assertIs(health["auth_enabled"], False)` → `assertIs(health["auth_enabled"], True)` and assert `anon_render_limit` & `anon_render_window_sec` exist.
2. `tests/test_fs035_social_full_parity.py:501-615`: Register/authenticate `@PS2Creator` via `/api/web/auth/register` and send `Cookie: pd_session=...` + `Origin: https://luisp1028.github.io` on both the scene and swap submissions (preserving `meta_doc["creator"] == "PS2Creator"` with verified attribution!); pass distinct `ip_key` on `svc_fatal` / `svc_trans` direct calls (`L595`, `L611`).
3. `tests/test_web_api.py:788, 896, 911`: Pass distinct `CF-Connecting-IP` headers (`198.51.100.11`, `.12`, `.13`) on the 3 anonymous submissions in `test_06` & `test_07` so production's strict `1`-render guest cap stays unweakened.
4. `tests/test_fs036_long_clips_keyframes_chaining.py:862-903`: Pass distinct `CF-Connecting-IP` headers (`203.0.113.1`, `203.0.113.2`) per route iteration.

---

## 4. Module Dependency Graph & Implementation Execution DAG

### 4.1 Acyclic Module Dependency Graph

```mermaid
flowchart LR
    REQ["requirements.txt<br/>(PyJWT, cryptography)"]
    CFG["platodoom/config.py<br/>(existing, read-only)"]
    AUTH["platodoom/social_auth.py<br/>[NEW leaf module]"]
    GCS["platodoom/gcs_storage.py"]
    COMP["platodoom/gemini_compiler.py"]
    BQ["platodoom/batch_queue.py"]
    API["platodoom/web_api.py"]
    SRV["server/__init__.py<br/>server/app.py<br/>server/cloudflare_tunnel.py"]
    NBS["notebooks/MiniMax_H3_Episode_Batch.ipynb<br/>notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"]
    TESTS["tests/test_fs039_part2_*.py<br/>+ 4 aligned legacy suites"]

    CFG --> AUTH
    REQ -.-> AUTH
    GCS --> COMP
    GCS --> BQ
    AUTH --> API
    GCS --> API
    COMP --> API
    BQ --> API
    API --> SRV
    GCS -.->|schema contract| NBS
    API --> TESTS
    AUTH --> TESTS
    GCS --> TESTS
    BQ --> TESTS
    NBS --> TESTS
```

### 4.2 Stage 3 Execution DAG (Sequential Waves vs Parallel Paths)

```mermaid
flowchart TD
    W1A["Wave 1A (Parallel):<br/>Edit requirements.txt"]
    W1B["Wave 1B (Parallel):<br/>Create platodoom/social_auth.py<br/>(SQLite WAL, scrypt, JWKS, sessions, quotas, avatars, backup)"]
    W1C["Wave 1C (Parallel):<br/>Edit platodoom/gcs_storage.py<br/>(creator_user_id/handle normalizers, packaging, curation, verify_bucket_is_private)"]

    W2A["Wave 2A (Parallel):<br/>Edit platodoom/gemini_compiler.py<br/>(re-attach creator_user_id/handle post-validate)"]
    W2B["Wave 2B (Parallel):<br/>Edit platodoom/batch_queue.py<br/>(preserve top-level attribution + post-publish manifest re-persist)"]
    W2C["Wave 2C (Parallel):<br/>Edit both Colab batch notebooks<br/>(Cell 1 package_and_publish_web_delivery + Cell 5 call sites)"]

    W3["Wave 3 (Sequential Join):<br/>Edit platodoom/web_api.py<br/>(config, cookies, CSRF, all §7 routes, quota+rollback, attribution, CLI flags)"]

    W4["Wave 4 (Sequential):<br/>Edit server/__init__.py, server/app.py,<br/>server/cloudflare_tunnel.py"]

    W5A["Wave 5A (Parallel):<br/>Create tests/test_fs039_part2_auth_quotas_and_attribution.py"]
    W5B["Wave 5B (Parallel):<br/>Align 4 legacy test suites (§3.9.2)"]

    W6["Wave 6 (Mandatory Live Runtime Verification Gate):<br/>1. Notebook JSON + ast.parse check<br/>2. Run test_fs039_part2_auth_quotas_and_attribution.py via /opt/anaconda3/bin/python<br/>3. Run full 5-suite regression pack (Part 1, web_api, fs033, fs035, fs036)<br/>4. Verify zero edits to web/ or out-of-scope modules via git diff --stat"]

    W1A --> W3
    W1B --> W3
    W1C --> W2A
    W1C --> W2B
    W1C --> W2C
    W1C --> W3
    W2A --> W3
    W2B --> W3
    W3 --> W4
    W4 --> W5A
    W4 --> W5B
    W2C --> W5A
    W5A --> W6
    W5B --> W6
```

### 4.3 Mandatory Verification Commands (Wave 6 Gate)
`architecture-implementer` MUST run and pass ALL of the following against live runtime reality before completing:

```bash
# 1. Verify both edited notebooks parse cleanly as JSON and every code cell passes ast.parse
/opt/anaconda3/bin/python -c '
import ast, json
for p in ("notebooks/MiniMax_H3_Episode_Batch.ipynb", "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"):
    nb = json.load(open(p, encoding="utf-8"))
    for idx, cell in enumerate(nb["cells"]):
        if cell.get("cell_type") == "code":
            lines = [ln for ln in "".join(cell.get("source", [])).splitlines() if not ln.lstrip().startswith(("!", "%"))]
            ast.parse("\n".join(lines), filename=f"{p}:cell_{idx}")
print("NOTEBOOK_AST_OK")
'

# 2. Run new FS-039 Part 2 comprehensive test suite + all 5 mandated regression suites
/opt/anaconda3/bin/python -m unittest -v \
  tests/test_fs039_part2_auth_quotas_and_attribution.py \
  tests/test_fs039_part1_domain_cors_and_tunnel.py \
  tests/test_web_api.py \
  tests/test_fs033_wipe_and_metadata.py \
  tests/test_fs035_social_full_parity.py \
  tests/test_fs036_long_clips_keyframes_chaining.py

# 3. Verify strict Part 2 scope compliance (zero edits under web/ or out-of-scope modules)
git status --short && git diff --stat
```

