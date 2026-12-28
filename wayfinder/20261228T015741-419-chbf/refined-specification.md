# Refined Specification (Auto-Bridged Stage 1 for FS-044 Part 2 Run `20261228T015741-419-chbf`)

## Active FS-044 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T015741-419-chbf/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261228T015741-419-chbf/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/rsi/fs_utils.py`, `platodoom/afk/{blackboard,sandcastle_engine,polish_loop,git_stacking,coordinator,state}.py` & Part 2 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261228T015741-419-chbf` for human review and merge.

## FS-044 PART 2 OF 6 Governance, Worktree/Shim Integrity & Work Preservation Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Eliminate the root cause of `ERR-02` and `ERR-03` directly—never swallow `FileNotFoundError` or rely on stale in-memory caches; fail fast with typed `HARNESS_BOOTSTRAP_ERROR` on genuine bootstrap failure; keep `.sandcastle/` strictly excluded from git commits (FS-026 clean-diff invariant).
- **STRICT PART 2 SCOPE ONLY (`platodoom/rsi/fs_utils.py`, `platodoom/afk/{blackboard,sandcastle_engine,polish_loop,git_stacking,coordinator,state}.py` & Part 2 pytest suites):**
  - **IN SCOPE (§3.1, §3.2, §8 rows 3 & 6, §9 rows 4–5, §10 #2 & #3):**
    1. **Physical Disk Verification in Directory Helpers (`platodoom/rsi/fs_utils.py`):**
       - Fix `ensure_dir_cached(dir_path)` so a cached hit MUST verify `target.is_dir()` physically on disk before returning; if the directory was removed externally or via `git clean -fd`, re-create it (`mkdir(parents=True, exist_ok=True)`) transparently in the same long-lived daemon process.
    2. **Multi-Round Reset Boundary & Pre-Dispatch Harness Readiness Gate (`platodoom/afk/blackboard.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/polish_loop.py`):**
       - Define a typed `HarnessBootstrapError` (`code='HARNESS_BOOTSTRAP_ERROR'`) and a deterministic shim-readiness verification helper that ensures `.sandcastle/bin/blackboard` and `.sandcastle/bin/context-manifest` physically exist on disk as executable (`0o755` / `os.access(..., os.X_OK)`) files while keeping `.sandcastle/` excluded via `.git/info/exclude` (never modifying tracked `.gitignore` or staging harness artifacts).
       - In `polish_loop.py`, immediately after Round `N >= 2` executes `git reset --hard` + `git clean -fd`, re-materialize and verify harness shims before launching any Round `N >= 2` stage (`<= 2.0 s`).
       - In `sandcastle_engine.py`, invoke the pre-dispatch harness readiness gate immediately before spawning any Stage 1–4 agent subprocess (Round 1 and every Round `N >= 2`), failing fast with `HARNESS_BOOTSTRAP_ERROR` if any required shim cannot be materialized.
    3. **Completed-Work Preservation on Late-Stage Failures (`platodoom/afk/polish_loop.py`, `platodoom/afk/git_stacking.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/state.py`):**
       - Track the latest verified implementation commit SHA produced by Stage 3/4 (or `best_checkpoint['commit_sha']` / verified `HEAD` ahead of `anchor_sha`) across rounds—including when a subsequent polish round, review gate, or infrastructure call raises an exception mid-loop (attach/expose the latest verified SHA so `coordinator.py` can always read it in error/finally paths!).
       - Add a deterministic recovery-branch preservation helper in `git_stacking.py` creating a named local git branch `afk-saved/<turn_id>` pointing to the latest verified commit BEFORE `cleanup_turn_checkpoints` and `cleanup_turn_worktree` run, whenever a turn terminates without shipping a PR due to an infrastructure failure (`COLAB_UNAVAILABLE`, `HARNESS_BOOTSTRAP_ERROR`, etc.) or exhausted polish rounds.
       - Enforce a hard retention cap of at most **`5`** `afk-saved/*` branches per repository, automatically pruning the oldest saved recovery branches (ordered deterministically by commit/ref timestamp) so local git ref tables stay bounded.
       - Record `preserved_branch` and `preserved_commit_sha` in `turn_result`, AFK state (`platodoom/afk/state.py`), and the failure notification message in `coordinator.py` so the operator (and Part 3's consolidated Telegram alert) can report the exact recovery branch and SHA.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT implement Part 3's provider cooldown enforcement, outage circuit breakers, Telegram deduplication, or RSI quota-queue hygiene (keep `coordinator.py` edits strictly focused on pre-teardown work preservation & recording `preserved_branch`/`preserved_commit_sha`). Do NOT edit `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/{cli,repl,session,terminal_ui}.py`, `platodoom/afk/appliance.py`, `platodoom/afk/provider_status.py`, `platodoom/afk/llm_runner.py`, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram*.py`, `platodoom/afk/cli.py`, `platodoom/rsi/{state,omp_runner,improve,afk,score}.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,3,4,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part2_worktree_shim_preservation.py` against real temporary git repositories and real git worktrees verifying: (1) `ensure_dir_cached` transparently re-creates a directory after external `shutil.rmtree` in the same process; (2) real multi-round `git reset --hard` + `git clean -fd` -> Round 2 executes blackboard & agent dispatch with `0` `ENOENT` errors and verified `0o755` shims (`<= 2.0 s`), while keeping `.sandcastle/` untracked/unstaged; (3) unrecoverable shim failure raises typed `HARNESS_BOOTSTRAP_ERROR` pre-dispatch; (4) simulating a late-stage infrastructure crash or exhausted polish rounds after a verified Stage 3/4 commit preserves the commit on `afk-saved/<turn_id>` (verified via real `git branch` and `git show`), surfaces branch & SHA in `turn_result` and AFK state, and bounds retention to `<= 5` `afk-saved/*` branches across `7+` simulated failures — plus keep `tests/test_fs026_part1_afk_foundation.py` and `tests/test_fs026_part2_afk_factory_e2e.py` 100% green.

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
# Codebase & Dataflow Map — FS-044 Part 2 of 6: Multi-Round Worktree Integrity, Physical Disk Directory/Shim Readiness & `afk-saved/<turn_id>` Completed-Work Preservation

> **Authoritative Scope:** `functional_specification_044.md` **Part 2 of 6 ONLY** (`§1` [ERR-02, ERR-03], `§3` [`§3.1`, `§3.2`], `§8` rows 3 & 6, `§9` rows 4–5 + row 1 work-preservation hook, `§10` #2 & #3).
> **Glossary Alignment (`LANGUAGE.md`):** Evaluates `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, and `{insufficient}` against live local POSIX/git/daemon runtime reality.
> **Strict Non-Overlap Boundary:** Parts 1, 3, 4, 5, and 6 are explicitly DEFERRED to their dedicated orchestrators.

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Repository Layout (Part 2 Surface)

`platodoom-cli` is a Python + Node CLI repository whose native AFK Software Factory lives under `platodoom/afk/` and shares atomic filesystem / git utilities with `platodoom/rsi/`:

```text
platodoom-cli/
├── LANGUAGE.md                          # Authoritative evaluation glossary ({errors}, {correctness}, {functionality}, etc.)
├── functional_specification_044.md      # Target functional requirements (§3.1, §3.2, §8 rows 3 & 6, §9 rows 4-5, §10 #2 & #3)
├── platodoom/
│   ├── bundle.py                        # RUNTIME_BUNDLE_MANIFEST (explicit allowlist of all packaged platodoom/{afk,rsi}/*.py files)
│   ├── rsi/
│   │   ├── fs_utils.py                  # [IN SCOPE] ensure_dir_cached(), _ENSURED_DIRS, clear_dir_cache(), write_atomic(), write_atomic_json()
│   │   └── git_gh.py                    # [REUSE READ-ONLY] exec_cmd() subprocess runner used by all AFK git helpers
│   └── afk/
│       ├── __init__.py                  # [IN SCOPE] Public package facade & __all__ re-exports
│       ├── blackboard.py                # [IN SCOPE] BlackboardServer, bootstrap_shims(), CLI shim entrypoint
│       ├── sandcastle_engine.py         # [IN SCOPE] ensure_worktree(), teardown_worktree(), commit_leftovers(), _execute_stage_roles(), run_configured_pipeline()
│       ├── polish_loop.py               # [IN SCOPE] create_round_checkpoint(), cleanup_turn_checkpoints(), run_satisfaction_polish_loop()
│       ├── git_stacking.py              # [IN SCOPE] provision_turn_worktree(), cleanup_turn_worktree(), is_factory_scratch_path(), stack_verified_turn_and_update_pr()
│       ├── coordinator.py               # [IN SCOPE] execute_turn_for_signal(), run_afk_cycle(), run_single_spec_turn(), drain_afk_queue(), collect_afk_status_snapshot()
│       ├── state.py                     # [IN SCOPE] default_afk_state(), _normalize_afk_state(), _compact_afk_state(), update_afk_state(), record_task_attempt()
│       ├── local_watchers.py            # [IN SCOPE - HYGIENE] resolve_git_dirs(), _is_ignored_ref_relpath()
│       ├── paths.py                     # [REUSE READ-ONLY] AfkPaths, resolve_afk_paths(), ensure_afk_layout()
│       ├── git_gh.py                    # [REUSE READ-ONLY] git_resolve_ref_sha(), git_is_ancestor(), git_has_remote(), etc.
│       ├── quality_contract.py          # [REUSE READ-ONLY] ensure_repo_quality_contract() (computes quality_anchor_sha; may commit starter QUALITY.md)
│       ├── evaluation_cascade.py        # [REUSE READ-ONLY] run_stage_a_fast_gate(), run_stage_b_live_capture()
│       ├── tools/env_wiring.py          # [REUSE READ-ONLY] build_agent_child_env(prepend_paths=(shim_bin,))
│       ├── control_plane.py             # [STRICTLY DEFERRED] run_sandcastle_engine_turn() bridge into sandcastle_engine.run_configured_pipeline()
│       ├── appliance.py                 # [STRICTLY DEFERRED] Long-lived daemon consumer calling execute_turn_for_signal()
│       ├── outer_loop_hook.py           # [STRICTLY DEFERRED] Post-turn RSI hook consuming turn_result
│       ├── llm_runner.py                # [STRICTLY DEFERRED] PlatodoomRunnerError & stage agent dispatch
│       ├── satisfaction_judge.py        # [STRICTLY DEFERRED] Stage C judge
│       ├── telegram*.py, cli.py         # [STRICTLY DEFERRED]
└── tests/
    ├── test_rsi_extract_state_report.py # Calls fs_utils.clear_dir_cache() (L167)
    ├── test_fs026_part1_afk_foundation.py # Bundle manifest parity test (test_09) + state/watcher tests
    ├── test_fs026_part2_afk_factory_e2e.py # End-to-end run_single_spec_turn(), LoopbackColabServer, stacking tests
    └── test_fs044_part1_colab_active_serving.py # Part 1 test suite (naming convention reference for Part 2)
```

### 1.2 Active Turn Execution Entry Points

All autonomous AFK turns enter the same shared coordinator pipeline:

1. **`platodoom/afk/appliance.py:618`** (`run_appliance_foreground` daemon consumer loop, persistent multi-turn process) → calls `coordinator.execute_turn_for_signal(...)`.
2. **`platodoom/afk/coordinator.py:905, 962`** (`run_afk_cycle` via `platodoom afk run-once` / `drain`) → calls `execute_turn_for_signal(...)`.
3. **`platodoom/afk/coordinator.py:1046`** (`run_single_spec_turn` via `platodoom afk run-spec`) → calls `execute_turn_for_signal(...)`.

### 1.3 Strictly Deferred Files (DO NOT MODIFY IN PART 2)

Per Blackboard seq #1 Scope Override:
- `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/`
- `platodoom/{cli,repl,session,terminal_ui}.py`, `platodoom/films*.py`
- `platodoom/afk/appliance.py`, `platodoom/afk/provider_status.py`, `platodoom/afk/llm_runner.py`, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram*.py`, `platodoom/afk/cli.py`
- `platodoom/rsi/{state,omp_runner,improve,afk,score}.py`
- `web/`, `server/`, `/Users/diesel/desktop/mycastle`

> **Packaging Constraint (`platodoom/bundle.py:29-185`):** `RUNTIME_BUNDLE_MANIFEST` explicitly lists every packaged file and is verified by `tests/test_fs026_part1_afk_foundation.py::test_09_cli_subprocess_smoke_and_bundle_manifest_parity`. Part 2 edits belong strictly inside existing listed modules (`fs_utils.py`, `blackboard.py`, `sandcastle_engine.py`, `polish_loop.py`, `git_stacking.py`, `coordinator.py`, `state.py`, `local_watchers.py`, `__init__.py`), avoiding unnecessary new runtime files.

---

## 2. End-to-End Dataflow, Root-Cause Crash Traces & Storage

### 2.1 Storage & Runtime Git Layout

| Artifact / Ref | Location | Owner Module | Current Lifecycle |
|---|---|---|---|
| Ephemeral turn worktree | `~/.platodoom/afk/worktrees/<repo_id>/<turn_id>` | `git_stacking.py` (`provision_turn_worktree`) | Created on branch `afk-turn/<turn_id>` from `refs/heads/<afk_branch>`. Unconditionally removed in `coordinator.py:784` (`finally:`). |
| Ephemeral turn branch | `refs/heads/afk-turn/<turn_id>` in `<repo.local_path>` | `git_stacking.py` | Created at turn start; unconditionally deleted by `cleanup_turn_worktree()` (`L365`) in `coordinator.py:784`. |
| Nested stage plan worktree & branch | `<turn_wt>/.sandcastle/worktrees/agent-plan-<round_run_id>` (`refs/heads/agent/plan-<round_run_id>`) | `sandcastle_engine.py` (`run_configured_pipeline`) | Created per round; merged into `<turn_wt>` ONLY after all stages complete (`L613`); unconditionally deleted in `finally:` (`L615`). |
| Nested stage role worktrees & branches | `<turn_wt>/.sandcastle/worktrees/agent-<role>-<round_run_id>` (`refs/heads/agent/<role>-<round_run_id>`) | `sandcastle_engine.py` (`_execute_stage_roles`) | Merged into `plan_wt` after parallel workers finish (`L494`); deleted in `finally:` (`L500`). |
| Harness shims | `<turn_wt>/.sandcastle/bin/blackboard`, `<turn_wt>/.sandcastle/bin/context-manifest` | `blackboard.py` (`bootstrap_shims`) | Prepended onto child agent `PATH` via `build_agent_child_env(..., prepend_paths=(shim_bin,))` (`sandcastle_engine.py:391`). |
| Git exclude file (BUGGY!) | Currently written to `<repo>/.git/worktrees/<turn_id>/info/exclude` instead of `<repo>/.git/info/exclude` | `blackboard.py:540-564` | **Broken for linked worktrees** (see §2.2 empirical verification below). |
| Per-round GC-safe checkpoints | `refs/afk-checkpoints/<turn_id>/round-<N>` | `polish_loop.py` (`create_round_checkpoint`) | Currently ONLY created at `L555` AFTER Stage A + B + C all complete. Unconditionally deleted by `cleanup_turn_checkpoints()` (`coordinator.py:779`). |
| Preserved failure work branches (**MISSING**) | `refs/heads/afk-saved/<turn_id>` (bounded `<= 5` per repo) | `git_stacking.py` (to add) | **Does not exist yet.** |
| Persistent AFK state | `~/.platodoom/afk/state/afk-state.json` (`0o600`, `RLock` + `flock`) | `state.py` | Stores `task_attempts`, `shipped_judge_turns_by_repo`, `active_turn`, etc. Currently has NO `preserved_branch` / `preserved_commit_sha` or `preserved_work_by_repo` fields. |
| Turn run directory | `~/.platodoom/afk/runs/<turn_id>/` | `coordinator.py` | Holds `rounds/round-<N>/{stage-a.json,stage-b.json,blackboards/,sandcastle-logs/}`, `visible-seeds/`, `triage-verdict.json`. |

### 2.2 Exact Root-Cause Trace for ERR-02 (Round-2 `[Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'`)

Tracing live execution across a persistent daemon / multi-round turn reveals **three compounding root-cause defects**:

```text
Round 1 (polish_loop.py:384-442):
  1. run_sandcastle_engine_turn(worktree_path=eff_wt)
     └─► control_plane.py:910 -> sandcastle_engine.run_configured_pipeline(repo_dir=eff_wt)
         └─► _execute_stage_roles(repo_dir=eff_wt) [L353-354]
             ├─► board.start()  (starts live HTTP server thread OUTSIDE try...finally!)
             └─► bootstrap_shims(eff_wt) [blackboard.py:479]
                 ├─► bin_dir = eff_wt / ".sandcastle" / "bin"
                 ├─► ensure_dir_cached(bin_dir) [fs_utils.py:31]
                 │     └─► mkdirs bin_dir AND adds Path(bin_dir) to global _ENSURED_DIRS set!
                 ├─► bb_shim.write_text(...) + chmod(0o755); cm_shim.write_text(...) + chmod(0o755)
                 └─► [DEFECT #2] Reads eff_wt/.git ("gitdir: .../.git/worktrees/<turn_id>")
                     and writes ".sandcastle/" to <wt_git_dir>/info/exclude — NOT <common_dir>/info/exclude!
                     (Empirically verified: git ignores <wt_git_dir>/info/exclude; `git status` still reports
                      `?? .sandcastle/` as untracked!)

Round 1 → Round 2 Transition (polish_loop.py:390-399):
  2. git reset --hard <reset_target> (cwd=eff_wt)  [return code unchecked]
  3. git clean -fd (cwd=eff_wt)                    [return code unchecked]
     └─► Because ".sandcastle/" was NOT in <common_dir>/info/exclude, `git clean -fd`
         DELETES eff_wt/.sandcastle/ (including .sandcastle/bin/ and .sandcastle/worktrees/) from disk!
         (Note: external deletion or `git clean -fdx` can also delete .sandcastle/bin/ at any time.)

Round 2 (polish_loop.py:442 -> sandcastle_engine.py:353-354):
  4. _execute_stage_roles(repo_dir=eff_wt):
     ├─► board.start() [L353] — starts new HTTP server thread OUTSIDE try...finally (line 488)!
     └─► bootstrap_shims(eff_wt) [L354 -> blackboard.py:483]:
         ├─► [DEFECT #1] ensure_dir_cached(bin_dir) [fs_utils.py:34-36]:
         │     `if target in _ENSURED_DIRS: return target`
         │     RETURNS IMMEDIATELY WITHOUT CHECKING `target.is_dir()` ON DISK!
         └─► bb_shim.write_text(...) [blackboard.py:487]:
               CRASHES with raw `FileNotFoundError: [Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'`!
         [DEFECT #3] Because L353-373 are outside `try...finally` (L488), `board.stop()` is NEVER called
                     (leaking the HTTP server thread + socket), AND no typed `HARNESS_BOOTSTRAP_ERROR` is raised!
```

**Empirical Verification Run During Discovery (`git` linked worktree behavior):**
- In a linked worktree (`git worktree add -b afk-turn/t1 wt main`):
  - `wt/.git` contains `gitdir: <repo>/.git/worktrees/wt`.
  - `git rev-parse --git-path info/exclude` resolves to `<repo>/.git/info/exclude` (`common_dir / "info" / "exclude"`).
  - Writing `.sandcastle/` to `<wt_git_dir>/info/exclude` leaves `git status --porcelain` returning `'?? .sandcastle/\n'`, so `git clean -fd` deletes `.sandcastle/`.
  - Writing `.sandcastle/` to `<common_dir>/info/exclude` makes `git status --porcelain` return `''`, so `git clean -fd` preserves `.sandcastle/` AND `git add -A` never stages `.sandcastle/`.
- **Note on Defense-in-Depth:** Even with `<common_dir>/info/exclude` fixed, `ensure_dir_cached()` MUST STILL verify `target.is_dir()` on physical disk (because any directory can be deleted externally, by `shutil.rmtree`, or by `git clean -fdx` across the lifetime of a daemon process), AND `polish_loop.py` + `sandcastle_engine.py` MUST still re-materialize and physically verify `0o755` shims before dispatching any agent!
- **Same stale-cache hazard in `sandcastle_engine.py:121` (`ensure_worktree`) and `fs_utils.py:77` (`write_atomic`):** Both call `ensure_dir_cached()` (`wt_dir.parent` = `<eff_wt>/.sandcastle/worktrees` and `target.parent`). Fixing `ensure_dir_cached()` at the root fixes all ~50 callers across `platodoom/rsi/` and `platodoom/afk/`.

### 2.3 Exact Root-Cause Trace for ERR-03 (Silent Destruction of Verified Implementation Commits)

Every turn creates an isolated worktree on `afk-turn/<turn_id>` (`base_sha`), then anchors `QUALITY.md` (`quality_anchor_sha`, which may create a starter `QUALITY.md` commit if missing — see `quality_contract.py:272-300`). After that, verified implementation commits can exist at **5 distinct late-stage failure boundaries**, ALL of which currently lose work:

| Failure Boundary | Where Verified Commit Lives Right Before Failure | Why Current Code Destroys It |
|---|---|---|
| **Case 1: Crash during Stage 4** (e.g., Colab drop or `HARNESS_BOOTSTRAP_ERROR` after Stage 3 implementers merged cleanly into `plan_wt`) | `plan_wt` HEAD on branch `agent/plan-<round_run_id>` inside `sandcastle_engine.run_configured_pipeline` (`L570-611`). | `merge_into(eff_repo_dir, plan_branch)` (`L613`) is skipped on exception; `finally:` (`L615`) calls `teardown_worktree(plan_branch, plan_wt, eff_repo_dir, delete_branch=True)`, destroying `plan_branch` before `polish_loop` or `coordinator` runs! |
| **Case 2: Crash during Stage B or Stage C** (e.g., `COLAB_UNAVAILABLE` during Playwright capture or Judge after Stage 3/4 merged into `eff_wt` and Stage A passed) | `eff_wt` HEAD (`stage_a["head_sha"]` on `afk-turn/<turn_id>`). No checkpoint ref exists yet (`create_round_checkpoint` is at `polish_loop.py:555`, AFTER Stage C!). | `coordinator.py` catches `PlatodoomRunnerError` (`L739`) or `Exception` (`L762`), sends Telegram BEFORE `finally:`, then `finally:` (`L779-785`) deletes checkpoints and `afk-turn/<turn_id>` worktree & branch. |
| **Case 3: Crash during Round `N >= 2`** (e.g., Round 2 `HARNESS_BOOTSTRAP_ERROR` or `COLAB_UNAVAILABLE` after Round 1 completed Stage 3/4/A/C) | Either `refs/afk-checkpoints/<turn_id>/round-1` (if Stage C ran) OR lost at `L397` `git reset --hard anchor_sha` (if Round 1 failed Stage A after Stage 3/4 committed, since `best_checkpoint` is `None`!). | On Round-2 exception, `run_satisfaction_polish_loop` never returns `best_checkpoint` to `coordinator.py`; `coordinator.py` `finally:` calls `cleanup_turn_checkpoints()` (`L779`) and `cleanup_turn_worktree()` (`L784`), wiping BOTH the checkpoint ref AND `afk-turn/<turn_id>`. |
| **Case 4: Exhausted polish rounds without shipping a PR** (`status == "blocked"`, e.g., Stage A failed or all Stage C verdicts were `INSUFFICIENT_EVIDENCE` so `best_checkpoint is None`, OR `best_effort_blocked` if not stacked) | `refs/afk-checkpoints/<turn_id>/round-*` (if pinned) or `eff_wt` HEAD (`afk-turn/<turn_id>`). | `coordinator.py:729-738` sets `status = "blocked"` (`stacked_result = None`), records task attempt without any preserved branch, sends NO preserved-branch notice, and `finally:` wipes all checkpoints and `afk-turn/<turn_id>`. *(Also note: at `coordinator.py:647`, `if best_ckpt is not None and not dry_run:` currently stacks `best_effort_blocked` as `shipped_best_effort` — see §4.6 design note!)* |
| **Case 5: Stacking / GitHub PR push failure** (`stack_verified_turn_and_update_pr` raises `AfkStackingInvariantError` or network error after `best_ckpt` succeeded) | `best_ckpt["commit_sha"]` and `refs/afk-checkpoints/<turn_id>/round-<N>`. | `stacked_result` remains `None`; exception jumps straight to `finally:`, which calls `cleanup_turn_checkpoints()` and `cleanup_turn_worktree()`, wiping the verified build. |

**Additional Notification-Ordering Bug in `coordinator.py`:**
- At `coordinator.py:739-760` (`except PlatodoomRunnerError:`), `_notify_telegram_optional(...)` (`L754`) fires **before** `finally:` (`L770`) runs, and `return turn_result` (`L760`) returns before `finally:` populates anything unless preservation runs **before** recording state / sending the Telegram alert (with an idempotent safety-net call in `finally:` before `cleanup_turn_checkpoints` / `cleanup_turn_worktree`).
- Similarly, `quality_anchor_sha` (NOT raw `worktree_info["base_sha"]`) MUST be used as the baseline commit when checking whether a turn actually produced verified project commits, because `ensure_repo_quality_contract()` (`quality_contract.py:272-300`) commits `STARTER_QUALITY_MD` onto `afk-turn/<turn_id>` when `QUALITY.md` was absent. A turn failing during triage/spec/orchestrator before Stage 3 MUST NOT falsely create an `afk-saved/<turn_id>` branch for a `QUALITY.md`-only or scratch-only commit.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol & Signature | Current Behavior / Return Structure | Reuse / Extension Role in Part 2 |
|---|---|---|---|
| `platodoom/rsi/fs_utils.py` | `ensure_dir_cached(dir_path: Union[Path, str]) -> Path` (L31-40) | Creates dir with `mkdir(parents=True, exist_ok=True)` and caches `Path(dir_path)` in `_ENSURED_DIRS` under `_DIR_CACHE_LOCK`. **Missing physical `target.is_dir()` check on cache hit.** | **Extend in place** so cache hit verifies `target.is_dir()` on physical disk (evicting/re-creating if absent). Keep `clear_dir_cache()` intact for `tests/test_rsi_extract_state_report.py:167`. |
| `platodoom/rsi/fs_utils.py` | `write_atomic(target_path, content, *, fsync_dir=False, mode=None) -> Path` (L65-103) | Calls `ensure_dir_cached(parent)`, writes `.tmp-<pid>-<uuid4>`, applies `fchmod`/`chmod`, `fsync`, `os.replace`. | **Reuse** inside `blackboard.bootstrap_shims()` with `mode=0o755` for atomic crash-safe shim writes; ensure parent-deletion recovery works seamlessly. |
| `platodoom/rsi/git_gh.py` | `exec_cmd(cmd, *, cwd=None, timeout_sec=...) -> Dict[str, Any]` | Returns `{"code": int, "stdout": str, "stderr": str}`. | **Reuse directly** for all git ref/branch/worktree operations. |
| `platodoom/afk/local_watchers.py` | `resolve_git_dirs(repo_local_path: Path \| str) -> Optional[Tuple[Path, Path]]` (L22-50) | Correctly resolves `(git_dir, common_dir)` for BOTH standard `.git/` directories AND linked worktree `.git` files by following `git_dir / "commondir"`. | **Reuse directly** in `blackboard.bootstrap_shims()` (for `<common_dir>/info/exclude`) and in `git_stacking.py` (for reading loose ref `st_mtime_ns` when pruning `afk-saved/*`). |
| `platodoom/afk/local_watchers.py` | `_is_ignored_ref_relpath(rel_posix: str, afk_branch: str) -> bool` (L53-64) | Ignores `afk-turn/`, `agent/`, and `afk_branch` refs from triggering watcher snap diffs. | **Extend** to also ignore `afk-saved/` refs (`"/afk-saved/" in f"/{rel_posix}" or rel_posix.startswith("afk-saved/")`). |
| `platodoom/afk/blackboard.py` | `bootstrap_shims(repo_dir: Path \| str) -> Dict[str, Path]` (L479-564) | Writes `.sandcastle/bin/blackboard` & `.sandcastle/bin/context-manifest`, returns `{"shim_bin_dir", "blackboard_shim", "context_manifest_shim"}`. | **Extend** to write `.sandcastle/` to `<common_dir>/info/exclude`, write shims atomically with `0o755`, verify physical existence + `0o755` permissions, and raise typed `HarnessBootstrapError` (`code="HARNESS_BOOTSTRAP_ERROR"`) on failure. Add companion `verify_harness_shims_ready(repo_dir)`. |
| `platodoom/afk/git_gh.py` | `git_resolve_ref_sha(repo_path: Path \| str, ref: str) -> Optional[str]` (L585-596) | Resolves `<ref>^{commit}` to 40-char SHA or `None`. | **Reuse** to resolve candidate commits, `anchor_sha`, `plan_wt` HEAD, and checkpoint refs. |
| `platodoom/afk/git_stacking.py` | `is_factory_scratch_path(rel_path, *, turn_run_ids=(), internal_spec_rel_paths=()) -> bool` (L53-81) | Classifies `.agents/`, `.playwright-mcp/`, `.sandcastle/`, `.platodoom/`, holdouts, and `handoff/<rid>`, `wayfinder/<rid>`, `assets/<rid>`. | **Reuse** to verify that a candidate preserved commit contains genuine non-scratch project changes beyond `quality_anchor_sha`! |
| `platodoom/afk/git_stacking.py` | `cleanup_turn_worktree(repo, worktree_path, turn_branch=None) -> None` (L345-366) | Unlinks convenience symlinks, removes worktree, prunes worktrees, deletes `afk-turn/*` or `afk/turn-*` branch only. | **Reuse** unconditionally AFTER work preservation (never touches `afk-saved/*`). Add sibling helpers `preserve_turn_work_branch(...)`, `prune_preserved_work_branches(...)`, and `resolve_latest_preservable_commit(...)` in `git_stacking.py`. |
| `platodoom/afk/polish_loop.py` | `create_round_checkpoint(...)` (L62-88), `cleanup_turn_checkpoints(repo_local_path, turn_id)` (L91-103) | Pins `refs/afk-checkpoints/<turn_id>/round-<N>` and removes all `refs/afk-checkpoints/<turn_id>/*`. | **Reuse & extend** with lightweight stage/pre-Stage-C checkpoint pinning (`refs/afk-checkpoints/<turn_id>/...`) so Stage 3/4/A commits survive Stage B/C crashes and Round `N >= 2` resets. |
| `platodoom/afk/state.py` | `update_afk_state(mutator, *, state_path=None, window_hours=None)` (L492-507), `record_task_attempt(...)` (L510-655) | Cross-process `RLock` + `flock` atomic `0o600` RMW on `afk-state.json`. | **Extend** `default_afk_state` / `_normalize_afk_state` / `_compact_afk_state` / `record_task_attempt` + add `record_preserved_work_branch(...)` to persist `preserved_branch` & `preserved_commit_sha` per repo (capped at `<= 5`) and on `task_attempts[task_key]`. |
| `platodoom/afk/quality_contract.py` | `ensure_repo_quality_contract(...) -> Dict[str, Any]` (L247-335) | Returns `quality_anchor_sha` (HEAD SHA after optional starter `QUALITY.md` commit). | **Reuse `quality_anchor_sha`** in `coordinator.py` and `polish_loop.py` as the exact non-empty-work baseline. |

---

## 4. Required Code Edits, Additions & Callers

### 4.1 `platodoom/rsi/fs_utils.py`
- **Edit `ensure_dir_cached(dir_path: Union[Path, str]) -> Path` (L31-40):**
  - Normalize `target = Path(dir_path)`.
  - Fast-path cache check MUST verify physical disk presence:
    ```python
    with _DIR_CACHE_LOCK:
        cached = target in _ENSURED_DIRS
    if cached:
        if target.is_dir():
            return target
        with _DIR_CACHE_LOCK:
            _ENSURED_DIRS.discard(target)
    target.mkdir(parents=True, exist_ok=True)
    with _DIR_CACHE_LOCK:
        _ENSURED_DIRS.add(target)
    return target
    ```
  - **Cost analysis:** Local `stat()` (`target.is_dir()`) is `~2–10 µs` (`0.00001 s`), well within the `<= 2.0 s` budget.
  - **Edit `write_atomic()` (L65-103):** Calls `ensure_dir_cached(parent)` (L77); optionally if `open(tmp_path, "w")` hits a race `FileNotFoundError` because `parent` vanished concurrently, re-verify `ensure_dir_cached(parent)` once before failing.
- **Upstream Callers (~50 sites across `platodoom/rsi/` and `platodoom/afk/`):** All automatically gain physical-disk resilience without signature changes; `clear_dir_cache()` stays intact for `tests/test_rsi_extract_state_report.py:167`.

### 4.2 `platodoom/afk/blackboard.py`
- **Add typed exception `HarnessBootstrapError(RuntimeError)`:**
  - Attributes: `code: str = "HARNESS_BOOTSTRAP_ERROR"`, `repo_dir: Optional[str] = None`, `missing_or_invalid: List[str] = []`.
  - Message format clearly identifies `HARNESS_BOOTSTRAP_ERROR`, the target directory, and the exact failed shim(s) / permission / OS error.
- **Add `REQUIRED_SHIM_NAMES: Tuple[str, ...] = ("blackboard", "context-manifest")` and `verify_harness_shims_ready(repo_dir: Path | str) -> Dict[str, Path]`:**
  - Resolves `root = Path(repo_dir).expanduser().resolve()` and `bin_dir = root / ".sandcastle" / "bin"`.
  - Verifies on physical disk:
    1. `bin_dir.is_dir()` is `True`.
    2. For each shim (`blackboard`, `context-manifest`): `shim.is_file()` is `True`, `stat.S_IMODE(shim.stat().st_mode) == 0o755` (or executable bits `(mode & 0o755) == 0o755` / exact `0o755` + `os.access(shim, os.X_OK)`), and file size `> 0`.
  - On ANY failure, raises `HarnessBootstrapError(..., code="HARNESS_BOOTSTRAP_ERROR")` immediately (never raw `FileNotFoundError` / `PermissionError`).
- **Edit `bootstrap_shims(repo_dir: Path | str) -> Dict[str, Path]` (L479-564):**
  1. Call physically-verified `ensure_dir_cached(bin_dir)` (wrapping `OSError` into `HarnessBootstrapError`).
  2. Write `blackboard` and `context-manifest` atomically via `write_atomic(..., mode=0o755)` + explicit `os.chmod(..., 0o755)` (wrapping `OSError` into `HarnessBootstrapError`).
  3. **Fix `.git/info/exclude` for linked worktrees:** Use `resolve_git_dirs(root)` from `platodoom.afk.local_watchers` to get `(git_dir, common_dir)`, and ensure `.sandcastle/` is written to `common_dir / "info" / "exclude"` (falling back to `git_dir / "info" / "exclude"` only if `common_dir == git_dir`) without touching tracked `.gitignore`.
  4. Immediately call `verify_harness_shims_ready(root)` before returning `{"shim_bin_dir": bin_dir, "blackboard_shim": bb_shim, "context_manifest_shim": cm_shim}` so `bootstrap_shims` itself is postcondition-verified.
- **Upstream Callers:** `sandcastle_engine._execute_stage_roles` (`L354`), `polish_loop.run_satisfaction_polish_loop` (Round `N >= 2` reset boundary), `platodoom/afk/__init__.py` (`L232`).

### 4.3 `platodoom/afk/sandcastle_engine.py`
- **Edit `_execute_stage_roles(...)` (L320-502):**
  1. **Fix `BlackboardServer` leak & pre-dispatch gate:** Run `shims = bootstrap_shims(repo_dir)` + `verify_harness_shims_ready(repo_dir)` BEFORE `board.start()` AND move `board.start()` + `ensure_worktree(...)` inside the `try: ... finally:` block (`L488-501`) so any `HarnessBootstrapError` or `ensure_worktree` error tears down both `board` and any partially-created stage worktrees cleanly.
  2. **Pre-dispatch verification immediately before spawning each stage agent subprocess:** Inside `_run_one` (just before `_invoke()` at `L421`), call `verify_harness_shims_ready(repo_dir)` (if a sibling/external event removed shims, re-materialize once via `bootstrap_shims(repo_dir)` or fail fast with `HarnessBootstrapError` — strictly `<= 2.0 s`, zero raw `FileNotFoundError`).
- **Edit `run_configured_pipeline(...)` (L504-655):**
  1. **DO NOT break `control_plane.run_sandcastle_engine_turn()` signature** (`control_plane.py` is strictly deferred!). Keep all existing required parameters identical; any new kwarg (`checkpoint_turn_id: Optional[str] = None`) MUST be optional with default `None`.
  2. Resolve `turn_id` automatically when `checkpoint_turn_id is None`: check `git rev-parse --abbrev-ref HEAD` on `eff_repo_dir` — if it starts with `"afk-turn/"`, extract `turn_id = branch[len("afk-turn/"):]`.
  3. Record `pipeline_base_sha = git_resolve_ref_sha(eff_repo_dir, base_branch)`.
  4. **Preserve Stage 3/4 commits before Stage 4 or later crashes:** Right after Stage 3 (`stage_num == 3`) and Stage 4 (`stage_num == 4`) merge into `plan_wt` (lines `L593-601`), if `turn_id` is present:
     - Resolve `plan_sha = git_resolve_ref_sha(plan_wt, "HEAD")`.
     - If `plan_sha` exists and `plan_sha != pipeline_base_sha` and has real non-scratch diff files vs `pipeline_base_sha`, pin `refs/afk-checkpoints/<turn_id>/stage-{stage_num}-{iter_run_id}` via `git update-ref` in `eff_repo_dir`!
     - Because `coordinator.py:779` runs `cleanup_turn_checkpoints(repo["local_path"], turn_id)` after preservation, these refs are GC-safe during the turn and cleanly removed afterward.
- **Upstream Callers:** `control_plane.run_sandcastle_engine_turn` (`control_plane.py:910`, unchanged!), `platodoom/afk/__init__.py` (`L307-315`).

### 4.4 `platodoom/afk/polish_loop.py`
- **Edit `run_satisfaction_polish_loop(...)` (L327-681):**
  1. **Round `N >= 2` Reset + Shim Re-Materialization & Verification Boundary (L390-400):**
     - Check return codes of `git reset --hard <reset_target>` and `git clean -fd`; raise `HarnessBootstrapError` if reset/clean fails.
     - Immediately after `git reset --hard` + `git clean -fd`, call `bootstrap_shims(eff_wt)` and `verify_harness_shims_ready(eff_wt)` (guaranteed `<= 2.0 s` physical disk + `0o755` verification BEFORE Round `N >= 2` dispatches any agent!).
     - Also ensure convenience symlinks (`node_modules`, `.venv`) are preserved (since `.gitignore` ignores them, `git clean -fd` leaves ignored paths intact; `.sandcastle/` is also excluded via `<common_dir>/info/exclude` AND re-materialized/verified unconditionally).
  2. **Pre-Stage-C & Pre-Reset Checkpoint Pinning (ERR-03 coverage):**
     - Right after `run_sandcastle_engine_turn(...)` completes (`L420`) and after `run_stage_a_fast_gate(...)` completes (`L443`):
       - Resolve `cur_sha = stage_a.get("head_sha") or git_resolve_ref_sha(eff_wt, "HEAD")`.
       - If `cur_sha` differs from `anchor_sha` and contains non-scratch project file changes:
         - When Stage A passes: pin `refs/afk-checkpoints/<turn_id>/round-{r_num}-stage-a` pointing to `cur_sha` BEFORE Stage B and Stage C execute (so a Colab drop during Stage B/C has a pinned verified ref!).
         - When Stage A fails (after Stage 3/4 already merged into `eff_wt`): pin `refs/afk-checkpoints/<turn_id>/round-{r_num}-impl` pointing to `cur_sha` BEFORE Round `r_num + 1` runs `git reset --hard anchor_sha` (so Round-1 Stage 3/4 work is not wiped by Round-2 reset!).
     - Record `latest_verified_commit_sha` in `polish_loop`'s return dict (`L664-681`) alongside `best_checkpoint` so `coordinator.py` has direct structured access even when `best_checkpoint is None`.
- **Add helper `list_turn_checkpoints(repo_local_path, turn_id)` (or inspect `refs/afk-checkpoints/<turn_id>/*` in `git_stacking.py`)** so `coordinator.py` can recover the highest-priority pinned checkpoint even if `run_satisfaction_polish_loop` aborted via exception!
- **Upstream Callers:** `coordinator.execute_turn_for_signal` (`coordinator.py:615`), `platodoom/afk/__init__.py` (`L295-300`).

### 4.5 `platodoom/afk/git_stacking.py`
- **Add Constants & Preservation Functions:**
  - `PRESERVED_BRANCH_PREFIX = "afk-saved/"`
  - `MAX_PRESERVED_BRANCHES_PER_REPO = 5` (per FS-044 §8 row 6 & §10 #3).
  - **`commit_has_project_changes(repo_path, base_sha, candidate_sha, *, turn_run_ids=()) -> bool`:**
    - Runs `git diff --name-only <base_sha>..<candidate_sha>` (filtering out empty or equal SHAs), returns `True` iff at least one changed file has `not is_factory_scratch_path(f, turn_run_ids=turn_run_ids)`.
  - **`resolve_latest_preservable_commit(*, repo_path, turn_id, worktree_path=None, anchor_sha=None, preferred_sha=None, turn_run_ids=()) -> Optional[Dict[str, str]]`:**
    - Inspects candidates in deterministic quality priority order:
      1. `preferred_sha` (e.g., `best_checkpoint["commit_sha"]` if available),
      2. Pinned `refs/afk-checkpoints/<turn_id>/*` refs ordered by priority: `round-<N>` (Stage C) > `round-<N>-stage-a` (Stage A passed) > `round-<N>-impl` / `stage-4-*` (Stage 4 merged) > `stage-3-*` (Stage 3 merged), with higher round `<N>` winning within the same tier,
      3. `worktree_path` `HEAD` (on `afk-turn/<turn_id>`) if worktree still exists.
    - Returns the first valid commit SHA that differs from `anchor_sha` and satisfies `commit_has_project_changes(...)` (or `None` if no verified implementation work exists).
  - **`prune_preserved_work_branches(repo_path, *, max_keep=MAX_PRESERVED_BRANCHES_PER_REPO, keep_branches=()) -> Dict[str, Any]`:**
    - Lists all `refs/heads/afk-saved/*` via `git for-each-ref --format=%(refname:short)\t%(objectname)\t%(committerdate:unix) refs/heads/afk-saved/`.
    - Uses nanosecond loose-ref `st_mtime_ns` (via `resolve_git_dirs(repo_path)[1] / "refs/heads" / branch`) falling back to `committerdate:unix * 1_000_000_000` so rapid back-to-back failures within the same second prune deterministically oldest-first!
    - Always keeps `keep_branches` (e.g. the newly created `afk-saved/<turn_id>`) and deletes oldest refs beyond `max_keep` (`<= 5`) via `git update-ref -d refs/heads/<branch>`.
    - Returns `{"kept_branches": [...], "pruned_branches": [...]}`.
  - **`preserve_turn_work_branch(*, repo, turn_id, commit_sha, max_keep=MAX_PRESERVED_BRANCHES_PER_REPO, logger=None) -> Dict[str, Any]`:**
    - Validates `commit_sha` resolves to a valid commit in `repo["local_path"]`.
    - Creates/updates `refs/heads/afk-saved/<turn_id>` atomically via `git update-ref refs/heads/afk-saved/<turn_id> <commit_sha>` (never touches `main`, `afk_branch`, or host checkout!).
    - Calls `prune_preserved_work_branches(repo_path, max_keep=max_keep, keep_branches=(branch_name,))`.
    - Returns `{"preserved_branch": f"afk-saved/{turn_id}", "preserved_commit_sha": resolved_sha, "kept_branches": [...], "pruned_branches": [...]}`.
- **Upstream Callers:** `coordinator.execute_turn_for_signal`, `platodoom/afk/__init__.py`.

### 4.6 `platodoom/afk/state.py`
- **Add constant `MAX_PRESERVED_WORK_BRANCHES_PER_REPO = 5`.**
- **Extend `default_afk_state()` (L358-391), `_normalize_afk_state()` (L398-445), and `_compact_afk_state()` (L448-482):**
  - Add `"preserved_work_by_repo": {}` (mapping `repo_id -> List[Dict[str, Any]]`, compacted to last `MAX_PRESERVED_WORK_BRANCHES_PER_REPO = 5` entries per repo).
- **Extend `record_task_attempt(...)` (L510-655):**
  - Add optional kwargs `preserved_branch: Optional[str] = None`, `preserved_commit_sha: Optional[str] = None` (default `None` for 100% backward compatibility with all existing callers!).
  - Persist `"preserved_branch"` and `"preserved_commit_sha"` on `draft["task_attempts"][clean_key]` when provided (preserving existing fields; clearing on `passed=True` if desired or keeping `None`).
- **Add `record_preserved_work_branch(repo_id, *, turn_id, signal_id=None, branch, commit_sha, reason=None, error_code=None, max_keep=MAX_PRESERVED_WORK_BRANCHES_PER_REPO, state_path=None) -> Dict[str, Any]`:**
  - Atomically appends/deduplicates `{turn_id, repo_id, signal_id, preserved_branch, preserved_commit_sha, reason, error_code, preserved_at}` under `draft["preserved_work_by_repo"][repo_id]`, trimmed to `[-max_keep:]`.
  - Also supports pruning stale entries when `pruned_branches` are deleted from git so `afk-state.json` stays 1:1 aligned with live `refs/heads/afk-saved/*` branches!
- **Upstream Callers / Consumers:** `coordinator.py` (`execute_turn_for_signal`, `collect_afk_status_snapshot`), `platodoom/afk/__init__.py`, and future Part 3 Telegram `/status` & outage alert formatters.

### 4.7 `platodoom/afk/coordinator.py`
- **Edit `execute_turn_for_signal(...)` (L219-825):**
  1. Initialize `turn_result["preserved_branch"] = None` and `turn_result["preserved_commit_sha"] = None` (L261-280), and track `anchor_sha: Optional[str] = None` (set from `quality_contract.get("quality_anchor_sha") or worktree_info.get("base_sha")`), `turn_run_ids: List[str] = []`, and `best_ckpt_sha: Optional[str] = None`.
  2. Define an idempotent local helper `_preserve_work_if_needed(*, reason: Optional[str] = None, error_code: Optional[str] = None) -> Optional[Dict[str, Any]]`:
     - No-op if `turn_result.get("preserved_branch")` is already set OR `turn_result.get("stacked_result") is not None` OR `turn_result.get("status") in ("shipped", "shipped_best_effort", "completed")` OR `worktree_info is None`.
     - Calls `resolve_latest_preservable_commit(repo_path=repo["local_path"], turn_id=turn_id, worktree_path=worktree_info["worktree_path"], anchor_sha=anchor_sha, preferred_sha=best_ckpt_sha, turn_run_ids=turn_run_ids)`.
     - If a verified commit SHA is found:
       - Calls `preserve_turn_work_branch(repo=repo, turn_id=turn_id, commit_sha=cand["commit_sha"], logger=logger)`.
       - Sets `turn_result["preserved_branch"]` and `turn_result["preserved_commit_sha"]`.
       - Calls `record_preserved_work_branch(repo_id, turn_id=turn_id, signal_id=sig_id, branch=..., commit_sha=..., reason=reason, error_code=error_code, state_path=eff_paths.afk_state_path)`.
       - Returns the preservation dict.
  3. **Call `_preserve_work_if_needed(...)` BEFORE state updates & Telegram notifications in ALL non-shipping paths:**
     - **Path A — Exhausted polish rounds (`blocked` at L729-738):**
       - Call `_preserve_work_if_needed(reason=turn_result["error"], error_code="POLISH_ROUNDS_EXHAUSTED")`.
       - Pass `preserved_branch` & `preserved_commit_sha` into `record_task_attempt(...)`.
       - Emit single Telegram failure notice including `Preserved branch: <branch> (<short_sha>)` when work was preserved (or failure summary).
     - **Design Note on `best_effort_blocked` (L647-666):** Currently `if best_ckpt is not None and not dry_run:` stacks even when `polish_res["status"] == "best_effort_blocked"` (`status = "shipped_best_effort"`). Notice that if `polish_res["status"] == "best_effort_blocked"` (i.e., polish rounds exhausted with remaining `BLOCK` defects) is NOT supposed to ship a blocked PR to `afk_branch` — OR if stacking itself raises an exception — Planner should explicitly decide whether `coordinator.py:647` should gate stacking on `polish_res["status"] == "passed"` (so exhausted `BLOCK` rounds go to `status = "blocked"` + `afk-saved/<turn_id>` per FS-044 §3.2) OR keep `shipped_best_effort` when `best_ckpt` is concrete and preserve on `blocked` / stacking failure / `dry_run`. *(Zero existing tests assert `shipped_best_effort`; `test_group4_and_5` only tests `status == "shipped"`.)*
     - **Path B — `except PlatodoomRunnerError as err:` (L739-761):**
       - Call `_preserve_work_if_needed(reason=str(err), error_code=err.code)` BEFORE `_notify_telegram_optional(...)` (`L754`) so the `"⏸ Queued ..."` Telegram alert explicitly includes `Saved work: <preserved_branch> (<short_sha>)` AND `turn_result` returned at `L760` already contains `preserved_branch` and `preserved_commit_sha`!
       - Also if `failover_policy != "queue"` (re-raise path at `L761`), still preserve + notify before re-raising.
     - **Path C — `except HarnessBootstrapError as err:` (NEW typed handler before generic `Exception`):**
       - Set `turn_result["status"] = "failed"`, `turn_result["error"] = str(err)`, `turn_result["error_code"] = err.code` (`"HARNESS_BOOTSTRAP_ERROR"`).
       - Call `_preserve_work_if_needed(reason=str(err), error_code=err.code)` BEFORE `record_task_attempt(...)` and single Telegram failure notification.
       - Re-raise `err` cleanly (fail fast).
     - **Path D — `except Exception as exc:` (L762-769):**
       - Call `_preserve_work_if_needed(reason=str(exc), error_code=getattr(exc, "code", None))` BEFORE `record_task_attempt(...)` (and before re-raising on interruption / transient infra error / failure).
       - If preserved work exists on an unhandled failure, emit single Telegram alert with branch + commit SHA.
     - **Path E — `finally:` safety net (L770-788):**
       - Call `_preserve_work_if_needed(reason=turn_result.get("error"), error_code=turn_result.get("error_code"))` **STRICTLY BEFORE** `cleanup_turn_checkpoints(repo["local_path"], turn_id)` (`L779`) and `cleanup_turn_worktree(...)` (`L784`)!
  4. **Surface in `collect_afk_status_snapshot()` (L1178-1244):**
     - Include `"preserved_work_by_repo": state.get("preserved_work_by_repo") or {}` in the returned status dict (zero network, `< 1 ms`) so `platodoom afk status --json` and downstream Part 3 callers can read saved recovery branches directly.

### 4.8 `platodoom/afk/local_watchers.py` & `platodoom/afk/__init__.py`
- **`local_watchers.py:53-64` (`_is_ignored_ref_relpath`):** Ignore `afk-saved/` alongside `afk-turn/` and `agent/` so creating/pruning `refs/heads/afk-saved/*` never triggers redundant `resolve_committed_scan_ref` subprocess polls in the background daemon.
- **`platodoom/afk/__init__.py`:** Re-export new public Part 2 helpers/exceptions (`HarnessBootstrapError`, `verify_harness_shims_ready`, `PRESERVED_BRANCH_PREFIX`, `MAX_PRESERVED_BRANCHES_PER_REPO`, `preserve_turn_work_branch`, `prune_preserved_work_branches`, `resolve_latest_preservable_commit`, `record_preserved_work_branch`) and update `__all__`.

### 4.9 Downstream Consumers & Verification Targets
- **Part 3 (Deferred) Consumer Alignment:** Part 3 (`appliance.py`, `telegram*.py`, `outer_loop_hook.py`) will consume `turn_result["preserved_branch"]`, `turn_result["preserved_commit_sha"]`, `turn_result["error_code"] == "HARNESS_BOOTSTRAP_ERROR"`, and `afk-state.json["preserved_work_by_repo"]`. Using those exact canonical field names guarantees zero schema drift between Part 2 and Part 3.
- **Part 2 End-to-End Verification Suite (`tests/test_fs044_part2_worktree_shim_preservation.py`):** Must empirically verify against real git repos, real linked worktrees, real subprocesses, and real loopback Telegram/Colab servers:
  1. `ensure_dir_cached()` + `write_atomic()` recover transparently after external directory deletion within the same process (`0` `ENOENT`).
  2. Linked worktree `bootstrap_shims()` writes `.sandcastle/` to `<common_dir>/info/exclude` (verified clean `git status`), creates `0o755` executable `blackboard` & `context-manifest` shims, and `verify_harness_shims_ready()` fails fast with `HarnessBootstrapError(code="HARNESS_BOOTSTRAP_ERROR")` when a shim is missing, non-executable, or blocked by a file collision — without leaking `BlackboardServer` threads/ports.
  3. Live multi-round polish test forcing Round 1 → `git reset --hard` + `git clean -fd` (and explicit `.sandcastle/bin` deletion) → Round 2 completes in `<= 2.0 s` reset/re-verify budget with `0` `ENOENT` errors in a single persistent process.
  4. Late-stage failures after Stage 3/4 commits (Stage 4 crash, Stage C `COLAB_UNAVAILABLE` drop, Round-2 `HARNESS_BOOTSTRAP_ERROR`, exhausted polish rounds) preserve the verified commit on `afk-saved/<turn_id>` (verifiable via `git branch` and `git show`), report exact `preserved_branch` & `preserved_commit_sha` in `turn_result`, `afk-state.json`, and loopback Telegram message, never touch `main` or `afk_branch`, and do NOT create empty `afk-saved/*` branches when a turn fails before Stage 3.
  5. Repeated simulated late-stage failures (`7+` turns in rapid succession) enforce `<= 5` `afk-saved/*` branches per repo, deterministically retaining the 5 newest commits and pruning older refs.
  6. Regression check: `tests/test_rsi_extract_state_report.py`, `tests/test_fs026_part1_afk_foundation.py`, and `tests/test_fs026_part2_afk_factory_e2e.py` continue to pass (`RUNTIME_BUNDLE_MANIFEST` parity preserved).

