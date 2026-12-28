# Implementation Blueprint (Auto-Bridged Stage 2 for FS-044 Part 5 Run `20261228T034603-869-9m5p`)

## FS-044 PART 5 OF 6 Governance, Cross-Channel Batch Backlog & Auto-Continue Draining Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`). Never relax FS-035 public website `<= 15s` single-clip caps; never launch a Colab GPU on an empty queue; never burn idle GPU minutes after draining; never allow unbounded zero-progress retry loops.
- **STRICT PART 5 SCOPE ONLY (`platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` & Part 5 pytest suites):**
  - **IN SCOPE (§1.3 F-01..F-05, §7.1 queue contracts, §7.3, §8 batch budgets, §9 EC-01..EC-14, §10 #8 backend, #9, #11):**
    1. **Cross-Channel FIFO Queue Contracts & Atomic Duplicate Protection (`platodoom/batch_queue.py`):**
       - Enrich `enqueue_studio_episode_job` & job summary serialization to persist and expose exact `channel_id`, `episode_id`, `title`, `clip_count`, `total_duration_sec`, `render_profile`, `dialogue_lock_active` (bool), `queue_position` (computed deterministically in FIFO order across all channels), and per-clip progress telemetry (`completed_clips`, `total_clips`, `active_clip_index`).
       - Enforce atomic idempotent duplicate-enqueue protection: if `(channel_id, episode_id)` already has an active (`queued` or `running`) entry in `queue/episodes/`, return/report it cleanly with its existing `batch_job_id` and `queue_position` (never creating a duplicate concurrent render), while cleanly permitting re-enqueue once prior entries are terminal (`completed`, `failed`, or `cancelled`).
       - Support clean status (`active`, `failed`, `completed`, `all`) and channel (`all` or specific `channel_id`) filtering on `list_batch_queue_jobs`, non-disruptive `cancel_batch_job` on `queued` items, and asset-revalidated `retry_batch_job` on `failed`/`cancelled` items with reset failure telemetry.
    2. **Continuous Multi-Session Auto-Continue Supervisor & Zero-Progress Circuit Breaker (`platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`):**
       - Implement the deterministic Auto-Continue state machine on episode batch Auto-Run (`auto_continue: bool`, exposed cleanly for Part 6's `/api/batch/launch`, `/api/batch/status`, and `/api/batch/stop` plus CLI): `IDLE` -> `LAUNCHING_SESSION` -> `DRAINING_ACTIVE` -> `COOLDOWN` (`30–60 s`, configurable for deterministic tests) -> `COMPLETED_EMPTY` / `PAUSED_BACKLOG_REMAINING` / `HALTED_CIRCUIT_OPEN` / `STOPPED_BY_USER`.
       - Refuse launch immediately when `eligible_count == 0` (`0` Colab GPUs booted, clear empty-backlog status).
       - Enforce strict single-supervisor mutual exclusion (`<= 1` active episode-backlog supervisor locally): rapid duplicate starts return the active supervisor's live status idempotently with `0` duplicate Colab launches.
       - Measure concrete progress delta across every exited session (`episodes_completed_delta > 0` OR `clip_checkpoints_advanced_delta > 0`): on progress `> 0` with `eligible_count > 0`, reset consecutive zero-progress count to `0`, wait `30–60 s` cooldown, and boot Session `#N+1`; on progress `== 0`, increment consecutive zero-progress count and trip `HALTED_CIRCUIT_OPEN` (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`) after **`3`** consecutive zero-progress sessions/launches (recording exact failure diagnostics of the last 3 failures and stopping all further launches).
       - Stopping the runner (`stop_batch_colab_autorun`) MUST immediately disarm `auto_continue`, prevent any further Colab launches, transition cleanly to `STOPPED_BY_USER`, and leave all GCS clip checkpoints and remaining `queued` jobs intact.
       - Expose live telemetry in `get_batch_colab_autorun_status()` (`state`, `auto_continue`, `session_number`, `session_started_at`, `session_elapsed_sec`, `session_soft_limit_sec=36000`, `episodes_completed_this_run`, `consecutive_zero_progress`, `circuit_open`, `circuit_reason`, `last_failures`, `cooldown_remaining_sec`, `active_channel_id`, `active_episode_id`, `active_clip_index`, `active_clip_total`).
    3. **Channel-Agnostic `{FIFO Batch Notebook}` Isolation & Dynamic Warm Draining (`notebooks/MiniMax_H3_Episode_Batch.ipynb`):**
       - Verify and harden Cell 5's FIFO drain loop so consecutive episodes from completely different channels (`red-blue-surrealism`, `knightcore`, `ice`, etc.) isolate per-episode aspect ratio, clip count (`1..100+`), FS-042 `39f`/`51m` chaining, render profile, music bed, LoRA policy, and FS-043 Voice Studio dialogue guides / 48 kHz re-mux with zero cross-episode state leakage while reusing warm base models.
       - Re-query `{GCS Single Source of Truth}` after every episode so mid-run additions from any channel are claimed automatically in the same warm session while under the `<= 10 h` (`36,000 s`) soft limit.
       - Ensure clean per-episode failure isolation (mark failed + release lease + advance immediately to next FIFO job), durable per-clip checkpointing across session boundaries (resuming at Clip `k+1`), progress updates (`record_job_progress` carrying `completed_clips`, `total_clips`, `active_clip_index`), and immediate `runtime.unassign()` the instant `eligible_count == 0` (`0` idle GPU minutes).
  - **STRICTLY OUT OF SCOPE FOR PART 5 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py` (reserved exclusively for Part 6!), `curation/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,2,3,4,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 5 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` verifying against realistic fake/in-memory GCS stores & real threading/supervisor execution: (1) cross-channel enqueueing with enriched metadata, FIFO ordering, idempotent duplicate-enqueue rejection for `queued`/`running`, allowed re-enqueue after terminal states, cancel on `queued`, retry on `failed`; (2) empty-queue launch refusal (`0` launches), single-supervisor idempotency on rapid double-start, Auto-Continue multi-session handoff across simulated `session_soft_limit` exit with cooldown (`30–60 s` validated), mid-run queue growth picked up cleanly, clean stop upon `eligible_count == 0`, Stop Runner immediate disarming, and `3`-consecutive zero-progress circuit breaker opening `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` with last 3 causes; (3) `MiniMax_H3_Episode_Batch.ipynb` structural/AST/execution verification of cross-channel isolation (resolution, LoRA, FS-042 chaining, FS-043 dialogue lock), per-clip checkpoint resume at Clip `k+1`, per-episode failure isolation, `<= 36,000 s` soft limit, and immediate `runtime.unassign()` on empty queue — plus keep `tests/test_batch_storage_and_compiler.py`, `tests/test_batch_architecture_and_ui.py`, `tests/test_fs042_part3_colab_relay_engine.py`, and `tests/test_fs043_part4_colab_audio_guided_rendering.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_044.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T034603-869-9m5p/refined-specification.md`, `wayfinder/20261228T034603-869-9m5p/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T034603-869-9m5p/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-044 Part 5 of 6

**Run ID:** `20261228T034603-869-9m5p`  
**Owner:** `architecture-planner` (Sole Stage 2 Planner — Unified Part 5 Plan)  
**Target Stage 3 Owner:** `architecture-implementer` (Single-Owner Stage 3, Zero Parallel Merge Collisions)  
**Governing Specification:** [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/wayfinder/20261228T034603-869-9m5p/refined-specification.md) (`functional_specification_044.md` — Part 5 of 6 Scope: `§1.3 [F-01..F-05]`, `§7.1 [queue/duplicate/metadata/readiness]`, `§7.3`, `§8 [batch budgets]`, `§9 [EC-01..EC-14]`, `§10 [#8 backend, #9, #11]`)  
**Codebase Reference:** [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/wayfinder/20261228T034603-869-9m5p/codebase-map.md)  
**Authoritative Glossary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Direct Studio Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)

---

## 1. Executive Architectural Overview, Scope Boundaries & Root-Cause Ownership

### 1.1 Strict Part 5 File Ownership Boundary (Zero Merge Collisions Across Parts 1–6)

Every change in FS-044 Part 5 lives strictly inside **five existing bundled production files** plus **one new Part 5 pytest suite**:

| File | Ownership Role | Bundle Manifest Status |
|---|---|---|
| [platodoom/batch_queue.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/platodoom/batch_queue.py) | Cross-channel metadata & covering `bj_*` index, global FIFO `queue_position`, status/channel filtering, atomic duplicate-enqueue protection, asset-revalidated retry, clean soft-limit handoff, dead-worker lease reclamation, shared GCS progress-delta snapshots. | Already in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py:119`). |
| [platodoom/films_colab.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/platodoom/films_colab.py) | Continuous multi-session Auto-Continue state machine, single-supervisor mutual exclusion (`_BATCH_LAUNCH_MUTEX` + advisory flock), bounded `30–60 s` cooldown, `3`-consecutive zero-progress circuit breaker (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`), runtime disarm/stop, rich live telemetry (`get_batch_colab_autorun_status`), supervisor lifecycle ownership on `run_selenium_colab_batch_worker`. | Already in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py:131`). |
| [platodoom/batch_orchestrator.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/platodoom/batch_orchestrator.py) | CLI/cron Auto-Continue mode in `run_batch_orchestrator_tick` reusing shared GCS progress-delta + dead-worker/stale-lease reclamation + `30–60 s` cooldown + `3`-strike `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` circuit breaker; `--auto-continue` and `--cooldown-sec` CLI flags. | Already in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py:118`). |
| [scripts/batch_cron_orchestrator.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/scripts/batch_cron_orchestrator.py) | Standalone cron/CLI `--auto-continue` and `--cooldown-sec` flags forwarded into `run_batch_orchestrator_tick()`. | Already in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py:201`). |
| [notebooks/MiniMax_H3_Episode_Batch.ipynb](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T034603-869-9m5p/notebooks/MiniMax_H3_Episode_Batch.ipynb) | Cell 1 `bj_*` / `_sync_job_fields` wire parity, `update_job_progress_fenced` `active_clip_index`/`total_clips` support, `SessionSoftLimitReached` + `release_job_for_session_soft_limit_fenced`, enriched receipt (`jobs_handed_off`, `session_soft_limit_sec`); Cell 5 clip/segment-boundary `SESSION_SOFT_LIMIT_SEC` check and clean handoff before `runtime.unassign()`. | Already in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py:194`). |
| `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` | New comprehensive live-harness pytest suite verifying every Part 5 requirement (`§10 #8 backend, #9, #11`, `EC-01..EC-14`) against real threading, real linearizable fake/HTTP GCS stores, real advisory locks, and real Notebook Cell 1/Cell 5 execution. | Test file (not in runtime bundle). |

**Explicit Non-Edits (Zero Collision Discipline):**
- **DO NOT EDIT `platodoom/films.py`** (reserved exclusively for Part 6 Studio API/UI).
- **DO NOT EDIT `platodoom/config.py`**: Both `films_colab.py::_resolve_batch_colab_settings` and `batch_orchestrator.py::resolve_batch_orchestrator_config` read `batch_cfg.get("auto_continue_cooldown_sec", 45.0)` and `batch_cfg.get("auto_continue_max_zero_progress_sessions", 3)` with env overrides (`PLATODOOM_BATCH_AUTOCONTINUE_COOLDOWN_SEC`, `PLATODOOM_BATCH_MAX_ZERO_PROGRESS_SESSIONS`), avoiding cross-part merge conflicts while remaining 100% configurable.
- **DO NOT EDIT** `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `curation/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, or FS-035 `<= 15s` public website bounds.

### 1.2 Seven Architectural Root-Cause Traps Identified & Eliminated by Design

First-principles inspection of the live codebase surfaced **seven concrete failure traps** that naive implementations would trigger. Every one is eliminated structurally in this architecture:

| Trap # | Root Cause in Current Code / Naive Design | Architectural Resolution in Part 5 |
|---|---|---|
| **T-01** | **Non-Expired Lease Orphan Trap (`EC-07`):** When a Colab VM disconnects mid-episode after Clips `1..5` (with `lease_ttl_sec = 900 s`), the dead worker's lease remains unexpired for up to 15 minutes. If the supervisor only calls `reclaim_or_fail_expired_leases(gcs)` on exit, `eligible_gpu_count == 0` while `active_leased_count == 1`, falsely transitioning Auto-Continue to `COMPLETED_EMPTY` and stranding the episode! | Introduce `reclaim_jobs_for_dead_worker(gcs, worker_id, ...)` in `batch_queue.py`. Whenever a supervisor-owned session exits abnormally (`not ok` or `receipt is None`), reclaim ONLY leases held by that exact dead `worker_id` via fenced CAS (preserving `queued_at` & `completed_clips`), while leaving any other remote worker's lease (`EC-13`) strictly untouched. Fencing tokens protect against any delayed zombie heartbeat. |
| **T-02** | **Multi-Session Episode Attempt Exhaustion (`EC-06`):** A 100-clip episode crossing `SESSION_SOFT_LIMIT_SEC` (`36,000 s`) across 4 sessions would exhaust `max_attempts = 3` and falsely transition to terminal `FAILED` if soft-limit handoff used `fail_or_requeue_batch_job` (which leaves `attempt_count` incremented). | Introduce `release_job_for_session_soft_limit` (in `batch_queue.py`) and `release_job_for_session_soft_limit_fenced` (in Cell 1 of `MiniMax_H3_Episode_Batch.ipynb`), which atomically returns the job to `QUEUED` preserving `queued_at` (head of FIFO) & `completed_clips`, clears `lease`, records `outcome="SESSION_SOFT_LIMIT_HANDOFF"`, and restores `attempt_count = max(0, cur_att - 1)`. |
| **T-03** | **Active-State Flicker Window Between Sessions:** `run_selenium_colab_batch_worker` currently writes `active=False, state="completed"|"failed"` directly to `_BATCH_AUTORUN_STATE` before returning. Under `auto_continue=True`, this creates a race window between Session `#N` exiting and the supervisor entering `COOLDOWN` where `active` briefly flips `False`, allowing a concurrent start to spawn a second supervisor. | Add `manage_slot_lifecycle: bool = True` to `run_selenium_colab_batch_worker`. Standalone callers keep default `True`; the Auto-Continue supervisor passes `manage_slot_lifecycle=False` so `run_selenium_colab_batch_worker` only streams live cell/kernel/output telemetry while the supervisor exclusively owns `active`, `state`, and `supervisor_state` transitions with zero flicker. |
| **T-04** | **Double-Click Kill-and-Duplicate Defect (`films_colab.py:4003`, `EC-14`):** `launch_conditional_batch_on_colab` currently calls `stop_batch_colab_autorun(...)` unconditionally before spawning, so rapid double-starts kill the active Colab session and spawn a duplicate. | Guard `launch_conditional_batch_on_colab` with a dedicated `_BATCH_LAUNCH_MUTEX` (separate from fast read lock `_BATCH_AUTORUN_LOCK`) plus an atomic active-supervisor check (`active == True` or `supervisor_state in {"LAUNCHING_SESSION", "DRAINING_ACTIVE", "COOLDOWN"}`) and per-queue advisory `fcntl.flock` at `<PLATODOOM_HOME>/locks/batch_supervisor_<queue_kind>.lock`. Duplicate starts return idempotently (`already_running=True`, `launched=[]`, `0` new sessions). |
| **T-05** | **Covering Metadata Stripping by Colab CAS Writes:** GCS `put_json(..., custom_metadata=...)` replaces all custom metadata keys on every write. If Cell 1's `build_job_custom_metadata` is not updated in lockstep with `batch_queue.py`, Colab strips `bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title`, `bj_done_clips`, and `bj_act_clip` the instant it claims a job. | Keep `build_job_custom_metadata` and `_sync_job_fields` in strict lockstep between `platodoom/batch_queue.py` and `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 1, verified by an automated live HTTP wire interop test (extending `test_batch_storage_and_compiler.py::test_07` patterns in Part 5 tests). |
| **T-06** | **Filtered Queue Position Distortion:** Computing `queue_position` after filtering `list_batch_queue_jobs` by `channel_id` or `status_filter` would falsely label global `#4` as `#1`. | Compute deterministic global 1-indexed `fifo_position` / `queue_position` across ALL non-terminal items in the queue BEFORE applying `status_filter` and `channel_id` display filters, while returning unfiltered `counts` for the Summary Bar alongside the filtered item list. |
| **T-07** | **Idle Telemetry Clock Drift Regression (`test_fs041_part1_voice_studio_contracts_and_store.py:1585`):** Existing Voice Studio isolation tests assert exact `==` equality of two consecutive idle `get_batch_colab_autorun_status()` snapshots. Computing wall-clock deltas or touching `updated_at` while idle would break this invariant. | Store monotonic timers (`session_started_mono`, `cooldown_deadline_mono`) out-of-band in `_BATCH_SUPERVISOR_TIMERS` and compute dynamic `session_elapsed_sec` / `cooldown_remaining_sec` strictly when `supervisor_state in {"LAUNCHING_SESSION", "DRAINING_ACTIVE"}` or `"COOLDOWN"`. When `IDLE`, all timestamps and durations stay static (`0.0`). |

---

## 2. End-to-End System Architecture, State Machines & Physical Budgets

### 2.1 End-to-End Runtime Dataflow

```mermaid
flowchart TD
    subgraph Producers["Episode & Job Producers (Local & Public)"]
        Studio["platodoom films Studio / CLI<br/>(Any Ref2VA Channel: red-blue-surrealism, knightcore, ice, ...)"]
        WebSub["Public Website Submissions<br/>(FS-035 <=15s unchanged)"]
    end

    subgraph QueueEngine["platodoom/batch_queue.py (Canonical FIFO Engine)"]
        DupGuard["1. Atomic Duplicate Guard<br/>(Per-key lock + GCS bj_channel/bj_target scan)"]
        PubVal["2. ChannelGCSStore.publish_episode_manifest<br/>(Schema + FS-043 Dialogue Assembly + GCS Asset Verify)"]
        JobWrite["3. Atomic Queue Ticket Write<br/>(ifGenerationMatch=0 + 25-key bj_* covering metadata)"]
        PosCalc["4. Post-Write Race Reconcile &<br/>Global FIFO queue_position"]
        SnapDelta["Shared Progress Snapshot & Delta<br/>(snapshot_queue_progress + compute_progress_delta)"]
        Reclaim["Lease Recovery<br/>(reclaim_jobs_for_dead_worker + reclaim_or_fail_expired_leases)"]
    end

    subgraph GCS["{GCS Single Source of Truth} (gs://<bucket>/)"]
        EpManifest["channels/<cid>/episodes/<eid>/episode.json<br/>+ dialogue/clip_XX_{master_48k,guide_32k}.wav<br/>+ clip_XX.mp4 / relay/* checkpoints"]
        HotQueue["queue/episodes/<batch_job_id>.json<br/>platodoomsocial/queue/<batch_job_id>.json<br/>(delimiter='/' hot scan <=3s, 0 get_json)"]
        WebDeliv["{Web Delivery Packaging}<br/>master_*.mp4, web_*.mp4, poster_*.jpg,<br/>video_meta.json, feeds/catalog.json"]
    end

    subgraph Supervisors["Local Off-GPU Supervisors (Single-Supervisor Mutual Exclusion)"]
        StudioSup["platodoom/films_colab.py<br/>launch_conditional_batch_on_colab<br/>(Auto-Continue State Machine + _BATCH_LAUNCH_MUTEX)"]
        CronSup["platodoom/batch_orchestrator.py +<br/>scripts/batch_cron_orchestrator.py<br/>(POSIX flock + --auto-continue)"]
        Stager["stage_batch_colab_notebook<br/>(0o600 local .ipynb, 0 hardcoded secrets)"]
        SelMon["run_selenium_colab_batch_worker<br/>(films_batch_episodes profile, Receipt-First Monitor)"]
    end

    subgraph Colab["Google Colab Pro+ {FIFO Batch Notebook} (<=10h Soft Limit)"]
        Boot["Cells 1-4: Boot Once<br/>(NVMe base weights + lazy LoRAs + ComfyUI --cache-none)"]
        Drain["Cell 5: while True FIFO Loop<br/>(Re-queries GCS every episode -> dynamic mid-run pickup)"]
        Isolate["Per-Episode Isolated Context<br/>(aspect, resolution, profile, LoRA, music, FS-042 relay, FS-043 dialogue)"]
        SoftCheck["Clip/Segment Soft-Limit Guard<br/>(>= 36,000s -> release_job_for_session_soft_limit_fenced)"]
        Receipt["emit_batch_receipt_and_unassign()<br/>(PLATODOOM_BATCH_RECEIPT_JSON -> runtime.unassign())"]
    end

    Studio --> DupGuard --> PubVal --> EpManifest
    PubVal --> JobWrite --> HotQueue
    JobWrite --> PosCalc
    WebSub --> HotQueue

    StudioSup -->|"inspect_queues_demand <=3s"| HotQueue
    CronSup -->|"inspect_queues_demand <=3s"| HotQueue
    StudioSup --> Stager --> SelMon --> Boot
    CronSup --> Stager
    StudioSup <--> SnapDelta
    CronSup <--> SnapDelta
    StudioSup --> Reclaim --> HotQueue
    CronSup --> Reclaim

    Boot --> Drain
    Drain <-->|"claim_next_fifo_job (OCC CAS)"| HotQueue
    Drain --> Isolate --> SoftCheck
    Isolate -->|"Per-clip checkpoints + progress CAS"| EpManifest
    Isolate -->|"record_job_progress / update_job_progress_fenced"| HotQueue
    Isolate -->|"Topological publish"| WebDeliv
    Isolate -->|"mark_job_completed_fenced"| HotQueue
    SoftCheck -->|"soft_limit hit"| Receipt
    Drain -->|"eligible_count == 0 (0 idle min)"| Receipt
    Receipt -->|"Receipt-First Verified Completion"| SelMon
```

### 2.2 Batch Job Lifecycle State Machine (`{GCS Single Source of Truth}`)

```mermaid
stateDiagram-v2
    [*] --> PENDING_COMPILE: Website/Social submission
    [*] --> QUEUED: enqueue_studio_episode_job (validated + assets verified)
    PENDING_COMPILE --> QUEUED: transition_compiled_job_to_queued
    PENDING_COMPILE --> FAILED: Compile error (fail-fast)
    PENDING_COMPILE --> CANCELLED: cancel_batch_job

    QUEUED --> CLAIMED: claim_next_fifo_job (OCC CAS, attempt+1, fresh lease_token)
    QUEUED --> CANCELLED: cancel_batch_job (non-disruptive to running jobs)

    CLAIMED --> RENDERING: record_job_progress / update_job_progress_fenced
    RENDERING --> RENDERING: Per-clip checkpoint & progress update (completed_clips, active_clip_index)
    RENDERING --> POST_PROCESSING: All clips checkpointed -> FFmpeg stitch & Web Delivery Packaging
    POST_PROCESSING --> COMPLETED: mark_job_completed_fenced (after catalog.json commit)

    CLAIMED --> QUEUED: release_job_for_session_soft_limit (attempt-1, preserves queued_at & checkpoints)
    RENDERING --> QUEUED: release_job_for_session_soft_limit (attempt-1, preserves queued_at & checkpoints)

    CLAIMED --> QUEUED: Transient error or dead-worker/stale reclaim (attempt < max_attempts)
    RENDERING --> QUEUED: Transient error or dead-worker/stale reclaim (attempt < max_attempts)
    POST_PROCESSING --> QUEUED: Transient error or dead-worker/stale reclaim (attempt < max_attempts)

    CLAIMED --> FAILED: Structural error (attempt 1) or retries exhausted
    RENDERING --> FAILED: Structural error (attempt 1) or retries exhausted
    POST_PROCESSING --> FAILED: Structural error (attempt 1) or retries exhausted

    CLAIMED --> CANCELLED: cancel_batch_job (heartbeat aborts worker via JobCancelledError)
    RENDERING --> CANCELLED: cancel_batch_job (heartbeat aborts worker via JobCancelledError)
    POST_PROCESSING --> CANCELLED: cancel_batch_job (blocks catalog publish)

    FAILED --> QUEUED: retry_batch_job (re-validates GCS assets + no active duplicate, attempt=0, fresh queued_at)
    CANCELLED --> QUEUED: retry_batch_job (re-validates GCS assets + no active duplicate, attempt=0, fresh queued_at)
```

### 2.3 Continuous Multi-Session Auto-Continue Supervisor State Machine

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> IDLE: Start when eligible_count == 0 (noop=True, 0 GPUs launched)
    IDLE --> LAUNCHING_SESSION: Start when eligible_count > 0 (acquires single-supervisor lock)

    LAUNCHING_SESSION --> DRAINING_ACTIVE: Notebook staged, before_snap captured, Selenium/worker invoked
    LAUNCHING_SESSION --> STOPPED_BY_USER: stop_batch_colab_autorun (auto_continue disarmed)
    LAUNCHING_SESSION --> COOLDOWN: Staging failed & auto_continue=True & zero_progress < 3
    LAUNCHING_SESSION --> HALTED_CIRCUIT_OPEN: Staging failed & zero_progress >= 3 (BATCH_AUTOCONTINUE_CIRCUIT_OPEN)

    DRAINING_ACTIVE --> STOPPED_BY_USER: stop_batch_colab_autorun (auto_continue disarmed immediately, 0 further launches)
    DRAINING_ACTIVE --> COMPLETED_EMPTY: Session exited & eligible_count == 0 (0 idle GPU min, 0 further launches)
    DRAINING_ACTIVE --> PAUSED_BACKLOG_REMAINING: Session exited & eligible_count > 0 & auto_continue == False
    DRAINING_ACTIVE --> COOLDOWN: Session exited & eligible_count > 0 & auto_continue == True & (made_progress -> zero_progress=0 OR zero_progress < 3)
    DRAINING_ACTIVE --> HALTED_CIRCUIT_OPEN: Session exited & eligible_count > 0 & auto_continue == True & made_progress == False & zero_progress >= 3

    COOLDOWN --> STOPPED_BY_USER: stop_batch_colab_autorun (interrupts cooldown in <50ms, auto_continue=False)
    COOLDOWN --> PAUSED_BACKLOG_REMAINING: auto_continue disarmed during cooldown
    COOLDOWN --> COMPLETED_EMPTY: Cooldown elapsed & re-checked eligible_count == 0 (0 wasted boots)
    COOLDOWN --> LAUNCHING_SESSION: Cooldown elapsed & eligible_count > 0 (session_number += 1, re-stage fresh notebook)

    COMPLETED_EMPTY --> LAUNCHING_SESSION: New manual Start when eligible_count > 0 (resets run counters)
    PAUSED_BACKLOG_REMAINING --> LAUNCHING_SESSION: New manual Start when eligible_count > 0
    STOPPED_BY_USER --> LAUNCHING_SESSION: New manual Start when eligible_count > 0
    HALTED_CIRCUIT_OPEN --> LAUNCHING_SESSION: New manual Start after operator fixes quota/auth (resets circuit & counters)
```

#### Post-Session Supervisor Decision Truth Table

| `cancel_event.is_set()` | `eligible_remaining` (after reclaim) | `live_auto_continue` | `delta.made_progress` | `next_zero_progress` vs `max_zero` (`3`) | Next `supervisor_state` | Legacy `state` | Next Action |
|---|---|---|---|---|---|---|---|
| `True` | Any | Forced `False` | Any | Unchanged | `STOPPED_BY_USER` | `"stopped"` | Stop immediately (`0` launches, preserve checkpoints/queued jobs) |
| `False` | `0` | Any | Any | `0` if `ok` | `COMPLETED_EMPTY` | `"completed"` (if `ok` or `episodes_completed_this_run > 0`) else `"failed"` | Stop immediately (`0` launches) |
| `False` | `> 0` | `False` | Any | Unchanged | `PAUSED_BACKLOG_REMAINING` | `"completed"` if `ok` else `"failed"` | Stop immediately (`0` launches) |
| `False` | `> 0` | `True` | `True` | Reset to `0` | `COOLDOWN` | `"cooldown"` (agg `"running"`) | Wait `30–60 s`, re-check demand, launch Session `#N+1` |
| `False` | `> 0` | `True` | `False` | `< 3` | `COOLDOWN` | `"cooldown"` (agg `"running"`) | Append to `last_failures` (cap 3), wait `30–60 s`, re-check demand, launch Session `#N+1` |
| `False` | `> 0` | `True` | `False` | `>= 3` | `HALTED_CIRCUIT_OPEN` | `"failed"` | Disarm `auto_continue`, set `circuit_open=True`, `error_code="BATCH_AUTOCONTINUE_CIRCUIT_OPEN"`, surface last 3 causes, stop (`0` launches) |

### 2.4 Physical & Latency Budget Modeling (First-Principles Verification)

| Dimension | Budget (`§8`) | First-Principles Proof of Compliance |
|---|---|---|
| **GCS Custom Metadata Size** | `< 8,192 B` GCS hard limit | 19 existing `bj_*` keys (~420 B) + 6 new keys (`bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title` capped at 80 chars, `bj_done_clips`, `bj_act_clip`: `<= 168 B`) = **`<= 588 B`** (`< 7.2%` of GCS cap). |
| **Queue Demand / Progress Snapshot** | `<= 3.0 s`, `0` `get_json` reads | `inspect_queues_demand` & `snapshot_queue_progress` issue at most 1–3 concurrent `list_objects(..., delimiter="/")` calls reading `bj_*` covering metadata directly (`O(active_hot_set)`, `0` `get_json` reads for modern records; LRU-cached fallback for legacy objects missing `bj_done_clips`). |
| **Per-Episode Enqueue Latency** | `<= 3.0 s` ready / `<= 5.0 s` with dialogue assembly | 1 pre-publish covering list (`~100 ms`) + `publish_episode_manifest` (`1–3 s` including dialogue assembly & asset HEADs) + 1 atomic `put_json` (`~100 ms`) + 1 post-write covering list for race reconcile & `queue_position` (`~100 ms`). Duplicate active enqueue aborts at step 1 in **`~100 ms`** with `0` GCS writes. |
| **Cold Import Budget** | `platodoom.cli` & `platodoom.films` `<= 500 ms`; `batch_queue.py` `<= 50 ms` | Zero eager imports of `selenium`, `google.genai`, or `platodoom.channels` at top level of `batch_queue.py` or `films_colab.py`. `platodoom.channels` helpers (`effective_clip_visible_duration_sec`, `is_dialogue_track_locked`, `ChannelGCSStore`) imported lazily inside `_compute_episode_manifest_metadata` and `retry_batch_job`. |
| **Colab Batch Session Window** | `<= 10 h` (`36,000 s`) + `0` idle GPU min | Checked both between episodes (`L3974`) and before every un-checkpointed clip/relay step. Immediately releases lease cleanly (`attempt_count - 1`), emits `PLATODOOM_BATCH_RECEIPT_JSON`, and calls `google.colab.runtime.unassign()`. |
| **Auto-Continue Cooldown & Circuit** | `30–60 s` cooldown (`45 s` default); `3`-strike halt; `<= 1` supervisor | Production cooldown strictly bounded `[30.0, 60.0]`; `cancel_event.wait` interrupts cooldown in `< 50 ms` on Stop; `3` consecutive zero-progress runs trip `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`; `_BATCH_LAUNCH_MUTEX` + `<PLATODOOM_HOME>/locks/batch_supervisor_<qk>.lock` guarantee `<= 1` active supervisor. |

---

## 3. Canonical Data Contracts & Wire Schemas

### 3.1 Enriched `BatchJobRecord` Schema (`queue/episodes/<batch_job_id>.json`)

All existing fields are preserved identically; additive / synchronized fields for Part 5 are highlighted:

```json
{
  "schema_version": 1,
  "batch_job_id": "bje_20261228035000z_a1b2c3d4",
  "queue_kind": "episodes",
  "queue_namespace": "studio",
  "state": "RENDERING",
  "source": "studio",
  "channel_id": "red-blue-surrealism",
  "channel_title": "Red Blue Surrealism",
  "episode_id": "ep_20261228_001",
  "target_id": "ep_20261228_001",
  "title": "Blue Corridor Monologue",
  "summary": "A lone figure argues with their shadow in a cobalt hallway.",
  "aspect_ratio": "9:16",
  "render_profile_id": "base_20step",
  "render_profile": "base_20step",
  "execution_mode": "episode",
  "watermark_enabled": true,
  "clip_count": 12,
  "total_clips": 12,
  "total_duration_sec": 60.12,
  "dialogue_lock_active": true,
  "dialogue_locked_clip_count": 8,
  "completed_clips": [1, 2, 3],
  "completed_clips_count": 3,
  "active_clip_index": 4,
  "progress": {
    "stage": "rendering",
    "label": "RENDERING clip_04.mp4 (4/12)",
    "detail": "RENDERING clip_04.mp4 (4/12)",
    "clip_current": 4,
    "clip_total": 12,
    "active_clip_index": 4,
    "completed_clips": 3,
    "total_clips": 12,
    "current_clip": 4,
    "window_current": 0,
    "window_total": 0
  },
  "lease": {
    "worker_id": "w_ep_20261228T035500Z_abc123",
    "lease_token": "<uuid4-hex>",
    "claimed_at": "2026-12-28T03:55:01.000000Z",
    "heartbeat_at": "2026-12-28T03:58:01.000000Z",
    "lease_expires_at": "2026-12-28T04:13:01.000000Z",
    "lease_expires_epoch": 1798431181.0
  },
  "attempts": {
    "attempt_count": 1,
    "max_attempts": 3,
    "history": []
  }
}
```

**Hydrated Display Additions (on `list_batch_queue_jobs` items):**
- `queue_position`: `Optional[int]` (1-indexed global FIFO position across all channels; `None` for `COMPLETED`/`FAILED`/`CANCELLED`)
- `fifo_position`: `Optional[int]` (identical alias to `queue_position` for backwards compatibility)
- `lease_expired`: `bool`
- `object_path`: `str`, `generation`: `str`

### 3.2 GCS Covering Custom Metadata (`bj_*`) — Lockstep Contract (`batch_queue.py` ↔ `MiniMax_H3_Episode_Batch.ipynb` Cell 1)

| Key | Value Format | Max Bytes | Notes |
|---|---|---:|---|
| Existing 19 keys (`bj_schema` .. `bj_error_code`) | Unchanged | ~420 B | Preserves 100% compatibility with existing index readers. |
| `bj_clips` | `str(max(1, int(clip_count)))` | 12 B | Total clips in episode (`1..100+`). |
| `bj_dur_sec` | `f"{float(total_duration_sec):.2f}"` | 18 B | Exact visible duration computed via FS-042 `effective_clip_visible_duration_sec`. |
| `bj_dlg_lock` | `"1"` if `dialogue_lock_active` else `"0"` | 14 B | Voice Studio Audio-Guided Dialogue Lock indicator. |
| `bj_title` | `str(title or "")[:80]` | 90 B | Truncated episode title for zero-`get_json` summary display. |
| `bj_done_clips` | `str(len(completed_clips))` | 18 B | Enables zero-`get_json` per-clip progress-delta snapshots (`snapshot_queue_progress`). |
| `bj_act_clip` | `str(int(active_clip_index))` | 16 B | Enables zero-`get_json` live active-clip telemetry (`active_clip_index`). |

### 3.3 `get_batch_colab_autorun_status()` Telemetry Schema

Both top-level aggregate status and each worker slot (`workers["episodes"]`, `workers["swap"]`) expose:

| Key | Type | Idle Default | Live Behavior |
|---|---|---|---|
| `active` | `bool` | `False` | `True` in `LAUNCHING_SESSION`, `DRAINING_ACTIVE`, `COOLDOWN` |
| `state` | `str` | `"idle"` | Backwards-compatible legacy state (`"idle"`, `"launching"`, `"running"`, `"cooldown"`, `"stopping"`, `"completed"`, `"failed"`, `"stopped"`, `"opened"`) |
| `supervisor_state` | `str` | `"IDLE"` | Canonical FS-044 enum (`IDLE`, `LAUNCHING_SESSION`, `DRAINING_ACTIVE`, `COOLDOWN`, `COMPLETED_EMPTY`, `PAUSED_BACKLOG_REMAINING`, `HALTED_CIRCUIT_OPEN`, `STOPPED_BY_USER`) |
| `auto_continue` | `bool` | `False` | `True` while continuous multi-session draining is armed; immediately `False` on Stop or Circuit Open |
| `session_number` | `int` | `0` | 1-indexed continuous-drain session count (`1, 2, ...`) |
| `session_started_at` | `str` | `""` | UTC ISO timestamp of current/last session start |
| `session_elapsed_sec` | `float` | `0.0` | Live monotonic elapsed seconds ONLY while `LAUNCHING_SESSION`/`DRAINING_ACTIVE`; frozen on exit; static `0.0` when `IDLE` |
| `session_soft_limit_sec` | `int` | `36000` | Configured soft-limit ceiling (10 hours) |
| `episodes_completed_this_run` | `int` | `0` | Cumulative episodes completed across all sessions in this run (also mirrored as `cumulative_episodes_completed`) |
| `clips_rendered_this_run` | `int` | `0` | Cumulative clip checkpoints advanced across all sessions in this run (also mirrored as `cumulative_clips_rendered`) |
| `consecutive_zero_progress` | `int` | `0` | Resets to `0` on any progress (`episodes_completed_delta > 0` or `clip_checkpoints_advanced_delta > 0`) |
| `max_zero_progress_sessions` | `int` | `3` | Hard circuit-breaker threshold |
| `circuit_open` | `bool` | `False` | `True` iff `HALTED_CIRCUIT_OPEN` (also mirrored as `circuit_breaker_open`) |
| `circuit_reason` | `Optional[str]` | `None` | Actionable diagnostic beginning with `"BATCH_AUTOCONTINUE_CIRCUIT_OPEN: ..."` when open (plus `circuit_breaker_code = "BATCH_AUTOCONTINUE_CIRCUIT_OPEN"`) |
| `last_failures` | `List[Dict]` | `[]` | Last `<= 3` zero-progress session failure records `{session_number, worker_id, error_code, error, stop_reason, finished_at}` |
| `cooldown_sec` | `float` | `45.0` | Active cooldown window (`30–60 s`) |
| `cooldown_remaining_sec` | `float` | `0.0` | Live countdown ONLY while `supervisor_state == "COOLDOWN"`; static `0.0` otherwise |
| `next_launch_at` | `str` | `""` | UTC ISO target launch time during `COOLDOWN` |
| `active_channel_id` | `Optional[str]` | `None` | Active leased episode's `channel_id` while draining (or live remote worker when `gcs` supplied) |
| `active_episode_id` | `Optional[str]` | `None` | Active leased episode's `episode_id` |
| `active_clip_index` | `int` | `0` | Current clip index (`1..active_clip_total`) |
| `active_clip_total` | `int` | `0` | Total clips in active episode |
| `sessions_history` | `List[Dict]` | `[]` | Bounded (last 20) per-session execution receipts in current run |

### 3.4 `PLATODOOM_BATCH_RECEIPT_JSON` Additive Fields

Preserves all existing fields (`ok`, `queue_kind`, `worker_id`, `stop_reason`, `jobs_completed`, `jobs_failed`, `jobs_requeued`, `clips_rendered`, `completed_job_ids`, `failed_job_ids`, `elapsed_sec`, `completed_at`, `unassign_invoked`) and adds:
- `"jobs_handed_off": int` (`>= 1` when `stop_reason == "session_soft_limit"` mid-episode)
- `"session_soft_limit_sec": int`

---

## 4. Discrete Modules & Function Specifications

### Module 1: `platodoom/batch_queue.py`

#### New Constants & Locks
- `ACTIVE_NON_TERMINAL_STATES: frozenset[str] = frozenset({"PENDING_COMPILE", "QUEUED", "CLAIMED", "RENDERING", "POST_PROCESSING"})`
- `VALID_STATUS_FILTERS: frozenset[str] = frozenset({"all", "active", "queued", "running", "failed", "completed", "cancelled", "terminal"})`
- `_ENQUEUE_KEY_LOCKS_GUARD = threading.Lock()` + `_ENQUEUE_KEY_LOCKS: Dict[Tuple[str, str, str, str], threading.Lock] = {}` + `_get_enqueue_lock(bucket, queue_kind, channel_id, target_id) -> threading.Lock` (process-local duplicate serialization).

#### Functions to Add / Modify

1. **`_compute_episode_manifest_metadata(manifest: Mapping[str, Any]) -> Dict[str, Any]`** *(new private helper)*
   - **Inputs:** Normalized or raw episode manifest dict.
   - **Logic:** Lazy-imports `effective_clip_visible_duration_sec` and `is_dialogue_track_locked` from `platodoom.channels`. Iterates `clips = list(manifest.get("clips") or [])`, resolving default frames from `video_spec.num_frames` (fallback `124`), summing `effective_clip_visible_duration_sec(c_frames, chain_from_previous=bool(c.get("chain_from_previous")), continuation=c.get("continuation"))` across all clips (if a clip has non-standard synthetic `num_frames` in a unit test, falls back cleanly via `round(max(1, c_frames) / 24.0, 2)` only if `effective_clip_visible_duration_sec` raises `FilmsValidationError`—never silencing real validation failures in `publish_episode_manifest`, which already ran strictly!). Counts clips where `is_dialogue_track_locked(c.get("dialogue_track"))` is True.
   - **Output:** `{"title": str, "summary": str, "clip_count": int, "total_duration_sec": float, "dialogue_lock_active": bool, "dialogue_locked_clip_count": int}`.

2. **`_normalize_and_sync_job_record(raw: Mapping[str, Any]) -> Dict[str, Any]`** *(modify)*
   - Syncs `episode_id` (= `target_id` when `qkind == "episodes"`, else `str(doc.get("episode_id") or "")`), `title`, `summary`, `total_duration_sec` (`round(float(...), 2)`), `dialogue_lock_active` (`bool`), `dialogue_locked_clip_count` (`int`).
   - Syncs `progress["active_clip_index"]` with `progress["clip_current"]` and `progress["current_clip"]`, plus `progress["total_clips"]` with `progress["clip_total"]`.
   - Exposes top-level convenience fields `total_clips: int`, `active_clip_index: int`, `completed_clips_count: int` while keeping top-level `completed_clips: List[int]` untouched for backwards compatibility.

3. **`build_job_custom_metadata(job: Mapping[str, Any]) -> Dict[str, str]`** & **`_extract_index_summary_from_list_item(gcs, item)`** *(modify)*
   - Emit and parse the 6 new covering keys (`bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title`, `bj_done_clips`, `bj_act_clip`) in `summary`: `clip_count`, `total_duration_sec`, `dialogue_lock_active`, `title`, `completed_clips_count` (`Optional[int]`, `None` if `bj_done_clips` absent on legacy object), `active_clip_index`.

4. **`_ordered_active_fifo_ids(summaries: Sequence[Mapping[str, Any]]) -> List[str]`** & **`compute_fifo_queue_position(gcs, queue_kind, batch_job_id, *, queue_scope="all", summaries=None) -> Optional[int]`** *(new)*
   - Sorts active non-terminal items identically to `_hydrate_queue_jobs_for_display`:
     1. `ACTIVE_LEASED_STATES` ascending by `(queued_at or created_at, batch_job_id)`
     2. `QUEUED` ascending by `(queued_at or created_at, batch_job_id)`
     3. `PENDING_COMPILE` ascending by `(created_at, batch_job_id)`
   - Returns 1-indexed `int` position or `None` if terminal/not found. Accepts optional pre-fetched `summaries` so callers incur `0` extra GCS calls.

5. **`find_active_duplicate_job(gcs, queue_kind, channel_id, target_id, *, queue_scope="all", exclude_batch_job_id=None, summaries=None) -> Optional[Dict[str, Any]]`** *(new)*
   - Scans covering summaries (or pre-fetched `summaries`) for any job matching `channel_id.lower()`, `target_id`, `state in ACTIVE_NON_TERMINAL_STATES`, and `batch_job_id != exclude_batch_job_id`.
   - Returns the earliest matching summary enriched with `queue_position` & `fifo_position`, or `None` when no active entry exists (terminal `COMPLETED`/`FAILED`/`CANCELLED` entries are ignored).

6. **`enqueue_studio_episode_job(store, channel_id, manifest, *, source="studio", batch_job_id=None, max_transient_retries=DEFAULT_MAX_TRANSIENT_RETRIES, on_duplicate="return") -> Dict[str, Any]`** *(modify)*
   - Validates `on_duplicate in ("return", "raise")`.
   - Extracts normalized `cid` and candidate `raw_ep_id = str(manifest.get("episode_id") or "").strip()`.
   - Acquires `_get_enqueue_lock(bucket, "episodes", cid, raw_ep_id)` when `raw_ep_id` is non-empty.
   - **Pre-publish duplicate check:** Calls `find_active_duplicate_job(gcs, "episodes", cid, raw_ep_id)`. If found:
     - `on_duplicate == "raise"` -> raises `BatchQueueError("DUPLICATE_ACTIVE_JOB", ..., status_code=409, details={...})`.
     - `on_duplicate == "return"` -> hydrates existing job doc and returns idempotently (`ok=True, already_queued=True, duplicate=True, batch_job_id=..., state=..., channel_id=cid, episode_id=raw_ep_id, queue_position=pos, fifo_position=pos, job=existing_doc, message=...`) with **`0` GCS writes**.
   - **Validation & publish:** Calls `store.publish_episode_manifest(channel_id, manifest)` (runs full schema validation, FS-043 dialogue assembly, and GCS asset verification — failing fast before any queue write).
   - **Post-publish duplicate check** (if canonical `ep_id != raw_ep_id`): re-checks `find_active_duplicate_job`.
   - **Enriched metadata:** Computes `_compute_episode_manifest_metadata(normalized_ep)` and populates `episode_id`, `title`, `summary`, `clip_count`, `total_duration_sec`, `dialogue_lock_active`, `dialogue_locked_clip_count`, `total_clips`, `active_clip_index=0`, `completed_clips_count=0`.
   - **Atomic write & single post-write race-reconcile + position scan:** Writes via `_write_new_job_record(gcs, record)`. Lists `episodes` summaries once: if another process concurrently wrote an earlier active duplicate for `(cid, ep_id)`, deletes our loser ticket via `gcs.delete_object(obj_path, ignore_missing=True)` and returns the winner idempotently; otherwise computes exact `queue_position` from the same summary list and returns `ok=True, already_queued=False, duplicate=False, channel_id=cid, state="QUEUED", queue_position=pos, fifo_position=pos, message=f"Queued #{pos} in Batch Backlog — {cid}"`.

7. **`transition_compiled_job_to_queued(...)`** *(modify)*
   - When `qkind == "episodes"`, also populates enriched `_compute_episode_manifest_metadata(norm_m)` fields (`episode_id`, `title`, `summary`, `total_duration_sec`, `dialogue_lock_active`, `dialogue_locked_clip_count`) on the transitioned job record.

8. **`list_batch_queue_jobs(gcs, *, queue_kind=None, include_completed=True, limit=200, now_epoch=None, queue_scope="all", status_filter=None, channel_id=None) -> Dict[str, Any]`** *(modify)*
   - Validates `status_filter` against `VALID_STATUS_FILTERS` if non-empty (raises `BatchQueueError("INVALID_STATUS_FILTER", ..., status_code=400)` on invalid filter).
   - Computes global unfiltered `counts` AND global unfiltered `fifo_position` / `queue_position` map across ALL summaries before applying `status_filter` and `channel_id` display filters.
   - Populates both `fifo_position` and `queue_position` on every returned job dict.
   - Adds `"channels": sorted_distinct_channel_ids` and `"filters": {"status": norm_status, "channel_id": norm_cid}` to the response payload while preserving 100% of existing keys.

9. **`record_job_progress(gcs, job_path, *, lease_token, state, stage, label, completed_clips=None, lease_ttl_sec=DEFAULT_LEASE_TTL_SEC, **counters) -> Dict[str, Any]`** *(modify)*
   - Accepts `active_clip_index` (aliasing/syncing `clip_current`) and `total_clips` (aliasing/syncing `clip_total`) in `**counters`, alongside existing `clip_current`, `clip_total`, `window_current`, `window_total`.

10. **`release_job_for_session_soft_limit(gcs, job_path, *, lease_token, completed_clips=None, clip_current=None, clip_total=None) -> Dict[str, Any]`** *(new)*
    - Fenced CAS (`_assert_active_lease_fencing`) returning active job to `QUEUED` with preserved `queued_at` (head of FIFO) & merged `completed_clips`, cleared `lease`, `error=None`, `attempt_count = max(0, cur_att - 1)`, `outcome="SESSION_SOFT_LIMIT_HANDOFF"` appended to `attempts.history`, `progress.stage="queued_handoff"`.

11. **`reclaim_jobs_for_dead_worker(gcs, worker_id, *, queue_kind=None, queue_scope="all", now_epoch=None) -> Dict[str, Any]`** *(new)*
    - Scans active leased jobs (`state in ACTIVE_LEASED_STATES`) in the target `queue_kind`/`queue_scope`. Hydrates only active-leased objects (typically `0..1` object). For any job where `doc["lease"]["worker_id"] == worker_id` and not cancelled:
      - If `attempt_count < max_attempts`: fenced CAS to `QUEUED` preserving `queued_at` & `completed_clips`, clearing `lease`, appending `outcome="DEAD_WORKER_LEASE_RECLAIMED"`.
      - Else (`attempt_count >= max_attempts`): fenced CAS to `FAILED` (`error.code="WORKER_SESSION_DISCONNECTED_MAX_RETRIES"`).
    - Returns `{"ok": True, "worker_id": worker_id, "reclaimed_count": int, "failed_count": int, "reclaimed_job_ids": list, "failed_job_ids": list}`.

12. **`snapshot_queue_progress(gcs, queue_kind="episodes", *, queue_scope="all", now_epoch=None) -> Dict[str, Any]`** *(new)*
    - Lists covering summaries for `qkind` (`0` `get_json` reads when `bj_done_clips` present; cached fallback only for legacy objects missing `bj_done_clips`).
    - Returns:
      ```python
      {
          "queue_kind": qkind,
          "captured_at": iso,
          "completed_ids": Set[str],
          "failed_ids": Set[str],
          "cancelled_ids": Set[str],
          "clips_done_by_job": Dict[str, int],
          "eligible_gpu_count": int,
          "active_leased_count": int,
          "active_job": Optional[Dict[str, Any]],  # {batch_job_id, channel_id, episode_id, active_clip_index, clip_count, worker_id, state}
      }
      ```

13. **`compute_progress_delta(before_snap, after_snap, *, receipt=None) -> Dict[str, Any]`** *(new)*
    - Pure deterministic function:
      - `gcs_episodes_completed_delta = len(after_snap["completed_ids"] - before_snap["completed_ids"])`
      - `gcs_clips_checkpointed_delta = sum(max(0, after_cnt - before_snap["clips_done_by_job"].get(jid, 0)) for jid, after_cnt in after_snap["clips_done_by_job"].items())`
      - `receipt_episodes_completed = max(0, int((receipt or {}).get("jobs_completed") or 0))`
      - `receipt_clips_rendered = max(0, int((receipt or {}).get("clips_rendered") or 0))`
      - `episodes_completed_delta = max(gcs_episodes_completed_delta, receipt_episodes_completed)`
      - `clip_checkpoints_advanced_delta = max(gcs_clips_checkpointed_delta, receipt_clips_rendered)`
      - `made_progress = (episodes_completed_delta > 0) or (clip_checkpoints_advanced_delta > 0)`
    - Returns dict with all 7 keys above.

14. **`retry_batch_job(gcs, batch_job_id, *, queue_kind=None, reset_checkpoints=False, channel_store=None, validate_assets=True) -> Dict[str, Any]`** *(modify)*
    - Enforces `state in ("FAILED", "CANCELLED")` and manifest presence (or website submission payload).
    - Enforces duplicate-active guard via `find_active_duplicate_job(..., exclude_batch_job_id=existing["batch_job_id"])` -> raises `BatchQueueError("DUPLICATE_ACTIVE_JOB", ..., status_code=409)`.
    - For `qkind == "episodes"` when `has_valid_manifest and validate_assets`: reads `episode.json` and calls `(channel_store or ChannelGCSStore(gcs_store=gcs)).validate_episode_assets_on_gcs(ep_manifest)` (failing fast with `MISSING_ASSET` / `DIALOGUE_AUDIO_MISSING` before mutating GCS queue state!). Re-syncs enriched episode metadata (`title`, `summary`, `total_duration_sec`, `dialogue_lock_active`, `dialogue_locked_clip_count`) onto the retried record.
    - Resets `attempt_count=0`, `error=None`, `last_error=None`, `cancel_requested=False`, `completed_at=None`, fresh `queued_at`.
    - Computes and returns `queue_position` & `fifo_position`.

15. **`BatchQueueStore`** *(modify facade)*
    - Forward `status_filter` & `channel_id` in `list_batch_jobs`, `on_duplicate` in `enqueue_episode_job`, `reset_checkpoints` / `validate_assets` in `retry_batch_job`, and expose `release_for_soft_limit`, `reclaim_dead_worker`, `snapshot_progress`.

---

### Module 2: `platodoom/films_colab.py`

#### New Constants & Concurrency Primitives
- `DEFAULT_BATCH_AUTOCONTINUE_COOLDOWN_SEC: float = 45.0`
- `MIN_BATCH_AUTOCONTINUE_COOLDOWN_SEC: float = 30.0`
- `MAX_BATCH_AUTOCONTINUE_COOLDOWN_SEC: float = 60.0`
- `DEFAULT_BATCH_MAX_ZERO_PROGRESS_SESSIONS: int = 3`
- `BATCH_AUTOCONTINUE_CIRCUIT_OPEN_CODE: str = "BATCH_AUTOCONTINUE_CIRCUIT_OPEN"`
- `SUPERVISOR_ACTIVE_STATES: frozenset[str] = frozenset({"LAUNCHING_SESSION", "DRAINING_ACTIVE", "COOLDOWN"})`
- `_BATCH_LAUNCH_MUTEX = threading.Lock()` (serializes launch check + staging + slot activation without stalling status reads on `_BATCH_AUTORUN_LOCK`)
- `_BATCH_SUPERVISOR_TIMERS: Dict[str, Dict[str, float]] = {"episodes": {"session_started_mono": 0.0, "cooldown_deadline_mono": 0.0}, "swap": {"session_started_mono": 0.0, "cooldown_deadline_mono": 0.0}}`
- `_BATCH_COOLDOWN_WAKE_EVENTS: Dict[str, threading.Event] = {}` (allows `set_batch_colab_auto_continue(False)` to wake `COOLDOWN` immediately without falsely triggering `STOPPED_BY_USER`)

#### Functions to Add / Modify

1. **`_resolve_batch_colab_settings(config=None, env=None) -> Dict[str, Any]`** *(modify)*
   - Adds `"auto_continue_cooldown_sec"` (from `PLATODOOM_BATCH_AUTOCONTINUE_COOLDOWN_SEC` -> `batch.auto_continue_cooldown_sec` -> `45.0`, clamped to `[30.0, 60.0]`) and `"auto_continue_max_zero_progress_sessions"` (from `PLATODOOM_BATCH_MAX_ZERO_PROGRESS_SESSIONS` -> `batch.auto_continue_max_zero_progress_sessions` -> `3`, minimum `1`).

2. **`resolve_autocontinue_cooldown_sec(cooldown_sec=None, *, settings=None, allow_short_for_test=False) -> float`** *(new)*
   - If `cooldown_sec is None`: returns clamped `[30.0, 60.0]` value from `settings` (default `45.0`).
   - If explicit `cooldown_sec` provided: rejects `< 0.0` or `> 60.0` with `FilmsValidationError("INVALID_COOLDOWN_SEC", ..., status_code=400)`; enforces `>= 30.0` when `not allow_short_for_test` (live production Colab).

3. **`_acquire_batch_supervisor_flock(queue_kind, env=None) -> Optional[int]`** & **`_release_batch_supervisor_flock(fd)`** *(new)*
   - Non-blocking exclusive POSIX `fcntl.flock` at `<PLATODOOM_HOME>/locks/batch_supervisor_<queue_kind>.lock` (`0o600` file, `0o700` dir) enforcing cross-process `<= 1` supervisor per queue. Always released in `finally`.

4. **`_new_batch_worker_slot(queue_kind)`** & **`_recompute_aggregate_batch_state_locked()`** *(modify)*
   - Populates every canonical FS-044 telemetry key in §3.3 on both slots and top-level `_BATCH_AUTORUN_STATE`.
   - Preserves static idle values (`session_elapsed_sec=0.0`, `cooldown_remaining_sec=0.0`, unchanged `updated_at` when idle).

5. **`get_batch_colab_autorun_status(*, gcs: Optional[Any] = None) -> Dict[str, Any]`** *(modify)*
   - Under `_BATCH_AUTORUN_LOCK`: deep-copies `_BATCH_AUTORUN_STATE`.
   - For each slot (and mirrored aggregate): ONLY when `supervisor_state in {"LAUNCHING_SESSION", "DRAINING_ACTIVE"}` and `_BATCH_SUPERVISOR_TIMERS[qk]["session_started_mono"] > 0`, computes `session_elapsed_sec = round(max(0.0, time.monotonic() - start_mono), 2)`; ONLY when `supervisor_state == "COOLDOWN"` and `cooldown_deadline_mono > 0`, computes `cooldown_remaining_sec = round(max(0.0, cooldown_deadline_mono - time.monotonic()), 2)`.
   - When optional `gcs` is passed (outside lock): queries `snapshot_queue_progress(gcs, "episodes")` (`0` `get_json` reads) to overlay live `active_channel_id`, `active_episode_id`, `active_clip_index`, `active_clip_total` (supporting `EC-13` local server restart visibility while a remote Colab worker drains!).

6. **`set_batch_colab_auto_continue(enabled: bool, *, queue_kind: Optional[str] = None) -> Dict[str, Any]`** *(new)*
   - Atomically updates `auto_continue` on targeted slot(s) and aggregate under `_BATCH_AUTORUN_LOCK`.
   - If disarming (`enabled=False`) while a slot is in `COOLDOWN`, signals its `_BATCH_COOLDOWN_WAKE_EVENTS[qk]` so it exits `COOLDOWN` cleanly to `PAUSED_BACKLOG_REMAINING` with `0` further launches.
   - Returns `get_batch_colab_autorun_status()`.

7. **`stop_batch_colab_autorun(*, queue_kind=None, wait_sec=0.0) -> Dict[str, Any]`** *(modify)*
   - Under `_BATCH_AUTORUN_LOCK`: immediately sets `auto_continue = False` on targeted slot(s) and aggregate; sets `_BATCH_CANCEL_EVENTS[qk]` (and `_BATCH_COOLDOWN_WAKE_EVENTS[qk]`, `_BATCH_SEQUENCE_CANCEL_EVENT`), immediately waking any `COOLDOWN` sleep in `< 50 ms`; sets `state="stopping"` on active slots (supervisor finalizes to `supervisor_state="STOPPED_BY_USER"`, `state="stopped"`, `active=False`); if a slot was idle/non-active, ensures `auto_continue=False`.
   - Joins worker threads up to `wait_sec` and returns `get_batch_colab_autorun_status()`.

8. **`run_selenium_colab_batch_worker(..., manage_slot_lifecycle: bool = True) -> Dict[str, Any]`** *(modify)*
   - When `manage_slot_lifecycle=False`, suppresses flipping `active=False` or writing terminal `state`/`finished_at` directly to `_BATCH_AUTORUN_STATE` (still emits live `cell_current`, `cell_total`, `kernel_state`, `output_tail`, `colab_url`, `receipt`, `message` and invokes `state_callback`), eliminating Trap T-03.

9. **`_run_single_queue_supervisor(...)`** *(new internal supervisor loop)*
   - Executes the exact §2.3 state machine:
     - Holds advisory flock for duration of run (`finally` releases flock and clears `_BATCH_SUPERVISOR_TIMERS[qk]`).
     - Re-stages fresh notebook with fresh `worker_id` and updated `preload_turbo_lora` for Session `>= 2`.
     - Captures `before_snap = snapshot_queue_progress(gcs, qk)` before each session.
     - Runs `target_runner` (passing `manage_slot_lifecycle=False` if supported by signature, plus throttled `state_callback` refreshing `active_channel_id`/`active_episode_id`/`active_clip_index`/`active_clip_total` from GCS).
     - On exit: checks `cancel_event.is_set()` -> `STOPPED_BY_USER`; else runs `reclaim_jobs_for_dead_worker` (when `not ok` or `receipt is None`) + `reclaim_or_fail_expired_leases`; captures `after_snap` + `demand_post`; computes `delta = compute_progress_delta(before_snap, after_snap, receipt=receipt)`; updates cumulative counters; applies the §2.3 truth table (`COMPLETED_EMPTY` / `PAUSED_BACKLOG_REMAINING` / `HALTED_CIRCUIT_OPEN` / `COOLDOWN` -> re-check demand -> Session `#N+1`).

10. **`launch_conditional_batch_on_colab(store, *, mode="autorun", queue_filter=None, headless=False, config=None, repo_dir=None, env=None, worker_fn=None, drive_sync_fn=None, auto_continue=False, cooldown_sec=None, max_zero_progress_sessions=None, cooldown_wait_fn=None) -> Dict[str, Any]`** *(modify)*
    - Acquires `_BATCH_LAUNCH_MUTEX` around launch check + demand inspection + staging + atomic slot activation.
    - **Idempotent Single-Supervisor Check (`autorun` mode):** Before staging or launching, checks if any targeted queue slot is already active (`active == True` or `supervisor_state in SUPERVISOR_ACTIVE_STATES`) OR its cross-process flock is held by another local process. If active: does NOT call `stop_batch_colab_autorun` and does NOT launch a second Colab session — returns `{"ok": True, "mode": "autorun", "noop": False, "already_running": True, "launched": [], "staged": [], "demand": demand, "message": "...", "batch_autorun": get_batch_colab_autorun_status()}`!
    - **Empty-Queue Guard (`EC-01` & `EC-13`):** Refuses immediately (`noop=True`, `launched=[]`, `0` Colab GPUs booted). Preserves exact legacy message `"Both batch queues are empty — no Colab GPU launched"` when `qfilter == "all"` and `active_leased_count == 0`; sets `"remote_active": True` when `eligible_gpu_count == 0` and `active_leased_count > 0`.
    - **Clean Launch:** Resets run counters / prior `HALTED_CIRCUIT_OPEN` state, sets `slot["active"] = True`, `supervisor_state = "LAUNCHING_SESSION"`, `auto_continue = bool(auto_continue)` atomically under `_BATCH_AUTORUN_LOCK`, and launches `_run_single_queue_supervisor` (single, parallel, or sequential based on `max_concurrent_sessions`).

---

### Module 3: `platodoom/batch_orchestrator.py`

1. **`resolve_batch_orchestrator_config(config=None, env=None)`** *(modify)*
   - Adds `"auto_continue_cooldown_sec"` (default `45.0`, clamped `[30.0, 60.0]`, env `PLATODOOM_BATCH_AUTOCONTINUE_COOLDOWN_SEC`) and `"auto_continue_max_zero_progress_sessions"` (default `3`, env `PLATODOOM_BATCH_MAX_ZERO_PROGRESS_SESSIONS`).
2. **`run_batch_orchestrator_tick(..., auto_continue: bool = False, cooldown_sec: Optional[float] = None, max_zero_progress_sessions: Optional[int] = None, sleep_fn: Optional[Callable[[float], None]] = None)`** *(modify)*
   - When `auto_continue=False`: preserves 100% of existing single-tick & `--social-safety-check` (`recheck_after_exit=True`) behavior untouched.
   - When `auto_continue=True`: runs deterministic multi-session continuation loop under the held POSIX `fcntl.flock` using shared `snapshot_queue_progress`, `compute_progress_delta`, `reclaim_jobs_for_dead_worker`, `reclaim_or_fail_expired_leases`, bounded `30–60 s` cooldown (`sleep_fn or time.sleep`), post-cooldown empty check, and `3`-consecutive zero-progress circuit breaker returning `status="HALTED_CIRCUIT_OPEN"`, `error_code="BATCH_AUTOCONTINUE_CIRCUIT_OPEN"`, `circuit_open=True`, `last_failures=[...]`, `exit_code=1`, `ok=False`, `0` further launches.
   - Clean drain to empty queue returns `status="COMPLETED"`, `supervisor_state="COMPLETED_EMPTY"`, `circuit_open=False`, `exit_code=0`, `ok=True`.
3. **`build_batch_cli_parser` & `run_batch_cli`** *(modify)*
   - Adds `--auto-continue` (`action="store_true"`) and `--cooldown-sec` (`type=float`, default `None`, strictly validated in `[30.0, 60.0]` when provided).

---

### Module 4: `scripts/batch_cron_orchestrator.py`

1. **`build_cron_parser` & `main`** *(modify)*
   - Adds `--auto-continue` (`action="store_true"`) and `--cooldown-sec` (`type=float`, default `None`, validated in `[30.0, 60.0]` via `parser.error(...)` if out of range).
   - Forwards `auto_continue=bool(args.auto_continue)` and `cooldown_sec=args.cooldown_sec` into `run_batch_orchestrator_tick(...)`.

---

### Module 5: `notebooks/MiniMax_H3_Episode_Batch.ipynb`

> **Strict Structural Invariants (NB-04):** Keep exactly `6` cells (1 markdown + 5 code), `outputs: []` and `execution_count: null` on every cell, valid Python AST per code cell, all 9 stampable `@param` fields in Cell 1, zero hardcoded secrets (`_assert_notebook_has_no_hardcoded_secrets`), and place ALL Cell 1 queue/receipt helpers **above** `GCS_CLIENT = HeadlessGCSColabClient` so headless HTTP interop tests execute cleanly without GPU/torch.

#### Cell 1 Edits
1. **`build_job_custom_metadata(job)`:** Mirror exact 6 new `bj_*` keys (`bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title`, `bj_done_clips`, `bj_act_clip`) from `batch_queue.py`.
2. **`_sync_job_fields(doc)`:** Mirror `episode_id`, `title`, `summary`, `total_duration_sec`, `dialogue_lock_active`, `dialogue_locked_clip_count`, `total_clips`, `active_clip_index`, `completed_clips_count`, and `progress["active_clip_index"]`.
3. **`update_job_progress_fenced(...)`:** Accept optional `active_clip_index: int | None = None` and `total_clips: int | None = None`, keeping them synced with `clip_current` and `clip_total`.
4. **`class SessionSoftLimitReached(RuntimeError)` & `release_job_for_session_soft_limit_fenced(gcs_client, job_path, *, lease_token, completed_clips=None, clip_current=None, clip_total=None) -> dict`:** Exact fenced CAS parity with `batch_queue.release_job_for_session_soft_limit` (preserves `queued_at` & `completed_clips`, clears `lease`, restores `attempt_count = max(0, cur_att - 1)`, appends `outcome="SESSION_SOFT_LIMIT_HANDOFF"`).
5. **`emit_batch_receipt_and_unassign(..., jobs_handed_off: int = 0)`:** Adds `"jobs_handed_off"` and `"session_soft_limit_sec"` to `PLATODOOM_BATCH_RECEIPT_JSON:<json>` emitted immediately before `google.colab.runtime.unassign()`.

#### Cell 5 Edits
1. Initialize `jobs_handed_off = 0` alongside `jobs_completed`, `jobs_failed`, `jobs_requeued`, `total_clips_rendered`.
2. Add `soft_limit_triggered = False` per `while True:` iteration and define `_check_mid_episode_soft_limit(next_clip_index: int) -> None` checking `(time.monotonic() - SESSION_START_MONOTONIC) >= float(SESSION_SOFT_LIMIT_SEC)` -> calling `release_job_for_session_soft_limit_fenced(...)` -> raising `SessionSoftLimitReached(...)`.
3. Invoke `_check_mid_episode_soft_limit`:
   - In `seg["kind"] == "single"`: strictly **after** `if reuse_ok: ... continue` (so verified checkpoints skip cleanly) and **before** staging/rendering `seg_clip`.
   - In `seg["kind"] == "chain"`: inside `for pos in range(plan["resume_pos"], len(plan_clips)):` right after `hb.raise_if_aborted()` and **before** rendering un-checkpointed relay clip `pos` (preserving Clips `0..pos-1` already checkpointed in GCS!).
4. Catch `except SessionSoftLimitReached as soft_exc:` **before** `except Exception as exc:`: increment `jobs_handed_off += 1`, set `stop_reason = "session_soft_limit"`, set `soft_limit_triggered = True`.
5. After `finally:` cleans up `hb.stop()`, `staged_comfy_files`, and `job_work_dir`, execute `if soft_limit_triggered: break`, flowing directly into `emit_batch_receipt_and_unassign(..., jobs_handed_off=jobs_handed_off)` -> immediate `runtime.unassign()` (`0` idle GPU minutes).
6. **Preserve Verified Existing Capabilities:** Mid-run GCS re-query (`claim_next_fifo_job` each iteration), complete per-episode cross-channel isolation (aspect/resolution, render profile, lazy LoRA loading, music bed, FS-042 `39f`/`51m` relay chaining, FS-043 Voice Studio dialogue guides + 48 kHz re-mux), and per-episode failure isolation (`StructuralJobError` -> `FAILED` + immediate advance to next FIFO job).

---

### Module 6: `tests/test_fs044_part5_batch_backlog_and_autocontinue.py`

Comprehensive live-runtime verification suite (real HTTP/linearizable GCS store, real threads, real POSIX locks, real AST & inline execution of `MiniMax_H3_Episode_Batch.ipynb` Cells 1 & 5) covering:

| Test Group | Requirements Verified | Concrete Assertions |
|---|---|---|
| **G1: Cross-Channel Enqueue, Metadata, FIFO Order & Filtering** | `§7.1`, `§7.2.2`, `§7.2.3`, `§10 #8` | Enqueue across 3 channels (`red-blue-surrealism` w/ FS-043 Voice Studio dialogue lock + FS-042 chained clips, `knightcore` non-verbal `16:9`, `ice` `base_20step`). Verify exact `channel_id`, `episode_id`, `title`, `clip_count`, `total_duration_sec`, `render_profile`, `dialogue_lock_active`, `queue_position` (`#1, #2, #3`), `0` `get_json` covering metadata keys (`< 650 B`), `status_filter` (`active`/`failed`/`completed`/`all`), `channel_id` filter preserving global `queue_position` & unfiltered `counts`. |
| **G2: Duplicate Protection, Pre-Enqueue Fail-Fast, Cancel & Asset-Revalidated Retry** | `§7.1.2`, `§7.1.5`, `EC-03`, `EC-04`, `EC-10`, `EC-11` | Duplicate enqueue on `QUEUED` and `RENDERING` episode returns idempotently (`already_queued=True`, existing `batch_job_id` & `queue_position`, `0` duplicate jobs, `episode.json` untouched) + concurrent thread race leaves strictly `1` active job; re-enqueue succeeds after `COMPLETED`/`FAILED`/`CANCELLED`; invalid overflowing dialogue fails fast before GCS publish or queue insert; `cancel_batch_job` on `#2` does not disturb `#1` (`RENDERING`); `retry_batch_job` fails fast with `MISSING_ASSET` / `DIALOGUE_AUDIO_MISSING` when an asset is deleted from GCS, succeeds when assets exist with reset `attempt_count=0`, `error=None`, and fresh `queue_position`, and rejects duplicate active retry (`409`). |
| **G3: Supervisor Empty-Queue Guard, Single-Supervisor Lock & Remote Worker (`EC-01`, `EC-13`, `EC-14`)** | `§7.2.4`, `§7.3.4`, `EC-01`, `EC-13`, `EC-14` | Empty queue returns `noop=True`, `0` launches, exact legacy message; rapid concurrent double-start returns `already_running=True` with strictly `1` active supervisor (`0` kills, `0` duplicate launches); remote leased job reports `remote_active=True`, `0` duplicate launches, and live `active_channel_id`/`active_episode_id`/`active_clip_index` via `get_batch_colab_autorun_status(gcs=gcs)`. Verify two consecutive idle `get_batch_colab_autorun_status()` snapshots are strictly `==`. |
| **G4: Multi-Session Auto-Continue, Cooldown, Mid-Run Growth & Stop Disarm** | `§7.3.1`, `§7.3.4`, `§8`, `§10 #9`, `EC-02`, `EC-06`, `EC-07`, `EC-09` | (a) Simulated `session_soft_limit` exit after Episode 1/3 with `auto_continue=True` -> waits `45.0 s` (verified via `cooldown_wait_fn` in `[30.0, 60.0]`) -> boots Session 2 -> picks up mid-run Episode 4 added during Session 2 -> reaches `eligible_count == 0` -> transitions to `COMPLETED_EMPTY` with `0` further launches. (b) Simulated mid-episode VM crash after Clips `1..3` (no receipt, unexpired dead-worker lease!) -> `reclaim_jobs_for_dead_worker` reclaims cleanly -> `compute_progress_delta` detects `+3` clips -> resets zero-progress counter -> Session 2 resumes at Clip 4. (c) `stop_batch_colab_autorun()` during `COOLDOWN` wakes in `< 100 ms`, disarms `auto_continue=False`, transitions to `STOPPED_BY_USER`, `0` further launches, checkpoints & queued items intact. (d) `auto_continue=False` stops in `PAUSED_BACKLOG_REMAINING` after Session 1. |
| **G5: 3-Strike Zero-Progress Circuit Breaker & Orchestrator CLI** | `§1.3 F-02`, `§7.3.4`, `§10 #9`, `EC-08` | Both `films_colab.py` supervisor AND `batch_orchestrator.py` (`auto_continue=True`) hit 3 consecutive `COLAB_SESSION_LIMIT` / `COLAB_AUTH_EXPIRED` zero-progress launches -> immediately trip `HALTED_CIRCUIT_OPEN` / `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`, `circuit_open=True`, `len(last_failures) == 3`, `0` 4th launch. Progress on Attempt 2 resets counter cleanly so 2 failures + 1 progress + 2 failures does NOT prematurely trip! Manual re-start clears circuit breaker cleanly. CLI `--auto-continue` & `--cooldown-sec` validation (`< 30` or `> 60` rejected). |
| **G6: `MiniMax_H3_Episode_Batch.ipynb` Structural, Cross-Channel Isolation, Soft-Limit Handoff & Unassign Verification** | `§7.3.1..7.3.3`, `§10 #11`, `EC-05`, `EC-06`, `EC-12` | (a) Structural AST + 6-cell + empty-outputs + 9 `@param` + zero-secrets check. (b) Execute Cell 1 inline client against live HTTP fake GCS: verify 25-key `bj_*` preservation across claim/progress/handoff/complete, `active_clip_index`/`total_clips` updates, `release_job_for_session_soft_limit_fenced` restoring `attempt_count` and preserving `queued_at` + `completed_clips`, and `emit_batch_receipt_and_unassign(..., jobs_handed_off=1)` invoking mock `google.colab.runtime.unassign()` immediately after flushing `PLATODOOM_BATCH_RECEIPT_JSON`. (c) AST & execution verification of Cell 5: mid-episode soft-limit checks before standalone and relay-chain clips, `except SessionSoftLimitReached` handling before `except Exception`, per-episode cross-channel isolation across `red-blue-surrealism` (dialogue-locked) vs `knightcore` (`16:9` non-verbal) vs `ice` (`base_20step`), per-episode failure isolation (`StructuralJobError` -> `FAILED` + advance), and immediate `queue_empty` -> `runtime.unassign()`. |

---

## 5. Module Dependency Graph & Implementation Execution DAG

### 5.1 Module Dependency Graph (Strictly Acyclic, Cold-Import Safe)

```mermaid
flowchart LR
    Cron["scripts/batch_cron_orchestrator.py"] --> Orch["platodoom/batch_orchestrator.py"]
    Orch --> BQ["platodoom/batch_queue.py"]
    Orch --> FC["platodoom/films_colab.py"]
    FC -. "lazy import inside launch/supervisor" .-> BQ
    BQ -. "lazy import inside metadata & retry helpers" .-> CH["platodoom/channels.py (read-only)"]
    BQ --> GCS["platodoom/gcs_storage.py (read-only)"]
    NB["notebooks/MiniMax_H3_Episode_Batch.ipynb<br/>(Colab inline client — wire-compatible with batch_queue.py)"] -. "GCS JSON + 25 bj_* wire protocol" .-> BQ
    Films["platodoom/films.py (Part 6 deferred — read-only)"] -. "backwards-compatible caller" .-> BQ
    Films -. "backwards-compatible caller" .-> FC
```

### 5.2 Implementation Execution DAG (Stage 3 Single-Owner Roadmap)

```mermaid
flowchart TD
    P1["Phase 1 (Sequential Foundation)<br/>platodoom/batch_queue.py<br/>Enriched metadata, 25 bj_* keys, global FIFO position,<br/>status/channel filters, atomic duplicate guard,<br/>asset-revalidated retry, soft-limit handoff,<br/>dead-worker reclaim, progress snapshot & delta"]

    P2A["Phase 2A (Parallelizable Track)<br/>platodoom/films_colab.py<br/>Single-supervisor mutex & flock, Auto-Continue<br/>state machine, 30-60s cooldown, 3-strike circuit breaker,<br/>manage_slot_lifecycle, disarm/stop, live telemetry"]

    P2B["Phase 2B (Parallelizable Track)<br/>platodoom/batch_orchestrator.py &<br/>scripts/batch_cron_orchestrator.py<br/>CLI/cron --auto-continue & --cooldown-sec,<br/>shared progress-delta loop & 3-strike circuit breaker"]

    P2C["Phase 2C (Parallelizable Track)<br/>notebooks/MiniMax_H3_Episode_Batch.ipynb<br/>Cell 1 bj_* & _sync_job_fields parity, soft-limit<br/>handoff helper, receipt jobs_handed_off;<br/>Cell 5 clip/relay soft-limit checks & clean break"]

    P3["Phase 3 (Integration & Live Verification)<br/>tests/test_fs044_part5_batch_backlog_and_autocontinue.py<br/>Execute new Part 5 suite + full regression matrix"]

    P1 --> P2A
    P1 --> P2B
    P1 --> P2C
    P2A --> P3
    P2B --> P3
    P2C --> P3
```

#### Exact Stage 3 Execution Steps & Verification Gates

1. **Step 1 — `platodoom/batch_queue.py` (Foundation):**
   - Implement all §4 Module 1 edits cleanly.
   - **Gate 1:** Run `pytest tests/test_batch_storage_and_compiler.py tests/test_fs042_part1_relay_grid_and_caps.py` (confirm 100% green and `<= 50 ms` import time).
2. **Step 2 — `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Independent Tracks — Disjoint Files):**
   - **Track 2A (`films_colab.py`):** Implement §4 Module 2 supervisor, mutex/flock, telemetry, and `manage_slot_lifecycle`.
   - **Track 2B (`batch_orchestrator.py` + `scripts/batch_cron_orchestrator.py`):** Implement §4 Modules 3–4 Auto-Continue loop and CLI flags.
   - **Track 2C (`notebooks/MiniMax_H3_Episode_Batch.ipynb`):** Update Cell 1 and Cell 5 cleanly via JSON manipulation preserving 6 cells, `outputs: []`, valid AST, 9 `@param`s, and zero secrets.
   - **Gate 2:** Run `pytest tests/test_batch_architecture_and_ui.py tests/test_fs035_social_full_parity.py tests/test_fs037_part1_image_studio_engine.py tests/test_fs041_part1_voice_studio_contracts_and_store.py tests/test_fs042_part4_scalable_episode_assembly.py tests/test_fs043_part4_colab_audio_guided_rendering.py` (confirm 0 regressions across all 8 existing suites!).
3. **Step 3 — Part 5 Verification Suite (`tests/test_fs044_part5_batch_backlog_and_autocontinue.py`):**
   - Author and execute all 6 test groups (G1–G6) covering every `{correct required outputs}` target in FS-044 Part 5 (`§10 #8 backend, #9, #11`, `EC-01..EC-14`).
   - **Final Verification Gate (All 9 Suites 100% Green + Scope Audit):**
     ```bash
     pytest -v \
       tests/test_fs044_part5_batch_backlog_and_autocontinue.py \
       tests/test_batch_storage_and_compiler.py \
       tests/test_batch_architecture_and_ui.py \
       tests/test_fs035_social_full_parity.py \
       tests/test_fs037_part1_image_studio_engine.py \
       tests/test_fs041_part1_voice_studio_contracts_and_store.py \
       tests/test_fs042_part1_relay_grid_and_caps.py \
       tests/test_fs042_part4_scalable_episode_assembly.py \
       tests/test_fs043_part4_colab_audio_guided_rendering.py
     git diff --name-only
     ```
     Confirm `git diff --name-only` touches strictly the 5 owned Part 5 production files + `tests/test_fs044_part5_batch_backlog_and_autocontinue.py` (zero unintended edits to `platodoom/films.py`, `platodoom/config.py`, or any Part 1–4 / Part 6 files).

---

## 6. Forward-Compatibility Contract for Part 6 (`platodoom/films.py` — Deferred)

Part 6 (`scan-plan-implement-fs044-part6.mts`) will wire the Studio HTTP endpoints and **Batch Backlog** UI directly onto Part 5's exported Python contracts with zero backend refactoring:

| Part 6 Studio Action / Route | Part 5 Function & Contract Consumed |
|---|---|
| `POST /api/channels/<cid>/batch/enqueue` & `POST /api/batch/enqueue` | `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio")` -> returns `queue_position`, `fifo_position`, `channel_id`, `already_queued`, `duplicate`, `message`, enriched `job`. |
| `GET /api/batch/queue?status=active&channel_id=...` | `list_batch_queue_jobs(gcs, queue_kind="episodes", status_filter=..., channel_id=...)` -> returns globally positioned items, unfiltered `counts`, distinct `channels`. |
| `GET /api/batch/status` | `get_batch_colab_autorun_status(gcs=gcs)` + `inspect_queues_demand(gcs)` -> returns complete `supervisor_state`, `auto_continue`, `session_number`, `session_elapsed_sec`, `session_soft_limit_sec`, `episodes_completed_this_run`, `consecutive_zero_progress`, `circuit_open`, `circuit_reason`, `last_failures`, `cooldown_remaining_sec`, `active_channel_id`, `active_episode_id`, `active_clip_index`, `active_clip_total`. |
| `POST /api/batch/launch` (`{mode, queue_kind, auto_continue}`) | `launch_conditional_batch_on_colab(store, ..., auto_continue=bool(body.get("auto_continue", False)))` -> idempotent single-supervisor start, empty-queue refusal, continuous draining. |
| `POST /api/batch/auto-continue` (or toggle) | `set_batch_colab_auto_continue(bool(body["auto_continue"]), queue_kind=...)`. |
| `POST /api/batch/stop` | `stop_batch_colab_autorun(queue_kind=..., wait_sec=1.0)` -> immediate disarm + `STOPPED_BY_USER`. |
| `POST /api/batch/jobs/<id>/cancel` & `/retry` | `cancel_batch_job(...)` & `retry_batch_job(...)` (asset-revalidated, duplicate-guarded, returns `queue_position`). |

