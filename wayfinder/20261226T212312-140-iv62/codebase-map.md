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
