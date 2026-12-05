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
