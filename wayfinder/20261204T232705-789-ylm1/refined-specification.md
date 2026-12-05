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

