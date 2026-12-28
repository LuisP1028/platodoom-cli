# Refined Specification (Auto-Bridged Stage 1 for FS-044 Part 3 Run `20261228T022822-988-3dj0`)

## Active FS-044 Part 3 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T022822-988-3dj0/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 3 plan (`wayfinder/20261228T022822-988-3dj0/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns Part 3 outage cooldowns, circuit breakers, warm reconnect, Telegram dedup, RSI hygiene & pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 3 code stays cleanly on `agent/plan-20261228T022822-988-3dj0` for human review and merge before running `scan-plan-implement-fs044-part4.mts`.

## FS-044 PART 3 OF 6 Governance, Outage Cooldown, Circuit Breaker, Telegram & RSI Hygiene Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never silently swallow failures, never leave runaway retry storms or unbounded quota queues, and keep outage handling strictly provider-scoped (not per-repo).
- **STRICT PART 3 SCOPE ONLY (`platodoom/rsi/{state,omp_runner,improve,afk,score}.py`, `platodoom/afk/{outer_loop_hook,appliance,provider_status,coordinator,telegram,telegram_commands,cli}.py` & Part 3 pytest suites):**
  - **IN SCOPE (§4.1, §4.2 #1–#2, §4.3, §6, §8 rows 4–5, §9 rows 1, 6, 7, 9, 10, §10 #4, #5a & #7):**
    1. **Authoritative Provider Outage / Cooldown & Exponential Backoff (`platodoom/rsi/state.py`):**
       - Upgrade `provider_cooldowns` in `quota-queue.json` to persist: `outage_active`, `reason_code`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `reset_at_iso` (compat alias), `telegram_notified_at`, `circuit_breaker_tripped`, and `waiting_repos`.
       - Apply bounded exponential backoff on consecutive failures during an active outage: `5 min -> 10 min -> 20 min -> 30 min` (hard cap `30 min`). Provide atomic helpers to record outage failure, mark single Telegram notification sent, trip/clear terminal cold-boot circuit breaker, and clear cooldown + reset `consecutive_failures = 0` on recovery.
    2. **Hard Zero-Churn Cooldown Enforcement Across All Loops (`platodoom/afk/appliance.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/outer_loop_hook.py`):**
       - While a provider (`platodoom-colab` or `agy-gemini`) is in active cooldown (`now < next_retry_at`) or circuit-broken and no compatible live warm session has reappeared:
         * **AFK Main Consumer Loop:** MUST NOT dispatch turns targeting that provider (`0` run directories under `~/.platodoom/afk/runs/`, `0` worktrees, `0` subprocess spawns; leave queued signals cleanly pending).
         * **Periodic Catch-Up Sync (`run_catch_up_sync`):** MUST NOT re-enqueue/trigger failing turns or create new run folders for a cooled-down provider.
         * **Deferred RSI Quota Queue (`drain_due_quota_queue`):** MUST skip items targeting a cooled-down/circuit-broken provider with **`0`** retry counter increments and **`0`** subprocess spawns.
    3. **Terminal Cold-Boot Circuit Breaker (`platodoom/rsi/omp_runner.py`, `platodoom/rsi/state.py`, `platodoom/afk/coordinator.py`):**
       - Classify account-level session quota exhaustion (`"Too many sessions"` / `"Terminate an existing session to continue"`), incompatible `vLLM` auto-context runtime (`--max-model-len auto / -1`), and interactive auth expiration as terminal non-retryable cold-boot faults.
       - Immediately trip the `platodoom-colab` cold-boot circuit breaker (`0` further automated headless Selenium launches until a live warm session appears or operator explicitly sends `/resume` or switches provider).
    4. **Fast Passive Warm-Reconnect Wakeup (`<= 15 s`) (`platodoom/afk/provider_status.py`, `platodoom/afk/appliance.py`):**
       - Add a lightweight passive warm-endpoint liveness probe (`<= 1.5 s` bounded check, `0` worktrees, `0` cold boots, `0` run folders) polled safely in the daemon loop during `platodoom-colab` outage/circuit-breaker state.
       - The instant a healthy live warm Colab session becomes reachable, immediately clear `platodoom-colab` cooldown & circuit breaker, reset `consecutive_failures = 0`, emit strictly **`1`** concise recovery Telegram message (`Colab back online (<model> on <GPU>) — resuming queued work`), and resume queued work without waiting out the 30-minute backoff timer.
    5. **At-Most-One Telegram Outage Alert & Operator Control Plane (`platodoom/afk/coordinator.py`, `platodoom/afk/telegram.py`, `platodoom/afk/telegram_commands.py`, `platodoom/afk/cli.py`):**
       - Outage cooldown and notification deduplication are strictly **provider-scoped**: when `platodoom-colab` transitions healthy -> unavailable across `1..N` enrolled repos, send strictly **`1`** consolidated Telegram message reporting: why execution paused, all waiting enrolled repos, any Part-2 preserved recovery branch/SHA (`afk-saved/<turn_id>`), and concrete recovery actions (reconnect Colab notebook, `/resume`, or `/provider set hybrid|agy`). Emit **`0`** duplicate alerts during the unresolved outage.
       - Display active outage/cooldown state, `reason_code`, and next probe time (or `waiting for warm Colab session` when circuit-broken) in Telegram `/status` and CLI `platodoom afk status`.
       - Wire Telegram `/resume` to clear terminal cold-boot circuit breakers, and wire `/provider set hybrid` / `/provider set agy` to immediately clear/bypass the `platodoom-colab` outage block for eligible stages and resume queued work with confirmation.
    6. **Outer-Loop RSI Outage Deduplication & Bounded Quota-Queue Hygiene (`platodoom/rsi/{state,improve,afk,score}.py`, `platodoom/afk/outer_loop_hook.py`):**
       - Deduplicate consecutive identical infrastructure outage events in `unreviewed-failures.json` (same failure category + normalized outage signature during an active outage window -> at most **`1`** record per outage episode).
       - Exclude pure provider-outage events (`COLAB_UNAVAILABLE`, `"Too many sessions"`, disconnects) with `0` associated agent transcripts from incrementing prompt-skill self-improvement trigger thresholds or launching empty-transcript LLM self-improvement agents.
       - Enforce cooldown respect, exponential backoff, and a bounded attempt ceiling (`<= 5` real post-cooldown attempts -> transition cleanly to `deferred_waiting_for_provider` / `expired`) on `quota-queue.json` items so attempts NEVER spin indefinitely (`attempts: 17+`).
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT implement Part 4 (§5 Live Vision Truthfulness & Zero-Fallback Text-Only GUI Mode) or Parts 5–6 (§7 FILMS Cross-Channel Episode Batch Backlog & Clip Dialogue UI Declutter). Do NOT modify `platodoom/afk/llm_runner.py` vision gating, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/git_stacking.py`, `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,2,4,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 3 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part3_outage_cooldown_telegram_rsi.py` using real isolated temp homes and real local loopback HTTP mock servers (mock Telegram Bot API recording exact outbound message count + mock Colab `/health` & `/v1/models`) verifying: (1) stopping live Colab with `2` enrolled repos emits strictly `1` consolidated Telegram outage alert (not `2`, and `0` duplicates over repeated daemon/catch-up ticks), creates `0` new run directories during cooldown, and produces `0` attempt increments on queued `quota-queue.json` items; (2) bringing the live loopback Colab endpoint back online clears cooldown within `<= 15 s`, sends strictly `1` recovery Telegram message, and resumes queued work; (3) `"Too many sessions"` and incompatible `vLLM` errors immediately trip the cold-boot circuit breaker (`0` repeated Selenium spawns), render clearly in `/status` and `platodoom afk status`, and reset cleanly on `/resume` or `/provider set hybrid|agy`; (4) repeated identical provider outages store `<= 1` deduplicated outage record, trigger `0` empty-transcript LLM self-improvement runs, and bound `quota-queue.json` items to `<= 5` real post-cooldown attempts — plus keep `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `tests/test_fs026_part1_afk_foundation.py`, `tests/test_fs026_part2_afk_factory_e2e.py`, and `tests/test_rsi_pipeline_and_cli.py` 100% green.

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
# Codebase & Runtime Dataflow Map — FS-044 Part 3 of 6
**Provider Outage Cooldowns, Terminal Cold-Boot Circuit Breakers, Fast Warm-Reconnect Wakeup, Single-Alert Telegram Discipline & Outer-Loop RSI Outage Hygiene**

**Run ID:** `20261228T022822-988-3dj0`  
**Authoritative Spec & Glossary:** `functional_specification_044.md` (`§1 [ERR-04, ERR-05 quota]`, `§1.3 [P-04, P-05]`, `§4.1`, `§4.2 #1–#2`, `§4.3`, `§6`, `§8 rows 4–5`, `§9 rows 1, 6, 7, 9, 10`, `§10 #4, #5a & #7`) and `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. Scope Boundaries & Prerequisite State on `main`

### 1.1 Already Merged Prerequisites (Read-Only Contracts)
- **FS-044 Part 1 (`1726dde`):** Active Colab Cell-6 supervision, headless readiness, and terminal cold-boot classification in `scripts/provision_colab_serving.py`:
  - `COLAB_COLD_BOOT_ERROR_SESSION_LIMIT = "COLAB_SESSION_LIMIT"` (`L392`)
  - `COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE = "COLAB_VLLM_INCOMPATIBLE"` (`L393`)
  - `COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED = "COLAB_AUTH_EXPIRED"` (`L394`)
  - `TERMINAL_COLD_BOOT_ERROR_CODES = frozenset({COLAB_SESSION_LIMIT, COLAB_VLLM_INCOMPATIBLE, COLAB_AUTH_EXPIRED})` (`L395–L399`)
  - `ColabColdBootError(RuntimeError)` (`L402–L432`) carrying `.error_code`, `.terminal_cold_boot: bool`, `.reason`, `.stage`, `.category`, `.details`, `.to_dict()`
  - `classify_colab_cold_boot_error(reason="", *, dialog_errors=None, session_limit_dialogs=None, fatal_unassign=None, current_url=None, explicit_error_code=None) -> Dict[str, Any]` (`L435–L590`)
  - `platodoom/session.py:ensure_endpoint()` (`L4179–L4550`) calls `ensure_colab_serving_endpoint(**call_kwargs)` (`L4454`) without swallowing `ColabColdBootError`, so `ColabColdBootError` propagates directly into `platodoom/rsi/omp_runner.py`.
- **FS-044 Part 2 (`ce8a892`):** Multi-round worktree/shim integrity & pre-teardown work preservation (`platodoom/afk/git_stacking.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/state.py`):
  - `execute_turn_for_signal` preserves verified commits onto `afk-saved/<turn_id>` (`preserved_branch`, `preserved_commit_sha`) before teardown and formats them via `_format_preserved_work_suffix(preserved_branch, preserved_commit_sha)` (`coordinator.py:L202–L208`).
  - Existing regression test `tests/test_fs044_part2_worktree_shim_preservation.py` (`test_t4b_stage_c_colab_drop_preserves_stage_a_verified_commit`, `L951–L1012`) asserts that on a `COLAB_UNAVAILABLE` drop with preserved work, the single Telegram outage message contains `"Queued"`, `preserved_branch`, and `preserved_commit_sha`, and `collect_afk_status_snapshot()["preserved_work_by_repo"]` retains the entry.

### 1.2 Strictly Deferred Out-of-Scope Surfaces (DO NOT MODIFY in Part 3)
- **Part 4 (§5 Live Vision Truthfulness & Zero-Fallback Text-Only GUI Completion):** `platodoom/afk/llm_runner.py` vision routing (and preferably zero edits to `llm_runner.py` altogether — see §5.2 below), `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/control_plane.py`.
- **Parts 1–2 Completed / Unrelated Surfaces:** `platodoom/afk/git_stacking.py`, `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/`.
- **Parts 5–6 (§7 FILMS Cross-Channel Batch Backlog & Studio UI):** `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape, Entry Points & Storage Architecture

### 2.1 Active Entry Points Relevant to Part 3
| Entry Point | File & Symbol | Role in Runtime Graph |
|---|---|---|
| AFK Daemon (detached / foreground) | `platodoom/afk/appliance.py:handle_afk_on_cli` → `run_appliance_foreground` | Always-on concurrency-1 `EventQueue` consumer, Telegram poller thread, periodic `drain_due_quota_queue` + `run_catch_up_sync`, `LocalWatchers`, `ChoreCalendarTicker`, `SleepWakeMonitor` |
| AFK Single Cycle / Drain / Run-Spec | `platodoom/afk/coordinator.py:run_afk_cycle`, `drain_afk_queue`, `run_single_spec_turn`, `execute_turn_for_signal` | Shared Steps 1–6 turn coordinator used by daemon (`appliance.py`) and one-shot CLI subcommands (`run-once`, `drain`, `run-spec`) |
| AFK CLI Router & Status | `platodoom/afk/cli.py:run_afk_cli` (lazy Part-2 override to `coordinator.py:handle_afk_status_cli`, fallback `cli.py:_handle_status`) | `platodoom afk status [--json]`, `provider`, `telegram`, `on`, `off`, `drain`, `run-once`, `run-spec`, `preflight` |
| Telegram Command Router & Status | `platodoom/afk/human_questions.py:poll_and_process_telegram_updates`, `format_telegram_status_reply` + `platodoom/afk/telegram_commands.py:route_authorized_telegram_message` | Owner-only Telegram `/status`, `/pause`, `/resume`, `/provider set|repo|status`, `/rsi`, task queueing; **note:** Telegram `/status` is rendered by `human_questions.py:format_telegram_status_reply` (not a `format_afk_status` function in `coordinator.py`) |
| Outer-Loop Post-Turn RSI Hook | `platodoom/afk/outer_loop_hook.py:run_post_turn_rsi_hook`, `evaluate_and_maybe_run_improve`, `drain_due_quota_queue`, `check_agy_quota_reserve` | Bridges AFK turn completion/failure into `~/.platodoom/rsi/` scoring, self-improvement, and deferred `quota-queue.json` draining |
| Standalone RSI CLI & AFK Loop | `platodoom/rsi/cli.py:run_rsi_cli` → `platodoom/rsi/afk.py:run_afk_loop`, `run_afk_cycle`; `platodoom/rsi/score.py:run_score_stage`; `platodoom/rsi/improve.py:run_improve_stage` | Standalone `platodoom rsi afk|watch|run|status` sharing `~/.platodoom/rsi/state/` and `ColabEndpointManager` |
| Colab Endpoint Lifecycle | `platodoom/rsi/omp_runner.py:ColabEndpointManager.acquire` | Borrows warm sessions (`discover_warm_colab_endpoints`) or cold-boots 1 VM (`PlatodoomSession.ensure_endpoint`) |

### 2.2 Authoritative Storage Files & Lock Discipline
All files below use cross-process POSIX `fcntl.flock(LOCK_EX)` + in-process `threading.RLock` + atomic `0o600` writes:
1. **`~/.platodoom/rsi/state/quota-queue.json`** (lock `.quota-queue.lock`, owned by `platodoom/rsi/state.py`):
   - Current schema (`_normalize_quota_queue`, `L695–L714`):
     - `version: 1`, `updated_at: Optional[str]`
     - `pending_items: List[Dict]` — deferred `"score"` / `"improve"` RSI jobs (`id`, `kind`, `run_id`, `turn_id`, `manifest_path`, `reasons`, `not_before_iso`, `enqueued_at`, `attempts`)
     - `provider_cooldowns: Dict[str, Dict]` — keyed by `"platodoom-colab"` / `"agy-gemini"`; currently stores ONLY `{"provider", "reset_at_iso", "reason", "recorded_at"}` (missing `outage_active`, `reason_code`, `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `telegram_notified_at`, `cold_boot_circuit_open`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at`)
2. **`~/.platodoom/rsi/state/unreviewed-failures.json`** (lock `.unreviewed-failures.lock`, owned by `platodoom/rsi/state.py`):
   - Current schema (`_normalize_unreviewed_failures`, `L155–L176`):
     - `entries: List[Dict]` — scored `FAIL` entries deduped by `(run_id, session_id, scorer_name)`
     - `turn_failure_events: List[Dict]` — AFK turn failures deduped ONLY by `event_id` (`tfe-<turn_id>`), capped at 500; currently mixes coding defects with pure infrastructure outages (`session_ids: []`)
3. **`~/.platodoom/afk/state/event-queue.json`** (lock `.event-queue.json.lock`, owned by `platodoom/afk/event_queue.py`):
   - Durable priority queue (`items[]`, `MAX_QUEUE_ITEMS = 500`) fed by `run_catch_up_sync`, Telegram commands, `WebhookServer`, `ChoreCalendarTicker`, `suggestions.py`, `project_bootstrap.py`, and `human_questions.py`.
4. **`~/.platodoom/afk/state/afk-state.json`** (`platodoom/afk/state.py`):
   - Stores `factory_paused`, `active_turn`, `task_attempts`, `preserved_work_by_repo` (Part 2), `shipped_judge_turns_by_repo`, etc.
5. **`~/.platodoom/afk/state/daemon-status.json`** (`platodoom/afk/appliance.py`):
   - Live daemon heartbeat (`state`, `pid`, `pgid`, `active_turn`, `rss_mib`).

---

## 3. End-to-End Runtime Dataflow & Verified Root-Cause Failure Traces

### 3.1 ERR-04 Root-Cause Trace (177 Run Folders, 2/min Retry Storm, Duplicate Telegram Alerts, 17 Deferred RSI Attempts)
```
Colab disconnects
  -> appliance.py main loop (L549) pops work_signal from EventQueue (ZERO cooldown check!)
  -> coordinator.py:execute_turn_for_signal (L238) creates ~/.platodoom/afk/runs/<turn_id> BEFORE checking provider cooldown
  -> sync_repo_afk_branch_before_turn + provision_turn_worktree creates a full git worktree
  -> run_triage_stage -> llm_runner.run_colab_turn -> omp_runner.ColabEndpointManager.acquire -> EndpointUnreachableError
  -> llm_runner raises PlatodoomRunnerError(code="COLAB_UNAVAILABLE", is_colab_unavailable=True)
  -> coordinator.py (L865) calls record_provider_cooldown("platodoom-colab", cooldown_sec=300.0) [FLAT 300s, NO backoff]
  -> coordinator.py (L872) calls _notify_telegram_optional("⏸ Queued ...") [ZERO per-outage deduplication]
  -> appliance.py (L618) discards return value (doesn't keep signal gated in EventQueue)
  -> 60s later: appliance.py (L568–L587) runs BOTH drain_due_quota_queue() AND run_catch_up_sync() UNCONDITIONALLY
     - run_catch_up_sync scans repos and re-enqueues the exact same work signals (for ALL enrolled repos!)
     - 1s later: wait_for_next() pops repo 1 AND repo 2 -> spawns 2 new run dirs + 2 worktrees + 2 more Telegram alerts!
  -> Meanwhile, in drain_due_quota_queue (outer_loop_hook.py:L628–L691):
     - get_due_quota_work() (rsi/state.py:L759) ONLY checks item["not_before_iso"] (which is None when paused on endpoint_paused!) and NEVER checks provider_cooldowns!
     - For kind=="improve": calls evaluate_and_maybe_run_improve(trigger_run_id=item["run_id"]) -> check_agy_quota_reserve() sees cooldown -> calls enqueue_quota_work() AGAIN with same id -> rsi/state.py:L748 blindly runs merged["attempts"] += 1 (17+ fake attempts during cooldown, ZERO attempt cap!)
     - For kind=="score": does NOT check provider cooldown at all -> invokes run_score_stage -> hits Colab again every 60s!
```

### 3.2 ERR-05 Root-Cause Trace (14+ Tight-Loop `"Too many sessions"` Cold Boots & Empty-Transcript RSI Improve Runs)
```
No warm Colab session -> omp_runner.ColabEndpointManager.acquire() (L697–L705)
  -> ZERO circuit-breaker check before calling session.ensure_endpoint(auto_provision=True, headless_launch=True)
  -> scripts/provision_colab_serving.py raises ColabColdBootError(error_code="COLAB_SESSION_LIMIT", terminal_cold_boot=True)
  -> platodoom/session.py:ensure_endpoint() (L4454) does NOT swallow it -> propagates to omp_runner.py
  -> BUG 1: omp_runner.py does NOT catch ColabColdBootError, does NOT trip any circuit breaker, and does NOT convert it into an EndpointUnreachableError subclass!
  -> BUG 2: llm_runner.py:run_colab_turn() (L1101–L1116) ONLY catches ColabModelMismatchError and EndpointUnreachableError -> raw ColabColdBootError escapes straight into coordinator.py:L894 (`except Exception as exc:`)!
  -> BUG 3: coordinator.py:L896 checks is_transient_infra_error(exc) -> False for "Too many sessions" -> marks turn status="failed", does NOT set skip_rsi=True, does NOT record provider cooldown or trip circuit breaker!
  -> BUG 4: coordinator.py finally (L965) runs run_post_turn_rsi_hook() -> _classify_turn_failure_event() builds unique event_id=f"tfe-{turn_id}" with session_ids=[] -> appends ANOTHER duplicate entry to unreviewed-failures.json!
  -> BUG 5: evaluate_and_maybe_run_improve() sees unreviewed_turn_failure_count >= 1 -> triggers run_improve_stage() on 19 empty-transcript outage records (wasting GPU/LLM calls)!
```

### 3.3 Warm-Reconnect Recovery & Status Visibility Gaps
- `platodoom/afk/provider_status.py:collect_live_colab_status_summary()` (`L250–L389`) intentionally calls `list_active_sessions(probe_live=False)` to stay `< 1s` for CLI status — it NEVER performs a live passive HTTP probe. There is currently **zero passive warm-endpoint recovery poller** in `appliance.py`, so recovering from a 30-minute backoff or circuit-broken outage would wait up to 30 minutes (or forever) even after the operator opens a new Colab notebook.
- `platodoom/afk/telegram_commands.py`:
  - `/resume` (`L911–L918`) only clears `factory_paused`, never resets `cold_boot_circuit_open` or provider cooldowns.
  - `/provider set <mode>` (`L1040–L1055`) and `/provider repo <id> <mode>` (`L1094–L1107`) never clear/bypass `platodoom-colab` outage cooldown or wake `EventQueue.notify_wake()`.
  - `appliance.py` (`L290–L308`) never passes `on_resume` to `TelegramRuntimeHooks`.
- `collect_afk_status_snapshot()` (`coordinator.py:L1413`), `handle_afk_status_cli()` (`coordinator.py:L1711`), `_handle_status()` (`cli.py:L197`), `format_telegram_status_reply()` (`human_questions.py:L431`), and `format_telegram_provider_reply()` (`telegram_commands.py:L330`) do NOT surface `provider_cooldowns` / `outage_active` / `reason_code` / `next_retry_at` / `wait_sec` / `cold_boot_circuit_open` (`"waiting for warm Colab session"`).

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 4.1 Read-Only Reuse (External to Part 3 Edits — DO NOT MODIFY)
| Module | Function / Symbol | Signature & Return Contract |
|---|---|---|
| `scripts/provision_colab_serving.py` | `ColabColdBootError`, `TERMINAL_COLD_BOOT_ERROR_CODES`, `COLAB_COLD_BOOT_ERROR_SESSION_LIMIT`, `COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE`, `COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED` | `ColabColdBootError(message, *, error_code, terminal_cold_boot, reason, stage, category, details)` — canonical Part 1 terminal cold-boot exception & constants (`L392–L432`) |
| `scripts/provision_colab_serving.py` | `classify_colab_cold_boot_error` | `(reason="", *, dialog_errors=None, session_limit_dialogs=None, fatal_unassign=None, current_url=None, explicit_error_code=None) -> {"error_code", "terminal_cold_boot", "category", "matched_signal"}` (`L435–L590`) |
| `scripts/provision_colab_serving.py` | `discover_warm_colab_endpoints` | `(repo_dir=None, target_model=None, *, allow_leased_switch=False, probe_timeout_sec=0.65, env=None, ...) -> {"match_type", "candidate", "probe", "probed_count", "elapsed_ms", ...}` (`L7715+`, bounded `<= 1.2s` concurrent registry probe, `0` cold boots) |
| `curation/api_client.py` | `normalize_colab_endpoint_url`, `probe_colab_qwen_endpoint`, `resolve_serving_bearer_token` | Lightweight HTTP `/v1/models` + `/health` probe (`timeout_sec=1.2`, `verify_inference=False`) returning `{"ok", "online", "served_models", "models", "model_details", "gpu_tier", ...}` |
| `platodoom/afk/llm_runner.py` | `PlatodoomRunnerError`, `get_shared_colab_endpoint_manager`, `release_shared_colab_endpoint_managers` | `run_colab_turn()` (`L1107`) already catches `EndpointUnreachableError` (and any subclass!) and re-raises `PlatodoomRunnerError(..., code="COLAB_UNAVAILABLE", is_colab_unavailable=True) from exc` preserving `err.__cause__` |
| `platodoom/afk/coordinator.py` | `_format_preserved_work_suffix` (`L202`), `_notify_telegram_optional` (`L211`) | Existing Part 2 preserved-branch formatting and redacted Telegram delivery helper |
| `platodoom/afk/provider_status.py` | `resolve_effective_provider_config` (`L165`), `is_pure_agy_configuration` (`L226`), `collect_live_colab_status_summary` (`L250`) | Effective `repo > settings > default` provider resolution & pure-`agy` zero-probe short-circuit |

### 4.2 In-Scope Modules & Functions to Extend (Reuse, Zero Shadow Implementations)
| File | Existing Functions & Exact Current Signatures |
|---|---|
| `platodoom/rsi/state.py` | `record_provider_cooldown(provider_key, *, reset_at_iso=None, cooldown_sec=300.0, reason="rate_limited", paths=None) -> Dict` (`L793`); `is_provider_in_cooldown(provider_key, *, now_epoch=None, paths=None) -> Dict` (`L823`); `get_earliest_quota_reset(*, provider_keys=None, now_epoch=None, paths=None) -> Optional[Dict]` (`L847`); `enqueue_quota_work(item, paths=None) -> Dict` (`L723`); `get_due_quota_work(now_epoch=None, paths=None) -> List[Dict]` (`L759`); `dequeue_quota_work(item_ids, paths=None) -> Dict` (`L775`); `record_turn_failure_event(event, paths=None) -> Dict` (`L573`); `get_unreviewed_failure_stats(now_epoch=None, paths=None) -> Dict` (`L647`) |
| `platodoom/rsi/omp_runner.py` | `EndpointUnreachableError`, `ColabModelMismatchError`, `ColabEndpointManager.acquire(cancel_event=None) -> EndpointContext` (`L503`), `ColabEndpointManager.probe_alive(timeout_sec=3.0) -> bool` (`L785`) |
| `platodoom/afk/provider_status.py` | `collect_live_colab_status_summary(settings, repos=(), *, env=None) -> Optional[Dict]` (`L250`), `resolve_effective_provider_config(settings, repo=None) -> Dict` (`L165`), `is_pure_agy_configuration(settings, repos=()) -> bool` (`L226`) |
| `platodoom/afk/event_queue.py` | `EventQueue.pop_next(*, paused=False, repos=(), afk_state=None, target_repo_id=None) -> Optional[Dict]` (`L295`), `EventQueue.wait_for_next(*, stop_event, is_paused=..., get_context=..., poll_fallback_sec=None, timeout_sec=None) -> Optional[Dict]` (`L363`) |
| `platodoom/afk/appliance.py` | `run_catch_up_sync(*, repos, settings, event_queue, ...) -> Dict` (`L88`), `run_appliance_foreground(...) -> int` (`L181`) |
| `platodoom/afk/coordinator.py` | `execute_turn_for_signal(...) -> Dict` (`L227`), `run_afk_cycle(...) -> Dict` (`L1014`), `collect_afk_status_snapshot(*, paths=None, rsi_paths=None, env=None) -> Dict` (`L1413`), `handle_afk_status_cli(...) -> int` (`L1711`) |
| `platodoom/afk/telegram.py` | `resolve_telegram_credentials(...) -> Dict` (`L76`), `send_telegram_message(...) -> Dict` (`L376`) |
| `platodoom/afk/telegram_commands.py` | `TelegramRuntimeHooks` (`L97`), `format_telegram_provider_reply(...) -> str` (`L330`), `route_authorized_telegram_message(...) -> Dict` (`L851`) |
| `platodoom/afk/human_questions.py` | `format_telegram_status_reply(questions_store, afk_state, *, suggestions_store=None, repos=(), settings=None, runtime_hooks=None, env=None) -> str` (`L431`), `poll_and_process_telegram_updates(...) -> Dict` (`L557`) |
| `platodoom/afk/cli.py` | `_handle_status(args, *, paths, env, output_fn) -> int` (`L197`), `_handle_provider(...) -> int` (`L542`), `_handle_telegram(...) -> int` (`L413`) |
| `platodoom/afk/outer_loop_hook.py` | `check_agy_quota_reserve(...) -> Dict` (`L84`), `evaluate_and_maybe_run_improve(...) -> Dict` (`L216`), `_classify_turn_failure_event(turn_result, repo) -> Optional[Dict]` (`L407`), `run_post_turn_rsi_hook(...) -> Dict` (`L427`), `drain_due_quota_queue(settings, ...) -> Dict` (`L615`) |
| `platodoom/rsi/improve.py` | `run_improve_stage(opts, score_index, endpoint_mgr, logger, cancel_event, ...) -> Dict` (`L218`) |
| `platodoom/rsi/score.py` | `run_score_stage(opts, manifest, endpoint_mgr, logger, cancel_event, ...) -> ScoreIndex` (`L1050–L2434`) |
| `platodoom/rsi/afk.py` | `run_afk_cycle(opts, afk_cfg, ...) -> Dict` (`L90`), `_should_trigger_improve(...) -> bool` (`L53`) |

---

## 5. Required Code Edits, Additions & Caller Wiring

### 5.1 `platodoom/rsi/state.py` — Authoritative Outage/Cooldown Store, Circuit Breaker, Deduplicated Outage Failures & Bounded Quota Queue
1. **Provider Outage & Exponential Backoff (`quota-queue.json:provider_cooldowns`):**
   - Constants: `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC = (300.0, 600.0, 1200.0, 1800.0)` (`5m -> 10m -> 20m -> 30m` capped at `1800s`), `MAX_QUOTA_QUEUE_ATTEMPTS = 5`.
   - Extend `record_provider_cooldown(...)` (backward-compatible keyword extensions: `reason_code: Optional[str] = None`, `reason_detail: Optional[str] = None`, `terminal_cold_boot: bool = False`, `now_epoch: Optional[float] = None`):
     - When an active outage already exists for `provider_key`: preserve `first_failed_at` and existing `telegram_notified_at`, increment `consecutive_failures` (`prev + 1`), and compute `next_retry_at` / `reset_at_iso` using `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC[min(consecutive_failures - 1, 3)]` (unless explicit `reset_at_iso` or explicit non-default `cooldown_sec` override is provided).
     - When `terminal_cold_boot=True` (or `reason_code in TERMINAL_COLD_BOOT_ERROR_CODES`): set `cold_boot_circuit_open = True`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at` (preserving original timestamp if already open).
     - Persist all §4.1 #1 required fields: `outage_active: True`, `reason_code`, `reason` (compat), `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `reset_at_iso` (synchronized alias), `telegram_notified_at`, plus circuit-breaker fields.
   - Extend `is_provider_in_cooldown(provider_key, *, now_epoch=None, paths=None)`:
     - Return existing keys (`in_cooldown`, `reset_at_iso`, `wait_sec`, `reason`) PLUS `outage_active`, `reason_code`, `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `telegram_notified_at`, `cold_boot_circuit_open`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at`.
     - Note semantics: `in_cooldown = (now < next_retry_at)` while `outage_active` remains `True` across expired retry windows until explicitly cleared on recovery; `cold_boot_circuit_open` blocks cold boots indefinitely until warm session reconnects or `/resume`.
   - Add atomic helpers (all under `_state_file_mutex`):
     - `get_all_provider_outages(*, now_epoch=None, paths=None) -> Dict[str, Dict[str, Any]]` (for status snapshot/UI)
     - `is_cold_boot_circuit_open(provider_key="platodoom-colab", *, paths=None) -> Dict[str, Any]`
     - `claim_provider_outage_telegram_alert(provider_key, *, now_epoch=None, paths=None) -> Dict[str, Any]` (atomically checks `telegram_notified_at is None`, stamps `telegram_notified_at = now_iso` if unclaimed, and returns `{"should_notify": bool, "outage": rec}` so concurrent callers can NEVER send 2 alerts!)
     - `clear_provider_cooldown(provider_key, *, clear_circuit_breaker=True, paths=None) -> Dict[str, Any]` (resets `outage_active=False`, `consecutive_failures=0`, clears `next_retry_at`/`reset_at_iso`, clears `cold_boot_circuit_open` when requested, clears `telegram_notified_at`, and returns `{"cleared": bool, "was_outage_active": bool, "was_telegram_notified": bool, "previous": prev_rec}` so recovery sender emits **strictly ONE** recovery notice!)
     - `reset_cold_boot_circuit_breaker(provider_key="platodoom-colab", *, clear_cooldown=True, paths=None) -> Dict[str, Any]` (invoked by `/resume` and `/provider set`).
2. **Deduplicated Outage Failure Tracking (`unreviewed-failures.json:turn_failure_events`):**
   - Add canonical outage classifier & fingerprint normalizer (`is_infrastructure_outage_event(...)`, `compute_outage_failure_fingerprint(failure_category, error_code, summary)` stripping volatile turn IDs, timestamps, URLs, worktree paths, PIDs).
   - Extend `record_turn_failure_event(event, paths=None)`:
     - Tag `is_infra_outage: bool` and `outage_fingerprint: Optional[str]` (plus `has_transcripts: bool` derived from non-empty `session_ids` / transcript evidence).
     - When `is_infra_outage` is True, check existing **unreviewed** `turn_failure_events` for the same `outage_fingerprint`: if present, increment `occurrence_count`, update `last_seen_at` and `latest_turn_id`, persist, and return `{"recorded": False, "deduplicated": True, "event_id": existing["event_id"], "doc": doc}` — guaranteeing **`<= 1` deduplicated outage failure record** per outage episode!
   - Extend `get_unreviewed_failure_stats(now_epoch=None, paths=None)`:
     - Partition unreviewed `turn_failure_events` into:
       - Actionable agent-failure events (non-outage OR transcript-bearing): reported in `unreviewed_turn_failure_count` / `unreviewed_turn_failure_events` (so pure zero-transcript infrastructure outages NEVER increment prompt-skill self-improvement thresholds!).
       - Pure zero-transcript infrastructure outage/harness events: reported cleanly in `unreviewed_infra_outage_count` / `unreviewed_infra_outage_events` (visible in telemetry & `platodoom afk status`, never triggering empty-transcript LLM improve runs!).
3. **Bounded `quota-queue.json` Attempt Hygiene (`<= 5` Real Post-Cooldown Attempts):**
   - Extend `enqueue_quota_work(item, *, increment_attempt: bool = False, max_attempts: int = MAX_QUOTA_QUEUE_ATTEMPTS, paths=None)`:
     - Persist `provider` (default `"platodoom-colab"` if omitted or inferred), `status` (`"pending"` | `"deferred_waiting_for_provider"` | `"expired"`), `max_attempts` (`<= 5`), and `attempts` (`0` on initial cooldown deferral when no execution ran, or incremented ONLY when `increment_attempt=True` after a real post-cooldown attempt!).
     - When `attempts >= max_attempts`, transition `status = "expired"` and stamp `expired_at`.
     - Apply bounded exponential backoff (`300s -> 600s -> 1200s -> 1800s`) to `not_before_iso` when `increment_attempt=True` and no explicit `not_before_iso` was passed.
   - Extend `get_due_quota_work(now_epoch=None, *, include_cooled_down=False, paths=None)`:
     - Exclude items where `status == "expired"` or `int(attempts) >= int(max_attempts)`.
     - Unless `include_cooled_down=True`, check item's `provider` against `doc["provider_cooldowns"]`: skip items whose provider is currently in active cooldown (`now < next_retry_at`) OR has `cold_boot_circuit_open == True`!
   - Add `record_quota_work_attempt_failure(item_id, *, reason=None, not_before_iso=None, paths=None)` (or `increment_attempt=True` path in `enqueue_quota_work`) to cleanly track real post-cooldown attempts and expire at `max_attempts`.

### 5.2 `platodoom/rsi/omp_runner.py` — Cold-Boot Circuit-Breaker Gate & `TerminalColdBootError` (Zero `llm_runner.py` Edits Needed!)
- Define `class TerminalColdBootError(EndpointUnreachableError)` carrying `error_code: str`, `code: str`, `terminal_cold_boot: bool = True`, `category: str`, `reason: str`, `circuit_already_open: bool = False`.
- Inside `ColabEndpointManager.acquire(cancel_event=None)` (`L503–L783`):
  1. Warm-endpoint reuse paths (Path 1 `active_session`, Path 2 `attached_endpoint`, Path 3 `discover_warm_colab_endpoints` at `L565` & `L627`) STILL run BEFORE checking the cold-boot circuit breaker. If a healthy warm endpoint IS attached/reused, call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=resolve_rsi_paths(env=self.env))` so stale circuit-breaker/cooldown state clears automatically on attach!
  2. Immediately before cold-boot provisioning (`PlatodoomSession(...)` / `session.ensure_endpoint(auto_provision=True, headless_launch=True)` at `L668–L705`):
     - Check `cb = is_cold_boot_circuit_open("platodoom-colab", paths=rsi_paths)`: if `cb["open"]`, raise `TerminalColdBootError(..., error_code=cb["reason_code"], circuit_already_open=True)` immediately with **`0` `PlatodoomSession` / Selenium spawns**!
  3. Wrap `session.ensure_endpoint(auto_provision=True, headless_launch=True)` (`L705`) in `try/except`:
     - Catch `ColabColdBootError` (imported from `scripts.provision_colab_serving`) AND inspect `RuntimeError` via `classify_colab_cold_boot_error(str(exc))`:
     - If `terminal_cold_boot` is True (`COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`):
       - Immediately persist `record_provider_cooldown("platodoom-colab", reason=err_code, reason_code=err_code, reason_detail=str(exc), terminal_cold_boot=True, paths=rsi_paths)`
       - Raise `TerminalColdBootError(str(exc), error_code=err_code, category=category, reason=str(exc)) from exc`
     - If non-terminal provisioning/outage error: raise `EndpointUnreachableError(str(exc)) from exc`.
- **Why this cleanly avoids touching `platodoom/afk/llm_runner.py`:**
  - `llm_runner.py:run_colab_turn()` (`L1107`) already catches `EndpointUnreachableError` (which catches `TerminalColdBootError` automatically!) and wraps it as `PlatodoomRunnerError(..., code="COLAB_UNAVAILABLE", is_colab_unavailable=True) from exc`.
  - Downstream `coordinator.py` inspects `err.__cause__` (extracting `TerminalColdBootError.error_code` / `.terminal_cold_boot`) AND falls back to `classify_colab_cold_boot_error(str(err))`, getting exact terminal cold-boot fidelity with **0 changes to `llm_runner.py`** (preserving strict Part 4 deferral)!

### 5.3 `platodoom/afk/provider_status.py` — Fast `<= 1.5s` Passive Warm-Endpoint Recovery Probe
- Keep `collect_live_colab_status_summary()` fast and disk-only (`probe_live=False`) so `< 1s` `platodoom afk status` and `preflight` never regress.
- Add `probe_warm_colab_recovery(settings, repos=(), *, active_session=None, timeout_sec=1.2, env=None) -> Dict[str, Any]`:
  - Short-circuits immediately with `{"available": False, "skipped_pure_agy": True, "elapsed_ms": 0.0}` when `is_pure_agy_configuration(settings, repos)` is True (`0` network I/O, `0` cold boots).
  - Probes in order within strict `<= 1.5 s` total budget (`verify_inference=False`, `0` worktrees, `0` run folders, `0` cold boots):
    1. `active_session.endpoint_url` (if provided)
    2. Explicit `settings.providers.colab_endpoint_url` or `env["PLATODOOM_AFK_COLAB_ENDPOINT_URL"]` (using `curation.api_client.probe_colab_qwen_endpoint` with `timeout_sec=min(timeout_sec, 1.2)`)
    3. Cross-registry warm discovery via `discover_warm_colab_endpoints(target_model=eff["platodoom_model"], allow_leased_switch=False, probe_timeout_sec=min(timeout_sec, 1.2), env=...)`
  - Returns `{"available": bool, "endpoint_url": Optional[str], "model_alias": Optional[str], "gpu_tier": Optional[str], "elapsed_ms": float}`.
- Add small helper `resolve_repo_cooldown_provider(settings, repo=None) -> Optional[str]` mapping effective provider config to cooldown key (`"platodoom-colab"` vs `"agy-gemini"`, returning `None` for `platodoom-colab` when repo/global mode is `"agy"` or `failover_policy == "fallback-agy"`).

### 5.4 `platodoom/afk/event_queue.py` — Cooldown-Aware Non-Destructive Dispatch Predicate
- Extend `EventQueue.pop_next(..., can_dispatch: Optional[Callable[[Mapping[str, Any]], bool]] = None)` (`L295`) and pass `can_dispatch=ctx.get("can_dispatch")` inside `EventQueue.wait_for_next` (`L376`):
  - When `callable(can_dispatch)` returns `False` for an item, append the item to `keep` (leaving it safely queued in `event-queue.json` without popping or deleting it) and continue scanning for other dispatchable items (e.g. an `agy` repo or `explicit_rsi` item).
  - 100% backward-compatible default (`can_dispatch=None`).

### 5.5 `platodoom/afk/telegram.py` — Consolidated Outage & Recovery Alert Formatters
- Add reusable pure formatting helpers (reusing `redact_text`):
  - `format_provider_outage_alert(*, provider_key, reason_code, reason_detail, waiting_repos, terminal_cold_boot=False, next_retry_at=None, preserved_branch=None, preserved_commit_sha=None) -> str`:
    - **Must include `"Queued"`** (preserves Part 2 test contract `test_t4b_stage_c_colab_drop_preserves_stage_a_verified_commit`!), canonical `reason_code`, human-readable cause, all waiting enrolled repo IDs, optional `Preserved branch: \`<branch>\` (<sha>)`, and explicit operator recovery commands (reconnect a Colab notebook, `/provider set hybrid`, `/provider set agy`, and `/resume` if circuit-broken).
  - `format_provider_recovery_alert(*, provider_key="platodoom-colab", model_alias=None, gpu_tier=None, via="warm_reconnect") -> str`:
    - Concise single recovery message (e.g., `"✓ Colab back online (`<model>` on `<GPU>`) — resuming queued work"`).

### 5.6 `platodoom/afk/coordinator.py` — Zero-Churn Dispatch Gate, Consolidated Outage Handling, Recovery & Status Snapshot
1. **Top-of-`execute_turn_for_signal` Hard Cooldown Gate (`L227–L240`):**
   - **BEFORE** `ensure_dir_cached(run_dir)` (`L239`), `_set_active_turn_state`, or `provision_turn_worktree`:
     - Resolve effective provider for `(settings, repo)`.
     - If provider is `"platodoom-colab"` (and `failover_policy != "fallback-agy"`):
       - Inspect `cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)`.
       - If `cd["in_cooldown"]` or `cd["cold_boot_circuit_open"]`:
         - Run a single bounded passive warm check (`probe_warm_colab_recovery(..., timeout_sec=1.2)`); if warm endpoint IS live, clear cooldown & circuit breaker, emit 1 recovery Telegram notice (if outage was previously notified), and proceed normally!
         - Otherwise immediately return `{"status": "queued", "cooldown_active": True, "circuit_open": bool(cd["cold_boot_circuit_open"]), "error_code": cd.get("reason_code"), "next_retry_at": cd.get("next_retry_at"), "run_dir": None, "preserved_branch": None, "preserved_commit_sha": None}` with **`0` run directories, `0` worktrees, `0` cold boots, `0` Telegram messages**!
2. **Outage / Terminal Cold-Boot Exception Handling (`execute_turn_for_signal`, `L855–L935`):**
   - Extract canonical `reason_code` and `terminal_cold_boot` from `PlatodoomRunnerError` (checking `err.__cause__` for `TerminalColdBootError` / `ColabColdBootError` and `classify_colab_cold_boot_error(str(err))`), AND catch direct `TerminalColdBootError` / `ColabColdBootError` if raised outside `llm_runner`.
   - When provider outage or terminal cold boot occurs (note: for `terminal_cold_boot=True`, trip the circuit breaker unconditionally even if `failover_policy != "queue"`, and when `failover_policy == "queue"` return `status="queued"` with `skip_rsi=True` and record at most 1 deduplicated outage record via `record_turn_failure_event` ONLY if tracked — never spamming `unreviewed-failures.json`!):
     - Preserve verified work first (`_preserve_work_if_needed(reason=str(err), error_code=eff_code)` — Part 2 invariant preserved!).
     - Call `record_provider_cooldown("platodoom-colab", reset_at_iso=err.reset_at_iso, reason=eff_code, reason_code=eff_code, reason_detail=str(err), terminal_cold_boot=is_terminal, paths=eff_rsi)`.
     - Call `claim = claim_provider_outage_telegram_alert("platodoom-colab", paths=eff_rsi)`.
     - **ONLY if `claim["should_notify"]` is True:** build consolidated message via `format_provider_outage_alert(...)` listing ALL waiting enrolled active/maintenance repos targeting `platodoom-colab` (plus `preserved_branch`/`preserved_commit_sha` if saved) and send via `_notify_telegram_optional(...)`! On subsequent failures during the same outage (`claim["should_notify"] == False`), send **`0` duplicate Telegram messages**!
3. **`run_afk_cycle` (`L1014–L1135`):**
   - Enforce cooldown gate BEFORE `drain_due_quota_queue`, BEFORE popping `EventQueue` `work_signal` items, and BEFORE `scan_all_repos` (after checking passive warm recovery if outage active).
   - Also pass `rsi_paths=eff_rsi` into `poll_and_process_telegram_updates(...)` (`L1047`), and fix `chosen_sig = pick.get("candidate") or pick.get("signal")` (`L1122`) so `select_next_work_candidate`'s return key `"candidate"` is properly consumed!
4. **Status Snapshot & CLI (`collect_afk_status_snapshot` `L1413`, `handle_afk_status_cli` `L1711`, plus fallback `cli.py:_handle_status` `L197`):**
   - Populate `"provider_outages": get_all_provider_outages(paths=eff_rsi)` and `"rsi": {..., "unreviewed_infra_outages": rsi_stats["unreviewed_infra_outage_count"]}` in `collect_afk_status_snapshot()`.
   - Render active outage/cooldown state clearly in `handle_afk_status_cli()` and `cli.py:_handle_status()`: show provider name, `reason_code`, remaining cooldown (`next_retry_at` / `wait_sec`), or `"waiting for warm Colab session (circuit breaker open — send /resume or reconnect Colab)"` when `cold_boot_circuit_open=True`.

### 5.7 `platodoom/afk/appliance.py` — Zero-Churn Daemon Loop, Gated Catch-Up Sync & `<= 15s` Warm-Reconnect Poller
1. **Provider Dispatch Gate in `EventQueue.wait_for_next` (`L550–L562`):**
   - Pass `can_dispatch` in `get_context` checking each item's repo effective provider against `is_provider_in_cooldown(provider_key, paths=eff_rsi)` (gating when `in_cooldown` OR `cold_boot_circuit_open`).
   - Result: cooled-down repo work remains safely queued in `event-queue.json` with **`0` pops, `0` run folders, `0` worktrees, `0` cold boots**.
2. **Requeue on First Outage Turn (`L605–L628`):**
   - Capture `turn_res = execute_turn_for_signal(...)`. If `turn_res.get("status") == "queued"`, re-enqueue `item` back into `event_queue` (it immediately rests gated by `can_dispatch` until cooldown expires or warm Colab reconnects — zero lost Telegram tasks, zero retry storm!).
3. **Cooldown-Aware `run_catch_up_sync` (`L88–L178` & `L564–L588`):**
   - Filter out repos whose effective provider is currently in active cooldown or circuit-broken before calling `scan_all_repos` / enqueueing work signals (or skip `work_signal` enqueuing for cooled-down repos), so periodic 60s sync and `LocalWatchers` never churn during outages while non-cooled-down repos (e.g. `agy`) and Telegram polling keep working normally!
   - Guard periodic `drain_due_quota_queue(...)` (`L568`) cleanly (it also enforces cooldown internally).
4. **Fast Passive Warm-Reconnect Wakeup Loop (`<= 15 s` Recovery SLA):**
   - Inside `run_appliance_foreground` main loop (`L545–L590`), track `last_warm_recovery_probe` with interval `warm_probe_interval = float(eff_env.get("PLATODOOM_AFK_WARM_PROBE_INTERVAL_SEC") or 5.0)` (bounded `<= 10s`, default `5s`).
   - Whenever `colab_cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)` has `colab_cd["outage_active"]` (active cooldown OR circuit-open) and not `is_pure_agy_configuration(...)`:
     - Every `warm_probe_interval` seconds: call `probe_warm_colab_recovery(cur_settings, cur_repos, active_session=active_session, timeout_sec=1.2, env=eff_env)` (`<= 1.5s`, `0` worktrees, `0` run dirs, `0` cold boots).
     - On `probe["available"] == True`:
       - Call `cleared = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)`
       - If `cleared["was_telegram_notified"]` or `cleared["was_outage_active"]`: send **strictly ONE** recovery Telegram message via `format_provider_recovery_alert(...)`!
       - Immediately call `event_queue.notify_wake()`, `drain_due_quota_queue(...)`, and `run_catch_up_sync(...)` so queued work resumes within `<= 15 s` without waiting for a 30-minute backoff timer!
5. **Wire `on_resume` in `TelegramRuntimeHooks` (`L290–L308`):**
   - Reload configs, clear `platodoom-colab` circuit breaker & cooldown, notify `event_queue.notify_wake()`, and trigger a zero-LLM catch-up sync if unpaused.

### 5.8 `platodoom/afk/telegram_commands.py`, `platodoom/afk/human_questions.py` & `platodoom/afk/cli.py`
- **`telegram_commands.py`:**
  - Resolve `eff_rsi = rsi_paths or resolve_rsi_paths(env=env)`.
  - On `/resume` (`L911–L918`): call `reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=eff_rsi)` so operators can explicitly resume after fixing `"Too many sessions"` / auth / vLLM; mention cleared outage/circuit breaker in reply and wake `eff_queue.notify_wake()`.
  - On `/provider set <mode>` (`L1040–L1055`) and `/provider repo <id> <mode>` (`L1094–L1107`): when switching to `"agy"` or `"hybrid"` during an active `platodoom-colab` outage, call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)` (when switching globally away from strict `platodoom-colab`, or bypass for that repo) and call `eff_queue.notify_wake()`, confirming queued work is resuming cleanly!
  - In `format_telegram_provider_reply()` (`L330`): optionally display active provider outage/cooldown/circuit-breaker summary.
- **`human_questions.py`:**
  - In `format_telegram_status_reply()` (`L431–L495`): load `get_all_provider_outages(paths=resolve_rsi_paths(env=env))` and display active outage/cooldown state, `reason_code`, time until next probe (`wait_sec` / `next_retry_at`), or `"waiting for warm Colab session (circuit breaker open)"` when `cold_boot_circuit_open=True`.
- **`cli.py`:**
  - Mirror outage/cooldown display in fallback `_handle_status()` (`L197`), pass `rsi_paths=resolve_rsi_paths(env=env)` in `_handle_telegram` `poll` (`L495`), and when `platodoom afk provider set agy|hybrid` runs (`L566`), also clear `platodoom-colab` cooldown so CLI provider switches behave identically to Telegram `/provider set`!

### 5.9 `platodoom/afk/outer_loop_hook.py` & `platodoom/rsi/{improve,afk,score}.py` — Outer-Loop RSI Outage Hygiene
1. **`platodoom/afk/outer_loop_hook.py`:**
   - `_classify_turn_failure_event(turn_result, repo)` (`L407–L424`):
     - Propagate `error_code = turn_result.get("error_code")`, inspect error text/code with `classify_colab_cold_boot_error` + provider outage markers (`COLAB_UNAVAILABLE`, `COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`, `COLAB_RATE_LIMIT`, `HARNESS_BOOTSTRAP_ERROR`, `"too many sessions"`, network drops).
     - Set `is_infra_outage: bool` and `infra_kind` (`"provider_outage"` | `"harness_error"` | `None`), and include `agent_conversation_ids` / `session_ids` accurately.
     - For pure `provider_outage` events with `0` transcripts, compute a stable `outage_fingerprint` so `record_turn_failure_event()` deduplicates to **`<= 1` record** per outage episode!
   - `check_agy_quota_reserve(...)` (`L84–L189`):
     - Surface `cold_boot_circuit_open` from `is_provider_in_cooldown("platodoom-colab")`: when `in_cooldown` OR `cold_boot_circuit_open`, return `reserve_reached=True` with `provider="platodoom-colab"`, `next_retry_at`, and `circuit_open=True`.
   - `evaluate_and_maybe_run_improve(...)` (`L216–L368`):
     - Trigger Condition 1 ONLY on **actionable** turn failures (`stats["unreviewed_turn_failure_count"] >= 1`, which strictly excludes pure zero-transcript provider outages & empty-transcript harness errors!).
     - When `quota["reserve_reached"]` is True: enqueue with `provider`, `status="deferred_waiting_for_provider"`, `not_before_iso=quota.get("reset_at_iso")`, and **`increment_attempt=False`** (0 fake attempt increments while cooled down!).
     - When `imp_res.get("endpoint_paused")` occurs: record provider cooldown (`record_provider_cooldown("platodoom-colab", ...)` + `terminal_cold_boot` if terminal) and enqueue/update `quota-queue.json` with `provider="platodoom-colab"`, `not_before_iso=cooldown["next_retry_at"]`, and `increment_attempt=True` ONLY when a real post-cooldown attempt executed!
   - `drain_due_quota_queue(settings, ...)` (`L615–L702`):
     - Call `get_due_quota_work(paths=eff_rsi)` (which ALREADY skips cooled-down/circuit-broken/expired items!).
     - Double-check each item's effective provider cooldown (`is_provider_in_cooldown(item_provider, paths=eff_rsi)`) BEFORE running any `improve` or `score` work: **`0` subprocess spawns, `0` attempts increments while cooled down!**
     - On real post-cooldown execution failure/pause: call `record_quota_work_attempt_failure(item["id"], ...)` (incrementing real attempts up to `max_attempts <= 5`, applying exponential backoff `5m->10m->20m->30m`, transitioning to `"expired"` at ceiling).
     - On `kind == "improve"` where `evaluate_and_maybe_run_improve` returns `triggered=False` and NOT `quota_paused` (i.e. nothing actionable left to improve): cleanly dequeue the obsolete item.
2. **`platodoom/rsi/improve.py`:**
   - Add defense-in-depth empty-transcript / pure-outage filter at `L268–L304`: filter `eff_turn_failures` to exclude `is_infra_outage=True` entries that have `0` associated transcripts (`not session_ids` and no transcript paths). If `failed_entries`, `eff_human_feedback`, and actionable `eff_turn_failures` are all empty, short-circuit with **`0` worktrees, `0` Colab boots, `0` LLM calls** (`skipped_zero_failures=True`, `skipped_outage_only=True`).
   - When `except EndpointUnreachableError as exc:` catches `TerminalColdBootError` (`L467`): include `"error_code": getattr(exc, "error_code", "COLAB_UNAVAILABLE")` and `"terminal_cold_boot": bool(getattr(exc, "terminal_cold_boot", False))` in `endpoint_paused`, and persist `record_provider_cooldown("platodoom-colab", ...)`!
3. **`platodoom/rsi/score.py`:**
   - When `endpoint_mgr.acquire()` (`L1098`) or `_run_omp_lane` (`L1687`, `L1776`) catches `EndpointUnreachableError` (including `TerminalColdBootError`): propagate `exc.error_code` (`COLAB_SESSION_LIMIT` / `COLAB_VLLM_INCOMPATIBLE` / `COLAB_AUTH_EXPIRED` / `COLAB_UNAVAILABLE`) and `terminal_cold_boot` into `endpoint_paused`, and persist `record_provider_cooldown("platodoom-colab", ...)` so standalone scoring and AFK Factory share one cooldown/circuit-breaker truth!
4. **`platodoom/rsi/afk.py`:**
   - In `run_afk_cycle()` (`L90–L295`): before creating a run dir or booting Colab for `fleet="colab"`, check `is_provider_in_cooldown("platodoom-colab", paths=eff_paths)`. If `in_cooldown` or `cold_boot_circuit_open` (and no warm session via `discover_warm_colab_endpoints(..., probe_timeout_sec=1.2)`), return immediately with `action="cooldown_paused"` (`0` run dirs, `0` Colab boots, `0` LLM calls); if warm session IS found, clear cooldown & proceed!

---

## 6. Operational Budgets & Backward-Compatibility Guardrails

| Contract | Target Budget / Invariant | Enforcement Point |
|---|---|---|
| Backoff schedule | `300s -> 600s -> 1200s -> 1800s` (capped `30 min`) | `platodoom/rsi/state.py:record_provider_cooldown` |
| Outage churn | `0` run dirs, `0` worktrees, `0` cold boots, `0` duplicate Telegram alerts during cooldown across `1..N` enrolled repos | `event_queue.py:pop_next` + `appliance.py` + `coordinator.py` top-of-turn gate + `claim_provider_outage_telegram_alert` |
| Passive warm probe & recovery | `<= 1.5 s` passive HTTP probe (`timeout_sec <= 1.2s`), `<= 15 s` automatic cooldown clear + 1 recovery alert + resume | `provider_status.py:probe_warm_colab_recovery` + `appliance.py` `5s` recovery tick |
| Terminal cold-boot circuit breaker | `0` repeated Selenium launches on `COLAB_SESSION_LIMIT` / `COLAB_VLLM_INCOMPATIBLE` / `COLAB_AUTH_EXPIRED` until warm reconnect or `/resume` | `omp_runner.py:ColabEndpointManager.acquire` + `rsi/state.py` + `telegram_commands.py:/resume` |
| Outer-loop RSI hygiene | `<= 1` deduplicated outage record in `unreviewed-failures.json`, `0` empty-transcript LLM improve runs, `<= 5` bounded real post-cooldown `quota-queue.json` attempts | `rsi/state.py` + `outer_loop_hook.py` + `rsi/improve.py` |
| Part 2 Telegram compat | First consolidated outage alert retains `"Queued"` + `Preserved branch: \`<branch>\` (<sha>)` when work was saved | `telegram.py:format_provider_outage_alert` + `coordinator.py` |
| Pure `"agy"` zero-probe compat | `0` calls to `platodoom.swarm`, `platodoom.leases`, or Colab HTTP probes when pure `"agy"` | `provider_status.py:is_pure_agy_configuration` short-circuit |

