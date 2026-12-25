# SSH Server Mac Public Website Backend & Cloudflare Tunnel Runbook (`server/`)

This directory provides the lightweight Python backend entrypoints, starter GCS library seeder, and free HTTPS Cloudflare Tunnel helper for the **PLATODOOM Public TikTok-Style Website** (`Functional Specification 005`).

## Architectural Boundaries
1. **Zero Secrets in GitHub Pages (`web/`):** Gemini API keys (`PLATODOOM_GEMINI_API_KEY`) and GCS write credentials live exclusively on the operator's SSH Server Mac.
2. **Direct Media Streaming from GCS:** `feeds/catalog.json`, `web_*.mp4`, `poster_*.jpg`, and `refs/` thumbnails stream directly from `https://storage.googleapis.com/<bucket>/` to viewers' browsers so video playback stays **100% online even if the SSH Server Mac is rebooting**.
3. **Zero Coupling to `platodoom films`:** `platodoom/web_api.py` (`server/app.py` / `scripts/web_api_server.py`) runs an independent `ThreadingHTTPServer` (`127.0.0.1:8787` by default) completely decoupled from localhost `platodoom films`.

---

## 1. Initialize GCS Bucket & Seed Starter Reference Content
Ensure the shared GCS bucket has browser CORS (`GET, HEAD, OPTIONS`), public-read IAM (`allUsers` `roles/storage.objectViewer`), and starter Character Swap portraits (`refs/people/`) + `<= 15.0s` videos (`refs/videos/`):

```bash
export PLATODOOM_GCS_BUCKET="<your-gcs-bucket>"
export PLATODOOM_GEMINI_API_KEY="<your-gemini-api-key>"

python3 server/seed_starter_assets.py --bucket "$PLATODOOM_GCS_BUCKET"
```

---

## 2. Start the SSH Server Mac Backend API
Run via CLI subcommand, standalone script, or `server/app.py`:

```bash
# Option A: platodoom CLI
platodoom web-api --host 127.0.0.1 --port 8787 --bucket "$PLATODOOM_GCS_BUCKET" \
  --cors-origin "https://<your-github-username>.github.io"

# Option B: Direct Python entrypoint
python3 server/app.py --host 127.0.0.1 --port 8787 --bucket "$PLATODOOM_GCS_BUCKET"
```

Verify readiness:
```bash
curl -s http://127.0.0.1:8787/api/web/health | jq .
```

---

## 3. Expose Over Free HTTPS Cloudflare Tunnel (`cloudflared`)

### Quick Tunnel (Zero DNS / Account Setup)
```bash
python3 server/cloudflare_tunnel.py --port 8787 --url-file ~/.platodoom/tunnel_url.txt
```
Copy the printed `https://<slug>.trycloudflare.com` URL into `web/config.js` (`apiBaseUrl`).

### Persistent Named Tunnel + Always-On `launchd` Agents + 5-Minute Safety Check
```bash
# Authenticate once on the SSH Server Mac (free Cloudflare account + custom domain or tunnel):
cloudflared tunnel login
cloudflared tunnel create platodoom-web-api

# Install reboot-persistent macOS LaunchAgents (`~/Library/LaunchAgents/com.platodoom.*.plist`):
#   1. com.platodoom.web-api.plist             (Public + Create API + immediate on-demand wake-up)
#   2. com.platodoom.cloudflared.plist         (HTTPS Cloudflare Tunnel)
#   3. com.platodoom.social-safety-check.plist (5-minute StartInterval=300 crash/race safety check)
python3 server/cloudflare_tunnel.py --install-launchd \
  --bucket "$PLATODOOM_GCS_BUCKET" \
  --cors-origin "https://<your-github-username>.github.io" \
  --tunnel-name platodoom-web-api

launchctl load -w ~/Library/LaunchAgents/com.platodoom.web-api.plist
launchctl load -w ~/Library/LaunchAgents/com.platodoom.cloudflared.plist
launchctl load -w ~/Library/LaunchAgents/com.platodoom.social-safety-check.plist
```

---

## 4. On-Demand Single-Notebook Rendering & 5-Minute Safety Check (FS-035)
- **Personal Gemini API Key:** Configure `PLATODOOM_GEMINI_API_KEY` (or `GEMINI_API_KEY` / `~/.platodoom/config.json` `films.gemini_api_key`) on the SSH Server Mac. Zero `agy` CLI login is required on the Server Mac, and zero secrets are ever shipped in `web/`.
- **Immediate On-Demand Wake-Up:** Every Platodoom Social submission writes `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` + manifest + `platodoomsocial/queue/<batch_job_id>.json`, then immediately signals `trigger_ondemand_orchestrator()` (`<= 2 s`, non-blocking) to boot **strictly `<= 1`** headless Colab notebook if idle.
- **Warm FIFO Draining & Mixed Handoff:** Submissions arriving while Colab is already running wait in `platodoomsocial/queue/` with `0` extra notebooks booted and drain sequentially in the warm session (across `30-Step Realism`, `30-Step Base / Non-Realism`, and `8-Step Turbo`). Before releasing its host POSIX `flock`, the orchestrator re-checks the queue for mixed scene/swap handoff or shutdown-window arrivals.
- **5-Minute Safety Check (`com.platodoom.social-safety-check.plist`):** Runs every `300 s`. Exits `NOOP_EMPTY_QUEUES` in `<= 3 s` (`0` Colab boots) when idle; reclaims expired leases (or fails exhausted poison leases on Server Mac with `0` GPU boots) and recovers stranded `PENDING_COMPILE` / `QUEUED` jobs automatically.
