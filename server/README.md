# PLATODOOM WORLD — SSH Server Mac Public Backend, Custom Subdomain & Cloudflare Tunnel Runbook (`server/`)

This directory provides the standalone SSH Server Mac Python backend entrypoints, starter GCS reference library seeder, named Cloudflare Tunnel ingress builder, and reboot-persistent macOS `launchd` LaunchAgent generator for **PLATODOOM WORLD** (`{Public TikTok-Style Website}`, FS-005 / FS-035 / FS-039 Phase 1).

## Architectural Boundaries
1. **Zero Secrets in GitHub Pages (`web/`):** Gemini API keys (`PLATODOOM_GEMINI_API_KEY`), GCS write credentials, and Google OAuth client secrets (`GOCSPX-...`) NEVER enter `web/` or `gs://platodoom-films/`. Only non-secret public runtime values (`platodoom-gcs-bucket`, `platodoom-api-base`, and optional public `platodoom-google-client-id`) are injected by `.github/workflows/deploy-web.yml`, followed by a fail-fast zero-secret static bundle audit.
2. **Direct Media Streaming from `{GCS Single Source of Truth}`:** `feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`, and `refs/` thumbnails stream directly from `https://storage.googleapis.com/platodoom-films/` to browsers so `FEED` and `CHANNELS` playback stays **100% online even if the SSH Server Mac is offline or rebooting**.
3. **Strict Loopback-Only Bind + Authoritative `CF-Connecting-IP`:** `platodoom/web_api.py` (`server/app.py` / `scripts/web_api_server.py`) runs an independent `ThreadingHTTPServer` bound strictly to **`127.0.0.1:8787`** (non-loopback hosts such as `0.0.0.0` or `::` fail fast). All public traffic traverses Cloudflare Edge and the named `cloudflared` tunnel, guaranteeing an unforgeable `CF-Connecting-IP` header.
4. **Strict `SkateAlley` (`https://platodoom.com`) Isolation:** Apex `platodoom.com` remains owned by `LuisP1028/SkateAlley` (`A` records untouched) and is excluded from the backend's credentialed HTTPS CORS allowlist (`https://world.platodoom.com`, `https://*.github.io`, plus loopback dev).
5. **Zero Coupling to `platodoom films`:** Completely decoupled from localhost Studio `platodoom films`, converging solely via `{GCS Single Source of Truth}` and shared domain modules.

---

## 1. Domain & DNS Topology (`platodoom.com` Zone)

| Logical Role | Canonical Production Hostname | Hosting / Routing Mechanism | Cloudflare DNS Record Requirement |
|---|---|---|---|
| **Apex Portfolio (Untouched)** | `https://platodoom.com` | GitHub Pages (`LuisP1028/SkateAlley`) | Existing DNS-only `A` records — **DO NOT MODIFY** |
| **PLATODOOM WORLD Web App** | `https://world.platodoom.com` | GitHub Pages (`LuisP1028/platodoom-cli`, `actions/deploy-pages@v4`) | `CNAME` `world` → `luisp1028.github.io`, **Proxy status: DNS only (grey cloud)** |
| **SSH Server Mac Public API** | `https://api.platodoom.com` | Named Persistent Cloudflare Tunnel (`cloudflared`) → `http://127.0.0.1:8787` | Proxied `CNAME` `api` → `<tunnel-uuid>.cfargotunnel.com` (created via `cloudflared tunnel route dns`) |
| **Public Media & Catalog CDN** | `https://storage.googleapis.com/platodoom-films/...` | `{GCS Single Source of Truth}` (`allUsers` Object Viewer, CORS `*`) | Unchanged |

### Strict DNS-First Cutover Ordering & TLS Warning (E15 Guard)
1. **MANDATORY — Use DNS Only (Grey Cloud) for `world.platodoom.com`:** In Cloudflare DNS, create `CNAME` `world` → `luisp1028.github.io` with **Proxy status = DNS only (grey cloud)**. **NEVER** enable Cloudflare Proxied (orange cloud) on `world.platodoom.com` — orange-cloud proxying breaks GitHub Pages ACME Let's Encrypt HTTP-01 certificate validation and prevents `Enforce HTTPS` from activating.
2. **Verify DNS Propagation BEFORE Enabling the GitHub Pages Custom Domain:**
   ```bash
   dig +short CNAME world.platodoom.com
   # MUST return: luisp1028.github.io.
   ```
3. **Activate Custom Domain in GitHub Pages Settings (No `web/CNAME` File):**
   - `LuisP1028/platodoom-cli` uses `build_type: workflow` (`actions/deploy-pages@v4`), so **do NOT commit a `web/CNAME` file**.
   - Once `dig +short CNAME world.platodoom.com` returns `luisp1028.github.io.`, set Custom Domain to `world.platodoom.com` in repository **Settings → Pages** and enable **Enforce HTTPS** (`https_enforced: true`).
   - GitHub Pages automatically issues a `301` redirect from `https://luisp1028.github.io/platodoom-cli/` (preserving query parameters such as `?v=...&ch=...`) to `https://world.platodoom.com/`.

---

## 2. Configure GitHub Actions Repository Variables (`.github/workflows/deploy-web.yml`)

Under **Settings → Secrets and variables → Actions → Variables** (non-secret repository variables, NOT encrypted secrets):

| Variable | Value | Notes |
|---|---|---|
| `PLATODOOM_GCS_BUCKET` | `platodoom-films` | Public GCS bucket injected into `<meta name="platodoom-gcs-bucket">`. |
| `PLATODOOM_WEB_API_URL` | `https://api.platodoom.com` | Persistent Named Cloudflare Tunnel API origin injected into `<meta name="platodoom-api-base">`. |
| `PLATODOOM_GOOGLE_CLIENT_ID` | `<public-oauth-web-client-id>.apps.googleusercontent.com` *(optional)* | Public Google Identity Services Web Client ID injected into `<meta name="platodoom-google-client-id">`. **NEVER** paste a Google OAuth Client Secret (`GOCSPX-...`); the workflow's zero-secret audit fails fast (`exit 1`) if any `GOCSPX-...`, `AIza...`, PEM key, GCP service account JSON, or Bearer token appears in `web/`. |

---

## 3. Initialize GCS Bucket & Seed Starter Reference Content
Ensure the shared GCS bucket has browser CORS (`GET, HEAD, OPTIONS`), public-read IAM (`allUsers` `roles/storage.objectViewer`), and starter Character Swap portraits (`refs/people/`) + `<= 15.0s` videos (`refs/videos/`):

```bash
export PLATODOOM_GCS_BUCKET="platodoom-films"
export PLATODOOM_GEMINI_API_KEY="<your-gemini-api-key>"

python3 server/seed_starter_assets.py --bucket "$PLATODOOM_GCS_BUCKET"
```

---

## 4. Named Persistent Cloudflare Tunnel (`api.platodoom.com`) & Always-On `launchd` Setup

The backend API MUST bind strictly to **`127.0.0.1:8787`** (never `0.0.0.0`). Credentialed strict HTTPS CORS defaults to `https://world.platodoom.com` and `https://*.github.io` (plus loopback local development origins).

### 4.1 One-Time Tunnel Creation & DNS Routing on SSH Server Mac
```bash
# 1. Verify cloudflared binary availability
python3 server/cloudflare_tunnel.py --check

# 2. Authenticate once against the platodoom.com Cloudflare zone
cloudflared tunnel login

# 3. Create the persistent named tunnel (note the printed <tunnel-uuid>)
cloudflared tunnel create platodoom-web-api

# 4. Create the proxied Cloudflare DNS CNAME for api.platodoom.com
cloudflared tunnel route dns platodoom-web-api api.platodoom.com

# 5. Generate ~/.cloudflared/config.yml routing api.platodoom.com -> http://127.0.0.1:8787
python3 server/cloudflare_tunnel.py \
  --print-tunnel-config \
  --tunnel-name platodoom-web-api \
  --hostname api.platodoom.com \
  --host 127.0.0.1 \
  --port 8787 \
  --credentials-file ~/.cloudflared/<tunnel-uuid>.json \
  > ~/.cloudflared/config.yml
chmod 600 ~/.cloudflared/config.yml
```

### 4.2 Install Reboot-Persistent macOS `launchd` Agents
Generates `0600` XML plists into `~/Library/LaunchAgents/`:
1. `com.platodoom.web-api.plist` — `127.0.0.1:8787` Public API (`--cors-origin https://world.platodoom.com --cors-origin https://*.github.io`) + immediate on-demand wake-up
2. `com.platodoom.cloudflared.plist` — `cloudflared tunnel --no-autoupdate --config ~/.cloudflared/config.yml run platodoom-web-api`
3. `com.platodoom.social-safety-check.plist` — 5-minute (`StartInterval = 300`) crash/race safety check

```bash
python3 server/cloudflare_tunnel.py --install-launchd \
  --host 127.0.0.1 \
  --port 8787 \
  --bucket platodoom-films \
  --cors-origin https://world.platodoom.com \
  --cors-origin https://*.github.io \
  --tunnel-name platodoom-web-api \
  --tunnel-config ~/.cloudflared/config.yml

launchctl load -w ~/Library/LaunchAgents/com.platodoom.web-api.plist
launchctl load -w ~/Library/LaunchAgents/com.platodoom.cloudflared.plist
launchctl load -w ~/Library/LaunchAgents/com.platodoom.social-safety-check.plist
```

### 4.3 Manual / Local Development Run (Loopback or Ephemeral Quick Tunnel)
```bash
# Option A: platodoom CLI (defaults to 127.0.0.1:8787 + https://world.platodoom.com + https://*.github.io)
platodoom web-api --host 127.0.0.1 --port 8787 --bucket platodoom-films

# Option B: Direct Python entrypoint
python3 server/app.py --host 127.0.0.1 --port 8787 --bucket platodoom-films

# Optional local smoke check
curl -s http://127.0.0.1:8787/api/web/health | jq .

# Optional ephemeral Quick Tunnel (dev/testing only; use named tunnel above for production)
python3 server/cloudflare_tunnel.py --host 127.0.0.1 --port 8787 --url-file ~/.platodoom/tunnel_url.txt
```

---

## 5. Phase 1 Live Cutover Verification Probes (FS-039 §11.1)

Run every probe below after DNS propagation, GitHub Pages activation, and `launchd` startup:

```bash
# 1. Verify Cloudflare DNS CNAME for world.platodoom.com (must be DNS only / grey cloud -> luisp1028.github.io.)
dig +short CNAME world.platodoom.com

# 2. Verify HTTPS 200 TLS certificate and PLATODOOM WORLD document title
curl -sI https://world.platodoom.com/
curl -s https://world.platodoom.com/ | grep -F "<title>PLATODOOM WORLD</title>"

# 3. Verify legacy GitHub Pages URL issues 301 redirect to https://world.platodoom.com/
curl -sI https://luisp1028.github.io/platodoom-cli/ | grep -iE "^(HTTP/|location:)"

# 4. Verify apex SkateAlley site remains 100% unaffected (HTTP/2 200)
curl -sI https://platodoom.com/ | head -n 5

# 5. Verify persistent named tunnel health endpoint
curl -s https://api.platodoom.com/api/web/health | jq .

# 6. Verify credentialed strict HTTPS CORS preflight (204) and GET (200) for https://world.platodoom.com
curl -si -X OPTIONS https://api.platodoom.com/api/web/health \
  -H "Origin: https://world.platodoom.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: Content-Type, X-Platodoom-Request"
# Expect: HTTP/2 204, Access-Control-Allow-Origin: https://world.platodoom.com,
#         Access-Control-Allow-Credentials: true, Vary: Origin

curl -si https://api.platodoom.com/api/web/health \
  -H "Origin: https://world.platodoom.com"

# 7. Verify non-localhost HTTP, evil origins, and SkateAlley apex fail fast with 403 ORIGIN_NOT_ALLOWED
#    and ZERO Access-Control-Allow-Origin / Access-Control-Allow-Credentials headers
for BAD_ORIGIN in "http://world.platodoom.com" "https://evil.example.com" "https://platodoom.com"; do
  echo "=== Testing rejected origin: $BAD_ORIGIN ==="
  curl -si -X OPTIONS https://api.platodoom.com/api/web/health -H "Origin: $BAD_ORIGIN"
done
```

---

## 6. On-Demand Single-Notebook Rendering & 5-Minute Safety Check (FS-035)
- **Personal Gemini API Key:** Configure `PLATODOOM_GEMINI_API_KEY` (or `GEMINI_API_KEY` / `~/.platodoom/config.json` `films.gemini_api_key`) on the SSH Server Mac. Zero `agy` CLI login is required on the Server Mac, and zero secrets are ever shipped in `web/`.
- **Immediate On-Demand Wake-Up:** Every Platodoom Social submission writes `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` + manifest + `platodoomsocial/queue/<batch_job_id>.json`, then immediately signals `trigger_ondemand_orchestrator()` (`<= 2 s`, non-blocking) to boot **strictly `<= 1`** headless Colab notebook if idle.
- **Warm FIFO Draining & Mixed Handoff:** Submissions arriving while Colab is already running wait in `platodoomsocial/queue/` with `0` extra notebooks booted and drain sequentially in the warm session (across `30-Step Realism`, `30-Step Base / Non-Realism`, and `8-Step Turbo`). Before releasing its host POSIX `flock`, the orchestrator re-checks the queue for mixed scene/swap handoff or shutdown-window arrivals.
- **5-Minute Safety Check (`com.platodoom.social-safety-check.plist`):** Runs every `300 s`. Exits `NOOP_EMPTY_QUEUES` in `<= 3 s` (`0` Colab boots) when idle; reclaims expired leases (or fails exhausted poison leases on Server Mac with `0` GPU boots) and recovers stranded `PENDING_COMPILE` / `QUEUED` jobs automatically.
