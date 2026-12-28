# Refined Specification (Auto-Bridged Stage 1 for FS-044 Part 1 Run `20261228T011832-255-oku4`)

## Active FS-044 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T011832-255-oku4/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261228T011832-255-oku4/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/{cli,repl,session,terminal_ui}.py` & Part 1 pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261228T011832-255-oku4` for human review and merge.

## FS-044 PART 1 OF 6 Governance, Active Colab Serving & Headless Readiness Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never spoof browser mouse/key events, inject DOM clickers, or bypass Colab quotas/CAPTCHAs (P-01). Preserve FS-029 zero artificial boot/chat kill timers; extend existing modules cleanly without adding unnecessary new `.py` files that churn bundle manifests.
- **STRICT PART 1 SCOPE ONLY (`curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/{cli,repl,session,terminal_ui}.py` & Part 1 pytest suites):**
  - **IN SCOPE (§2, §4.2 #3, §8 rows 1–2, §9 rows 1–3, §10 #1 & #5b):**
    1. **Port-8000 Supervisor Live Activity & Capability Telemetry (`curation/colab_server.py`):**
       - Track real inference activity (`last_inference_activity_at`, `total_inference_requests`) on inference proxy requests and expose `last_inference_activity_at`, `total_inference_requests`, `active_leases` (or active request count), backend liveness (`vLLM` / `llama.cpp`), public tunnel liveness, and truthful live `vision` / `input_modalities` on local `/health` (and `/v1/models`).
       - Ensure `/v1/internal/shutdown` cleanly signals shutdown so Cell 6's foreground supervision loop exits deterministically within `<= 5.0 s`.
    2. **Cell 6 Immediate Readiness Sentinel + Foreground Serving-Supervision Loop (`scripts/provision_colab_serving.py` + `notebooks/serve_sandcastle_vllm.ipynb`):**
       - Immediately after Cell 6 passes `/health`, `/v1/models`, and chat readiness verification, flush a deterministic machine-readable readiness sentinel (`<= 5.0 s`) containing public HTTPS tunnel URL, active model, active engine, GPU tier, context length, and vision status BEFORE entering the supervision loop.
       - Immediately enter a lightweight foreground supervision loop (unless explicitly disabled by an operator flag for single-shot non-persistent verification) polling local loopback `/health` every `20–30 s` (`<= 10 ms` per poll, `0` GPU VRAM overhead).
       - Emit compact rate-limited single-line status heartbeats (`60–120 s` or on state transitions) using strictly bounded Jupyter output (e.g., `IPython.display.clear_output(wait=True)` or bounded rolling display lines) so browser tab RAM stays flat over `8+` hours.
       - Guarantee clean deterministic exit within `<= 5.0 s` under all 4 exit conditions: (a) operator `KeyboardInterrupt` / Stop Cell (no misleading crash traceback), (b) remote authenticated `/v1/internal/shutdown` / `/unassign`, (c) permanent backend death / consecutive loopback `/health` failures beyond bounded liveness threshold (logging exact backend tail diagnostic), and (d) optional operator-configured max idle-traffic duration exceeded with strictly zero requests and zero active leases (logging clean idle-timeout reason and invoking clean runtime unassignment).
       - Deterministically regenerate `notebooks/serve_sandcastle_vllm.ipynb` from the live Cell 1..6 generators so static and headless notebooks stay 100% parity-locked.
    3. **Non-Blocking Headless Selenium Readiness, Terminal Fault Classification & `vLLM` Auto-Context Setup (`scripts/provision_colab_serving.py` + `curation/colab_server.py`):**
       - Ensure headless Selenium provisioning detects `Online` readiness within `<= 5.0 s` from Cell 6's readiness sentinel / live tunnel `/health` WITHOUT blocking on Cell 6's execution spinner completing.
       - Emit clear, structured terminal cold-boot error classification (e.g., typed error / reason code markers) for account-level session quota exhaustion (`"Too many sessions"` / `"Terminate an existing session to continue"`), incompatible `vLLM` auto-context binary (`--max-model-len auto / -1`), and expired interactive authentication so Part 3's circuit breaker can trip immediately.
       - Verify standard `vLLM` binary native auto-context capability (`--max-model-len auto / -1`) at runtime setup/install time (aligning to a compatible build or natively supported engine) rather than booting weights and crashing repetitively in Cell 4.
    4. **Manual Launch Operator Guidance (`platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/terminal_ui.py`):**
       - Concisely remind Colab Pro+ operators during Manual Launch handoff to leave Cell 6 running (and optionally enable Colab's native **Background execution** in Runtime settings) so Google Colab keeps the GPU alive during long unattended AFK runs.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `platodoom/afk/`, `platodoom/rsi/`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `platodoom/gemini_compiler.py`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{2,3,4,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part1_colab_active_serving.py` with real local loopback HTTP servers verifying: Cell-6 readiness sentinel flush (`<= 5s`) prior to entering supervision loop, bounded DOM output behavior over repeated ticks, clean `<= 5s` exit on `KeyboardInterrupt`, `/v1/internal/shutdown`, permanent backend death, and optional idle-traffic ceiling, supervisor `/health` `last_inference_activity_at` + `total_inference_requests` updates on real requests, headless readiness transition without waiting for Cell 6 spinner completion, terminal cold-boot error classification (`"Too many sessions"`, incompatible `vLLM`, auth expiry), `vLLM` auto-context setup verification, canonical `serve_sandcastle_vllm.ipynb` parity, and Manual Launch operator guidance — plus keep `tests/test_fs029_native_engine_lifecycle_no_timers.py`, `tests/test_fs032_part1_manual_colab_launch.py`, `tests/test_fs032_part2_engine_native_sizing.py`, and `tests/test_qwen4_catalog_and_colab_serving.py` 100% green.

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
# Codebase & Runtime Dataflow Map — FS-044 Part 1 of 6

**Run ID:** `20261228T011832-255-oku4`  
**Scanner Role:** `codebase-mapper` (discovery only — zero application code modified)  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.  
**Python Verification Interpreter:** `/opt/anaconda3/bin/python3` (contains `pydantic` and project runtime dependencies; `/opt/homebrew/bin/python3` lacks `pydantic`).

---

## 0. Scope Boundary (FS-044 Part 1 of 6 Override)

### In-Scope Contracts (`functional_specification_044.md`)
- **`§1` (`ERR-01`, `ERR-05` vLLM) & `§1.3` (`P-01..P-03`):**
  - **P-01 (Hard Policy Gate):** ZERO browser DOM clickers, synthetic mouse/keystroke spoofing, CAPTCHA bypasses, or quota evasion. Active Colab execution MUST rely strictly on Google Colab's sanctioned foreground cell execution model.
  - **P-02:** Track genuine inference activity timestamps (`last_inference_activity_at`, `total_inference_requests`), zero premature 5–15 min kill timers (preserving FS-029), optional operator-configured idle ceiling, and immediate exit on dead local supervisor/backend.
  - **P-03:** Cell 6 MUST flush a deterministic machine-readable readiness sentinel immediately after verification (`<= 5.0 s`) BEFORE entering its foreground supervision loop so headless Selenium transitions to `Online` without waiting for Cell 6's execution spinner to finish.
- **`§2` (`§2.1` Foreground Serving-Monitor Loop Contract — Cell 6 & Manual Launch Handoff):**
  - Immediate readiness sentinel flush (`<= 5.0 s`), genuine `20–30 s` foreground supervision loop querying local loopback `GET http://127.0.0.1:8000/health` (`<= 10 ms`, zero GPU VRAM overhead), rate-limited bounded Jupyter DOM output lines, clean `<= 5.0 s` deterministic exit on `KeyboardInterrupt`/Stop Cell, remote `/v1/internal/shutdown` / `/unassign`, dead Port-8000 supervisor/backend, or explicit idle ceiling.
  - Concise Manual Launch terminal handoff guidance reminding Colab Pro+ operators to leave Cell 6 running (and optionally enable **Background execution** in Colab Runtime settings).
- **`§4.2 #1 & #3` (Terminal Cold-Boot Error Classification & Standard `vLLM` Auto-Context Alignment):**
  - Classify `"Too many sessions"` / `"Terminate an existing session to continue"`, incompatible `vLLM` runtime (`unsupported_vllm_auto_context`), and auth/login expiration as terminal non-retryable cold-boot faults.
  - Verify standard `vLLM` native auto-context capability (`--max-model-len auto` / `-1`) at runtime setup time (Cell 2 & `_ensure_target_vllm_venv_installed`) rather than staging weights in Cell 3 and crashing in Cell 4.
- **`§8` rows 1–2, `§9` rows 1–3, `§10` #1 & #5b:** Operational budgets and measurable live acceptance criteria.

### Explicitly Deferred (Out of Scope for Part 1)
Do NOT modify or expand scope into: `platodoom/afk/`, `platodoom/rsi/`, `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/voice_studio.py`, `platodoom/episode_compiler.py`, `platodoom/web_api.py`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, or `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape, Entry Points & Runtime Configuration

### Core Files Connected to FS-044 Part 1
| File | Size / Lines | Primary Role in Part 1 |
|---|---|---|
| `curation/colab_server.py` | 375 KB / 8,397 L | Single source of truth for Colab Cell 4 Port-8000 Dual-Engine Supervisor (`vLLM` + `llama.cpp`), HTTP handlers (`/health`, `/v1/models`, `/v1/chat/completions`, `/v1/internal/shutdown`), vLLM venv install & `--max-model-len auto`/`-1` capability probing, and runtime unassign helper. |
| `scripts/provision_colab_serving.py` | 450 KB / 9,211 L | Synthesizes Colab notebook Cells 1–6 (`_build_cell1..6`, `_build_headless_drive_notebook_bytes`, `render_checked_in_serve_notebook_bytes`), prepares Manual Launch notebooks (`prepare_manual_colab_notebook`), executes headless Selenium sessions (`run_headless_colab_session`), manages Keep-Alive Daemon lifecycle & endpoint registries. |
| `notebooks/serve_sandcastle_vllm.ipynb` | 679 KB / 7 cells | Checked-in canonical 7-cell notebook (1 markdown + 6 code cells). **Verified byte-identical** (`679,798 B == 679,798 B`) to `render_checked_in_serve_notebook_bytes()`. |
| `curation/api_client.py` | 153 KB / 3,634 L | Client-side HTTP probing (`probe_colab_health`, `probe_colab_qwen_endpoint`, `_extract_primary_live_telemetry`) that consumes `/health` and `/v1/models`. |
| `platodoom/catalog.py` | 379 KB / 8,854 L | SSOT runtime specs (`VLLM_STANDARD_RUNTIME` L284–289, `QWEN4_VLLM_WHEEL_SPEC` L269–272, `LLAMA_CPP_RUNTIME` L291–296) exported into Cell 1's `PLATODOOM_CATALOG_PAYLOAD`. |
| `platodoom/repl.py` | 169 KB / 3,854 L | Interactive Manual vs. Background launch selector (`prompt_colab_launch_mode` L1062) and Manual Launch terminal handoff UI (`run_manual_colab_launch_flow` L1215–1495, `format_repl_exit_notice` L842–862). |
| `platodoom/cli.py` | 76 KB / 1,819 L | CLI entry point invoking `should_prompt_colab_launch_mode`, `prompt_colab_launch_mode`, and `run_manual_colab_launch_flow` (L1468–1525). |
| `platodoom/session.py` | 446 KB / 9,525 L | `PlatoSession` endpoint lifecycle (`connect_manual_endpoint` L3670–3917, `ensure_endpoint` L4341–4440, `shutdown` L6314–6540, `/exit` handler L7617–7639). |
| `platodoom/terminal_ui.py` | 50 KB | Low-level TTY/PTY keyboard & line-editor primitives (`RawTerminalGuard`, `InteractiveLineEditor`). **Zero Manual Launch copy lives here** (no edit required). |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | 20 KB | Hermetic 183-file `RUNTIME_BUNDLE_MANIFEST` parity contract enforced by FS-029/FS-032 tests. All Part-1 files above are already in the manifest — keep edits inside existing files to avoid manifest drift. |

### Active Entry Points
1. **Interactive Manual Launch:** `platodoom/cli.py` (L1468–1510) / `platodoom/repl.py` (`run_repl` L2873–2930, `/connect` L3243–3251) / `PlatoSession.ensure_endpoint` (L4341–4360) -> `run_manual_colab_launch_flow()` -> `prepare_manual_colab_notebook()` -> user runs Colab Cells 1–6 -> pastes URL (or GCS auto-discovery) -> `PlatoSession.connect_manual_endpoint()`.
2. **Automated Headless Launch / Keep-Alive Daemon:** `scripts/provision_colab_serving.py` (`main()` `--ensure-serving` / `--keepalive-daemon` L8859–9211) -> `ensure_colab_serving_endpoint()` (L7840–8856) -> `spawn_directory_keepalive_daemon()` (L4868) + `wait_for_directory_daemon_endpoint()` (L5005) -> child process runs `run_headless_colab_session()` (L5596–6558).
3. **Colab In-Notebook Execution (6 Code Cells):**
   - **Cell 1** (`_build_cell1_setup_code` L2545): Injects `PLATODOOM_CATALOG_PAYLOAD` -> `/tmp/platodoom_catalog.json`, defines `_colab_fail_and_unassign(stage, reason)` emitting `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON:{...}`, installs lightweight host pkgs (`uv`, `huggingface_hub[hf_transfer]`, `hf_transfer`, `requests`, `pyngrok`).
   - **Cell 2** (`_build_cell2_hardware_code` L3242): Measures GPU VRAM/SM/host RAM/disk, runs zero-math Dual-Engine Router (`vllm` vs `llama.cpp` vs `tpu`/`diffusion`), installs active engine venv on demand (`/opt/vllm-venv`, `/opt/vllm-qwen4-venv`, or `/opt/llama-cpp`), prints `Detected GPU: ...`.
   - **Cell 3** (`_build_cell3_dual_source_code` L2107): Stages single-format weights from Drive / HuggingFace Hub / optional GCS.
   - **Cell 4** (`_build_cell4_unified_server_code` L2992 -> `curation.colab_server.get_cell4_supervisor_source` L8381): Starts `BatchedQwen35ServingEngine` + `ThreadingHTTPServer(("0.0.0.0", 8000))` in a daemon thread, spawns child `vllm serve` or `llama-server`, runs loopback warmup chat (+ vision probe if enabled), then returns.
   - **Cell 5** (`_build_cell5_tunnel_code` L2771): Opens `ngrok` or `cloudflared` HTTPS tunnel to `127.0.0.1:8000`, queries local `/health` + `/v1/models`, publishes redacted metadata to optional GCS, prints `SANDCASTLE_COLAB_ENDPOINT_JSON:{...}`, then returns.
   - **Cell 6** (`_build_cell6_verification_code` L3002): Probes `/health`, `/v1/models`, and `/v1/chat/completions` (+ vision probe if active), prints `"Headless readiness verified..."` / `"Interactive readiness verified..."`, and **currently returns immediately** (`ERR-01`).

---

## 2. End-to-End Runtime Dataflow & Storage

### Serving & Discovery Dataflow
1. **Notebook Synthesis:** `_build_headless_drive_notebook_bytes()` (`scripts/provision_colab_serving.py:3831`) reads `notebooks/serve_sandcastle_vllm.ipynb` template structure and regenerates all 6 code cells from Python builders (`_build_cell1..6`, with Cell 4 single-sourced between `# === BEGIN_COLAB_SUPERVISOR_CORE ===` and `# === END_COLAB_SUPERVISOR_CORE ===` + `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` in `curation/colab_server.py`).
2. **In-Colab Request & Telemetry Flow:**
   - Public HTTPS tunnel (`ngrok` or `cloudflared`) -> `127.0.0.1:8000` `ThreadingHTTPServer` (`_Handler` in `build_openai_request_handler`, `curation/colab_server.py:7669`).
   - `POST /v1/chat/completions` (L8022) & `POST /v1/completions` (L8056) -> `engine.handle_chat_completion()` (L7462) or `_handle_sse_streaming_chat_completion()` (L7595) -> updates `_total_requests_served`, `_inflight_requests`, `_last_activity_epoch` under `_metrics_lock` -> proxies to `127.0.0.1:<8001+>` child `vllm` / `llama-server`.
   - `GET /health` (L7774) -> calls `engine._reap_dead_slots()` (L6135) -> returns JSON telemetry (`status`, `loaded`, `model`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `total_requests_served`, `inflight_requests`, `last_activity_epoch`, `idle_seconds`, `crashed_slots`, `last_error_excerpt`).
   - `GET /v1/models` (L7724) -> calls `engine._reap_dead_slots()` -> returns OpenAI model list with `vision` and `input_modalities` (`["text", "image"]` or `["text"]`).
   - `POST /v1/internal/shutdown` (L7919) -> calls `engine.close()` (sets `_shutdown_requested = True`, `_shutdown_event.set()`, evicts child slots) -> replies HTTP 200 -> spawns `colab-shutdown-unassign` daemon thread sleeping `0.3s`, calling `shutdown_hook`, `srv_ref.shutdown()`, and `_invoke_colab_runtime_unassign()` (emits `PLATODOOM_COLAB_SHUTDOWN_JSON:{...}` and calls `google.colab.runtime.unassign()`).
3. **Headless Selenium Observation Flow (`run_headless_colab_session` L5596–6558):**
   - **Phase A (Provisioning loop, L5867–6155):** Every `2.5 s`, executes `COLAB_DOM_INSPECT_JS` (L248) -> reads `combinedOutput`, `activeIdx`, `completedCount`, `kernelState`, `cellErrors`, `dialogErrors`, `outageBanners`, `sessionLimitDialogs`.
     - Checks in order: (0) `parse_fatal_unassign_sentinel(combined_out)` -> (1) `dialog_errors` -> (2) `cell_errors` -> (3) `SANDCASTLE_COLAB_ENDPOINT_JSON` + `probe_colab_qwen_endpoint(..., verify_inference=verify_inference)` -> (4) GCS blob -> (5) local registry.
     - Breaks to Phase B immediately upon verified `online=True`.
   - **Phase B (Keep-alive loop, L6157–6490):** Every `15.0 s`, checks leases, executes **`COLAB_KEEPALIVE_PING_JS`** (currently spoofs `MouseEvent` — **P-01 violation!**) + `COLAB_DOM_INSPECT_JS`, probes live endpoint with `fetch_health=True`, renews `last_activity_ts` from leases / `inflight_requests` / `total_requests_served` / `last_activity_epoch`. On `>= 3` non-busy probe failures with live kernel, executes `COLAB_RERUN_CELL5_JS`. On `SIGTERM` or `idle_ttl_sec`, calls `_request_remote_colab_shutdown()` -> `POST /v1/internal/shutdown`.

### Persistence & Storage Schemas
| Path | Owner | Key Fields |
|---|---|---|
| `<project_root>/.sandcastle/colab_qwen_endpoint.json` & `~/.platodoom/sessions/<session_slug>/endpoint.json` | `register_colab_qwen_endpoint` / `update_registry_status` / `mark_endpoint_offline` (`scripts/provision_colab_serving.py:809,1879,1931`) | `status`, `endpoint_url`, `bearer_token`, `active_model`, `served_models`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `input_modalities`, `launch_mode`, `ownership_mode`, `daemon_pid`, `offline_reason`, `heartbeat_epoch`, `updated_at`. *(Missing structured `error_code` / `terminal_cold_boot` fields on offline failure.)* |
| `<project_root>/.sandcastle/colab_keepalive.{lock,pid}` & `~/.platodoom/sessions/<slug>/keepalive.{lock,pid}` | `try_acquire_directory_lock` / `write_directory_daemon_pid_record` (`scripts/provision_colab_serving.py:1079,1231`) | `pid`, `colab_url`, `endpoint_url`, `status`, `updated_at_epoch`. |
| `~/.platodoom/sessions/<slug>/serve_platodoom_<slug>.ipynb` (mode `0o600`) | `_write_ephemeral_local_notebook` (`scripts/provision_colab_serving.py:5216`) | Synthesized 7-cell `.ipynb` with embedded session bearer token for Manual Launch or browser upload. |
| `/tmp/platodoom_catalog.json` (in Colab) | Cell 1 (`scripts/provision_colab_serving.py:2624`) | Exported SSOT catalog snapshot (`models`, `gpu_tier_specs`, `vllm_standard_runtime`, `qwen4_runtime`, `llama_cpp_runtime`). |
| `/opt/vllm-venv/.platodoom_vllm_ready.json` (in Colab) | Cell 2 (L3603) & `_ensure_target_vllm_venv_installed` (`curation/colab_server.py:2687`) | Currently `{"vllm_spec": "...", "ts": ...}` — **lacks `supports_max_model_len_auto` / `max_model_len_auto_token` verification fields**. |
| `gs://<bucket>/endpoints/colab_qwen_endpoint_<slug>.json` (optional) | Cell 5 (L2976) & `publish_endpoint_to_gcs` (L1997) | Redacted endpoint metadata (`bearer_token` stripped). |

---

## 3. Existing Modules & Functions to Reuse / Extend

### `curation/colab_server.py`
- `_detect_vllm_serve_capabilities(vllm_bin: str, *, force_refresh: bool = False) -> Dict[str, Any]` (**L2233–2295**): O(1)-cached `vllm serve --help` parser returning `probed`, `supports_max_model_len_auto`, `max_model_len_auto_token` (`"auto"` or `"-1"`), `supports_kv_offloading_size`, `supports_kv_offloading_backend`, `supports_engram_config`, `supports_indexer_kv_dtype`, `probe_error`. **Reuse inside `_ensure_target_vllm_venv_installed` and align Cell 2's probe logic with it.**
- `_is_standard_vllm_venv_sentinel_ready(venv_dir: Path | str = DEFAULT_VLLM_VENV_DIR, *, vllm_spec: Optional[str] = None) -> bool` (**L2508–2525**): Reuse & extend to also verify sentinel's `supports_max_model_len_auto` (when explicit `PLATODOOM_MAX_MODEL_LEN` is not set).
- `_ensure_target_vllm_venv_installed(*, is_qwen4: bool) -> str` (**L2554–2696**): Reuse & extend standard-vLLM branch (L2663–2695) to probe `_detect_vllm_serve_capabilities(vllm_bin, force_refresh=True)` after install, align/upgrade or fail fast with `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")` before weight staging/boot, and persist capability verification into `.platodoom_vllm_ready.json`.
- `build_vllm_serve_args(...) -> Dict[str, Any]` (**L3046–3440**): Already raises `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")` at L3238–3249 when probed binary lacks auto-context and no explicit `max_model_len` was given.
- `extract_vllm_root_cause_diagnostic(log_text: str, max_chars: int = 6000, *, is_timeout: bool = False) -> Dict[str, Any]` (**L3906–4091**): Reuse & extend to recognize `unsupported_vllm_auto_context` / `--max-model-len auto` rejection distinctly instead of collapsing it to `invalid_model_identifier`/`checkpoint_load_failed`.
- `BatchedQwen35ServingEngine` (**L5985–7520**):
  - Already has `self._shutdown_requested: bool`, `self._shutdown_event: threading.Event`, `self._metrics_lock`, `self._total_requests_served`, `self._inflight_requests`, `self._last_activity_epoch`.
  - `_record_request_served(self, count: int = 1)` (**L6115**), `_track_inflight_request(self)` (**L6122**), `_reap_dead_slots(self)` (**L6135**), `close(self)` (**L6299**).
- `_invoke_colab_runtime_unassign(reason: str = "shutdown", *, stage: Optional[str] = None, emit_fatal: bool = False) -> bool` (**L7533–7568**): Reuse directly from Cell 6 for clean idle-ceiling unassignment or fatal dead-backend teardown.
- `build_openai_request_handler(engine, bearer_token=None, sync_namespace=None, keepalive_interval_sec=10.0, require_auth=False, shutdown_hook=None)` (**L7643–8080**): Extend `GET /health` (L7774–7877) and `POST /v1/internal/shutdown` (L7919–7956).
- `get_cell4_supervisor_source(env_bootstrap: str = "") -> str` (**L8381–8397**): Single-source Cell 4 extractor (automatic propagation into notebook on re-render).

### `scripts/provision_colab_serving.py`
- `COLAB_DOM_INSPECT_JS` (**L248–330**) & `COLAB_KEEPALIVE_PING_JS` (**L332–338**): Shared JS snippets (note `platodoom/films_colab.py` also reads `COLAB_DOM_INSPECT_JS` — preserve all existing returned JS keys!).
- `_extract_live_probe_model_metadata(probe, target_model=None) -> Dict[str, Any]` (**L691–808**): Already extracts `vision` and `input_modalities` from `/v1/models`; reuse and allow `/health` fallback if `model_details` omits `input_modalities`.
- `_request_remote_colab_shutdown(endpoint_url, *, bearer_token=None, reason="owner_shutdown", unassign_runtime=True, timeout_sec=6.0) -> Dict[str, Any]` (**L1425–1482**): Existing authenticated caller for `POST /v1/internal/shutdown`.
- `mark_endpoint_offline(repo_dir=None, reason="stale_tunnel", include_global=False, colab_notebook_url=None, session_slug=None)` (**L1931–1951**): Extend with optional structured error metadata (`error_code`, `terminal_cold_boot`) while keeping existing signature backward-compatible.
- `_build_cell2_hardware_code(env_bootstrap, expected_tier, expected_mem_gb) -> str` (**L3242–3765**): Standard vLLM provisioning block at **L3583–3606**.
- `_build_cell6_verification_code(env_bootstrap, c6_warmup_marker=...) -> str` (**L3002–3240**): Extend with structured readiness sentinel + foreground serving-monitor loop.
- `_build_headless_drive_notebook_bytes(...) -> bytes` (**L3831–4143**) & `render_checked_in_serve_notebook_bytes(...) -> bytes` (**L4146–4164**): Must be run to regenerate `notebooks/serve_sandcastle_vllm.ipynb` after any Cell 1–6 or `colab_server.py` edit.
- `parse_fatal_unassign_sentinel(combined_output: str) -> Optional[Dict[str, Any]]` (**L5108–5121**): Pattern model for adding a companion `parse_readiness_sentinel(combined_output: str)` helper for Cell 6's `PLATODOOM_COLAB_READY_JSON:{...}`.
- `run_headless_colab_session(...) -> Optional[Dict[str, Any]]` (**L5596–6558**): Headless Selenium provisioning & keep-alive loop.

### `curation/api_client.py`, `platodoom/repl.py`, `platodoom/cli.py`, `platodoom/session.py`
- `curation/api_client.py`: `probe_colab_health` (L1420–1495) and `_extract_primary_live_telemetry` (L1498–1542).
- `platodoom/repl.py`: `run_manual_colab_launch_flow` (L1215–1495), `format_repl_exit_notice` (L842–862), `COLAB_STAGE_LABELS` fallback (L2080–2086).
- `platodoom/cli.py`: Interactive & non-interactive Manual Launch handoff paths (L1468–1525).
- `platodoom/session.py`: `connect_manual_endpoint` (L3670–3917), `shutdown` (L6314–6540), `/exit` handler (L7617–7639).

---

## 4. Gap Analysis, Required Code Edits, Additions & Callers

### Gap 1 — Active Colab Serving Execution & Foreground Supervision Loop (`ERR-01`, `P-02`, `P-03`, `§2.1`)
1. **`curation/colab_server.py` (`BatchedQwen35ServingEngine` L6076–6135, `build_openai_request_handler` L7774–7956):**
   - **Gap:**
     - `BatchedQwen35ServingEngine` tracks `_last_activity_epoch` (which is also overwritten on non-inference `_bind_engine_process_slot` at L6263) and `_total_requests_served`, but does NOT expose canonical `last_inference_activity_at` (strictly updated on real inference requests), `total_inference_requests`, `idle_inference_seconds`, `input_modalities`, or `shutdown_requested` on `GET /health`.
     - After `POST /v1/internal/shutdown` calls `engine.close()` (L7928), `GET /health` during the `0.3s` window reports `503 {"status": "unloaded"}` rather than `"status": "shutting_down"` with `"shutdown_requested": True`, preventing Cell 6 from distinguishing clean remote `/unassign` from a crash.
   - **Required Edit:**
     - Track `self._total_inference_requests: int = 0`, `self._last_inference_activity_at: Optional[float] = None`, `self._server_started_at: float = time.time()`, and `self._shutdown_reason: Optional[str] = None` in `BatchedQwen35ServingEngine`. Update `_total_inference_requests` and `_last_inference_activity_at` inside `_record_request_served` and `_track_inflight_request` (strictly inference paths — NOT `_bind_engine_process_slot`). Keep legacy `total_requests_served`, `last_activity_epoch`, and `idle_seconds` intact for backward compatibility.
     - In `GET /health` (L7774–7877): include `input_modalities` (`["text", "image"]` if `vision` else `["text"]`), `last_inference_activity_at` (epoch float or ISO-8601 + epoch), `total_inference_requests`, `idle_inference_seconds`, `shutdown_requested` (`bool(getattr(engine, "_shutdown_requested", False))`), `shutdown_reason`, and `server_started_at`. When `engine._shutdown_requested` is True, return HTTP `503` with `status: "shutting_down"` and `shutdown_requested: True` so Cell 6 exits cleanly (`<= 5.0 s`) without logging a crash.
     - In `POST /v1/internal/shutdown` (L7926): record `engine._shutdown_reason = reason` before `engine.close()` so both Cell 6 in-kernel event wait (`_engine._shutdown_event.wait(step)`) and `/health` observe the exact reason immediately.
     - **Upstream/Downstream Callers:** Cell 5 (`_build_cell5_tunnel_code` L2877), Cell 6 (`_build_cell6_verification_code` L3132), `curation/api_client.py` (`probe_colab_health` L1420, `_extract_primary_live_telemetry` L1498), `scripts/provision_colab_serving.py` (`run_headless_colab_session` Phase B L6306–6320).

2. **`scripts/provision_colab_serving.py` (`_build_cell6_verification_code` L3002–3240, `COLAB_STAGE_LABELS` L376, `get_colab_stage_labels` L605):**
   - **Gap:** Cell 6 verifies `/health`, `/v1/models`, and `/v1/chat/completions`, prints `"Headless readiness verified..."` and immediately exits (returning the Colab kernel to idle -> VM terminated for inactivity). No structured readiness sentinel is emitted before monitoring.
   - **Required Edit:**
     - Immediately after `_probe_base_once()` passes (and BEFORE entering the monitor loop), flush a deterministic machine-readable readiness sentinel:
       `PLATODOOM_COLAB_READY_JSON:{...}` containing `ok: true`, `endpoint_url`, `public_url`, `model`, `models`, `engine`, `gpu_tier`, `active_context_length`, `vision`, `input_modalities`, `memory_placement`, `verified_at` (plus preserve `"Headless readiness verified in ..."` / `"Interactive readiness verified: ..."` log lines). Must complete within `<= 5.0 s` of verification.
     - Immediately enter a genuine foreground serving-monitor loop unless explicitly disabled for single-shot non-persistent verification (`PLATODOOM_CELL6_SINGLE_SHOT=1` or `PLATODOOM_CELL6_KEEPALIVE_LOOP=0`; **CRITICAL COMPATIBILITY NOTE:** `tests/test_fs029_native_engine_lifecycle_no_timers.py:804` executes `_build_cell6_verification_code("")` outside Colab with `SANDCASTLE_HEADLESS_SERVING=1` and expects `exec()` to return! Decide cleanly in planning whether non-Colab default requires `PLATODOOM_CELL6_KEEPALIVE_LOOP=1` or `test_fs029` sets `PLATODOOM_CELL6_SINGLE_SHOT=1` — note that inside Colab `'google.colab' in sys.modules or os.environ.get('COLAB_GPU') or os.environ.get('COLAB_TPU_ADDR')` is always True, AND explicit `PLATODOOM_CELL6_KEEPALIVE_LOOP=1` enables live loopback testing in unit/integration tests!).
     - Loop contract:
       - Poll interval `20–30 s` (default `25.0 s`, overridable via `PLATODOOM_CELL6_MONITOR_INTERVAL_SEC` for deterministic fast tests), implemented via interruptible `<= 1.0 s` slices waiting on `_engine._shutdown_event` (when in-kernel) so Stop Cell (`KeyboardInterrupt`) or remote `/v1/internal/shutdown` exits in **`<= 1.0 s`** (well within `<= 5.0 s` budget!).
       - Each tick queries local loopback `GET http://127.0.0.1:8000/health` (`<= 10 ms`, timeout `<= 5.0 s`, zero GPU compute overhead), checks backend liveness, checks public tunnel liveness (`cf_proc.poll()` / `pyngrok` tunnel status if present), and reads `total_inference_requests`, `inflight_requests`, and `last_inference_activity_at` (falling back to `last_activity_epoch`).
       - Rate-limited single-line status heartbeat every `60–120 s` (default `90 s`, overridable via env) or on state transitions, keeping Jupyter DOM output strictly bounded (e.g., overwrite/refresh single compact status line or cap emitted lines so tab RAM stays flat over `8+` hours).
       - **4 Clean Deterministic Exit Conditions (`<= 5.0 s`):**
         1. `KeyboardInterrupt` (Colab Stop Cell) -> catch cleanly, print single-line clean shutdown message, zero traceback.
         2. Remote `/v1/internal/shutdown` / `/unassign` (`_engine._shutdown_requested` / `_shutdown_event.is_set()` or `/health` `shutdown_requested=True` / `status="shutting_down"`) -> print clean shutdown message and exit cleanly.
         3. Permanent backend/supervisor failure (`>= 3` consecutive loopback `/health` failures or `/health` `status == "crashed"` with `last_error_excerpt`) -> print exact root-cause diagnostic tail, emit fatal unassign / exit cleanly rather than hanging as a zombie cell burning compute units.
         4. Optional operator-configured idle ceiling (`PLATODOOM_CELL6_MAX_IDLE_SEC`, default `0` = disabled per FS-029!) exceeded with strictly `inflight_requests == 0` and `(now - last_inference_ts) >= max_idle_sec` -> log clean idle-timeout reason and invoke `_invoke_colab_runtime_unassign(reason=...)` / `_colab_fail_and_unassign`.
     - **FS-029 Static Guard Compatibility (`tests/test_fs029_native_engine_lifecycle_no_timers.py:83`):** NEVER introduce forbidden variable/identifier names (`PLATODOOM_BOOT_STALL_TIMEOUT_SEC`, `health_timeout_sec`, `_warmup_timeout`, `chat_timeout`, `switch_timeout_sec`, `stall_timeout_sec`, `eff_health_timeout`, `timeout_sec: float = 420.0`) anywhere in `colab_server.py`, `provision_colab_serving.py`, or `serve_sandcastle_vllm.ipynb`!

### Gap 2 — Policy Compliance (`P-01`) & Headless Selenium Readiness / Keep-Alive (`P-03`, `§2.1 #5`)
- **File:** `scripts/provision_colab_serving.py`
  1. **`COLAB_KEEPALIVE_PING_JS` (L332–338) — DIRECT P-01 VIOLATION:**
     - Currently executes `document.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX: 120, clientY: 120 }));`!
     - **Required Edit:** Remove `document.dispatchEvent(new MouseEvent(...))` completely. Keep pure read-only telemetry inspection (`kernelState`, `url`). Verify zero other synthetic DOM clickers / mouse / keystroke spoofing exist in the serving keep-alive path.
     - **Callers & Tests:** Called only at `scripts/provision_colab_serving.py:6288`. Mocked in `tests/test_batch_architecture_and_ui.py:910`, `tests/test_fs016_esc_warm_reentry_mcp.py:944`, `tests/test_fs037_part1_image_studio_engine.py:1055`, `tests/test_fs041_part1_voice_studio_contracts_and_store.py:1527` (preserving the constant name `COLAB_KEEPALIVE_PING_JS` and return shape `{ kernelState, url }` keeps all 4 tests green).
  2. **Headless Readiness Detection (`run_headless_colab_session` Phase A L5867–6155):**
     - Add `parse_readiness_sentinel(combined_output: str) -> Optional[Dict[str, Any]]` alongside `parse_fatal_unassign_sentinel` (L5108) to parse Cell 6's `PLATODOOM_COLAB_READY_JSON:{...}`.
     - Recognize readiness from `PLATODOOM_COLAB_READY_JSON` AND/OR `SANDCASTLE_COLAB_ENDPOINT_JSON` + verified live `/health` & `/v1/models` without ever waiting for `completedCount >= 6` or `kernelState == "idle"` (so Cell 6 remaining `busy` in its monitor loop NEVER hangs headless startup!).
     - Fix **L6045 auth-mismatch bug:** currently `if pr.get("auth_error") and completed_count >= 6 and "idle" in kernel_state.lower():` will NEVER trigger once Cell 6 stays running (`completed_count == 5`, `active_idx == 5`, `kernel_state == "busy"`). Update guard to trigger once Cell 5 has finished (`completed_count >= 5` or `active_idx >= 5` or readiness sentinel present).
     - Fix **Phase B tunnel recovery interaction (L6437):** When Cell 6 is actively running (`activeIdx == 5` / `kernelState == "busy"`), `COLAB_RERUN_CELL5_JS` queues Cell 5 behind Cell 6's running loop. Document/handle cleanly (e.g., Cell 6 itself can detect dead `cf_proc`/tunnel OR Phase B should check Cell 6 / kernel state honestly rather than assuming `cell5.run()` executes immediately behind a busy kernel).
     - Phase B activity check (L6308–6320): Also read `last_inference_activity_at` and `total_inference_requests` from `health_dict` (with fallback to `last_activity_epoch` and `total_requests_served`).

### Gap 3 — Terminal Cold-Boot Error Classification (`ERR-05`, `§4.2 #1`)
- **File:** `scripts/provision_colab_serving.py`
  1. **`COLAB_DOM_INSPECT_JS` (L309–316) — Missing Live Colab Quota Text:**
     - Current regexes:
       - `dialogErrors`: `/cannot connect to gpu|too many active sessions|manage sessions|experiencing issues provisioning runtimes|out of compute units|usage limit|runtime disconnected|runtime died/i`
       - `sessionLimitDialogs`: `/too many active sessions|manage sessions|terminate other sessions/i`
     - **Gap:** Does NOT match Google Colab's live dialog strings `"Too many sessions"` (without `"active"`) or `"Terminate an existing session to continue"`!
     - **Required Edit:** Expand both regexes to include `too many sessions|terminate an existing session` (and preserve all existing JS return keys because `platodoom/films_colab.py:2197,3563,4929,6124` and 4 test files consume `COLAB_DOM_INSPECT_JS`).
  2. **Structured Terminal Cold-Boot Classification (`scripts/provision_colab_serving.py`):**
     - **Gap:** `run_headless_colab_session` (L5809–5995), `mark_endpoint_offline` (L1931), `wait_for_directory_daemon_endpoint` (L5071), and `ensure_colab_serving_endpoint` (L8835) raise untyped `RuntimeError` strings with no canonical error code or `terminal_cold_boot` marker persisted in the registry.
     - **Required Addition:** Introduce a canonical pure classifier helper (e.g., `classify_colab_cold_boot_error(reason: str, *, dialog_errors=None, session_limit_dialogs=None, fatal_unassign=None) -> Dict[str, Any]`) and typed exception / registry fields (`error_code`, `terminal_cold_boot: bool`) classifying:
       - `COLAB_SESSION_LIMIT` (`"Too many sessions"`, `"Too many active sessions"`, `"Terminate an existing session to continue"`, `"Manage sessions"`, `"terminate other sessions"`, `"out of compute units"`, `"usage limit"`),
       - `COLAB_VLLM_INCOMPATIBLE` (`unsupported_vllm_auto_context`, `"does not support native automatic context-length sizing"`, `"--max-model-len auto"` / `-1` rejection),
       - `COLAB_AUTH_EXPIRED` (`accounts.google.com`, `"requires Google sign-in"`, `"Google Colab authentication is not configured"`, `invalid_grant`).
     - Persist `error_code` and `terminal_cold_boot` in `mark_endpoint_offline(...)` and surface them in `wait_for_directory_daemon_endpoint` / `ensure_colab_serving_endpoint` (and JSON output of `main()`) so Part 3's AFK circuit breaker can consume them directly with zero fragile ad-hoc string scraping!

### Gap 4 — Standard `vLLM` Auto-Context Alignment at Setup Time (`ERR-05` vLLM, `§4.2 #3`, `§10 #5b`)
- **Files:** `curation/colab_server.py` (L2233–2295, L2508–2696, L3906–4091, L4370–4405), `scripts/provision_colab_serving.py` (`_build_cell2_hardware_code` L3583–3606), and `platodoom/catalog.py` (L284–289 — check carefully!).
- **Gap:**
  - Both Cell 2 (`scripts/provision_colab_serving.py:3583–3606`) and `_ensure_target_vllm_venv_installed(is_qwen4=False)` (`curation/colab_server.py:2663–2695`) install `vllm_spec` (`vllm==0.35.0`) and write `.platodoom_vllm_ready.json` **without ever probing `vllm serve --help` for `--max-model-len auto` / `-1`**.
  - As a result, an incompatible standard `vLLM` binary passes Cell 2 -> wastes bandwidth downloading weights in Cell 3 -> crashes repetitively in Cell 4 (`build_vllm_serve_args` L3238 `VLLMStartupError(error_code="unsupported_vllm_auto_context")`).
  - Furthermore, `_is_standard_vllm_venv_sentinel_ready` (L2508) only checks `vllm_spec` string equality and ignores auto-context capability.
- **Required Edit:**
  - In **Cell 2** (`_build_cell2_hardware_code` L3583–3606) AND **`_ensure_target_vllm_venv_installed(is_qwen4=False)`** (`curation/colab_server.py:2663–2695`):
    - Immediately after installing (or when validating a cached `/opt/vllm-venv` sentinel) when no explicit `PLATODOOM_MAX_MODEL_LEN` is set, run `[vllm_bin, "serve", "--help"]` and verify `supports_max_model_len_auto` (`auto` or `-1` in `--max-model-len` help section — matching `_detect_vllm_serve_capabilities`).
    - Persist `supports_max_model_len_auto` and `max_model_len_auto_token` into `.platodoom_vllm_ready.json` and check them in `_is_standard_vllm_venv_sentinel_ready` (backward-compatible when `require_auto_context` is checked).
    - If the installed standard `vLLM` binary lacks native auto-context support:
      - In Cell 2 when `engine_preference == "auto"` and a fitting catalog GGUF artifact exists (via `_select_gguf()`), cleanly switch `ACTIVE_ENGINE = 'llama.cpp'` and provision CUDA `llama.cpp` **before** Cell 3 downloads weights!
      - Otherwise (explicit `engine_preference == "vllm"` or no fitting GGUF, or inside `_ensure_target_vllm_venv_installed`), fail fast immediately at setup time with `error_code="unsupported_vllm_auto_context"` (`_c2_fail("unsupported_vllm_auto_context: ...")` -> `PLATODOOM_COLAB_FATAL_UNASSIGN_JSON` with `unassign_invoked=True`, or `VLLMStartupError(..., error_code="unsupported_vllm_auto_context")`) so Cell 3 never downloads weights and headless provisioning classifies it as terminal `COLAB_VLLM_INCOMPATIBLE`!
  - **Existing Test Invariant Warning:** `tests/test_fs032_part2_engine_native_sizing.py:262–264` and `tests/test_qwen4_catalog_and_colab_serving.py:538` assert `VLLM_STANDARD_RUNTIME["vllm_spec"] == cs.DEFAULT_VLLM_SPEC == pcs.DEFAULT_VLLM_SPEC == "vllm==0.35.0"`. Keep `DEFAULT_VLLM_SPEC` consistent across all three files (or if a compatible fallback/upgrade spec is added, preserve `vllm==0.35.0` as the catalog pin unless tests are intentionally updated).
  - In `extract_vllm_root_cause_diagnostic` (`curation/colab_server.py:3906–4091`): detect `unsupported_vllm_auto_context` / `--max-model-len auto` rejection explicitly and return `error_code="unsupported_vllm_auto_context"`.

### Gap 5 — Manual Launch Terminal Handoff Operator Guidance (`§2.1 #4`) & Live Telemetry Propagation
1. **`platodoom/repl.py` (`run_manual_colab_launch_flow` L1292–1306 & L1456–1468, `COLAB_STAGE_LABELS` L2085):**
   - **Gap:** Current step 3 says only `"Click Runtime → Run all and wait for Cell 5 to display the public https:// tunnel URL."` — omits guidance to leave Cell 6 running and optionally enable Colab Pro+ **Background execution**.
   - **Required Edit:** Update the Manual Launch instructions in `run_manual_colab_launch_flow` (L1292–1306) — and concisely in the post-connect line (L1456–1468) — to remind Colab Pro+ operators to **leave Cell 6 running** (its active serving-monitor loop keeps Colab alive without spoofing) and optionally enable **Background execution** in Colab Runtime settings for long unattended AFK runs. Update fallback `COLAB_STAGE_LABELS[6]` at L2085 to match `scripts/provision_colab_serving.py`.
2. **`platodoom/cli.py` (L1514–1522):**
   - Non-interactive `manual_colab_requires_endpoint` error message delegates interactive runs to `run_manual_colab_launch_flow(session)` (L1505); optionally keep wording aligned.
3. **`platodoom/session.py` (`connect_manual_endpoint` L3815–3865, `ensure_endpoint` L4356–4360, `/exit` L7620–7628):**
   - Preserve `input_modalities` alongside `vision` in `reg_metadata` (L3846) when registering Manual Colab endpoints.
   - `shutdown()` (L6314–6540) already calls `POST /v1/internal/shutdown` for manual endpoints, which will cleanly stop Cell 6's foreground loop and unassign Colab within `<= 5.0 s`.
4. **`curation/api_client.py` (`_extract_primary_live_telemetry` L1498–1542):**
   - Add `input_modalities` (extracted from `/health` or `/v1/models`) plus `last_inference_activity_at` and `total_inference_requests` pass-through so downstream callers see uniform live telemetry from both `/health` and `/v1/models`.

### Gap 6 — Canonical Checked-In Notebook Synchronization (`notebooks/serve_sandcastle_vllm.ipynb`)
- After all edits to `curation/colab_server.py` and `scripts/provision_colab_serving.py`, **MUST** re-synthesize `notebooks/serve_sandcastle_vllm.ipynb` using `render_checked_in_serve_notebook_bytes()` so:
  1. All 6 code cells parse cleanly via `ast.parse()`,
  2. Zero local secrets are embedded,
  3. Byte-identity assertions pass across `test_fs032_part1_manual_colab_launch.py:648`, `test_fs032_part2_engine_native_sizing.py:299`, `test_fs029_native_engine_lifecycle_no_timers.py:167`, and `test_fs015_colab_dual_engine.py:1598`.

---

## 5. Regression Test Suites & Invariants Downstream Must Preserve

| Test File | Key Existing Invariants Affecting Part 1 |
|---|---|
| `tests/test_fs029_native_engine_lifecycle_no_timers.py` | Zero forbidden timer identifiers (`stall_timeout_sec`, `health_timeout_sec`, `chat_timeout`, `_warmup_timeout`, etc.); byte-identical `serve_sandcastle_vllm.ipynb`; 183-file `RUNTIME_BUNDLE_MANIFEST` parity; `test_generated_cell6_cloudflare_524_and_ngrok_3004_fallback_vs_real_failure` (L804) executes Cell 6 directly via `exec()` outside Colab and expects return. |
| `tests/test_fs032_part1_manual_colab_launch.py` | Manual Launch prompt `< 100 ms`, Enter default, PTY Esc/Ctrl+C zero processes, `serve_sandcastle_vllm.ipynb` byte identity, `0o600` local notebook, manual ownership (`launch_mode="manual"`, `daemon_pid=None`), remote `/shutdown` unassign. |
| `tests/test_fs032_part2_engine_native_sizing.py` | Zero residual hand-rolled math symbols; `DEFAULT_VLLM_SPEC == "vllm==0.35.0"`; `unsupported_vllm_auto_context` fail-fast with 0 `vllm serve` spawns; `serve_sandcastle_vllm.ipynb` byte identity & AST parse; 183-file manifest parity. |
| `tests/test_fs015_colab_dual_engine.py` | Cell 4 supervisor `/health`, `/v1/models`, `/v1/internal/shutdown`, fatal unassign sentinel priority before `dialogErrors`, `serve_sandcastle_vllm.ipynb` SSOT snapshot & zero secrets. |
| `tests/test_qwen4_catalog_and_colab_serving.py` | Cell 1/2/4 Qwen4 vs standard vLLM venv isolation and `vllm==0.35.0` static notebook check. |
| `tests/test_batch_architecture_and_ui.py` & `tests/test_fs016_esc_warm_reentry_mcp.py` | Mock `COLAB_DOM_INSPECT_JS` and `COLAB_KEEPALIVE_PING_JS` constants on `scripts.provision_colab_serving` and expect exact return keys (`sessionLimitDialogs`, `dialogErrors`, `kernelState`, etc.). |

