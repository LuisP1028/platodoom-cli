# Functional Specification 035: Platodoom Social `+ Create` Full Films Control Parity (Personal Gemini API), `platodoomsocial/<date>/<episode>/` Storage & On-Demand Server Mac Colab Rendering

**Document ID:** `functional_specification_035`  
**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Sandcastle Execution Scope:** Run 3 of 3 (Follows `functional_specification_033` and `functional_specification_034`)  
**Target Product:** `platodoom-cli` (`{Public TikTok-Style Website}` `+ Create` frontend, SSH Server Mac Web API, Direct Gemini API Prompt Compiler, `{GCS Single Source of Truth}` `platodoomsocial/` storage & queue namespace, SSH Server Mac On-Demand Colab Orchestrator & 5-Minute Safety Check, and `{FIFO Batch Notebook}` renderers)  
**Builds On:**
- [functional_specification_028.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_028.md) (Visual Styles, Base Zero-LoRA Routing & `refs/styles/`)
- FS-030 (Manual Per-Image-Chip Visual Retention Analysis Controls)
- [functional_specification_031.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_031.md) (Per-Clip Dialogue Controls & Official MiniMax-H3 Dialogue Syntax Contract)
- [functional_specification_033.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_033.md) (Clean `Creator`, `Title`, `Description` Metadata & Social Overlay)

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Executive Summary, Scope Boundaries & Non-Negotiable Mandates

### 1.1 Business & Operator Objective
Today, Platodoom Social's **`+ Create`** tab is severely limited compared to `platodoom films`: it locks every Custom Scene submission to Photorealistic `30-Step Realism`, provides no Visual Style / Stylization selector, no per-reference Retention Analysis dropdown, no choice between `30-Step Realism`, `30-Step Base (Non-Realism)`, and `8-Step Turbo`, and no Dialogue ON/OFF toggle. Furthermore, submissions currently land inside studio channel folders and wait up to 3 hours for a scheduled cron job to boot Google Colab.

This specification delivers the complete **Run 3** end-to-end public creation pipeline:
1. **Full `platodoom films` Creation Controls inside Platodoom Social `+ Create`:**
   - Open to anyone with the website link (zero passcode gate, zero per-user rate limit), producing **1 clip per Custom Scene submission** plus **Character Swap**.
   - Adds full creation controls to Custom Scene: **Visual Style / Stylization** (presets + custom plain-English style + `refs/styles/` style references), **Per-Reference Retention Analysis dropdown**, **Render Profile** (`30-Step Realism`, `30-Step Base / Non-Realism`, `8-Step Turbo`), **Dialogue toggle** (`OFF` / `ON`, auto-locked `ON` when a voice ref is attached), Aspect Ratio (`9:16` / `16:9`), and optional **`Creator`**, **`Title`**, and **`Description`** (per FS-033).
   - All prompt-compilation steps (replacing `platodoom films`'s local `agy` CLI) run exclusively on the **SSH Server Mac** using the operator's **personal Gemini API token** (never exposed in the static frontend).
2. **Dedicated Date-Organized GCS Folder & `metadata.json` (`platodoomsocial/<YYYY-MM-DD>/<episode_id>/`):**
   - Every clip created through Platodoom Social stores its manifest, rendered video, web-optimized MP4, poster thumbnail, and a dedicated **`metadata.json`** (`creator`, `title`, `description`, `time`, and unique `episode_id`) under `gs://platodoom-films/platodoomsocial/<YYYY-MM-DD>/<episode_id>/`.
   - Finished clips publish atomically into `feeds/catalog.json` so they immediately appear in **both the main Random Feed AND whichever channel the user selected** (e.g., `knightcore`, `character-swap`, etc.).
3. **On-Demand Server Mac Colab Rendering + 5-Minute Safety Check:**
   - Flow: **`User submits clip on Platodoom Social → Server Mac receives & compiles via Gemini API → Server Mac immediately boots 1 Google Colab notebook on-demand → Colab renders waiting jobs sequentially → Uploads finished video + metadata to GCS platodoomsocial/<date>/<episode>/ → Updates feeds/catalog.json → Clip appears live on Platodoom Social → Colab shuts down automatically when queue is empty.`**
   - If more users submit clips while that single Colab notebook is already running, their clips join the waiting queue and render one after another in that same warm notebook with zero cold-boot overhead.
   - A lightweight **5-minute safety check** on the Server Mac inspects the `platodoomsocial` queue every 5 minutes: if nothing is waiting it exits immediately (`0` Colab credits used); if a waiting clip was stranded by a Colab disconnect or shutdown timing gap, it automatically boots Colab to finish it.

### 1.2 Empirical Root Causes & Architectural Constraints Verified
Live inspection of the repository established five concrete constraints this specification MUST honor:
1. **GCS Namespace Guard:** `platodoom/gcs_storage.py` currently rejects any prefix outside `['studio_assets/', 'refs/', 'channels/', 'feeds/', 'queue/', 'submissions/']`. **`platodoomsocial/`** MUST be added as a first-class canonical, publicly readable (via bucket public-read IAM + CORS) GCS namespace.
2. **Hardcoded Website Compiler Defaults:** Both `platodoom/web_api.py` and `platodoom/gemini_compiler.py` currently hardcode `render_profile="realism_30step"` and `visual_style="photorealistic"`, ignore `refs/styles/`, ignore per-ref `retention_mode`, and ignore per-clip `dialogue_mode` from website payloads.
3. **Missing Batch Notebook Output Routing & Metadata Propagation:** `notebooks/MiniMax_H3_Episode_Batch.ipynb` and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` currently write exclusively to `channels/<cid>/{episodes|jobs}/<id>/` and do not emit `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` or propagate `creator`/`title`/`description`.
4. **Cron-Only Trigger vs. On-Demand Wake-Up:** `platodoom/batch_orchestrator.py` already provides POSIX lock-protected headless Colab booting, FIFO draining, and zero-idle `runtime.unassign()`, but `platodoom/web_api.py` never triggers it upon submission and `server/cloudflare_tunnel.py` installs LaunchAgents only for `web-api` and `cloudflared` (not the 5-minute safety check).
5. **Single-GPU Physical Reality:** Cold-booting a Colab Pro+ GPU + downloading/loading the 21 GB MiniMax-H3 model takes ~3–6 minutes; rendering 1 clip takes ~45s (`8-Step Turbo`) to ~10–12m (`30-Step Realism` / `30-Step Base`). Running strictly **1 active Colab notebook at a time** that drains all waiting jobs sequentially before shutting down avoids redundant cold boots and protects Colab Pro+ session limits.

### 1.3 Strict Prohibitions & Scope Boundaries (`DO NOT CODE YET`)
- **Zero Implementation Instructions:** This specification describes strictly desired `{functionality}`, external contracts, GCS paths & JSON schemas, operational budgets, edge cases, failure recovery, and objectively measurable `{correct required outputs}`. It intentionally omits code syntax, helper architecture, CSS/HTML templates, and mechanical diffs.
- **Zero Secrets in Static Frontend (`web/`):** The operator's Gemini API token, GCP credentials, and Hugging Face token MUST live exclusively on the SSH Server Mac (and Colab Secrets where applicable)—NEVER inside any static file deployed to GitHub Pages.
- **Zero Regression to Direct Feed Playback:** Viewing the Random Feed and Channels tabs MUST remain **100% direct from public GCS** (`feeds/catalog.json` + `platodoomsocial/.../web_*.mp4` / `poster_*.jpg`) so browsing stays online even if the SSH Server Mac is rebooting.
- **Zero Regression to `platodoom films`:** Local Studio creation, direct Colab launches, FS-028/030/031/033/034 contracts remain 100% intact.

---

## 2. Desired Functional Behavior (`{functionality}` & State Transitions)

### 2.1 Platodoom Social `+ Create` UI & Shared Library Controls

#### 2.1.1 Public Access & Availability Policy
- **`+ Create` is completely open to anyone with the URL** — zero login, zero passcode gate, zero per-IP rate limiting.
- If the SSH Server Mac Web API is unreachable, `+ Create` MUST fail fast with a clear offline status banner while Random Feed and Channels playback remain unaffected.
- Structural safety limits dictated by MiniMax-H3 hardware/model physics remain strictly enforced (file size caps: images `<= 25 MiB`, swap videos `<= 250 MiB` and `<= 15.0s`; reference caps: `1..9` visual refs, `0..3` voice refs with `<= 15.0s` combined audio, `<= 12` combined refs; strictly `1` character + `1` video for Character Swap).

#### 2.1.2 Custom Scene Mode (1 Clip per Submission — Full Films Controls)
In addition to existing channel selection, aspect ratio (`9:16` default / `16:9`), selfie ortho preview/approve/retry, shared library pickers (`People`, `Items/Assets`, `Sets`, `Voices`, `Music`), and scenario prompt input, Custom Scene MUST expose:

1. **Metadata Fields (per FS-033):**
   - Optional **`Creator`**, **`Title`**, and **`Description`** inputs (blank Creator renders as `Anonymous`; blank Description renders as `No description available`).
2. **Visual Style / Stylization Controls (aligned with FS-028):**
   - **Style Preset Selector:** `Photorealistic (Default)`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, and `Custom...`
   - **Custom Style Description Input:** Optional plain-English visual style description (freeform).
   - **Style References (`Styles`) Picker Tab:** Lists shared exemplars from `gs://<bucket>/refs/styles/`. Attached Style References count toward the `1..9` visual reference cap and bind deterministically as `attribute_transfer`.
3. **Render Profile Selector (All Three Modes Supported):**
   - **`30-Step Realism`** (`realism_30step` — Realism LoRA @ 0.75, `r34l1sm` enabled; available only for Photorealistic clips).
   - **`30-Step Base (Non-Realism)`** (`base_30step` / `base_zero_lora` — pure 30-step base model, Realism LoRA OFF, `r34l1sm` stripped; default whenever any non-photorealistic Visual Style or `refs/styles/` reference is selected, and selectable directly even for Photorealistic clips when the user explicitly wants non-realism 30-step).
   - **`8-Step Turbo`** (`turbo_8step` — fast 8-step Turbo v1.1 LoRA, Realism LoRA OFF, `r34l1sm` stripped; selectable for both Photorealistic and Stylized clips).
   - **Deterministic Consistency Guard:** Whenever a non-photorealistic Visual Style or `>= 1` Style Reference is active, **`30-Step Realism`** MUST be locked out / automatically switched to **`30-Step Base (Non-Realism)`** (while still allowing the user to switch between `30-Step Base (Non-Realism)` and `8-Step Turbo`) so photorealism LoRA never clashes with stylization.
4. **Per-Reference Retention Analysis Dropdown (aligned with FS-030):**
   - Every selected visual reference chip (`People`, `Items/Assets`, `Sets`) displays a compact **Retention Analysis** dropdown allowing the user to choose:
     - `Auto` (deterministic FS-028/030 default based on role & style)
     - `Full` (`fully_preserved`)
     - `Partial` (`partially_preserved`)
     - `Transfer` (`attribute_transfer`)
     - `Weak` (`weak_reference`)
   - **Strict MiniMax-H3 Contract Invariants:**
     - Style References (`refs/styles/`) are fixed to `attribute_transfer` (displayed as fixed, not user-overridable to incompatible modes).
     - Audio-only MiniMax-H3 markers (`fully_copy`, `partially_copy`, `reference`) MUST NEVER appear in visual reference dropdowns or be accepted on visual references by the API (fail fast HTTP `400`).
     - Voice references (`refs/voices/`) MUST NEVER expose a visual retention override dropdown (they always follow the official `<Audio j>: reference` contract; submitting a retention override on a voice ref MUST fail fast HTTP `400`).
5. **Dialogue Toggle (aligned with FS-031):**
   - Clean **`Dialogue OFF / ON`** toggle governing this clip.
   - **Auto-Lock ON With Voice Ref:** Selecting `>= 1` voice reference automatically locks Dialogue **ON** (clearly indicated in the UI); removing all voice references restores manual toggle control.
   - When Dialogue is **ON** (with or without attached `<Audio>` voice refs), prompt compilation MUST enforce FS-031's verbatim official MiniMax-H3 dialogue contract (`(S1)`/`(S2)` sequential speaker IDs, `<d>[Language] ...</d>`, voice descriptions outside `<d>`, off-screen voiceover closed-lips rules, and stripping contradictory non-verbal channel directives). When Dialogue is **OFF**, compilation enforces pure physical Foley and zero `<d>` dialogue tags.
6. **Optional Clip Duration / Frames Control:**
   - Allow choosing clip length among MiniMax-H3's valid discrete frame counts (`56f` / `73f` / `90f` / `107f` / `124f` @ 24 fps, defaulting to `124f` / `5.0s`).

#### 2.1.3 Character Swap Mode
- Retains single-character invariant (`1` character portrait from `refs/people/` or approved selfie ortho + `1` source video `<= 15.0s` + required `target_description` for SAM 3.1) plus optional **`Creator`**, **`Title`**, and **`Description`** fields, and routes outputs into `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` with the same `metadata.json` and on-demand Server Mac rendering pipeline.
- Allows selecting between `30-Step Hero` (`swap_hero_30step`, default) and `8-Step Turbo` (`swap_turbo_8step`) for Character Swap if desired, with zero `r34l1sm` leakage.

---

### 2.2 Server Mac Prompt Compilation via Personal Gemini API Token
- Every submission from Platodoom Social that requires LLM prompt compilation (Custom Scene Ref2VA prompt compilation and Character Swap prompt refinement) MUST execute exclusively on the **SSH Server Mac** via the operator's configured **personal Gemini API token** (`PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `~/.platodoom/config.json` `films.gemini_api_key`).
- **Zero `agy` CLI Dependency:** The Server Mac Web API and compiler MUST NEVER invoke local `agy` subprocesses or require an `agy` login on the Server Mac.
- **Full Feature Fidelity:** The Gemini API compiler MUST honor all incoming Custom Scene parameters identically to `platodoom films`'s Ref2VA compiler:
  - Visual style preset/custom text & `refs/styles/` conditioning (FS-028)
  - Per-reference locked visual retention markers (FS-030)
  - Effective `dialogue_mode` (`non_verbal_only` vs `dialogue_allowed`) & verbatim MiniMax-H3 official dialogue rules (FS-031)
  - Render profile (`realism_30step`, `base_30step`, `turbo_8step`) including automatic `r34l1sm` presence on `realism_30step` and strict `r34l1sm` absence on `base_30step` and `turbo_8step`
  - Auto-drawn Seed Bank scenario + co-star fill ONLY when the user leaves the scenario blank
- **Fail-Fast Auth & Validation:** Missing or invalid/unbilled Gemini API key (`HTTP 401/402/403`) MUST fail fast immediately (`0` retries) with a redacted, actionable error (never leaking any portion of the API key to client responses or logs). Transient Gemini timeouts/5xx defer safely to `PENDING_COMPILE` so the on-demand orchestrator / 5-minute safety check retries compilation cleanly.

---

### 2.3 Dedicated GCS Namespace `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` & `metadata.json`

#### 2.3.1 Canonical GCS Layout
Extend `{GCS Single Source of Truth}` (`gs://platodoom-films/`) to treat **`platodoomsocial/`** as a first-class canonical public-readable namespace with strict date-organized episode folders and a dedicated social queue prefix:

```text
gs://platodoom-films/
├── platodoomsocial/
│   ├── queue/
│   │   ├── <batch_job_id>.json           # Waiting / active Platodoom Social render tickets (FIFO)
│   │   └── archive/<YYYY-MM>/<id>.json   # Expired completed/failed tickets archived after retention window
│   └── <YYYY-MM-DD>/                     # UTC calendar date of creation (e.g., 2026-12-24)
│       └── <episode_id>/                 # Unique episode/clip identifier (e.g., ps_20261224_143012_a1b2)
│           ├── metadata.json             # REQUIRED human & tracking metadata (schema below)
│           ├── episode.json              # Compiled Ref2VA manifest (or swap_job.json for swaps)
│           ├── master_<episode_id>.mp4   # Archival rendered master MP4 (and optional watermarked MP4)
│           ├── web_<episode_id>.mp4      # Faststart web-streaming MP4 referenced by feeds/catalog.json
│           ├── poster_<episode_id>.jpg   # Non-black JPEG poster frame (<= 150 KiB)
│           └── video_meta.json           # Canonical Web Delivery Packaging record
```

- **Unique Identifier Guarantee:** Every clip submitted via Platodoom Social MUST receive a globally unique, URL-safe, collision-resistant `episode_id` (combining UTC timestamp + cryptographic random suffix) so concurrent submissions within the same second on the same date NEVER collide.
- **Public Browser Readability:** Objects under `platodoomsocial/` MUST inherit the bucket's public read access (`allUsers` viewer) and browser CORS policy so `web_<episode_id>.mp4`, `poster_<episode_id>.jpg`, and `metadata.json` stream directly to browsers with zero Server Mac proxying.

#### 2.3.2 Mandatory `metadata.json` Contract
Every episode folder `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` MUST be written at submission time (and updated upon render completion with final media pointers) containing at minimum:

```json
{
  "schema_version": 1,
  "episode_id": "<unique_episode_identifier>",
  "channel_id": "<selected_channel_id>",
  "video_kind": "scene | swap",
  "creator": "<creator string or empty string>",
  "title": "<title string or empty string>",
  "description": "<description string or empty string>",
  "time": "<ISO-8601 UTC timestamp, e.g. 2026-12-24T21:45:12Z>",
  "date": "<YYYY-MM-DD>",
  "render_profile": "realism_30step | base_30step | turbo_8step | swap_hero_30step | swap_turbo_8step",
  "source": "platodoomsocial",
  "gcs_prefix": "platodoomsocial/<YYYY-MM-DD>/<episode_id>"
}
```

- Blank `creator` or `description` is stored cleanly as `""` and rendered in UIs as `Anonymous` / `No description available` (per FS-033).
- `video_meta.json` and the projected `feeds/catalog.json` entry MUST mirror `episode_id` (as `video_id`), `channel_id`, `creator`, `title`, `description`, `created_at` (matching `time`), `source: "platodoomsocial"`, and point `web_video_path` / `poster_path` directly to `platodoomsocial/<YYYY-MM-DD>/<episode_id>/web_<episode_id>.mp4` and `poster_<episode_id>.jpg`.

#### 2.3.3 Live Feed & Channel Publication
- Immediately upon finishing rendering and `{Web Delivery Packaging}` inside `platodoomsocial/<YYYY-MM-DD>/<episode_id>/`, the Colab renderer atomically projects the clip into `feeds/catalog.json` under the **user's selected `channel_id`** (e.g., `knightcore`, `character-swap`, or any active channel).
- As a result, the finished clip appears automatically in:
  1. **The main Random Feed** on Platodoom Social
  2. **The selected channel's feed** inside the Channels tab on Platodoom Social
  3. **The live job tracker's `"WATCH VIDEO"` button** inside `+ Create` once polling sees `state == "COMPLETED"`.

---

### 2.4 On-Demand Server Mac Notebook Runner & 5-Minute Safety Check

#### 2.4.1 End-to-End Event-Driven Lifecycle
1. **Immediate On-Demand Wake-Up:**
   - The moment `/api/web/submit/scene` or `/api/web/submit/swap` finishes writing the `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json`, manifest, and `platodoomsocial/queue/<job_id>.json` ticket in GCS, the SSH Server Mac Web API **immediately signals the on-demand orchestrator** in a non-blocking background dispatch (never blocking the HTTP response waiting for Colab to finish rendering!).
2. **Strict Single-Active-Colab-Notebook Invariant:**
   - Protected by a host-wide non-blocking POSIX lock on the Server Mac:
     - **If no Colab notebook is currently running:** The orchestrator immediately boots **1** headless Google Colab notebook on-demand (the Episode Batch notebook if scene jobs are waiting, or the Swap Batch notebook if only swap jobs are waiting).
     - **If a Colab notebook IS already running:** The new job simply sits in `platodoomsocial/queue/`; NO duplicate notebook is launched. The already-warm notebook picks up the new job automatically in strict FIFO order as soon as the current clip finishes—eliminating the 3–6 minute cold-boot delay.
     - **Mixed Scene + Swap Queue Handoff (Zero Concurrent GPU Bloat):** While maintaining strictly `<= 1` active Colab notebook at a time, once a running notebook drains its job type (`scene` or `swap`) and exits cleanly (`runtime.unassign()`), the Server Mac orchestrator immediately re-checks `platodoomsocial/queue/` before releasing control: if jobs of the *other* kind (or newly arrived jobs that raced with shutdown) are waiting, it immediately boots the corresponding notebook to finish them before returning to idle.
3. **Batch Notebook Support Across All Render Profiles & Stylization:**
   - The Episode Batch Colab notebook MUST support rendering every queued `platodoomsocial` Custom Scene job across all three profiles (`realism_30step`, `base_30step` / zero-LoRA, and `turbo_8step`), dynamically loading/bypassing Realism LoRA and Turbo LoRA per job according to the job manifest while keeping the 21 GB MiniMax-H3 base model warm in VRAM/NVMe across consecutive clips.
   - The Batch Colab notebooks MUST honor each job's `gcs_output_prefix` (`platodoomsocial/<YYYY-MM-DD>/<episode_id>` for Social jobs, while still supporting `channels/<cid>/{episodes|jobs}/<id>` for any legacy/studio batch jobs), write/update `metadata.json`, `video_meta.json`, `web_<id>.mp4`, `poster_<id>.jpg`, and atomically update `feeds/catalog.json`, then execute **`runtime.unassign()`** immediately upon draining an empty queue so zero idle Colab compute units are burned.
4. **Live Client Progress Telemetry:**
   - The `+ Create` live status card polls `/api/web/jobs/<batch_job_id>` and shows truthful live stages: `Preparing Prompt` → `Queued (#N in line)` → `Booting Renderer / Rendering` → `Live in Feed!` (with working **`WATCH VIDEO`** CTA) or explicit failure diagnostic.

#### 2.4.2 Lightweight 5-Minute Safety Check (Crash & Race Recovery)
- Install and document a reboot-persistent Server Mac background job (macOS `launchd` `StartInterval = 300` seconds alongside the existing `com.platodoom.web-api` and `com.platodoom.cloudflared` LaunchAgents via `server/cloudflare_tunnel.py --install-launchd`).
- **Behavior on Every 5-Minute Tick:**
  1. If another orchestrator/Colab run already holds the host POSIX lock: exit immediately (`<= 50 ms`, `0` network calls, `0` Colab credits).
  2. Sweep any stranded `PENDING_COMPILE` submissions via the personal Gemini API key.
  3. Inspect `platodoomsocial/queue/` via lightweight GCS metadata listing (`<= 3 s`):
     - **If `0` runnable or stale-lease jobs exist:** Exit immediately (`NOOP_EMPTY_QUEUES`, `0` Colab boots, `0` GPU credits).
     - **If `>= 1` waiting job OR expired-lease (crashed Colab) job exists:** Reclaim any expired lease (respecting bounded transient retry limits so permanently broken jobs fail cleanly instead of infinite-looping) and boot 1 Colab notebook immediately to finish the queue.

---

## 3. Operational & Performance Budgets

1. **Submission API Responsiveness (SSH Server Mac):**
   - `/api/web/submit/scene` and `/api/web/submit/swap` MUST return within **`<= 45 s` hard ceiling** (`<= 15 s` p50 for inline Gemini prompt compilation + GCS write + non-blocking wake-up dispatch). HTTP response NEVER waits for Colab GPU boot or video rendering.
   - Streaming uploads MUST stay within `<= 16 MiB` steady-state RAM (`<= 1 MiB` chunk buffer) with deterministic temp-file cleanup.
2. **On-Demand Wake-Up Latency:**
   - Time from successful queue write on the Server Mac to orchestrator launch start MUST be **`<= 2 seconds`** (eliminating the prior 3-hour cron delay).
3. **Zero-Idle Compute Efficiency:**
   - 5-minute safety check when `platodoomsocial/queue/` is empty MUST complete in **`<= 3 seconds`** and consume **`0` Colab sessions / `0` GPU units**.
   - Active Colab notebook MUST execute `runtime.unassign()` within **`<= 30 seconds`** of verifying the queue is empty.
4. **Single-Notebook Concurrency Ceiling:**
   - Maximum concurrent Colab GPU notebooks driven by the Server Mac Social runner MUST be strictly **`<= 1`** at all times, enforced by atomic host-level exclusive locking.
5. **End-to-End Render Envelopes (Colab Pro+):**
   - Cold-start first job: ~3–6 min GPU/model warm-up + ~45s (`8-Step Turbo`) or ~10–12 min (`30-Step Realism` / `30-Step Base`).
   - Subsequent queued jobs in the same warm notebook: **0 s** cold-boot overhead (base model remains resident).
6. **Public Feed Read Resilience:**
   - Direct GCS streaming of `feeds/catalog.json` and `platodoomsocial/<YYYY-MM-DD>/<episode_id>/web_*.mp4` stays `<= 500 ms` catalog load and **100% independent of Server Mac uptime**.

---

## 4. Edge Cases, Failure Modes & Deterministic Recovery

1. **Second Submission Arrives While Colab Is Already Rendering:**
   - The Server Mac API enqueues the new ticket in `platodoomsocial/queue/` and signals the orchestrator; the lock detects an active Colab session and skips booting a second notebook. The warm Colab notebook claims and renders the second job immediately after finishing the first.
2. **Submission Arrives During the Final Seconds of Colab Shutdown (Race Condition):**
   - After the running Colab notebook exits and releases the Server Mac worker loop, the orchestrator performs an immediate post-exit re-check of `platodoomsocial/queue/` before releasing the lock. If a new job slipped in during shutdown, it boots a fresh notebook immediately—and even if the Server Mac crashed before re-checking, the 5-minute safety check catches and renders it automatically.
3. **Colab Disconnects or Crashes Mid-Render:**
   - Each claimed job holds a time-bounded lease with periodic heartbeats. If Colab drops unexpectedly, its lease expires cleanly (`lease_ttl_sec`), the next 5-minute safety check reclaims the job (up to `max_transient_retries`, e.g., `2`), re-queues it, and boots a fresh Colab session. Jobs exceeding retry limits transition deterministically to `FAILED` with diagnostic context rather than looping infinitely and burning GPU credits.
4. **Mixed Profiles in One Warm Session (`8-Step Turbo` → `30-Step Realism` → `30-Step Base`):**
   - Switching between Realism LoRA, Zero-LoRA Base, and Turbo LoRA across consecutive jobs inside one warm Colab notebook MUST cleanly load/unload LoRA adapters and sampler/step settings per job so `r34l1sm` or Turbo LoRA weights NEVER bleed from one user's clip into the next user's clip.
5. **Visual Style + Render Profile Contradiction:**
   - If a client directly POSTs a non-photorealistic `visual_style` (or `>= 1` `refs/styles/` reference) combined with `render_profile: "realism_30step"`, the Server Mac API MUST fail fast with HTTP `400` (or deterministically enforce Base Zero-LoRA per FS-028 invariant, never silently rendering a stylized prompt through Realism LoRA with `r34l1sm`).
6. **Voice Ref Attached + `dialogue_mode: "non_verbal_only"`:**
   - Matching FS-031 precedence, attaching `>= 1` voice reference unconditionally resolves effective `dialogue_mode = "dialogue_allowed"`, preventing silent-clip rejection on valid voice-cloned clips.
7. **Invalid Retention Marker Payload:**
   - Submitting an audio-only marker (`fully_copy`, `partially_copy`, `reference`) on a visual reference or any retention override on a voice reference MUST fail fast with HTTP `400` and a clear diagnostic code (matching FS-030).
8. **Gemini API Key Missing / Exhausted / Rate-Limited on Server Mac:**
   - Auth/billing errors (`401`/`402`/`403`) fail fast immediately with redacted diagnostic messages and zero retries (without blocking already-compiled `QUEUED` jobs from rendering on Colab). Transient `429`/`5xx`/timeouts leave the job in `PENDING_COMPILE` (`HTTP 202`) for automatic retry on the 5-minute safety check.
9. **Midnight UTC Date Rollover During Render:**
   - The `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` path is fixed at submission creation time and stored on both `metadata.json` and the queue ticket, so a clip submitted at `23:58 UTC` and finished at `00:08 UTC` writes all its artifacts into its single original date folder without splitting files across two dates.
10. **Curation Compatibility With `platodoom films`:**
    - Clips published under `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` MUST remain cleanly manageable (visibility toggle, metadata edit, delete) without breaking `feeds/catalog.json` or assuming every catalog entry lives strictly under `channels/<cid>/episodes/`.

---

## 5. Objectively Measurable `{correct required outputs}` & Verification Gate

Run 3 is `{sufficient}` and complete ONLY when all of the following are verified against live runtime reality (Server Mac Web API + live GCS `gs://platodoom-films` + live Gemini API compilation + live Colab notebook run + live Platodoom Social browser session, in addition to automated tests):

1. **Platodoom Social `+ Create` Full Controls Verified:**
   - Visiting Platodoom Social `+ Create` without any passcode or login displays and submits all required controls cleanly: Stylization presets + custom style + `Styles` ref picker, per-ref Retention Analysis dropdown (`Auto`/`Full`/`Partial`/`Transfer`/`Weak` on visual refs only; locked on style refs; absent on voice refs), Render Profile (`30-Step Realism`, `30-Step Base / Non-Realism`, `8-Step Turbo`), Dialogue toggle (auto-locked ON with voice ref), Aspect Ratio, and optional `Creator` / `Title` / `Description`, plus Character Swap.
   - Zero secrets (`AIza...`, service account keys, Bearer tokens) exist anywhere in the static `web/` bundle.
2. **Server Mac Gemini Compilation Verified (Zero `agy` Dependency):**
   - Submitting stylized `30-Step Base (Non-Realism)` with custom per-ref retention and Dialogue ON compiles via the operator's personal Gemini API key into a schema-valid 6-section Ref2VA manifest honoring FS-028, FS-030, and FS-031 (zero `r34l1sm`, locked retention markers, official `(S1)` + `<d>[Language] ...</d>` syntax, `<= 45 s`).
   - Submitting `8-Step Turbo` and `30-Step Realism` each produce properly routed manifests.
3. **GCS `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` & `metadata.json` Verified Live:**
   - Each submission creates `gs://platodoom-films/platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` containing valid `episode_id`, `creator`, `title`, `description`, `time`, `date`, `channel_id`, and `render_profile`.
   - Upon render completion, the exact same date folder contains `master_<id>.mp4`, faststart `web_<id>.mp4`, non-black `poster_<id>.jpg` (`<= 150 KiB`), `video_meta.json`, and updated `metadata.json`.
4. **On-Demand Server Mac Trigger, Sequential Warm Drain & 5-Minute Safety Check Verified:**
   - Submitting clip #1 wakes the Server Mac orchestrator within `<= 2 s` and boots **1** Colab notebook immediately (no 3-hour cron wait).
   - Submitting clip #2 while clip #1 is rendering queues cleanly into `platodoomsocial/queue/`, boots **`0`** extra notebooks (`active_sessions == 1`), and renders sequentially inside the same warm notebook before `runtime.unassign()` shuts Colab down on empty queue.
   - The 5-minute safety check exits with `NOOP_EMPTY_QUEUES` (`<= 3 s`, `0` Colab boots) when idle, and automatically reclaims & launches a simulated expired-lease / stranded job when present.
   - `server/cloudflare_tunnel.py --install-launchd` installs reboot-persistent LaunchAgents for the Web API, Cloudflare Tunnel, AND the 5-minute safety check.
5. **End-to-End Social Feed Publication Verified in Live Browser:**
   - Once Colab finishes rendering a submitted clip, `feeds/catalog.json` updates atomically and the new video plays directly from `https://storage.googleapis.com/platodoom-films/platodoomsocial/<YYYY-MM-DD>/<episode_id>/web_<episode_id>.mp4` in **both** the main Random Feed and the user's selected channel tab, displaying the clean `Creator` (or `Anonymous`), `Title`, and `Description` (or `No description available`) with zero technical clutter.
