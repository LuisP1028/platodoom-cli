# Refined Specification (Auto-Bridged Stage 1 for FS-044 Part 5 Run `20261228T034603-869-9m5p`)

## Active FS-044 Part 5 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T034603-869-9m5p/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 5 plan (`wayfinder/20261228T034603-869-9m5p/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/MiniMax_H3_Episode_Batch.ipynb` & Part 5 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 5 code stays cleanly on `agent/plan-20261228T034603-869-9m5p` for human review and merge before running `scan-plan-implement-fs044-part6.mts`.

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

## Seed Specification (`functional_specification_044.md`)
# Functional Specification 044: AFK Factory & Colab Serving Lifecycle Resilience, Cross-Channel Episode Batch Backlog Draining & Clip Dialogue UI Declutter

**Document ID:** `functional_specification_044`  
**Status:** Finalized Pure Functional Requirements Specification — Implementation-Free Handoff (`{sufficient}` — `DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` — Google Colab Dual-Engine Serving Notebook Lifecycle (Manual & Headless), AFK Software Factory Daemon & Multi-Round Polish Loop, Worktree & Blackboard Harness Lifecycle, Telegram Operator Control Plane, Live Vision Capability Boundary, Outer-Loop RSI Queue/Failure Hygiene, Local `platodoom films` Cross-Channel Episode Batch Backlog Control Plane, `{FIFO Batch Notebook}` Multi-Session Draining Lifecycle, and Episode Studio Clip Voice/Dialogue Interface  
**Builds On & Evolves:**
- [functional_specification_023.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_023.md) (Standalone AFK RSI Loop & Warm-GPU Borrow Discipline)
- [functional_specification_026.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_026.md) (Native AFK Software Factory Daemon, Multi-Round Polish Loop, Telegram Control Plane & Automatic Post-Turn RSI)
- [functional_specification_029.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_029.md) (Native Engine Lifecycle Ownership / Zero Artificial Boot Timers)
- [functional_specification_032.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_032.md) (Interactive Manual vs. Background Colab Launch Selection & Engine-Native `vLLM` / `llama.cpp` Memory and Context Sizing)
- [functional_specification_034.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_034.md) (`platodoom films` Utility-Only Local Studio UI Architecture)
- [functional_specification_035.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_035.md) (`{Public TikTok-Style Website}` Submission Queueing & On-Demand Batch Compatibility — public `<= 15s` single-clip bounds remain strictly unchanged)
- [functional_specification_042.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_042.md) (Unlimited Clips, Unlimited `39f`/`51m` Chaining, Per-Clip Checkpointing & Scalable `1..N` Episode Assembly)
- [functional_specification_043.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_043.md) (Voice Studio Hardening, Character↔Voice Linking & Per-Clip Audio-Guided Dialogue Lock)
- *(Incorporates all functional requirements previously scoped in [functional_specification_045.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_045.md) as Domain 6 / `§7`.)*

**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`) and `RULE[user_global]`.

**Live Production Telemetry Audited Prior to Specification (`2026-12-25` through `2026-12-27`):**
- Live AFK Factory & Outer-Loop RSI production runs on `LuisP1028/demo-app` and `LuisP1028/demo-app2` backed by a manually launched Google Colab NVIDIA L4 (`22.03 GiB` VRAM, `52.96 GiB` host RAM, `llama.cpp` `Q4_K_M`, `73,728`-token context, `qwen4-obliteratus-35b`, `vision=false`).
- Observed live failure counts & artifacts audited on disk:
  - **177** AFK run directories created on `2026-12-27`, including a sustained 90-minute retry storm creating **2 failed empty run folders per minute** and sending repeated Telegram `"⏸ Queued"` notifications after Google Colab terminated the GPU VM for inactivity.
  - **2** consecutive Round-2 multi-round crashes (`2026-12-27T21:50:39Z` on `demo-app2`, `2026-12-27T22:10:56Z` on `demo-app`) failing with `[Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'` immediately after Round-1→Round-2 worktree reset, followed by unconditional worktree & branch deletion that discarded the finished Round-1 website build.
  - **17** consecutive deferred Outer-Loop RSI retry attempts (`qq-de6de062fcbb07` for `imp-20261227T215506-131-f654`) hammering an offline Colab provider during active cooldown.
  - **14+** consecutive automated headless cold-boot attempts hitting Google Colab's `"Too many sessions"` account-level quota wall in rapid succession (`20:55Z–21:06Z`), plus **2** earlier cold-boot failures (`2026-12-25`) where the standard `vLLM` runtime rejected native automatic context sizing (`--max-model-len auto / -1`).
  - Live Outer-Loop RSI self-improvement report (`imp-20261227T211229-849-bbb0/proposals.json`) independently classifying these three infrastructure faults as deterministic harness defects outside skill-prompt scope.
- Primary-source Google Colab Pro+ documentation audit (`2026-12-27`): Google Colab **Background Execution** (up to 24 hours on Pro+ with active compute units) applies **exclusively while a notebook cell is actively executing**; once the final cell finishes and returns, standard idle-inactivity reclamation disconnects and recycles the runtime regardless of background OS processes serving network traffic.

---

## 1. Executive Summary, Root-Cause Inventory & Feasibility Pushback Gate

### 1.1 Core Desired `{functionality}`
Harden the end-to-end **Google Colab Serving ↔ AFK Software Factory ↔ Outer-Loop RSI** lifecycle so long-running autonomous AFK builds and RSI loops survive real-world cloud runtime conditions without silent disconnects, self-inflicted multi-round harness crashes, runaway offline retry storms, Telegram alert spam, or silent loss of completed work:

1. **Active Serving Execution in Google Colab (Sanctioned Inactivity Prevention):** Keep a genuine, active foreground serving-supervision loop running inside the Colab notebook while the inference server is live so Google Colab (including Pro+ Background Execution) recognizes active kernel execution instead of reclaiming the VM for "inactivity" while AFK RSI is actively querying the model.
2. **Multi-Round Worktree & Blackboard Harness Integrity:** Guarantee that worktree cleans/resets between polish rounds never cause missing-directory (`ENOENT`) failures when re-creating harness shims (`blackboard`, `context-manifest`), and validate executable harness readiness before dispatching any agent.
3. **Completed-Work Preservation on Infrastructure & Late-Stage Faults:** Prevent unconditional turn cleanup from silently destroying verified implementation commits produced in an earlier round when a subsequent polish round, review gate, or cloud GPU drops due to an infrastructure error or exhausted polish rounds.
4. **Provider Cooldown Enforcement, Outage Circuit Breakers & Telegram Alert Discipline:** Strictly enforce provider cooldowns across AFK work dispatch, periodic catch-up scans, and deferred RSI quota queues; halt runaway cold-boot loops against terminal account quota errors (`"Too many sessions"`) or incompatible runtime binaries; and emit **at most one** Telegram outage alert per outage episode (plus one clean recovery notice when Colab reconnects).
5. **Live Runtime Vision Truthfulness & Zero-Fallback Text-Only GUI Completion:** Evaluate GUI vision capability strictly against the **live connected endpoint's reported vision status** (`vision` / `input_modalities`) rather than static catalog metadata. When the live Colab model is text-only (`vision: false`), complete the entire GUI build, Playwright E2E, Stage C Satisfaction Judge, and Exploratory QA cleanly on that text-only Colab model with **`0` image payloads sent** and **`0` cross-provider fallbacks** — judging from Playwright's rich structured live evidence and transparently disclosing in the verdict and PR summary that pixel-level screenshot inspection was skipped.
6. **Outer-Loop RSI Outage Deduplication & Backoff Hygiene:** Prevent duplicate identical outage failures from flooding unreviewed RSI failure logs or firing runaway deferred retry attempts while the underlying provider is offline.
7. **Cross-Channel Episode Batch Backlog Queue, Continuous Multi-Session Colab Draining & Clip Dialogue UI Declutter (`platodoom films`):** Enable operators in local `platodoom films` Studio to author `1..N` episodes across any combination of channels, publish and add them into one unified cross-channel FIFO backlog in `{GCS Single Source of Truth}`, monitor and manage all waiting/running/failed/completed episodes from a single **Batch Backlog** control surface, continuously drain the entire backlog across bounded `<= 10h` warm `{FIFO Batch Notebook}` sessions via Auto-Continue (protected by a 3-consecutive zero-progress circuit breaker and zero-idle GPU unassignment), and declutter Episode Studio clip cards so `Dialogue Track (Voice Studio)` is the sole primary voice workflow without competing legacy `<Audio 1..3>` bars.

### 1.2 Verified Production `{errors}` Inventory

| Defect ID | Observed Live Symptom | Verified Root Cause | Impact on End-to-End `{functionality}` |
|---|---|---|---|
| **ERR-01** | Google Colab disconnected the manually launched L4 VM for *"inactivity"* mid-AFK-RSI session even while agents were actively sending inference requests. | The serving notebook launched the inference engine and public tunnel as background OS processes, then printed readiness and **returned/exited the final notebook cell**. Google Colab's idle monitor (including Pro+ Background Execution) tracks active Jupyter cell execution, not background daemon network traffic. | Mid-run cloud GPU termination kills active AFK builds and triggers downstream outage cascades. |
| **ERR-02** | Every multi-round polish transition (Round 1 → Round 2) crashed instantly with `[Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'` on both `demo-app2` and `demo-app`. | Between Round 1 and Round 2, resetting/cleaning the worktree deleted `.sandcastle/bin/` from disk; Round 2 then relied on an in-memory "directory already created" cache that skipped directory creation before writing the `blackboard` shim. | 100% failure rate on any turn that enters Round 2 (recovery or polish), discarding all Round-1 progress. |
| **ERR-03** | After a turn ended on an infrastructure fault (Round-2 missing shim) or outage, the entire finished Round-1 website commit (built and verified by 7/7 Playwright tests) was wiped from the local repository. | Unconditional turn-end cleanup deleted the turn worktree, turn branch, and all checkpoint refs even when no PR had been created and a verified implementation commit existed. | Total loss of 20–40 minutes of completed GPU coding work on recoverable late-stage faults. |
| **ERR-04** | After Colab disconnected, AFK created **177** run directories (2 per minute), sent relentless duplicate `"⏸ Queued"` Telegram alerts every 60 seconds, and retried deferred RSI work **17** consecutive times against the dead provider. | Provider cooldowns were recorded on failure, **but neither the main AFK scheduler, periodic catch-up enqueue, nor deferred RSI drain enforced the cooldown** before launching new turns; outage Telegram alerts had zero per-outage deduplication. | Unbounded Telegram spam, disk/state clutter, and continuous churn while the operator is AFK. |
| **ERR-05** | Headless automated cold-boot attempts hammered Google Colab's `"Too many sessions"` dialog **14+** times in 10 minutes, and earlier repeated identical `vLLM --max-model-len auto` startup crashes across A100-80GB and L4. | Terminal account-level quota rejections and binary capability mismatches were classified identically to transient network blips, allowing tight-loop cold-boot retries and logging every duplicate attempt into unreviewed RSI failures. | Wasted compute-unit allocation attempts, noisy RSI failure stores, and blocked operator recovery. |
| **ERR-06** | A Colab GUI website build running on a text-only L4 GGUF (`vision=false`) bypassed live vision detection and attempted to dispatch image payloads (or vision-requiring roles / cross-provider fallbacks) when reaching E2E and Stage C visual review. | Vision capability checks consulted the static model catalog (which marks the Qwen4 family vision-capable in general) instead of the live connected endpoint's reported `vision` / `input_modalities` metadata, and GUI review stages unconditionally demanded image attachments or external fallback routing. | Crashes at E2E/Stage C, blocked PR shipping, or unwanted cross-provider fallbacks after website generation instead of completing and shipping cleanly on the text-only Colab model using live structured Playwright evidence. |

### 1.3 Feasibility Alignment & Active Pushback Decisions (First-Principles Verification)

| # | Premise / Potential Trap | Physical / Platform Reality Proof | Binding Specification Decision |
|---|---|---|---|
| **P-01** | Keeping a Colab notebook alive forever by injecting browser DOM clickers, synthetic mouse/keystroke events, or bypassing Colab's anti-automation / runtime limits | Violates platform access boundaries and Google Colab's documented policy; Colab Pro+ enforces a hard **up to 24-hour** continuous execution ceiling and compute-unit balance limits regardless of browser activity. | **Strictly prohibited.** Never spoof browser input, bypass CAPTCHAs, or defeat Colab quotas. Instead, use Google Colab's **sanctioned active cell execution model** (a genuine live serving-supervision loop in the final cell that monitors `/health`, tunnel status, and inference activity while the server is up, paired with explicit operator guidance to enable Colab Pro+ *Background execution*). |
| **P-02** | Keeping the Colab serving cell running indefinitely when the operator is truly done and zero requests arrive for hours | Leaving an active loop spinning forever on a paid GPU with zero traffic burns Colab compute units silently. | The active serving-monitor loop MUST track **real inference activity timestamps** from the serving proxy (`last_inference_activity_at`). By default in active AFK/serving mode it MUST stay alive across long agent tool runs and multi-turn gaps (zero premature 5–15 min kill timers per FS-029), while supporting an explicit operator-configurable idle auto-shutdown ceiling (or manual `/unassign` / Stop Cell) AND exiting immediately if the local inference server process dies permanently. |
| **P-03** | Blocking automated headless Selenium provisioning on an infinite Cell-6 monitor loop | If headless Selenium waits for Cell 6's execution spinner to finish before declaring the session `Online`, an infinite loop in Cell 6 would hang headless startup forever. | Cell 6 MUST emit a deterministic machine-readable readiness sentinel **immediately after** verifying `/health`, `/v1/models`, and live chat completion — **before** entering the foreground serving-monitor loop — so both Manual Launch (pasting URL or auto-discovery) and Headless Launch transition to `Online` within `<= 5s` of verification while Cell 6 remains genuinely executing. |
| **P-04** | Retrying Colab cold boots or AFK turns every 60 seconds hoping Colab magically comes back online | If the user's manual Colab notebook was closed or their account hit `"Too many sessions"`, polling a dead URL every 60 seconds and spawning full git worktrees + run directories wastes disk, floods Telegram, and has `0%` probability of success until a warm session reconnects or a terminal quota clears. | Outage recovery MUST separate **lightweight passive warm-endpoint detection** (zero worktrees, zero run folders, zero cold boots, zero Telegram spam) from **full turn execution**. During an outage cooldown, the daemon sleeps cleanly with zero run creation and wakes immediately as soon as a live warm Colab session appears (or when bounded exponential backoff allows a single guarded probe). |
| **P-05** | Treating every infrastructure outage as an actionable prompt-engineering RSI failure | In `imp-20261227T211229-849-bbb0`, 19/19 failure events had `session_ids: []` (zero agent transcripts), yet triggered an LLM self-improvement run because `"Too many sessions"` fired 16 duplicate failure events. | Infrastructure outages (`COLAB_UNAVAILABLE`, `"Too many sessions"`, provider cooldowns) MUST NOT flood unreviewed RSI failure counts or consume GPU cycles running prompt-improvement agents over empty transcripts. Record at most one deduplicated infrastructure-incident record per outage fingerprint, excluded from prompt-skill improvement thresholds unless explicitly reviewed. |
| **P-06** | Assuming a text-only Colab model must either crash on PNG images, refuse to ship GUI PRs, or silently fall back to an external provider (`agy`) | A text-only model physically cannot ingest PNG image bytes, so attaching screenshots crashes inference. However, Stage B Playwright capture runs natively in Python and already gathers authoritative structured text telemetry (holdout flow `PASS`/`FAIL`, desktop & mobile `ariaSnapshot` DOM trees, interactive controls, console/page/network 4xx–5xx errors, `ffmpeg` blank/frozen screen detection, broken `<img>` counts, and mobile overflow pixels). | **Zero cross-provider fallbacks.** When the live Colab endpoint reports `vision: false`, NEVER fall back to AGY or any external provider and NEVER send image bytes. Adapt GUI inner-loop roles (`e2e-validator` in text mode, omitting `visual-implementer`/`visual-tester`) and execute Stage C Satisfaction Judge & Exploratory QA in **Text-Only Live-Evidence Mode** (`0` images attached) so text-only Colab models complete E2E and ship PRs cleanly while explicitly disclosing `pixel_inspection_performed: false` in the verdict and PR summary. |
| **F-01** | *"Let Colab keep running indefinitely until all batch episodes are done"* | Google Colab Pro+ enforces a hard continuous runtime ceiling (~12–24 hours per VM) and forcibly terminates over-age runtimes mid-execution. A single Colab VM physically cannot stay alive indefinitely. | Individual `{FIFO Batch Notebook}` worker sessions MUST remain strictly bounded at a safe **`<= 10`-hour soft limit** (`36,000 s`), stopping cleanly at an episode or clip boundary and releasing the GPU cleanly. Continuous backlog draining is achieved via **automatic multi-session continuation** supervised locally: when a session exits cleanly with eligible episodes remaining in `{GCS Single Source of Truth}`, the supervisor boots the next warm Colab session after a bounded `30–60 s` cooldown until `eligible_count == 0`. |
| **F-02** | Preventing runaway compute-unit burn or infinite failure loops during overnight unattended batch draining | If Colab quota runs out, session limits are hit, or authentication expires, naive infinite re-launching would loop forever and waste resources or fail silently. | Continuous multi-session draining MUST enforce a strict **zero-progress circuit breaker**: at most **`3` consecutive sessions/launch attempts that complete `0` clips and `0` episodes** immediately halt auto-continuation with a clear terminal alert (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`) and actionable cause. Any session reaching empty queue (`eligible_count == 0`) MUST immediately unassign its Colab runtime (`0` idle GPU minutes). |
| **F-03** | Mixing episodes from different channels, aspect ratios, render profiles, and dialogue modes in one warm Colab batch session | Switching between channels changes resolution (`9:16` vs `16:9` vs `1:1`), render profile (`base_20step` vs `turbo_8step` vs realism), chaining length (FS-042), and Voice Studio audio-guided dialogue lock (FS-043). | The `{FIFO Batch Notebook}` MUST remain channel-agnostic and isolate every episode's channel context, visual references, dialogue assets, aspect ratio, and render profile strictly per episode while reusing already-loaded base weights across episodes with zero cross-channel contamination. |
| **F-04** | Queue ordering predictability vs. concurrent producers (`platodoom films` + `{Public TikTok-Style Website}`) | Episodes may be enqueued from local Studio (multiple channels) and from `{Public TikTok-Style Website}` submissions into the same `{GCS Single Source of Truth}` queue. | Queue execution order MUST remain strictly deterministic **FIFO** by enqueue timestamp, with atomic duplicate-enqueue protection for already-queued or currently-running episodes and explicit failure isolation (one failing episode never blocks subsequent episodes in the backlog). |
| **F-05** | Scope boundary for `{Public TikTok-Style Website}` | Public web submissions retain their strict single-clip `<= 15s` guard per FS-035. | Local Studio cross-channel backlog controls apply exclusively to local `platodoom films` operators and do not relax any public website caps. |

---

## 2. Functional Requirements — Domain 1: Active Colab Serving Execution & Sanctioned Idle Prevention

### 2.1 Foreground Serving-Monitor Loop Contract (Cell 6)
After Cell 6 completes live end-to-end readiness verification (`/health`, `/v1/models`, and chat/vision readiness check per FS-032):

1. **Immediate Readiness Publication Prior to Monitoring:**
   - Immediately upon passing readiness checks, Cell 6 MUST flush its structured readiness output (including the public HTTPS tunnel URL, active model, active engine, GPU tier, context length, and vision status) so interactive manual operators and automated provisioners can connect immediately (`<= 5.0s` after verification).
2. **Genuine Active Execution Loop While Serving:**
   - Immediately after printing readiness (unless explicitly disabled by an operator flag for single-shot non-persistent verification), Cell 6 MUST remain actively executing in a lightweight foreground supervision loop for as long as the Port-8000 serving supervisor and public tunnel remain alive.
   - On each bounded supervision tick (e.g., every `20–30s`):
     - Query the local Port-8000 `/health` endpoint (local loopback HTTP only, `<= 10 ms`, zero GPU compute overhead).
     - Inspect live serving telemetry: backend process liveness (`vLLM` / `llama.cpp`), public tunnel liveness, total served inference requests, and elapsed time since the most recent inference request.
     - Emit a compact, rate-limited single-line status update to notebook cell output (e.g., every `60–120s` or on state transitions, keeping Jupyter DOM output size strictly bounded — never unbounded scrolling log spam that crashes the browser tab!).
3. **Clean Deterministic Exit Conditions:**
   - The supervision loop MUST terminate cleanly and promptly (`<= 5.0s`) under any of the following conditions:
     1. Operator interrupts or stops the cell (`KeyboardInterrupt` / Stop button in Colab UI).
     2. Remote operator explicitly triggers runtime unassignment or shutdown via the authenticated supervisor control endpoint.
     3. The local Port-8000 serving supervisor exits permanently or fails consecutive health probes beyond a bounded liveness threshold (surfacing the exact root-cause exit diagnostic instead of hanging as a zombie cell).
     4. An optional operator-configured maximum idle-traffic duration (with strictly **zero** inference requests AND zero active leases) is explicitly set and exceeded — in which case Cell 6 logs the clean idle-timeout reason and triggers clean runtime unassignment to conserve compute units.
4. **Manual Launch Operator Guidance:**
   - When `platodoom` presents Manual Launch handoff instructions in the terminal, it MUST concisely remind Colab Pro+ operators to leave Cell 6 running (and optionally toggle Colab's native **Background execution** in Runtime settings) so Colab keeps the GPU alive throughout long unattended AFK runs.
5. **Compatibility With Automated Headless Launch:**
   - Automated headless provisioning MUST detect readiness from Cell 6's structured readiness output / live tunnel `/health` verification without requiring Cell 6's execution spinner to finish, allowing headless sessions to benefit from the exact same active kernel execution without hanging startup.

---

## 3. Functional Requirements — Domain 2: Multi-Round Worktree, Shim & Progress Preservation Integrity

### 3.1 Physical Disk Verification for Directory & Shim Provisioning
1. **No Blind Trust in In-Memory Directory Caches:**
   - Every directory-creation helper used across AFK, Sandcastle, and RSI workflows MUST guarantee that the target directory physically exists on disk before returning (verifying physical existence or handling post-deletion recreation deterministically). Deleting a directory externally or via `git clean` MUST NEVER cause a subsequent call to skip directory creation and fail with `ENOENT`.
2. **Clean Multi-Round Reset Boundary:**
   - When the multi-round polish loop resets a turn worktree before Round `N >= 2` (`git reset --hard` + untracked file cleanup):
     - It MUST preserve or immediately re-materialize all harness runtime directories and executable shims (`.sandcastle/bin/blackboard`, `.sandcastle/bin/context-manifest`) before launching any Stage 1–4 agent.
     - Untracked harness artifacts MUST remain strictly excluded from git staging and commits (preserving FS-026's clean-diff invariant).
3. **Pre-Dispatch Harness Readiness Gate:**
   - Immediately before spawning any stage agent subprocess (in Round 1 and every subsequent round), the engine MUST deterministically verify that every required shim binary physically exists on disk and has executable permissions (`0o755` or equivalent).
   - If any shim cannot be materialized, fail fast immediately with a typed infrastructure diagnostic (`HARNESS_BOOTSTRAP_ERROR`) — never allowing an agent turn or blackboard invocation to crash mid-flight with a raw unhandled `FileNotFoundError`.

### 3.2 Completed-Work Preservation on Late-Stage Failures
1. **Never Silently Destroy Verified Implementation Commits:**
   - Whenever a turn has already reached at least one valid committed implementation checkpoint (e.g., Stage 3 implementer merged cleanly and/or Stage 4 tests ran) and the turn subsequently terminates without shipping a PR due to:
     - An infrastructure failure (e.g., Colab GPU disconnect, `COLAB_UNAVAILABLE`, `HARNESS_BOOTSTRAP_ERROR`), OR
     - Exhausting polish rounds with remaining defects:
   - The system MUST preserve the latest verified work commit on a **named recoverable local git branch** in the repository (for example, `afk-saved/<turn_id>` or equivalent bounded retention ref, retaining at most the last `K` saved failure branches per repo to prevent unbounded git ref growth) **before** removing the temporary turn worktree.
2. **Actionable Recovery Reference:**
   - The failure summary persisted to AFK state and sent in the single Telegram notification MUST explicitly report the preserved branch name and commit SHA so the operator (or a follow-up resumed turn) can inspect, publish, or resume directly from that finished build with zero lost GPU work.

---

## 4. Functional Requirements — Domain 3: Outage Cooldown Enforcement, Circuit Breakers & Telegram Notification Discipline

### 4.1 Strict Cooldown Enforcement Across All AFK Loops
1. **Single Authoritative Provider Outage / Cooldown State:**
   - Whenever a turn or deferred RSI job fails due to provider unavailability (`COLAB_UNAVAILABLE`, unreachable endpoint, dead tunnel, quota exhaustion, or `"Too many sessions"`), the system MUST persist a structured outage/cooldown record for that provider (`platodoom-colab` or `agy-gemini`) containing:
     - `outage_active: true`, `reason_code`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, and `telegram_notified_at`.
2. **Hard Dispatch Gate (Zero Churn While Cooled Down):**
   - While a provider is in active cooldown (`now < next_retry_at`) and **no** compatible live warm session has reappeared:
     - **AFK Main Consumer Loop:** MUST NOT start work turns targeting that provider (`0` worktree creations, `0` new run directories under `~/.platodoom/afk/runs/`, `0` subprocess spawns).
     - **Periodic Catch-Up Sync:** MUST NOT re-enqueue work signals that will immediately fail against a cooled-down provider (or MUST leave them cleanly pending without creating new run folders or triggering immediate dispatch).
     - **Deferred Outer-Loop RSI Quota Queue:** MUST NOT attempt to drain or increment retry counters on deferred scoring/improvement items bound to that cooled-down provider.
3. **Bounded Exponential Backoff & Fast Warm-Recovery Wakeup:**
   - Consecutive failures during an ongoing outage MUST back off exponentially with a hard ceiling: `5 min -> 10 min -> 20 min -> 30 min` (capped at `30 min`).
   - **Immediate Recovery on Manual Reconnect (Zero Waiting 30 Minutes):** Lightweight passive warm-endpoint detection (zero worktrees, zero cold boots, bounded `<= 1.5s` check) MUST detect when the operator reconnects a new live Colab notebook. The moment a healthy live warm Colab session is detected, the system MUST immediately clear `platodoom-colab` cooldown, reset `consecutive_failures = 0`, emit **one** recovery notification, and resume queued work without waiting for the backoff timer to expire.

### 4.2 Terminal Cold-Boot Circuit Breaker
1. **Non-Retryable Cold-Boot Classification:**
   - Automated headless Colab provisioning MUST classify the following failures as **terminal / non-retryable cold-boot faults** (never retrying in a tight loop):
     - Account-level session quota exhaustion (`"Too many sessions"` / `"Terminate an existing session to continue"`).
     - Engine capability incompatibility (e.g., installed `vLLM` binary rejecting `--max-model-len auto / -1`).
     - Authentication/login expiration requiring interactive user re-authentication.
2. **Deterministic Circuit-Breaker Behavior:**
   - Upon hitting any terminal cold-boot fault:
     - Immediately trip the cold-boot circuit breaker for `platodoom-colab` (halting further automated headless Selenium launches until either a live warm session appears or the operator explicitly sends `/resume` or restarts after resolving the issue).
     - Surface the exact root-cause reason once in status telemetry and Telegram.
3. **Standard `vLLM` Auto-Context Alignment:**
   - When automated provisioning installs or checks the standard `vLLM` runtime for models requiring native automatic context sizing (per FS-032), provisioning MUST verify native auto-context capability (`--max-model-len auto` / `-1`) at runtime setup time (aligning to a compatible build or selecting a natively supported engine) rather than booting weights and crashing repetitively in Cell 4.

### 4.3 Telegram Notification Deduplication & State-Transition Discipline
1. **At-Most-One Alert Per Outage Episode:**
   - When `platodoom-colab` transitions from healthy to unavailable/cooled-down, send **strictly ONE** consolidated Telegram message explaining:
     - Why execution paused (e.g., Colab notebook disconnected / `"Too many sessions"` / incompatible `vLLM` runtime),
     - Which enrolled repo(s) are waiting,
     - Any preserved branch/commit SHA if partial work was saved, and
     - Exact recovery action (e.g., reconnect a Colab notebook, or send `/provider set hybrid` / `/provider set agy`).
   - Subsequent backoff ticks during the same unresolved outage MUST send **`0` duplicate Telegram messages** — regardless of how many repos are enrolled (`1..N`).
2. **Recovery & Status Visibility:**
   - When the outage resolves (warm notebook reconnected or provider switched via Telegram), send **strictly ONE** concise recovery message (e.g., *"Colab back online (`<model>` on `<GPU>`) — resuming queued work"*) and clear the outage notification gate.
   - Running `/status` on Telegram or `platodoom afk status` in the terminal MUST clearly display active outage/cooldown state, reason code, and time until next probe (or `"waiting for warm Colab session"` when circuit-broken).

---

## 5. Functional Requirements — Domain 4: Live Endpoint Vision Truthfulness & Zero-Fallback Text-Only GUI Completion

### 5.1 Live Telemetry Over Static Catalog Assumptions & Zero-Fallback Text-Only Mode
1. **Authoritative Live Capability Resolution:**
   - Whenever AFK evaluates vision capability for a live Colab endpoint (inner-loop role selection, Stage C Satisfaction Judge, or Exploratory QA):
     - Capability resolution MUST inspect the **live endpoint's reported capabilities** (`vision` boolean and `input_modalities` from `/v1/models` or `/health`), NOT merely the static model-family catalog entry.
     - A model family marked vision-capable in the static catalog (e.g., `qwen4-obliteratus-35b`) whose **live** serving checkpoint is text-only (e.g., a text-only GGUF loaded without `mmproj`, reporting `vision: false` and `input_modalities: ["text"]`) MUST be treated strictly as **text-only** (`live_vision_capable = false`).
2. **Zero-Fallback Text-Only GUI Completion (Never Crash at E2E/Review, Never Fall Back to External Providers):**
   - When the active live Colab endpoint is text-only (`live_vision_capable == false`) on a `gui` repository:
     - **Strictly Zero Cross-Provider Fallbacks:** NEVER fall back, route, or escalate to `agy` or any other external provider because the live Colab model lacks vision — regardless of `provider_mode` (`platodoom-colab`, `hybrid`, etc.) or `failover_policy` (`0` external/AGY calls triggered by text-only vision status).
     - **Text-Compatible Inner-Loop Roles:** Inner-loop orchestration and `sandcastle_engine` MUST NOT require or dispatch image-dependent `visual-implementer` / `visual-tester` roles against a live text-only endpoint; instead use coding implementers (e.g., `architecture-implementer`) paired with text-compatible `e2e-validator` so live Playwright E2E verification executes cleanly on the text-only Colab model with `0` crashes and `0` image attachments.
     - **Full Stage B Structured Live Evidence Preserved:** Stage B Playwright live capture (pure Python, zero LLM images) MUST still boot the live GUI app and collect all structured non-image telemetry: Playwright holdout scenario `PASS`/`FAIL` execution results, desktop & mobile `ariaSnapshot` DOM trees, interactive controls inventory, bounded console/pageerror/network 4xx–5xx logs, deterministic `ffmpeg` blank/frozen frame detection, broken `<img>` counts, and mobile horizontal overflow measurements (`mobile_overflow_px`), while keeping captured screenshots on disk for optional human inspection.
     - **Text-Only Stage C Satisfaction Judge & Exploratory QA (`0` Images Transmitted):** Stage C Satisfaction Judge and Exploratory QA MUST execute directly on the active **text-only Colab model** with `requires_vision = False`, `enable_vision = False`, and **`0` image attachments** (`image_paths = []`). The judge MUST evaluate all quality dimensions and hidden holdouts honestly from Stage A + Stage B's structured live telemetry and git diff — allowing passing builds to promote, stack, and ship PRs cleanly without crashing or pausing.
     - **Defense-in-Depth Image Dispatch Guard:** If any low-level caller explicitly attempts to send raw image bytes directly to a live `vision: false` endpoint, the transport layer MUST still fail fast locally before transmitting image bytes (`0` corrupted/broken multimodal HTTP payloads sent over the wire).
3. **Transparent Text-Only Review Disclosure & Native Vision Preservation:**
   - **Honest Non-Pixel Disclosure:** Whenever a GUI build is evaluated in Text-Only Live-Evidence Mode (`live_vision_capable == false`), persist explicit structured metadata (`vision_mode: "text_only_live_evidence"`, `pixel_inspection_performed: false`, `live_model`, `live_gpu`) into `judge-verdict.json`, AFK turn state, and the PR description / ship summary so the operator clearly sees that Playwright E2E, DOM, console, network, blank/frozen frame, broken-image, and layout-overflow checks passed while pixel-level aesthetic review was skipped because the live Colab model is text-only.
   - **Native Colab Vision Preserved When Available:** Whenever the live Colab endpoint reports `vision: true` (e.g., a vision-enabled checkpoint with `mmproj` or native VLM serving `input_modalities: ["text", "image"]`), full multimodal screenshot and 3x2 keyframe-strip inspection remains enabled natively on that Colab endpoint with `0` external fallbacks.

---

## 6. Functional Requirements — Domain 5: Outer-Loop RSI Outage Hygiene

### 6.1 Infrastructure vs. Agent-Failure Separation
1. **Deduplication of Repeated Outage Failures:**
   - Unreviewed RSI failure tracking MUST deduplicate consecutive identical infrastructure outage events (same failure category + normalized error signature during the same outage window), recording at most **1** outage entry per distinct outage episode rather than 14–177 duplicate records.
2. **Zero Wasted LLM Self-Improvement Runs on Pure Outages:**
   - Pure provider-outage events (`COLAB_UNAVAILABLE`, `"Too many sessions"`, network disconnects) that have `0` associated agent transcripts MUST NOT increment the prompt-skill self-improvement trigger threshold or spawn an LLM self-improvement agent solely to report empty transcripts.
   - Deterministic harness failures (such as `HARNESS_BOOTSTRAP_ERROR`) MAY still be surfaced cleanly in structured telemetry / `platodoom afk status` without spamming LLM improvement retries.
3. **Bounded Deferred Quota-Queue Hygiene:**
   - Every deferred item in the RSI quota queue MUST respect active provider cooldowns, increment attempts **only** when an actual post-cooldown execution attempt occurs (never while cooled down), apply exponential backoff on repeated failure, and transition cleanly to a bounded `deferred_waiting_for_provider` / `expired` state after a configurable attempt ceiling (e.g., `<= 5` real post-cooldown attempts) instead of spinning indefinitely (`attempts: 17+`).

---

## 7. Functional Requirements — Domain 6: Cross-Channel Episode Batch Backlog Queue, Continuous Multi-Session Colab Draining & Clip Dialogue UI Declutter (`platodoom films`)

### 7.1 Cross-Channel Episode Queueing Functional Outcomes
1. **Queueing Directly from Episode Authoring:**
   - Every valid, authored episode in Episode Studio — across any Ref2VA channel — exposes a primary **"Publish & Add to Batch Queue"** action alongside existing single-episode publishing and immediate-render controls.
2. **Pre-Enqueue Readiness & Fail-Fast Guarantees:**
   - Triggering **"Publish & Add to Batch Queue"** performs the exact same structural validation, reference verification, and automatic Voice Studio dialogue-track assembly (48 kHz master + 32 kHz exact-sample guide) as immediate single-episode launch.
   - If any clip fails validation (e.g., overflowing dialogue track, missing speaker reference, invalid prompt schema, missing GCS asset), the action MUST fail fast immediately with a specific actionable error before modifying `{GCS Single Source of Truth}` or inserting an unrenderable job into the backlog.
3. **Atomic Publish, Enqueue & Non-Blocking Authoring Continuity:**
   - Upon passing validation, the episode manifest is published to `{GCS Single Source of Truth}` and enqueued into the cross-channel episode backlog as a `queued` job carrying its exact channel identity, episode identifier, title/summary, clip count, total visible duration, render profile, and Voice Studio dialogue-lock indicator.
   - Studio immediately displays confirmation including the episode's queue position (e.g., *"Queued #4 in Batch Backlog — red-blue-surrealism"*) and updates the global backlog counter badge without navigating away or forcing a Colab launch.
   - The operator can immediately start a fresh draft in the same channel or switch to another channel and queue additional episodes without affecting any already-queued or actively-rendering episode.
4. **Queueing Already-Published Episodes:**
   - From any channel's published episode history, the operator can enqueue an existing unrendered or previously-rendered episode directly into the backlog with one action, subject to the same pre-enqueue validation and duplicate protection.
5. **Duplicate-Enqueue Protection:**
   - Attempting to enqueue an episode that already has an active (`queued` or `running`) entry in the backlog MUST be rejected idempotently (or clearly reported as already queued with its current position) rather than creating duplicate concurrent renders of the same episode.
   - Re-enqueueing an episode whose prior backlog entry reached a terminal state (`completed`, `failed`, or `cancelled`) is permitted cleanly.

### 7.2 Unified Cross-Channel Batch Backlog Control Surface
1. **Persistent Global Indicator:**
   - Studio displays a persistent top-level **Batch Backlog** entry showing live counts of waiting and actively rendering episodes across all channels so the operator can see backlog depth regardless of which channel or workspace tab is currently open.
2. **Unified Backlog View:**
   - Opening the **Batch Backlog** view displays:
     - **Summary Bar:** Total `Queued`, `Running`, `Failed`, and `Completed` episodes across all channels, plus the live Batch Worker state (`Idle`, `Booting Colab`, `Draining`, `Cooling Down for Next Session`, `Halted — Circuit Breaker`, or `Stopping`).
     - **Active Render Telemetry (When Draining):** Current channel, current episode ID/title, active clip index out of total clips (e.g., `Clip 4 / 12`), current session elapsed time against the 10-hour soft limit, cumulative episodes completed in the current drain run, and which continuous-drain session number is running (e.g., `Session #2`).
     - **Ordered FIFO Backlog List:** Lists every backlog item in strict execution order showing queue position (`#1`, `#2`, ...) or terminal timestamp, channel name/badge, episode ID and title/summary, clip count and total duration (`1..N` clips per FS-042), render profile + explicit badge when Voice Studio Audio-Guided Dialogue Lock is active, lifecycle state (`Queued`, `Running`, `Completed`, `Failed`, `Cancelled`), and failure diagnostics (`Failed`) or playable/clickable result link (`Completed`).
3. **Per-Item Backlog Management Controls:**
   - **Cancel (`Queued` items):** Immediately removes a waiting episode from future GPU pickup, transitioning it to `Cancelled` without disturbing any currently running episode.
   - **Retry (`Failed` or `Cancelled` items):** Re-validates required assets and re-inserts the episode cleanly into the active queue with reset failure telemetry so the worker can pick it up.
   - **Filter / View Controls:** Filter by status (`Active`, `Failed`, `Completed`, `All`) and by channel (`All Channels` or a specific channel).
4. **Backlog Execution Controls:**
   - **"Start Backlog Auto-Run":** Verifies `eligible_count > 0` (refuses empty queue immediately with `0` Colab GPUs booted), boots `{FIFO Batch Notebook}` on Colab in hands-free Auto-Run mode, and drains every queued episode across all channels in strict FIFO order.
   - **"Auto-Continue Across Sessions Until Empty" Toggle:**
     - **Enabled (Continuous Backlog Mode):** Local supervisor monitors the running Colab batch session; if the session exits (10h soft limit, Colab VM disconnect, or completing a pass right as new episodes were queued) and live `{GCS Single Source of Truth}` demand still shows `eligible_count > 0`, waits a bounded cooldown (`30–60 s`) and automatically boots the next warm Colab batch session until `eligible_count == 0` or a safety boundary trips.
     - **Disabled (Single-Session Mode):** Runs exactly one Colab batch session until empty or 10h soft limit, then stops cleanly.
   - **"Open Batch Notebook in Colab" (Manual Mode):** Stages and opens `{FIFO Batch Notebook}` in the user's browser for manual execution without local browser automation.
   - **"Stop Backlog Runner":** Immediately disarms Auto-Continue (`0` further Colab launches) and stops the local Auto-Run supervisor cleanly to `Stopped`, preserving all GCS clip checkpoints and remaining queued episodes.

### 7.3 Continuous Multi-Session Draining & Cross-Channel Execution Semantics
1. **Mid-Run Backlog Additions (Dynamic Queue Growth):**
   - While a `{FIFO Batch Notebook}` session is actively rendering Episode `k`, the operator can queue Episode `N+1`, `N+2`, ... from any channel in Studio; after finishing Episode `k`, the active Colab worker re-queries `{GCS Single Source of Truth}` and claims newly added FIFO episodes automatically inside that **same warm Colab session** (without restarting Colab or reloading base weights) while under its 10-hour soft limit.
2. **Cross-Channel Isolation & Feature Parity Inside One Session:**
   - Consecutive episodes rendered by the same warm session may belong to completely different channels with different aspect ratios, clip counts (`1..100+`), chaining structures (`39f`/`51m`), render profiles, background music tracks, LoRA policies, and Voice Studio audio-guided dialogue tracks.
   - Every episode MUST render using its own published manifest configuration, reference assets, dialogue guides/48 kHz masters, and `{Web Delivery Packaging}` destination with zero state leakage between episodes, completing archival master MP4, `{Web Delivery Packaging}`, and atomic catalog publication before claiming the next episode.
3. **Crash-Resume, Stale-Lease Recovery, Failure Isolation & Zero-Idle Shutdown:**
   - Per-clip checkpoints remain durable in `{GCS Single Source of Truth}` across session boundaries so reclaiming a mid-episode job after a 10h soft limit or VM preemption resumes directly at Clip `k+1` without re-rendering Clips `1..k`.
   - Non-transient errors on Episode `k` mark Episode `k` `Failed` with full diagnostics, release its lease, and immediately advance to Episode `k+1` without aborting the backlog.
   - The moment `eligible_count == 0`, the Colab worker writes its session receipt and immediately unassigns the Colab runtime (`0` idle GPU minutes).
4. **Multi-Session Auto-Continue State Machine & Circuit Breakers:**
   - Deterministic transitions: `IDLE` → `LAUNCHING_SESSION` → `DRAINING_ACTIVE` → on exit re-check `{GCS Single Source of Truth}` demand:
     - `eligible_count == 0` → `COMPLETED_EMPTY` (`0` further launches).
     - User triggered Stop → `STOPPED_BY_USER` (`0` further launches).
     - `eligible_count > 0` and Auto-Continue disabled → `PAUSED_BACKLOG_REMAINING`.
     - `eligible_count > 0` and Auto-Continue enabled: if finished session made progress (`>= 1` episode completed OR `>= 1` new clip checkpoint advanced), reset zero-progress counter to `0` → `COOLDOWN` (`30–60 s`) → `LAUNCHING_SESSION`; if `0` progress, increment zero-progress counter and at `>= 3` transition to `HALTED_CIRCUIT_OPEN` (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN` surfacing last 3 failure causes, `0` further launches), else `COOLDOWN` → `LAUNCHING_SESSION`.
   - **Single-Supervisor Mutual Exclusion:** Strictly `<= 1` local episode-backlog supervisor may run at any time; duplicate start requests return the active supervisor's live status idempotently.

### 7.4 Episode Studio Clip Card Voice & Dialogue UI Declutter
1. **Single Primary Voice/Dialogue Workflow Per Clip:**
   - Each clip card presents **`Dialogue Track (Voice Studio)`** as the sole visible dialogue attachment panel by default.
   - When a clip has `>= 1` Voice Studio dialogue line attached (`Audio-Guided Dialogue Lock Active`), all legacy `<Audio 1..3>` voice-timbre UI controls (including the `+ Attach Voice` button and the bottom legacy `Attach Voice & Re-Compact` bar) MUST be **completely hidden** from the clip card so the operator never sees competing or disabled voice controls.
2. **Legacy Voice-Timbre Controls Tucked Under Opt-In Advanced Disclosure:**
   - When a clip has **no** Voice Studio dialogue lines attached, legacy MiniMax-H3 `<Audio 1..3>` voice-timbre controls MUST remain collapsed/hidden behind a single discreet, opt-in disclosure (e.g., *"Legacy Timbre Reference (Advanced)"*) rather than occupying top-level button or bar real estate.
3. **Minimal, Non-Redundant Indicators & Controls:**
   - Keep the compact per-character `Voice:` dropdown on attached character chips strictly for linking/viewing a character's default Voice Studio voice.
   - Inside `Dialogue Track (Voice Studio)`, present a clean single-row add toolbar (`Speaker` → `Pick Existing Take` / `Generate Line Inline`) without duplicating redundant status chips repeating the same locked state multiple times on the same card.
   - Preserve one-click **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and automatic verbatim prompt synchronization with zero loss of functionality.

---

## 8. Operational, Latency & Reliability Budgets

All targets below are grounded in real Google Colab Pro+, local POSIX filesystem, git worktree, `{GCS Single Source of Truth}`, and Telegram Bot API constraints:

| Operational Domain | Mandatory Budget / Constraint | Observable Verification Basis |
|---|---|---|
| **Cell-6 Readiness Handoff Latency** | `<= 5.0 s` from live inference verification pass to readiness sentinel flush and client connection readiness, even while Cell 6 remains actively executing its supervision loop. | Live timing on both Manual and Headless Colab launches confirms `Online` transition within `<= 5s` while Cell 6 continues running. |
| **Cell-6 Supervision Loop Overhead** | `<= 10 ms` local loopback `/health` poll per `20–30 s` tick (`< 0.1%` CPU, `0` GPU VRAM overhead, bounded DOM output lines so browser tab RAM stays flat over `8+` hours). | Live Colab runtime telemetry confirms zero GPU memory growth and stable browser memory during multi-hour runs. |
| **Multi-Round Worktree Reset & Shim Re-Verification** | `<= 2.0 s` to reset worktree, re-materialize executable harness shims, and verify physical disk presence + `0o755` permissions before Round `N >= 2` starts. | Multi-round live test (Round 1 → `git clean -fd` → Round 2) succeeds with `0` `ENOENT` errors. |
| **Outage Loop Churn Budget** | Strictly **`0`** new `~/.platodoom/afk/runs/*` directories, **`0`** worktree creations, **`0`** cold-boot spawns, and **`0`** duplicate Telegram messages per hour while `platodoom-colab` is in active outage cooldown. | 10-minute simulated/live offline-Colab daemon run produces strictly `1` Telegram outage alert and `0` additional run directories after cooldown starts. |
| **Warm-Reconnect Recovery Latency** | `<= 15 s` (or next lightweight poll tick) from a new live Colab session becoming reachable to automatic cooldown clear, single recovery Telegram notice, and work resumption — without waiting for a 30-minute backoff timer. | Reconnecting a live loopback/Colab endpoint during a 30-minute cooldown resumes queued work automatically within `<= 15 s`. |
| **Preserved-Branch Retention Cap** | Retain at most the last `5` saved recovery branches per repo (`afk-saved/*`), pruning older saved recovery refs automatically so git ref tables stay bounded. | Repeated simulated late-stage failures keep `<= 5` `afk-saved/*` branches in the repo while preserving the latest verified build commit. |
| **Live Vision Capability Detection & Text-Only Adaptation** | `<= 2.0 s` (reusing the active endpoint's already-probed `/v1/models` metadata — `0` extra network roundtrips when cached on the live session) to detect `vision: false`, strip image attachments (`0` image bytes sent), make `0` external fallback calls, and run E2E + Stage C cleanly on the text-only Colab server. | Live test against a `vision: false` endpoint carrying a catalog-vision-capable model alias completes GUI E2E + Stage C + PR stacking with `0` image payloads transmitted and `0` fallback calls. |
| **Backlog Status Poll & Demand Check** | `<= 3.0 s` roundtrip against `{GCS Single Source of Truth}` (`0` Colab/browser invocations on empty queue). | Transient GCS read failure surfaces a visible status warning without resetting local supervisor state. |
| **Studio Backlog Scale** | Smooth UI rendering, filtering, and queueing across **`1..200` backlog items** spanning **`1..20+` distinct channels**. | Pagination/windowing keeps UI responsive with hundreds of historical completed jobs. |
| **Per-Episode Enqueue Latency** | `<= 3.0 s` for ready episodes (`<= 5.0 s` when assembling dirty Voice Studio dialogue tracks locally). | Validation or assembly failure aborts strictly before GCS manifest write or queue insertion. |
| **Per-Batch-Colab-Session Soft Window** | `<= 10 hours` (`36,000 s`) clean stop between episodes/clips + **`0` idle GPU minutes** upon empty queue (`runtime.unassign()`). | Prevents unguarded indefinite VM runtime and protects compute units unconditionally when backlogs finish early. |
| **Multi-Session Batch Handoff & Circuit Breaker** | Deterministic `30–60 s` cooldown between Auto-Continue sessions; hard stop after **`3`** consecutive zero-progress sessions/launches (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`); strictly `<= 1` active episode-backlog supervisor locally. | Simulated/live Auto-Continue tests verify cooldown timing, circuit breaker trip at 3 zero-progress runs, and idempotent duplicate-start lock. |

---

## 9. Edge Cases, Failure Modes & Deterministic Recovery Matrix

| Edge Case / Failure Mode | Mandatory Deterministic Behavior |
|---|---|
| **Google Colab Pro+ disconnects after 24h max runtime or compute-unit exhaustion while Cell 6 is running** | AFK detects dead tunnel cleanly, preserves any verified Round-1/N commit to a local `afk-saved/<turn_id>` branch, trips `platodoom-colab` outage cooldown, sends **1** Telegram outage notice (including preserved branch if any), and waits passively with `0` run-directory bloat and `0` repeated Telegram messages until a fresh notebook is connected. |
| **Operator clicks Stop Cell or triggers `/unassign` in Colab while Cell 6 supervision loop is running** | Cell 6 catches interrupt/shutdown cleanly within `<= 5s`, logs clean shutdown, and exits without printing misleading crash tracebacks or restarting the server. |
| **Backend (`llama-server` / `vLLM`) crashes inside Colab while Cell 6 is still monitoring** | Cell 6 detects consecutive loopback `/health` failures beyond bounded threshold, logs the exact backend tail diagnostic, and exits cleanly (releasing the runtime in automated/fatal flows) rather than burning GPU time on a dead server. |
| **Round 1 fails Stage A/B (e.g., E2E defect) and enters Round 2 polish after `git clean -fd`** | Harness shims (`.sandcastle/bin/blackboard`, `.sandcastle/bin/context-manifest`) are physically verified/re-materialized on disk prior to Round 2 dispatch; Round 2 executes normally with `0` `ENOENT` failures. |
| **Worktree directory or `.sandcastle/bin` is deleted externally between two calls in the same long-lived daemon process** | Directory assurance detects physical absence on disk and re-creates it transparently without trusting stale in-memory state. |
| **Two or more repos (`demo-app`, `demo-app2`) are enrolled when Colab drops** | Outage cooldown is scoped to the **provider** (`platodoom-colab`), NOT per-repo; the first repo's failure pauses the provider globally and sends **1** consolidated Telegram alert listing all waiting repos — the second repo does NOT trigger a second failure turn or second Telegram message. |
| **Cold boot hits `"Too many sessions"` on Google Colab** | Classified immediately as a terminal account-quota fault; cold-boot circuit breaker trips immediately (`0` further Selenium launches), **1** Telegram alert notifies the operator, and AFK waits passively for an existing warm session to become reachable or for explicit `/resume`. |
| **GUI website build runs on text-only L4 GGUF (`vision: false`) and reaches inner-loop E2E, Stage B/C, or Exploratory QA** | Live endpoint metadata overrides static catalog capability → inner loop uses text-compatible roles (`e2e-validator`, omitting `visual-implementer`/`visual-tester`), Stage B collects full structured Playwright/DOM/console/network/`ffmpeg` blank-frozen/overflow evidence, Stage C & Exploratory QA execute directly on the text-only Colab model with `0` image attachments and **`0` external/AGY fallbacks**, the verdict and PR transparently note `pixel_inspection_performed: false`, and the turn finishes and ships cleanly without crashing or pausing. |
| **Operator switches provider via Telegram (`/provider set hybrid` or `/provider set agy`) during a Colab outage** | Immediately clears/bypasses the `platodoom-colab` block for eligible stages, resumes queued work cleanly, and sends confirmation. |
| **Deferred Outer-Loop RSI item exists in `quota-queue.json` while `platodoom-colab` is in outage cooldown** | Deferred item remains safely queued with `0` failed attempt increments and `0` subprocess spawns until `platodoom-colab` recovers (or provider is switched), then drains cleanly once. |
| **EC-01: Operator clicks Start Backlog Auto-Run when `0` episodes are queued** | Refuses launch immediately (`0` browser/Colab launches) and displays a clear notice that the backlog is empty. |
| **EC-02: Operator queues Episode 4 & Episode 5 (on another channel) while Colab is actively rendering Episode 2** | Both enter `{GCS Single Source of Truth}` in FIFO order; active Colab worker claims and renders them automatically in the same warm session once Episodes 2–3 finish. |
| **EC-03: Operator attempts to enqueue an episode already `queued` or `running` in the backlog** | Rejected/reported idempotently with its existing queue position; no duplicate backlog entry or competing render is created. |
| **EC-04: Episode has overflowing Voice Studio dialogue or missing reference asset when clicking Publish & Add to Batch Queue** | Fails fast immediately with actionable error (`DIALOGUE_EXCEEDS_CLIP_WINDOW` / missing asset); nothing is published or enqueued. |
| **EC-05: Episode 3 fails mid-render on Colab while Episodes 4–10 are queued behind it** | Episode 3 transitions to `Failed` with exact error diagnostics; Colab releases lease and immediately advances to Episode 4..10 without aborting the backlog. |
| **EC-06: Colab hits 10-hour soft limit (`session_soft_limit`) after Episode 6 of 12 with Auto-Continue ON** | Session 1 unassigns cleanly; local supervisor detects `6` eligible episodes remaining, waits `30–60 s` cooldown, and boots Session 2 automatically until all 12 complete. |
| **EC-07: Colab VM disconnects mid-episode after Clips 1–5 of 12 with Auto-Continue ON** | After lease expiry or disconnect detection, next session reclaims the episode and resumes at Clip 6 using GCS per-clip checkpoints (zero re-rendering of Clips 1–5). |
| **EC-08: Batch Colab launch hits `COLAB_SESSION_LIMIT`, exhausted compute units, or expired Google sign-in** | Supervisor records zero progress; after `3` consecutive zero-progress attempts, opens circuit breaker (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`), stops launching, and surfaces exact failure reason in Studio. |
| **EC-09: Operator clicks Stop Backlog Runner while Auto-Continue is armed** | Auto-Continue disarms immediately; local supervisor stops cleanly; `0` new Colab sessions launch; existing checkpoints and remaining `Queued` items stay intact. |
| **EC-10 / EC-11: Operator cancels a `Queued` episode (`#4`) while `#1` runs, or retries a `Failed` episode** | Cancel transitions `#4` immediately to `Cancelled` (skipped when advancing `#3 -> #5`); Retry re-validates assets and re-inserts cleanly into active FIFO queue. |
| **EC-12: Back-to-back queued episodes switch channels (`9:16` stylized + Voice Studio dialogue → `16:9` non-verbal → `9:16` 30-clip chained)** | Each episode renders with its own channel settings, resolution, LoRA policy, and audio mastering with zero cross-episode leakage. |
| **EC-13 / EC-14: Local Studio server restarts while Colab batch worker is draining, or operator double-clicks Start Backlog Auto-Run** | Studio queries `{GCS Single Source of Truth}` on startup and reflects live `Running` / `Queued` state without launching a duplicate Colab session; single-supervisor lock makes rapid double-clicks idempotent. |
| **EC-15 / EC-16: Clip card has Voice Studio dialogue active vs. NO Voice Studio dialogue** | When dialogue is active, legacy `+ Attach Voice` button and bottom `Attach Voice & Re-Compact` bar are completely hidden; when no dialogue is active, legacy `<Audio 1..3>` controls stay collapsed behind the discreet *"Legacy Timbre Reference (Advanced)"* opt-in disclosure. |

---

## 10. Objectively Measurable `{correct required outputs}` & Acceptance Criteria

Implementation is **`{sufficient}`** if and only if **every** criterion below is objectively verified against live runtime execution (loopback servers, real git worktrees, real daemon process, real Studio server + headless browser E2E, real `{GCS Single Source of Truth}` queue semantics, and live Colab notebook verification — not mocks alone):

1. **Active Cell-6 Serving Loop (Manual & Headless):**
   - Running the serving notebook on Google Colab verifies `/health`, `/v1/models`, and chat readiness, emits readiness metadata within `<= 5s`, and **remains actively executing** its supervision loop (printing bounded periodic health/activity heartbeats) rather than exiting Cell 6 immediately.
   - Stopping the cell or invoking `/unassign` terminates the loop cleanly within `<= 5s`.
   - Automated headless provisioning connects to `Online` within `<= 5s` of readiness verification without hanging on Cell 6 completion.
2. **Zero Round-2 `ENOENT` Blackboard Failures:**
   - Live multi-round AFK test forcing Round 1 → `git reset --hard` + `git clean -fd` → Round 2 executes Round 2 blackboard and agent stages cleanly with **0** `ENOENT` / missing-shim errors across multiple rounds within the same persistent daemon process.
   - Deleting `.sandcastle/bin` externally between calls in the same process transparently re-creates the directory and executable shims (`0o755`).
3. **Completed-Work Preservation Verified:**
   - Simulating a late-stage infrastructure drop or exhausted polish rounds after Stage 3/4 commits preserves the verified build commit on an `afk-saved/<turn_id>` git branch in the target repository (verifiable via `git branch` and `git show`) and reports the exact branch name and commit SHA in AFK state and Telegram output, while bounding saved recovery branches to `<= 5` per repo.
4. **Zero Offline Retry Storm & Single Outage Alert:**
   - Stopping the live Colab endpoint while `platodoom afk on` is running with `2` enrolled repos produces:
     - Strictly **`1`** Telegram outage notification (not `2`, and `0` additional alerts over the next `5+` minutes),
     - Strictly **`0`** new run directories created during active cooldown,
     - Strictly **`0`** incremental retry counts on deferred RSI `quota-queue.json` items during active cooldown.
   - Bringing a live endpoint back online clears the cooldown automatically within `<= 15s`, sends **`1`** recovery Telegram message, and resumes queued work.
5. **Terminal Cold-Boot Circuit Breaker Verified:**
   - Encountering `"Too many sessions"` or an unsupported `vLLM` auto-context binary immediately halts further automated cold-boot attempts (`0` repeated Selenium spawns), surfaces the exact root cause in `platodoom afk status` and Telegram, and does not spam `unreviewed-failures.json` with duplicate outage entries.
6. **Live Vision Truthfulness & Zero-Fallback Text-Only GUI Completion Verified:**
   - Running a GUI turn (inner-loop role selection + E2E + Stage B live capture + Stage C Satisfaction Judge + Exploratory QA) against a live loopback/Colab endpoint serving a catalog-vision-capable alias (e.g., `qwen4-obliteratus-35b`) that reports `"vision": false` and `"input_modalities": ["text"]`:
     - Completes end-to-end and ships cleanly with **`0`** crashes and **`0`** `COLAB_VISION_MISMATCH` halts,
     - Sends strictly **`0`** image payloads to the text-only server,
     - Makes strictly **`0`** fallback calls to AGY or any other external provider (verified in both `platodoom-colab` and `hybrid` modes),
     - Persists explicit `vision_mode: "text_only_live_evidence"` and `pixel_inspection_performed: false` transparency in `judge-verdict.json` and the PR body.
   - Running against the same endpoint reporting `"vision": true` and `"input_modalities": ["text", "image"]` preserves native Colab multimodal screenshot inspection cleanly (still with `0` external fallbacks).
   - Direct low-level image dispatch attempted against a live `vision: false` endpoint still fails fast locally before sending image bytes over the wire.
7. **Outer-Loop RSI Hygiene Verified:**
   - Repeated identical provider outages record at most `1` deduplicated outage record and trigger `0` empty-transcript LLM self-improvement runs.
8. **Cross-Channel Episode Queueing & Backlog Management Verified (`platodoom films` + GCS):**
   - Authoring and clicking **Publish & Add to Batch Queue** on episodes across at least two distinct channels (e.g., `red-blue-surrealism` with Voice Studio dialogue + `knightcore` non-verbal) persists both published manifests and FIFO queue entries in `{GCS Single Source of Truth}` and displays both in order in the unified **Batch Backlog** view with accurate channel badges, clip counts, durations, and dialogue-lock indicators.
   - Duplicate enqueue on an active queued episode is rejected/reported idempotently; cancelling removes from eligible demand; retrying restores to eligible FIFO demand; invalid/overflowing dialogue fails fast before writing to GCS or queue.
9. **Continuous Multi-Session Batch Draining & Circuit-Breaker Fidelity Verified:**
   - Empty-queue launch refuses with `0` Colab invocations; `Auto-Continue` hands off cleanly across simulated/real `session_soft_limit` exit with `30–60 s` cooldown while eligible jobs remain, picks up mid-run additions in-session, and stops cleanly with `0` further launches once `eligible_count == 0`.
   - `3` consecutive zero-progress session failures deterministically trip `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`; clicking **Stop Backlog Runner** immediately disarms Auto-Continue while preserving checkpoints; duplicate rapid starts never spawn two supervisors.
10. **Clip Card Voice & Dialogue UI Declutter Verified (Headless Browser E2E):**
    - On a clip card with Voice Studio dialogue active, legacy `+ Attach Voice` button and bottom `Attach Voice & Re-Compact` bar are completely hidden, while **Dialogue Track (Voice Studio)**, **Assemble & Preview**, **Resize Clip to Fit**, and **Publish & Add to Batch Queue** work with `0` browser console errors.
    - On a clip card without Voice Studio dialogue, legacy `<Audio 1..3>` controls stay collapsed behind the explicit *"Legacy Timbre Reference (Advanced)"* disclosure until expanded.
11. **Live Multi-Channel Colab `{FIFO Batch Notebook}` Verification:**
    - A live Colab `{FIFO Batch Notebook}` run drains at least 2 queued episodes across 2 different channels (at least one with FS-043 Voice Studio audio-guided dialogue lock), publishes master MP4 + `{Web Delivery Packaging}` artifacts for each channel, and executes immediate runtime unassignment upon empty queue.

---

## 11. Handoff Gate (`DO NOT CODE YET`)

- **Feasibility Verdict:** **`FEASIBLE`** — Every requirement across Domains 1–6 is physically grounded in Google Colab Pro+'s documented active-execution & bounded-session contracts, deterministic POSIX/git/GCS semantics, and local state-machine discipline, with zero platform-policy violations and zero unmodeled latency traps.
- **Strict Handoff Status:** No production source files were modified in creating/updating this specification. Downstream architecture planning and implementation proceed exclusively through the approved Sandcastle pipeline orchestrators (`scan-plan-implement-fs044-part1..part6.mts`).


## Discovery Artifact: `codebase-map.md`
# Codebase & Runtime Dataflow Map — FS-044 Part 5 of 6

**Run ID:** `20261228T034603-869-9m5p`  
**Branch:** `agent/codebase-mapper-20261228T034603-869-9m5p`  
**Governing Specification:** `functional_specification_044.md` — **Part 5 of 6 Scope Override** (Domain 6 Backend & Colab Batch Notebook ONLY: `§1.3 [F-01..F-05]`, `§7.1 [queue/duplicate protection/metadata/readiness]`, `§7.3`, `§8 [batch/session/circuit-breaker budgets]`, `§9 [EC-01..EC-14]`, `§10 [#8 backend, #9, #11]`)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Direct Studio Notebook}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Scope Boundaries & File Ownership Matrix

### 1.1 In-Scope Files (Editable by Part 5 Implementation)
| File | Lines | Role in Part 5 |
|---|---:|---|
| `platodoom/batch_queue.py` | 2,597 | Canonical GCS FIFO queue engine, covering metadata (`bj_*`), OCC atomic claiming, lease fencing, stale-lease reclaim, cancel/retry, archive compaction, `BatchQueueStore`. **Primary edit target** for duplicate-enqueue protection, `queue_position` reporting, cross-channel metadata, asset re-validation on episode retry, clean soft-limit lease handoff, and GCS progress-delta snapshots. |
| `platodoom/films_colab.py` | 6,568 | Batch notebook `@param` stamper/stager (`L2666–L3290`), receipt-first Selenium batch runner (`L3291–L3833`), smart conditional launcher (`L3850–L4185`), in-memory `_BATCH_AUTORUN_STATE` + `get_batch_colab_autorun_status()` / `stop_batch_colab_autorun()`. **Primary edit target** for continuous multi-session Auto-Continue state machine, `30–60 s` cooldown, 3-consecutive zero-progress circuit breaker (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`), idempotent single-supervisor lock, and rich telemetry. |
| `platodoom/batch_orchestrator.py` | 1,229 | POSIX `fcntl.flock` overlap guard, Gemini compile sweep, `run_batch_orchestrator_tick()`, `trigger_ondemand_orchestrator()`, `get_batch_orchestrator_status()`, `run_batch_cli()`. **Edit target** for aligning CLI/cron multi-session Auto-Continue, `30–60 s` cooldown, shared GCS progress-delta detection, and 3-strike `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` circuit breaker. |
| `scripts/batch_cron_orchestrator.py` | 145 | Standalone cron/CLI entrypoint invoking `run_batch_orchestrator_tick()`. **Edit target** for `--auto-continue` and `--cooldown-sec` CLI flags. |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | 6 cells (7,078 code lines) | Channel-agnostic `{FIFO Batch Notebook}` draining `platodoomsocial/queue/` + `queue/episodes/`. **Edit target** for clip/segment-boundary `SESSION_SOFT_LIMIT_SEC` check + clean lease handoff (without burning retry attempts), Cell 1 metadata/field parity with `batch_queue.py`, and receipt `jobs_handed_off` telemetry. |
| `platodoom/config.py` | 1,075 | Optional additive defaults under `DEFAULT_USER_CONFIG_SCHEMA["batch"]` (e.g., `auto_continue_cooldown_sec: 45`, `auto_continue_max_zero_progress_sessions: 3`) — strictly backwards compatible. |
| `tests/test_fs044_part5_*.py` | new | Dedicated live/unit verification suite covering FS-044 Part 5 contracts (`§10 #8 backend, #9, #11`, `EC-01..EC-14`) without breaking existing batch/FS-035/FS-037/FS-041/FS-042/FS-043 tests. |

> **Bundle Manifest Note (`platodoom/bundle.py`):** All five primary Part 5 source files are already registered in `platodoom/bundle.py` (`L118` `batch_orchestrator.py`, `L119` `batch_queue.py`, `L131` `films_colab.py`, `L194` `MiniMax_H3_Episode_Batch.ipynb`, `L201` `scripts/batch_cron_orchestrator.py`), verified by `tests/test_batch_architecture_and_ui.py::test_07_bundle_manifest_and_node_python_digest_parity`. Keep Part 5 logic inside these existing files (do not introduce unbundled modules unless updating `bundle.py`).

### 1.2 Strictly Out-of-Scope / Deferred Files (DO NOT EDIT in Part 5)
- **Deferred to Part 6 (`scan-plan-implement-fs044-part6.mts`):** `platodoom/films.py` (Studio HTTP API routes `/api/batch/*`, `/api/channels/<cid>/batch/enqueue`, Batch Backlog UI surface, Clip Dialogue UI declutter). Part 5 must keep all existing `batch_queue.py` and `films_colab.py` signatures backwards compatible with `films.py` AND expose clean additive parameters/fields for Part 6 to consume.
- **Disjoint Parts 1–4 & Public Web / Other Studios (DO NOT TOUCH):** `curation/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`. Public `{Public TikTok-Style Website}` FS-035 `<= 15s` single-clip bounds remain strictly untouched (`F-05`).

---

## 2. Current Project Shape & Entry Points

### 2.1 Active Entry Points Touching the Batch Backlog Pipeline
1. **Local Studio HTTP Server (`platodoom/films.py`, deferred to Part 6 — read-only callers):**
   - `POST /api/channels/<cid>/batch/enqueue` (`L28809–L28886`) -> calls `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio")` + `inspect_queues_demand(gcs)`.
   - `POST /api/batch/enqueue` (`L29147–L29195`) -> calls `enqueue_studio_episode_job` / `enqueue_studio_swap_job` + `inspect_queues_demand(gcs)`.
   - `GET /api/batch/queue` & `GET /api/batch/status` (`L29070–L29145`) -> calls `get_batch_colab_autorun_status()`, `inspect_queues_demand(gcs)`, `list_batch_queue_jobs(gcs, queue_kind=..., include_completed=..., limit=...)`.
   - `POST /api/batch/jobs/<batch_job_id>/(cancel|retry)` (`L29197–L29220`) -> calls `cancel_batch_job` / `retry_batch_job` + `inspect_queues_demand(gcs)`.
   - `POST /api/batch/launch` (`L29222–L29237`) -> calls `launch_conditional_batch_on_colab(store, mode=..., queue_filter=..., headless=..., config=..., env=..., worker_fn=..., drive_sync_fn=...)`.
   - `POST /api/batch/stop` (`L29239–L29246`) -> calls `stop_batch_colab_autorun(queue_kind=..., wait_sec=1.0)`.
   - `GET /api/batch/notebooks/(episodes|swap)/<worker_id>/<nb_name>` (`L29248–L29275`) -> serves locally staged (`0o600`) or GCS-backed `.ipynb` via `resolve_staged_batch_notebook_path`.
2. **CLI & Cron Orchestrator Entry Points:**
   - `platodoom batch [status|run|compile]` (`platodoom/cli.py:776,885` -> `platodoom/batch_orchestrator.py::run_batch_cli` `L1197–L1229`).
   - `scripts/batch_cron_orchestrator.py` (`L1–L145`) -> invokes `get_batch_orchestrator_status()` or `run_batch_orchestrator_tick()`.
   - Public Website On-Demand Wake-Up (`platodoom/web_api.py:1403` -> `trigger_ondemand_orchestrator()` -> spawns `scripts/batch_cron_orchestrator.py --social-safety-check --headless --json`).
3. **Colab Pro+ `{FIFO Batch Notebook}` Worker (`notebooks/MiniMax_H3_Episode_Batch.ipynb`):**
   - Cell 0 (Markdown, 5 lines): Overview header.
   - Cell 1 (Code, 1,839 lines): `@param` config block (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`), `HeadlessGCSColabClient`, inline FIFO queue engine (`build_job_custom_metadata`, `_sync_job_fields`, `scan_queued_profiles`, `claim_next_fifo_job`, `BatchLeaseHeartbeat`, `update_job_progress_fenced`, `mark_job_completed_fenced`, `fail_or_requeue_job_fenced`, `ensure_nvme_free_space`, `emit_batch_receipt_and_unassign`), 3.0s CRT watermark renderer, `package_and_publish_web_delivery`, CUDA/VRAM `>= 21 GiB` gate.
   - Cell 2 (Code, 238 lines): ComfyUI + MiniMax-H3 Continuation Pack install, kernel probe, precision/VAE matrix.
   - Cell 3 (Code, 119 lines): NVMe base model downloads + conditional Realism LoRA (`NEED_REALISM_AT_BOOT`) and Turbo LoRA (`PRELOAD_TURBO_LORA` or `NEED_TURBO_AT_BOOT`).
   - Cell 4 (Code, 87 lines): ComfyUI server launch (`--listen 127.0.0.1 --port 8188 --disable-auto-launch --cache-none`) + verification of all 29 official Choice A relay nodes.
   - Cell 5 (Code, 4,790 lines): Choice A `39f`/`51m` relay engine (`L1–L1455`), FS-043 Voice Studio dialogue preflight/hash-scoped download/48 kHz re-mux (`L140–L1600`), ComfyUI graph builders (`build_episode_clip_graph` `L1662`, `build_episode_relay_clip_graph` `L1851`), relay checkpoint plan & verification (`L2408–L3325`), scalable hierarchical FFmpeg stitcher with music ducking & 48 kHz mastering (`stitch_episode_with_music_bed` `L3372–L3950`), main `while True:` FIFO drain loop (`L3973–L4780`), and final `emit_batch_receipt_and_unassign(...)` (`L4782–L4790`).

### 2.2 Runtime Configuration (`platodoom/config.py:151–166`)
`DEFAULT_USER_CONFIG_SCHEMA["batch"]` currently defines:
- `lease_ttl_sec`: `900` (`stale_lease_sec`: `900`)
- `heartbeat_interval_sec`: `60`
- `max_transient_retries`: `2` (3 total attempts)
- `session_soft_limit_sec`: `36000` (10 hours)
- `nvme_min_free_gb`: `15.0`
- `compile_timeout_sec`: `45.0`
- `gemini_compiler_model`: `"gemini-2.5-flash"`
- `archive_completed_after_hours`: `48`, `archive_retention_days`: `30`
- `cron_headless`: `True`, `cron_lock_path`: `"~/.platodoom/locks/batch_orchestrator.lock"`, `cron_log_dir`: `"~/.platodoom/logs/batch_runs"`
- `colab.max_concurrent_sessions`: `3`, `colab.keepalive_interval_sec`: `20`

---

## 3. End-to-End Runtime Dataflow & Storage Architecture

### 3.1 `{GCS Single Source of Truth}` Object Layout
- **Hot Queue Partitions** (scanned with `delimiter="/"` so sub-prefixes are skipped in `O(active_hot_set)`):
  - Studio episodes: `queue/episodes/<batch_job_id>.json` (staged `.ipynb` backups live in `queue/episodes/staged/<worker_id>/<nb>.ipynb`; cold archives live in `queue/episodes/archive/<YYYY-MM>/<batch_job_id>.json`).
  - Studio swap: `queue/swap/<batch_job_id>.json`.
  - Public Social (FS-035): `platodoomsocial/queue/<batch_job_id>.json` (partitioned into `episodes` vs `swap` via covering metadata `bj_queue`).
- **Covering Custom Metadata (`bj_*` on every queue object):**
  - Currently 19 string keys (`bj_schema`, `bj_id`, `bj_queue`, `bj_ns`, `bj_state`, `bj_queued_at`, `bj_created_at`, `bj_lease_exp`, `bj_attempt`, `bj_max_attempts`, `bj_channel`, `bj_source`, `bj_aspect`, `bj_profile`, `bj_exec_mode`, `bj_target`, `bj_prefix`, `bj_progress`, `bj_error_code`).
  - Allows `inspect_queues_demand(gcs)` to execute in `<= 3 s` with **`0` `get_json` media reads**.
  - `list_batch_queue_jobs(gcs)` uses generation-keyed LRU `_JOB_DOC_CACHE` (1,024 entries) so repeated UI polls incur `0` `get_json` reads on unchanged jobs.
- **Per-Episode Published Manifest, Dialogue Tracks & Checkpoints:**
  - `channels/<channel_id>/episodes/<episode_id>/episode.json`
  - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_XX_master_48k.wav` & `clip_XX_guide_32k.wav` (FS-043)
  - `channels/<channel_id>/episodes/<episode_id>/clip_XX.mp4` or `seg_XX_YY.mp4`
  - `channels/<channel_id>/episodes/<episode_id>/relay/relay_XX_{video.mp4,audio.flac,tail_video.latent,tail_audio.latent}` + `relay/relay_meta.json` (FS-042/FS-043)
- **`{Web Delivery Packaging}` Outputs (Topological Commit Order in Cell 1 `package_and_publish_web_delivery`):**
  1. `master_<ep_id>.mp4` (archival master MP4)
  2. `web_<ep_id>.mp4` (faststart H.264/AAC) + `poster_<ep_id>.jpg` (non-black frame)
  3. `video_meta.json` (atomic CAS)
  4. `feeds/catalog.json` (atomic CAS with `<= 5` retries)
  5. Only after (1)–(4) succeed does Cell 5 call `mark_job_completed_fenced(...)` (`POST_PROCESSING -> COMPLETED`).

### 3.2 Local Runtime Files (`0o600` / `0o700`)
- Staged Colab notebooks: `<PLATODOOM_HOME>/staged_notebooks/batch_<queue_kind>_<worker_id>/<notebook_name>` (`0o600`, zero hardcoded secrets verified by `_assert_notebook_has_no_hardcoded_secrets`).
- Orchestrator POSIX mutex & ledger: `~/.platodoom/locks/batch_orchestrator.lock` (`fcntl.flock(LOCK_EX | LOCK_NB)`), `~/.platodoom/locks/batch_sessions.json`.
- Orchestrator run receipts: `~/.platodoom/logs/batch_runs/batch_run_<ts>_<id>.json` + rotating `batch_runs.jsonl` (10 MiB / 5 rotations).

### 3.3 Current End-to-End Execution Flow
1. **Enqueue (`enqueue_studio_episode_job`):** Calls `store.publish_episode_manifest(channel_id, manifest)` which runs:
   - `validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)` (enforces schema, FS-042 `39f`/`51m` continuation presets, FS-043 `dialogue_track` window fit / `DIALOGUE_EXCEEDS_CLIP_WINDOW`, prompt integrity, visual/voice ref limits, stylized vs Realism LoRA checks),
   - `ensure_episode_dialogue_tracks_assembled(gcs, normalized, gcs_output_prefix=...)` (auto-assembles 48 kHz master + 32 kHz guide WAVs with hash caching for every `voice_studio_locked` clip),
   - re-validates via `validate_episode_manifest(..., require_assembled_dialogue=True)`,
   - verifies every referenced GCS asset (visual refs, voice refs, music, dialogue line WAVs, assembled 48 kHz master & 32 kHz guide) via `validate_episode_assets_on_gcs(normalized)` BEFORE writing `episode.json` and syncing `studio_assets/platodoom_logo.png`,
   - then `_write_new_job_record(gcs, record)` writes `queue/episodes/<batch_job_id>.json` with `ifGenerationMatch=0`.
2. **Launch (`launch_conditional_batch_on_colab`):** Runs `inspect_queues_demand(gcs)` (`<= 3 s`), returns `noop=True` if `eligible_gpu_count == 0`, otherwise stages notebook(s) (`stage_batch_colab_notebook`), and in `autorun` mode **stops any prior active worker (`L4003` — bug against `EC-14`!)** and spawns a **single-shot** background thread executing `run_selenium_colab_batch_worker(...)`.
3. **Colab Execution (`MiniMax_H3_Episode_Batch.ipynb`):** Boots once (Cells 1–4), then enters Cell 5 `while True:` loop calling `claim_next_fifo_job` (re-querying GCS on every iteration so mid-run additions are claimed inside the same warm session), renders per-episode isolated segments/clips with write-ahead GCS checkpoints and `BatchLeaseHeartbeat` (every 60 s against 900 s TTL), publishes master + `{Web Delivery Packaging}`, marks `COMPLETED`, cleans `staged_comfy_files` + `job_work_dir`, and exits with `PLATODOOM_BATCH_RECEIPT_JSON:<json>` + `google.colab.runtime.unassign()` when empty.
4. **Selenium Monitoring (`run_selenium_colab_batch_worker`):** Uploads local `.ipynb` in isolated browser profile `films_batch_<queue_kind>`, clicks Run All, polls DOM, checks `PLATODOOM_BATCH_RECEIPT_JSON:` **before** `dialogErrors` so `runtime.unassign()` disconnect modals classify deterministically as `state="completed"`, classifies pre-receipt errors (`COLAB_CELL_ERROR`, `COLAB_SESSION_LIMIT`, `COLAB_RUNTIME_OUTAGE`, `COLAB_RUNTIME_ERROR`, `COLAB_AUTH_EXPIRED`, `COLAB_BROWSER_DISCONNECTED`), and always calls `driver.quit()` in `finally`.

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 4.1 `platodoom/batch_queue.py`
- `_normalize_and_sync_job_record(raw: Mapping[str, Any]) -> Dict[str, Any]` (`L325`) — Canonical record normalizer keeping nested (`lease`, `attempts`, `progress`, `error`, `outputs`) and flat convenience fields synced.
- `build_job_custom_metadata(job: Mapping[str, Any]) -> Dict[str, str]` (`L531`) — Projects `BatchJobRecord` into compact GCS `bj_*` metadata keys.
- `_extract_index_summary_from_list_item(gcs: FilmsGCSStore, item: Mapping[str, Any]) -> Optional[Dict[str, Any]]` (`L564`) — Zero-`get_json` metadata extractor.
- `_list_and_partition_summaries(gcs: FilmsGCSStore, *, queue_scope: str = "all", queue_kind: Optional[str] = None) -> Dict[QueueKind, List[Dict[str, Any]]]` (`L756`) — Parallel `delimiter="/"` queue scanner across `platodoomsocial/queue/`, `queue/episodes/`, `queue/swap/`.
- `inspect_queues_demand(gcs: FilmsGCSStore, *, now_epoch: Optional[float] = None, queue_scope: str = "all") -> Dict[str, Any]` (`L824`) — `<= 3 s` covering-index demand check (`eligible_gpu_count`, `queued_count`, `stale_reclaimable_count`, `active_leased_count`, `failed_count`, `completed_count`, `cancelled_count`, `required_profiles`, `eligible_signatures`).
- `list_batch_queue_jobs(gcs: FilmsGCSStore, *, queue_kind: Optional[str] = None, include_completed: bool = True, limit: int = 200, now_epoch: Optional[float] = None, queue_scope: str = "all") -> Dict[str, Any]` (`L925`) — Deterministic FIFO ordering + generation-cached hydration (`fifo_position` computed on active/queued/pending items in `_hydrate_queue_jobs_for_display` `L856–L922`).
- `enqueue_studio_episode_job(store: Any, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio", batch_job_id: Optional[str] = None, max_transient_retries: int = DEFAULT_MAX_TRANSIENT_RETRIES) -> Dict[str, Any]` (`L1007`) — Validates/assembles/publishes episode manifest and enqueues `QUEUED` ticket.
- `claim_next_fifo_job(gcs: FilmsGCSStore, queue_kind: str, *, worker_id: str, lease_ttl_sec: int = DEFAULT_LEASE_TTL_SEC, now_epoch: Optional[float] = None, queue_scope: str = "all") -> Optional[Tuple[Dict[str, Any], str]]` (`L1524`) — Atomic `ifGenerationMatch` FIFO claim + stale-lease reclaim/exhaustion.
- `record_job_progress(gcs, job_path, *, lease_token, state, stage, label, completed_clips=None, lease_ttl_sec=900, **counters) -> Dict[str, Any]` (`L1858`) — Fenced progress/checkpoint CAS update.
- `complete_batch_job(gcs, job_path, *, lease_token, outputs) -> Dict[str, Any]` (`L1921`) — Fenced terminal `COMPLETED` transition.
- `fail_or_requeue_batch_job(gcs, job_path, *, lease_token, error_code, message, stage, retryable) -> Dict[str, Any]` (`L1975`) — Bounded transient requeue (preserving `queued_at` & `completed_clips`) vs fail-fast `FAILED`.
- `reclaim_or_fail_expired_leases(gcs, *, queue_scope="all", now_epoch=None) -> Dict[str, Any]` (`L2086`) — Server-side stale-lease reclamation before launching Colab GPUs.
- `cancel_batch_job(gcs, batch_job_id, *, queue_kind=None) -> Dict[str, Any]` (`L2280`) — Sets `state="CANCELLED"`, `cancel_requested=True`.
- `retry_batch_job(gcs, batch_job_id, *, queue_kind=None, reset_checkpoints=False) -> Dict[str, Any]` (`L2329`) — Resets `FAILED`/`CANCELLED` job back to `QUEUED` (fresh tail `queued_at`) or `PENDING_COMPILE`.
- `BatchQueueStore` (`L2476–L2597`) — OO facade wrapping all functions above.

### 4.2 `platodoom/channels.py` & `platodoom/dialogue_assembler.py` (Read-Only Reuse)
- `ChannelGCSStore.publish_episode_manifest(channel_id, manifest, *, gcs_output_prefix=None)` (`channels.py:12434–12516`) — Already performs full schema validation, automatic FS-043 Voice Studio dialogue-track assembly (`ensure_episode_dialogue_tracks_assembled`), post-assembly validation (`require_assembled_dialogue=True`), GCS asset verification (`validate_episode_assets_on_gcs`), manifest upload, and watermark logo sync.
- `ChannelGCSStore.validate_episode_assets_on_gcs(manifest)` (`channels.py:12320–12432`) — Verifies every visual ref, voice ref, music track, dialogue line WAV, and assembled 48 kHz master / 32 kHz guide WAV exists with `size > 0` in GCS.
- `effective_clip_visible_duration_sec(num_frames, *, chain_from_previous=False, continuation=None) -> float` (`channels.py:1091–1105`) — Authoritative FS-042 visible duration per clip (`5.0`/`10.12`/`15.08` unchained; `4.25`/`6.38`/`8.50`/`10.62`/`12.75` chained). **Reuse directly** when computing `total_duration_sec` on `BatchJobRecord`!
- `is_dialogue_track_locked(dialogue_track) -> bool` (`channels.py:2721–2725`) — Authoritative check for `dialogue_track.mode == "voice_studio_locked"`.

### 4.3 `platodoom/films_colab.py`
- `_resolve_batch_colab_settings(config=None, env=None) -> Dict[str, Any]` (`L2727`)
- `get_batch_colab_autorun_status() -> Dict[str, Any]` (`L2844`) — **Note:** `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1585` asserts exact equality of two consecutive idle snapshots, so idle fields must be static/deterministic (no live wall-clock drift when idle!).
- `stop_batch_colab_autorun(*, queue_kind=None, wait_sec=0.0) -> Dict[str, Any]` (`L2862`)
- `build_configured_batch_notebook_dict(...)` (`L2903`) & `stage_batch_colab_notebook(...)` (`L3113`)
- `parse_batch_receipt_from_output(combined_output: str) -> Optional[Dict[str, Any]]` (`L3291`)
- `run_selenium_colab_batch_worker(run_id, cancel_event, staged, *, headless=True, repo_dir=None, max_runtime_sec=39600.0, keepalive_interval_sec=20.0, state_callback=None) -> Dict[str, Any]` (`L3309`)
- `launch_conditional_batch_on_colab(store, *, mode="autorun", queue_filter=None, headless=False, config=None, repo_dir=None, env=None, worker_fn=None, drive_sync_fn=None) -> Dict[str, Any]` (`L3850`)

### 4.4 `platodoom/batch_orchestrator.py` & `scripts/batch_cron_orchestrator.py`
- `acquire_orchestrator_lock(lock_path)` (`L197`), `release_orchestrator_lock(fd)` (`L235`), `is_orchestrator_locked(lock_path)` (`L248`)
- `resolve_batch_orchestrator_config(config=None, env=None)` (`L78`)
- `run_batch_orchestrator_tick(...)` (`L552–L1060`) — Already handles POSIX flock, Gemini compile sweep, `reclaim_or_fail_expired_leases`, `inspect_queues_demand`, `recheck_after_exit` loop (`L900–L985`), and `0o600` receipt persistence.
- `scripts/batch_cron_orchestrator.py::build_cron_parser` & `main` (`L21–L141`).

---

## 5. Gap Analysis, Required Code Edits, Additions & Callers

### 5.1 Gap Group A — `platodoom/batch_queue.py` (Cross-Channel Metadata, Duplicate Protection, Queue Position, Retry Validation & Progress/Handoff Helpers)

| Gap ID | Current Code Finding (Evidence) | Required Edit / Addition | Callers & Compatibility |
|---|---|---|---|
| **BQ-01** Duplicate-Enqueue Protection (`§7.1.5`, `EC-03`) | `enqueue_studio_episode_job` (`L1007–L1091`) has **zero** duplicate check: calling it twice for the same `(channel_id, episode_id)` creates two concurrent `QUEUED` jobs and overwrites `episode.json` mid-render. | Add `find_active_duplicate_job(gcs, queue_kind, channel_id, target_id, *, queue_scope="all") -> Optional[Dict[str, Any]]` scanning hot covering metadata (`bj_channel`, `bj_target`, `bj_state` in `{"PENDING_COMPILE", "QUEUED", "CLAIMED", "RENDERING", "POST_PROCESSING"}` — terminal `COMPLETED`/`FAILED`/`CANCELLED` ignored). In `enqueue_studio_episode_job`: extract candidate `episode_id` & `channel_id` **before** calling `store.publish_episode_manifest`; if an active job already exists, **do not mutate GCS or create a second job** — return idempotent result (`ok: True, already_queued: True, duplicate: True, batch_job_id: existing_id, state: existing_state, queue_position: pos, fifo_position: pos, episode_id: ep_id, channel_id: cid, job: existing_doc`, plus `message` indicating current queue position; optionally support `allow_duplicate=False` / `on_duplicate="return"` vs `"raise"` if Part 6 wants HTTP 409 or 200 idempotent). Also guard `retry_batch_job` against retrying a failed/cancelled job if another active job for the same `(channel_id, target_id)` is already active (`DUPLICATE_ACTIVE_JOB`, HTTP 409). | Called by `platodoom/films.py` (`L28880`, `L29191`), `BatchQueueStore.enqueue_episode_job` (`L2518`), and existing tests (`test_batch_storage_and_compiler.py`, `test_batch_architecture_and_ui.py`, `test_fs042_part1_relay_grid_and_caps.py`). Existing tests use unique `episode_id`s per call, so default idempotent check breaks `0` tests. |
| **BQ-02** Queue Position Reporting (`§7.1.3`, `§7.1.5`, `EC-03`) | `enqueue_studio_episode_job` (`L1080–L1091`) and `retry_batch_job` (`L2407–L2414`) do **not** return `queue_position` / `fifo_position`. | Add `compute_fifo_queue_position(gcs, queue_kind, batch_job_id, *, queue_scope="all") -> Optional[int]` using the exact same covering-metadata FIFO ordering as `_hydrate_queue_jobs_for_display` (`L856–L922`, active leased jobs ordered by `(queued_at, batch_job_id)` then `QUEUED` jobs ordered by `(queued_at, batch_job_id)`). Return both `queue_position` and `fifo_position` (1-indexed integer) from `enqueue_studio_episode_job` (fresh & duplicate) and `retry_batch_job`, and populate `fifo_position` + `queue_position` on hydrated job views in `list_batch_queue_jobs`. | Consumed by Part 6 Studio confirmation toast (`"Queued #4 in Batch Backlog — red-blue-surrealism"`) and Backlog table. |
| **BQ-03** Cross-Channel Metadata & Covering Index (`§7.1.3`, `§7.2.2`, Blackboard #2) | `_normalize_and_sync_job_record` (`L325–L528`), `enqueue_studio_episode_job` (`L1019–L1078`), `transition_compiled_job_to_queued` (`L1471–L1505`), and `build_job_custom_metadata` (`L531–L561`) lack: `episode_id` alias, `title`, `summary`, `total_duration_sec`, `dialogue_lock_active`, `dialogue_locked_clip_count`. | Extend `_normalize_and_sync_job_record` and `enqueue_studio_episode_job` (plus `transition_compiled_job_to_queued`) to compute and persist: `episode_id` (mirroring `target_id` when `queue_kind == "episodes"`), `title` (from `normalized_ep.get("title")`), `summary` (from `normalized_ep.get("description") or normalized_ep.get("premise")`), `total_duration_sec` (exact sum via `platodoom.channels.effective_clip_visible_duration_sec` across all clips accounting for FS-042 `39f`/`51m` chains, rounded to 2 decimals), `dialogue_lock_active` (bool via `is_dialogue_track_locked`), and `dialogue_locked_clip_count` (int). Extend `build_job_custom_metadata` + `_extract_index_summary_from_list_item` with compact keys: `bj_clips`, `bj_dur_sec`, `bj_dlg_lock` (`"1"`/`"0"`), `bj_title` (truncated `<= 80` chars) — keeping total custom metadata `< 650 B` (far below GCS 8 KB cap, preserving `0` `get_json` reads). | Must stay 100% wire-compatible with `MiniMax_H3_Episode_Batch.ipynb` Cell 1 `build_job_custom_metadata` & `_sync_job_fields` (**Gap NB-02**). |
| **BQ-04** Asset Re-Validation on Episode Retry (`§7.2.3`, `EC-11`) | `retry_batch_job` (`L2329–L2414`) only calls `gcs.head_object(manifest_path)` and never checks whether referenced episode assets / Voice Studio dialogue WAVs still exist in GCS. | For `qkind == "episodes"` when `has_valid_manifest`, read `episode.json`; if it contains `clips` with explicit `references` or `dialogue_track`, verify referenced assets in GCS via `ChannelGCSStore(gcs_store=gcs).validate_episode_assets_on_gcs(ep_manifest)` (failing fast with `MISSING_ASSET` / `DIALOGUE_AUDIO_MISSING` before mutating queue state). Keep minimal/swap retry fixtures (like `test_batch_architecture_and_ui.py::test_06` which retries a `swap` job on `FakeChannelStore`) working cleanly. Also support optional `channel_store` / `validate_assets: bool = True` kwargs. | Called by `platodoom/films.py:29216`, `BatchQueueStore.retry_batch_job:2594`, `test_batch_storage_and_compiler.py:549`, `test_batch_architecture_and_ui.py:1351`. |
| **BQ-05** Clean Soft-Limit Lease Handoff + GCS Progress-Delta Snapshot (`§7.3.3`, `§7.3.4`, `EC-06`, `EC-07`) | No helper exists to release an active job at the 10h soft limit without burning an attempt (`fail_or_requeue_batch_job` leaves `attempt_count` incremented, which would falsely fail a 4-session 100-clip episode at `max_attempts=3`!), and no helper computes before/after episode + clip checkpoint progress deltas from GCS. | Add: (1) `release_job_for_session_soft_limit(gcs, job_path, *, lease_token, completed_clips=None, clip_current=None, clip_total=None) -> Dict[str, Any]` — fenced CAS transition back to `QUEUED` preserving `queued_at` & `completed_clips`, clearing `lease`, restoring `attempt_count = max(0, cur_att - 1)`, recording `outcome="SESSION_SOFT_LIMIT_HANDOFF"` in `attempts.history`. (2) `snapshot_queue_progress(gcs, queue_kind="episodes", *, queue_scope="all") -> Dict[str, Any]` & `compute_progress_delta(before_snap, after_snap, *, receipt=None) -> Dict[str, Any]` returning `{made_progress: bool, episodes_completed_delta: int, clips_checkpointed_delta: int, ...}` combining GCS state deltas (handling receipt-less mid-episode VM disconnects per `EC-07`!) and receipt counters (`jobs_completed`, `clips_rendered`). | Reused by both `platodoom/films_colab.py` (Auto-Continue supervisor) and `platodoom/batch_orchestrator.py` (CLI/cron Auto-Continue) — eliminates duplicate shadow progress detectors. |

---

### 5.2 Gap Group B — `platodoom/films_colab.py` (Multi-Session Auto-Continue Supervisor, Single-Supervisor Lock, Cooldown & 3-Strike Circuit Breaker)

| Gap ID | Current Code Finding (Evidence) | Required Edit / Addition | Callers & Compatibility |
|---|---|---|---|
| **FC-01** Single-Supervisor Mutual Exclusion (`§7.3.4`, `EC-14`) | `launch_conditional_batch_on_colab` (`L4003–L4006`) unconditionally calls `stop_batch_colab_autorun(...)` before launching, meaning a rapid double-click **kills the active Colab session and spawns a duplicate**! | Under `_BATCH_AUTORUN_LOCK`, check whether any targeted queue supervisor is already active (`supervisor_state in {"LAUNCHING_SESSION", "DRAINING_ACTIVE", "COOLDOWN"}` or `slot["active"]` is True). If already active, **do NOT call `stop_batch_colab_autorun` and do NOT spawn a second thread/Colab session** — return idempotently: `{"ok": True, "mode": "autorun", "noop": False, "already_running": True, "launched": [], "staged": [], "demand": demand, "message": "...", "batch_autorun": get_batch_colab_autorun_status()}` (and if `auto_continue` was requested on an already-running supervisor, optionally keep/arm `auto_continue` cleanly or leave current state intact). Add optional process-level non-blocking advisory lock helper (e.g., `<PLATODOOM_HOME>/locks/batch_supervisor_<queue_kind>.lock`, skipped cleanly when custom `worker_fn` or released on stop) so even separate local processes cannot double-launch. | `test_03` in `test_batch_architecture_and_ui.py` explicitly calls `stop_batch_colab_autorun(wait_sec=2.0)` between launches; `test_fs037_part1_image_studio_engine.py:986,998` checks `get_batch_colab_autorun_status()["active"]`. |
| **FC-02** Continuous Multi-Session Auto-Continue State Machine (`§7.2.4`, `§7.3.4`, `§8`, `EC-06..EC-09`) | `_invoke_runner` (`L4013–L4048`) runs **one** Colab session and exits permanently, even when `eligible_gpu_count > 0` remains after `session_soft_limit` or VM disconnect. No state machine, no `30–60 s` cooldown, no progress-delta tracking, no `3`-strike circuit breaker. | Extend `launch_conditional_batch_on_colab` with backwards-compatible kwargs: `auto_continue: bool = False`, `cooldown_sec: Optional[float] = None` (default `45.0`, clamped to `[30.0, 60.0]` when `cooldown_sec is None` or via config; allow test injection via `cooldown_wait_fn: Optional[Callable[[float, threading.Event], bool]] = None` or explicit test override), `max_zero_progress_sessions: int = 3`. Implement the deterministic supervisor loop per queue (`episodes` / `swap`):<br>1. `IDLE` -> `LAUNCHING_SESSION` (stage fresh notebook with fresh `worker_id`, capture pre-session `before_snap = snapshot_queue_progress(gcs, qk)`).<br>2. `DRAINING_ACTIVE` (run `target_runner(...)`, forwarding live cell/kernel updates to worker slot).<br>3. On session exit:<br>   - If `cancel_event.is_set()` -> `STOPPED_BY_USER` (`auto_continue=False`, `0` further launches).<br>   - Run `reclaim_or_fail_expired_leases(gcs)` (handles `EC-07` mid-episode VM crash cleanly) + `after_snap = snapshot_queue_progress(gcs, qk)` + `demand_post = inspect_queues_demand(gcs)`.<br>   - Compute `delta = compute_progress_delta(before_snap, after_snap, receipt=res.get("receipt"))`; accumulate `cumulative_episodes_completed` & `cumulative_clips_rendered`.<br>   - If `demand_post[qk]["eligible_gpu_count"] == 0`: transition to `COMPLETED_EMPTY` (`0` further launches).<br>   - Else if `not auto_continue` (including runtime disarm via `set_batch_colab_auto_continue(False)`): transition to `PAUSED_BACKLOG_REMAINING` (`0` further launches).<br>   - Else (`auto_continue` armed and `eligible_gpu_count > 0`):<br>     - If `delta["made_progress"]`: reset `consecutive_zero_progress = 0` -> enter `COOLDOWN` (`cancel_event.wait(eff_cooldown)`).<br>     - Else (`0` episodes completed AND `0` new clip checkpoints): increment `consecutive_zero_progress += 1`, record `{session_number, worker_id, error_code, error, stop_reason, finished_at}` into `last_failure_causes` (bounded to last 3). If `consecutive_zero_progress >= max_zero_progress_sessions` (`3`): transition immediately to `HALTED_CIRCUIT_OPEN` with `error_code = "BATCH_AUTOCONTINUE_CIRCUIT_OPEN"`, `circuit_breaker_open = True`, `0` further launches! Else enter `COOLDOWN`.<br>   - After `COOLDOWN` completes: if `cancel_event.is_set()` -> `STOPPED_BY_USER`; re-check `inspect_queues_demand(gcs)` (in case user cancelled remaining items during cooldown!) -> if `0` -> `COMPLETED_EMPTY`, else increment `session_number += 1`, re-stage notebook (refreshing `preload_turbo_lora` against current queue demand!) and loop to `LAUNCHING_SESSION`. | Called by `platodoom/films.py:29226` (Part 6 will pass `auto_continue=bool(body.get("auto_continue", False))`), `tests/test_batch_architecture_and_ui.py` (calls with default `auto_continue=False`, preserving single-session test expectations!). |
| **FC-03** Runtime Auto-Continue Disarm & Stop Semantics (`§7.2.4`, `EC-09`) | `stop_batch_colab_autorun` (`L2862–L2900`) only sets `_BATCH_CANCEL_EVENTS` and has no Auto-Continue flag to disarm or `COOLDOWN` state to interrupt. | Add `set_batch_colab_auto_continue(enabled: bool, *, queue_kind: Optional[str] = None) -> Dict[str, Any]` so Part 6 toggle can arm/disarm Auto-Continue cleanly. Update `stop_batch_colab_autorun` to immediately set `auto_continue = False` on targeted slot(s) and aggregate state, signal `cancel_event.set()` (waking any `COOLDOWN` sleep in `< 50 ms`), transition cleanly to `STOPPED_BY_USER` (`state="stopped"`), and guarantee `0` subsequent Colab launches while leaving GCS checkpoints & queued items untouched. | Called by `platodoom/films.py:29244`, `tests/test_batch_architecture_and_ui.py`. |
| **FC-04** Rich Backlog Telemetry & EC-13 Remote-Worker Awareness (`§7.2.2`, `EC-13`) | `_BATCH_AUTORUN_STATE` (`L2681–L2724`) lacks `supervisor_state`, `auto_continue`, `session_number`, `session_started_at`, `session_elapsed_sec`, `session_soft_limit_sec`, `cumulative_episodes_completed`, `cumulative_clips_rendered`, `consecutive_zero_progress`, `circuit_breaker_open`, `circuit_breaker_code`, `last_failure_causes`, `cooldown_sec`, `cooldown_remaining_sec`, `next_launch_at`, `sessions_history`. | Add all fields above to `_new_batch_worker_slot()` and aggregate `_BATCH_AUTORUN_STATE` (updating `_recompute_aggregate_batch_state_locked()` so `state` stays backwards-compatible `"idle"|"running"|"completed"|"failed"|"stopped"|"opened"` while `supervisor_state` exposes the exact canonical FS-044 enum: `IDLE`, `LAUNCHING_SESSION`, `DRAINING_ACTIVE`, `COOLDOWN`, `COMPLETED_EMPTY`, `STOPPED_BY_USER`, `PAUSED_BACKLOG_REMAINING`, `HALTED_CIRCUIT_OPEN`). **Invariant:** When `IDLE`, keep `session_elapsed_sec == 0.0` and `cooldown_remaining_sec == 0.0` statically so `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1585` equality check passes! For `EC-13`, when `eligible_gpu_count == 0` and `active_leased_count == 0` for `queue_filter="all"`, keep exact message `"Both batch queues are empty — no Colab GPU launched"` (asserted by `test_03` & `test_06`); when `eligible_gpu_count == 0` and `active_leased_count > 0`, still return `noop=True` (`0` duplicate Colab launches) with `"remote_active": True` and clear active-worker notice. | Consumed by Part 6 `GET /api/batch/queue`, `GET /api/batch/status`, and Batch Backlog UI summary bar + active telemetry card. |

---

### 5.3 Gap Group C — `platodoom/batch_orchestrator.py` & `scripts/batch_cron_orchestrator.py`

| Gap ID | Current Code Finding (Evidence) | Required Edit / Addition | Callers & Compatibility |
|---|---|---|---|
| **BO-01** Continuous Auto-Continue Mode in `run_batch_orchestrator_tick` (`§7.3.4`, `§8`, `EC-06..EC-09`) | `run_batch_orchestrator_tick` (`L552–L1060`) only loops when `max_sessions == 1 and recheck_after_exit` (`L900–L985`), has **no** `30–60 s` cooldown, aborts immediately on first `!w_res["ok"]`, uses single-round `pre_sig == post_sig` stagnation break instead of 3-consecutive zero-progress circuit breaker + clip-checkpoint delta, and lacks `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`. | Add backwards-compatible kwargs to `run_batch_orchestrator_tick`: `auto_continue: bool = False`, `cooldown_sec: float = 45.0`, `max_zero_progress_sessions: int = 3`, `sleep_fn: Optional[Callable[[float], None]] = None`. When `auto_continue=True`: run deterministic multi-session continuation using shared `snapshot_queue_progress` + `compute_progress_delta` + `reclaim_or_fail_expired_leases` after each session exit, sleep bounded `30–60 s` cooldown (via `sleep_fn or time.sleep`), reset zero-progress counter on any completed episode or newly checkpointed clip, halt cleanly on `eligible_gpu_count == 0` (`status="COMPLETED"`, `supervisor_state="COMPLETED_EMPTY"`), and trip `status="HALTED_CIRCUIT_OPEN"` / `error_code="BATCH_AUTOCONTINUE_CIRCUIT_OPEN"` / `exit_code=1` with `last_failure_causes` after `3` consecutive zero-progress sessions. Preserve existing `recheck_after_exit=True, auto_continue=False` behavior untouched for `--social-safety-check` (`test_fs035_social_full_parity.py`). | Called by `scripts/batch_cron_orchestrator.py`, `run_batch_cli`, `tests/test_batch_architecture_and_ui.py::test_05`, `tests/test_fs035_social_full_parity.py`. |
| **BO-02** CLI / Cron Flags (`scripts/batch_cron_orchestrator.py`, `batch_orchestrator.py`) | Neither `build_cron_parser` (`scripts/batch_cron_orchestrator.py:21–95`) nor `build_batch_cli_parser` (`platodoom/batch_orchestrator.py:1166–L1194`) exposes `--auto-continue` or `--cooldown-sec`. | Add `--auto-continue` (`action="store_true"`) and `--cooldown-sec` (`type=float`, default `45.0`, validated in `[30.0, 60.0]`) to both CLI parsers and forward into `run_batch_orchestrator_tick(...)`. | Preserves all existing cron invocations unchanged. |

---

### 5.4 Gap Group D — `notebooks/MiniMax_H3_Episode_Batch.ipynb` (Cells 1–5)

#### Verified Already Working in `MiniMax_H3_Episode_Batch.ipynb` (Preserve — Do NOT Regress)
1. **Mid-Run Dynamic FIFO Pickup Inside One Warm Session (`§7.3.1`, `EC-02`):** Cell 5 `while True:` (`L3973–L3995`) re-queries `{GCS Single Source of Truth}` via `claim_next_fifo_job(GCS_CLIENT, "episodes", ...)` after every completed/failed episode without restarting ComfyUI or reloading base weights.
2. **Per-Episode Cross-Channel State Isolation (`§7.3.2`, `F-03`, `EC-12`):** Every iteration re-loads `episode_doc` (`L4016`), `ep_channel`, `ep_gcs_prefix`, `ch_manifest` (`L4023`), `width`/`height`/`active_aspect`/`video_crf` (`L4030–L4037`), `rp_id`/`use_turbo`/`is_base_zero_lora`/`use_realism_lora`/`steps`/`realism_strength`/`shift_video`/`shift_audio`/`eff_ref_image_size` (`L4039–L4068`), `resolved_music_path` (`L4070–L4074`), `segments` (`L4076`), `episode_has_dialogue_lock` (`L4083`), `job_relay_meta` (`L4084`), isolated `job_work_dir = LOCAL_WORK_ROOT / batch_job_id` (`L4000`), and unlinks every file in `staged_comfy_files` + `clip_staged` + `raw_outputs` + `shutil.rmtree(job_work_dir)` in `finally` (`L4357–L4368`, `L4630–L4642`, `L4772–L4780`).
3. **Lazy Mid-Run LoRA Loading (`F-03`, `EC-12`):** Cell 3 downloads boot-needed LoRAs (`L104–L119`), and Cell 5 `build_episode_clip_graph` (`L1744, L1759`) & `build_episode_relay_clip_graph` (`L1959, L1975`) call `download_hf_weight(...)` lazily if a mid-run episode requires `turbo_8step` or `realism_30step` not present at boot.
4. **Full FS-042 & FS-043 Feature Parity (`§7.3.2`):** Choice A `39f`/`51m` latent-space relay chaining, unlimited `1..100+` clip handling, write-ahead GCS per-clip/relay checkpointing & crash resume, hierarchical FFmpeg stitching, Voice Studio audio-guided rendering (`download_dialogue_wav_pair_hash_scoped`, `MiniMaxH3AddGuide`, `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`, 48 kHz master WAV re-mux, `dialogue_track_hash` checkpoint invalidation, 48 kHz mastering & dialogue ducking).
5. **Per-Episode Failure Isolation & Zero-Idle Shutdown (`§7.3.3`, `EC-05`):** `StructuralJobError` fails fast to `FAILED` (`L4736–L4751`), transient `Exception` calls `fail_or_requeue_job_fenced` (`L4752–L4771`), and the loop immediately advances to the next FIFO job. Upon `claimed_pair is None`, loop exits immediately (`stop_reason = "queue_empty"`) and calls `emit_batch_receipt_and_unassign(...)` (`L4782–L4790`) -> prints `PLATODOOM_BATCH_RECEIPT_JSON:<json>` -> executes `google.colab.runtime.unassign()`.

#### Real Gaps to Fix in `MiniMax_H3_Episode_Batch.ipynb`
| Gap ID | Current Code Finding (Evidence) | Required Edit / Addition | Constraints & Verification |
|---|---|---|---|
| **NB-01** Mid-Episode Clip/Segment-Boundary `SESSION_SOFT_LIMIT_SEC` Check & Clean Handoff (`§1.3 F-01`, `§7.3.3`, `§8`, `EC-06`) | `SESSION_SOFT_LIMIT_SEC` is **only** checked at Cell 5 `L3974` (between episodes). A 30–100 clip episode crossing 10 hours mid-episode will keep rendering past `36,000 s` until Colab hard-kills the VM, and naive requeuing would burn an `attempt_count` failure retry! | 1. In Cell 1, add `class SessionSoftLimitReached(RuntimeError)` and `release_job_for_session_soft_limit_fenced(gcs_client, job_path, *, lease_token, completed_clips, clip_current, clip_total) -> dict`: fenced CAS back to `QUEUED` preserving `queued_at` & `completed_clips`, clearing `lease`, restoring `attempt_count = max(0, cur_att - 1)` (zero false failure attempts burned across multi-session episodes!), setting `progress.stage="queued_handoff"`, recording `outcome="SESSION_SOFT_LIMIT_HANDOFF"` in `attempts.history`.<br>2. In Cell 5, check `(time.monotonic() - SESSION_START_MONOTONIC) >= float(SESSION_SOFT_LIMIT_SEC)` **before** rendering each un-checkpointed `single` segment (after `reuse_ok` skip check) AND **before** rendering each un-checkpointed relay clip `pos` inside a `chain` segment (`L4426`). When exceeded: call `release_job_for_session_soft_limit_fenced(...)`, raise `SessionSoftLimitReached(...)`.<br>3. Catch `except SessionSoftLimitReached:` cleanly in the `while True:` loop **before** `except Exception:`, increment `jobs_handed_off += 1`, set `stop_reason = "session_soft_limit"`, and `break` immediately to `emit_batch_receipt_and_unassign(...)`. | Must not trigger on already-checkpointed clips (`reuse_ok == True` / `skip_assembled`). Must preserve `0` wasted GPU idle minutes via immediate `runtime.unassign()`. |
| **NB-02** Cell 1 Wire-Format Parity for Cross-Channel Metadata (`§7.1.3`, `§7.2.2`, Blackboard #2) | Cell 1 `build_job_custom_metadata` (`L548–L579`) and `_sync_job_fields` (`L582–L606`) do not preserve/emit the new cross-channel metadata keys (`bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title` and JSON fields `episode_id`, `title`, `summary`, `total_duration_sec`, `dialogue_lock_active`, `dialogue_locked_clip_count`). Because GCS `put_json(..., custom_metadata=...)` replaces all custom metadata on every CAS write, Colab would strip the new `bj_*` keys the moment it claims a job! | Mirror the exact `build_job_custom_metadata` and `_sync_job_fields` additions from `platodoom/batch_queue.py` (**Gap BQ-03**) into Cell 1 of `MiniMax_H3_Episode_Batch.ipynb`. | Verified via `test_batch_storage_and_compiler.py::test_07` (executes Cell 1 inline worker against live HTTP fake GCS) + new Part 5 interop tests. |
| **NB-03** Receipt Telemetry Enrichment (`emit_batch_receipt_and_unassign`) | Cell 1 `emit_batch_receipt_and_unassign` (`L979–L1018`) does not report `jobs_handed_off` or `session_soft_limit_sec`. | Add optional `jobs_handed_off: int = 0` parameter and include `"jobs_handed_off"` and `"session_soft_limit_sec"` in the emitted `PLATODOOM_BATCH_RECEIPT_JSON:<json>` payload while keeping all existing keys backwards compatible. | Verified by `parse_batch_receipt_from_output` and `test_batch_storage_and_compiler.py::test_06`. |
| **NB-04** Notebook Hygiene Invariants | Existing test suites (`test_batch_storage_and_compiler.py::test_06`, `test_fs042_part4_scalable_episode_assembly.py::test_t1`, `test_fs043_part4_colab_audio_guided_rendering.py::test_t1`) enforce strict structural checks on `MiniMax_H3_Episode_Batch.ipynb`. | Keep cell count = 6 (1 markdown + 5 code), empty `outputs: []` on every cell, valid Python AST per cell, all 9 stampable `@param` fields in Cell 1, zero hardcoded secrets (`_assert_notebook_has_no_hardcoded_secrets`), and zero regression to FS-042/FS-043 AST/runtime contracts. | Run all 4 existing notebook test suites alongside new Part 5 tests. |

---

## 6. Cross-Module Caller & Regression Surface Checklist

Existing test suites that directly exercise Part 5 files and MUST remain 100% green:
1. `tests/test_batch_storage_and_compiler.py` (`test_01..test_07`: covering metadata 0-`get_json`, OCC atomic FIFO claim, fencing/heartbeat/reclaim, bounded retries/cancel/retry/archive, Gemini compiler, notebook AST/secrets/`@param`, Cell 1 inline HTTP interop).
2. `tests/test_batch_architecture_and_ui.py` (`test_01..test_08`: `< 500 ms` cold import budget with zero eager `selenium`/`google.genai`, `0o600` stamping, empty-queue noop string `"Both batch queues are empty — no Colab GPU launched"`, direct-run isolation, receipt-first Selenium monitor, POSIX flock overlap & concurrency caps, live `FilmsLocalServer` `/api/batch/*` routes, `bundle.py` digest parity, cron entrypoint).
3. `tests/test_fs035_social_full_parity.py` (`--social-safety-check`, `recheck_after_exit`, `reclaim_or_fail_expired_leases`, `trigger_ondemand_orchestrator`, FS-035 `<= 15s` public web bounds).
4. `tests/test_fs037_part1_image_studio_engine.py` (`L986, L998`: `get_batch_colab_autorun_status()["active"]` isolation).
5. `tests/test_fs041_part1_voice_studio_contracts_and_store.py` (`L1473, L1585`: exact equality of idle `get_batch_colab_autorun_status()` before/after Voice Studio operations).
6. `tests/test_fs042_part1_relay_grid_and_caps.py` (`L960–L995`: 105-clip batch enqueue/claim/progress/complete).
7. `tests/test_fs042_part4_scalable_episode_assembly.py` (`test_t1..test_t6`: `MiniMax_H3_Episode_Batch.ipynb` static & live FFmpeg hierarchical assembly).
8. `tests/test_fs043_part4_colab_audio_guided_rendering.py` (`test_t1..test_t6`: `MiniMax_H3_Episode_Batch.ipynb` static & live Voice Studio audio-guided rendering & 48 kHz mastering).

