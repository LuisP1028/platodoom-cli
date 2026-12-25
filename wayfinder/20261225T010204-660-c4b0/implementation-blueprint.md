# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261225T010204-660-c4b0`)

## FS-035 (Run 3 of 3) Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-035 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (`web/`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `platodoom/gcs_storage.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films_colab.py`, `server/`, `scripts/batch_cron_orchestrator.py`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, bundle manifest sync if any new module is added, and comprehensive tests).
- **Mandatory FS-035 Functional & Operational Contracts (§2–§5):**
  1. **Open-Access Platodoom Social `+ Create` Full Controls (§2.1):** Completely open to anyone with the link (ZERO passcode gate, ZERO per-IP rate limit), preserving MiniMax-H3 hardware/model limits (`1..9` visual, `0..3` voice `<= 15.0s`, `<= 12` total, swap `1` char + `1` video `<= 15.0s`). Upgrade Custom Scene (1 clip) with Visual Style presets + custom style + `refs/styles/` picker (FS-028), per-visual-ref Retention Analysis dropdown (`Auto`/`Full`/`Partial`/`Transfer`/`Weak`; locked `attribute_transfer` on styles; forbidden on voices & zero audio-only markers per FS-030), Render Profile (`30-Step Realism`, `30-Step Base / Non-Realism`, `8-Step Turbo`, with deterministic stylization lock-out of Realism LoRA), Dialogue toggle (auto-locked ON with voice ref per FS-031), Frames (`56/73/90/107/124f`), Aspect Ratio, and optional `Creator`/`Title`/`Description` (FS-033), plus Character Swap support.
  2. **Personal Gemini API Compilation on Server Mac (§2.2):** Compile all Social Custom Scene and Swap prompts strictly on the SSH Server Mac via the operator's personal Gemini API token (`PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key`) with ZERO `agy` CLI dependency and ZERO secrets in static `web/` files. Honor FS-028/030/031 contracts completely (`<= 45 s` hard timeout; fail-fast `0` retries on `401/402/403` with redacted errors; defer transient 5xx/timeouts to `PENDING_COMPILE`).
  3. **Canonical `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` Storage & `metadata.json` (§2.3):** Add `platodoomsocial/` to canonical GCS prefixes; assign collision-resistant unique `episode_id` anchored to creation UTC date (`YYYY-MM-DD`, immune to midnight rollover); write `metadata.json` (`schema_version`, `episode_id`, `channel_id`, `video_kind`, `creator`, `title`, `description`, `time`, `date`, `render_profile`, `source: "platodoomsocial"`, `gcs_prefix`) alongside manifest, `master_<id>.mp4`, faststart `web_<id>.mp4`, non-black `poster_<id>.jpg`, and `video_meta.json`; enqueue tickets in `platodoomsocial/queue/`; publish finished clips atomically into `feeds/catalog.json` under the user's selected `channel_id` so they appear in BOTH the main Random Feed and that channel; keep curation (`visibility`, metadata edit, `delete`) compatible with `platodoomsocial/` entries.
  4. **On-Demand Single-Notebook Server Mac Orchestrator + 5-Minute Safety Check (§2.4):** Immediately signal the Server Mac orchestrator (`<= 2 s`, non-blocking HTTP response) upon submission; strictly enforce `<= 1` active Colab notebook via atomic host-level exclusive locking; drain all waiting jobs sequentially inside the warm notebook (dynamically switching Realism / Base Zero-LoRA / Turbo LoRA per job with zero weight/prompt bleed, plus post-exit queue re-check for mixed scene/swap handoff or shutdown-window arrivals) before `runtime.unassign()` shuts Colab down on empty queue. Provide & install via `server/cloudflare_tunnel.py --install-launchd` a reboot-persistent 5-minute (`StartInterval = 300`) LaunchAgent safety check that exits `NOOP_EMPTY_QUEUES` (`<= 3 s`, `0` Colab boots) when empty and reclaims expired-lease / stranded jobs cleanly (bounded retries).
- **Runtime Verification Hygiene:** Run `node --check` on all `web/` JS modules, audit `web/` for zero leaked secrets, run comprehensive `pytest` unit/API/compiler/queue/orchestrator/notebook/launchd tests, AND boot a real local Server Mac `web_api` + static `web/` server to verify the full `+ Create` UI (Stylization, Retention dropdown, 30-step Realism / Base / 8-step Turbo, Dialogue toggle + voice auto-lock, Creator/Title/Description, submission & live status tracker) via scoped `playwright` MCP (`0` console errors). Close the browser and stop temp servers cleanly; NEVER leave `.playwright-mcp/` committed.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..034*.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_035.md`
- Refined Specification & Codebase Map: `wayfinder/20261225T010204-660-c4b0/refined-specification.md`, `wayfinder/20261225T010204-660-c4b0/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261225T010204-660-c4b0/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Design & Execution DAG — Functional Specification 035 (`platodoom-cli`)

**Run ID:** `20261225T010204-660-c4b0`  
**Owner (Stage 2 Unified Plan):** `architecture-planner`  
**Target Implementer (Stage 3 Single-Owner):** `architecture-implementer`  
**Governing Specs & Invariants:** [functional_specification_035.md](file:///Users/diesel/Desktop/platodoom-cli/functional_specification_035.md) (Run 3 of 3), [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md), [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T010204-660-c4b0/wayfinder/20261225T010204-660-c4b0/codebase-map.md), FS-028, FS-030, FS-031, FS-033, FS-034, and `RULE[user_global]`.

---

## 1. Authoritative Domain Alignment & Architectural Mandates

This architecture strictly enforces `LANGUAGE.md` vocabulary and evaluation gates (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`):

1. **Zero Secret Leakage in `{Public TikTok-Style Website}` (`web/`):** The operator's personal Gemini API key (`PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `~/.platodoom/config.json` `films.gemini_api_key`), GCP credentials, and Hugging Face token live exclusively on the SSH Server Mac (and Colab Secrets where applicable). Static `web/` files contain zero secrets and zero `agy` dependencies.
2. **Direct-to-GCS Feed Playback Unbroken:** Browsing Random Feed and Channels tabs remains 100% direct from public `{GCS Single Source of Truth}` (`feeds/catalog.json` + `platodoomsocial/<YYYY-MM-DD>/<episode_id>/web_<episode_id>.mp4` + `poster_<episode_id>.jpg`), strictly `<= 500 ms` catalog load and immune to SSH Server Mac downtime.
3. **Full `platodoom films` Parity on Open-Access `+ Create`:** Zero passcode gate, zero per-IP rate limiting; hardware/model caps preserved (`1..9` visual incl. `refs/styles/`, `0..3` voice `<= 15.0s` + `0.25s` tol, `<= 12` total; swap `1` char + `1` video `<= 15.0s`). Custom Scene exposes Visual Style presets + custom text + `refs/styles/` picker (FS-028), per-visual-ref Retention Analysis dropdown (`Auto`/`Full`/`Partial`/`Transfer`/`Weak`; locked `attribute_transfer` on styles; forbidden on voices & zero audio-only markers per FS-030), Render Profile (`30-Step Realism`, `30-Step Base / Non-Realism`, `8-Step Turbo`, with deterministic stylization lock-out of Realism LoRA), Dialogue OFF/ON toggle (auto-locked ON with voice ref per FS-031), Frames (`56/73/90/107/124f`), Aspect Ratio (`9:16`/`16:9`), and optional `Creator`/`Title`/`Description` (FS-033). Character Swap adds optional `30-Step Hero` / `8-Step Turbo` profile selection and `Creator`/`Title`/`Description`.
4. **Canonical `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` Storage & `metadata.json`:** First-class canonical GCS namespace with UTC creation-date anchoring (immune to midnight rollover), collision-resistant `episode_id` (`ps_<YYYYMMDD_HHMMSS>_<8hex>`), immediate `metadata.json` persistence, dedicated FIFO queue `platodoomsocial/queue/`, atomic projection into `feeds/catalog.json` under the selected `channel_id`, and seamless `platodoom films` curation (`visibility`, `tags`, `metadata`, `delete`, and retroactive watermark).
5. **Strict Single-Notebook On-Demand Server Mac Orchestrator + 5-Minute Safety Check:** Submission wakes the Server Mac orchestrator non-blockingly (`<= 2 s`); host-wide POSIX `fcntl.flock` strictly enforces `<= 1` active `{FIFO Batch Notebook}` at a time; warm notebooks drain mixed profiles (`realism_30step` / `base_30step` / `turbo_8step` and `swap_hero_30step` / `swap_turbo_8step`) sequentially with zero LoRA/prompt bleed; post-exit re-check handles mixed scene+swap handoff and shutdown-window race arrivals with forward-progress stagnation guards before releasing the lock; and a reboot-persistent macOS `launchd` LaunchAgent (`com.platodoom.social-safety-check.plist`, `StartInterval = 300`) runs `<= 3 s` `NOOP_EMPTY_QUEUES` when idle and reclaims/fails expired-lease jobs cleanly before booting Colab.
6. **Zero Out-of-Scope Modifications & Bundle Parity:** Zero edits to `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..034*.mts`, or stock `.sandcastle/*.md`. All changes extend existing runtime modules—zero new Python runtime modules added, keeping `platodoom/bundle.py` and `bin/platodoom.mjs` 100% in digest parity.

---

## 2. Verified Latent Root-Cause Bugs to Remediate First

Direct code inspection identified four root-cause defects that block FS-035 and MUST be fixed at the source:

| # | File & Location | Root-Cause Defect | Architectural Fix |
| :--- | :--- | :--- | :--- |
| **B1** | [batch_orchestrator.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T010204-660-c4b0/platodoom/batch_orchestrator.py#L390-L398) (`_build_channel_store`) | Calls `FilmsGCSStore(config=..., env=env)`, crashing with `TypeError: FilmsGCSStore.__init__() got an unexpected keyword argument 'config'` on every live CLI / cron / safety-check invocation! | Extract `storage.gcs_bucket`, `storage.gcs_project_id`, `storage.gcs_credentials_path` from `config` and pass `FilmsGCSStore(bucket=..., project_id=..., credentials_path=..., env=env)`. |
| **B2** | [web_api.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T010204-660-c4b0/platodoom/web_api.py#L1647-L1651) & [L1798-L1802](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T010204-660-c4b0/platodoom/web_api.py#L1798-L1802) | `FatalGeminiAuthOrBillingError` subclasses `RuntimeError`, not `FilmsError`, so `401`/`402`/`403` and missing-key errors fall into `except Exception` and silently return `HTTP 202 PENDING_COMPILE` instead of failing fast with `0` retries. | Perform `< 1 ms` upfront key check (`GEMINI_API_KEY_MISSING`, HTTP `503`) unless test `genai_client_fn` is injected; catch `FatalGeminiAuthOrBillingError` explicitly before `except Exception`, mark ticket terminal `FAILED` (`retryable=False`), update `metadata.json` status to `failed`, redact secrets (including literal key), and raise `WebApiError` with upstream status (`401`/`402`/`403`/`503`). |
| **B3** | `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Cell 5 L497–503) & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (Cell 5 L421) | Hardcode `if job_source == "website": rp_id = "realism_30step"` / `"swap_hero_30step"`, silently discarding user-selected `base_30step`, `turbo_8step`, and `swap_turbo_8step` profiles. | Delete both `if job_source == "website"` overrides completely. Honor manifest `render_profile` uniformly for `studio`, `website`, and `platodoomsocial` sources, with ComfyUI `/free` execution-cache clear on profile switch to guarantee zero LoRA bleed. |
| **B4** | [batch_queue.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T010204-660-c4b0/platodoom/batch_queue.py#L569-L573) & [create-deck.js](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261225T010204-660-c4b0/web/js/create-deck.js#L809-L824) | (a) Exhausted stale leases (`attempt_count >= max_attempts`) are counted as `stale_reclaimable_count`, causing the orchestrator to cold-boot a GPU Colab notebook just to mark a poison job `FAILED`. (b) `create-deck.js` orders `QUEUED` (0) before `PENDING_COMPILE` (1) in the live telemetry stepper. | (a) Add `reclaim_or_fail_expired_leases()` in `batch_queue.py` invoked by `batch_orchestrator.py` BEFORE booting Colab when `stale_reclaimable_count > 0` (exhausted leases fail on Server Mac with `0` GPU boots; retryable leases reclaim to `QUEUED`). (b) Fix stepper order in `create-deck.js` to `[0: Preparing Prompt, 1: Queued (#N in line), 2: Booting Renderer / Rendering, 3: Live in Feed!]`. |

---

## 3. End-to-End System Architecture & Dataflow

```mermaid
flowchart TD
    subgraph Browser["Public TikTok-Style Website (GitHub Pages — Zero Secrets)"]
        UI_Feed["Random Feed & Channels Tabs<br/>web/js/app.js, gcs-feed.js, player.js"]
        UI_Create["+ Create Console (Open Access)<br/>web/js/create-deck.js, api-client.js, create.css"]
    end

    subgraph ServerMac["SSH Server Mac (Private Secrets: Personal Gemini Key + GCP Creds)"]
        WebAPI["WebApiHTTPServer (127.0.0.1:8787)<br/>platodoom/web_api.py<br/>Cloudflare Tunnel HTTPS"]
        Compiler["Direct Gemini API Compiler<br/>platodoom/gemini_compiler.py + episode_compiler.py<br/>(Personal Key, <=45s, 0 agy CLI)"]
        Trigger["Non-Blocking Trigger (<=2s)<br/>trigger_ondemand_orchestrator()"]
        LaunchD["macOS launchd (StartInterval=300)<br/>com.platodoom.social-safety-check.plist"]
        Orch["Single-Session Orchestrator<br/>platodoom/batch_orchestrator.py<br/>POSIX fcntl.flock (<=1 Colab) + Post-Exit Recheck"]
    end

    subgraph GCS["GCS Single Source of Truth (gs://platodoom-films/ — Bucket Public-Read + CORS)"]
        Refs["refs/{people,assets,scenes,styles,voices,videos}/<br/>channels/<cid>/{sets,music}/"]
        SocialEp["platodoomsocial/<YYYY-MM-DD>/<episode_id>/<br/>metadata.json | episode.json / swap_job.json<br/>master_<id>.mp4 | web_<id>.mp4 | poster_<id>.jpg | video_meta.json"]
        SocialQ["platodoomsocial/queue/<batch_job_id>.json<br/>(+ archive/<YYYY-MM>/<id>.json)"]
        StudioQ["queue/{episodes,swap}/<batch_job_id>.json"]
        Catalog["feeds/catalog.json (Atomic CAS)"]
    end

    subgraph Colab["Google Colab Pro+ (Strictly <=1 Active Warm Notebook)"]
        EpNB["MiniMax_H3_Episode_Batch.ipynb<br/>3-Way Graph: Realism / Base Zero-LoRA / Turbo<br/>/free cache hygiene + runtime.unassign()"]
        SwNB["MiniMax_H3_Character_Swap_Batch.ipynb<br/>SAM 3.1 + H3 Relay 2.0 (Hero 30 / Turbo 8)<br/>/free cache hygiene + runtime.unassign()"]
    end

    UI_Feed -->|"Direct Public HTTPS (<=500ms, 0 Server Mac dep)"| Catalog
    UI_Feed -->|"Direct Byte-Range MP4 / Poster"| SocialEp

    UI_Create -->|"GET /api/web/library (incl. refs/styles + presets)"| WebAPI
    UI_Create -->|"POST /api/web/submit/{scene,swap}"| WebAPI
    WebAPI -->|"Read refs + channel media"| Refs
    WebAPI -->|"1. Validate caps/style/retention/dialogue/profile (400)"| Compiler
    WebAPI -->|"2. Write metadata.json + Enqueue PENDING_COMPILE"| SocialEp
    WebAPI -->|"2b. Ticket (bj_* covering metadata)"| SocialQ
    Compiler -->|"3. Publish manifest (episode.json / swap_job.json)"| SocialEp
    Compiler -->|"4. Atomic CAS PENDING_COMPILE -> QUEUED"| SocialQ
    WebAPI -->|"5. Non-blocking wake-up (<=2s)"| Trigger
    Trigger -->|"If flock idle -> detached Popen"| Orch
    LaunchD -->|"Every 300s (<=3s NOOP if empty)"| Orch

    Orch -->|"Sweep PENDING_COMPILE + Reclaim/Fail Expired Leases"| SocialQ
    Orch -->|"Inspect Demand (O(hot), 0 get_json)"| StudioQ
    Orch -->|"Launch <=1 Headless Selenium Worker"| EpNB
    Orch -->|"Mixed Handoff on Post-Exit Recheck"| SwNB

    EpNB -->|"FIFO OCC Claim across platodoomsocial/queue + queue/episodes"| SocialQ
    EpNB -->|"Write master/web/poster/video_meta + Update metadata.json"| SocialEp
    EpNB -->|"Atomic CAS Project under user channel_id"| Catalog
    SwNB -->|"FIFO OCC Claim across platodoomsocial/queue + queue/swap"| SocialQ
    SwNB -->|"Write master/web/poster/video_meta + Update metadata.json"| SocialEp
    SwNB -->|"Atomic CAS Project under user channel_id"| Catalog

    UI_Create -->|"Poll GET /api/web/jobs/<id> -> WATCH VIDEO"| WebAPI
```

### 3.1 End-to-End State Transitions & Midnight-Rollover Safety

1. **Creation Timestamp Anchor:** At submission arrival on `WebApiService`, `generate_social_episode_id()` generates `(episode_id, utc_date, utc_iso)` once:
   - `episode_id`: `ps_<YYYYMMDD_HHMMSS>_<8hex>` (32 bits CSPRNG entropy per second; globally unique and URL-safe; recognized by `_TECHNICAL_VIDEO_ID_RE` so raw IDs never leak as display titles).
   - `utc_date`: `YYYY-MM-DD` (UTC).
   - `gcs_output_prefix`: `platodoomsocial/<YYYY-MM-DD>/<episode_id>` — persisted identically on `metadata.json`, `BatchJobRecord.gcs_output_prefix`, `episode.json` / `swap_job.json`, `video_meta.json`, and `feeds/catalog.json` (`gcs_prefix` + `meta_path`). Even if a clip is submitted at `23:58 UTC` and finishes rendering at `00:12 UTC`, every single artifact lands in the original creation-date folder.
2. **Topological Commit Order (Submission):**
   - Step A: Strict fail-fast validation (HTTP `400` on invalid caps, retention markers, style+realism contradiction, dialogue/frames/swap rules) + upfront Gemini key presence check (`503` if unconfigured and no test stub). **Zero GCS writes occur on validation or missing-key rejection.**
   - Step B: Write initial `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` (`status: "compiling"`).
   - Step C: Create `platodoomsocial/queue/<batch_job_id>.json` in `PENDING_COMPILE` (`ifGenerationMatch=0`) with `source="platodoomsocial"`, `gcs_output_prefix`, `metadata_object_path`, `episode_date`, `render_profile_id`, and covering `bj_*` metadata.
   - Step D: Inline Gemini API compilation (`<= 45 s`, zero `agy` CLI):
     - **Success:** Publish manifest to `platodoomsocial/<YYYY-MM-DD>/<episode_id>/{episode|swap_job}.json` → CAS queue ticket `PENDING_COMPILE → QUEUED` → update `metadata.json` `status: "queued"` → invoke non-blocking `trigger_ondemand_orchestrator()` (`<= 2 s`) → return HTTP `200`.
     - **Fatal Gemini Auth/Billing (`FatalGeminiAuthOrBillingError` 401/402/403):** Mark ticket terminal `FAILED` (`retryable=False`, `0` retries), update `metadata.json` `status: "failed"`, redact secrets, return HTTP `401`/`402`/`403` immediately.
     - **Structural Validation Error (`FilmsValidationError` / 4xx `FilmsError`):** Mark ticket terminal `FAILED` (`retryable=False`), update `metadata.json` `status: "failed"`, return HTTP `4xx`.
     - **Transient Error (429/5xx/timeout):** Leave ticket in `PENDING_COMPILE` (`compile_deferred=True`), return HTTP `202` (picked up automatically on next 5-minute safety check).
3. **Topological Commit Order (Warm Colab Render Completion):**
   - Step A: Render clip(s) / swap windows with active `BatchLeaseHeartbeat` + fence token check before publish.
   - Step B: Upload `master_<episode_id>.mp4` (for BOTH scene and swap under `platodoomsocial/`), `web_<episode_id>.mp4` (H.264/AAC `+faststart`), and non-black `poster_<episode_id>.jpg` (`<= 150 KiB`) into `{gcs_output_prefix}/`.
   - Step C: Authoritative CAS on `{gcs_output_prefix}/video_meta.json` (preserving operator metadata edits if any).
   - Step D: CAS update on `{gcs_output_prefix}/metadata.json` populating final media paths, dimensions, duration, `status: "completed"`, `updated_at` while preserving all 12 mandatory FS-035 keys.
   - Step E: Atomic CAS projection into `feeds/catalog.json` under the user's selected `channel_id` (making the clip immediately visible in BOTH the Random Feed AND that Channel).
   - Step F: Fenced `complete_batch_job` (`state: "COMPLETED"`, `outputs` populated). Loop claims next FIFO job until empty → emits `PLATODOOM_BATCH_RECEIPT_JSON:` → executes `runtime.unassign()` within `<= 30 s`.

---

## 4. Physical Budgets, Latency & Complexity Verification

| Operation | GCS / Network Roundtrips | Memory / Concurrency Bound | Latency Budget & Empirical Expectation |
| :--- | :--- | :--- | :--- |
| `GET /api/web/library?channel_id=<cid>` | 2 parallel `list_objects` (`refs/` incl. `refs/styles/` + channel `sets`/`music`); `0` manifest GETs | `O(ref_count)` | `< 500 ms` |
| `POST /api/web/submit/{scene,swap}` | 2 small JSON PUTs + 1 Gemini API call + 1 manifest PUT + 1 queue CAS + 0-RTT local trigger | Streaming uploads `<= 1 MiB` buffer, `<= 16 MiB` steady-state RAM | p50 `~4–15 s`, hard cap `<= 45 s` (never blocks on Colab) |
| On-demand orchestrator wake-up | `0` network calls (`is_orchestrator_locked` local `flock` + detached `Popen`) | Strictly `<= 1` active Colab notebook via POSIX `flock` | `~20–50 ms` (strictly `<= 2.0 s`) |
| 5-min safety check (lock held) | `0` GCS calls, `0` Colab boots | Non-blocking `flock` check | `< 50 ms` (`SKIPPED_OVERLAP`) |
| 5-min safety check (idle, empty queues) | `3` parallel `list_objects(..., delimiter="/")` (`platodoomsocial/queue/`, `queue/episodes/`, `queue/swap/`); `0` `get_json` reads | `O(active_hot_set)` (`archive/` excluded via delimiter) | `~150–400 ms` (strictly `<= 3.0 s`, `0` GPU credits) |
| 5-min safety check (exhausted stale lease) | `1` CAS to `FAILED` on Server Mac (`0` Colab boots) | Bounded `max_transient_retries = 2` (`max_attempts = 3`) | `< 500 ms`, `0` wasted GPU units |
| Warm Colab consecutive job render | `0 s` cold boot; `< 1 s` `/free` cache clear only on profile switch | Base 21 GB MiniMax-H3 stays resident; `runtime.unassign()` `<= 30 s` after empty queue | First job: 3–6m warm-up + 45s (`turbo_8step`) / 10–12m (`30-step`); subsequent jobs: `0 s` cold-boot |
| Public Feed & Channel playback | Direct public GCS `feeds/catalog.json` + byte-range MP4 | `<= 3` mounted `<video>` elements | `<= 500 ms` catalog load, `0` Server Mac dependency |

---

## 5. Discrete Modules, Functions & Exact Data Contracts

### 5.1 Module 1: Canonical `platodoomsocial/` Storage, `metadata.json` & Curation (`platodoom/gcs_storage.py`, `platodoom/channels.py`, `platodoom/watermark.py`)

#### `platodoom/gcs_storage.py`
1. **Constants & Regexes:**
   - Update `CANONICAL_GCS_PREFIXES` (`L52`): add `"platodoomsocial/"` → `("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/", "platodoomsocial/")`.
   - Add:
     - `SOCIAL_NAMESPACE_PREFIX: str = "platodoomsocial"`
     - `SOCIAL_QUEUE_PREFIX: str = "platodoomsocial/queue/"`
     - `SOCIAL_EPISODE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{3,79}$")`
     - `SOCIAL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")`
     - `SOCIAL_EPISODE_PREFIX_RE = re.compile(r"^platodoomsocial/(\d{4}-\d{2}-\d{2})/([a-z0-9][a-z0-9_-]{3,79})$")`
   - Update `_TECHNICAL_VIDEO_ID_RE` (`L85`): `re.compile(r"^(?:ep|swap|job|clip|ps)_[0-9a-z_-]+$", re.IGNORECASE)` so `ps_...` slugs never leak as human display titles.
2. **New Pure Functions & Storage Helpers:**
   - `generate_social_episode_id(*, created_dt: Optional[datetime] = None) -> Tuple[str, str, str]`
     - Returns `(episode_id, utc_date, utc_iso_time)` where `dt = created_dt.astimezone(timezone.utc) if created_dt else datetime.now(timezone.utc)`, `utc_date = dt.strftime("%Y-%m-%d")`, `utc_iso_time = dt.strftime("%Y-%m-%dT%H:%M:%SZ")`, `episode_id = f"ps_{dt.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"`.
   - `build_social_episode_prefix(episode_id: str, utc_date: str) -> str`
     - Validates `SOCIAL_DATE_RE.fullmatch(utc_date)` and `SOCIAL_EPISODE_ID_RE.fullmatch(episode_id)` (raising `GCSStorageError("INVALID_OBJECT_PATH", ..., status_code=400)` on violation). Returns `f"platodoomsocial/{utc_date}/{episode_id}"`.
   - `build_social_metadata_doc(*, episode_id: str, channel_id: str, video_kind: str, creator: Optional[str], title: Optional[str], description: Optional[str], time_iso: str, date_str: str, render_profile: str, gcs_prefix: str, source: str = "platodoomsocial", status: str = "queued", extra_fields: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]`
     - Strict FS-035 §2.3.2 JSON schema (exact mandatory keys + sanitized FS-033 metadata strings):
       ```json
       {
         "schema_version": 1,
         "episode_id": "ps_20261224_143012_a1b2c3d4",
         "channel_id": "knightcore",
         "video_kind": "scene",
         "creator": "",
         "title": "",
         "description": "",
         "time": "2026-12-24T14:30:12Z",
         "date": "2026-12-24",
         "render_profile": "base_30step",
         "source": "platodoomsocial",
         "gcs_prefix": "platodoomsocial/2026-12-24/ps_20261224_143012_a1b2c3d4",
         "status": "queued",
         "updated_at": "2026-12-24T14:30:12Z"
       }
       ```
   - `write_social_metadata_json(gcs: FilmsGCSStore, *, gcs_output_prefix: str, updates: Mapping[str, Any]) -> Tuple[Dict[str, Any], str]`
     - Validates `f"{gcs_output_prefix.rstrip('/')}/metadata.json"` and performs `gcs.cas_update_json(...)`, merging into any existing document so immutable submission-time anchors (`schema_version`, `episode_id`, `date`, `time`, `source="platodoomsocial"`, `gcs_prefix`) are preserved while media pointers, `status`, `render_profile`, or operator-edited `creator`/`title`/`description` update atomically.
   - `_resolve_video_storage_prefix(gcs: FilmsGCSStore, *, channel_id: str, video_id: str, video_kind: str) -> str`
     - Reads `feeds/catalog.json` (default `{}`), locates `(channel_id, video_id, video_kind)`: extracts `entry["gcs_prefix"]`, else parent directory of `entry["meta_path"]` or `entry["web_video_path"]` (validated via `_validate_gcs_prefix`). Falls back to `_video_prefix_for_kind(channel_id, video_id, video_kind)` (`channels/{cid}/{episodes|jobs}/{vid}`).
3. **Updated Existing Functions:**
   - `_build_catalog_entry_from_meta(meta: Mapping[str, Any], *, meta_path: str) -> Dict[str, Any]`:
     - Add `"gcs_prefix": str(meta.get("gcs_prefix") or meta_path.rsplit("/", 1)[0])` alongside existing `"meta_path"`, `"source"`, `"creator"`, `"title"`, `"description"`, `"web_video_path"`, `"poster_path"`.
   - `package_rendered_video_for_web(..., gcs_output_prefix: Optional[str] = None, render_profile: Optional[str] = None) -> Dict[str, Any]`:
     - Compute `prefix = _validate_gcs_prefix(gcs_output_prefix).rstrip("/") if gcs_output_prefix else _video_prefix_for_kind(channel_id, video_id, kind_norm)`.
     - Store `"gcs_prefix": prefix` on `video_meta.json`.
     - If `prefix.startswith("platodoomsocial/")`: also CAS-update `{prefix}/metadata.json` with final media pointers (`master_video_path`, `watermarked_video_path`, `web_video_path`, `poster_path`, `video_meta_path`, `watermarked`, `aspect_ratio`, `width`, `height`, `fps`, `duration_sec`, `status: "completed"`, `updated_at`, plus `render_profile` if provided, and winning `creator`/`title`/`description`).
     - Include `"gcs_prefix": prefix` and `"metadata_path": f"{prefix}/metadata.json" if prefix.startswith("platodoomsocial/") else None` in return dict.
   - `curate_catalog_video(...)`:
     - Replace hardcoded `prefix = _video_prefix_for_kind(cid, vid, kind_norm)` with `prefix = _resolve_video_storage_prefix(gcs, channel_id=cid, video_id=vid, video_kind=kind_norm)`.
     - On `set_metadata`: if `prefix.startswith("platodoomsocial/")`, also sync `creator`/`title`/`description`/`updated_at` to `{prefix}/metadata.json` in the post-CAS parallel pool (preserving existing `<= 3` JSON write budget on legacy `channels/` entries!).
     - On `delete`: reverse-topological deletion removes from `feeds/catalog.json` FIRST, deletes `{prefix}/video_meta.json`, then deletes ALL remaining objects under `f"{prefix}/"` (including `metadata.json`, `episode.json`/`swap_job.json`, `master_*.mp4`, `web_*.mp4`, `poster_*.jpg`).

#### `platodoom/channels.py`
1. `_collect_object_path_from_ref()` (`L8975`): add `"platodoomsocial/"` to recognized object-path prefixes.
2. `publish_episode_manifest(self, channel_id: str, manifest: Mapping[str, Any], *, gcs_output_prefix: Optional[str] = None)` (`L9088`):
   - When `gcs_output_prefix` is provided: normalize/strip trailing `/`, validate `f"{clean_prefix}/episode.json"` via `validate_gcs_object_path`, preserve `"gcs_output_prefix": clean_prefix` and `"source"` on published manifest, write `episode.json` at `f"{clean_prefix}/episode.json"`, and return `"gcs_output_prefix": clean_prefix`. Default behavior (`None`) remains `channels/{cid}/episodes/{ep_id}/episode.json`.
3. `publish_swap_job_manifest(self, channel_id: str, manifest: Mapping[str, Any], *, gcs_output_prefix: Optional[str] = None)` (`L9391`):
   - Same optional `gcs_output_prefix` support writing `f"{clean_prefix}/swap_job.json"` and preserving `"gcs_output_prefix"` and `"source"`.
4. `list_episodes()` (`L8716`) & `list_swap_jobs()` (`L9131`):
   - After building records from `channels/{cid}/{episodes|jobs}/`, iterate remaining `catalog_by_vid` entries matching `channel_id` and `video_kind` (`"scene"` for `list_episodes`, `"swap"` for `list_swap_jobs`) whose `video_id` is not in `grouped` (specifically entries stored under `platodoomsocial/`). Emit fully populated episode/swap records hydrated from the catalog entry (`object_prefix`, `meta_path`, `source="platodoomsocial"`, `creator`, `title`, `description`, `hidden`, `tags`, `aspect_ratio`, `web_video_object_path`, `poster_object_path`, `master_object_path`, `preview_video_url`, `is_rendered=True`) with zero extra GCS roundtrips so `platodoom films` curation manages Social clips natively.

#### `platodoom/watermark.py`
1. Add `_SOCIAL_OBJECT_RE = re.compile(r"^platodoomsocial/(\d{4}-\d{2}-\d{2})/([^/]+)/([^/]+)$")` alongside `_EPISODE_OBJECT_RE` and `_SWAP_JOB_OBJECT_RE` (`L1037`).
2. In `apply_watermark_on_gcs_object()`: match `_SOCIAL_OBJECT_RE`, compute `eff_output_prefix = f"platodoomsocial/{m.group(1)}/{m.group(2)}"`, load `{eff_output_prefix}/video_meta.json` (and fallback `{eff_output_prefix}/metadata.json`) to resolve `channel_id` / `video_kind` if omitted, and forward `gcs_output_prefix=eff_output_prefix` to `package_rendered_video_for_web()`.

---

### 5.2 Module 2: Unified FIFO Queue Engine & Server-Side Stale-Lease Reclamation (`platodoom/batch_queue.py`)

1. **Constants & Path Helpers:**
   - Update `VALID_JOB_SOURCES`: `("studio", "website", "platodoomsocial")`.
   - Add:
     - `SOCIAL_QUEUE_NAMESPACE: str = "platodoomsocial"`
     - `SOCIAL_QUEUE_PREFIX: str = "platodoomsocial/queue/"`
     - `VALID_QUEUE_SCOPES: Tuple[str, ...] = ("all", "platodoomsocial", "studio")`
   - Update `job_object_path(queue_kind: str, batch_job_id: str, *, queue_namespace: str = "studio") -> str`:
     - If `queue_namespace == "platodoomsocial"`: return `f"platodoomsocial/queue/{jid}.json"`.
     - Else: return `f"queue/{qkind}/{jid}.json"`.
   - Update `archive_object_path(queue_kind: str, batch_job_id: str, *, timestamp_iso: Optional[str] = None, queue_namespace: str = "studio") -> str`:
     - If `queue_namespace == "platodoomsocial"`: return `f"platodoomsocial/queue/archive/{ym}/{jid}.json"`.
     - Else: return `f"queue/{qkind}/archive/{ym}/{jid}.json"`.
   - Add `queue_prefixes_for_scope(queue_kind: str, *, queue_scope: str = "all") -> Tuple[str, ...]`:
     - `"platodoomsocial"` → `("platodoomsocial/queue/",)`
     - `"studio"` → `(f"queue/{qkind}/",)`
     - `"all"` → `("platodoomsocial/queue/", f"queue/{qkind}/")`
2. **Schema & Covering Metadata Extensions:**
   - Update `_normalize_and_sync_job_record(raw)`:
     - Preserve optional fields cleanly:
       - `queue_namespace`: `"platodoomsocial"` if `source == "platodoomsocial"` or `raw.get("queue_namespace") == "platodoomsocial"`, else `"studio"`.
       - `gcs_output_prefix`: `Optional[str]` (e.g., `"platodoomsocial/2026-12-24/ps_..."`).
       - `metadata_object_path`: `Optional[str]` (e.g., `"platodoomsocial/2026-12-24/ps_.../metadata.json"`).
       - `episode_date`: `Optional[str]` (e.g., `"2026-12-24"`).
     - Default `checkpoint_prefix`: prefer `f"{gcs_output_prefix.rstrip('/')}/"` when `gcs_output_prefix` is set, falling back to `channels/{channel_id}/{episodes|jobs}/{target_id}/`.
   - Update `build_job_custom_metadata(job)`:
     - Include compact keys (`< 520 B` total, well within GCS 8 KiB custom metadata limit): existing `bj_*` keys plus `"bj_ns": str(norm["queue_namespace"])` and `"bj_prefix": str(norm.get("gcs_output_prefix") or "")[:120]`.
   - Update `_extract_index_summary_from_list_item(gcs, item)`:
     - Infer `queue_kind` from `meta.get("bj_queue") or meta.get("bj_kind")`, falling back to `"swap"` if path starts with `"queue/swap/"` or basename starts with `"bjs_"`, else `"episodes"`.
     - Populate `"queue_namespace": "platodoomsocial" if obj_path.startswith("platodoomsocial/queue/") else "studio"`.
3. **Dual-Prefix Demand Inspection, Listing, Claiming, Resolution & Archiving:**
   - `inspect_queues_demand(gcs, *, now_epoch=None, queue_scope="all") -> Dict[str, Any]`:
     - Execute parallel `list_objects(..., delimiter="/")` across the exact prefixes needed by `queue_scope` (at most 3 parallel calls for `"all"`: `platodoomsocial/queue/`, `queue/episodes/`, `queue/swap/`; 1 call for `"platodoomsocial"`).
     - Partition `platodoomsocial/queue/` items by `s["queue_kind"]` (`"episodes"` vs `"swap"`).
     - **Track exhausted vs. retryable stale leases accurately** (`attempt_count < max_attempts` vs `>= max_attempts`) AND include `earliest_queued_at` per queue kind + `eligible_signatures` (`[(batch_job_id, generation, state)]`) for global FIFO ordering and stagnation detection!
   - `list_batch_queue_jobs(gcs, *, queue_kind=None, include_completed=True, limit=200, now_epoch=None, queue_scope="all")`:
     - Merges items across `platodoomsocial/queue/` and `queue/{episodes|swap}/`, preserving strict global FIFO sort `(queued_at, batch_job_id)`.
   - `claim_next_fifo_job(gcs, queue_kind, *, worker_id, lease_ttl_sec=DEFAULT_LEASE_TTL_SEC, now_epoch=None, queue_scope="all")`:
     - Scans prefixes from `queue_prefixes_for_scope(qkind, queue_scope=queue_scope)`, filters `platodoomsocial/queue/` items to `s["queue_kind"] == qkind`, sorts globally ascending by `(queued_at, batch_job_id)`, and OCC-claims via `ifGenerationMatch`.
   - `resolve_batch_job_location(gcs, batch_job_id, *, queue_kind=None) -> Tuple[QueueKind, str]`:
     - Probes `platodoomsocial/queue/{jid}.json` FIRST (or alongside `queue/{qk}/{jid}.json`). When found in `platodoomsocial/queue/`, determines `qkind` from custom metadata `bj_queue`/`bj_kind` (or `bjs_` prefix / JSON fallback).
   - `archive_expired_terminal_jobs(gcs, *, older_than_hours=..., max_to_archive=50, now_epoch=None, queue_scope="all")`:
     - Compacts expired terminal jobs in `platodoomsocial/queue/` → `platodoomsocial/queue/archive/<YYYY-MM>/<id>.json` AND `queue/{episodes|swap}/` → `queue/{episodes|swap}/archive/<YYYY-MM>/<id>.json`.
4. **Updated Enqueue & Transition Functions:**
   - `enqueue_website_submission_job(gcs, *, queue_kind, channel_id, submission_payload, submission_id=None, submission_object_path=None, max_transient_retries=DEFAULT_MAX_TRANSIENT_RETRIES, queue_namespace="studio", source="website", gcs_output_prefix=None, metadata_object_path=None, episode_date=None)`:
     - Derive `rp_id` from `submission_payload.get("render_profile")` (supporting string or dict `{profile_id}`), defaulting to `"swap_hero_30step"` (swap) or `"realism_30step"` (episodes) — **NO LONGER hardcoding `realism_30step`/`swap_hero_30step`**!
     - Write ticket to `job_object_path(qkind, jid, queue_namespace=eff_ns)` with `source=eff_source`, `gcs_output_prefix`, `metadata_object_path`, `episode_date`, `checkpoint_prefix=f"{gcs_output_prefix}/"` (if set).
   - `transition_compiled_job_to_queued(store, batch_job_id, *, queue_kind, compiled_manifest, job_object_path_override=None)`:
     - Resolves actual ticket location via `job_object_path_override` or `resolve_batch_job_location(gcs, jid, queue_kind=qkind)` (handles both `platodoomsocial/queue/` and `queue/{qkind}/` seamlessly!).
     - Reads `gcs_output_prefix = existing.get("gcs_output_prefix") or compiled_manifest.get("gcs_output_prefix")` and passes `gcs_output_prefix=gcs_output_prefix` into `store.publish_episode_manifest(...)` / `store.publish_swap_job_manifest(...)`.
     - Sets `checkpoint_prefix = f"{gcs_output_prefix.rstrip('/')}/"` when present.
5. **New Server-Side Stale-Lease Reclamation Helper (Fixes B4a):**
   - `reclaim_or_fail_expired_leases(gcs: FilmsGCSStore, *, queue_scope: str = "all", now_epoch: Optional[float] = None) -> Dict[str, Any]`
     - Invoked by `batch_orchestrator.py` ONLY when `stale_reclaimable_count > 0`.
     - For each stale-leased job (`state in ACTIVE_LEASED_STATES and 0 < lease_expires_epoch < eff_now`):
       - **If `attempt_count >= max_attempts`:** CAS-transitions directly to terminal `FAILED` (`code="LEASE_EXPIRED_MAX_RETRIES"`, `retryable=False`) on the Server Mac (`0` Colab boots wasted!).
       - **If `attempt_count < max_attempts`:** CAS-transitions to `QUEUED` (preserving original `queued_at` & `completed_clips`, clearing `lease`, appending `{"outcome": "STALE_LEASE_RECLAIMED", "timestamp": now_iso}` to `attempts.history`).
     - Returns `{"reclaimed_count": int, "failed_count": int, "reclaimed_job_ids": [...], "failed_job_ids": [...]}`.

---

### 5.3 Module 3: Personal Gemini API Prompt Compiler (`platodoom/gemini_compiler.py`)

Zero `agy` CLI dependency; uses `resolve_compiler_gemini_api_key()` (`PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `~/.platodoom/config.json` `films.gemini_api_key`) and `invoke_gemini_structured_json()` (`<= 45 s` hard ceiling).

1. **Updated `_extract_visual_refs_from_submission(submission: Mapping[str, Any]) -> List[Dict[str, Any]]`:**
   - Include `("styles", "style", "styles")` alongside `people`/`subjects`, `assets`/`items`, `sets`.
   - Preserve `retention_mode` / `retention_override` on every visual ref; lock `kind == "style"` / `refs/styles/` refs to `retention_mode = "attribute_transfer"`.
2. **Updated `compile_website_custom_scene_submission(...)` (`L629`):**
   - Extract `visual_refs` (incl. `refs/styles/`) and `voice_refs`; enforce `validate_clip_reference_caps(visual_refs, voice_refs)` (FS-030 retention + audio-only rejection + voice no-override + `1..9`/`0..3`/`<= 12` caps).
   - Resolve `eff_visual_style = resolve_visual_style(episode_style=submission.get("visual_style"), channel_default_style=ch_manifest.get("default_visual_style"), has_style_reference=bool(style_slots), style_ref_slots=style_slots)`.
   - Resolve `requested_rp = submission.get("render_profile")`:
     - If `eff_visual_style["is_stylized"]` and caller explicitly requested a realism profile (`realism_30step` / alias): raise `FilmsValidationError("STYLIZED_REALISM_CONFLICT", ..., status_code=400)`.
     - Resolve effective `render_profile` via `resolve_effective_render_profile_for_style(requested_rp or ("base_30step" if eff_visual_style["is_stylized"] else "realism_30step"), visual_style=eff_visual_style, channel_id=cid, env=env, strict=True)`.
   - Resolve `num_frames`: validate against `VALID_CLIP_NUM_FRAMES` (`56`, `73`, `90`, `107`, `124`, default `124`).
   - Resolve `dialogue_mode`: validate via `validate_dialogue_mode(...)`, unconditionally upgrading to `"dialogue_allowed"` when `len(voice_refs) >= 1` (FS-031).
   - Call `compile_single_custom_clip(..., render_profile=render_profile, visual_style=eff_visual_style, aspect_ratio=aspect_ratio, dialogue_mode=eff_dialogue_mode, music_mode=music_mode, num_frames=num_frames, compiler_backend="gemini", timeout_sec=min(HARD_COMPILE_TIMEOUT_SEC, ...), genai_client_fn=genai_client_fn)`.
   - Populate `raw_manifest`:
     - `source`: `str(submission.get("source") or "website")` (`"platodoomsocial"` for Social submissions).
     - `gcs_output_prefix`: `submission.get("gcs_output_prefix")` (when provided).
     - `visual_style`: `compiled_res["visual_style"]`.
     - `render_profile`: `compiled_res["render_profile"]` (effective `realism_30step` / `base_30step` / `base_20step` / `turbo_8step`).
     - `ref_image_size`: `compiled_res.get("ref_image_size") or "match"`.
     - `dialogue_mode`: effective `eff_dialogue_mode` (post voice-ref auto-lock!).
     - `assets.styles`: `[copy.deepcopy(r) for r in bound_refs if r.get("kind") == "style"]`.
     - `video_spec.width` / `height` matching resolved `render_profile` & `aspect_ratio` (e.g., `768x1344` for 9:16 30-step, `544x960` or resolved profile dims for Turbo — matching `resolve_aspect_ratio_dimensions(aspect_ratio, render_profile=compiled_res["render_profile"])`!).
   - Validate via `validate_episode_manifest(raw_manifest, strict_profile=True, gcs_bucket=bucket)` and `store.validate_episode_assets_on_gcs(validated_ep)`.
   - Preserve `validated_ep["source"]` and `validated_ep["gcs_output_prefix"]` (if set) on the returned manifest.
3. **Updated `compile_website_swap_submission(...)` (`L785`):**
   - Extract optional `requested_swap_rp = submission.get("render_profile") or "swap_hero_30step"` (if dict, extract `profile_id`).
   - Resolve via `resolve_character_swap_profile(requested_swap_rp, strict=True)` (supports `"swap_hero_30step"` and `"swap_turbo_8step"`; fails fast HTTP `400` on invalid/realism profiles; guarantees zero `r34l1sm`!).
   - Preserve `source = str(submission.get("source") or "website")` and `gcs_output_prefix = submission.get("gcs_output_prefix")` on validated swap manifest.
4. **Updated `sweep_pending_compile_jobs(...)` (`L1037`):**
   - Accept optional `queue_scope: str = "all"`.
   - Scan `PENDING_COMPILE` items across BOTH `platodoomsocial/queue/` and `queue/{episodes|swap}/` (honoring `queue_scope`).
   - Pass `job_object_path_override=obj_path` to `transition_compiled_job_to_queued(...)`.
   - When a `platodoomsocial` job transitions to `QUEUED` or `FAILED`, update its `{gcs_output_prefix}/metadata.json` `status` cleanly (`"queued"` / `"failed"`).

---

### 5.4 Module 4: SSH Server Mac Public Web API (`platodoom/web_api.py`)

1. **Redaction Hardening (`_redact_secrets`):**
   - Extend `_redact_secrets(text: str, extra_secrets: Sequence[str] = ()) -> str` so in addition to `AIza...` / `ya29....`, any configured `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` literal (if `len >= 8`) is unconditionally replaced with `[REDACTED]` in all error responses and logs!
2. **`WebApiService.__init__` Injection Point:**
   - Add optional `orchestrator_trigger_fn: Optional[Callable[..., Dict[str, Any]]] = None` parameter (default `None` → dispatches to `platodoom.batch_orchestrator.trigger_ondemand_orchestrator` unless `PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR=1`).
3. **`GET /api/web/library?channel_id=<cid>` (`get_library`):**
   - Include:
     - `"styles"`: enriched `categories.get("styles") or []` (`kind="style"`, `category="styles"`, `locked_retention_mode="attribute_transfer"`)
     - `"visual_style_presets"`: `list_visual_style_presets()`
     - `"render_profiles"`: `{"scene": [...3 profiles...], "swap": [...2 profiles...]}`
     - `"frame_options"`: `[56, 73, 90, 107, 124]`
     - `"retention_modes"`: `[{"id": "auto", "label": "Auto"}, {"id": "fully_preserved", "label": "Full"}, {"id": "partially_preserved", "label": "Partial"}, {"id": "attribute_transfer", "label": "Transfer"}, {"id": "weak_reference", "label": "Weak"}]`
4. **`_normalize_scene_submission_payload(payload)`:**
   - Extract `styles` alongside `people`/`assets`/`sets` (or unified `visual_refs`).
   - Validate per-ref retention rules strictly (FS-030):
     - On `kind == "style"` / `refs/styles/`: reject any explicit retention value other than `None`/`""`/`"auto"`/`"attribute_transfer"` with HTTP `400 INVALID_RETENTION_MODE`; lock to `"attribute_transfer"`.
     - On other visual refs: validate via `validate_visual_retention_mode(..., allow_auto=True)` (rejects audio-only markers `fully_copy`, `partially_copy`, `reference` HTTP `400`).
     - On voice refs: reject any `retention_mode`/`retention_override` HTTP `400`.
     - Run `validate_clip_reference_caps(visual_refs, voice_refs)`.
   - Resolve `visual_style` (`resolve_visual_style`) and `render_profile`:
     - Normalize aliases (`base_zero_lora` → `base_30step`, etc.); validate via `resolve_render_profile(..., strict=True, channel_kind="ref2va")`.
     - **Contradiction Gate (FS-035 §4.5):** If `eff_visual_style["is_stylized"]` and caller explicitly requested `realism_30step` (or realism alias) → raise `WebApiValidationError("STYLIZED_REALISM_CONFLICT", ..., status_code=400)`. If stylized and `render_profile` omitted → default `"base_30step"`. If photorealistic and omitted → default `"realism_30step"`.
   - Validate `dialogue_mode` (accept bool / `"on"` / `"off"` / `"dialogue_allowed"` / `"non_verbal_only"`; HTTP `400` on invalid value; auto-lock `"dialogue_allowed"` if `len(voice_refs) >= 1`).
   - Validate `num_frames` strictly against `VALID_CLIP_NUM_FRAMES = (56, 73, 90, 107, 124)` (default `124`; HTTP `400 INVALID_NUM_FRAMES` on invalid value).
   - Lock `clip_count = 1`.
   - Return normalized payload containing `visual_style`, `render_profile` (canonical `profile_id`), `dialogue_mode`, `num_frames`, `visual_references`, `voice_references`, `music`, `scenario`, `creator`, `title`, `description`, `source: "platodoomsocial"`.
5. **`_normalize_swap_submission_payload(payload)`:**
   - Keep strict single-character (`1` char + `1` video `<= 15.0s` + required `target_description`) invariants.
   - Accept optional `render_profile` (`"swap_hero_30step"` default or `"swap_turbo_8step"`), validated via `resolve_character_swap_profile(..., strict=True)` (HTTP `400` on invalid/realism profile).
   - Set `source: "platodoomsocial"`.
6. **`submit_custom_scene(payload)` & `submit_character_swap(payload)`:**
   - Upfront key presence check (`< 1 ms`): if `self._genai_client_fn is None` and `not resolve_compiler_gemini_api_key(env=self._env)[0]`: raise `WebApiError("GEMINI_API_KEY_MISSING", "Personal Gemini API key is not configured on the Server Mac.", status_code=503)` immediately (`0` retries, `0` junk GCS files).
   - Generate `(episode_id, utc_date, utc_iso) = generate_social_episode_id()` and `gcs_output_prefix = build_social_episode_prefix(episode_id, utc_date)`.
   - Attach `episode_id` (and `job_id = episode_id` for swap), `target_id = episode_id`, `date = utc_date`, `created_at = utc_iso`, `gcs_output_prefix = gcs_output_prefix`, `metadata_object_path = f"{gcs_output_prefix}/metadata.json"` onto `normalized_sub`.
   - Write initial `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` (`status: "compiling"`) via `write_social_metadata_json`.
   - Enqueue into **`platodoomsocial/queue/`** (`queue_namespace="platodoomsocial"`, `source="platodoomsocial"`, `gcs_output_prefix=gcs_output_prefix`, `metadata_object_path=metadata_path`, `episode_date=utc_date`).
   - Run inline compilation (`<= 45 s`):
     - Catch **`FatalGeminiAuthOrBillingError`** explicitly (Fixes B2): fail ticket (`retryable=False`), update `metadata.json` `status: "failed"`, raise `WebApiError(exc.code, _redact_secrets(str(exc), extra_secrets), status_code=exc.status_code)`.
     - Catch `FilmsValidationError` / 4xx `FilmsError`: fail ticket (`retryable=False`), update `metadata.json` `status: "failed"`, raise `WebApiValidationError`.
     - Catch transient 5xx / timeout / network errors: leave in `PENDING_COMPILE`, set `http_status = 202`, `compile_deferred = True`.
     - On success: `transition_compiled_job_to_queued(..., job_object_path_override=job_path)` → update `metadata.json` `status: "queued"` → invoke `_dispatch_ondemand_orchestrator(queue_kind)` (strictly non-blocking, `<= 2 s`, errors logged without breaking HTTP `200`) → return status view enriched with `episode_id`, `date`, `gcs_prefix`, `metadata_path`, and `orchestrator_trigger`.
7. **`get_job_status()` & `_find_archived_job()`:**
   - `_find_archived_job()` checks `platodoomsocial/queue/archive/` FIRST, then `queue/{episodes|swap}/archive/`.
   - `_human_status_label(state, queue_position)`:
     - `PENDING_COMPILE` → `"Preparing Prompt"`
     - `QUEUED` → `f"Queued — #{queue_position} in line"` (or `"Queued"`)
     - `CLAIMED` → `"Booting Renderer"`
     - `RENDERING` / `POST_PROCESSING` → `"Rendering"`
     - `COMPLETED` → `"Live in Feed!"`
     - `FAILED` → `"Failed"`
     - `CANCELLED` → `"Cancelled"`
   - Include `episode_id` (`target_id`), `gcs_prefix` (`job_doc.get("gcs_output_prefix")`), `metadata_path` (`job_doc.get("metadata_object_path")`), and `date` (`job_doc.get("episode_date")`) on status response.

---

### 5.5 Module 5: Single-Notebook On-Demand Orchestrator & 5-Minute Safety Check (`platodoom/batch_orchestrator.py`, `platodoom/films_colab.py`, `scripts/batch_cron_orchestrator.py`, `server/cloudflare_tunnel.py`)

#### `platodoom/batch_orchestrator.py`
1. **Fix `_build_channel_store()` (Fixes B1):** Extract `bucket`, `project_id`, `credentials_path` from `config.get("storage")` and call `FilmsGCSStore(bucket=..., project_id=..., credentials_path=..., env=env)`.
2. **Extend `run_batch_orchestrator_tick(...)`:**
   - Add optional keyword arguments (100% backward-compatible defaults for existing tests!):
     - `max_concurrent_sessions_override: Optional[int] = None` (when `1`, enforces strictly `<= 1` active Colab notebook regardless of `colab.max_concurrent_sessions`).
     - `recheck_after_exit: bool = False` (enabled by on-demand trigger & `--social-safety-check`!).
     - `max_recheck_rounds: int = 8` (hard upper bound preventing infinite loops).
     - `queue_scope: str = "all"` (`"all"` | `"platodoomsocial"` | `"studio"`).
   - **Pre-Boot Stale-Lease Reclamation (Fixes B4a):**
     - After `demand = inspect_queues_demand(gcs, queue_scope=queue_scope)`:
     - If `not dry_run` and `(demand["episodes"]["stale_reclaimable_count"] + demand["swap"]["stale_reclaimable_count"]) > 0`:
       - Call `reclaim_or_fail_expired_leases(gcs, queue_scope=queue_scope)` on Server Mac and re-run `demand = inspect_queues_demand(gcs, queue_scope=queue_scope)`.
       - If all stale jobs were exhausted poison jobs (`eligible_gpu_count == 0` now), exit cleanly `NOOP_EMPTY_QUEUES` (`0` Colab boots wasted!).
   - **Single-Session Post-Exit Re-Check Drain Loop (when `eff_max_sessions == 1 and recheck_after_exit`):**
     - While `round_idx < max_recheck_rounds`:
       - Select **1** target queue (`episodes` vs `swap`): if both have `eligible_gpu_count > 0`, pick the queue with the older `earliest_queued_at` (tie-break: `"episodes"` first) — strict global FIFO!
       - Snapshot `pre_sig = frozenset(target_q_info["eligible_signatures"])`.
       - Stage & run strictly **1** Colab worker (`_write_sessions_ledger` with 1 entry, `active_sessions == 1`).
       - Append worker result to `rounds_history` / `workers`.
       - If `not worker_res.get("ok")`: break (fail fast; don't spin on broken Colab environment).
       - **Immediate Post-Exit Re-Check (still holding POSIX `flock`!):**
         - Check if `any_pending_compile` → run compile sweep if needed.
         - Re-run `demand = inspect_queues_demand(gcs, queue_scope=queue_scope)` (and `reclaim_or_fail_expired_leases` if any new expired leases).
         - If zero eligible targets remain across candidate queues: break (`drained completely`).
         - **Forward-Progress Stagnation Guard:** If the next target is the SAME `queue_kind` AND its `post_sig == pre_sig` (exact same jobs made zero generation/state progress): break immediately so mock/stalled workers never infinite-loop!
         - Else: loop to `round_idx += 1` to immediately hand off to the other queue kind (mixed scene + swap) OR drain newly arrived shutdown-window jobs — keeping `active_colab_sessions <= 1` throughout!
   - Preserve exact legacy parallel behavior when `eff_max_sessions >= 2 and not recheck_after_exit` so `test_05_orchestrator_flock_overlap_gemini_auth_isolation_and_concurrency_caps` stays 100% green.
3. **New Non-Blocking Trigger `trigger_ondemand_orchestrator(...)`:**
   ```python
   def trigger_ondemand_orchestrator(
       *,
       queue_kind: Optional[str] = None,
       config: Optional[Mapping[str, Any]] = None,
       env: Optional[Mapping[str, str]] = None,
       repo_dir: Optional[Path | str] = None,
       spawn_fn: Optional[Callable[..., Any]] = None,
   ) -> Dict[str, Any]:
   ```
   - Step 1 (`< 5 ms`): Probe `locked, holder = is_orchestrator_locked(lock_path)`. If `locked`: return `{"ok": True, "triggered": False, "reason": "already_running", "lock_holder": holder, "elapsed_ms": ...}` (`0` processes spawned, `0` extra Colab notebooks!).
   - Step 2 (in-process mutex + 2.0s spawn-in-flight debounce): Under `_TRIGGER_SPAWN_LOCK`, if a previously spawned child `Popen` is still alive (`poll() is None`) and `< 2.0 s` old, return `{"ok": True, "triggered": False, "reason": "spawn_in_progress", ...}`.
   - Step 3 (`~20–50 ms`): Spawn detached child (`start_new_session=True`, `stdin=DEVNULL`, stdout/stderr appended to `<cron_log_dir>/ondemand_trigger.log`):
     `[sys.executable, str(repo_root / "scripts" / "batch_cron_orchestrator.py"), "--social-safety-check", "--headless", "--json"]`
     with inherited `eff_env`.
   - Step 4: Start tiny daemon reaper thread `threading.Thread(target=proc.wait, daemon=True).start()` so child exit status is reaped with zero `<defunct>` zombies.
   - Return `{"ok": True, "triggered": True, "reason": "spawned", "pid": proc.pid, "queue_kind": queue_kind, "elapsed_ms": ...}` strictly within `<= 2.0 s`!

#### `platodoom/films_colab.py`
- Verify `_queue_requires_turbo_preload` and `_queue_requires_realism_preload` cleanly exclude `base_30step` / `base_20step` / `base_zero_lora` from Realism LoRA preload (`0` wasted GB when only Base/Turbo jobs are queued).
- Keep all 9 existing `@param` fields in `build_configured_batch_notebook_dict` intact so existing stamping tests (`test_batch_architecture_and_ui.py`) pass with zero friction.

#### `scripts/batch_cron_orchestrator.py`
- Add CLI flags:
  - `--social-safety-check` (sets `single_session=True` → `max_concurrent_sessions_override=1` AND `recheck_after_exit=True`).
  - `--single-session` (sets `max_concurrent_sessions_override=1`).
  - `--queue-scope` (`choices=("all", "platodoomsocial", "studio")`, default `"all"`).
  - `--bucket` (optional override setting `PLATODOOM_GCS_BUCKET` in `env` before tick).
- Forward these cleanly into `run_batch_orchestrator_tick(...)`.

#### `server/cloudflare_tunnel.py`
- Update `build_launchd_plists(...)` (`L132`) to generate **3** reboot-persistent macOS LaunchAgent plists:
  1. `com.platodoom.web-api.plist` (existing `KeepAlive: True`, `RunAtLoad: True`)
  2. `com.platodoom.cloudflared.plist` (existing `KeepAlive: True`, `RunAtLoad: True`)
  3. **`com.platodoom.social-safety-check.plist`**:
     - `Label`: `"com.platodoom.social-safety-check"`
     - `ProgramArguments`: `[py_exec, str(root / "scripts" / "batch_cron_orchestrator.py"), "--social-safety-check", "--headless", "--json"]` (plus `["--bucket", str(bucket)]` if `bucket` set)
     - `WorkingDirectory`: `str(root)`
     - `EnvironmentVariables`: `{"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONUNBUFFERED": "1", ...(+ PLATODOOM_GCS_BUCKET if set)}`
     - `StartInterval`: `300` (exact 5 minutes)
     - `RunAtLoad`: `True`
     - `StandardOutPath`: `str(logs / "social_safety_check.out.log")`
     - `StandardErrorPath`: `str(logs / "social_safety_check.err.log")`
- Both `--print-launchd` and `--install-launchd` automatically output/install all 3 plists!
- Update `server/README.md` runbook to document the 3rd LaunchAgent (`com.platodoom.social-safety-check.plist`), personal Gemini API key setup, and on-demand single-notebook lifecycle.

---

### 5.6 Module 6: Warm FIFO Batch Notebooks (`notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`)

#### Shared Cell 1 Updates (Both Batch Notebooks)
1. **Dual-Prefix Queue Scanning (`platodoomsocial/queue/` + `queue/{BATCH_QUEUE_KIND}/`):**
   - Update `scan_queued_profiles(gcs_client, queue_kind)` and `claim_next_fifo_job(gcs_client, queue_kind, ...)` to list BOTH `"platodoomsocial/queue/"` AND `f"queue/{queue_kind}/"` (`delimiter="/"`), filtering `"platodoomsocial/queue/"` items by `bj_queue` / `bj_kind` / `bjs_` vs `bje_` so each notebook strictly claims only its own queue kind in global ascending `(queued_at, batch_job_id)` FIFO order!
   - Preserve `gcs_output_prefix`, `metadata_object_path`, `episode_date`, `queue_namespace` in `_sync_job_fields()` and `build_job_custom_metadata()`.
   - Add `"platodoomsocial/"` to `resolve_manifest_asset_gcs_path()` and `ps` to `_is_technical_or_prompt_title()`.
2. **`package_and_publish_web_delivery(...)` Upgrade:**
   - Add optional `gcs_output_prefix: str | None = None` and `render_profile: str | None = None`.
   - Resolve `prefix = str(gcs_output_prefix or "").strip().strip("/") or f"channels/{channel_id}/{folder}/{video_id}"`.
   - Write `web_{video_id}.mp4`, `poster_{video_id}.jpg`, `video_meta.json` under `{prefix}/`; record `"gcs_prefix": prefix` on `video_meta.json` and projected `feeds/catalog.json` entry.
   - When `prefix.startswith("platodoomsocial/")`: CAS-update `{prefix}/metadata.json` with final media pointers (`master_video_path`, `web_video_path`, `poster_path`, `video_meta_path`, `watermarked`, `aspect_ratio`, `width`, `height`, `fps`, `duration_sec`, `status="completed"`, `updated_at`, `render_profile`, and winning human `creator`/`title`/`description`) while preserving `schema_version=1`, `episode_id`, `channel_id`, `video_kind`, `date`, `time`, `source="platodoomsocial"`, `gcs_prefix=prefix`.
   - Return `"gcs_prefix": prefix` and `"metadata_path": f"{prefix}/metadata.json" if prefix.startswith("platodoomsocial/") else None`.

#### `MiniMax_H3_Episode_Batch.ipynb` Cell 5 Updates
1. **Remove `if job_source == "website": rp_id = "realism_30step"` override (Fixes B3).** Honor `episode_doc["render_profile"]` identically across `studio`, `website`, and `platodoomsocial` (`realism_30step`, `base_30step`/`base_20step`, `turbo_8step`), with defense-in-depth structural guard rejecting `is_stylized == True` + `use_realism_lora == True`.
2. **Zero-Bleed Profile-Switch Cache Hygiene:** Track `last_rendered_profile_id: str | None = None`. Whenever `last_rendered_profile_id is not None and last_rendered_profile_id != rp_id`: call helper `_clear_comfy_execution_cache(COMFY_URL)` sending `POST /free` with `{"unload_models": False, "free_memory": True}` (`timeout=10`, non-fatal warning on error) so ComfyUI clears intermediate LoRA patch caches while keeping the 21 GB MiniMax-H3 base model warm!
3. **Output Prefix Routing:** Resolve `ep_gcs_prefix = str(job_doc.get("gcs_output_prefix") or episode_doc.get("gcs_output_prefix") or "").strip().strip("/") or f"channels/{ep_channel}/episodes/{ep_id}"`. Pass `gcs_output_prefix=ep_gcs_prefix, render_profile=rp_id` into `package_and_publish_web_delivery(...)`.

#### `MiniMax_H3_Character_Swap_Batch.ipynb` Cell 5 Updates
1. **Remove `if job_source == "website": profile_id = "swap_hero_30step"` override (Fixes B3).** Honor `str(rp.get("profile_id") or job_doc.get("render_profile_id") or "swap_hero_30step").strip().lower()` (`swap_hero_30step` or `swap_turbo_8step`) while keeping all `r34l1sm` & `FORBIDDEN_SWAP_LORA_MARKERS` structural blocks intact.
2. **Zero-Bleed Profile-Switch Cache Hygiene:** Same `last_rendered_profile_id` check + `POST /free` (`{"unload_models": False, "free_memory": True}`) when switching `swap_hero_30step` ↔ `swap_turbo_8step`.
3. **Output Prefix & Master Filename Routing:** Resolve `active_job_gcs_prefix = str(job_doc.get("gcs_output_prefix") or swap_manifest.get("gcs_output_prefix") or "").strip().strip("/") or f"channels/{sw_channel}/jobs/{active_swap_job_id}"`. Use `master_{active_swap_job_id}.mp4` when under `platodoomsocial/` (matching FS-035 §2.3.1 & §5.3 literally!) and `swap_{active_swap_job_id}.mp4` for legacy `channels/` jobs. Pass `gcs_output_prefix=active_job_gcs_prefix, render_profile=profile_id` into `package_and_publish_web_delivery(...)`.

---

### 5.7 Module 7: Platodoom Social `+ Create` Frontend (`web/js/api-client.js`, `web/js/create-deck.js`, `web/js/player.js`, `web/css/create.css`)

1. **`web/js/api-client.js`:**
   - Extend `submitCustomScene(...)` payload with `visual_style`, `render_profile`, `dialogue_mode`, `num_frames`, and clean `visual_refs` (preserving `retention_mode` on visual refs; `attribute_transfer` on styles) + `voice_refs` (stripping any `retention_mode` key defensively).
   - Extend `submitCharacterSwap(...)` payload with `render_profile`.
2. **`web/js/create-deck.js` (`CreateDeckController`):**
   - Hydrate `library.styles`, `library.visualStylePresets`, `library.frameOptions` from `GET /api/web/library`.
   - Add `STYLES` tab to Custom Scene picker tabs (`PEOPLE | ITEMS | SETS | STYLES | VOICES | MUSIC`), counting toward `1..9` visual / `<= 12` combined caps.
   - Add **Visual Style** preset dropdown (`Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`) + **Custom Style** text input (`#create-custom-style-input`).
   - Add **Render Profile** selector (`30-Step Realism`, `30-Step Base (Non-Realism)`, `8-Step Turbo`) with deterministic guard (`_reconcileRenderProfileForStyle()`): whenever any non-photorealistic preset, custom style text, or `>= 1` Style Reference is active, `30-Step Realism` is automatically disabled (`disabled`, visual lock hint) and active profile switches from `realism_30step` to `base_30step` (user stays free to toggle `base_30step` ↔ `turbo_8step`).
   - Add **Per-Reference Retention Analysis** control inside `_renderSelectedChipsHtml()`:
     - Visual refs (`person`, `prop`, `weapon`, `vehicle`, `set`): compact `<select class="chip-retention-select">` with strictly `Auto`, `Full`, `Partial`, `Transfer`, `Weak` (zero audio-only markers).
     - Style refs (`refs/styles/`): fixed `TRANSFER` badge (`data-retention-fixed="attribute_transfer"`, non-overridable).
     - Voice refs (`refs/voices/`): zero retention dropdown.
   - Add **Dialogue Toggle** (`#create-dialogue-toggle`, `role="switch"`): OFF / ON; auto-locked ON (`disabled` + `LOCKED (VOICE REF)` indicator) whenever `voiceRefs.length >= 1`; removing all voice refs restores manual user toggle state.
   - Add **Frames / Clip Length** selector (`#create-frames-select`: `56f`, `73f`, `90f`, `107f`, `124f` default).
   - Add **Character Swap Profile** selector (`30-Step Hero` default / `8-Step Turbo`).
   - Update LCD Cap Strip and `_renderQueueCard()` (Fixes B4b) to reflect actual selected profile + truthful 4-stage flow: `Preparing Prompt` → `Queued — #N in line` → `Booting Renderer / Rendering` → `Live in Feed!` (`WATCH VIDEO` button).
3. **`web/js/player.js`:**
   - Update `resolveCleanDisplayTitle()` (`L62`) regex to `/^(?:ep|swap|job|clip|ps)_[0-9a-z_-]+$/i`.
4. **`web/css/create.css`:**
   - Style the new Production Controls grid (Visual Style select, Custom Style input, Render Profile segmented buttons with locked state, Dialogue switch with voice-locked state, Frames select), per-chip Retention Analysis compact `<select>` & fixed `TRANSFER` badge, and Swap Profile toggle cohesively in the existing brushed-pewter / phosphor-cyan hardware aesthetic, preserving mobile viewport fit (no horizontal overflow at `390px` width).

---

## 6. Module Dependency Graph & Execution DAG

```mermaid
flowchart LR
    P1["Phase 1: GCS Storage & Curation Backbone<br/>gcs_storage.py + channels.py + watermark.py"]
    P2["Phase 2: Unified FIFO Queue & Stale Reclamation<br/>batch_queue.py"]
    P3A["Phase 3A: Personal Gemini API Compiler<br/>gemini_compiler.py"]
    P3B["Phase 3B: Single-Notebook Orchestrator & launchd<br/>batch_orchestrator.py + films_colab.py<br/>batch_cron_orchestrator.py + cloudflare_tunnel.py + server/README.md"]
    P3C["Phase 3C: Warm FIFO Batch Notebooks<br/>MiniMax_H3_Episode_Batch.ipynb<br/>MiniMax_H3_Character_Swap_Batch.ipynb"]
    P4["Phase 4: Server Mac Public Web API<br/>web_api.py"]
    P5["Phase 5: Platodoom Social + Create Frontend<br/>web/js/api-client.js + create-deck.js + player.js + web/css/create.css"]
    P6["Phase 6: Automated Test Suite + Live Server/Playwright E2E Verification<br/>tests/test_web_api.py + tests/test_fs035_social_full_parity.py<br/>+ node --check + secret audit + live browser check"]

    P1 --> P2
    P2 --> P3A
    P2 --> P3B
    P1 --> P3C
    P2 --> P3C
    P3A --> P4
    P3B --> P4
    P4 --> P5
    P3C --> P6
    P4 --> P6
    P5 --> P6
```

### 6.1 Explicit Sequential vs. Parallel Execution Phases (For Single-Owner Stage 3 `architecture-implementer`)

Because Stage 3 runs a single implementer in one worktree (zero merge collisions), dependent layers MUST be authored in topological order while independent modules within Phase 3 can be batched together:

| Phase | Mode | Target Files | Dependencies | Exit Gate Before Advancing |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1** | Sequential (Foundation) | `platodoom/gcs_storage.py`, `platodoom/channels.py`, `platodoom/watermark.py` | None | `platodoomsocial/` accepted by `validate_gcs_object_path`; `generate_social_episode_id`, `write_social_metadata_json`, `package_rendered_video_for_web(gcs_output_prefix=...)`, `curate_catalog_video` (`platodoomsocial/` resolution + metadata sync + delete), `publish_*_manifest(gcs_output_prefix=...)`, and `list_episodes`/`list_swap_jobs` catalog merge all complete. |
| **Phase 2** | Sequential (Core Queue) | `platodoom/batch_queue.py` | Phase 1 | `platodoomsocial/queue/` + `archive/` supported across enqueue, transition, demand inspect, list, FIFO claim, resolve, archive; `reclaim_or_fail_expired_leases()` implemented; `VALID_JOB_SOURCES` includes `"platodoomsocial"`. |
| **Phase 3A** | Parallel Track A | `platodoom/gemini_compiler.py` | Phase 2 | Full FS-028/030/031/035 parity in `compile_website_custom_scene_submission` & `compile_website_swap_submission` (`visual_style`, `styles`, `retention_mode`, `render_profile`, `dialogue_mode`, `num_frames`, `swap_turbo_8step`, zero `agy`); `sweep_pending_compile_jobs` includes `platodoomsocial/queue/`. |
| **Phase 3B** | Parallel Track B | `platodoom/batch_orchestrator.py`, `platodoom/films_colab.py`, `scripts/batch_cron_orchestrator.py`, `server/cloudflare_tunnel.py`, `server/README.md` | Phase 2 | Latent `_build_channel_store` TypeError fixed (B1); single-session + post-exit re-check + stagnation guard + pre-boot stale reclamation (B4a); non-blocking `trigger_ondemand_orchestrator()` (`<= 2 s`); `--social-safety-check` CLI flag; `com.platodoom.social-safety-check.plist` (`StartInterval=300`) emitted by `build_launchd_plists`. |
| **Phase 3C** | Parallel Track C | `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` | Phase 1 & Phase 2 | Both notebooks scan & claim `platodoomsocial/queue/` + `queue/{kind}/`; hardcoded `if job_source == "website"` overrides deleted (B3); ComfyUI `/free` cache clear on profile switch; `gcs_output_prefix` routing + `master_<id>.mp4` + `metadata.json` CAS update + `feeds/catalog.json` atomic projection + `runtime.unassign()`. Validated via `ast.parse` on every code cell. |
| **Phase 4** | Sequential (API Surface) | `platodoom/web_api.py` | Phase 3A & Phase 3B | `/api/web/library` returns `styles`, `visual_style_presets`, `render_profiles`, `frame_options`, `retention_modes`; `/api/web/submit/scene` & `/swap` validate all FS-028/030/031/033/035 gates, fail fast redacted on `FatalGeminiAuthOrBillingError` (B2), write `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json`, enqueue in `platodoomsocial/queue/`, trigger on-demand orchestrator (`<= 2 s`), and serve accurate `get_job_status()` across active + archived social jobs. |
| **Phase 5** | Sequential (Frontend) | `web/js/api-client.js`, `web/js/create-deck.js`, `web/js/player.js`, `web/css/create.css` | Phase 4 | Full `+ Create` controls rendered & wired (Visual Style + Custom + `STYLES` tab, Render Profile + stylized Realism lock-out, per-ref Retention dropdown / fixed `TRANSFER` on styles / absent on voices, Dialogue switch + voice auto-lock, Frames `56..124f`, Swap Hero/Turbo selector, truthful stepper B4b). Zero secrets in `web/`. |
| **Phase 6** | Sequential (Verification Gate) | `tests/test_web_api.py`, `tests/test_fs035_social_full_parity.py`, live local `web_api` + static `web/` + Playwright MCP | Phases 1–5 | All automated tests + static checks + live browser E2E verification pass with `0` errors and clean teardown. |

---

## 7. Mandatory Verification & `{correct required outputs}` Matrix (Phase 6)

Stage 3 `architecture-implementer` MUST verify every single item below before declaring completion:

1. **Static Syntax & Secret-Hygiene Audit:**
   - `node --check` passes on every `.js` file under `web/` (`config.js`, `js/*.js`).
   - `python3` AST-parses every code cell of `notebooks/MiniMax_H3_Episode_Batch.ipynb` and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (zero syntax errors).
   - Regex grep across `web/` verifies **zero** leaked secrets (`AIza`, `ya29.`, `hf_`, `PRIVATE KEY`, `PLATODOOM_GEMINI_API_KEY`).
   - `tests/test_batch_architecture_and_ui.py::test_07_bundle_manifest_and_node_python_digest_parity` passes (bundle parity intact).
2. **Existing Regression Suites (100% Pass):**
   - `pytest tests/test_web_api.py` (with `test_06` updated for FS-035 `platodoomsocial/queue/`, `metadata.json`, and enabled `turbo_8step`/`base_30step` profiles, plus `test_08` verifying the new 3rd `com.platodoom.social-safety-check.plist` with `<integer>300</integer>`).
   - `pytest tests/test_batch_storage_and_compiler.py`
   - `pytest tests/test_batch_architecture_and_ui.py`
   - `pytest tests/test_fs033_wipe_and_metadata.py`
   - `pytest tests/test_fs028_visual_styles_and_zero_lora.py`
3. **New Comprehensive FS-035 Test Suite (`tests/test_fs035_social_full_parity.py`):**
   - **T1 (`platodoomsocial/` Storage, Date Anchor & Midnight Rollover):** Validates `CANONICAL_GCS_PREFIXES`, unique collision-resistant `episode_id` generation across concurrent calls, fixed UTC date folder immune to midnight rollover, exact 12-field `metadata.json` schema at submission and completion, `feeds/catalog.json` atomic projection under selected `channel_id`, and `curate_catalog_video` (`set_visibility`, `set_metadata` syncing `metadata.json`, reverse-topological `delete` cleaning entire `platodoomsocial/<date>/<id>/` folder) + `list_episodes`/`list_swap_jobs` surfacing social entries.
   - **T2 (Full Controls Validation & Gemini Compilation — Zero `agy`):** Verifies `GET /api/web/library` returns `refs/styles/` + presets + profiles + frames; tests stylized `base_30step` (zero `r34l1sm`), `turbo_8step`, `realism_30step`, explicit stylized+`realism_30step` contradiction (`400 STYLIZED_REALISM_CONFLICT`), per-ref visual retention markers (`Auto`/`Full`/`Partial`/`Transfer`/`Weak`), audio-only marker on visual ref (`400 INVALID_RETENTION_MODE`), voice ref retention override (`400 INVALID_RETENTION_MODE`), style ref incompatible retention (`400 INVALID_RETENTION_MODE`), Dialogue OFF vs ON + voice-ref auto-lock ON (official `(S1)` + `<d>[Language] ...</d>` syntax), Frames (`56/73/90/107/124` + invalid `200` → `400`), Character Swap `swap_hero_30step` & `swap_turbo_8step`, and **fail-fast redacted `401/402/403` + missing key (`503`) with `0` retries and zero key leakage** vs transient 5xx → `HTTP 202 PENDING_COMPILE`.
   - **T3 (On-Demand Single-Notebook Orchestrator, Mixed Handoff, Shutdown Race & 5-Min Safety Check):**
     - Submission wakes `trigger_ondemand_orchestrator` within `<= 2 s` without blocking HTTP response.
     - Second submission while POSIX `flock` is held returns `already_running` with `0` extra notebooks (`active_sessions <= 1`).
     - Post-exit re-check immediately hands off mixed `episodes` + `swap` queue sequentially (`peak == 1`, `sessions_launched == 2`) and handles a shutdown-window arrival without waiting 5 minutes; stagnation guard prevents infinite looping if worker makes zero progress.
     - Empty-queue 5-minute safety check exits `NOOP_EMPTY_QUEUES` in `<= 3 s` with `0` Colab boots (`0` `get_json` reads).
     - Simulated expired-lease job with remaining retries is reclaimed and launched; simulated exhausted-lease poison job (`attempt_count >= max_attempts`) transitions to `FAILED` on Server Mac with `0` Colab boots wasted!
     - Live `_build_channel_store()` instantiates `FilmsGCSStore` without `TypeError` (B1 verified).
     - `server/cloudflare_tunnel.py --print-launchd` / `build_launchd_plists()` emits valid XML for all 3 plists including `com.platodoom.social-safety-check.plist` with `<key>StartInterval</key><integer>300</integer>`.
   - **T4 (Batch Notebook Inline Worker Execution):** Extracts Cell 1 + Cell 5 functions from BOTH `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb` and executes them in-memory against a fake GCS store proving: (a) claiming from `platodoomsocial/queue/`, (b) mixed consecutive jobs (`turbo_8step` → `realism_30step` → `base_30step`) switch LoRA/zero-LoRA graphs cleanly with `/free` cache clear and ZERO `r34l1sm`/LoRA bleed, (c) `platodoomsocial/<YYYY-MM-DD>/<episode_id>/{master,web,poster,video_meta.json,metadata.json}` written accurately, and (d) atomic `feeds/catalog.json` projection under user's selected `channel_id`.
4. **Live Local Browser E2E Verification via Scoped Playwright MCP:**
   - Start a real local `WebApiHTTPServer` (backed by instrumented local GCS server + stubbed Gemini response + `PLATODOOM_DISABLE_ONDEMAND_ORCHESTRATOR=1`) and a local static HTTP server serving `web/`.
   - Open `http://127.0.0.1:<static_port>/?tab=create&api=http://127.0.0.1:<api_port>` in Playwright:
     - Verify `0` console errors and zero passcode/login gate.
     - Verify Visual Style presets + Custom style input + `STYLES` picker tab render and count toward visual cap.
     - Verify selecting `Low-Poly PS2 3D CG` or a Style Ref disables `30-Step Realism` and auto-switches to `30-Step Base (Non-Realism)` while allowing `8-Step Turbo`.
     - Verify visual ref chips expose `Auto`/`Full`/`Partial`/`Transfer`/`Weak` dropdown (zero audio-only options), Style ref chips show fixed `TRANSFER`, and Voice ref chips have zero retention dropdown AND auto-lock Dialogue ON (restoring manual control when removed).
     - Verify Frames selector (`56f..124f`), Aspect Ratio, Creator/Title/Description, submission to `platodoomsocial/queue/`, and truthful live status telemetry card transitions (`Preparing Prompt` / `Queued — #1 in line` / `Rendering` / `Live in Feed!` + `WATCH VIDEO`).
     - Verify Character Swap mode (`30-Step Hero` / `8-Step Turbo`) renders cleanly at desktop and mobile (`390x844`) viewports with zero horizontal overflow.
   - Cleanly close Playwright browser, shut down temporary local servers, and verify `.playwright-mcp/` is absent / not tracked before commit.

