# Implementation Blueprint (Auto-Bridged for Run `20261204T232705-789-ylm1`)

## Strict Stage 3 Disjoint File-Ownership Partition (Zero Merge Overlap — MANDATORY)
Before editing any file, every active Stage 3 implementer MUST claim its owned paths on the Stage 3 Blackboard and post/verify shared exported function signatures and JSON payload field names so zero files overlap across worktrees:
- **`storage-implementer` (Exclusive Owner of GCS FIFO Queues, SSH Server Mac Gemini Compiler & 2 Brand-New Warm Colab Batch Notebooks):** Exclusively owns `platodoom/batch_queue.py` (new dual FIFO queue engine under `queue/episodes/` & `queue/swap/`, atomic GCS generation-precondition claiming, lease heartbeats, stale-lease reclamation, per-clip checkpoint tracking, bounded transient retries & immediate poison-job fail-fast), `platodoom/gemini_compiler.py` (new SSH Server Mac direct Gemini API prompt compiler reusing the Gemini key with zero `agy`/`craft-lookup` dependency: 1-clip `realism_30step` Custom Scenes + automatic random Seed Bank draw & co-star fill, and `swap_hero_30step` Character Swaps mapping required `target_description` to SAM 3.1), and the two brand-new warm Colab batch drainer notebooks (`notebooks/MiniMax_H3_Episode_Batch.ipynb` and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`) with warm ComfyUI loop, per-clip GCS checkpointing/resume, automatic web packaging/catalog updates, and mandatory `runtime.unassign()` upon empty queue. Must NOT edit `films_colab.py`, `films.py`, or the 3 direct notebooks.
- **`architecture-implementer` (Exclusive Owner of SSH Server Mac Cron Orchestrator, Conditional Colab Batch Launcher, Studio Batch Queue UI & Bundle Manifests):** Exclusively owns `scripts/batch_cron_orchestrator.py` (new SSH Server Mac cron daemon with exclusive lockfile, Gemini compile sweep, smart conditional queue inspection booting ONLY notebooks with queued jobs, and clean Colab monitoring), `platodoom/films_colab.py` (conditional batch notebook staging/launching strictly isolated from the 3 direct instant-run notebooks so studio runs never wait behind queues), `platodoom/films.py` (`Add to Batch Queue` buttons, live Batch Queue status panel with `Cancel`/`Retry`, and manual conditional `Run Batch` buttons), and hermetic bundle manifests (`platodoom/bundle.py`, `bin/platodoom.mjs`, `package.json`). Must NOT edit `batch_queue.py`, `gemini_compiler.py`, or `notebooks/*_Batch.ipynb`.

## Refined Specification
# Refined Specification (Auto-Bridged for Run `20261204T232705-789-ylm1`)

## Seed Specification (`functional_specification_004.md`)
# Functional Specification 004: Automated FIFO Google Colab Batch Rendering System & SSH Server Mac Scheduler

**Status:** Approved Requirements — Locked After `/grill-me` Alignment (`DO NOT CODE YET`)  
**Target Product:** Dedicated Google Colab FIFO Batch Notebooks, Unified GCS Job Queues, `platodoom films` Manual Batch Controls, and SSH Server Mac Cron Orchestrator & Gemini Prompt Compiler  
**Prerequisite Specification:** Builds directly on the unified GCS bucket, `9:16`/`16:9` manifest, and web-delivery metadata contracts defined in `functional_specification_003.md`  
**Downstream Consumer:** Drains public website submissions produced by `functional_specification_005.md` alongside jobs queued from `platodoom films`  
**Evaluation Taxonomy:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Executive Summary, Strictly-Colab Mandate & Direct-Run Isolation

### 1.1 Desired `{functionality}`
Transform **PLATODOOM // FILMS** from a single-job-at-a-time runner into a reliable, hands-off **automated FIFO batch video rendering system** powered strictly by **Google Colab Pro+**, draining jobs from both the public website (Spec 005) and jobs queued by the operator inside `platodoom films`.

Specifically, the system MUST deliver five core capabilities:
1. **Strict Direct-Run Isolation (Zero Waiting for Studio Runs):**
   - Preserve the three existing direct `platodoom films` notebooks (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) strictly for immediate single-job launches so operator-triggered studio jobs NEVER wait behind any batch queue.
   - Introduce **two brand-new, dedicated Warm FIFO Batch Queue Colab notebooks** (`MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`) that exclusively drain queued batch jobs without interfering with direct studio execution.
2. **Unified GCS FIFO Queues (Both Sources, Strictly FIFO):**
   - Maintain two independent FIFO queues inside the unified GCS bucket (`queue/episodes/` and `queue/swap/`), draining strictly in **First-In, First-Out (FIFO)** order by enqueue timestamp across both website submissions and studio-queued jobs.
3. **Smart Conditional Launch & Zero-Idle GPU Shutdown:**
   - Support **both** manual batch triggering from the `platodoom films` UI and automated **cron-scheduled** triggering from the separate **SSH Server Mac**.
   - Before booting ANY Colab session, inspect both GCS queues and **ONLY boot a notebook if its specific queue has waiting jobs** (for example, never boot the Episode Batch notebook when only Character Swap jobs are queued, and boot nothing at all when both queues are empty).
   - Keep ComfyUI and MiniMax-H3 models warm in GPU memory across every consecutive job in a batch, and immediately disconnect the Colab runtime (`runtime.unassign()`) the moment the queue drains to zero so Colab Pro+ never burns idle compute units.
4. **Decoupled Prompt Compilation on SSH Server Mac (Gemini API):**
   - Compile incoming website submissions into validated MiniMax-H3 manifests directly on the **SSH Server Mac via the Gemini API** (reusing the same Gemini API key already used for frontal-ortho selfie processing—zero `agy` installation or login required on the SSH Server Mac, and zero `craft-lookup` dependency).
   - Ensure jobs enter the GPU-ready FIFO queues fully compiled and validated so expensive Colab A100/L4 GPU time is never wasted waiting on LLM prompt generation.
5. **Crash-Safe Clip Checkpointing, Automated Publishing & Studio Queue Visibility:**
   - Checkpoint every completed clip immediately to GCS so a mid-episode Colab disconnect resumes cleanly at the next unfinished clip rather than repeating prior work.
   - Automatically generate archival masters, optional 3.0-second CRT watermarks, web-optimized copies (`web_*.mp4`), poster thumbnails (`poster_*.jpg`), and `video_meta.json`, atomically publishing finished videos into `feeds/catalog.json` before advancing to the next queued job.
   - Expose a clean **Batch Queue** view inside `platodoom films` allowing the operator to enqueue studio jobs (**"Add to Batch Queue"**), inspect live status across both FIFO queues, cancel pending jobs, retry failed jobs, and manually launch batch runs (**"Run Batch"**).

### 1.2 Explicit Platform & Scope Boundaries
- **Strictly Google Colab Pro+ ONLY:** All batch GPU rendering runs exclusively on Google Colab Pro+. Do **not** introduce third-party GPU cloud vendors (no RunPod, Modal, Replicate, or paid serverless GPU services).
- **Zero `craft-lookup` Dependency:** Neither the SSH Server Mac Gemini API compiler nor `platodoom films` local headless `agy` may probe or depend on `craft-lookup`.
- **Strict Non-Regression Boundary:** All direct single-job `platodoom films` and `platodoom films swap` runs, LoRA SHA-256 / no-`r34l1sm` invariants (Spec 001), 3.0-second CRT watermark contracts (Spec 002), and GCS / `9:16` / Custom Clip Builder capabilities (Spec 003) MUST remain 100% intact.

---

## 2. Canonical GCS FIFO Queue Model & Job State Machine

### 2.1 Dual Independent FIFO Queues
Two strictly separate queues prevent GPU model/LoRA thrashing between Ref2VA Episode rendering and SAM 3.1 + FL2V Character Swap rendering:
- **Episode / Custom Scene Queue (`gs://<bucket>/queue/episodes/`):** Drained exclusively by `MiniMax_H3_Episode_Batch.ipynb`. Accepts 1-clip website Custom Scene submissions (`realism_30step`) and `1..N`-clip Ref2VA episodes explicitly added to the batch queue from `platodoom films`.
- **Character Swap Queue (`gs://<bucket>/queue/swap/`):** Drained exclusively by `MiniMax_H3_Character_Swap_Batch.ipynb`. Accepts website Character Swap submissions (`swap_hero_30step`) and Character Swap jobs explicitly added to the batch queue from `platodoom films`.

### 2.2 Deterministic Job Lifecycle State Transitions
Every batch job transitions strictly through explicit, observable states recorded in its canonical GCS job record:

1. **`PENDING_COMPILE`** *(Website submissions only)*:
   - Raw validated website submission (selected channel, references, scenario or pre-made channel preset, aspect ratio, or Character Swap source video + 1 character + target description) awaiting Gemini API prompt compilation on the SSH Server Mac.
   - Studio-queued jobs from `platodoom films` arrive already compiled via local headless `agy` (or Verbatim) and skip directly to `QUEUED`.
2. **`QUEUED`**:
   - Holds a fully compiled, schema-validated `episode.json` or `swap_job.json` manifest in GCS with every referenced GCS object verified present and ready for immediate GPU execution.
   - Carries a monotonic UTC enqueue timestamp (`queued_at`) establishing strict **FIFO** ordering.
3. **`CLAIMED`**:
   - Atomically leased by a specific running Colab worker (`worker_id`, `claimed_at`, `lease_expires_at`) using GCS conditional generation preconditions so two workers can NEVER claim the same job simultaneously.
4. **`RENDERING`**:
   - Active GPU execution in progress; periodically renews its lease heartbeat (`heartbeat_at`) and records live granular progress (e.g., `clip 2/6`, `SAM 3.1 masking`, `H3 Relay window 2/3`).
5. **`POST_PROCESSING`**:
   - Performing FFmpeg assembly, optional 3.0-second CRT watermark & shutdown, web proxy (`web_*.mp4`) transcode, poster thumbnail (`poster_*.jpg`) extraction, `video_meta.json` creation, and atomic `feeds/catalog.json` publication.
6. **`COMPLETED`** *(Terminal)*:
   - All output artifacts verified in GCS via media probe, feed catalog updated, and completion receipt timestamps recorded.
7. **`FAILED`** *(Terminal, operator-retryable)*:
   - Records exact failure stage, structured error code, diagnostic message, and attempt count. Never blocks subsequent FIFO jobs from executing.
8. **`CANCELLED`** *(Terminal)*:
   - Cancelled by the operator inside `platodoom films` prior to completion.

### 2.3 Atomic Claiming, Lease Recovery & Bounded Retries
- **Strict FIFO Claim Rule:** A batch worker scans its queue for eligible `QUEUED` jobs (plus any `CLAIMED`/`RENDERING` job whose lease has expired past the stale-heartbeat threshold), sorts strictly ascending by `queued_at` (oldest first), and atomically claims the first eligible job via GCS conditional update. If another parallel worker wins the precondition race, the worker cleanly retries the next eligible job without error.
- **Stale Lease Reclamation (Disconnect Resilience):** If a Colab session crashes or disconnects mid-job, its heartbeat stops updating. Once `lease_expires_at` elapses, the next batch session automatically reclaims that job at the head of the FIFO queue, inspects existing per-clip checkpoints in GCS (`clip_01.mp4..clip_k.mp4`), skips already-verified clips, and resumes strictly from Clip `k + 1`.
- **Bounded Retry Policy:**
  - Transient runtime/network failures (Colab disconnect, temporary GCS 5xx, transient download error) allow up to **`2` automatic retries** (3 total attempts) before transitioning to `FAILED`.
  - Structural/validation errors (missing referenced GCS asset, corrupt source video, invalid manifest, forbidden LoRA combination) fail fast immediately on Attempt 1 to `FAILED` without wasting GPU retries.

---

## 3. SSH Server Mac Prompt Compilation (Gemini API) & Cron Orchestrator

### 3.1 Website Prompt Compilation via Gemini API (Zero `agy` Required on SSH Server Mac)
Whenever a website submission enters `PENDING_COMPILE` (triggered immediately upon submission and swept again right before any cron batch run):
- **Single-Key Reuse:** Uses the exact same Gemini API key configured on the SSH Server Mac for `person_ortho` (no `agy` CLI installation, no browser login, no `craft-lookup` dependency).
- **Custom Scene Compilation Contract (Website):**
  - Enforces **strictly `1` clip**, **highest quality (`realism_30step`)**, requested aspect ratio (`9:16` `768×1344` default or `16:9` `1344×768`), channel's saved watermark preference, and strict MiniMax-H3 reference limits (`1–9` visual refs, `0–3` voice refs with `<= 15.0s` combined audio).
  - **Custom Scenario Provided:** Compiles the user's plain-English situation + the selected channel's `aesthetics.md` + a distinct camera style from the channel's camera bank + exact attached references into a validated native 6-section MiniMax-H3 Ref2VA `episode.json`.
  - **Pre-Made Channel Selected Without Custom Scenario:** Deterministically draws a random enabled scenario from the selected channel's Seed Bank behind the scenes. If the drawn seed calls for a second subject (`Subject 2`) and the visitor only attached 1 person, automatically fills a co-star from the channel's eligible shared `people/` library (respecting the `<= 9` visual cap) before compiling the 1-clip validated `episode.json`.
- **Character Swap Compilation Contract (Website):**
  - Enforces **highest quality (`swap_hero_30step`)**, strictly **`1` character reference (`<Picture 1>`)**, **`1` verified `<= 15.0s` source video (`<Video 1>`)**, channel's saved watermark preference, and straight-through automated execution (`execution_mode = "full_swap"`).
  - Maps the user's required **"which character in the video to swap"** plain-English description directly into `sam_config.target_description` (paired with SAM 3.1 single-target tracking and empty-frame recovery).
  - Compiles the validated 6-section `[video editing + reference generation]` prompt via Gemini API (strictly rejecting `r34l1sm` and preserving all Spec 001 adapter/prompt invariants) and writes `swap_job.json`.
- **Pre-Queue Gate:** Every compiled manifest MUST pass the exact same schema, `<Picture 1..K>` / `<Subject 1..K>` bijection, and safety validations used by `platodoom films` BEFORE transitioning from `PENDING_COMPILE` to `QUEUED`. Fatal Gemini auth/billing errors (`401`/`402`/`403`) fail fast immediately with clear diagnostic status.

### 3.2 Automated Cron Orchestrator (SSH Server Mac)
- Runs on a configurable cron schedule on the SSH Server Mac (e.g., nightly or every `N` hours, configurable without modifying code).
- **Execution Flow per Cron Tick:**
  1. **Overlap Guard:** Acquires an exclusive local lock on the SSH Server Mac so overlapping cron ticks never spawn duplicate Colab automation runs for the same queue.
  2. **Compile Sweep:** Compiles any stranded `PENDING_COMPILE` website submissions into `QUEUED` via Gemini API before checking GPU demand.
  3. **Smart Conditional Queue Inspection:** Inspects `queue/episodes/` and `queue/swap/` for `QUEUED` or stale-lease reclaimable jobs:
     - **Both empty:** Logs a clean no-op entry and exits immediately (`< 3 s`, zero browser/Colab launches).
     - **Only Episode queue non-empty:** Launches **ONLY** `MiniMax_H3_Episode_Batch.ipynb` on Colab.
     - **Only Swap queue non-empty:** Launches **ONLY** `MiniMax_H3_Character_Swap_Batch.ipynb` on Colab.
     - **Both queues non-empty:** Launches both notebooks within the configured `colab.max_concurrent_sessions` cap (either concurrently if `>= 2` sessions permitted, or sequentially if capped to 1).
  4. **Headless Colab Monitoring & Auto-Cleanup:** Stages the target batch notebook(s) without embedded secrets, triggers `Run All`, sends periodic keepalives while active, detects session errors or completion/unassign, writes a structured batch run log on the SSH Server Mac, and guarantees clean WebDriver shutdown on completion, error, or cancellation.

---

## 4. Dedicated Warm FIFO Google Colab Batch Notebooks

### 4.1 `MiniMax_H3_Episode_Batch.ipynb` (Warm Episode / Custom Scene Drainer)
- **Single Warm Setup:** Verifies GPU VRAM (`>= 21.0 GiB`, L4/A100/H100), connects headlessly to the GCS bucket (zero Drive mount OAuth popups), installs ComfyUI, downloads MiniMax-H3 base weights + Realism LoRA (and Turbo LoRA ONLY if a queued studio job requests `turbo_8step`) once onto local NVMe, and boots a persistent ComfyUI server keeping models hot in VRAM.
- **FIFO Drain Loop:**
  1. Atomically claims the oldest eligible job from `queue/episodes/`.
  2. Downloads that job's `episode.json`, referenced images/voices/music, and `studio_assets/platodoom_logo.png` (once, cached locally on NVMe) from GCS.
  3. Dynamically honors each job's `aspect_ratio` (`768×1344` `9:16` or `1344×768` `16:9`), `clip_count` (`1..N`), `render_profile`, and `watermark_enabled` flag seamlessly within the same warm session.
  4. Checks GCS for already-checkpointed clips (`clip_01.mp4..clip_NN.mp4`) and skips any valid existing clips (resume support).
  5. Renders each missing clip, validates output media, and immediately uploads `clip_XX.mp4` to GCS while renewing the job lease heartbeat.
  6. Executes FFmpeg assembly (handling `1`-clip and multi-clip episodes cleanly), optional external music bed, optional 3.0-second CRT watermark & shutdown, web-delivery proxy (`web_<id>.mp4`), and non-black poster (`poster_<id>.jpg`).
  7. Uploads all final artifacts + `video_meta.json`, atomically updates `feeds/catalog.json`, marks the job `COMPLETED`, clears per-job temp scratch files from NVMe (protecting local disk across large batches!), and loops immediately to Step 1.
- **Per-Job Isolation:** If a single job hits a non-fatal per-job error, records exact diagnostics, transitions that job per the retry/fail policy, clears its temp scratch, and **continues draining the next FIFO job** rather than aborting the entire batch.
- **Mandatory Zero-Idle Shutdown:** The moment zero eligible jobs remain in `queue/episodes/` (or the configured Colab session safety wall-clock limit approaches cleanly between jobs), prints a structured batch receipt and immediately executes `runtime.unassign()` to release the GPU and stop billing compute units.

### 4.2 `MiniMax_H3_Character_Swap_Batch.ipynb` (Warm Character Swap Drainer)
- **Single Warm Setup:** Verifies GPU VRAM (`>= 21.0 GiB`), connects headlessly to GCS, installs ComfyUI + H3 Relay 2.0 (`akatz-ai/h3-relay`), downloads SAM 3.1 + Character Swap V1.5 LoRA (enforcing mandatory SHA-256 verification and all Spec 001 adapter/no-`r34l1sm` invariants; downloading FL2V Turbo LoRA ONLY if a queued studio job requests `swap_turbo_8step`), and boots a persistent ComfyUI server keeping models hot in VRAM.
- **FIFO Drain Loop:**
  1. Atomically claims the oldest eligible job from `queue/swap/`.
  2. Downloads `swap_job.json`, `<Video 1>`, `<Picture 1>`, and cached `platodoom_logo.png` from GCS.
  3. Runs SAM 3.1 detection & single-target tracking using the job's `sam_config.target_description` (preserving the user-specified target character from website swaps or studio overrides) and produces `sam_mask_preview_<job_id>.mp4`.
  4. If `execution_mode == "full_swap"` (always true for website swaps and default for studio swaps): runs H3 Relay 2.0 Character Swap (`swap_hero_30step` for all website submissions; job's chosen profile for studio-queued swaps), applies optional 3.0-second CRT watermark & shutdown, generates `web_<job_id>.mp4` + `poster_<job_id>.jpg`, validates outputs via media probe, uploads all outputs + `run_receipt.json` + `video_meta.json`, atomically updates `feeds/catalog.json`, and marks the job `COMPLETED`.
  5. If a studio-queued job explicitly requested `mask_preview_only`: uploads `sam_mask_preview_<job_id>.mp4` + `run_receipt.json` (without publishing to public video feeds) and marks that preview job `COMPLETED`.
  6. Cleans per-job scratch files from NVMe and loops immediately to Step 1.
- **Mandatory Zero-Idle Shutdown:** The moment zero eligible jobs remain in `queue/swap/` (or the configured session safety ceiling approaches between jobs), prints a structured batch receipt and immediately executes `runtime.unassign()`.

---

## 5. `platodoom films` Studio UI Batch Controls

- **Direct Launch Unchanged:** Existing **Open in Colab ↗** and **Auto-Run ▶** controls on Ref2VA episodes and Character Swap jobs continue launching the 3 existing direct notebooks immediately—zero queuing delay.
- **Explicit Opt-In Enqueue:** Add a clean **"Add to Batch Queue"** button alongside Publish/Colab on both the Ref2VA Episode Studio (supporting both Custom Clip Builder and Seed Bank episodes) and Character Swap Studio, adding the compiled manifest into the respective GCS FIFO queue (`queue/episodes/` or `queue/swap/`).
- **Live Batch Queue Panel:**
  - Displays both FIFO queues (`Episodes` and `Character Swaps`) with clear queue depth counts, exact FIFO order, source badge (`Studio` vs. `Website`), channel, aspect ratio, live state (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING clip k/N`, `COMPLETED`, `FAILED`), and concise error text on any failed job.
  - Per-job controls: **Cancel** (for queued/pending jobs) and **Retry** (re-enqueues a `FAILED` job).
  - Manual **"Run Batch"** controls (**Open Batch in Colab ↗** and **Auto-Run Batch ▶**): inspect queue depths first and **only launch the notebook(s) that have queued jobs**, surfacing a clear message (`"Both batch queues are empty — no Colab GPU launched"`) when nothing is waiting.

---

## 6. Operational & Performance Budgets

| Operation / Resource | Mandatory Budget / Envelope | Physical & Architectural Basis |
|---|---|---|
| **Conditional Queue Pre-Check (Cron & Manual)** | `<= 3 s`, `0` GPU compute units when empty | Reads lightweight GCS queue state only; strictly blocks Colab boot when no jobs are eligible. |
| **SSH Server Mac Gemini API Prompt Compile** | Target `<= 15 s`, hard timeout `<= 45 s` per website job | Single-clip Ref2VA or single-job Swap prompt compilation runs off-GPU so Colab A100 time is 100% dedicated to video diffusion. |
| **Warm ComfyUI Model Amortization** | `1` model load per batch session (`0` reloads between consecutive same-type jobs) | Eliminates `~3–8 min` cold setup overhead per job across `N`-job batches. |
| **Atomic Job Claim Overhead** | `<= 500 ms` per claim; `0` duplicate claims under concurrent workers | Enforced via GCS object generation preconditions. |
| **Lease Heartbeat & Stale Recovery Window** | Heartbeat every `<= 60 s`; stale lease reclaim after `<= 15 min` silence | Long enough to span a single `~8–9 min` 30-step clip safely, short enough to auto-recover promptly after an unexpected Colab disconnect. |
| **Per-Clip Checkpoint Upload** | `<= 5 s` per 5-second clip (`~5–10 MiB` on GCP-internal network) | Prevents losing finished clips if Colab disconnects mid-episode. |
| **Local NVMe Disk Hygiene (Colab)** | Per-job scratch cleared immediately after verified GCS upload; free NVMe stays `>= 15 GiB` across `20+` job batches | Prevents disk-full crashes during long overnight FIFO batch drains. |
| **Zero-Idle Shutdown Latency** | `runtime.unassign()` invoked within `<= 30 s` of final job completion | Guarantees zero wasted Colab Pro+ compute units after queue drain. |
| **Graceful Session Wall-Clock Guard** | Configurable soft stop threshold (e.g., stop claiming *new* jobs after `10 hours` of a single Colab session, finish active job cleanly, then `runtime.unassign()`) | Prevents Colab's hard ~12h session cutoff from abruptly killing a job mid-clip; remaining FIFO jobs are picked up cleanly by the next cron/manual run. |

---

## 7. Edge Cases, Validation Rules & Deterministic Failure Modes

Every failure MUST preserve queue integrity, protect Colab compute units, and emit explicit diagnostic state—never hanging a GPU indefinitely, losing clips, or silently dropping jobs.

- **Empty Queue Trigger (Manual or Cron):** Immediately returns a clean no-op status without launching Brave/Selenium or allocating a Colab GPU.
- **Single-Kind Queue Demand:** If `queue/swap/` has 4 jobs and `queue/episodes/` has 0 jobs, ONLY `MiniMax_H3_Character_Swap_Batch.ipynb` launches (and vice versa).
- **Mid-Episode Colab Disconnect / Preemption:** Unfinished job's lease expires after the stale-heartbeat window; the next Episode Batch session reclaims it at the head of FIFO order, detects `clip_01.mp4..clip_k.mp4` already verified in GCS, skips them, renders only `clip_{k+1}..clip_N`, completes assembly, and marks the job `COMPLETED`.
- **Poison / Unrenderable Job in FIFO Queue:** A job referencing a deleted asset, failing schema validation, or encountering an unrecoverable error transitions cleanly to `FAILED` with exact diagnostics, releases its lease, cleans scratch space, and NEVER stalls the jobs queued behind it.
- **SAM 3.1 Zero-Mask Detection in Automated Swap Batch:** If SAM 3.1 fails to detect any subject matching the user's `target_description` across all frames (even with empty-frame recovery enabled), fail that specific swap job cleanly with an explicit `SAM_TARGET_NOT_FOUND` diagnostic naming the description rather than rendering a broken unmasked swap video and publishing garbage to the public feed.
- **Overlapping Cron Executions:** Exclusive lockfile + active-session state check on the SSH Server Mac prevents two cron invocations from booting duplicate notebooks against the same queue.
- **Colab Session Limit / Outage / Auth Expiry:** Detected cleanly by the automation monitor, logged with exact actionable diagnostic text on the SSH Server Mac and in `platodoom films`, and guarantees WebDriver termination without corrupting GCS queue state.
- **Fatal Gemini Auth / Billing Errors (`401`/`402`/`403`) During Compile Sweep:** Fails fast immediately with clear status rather than retrying infinitely or stalling existing already-compiled `QUEUED` jobs from rendering on Colab.
- **Mid-Batch Operator Cancellation:** If the operator cancels a `QUEUED` job before claim, workers skip it deterministically. If already `CLAIMED`/`RENDERING`, it finishes or stops cleanly without publishing to `feeds/catalog.json` if marked `CANCELLED`.

---

## 8. Verification & `{correct required outputs}` Acceptance Matrix

Implementation is `{sufficient}` ONLY when ALL criteria below are verified against live runtime reality (real GCS bucket, real Gemini API compilation on the SSH Server Mac, real cron invocation, and live Google Colab Pro+ GPU execution—zero mocked queues or stubbed renders):

1. **Direct-Run Isolation (`{functionality}`):**
   - While 3+ jobs are waiting in `queue/episodes/` and `queue/swap/`, clicking **Open in Colab ↗** or **Auto-Run ▶** on a studio job in `platodoom films` launches the direct notebook and renders immediately without waiting for or consuming any FIFO batch queue job.
2. **Smart Conditional Boot & Zero-Idle Unassign (`{correct required outputs}`):**
   - Triggering batch (both manually from `platodoom films` and via SSH Server Mac cron) with both queues empty launches **0** Colab sessions.
   - With jobs ONLY in `queue/swap/`, ONLY `MiniMax_H3_Character_Swap_Batch.ipynb` launches (never the Episode Batch notebook); with jobs ONLY in `queue/episodes/`, ONLY `MiniMax_H3_Episode_Batch.ipynb` launches.
   - After draining the last queued job, the Colab batch notebook prints its completion receipt and executes `runtime.unassign()` within `<= 30 s`.
3. **End-to-End FIFO Multi-Job Drain (`{functionality}` & `{correctness}`):**
   - Enqueueing a mixed FIFO sequence (e.g., a 1-clip website Custom Scene using a custom scenario, a 1-clip website Custom Scene using a pre-made channel auto-seed, and a multi-clip `platodoom films` Custom Clip Builder episode—mixing `9:16` and `16:9`) compiles all website jobs cleanly via Gemini API on the SSH Server Mac (zero `agy` calls on SSH Server Mac, zero `craft-lookup`), drains all jobs strictly in FIFO order inside ONE warm `MiniMax_H3_Episode_Batch.ipynb` session without reloading ComfyUI, and auto-publishes every finished video (`master`, `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, `feeds/catalog.json`).
   - Enqueueing multiple Character Swap jobs (including a website swap with a custom user-specified target description) drains them strictly in FIFO order inside ONE warm `MiniMax_H3_Character_Swap_Batch.ipynb` session at `swap_hero_30step` quality, saves SAM mask previews alongside outputs, and auto-publishes finished swaps to `feeds/catalog.json`.
4. **Crash-Resume & Poison-Job Resilience (`{correctness}`):**
   - Interrupting a multi-clip batch job after Clip 2 leaves `clip_01.mp4` and `clip_02.mp4` checkpointed in GCS; once the lease expires, a subsequent batch session reclaims the job, skips Clips 1–2, renders from Clip 3 onward, and publishes a complete valid master.
   - Injecting an intentionally invalid/missing-asset job ahead of a valid job fails the invalid job cleanly to `FAILED` with explicit diagnostics and immediately proceeds to render and complete the valid job behind it.
5. **Studio Batch UI & Packaging Hygiene (`{errors}` = zero):**
   - `platodoom films` displays live queue states, supports **Add to Batch Queue**, **Cancel**, **Retry**, and manual **Run Batch**, and preserves `<= 500 ms` cold boot.
   - Both new batch `.ipynb` notebooks are lightweight, tracked cleanly in the runtime bundle manifest, and contain zero embedded credentials or binary image blobs.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Branch:** `agent/codebase-mapper-20261204T232705-789-ylm1`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

The repository is a Python + Node.js CLI and local Studio server (`platodoom-cli`) with tracked Google Colab notebooks. There is **no existing batch queue worker, Gemini API prompt compiler, SSH Server Mac cron orchestrator, or `*_Batch.ipynb` notebook** yet—only the direct single-job studio infrastructure.

- **CLI & Packaging Entry Points:**
  - `bin/platodoom.mjs` & `src/index.mjs` — Node.js wrapper launching Python `platodoom/cli.py`.
  - `package.json` — `"files"` array explicitly enumerates `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.
  - `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`, lines 28–73) — Hermetic `.platodoom/` runtime bundler manifest; also explicitly enumerates the 4 existing `.ipynb` files.
  - `platodoom/cli.py` (`build_arg_parser` L676, `main` L730) — Dispatches `platodoom films`, `platodoom auth`, `platodoom config`, etc.
- **Studio Server & UI:**
  - `platodoom/films.py` (17,551 lines) — Localhost HTTP server + single-page HTML/JS Studio UI (`<= 500 ms` cold boot). Routes under `/api/channels/<cid>/...` handle Ref2VA episodes (`compile`, `clips/compile`, `reroll-clip`, `episodes/publish`, `colab/launch`), Character Swap (`swap/compile`, `swap/jobs`, `colab/launch`), and watermarks (`/api/watermark/*`).
- **Direct Studio Colab Notebooks (Must Remain Untouched for Direct-Run Isolation):**
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells; `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `PRECISION`; no `runtime.unassign()`).
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (8-step Turbo v1.1 Ref2VA direct notebook).
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` (6 cells; `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`; no `runtime.unassign()`).
- **Supporting Core Modules:**
  - `platodoom/config.py` — 5-level hierarchical config (`colab.max_concurrent_sessions=3`, `colab.keepalive_interval_sec=20`, `storage.gcs_bucket`, `storage.gcs_project_id="986841091516"`, `storage.gcs_credentials_path`, `films.gemini_api_key`, `films.channels`).
  - `platodoom/gcs_storage.py` — Pure-stdlib GCS JSON/Upload API client (`<= 500 ms` import), OCC CAS (`cas_update_json`), streaming upload/download, FFmpeg web delivery packaging (`package_rendered_video_for_web`).
  - `platodoom/channels.py` — Channel manifests, Seed Bank (`draw_random_seed`), `validate_episode_manifest`, `ChannelGCSStore` (GCS asset validation & manifest publishing).
  - `platodoom/episode_compiler.py` — Ref2VA prompt compiler (`compile_episode_prompts`, `compile_single_custom_clip`, `reroll_single_clip`). Currently supports `agy-local` (headless `agy` CLI, zero `craft-lookup`), `verbatim`, and `qwen3.8-27b`—**does not yet have a Gemini API backend**.
  - `platodoom/character_swap.py` — Character Swap prompt compiler (`compile_character_swap_prompt`) & manifest validator (`validate_swap_job_manifest`).
  - `platodoom/films_colab.py` — Direct notebook `@param` stamping, secret guard (`_assert_notebook_has_no_hardcoded_secrets`), local `0o600` staging, and Selenium/Brave upload + `Run All` + shadow-DOM `"Run anyway"` auto-confirm + keepalive (`launch_episode_on_colab`, `launch_swap_on_colab`).
  - `platodoom/person_ortho.py` — Existing `google-genai` (`genai.Client`) integration with `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key` and fatal `401`/`402`/`403` error classification (`_classify_gemini_fatal_error`).
  - `platodoom/watermark.py` — 3.0-second CRT watermark & shutdown (`apply_platodoom_watermark`, `apply_watermark_on_gcs_object`).
  - `scripts/provision_colab_serving.py` — Shared Selenium/Brave helpers (`_sync_headless_browser_profile`, `_detect_chromium_browser_binary`, `_resolve_chromedriver_executable`, `_upload_local_notebook_in_colab_browser`, `COLAB_RUN_ALL_JS`).

---

## 2. End-to-End Dataflow & Storage

### Current Direct Studio Dataflow
1. **Prompt Compilation (Local):**
   - Ref2VA: `films.py` -> `episode_compiler.compile_episode_prompts` or `compile_single_custom_clip` (headless `agy` or verbatim) -> produces validated `episode.json` structure.
   - Swap: `films.py` -> `character_swap.compile_character_swap_prompt` + `validate_swap_job_manifest` -> produces `swap_job.json`.
2. **GCS Publish (`{GCS Single Source of Truth}`):**
   - `ChannelGCSStore.publish_episode_manifest` verifies all referenced `refs/` / `channels/` objects exist in GCS (`validate_episode_assets_on_gcs`), writes `channels/<cid>/episodes/<ep_id>/episode.json`, and syncs `studio_assets/platodoom_logo.png` if watermark enabled.
   - `ChannelGCSStore.publish_swap_job_manifest` verifies `<Video 1>` + `<Picture 1>` in GCS (`validate_swap_job_assets_on_gcs`) and writes `channels/<cid>/jobs/<job_id>/swap_job.json`.
3. **Direct Colab Execution:**
   - `films_colab.launch_episode_on_colab` / `launch_swap_on_colab` stamps `@param` values into a `0o600` local `.ipynb` copy (`open_tab` returns `colab_url` + `download_url`; `autorun` runs `_run_selenium_colab_episode_worker` using `scripts/provision_colab_serving.py` helpers).
   - Notebook connects headlessly to GCS, installs ComfyUI + models to local NVMe, renders clips / swap, applies optional CRT watermark, produces `web_<id>.mp4` + `poster_<id>.jpg` + `video_meta.json`, and updates `feeds/catalog.json` via CAS.

### GCS Storage Layout (`platodoom/gcs_storage.py` L51–60)
`CANONICAL_GCS_PREFIXES` already permits:
- `studio_assets/` (`studio_assets/platodoom_logo.png`)
- `refs/` (shared visual/voice/video references)
- `channels/` (`channels/<cid>/episodes/<ep_id>/episode.json`, `channels/<cid>/jobs/<job_id>/swap_job.json`, rendered outputs)
- `feeds/` (`feeds/catalog.json`)
- `queue/` (**prefix already whitelisted in `gcs_storage.py` L56 and `channels.py` L735/L6396, currently unused**)
- `submissions/` (website staging prefix for Spec 005)

---

## 3. Existing Modules & Functions to Reuse

| Module & Symbol | Signature / Key Params | Returns / Behavior | Reuse in Spec 004 |
|---|---|---|---|
| `platodoom/gcs_storage.py` `FilmsGCSStore` | `get_json(object_path, default=...)`, `put_json(object_path, payload, if_generation_match=...)`, `cas_update_json(object_path, mutator_fn, max_retries=5)`, `list_objects(...)`, `head_object(...)`, `put_file_streaming(...)`, `download_to_path(...)` | `(doc, generation)` or `{"generation", "size", "gcs_uri"}`; HTTP `412` on generation mismatch | **Reuse directly** for atomic FIFO queue job claiming (`if_generation_match`), lease heartbeat updates, `PENDING_COMPILE` sweeps, and per-clip checkpoint uploads. |
| `platodoom/gcs_storage.py` `package_rendered_video_for_web` | `(gcs, *, local_master_or_active_mp4, channel_id, channel_title, video_id, video_kind, master_object_path, watermarked_object_path=None, watermarked=False, source="studio", title="", auto_tags=(), custom_tags=(), aspect_ratio=None, created_at=None)` | `{"ok": True, "web_video_path", "poster_path", "video_meta", "catalog_entry", ...}` | **Reuse contract** in batch post-processing (or invoke directly when `platodoom` is installed in Colab/local) for `{Web Delivery Packaging}` and atomic `feeds/catalog.json` CAS update. |
| `platodoom/person_ortho.py` `_classify_gemini_fatal_error` | `(exc: BaseException) -> Optional[Tuple[int, str]]` | `(401/402/403, "GEMINI_AUTH_FAILED" \| "GEMINI_BILLING_REQUIRED")` or `None` | **Reuse** for fail-fast Gemini API auth/billing error detection on the SSH Server Mac compiler. |
| `platodoom/channels.py` `ChannelGCSStore` | `validate_episode_assets_on_gcs(manifest)`, `publish_episode_manifest(cid, manifest)`, `validate_swap_job_assets_on_gcs(manifest)`, `publish_swap_job_manifest(cid, manifest)` | `{"ok": True, "verified_count", ...}` | **Reuse** for pre-queue asset verification before transitioning jobs to `QUEUED`. |
| `platodoom/channels.py` `validate_episode_manifest`, `draw_random_seed`, `load_channel_aesthetics_markdown` | `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=...)`; `draw_random_seed(seed_bank, ...)` | Normalized `episode.json` dict; selected seed dict | **Reuse** in Gemini API website compiler for pre-queue schema validation and behind-the-scenes Seed Bank selection. |
| `platodoom/character_swap.py` `validate_swap_job_manifest`, `validate_character_swap_prompt` | `validate_swap_job_manifest(manifest, channel_id=..., gcs_bucket=...)` | Normalized `swap_job.json` dict (enforces 1 video, 1 char ref, no `r34l1sm`) | **Reuse** in Gemini API swap compiler and batch queue enqueue gate. |
| `platodoom/films_colab.py` | `_stamp_param_line`, `_assert_notebook_has_no_hardcoded_secrets`, `_preflight_autorun_environment`, `COLAB_CELL_COUNT_JS`, `COLAB_AUTO_CONFIRM_DIALOGS_JS`, `_import_provision_colab_helpers` | Stamped `0o600` `.ipynb`, Selenium driver upload + `Run All` + keepalive | **Reuse & extend** for staging/launching `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`. |
| `platodoom/watermark.py` | `apply_platodoom_watermark(...)`, `extract_watermark_enabled(...)` | 3.0s CRT watermark + shutdown | **Reuse** in batch post-processing when `watermark_enabled=True`. |

---

## 4. Required Code Edits, Additions & Callers

### A. New Components Required
1. **Canonical GCS FIFO Queue & Lease Manager** (e.g., `platodoom/batch_queue.py` or extension in `platodoom/gcs_storage.py` / `channels.py`):
   - Manages dual independent queues under `queue/episodes/` and `queue/swap/`.
   - Implements deterministic state machine (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`).
   - Implements strict FIFO ordering by `queued_at` ascending, atomic claiming via `if_generation_match` precondition, lease heartbeat (`<= 60 s`) & stale-lease reclamation (`<= 15 min`), and bounded retries (`2` automatic retries for transient failures; immediate `FAILED` for structural/validation errors).
   - Provides queue inspection (`list_batch_jobs`, queue depth counts), studio enqueue (`enqueue_episode_job`, `enqueue_swap_job`), `cancel_batch_job`, and `retry_batch_job`.
2. **Gemini API Prompt Compiler (SSH Server Mac — Zero `agy`, Zero `craft-lookup`):**
   - Add `gemini` compiler backend (in `platodoom/episode_compiler.py` & `platodoom/character_swap.py` or a dedicated compiler module) using `google-genai` (`genai.Client(api_key=..., vertexai=False)`), reusing `films.gemini_api_key` / `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY`.
   - Compiles `PENDING_COMPILE` website submissions:
     - Custom Scene: strictly `1` clip, `realism_30step`, `9:16` (`768×1344`) or `16:9` (`1344×768`), `1–9` visual / `0–3` voice (`<= 15.0s`), custom scenario OR auto-drawn Seed Bank + co-star fill from `people/` -> validated `episode.json`.
     - Character Swap: `swap_hero_30step`, `execution_mode="full_swap"`, `<Picture 1>` + `<= 15.0s` `<Video 1>`, `sam_config.target_description` mapped from user input -> validated `swap_job.json`.
   - Fails fast on `401`/`402`/`403` via `_classify_gemini_fatal_error` without blocking already-`QUEUED` jobs.
3. **SSH Server Mac Cron Orchestrator & CLI/Script Entry Point:**
   - New module/CLI command (e.g., `platodoom batch-run` / `scripts/batch_cron_orchestrator.py`):
     - Exclusive local file lock (`fcntl.flock`) to prevent overlapping cron ticks.
     - Step 1: Compile sweep for any `PENDING_COMPILE` jobs via Gemini API.
     - Step 2: Conditional queue inspection (`<= 3 s`, `0` GPU if both empty).
     - Step 3: Launches ONLY the needed `{FIFO Batch Notebook}`(s) within `colab.max_concurrent_sessions`, runs headless Selenium/Brave automation, monitors until `runtime.unassign()` / completion / error, writes structured run log, and guarantees WebDriver cleanup.
4. **Two Dedicated Warm `{FIFO Batch Notebook}`s:**
   - `notebooks/MiniMax_H3_Episode_Batch.ipynb`: Single warm ComfyUI + MiniMax-H3 setup (`>= 21.0 GiB` VRAM, Realism LoRA + conditional Turbo LoRA), strict FIFO claim loop on `queue/episodes/`, per-clip GCS checkpointing (`clip_01.mp4..clip_NN.mp4`) & resume, dynamic `9:16`/`16:9` & `1..N` clip support, FFmpeg assembly + optional CRT watermark + `{Web Delivery Packaging}`, NVMe per-job scratch cleanup (`>= 15 GiB` free), graceful session wall-clock ceiling, and mandatory `runtime.unassign()` within `<= 30 s` of empty queue.
   - `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`: Single warm ComfyUI + H3 Relay 2.0 + SAM 3.1 + Character Swap V1.5 LoRA (SHA-256 verified, zero `r34l1sm`, conditional FL2V Turbo LoRA), strict FIFO claim loop on `queue/swap/`, `SAM_TARGET_NOT_FOUND` fail-fast on zero-mask, `full_swap` vs `mask_preview_only`, `{Web Delivery Packaging}`, NVMe cleanup, and `runtime.unassign()`.

### B. Existing Files Requiring Edits & Upstream/Downstream Callers
- `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST` L28–73) & `package.json` (`"files"` L15–29): Add `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, and any new `platodoom/*.py` or `scripts/*.py` modules.
- `platodoom/films_colab.py`: Add batch notebook staging & conditional launch helpers (`stage_batch_notebook`, `launch_batch_on_colab`) without altering `launch_episode_on_colab` / `launch_swap_on_colab` direct-run behavior.
- `platodoom/films.py`:
  - Add `/api/batch/queue` (`GET` list/depths, `POST` enqueue), `/api/batch/jobs/<id>/cancel` (`POST`), `/api/batch/jobs/<id>/retry` (`POST`), `/api/batch/launch` (`POST` conditional `"Run Batch"`), `/api/batch/status` (`GET`).
  - Add **"Add to Batch Queue"** buttons in Ref2VA Episode Studio and Character Swap Studio UI, plus the **Live Batch Queue Panel** (queue depths, FIFO order, source badge, live state, Cancel/Retry, Open Batch in Colab / Auto-Run Batch).
  - Preserve `<= 500 ms` cold boot (no eager heavy imports).
- `platodoom/cli.py`: Optionally expose `platodoom batch` subcommand for SSH Server Mac cron invocation (`build_arg_parser`, `main`).
- `platodoom/config.py`: Optionally add default `batch` / `cron` config keys (e.g., `stale_lease_sec`, `heartbeat_interval_sec`, `session_soft_limit_sec`) while preserving existing `colab` and `films` schemas.



## Planning Artifact: `architecture-and-dag.md`
# System Architecture, Dataflow & Execution DAG — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Authoring Agent:** `architecture-planner`  
**Peer Alignment:** Synchronized with `storage-planner` (`seq=#1`, `wayfinder/20261204T232705-789-ylm1/storage-architecture.md`)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. System Architecture, Dataflow & Project Logic

### 1.1 Architectural Overview & Strict Direct-Run Isolation
The batch rendering architecture extends `platodoom-cli` into a dual-path GPU orchestration system backed by `{GCS Single Source of Truth}` (`gs://<bucket>/`, GCP project `986841091516`) while keeping direct operator workflows 100% isolated from batch queues:

1. **Direct Studio Path (Zero Queueing Delay — Untouched):**
   - Operator clicks **Open in Colab ↗** or **Auto-Run ▶** in `platodoom films`.
   - `platodoom/films_colab.py` (`launch_episode_on_colab`, `launch_swap_on_colab`) stamps and launches one of the three `{Direct Studio Notebook}`s (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) directly against `channels/<cid>/episodes/<ep_id>/episode.json` or `channels/<cid>/jobs/<job_id>/swap_job.json`.
   - Direct notebooks never read from or mutate `queue/episodes/` or `queue/swap/`.
2. **Automated Warm FIFO Batch Path (Studio Opt-In + Website Submissions):**
   - **Dual Independent Queues:** `gs://<bucket>/queue/episodes/` (drained exclusively by `MiniMax_H3_Episode_Batch.ipynb`) and `gs://<bucket>/queue/swap/` (drained exclusively by `MiniMax_H3_Character_Swap_Batch.ipynb`). Separating Ref2VA from SAM 3.1 + H3 Relay 2.0 eliminates cross-architecture ComfyUI/LoRA reloading (`~3–8 min` saved per consecutive job).
   - **Off-GPU Prompt Compilation (SSH Server Mac):** Website submissions land in `PENDING_COMPILE` and are compiled on the SSH Server Mac via the `google-genai` SDK (`gemini` compiler backend) reusing the single configured Gemini API key (`PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key`) with zero `agy` CLI installation and zero `craft-lookup` probing. Studio-queued jobs from `platodoom films` arrive already compiled via local headless `agy` or Verbatim and enter `QUEUED` directly.
   - **Smart Conditional Launch & Zero-Idle Shutdown:** Both manual triggers (`platodoom films` **"Run Batch"**) and scheduled cron ticks (`platodoom batch run` on the SSH Server Mac) execute a `<= 3 s` covering-index inspection over `queue/episodes/` and `queue/swap/` before touching Selenium/Colab. Only queues with eligible (`QUEUED` or stale-lease reclaimable) jobs boot their corresponding `{FIFO Batch Notebook}`, and each batch notebook invokes `runtime.unassign()` within `<= 30 s` of draining its queue (or reaching its graceful wall-clock soft ceiling between jobs).

```mermaid
flowchart TD
    subgraph Sources["Job Producers"]
        UI["platodoom films Studio UI"]
        WEB["Public TikTok-Style Website (Spec 005)"]
    end

    subgraph DirectPath["Direct Studio Path (Zero Wait)"]
        DLAUNCH["films_colab.launch_episode_on_colab / launch_swap_on_colab"]
        DNB["Direct Studio Notebooks (Episode_Engine / Turbo8 / Character_Swap)"]
    end

    subgraph SSHMac["SSH Server Mac (Off-GPU Control Plane)"]
        GCOMP["platodoom/gemini_compiler.py (Gemini API, zero agy, zero craft-lookup)"]
        ORCH["platodoom/batch_orchestrator.py (fcntl.flock + Conditional Pre-Check + Selenium Monitor)"]
    end

    subgraph GCS["GCS Single Source of Truth (gs://bucket/)"]
        QE["queue/episodes/<batch_job_id>.json + inline bj_* metadata"]
        QS["queue/swap/<batch_job_id>.json + inline bj_* metadata"]
        CH["channels/<cid>/{episodes,jobs}/ manifests + clip_XX.mp4 checkpoints"]
        CAT["feeds/catalog.json + video_meta.json + web_*.mp4 + poster_*.jpg"]
    end

    subgraph ColabPro["Google Colab Pro+ Warm GPU Workers"]
        EBNB["MiniMax_H3_Episode_Batch.ipynb (1x Warm ComfyUI + Ref2VA)"]
        SBNB["MiniMax_H3_Character_Swap_Batch.ipynb (1x Warm ComfyUI + SAM 3.1 + H3 Relay 2.0)"]
    end

    UI -->|"Open in Colab / Auto-Run"| DLAUNCH --> DNB --> CH
    DNB --> CAT

    UI -->|"Add to Batch Queue (Already Compiled)"| QE
    UI -->|"Add to Batch Queue (Already Compiled)"| QS
    UI -->|"Manual Run Batch"| ORCH

    WEB -->|"Submit Raw Job (PENDING_COMPILE)"| QE
    WEB -->|"Submit Raw Swap (PENDING_COMPILE)"| QS

    GCOMP -->|"Sweep PENDING_COMPILE -> Validate -> QUEUED"| QE
    GCOMP -->|"Sweep PENDING_COMPILE -> Validate -> QUEUED"| QS
    ORCH -->|"Step 1: Trigger Compile Sweep"| GCOMP
    ORCH -->|"Step 2: <=3s 2-GET Metadata Pre-Check"| QE
    ORCH -->|"Step 2: <=3s 2-GET Metadata Pre-Check"| QS
    ORCH -->|"Step 3a: Boot ONLY if Episode Queue > 0"| EBNB
    ORCH -->|"Step 3b: Boot ONLY if Swap Queue > 0"| SBNB

    EBNB <-->|"OCC Claim + 60s Heartbeat + Clip Checkpoints"| QE
    EBNB <--> CH
    EBNB -->|"Web Delivery Packaging + CAS Publish + runtime.unassign()"| CAT

    SBNB <-->|"OCC Claim + 60s Heartbeat + SAM Gate"| QS
    SBNB <--> CH
    SBNB -->|"Web Delivery Packaging + CAS Publish + runtime.unassign()"| CAT
```

---

### 1.2 First-Principles Physical & Latency Modeling
Every architectural decision is anchored in empirical physical constraints (`RULE[user_global]`) to guarantee Spec 004 §6 budgets hold at scale:

| Subsystem / Operation | Physical Model & Big-O Bound | Spec Budget | Architectural Design Guarantee |
|---|---|---|---|
| **Conditional Queue Pre-Check** | `2` parallel HTTP `GET` calls (`list_objects("queue/episodes/", delimiter="/")` + `list_objects("queue/swap/", delimiter="/")`). Each call returns up to `1,000` active/recent objects (~`40–120 KiB` JSON) in `100–280 ms` over TLS, plus `O(1)` inline `bj_*` custom metadata inspection (**`0` per-object `get_json` roundtrips**). Terminal jobs older than the active UI window move to `queue/<kind>/archive/<YYYY-MM>/`, excluded by `delimiter="/"`. | `<= 3.0 s`, `0` GPU units when empty | **`~0.25–0.60 s` worst-case** even after `10,000+` historical batch jobs; strictly `O(active_hot_jobs)`. |
| **Atomic FIFO Job Claim** | `1` `get_json` (`~80–150 ms`) + `1` `put_json(..., if_generation_match=gen)` (`~100–200 ms`) on the oldest eligible `<batch_job_id>.json`. On HTTP `412` race loss, advances immediately to next sorted candidate without backoff. | `<= 500 ms` per claim; `0` duplicate claims | **`~180–350 ms`** single-object strong linearizability via GCS generation preconditions + UUID `lease_token` fencing. |
| **SSH Server Mac Gemini Compile** | `1` GCS read of submission/channel manifest (`~150 ms`) + `1` structured JSON call to Gemini text model (`gemini-2.5-flash` default, configurable via `films.gemini_compiler_model`) (~`2.5–8.0 s` for ~`1.5k` input / `600` output tokens) + deterministic schema/asset validation + `2` GCS JSON writes (`manifest` + `QUEUED` transition, `~300 ms`). | Target `<= 15 s`, hard cap `<= 45 s` | **`~3.5–9.5 s` p50/p95**; enforced `http_options.timeout` + wall-clock deadline `<= 45.0 s`; `401`/`402`/`403` aborts immediately via `_classify_gemini_fatal_error` (`0` retries). |
| **Lease Heartbeat & Stale Recovery** | Background daemon thread inside Colab worker renews `heartbeat_at` + `lease_expires_at = now + 900s` every `60 s` via `ifGenerationMatch` + `lease_token` check (`~120 ms` off-GPU-thread I/O). Single 30-step clip takes `~480–540 s` (`8–9 min`); `15 min` (`900 s`) lease spans a full clip even if `1–14` heartbeats jitter, while recovering dead sessions within `<= 15 min`. | Heartbeat `<= 60 s`; stale reclaim `<= 15 min` | Zero false lease steals during heavy GPU diffusion; deterministic head-of-line FIFO recovery on Colab preemption. |
| **Per-Clip Checkpoint Upload** | Each 5.17s `768×1344` / `1344×768` MP4 clip is `~4–10 MiB`. Colab VM runs inside GCP; upload to GCS over Google internal network achieves `50–200 MiB/s` (`~0.15–0.60 s` per clip). | `<= 5.0 s` per clip | Checkpointed synchronously right after FFprobe verification of each clip before starting Clip `k + 1`. |
| **Colab Local NVMe Disk Hygiene** | Colab Pro+ provides `~160–225 GiB` disk; OS + CUDA + ComfyUI + MiniMax-H3 base weights (`~26 GiB`) + LoRAs/SAM (`~6 GiB`) + shared `gcs_cache` (`<= 5 GiB` LRU-bounded) consume `~55–65 GiB`, leaving `> 100 GiB` free. Each job's scratch dir `/content/work/<batch_job_id>/` (`~0.3–2.5 GiB`) is deleted in `try/finally` after GCS verification, plus pre-claim free-space check (`shutil.disk_usage("/content").free >= 15 GiB`, purging oldest `gcs_cache` entries if needed). | `>= 15 GiB` free NVMe across `20+` job batches | Zero `ENOSPC` disk-full crashes across unbounded multi-hour batch drains. |
| **Selenium `runtime.unassign()` Monitor Trap (Root-Cause Fix)** | When a Colab notebook calls `google.colab.runtime.unassign()`, Colab's frontend transitions `kernelState` to `"disconnected"` and renders a `"Runtime disconnected"` status/dialog. Existing `COLAB_DOM_INSPECT_JS` matches `/runtime disconnected/i` inside `dialogErrors`. | `runtime.unassign()` within `<= 30 s` with `0` false failure alerts | Batch notebooks emit `PLATODOOM_BATCH_RECEIPT_JSON:<json>` to stdout immediately before calling `runtime.unassign()`. The batch Selenium monitor checks `combinedOutput` for `PLATODOOM_BATCH_RECEIPT_JSON:` **before** evaluating `dialogErrors`, treating post-receipt `"runtime disconnected"` as verified zero-idle completion (`state="completed"`). |
| **Studio Cold Boot Budget** | `platodoom/films.py` + `platodoom/cli.py` import budget `<= 500 ms`. | `<= 500 ms` cold boot | `platodoom/batch_queue.py` uses 100% Python stdlib; `google.genai` and `selenium` are lazily imported exclusively inside active compile/launch call paths. |

---

### 1.3 End-to-End Lifecycle & State Machine

#### Canonical GCS Queue Layout (Aligned with `storage-planner`)
- **Hot Queue Prefixes (scanned with `delimiter="/"`):**
  - `queue/episodes/<batch_job_id>.json`
  - `queue/swap/<batch_job_id>.json`
- **Cold Archive Prefixes (excluded from hot `delimiter="/"` scans):**
  - `queue/episodes/archive/<YYYY-MM>/<batch_job_id>.json`
  - `queue/swap/archive/<YYYY-MM>/<batch_job_id>.json`
- **Inline GCS Object `metadata` Covering Index (`bj_*` keys written on every `put_json` / `cas_update_json`):**
  - `bj_id`: `<batch_job_id>`
  - `bj_queue`: `"episodes"` | `"swap"`
  - `bj_state`: `"PENDING_COMPILE"` | `"QUEUED"` | `"CLAIMED"` | `"RENDERING"` | `"POST_PROCESSING"` | `"COMPLETED"` | `"FAILED"` | `"CANCELLED"`
  - `bj_queued_at`: ISO-8601 UTC with millisecond/microsecond precision (`YYYY-MM-DDTHH:MM:SS.ffffffZ`, monotonic FIFO sort key; empty string while `PENDING_COMPILE`)
  - `bj_created_at`: ISO-8601 UTC creation timestamp
  - `bj_lease_exp`: Epoch seconds string (`"0"` when unleased)
  - `bj_attempt`: Integer string (`"0"`, `"1"`, `"2"`, `"3"`)
  - `bj_max_attempts`: Integer string (default `"3"`, i.e., initial run + up to `2` transient retries)
  - `bj_channel`: `<channel_id>`
  - `bj_source`: `"studio"` | `"website"`
  - `bj_aspect`: `"9:16"` | `"16:9"`
  - `bj_profile`: `"realism_30step"` | `"turbo_8step"` | `"swap_hero_30step"` | `"swap_turbo_8step"`
  - `bj_exec_mode`: `"full_swap"` | `"mask_preview_only"` | `"episode"`
  - `bj_progress`: Short human-readable stage (`"queued"`, `"clip 2/6"`, `"SAM 3.1 masking"`, `"completed"`, etc.)
  - `bj_error_code`: Machine-readable error code when `FAILED` (`""` otherwise)

#### State Transition Rules
```mermaid
stateDiagram-v2
    [*] --> PENDING_COMPILE: Website submission uploaded (Spec 005)
    [*] --> QUEUED: Studio "Add to Batch Queue" (pre-compiled & GCS-verified)
    PENDING_COMPILE --> QUEUED: SSH Server Mac Gemini API compile + manifest/asset validation
    PENDING_COMPILE --> FAILED: Structural input error or fatal Gemini 401/402/403
    PENDING_COMPILE --> CANCELLED: Operator Cancel
    QUEUED --> CLAIMED: Colab worker atomic OCC claim (oldest queued_at first)
    QUEUED --> CANCELLED: Operator Cancel
    CLAIMED --> RENDERING: Manifest & refs verified on Colab NVMe
    CLAIMED --> QUEUED: Stale lease expired (<=2 transient retries, preserves original queued_at)
    CLAIMED --> FAILED: Structural validation error or attempts >= 3
    CLAIMED --> CANCELLED: Operator Cancel detected at claim/checkpoint boundary
    RENDERING --> POST_PROCESSING: All clips / H3 Relay windows rendered & verified
    RENDERING --> QUEUED: Transient error or stale lease expired (attempt < 3, preserves queued_at; keeps clip_01..clip_k checkpoints)
    RENDERING --> FAILED: SAM_TARGET_NOT_FOUND, structural error, or attempt >= 3
    RENDERING --> CANCELLED: Operator Cancel (skips catalog publish)
    POST_PROCESSING --> COMPLETED: Master + optional CRT watermark + web_*.mp4 + poster_*.jpg + video_meta.json + feeds/catalog.json CAS verified
    POST_PROCESSING --> QUEUED: Transient GCS/FFmpeg I/O failure (attempt < 3, preserves queued_at)
    POST_PROCESSING --> FAILED: Unrecoverable post-processing error or attempt >= 3
    FAILED --> QUEUED: Operator clicks "Retry" in Studio (resets attempt=0, assigns fresh queued_at)
    FAILED --> PENDING_COMPILE: Operator clicks "Retry" on uncompiled website submission
```

#### Critical Ordering & Fencing Invariants
1. **Strict FIFO Preservation Across Auto-Reclaim:** When a Colab session disconnects mid-episode and its `900 s` lease expires, the reclaiming worker increments `attempt_count` (`1 -> 2`, max `3`) while **preserving the original `queued_at` timestamp** so the interrupted job remains at the head of the FIFO queue and resumes immediately from `clip_{k+1}.mp4`. Conversely, an explicit operator **Retry** on a terminal `FAILED` job resets `attempt_count = 0` and stamps a new `queued_at = now_utc` (tail of FIFO).
2. **Zombie-Worker Lease Token Fencing:** Every claim generates a fresh `lease_token = uuid4().hex` stored inside the job JSON. Heartbeat renewals, progress updates, and state transitions verify **both** GCS `ifGenerationMatch` AND `doc["lease"]["lease_token"] == worker_lease_token`. If a paused/network-partitioned Colab VM wakes up after another worker reclaimed its expired lease, its next heartbeat/checkpoint immediately sees a generation/token mismatch, aborts local rendering of that job cleanly, purges scratch files, and never overwrites the new worker's state or double-publishes to `feeds/catalog.json`.
3. **Mid-Batch Cancellation Gate:** Right before `POST_PROCESSING` / `package_rendered_video_for_web` (and inside every `60 s` heartbeat response), the worker inspects `doc["state"]` / `doc.get("cancel_requested")`. If `state == "CANCELLED"` or `cancel_requested == True`, the worker immediately halts work on that job, skips `feeds/catalog.json` publication, finalizes `state = "CANCELLED"`, cleans NVMe scratch, and advances to the next FIFO job.

---

## 2. Discrete Modules & Function Responsibilities

### 2.1 Modified Core Configuration & Storage Modules

#### A. `platodoom/config.py`
- **Responsibility:** Extend `DEFAULT_USER_CONFIG_SCHEMA` with a backward-compatible `"batch"` configuration block (merged cleanly for existing `~/.platodoom/config.json` files) and allow environment overrides on the SSH Server Mac without code changes.
- **Schema Addition (`DEFAULT_USER_CONFIG_SCHEMA["batch"]`):**
  ```python
  "batch": {
      "lease_ttl_sec": 900,                  # 15 min stale-lease reclamation window
      "heartbeat_interval_sec": 60,          # <= 60 s heartbeat renewal
      "max_transient_retries": 2,            # 2 automatic retries = 3 total attempts
      "session_soft_limit_sec": 36000,       # 10h graceful wall-clock stop before Colab ~12h hard kill
      "nvme_min_free_gb": 15.0,              # >= 15 GiB free NVMe invariant
      "compile_timeout_sec": 45.0,           # Hard <= 45 s Gemini compile timeout
      "gemini_compiler_model": "gemini-2.5-flash",
      "archive_completed_after_hours": 48,   # Hot-to-cold archive rotation threshold
      "cron_headless": True,                 # Headless Brave/Chromium mode on SSH Server Mac
      "cron_lock_path": "~/.platodoom/locks/batch_orchestrator.lock",
      "cron_log_dir": "~/.platodoom/logs/batch_runs",
  }
  ```

#### B. `platodoom/gcs_storage.py`
- **Responsibility:** Add optional `custom_metadata` propagation to `FilmsGCSStore.put_json` and `FilmsGCSStore.cas_update_json` (delegating to `put_bytes`, which already supports `custom_metadata`). Zero breaking changes to existing callers.
- **Updated Function Signatures:**
  - `FilmsGCSStore.put_json(self, object_path: str, payload: Mapping[str, Any], *, if_generation_match: Optional[Union[int, str]] = None, custom_metadata: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`
  - `FilmsGCSStore.cas_update_json(self, object_path: str, mutator_fn: Callable[[Optional[Dict[str, Any]]], Dict[str, Any]], *, max_retries: int = MAX_CAS_RETRIES, metadata_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, str]]] = None) -> Tuple[Dict[str, Any], str]`

---

### 2.2 `platodoom/batch_queue.py` *(New Module — Pure Stdlib, `<= 50 ms` Import)*
- **Responsibility:** Authoritative GCS FIFO queue state machine, covering-index pre-check, studio & website job enqueueing, OCC atomic claiming, background lease heartbeating, stale-lease recovery, bounded retry classification, operator cancel/retry, and hot-to-cold archive rotation.
- **Key Data Structures:**
  - `QueueKind = Literal["episodes", "swap"]`
  - `BatchJobState = Literal["PENDING_COMPILE", "QUEUED", "CLAIMED", "RENDERING", "POST_PROCESSING", "COMPLETED", "FAILED", "CANCELLED"]`
  - **`BatchJobRecord` (Canonical JSON stored at `queue/<queue_kind>/<batch_job_id>.json`):**
    ```python
    {
        "schema_version": 1,
        "batch_job_id": str,              # e.g. "bje_20261204T233000_a1b2c3" or "bjs_..."
        "queue_kind": "episodes" | "swap",
        "state": BatchJobState,
        "source": "studio" | "website",   # Source badge in Studio UI & catalog
        "channel_id": str,
        "channel_title": str,
        "aspect_ratio": "9:16" | "16:9",
        "render_profile_id": str,         # "realism_30step" | "turbo_8step" | "swap_hero_30step" | "swap_turbo_8step"
        "execution_mode": str,            # "episode" | "full_swap" | "mask_preview_only"
        "watermark_enabled": bool,
        "created_at": str,                # UTC ISO-8601
        "queued_at": Optional[str],       # Monotonic UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SS.ffffffZ`), None while PENDING_COMPILE
        "updated_at": str,
        "completed_at": Optional[str],
        "target_id": str,                 # episode_id or swap job_id
        "manifest_object_path": Optional[str],  # "channels/<cid>/episodes/<ep_id>/episode.json" or ".../swap_job.json"
        "submission_payload": Optional[Dict[str, Any]],  # Populated for website PENDING_COMPILE jobs
        "checkpoint_prefix": str,         # e.g. "channels/<cid>/episodes/<ep_id>/clips/"
        "completed_clips": List[int],     # Verified checkpointed clip indices [1, 2, ...]
        "clip_count": int,                # 1..24 for episodes; 1 for swap
        "progress": {
            "stage": str,                 # e.g. "rendering", "sam_masking", "post_processing"
            "label": str,                 # e.g. "RENDERING clip 2/6"
            "clip_current": int,
            "clip_total": int,
            "window_current": int,
            "window_total": int,
        },
        "lease": {
            "worker_id": Optional[str],
            "lease_token": Optional[str],
            "claimed_at": Optional[str],
            "heartbeat_at": Optional[str],
            "lease_expires_at": Optional[str],
            "lease_expires_epoch": float,
        },
        "attempts": {
            "attempt_count": int,
            "max_attempts": int,          # 3 (initial + 2 transient retries)
            "history": List[Dict[str, Any]],
        },
        "cancel_requested": bool,
        "error": Optional[{
            "code": str,
            "message": str,
            "stage": str,
            "retryable": bool,
            "failed_at": str,
        }],
        "outputs": Optional[Dict[str, Any]],  # master_object_path, web_video_path, poster_path, video_meta_path, catalog_updated
    }
    ```
- **Functions & Exact Contracts:**
  1. `build_job_custom_metadata(job: Mapping[str, Any]) -> Dict[str, str]`: Projects `BatchJobRecord` into GCS `bj_*` string metadata keys for `O(1)` covering-index reads.
  2. `inspect_queues_demand(gcs: FilmsGCSStore, *, now_epoch: Optional[float] = None) -> Dict[str, Any]`:
     - Executes 2 concurrent `gcs.list_objects("queue/episodes/", delimiter="/")` and `gcs.list_objects("queue/swap/", delimiter="/")` calls (`<= 3 s` total, zero `get_json` calls).
     - Computes per-queue counts (`pending_compile_count`, `queued_count`, `stale_reclaimable_count`, `active_leased_count`, `failed_count`, `eligible_gpu_count = queued_count + stale_reclaimable_count`, and `required_profiles: Set[str]` from `bj_profile` so notebooks know whether any queued studio job needs Turbo LoRA).
     - Returns `{"ok": True, "elapsed_ms": float, "episodes": {...}, "swap": {...}, "any_pending_compile": bool, "any_gpu_demand": bool}`.
  3. `list_batch_queue_jobs(gcs: FilmsGCSStore, *, queue_kind: Optional[str] = None, include_completed: bool = True, limit: int = 200) -> Dict[str, Any]`:
     - Lists both queues sorted in deterministic display order: active/eligible FIFO jobs (`PENDING_COMPILE`, `CLAIMED`/`RENDERING`/`POST_PROCESSING`, `QUEUED` ascending by `queued_at`) followed by recent terminal jobs (`FAILED`, `COMPLETED`, `CANCELLED` descending by `updated_at`), hydrated from covering metadata (plus full JSON on error/detail fetch when needed).
  4. `enqueue_studio_episode_job(store: ChannelGCSStore, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio") -> Dict[str, Any]`:
     - Calls `store.publish_episode_manifest(channel_id, manifest)` (validating schema, `<Subject 1..K>` bijection, and GCS asset existence + syncing `platodoom_logo.png` when `watermark_enabled`), constructs `BatchJobRecord` in `state="QUEUED"` with monotonic `queued_at`, writes `queue/episodes/<batch_job_id>.json` (`if_generation_match=0`) with `bj_*` metadata, and returns `{"ok": True, "batch_job_id": ..., "job": ...}`.
  5. `enqueue_studio_swap_job(store: ChannelGCSStore, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio") -> Dict[str, Any]`:
     - Calls `store.publish_swap_job_manifest(channel_id, manifest)` (validating 1 `<Video 1>`, 1 `<Picture 1>`, LoRA safety / no-`r34l1sm`, and GCS assets), writes `queue/swap/<batch_job_id>.json` in `state="QUEUED"` with `bj_*` metadata.
  6. `enqueue_website_submission_job(gcs: FilmsGCSStore, *, queue_kind: str, channel_id: str, submission_payload: Mapping[str, Any], submission_id: Optional[str] = None) -> Dict[str, Any]`:
     - Idempotently creates `queue/<queue_kind>/<batch_job_id>.json` in `state="PENDING_COMPILE"` (`source="website"`) for Spec 005 website submissions (and bridges any raw `submissions/*.json` staging objects if present).
  7. `transition_compiled_job_to_queued(store: ChannelGCSStore, batch_job_id: str, *, queue_kind: str, compiled_manifest: Mapping[str, Any]) -> Dict[str, Any]`:
     - Publishes the validated `episode.json` or `swap_job.json` via `ChannelGCSStore` (verifying all referenced GCS assets), then CAS-transitions `PENDING_COMPILE -> QUEUED` setting `manifest_object_path`, `target_id`, and `queued_at = _monotonic_utc_iso()`.
  8. `claim_next_fifo_job(gcs: FilmsGCSStore, queue_kind: str, *, worker_id: str, lease_ttl_sec: int = 900) -> Optional[Tuple[Dict[str, Any], str]]`:
     - Scans `queue/<queue_kind>/` (`delimiter="/"`), filters candidates where `bj_state == "QUEUED"` OR (`bj_state in ("CLAIMED", "RENDERING", "POST_PROCESSING")` and `float(bj_lease_exp) < now_epoch`), sorts strictly ascending by `(bj_queued_at, bj_id)`.
     - Iterates candidates: reads `(doc, gen) = gcs.get_json(path)`, re-verifies eligibility (and checks `attempt_count < max_attempts` on stale-lease reclaim; if `attempt_count >= max_attempts`, transitions cleanly to `FAILED` with `code="LEASE_EXPIRED_MAX_RETRIES"` and continues to next candidate!).
     - Atomically writes `state="CLAIMED"`, `worker_id`, fresh `lease_token`, `lease_expires_epoch = now + lease_ttl_sec`, and incremented `attempt_count` (on reclaim, **keeping original `queued_at`**) via `put_json(..., if_generation_match=gen, custom_metadata=...)`. On HTTP `412`, retries next candidate cleanly (`<= 500 ms` per claim).
  9. `BatchLeaseHeartbeat` (Context manager / daemon thread class):
     - `start()` spawns a daemon thread waking every `heartbeat_interval_sec` (`60 s`, interruptible via `threading.Event`), renewing `heartbeat_at` and `lease_expires_at` via `if_generation_match` while asserting `lease_token` match and checking `cancel_requested`. Exposes `heartbeat.is_cancelled` and `heartbeat.lease_lost` flags so the render loop can abort promptly if cancelled or fenced out.
  10. `record_job_progress(gcs: FilmsGCSStore, job_path: str, *, lease_token: str, state: str, stage: str, label: str, completed_clips: Optional[Sequence[int]] = None, **counters: int) -> Dict[str, Any]`
  11. `complete_batch_job(gcs: FilmsGCSStore, job_path: str, *, lease_token: str, outputs: Mapping[str, Any]) -> Dict[str, Any]`
  12. `fail_or_requeue_batch_job(gcs: FilmsGCSStore, job_path: str, *, lease_token: Optional[str], error_code: str, message: str, stage: str, retryable: bool) -> Dict[str, Any]`:
      - Enforces the Bounded Retry Policy: if `retryable == True` and `attempt_count < max_attempts` (`3`), transitions back to `QUEUED` (preserving original `queued_at` and `completed_clips` checkpoints) and clears lease; otherwise transitions immediately to terminal `FAILED` (`0` wasted GPU retries on structural/validation/`SAM_TARGET_NOT_FOUND` errors).
  13. `cancel_batch_job(gcs: FilmsGCSStore, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]`:
      - If `PENDING_COMPILE` or `QUEUED`, CAS-transitions immediately to `CANCELLED`. If `CLAIMED`/`RENDERING`, sets `cancel_requested = True` and `state = "CANCELLED"` so active workers skip catalog publication and stop at the next boundary.
  14. `retry_batch_job(gcs: FilmsGCSStore, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]`:
      - Only valid on `FAILED` (or `CANCELLED`) jobs: resets `attempt_count = 0`, clears `error` & `cancel_requested`, and transitions to `QUEUED` with a fresh `queued_at` (if `manifest_object_path` exists) or `PENDING_COMPILE` (if compilation had failed prior to manifest generation).
  15. `archive_expired_terminal_jobs(gcs: FilmsGCSStore, *, older_than_hours: float = 48.0, max_to_archive: int = 50) -> int`:
      - Moves terminal (`COMPLETED`, `CANCELLED`) job JSONs older than `older_than_hours` from `queue/<kind>/<id>.json` to `queue/<kind>/archive/<YYYY-MM>/<id>.json` so the hot queue directory stays compact forever.

---

### 2.3 `platodoom/gemini_compiler.py` & Compiler Backend Extensions (`episode_compiler.py`, `character_swap.py`)
- **Responsibility:** Compile `PENDING_COMPILE` website submissions (and optional `compiler_backend="gemini"` calls) directly via the Google Gemini API (`google-genai` SDK) on the SSH Server Mac using the single existing Gemini API key—with **zero `agy` CLI dependency**, **zero browser OAuth**, and **zero `craft-lookup` MCP probing**.
- **Single-Key Resolution & Fatal Auth Gate:**
  - Reuses `resolve_gemini_api_key` (`PLATODOOM_GEMINI_API_KEY` -> `GEMINI_API_KEY` -> `config.films.gemini_api_key`) and `platodoom.person_ortho._classify_gemini_fatal_error` / `FatalGeminiAuthOrBillingError`.
  - Any missing key or HTTP `401`/`402`/`403` error raises `FatalGeminiAuthOrBillingError` immediately without retrying, halting the compile sweep fast while **allowing already-compiled `QUEUED` jobs to still launch and render on Colab** (Spec 004 §7).
- **Functions in `platodoom/gemini_compiler.py`:**
  1. `invoke_gemini_structured_json(*, system_prompt: str, user_prompt: str, response_schema: Mapping[str, Any], api_key: Optional[str] = None, model_id: Optional[str] = None, timeout_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Tuple[Dict[str, Any], float]`:
     - Lazily imports `from google import genai; from google.genai import types`.
     - Calls `client.models.generate_content` (`vertexai=False`) with `response_mime_type="application/json"`, `response_json_schema=response_schema`, `temperature=0.4`, and `http_options=types.HttpOptions(timeout=int(min(45.0, timeout_sec) * 1000))`.
     - Classifies exceptions through `_classify_gemini_fatal_error`; parses JSON via `_extract_json_object_from_text`.
  2. `select_website_auto_seed_and_costar(store: ChannelGCSStore, channel_id: str, *, attached_visual_refs: Sequence[Mapping[str, Any]], channel_manifest: Mapping[str, Any], rng_seed: Optional[int] = None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]`:
     - Implements Spec 004 §3.1 Pre-Made Channel Auto-Seed & Co-Star Fill:
       - Draws an enabled scenario from the channel's `seed_bank` via `channels.draw_random_seed`.
       - Inspects whether the drawn seed requires a second person (`<Subject 2>` / `Subject 2` / `min_subjects >= 2`) while the visitor attached only `1` person reference.
       - If so, lists eligible shared `refs/people/` objects via `ChannelGCSStore` (excluding any `excluded_subject_ids` in channel prefs and excluding the already-attached person's `object_path`), deterministically selects 1 co-star while strictly respecting `len(visual_refs) <= 9`, and appends it as `<Subject 2>`.
  3. `compile_website_custom_scene_submission(store: ChannelGCSStore, submission: Mapping[str, Any], *, channel_id: str, timeout_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]`:
     - Enforces Spec 004 §3.1 Custom Scene Contract:
       - Strictly `1` clip (`clip_count = 1`), `render_profile = "realism_30step"`, requested `aspect_ratio` (`"9:16"` `768×1344` default or `"16:9"` `1344×768`), channel's saved `watermark_enabled` preference, and `validate_clip_reference_caps` (`1–9` visual refs, `0–3` voice refs `<= 15.0s` total).
       - Uses visitor's custom `scenario` if non-empty; otherwise calls `select_website_auto_seed_and_costar`.
       - Compiles via `compile_single_custom_clip(..., compiler_backend="gemini", render_profile="realism_30step", timeout_sec=min(45.0, timeout_sec))`.
       - Wraps the single compiled clip into a full `episode.json` (`source="website"`) and validates via `channels.validate_episode_manifest(..., strict_profile=True, gcs_bucket=bucket)` + `store.validate_episode_assets_on_gcs(manifest)`.
  4. `compile_website_swap_submission(store: ChannelGCSStore, submission: Mapping[str, Any], *, channel_id: str = "character-swap", timeout_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]`:
     - Enforces Spec 004 §3.1 Character Swap Contract:
       - Strictly `render_profile = "swap_hero_30step"`, `execution_mode = "full_swap"`, `1` character reference (`<Picture 1>`), `1` verified `<= 15.0s` source video (`<Video 1>` — rejects `> 15.0s` immediately as structural `SWAP_DURATION_EXCEEDED`), channel's `watermark_enabled` preference.
       - Maps required user `target_description` (plain-English description of which character in the video to replace) into `sam_config.target_description` with single-target tracking and `recover_empty_frames = True` (`normalize_sam_config`).
       - Compiles the 6-section `[video editing + reference generation]` prompt via `compile_character_swap_prompt(..., compiler_backend="gemini", timeout_sec=min(45.0, timeout_sec))`, strictly rejecting `r34l1sm` and forbidden LoRAs.
       - Validates via `character_swap.validate_swap_job_manifest` + `store.validate_swap_job_assets_on_gcs`.
  5. `sweep_pending_compile_jobs(store: ChannelGCSStore, *, lock_dir: Optional[Path] = None, timeout_per_job_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]`:
     - Scans `queue/episodes/` and `queue/swap/` for `bj_state == "PENDING_COMPILE"` (ordered oldest `bj_created_at` first).
     - Acquires a non-blocking per-job POSIX lockfile (`<lock_dir>/compile_<batch_job_id>.lock` via `fcntl.flock(LOCK_EX | LOCK_NB)`) so concurrent immediate-on-submit compilation (Spec 005) and cron pre-run sweeps never double-compile the same job.
     - Compiles, validates, publishes manifest to GCS, and transitions `PENDING_COMPILE -> QUEUED`.
     - On structural validation failure: marks that job `FAILED` (`retryable=False`) and continues sweeping remaining jobs.
     - On `FatalGeminiAuthOrBillingError` (`401`/`402`/`403`): records structured diagnostic status and **aborts remaining Gemini calls immediately** (`fail-fast`), returning `{"ok": False, "fatal_gemini_error": {...}, "compiled_count": ..., "failed_count": ...}` so the caller (`batch_orchestrator`) logs the auth error and still proceeds to inspect/launch any already-`QUEUED` GPU jobs.
- **Minimal Edits to Existing Compiler Modules:**
  - `platodoom/episode_compiler.py`: Add `"gemini"` to `COMPILER_BACKENDS = ("agy-local", "qwen3.8-27b", "gemini")` and dispatch `backend == "gemini"` inside `compile_single_custom_clip` (and `compile_episode_prompts` / `reroll_single_clip`) to `gemini_compiler.invoke_gemini_structured_json` with zero `agy` binary probing and zero `craft-lookup`.
  - `platodoom/character_swap.py`: Accept `compiler_backend == "gemini"` inside `compile_character_swap_prompt`, dispatching to `gemini_compiler.invoke_gemini_structured_json` and enforcing `validate_character_swap_prompt` (no `r34l1sm`).

---

### 2.4 `platodoom/films_colab.py` *(Batch Staging & Selenium Monitor Extension)*
- **Responsibility:** Add staging and Selenium execution helpers for the two new `{FIFO Batch Notebook}`s while leaving `stage_episode_colab_notebook`, `stage_swap_colab_notebook`, `launch_episode_on_colab`, and `launch_swap_on_colab` 100% untouched (preserving Direct-Run Isolation).
- **New Constants & Functions:**
  - `EPISODE_BATCH_NOTEBOOK_NAME = "MiniMax_H3_Episode_Batch.ipynb"`
  - `EPISODE_BATCH_BACKING_NOTEBOOK = "notebooks/MiniMax_H3_Episode_Batch.ipynb"`
  - `CHARACTER_SWAP_BATCH_NOTEBOOK_NAME = "MiniMax_H3_Character_Swap_Batch.ipynb"`
  - `CHARACTER_SWAP_BATCH_BACKING_NOTEBOOK = "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"`
  - `BATCH_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_BATCH_RECEIPT_JSON:(\{[^\n]+\})")`
  1. `build_configured_batch_notebook_dict(*, queue_kind: str, gcs_bucket: str, gcs_project_id: str = DEFAULT_GCS_PROJECT_ID, worker_id: str, preload_turbo_lora: bool = False, lease_ttl_sec: int = 900, heartbeat_interval_sec: int = 60, session_soft_limit_sec: int = 36000, nvme_min_free_gb: float = 15.0, precision: str = "bf16", repo_dir: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Tuple[Dict[str, Any], str, str]`:
     - Loads `MiniMax_H3_Episode_Batch.ipynb` (`queue_kind == "episodes"`) or `MiniMax_H3_Character_Swap_Batch.ipynb` (`queue_kind == "swap"`), stamps `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`), and runs `_assert_notebook_has_no_hardcoded_secrets` (guaranteeing zero embedded tokens/keys).
  2. `stage_batch_colab_notebook(store: ChannelGCSStore, queue_kind: str, *, preload_turbo_lora: bool = False, worker_id: Optional[str] = None, repo_dir: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`:
     - Syncs `studio_assets/platodoom_logo.png` idempotently, writes a `0o600` local staged `.ipynb` under `<platodoom_home>/staged_notebooks/batch_<queue_kind>_<worker_id>.ipynb` + optional non-secret GCS backup copy, and returns `colab_url`, `download_url`, `local_notebook_path`, `worker_id`, and `notebook_name`.
  3. `run_selenium_colab_batch_worker(run_id: str, cancel_event: threading.Event, staged: Mapping[str, Any], *, headless: bool = True, repo_dir: Optional[Path | str] = None, max_runtime_sec: float = 39600.0, keepalive_interval_sec: float = 20.0, state_callback: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]`:
     - Uses isolated per-queue browser profile (`session_slug = f"films_batch_{queue_kind}"` so concurrent Episode Batch + Swap Batch WebDrivers NEVER collide on Chrome `SingletonLock`!).
     - Uploads the `0o600` stamped `.ipynb` into Colab, triggers `Run All`, auto-confirms only Colab trust dialogs (`Run anyway`), and sends `COLAB_KEEPALIVE_PING_JS` every `keepalive_interval_sec`.
     - **Receipt-First Unassign Detection:** On every poll tick (`2.5 s`), parses `BATCH_RECEIPT_SENTINEL_RE` from `dom["combinedOutput"]`. The moment a valid `PLATODOOM_BATCH_RECEIPT_JSON` receipt is observed (or all code cells complete cleanly with `unassign_invoked: True`), any subsequent `"runtime disconnected"` dialog or `kernelState == "disconnected"` is recognized as **clean `runtime.unassign()` completion**, returning `{"ok": True, "state": "completed", "receipt": receipt_dict}` and quitting `driver` cleanly in `finally:`.
     - Detects auth expiry (`accounts.google.com`), Colab session limits (`sessionLimitDialogs`), GPU outages (`outageBanners`), and genuine pre-receipt crashes (`cellErrors` / unexpected `dialogErrors`), returning structured actionable diagnostics while guaranteeing `driver.quit()`.
  4. `launch_conditional_batch_on_colab(store: ChannelGCSStore, *, mode: str = "autorun", queue_filter: Optional[str] = None, headless: bool = False, repo_dir: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`:
     - Invoked by Studio UI (**Open Batch in Colab ↗** = `mode="open_tab"`, **Auto-Run Batch ▶** = `mode="autorun"`).
     - Calls `batch_queue.inspect_queues_demand(gcs)` first (`<= 3 s`):
       - **Both queues have `0` eligible GPU jobs:** Returns `{"ok": True, "launched": [], "noop": True, "message": "Both batch queues are empty — no Colab GPU launched"}` immediately (`0` browser/GPU launches).
       - **Only 1 queue has eligible jobs (or `queue_filter` set):** Stages/launches ONLY that specific `{FIFO Batch Notebook}` (setting `preload_turbo_lora=True` iff `required_profiles` contains `"turbo_8step"` / `"swap_turbo_8step"`).
       - **Both queues have eligible jobs:** Stages/launches both notebooks, honoring `colab.max_concurrent_sessions` (concurrent background threads if `max_concurrent_sessions >= 2`, sequential handoff if `1`).

---

### 2.5 `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py` & `platodoom/cli.py`
- **Responsibility:** Provide the standalone SSH Server Mac cron orchestrator and CLI interface (`platodoom batch ...`) implementing overlap locking, Gemini `PENDING_COMPILE` sweeps, conditional `<= 3 s` queue pre-checks, concurrency-bounded headless Colab execution, structured run logging, and clean WebDriver teardown.
- **Functions in `platodoom/batch_orchestrator.py`:**
  1. `acquire_orchestrator_lock(lock_path: Path) -> Optional[int]`:
     - Opens `lock_path` (`0o600`, creating parent `0o700` dir) and calls `fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)`, writing `{"pid": os.getpid(), "started_at": _utc_now_iso()}` into the lockfile. Returns file descriptor `fd` if acquired, or `None` if another cron tick is already active.
  2. `run_batch_orchestrator_tick(*, queue_filter: Optional[str] = None, compile_only: bool = False, dry_run: bool = False, headless: Optional[bool] = None, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, repo_dir: Optional[Path | str] = None) -> Dict[str, Any]`:
     - **Step 1 — Overlap Guard:** Acquires exclusive `fcntl.flock` at `batch.cron_lock_path`. If locked by an active tick, logs `"SKIPPED_OVERLAP"` (`exit_code=0`, `0` Colab launches) and returns immediately.
     - **Step 2 — Compile Sweep:** Calls `gemini_compiler.sweep_pending_compile_jobs(store, ...)`. If Gemini API key is missing or `401`/`402`/`403` occurs, records `compile_error` in the run log and **continues to Step 3** so already-`QUEUED` jobs are never blocked (Spec 004 §7). If `compile_only=True`, writes log and exits.
     - **Step 3 — Smart Conditional Queue Pre-Check (`<= 3 s`):** Calls `batch_queue.inspect_queues_demand(gcs)`.
       - If `episodes.eligible_gpu_count == 0` and `swap.eligible_gpu_count == 0`: runs opportunistic `archive_expired_terminal_jobs(gcs)`, writes a structured `"NOOP_EMPTY_QUEUES"` log entry, releases lock, and exits in `< 3 s` with **`0` browser/Colab sessions launched**.
     - **Step 4 — Conditional Notebook Execution within `colab.max_concurrent_sessions`:**
       - Determines target queues (`["episodes"]`, `["swap"]`, or `["episodes", "swap"]`).
       - Reads `max_sessions = max(1, int(resolved_cfg["colab"]["max_concurrent_sessions"]))`.
       - If `len(targets) == 2` and `max_sessions >= 2`: runs `run_selenium_colab_batch_worker` for `episodes` and `swap` in parallel `ThreadPoolExecutor(max_workers=2)` (with separate browser profile dirs `films_batch_episodes` and `films_batch_swap`).
       - If `len(targets) == 2` and `max_sessions == 1`: drains `episodes` first, then `swap` sequentially.
       - Writes structured JSON run receipt to `<cron_log_dir>/batch_run_<timestamp>.json` + appends summary line to `<cron_log_dir>/batch_runs.jsonl`, guaranteeing WebDriver `quit()` and lock release in `finally:`.
- **CLI Integration (`platodoom/cli.py` & `scripts/batch_cron_orchestrator.py`):**
  - Add `platodoom batch` subcommand to `build_arg_parser()` and `main()` in `platodoom/cli.py` (with lazy import of `platodoom.batch_orchestrator` inside `_cmd_batch` so CLI cold boot stays `<= 500 ms`):
    - `platodoom batch run [--queue episodes|swap] [--headless|--headed] [--dry-run] [--json]`
    - `platodoom batch compile [--json]` (triggers immediate `PENDING_COMPILE` Gemini sweep — callable on-demand by the Spec 005 SSH Server Mac backend right upon website submission, as well as by cron)
    - `platodoom batch status [--json]` (prints live `<= 3 s` queue depths, job states, and last orchestrator run receipt)
  - `scripts/batch_cron_orchestrator.py`: Thin executable wrapper calling `platodoom.batch_orchestrator.run_batch_orchestrator_tick` for direct `crontab` invocation on the SSH Server Mac (configurable schedule via env/crontab without touching code).

---

### 2.6 Dedicated Warm `{FIFO Batch Notebook}`s

Both batch notebooks are lightweight tracked JSON `.ipynb` templates (`0` binary output blobs, `0` embedded secrets, registered in `platodoom/bundle.py` and `package.json`) sharing a deterministic 5-cell architecture:

#### A. `notebooks/MiniMax_H3_Episode_Batch.ipynb`
- **`@param` Contract (Cell 1):** `GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA` (`False` default; stamped `True` when any queued job uses `turbo_8step`), `LEASE_TTL_SEC` (`900`), `HEARTBEAT_INTERVAL_SEC` (`60`), `SESSION_SOFT_LIMIT_SEC` (`36000`), `NVME_MIN_FREE_GB` (`15.0`), `PRECISION` (`"bf16"`).
- **Cell 1 — Headless GCS Backbone, GPU VRAM Gate (`>= 21.0 GiB`) & Queue/Lease Helpers:** Connects headlessly to GCS (reusing existing Colab secret / runtime credential token minting, zero Drive mount popups), verifies L4/A100/H100 VRAM `>= 21.0 GiB`, and defines OCC `claim_next_fifo_job`, `BatchLeaseHeartbeat`, and NVMe hygiene helpers.
- **Cell 2 — Install ComfyUI, Fast HF Transfer & FFmpeg (`1x` per session):** Identical battle-tested setup to `MiniMax_H3_Episode_Engine.ipynb`.
- **Cell 3 — Warm Base Model + Realism LoRA (+ Conditional On-Demand Turbo LoRA) Download to NVMe (`1x` per session):** Downloads MiniMax-H3 base weights + `h3-realism-people-t2v-i2v-r2v.safetensors` once to `/content/ComfyUI/models/`. Downloads Ref2VA `turbo_8step` LoRA if `PRELOAD_TURBO_LORA` is `True` (or lazily if a newly enqueued studio `turbo_8step` job arrives mid-session, refreshing ComfyUI `/object_info` without restarting the server).
- **Cell 4 — Launch Persistent ComfyUI Server (`1x` per session):** Boots ComfyUI in background keeping weights warm in GPU memory across all consecutive jobs.
- **Cell 5 — Strict FIFO Drain Loop, Per-Clip Checkpointing, Web-Delivery Packaging & Mandatory `runtime.unassign()`:**
  1. Checks session wall-clock elapsed `< SESSION_SOFT_LIMIT_SEC` (`10 h`) and free NVMe `>= NVME_MIN_FREE_GB` (`15 GiB`, pruning `/content/gcs_cache` LRU if needed).
  2. Atomically claims oldest eligible job from `queue/episodes/` (`<= 500 ms`). **If `None` (queue empty) or soft wall-clock limit reached:** breaks out of loop immediately.
  3. Starts `BatchLeaseHeartbeat` (`60 s` interval) and creates isolated job scratch `/content/work/<batch_job_id>/`.
  4. Downloads `episode.json`, referenced `refs/*` / `channels/*` visual/voice/music assets (caching shared refs + `platodoom_logo.png` on NVMe across jobs), and validates dynamic per-job `aspect_ratio` (`768×1344` `9:16` or `1344×768` `16:9`), `clip_count` (`1..N`), `render_profile` (`realism_30step` or `turbo_8step`), and `watermark_enabled`.
  5. **Crash-Resume Checkpoint Scan:** Inspects `channels/<cid>/episodes/<ep_id>/clips/clip_01.mp4..clip_NN.mp4` in GCS; downloads and FFprobe-verifies existing checkpoints, skipping already-rendered clips and resuming strictly at the first missing clip `k + 1`.
  6. Renders each missing clip via the warm ComfyUI HTTP API (`0` server restarts), probes output MP4 (`duration > 0`, valid video stream), uploads `clip_XX.mp4` to GCS (`<= 5 s`), and updates `completed_clips` + `RENDERING clip X/N` progress. Checks `heartbeat.is_cancelled` / `heartbeat.lease_lost` between clips.
  7. **Post-Processing (`POST_PROCESSING`):** Concatenates `1..N` clips cleanly via FFmpeg, mixes optional external music bed, applies optional `3.0 s` PLATODOOM CRT watermark & shutdown, generates faststart `web_<ep_id>.mp4` + non-black `poster_<ep_id>.jpg`, writes `video_meta.json` via CAS, updates `feeds/catalog.json` via CAS (`source` preserved as `"website"` or `"studio"`), and marks job `COMPLETED`.
  8. **Per-Job Isolation & NVMe Purge:** Any per-job exception classifies `retryable` (`True` for transient GCS/HTTP/ComfyUI timeout; `False` for missing GCS asset, corrupt media, or invalid manifest), invokes `fail_or_requeue_batch_job`, deletes `/content/work/<batch_job_id>/` in `finally:`, and **continues looping to claim the next FIFO job**.
  9. **Mandatory Zero-Idle Shutdown (`<= 30 s`):** Prints `PLATODOOM_BATCH_RECEIPT_JSON:<json>` (recording `jobs_completed`, `jobs_failed`, `clips_rendered`, `elapsed_sec`, `stop_reason`, `unassign_invoked: True`), flushes stdout, and calls `from google.colab import runtime; runtime.unassign()`.

#### B. `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
- **`@param` Contract (Cell 1):** Same operational parameters (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`).
- **Cells 1–4 — Single Warm Setup:** Verifies GPU VRAM `>= 21.0 GiB`, installs ComfyUI + H3 Relay 2.0 (`akatz-ai/h3-relay`), downloads SAM 3.1 (`sam3.1_multiplex_fp16.safetensors`) + Character Swap V1.5 LoRA (`h3_character_swap_v1.5.safetensors` with **mandatory SHA-256 verification** `8f2c3c3eba161df8d0c6099598b4730f641f5ce01e04cd16d2427cff8a35218f` and strict Spec 001 no-`r34l1sm` / `_FORBIDDEN_SWAP_LORA_MARKERS` enforcement; downloads `minimax_h3_fl2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors` ONLY if `PRELOAD_TURBO_LORA` is `True` or requested by a studio job), and boots persistent ComfyUI server.
- **Cell 5 — Strict FIFO Swap Drain Loop, `SAM_TARGET_NOT_FOUND` Gate & Mandatory `runtime.unassign()`:**
  1. Claims oldest eligible job from `queue/swap/`, starts `60 s` `BatchLeaseHeartbeat`, downloads `swap_job.json`, `<Video 1>`, `<Picture 1>`, and cached `platodoom_logo.png` into `/content/work/<batch_job_id>/`.
  2. Enforces safety gates (rejecting any `r34l1sm` prompt token or forbidden LoRA).
  3. Runs SAM 3.1 detection & single-target tracking with `sam_config.target_description` and `recover_empty_frames`.
  4. **Deterministic Zero-Mask Gate (`SAM_TARGET_NOT_FOUND`):** Inspects the generated SAM mask tensor/video frame coverage. If `non_empty_mask_frames == 0` across all frames, **fails fast immediately** (`retryable=False`, `error_code="SAM_TARGET_NOT_FOUND"`, diagnostic naming `sam_config.target_description`) without running H3 Relay diffusion and without publishing broken unmasked output to `feeds/catalog.json` (Spec 004 §7).
  5. Uploads `sam_mask_preview_<job_id>.mp4` to `channels/<cid>/jobs/<job_id>/`.
  6. If `execution_mode == "mask_preview_only"` (studio preview jobs): writes `run_receipt.json`, marks job `COMPLETED` (skipping `feeds/catalog.json`), cleans scratch, and loops.
  7. If `execution_mode == "full_swap"` (`swap_hero_30step` for all website jobs; job's selected profile for studio jobs): executes H3 Relay 2.0 `124f`/`18f` windowed Character Swap (updating `RENDERING window w/W` progress + heartbeat), applies optional `3.0 s` CRT watermark & shutdown, produces `web_<job_id>.mp4` + non-black `poster_<job_id>.jpg`, validates via FFprobe, uploads master + `run_receipt.json` + `video_meta.json`, updates `feeds/catalog.json` via CAS, marks job `COMPLETED`, purges `/content/work/<batch_job_id>/`, and loops.
  8. Upon empty queue (or `SESSION_SOFT_LIMIT_SEC` between jobs), prints `PLATODOOM_BATCH_RECEIPT_JSON:<json>` and invokes `runtime.unassign()` within `<= 30 s`.

---

### 2.7 Studio Server & UI (`platodoom/films.py`) + Packaging Manifests (`bundle.py`, `package.json`)

#### A. `platodoom/films.py` HTTP Endpoints & UI Controls
- **Lazy Import Rule:** Import `platodoom.batch_queue` / `platodoom.films_colab` batch functions lazily inside route handlers so `platodoom/films.py` cold boot stays well below `<= 500 ms`.
- **New REST Endpoints:**
  - `GET /api/batch/queue`: Calls `batch_queue.list_batch_queue_jobs` + active batch autorun worker status (`films_colab.get_batch_colab_autorun_status`), returning queue depth badges, ordered job lists for `episodes` and `swap`, and live Colab runner telemetry.
  - `POST /api/channels/<cid>/batch/enqueue`: Enqueues a compiled Ref2VA episode draft/published manifest (`enqueue_studio_episode_job` -> `queue/episodes/`) or Character Swap manifest (`enqueue_studio_swap_job` -> `queue/swap/`) depending on channel kind, returning `200 OK` with `batch_job_id` and updated queue depth.
  - `POST /api/batch/jobs/<batch_job_id>/cancel`: Calls `batch_queue.cancel_batch_job` (`queue_kind` optional query/body hint).
  - `POST /api/batch/jobs/<batch_job_id>/retry`: Calls `batch_queue.retry_batch_job`.
  - `POST /api/batch/launch`: Accepts `{"mode": "open_tab" | "autorun", "queue_kind": "all" | "episodes" | "swap"}`, calling `films_colab.launch_conditional_batch_on_colab` (enforcing the `<= 3 s` pre-check and returning `"Both batch queues are empty — no Colab GPU launched"` when empty).
  - `POST /api/batch/stop`: Gracefully signals active local Selenium batch monitor thread(s) to stop.
- **Studio UI Additions (`platodoom/films.py` HTML/JS):**
  - **Ref2VA Episode Studio (both Seed Bank & `{Custom Clip Builder}`) & Character Swap Studio:** Add **"Add to Batch Queue"** button right beside **Publish to GCS** / **Open in Colab ↗** / **Auto-Run ▶** (leaving direct buttons untouched).
  - **Live Batch Queue Panel:** Dedicated panel/drawer with header badge showing total queued count (`Batch Queue (E: <n> | S: <m>)`), displaying two side-by-side / tabbed FIFO tables (`Episodes Queue` and `Character Swaps Queue`) with:
    - Exact FIFO position (`#1`, `#2`, ...), `Source` badge (`Studio` vs `Website`), `Channel`, `Aspect Ratio` (`9:16` / `16:9`), `Profile`, live `State` (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING clip k/N`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`), and inline diagnostic error code/message on `FAILED` rows.
    - Per-row **Cancel** button (shown for `PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`) and **Retry** button (shown for `FAILED`).
    - Top bar manual **Open Batch in Colab ↗** and **Auto-Run Batch ▶** buttons wired to `POST /api/batch/launch` (surfacing a clear toast/banner `"Both batch queues are empty — no Colab GPU launched"` when `noop: true`).

#### B. `platodoom/bundle.py` & `package.json`
- Append to `RUNTIME_BUNDLE_MANIFEST` in `platodoom/bundle.py`:
  - `"platodoom/batch_queue.py"`
  - `"platodoom/gemini_compiler.py"`
  - `"platodoom/batch_orchestrator.py"`
  - `"notebooks/MiniMax_H3_Episode_Batch.ipynb"`
  - `"notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"`
  - `"scripts/batch_cron_orchestrator.py"`
- Append to `"files"` in `package.json`:
  - `"notebooks/MiniMax_H3_Episode_Batch.ipynb"`
  - `"notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"`
  *(Note: `"platodoom/"` and `"scripts/"` directories are already included in `package.json` `"files"`).*

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph (Acyclic & `<= 500 ms` Cold-Boot Safe)

```mermaid
graph TD
    CFG["platodoom/config.py (stdlib)"]
    GCS["platodoom/gcs_storage.py (stdlib)"]
    WM["platodoom/watermark.py (stdlib + ffmpeg)"]
    ORTHO["platodoom/person_ortho.py (lazy google-genai)"]
    CH["platodoom/channels.py"]
    SWAP["platodoom/character_swap.py"]
    ECOMP["platodoom/episode_compiler.py"]
    BQ["platodoom/batch_queue.py (NEW — pure stdlib)"]
    GCOMP["platodoom/gemini_compiler.py (NEW — lazy google-genai)"]
    FCOLAB["platodoom/films_colab.py (lazy selenium)"]
    ORCH["platodoom/batch_orchestrator.py (NEW — fcntl + lazy selenium)"]
    FILMS["platodoom/films.py (Studio HTTP + UI)"]
    CLI["platodoom/cli.py (CLI entrypoint)"]
    CRON["scripts/batch_cron_orchestrator.py (NEW — cron wrapper)"]
    EBNB["notebooks/MiniMax_H3_Episode_Batch.ipynb (NEW)"]
    SBNB["notebooks/MiniMax_H3_Character_Swap_Batch.ipynb (NEW)"]
    BUNDLE["platodoom/bundle.py + package.json"]

    GCS --> CFG
    BQ --> GCS
    BQ --> CH
    GCOMP --> ORTHO
    GCOMP --> ECOMP
    GCOMP --> SWAP
    GCOMP --> BQ
    ECOMP -.->|"lazy backend=='gemini'"| GCOMP
    SWAP -.->|"lazy backend=='gemini'"| GCOMP
    FCOLAB --> BQ
    FCOLAB -.->|"stages templates"| EBNB
    FCOLAB -.->|"stages templates"| SBNB
    ORCH --> BQ
    ORCH --> GCOMP
    ORCH --> FCOLAB
    CRON --> ORCH
    CLI -.->|"lazy 'platodoom batch'"| ORCH
    FILMS -.->|"lazy /api/batch/*"| BQ
    FILMS -.->|"lazy /api/batch/launch"| FCOLAB
    BUNDLE -.->|"tracks all runtime files"| ORCH
    BUNDLE -.-> EBNB
    BUNDLE -.-> SBNB
```

**Import-Cycle & Cold-Boot Proof:**
- `platodoom/batch_queue.py` imports only Python stdlib + `platodoom.gcs_storage` + `platodoom.config` (and takes `ChannelGCSStore` instances as parameters or imports `platodoom.channels` inside studio-enqueue methods), adding `< 15 ms` when imported and `0 ms` at `platodoom films` startup via lazy route imports.
- `episode_compiler.py` and `character_swap.py` lazily import `invoke_gemini_structured_json` from `platodoom.gemini_compiler` only when `compiler_backend == "gemini"`, eliminating circular top-level imports.

---

### 3.2 Multi-Stage Implementation & Runtime Execution DAG

The implementation DAG is partitioned into **4 deterministic waves** with disjoint file ownership within parallel waves so multi-agent worktrees never suffer merge conflicts:

```mermaid
flowchart LR
    subgraph W1["Wave 1: Core Storage & Queue Foundation (Sequential Prerequisite)"]
        T1A["T1.1: config.py + gcs_storage.py (batch config defaults + put_json/cas_update_json custom_metadata)"]
        T1B["T1.2: platodoom/batch_queue.py (Dual GCS FIFO queues, bj_* covering index, OCC claim, 60s heartbeat, 900s stale reclaim, <=2 retries, cancel/retry, archive)"]
        T1A --> T1B
    end

    subgraph W2["Wave 2: Parallel Disjoint Feature Tracks (3 Concurrent Tracks)"]
        T2A["Track A (Off-GPU Compiler): platodoom/gemini_compiler.py + episode_compiler.py + character_swap.py ('gemini' backend, auto-seed/co-star fill, swap target_description, 401/402/403 fail-fast)"]
        T2B["Track B (Warm Colab Batch Notebooks): notebooks/MiniMax_H3_Episode_Batch.ipynb + notebooks/MiniMax_H3_Character_Swap_Batch.ipynb (1x warm ComfyUI, clip checkpointing, SAM_TARGET_NOT_FOUND, NVMe hygiene, PLATODOOM_BATCH_RECEIPT_JSON + runtime.unassign())"]
        T2C["Track C (Colab Batch Stager & Monitor): platodoom/films_colab.py (stage_batch_colab_notebook, receipt-first Selenium monitor, launch_conditional_batch_on_colab)"]
    end

    subgraph W3["Wave 3: Control Planes & Packaging Integration (2 Concurrent Disjoint Tracks)"]
        T3A["Track D (SSH Server Mac Cron & CLI): platodoom/batch_orchestrator.py + scripts/batch_cron_orchestrator.py + platodoom/cli.py (fcntl.flock, sweep -> <=3s pre-check -> conditional launch)"]
        T3B["Track E (Studio HTTP & Live Batch Queue UI): platodoom/films.py (/api/batch/* routes, 'Add to Batch Queue' buttons, Live Batch Queue Panel)"]
    end

    subgraph W4["Wave 4: Bundle Manifests & End-to-End Runtime Verification (Sequential Gate)"]
        T4A["T4.1: platodoom/bundle.py + package.json (Register new modules & *_Batch.ipynb, verify bundle digest & zero secrets)"]
        T4B["T4.2: Live Runtime Verification (GCS OCC races, <=3s empty no-op, Gemini compile, Colab Pro+ FIFO drain, crash-resume, SAM zero-mask fail-fast, runtime.unassign())"]
        T4A --> T4B
    end

    T1B --> T2A
    T1B --> T2B
    T1B --> T2C
    T2A --> T3A
    T2B --> T3A
    T2C --> T3A
    T2C --> T3B
    T3A --> T4A
    T3B --> T4A
```

#### Explicit Sequential vs. Parallel Breakdown

1. **Wave 1 — Sequential Foundation (`T1.1 -> T1.2`):**
   - **Why Sequential:** Every downstream compiler, Colab notebook, orchestrator, and UI panel depends on the canonical `BatchJobRecord` schema, `bj_*` inline metadata covering index, and `FilmsGCSStore.put_json(..., custom_metadata=...)` contract.
   - **Owned Files:** `platodoom/config.py`, `platodoom/gcs_storage.py`, `platodoom/batch_queue.py`.

2. **Wave 2 — Three 100% Parallel, Disjoint File Tracks (`Track A || Track B || Track C`):**
   - **Track A (Gemini API Prompt Compiler):** Owns `platodoom/gemini_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/character_swap.py`. Zero file overlap with Tracks B or C.
   - **Track B (Dedicated Warm `{FIFO Batch Notebook}`s):** Owns `notebooks/MiniMax_H3_Episode_Batch.ipynb` and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`. Zero file overlap with Tracks A or C.
   - **Track C (Colab Batch Stager & Receipt-First Selenium Runner):** Owns `platodoom/films_colab.py` (appending batch functions without touching direct-run functions). Zero file overlap with Tracks A or B.

3. **Wave 3 — Two Parallel Control-Plane Tracks (`Track D || Track E`):**
   - **Track D (SSH Server Mac Cron Orchestrator & CLI):** Depends on Wave 2 (`Track A` + `Track B` + `Track C`). Owns `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, and `platodoom/cli.py`.
   - **Track E (`platodoom films` Studio API & Live Batch Queue UI):** Depends on `T1.2` + `Track C`. Owns `platodoom/films.py`. Zero file overlap with Track D.

4. **Wave 4 — Hermetic Bundle Registration & Live End-to-End Verification (`T4.1 -> T4.2`):**
   - **T4.1:** Updates `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `package.json` (`"files"`), verifying `compute_bundle_digest()`, `<= 500 ms` `films.py`/`cli.py` cold boot, and `_assert_notebook_has_no_hardcoded_secrets` across all 6 tracked `.ipynb` files.
   - **T4.2:** Executes full live runtime verification against real GCS, real Gemini API compilation (zero `agy` / zero `craft-lookup`), real cron lock/noop/conditional launch, and live Google Colab Pro+ GPU sessions verifying all 5 acceptance gates in Spec 004 §8 (`{errors}` = zero).

---

### 3.3 Runtime Execution DAG (Per Cron / Manual Batch Run)

At runtime, a batch execution follows a strict hybrid sequential/parallel DAG:

1. **Stage R1 (Sequential — `< 5 ms`):** Acquire exclusive `fcntl.flock` on SSH Server Mac (`batch_orchestrator.py`). Exit cleanly if already active.
2. **Stage R2 (Sequential across `PENDING_COMPILE` jobs — `<= 15 s` target / `<= 45 s` cap per job):** Sweep `PENDING_COMPILE` website submissions through Gemini API (`gemini_compiler.py`), validating manifests & GCS assets and transitioning valid jobs to `QUEUED`. Fail-fast on `401`/`402`/`403` without aborting Stage R3.
3. **Stage R3 (Parallel 2-GET Pre-Check — `<= 3 s`):** Concurrently list `queue/episodes/` and `queue/swap/` covering metadata (`inspect_queues_demand`). If both have `0` eligible jobs, log clean no-op and terminate (`0` GPU compute units).
4. **Stage R4 (Conditionally Parallel across Queue Kinds, Strictly Sequential FIFO within Each Queue):**
   - Launch `MiniMax_H3_Episode_Batch.ipynb` (iff `episodes.eligible_gpu_count > 0`) and/or `MiniMax_H3_Character_Swap_Batch.ipynb` (iff `swap.eligible_gpu_count > 0`), running **in parallel** when `colab.max_concurrent_sessions >= 2` (using isolated browser profiles `films_batch_episodes` and `films_batch_swap`) or **sequentially** when `colab.max_concurrent_sessions == 1`.
   - Inside each warm Colab session:
     - **Warm Setup (1x Sequential):** GPU VRAM check -> ComfyUI + model download -> persistent ComfyUI server boot.
     - **Per-Job Loop (Sequential FIFO by `queued_at`):** Atomic OCC claim (`||` background `60 s` lease heartbeat thread) -> parallel GCS asset download -> sequential clip/window GPU rendering with immediate per-clip GCS checkpointing -> FFmpeg assembly + optional 3.0s CRT watermark + `{Web Delivery Packaging}` + atomic `feeds/catalog.json` CAS update -> job `COMPLETED` + local NVMe scratch purge.
     - **Teardown (Sequential — `<= 30 s`):** Emit `PLATODOOM_BATCH_RECEIPT_JSON` -> `runtime.unassign()` -> Selenium verifies receipt, records structured run log, and quits WebDriver.


## Planning Artifact: `storage-architecture.md`
# Storage Engine, Concurrency Control & ACID Consistency Architecture — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Authoring Role:** `storage-planner`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Governing Specs:** `wayfinder/20261204T232705-789-ylm1/refined-specification.md` (Spec 004), `functional_specification_003.md` (Spec 003), `wayfinder/20261204T232705-789-ylm1/codebase-map.md`

---

## 1. Executive Summary & Core Storage Thesis

This architecture defines the persistence layer, concurrency control, isolation boundaries, and crash-recovery mechanics for **PLATODOOM // FILMS** automated FIFO Google Colab batch rendering across three physically disconnected execution environments:
1. **`platodoom films` Operator Workstation** (local Studio HTTP server + UI)
2. **SSH Server Mac** (public website backend, Gemini API prompt compiler, and cron orchestrator)
3. **Google Colab Pro+ Workers** (ephemeral L4/A100/H100 GPU VMs executing `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`)

**Core Storage Thesis:**  
Use **Sharded Object-Per-Job State in GCS** (`gs://<bucket>/queue/{episodes,swap}/<batch_job_id>.json`) augmented with **Inline GCS Custom Object Metadata (`metadata`) as a Covering Index**, **Single-Object Optimistic Concurrency Control (`ifGenerationMatch` CAS + Fencing Tokens)**, **Strict Topological Multi-Object Commit Ordering**, **POSIX `fcntl.flock` Mutual Exclusion on the SSH Server Mac**, and **Bounded Per-Job NVMe Scratch Hygiene on Colab**.

**Direct-Run Isolation Invariant:**  
The three `{Direct Studio Notebook}` workflows (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) NEVER read from or write to `queue/`. They share only `{GCS Single Source of Truth}` (`refs/`, `channels/`, `studio_assets/`, and `feeds/catalog.json`), preserving zero-queue-wait direct execution while sharing CAS-safe catalog projection.

---

## 2. Storage Engine Physics, Substrate Selection & Access Patterns

### 2.1 Substrate Evaluation: Why B+Trees, LSM-Trees, and Single-Blob Queues Fail Here

Because the SSH Server Mac, Studio workstations, and ephemeral Colab VMs share **zero common POSIX filesystem or persistent block volume**, the authoritative queue state MUST live in `{GCS Single Source of Truth}` (`gs://<bucket>/`). Evaluating candidate data structures against GCS network physics (`~80–250 ms` per HTTPS RTT from Mac; `~30–80 ms` inside GCP Colab):

| Candidate Engine / Layout | Write Amplification | Read Amplification (Queue Check) | Multi-Writer Contention | Crash Safety | Verdict |
|---|---|---|---|---|---|
| **Embedded B+Tree (SQLite) synced via GCS** | **Severe (`O(DB_bytes)`):** Updating a 200 B heartbeat requires uploading the entire `.db` binary blob. | **Severe:** Cold node must download full `.db` before querying 1 row. | **Catastrophic:** No concurrent multi-writer page locking over HTTP; full-file CAS aborts on any parallel write. | **Unsafe:** Colab preemption mid-upload or WAL mismatch risks split-brain / corrupt pages. | **REJECTED** |
| **Embedded LSM-Tree (RocksDB/LevelDB) synced via GCS** | **High:** SSTable compaction rewrites immutable files across GCS. | **High:** Manifest + SSTable fetches over HTTPS. | **Unsupported:** Single-writer engine; multi-host SSTable numbering collides. | **Unsafe** across disconnected hosts. | **REJECTED** |
| **Single Monolithic GCS Queue JSON (`queue/<kind>/index.json`)** | **High (`O(N)`):** Every 60 s heartbeat, enqueue, claim, or cancel rewrites all `N` jobs. | **Moderate (`O(N)`):** 1 GET, but payload grows unboundedly with history. | **Severe (`O(W)` hot-spot):** Worker heartbeats every `<= 60 s` cause `HTTP 412` aborts on website submissions and Studio UI cancellations. | **Safe** per object, but fails under `MAX_CAS_RETRIES = 5` during bursts. | **REJECTED** |
| **Sharded Object-Per-Job (`queue/<kind>/<batch_job_id>.json`) + Covering GCS Metadata + `archive/` Partition** | **`O(1)` (`~1.5–4 KiB` per job state transition)** | **`O(hot_set)` metadata-only:** `1` `list_objects(..., delimiter="/")` HTTP GET per queue (`~150 ms`), **0 `get_json` reads** to check emptiness/depths/profiles. | **`O(1)` isolated:** Heartbeat on Job A NEVER contends with Enqueue of Job B or Cancel of Job C. Contention exists *only* at the head job during simultaneous worker claim. | **Atomic per job** via GCS linearizable `ifGenerationMatch`. | **SELECTED** |

### 2.2 GCS Key-Prefix Partitioning & Covering Metadata Index Physics

GCS stores object keys in a globally consistent, lexicographically sorted metadata B-tree/Spanner-backed namespace exposed via `GET /storage/v1/b/<bucket>/o`. Calling `FilmsGCSStore.list_objects(prefix, delimiter="/", max_results=1000)` returns up to `1,000` object metadata entries in **a single HTTPS roundtrip**, including each object's `generation` and user-defined `metadata` dictionary (`_format_object_meta`, `platodoom/gcs_storage.py:939-964`).

To satisfy the **`<= 3 s` Conditional Queue Pre-Check budget** even after months of accumulation (`> 1,000` historical jobs), we combine **two physical optimizations**:

1. **Hot/Cold Prefix Partitioning (`delimiter="/"` Boundary):**
   - **Hot Partition:** `queue/episodes/<batch_job_id>.json` and `queue/swap/<batch_job_id>.json`. Contains all active jobs (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`), all `FAILED` jobs awaiting retry/inspection, and recent terminal jobs (`COMPLETED`/`CANCELLED`).
   - **Cold Archive Partition:** `queue/episodes/archive/<YYYY-MM>/<batch_job_id>.json` and `queue/swap/archive/<YYYY-MM>/<batch_job_id>.json`.
   - When callers pass `delimiter="/"` to `list_objects("queue/episodes/", delimiter="/")`, GCS stops traversal at the `archive/` virtual directory (`prefixes: ["queue/episodes/archive/"]`) and returns **only** top-level hot objects. Historical volume adds **0 bytes and 0 ms** to the cron pre-check and worker claim scan.
   - **Lazy Compaction Policy:** Periodically (e.g., at the end of a cron orchestrator run or Studio maintenance sweep, never on the hot claim path), terminal `COMPLETED` and `CANCELLED` jobs older than `ARCHIVE_RETENTION_DAYS = 30` (or whenever hot terminal count exceeds `500`) are copied idempotently (`ifGenerationMatch=0`, ignoring `412` if already copied) to `archive/<YYYY-MM>/` and then deleted from the hot prefix. `FAILED` jobs are **never** auto-archived while awaiting operator triage unless explicitly dismissed or older than `90` days.

2. **GCS Custom Object Metadata as a Covering Index (Zero `get_json` Pre-Checks):**
   - If a naive pre-check listed `N = 50` hot jobs and fetched `get_json()` sequentially on each (`50 * ~120 ms = 6.0 s`), it would **violate the `<= 3 s` pre-check budget**.
   - Instead, every write to a queue job atomically embeds a compact (`< 350 B`, well under GCS's `8 KiB` custom metadata cap) `metadata` dictionary inside the multipart upload:
     - `bj_state`, `bj_queued_at`, `bj_lease_exp`, `bj_source`, `bj_channel`, `bj_profile`, `bj_attempt`, `bj_target`, `bj_exec_mode`.
   - **Resulting Physical Cost:**
     - **Cron / Manual Empty-Queue Pre-Check:** `2` `list_objects(..., delimiter="/")` calls (`queue/episodes/` and `queue/swap/`) = **`~200–500 ms` total** (`<= 300 ms` in parallel), **`0` `get_json` reads**, **`0` GPU compute units**.
     - **Warm Worker Profile Pre-Scan:** Before downloading optional LoRAs (`turbo_8step` or `swap_turbo_8step`), the batch notebook inspects `bj_profile` across eligible `QUEUED` jobs directly from `list_objects` metadata—avoiding unnecessary gigabyte weight downloads when only `30step` jobs are queued.
     - **Fallback Rule:** If a manually crafted object lacks `metadata["bj_state"]`, fall back to `get_json()` for that specific object only so correctness never breaks.

### 2.3 Workload & Access Pattern Matrix

| Operation | Frequency | Payload Size | GCS Roundtrips | Contention Profile | Latency Budget |
|---|---|---|---|---|---|
| **Conditional Queue Pre-Check** (Cron & `"Run Batch"`) | Per cron tick / manual click | `~5–200 KiB` list response | `2` (`list_objects` w/ `delimiter="/"`) | Zero (read-only) | `<= 3 s` (actual `~0.2–0.6 s`) |
| **Studio Enqueue** (`platodoom films`) | Interactive (`1..10`/hr) | `~2–4 KiB` job + existing manifest | `1` `head_object` + `1` `put_json(gen=0)` | Zero (unique `batch_job_id`) | `<= 1.5 s` |
| **Website Submit -> `PENDING_COMPILE`** (Spec 005) | Bursty (`0..50`/hr) | `~2–4 KiB` job JSON | `1` `put_json(gen=0)` | Zero (unique `batch_job_id`) | `<= 1.0 s` |
| **Gemini Compile Sweep** (`PENDING_COMPILE -> QUEUED`) | Per submit + cron pre-sweep | `~5–30 KiB` manifest + `~3 KiB` job | `1` manifest `put_json` + `N` asset `head` + `1` job CAS | Low (Mac `flock` + CAS) | `<= 15 s` target (`<= 45 s` cap) |
| **Atomic Worker Claim** | Once per job per worker | `~3 KiB` read + `~3 KiB` CAS write | `1` `list` + `1` `get_json` + `1` `put_json(gen=G)` | Low–Med (parallel workers race head only) | `<= 500 ms` (actual `~140 ms` in GCP) |
| **Lease Heartbeat & Progress** | Every `<= 60 s` while active | `~3 KiB` CAS write | `1` `get_json` + `1` `put_json(gen=G)` | Zero (fenced by `lease_token`) | `<= 300 ms` |
| **Per-Clip Checkpoint** | Once per `~8–9 min` clip | `5–10 MiB` MP4 (GCP-internal) | `1` resumable/multipart MP4 + `1` job CAS | Zero | `<= 5 s` |
| **Catalog Projection (`feeds/catalog.json`)** | Once per completed video | `~10–256 KiB` catalog JSON | `1` `video_meta` CAS + `1` `catalog` CAS | Low (Direct + 2 Batch workers max) | `<= 2 s` |
| **Studio UI Queue Panel Poll (`list_batch_jobs`)** | Every `5–10 s` when panel open | `~5–200 KiB` list response | `2` `list_objects` (`get_json` only on newly changed `generation`s via ETag/gen cache!) | Zero (read-only) | `<= 1.5 s` |

> **Studio UI Caching Note (`list_batch_jobs`):** To prevent Studio UI polling from doing `N` `get_json()` calls every 5 seconds when jobs are unchanged, `platodoom/batch_queue.py` (or `FilmsGCSStore`) should maintain an in-memory `(object_path, generation) -> parsed_doc` LRU cache (`max_entries=1000`). If `item["generation"]` matches the cached generation, zero `get_json()` network roundtrips occur!

---

## 3. Canonical GCS Namespace & Job Record Schema

### 3.1 GCS Path Hierarchy

```text
gs://<bucket>/
  channels/<channel_id>/
    episodes/<episode_id>/
      episode.json                          # Compiled Ref2VA manifest (immutable once QUEUED)
      clip_01.mp4 ... clip_NN.mp4           # Per-clip crash-resume checkpoints (unwatermarked)
      master_<episode_id>.mp4               # Archival assembled master
      master_<episode_id>_watermarked.mp4   # Optional 3.0s CRT watermark sibling
      web_<episode_id>.mp4                  # Faststart web proxy
      poster_<episode_id>.jpg               # Non-black thumbnail
      video_meta.json                       # Canonical video metadata (CAS)
    jobs/<job_id>/
      swap_job.json                         # Compiled Swap manifest (immutable once QUEUED)
      sam_mask_preview_<job_id>.mp4         # SAM 3.1 tracking preview
      swap_<job_id>.mp4                     # Archival swap output
      swap_<job_id>_watermarked.mp4         # Optional 3.0s CRT watermark sibling
      web_<job_id>.mp4                      # Faststart web proxy
      poster_<job_id>.jpg                   # Non-black thumbnail
      run_receipt.json                      # Execution & adapter/SHA-256 telemetry
      video_meta.json                       # Canonical video metadata (CAS)
  feeds/
    catalog.json                            # Public feed catalog index (CAS, <= 5 retries)
  submissions/
    <submission_id>/...                     # Spec 005 raw uploaded inputs prior to compile
  queue/
    episodes/
      <batch_job_id>.json                   # Hot Episode/Custom-Scene FIFO job state
      archive/<YYYY-MM>/<batch_job_id>.json # Cold compacted terminal jobs (> 30d)
    swap/
      <batch_job_id>.json                   # Hot Character-Swap FIFO job state
      archive/<YYYY-MM>/<batch_job_id>.json # Cold compacted terminal jobs (> 30d)
```

### 3.2 `BatchJobRecord` JSON Schema (`schema_version: 1`)

Every object under `queue/{episodes,swap}/<batch_job_id>.json` conforms strictly to:

```json
{
  "schema_version": 1,
  "batch_job_id": "bj_20261204T232705Z_a1b2c3d4",
  "queue_kind": "episodes",
  "source": "website",
  "state": "QUEUED",
  "channel_id": "knightcore",
  "target_id": "ep_20261204_232705_a1b2",
  "manifest_object_path": "channels/knightcore/episodes/ep_20261204_232705_a1b2/episode.json",
  "submission_object_path": "submissions/sub_a1b2c3d4/submission.json",
  "render_profile": "realism_30step",
  "aspect_ratio": "9:16",
  "clip_count": 1,
  "execution_mode": "full_episode",
  "watermark_enabled": true,
  "created_at": "2026-12-04T23:27:05.123456Z",
  "queued_at": "2026-12-04T23:27:14.456789Z",
  "started_at": null,
  "completed_at": null,
  "updated_at": "2026-12-04T23:27:14.456789Z",
  "attempt": 0,
  "max_transient_retries": 2,
  "worker_id": null,
  "lease_token": null,
  "claimed_at": null,
  "heartbeat_at": null,
  "lease_expires_at": null,
  "cancel_requested": false,
  "progress": {
    "stage": "QUEUED",
    "completed_clips": 0,
    "total_clips": 1,
    "current_clip": 0,
    "detail": "Compiled via Gemini API and verified in GCS."
  },
  "compile_input": null,
  "last_error": null,
  "outputs": null
}
```

**Schema Invariants:**
1. **Timestamp Precision & Monotonic FIFO Tie-Breaker:** `queued_at` MUST be formatted as fixed-width UTC ISO-8601 with microsecond precision (`YYYY-MM-DDTHH:MM:SS.ffffffZ`, e.g., `datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")`), ensuring lexicographical string sorting equals chronological UTC ordering. Ties are broken deterministically by `(queued_at ASC, batch_job_id ASC)`.
2. **`batch_job_id` Uniqueness & Slug Safety:** Matches `^[a-z0-9][a-z0-9_-]{3,79}$` (e.g., `bj_<YYYYMMDDTHHMMSSZ>_<8-hex-random>`), safe for GCS object names and local NVMe scratch directories.
3. **Immutable Manifest Pointer Once `QUEUED`:** The full `episode.json` / `swap_job.json` stays at its canonical `channels/<cid>/...` location (preserving Spec 003 asset/manifest layout and direct-notebook compatibility). The queue record stores only lightweight execution hints (`render_profile`, `aspect_ratio`, `clip_count`, `execution_mode`, `watermark_enabled`) and `manifest_object_path`.
4. **`compile_input` Staging:** Populated ONLY while `source == "website"` and `state == "PENDING_COMPILE"` (holds user scenario/preset, selected channel, requested `aspect_ratio`, attached `refs/` paths, or swap `source_video` + `character_image` + `sam_target_description`). Cleared (`null`) or retained purely as an audit summary once compiled into `manifest_object_path`.
5. **`attempt` Semantics:** Integer in `[0, 3]` (`0` = never claimed; `1` = initial execution; `2` = automatic retry #1; `3` = automatic retry #2). Matches Spec 004 Section 2.3: *"up to `2` automatic retries (`3` total attempts) before transitioning to `FAILED`"*.

### 3.3 Covering GCS Custom Object Metadata Contract

Every `put_json` / `cas_update_json` write to `queue/{episodes,swap}/<batch_job_id>.json` MUST atomically attach the following GCS custom `metadata` keys (`all string values`, `<= 350 B` total):

| Metadata Key | Source Field | Purpose in `list_objects` Scans |
|---|---|---|
| `bj_schema` | `"1"` | Identifies valid batch job record |
| `bj_id` | `batch_job_id` | Tie-break sort key |
| `bj_state` | `state` | Filter `QUEUED` / active / terminal without `get_json` |
| `bj_queued_at` | `queued_at` or `""` | Exact FIFO ascending sort key |
| `bj_lease_exp` | `lease_expires_at` or `""` | Detect stale-lease reclamation without `get_json` |
| `bj_source` | `source` | Studio UI badge (`studio` / `website`) |
| `bj_channel` | `channel_id` | UI filtering & summary |
| `bj_profile` | `render_profile` | Warm notebook conditional LoRA preload check |
| `bj_attempt` | `str(attempt)` | Track retry count in list view |
| `bj_target` | `target_id` | Links directly to `episode_id` or `job_id` |

**Required `FilmsGCSStore` Enhancement (`platodoom/gcs_storage.py`):**  
`put_json` and `cas_update_json` currently do not forward `custom_metadata` to `put_bytes` (even though `put_bytes` and `_upload_multipart_bytes` already support `custom_metadata` at `platodoom/gcs_storage.py:1656,1867`). Extending `put_json` and `cas_update_json` with an optional backward-compatible `custom_metadata` parameter (dict or callable `(next_doc) -> Mapping[str, str]`) guarantees that the JSON payload and covering metadata update in **one atomic GCS multipart commit**.

---

## 4. Deterministic Job State Machine & Transitions

### 4.1 Valid State Transitions

| From State | To State | Trigger / Actor | Guards & Side Effects |
|---|---|---|---|
| *(absent)* | `PENDING_COMPILE` | Website submit (Spec 005) | `ifGenerationMatch=0`. `queued_at = null`, `attempt = 0`. |
| *(absent)* | `QUEUED` | Studio enqueue (`platodoom films`) | Pre-validates manifest + `validate_*_assets_on_gcs`. `ifGenerationMatch=0`. Sets `queued_at = now_utc()`, `attempt = 0`. |
| `PENDING_COMPILE` | `QUEUED` | SSH Mac Gemini Compiler | Validates compiled manifest + GCS assets, writes `manifest_object_path`, sets `queued_at = now_utc()`, `last_error = null`. |
| `PENDING_COMPILE` | `FAILED` | SSH Mac Gemini Compiler | **Only** on structural/validation submission errors (corrupt upload, missing ref, >15.0s swap video). Fatal Gemini `401/402/403` leaves `state = PENDING_COMPILE` with `last_error` populated and aborts the compile sweep so `QUEUED` jobs are unblocked. |
| `PENDING_COMPILE` \| `QUEUED` | `CANCELLED` | Operator Cancel (`platodoom films`) | Immediate CAS transition; sets `completed_at = now_utc()`, `cancel_requested = true`. |
| `QUEUED` | `CLAIMED` | Batch Colab Worker | CAS claim at FIFO head. Sets `worker_id`, fresh `lease_token`, `claimed_at = now_utc()`, `heartbeat_at = now_utc()`, `lease_expires_at = now + 900s`, `attempt += 1`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `CLAIMED` | Batch Colab Worker (Lease Reclaim) | Allowed **only** if `lease_expires_at < now_utc()` AND `attempt < 1 + max_transient_retries` (`< 3`). **Preserves original `queued_at`** so reclaimed job stays at FIFO head! Generates new `lease_token` & `worker_id`, `attempt += 1`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `FAILED` | Batch Colab Worker (Reclaim Exhausted) | When `lease_expires_at < now_utc()` AND `attempt >= 3`: CAS transitions to `FAILED` (`error_code="LEASE_RETRIES_EXHAUSTED"`), releasing head of queue so subsequent jobs proceed. |
| `CLAIMED` | `RENDERING` | Active Fenced Worker | Requires `lease_token` match. Sets `started_at` (if null), renews `heartbeat_at` + `lease_expires_at`. |
| `RENDERING` | `RENDERING` | Active Fenced Worker | Heartbeat (`<= 60 s`) or clip checkpoint progress update. Requires `lease_token` match. |
| `RENDERING` | `POST_PROCESSING` | Active Fenced Worker | All clips verified / SAM + H3 Relay done. Requires `lease_token` match; renews lease. |
| `POST_PROCESSING` | `COMPLETED` | Active Fenced Worker | Executed **only after** `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json` commit succeed. Requires `lease_token` match and `cancel_requested == false`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `QUEUED` | Active Fenced Worker (Transient Error) | On transient error when `attempt < 3`: **preserves `queued_at`** (retains FIFO priority), clears `worker_id`/`lease_token`/`lease_expires_at`, records `last_error`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `FAILED` | Active Fenced Worker | On structural/permanent error (Attempt 1) OR transient error when `attempt >= 3`. Clears lease fields, records `last_error`, cleans NVMe scratch, worker advances to next FIFO job. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `CANCELLED` | Operator Cancel (`platodoom films`) | Sets `cancel_requested = true`, `state = CANCELLED`, `completed_at = now_utc()`. Active worker detects on next heartbeat/pre-publish check, aborts before `feeds/catalog.json` write, cleans scratch, advances to next job. |
| `FAILED` | `QUEUED` | Operator Retry (`platodoom films`) | Resets `attempt = 0`, clears `last_error`/`worker_id`/`lease_token`/`lease_expires_at`, sets fresh `queued_at = now_utc()` (re-enqueues cleanly at tail). |

---

## 5. Concurrency Control Protocols

### 5.1 Protocol Selection: Single-Object OCC (`ifGenerationMatch`) + Fencing Tokens + Local `flock`

Pessimistic 2PL (distributed lock service) is rejected because it adds external lock infrastructure (Redis/Spanner/Firestore) outside `{GCS Single Source of Truth}` and fails poorly under Colab disconnects. Instead, we layer three deterministic protocols:

1. **GCS Object-Level Optimistic Concurrency Control (`ifGenerationMatch`):**
   - Creation uses `ifGenerationMatch=0` (strictly fail-if-exists, `412` on collision).
   - Mutation uses `FilmsGCSStore.cas_update_json` (`get_json` -> pure state-machine validation -> `put_json(..., if_generation_match=gen)`).
   - Bounded retry on `412`: `MAX_CAS_RETRIES = 5` (`6` total attempts) with truncated exponential backoff `min(1.6, 0.1 * 2^attempt) + jitter(0, 0.05)` (`platodoom/gcs_storage.py:1985-1988`).

2. **Strict FIFO Claim Algorithm (`<= 500 ms` Budget):**
   - Step 1: Call `list_objects(f"queue/{kind}/", delimiter="/")` (`~40–80 ms` inside GCP Colab).
   - Step 2: Filter items locally using covering metadata (`bj_state`, `bj_lease_exp`, `bj_queued_at`):
     - Eligible if `bj_state == "QUEUED"` OR (`bj_state in {"CLAIMED", "RENDERING", "POST_PROCESSING"}` AND `bj_lease_exp < now_utc()`).
     - (If any item lacks `bj_state`, perform targeted `get_json` on that item.)
   - Step 3: Sort eligible candidates by `(bj_queued_at ASC, bj_id ASC)`.
   - Step 4: Loop through sorted candidates (only reading `get_json` for the head candidate):
     - Read `(doc, gen) = gcs.get_json(obj_path)`.
     - Re-verify eligibility against authoritative `doc` (guards against stale list snapshot): skip if `cancel_requested` or terminal or valid active lease.
     - If stale-lease candidate has `doc["attempt"] >= 1 + doc["max_transient_retries"]` (`>= 3`), perform CAS transition to `FAILED` (`LEASE_RETRIES_EXHAUSTED`) and continue to next candidate.
     - Otherwise construct `CLAIMED` document with `worker_id`, fresh `lease_token = uuid4().hex`, `attempt = int(doc["attempt"]) + 1`, `lease_expires_at = now + 900s`, and call `put_json(obj_path, next_doc, if_generation_match=gen, custom_metadata=...)`.
     - If `put_json` raises `412 PRECONDITION_FAILED` (another worker claimed or operator cancelled concurrently), immediately advance to the next candidate in the sorted list (`0` duplicate claims).
   - **Total Claim Cost:** `1 list + 1 get + 1 put` = **`~140 ms` inside Colab**, well inside `<= 500 ms`.

3. **Fencing Tokens (`lease_token`) Against Zombie Workers:**
   - Every active worker holds an ephemeral `lease_token` generated at `CLAIMED` time and stored in the job record.
   - **Invariant:** Every heartbeat, progress update, failure transition, and pre-publication gate executes a CAS check asserting `current_doc["lease_token"] == my_lease_token` and `not current_doc["cancel_requested"]` and `current_doc["state"] not in {"CANCELLED", "COMPLETED", "FAILED"}`.
   - If a stalled/preempted Worker A wakes up after Worker B reclaimed the job (`lease_token` changed), Worker A fails its local fencing check immediately (`LEASE_LOST_TO_NEWER_WORKER`), aborts local work, cleans scratch, and exits or moves on—**guaranteeing Worker A can never overwrite Worker B's progress or publish a duplicate entry to `feeds/catalog.json`**.

4. **SSH Server Mac Mutual Exclusion (`fcntl.flock`):**
   - **Orchestrator Lock (`~/.platodoom/run/batch_orchestrator.lock`):** Cron ticks acquire `fcntl.flock(fd, LOCK_EX | LOCK_NB)`. If already held (`BlockingIOError`), the overlapping cron tick logs `"ORCHESTRATOR_LOCK_BUSY"` and exits cleanly in `< 50 ms` without launching duplicate Selenium/Brave sessions.
   - **Session Cap Ledger (`~/.platodoom/run/batch_sessions.json`):** Updated atomically (`0o600`, temp file + `fsync` + `os.replace`) while holding `orchestrator.lock`, tracking active PIDs and queue kinds so launches never exceed `colab.max_concurrent_sessions` (default `3`, configurable down to `1`).
   - **Per-Job Compile Lock (`~/.platodoom/run/compile_<batch_job_id>.lock`):** Both immediate website-submission compilation and the cron compile sweep run on the SSH Server Mac. Acquiring `LOCK_EX | LOCK_NB` per `batch_job_id` prevents two local processes from issuing redundant Gemini API calls for the same `PENDING_COMPILE` job, while GCS `ifGenerationMatch` remains the authoritative commit guard.

---

## 6. Isolation Levels & Anomaly Prevention

### 6.1 Isolation Guarantees

- **Single-Object Isolation:** **Strict Linearizability (External Consistency)**. GCS guarantees strong global read-after-write, read-after-metadata-update, read-after-delete, and read-after-list consistency. Combined with `ifGenerationMatch`, every single-object CAS transition is strictly serializable.
- **Multi-Object Isolation (Manifest <-> Queue Job <-> Clips <-> `video_meta.json` <-> `feeds/catalog.json`):**  
  GCS lacks multi-object atomic transactions (`BEGIN/COMMIT` across keys). Rather than simulating expensive distributed 2PC locks, we enforce **Causal Topological Commit Ordering + Idempotent Artifacts**:
  1. **Enqueue Topological Order:** Media Refs (`refs/`, `channels/`) $\rightarrow$ Manifest (`episode.json` / `swap_job.json`) $\rightarrow$ Asset `head_object` verification $\rightarrow$ Queue Job (`QUEUED`, `ifGenerationMatch=0`).
  2. **Clip Checkpoint Order:** Local `ffprobe` validation $\rightarrow$ `clip_XX.mp4` upload $\rightarrow$ Fenced CAS update of `progress.completed_clips`.
  3. **Publication Topological Order:** Archival master + optional watermark + `sam_mask_preview` + `run_receipt.json` $\rightarrow$ **Fenced Cancellation Check** (`lease_token` match & `cancel_requested == false`) $\rightarrow$ `{Web Delivery Packaging}` (`web_*.mp4` $\rightarrow$ `poster_*.jpg` $\rightarrow$ `video_meta.json` CAS $\rightarrow$ `feeds/catalog.json` CAS) $\rightarrow$ Fenced Queue Job CAS (`POST_PROCESSING -> COMPLETED`).

**Justification of Multi-Object Relaxation:**  
Read-only consumers (`{Public TikTok-Style Website}` reading `feeds/catalog.json`, workers reading `QUEUED` jobs) **never** observe dangling pointers or half-written media because every referenced artifact is committed and verified *before* its parent index (`queue/<kind>/<id>.json` or `feeds/catalog.json`) points to it. If a crash occurs between `feeds/catalog.json` projection and marking the queue job `COMPLETED`, lease reclamation re-runs `package_rendered_video_for_web`, which is **idempotent** by `(channel_id, video_id, video_kind)` (preserving `hidden`/`custom_tags` and deduplicating catalog entries via `cas_update_json`).

### 6.2 Anomaly Prevention Matrix

| Classic Anomaly | Concrete Manifestation in Batch System | Exact Prevention Mechanism |
|---|---|---|
| **Dirty Read** | Worker claims a `PENDING_COMPILE` job before Gemini finishes, or website reads `feeds/catalog.json` before `web_*.mp4` / `poster_*.jpg` exist. | State filter (`QUEUED` only) + Enqueue & Publication Topological Commit Order (`package_rendered_video_for_web` uploads media blobs *before* `video_meta.json` and `feeds/catalog.json`). |
| **Lost Update** | (a) Two Colab workers + Direct Studio finish concurrently and overwrite each other in `feeds/catalog.json`.<br>(b) Heartbeat overwrites operator `CANCELLED` flag. | (a) `cas_update_json` with `ifGenerationMatch` (`MAX_CAS_RETRIES = 5`) on `feeds/catalog.json`.<br>(b) Heartbeat uses `cas_update_json` preserving `cancel_requested` / rejecting update if `state == "CANCELLED"`. |
| **Phantom Read** | `list_objects` returns a job as `QUEUED`, but another worker claims it or operator cancels it 50 ms later before `get_json`. | Claim protocol re-reads authoritative `doc, gen` and commits via `ifGenerationMatch=gen`; `412` aborts cleanly and moves to the next candidate. |
| **Write Skew** | (a) Two cron ticks inspect non-empty queues concurrently and each launch Colab, exceeding `colab.max_concurrent_sessions`.<br>(b) Stalled Worker A and Reclaiming Worker B both finish and publish. | (a) SSH Mac `fcntl.flock(LOCK_EX \| LOCK_NB)` serializes orchestrator ticks + `batch_sessions.json` tracks live sessions.<br>(b) Monotonic `lease_token` fencing checked in CAS before every write and pre-publication gate. |

---

## 7. Durability, Crash Recovery, Lease Physics & Local Disk Hygiene

### 7.1 Lease Heartbeat & Stale-Reclamation Physics

- **`HEARTBEAT_INTERVAL_SEC = 60` (`<= 60 s` budget):**  
  - **CRITICAL IMPLEMENTATION CONSTRAINT:** ComfyUI `/history` polling for a single 30-step MiniMax-H3 clip runs **`~480–540 s` (`~8–9 min`)**. A naive synchronous loop that only heartbeats between clips would trigger stale-lease reclamation mid-clip!
  - Therefore, heartbeat renewal MUST run inside a **lightweight background thread (or inside the ComfyUI 5–10 s polling loop)** every `<= 60 s`, renewing `heartbeat_at = now_utc()` and `lease_expires_at = now_utc() + 900 s` via fenced CAS.
- **`STALE_LEASE_SEC = 900` (`15 min`, matching `<= 15 min` budget):**
  - Provides `15x` tolerance over the `60 s` heartbeat interval to absorb transient Colab CPU/network stalls without false preemption, while guaranteeing crashed/preempted Colab sessions are reclaimed within `<= 15 min`.

### 7.2 Per-Clip Checkpointing & Crash-Resume WAL Semantics

For `MiniMax_H3_Episode_Batch.ipynb`, GCS object `channels/<cid>/episodes/<ep_id>/clip_XX.mp4` acts as the **durable write-ahead checkpoint** (identical path layout to `MiniMax_H3_Episode_Engine.ipynb`):
1. Before rendering `clip_i` (`1..clip_count`), worker checks `head_object(f"channels/{cid}/episodes/{ep_id}/clip_{i:02d}.mp4")`.
2. If present in GCS, worker downloads it to local NVMe scratch and runs local `ffprobe` integrity verification (`duration >= 1.5 s`, valid video stream). If valid, **skips rendering `clip_i`**.
3. If absent or corrupt locally, worker renders `clip_i`, validates with `ffprobe`, uploads `clip_{i:02d}.mp4` (`conflict_policy="replace"`—safe because `lease_token` guarantees single active writer), and updates `progress.completed_clips` via fenced CAS.
4. Because `clip_XX.mp4` is uploaded **before** `progress.completed_clips` is updated, a crash between upload and job CAS still resumes cleanly from `clip_{i+1}` (verified via GCS `head_object` + `ffprobe`).

### 7.3 Error Classification & Fail-Fast Boundaries

| Failure Class | Examples | State Transition & Retry Behavior |
|---|---|---|
| **Structural / Validation (Permanent)** | Missing referenced GCS asset (`404`), `SAM_TARGET_NOT_FOUND` (zero-mask across frames), `LORA_SHA256_MISMATCH`, forbidden `r34l1sm` LoRA/token, corrupt source video, invalid manifest schema | **Immediate `FAILED` on Attempt 1** (`retryable=false`). Releases lease, cleans NVMe scratch, advances immediately to next FIFO job (poison job never stalls queue). |
| **Transient Runtime / Infra** | Colab VM disconnect / stale lease expiration, GCS `429`/`5xx`/network timeout, transient ComfyUI socket failure, transient Gemini `429`/`503` | Up to **`2` automatic retries (`attempt < 3`)**. Preserves original `queued_at` (stays at FIFO head for crash-resume). On `attempt >= 3`, transitions to `FAILED`. |
| **Gemini Auth / Billing Fatal (`401`/`402`/`403`)** | Invalid/revoked Gemini API key or billing disabled during SSH Mac compile sweep | **Fail-fast circuit breaker:** Immediately halts remaining Gemini calls in that sweep, writes diagnostic `last_error` (`GEMINI_AUTH_FAILED` / `GEMINI_BILLING_REQUIRED`) onto the affected `PENDING_COMPILE` job(s) (preserving `state="PENDING_COMPILE"` so fixing credentials auto-recovers without manual retry), logs fatal error, and **proceeds to Step 2 Queue Inspection** so existing `QUEUED` jobs still run. |

### 7.4 Local Durability & Hygiene (SSH Server Mac & Colab NVMe)

- **SSH Server Mac (`~/.platodoom/`):**
  - Staged notebooks (`0o600`, verified secret-free via `_assert_notebook_has_no_hardcoded_secrets`), `batch_sessions.json`, and lockfiles write via `tempfile` in same directory $\rightarrow$ `os.chmod(0o600)` $\rightarrow$ `os.fsync(fd)` $\rightarrow$ `os.replace()` $\rightarrow$ parent directory `fsync`.
  - Structured orchestrator logs append to `~/.platodoom/logs/batch_orchestrator.jsonl` with bounded size rotation (`10 MiB`, keep 5 rotations).
- **Google Colab Pro+ Local NVMe:**
  - ComfyUI base weights + LoRAs (`/content/ComfyUI/models/`) and cached watermark logo (`/content/platodoom_cache/platodoom_logo.png`) persist across consecutive jobs within the same warm batch session.
  - Per-job scratch (`/content/batch_scratch/<batch_job_id>/`) is **deleted unconditionally in `try/finally`** after job completion, failure, or cancellation.
  - Before claiming each new job, worker checks `shutil.disk_usage("/content").free >= 15 * 1024**3` (`>= 15 GiB`). If below `15 GiB` even after scratch cleanup, worker refuses to claim new jobs, logs `DISK_LOW_WATERMARK`, prints receipt, and invokes `runtime.unassign()`.
- **Graceful Session Wall-Clock Guard & Zero-Idle Unassign:**
  - Configurable `SESSION_SOFT_LIMIT_SEC = 36000` (`10 hours`) checked **between jobs** before claiming. When exceeded OR when `0` eligible jobs remain, the notebook prints a structured JSON batch receipt and executes `google.colab.runtime.unassign()` within `<= 30 s`.

---

## 8. Implementation Interfaces & Handoff Boundaries

1. **`platodoom/gcs_storage.py`:** Add backward-compatible `custom_metadata` parameter to `put_json` and `cas_update_json` (forwarding to `put_bytes`). No changes to `CANONICAL_GCS_PREFIXES` (`queue/` is already whitelisted at L56).
2. **`platodoom/batch_queue.py` (New Pure-Stdlib Core Module):** Implement `BatchQueueStore` wrapping `FilmsGCSStore` for `enqueue_episode_job`, `enqueue_swap_job`, `enqueue_pending_compile_job`, `list_batch_jobs` (with `generation`-keyed in-memory cache), `has_eligible_jobs` (`<= 3 s` metadata-only check), `claim_next_job`, `heartbeat_job`, `transition_job_state`, `cancel_batch_job`, `retry_batch_job`, and `compact_archived_jobs`. Keep imports pure-stdlib (`<= 500 ms` `platodoom films` cold-boot budget).
3. **`platodoom/config.py`:** Add optional `batch` config block (`heartbeat_interval_sec: 60`, `stale_lease_sec: 900`, `max_transient_retries: 2`, `session_soft_limit_sec: 36000`, `archive_retention_days: 30`) preserving all existing `colab`, `storage`, and `films` keys.
4. **Warm Colab Notebooks (`MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`):** Embed lightweight self-contained GCS queue client helpers matching the exact `BatchJobRecord` schema, `bj_*` custom metadata keys, `ifGenerationMatch` claim/heartbeat/fencing rules, and `package_rendered_video_for_web` contract (mirroring the self-contained pattern in `MiniMax_H3_Episode_Engine.ipynb`).


## Planning Artifact: `codebase-map.md`
# Codebase & Dataflow Map — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Branch:** `agent/codebase-mapper-20261204T232705-789-ylm1`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Current Project Shape & Entry Points

The repository is a Python + Node.js CLI and local Studio server (`platodoom-cli`) with tracked Google Colab notebooks. There is **no existing batch queue worker, Gemini API prompt compiler, SSH Server Mac cron orchestrator, or `*_Batch.ipynb` notebook** yet—only the direct single-job studio infrastructure.

- **CLI & Packaging Entry Points:**
  - `bin/platodoom.mjs` & `src/index.mjs` — Node.js wrapper launching Python `platodoom/cli.py`.
  - `package.json` — `"files"` array explicitly enumerates `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`.
  - `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`, lines 28–73) — Hermetic `.platodoom/` runtime bundler manifest; also explicitly enumerates the 4 existing `.ipynb` files.
  - `platodoom/cli.py` (`build_arg_parser` L676, `main` L730) — Dispatches `platodoom films`, `platodoom auth`, `platodoom config`, etc.
- **Studio Server & UI:**
  - `platodoom/films.py` (17,551 lines) — Localhost HTTP server + single-page HTML/JS Studio UI (`<= 500 ms` cold boot). Routes under `/api/channels/<cid>/...` handle Ref2VA episodes (`compile`, `clips/compile`, `reroll-clip`, `episodes/publish`, `colab/launch`), Character Swap (`swap/compile`, `swap/jobs`, `colab/launch`), and watermarks (`/api/watermark/*`).
- **Direct Studio Colab Notebooks (Must Remain Untouched for Direct-Run Isolation):**
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells; `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `PRECISION`; no `runtime.unassign()`).
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (8-step Turbo v1.1 Ref2VA direct notebook).
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` (6 cells; `@param`s: `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `JOB_ID`, `PRECISION`, `HERO_STEPS_OVERRIDE`; no `runtime.unassign()`).
- **Supporting Core Modules:**
  - `platodoom/config.py` — 5-level hierarchical config (`colab.max_concurrent_sessions=3`, `colab.keepalive_interval_sec=20`, `storage.gcs_bucket`, `storage.gcs_project_id="986841091516"`, `storage.gcs_credentials_path`, `films.gemini_api_key`, `films.channels`).
  - `platodoom/gcs_storage.py` — Pure-stdlib GCS JSON/Upload API client (`<= 500 ms` import), OCC CAS (`cas_update_json`), streaming upload/download, FFmpeg web delivery packaging (`package_rendered_video_for_web`).
  - `platodoom/channels.py` — Channel manifests, Seed Bank (`draw_random_seed`), `validate_episode_manifest`, `ChannelGCSStore` (GCS asset validation & manifest publishing).
  - `platodoom/episode_compiler.py` — Ref2VA prompt compiler (`compile_episode_prompts`, `compile_single_custom_clip`, `reroll_single_clip`). Currently supports `agy-local` (headless `agy` CLI, zero `craft-lookup`), `verbatim`, and `qwen3.8-27b`—**does not yet have a Gemini API backend**.
  - `platodoom/character_swap.py` — Character Swap prompt compiler (`compile_character_swap_prompt`) & manifest validator (`validate_swap_job_manifest`).
  - `platodoom/films_colab.py` — Direct notebook `@param` stamping, secret guard (`_assert_notebook_has_no_hardcoded_secrets`), local `0o600` staging, and Selenium/Brave upload + `Run All` + shadow-DOM `"Run anyway"` auto-confirm + keepalive (`launch_episode_on_colab`, `launch_swap_on_colab`).
  - `platodoom/person_ortho.py` — Existing `google-genai` (`genai.Client`) integration with `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key` and fatal `401`/`402`/`403` error classification (`_classify_gemini_fatal_error`).
  - `platodoom/watermark.py` — 3.0-second CRT watermark & shutdown (`apply_platodoom_watermark`, `apply_watermark_on_gcs_object`).
  - `scripts/provision_colab_serving.py` — Shared Selenium/Brave helpers (`_sync_headless_browser_profile`, `_detect_chromium_browser_binary`, `_resolve_chromedriver_executable`, `_upload_local_notebook_in_colab_browser`, `COLAB_RUN_ALL_JS`).

---

## 2. End-to-End Dataflow & Storage

### Current Direct Studio Dataflow
1. **Prompt Compilation (Local):**
   - Ref2VA: `films.py` -> `episode_compiler.compile_episode_prompts` or `compile_single_custom_clip` (headless `agy` or verbatim) -> produces validated `episode.json` structure.
   - Swap: `films.py` -> `character_swap.compile_character_swap_prompt` + `validate_swap_job_manifest` -> produces `swap_job.json`.
2. **GCS Publish (`{GCS Single Source of Truth}`):**
   - `ChannelGCSStore.publish_episode_manifest` verifies all referenced `refs/` / `channels/` objects exist in GCS (`validate_episode_assets_on_gcs`), writes `channels/<cid>/episodes/<ep_id>/episode.json`, and syncs `studio_assets/platodoom_logo.png` if watermark enabled.
   - `ChannelGCSStore.publish_swap_job_manifest` verifies `<Video 1>` + `<Picture 1>` in GCS (`validate_swap_job_assets_on_gcs`) and writes `channels/<cid>/jobs/<job_id>/swap_job.json`.
3. **Direct Colab Execution:**
   - `films_colab.launch_episode_on_colab` / `launch_swap_on_colab` stamps `@param` values into a `0o600` local `.ipynb` copy (`open_tab` returns `colab_url` + `download_url`; `autorun` runs `_run_selenium_colab_episode_worker` using `scripts/provision_colab_serving.py` helpers).
   - Notebook connects headlessly to GCS, installs ComfyUI + models to local NVMe, renders clips / swap, applies optional CRT watermark, produces `web_<id>.mp4` + `poster_<id>.jpg` + `video_meta.json`, and updates `feeds/catalog.json` via CAS.

### GCS Storage Layout (`platodoom/gcs_storage.py` L51–60)
`CANONICAL_GCS_PREFIXES` already permits:
- `studio_assets/` (`studio_assets/platodoom_logo.png`)
- `refs/` (shared visual/voice/video references)
- `channels/` (`channels/<cid>/episodes/<ep_id>/episode.json`, `channels/<cid>/jobs/<job_id>/swap_job.json`, rendered outputs)
- `feeds/` (`feeds/catalog.json`)
- `queue/` (**prefix already whitelisted in `gcs_storage.py` L56 and `channels.py` L735/L6396, currently unused**)
- `submissions/` (website staging prefix for Spec 005)

---

## 3. Existing Modules & Functions to Reuse

| Module & Symbol | Signature / Key Params | Returns / Behavior | Reuse in Spec 004 |
|---|---|---|---|
| `platodoom/gcs_storage.py` `FilmsGCSStore` | `get_json(object_path, default=...)`, `put_json(object_path, payload, if_generation_match=...)`, `cas_update_json(object_path, mutator_fn, max_retries=5)`, `list_objects(...)`, `head_object(...)`, `put_file_streaming(...)`, `download_to_path(...)` | `(doc, generation)` or `{"generation", "size", "gcs_uri"}`; HTTP `412` on generation mismatch | **Reuse directly** for atomic FIFO queue job claiming (`if_generation_match`), lease heartbeat updates, `PENDING_COMPILE` sweeps, and per-clip checkpoint uploads. |
| `platodoom/gcs_storage.py` `package_rendered_video_for_web` | `(gcs, *, local_master_or_active_mp4, channel_id, channel_title, video_id, video_kind, master_object_path, watermarked_object_path=None, watermarked=False, source="studio", title="", auto_tags=(), custom_tags=(), aspect_ratio=None, created_at=None)` | `{"ok": True, "web_video_path", "poster_path", "video_meta", "catalog_entry", ...}` | **Reuse contract** in batch post-processing (or invoke directly when `platodoom` is installed in Colab/local) for `{Web Delivery Packaging}` and atomic `feeds/catalog.json` CAS update. |
| `platodoom/person_ortho.py` `_classify_gemini_fatal_error` | `(exc: BaseException) -> Optional[Tuple[int, str]]` | `(401/402/403, "GEMINI_AUTH_FAILED" \| "GEMINI_BILLING_REQUIRED")` or `None` | **Reuse** for fail-fast Gemini API auth/billing error detection on the SSH Server Mac compiler. |
| `platodoom/channels.py` `ChannelGCSStore` | `validate_episode_assets_on_gcs(manifest)`, `publish_episode_manifest(cid, manifest)`, `validate_swap_job_assets_on_gcs(manifest)`, `publish_swap_job_manifest(cid, manifest)` | `{"ok": True, "verified_count", ...}` | **Reuse** for pre-queue asset verification before transitioning jobs to `QUEUED`. |
| `platodoom/channels.py` `validate_episode_manifest`, `draw_random_seed`, `load_channel_aesthetics_markdown` | `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=...)`; `draw_random_seed(seed_bank, ...)` | Normalized `episode.json` dict; selected seed dict | **Reuse** in Gemini API website compiler for pre-queue schema validation and behind-the-scenes Seed Bank selection. |
| `platodoom/character_swap.py` `validate_swap_job_manifest`, `validate_character_swap_prompt` | `validate_swap_job_manifest(manifest, channel_id=..., gcs_bucket=...)` | Normalized `swap_job.json` dict (enforces 1 video, 1 char ref, no `r34l1sm`) | **Reuse** in Gemini API swap compiler and batch queue enqueue gate. |
| `platodoom/films_colab.py` | `_stamp_param_line`, `_assert_notebook_has_no_hardcoded_secrets`, `_preflight_autorun_environment`, `COLAB_CELL_COUNT_JS`, `COLAB_AUTO_CONFIRM_DIALOGS_JS`, `_import_provision_colab_helpers` | Stamped `0o600` `.ipynb`, Selenium driver upload + `Run All` + keepalive | **Reuse & extend** for staging/launching `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`. |
| `platodoom/watermark.py` | `apply_platodoom_watermark(...)`, `extract_watermark_enabled(...)` | 3.0s CRT watermark + shutdown | **Reuse** in batch post-processing when `watermark_enabled=True`. |

---

## 4. Required Code Edits, Additions & Callers

### A. New Components Required
1. **Canonical GCS FIFO Queue & Lease Manager** (e.g., `platodoom/batch_queue.py` or extension in `platodoom/gcs_storage.py` / `channels.py`):
   - Manages dual independent queues under `queue/episodes/` and `queue/swap/`.
   - Implements deterministic state machine (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`).
   - Implements strict FIFO ordering by `queued_at` ascending, atomic claiming via `if_generation_match` precondition, lease heartbeat (`<= 60 s`) & stale-lease reclamation (`<= 15 min`), and bounded retries (`2` automatic retries for transient failures; immediate `FAILED` for structural/validation errors).
   - Provides queue inspection (`list_batch_jobs`, queue depth counts), studio enqueue (`enqueue_episode_job`, `enqueue_swap_job`), `cancel_batch_job`, and `retry_batch_job`.
2. **Gemini API Prompt Compiler (SSH Server Mac — Zero `agy`, Zero `craft-lookup`):**
   - Add `gemini` compiler backend (in `platodoom/episode_compiler.py` & `platodoom/character_swap.py` or a dedicated compiler module) using `google-genai` (`genai.Client(api_key=..., vertexai=False)`), reusing `films.gemini_api_key` / `PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY`.
   - Compiles `PENDING_COMPILE` website submissions:
     - Custom Scene: strictly `1` clip, `realism_30step`, `9:16` (`768×1344`) or `16:9` (`1344×768`), `1–9` visual / `0–3` voice (`<= 15.0s`), custom scenario OR auto-drawn Seed Bank + co-star fill from `people/` -> validated `episode.json`.
     - Character Swap: `swap_hero_30step`, `execution_mode="full_swap"`, `<Picture 1>` + `<= 15.0s` `<Video 1>`, `sam_config.target_description` mapped from user input -> validated `swap_job.json`.
   - Fails fast on `401`/`402`/`403` via `_classify_gemini_fatal_error` without blocking already-`QUEUED` jobs.
3. **SSH Server Mac Cron Orchestrator & CLI/Script Entry Point:**
   - New module/CLI command (e.g., `platodoom batch-run` / `scripts/batch_cron_orchestrator.py`):
     - Exclusive local file lock (`fcntl.flock`) to prevent overlapping cron ticks.
     - Step 1: Compile sweep for any `PENDING_COMPILE` jobs via Gemini API.
     - Step 2: Conditional queue inspection (`<= 3 s`, `0` GPU if both empty).
     - Step 3: Launches ONLY the needed `{FIFO Batch Notebook}`(s) within `colab.max_concurrent_sessions`, runs headless Selenium/Brave automation, monitors until `runtime.unassign()` / completion / error, writes structured run log, and guarantees WebDriver cleanup.
4. **Two Dedicated Warm `{FIFO Batch Notebook}`s:**
   - `notebooks/MiniMax_H3_Episode_Batch.ipynb`: Single warm ComfyUI + MiniMax-H3 setup (`>= 21.0 GiB` VRAM, Realism LoRA + conditional Turbo LoRA), strict FIFO claim loop on `queue/episodes/`, per-clip GCS checkpointing (`clip_01.mp4..clip_NN.mp4`) & resume, dynamic `9:16`/`16:9` & `1..N` clip support, FFmpeg assembly + optional CRT watermark + `{Web Delivery Packaging}`, NVMe per-job scratch cleanup (`>= 15 GiB` free), graceful session wall-clock ceiling, and mandatory `runtime.unassign()` within `<= 30 s` of empty queue.
   - `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`: Single warm ComfyUI + H3 Relay 2.0 + SAM 3.1 + Character Swap V1.5 LoRA (SHA-256 verified, zero `r34l1sm`, conditional FL2V Turbo LoRA), strict FIFO claim loop on `queue/swap/`, `SAM_TARGET_NOT_FOUND` fail-fast on zero-mask, `full_swap` vs `mask_preview_only`, `{Web Delivery Packaging}`, NVMe cleanup, and `runtime.unassign()`.

### B. Existing Files Requiring Edits & Upstream/Downstream Callers
- `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST` L28–73) & `package.json` (`"files"` L15–29): Add `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, and any new `platodoom/*.py` or `scripts/*.py` modules.
- `platodoom/films_colab.py`: Add batch notebook staging & conditional launch helpers (`stage_batch_notebook`, `launch_batch_on_colab`) without altering `launch_episode_on_colab` / `launch_swap_on_colab` direct-run behavior.
- `platodoom/films.py`:
  - Add `/api/batch/queue` (`GET` list/depths, `POST` enqueue), `/api/batch/jobs/<id>/cancel` (`POST`), `/api/batch/jobs/<id>/retry` (`POST`), `/api/batch/launch` (`POST` conditional `"Run Batch"`), `/api/batch/status` (`GET`).
  - Add **"Add to Batch Queue"** buttons in Ref2VA Episode Studio and Character Swap Studio UI, plus the **Live Batch Queue Panel** (queue depths, FIFO order, source badge, live state, Cancel/Retry, Open Batch in Colab / Auto-Run Batch).
  - Preserve `<= 500 ms` cold boot (no eager heavy imports).
- `platodoom/cli.py`: Optionally expose `platodoom batch` subcommand for SSH Server Mac cron invocation (`build_arg_parser`, `main`).
- `platodoom/config.py`: Optionally add default `batch` / `cron` config keys (e.g., `stale_lease_sec`, `heartbeat_interval_sec`, `session_soft_limit_sec`) while preserving existing `colab` and `films` schemas.

