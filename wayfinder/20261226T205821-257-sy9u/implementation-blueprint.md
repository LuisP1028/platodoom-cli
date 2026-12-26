# Implementation Blueprint (Auto-Bridged Stage 2 for FS-039 Part 1 Run `20261226T205821-257-sy9u`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_039.md`
- Refined Specification & Codebase Map: `wayfinder/20261226T205821-257-sy9u/refined-specification.md`, `wayfinder/20261226T205821-257-sy9u/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261226T205821-257-sy9u/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-039 Part 1 of 3 (`PLATODOOM WORLD` Subdomain, Branding, Credentialed Strict HTTPS CORS, `CF-Connecting-IP` & Named Cloudflare Tunnel)

**Run ID:** `20261226T205821-257-sy9u`  
**Branch:** `agent/architecture-planner-20261226T205821-257-sy9u`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; single-owner Stage 3 handoff to `architecture-implementer`)  
**Upstream Inputs:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T205821-257-sy9u/wayfinder/20261226T205821-257-sy9u/refined-specification.md) (Part 1 Governance + `functional_specification_039.md` §2, §4.3, §5.1, §11.1)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T205821-257-sy9u/wayfinder/20261226T205821-257-sy9u/codebase-map.md)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261226T205821-257-sy9u/LANGUAGE.md)

**Authoritative Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`.

---

## 1. Scope Governance, Non-Negotiable Invariants & Verified Toolchain Baseline

### 1.1 Strict Part 1 Scope Boundary
This architecture covers **FS-039 Part 1 of 3 ONLY**. All Stage 3 edits are owned exclusively by `architecture-implementer` in a single worktree (zero merge collisions).

| Classification | Exact Files | Architectural Purpose |
|---|---|---|
| **IN SCOPE (Edit)** | `platodoom/web_api.py` | Strict HTTPS credentialed CORS (`https://world.platodoom.com` + `https://*.github.io`), loopback-only bind enforcement, authoritative `CF-Connecting-IP` extraction & IPv6 `/64` normalization, truthful Part 1 `get_health()` auth capability flags, CLI docs. |
| **IN SCOPE (Edit)** | `server/__init__.py`, `server/app.py` | Keep thin package re-export surface synchronized with new public constants/helpers in `platodoom/web_api.py`. |
| **IN SCOPE (Edit)** | `server/cloudflare_tunnel.py` | Named persistent Cloudflare Tunnel (`api.platodoom.com`) ingress YAML builder, `--tunnel-config` support, strict loopback validation, default `https://world.platodoom.com` CORS origins in `launchd` plist generation. |
| **IN SCOPE (Edit)** | `server/README.md` | Complete **PLATODOOM WORLD** Phase 1 DNS-first cutover, DNS-only (grey cloud) GitHub Pages TLS warning, named tunnel `api.platodoom.com`, `launchd` setup, GitHub Actions variables, and §11.1 live verification runbook. |
| **IN SCOPE (Edit)** | `web/index.html` | `<title>PLATODOOM WORLD</title>`, aligned `<meta name="description">` & accessible labels, new non-secret `<meta name="platodoom-google-client-id" content="" />`, preserving `<meta name="platodoom-gcs-bucket" content="platodoom-films" />` and all existing DOM IDs & 3-tab dock. |
| **IN SCOPE (Edit)** | `web/config.js` | Add `googleClientId` resolution with strict precedence (`?googleClientId` → `window.__PLATODOOM_PUBLIC_CONFIG__.googleClientId` → `<meta name="platodoom-google-client-id">` → `""`) and Node-safe `window.location` guards. |
| **IN SCOPE (Edit)** | `web/js/api-client.js` | Same-site credentialed fetch defaults (`credentials: 'include'`) and `'X-Platodoom-Request': '1'` header on API calls for Part 2 cookie/CSRF compatibility. |
| **IN SCOPE (Edit)** | `.github/workflows/deploy-web.yml` | Optional `google_client_id` dispatch input + `vars.PLATODOOM_GOOGLE_CLIENT_ID` fail-fast `<meta>` injection + `GOCSPX-[0-9A-Za-z\-_]{16,}` zero-secret audit rule. |
| **IN SCOPE (Create)** | `tests/test_fs039_part1_domain_cors_and_tunnel.py` | Comprehensive Part 1 live runtime, loopback TCP CORS, IP anti-spoof, Node ESM, workflow audit script (including negative `GOCSPX-` failure), and `launchd`/ingress verification suite. |
| **STRICTLY OUT OF SCOPE (DO NOT TOUCH)** | `platodoom/social_auth.py` (do not create), SQLite DBs, `/api/web/auth/*`, `/api/web/profile*`, `/api/web/users/*`, `/api/web/avatars/*`, rate-limit enforcement, `platodoom/gcs_storage.py`, `platodoom/gemini_compiler.py`, `notebooks/*.ipynb`, `web/css/*`, `web/js/app.js`, `web/js/player.js`, `web/js/create-deck.js`, `web/js/gcs-feed.js`, `requirements.txt`, `platodoom/films.py`, `platodoom/cli.py`, `platodoom/afk/`, `platodoom/rsi/`, GCS bucket names / `platodoomsocial/` prefixes, `.sandcastle/*`. | Deferred to FS-039 Part 2 (SQLite WAL Auth, Quotas & Attribution) and Part 3 (4-Tab `PROFILE` UI & `?u=<handle>` Public Profiles), or wholly outside FS-039. |

### 1.2 Empirically Verified Local Runtime & Toolchain Baseline
- **Python Test Runtime (CRITICAL):** Use `PYTHONPATH=. /opt/anaconda3/bin/python` (Python 3.12 with `PIL`, `numpy`, `scipy` installed; auto-selected by `server/cloudflare_tunnel.py:_resolve_preferred_python_bin()`). Do **not** use `/opt/homebrew/bin/python3` (lacks `PIL`/`numpy`/`scipy`, causing false-negative HTTP 500 in `tests/test_web_api.py:test_04`).
- **Node.js Runtime:** `/opt/homebrew/bin/node` (`v24.9.0`) — supports `node --check` and native ESM `import` verification of `web/config.js` and `web/js/api-client.js`.
- **Cloudflare Tunnel CLI:** `/opt/homebrew/bin/cloudflared` (`2026.10.5`) — empirically verified syntax: `cloudflared tunnel [tunnel command options] run [subcommand options] [TUNNEL]`, where `--config <path>` and `--no-autoupdate` are `tunnel` command options placed **before** `run`.

---

## 2. System Architecture, End-to-End Dataflow & Security Boundaries

### 2.1 Four-Plane Architecture & Request/Deployment Dataflow

```mermaid
flowchart LR
  subgraph P1["Plane 1: CI/CD Static Deploy (GitHub Actions -> GitHub Pages)"]
    GHA["deploy-web.yml"] -->|"1. Fail-fast meta inject (bucket, api, googleClientId)"| IDX["web/index.html"]
    IDX -->|"2. Zero-secret audit (AIza, PEM, SA JSON, Bearer, GOCSPX-)"| AUDIT{"Secret Audit Gate"}
    AUDIT -->|"PASS"| PAGES["GitHub Pages: https://world.platodoom.com"]
    AUDIT -->|"FAIL (exit 1)"| ABORT["Abort Deploy"]
    OLD["https://luisp1028.github.io/platodoom-cli/"] -->|"301 Preserve Query"| PAGES
  end

  subgraph P2["Plane 2: Browser Runtime (world.platodoom.com)"]
    PAGES --> CFG["web/config.js: resolvePublicConfig()"]
    CFG -->|"Direct GCS read (0 API calls)"| GCS["gs://platodoom-films (allUsers Viewer, CORS *)"]
    CFG -->|"credentials: include + X-Platodoom-Request: 1"| API_CL["web/js/api-client.js: createApiClient()"]
  end

  subgraph P3["Plane 3: Cloudflare Edge & Persistent Named Tunnel"]
    API_CL -->|"HTTPS Same-Site (world.platodoom.com -> api.platodoom.com)"| CFEDGE["Cloudflare Edge (Proxied CNAME api -> tunnel-uuid.cfargotunnel.com)"]
    CFEDGE -->|"Injects unforgeable CF-Connecting-IP"| CFD["cloudflared daemon (com.platodoom.cloudflared.plist)"]
    CFD -->|"Loopback HTTP only"| LOOP["http://127.0.0.1:8787"]
  end

  subgraph P4["Plane 4: SSH Server Mac Web API (platodoom/web_api.py)"]
    LOOP --> SRV["WebApiHTTPServer (Loopback-Enforced ThreadingHTTPServer)"]
    SRV --> CORS["1. _verify_cors_origin() -> strict HTTPS allowlist"]
    CORS -->|"Disallowed / http:// non-local / *"| R403["HTTP 403 ORIGIN_NOT_ALLOWED (0 ACAO/ACAC)"]
    CORS -->|"Exact validated_origin"| IPEX["2. _get_client_ip() / _get_client_ip_key() (Loopback CF-Connecting-IP + IPv6 /64)"]
    IPEX --> HDR["3. _write_cors_and_security_headers() (exact ACAO + ACAC: true + Vary: Origin)"]
    HDR --> SVC["4. WebApiService -> GCS / Ortho Stage / Gemini Compiler"]
  end
```

### 2.2 First-Principles Security, Isolation & Operational Analysis
1. **Strict `SkateAlley` (`https://platodoom.com`) Isolation:**
   - Apex `platodoom.com` remains owned by `LuisP1028/SkateAlley` (`A` records untouched, zero downtime).
   - `https://platodoom.com` is **excluded** from `DEFAULT_ALLOWED_CORS_ORIGINS` (`("https://world.platodoom.com", "https://*.github.io")`), so cross-origin credentialed requests from the apex portfolio fail fast with `HTTP 403 ORIGIN_NOT_ALLOWED`.
   - Part 2's `pd_session` cookie will be host-only on `api.platodoom.com` (no `Domain=.platodoom.com`), and Part 1's `credentials: 'include'` + exact non-wildcard `Access-Control-Allow-Origin` + `Access-Control-Allow-Credentials: true` sets the exact browser transport contract required for Safari / iOS Safari ITP same-site cookies across `world.platodoom.com` ↔ `api.platodoom.com`.
2. **Loopback-Only Bind + Anti-Spoof `CF-Connecting-IP` Coupling:**
   - If the Web API ever bound to `0.0.0.0` or a LAN/WAN interface, external callers could bypass Cloudflare Edge and forge `CF-Connecting-IP`.
   - Therefore `is_loopback_host()` is enforced fail-fast at **all three entry layers**: `resolve_web_api_config()`, `WebApiHTTPServer.__init__()`, and `server/cloudflare_tunnel.py:build_launchd_plists()` / `build_cloudflared_ingress_config()`.
   - `extract_client_ip()` trusts `CF-Connecting-IP` **strictly** when the peer socket is loopback (`is_loopback == True`) AND exactly one single valid IP header value exists; it **never** reads `X-Forwarded-For`. IPv4-mapped IPv6 addresses (`::ffff:a.b.c.d`) are unwrapped to IPv4 before both loopback checks and `/64` normalization so dual-stack sockets cannot create split rate-limit buckets.
3. **Direct GCS Offline Resilience & Zero Secret Exposure:**
   - `web/js/gcs-feed.js` is untouched; feed/channel streaming hits `https://storage.googleapis.com/platodoom-films/...` directly without `credentials: 'include'` (which would violate GCS's wildcard `Access-Control-Allow-Origin: *`) and with `0` SSH Server Mac roundtrips.
   - Static bundle delta is `< 500 bytes` (`~604 KB` total vs `<= 1.5 MiB` budget).
   - `deploy-web.yml` enforces a mandatory zero-secret gate covering `AIza...`, PEM keys, GCP service account JSON, Bearer tokens, and Google OAuth client secrets (`GOCSPX-[0-9A-Za-z\-_]{16,}`).
4. **Truthful Part 1 Health Schema (Fail-Fast Rule Compliance):**
   - `functional_specification_039.md` §11.1 #1 anticipates `"auth_enabled": true` once Phase 2 lands, but Part 1 strictly defers `platodoom/social_auth.py` and `/api/web/auth/*` routes to Part 2.
   - Per `RULE[user_global]` (*Fail Fast, Never Mask Failures*), `WebApiService.get_health()` MUST NOT hardcode `"auth_enabled": True` while auth routes do not exist. Instead, it computes `"auth_enabled": bool(getattr(self, "auth_store", None))` (`False` in Part 1, automatically `True` in Part 2) and `"google_auth_enabled": bool(getattr(self, "auth_store", None) and self._runtime_cfg.get("google_client_id"))` (`False` in Part 1).
5. **Preflight & Latency Budget Analysis:**
   - Adding `'X-Platodoom-Request': '1'` on `web/js/api-client.js` calls ensures every JSON and `FormData` API request triggers CORS validation and defeats simple cross-site `<form>` CSRF. Because `Access-Control-Max-Age: 3600` caches preflights for 1 hour per URL and `FEED`/`CHANNELS` never call `api-client.js`, feed boot latency remains unaffected (`0` API roundtrips) and server-side CORS + IP extraction stays `< 0.1 ms` CPU (`O(k)` with `k=2` rules, well within `p95 <= 30 ms`).

---

## 3. Discrete Modules, Function Responsibilities & Exact Data Contracts

### Module 1: `platodoom/web_api.py`
**New Stdlib Import:** `import ipaddress` (stdlib only; zero new third-party dependencies).

#### 1.1 Public Constants
| Constant | Exact Value | Purpose |
|---|---|---|
| `DEFAULT_PRODUCTION_WEB_ORIGIN` | `"https://world.platodoom.com"` | Canonical production frontend origin for **PLATODOOM WORLD**. |
| `DEFAULT_API_PUBLIC_HOSTNAME` | `"api.platodoom.com"` | Canonical public hostname routed by the named Cloudflare Tunnel. |
| `DEFAULT_ALLOWED_CORS_ORIGINS` | `(DEFAULT_PRODUCTION_WEB_ORIGIN, "https://*.github.io")` | Default CORS allowlist preserving legacy GitHub Pages continuity alongside `world.platodoom.com`. |
| `ALLOWED_CORS_METHODS` | `"GET, POST, PATCH, DELETE, OPTIONS"` | Exact `Access-Control-Allow-Methods` value for credentialed CORS. |
| `ALLOWED_CORS_HEADERS` | `"Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request"` | Exact `Access-Control-Allow-Headers` value including Part 1/Part 2 CSRF header. |

#### 1.2 Tightened Origin Regexes
- `_GITHUB_PAGES_ORIGIN_RE = re.compile(r"^https://[a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?\.github\.io$")` *(unchanged)*
- `_LOCAL_DEV_ORIGIN_RE = re.compile(r"^https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?$")` *(unchanged)*
- `_LOCAL_DEV_ORIGIN_RULE_RE = re.compile(r"^https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::(?:\*|\d{1,5}))?$")` *(new — accepts loopback dev config rules like `http://127.0.0.1:*` in `resolve_web_api_config`)*
- `_EXPLICIT_ORIGIN_RE = re.compile(r"^https://[a-z0-9.-]+(?::\d{1,5})?$")` *(tightened from `https?://` to strict `https://` — rejects all non-localhost HTTP origins even if misconfigured)*

#### 1.3 Functions & Class Methods
| Symbol | Signature | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `_parse_canonical_ip` | `_parse_canonical_ip(raw_ip: Optional[str]) -> Optional[ipaddress.IPv4Address \| ipaddress.IPv6Address]` | Strips whitespace; immediately returns `None` if empty or contains any of `,`, `/`, `%`, whitespace, or brackets; parses with `ipaddress.ip_address`; unwraps `addr.ipv4_mapped` when present on `IPv6Address`; returns canonical `IPv4Address` or `IPv6Address` (or `None` on invalid input). |
| `is_loopback_host` | `is_loopback_host(host: Optional[str]) -> bool` | Lowercases & strips `host`. Returns `True` for `"localhost"`; otherwise strips optional single `[...]` wrapper and checks `_parse_canonical_ip(s)` has `.is_loopback == True`. Returns `False` for `"0.0.0.0"`, `"::"`, `""`, LAN/WAN IPs, and non-localhost hostnames. |
| `_extract_single_header` | `_extract_single_header(headers: Optional[Mapping[str, Any]], header_name: str) -> Optional[str]` | Case-insensitively extracts `header_name` from `http.client.HTTPMessage` (using `get_all` when present) or any Python `Mapping`. Returns the stripped value **only if exactly 1 non-empty value exists**; returns `None` if absent or duplicated (blocks duplicate-header smuggling). |
| `extract_client_ip` | `extract_client_ip(remote_addr: Optional[str], headers: Optional[Mapping[str, Any]] = None) -> str` | Parses `remote_addr` via `_parse_canonical_ip`; fails fast with `ValueError` if invalid. If `peer.is_loopback` is `True` and `headers` contains a single valid `CF-Connecting-IP` parsed cleanly by `_parse_canonical_ip`, returns `str(cf_ip)`. Otherwise returns `str(peer)`. **NEVER** reads `X-Forwarded-For`. |
| `normalize_ip_key` | `normalize_ip_key(ip_str: str) -> str` | Parses `ip_str` via `_parse_canonical_ip`; fails fast with `ValueError` if invalid. For `IPv4Address`: returns canonical dotted-quad `str(addr)`. For `IPv6Address`: returns canonical RFC 5952 `/64` prefix `str(ipaddress.IPv6Network((addr, 64), strict=False))` (e.g., `"2001:db8:abcd:12::/64"`). |
| `resolve_client_ip_key` | `resolve_client_ip_key(remote_addr: Optional[str], headers: Optional[Mapping[str, Any]] = None) -> str` | Composes `normalize_ip_key(extract_client_ip(remote_addr, headers))`. Ready for Part 2 SQLite `rate_limits` and `sessions.ip_key`. |
| `_normalize_origin_token` | `_normalize_origin_token(raw_origin: str) -> str` | Strips whitespace and trailing `/`; rejects embedded whitespace (`any(ch.isspace() for ch in cleaned)`), non-`http`/`https` schemes, missing `netloc`, non-empty `path`/`query`/`fragment`, or `@` in `netloc`; returns lowercase `f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"` or `""`. |
| `resolve_web_api_config` | `resolve_web_api_config(env=None, host=None, port=None, bucket=None, allowed_origins=None) -> Dict[str, Any]` | **1.** Validates `is_loopback_host(resolved_host)`; fails fast with `WebApiValidationError("NON_LOOPBACK_BIND_HOST", ..., status_code=400)` if non-loopback (e.g. `0.0.0.0`).<br>**2.** Resolves `raw_origins`: explicit `allowed_origins` arg → `PLATODOOM_WEB_API_CORS_ORIGINS` CSV env var → default `[env.get("PLATODOOM_PUBLIC_WEB_ORIGIN") or DEFAULT_PRODUCTION_WEB_ORIGIN, "https://*.github.io"]`.<br>**3.** Validates each origin rule fail-fast: rejects `"*"` (`INVALID_CORS_ORIGIN`, 400); accepts `"https://*.github.io"`; accepts `_LOCAL_DEV_ORIGIN_RULE_RE` loopback rules; rejects non-localhost `http://` (`INSECURE_CORS_ORIGIN`, 400); rejects malformed tokens (`INVALID_CORS_ORIGIN`, 400); normalizes and deduplicates valid `https://` explicit origins.<br>**4.** Preserves all existing return keys (`host`, `port`, `bucket`, `project_id`, `credentials_path`, `gcs_public_host`, `allowed_origins`, `max_image_bytes`, `max_video_bytes`, `max_video_duration_sec`, `video_duration_tolerance_sec`, `ortho_ttl_sec`, `ortho_max_items`, `compile_timeout_sec`). |
| `is_origin_allowed` | `is_origin_allowed(origin: Optional[str], allowed_origins: Sequence[str] = DEFAULT_ALLOWED_CORS_ORIGINS) -> bool` | Returns `False` if `origin is None` or `_normalize_origin_token(origin)` is `""`. Allows `_LOCAL_DEV_ORIGIN_RE` loopback origins. For each rule in `allowed_origins`: skips empty/`"*"`; matches `"https://*.github.io"` via `_GITHUB_PAGES_ORIGIN_RE`; matches explicit rules **only** if `_EXPLICIT_ORIGIN_RE.fullmatch(norm_rule)` (strict `https://`) and `norm == norm_rule`. Explicitly preserves `is_origin_allowed("https://luisp1028.github.io", ["https://*.github.io"]) == True` and `is_origin_allowed("https://world.platodoom.com", ["https://*.github.io"]) == False`. |
| `WebApiService.get_health` | `get_health(self) -> Dict[str, Any]` | Preserves all 12 existing keys verbatim and adds `"auth_enabled": bool(getattr(self, "auth_store", None))` (`False` in Part 1) and `"google_auth_enabled": bool(getattr(self, "auth_store", None) and self._runtime_cfg.get("google_client_id"))` (`False` in Part 1). |
| `WebApiHTTPServer.__init__` | `__init__(self, server_address, service, *, allowed_origins=DEFAULT_ALLOWED_CORS_ORIGINS, quiet=False)` | Validates `is_loopback_host(server_address[0])` (fails fast with `WebApiValidationError("NON_LOOPBACK_BIND_HOST", ..., status_code=400)` if violated). Stores `self.allowed_origins = tuple(allowed_origins)`. |
| `WebApiHTTPHandler._verify_cors_origin` | `_verify_cors_origin(self) -> Optional[str]` | Fallback default updated to `DEFAULT_ALLOWED_CORS_ORIGINS`. Returns `None` if `Origin` header absent; returns normalized origin if allowed; raises `WebApiValidationError("ORIGIN_NOT_ALLOWED", ..., status_code=403)` if disallowed (including empty `Origin:` header, `http://world.platodoom.com`, `https://evil.example.com`, `https://platodoom.com`). |
| `WebApiHTTPHandler._write_cors_and_security_headers` | `_write_cors_and_security_headers(self, validated_origin: Optional[str]) -> None` | Always emits `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Vary: Origin`. When `validated_origin` is non-empty and `validated_origin != "*"`: emits exact `Access-Control-Allow-Origin: <validated_origin>`, `Access-Control-Allow-Credentials: true`, `Access-Control-Allow-Methods: GET, POST, PATCH, DELETE, OPTIONS`, `Access-Control-Allow-Headers: Content-Type, Accept, X-Upload-Filename, X-Requested-With, X-Platodoom-Request`, `Access-Control-Max-Age: 3600`. **Never** emits `*` with credentials; **never** emits `ACAO` or `ACAC` on `403 ORIGIN_NOT_ALLOWED` errors. |
| `WebApiHTTPHandler._get_client_ip` / `_get_client_ip_key` | `_get_client_ip(self) -> str`, `_get_client_ip_key(self) -> str` | Thin handler helpers delegating to `extract_client_ip(self.client_address[0], self.headers)` and `normalize_ip_key(...)` for Part 2 auth/rate-limiting reuse. |
| `build_web_api_arg_parser` | `build_web_api_arg_parser() -> argparse.ArgumentParser` | Updates description and `--cors-origin` help text to reference `PLATODOOM WORLD`, default `https://world.platodoom.com` + `https://*.github.io`, and loopback-only binding. |

---

### Module 2: `server/__init__.py` & `server/app.py`
- Re-export the new public symbols from `platodoom.web_api` alongside all existing exports (`__all__` updated):
  - `ALLOWED_CORS_HEADERS`, `ALLOWED_CORS_METHODS`, `DEFAULT_ALLOWED_CORS_ORIGINS`, `DEFAULT_API_PUBLIC_HOSTNAME`, `DEFAULT_PRODUCTION_WEB_ORIGIN`, `extract_client_ip`, `is_loopback_host`, `normalize_ip_key`, `resolve_client_ip_key`.
- Zero duplicated logic.

---

### Module 3: `server/cloudflare_tunnel.py`
**Imports from `platodoom.web_api`:** `DEFAULT_ALLOWED_CORS_ORIGINS`, `DEFAULT_API_PUBLIC_HOSTNAME`, `DEFAULT_PRODUCTION_WEB_ORIGIN`, `DEFAULT_WEB_API_HOST`, `DEFAULT_WEB_API_PORT`, `is_loopback_host`, `_normalize_origin_token`, `_EXPLICIT_ORIGIN_RE`, `_LOCAL_DEV_ORIGIN_RULE_RE`.

#### 3.1 Constants & Validation Helpers
- `DEFAULT_NAMED_TUNNEL_NAME: str = "platodoom-web-api"`
- `DEFAULT_TUNNEL_HOSTNAME: str = DEFAULT_API_PUBLIC_HOSTNAME` (`"api.platodoom.com"`)
- `_TUNNEL_HOSTNAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")`
- `_validate_cors_origins_for_plist(cors_origins: Optional[Sequence[str]]) -> List[str]`:
  - When `cors_origins is None`: returns `list(DEFAULT_ALLOWED_CORS_ORIGINS)` (`["https://world.platodoom.com", "https://*.github.io"]`).
  - When explicitly provided: validates each non-empty token (rejects `"*"` and non-localhost `http://` fail-fast with `ValueError`; accepts `"https://*.github.io"`, loopback dev rules, and valid `https://` explicit origins).

#### 3.2 Functions & CLI
| Symbol | Signature | Exact Responsibility & Input/Output Contract |
|---|---|---|
| `build_cloudflared_command` | `build_cloudflared_command(*, local_url=..., tunnel_name=None, tunnel_token=None, tunnel_config=None, cloudflared_bin=None) -> List[str]` | Builds `[binary, "tunnel", "--no-autoupdate", ...]`.<br>- If `tunnel_token` is non-empty: `[..., "run", "--token", token]`.<br>- Else if `tunnel_config` is non-empty: inserts `["--config", str(Path(tunnel_config).expanduser())]` **before** `"run"` (empirically verified against `cloudflared 2026.10.5`), followed by `["run", tunnel_name]` (or `["run"]` if `tunnel_name` is omitted and defined inside the YAML config).<br>- Else if `tunnel_name` is non-empty: `[..., "run", tunnel_name]` (preserves existing behavior).<br>- Else: `[..., "--url", local_url]` (Quick Tunnel fallback). |
| `build_cloudflared_ingress_config` | `build_cloudflared_ingress_config(*, tunnel: str, hostname: str = DEFAULT_TUNNEL_HOSTNAME, host: str = DEFAULT_WEB_API_HOST, port: int = DEFAULT_WEB_API_PORT, credentials_file: Optional[str] = None) -> str` | **Fail-fast validation:** rejects empty `tunnel`, invalid `hostname` (must match `_TUNNEL_HOSTNAME_RE`), non-loopback `host` (`not is_loopback_host(host)`), or invalid `port` (`<= 0` or `> 65535`) with `ValueError`.<br>**Output:** Deterministic UTF-8 YAML string for `~/.cloudflared/config.yml` containing `tunnel: <tunnel>`, optional `credentials-file: <expanded_path>`, and `ingress:` mapping `hostname: <hostname>` → `service: http://<host>:<port>` plus mandatory catch-all `- service: http_status:404`. |
| `build_launchd_plists` | `build_launchd_plists(*, repo_root=None, python_bin=None, host=DEFAULT_WEB_API_HOST, port=DEFAULT_WEB_API_PORT, bucket=None, cors_origins=None, tunnel_name=None, tunnel_config=None, tunnel_token=None, cloudflared_bin=None, log_dir=None) -> Dict[str, bytes]` | **1.** Fails fast with `ValueError` if `not is_loopback_host(host)` (blocks `0.0.0.0` / `::`).<br>**2.** Resolves `effective_origins = _validate_cors_origins_for_plist(cors_origins)` — defaults to `["https://world.platodoom.com", "https://*.github.io"]` when `cors_origins is None`, emitting `--cors-origin` args into `com.platodoom.web-api.plist`.<br>**3.** Uses `build_cloudflared_command(..., tunnel_name=tunnel_name, tunnel_config=tunnel_config, tunnel_token=tunnel_token, cloudflared_bin=cf_bin)` for `com.platodoom.cloudflared.plist` and adds `EnvironmentVariables: {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"}` so `launchd` resolves Homebrew binaries cleanly.<br>**4.** Preserves `com.platodoom.social-safety-check.plist` (`StartInterval: 300`, `RunAtLoad: True`, `--social-safety-check`) identically (100% compatible with `test_web_api.py` and `test_fs035_social_full_parity.py`).<br>**5.** Returns `Dict[str, bytes]` with the exact 3 plist filenames. |
| `main` | `main(argv: Optional[Sequence[str]] = None) -> int` | Adds CLI flags `--tunnel-config`, `--hostname` (default `"api.platodoom.com"`), `--credentials-file`, and `--print-tunnel-config` (prints YAML from `build_cloudflared_ingress_config` and exits `0`; exits `1` if `--tunnel-name` is absent). On `--install-launchd`, writes plist files with mode `0o600` (`os.chmod(dest, 0o600)`). Passes `--tunnel-config` through to `build_launchd_plists` and `run_cloudflare_tunnel_foreground`. |

---

### Module 4: `web/index.html`
| Element / Anchor | Exact Part 1 Target State | Compatibility Constraint |
|---|---|---|
| `<title>` | `<title>PLATODOOM WORLD</title>` | Exact string required by §2.2 #4 and §11.1 #1. |
| `<meta name="description">` | `<meta name="description" content="PLATODOOM WORLD — Public vertical video platform, channel cartridges, and instant AI scene & character-swap creation deck." />` | Branded cleanly to `PLATODOOM WORLD`. |
| `<meta name="platodoom-gcs-bucket">` | `<meta name="platodoom-gcs-bucket" content="platodoom-films" />` | **UNCHANGED LITERAL** (asserted by `tests/test_fs033_wipe_and_metadata.py:1279`). |
| `<meta name="platodoom-gcs-host">` | `<meta name="platodoom-gcs-host" content="https://storage.googleapis.com" />` | Preserved verbatim. |
| `<meta name="platodoom-api-base">` | `<meta name="platodoom-api-base" content="" />` | Preserved verbatim (injected at deploy time by `deploy-web.yml`). |
| `<meta name="platodoom-google-client-id">` | `<meta name="platodoom-google-client-id" content="" />` | **NEW** non-secret placeholder injected by `deploy-web.yml` and read by `web/config.js`. |
| Shell & Logo Accessibility Labels | `aria-label="PLATODOOM WORLD Media Deck"` (`#deck-shell`), `aria-label="Loading PLATODOOM WORLD"` (`#splash-overlay`), `alt="PLATODOOM WORLD"` on splash and channels pediment `<img>` tags. | Preserves all existing DOM IDs (`deck-shell`, `splash-overlay`, `view-feed`, `view-create`, `view-channels`, `dock-btn-feed`, `dock-btn-create`, `dock-btn-channels`), 3-tab dock, and relative `./` asset/CSS/JS paths. |

---

### Module 5: `web/config.js`
**Function:** `export function resolvePublicConfig()`
- **Node/Browser Safety Guard:** Guard `window.location` with optional chaining (`typeof window !== 'undefined' && window.location ? new URLSearchParams(window.location.search || '') : new URLSearchParams()` and `window.location?.hostname`) so Node ESM verification tests can mock `window.__PLATODOOM_PUBLIC_CONFIG__` without requiring a full DOM `Location` object.
- **New Resolution (`googleClientId`):**
  1. `queryGoogleClientId = String(params.get('googleClientId') || '').trim()`
  2. `String(winCfg.googleClientId || '').trim()`
  3. `metaGoogleClientId = readMeta('platodoom-google-client-id')`
  4. `''` (empty string fallback — cleanly disables Google Sign-In UI in Part 3 when unset).
- **Return Object Contract (14 keys):** All 13 existing properties (`gcsBucket`, `gcsPublicHost`, `apiBaseUrl`, `catalogUrl`, `explicitBucket`, `maxImageBytes`, `maxVideoBytes`, `maxSwapVideoSec`, `maxVisualRefs`, `maxVoiceRefs`, `maxVoiceDurationSec`, `voiceDurationToleranceSec`, `maxCombinedRefs`) preserved verbatim + `googleClientId`.

---

### Module 6: `web/js/api-client.js`
**Function:** `requestJson(path, { method = 'GET', body = null, headers = {}, timeoutMs = 15000 } = {})` inside `createApiClient(config)`
- **Exact `fetchOpts` Contract:**
  - `method: String(method || 'GET').toUpperCase()`
  - `mode: 'cors'`
  - `credentials: 'include'` *(sends/receives host-only `pd_session` same-site cookie across `world.platodoom.com` → `api.platodoom.com` and localhost dev)*
  - `cache: 'no-store'`
  - `headers: { 'X-Platodoom-Request': '1', ...headers }` *(CSRF non-simple header on every API call, including JSON and `FormData` multipart uploads; leaves `Content-Type` unset for `FormData` so the browser generates the multipart boundary, sets `Content-Type: application/json` for non-FormData payloads)*
  - `signal: controller.signal`
- **Public API Surface:** All 12 exported methods of `createApiClient(config)` and `ApiClientError` remain 100% backwards-compatible with `web/js/app.js` and `web/js/create-deck.js`.

---

### Module 7: `.github/workflows/deploy-web.yml`
1. **Workflow Name:** `Deploy PLATODOOM WORLD Public Web App (GitHub Pages)`.
2. **`workflow_dispatch.inputs`:** Add optional string input `google_client_id` (`'Optional public Google OAuth Web Client ID (non-secret; never pass GOCSPX client secret)'`).
3. **Step `Inject optional non-secret public endpoints into web/index.html`:**
   - Add env var `PUBLIC_GOOGLE_CLIENT_ID: ${{ inputs.google_client_id || vars.PLATODOOM_GOOGLE_CLIENT_ID || '' }}`.
   - Use `re.subn(...)` for `platodoom-gcs-bucket`, `platodoom-api-base`, and `platodoom-google-client-id`: whenever a non-empty value is supplied, assert `count == 1` (fail fast with `sys.exit(1)` if the placeholder `<meta>` tag is missing or duplicated in `web/index.html`, preventing silent deployment drift).
   - Escape injected values with `html.escape(val, quote=True)`.
4. **Step `Verify zero secrets in static web/ bundle`:**
   - Retain existing 4 patterns (`AIza[0-9A-Za-z\-_]{35}`, `-----BEGIN [A-Z ]*PRIVATE KEY-----`, `"type"\s*:\s*"service_account"`, `Bearer\s+[A-Za-z0-9._\-]{24,}`).
   - Add 5th pattern: `("Google OAuth Client Secret", re.compile(r"GOCSPX-[0-9A-Za-z\-_]{16,}"))`.
   - Runs **after** `<meta>` injection so even a misconfigured `PLATODOOM_GOOGLE_CLIENT_ID` containing a `GOCSPX-` secret immediately aborts the deploy with exit code `1`.

---

### Module 8: `server/README.md`
Must provide an end-to-end, copy-paste-ready operator runbook for **PLATODOOM WORLD** Phase 1 cutover:
1. **Domain & DNS Topology Table:** `platodoom.com` (`SkateAlley`, untouched), `world.platodoom.com` (`CNAME` → `luisp1028.github.io`, **DNS only / grey cloud**), `api.platodoom.com` (Named Cloudflare Tunnel → `http://127.0.0.1:8787`), `storage.googleapis.com/platodoom-films` (direct CDN).
2. **Strict DNS-First Cutover Ordering & E15 Guard:** Explicitly document why `world` CNAME MUST be **DNS only (grey cloud)** so GitHub Pages ACME Let's Encrypt TLS provisioning succeeds, why `dig +short CNAME world.platodoom.com` MUST resolve to `luisp1028.github.io.` *before* setting custom domain + `https_enforced: true` in GitHub Pages settings, and why no `web/CNAME` file is committed (`build_type: workflow`).
3. **Named Persistent Cloudflare Tunnel Setup (`api.platodoom.com`):** Exact `cloudflared tunnel login`, `cloudflared tunnel create platodoom-web-api`, `cloudflared tunnel route dns platodoom-web-api api.platodoom.com`, `--print-tunnel-config` → `~/.cloudflared/config.yml`, and `--install-launchd --bucket platodoom-films --cors-origin https://world.platodoom.com --cors-origin https://*.github.io --tunnel-name platodoom-web-api --tunnel-config ~/.cloudflared/config.yml` targeting strict `127.0.0.1:8787` loopback binding.
4. **GitHub Actions Variables:** `PLATODOOM_GCS_BUCKET`, `PLATODOOM_WEB_API_URL=https://api.platodoom.com`, optional `PLATODOOM_GOOGLE_CLIENT_ID` (public Web Client ID only).
5. **Phase 1 Live Verification Commands (§11.1):** Exact `dig` and `curl` probes for DNS, TLS, `<title>PLATODOOM WORLD</title>`, `301` legacy redirect, `SkateAlley` `200`, `api.platodoom.com/api/web/health`, credentialed CORS `204`/`200`, and `403 ORIGIN_NOT_ALLOWED` rejection.
6. **Preserved Sections:** Retain GCS initialization/seeder commands and FS-035 on-demand single-notebook rendering + 5-minute safety check documentation.

---

### Module 9: `tests/test_fs039_part1_domain_cors_and_tunnel.py` (New)
Dedicated `unittest` suite exercising live runtime behavior (zero shallow mocks of core logic):
1. **Real Loopback `WebApiHTTPServer` Credentialed CORS Suite:**
   - Default `allowed_origins` server:
     - `OPTIONS /api/web/health` with `Origin: https://world.platodoom.com` → `204`, `Access-Control-Allow-Origin: https://world.platodoom.com`, `Access-Control-Allow-Credentials: true`, `Vary: Origin`, `Access-Control-Allow-Methods` contains `GET, POST, PATCH, DELETE, OPTIONS`, `Access-Control-Allow-Headers` contains `X-Platodoom-Request`.
     - `GET /api/web/health` with `Origin: https://world.platodoom.com` → `200`, exact `ACAO`, `ACAC: true`, JSON has `"ok": true`, `"auth_enabled": false`, `"google_auth_enabled": false`.
     - `OPTIONS` and `GET` with `Origin: https://luisp1028.github.io` → `204`/`200` + `ACAC: true`.
     - `OPTIONS` and `GET` with `Origin: http://localhost:5173` and `http://127.0.0.1:8080` → `204`/`200` + `ACAC: true`.
     - `OPTIONS` and `GET` with `Origin: http://world.platodoom.com`, `Origin: https://evil.example.com`, `Origin: https://platodoom.com`, `Origin: https://world.platodoom.com.evil.com`, and empty `Origin:` → `403`, JSON `"error": "ORIGIN_NOT_ALLOWED"`, **zero** `Access-Control-Allow-Origin`, **zero** `Access-Control-Allow-Credentials`.
     - Wildcard `*` and non-localhost `http://world.platodoom.com` rejected fail-fast in both `resolve_web_api_config()` (`WebApiValidationError`) and `is_origin_allowed()` (`False`).
   - Explicit override semantics: `is_origin_allowed("https://luisp1028.github.io", ["https://*.github.io"]) == True` and `is_origin_allowed("https://world.platodoom.com", ["https://*.github.io"]) == False`; `PLATODOOM_WEB_API_CORS_ORIGINS` override respected in `resolve_web_api_config()`.
   - Loopback bind guard: `resolve_web_api_config(host="0.0.0.0")` and `WebApiHTTPServer(("0.0.0.0", 0), ...)` raise `WebApiValidationError("NON_LOOPBACK_BIND_HOST")`.
2. **Authoritative `CF-Connecting-IP` & IPv6 `/64` Normalization Suite:**
   - Loopback IPv4 (`127.0.0.1`), IPv6 (`::1`), and IPv4-mapped IPv6 (`::ffff:127.0.0.1`) trust single valid `CF-Connecting-IP` (both IPv4 and IPv6, case-insensitive header lookup).
   - Non-loopback peer (`198.51.100.99`) ignores `CF-Connecting-IP` (anti-spoof).
   - `X-Forwarded-For` is **never** trusted even from loopback.
   - Malformed / comma-chained / duplicate `CF-Connecting-IP` headers are ignored and fall back to canonical peer IP.
   - Two IPv6 privacy addresses in the same `/64` (`2001:0db8:abcd:0012:1111::1` and `2001:db8:abcd:12:ffff:eeee:dddd:cccc`) normalize to identical `"2001:db8:abcd:12::/64"`; IPv4-mapped `::ffff:203.0.113.42` normalizes to `"203.0.113.42"`; garbage input raises `ValueError`.
   - Live loopback HTTP handler test confirming `WebApiHTTPHandler._get_client_ip()` / `_get_client_ip_key()` read `CF-Connecting-IP` from real incoming HTTP requests.
3. **Static Branding, Node ESM `web/config.js` & `web/js/api-client.js` Suite:**
   - `web/index.html` contains exact `<title>PLATODOOM WORLD</title>`, `<meta name="platodoom-gcs-bucket" content="platodoom-films" />`, `<meta name="platodoom-google-client-id" content="" />`, and `PLATODOOM WORLD` accessible labels.
   - `node --check` passes on `web/config.js` and `web/js/api-client.js`.
   - Real Node ESM execution of `resolvePublicConfig()` verifying full 4-tier `googleClientId` precedence (`?googleClientId` > `window.__PLATODOOM_PUBLIC_CONFIG__.googleClientId` > `<meta name="platodoom-google-client-id">` > `""`) and preservation of all 13 existing config fields.
   - Real Node ESM execution of `createApiClient(config)` with a capturing `globalThis.fetch` stub verifying BOTH `GET` (`checkHealth()`) and `POST` JSON (`approveOrthoPreview()`) and `POST` `FormData` (`uploadOrthoPreview()`) pass `mode: 'cors'`, `credentials: 'include'`, `cache: 'no-store'`, and header `'X-Platodoom-Request': '1'` (without setting manual `Content-Type` on `FormData`).
4. **`.github/workflows/deploy-web.yml` Live Script Execution Suite:**
   - Extracts and executes the **actual** Python `<meta>` injection script from `deploy-web.yml` against a temp copy of `web/index.html` proving `PUBLIC_GOOGLE_CLIENT_ID`, `PUBLIC_API_BASE_URL`, and `PUBLIC_GCS_BUCKET` inject cleanly and HTML-escape safely.
   - Extracts and executes the **actual** zero-secret audit script from `deploy-web.yml`:
     - Against real `web/` → exits `0` (`Zero-secret static bundle audit PASSED.`).
     - Against temp dir containing synthetic `GOCSPX-TestSecretValue1234567890` → exits `1` (proving `GOCSPX-` secret detection fails fast!).
5. **Named Cloudflare Tunnel, Ingress YAML & `launchd` Plist Suite:**
   - `build_launchd_plists(bucket="platodoom-films", tunnel_name="platodoom-web-api", tunnel_config="/Users/test/.cloudflared/config.yml", cloudflared_bin="/opt/homebrew/bin/cloudflared")` generates valid `plistlib.loads()` XML for all 3 plists:
     - `com.platodoom.web-api.plist` defaults to `--host 127.0.0.1`, `--cors-origin https://world.platodoom.com`, `--cors-origin https://*.github.io`.
     - `com.platodoom.cloudflared.plist` places `--config <path>` before `run platodoom-web-api` and sets `EnvironmentVariables.PATH`.
   - `build_launchd_plists(host="0.0.0.0", ...)` and `build_launchd_plists(cors_origins=["http://world.platodoom.com"], ...)` fail fast with `ValueError`.
   - `build_cloudflared_ingress_config(tunnel="platodoom-web-api")` emits valid YAML routing `api.platodoom.com` → `http://127.0.0.1:8787` with `http_status:404` catch-all, and rejects `host="0.0.0.0"`.
   - `server/README.md` documents `world.platodoom.com`, `api.platodoom.com`, `DNS only` / `grey cloud`, `127.0.0.1:8787`, and `PLATODOOM WORLD`.

---

## 4. Module Dependency Graph & Execution DAG

### 4.1 Module & Contract Dependency Graph

```mermaid
flowchart TD
  WAPI["platodoom/web_api.py<br/>(CORS, Loopback, CF-Connecting-IP, Health)"]
  SINIT["server/__init__.py & server/app.py<br/>(Re-export sync)"]
  CFTUN["server/cloudflare_tunnel.py<br/>(Named Tunnel, Ingress YAML, launchd)"]
  README["server/README.md<br/>(Phase 1 Cutover Runbook)"]

  HTML["web/index.html<br/>(PLATODOOM WORLD + google-client-id meta)"]
  CFGJS["web/config.js<br/>(googleClientId 4-tier resolver)"]
  APICL["web/js/api-client.js<br/>(credentials: include + X-Platodoom-Request)"]
  GHA["deploy-web.yml<br/>(google_client_id inject + GOCSPX audit)"]

  TEST_NEW["tests/test_fs039_part1_domain_cors_and_tunnel.py"]
  TEST_REG["Regression Suites<br/>(test_web_api, test_fs033, test_fs035, test_fs036)"]

  WAPI --> SINIT
  WAPI --> CFTUN
  CFTUN --> README
  WAPI --> README

  HTML --> CFGJS
  HTML --> GHA
  WAPI -. "CORS header contract" .-> APICL

  SINIT --> TEST_NEW
  CFTUN --> TEST_NEW
  README --> TEST_NEW
  CFGJS --> TEST_NEW
  APICL --> TEST_NEW
  GHA --> TEST_NEW

  TEST_NEW --> TEST_REG
```

### 4.2 Execution DAG (Sequential Critical Path vs Parallelizable Streams)

Although Stage 3 uses a single implementer (`architecture-implementer`) to guarantee zero merge collisions, edits follow a strict topological wave DAG where **Wave 1** streams are mutually independent (can be batched cleanly in parallel file edits), while **Wave 2** and **Wave 3** depend on Wave 1 contracts:

| Wave | Execution Mode | Tasks / Files | Upstream Dependencies | Gate / Exit Condition |
|---|---|---|---|---|
| **Wave 0** | Sequential (Baseline Check) | Confirm baseline `tests/test_web_api.py` passes under `/opt/anaconda3/bin/python` and `git status` is clean. | None | Baseline 8/8 PASS. |
| **Wave 1A** *(Backend Core)* | **Parallel Stream A** | Edit `platodoom/web_api.py` (constants, strict HTTPS credentialed CORS, `is_loopback_host`, `extract_client_ip`, `normalize_ip_key`, `resolve_client_ip_key`, truthful `get_health`, CLI help). | Wave 0 | `python -m py_compile platodoom/web_api.py` passes. |
| **Wave 1B** *(Frontend Branding & Fetch)* | **Parallel Stream B** | Edit `web/index.html`, `web/config.js`, `web/js/api-client.js`. | Wave 0 | `node --check web/config.js web/js/api-client.js` passes; `platodoom-gcs-bucket` literal intact. |
| **Wave 2A** *(Server Package & Tunnel)* | **Parallel Stream A2** (Sequential after Wave 1A) | Edit `server/__init__.py`, `server/app.py`, `server/cloudflare_tunnel.py`. | Wave 1A (`platodoom/web_api.py` symbols) | `py_compile` passes on `server/*.py`; `build_launchd_plists` & `build_cloudflared_ingress_config` import cleanly. |
| **Wave 2B** *(CI Workflow)* | **Parallel Stream B2** (Sequential after Wave 1B) | Edit `.github/workflows/deploy-web.yml` (`google_client_id` injection + `GOCSPX-` secret regex). | Wave 1B (`<meta name="platodoom-google-client-id">` anchor in `web/index.html`) | YAML syntax valid; embedded injection & audit scripts execute cleanly. |
| **Wave 3** *(Operator Runbook)* | Sequential after Wave 2A + Wave 2B | Edit `server/README.md` reflecting final CLI flags (`--print-tunnel-config`, `--tunnel-config`, `--cors-origin`) and GitHub variables (`PLATODOOM_GOOGLE_CLIENT_ID`). | Wave 2A, Wave 2B | All referenced flags, filenames, hostnames, and commands match live code verbatim. |
| **Wave 4** *(Runtime Verification & Regression Gate)* | Sequential after Wave 3 | Create `tests/test_fs039_part1_domain_cors_and_tunnel.py` and execute full Part 1 verification + regression suites (`test_web_api.py`, `test_fs033_wipe_and_metadata.py`, `test_fs035_social_full_parity.py`, `test_fs036_long_clips_keyframes_chaining.py`) + `git diff` scope audit. | Wave 1–3 | 100% tests PASS, 0 `{errors}`, 0 out-of-scope file changes. |

---

## 5. Edge-Case & Security Invariant Matrix

| ID | Threat / Edge Case | Owning Module & Function | Deterministic Behavior (`{correct required outputs}`) |
|---|---|---|---|
| **P1-E1** | Request with `Origin: http://world.platodoom.com` (downgraded HTTP) | `platodoom/web_api.py` (`is_origin_allowed`, `_verify_cors_origin`) | `HTTP 403` `ORIGIN_NOT_ALLOWED`; zero `Access-Control-Allow-Origin`; zero `Access-Control-Allow-Credentials`. |
| **P1-E2** | Misconfigured env `PLATODOOM_WEB_API_CORS_ORIGINS="*"` or `"http://world.platodoom.com"` | `platodoom/web_api.py` (`resolve_web_api_config`) | Fail-fast `WebApiValidationError` (`INVALID_CORS_ORIGIN` / `INSECURE_CORS_ORIGIN`, 400) before binding socket. |
| **P1-E3** | Request from `Origin: https://platodoom.com` (`SkateAlley` apex) | `platodoom/web_api.py` (`is_origin_allowed`) | `HTTP 403` `ORIGIN_NOT_ALLOWED` — strict isolation between `SkateAlley` and `PLATODOOM WORLD`. |
| **P1-E4** | Operator tries `--host 0.0.0.0` on Web API or `launchd` generator | `platodoom/web_api.py` (`resolve_web_api_config`, `WebApiHTTPServer`), `server/cloudflare_tunnel.py` (`build_launchd_plists`, `build_cloudflared_ingress_config`) | Fail-fast error (`NON_LOOPBACK_BIND_HOST` / `ValueError`) refusing non-loopback binding. |
| **P1-E5** | Direct non-loopback peer spoofs `CF-Connecting-IP: 1.2.3.4` | `platodoom/web_api.py` (`extract_client_ip`) | Ignores `CF-Connecting-IP`; returns canonical peer socket IP. |
| **P1-E6** | Attacker sends `X-Forwarded-For: 1.2.3.4` without `CF-Connecting-IP` | `platodoom/web_api.py` (`extract_client_ip`) | Ignores `X-Forwarded-For`; returns canonical peer socket IP (`127.0.0.1`). |
| **P1-E7** | Duplicate or comma-chained `CF-Connecting-IP` header smuggling | `platodoom/web_api.py` (`_extract_single_header`, `extract_client_ip`) | Rejects ambiguous/chained header; falls back cleanly to canonical peer IP. |
| **P1-E8** | Visitor rotates IPv6 privacy address within same `/64` OR connects via IPv4-mapped `::ffff:203.0.113.42` | `platodoom/web_api.py` (`normalize_ip_key`) | Both IPv6 addresses map identically to `<prefix>::/64`; IPv4-mapped unwraps to `"203.0.113.42"`. |
| **P1-E9** | Someone accidentally puts a Google OAuth client secret (`GOCSPX-...`) in `web/` or `PLATODOOM_GOOGLE_CLIENT_ID` | `.github/workflows/deploy-web.yml` (Zero-secret audit) | Audit detects `Google OAuth Client Secret` and exits `1`, blocking GitHub Pages deployment. |
| **P1-E10** | `web/config.js` imported in headless Node/SSR environment where `window.location` is absent | `web/config.js` (`resolvePublicConfig`) | Safely defaults query params & hostname without throwing `TypeError`; resolves `googleClientId` accurately. |
| **P1-E11** | `FormData` upload (`uploadOrthoPreview`, `uploadSwapVideo`) sent via `web/js/api-client.js` | `web/js/api-client.js` (`requestJson`) | Sends `credentials: 'include'` and `'X-Platodoom-Request': '1'` while keeping `Content-Type` unset so the browser emits valid multipart boundary. |
| **P1-E12** | Cloudflare `world` CNAME accidentally set to Proxied (orange cloud) | `server/README.md` | Explicitly warns against orange cloud (E15) and mandates **DNS only (grey cloud)** before GitHub Pages custom-domain activation. |

---

## 6. Forward-Compatibility Handoff Contracts for FS-039 Parts 2 & 3

To guarantee Part 2 (`platodoom/social_auth.py` + SQLite WAL + quotas + attribution) and Part 3 (4-tab `PROFILE` UI + `?u=<handle>`) layer onto Part 1 with **zero refactoring**:
1. **CORS Transport Ready:** `Access-Control-Allow-Credentials: true`, `PATCH`/`DELETE` methods, and `X-Platodoom-Request` header are already live on `WebApiHTTPHandler` and `web/js/api-client.js`.
2. **Client IP Hooks Ready:** Part 2 handlers call `self._get_client_ip()` and `self._get_client_ip_key()` directly on `WebApiHTTPHandler` for `sessions.ip_key`, `user_jobs.ip_key`, and `rate_limits` buckets.
3. **Health Capability Hook Ready:** Part 2 attaches `self.auth_store` to `WebApiService`, flipping `auth_enabled` (and `google_auth_enabled` when `PLATODOOM_GOOGLE_CLIENT_ID` is configured) to `True` automatically without changing Part 1 health code structure.
4. **Frontend Google Client ID Ready:** Part 3 reads `config.googleClientId` directly from `resolvePublicConfig()` (already wired through `deploy-web.yml` → `web/index.html` → `web/config.js`).

---

## 7. Objectively Measurable `{correct required outputs}` & Verification Protocol

`architecture-implementer` MUST execute and report every verification command below against live local runtime reality before committing:

```bash
# 1. JavaScript syntax & static bundle hygiene
node --check web/config.js web/js/api-client.js

# 2. Python syntax check on all modified Python modules
/opt/anaconda3/bin/python -m py_compile \
  platodoom/web_api.py \
  server/__init__.py \
  server/app.py \
  server/cloudflare_tunnel.py \
  tests/test_fs039_part1_domain_cors_and_tunnel.py

# 3. FS-039 Part 1 dedicated runtime, CORS, IP, Node ESM, workflow audit & tunnel verification suite
PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_fs039_part1_domain_cors_and_tunnel.py -v

# 4. Zero-regression verification across existing Web API & Social suites
PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_web_api.py -v
PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_fs033_wipe_and_metadata.py -v
PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_fs035_social_full_parity.py -v
PYTHONPATH=. /opt/anaconda3/bin/python -m unittest discover -s tests -p test_fs036_long_clips_keyframes_chaining.py -v

# 5. Live CLI smoke checks (named tunnel config output & launchd plist check)
PYTHONPATH=. /opt/anaconda3/bin/python server/cloudflare_tunnel.py --check
PYTHONPATH=. /opt/anaconda3/bin/python server/cloudflare_tunnel.py --print-tunnel-config --tunnel-name platodoom-web-api
PYTHONPATH=. /opt/anaconda3/bin/python server/cloudflare_tunnel.py --print-launchd --bucket platodoom-films --tunnel-name platodoom-web-api >/dev/null

# 6. Strict Part 1 scope audit (must touch ONLY in-scope files; zero Part 2/3 leakage)
git status --short
```

All commands above MUST exit `0` with zero skipped security/CORS/IP assertions and zero out-of-scope file modifications.

