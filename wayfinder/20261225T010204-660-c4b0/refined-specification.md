# Refined Specification (Auto-Bridged Stage 1 for Run `20261225T010204-660-c4b0`)

## Active FS-035 (Run 3 of 3) Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261225T010204-660-c4b0/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified plan (`wayfinder/20261225T010204-660-c4b0/architecture-and-dag.md`) across all sections of `functional_specification_035.md` and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (scoped Playwright MCP x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-035 Social `+ Create`, Server Mac API/compiler/orchestrator/launchd, `platodoomsocial/` GCS & batch notebook edits, live browser verification, and comprehensive tests).
- **Stage 4 & 5 Disabled:** Finished work stays cleanly on `agent/plan-20261225T010204-660-c4b0` for human review before merging.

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

## Seed Specification (`functional_specification_035.md`)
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


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — Functional Specification 035 (`platodoom-cli`)

**Run ID:** `20261225T010204-660-c4b0`  
**Target Spec:** `functional_specification_035.md` (Run 3 of 3 — Platodoom Social `+ Create` Full Films Control Parity via Personal Gemini API, `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` GCS Storage & `metadata.json`, On-Demand Server Mac Colab Rendering + 5-Minute Safety Check)  
**Domain Glossary Reference:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

### 1.1 Relevant Workspace Layout (In-Scope Surfaces)

```text
platodoom-cli/
├── web/                                          # Static zero-secret GitHub Pages frontend ({Public TikTok-Style Website})
│   ├── index.html                                # 3-tab media deck ([FEED | + CREATE | CHANNELS]); meta platodoom-gcs-bucket="platodoom-films"
│   ├── config.js                                 # resolvePublicConfig(): public GCS host/bucket, apiBaseUrl, reference & upload caps
│   ├── js/
│   │   ├── app.js                                # Direct GCS catalog boot (<=500ms), non-blocking backend health check, tab/deep-link routing
│   │   ├── api-client.js                         # createApiClient(): HTTP client for /api/web/* endpoints
│   │   ├── create-deck.js                        # CreateDeckController: + Create console UI (Custom Scene + Character Swap + Selfie Ortho + Job polling)
│   │   ├── gcs-feed.js                           # fetchPublicCatalog(), normalizeCatalogEntry(), buildShuffledDeck(), buildChannelDirectory()
│   │   ├── player.js                             # FeedPlayerController: <=3 mounted <video>, 9:16/16:9 blur, clean Creator/Title/Description HUD
│   │   ├── channels-view.js                      # ChannelsViewController: channel cartridges
│   │   └── state.js                              # Lightweight reactive store
│   └── css/
│       └── create.css                            # + Create console hardware plate, CRT viewport, LCD cap strip, picker tabs, ref tray, meta inputs, queue card
├── server/                                       # SSH Server Mac public backend entrypoints & daemon helpers
│   ├── app.py                                    # Delegates to platodoom.web_api.run_web_api_cli()
│   ├── cloudflare_tunnel.py                      # cloudflared Quick/Named tunnel runner & macOS launchd LaunchAgent generator/installer
│   ├── seed_starter_assets.py                    # GCS starter library seeder
│   └── README.md                                 # SSH Server Mac runbook
├── scripts/
│   ├── web_api_server.py                         # Standalone launchd entrypoint -> platodoom.web_api.run_web_api_cli()
│   └── batch_cron_orchestrator.py                # Standalone cron/launchd entrypoint -> platodoom.batch_orchestrator.run_batch_orchestrator_tick()
├── platodoom/
│   ├── web_api.py                                # Independent ThreadingHTTPServer (127.0.0.1:8787), CORS allowlist, streaming multipart, WebOrthoPreviewStore, WebApiService
│   ├── gemini_compiler.py                        # Direct Google Gemini API JSON compiler (personal key, zero agy CLI) + PENDING_COMPILE sweep engine
│   ├── visual_styles.py                          # FS-028/030/031 single source of truth: style presets, aesthetics/dialogue conditioning, retention normalization
│   ├── channels.py                               # Ref2VA render profiles (realism_30step, base_30step, base_20step, turbo_8step), clip/manifest validators, ChannelGCSStore
│   ├── episode_compiler.py                       # compile_single_custom_clip() (supports compiler_backend="gemini", visual_style, retention_mode, dialogue_mode, frames)
│   ├── character_swap.py                         # Character Swap profiles (swap_hero_30step, swap_turbo_8step), ffprobe check, compile_character_swap_prompt(), validate_swap_job_manifest()
│   ├── person_ortho.py                           # synthesize_frontal_person_ortho(), FatalGeminiAuthOrBillingError, _classify_gemini_fatal_error()
│   ├── gcs_storage.py                            # FilmsGCSStore, CANONICAL_GCS_PREFIXES, OCC CAS, package_rendered_video_for_web(), curate_catalog_video(), wipe_all_generated_videos()
│   ├── batch_queue.py                            # GCS FIFO queue engine, covering bj_* metadata, OCC claim, BatchLeaseHeartbeat, retry/cancel/archive
│   ├── batch_orchestrator.py                     # POSIX flock overlap guard, compile sweep, demand pre-check, conditional Colab launcher, run receipts
│   ├── films_colab.py                            # Batch notebook stamping (build_configured_batch_notebook_dict), staging, receipt-first Selenium monitor, launch_conditional_batch_on_colab()
│   ├── films.py                                  # Localhost platodoom films Studio server & curation routes (/api/feeds/catalog, /api/channels/<cid>/videos/<vid>/*, /api/batch/*)
│   ├── watermark.py                              # 3.0s CRT watermark & apply_watermark_on_gcs_object()
│   ├── config.py                                 # DEFAULT_USER_CONFIG_SCHEMA (films.gemini_api_key, storage.gcs_bucket, batch.*, colab.*)
│   ├── cli.py                                    # CLI routing for `platodoom web-api` and `platodoom batch` / `batch-run`
│   └── bundle.py                                 # RUNTIME_BUNDLE_MANIFEST (mirrored in bin/platodoom.mjs)
├── notebooks/
│   ├── MiniMax_H3_Episode_Batch.ipynb            # Warm FIFO Episode/Custom Scene batch renderer (ComfyUI + MiniMax-H3 + Realism/Zero-LoRA/Turbo graphs + runtime.unassign())
│   └── MiniMax_H3_Character_Swap_Batch.ipynb     # Warm FIFO Character Swap V1.5 batch renderer (SAM 3.1 + H3 Relay 2.0 + Hero/Turbo + runtime.unassign())
├── bin/platodoom.mjs                             # Node launcher mirroring RUNTIME_BUNDLE_MANIFEST
└── tests/                                        # Existing test anchors: test_web_api.py, test_batch_storage_and_compiler.py, test_batch_architecture_and_ui.py, test_fs033_wipe_and_metadata.py
```

### 1.2 Active Entry Points & Runtime Configuration

| Surface | Entry Point | Runtime Config / Secrets |
| :--- | :--- | :--- |
| **Public Frontend (GitHub Pages)** | `web/index.html` → `web/js/app.js` | `web/config.js` (`meta[name="platodoom-gcs-bucket"]` = `platodoom-films`, `platodoom-gcs-host` = `https://storage.googleapis.com`, `platodoom-api-base` or `?api=...`). Zero secrets. |
| **SSH Server Mac Web API** | `platodoom web-api` / `scripts/web_api_server.py` / `server/app.py` → `platodoom/web_api.py:run_web_api_cli()` | `PLATODOOM_WEB_API_HOST` (`127.0.0.1`), `PLATODOOM_WEB_API_PORT` (`8787`), `PLATODOOM_GCS_BUCKET`, `PLATODOOM_WEB_API_CORS_ORIGINS` (default `https://*.github.io` + localhost), `PLATODOOM_GEMINI_API_KEY` → `GEMINI_API_KEY` → `~/.platodoom/config.json` `films.gemini_api_key`. |
| **Cloudflare Tunnel & LaunchAgents** | `server/cloudflare_tunnel.py` (`--print-launchd` / `--install-launchd`) | Currently installs ONLY `com.platodoom.web-api.plist` and `com.platodoom.cloudflared.plist` into `~/Library/LaunchAgents/`. Missing 5-minute safety check plist (`StartInterval=300`). |
| **Batch Orchestrator / Safety Check** | `platodoom batch [run|compile|status]` / `scripts/batch_cron_orchestrator.py` → `platodoom/batch_orchestrator.py:run_batch_orchestrator_tick()` | `~/.platodoom/locks/batch_orchestrator.lock` (POSIX `fcntl.flock`), `~/.platodoom/logs/batch_runs/`, `batch.*` & `colab.*` in `~/.platodoom/config.json`. |
| **Local Studio (`platodoom films`)** | `platodoom/films.py` | Direct GCS reads/writes + `/api/feeds/catalog`, `/api/channels/<cid>/videos/<vid>/{visibility,tags,metadata}` + `DELETE`, `/api/batch/*`. |

---

## 2. Current End-to-End Dataflow & Storage (vs. FS-035 Target)

### 2.1 Public Feed Playback (Already Direct-to-GCS — Must Keep Intact)
1. `web/js/app.js:boot()` fetches `https://storage.googleapis.com/platodoom-films/feeds/catalog.json` directly (`fetchPublicCatalog()` in `web/js/gcs-feed.js`) in parallel with a non-blocking `GET /api/web/health` probe.
2. `normalizeCatalogEntry()` resolves any relative `web_video_path` and `poster_path` via `resolvePublicObjectUrl(config, path)` — so paths under `platodoomsocial/<YYYY-MM-DD>/<episode_id>/web_<episode_id>.mp4` and `poster_<episode_id>.jpg` work out-of-the-box for both Random Feed (`FeedPlayerController`) and Channels (`buildChannelDirectory` → `ChannelsViewController` → `channelPlayer`), with zero dependency on the SSH Server Mac.
3. `FeedPlayerController._buildSlideShell()` (`web/js/player.js:249-290`) already renders FS-033 clean metadata: channel pill, `@creator` (or `Anonymous`), clean `title` (suppressing technical slugs via `resolveCleanDisplayTitle()`), and `description` (or `No description available`).

### 2.2 Current `+ Create` Submission & Render Pipeline (and Exact FS-035 Gaps)

```text
CURRENT FLOW (Pre-FS-035):
  web/js/create-deck.js
    │  GET /api/web/library?channel_id=<cid>       [DROPS refs/styles/!]
    │  POST /api/web/submit/scene                  [NO visual_style, render_profile, retention_mode, dialogue_mode, num_frames]
    │  POST /api/web/submit/swap                   [NO render_profile choice]
    ▼
  platodoom/web_api.py (WebApiService)
    │  Hardcodes render_profile="realism_30step" (scene) / "swap_hero_30step" (swap)
    │  Enqueues PENDING_COMPILE into gs://<bucket>/queue/{episodes|swap}/<batch_job_id>.json
    │  Compiles inline via platodoom/gemini_compiler.py (hardcodes visual_style="photorealistic", render_profile="realism_30step")
    │  Catches FatalGeminiAuthOrBillingError inside generic `except Exception` -> silently returns HTTP 202 PENDING_COMPILE!
    │  Publishes manifest ONLY to channels/<cid>/{episodes|jobs}/<id>/{episode|swap_job}.json
    │  NEVER writes platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json
    │  NEVER wakes batch_orchestrator.py on demand (waits up to 3h for cron!)
    ▼
  scripts/batch_cron_orchestrator.py -> platodoom/batch_orchestrator.py
    │  [LATENT BUG] _build_channel_store() passes invalid `config=` kwarg to FilmsGCSStore.__init__()
    │  Scans ONLY queue/episodes/ and queue/swap/ (ignores platodoomsocial/queue/)
    │  Launches up to 2 Colab notebooks IN PARALLEL when max_concurrent_sessions >= 2
    │  No post-exit re-check loop for mixed scene+swap handoff or shutdown-race arrivals
    ▼
  notebooks/MiniMax_H3_Episode_Batch.ipynb & MiniMax_H3_Character_Swap_Batch.ipynb
    │  Scans ONLY queue/{episodes|swap}/
    │  [OVERRIDE BUG] Forces `if job_source == "website": rp_id = "realism_30step"` / `"swap_hero_30step"`!
    │  Writes artifacts ONLY to channels/<cid>/{episodes|jobs}/<id>/
    │  NEVER writes/updates platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json
    │  Publishes web_<id>.mp4, poster_<id>.jpg, video_meta.json, feeds/catalog.json -> runtime.unassign()
```

### 2.3 Current GCS Namespace Guard & Storage Schema
- `CANONICAL_GCS_PREFIXES` (`platodoom/gcs_storage.py:52-59`): `("studio_assets/", "refs/", "channels/", "feeds/", "queue/", "submissions/")`.
  - Both `validate_gcs_object_path()` (`gcs_storage.py:217`) and `_validate_gcs_prefix()` (`gcs_storage.py:255`) immediately reject any path under `platodoomsocial/` with `GCSStorageError("INVALID_OBJECT_PATH", status_code=400)`.
- Bucket public-read IAM (`ensure_public_read_iam()` at `gcs_storage.py:1191`) grants `roles/storage.objectViewer` to `allUsers` at the **bucket** level, and bucket CORS (`initialize_bucket_backbone()` at `gcs_storage.py:1292`) allows `GET, HEAD, OPTIONS` with `Content-Range`/`Accept-Ranges` across the entire bucket — so adding `"platodoomsocial/"` to `CANONICAL_GCS_PREFIXES` automatically inherits public browser streaming and byte-range CORS.
- `curate_catalog_video()` (`gcs_storage.py:3168`) and `package_rendered_video_for_web()` (`gcs_storage.py:2969`) both derive paths exclusively from `_video_prefix_for_kind(channel_id, video_id, video_kind)` → `channels/{cid}/{episodes|jobs}/{vid}`. Neither resolves `meta_path` / `gcs_prefix` from `feeds/catalog.json` or updates `metadata.json`.

---

## 3. Existing Modules & Functions to Reuse (Do Not Duplicate)

### 3.1 Visual Styles, Retention Analysis & Dialogue Conditioning (`platodoom/visual_styles.py`)
Reuse directly in `web_api.py`, `gemini_compiler.py`, and `channels.py`:
- `list_visual_style_presets() -> List[Dict[str, Any]]` (`L307`): Ordered starter presets (`photorealistic`, `low_poly_ps2`, `claymation`).
- `normalize_visual_style_input(raw_style: Any) -> Optional[Dict[str, Any]]` (`L317`): Parses string/dict into `VisualStyleSpec` (`preset`, `label`, `prompt`, `is_stylized`, `triggered_by_style_ref`, `signature`).
- `resolve_visual_style(*, episode_style=None, channel_default_style=None, has_style_reference=None, style_ref_slots=()) -> Dict[str, Any]` (`L436`): Deterministic precedence including `style_ref` auto-promotion when `refs/styles/` attached.
- `normalize_visual_retention_mode(raw: Any, *, allow_auto: bool = True) -> str` (`L827`): Validates `"auto"`, `"fully_preserved"`, `"partially_preserved"`, `"attribute_transfer"`, `"weak_reference"`; rejects audio-only markers (`"fully_copy"`, `"partially_copy"`, `"reference"`).
- `resolve_effective_visual_retention(ref: Mapping, visual_style: Optional[Mapping] = None) -> Dict[str, Any]` (`L867`): Resolves locked marker, auto marker, short label, and conflict advisories.
- `condition_aesthetics_markdown_for_style(aesthetics_md: str, visual_style)` (`L542`) and `condition_aesthetics_markdown_for_dialogue(aesthetics_md: str, dialogue_mode: str)` (`L602`): Already wired inside `compile_single_custom_clip()`.

### 3.2 Validation, Profiles & GCS Reference Listing (`platodoom/channels.py`)
- `validate_clip_reference_caps(visual_refs, voice_refs=()) -> Dict[str, Any]` (`L912`): Enforces `1..9` visual (incl. styles), `0..3` voice (`<= 15.0s` + `0.25s` tol), `<= 12` combined, AND calls `validate_visual_retention_mode()` on every visual ref and `validate_voice_no_retention_override()` on every voice ref (HTTP `400` `INVALID_RETENTION_MODE`).
- `validate_dialogue_mode(raw, *, field_label=..., default=..., allow_none=...)` (`L1603`) and `resolve_effective_clip_dialogue_mode(clip, episode_dialogue_mode=...)` (`L1637`): Enforces `"non_verbal_only"` vs `"dialogue_allowed"` and auto-locks `"dialogue_allowed"` whenever voice refs are present.
- `snap_clip_num_frames(raw_value, *, default=124) -> int` (`L688`) and `VALID_CLIP_NUM_FRAMES = (56, 73, 90, 107, 124)`.
- `resolve_render_profile(profile_id, ..., strict=True, channel_kind="ref2va")` (`L3452`) & `resolve_effective_render_profile_for_style(requested_profile, visual_style=..., steps=..., channel_id=..., env=..., strict=True)` (`L3646`): Supports `realism_30step`, `base_30step`, `base_20step`, `turbo_8step` and enforces Turbo/Base Zero-LoRA guards.
- `validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None)` (`L5006`): Already handles `visual_style`, `assets.styles`, per-ref `retention_mode`, per-clip `dialogue_mode` (FS-031 syntax validation), `ref_image_size`, `creator`/`title`/`description`, and all 3 Ref2VA profiles!
- `ChannelGCSStore.list_reference_files(include_videos=True, include_voices=True, include_asset_subfolders=True)` (`L8452`): **Already** scans `refs/styles/` into `categories["styles"]` with `kind="style"`!
- `ChannelGCSStore.validate_episode_assets_on_gcs(manifest)` (`L8985`): **Already** checks `assets["styles"]` and `kind == "style"` under `refs/styles/`!

### 3.3 Single-Clip Ref2VA Compiler & Swap Compiler (`platodoom/episode_compiler.py`, `platodoom/character_swap.py`)
- `compile_single_custom_clip(..., compiler_backend="gemini", visual_style=..., render_profile=..., dialogue_mode=..., num_frames=..., aspect_ratio=..., genai_client_fn=...)` (`episode_compiler.py:3848`):
  - **Already** supports `compiler_backend="gemini"` via `platodoom.gemini_compiler.invoke_gemini_structured_json()` (zero `agy` CLI!).
  - **Already** binds `refs/styles/` in selection order (`_normalize_single_clip_visual_references()` at `L3722`), propagates per-ref `retention_mode` (`_copy_visual_retention_field`), honors `visual_style`, `render_profile`, `dialogue_mode` (with voice-ref auto-lock), and `num_frames`, and returns `{ok, clip, visual_style, render_profile, ref_image_size, compile_ms, latency_ms, compiler_backend, compiler_telemetry}`.
- `resolve_character_swap_profile(profile_id, ..., strict=True)` (`character_swap.py:272`), `compile_character_swap_prompt(..., backend="gemini")` (`character_swap.py:1197`), `validate_swap_job_manifest(...)` (`character_swap.py:1640`): Already support both `swap_hero_30step` and `swap_turbo_8step` with zero-`r34l1sm` guards.
- `resolve_compiler_gemini_api_key(...)` (`gemini_compiler.py:76`) & `invoke_gemini_structured_json(...)` (`gemini_compiler.py:201`): Already enforce `<= 45.0s` budget and immediate `FatalGeminiAuthOrBillingError` on missing key or HTTP `401`/`402`/`403` (`0` retries).

### 3.4 Locking, Queueing, Heartbeats & Headless Colab Worker (`platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films_colab.py`)
- `acquire_orchestrator_lock(lock_path)` / `release_orchestrator_lock(fd)` / `is_orchestrator_locked(lock_path)` (`batch_orchestrator.py:206-277`): Non-blocking POSIX `fcntl.flock` mutual exclusion (`0o600`).
- `BatchLeaseHeartbeat`, `claim_next_fifo_job`, `renew_job_lease`, `record_job_progress`, `complete_batch_job`, `fail_or_requeue_batch_job`, `archive_expired_terminal_jobs` (`batch_queue.py`).
- `stage_batch_colab_notebook()` (`films_colab.py:3051`), `run_selenium_colab_batch_worker()` (`films_colab.py:3247`), `parse_batch_receipt_from_output()` (`films_colab.py:3229`): Already implement zero-Drive-OAuth notebook upload, receipt-first `PLATODOOM_BATCH_RECEIPT_JSON:` detection prior to `runtime.unassign()` disconnect dialog, and clean WebDriver teardown.

---

## 4. Required Code Edits, Additions, Latent Bugs & Caller Impact

### 4.1 Verified Latent Bugs Found During Codebase Inspection (Must Fix at Root Cause)
1. **`platodoom/batch_orchestrator.py:403` (`_build_channel_store`)**: Calls `FilmsGCSStore(config=dict(config) if ..., env=env)` — **crashes at runtime** with `TypeError: FilmsGCSStore.__init__() got an unexpected keyword argument 'config'` whenever `store` is not mocked (all live CLI/cron/safety-check invocations!). Fix by passing `bucket`/`project_id`/`credentials_path` extracted from `config.get("storage")` or letting `FilmsGCSStore(env=env)` resolve config natively.
2. **`platodoom/web_api.py:1647 & 1798` (`submit_custom_scene`, `submit_character_swap`)**: `FatalGeminiAuthOrBillingError` inherits from `RuntimeError` (`platodoom/person_ortho.py:46`), NOT `FilmsError`. Currently falls into `except Exception as exc:` and silently defers HTTP `401/402/403`/missing-key errors to `HTTP 202 PENDING_COMPILE` instead of failing fast with redacted actionable error (FS-035 §2.2, §4.8). Must catch `FatalGeminiAuthOrBillingError` explicitly, mark/clean up or fail fast (`0` retries), and return redacted error without leaking key characters.
3. **`notebooks/MiniMax_H3_Episode_Batch.ipynb` (Cell 5 `L2386-2394`) & `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb` (Cell 5 `L5043`)**: Hardcode `if job_source == "website": rp_id = "realism_30step"` / `"swap_hero_30step"`, silently discarding user-selected `base_30step` / `turbo_8step` / `swap_turbo_8step` render profiles! Must honor manifest `render_profile` for all sources (`studio`, `website`, `platodoomsocial`).

### 4.2 Detailed File-by-File Edit & Caller Matrix

| File | Current State / Gap | Required Modifications | Upstream Callers / Downstream Consumers |
| :--- | :--- | :--- | :--- |
| **`platodoom/gcs_storage.py`** | `CANONICAL_GCS_PREFIXES` (`L52`) omits `"platodoomsocial/"`. `_video_prefix_for_kind` (`L2869`), `package_rendered_video_for_web` (`L2969`), `curate_catalog_video` (`L3168`) hardcode `channels/{cid}/{folder}/{vid}`. `wipe_all_generated_videos` (`L3450`) only matches `channels/<cid>/(?:episodes\|jobs)/.+`. | 1. Add `"platodoomsocial/"` to `CANONICAL_GCS_PREFIXES`.<br>2. Add `platodoomsocial` path/ID helpers (`generate_social_episode_id`, `build_social_episode_prefix`, `build_social_metadata_doc`, `write_social_metadata_json`).<br>3. Add optional `gcs_output_prefix` to `package_rendered_video_for_web()` (writing `web_<id>.mp4`, `poster_<id>.jpg`, `video_meta.json`, updating `metadata.json` when under `platodoomsocial/`, and recording `meta_path` & `gcs_prefix` in `feeds/catalog.json`).<br>4. Update `curate_catalog_video()` to resolve actual video prefix from `feeds/catalog.json` (`meta_path` / `web_video_path`) before falling back to `channels/{cid}/{folder}/{vid}`, sync `metadata.json` on `set_metadata` for `platodoomsocial/` items, and delete all objects under the resolved prefix on `delete`. | Callers: `web_api.py`, `batch_queue.py`, `channels.py`, `films.py` (`/api/channels/<cid>/videos/<vid>/*`), `watermark.py`, `tests/test_fs033_wipe_and_metadata.py`. |
| **`platodoom/channels.py`** | `publish_episode_manifest()` (`L9088`) and `publish_swap_job_manifest()` (`L9391`) hardcode `channels/{cid}/{episodes\|jobs}/{id}/`. `list_episodes()` (`L8716`) and `list_swap_jobs()` (`L9131`) only list `channels/{cid}/{episodes\|jobs}/` (missing `platodoomsocial/` catalog entries for `platodoom films` curation). `_collect_object_path_from_ref()` (`L8975`) allowlist omits `"platodoomsocial/"`. | 1. Accept optional `gcs_output_prefix` on `publish_episode_manifest()` and `publish_swap_job_manifest()` so Social manifests publish cleanly into `platodoomsocial/<YYYY-MM-DD>/<episode_id>/{episode\|swap_job}.json`.<br>2. Add `"platodoomsocial/"` to `_collect_object_path_from_ref()` recognized prefixes.<br>3. Merge catalog-indexed `platodoomsocial/` videos matching `channel_id` into `list_episodes()` / `list_swap_jobs()` (preserving `object_prefix`, `meta_path`, `source="platodoomsocial"`, `creator`/`title`/`description`, `hidden`, `tags`) so `platodoom films` curation UI manages them seamlessly without breaking existing studio entries. | Callers: `batch_queue.py`, `gemini_compiler.py`, `web_api.py`, `films.py`. |
| **`platodoom/batch_queue.py`** | All queue paths hardcode `queue/{episodes\|swap}/` and `queue/{episodes\|swap}/archive/`. `VALID_JOB_SOURCES` (`L41`) is `("studio", "website")` (missing `"platodoomsocial"`). `enqueue_website_submission_job()` (`L1028`) hardcodes `realism_30step`/`swap_hero_30step` and `queue/{qkind}/`. `transition_compiled_job_to_queued()` (`L1122`) hardcodes `channels/{cid}/{episodes\|jobs}/{id}/`. | 1. Add `"platodoomsocial"` to `VALID_JOB_SOURCES` (preserving `"website"` backward compat).<br>2. Support `platodoomsocial/queue/<batch_job_id>.json` & `platodoomsocial/queue/archive/<YYYY-MM>/<batch_job_id>.json` alongside `queue/{episodes\|swap}/` across `inspect_queues_demand()`, `list_batch_queue_jobs()`, `claim_next_fifo_job()`, `resolve_batch_job_location()`, `archive_expired_terminal_jobs()`, and `enqueue_website_submission_job()` (accepting `queue_namespace="platodoomsocial"` or routing social jobs cleanly).<br>3. Store & preserve `gcs_output_prefix`, `metadata_object_path`, `episode_date`, and real `render_profile_id` on `BatchJobRecord` + covering `bj_*` metadata (`bj_prefix` or `bj_source`, `bj_profile`, `bj_queue`).<br>4. Pass `gcs_output_prefix` through `transition_compiled_job_to_queued()` into `store.publish_episode_manifest()` / `publish_swap_job_manifest()` and set `checkpoint_prefix = f"{gcs_output_prefix}/"`. | Callers: `web_api.py`, `gemini_compiler.py`, `batch_orchestrator.py`, `films.py` (`/api/batch/*`), `films_colab.py`, `tests/test_batch_storage_and_compiler.py`. |
| **`platodoom/gemini_compiler.py`** | `compile_website_custom_scene_submission()` (`L629`) hardcodes `render_profile="realism_30step"` (`L683`, `L728`) and `visual_style="photorealistic"` (`L729`), omits `styles` in `_extract_visual_refs_from_submission()` (`L615`) & `assets.styles` (`L748`), omits `visual_style`/`ref_image_size` on manifest, and propagates stale pre-voice-override `dialogue_mode`. `compile_website_swap_submission()` (`L785`) hardcodes `swap_hero_30step`. `sweep_pending_compile_jobs()` (`L1037`) scans only `queue/{episodes\|swap}/`. | 1. Extract & validate `visual_style` (`resolve_visual_style`), `styles` refs, per-ref `retention_mode`, `render_profile` (`realism_30step`, `base_30step`, `base_20step`, `turbo_8step`), `dialogue_mode` (auto-locked ON with voice ref), and `num_frames` (`56`/`73`/`90`/`107`/`124`).<br>2. Enforce Visual Style + Realism LoRA guard (never emit stylized prompt with `realism_30step`/`r34l1sm`).<br>3. Pass all controls into `compile_single_custom_clip(..., compiler_backend="gemini")`, populate `assets.styles`, `visual_style`, `ref_image_size`, effective `render_profile`, effective `dialogue_mode`, `source`, and `gcs_output_prefix`.<br>4. Honor `swap_hero_30step` (default) / `swap_turbo_8step` in `compile_website_swap_submission()`.<br>5. Include `platodoomsocial/queue/` in `sweep_pending_compile_jobs()`. | Callers: `web_api.py`, `batch_orchestrator.py`, `tests/test_batch_storage_and_compiler.py`, `tests/test_web_api.py`. |
| **`platodoom/web_api.py`** | `get_library()` (`L1239`) omits `styles` (`refs/styles/`) & style presets/options. `_normalize_scene_submission_payload()` (`L1509`) hardcodes `realism_30step`, drops `visual_style`/`dialogue_mode`/`num_frames`/`styles`. `_normalize_swap_submission_payload()` (`L1662`) hardcodes `swap_hero_30step`. `submit_custom_scene()` / `submit_character_swap()` write to `queue/` + `channels/`, ignore `metadata.json`, swallow `FatalGeminiAuthOrBillingError` into HTTP 202, and never wake orchestrator. `get_job_status()` / `_find_archived_job()` only check `queue/`. | 1. Include enriched `styles` (`refs/styles/`), `visual_style_presets` (`list_visual_style_presets()`), `render_profiles`, and `frame_options` in `GET /api/web/library`.<br>2. Accept & strictly validate `visual_style`, `styles` refs (fixed `attribute_transfer`, reject incompatible retention override with HTTP 400), per-ref `retention_mode` (audio-only & voice overrides rejected HTTP 400), `render_profile` (reject stylized + `realism_30step` contradiction with HTTP 400 or enforce Base Zero-LoRA per spec), `dialogue_mode` (auto-locked `dialogue_allowed` with voice ref), and `num_frames` (`56`/`73`/`90`/`107`/`124`).<br>3. Accept optional `render_profile` (`swap_hero_30step` / `swap_turbo_8step`) on `/api/web/submit/swap`.<br>4. Generate collision-resistant `episode_id` + fixed UTC `date` (`YYYY-MM-DD`) at submission time, write `platodoomsocial/<YYYY-MM-DD>/<episode_id>/metadata.json` immediately, enqueue into `platodoomsocial/queue/`, fail fast with redacted error on `FatalGeminiAuthOrBillingError` (`401`/`402`/`403`, `0` retries), and trigger non-blocking on-demand orchestrator wake-up (`<= 2s`, injectable hook for tests).<br>5. Update `get_job_status()` / `_find_archived_job()` for `platodoomsocial/queue/` (+ archive) and truthful stage labels (`Preparing Prompt`, `Queued — #N in line`, `Booting Renderer / Rendering`, `Live in Feed!`). | Callers: `web/js/api-client.js`, `server/app.py`, `scripts/web_api_server.py`, `platodoom/cli.py`, `tests/test_web_api.py`, `tests/test_fs033_wipe_and_metadata.py`. |
| **`platodoom/batch_orchestrator.py`** | Latent `FilmsGCSStore(config=...)` TypeError (`L403`). Runs episodes+swap in parallel when `max_concurrent_sessions >= 2`. Single pass without post-exit queue re-check loop. No non-blocking on-demand trigger helper for `web_api.py`. | 1. Fix `_build_channel_store()` `FilmsGCSStore` constructor call.<br>2. Add single-session (`max_active_sessions=1`) + post-exit re-check drain loop (re-checks queues before releasing POSIX `flock` so mixed scene+swap jobs or shutdown-race submissions boot the next notebook immediately while keeping `<= 1` active Colab notebook at all times).<br>3. Add `trigger_ondemand_orchestrator(...)` non-blocking background dispatcher (checks `is_orchestrator_locked` fast; if idle, spawns detached/background single-session tick within `<= 2s`; if busy, returns `already_running` with `0` extra notebooks).<br>4. Support `platodoomsocial/queue/` in demand inspection, compile sweep, and archive compaction (also honoring `queue_scope` / `platodoomsocial` filter for the 5-min safety check). | Callers: `web_api.py`, `scripts/batch_cron_orchestrator.py`, `platodoom/cli.py`, `tests/test_batch_architecture_and_ui.py`. |
| **`platodoom/films_colab.py`** | `build_configured_batch_notebook_dict()` (`L2841`) & `stage_batch_colab_notebook()` (`L3051`) stamp standard batch params and stage to `queue/{qkind}/staged/`. `_queue_requires_turbo_preload()` (`L3772`) checks `required_profiles`. | 1. Ensure `build_configured_batch_notebook_dict` / `stage_batch_colab_notebook` stay aligned with any new notebook `@param` (e.g., `QUEUE_PREFIXES` if added, or verify default scanning of both `platodoomsocial/queue/` and `queue/<kind>/`).<br>2. Verify `_queue_requires_turbo_preload` and `_queue_requires_realism_preload` handle `base_30step`/`base_20step` cleanly (zero Realism LoRA preload when only Base/Turbo jobs queued). | Callers: `batch_orchestrator.py`, `films.py` (`/api/batch/launch`), `tests/test_batch_architecture_and_ui.py`. |
| **`scripts/batch_cron_orchestrator.py`** & **`server/cloudflare_tunnel.py`** | `batch_cron_orchestrator.py` defaults to `max_concurrent_sessions` from config. `cloudflare_tunnel.py:build_launchd_plists()` (`L125`) emits only `com.platodoom.web-api.plist` and `com.platodoom.cloudflared.plist`. | 1. Add `--single-session` / `--social-safety-check` flag (or make safety-check mode enforce `max_concurrent_sessions=1` + post-exit re-check + `<= 3s` empty-queue NOOP) in `scripts/batch_cron_orchestrator.py`.<br>2. Add 3rd LaunchAgent plist (e.g. `com.platodoom.social-safety-check.plist`) with `StartInterval: 300` (5 minutes) in `server/cloudflare_tunnel.py:build_launchd_plists()`, installed by `--install-launchd` and printed by `--print-launchd`. | Callers: macOS `launchd` on SSH Server Mac, `server/README.md`, `tests/test_web_api.py`. |
| **`notebooks/MiniMax_H3_Episode_Batch.ipynb`** | Scans only `queue/episodes/`. Hardcodes `if job_source == "website": realism_30step` (`Cell 5 L2386`). Hardcodes `ep_gcs_prefix = channels/{cid}/episodes/{id}` (`L2367`) and `package_and_publish_web_delivery` `prefix = channels/...` (`Cell 1 L1425`). Does not update `metadata.json`. | 1. Scan & FIFO-claim eligible `episodes` jobs across BOTH `platodoomsocial/queue/` and `queue/episodes/` (`scan_queued_profiles`, `claim_next_fifo_job`).<br>2. Remove hardcoded `if job_source == "website"` profile override; honor manifest `render_profile` (`realism_30step`, `base_30step`/`base_20step`, `turbo_8step`) & enforce zero LoRA bleed across mixed consecutive jobs in one warm ComfyUI session (including optional ComfyUI `/free` VRAM hygiene between profile switches + clean UNET `"1"` graph wiring).<br>3. Honor `gcs_output_prefix` from job/manifest (falling back to `channels/{ep_channel}/episodes/{ep_id}`), add `"platodoomsocial/"` to `resolve_manifest_asset_gcs_path()`, write/update `<gcs_output_prefix>/metadata.json` with final media URLs/paths when under `platodoomsocial/`, and atomically update `feeds/catalog.json` before `runtime.unassign()`. | Callers: `films_colab.py` (stamping/uploading), `batch_orchestrator.py`, `tests/test_batch_storage_and_compiler.py`, `tests/test_fs033_wipe_and_metadata.py`. |
| **`notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`** | Scans only `queue/swap/`. Hardcodes `if job_source == "website": swap_hero_30step` (`Cell 5 L5043`). Hardcodes `active_job_gcs_prefix = channels/{cid}/jobs/{id}` (`L5017`, `L5029`) and `package_and_publish_web_delivery` `prefix = channels/...` (`Cell 1 L4069`). Does not update `metadata.json`. | 1. Scan & FIFO-claim eligible `swap` jobs across BOTH `platodoomsocial/queue/` and `queue/swap/`.<br>2. Remove hardcoded `if job_source == "website"` override; honor manifest `render_profile.profile_id` (`swap_hero_30step` default or `swap_turbo_8step`) with existing zero-`r34l1sm` / zero-Realism-LoRA guards and lazy FL2V Turbo LoRA download.<br>3. Honor `gcs_output_prefix` (falling back to `channels/{sw_channel}/jobs/{id}`), write/update `<gcs_output_prefix>/metadata.json` when under `platodoomsocial/`, and update `feeds/catalog.json` before `runtime.unassign()`. | Callers: `films_colab.py`, `batch_orchestrator.py`, `tests/test_batch_storage_and_compiler.py`, `tests/test_fs033_wipe_and_metadata.py`. |
| **`web/js/api-client.js`**, **`web/js/create-deck.js`**, **`web/css/create.css`** | `api-client.js` omits `visual_style`, `render_profile`, `dialogue_mode`, `num_frames` on `submitCustomScene` and `render_profile` on `submitCharacterSwap`. `create-deck.js` lacks Styles tab, Visual Style selector + custom text, Render Profile selector (+ consistency lock-out on Realism when stylized), per-ref Retention dropdown (`Auto`/`Full`/`Partial`/`Transfer`/`Weak` on visual refs; locked `Transfer` on style refs; absent on voice refs), Dialogue OFF/ON toggle (+ auto-lock ON with voice ref), Frames selector (`56f`–`124f`), Swap profile selector, and dynamic Queue Telemetry card. | 1. Extend `api-client.js` payloads for `submitCustomScene` and `submitCharacterSwap`.<br>2. Hydrate `library.styles` + `STYLES` picker tab in `create-deck.js` (counting toward `1..9` visual cap).<br>3. Add Visual Style selector (`Photorealistic`, `Low-Poly PS2 3D CG`, `Claymation Stop-Motion`, `Custom...`) + custom style text input.<br>4. Add Render Profile selector (`30-Step Realism`, `30-Step Base (Non-Realism)`, `8-Step Turbo`) with deterministic guard disabling `30-Step Realism` and auto-switching to `30-Step Base (Non-Realism)` whenever a stylized preset/custom text or `>= 1` Style Reference is active (still allowing switch between `Base` and `Turbo`).<br>5. Add compact Retention Analysis `<select>` on every selected visual ref chip (`People`/`Items`/`Sets`: `Auto`, `Full`, `Partial`, `Transfer`, `Weak`; `Styles`: fixed `Transfer` badge; `Voices`: zero retention dropdown).<br>6. Add Dialogue `OFF / ON` toggle auto-locked `ON` whenever `voiceRefs.length >= 1` (restoring manual control when voice refs removed).<br>7. Add clip duration/frames selector (`56f`, `73f`, `90f`, `107f`, `124f` default).<br>8. Add optional `30-Step Hero` / `8-Step Turbo` selector in Character Swap mode.<br>9. Update `_renderQueueCard()` & LCD cap strip to show selected profile & truthful stages (`Preparing Prompt` → `Queued (#N in line)` → `Booting Renderer / Rendering` → `Live in Feed!`).<br>10. Style all new controls cohesively in `web/css/create.css` while preserving mobile layout and zero secrets in `web/`. | Downstream: GitHub Pages static bundle, `web/js/app.js` (`onWatchVideo` → `refreshCatalog`). |
| **`platodoom/watermark.py`** (Secondary Curation Compatibility) | `_EPISODE_OBJECT_RE` & `_SWAP_JOB_OBJECT_RE` (`L1037-1038`) only match `channels/<cid>/{episodes\|jobs}/<vid>/...`. | Recognize `platodoomsocial/<YYYY-MM-DD>/<episode_id>/...` in `apply_watermark_on_gcs_object()` and forward `gcs_output_prefix` to `package_rendered_video_for_web()` if retroactive watermarking is invoked on a Social clip. | Callers: `platodoom/films.py` on-demand watermark action. |
| **`platodoom/bundle.py` & `bin/platodoom.mjs`** (Bundle Parity Check) | `test_batch_architecture_and_ui.py:test_07_bundle_manifest_and_node_python_digest_parity` checks exact parity between `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST`. | If any **new** Python/script module is added to the runtime, register it identically in BOTH `platodoom/bundle.py` and `bin/platodoom.mjs`. Prefer extending existing modules (`web_api.py`, `batch_queue.py`, `batch_orchestrator.py`, `gcs_storage.py`, `gemini_compiler.py`) to keep bundle surface lean. | Checked by `tests/test_batch_architecture_and_ui.py`. |

### 4.3 Existing Test Anchors to Update / Extend (Zero Regression)
- `tests/test_web_api.py` (CORS, `/api/web/library`, ortho preview/approve, 15s swap upload, scene/swap submit, `cloudflare_tunnel.py` LaunchAgents).
- `tests/test_batch_storage_and_compiler.py` (covering metadata pre-check, concurrent FIFO claim, fencing/heartbeat/reclaim, retries/cancel/archive, Gemini compiler, batch notebooks AST & inline worker tests).
- `tests/test_batch_architecture_and_ui.py` (cold-boot budget, batch notebook stamping, conditional launch, receipt-first Selenium monitor, `flock` overlap, bundle digest parity).
- `tests/test_fs033_wipe_and_metadata.py` (metadata bounds, `curate_catalog_video`, all 5 notebooks AST checks, `web/` JS syntax checks).

