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
