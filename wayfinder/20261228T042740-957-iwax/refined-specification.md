# Refined Specification (Auto-Bridged Stage 1 for FS-044 Part 6 Run `20261228T042740-957-iwax`)

## Active FS-044 Part 6 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, Playwright MCP on Stage 3 ONLY, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T042740-957-iwax/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 6 plan (`wayfinder/20261228T042740-957-iwax/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (playwright x5):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns `platodoom/films.py`, Part 6 pytest API/UI suites & live Playwright browser verification).
- **Stage 4 & 5 Disabled:** Finished Part 6 code stays cleanly on `agent/plan-20261228T042740-957-iwax` for human review and final FS-044 merge to `main`.

## FS-044 PART 6 OF 6 Governance, Studio Cross-Channel Backlog UI & Clip Dialogue Declutter Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; never swallow API errors or enqueue unvalidated episodes; never weaken existing FS-042/FS-043 Episode Studio or Voice Studio features.
- **STRICT PART 6 SCOPE ONLY (`platodoom/films.py` + Part 6 pytest & Playwright browser verification suites):**
  - **IN SCOPE (§7.1 Studio UX, §7.2, §7.4, §8 Studio budgets, §9 EC-01..EC-04, EC-09..EC-11, EC-13..EC-16, §10 #8 UI/API, #9 UI controls, #10):**
    1. **One-Click Cross-Channel Episode Queueing (`platodoom/films.py` — §7.1, EC-02..EC-04):**
       - Expose primary **Publish & Add to Batch Queue** action on every Ref2VA channel in Episode Studio alongside existing single-episode controls, AND one-click enqueue on published episode history items.
       - Run full structural validation, reference verification, and automatic Voice Studio dialogue-track assembly (48 kHz master + 32 kHz guide) BEFORE writing to `{GCS Single Source of Truth}` or enqueueing — failing fast with actionable errors (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, missing asset, etc.) without mutating GCS or queue.
       - Display immediate non-blocking confirmation with exact queue position (`Queued #N in Batch Backlog — <channel>`) and refresh the persistent global backlog badge without navigating away or launching Colab, so the operator can immediately author Episodes `2..N` across any channel (including mid-run).
       - Surface idempotent duplicate-enqueue feedback cleanly (reporting existing queue position without creating duplicate jobs).
    2. **Persistent Global Indicator & Unified Cross-Channel Batch Backlog Control Surface (`platodoom/films.py` — §7.2, EC-01, EC-08..EC-11, EC-13..EC-14):**
       - Add a persistent top-level **Batch Backlog** nav badge showing live `Queued` and `Running` counts across all channels from any Studio workspace tab.
       - Render the unified **Batch Backlog** view with: Summary Bar (`Queued`, `Running`, `Failed`, `Completed`, live Worker State: `Idle`, `Booting Colab`, `Draining`, `Cooling Down for Next Session`, `Halted — Circuit Breaker`, `Stopping`); Active Render Telemetry (`channel`, `episode`, `Clip k / N`, session elapsed vs 10h, episodes completed, `Session #M`); paginated/responsive (`1..200` items across `1..20+` channels) FIFO backlog list showing `#position`, channel badge, episode ID/title, clip count & duration, render profile, Voice Studio Audio-Guided Dialogue Lock badge, status, error diagnostics or playable output link; per-item **Cancel** (`Queued`) and **Retry** (`Failed`/`Cancelled`); Status (`Active`/`Failed`/`Completed`/`All`) and Channel filters.
       - Provide explicit execution controls wired to Part 5's backend APIs: **Start Backlog Auto-Run** (refuses empty queue cleanly with `0` Colab launches; handles rapid double-clicks idempotently), **Auto-Continue Across Sessions Until Empty** toggle, **Open Batch Notebook in Colab** (Manual Mode), and **Stop Backlog Runner** (disarms Auto-Continue immediately). Ensure Studio restart reflects live GCS `Running`/`Queued` state cleanly.
    3. **Episode Studio Clip Card Voice & Dialogue UI Declutter (`platodoom/films.py` — §7.4, EC-15, EC-16):**
       - Present **`Dialogue Track (Voice Studio)`** as the sole primary visible dialogue attachment panel on every clip card.
       - When a clip has `>= 1` Voice Studio dialogue line attached (`Audio-Guided Dialogue Lock Active`), **completely hide** all legacy `<Audio 1..3>` voice-timbre UI controls (including the `+ Attach Voice` button and the bottom legacy `Attach Voice & Re-Compact` bar — zero competing/disabled voice bars visible).
       - When a clip has **no** Voice Studio dialogue lines attached, collapse legacy `<Audio 1..3>` controls behind a single discreet opt-in disclosure (*"Legacy Timbre Reference (Advanced)"*) so top-level clip card real estate stays uncluttered while maintaining 100% backward compatibility when expanded.
       - Keep the compact per-character `Voice:` dropdown on character chips, provide a clean single-row add toolbar (`Speaker` -> `Pick Existing Take` / `Generate Line Inline`) inside `Dialogue Track (Voice Studio)` without redundant repeating locked-state chips, and preserve **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and verbatim prompt sync.
  - **STRICTLY OUT OF SCOPE FOR PART 6 (DO NOT TOUCH):** Do NOT edit `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/`, `notebooks/`, `curation/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,2,3,4,5}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 6 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` spinning up a real local `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus verifying live rendered UI via `playwright` MCP screenshots/snapshots/console check) to assert: (1) authoring & clicking **Publish & Add to Batch Queue** across 2 distinct channels populates the unified **Batch Backlog** view with accurate channel badges, clip counts, durations, dialogue-lock badges, FIFO order, duplicate-enqueue feedback, cancel/retry, status/channel filters, pagination across `200` items, Auto-Continue toggle, empty-queue refusal, circuit-breaker banner, and Stop Runner disarm; (2) on a clip card with Voice Studio dialogue active, legacy `+ Attach Voice` and bottom `Attach Voice & Re-Compact` bar are completely hidden (`is_visible() == False` / absent) while **Dialogue Track (Voice Studio)**, **Assemble & Preview**, **Resize Clip to Fit**, and **Publish & Add to Batch Queue** work with `0` console errors; (3) on a clip card without Voice Studio dialogue, legacy `<Audio 1..3>` controls remain collapsed behind *"Legacy Timbre Reference (Advanced)"* until clicked open — plus keep `tests/test_batch_architecture_and_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, and `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` 100% green.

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
# Codebase & Dataflow Map — FS-044 Part 6 of 6 (Domain 6 Local `platodoom films` Studio HTTP API, Unified Cross-Channel Batch Backlog Control Surface & Episode Studio Clip Card Voice/Dialogue UI Declutter)

**Run ID:** `20261228T042740-957-iwax`  
**Branch:** `agent/codebase-mapper-20261228T042740-957-iwax`  
**Scope Authority:** `functional_specification_044.md` (`§7.1` Studio authoring & history enqueue UX, `§7.2` Unified Cross-Channel Batch Backlog Control Surface, `§7.4` Episode Studio Clip Card Voice & Dialogue UI Declutter, `§8` Studio scale/poll/enqueue budgets, `§9` `EC-01..EC-04`, `EC-09..EC-11`, `EC-13..EC-16`, `§10` `#8`, `#9` UI controls, `#10` Playwright E2E) + Blackboard seq `#1` Scope Override.  
**Domain Glossary:** Strictly aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`).

> **STRICT PART 1–5 BOUNDARY LOCK (DO NOT VIOLATE):**
> - **IN SCOPE for Part 6 edits:** `platodoom/films.py`, new Part 6 verification suite (`tests/test_fs044_part6_studio_batch_backlog_and_declutter_ui.py`), and targeted test alignment in `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (line 1801 where FS-044 §7.4 / EC-15 supersedes FS-043's disabled `+ Attach Voice` button with complete hiding).
> - **READ-ONLY / DO NOT RE-ARCHITECT:** `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/channels.py`, `platodoom/gcs_storage.py`, `notebooks/*.ipynb`.
> - **OUT OF SCOPE / DO NOT TOUCH:** `curation/`, `scripts/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.

---

## 1. Current Project Shape & Entry Points

### 1.1 Active Entry Points & Runtime Configuration
- **`platodoom/films.py` (`31,040` lines):** Monolithic single-file local Studio HTTP server (`FilmsLocalServer`, `_QuietThreadingHTTPServer`), embedded HTML/CSS/single-`<script>` Studio frontend (`_render_studio_html(csrf_token, port)`), GCS media streaming (`/api/files/<id>/media`), and CLI/REPL launcher (`launch_films_studio`, `run_films_cli`).
  - **Security & Auth Model:** Loopback-only (`127.0.0.1`), `Host`/`Origin` verification, HttpOnly session cookie minted via `/launch?token=<bootstrap_token>`, `X-Platodoom-CSRF` header required on all mutating (`POST`/`PUT`/`PATCH`/`DELETE`) calls via JS `apiFetch()`.
  - **Deep-Link Launch URLs:** `FilmsLocalServer.build_launch_url(workspace=..., channel_id=...)` (`platodoom/films.py:26714–26728`), `/launch` redirect (`platodoom/films.py:26982–27012`), `/auth/callback` redirect (`platodoom/films.py:27015–27041`), and startup JS URL parsing (`platodoom/films.py:25084–25140`). Currently supports `refs`/`library`, `channels`/`knightcore`, `image`, and `voice` — **does NOT yet recognize `batch`/`backlog`**.
  - **Exception Handling:** `_dispatch` (`platodoom/films.py:30352–30363`) catches `FilmsError` AND any exception implementing `.to_payload()` + `.status_code` — which automatically covers `GCSStorageError` (`platodoom/gcs_storage.py:175–205`) and its subclass `BatchQueueError` (`platodoom/batch_queue.py:109`).
- **Merged Part 5 Backend Modules (Read-Only Dependencies to Reuse Directly):**
  - `platodoom/batch_queue.py` (`3,661` lines): Canonical GCS FIFO batch queue engine with 25-key covering metadata (`bj_*`, `< 650 B`), atomic duplicate protection, global FIFO ordering, status/channel filters, asset-revalidated retry, and cancel.
  - `platodoom/films_colab.py` (`7,852` lines): Conditional Colab batch launcher, single-supervisor mutex + POSIX `fcntl.flock`, continuous multi-session Auto-Continue supervisor, live Auto-Continue toggle, 3-strike zero-progress circuit breaker (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN`), and live GCS-overlaid telemetry.
  - `platodoom/channels.py` (`13,115` lines): `ChannelGCSStore.publish_episode_manifest()` (`platodoom/channels.py:12434–12516`) automatically runs `ensure_episode_dialogue_tracks_assembled()` + `validate_episode_manifest(..., require_assembled_dialogue=True)` + `validate_episode_assets_on_gcs()` before writing `episode.json`.
- **Verified Local Verification Tooling:**
  - Node.js V8 syntax check: `/opt/homebrew/bin/node` (`v24.9.0`) supports `node --check`.
  - Playwright Headless Chromium: `/opt/anaconda3/bin/python3` has `playwright` installed (`sync_playwright` verified importable).

### 1.2 Current Studio Workspace & DOM Architecture (`platodoom/films.py`)
- **Top-Level Workspace Navigation Bar (`platodoom/films.py:6338–6348`):**
  - `<nav class="workspace-bar" aria-label="Studio Workspace Mode">` -> `<div class="ws-tabs" role="tablist">`:
    1. `#wsTabRefs` (`data-ws="refs"`) -> `#referenceLibraryView` (`line 6388`)
    2. `#wsTabKnightcore` (`data-ws="knightcore"`) -> `#knightcoreChannelView` (`line 6602`)
    3. `#wsTabImageStudio` (`data-ws="image"`) -> `#imageStudioView` (`line 7468`)
    4. `#wsTabVoiceStudio` (`data-ws="voice"`) -> `#voiceStudioView` (`line 7715`)
    - Closing `</main>` at `line 8100`.
    - Workspace switching controller: `setStudioWorkspace(mode)` (`lines 11837–11879`), click listeners (`lines 18269–18276`).
  - **Current Status of Batch UI:** Completely absent from Studio HTML/JS (earlier Spec-004 batch panel chrome was intentionally retired in FS-034; only `/api/batch/*` HTTP routes remained in Python).

---

## 2. End-to-End Dataflow & Storage

### 2.1 Storage Topology (`{GCS Single Source of Truth}`)
- **Episode Manifests & Assets:** `gs://<bucket>/channels/<channel_id>/episodes/<episode_id>/episode.json` (+ `dialogue_clip_<NN>_master_48k.wav`, `dialogue_clip_<NN>_guide_32k.wav`, `web_<episode_id>.mp4`, `poster_<episode_id>.jpg`, `master_<episode_id>.mp4`, `video_meta.json`).
- **Cross-Channel Episode FIFO Queue:** `gs://<bucket>/queue/episodes/<batch_job_id>.json` (studio) and `gs://<bucket>/platodoomsocial/queue/<batch_job_id>.json` (website/social), isolated from cold archives (`archive/<YYYY-MM>/`) via `delimiter="/"`.
- **Covering Metadata Index (`bj_*`):** Every queue object writes 25 inline GCS metadata keys (`bj_state`, `bj_queued_at`, `bj_channel`, `bj_target`, `bj_clips`, `bj_dur_sec`, `bj_dlg_lock`, `bj_title`, `bj_done_clips`, `bj_act_clip`, `bj_profile`, `bj_error_code`, etc.), allowing demand checks and progress snapshots in `0` media GETs and generation-keyed LRU caching (`_JOB_DOC_CACHE`) in `list_batch_queue_jobs()`.
- **Local Supervisor State:** In-process thread-safe singleton `_BATCH_AUTORUN_STATE` in `platodoom/films_colab.py` guarded by `_BATCH_AUTORUN_LOCK`, `_BATCH_LAUNCH_MUTEX`, and cross-process advisory POSIX `fcntl.flock` under `<PLATODOOM_HOME>/locks/batch_supervisor_<queue_kind>.lock`.

### 2.2 Current vs. Required Runtime Dataflows

1. **Episode Authoring -> Publish & Add to Batch Queue (`§7.1`):**
   - **Browser (`films.py`):** Operator authors clips in `#knightcoreChannelView` (`Custom Clip Builder` or `Seed Bank Montage`), attaches Voice Studio dialogue lines (optionally leaving them dirty/unassembled), sets profile/aspect/metadata, and clicks **Publish & Add to Batch Queue**.
   - **JS Preflight Sync:** Mirrors `kcPublishBtn` / `launchKcColabRun` (`syncDraftPromptsForProfile`, `syncKcDraftAssetsAndMusic`, `syncKcDraftDialogueMode`, `syncKcDraftMetadata`, watermark config) — strips `r34l1sm` on `voice_studio_locked` clips (`line 11974–11977`).
   - **HTTP API (`POST /api/channels/<cid>/batch/enqueue` or `POST /api/batch/enqueue`):**
     - Calls `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio", on_duplicate=...)`.
     - Inside `enqueue_studio_episode_job` (`batch_queue.py:1408–1640`):
       1. Acquires per-`(bucket, "episodes", cid, ep_id)` lock & checks `find_active_duplicate_job` BEFORE calling `publish_episode_manifest` -> if already `QUEUED`/`CLAIMED`/`RENDERING`/`POST_PROCESSING`, returns idempotently (`already_queued=True`, `duplicate=True`, existing `queue_position`, `0` GCS writes).
       2. Calls `ChannelGCSStore.publish_episode_manifest(cid, ep_manifest)` -> automatically assembles any dirty `voice_studio_locked` clip dialogue tracks into exact-sample 48 kHz master + 32 kHz guide WAVs via FFmpeg (`ensure_episode_dialogue_tracks_assembled`), validates `require_assembled_dialogue=True` (failing fast on `DIALOGUE_EXCEEDS_CLIP_WINDOW`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, etc.), validates all GCS assets (`MISSING_ASSET`, `DIALOGUE_AUDIO_MISSING`), writes `episode.json`, and syncs watermark logo.
       3. Atomically writes `queue/episodes/<batch_job_id>.json` (`ifGenerationMatch=0`) with 25-key covering metadata, reconciles concurrent cross-process races, and computes true 1-indexed global `queue_position` across all channels.
   - **Studio UI Response:** Displays non-blocking confirmation toast (`Queued #N in Batch Backlog — <channel_id>` or `Already in Batch Backlog (#N, <STATE>) — <channel_id>`) with quick link to open Batch Backlog, updates global top-nav badge count immediately, refreshes channel episode history, and keeps operator in Episode Studio ready for the next draft or channel switch.

2. **Published Episode History -> One-Click Enqueue (`§7.1 #4`):**
   - **Browser (`renderKcEpisodes`, `films.py:14926–15129`):** Clicking **Add to Batch Queue** on an episode row posts `{ episode_id: ep.episode_id }` to `POST /api/channels/<cid>/batch/enqueue` (WITHOUT overriding `render_profile` so the published manifest's profile & dialogue lock stay intact).
   - **Server (`films.py:28840–28850`):** Loads `channels/<cid>/episodes/<episode_id>/episode.json` from GCS (404 `EPISODE_NOT_FOUND` if missing), then runs `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio")` with full duplicate protection and pre-enqueue asset validation.

3. **Unified Cross-Channel Batch Backlog Control Surface (`§7.2`):**
   - **Global Badge Polling:** Lightweight background poll of `GET /api/batch/status?queue_kind=episodes` (or `/api/batch/queue` when Batch Backlog view is open) updates the persistent top-nav badge (`queued + running` across all channels) on Studio boot and after every enqueue/cancel/retry/launch/stop action.
   - **Backlog Listing & Filtering:** `GET /api/batch/queue?queue_kind=episodes&status=<active|failed|completed|all>&channel_id=<all|cid>&limit=200` returns:
     - Unfiltered cross-channel `counts` (`queued_count`, `active_leased_count`, `failed_count`, `completed_count`, `cancelled_count`, `eligible_gpu_count`) for the Summary Bar.
     - Filtered `episodes` array preserving true global `queue_position` (`#1..#K`) across all channels, enriched with `outputs` local playable URLs (`/api/files/<encode_object_id(path)>/media`) and GCS console links for `COMPLETED` items.
     - Distinct `channels` list for the channel filter dropdown.
     - Live `batch_autorun` supervisor status overlaid with live GCS active job progress (`get_batch_colab_autorun_status(gcs=gcs)`), including `remote_active_job` when Studio restarts mid-drain (`EC-13`).
     - Graceful degradation on transient GCS read errors: returns live `batch_autorun` + visible `gcs_warning` without resetting supervisor state (`§8`).
   - **Execution Controls:**
     - **Start Backlog Auto-Run:** `POST /api/batch/launch` `{ mode: "autorun", queue_kind: "episodes", auto_continue: <bool> }`.
     - **Auto-Continue Across Sessions Until Empty Toggle:** Updates client state AND sends `POST /api/batch/auto-continue` `{ auto_continue: <bool>, queue_kind: "episodes" }` when supervisor is active/cooling down so disarming wakes `COOLDOWN` immediately (`< 50 ms`).
     - **Open Batch Notebook in Colab (Manual Mode):** Synchronously opens `about:blank` tab inside click gesture, posts `POST /api/batch/launch` `{ mode: "open_tab", queue_kind: "episodes" }`, hands off via `openColabTabWithFallback()`, and prompts Google Drive connect on `DRIVE_AUTH_REQUIRED`.
     - **Stop Backlog Runner:** `POST /api/batch/stop` `{ queue_kind: "episodes" }` immediately disarms Auto-Continue and transitions supervisor to `STOPPED_BY_USER`.
     - **Per-Item Cancel / Retry:** `POST /api/batch/jobs/<batch_job_id>/cancel` (`QUEUED`/active items) and `POST /api/batch/jobs/<batch_job_id>/retry` (`FAILED`/`CANCELLED` items).

4. **Episode Studio Clip Card Voice/Dialogue UI (`§7.4`):**
   - **Single Primary Panel:** `renderClipDialogueTrackEditorJS()` (`films.py:16017–16725`) renders `details[data-clip-dialogue-editor="<n>"]` (`Dialogue Track (Voice Studio)`).
   - **When `isClipDialogueLocked === true` (`>= 1` Voice Studio dialogue line attached):**
     - Legacy `+ Attach Voice` button (`lines 17308–17321`) AND bottom legacy `Attach Voice & Re-Compact` bar (`lines 17386–17486`) are **completely hidden / omitted** from the clip card (`EC-15`), and `kcState.attachingVoiceClipIndex` is cleared.
     - Redundant locked-state status chips are eliminated so only the single canonical `Audio-Guided Dialogue Lock Active` badge (`data-audio-guided-lock-badge="<n>"`) appears in the Dialogue Track header (while preserving error chips if `dialogueLockErrors.length > 0`).
   - **When `isClipDialogueLocked === false` (`0` Voice Studio dialogue lines attached):**
     - Legacy `<Audio 1..3>` voice-timbre controls (`+ Attach Voice` / voice selector + `Attach Voice & Re-Compact`) are moved inside a single discreet, collapsed-by-default `<details>` disclosure (`Legacy Timbre Reference (Advanced)`), never occupying top-level button or bar real estate (`EC-16`).
   - **Preserved Controls:** Compact per-character `Voice:` dropdown (`createInlineCharVoiceBadgeJS`), single-row Dialogue Track add toolbar (`Speaker` -> `Voice` -> `Pick Existing Take` / `Generate Line Inline`), **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and verbatim prompt sync.

---

## 3. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 3.1 `platodoom/batch_queue.py` (Merged Part 5 — Reuse Directly, Do Not Edit)
| Function | Location | Exact Signature | Key Return Fields / Behavior |
|---|---|---|---|
| `enqueue_studio_episode_job` | `platodoom/batch_queue.py:1408` | `(store, channel_id, manifest, *, source="studio", batch_job_id=None, max_transient_retries=2, on_duplicate="return") -> Dict[str, Any]` | Validates & publishes manifest (auto-assembling dirty Voice Studio dialogue tracks + checking GCS assets fail-fast), duplicate-guards active `(channel_id, episode_id)`, returns `{ ok, already_queued, duplicate, batch_job_id, queue_kind, state, object_path, gcs_uri, generation, channel_id, episode_id, manifest_object_path, queue_position, fifo_position, message, job }`. Raises `BatchQueueError("DUPLICATE_ACTIVE_JOB", status_code=409)` only if `on_duplicate="raise"`. |
| `list_batch_queue_jobs` | `platodoom/batch_queue.py:1266` | `(gcs, *, queue_kind=None, include_completed=True, limit=200, now_epoch=None, queue_scope="all", status_filter=None, channel_id=None) -> Dict[str, Any]` | `status_filter` in `{"all","active","queued","running","failed","completed","cancelled","terminal"}` (invalid raises `BatchQueueError("INVALID_STATUS_FILTER", 400)`). Computes unfiltered global `counts` and 1-indexed `queue_position`/`fifo_position` BEFORE filtering. Returns `{ ok, queue_scope, elapsed_ms, episodes, swap, counts, channels, filters, any_pending_compile, any_gpu_demand }`. |
| `inspect_queues_demand` | `platodoom/batch_queue.py:1016` | `(gcs, *, now_epoch=None, queue_scope="all") -> Dict[str, Any]` | Zero `get_json` reads (covering metadata scan). Returns `{ ok, queue_scope, elapsed_ms, episodes: {...counts}, swap: {...counts}, any_pending_compile, any_gpu_demand }`. |
| `cancel_batch_job` | `platodoom/batch_queue.py:3211` | `(gcs, batch_job_id, *, queue_kind=None) -> Dict[str, Any]` | CAS-transitions non-terminal job to `CANCELLED`, clears lease. Raises `404` if missing, `409 CANNOT_CANCEL_COMPLETED_JOB` if already completed. Returns `{ ok, batch_job_id, queue_kind, object_path, generation, job }`. |
| `retry_batch_job` | `platodoom/batch_queue.py:3260` | `(gcs, batch_job_id, *, queue_kind=None, reset_checkpoints=False, channel_store=None, validate_assets=True) -> Dict[str, Any]` | Guards against active duplicate (`409 DUPLICATE_ACTIVE_JOB`), re-validates all episode GCS assets (`validate_episode_assets_on_gcs`), resets attempts/error/cancel, returns `{ ok, batch_job_id, queue_kind, object_path, generation, queue_position, fifo_position, job }`. |

### 3.2 `platodoom/films_colab.py` (Merged Part 5 — Reuse Directly, Do Not Edit)
| Function | Location | Exact Signature | Key Return Fields / Behavior |
|---|---|---|---|
| `launch_conditional_batch_on_colab` | `platodoom/films_colab.py:5002` | `(store, *, mode="autorun", queue_filter=None, headless=False, config=None, repo_dir=None, env=None, worker_fn=None, drive_sync_fn=None, auto_continue=False, cooldown_sec=None, max_zero_progress_sessions=None, cooldown_wait_fn=None) -> Dict[str, Any]` | Empty-queue returns `{ ok: True, noop: True, remote_active, launched: [], message, demand, batch_autorun }` with `0` launches. Duplicate active start returns `{ ok: True, already_running: True, batch_autorun }` idempotently. Active autorun returns `{ ok: True, mode: "autorun", noop: False, already_running: False, auto_continue, cooldown_sec, execution_plan, launched, staged, colab_url, download_url, demand, message, batch_autorun }`. |
| `get_batch_colab_autorun_status` | `platodoom/films_colab.py:3131` | `(*, gcs=None) -> Dict[str, Any]` | Returns deep snapshot with `active`, `state`, `supervisor_state` (`IDLE`, `LAUNCHING_SESSION`, `DRAINING_ACTIVE`, `COOLDOWN`, `COMPLETED_EMPTY`, `PAUSED_BACKLOG_REMAINING`, `STOPPED_BY_USER`, `HALTED_CIRCUIT_OPEN`), `auto_continue`, `session_number`, `session_started_at`, `session_elapsed_sec`, `session_soft_limit_sec` (`36000`), `episodes_completed_this_run`, `cumulative_episodes_completed`, `clips_rendered_this_run`, `cumulative_clips_rendered`, `consecutive_zero_progress`, `max_zero_progress_sessions` (`3`), `circuit_open`, `circuit_breaker_open`, `circuit_reason`, `circuit_breaker_code`, `last_failures`, `last_failure_causes`, `cooldown_sec`, `cooldown_remaining_sec`, `next_launch_at`, `active_channel_id`, `active_episode_id`, `active_clip_index`, `active_clip_total`, `remote_active_job` (when `gcs` passed and remote worker active), `workers`. |
| `set_batch_colab_auto_continue` | `platodoom/films_colab.py:3192` | `(enabled, *, queue_kind=None) -> Dict[str, Any]` | Atomically arms/disarms `auto_continue`; disarming during `COOLDOWN` wakes supervisor immediately (`< 50 ms`). Returns updated status snapshot. |
| `stop_batch_colab_autorun` | `platodoom/films_colab.py:3261` | `(*, queue_kind=None, wait_sec=0.0) -> Dict[str, Any]` | Disarms `auto_continue`, sets cancel & cooldown wake events, preserves GCS checkpoints & queued jobs. Returns updated status snapshot. |
| `_align_manifest_for_target_profile` | `platodoom/films_colab.py` (imported in `films.py:28856`) | `(manifest, resolved_profile) -> Dict[str, Any]` | Aligns manifest render profile and strips `r34l1sm` on `voice_studio_locked` clips cleanly. |

### 3.3 `platodoom/films.py` Existing Helpers to Reuse
- **Server-Side:**
  - `FilmsLocalServer._get_gcs_store()`, `FilmsLocalServer._get_channel_store()`, `FilmsLocalServer._get_gcs_status(probe_remote=False)`.
  - `FilmsLocalServer._stream_gcs_media_to_handler(...)` via `GET /api/files/<encode_object_id(object_path)>/media` (`platodoom/films.py:27437–27447`) — full HTTP 206 video playback for completed batch episodes!
  - `ChannelGCSStore.gcs_console_object_url(object_path)` (`platodoom/channels.py:10925`) & `encode_object_id(object_path)` (`platodoom/gcs_storage.py`).
  - `FilmsLocalServer._batch_worker_fn` & `FilmsLocalServer._drive_sync_fn` dependency-injection hooks (`platodoom/films.py:25861–25882`) already wired for live server tests!
- **Client-Side JS:**
  - `apiFetch(path, opts)` (`lines 8598+`) — automatically attaches `X-Platodoom-CSRF` header and parses structured `{ code, message, payload }` errors.
  - `showAlert(msg, kind, opts)` (`lines 8536–8577`) — supports `autoHideMs`, `persistent`, `linkUrl`/`linkLabel`, `actionLabel`/`onAction`.
  - `openColabTabWithFallback(colabUrl, preopenedTab)` (`lines 8588–8596`) — popup-blocker-safe Colab open helper.
  - `syncDraftPromptsForProfile`, `syncKcDraftAssetsAndMusic`, `syncKcDraftDialogueMode`, `syncKcDraftMetadata` — canonical draft pre-publish normalizers.
  - `createInlineCharVoiceBadgeJS(personRef)` (`lines 11127–11168`) — compact per-character `Voice:` dropdown.
  - `isDialogueTrackLockedJS(dt)` (`lines 10898+`) & `renderClipDialogueTrackEditorJS(...)` (`lines 16017–16725`).

---

## 4. Required Code Edits, Additions, Callers & Regression Constraints

### 4.1 `platodoom/films.py` — Python HTTP API Gaps & Required Edits
1. **`GET /api/batch/queue` & `GET /api/batch/status` (`platodoom/films.py:29070–29145`):**
   - **Gap 1:** Calls `get_batch_colab_autorun_status()` without `gcs=gcs`, missing live GCS active episode/clip progress and post-restart `remote_active_job` (`EC-13`).
   - **Gap 2:** Ignores `status`/`status_filter` and `channel_id`/`channel` query parameters and omits `channels` and `filters` from response JSON.
   - **Gap 3:** Executes redundant `inspect_queues_demand(gcs)` + `list_batch_queue_jobs(gcs)` (double GCS list roundtrip). Reuse `list_batch_queue_jobs`'s unfiltered `counts`, `any_pending_compile`, `any_gpu_demand`, `elapsed_ms` to build `demand` in a single scan (preserving backward-compatible `demand` dict shape!).
   - **Gap 4:** Does not catch transient `GCSStorageError` during polling — per `§8`, transient GCS read errors must return `gcs_warning` / `gcs_error` alongside the live intact `batch_autorun` snapshot without resetting local supervisor state!
   - **Gap 5:** Enrich `outputs` on `COMPLETED` jobs (`web_video_path`, `master_video_path`, `master_object_path`, `poster_path`) with playable local `/api/files/<encode_object_id(path)>/media` URLs (`web_video_url`, `master_video_url`, `poster_url`) and `gcs_console_url` so the Batch Backlog UI renders directly clickable/playable results (matching `MiniMax_H3_Episode_Batch.ipynb` outputs schema: `web_video_path`, `master_video_path`, `master_object_path`, `poster_path`, `video_meta_path`, `web_gcs_uri`, `master_gcs_uri`).
2. **`POST /api/channels/<id>/batch/enqueue` (`platodoom/films.py:28809–28881`) & `POST /api/batch/enqueue` (`platodoom/films.py:29147–29196`):**
   - Forward `on_duplicate=str(body.get("on_duplicate") or "return")` to `enqueue_studio_episode_job(...)`.
   - In `POST /api/batch/enqueue`, add `episode_id` GCS manifest lookup (matching lines `28840–28850` of `/api/channels/<id>/batch/enqueue`) so either endpoint can enqueue already-published episodes from history by `episode_id`.
3. **`POST /api/batch/jobs/<id>/cancel` & `/retry` (`platodoom/films.py:29197–29220`):**
   - Pass `channel_store=owner._get_channel_store()` and `reset_checkpoints=bool(body.get("reset_checkpoints", False))` to `retry_batch_job(...)` so GCS asset re-validation runs cleanly through the active store (and test fakes) before mutating queue state (`EC-11`).
4. **`POST /api/batch/launch` (`platodoom/films.py:29222–29237`):**
   - **CRITICAL MISSING WIRING:** Forward `auto_continue=bool(body.get("auto_continue", False))` (and optional `cooldown_sec` / `max_zero_progress_sessions` when explicitly provided) into `launch_conditional_batch_on_colab(...)`!
5. **NEW Route `POST /api/batch/auto-continue` (adjacent to `/api/batch/stop` at `platodoom/films.py:29247`):**
   - Calls `set_batch_colab_auto_continue(bool(body.get("auto_continue", body.get("enabled", False))), queue_kind=qkind)` and returns `{ ok: True, batch_autorun }`. Enables live arm/disarm of Auto-Continue while draining or cooling down (`§7.2 #4`).
6. **Deep-Link Support for `workspace="batch"` (`platodoom/films.py:26714–26728`, `26992–27041`, `25084–25106`):**
   - Add `"batch"` (and alias `"backlog"`) to `build_launch_url()`, `/launch`, `/auth/callback`, and startup JS `initialWsParam` handling.

### 4.2 `platodoom/films.py` — Studio HTML / CSS / JS Additions & Edits
1. **Top-Level Navigation & Persistent Badge (`platodoom/films.py:6338–6348`, `11837–11879`, `18269–18276`):**
   - Add persistent top-level tab `id="wsTabBatchBacklog"` (`data-ws="batch"`) with live counter badge `id="wsBatchBacklogBadge"` showing waiting + actively rendering episodes across all channels regardless of active tab.
   - Update `setStudioWorkspace("batch")` to display `#batchBacklogView`, start active backlog polling (`~3s` when visible, lightweight background badge refresh when GCS is ready), and pause active view polling when leaving.
2. **Episode Authoring Primary Action (`platodoom/films.py:7186–7193`, `13030–13049`, `19118–19152`):**
   - Add primary button `id="kcPublishQueueBtn"` (**Publish & Add to Batch Queue**) in `.approve-bar` next to `kcPublishBtn` / `kcOpenColabTabBtn` / `kcAutorunColabBtn`.
   - Enable/disable cleanly in `updateKcApproveBar()`.
   - Handler syncs draft prompts/assets/music/dialogue/metadata/watermark, posts to `POST /api/channels/<cid>/batch/enqueue` (auto-assembling dirty Voice Studio dialogue tracks on the server + failing fast before any GCS write on invalid/overflowing dialogue or missing assets), shows queue-position confirmation alert (`res.message`) with quick button to jump to Batch Backlog without navigating away or booting Colab, refreshes global backlog badge & channel episode list, and leaves authoring non-blocking.
3. **Published Episode History Enqueue (`renderKcEpisodes`, `platodoom/films.py:14926–15129`):**
   - Add 1-click **Add to Batch Queue** button (`data-action="enqueue-history-episode"`) on each episode card posting `{ episode_id: ep.episode_id }` to `POST /api/channels/<cid>/batch/enqueue`, handling duplicate/position feedback and badge refresh cleanly.
4. **Unified Cross-Channel Batch Backlog Control Surface (`<section id="batchBacklogView">` inserted before `</main>` at `line 8100` + CSS + JS controller):**
   - **Summary Bar:** Total `Queued`, `Running`, `Failed`, `Completed` counts across all channels + live worker state pill mapped cleanly from `supervisor_state` / `remote_active_job`:
     - `IDLE` (+ remote active -> `Draining (Remote Worker)`, else `Idle`)
     - `LAUNCHING_SESSION` -> `Booting Colab`
     - `DRAINING_ACTIVE` -> `Draining`
     - `COOLDOWN` -> `Cooling Down for Next Session`
     - `HALTED_CIRCUIT_OPEN` -> `Halted — Circuit Breaker`
     - `STOPPED_BY_USER` / `state === "stopping"` -> `Stopping` / `Stopped`
     - `COMPLETED_EMPTY` -> `Idle (Backlog Empty)`
     - `PAUSED_BACKLOG_REMAINING` -> `Paused (Backlog Remaining)`
   - **Transient GCS Warning Banner:** Displays visible warning when `gcs_warning` / poll error occurs while keeping the last known supervisor state intact (`§8`).
   - **Execution Controls Bar:**
     - **Start Backlog Auto-Run** (`id="batchBacklogStartBtn"`), refusing empty queue (`noop=True` alert, `0` launches) and handling idempotent `already_running=True` cleanly (`EC-01`, `EC-14`).
     - **Auto-Continue Across Sessions Until Empty** toggle (`id="batchBacklogAutoContinueCheck"`), wiring live changes via `POST /api/batch/auto-continue`.
     - **Open Batch Notebook in Colab** (`id="batchBacklogOpenColabBtn"`), manual Drive-synced mode using synchronous pre-opened tab + `openColabTabWithFallback` + `DRIVE_AUTH_REQUIRED` prompt.
     - **Stop Backlog Runner** (`id="batchBacklogStopBtn"`), calling `POST /api/batch/stop` (`EC-09`).
     - **Refresh** (`id="batchBacklogRefreshBtn"`).
   - **Active Render Telemetry Banner:** Shown whenever draining, launching, cooling down, circuit open, or remote worker active — renders current channel, episode ID/title, `Clip X / Y`, elapsed vs `10h 00m` soft limit, cumulative completed episodes, `Session #N`, cooldown countdown (`COOLDOWN`), and `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` + last 3 failure causes (`HALTED_CIRCUIT_OPEN`).
   - **Filter Bar & Windowed FIFO List (`1..200+` items across `1..20+` channels):**
     - Status filter (`Active`, `Failed`, `Completed`, `All`) + Channel filter (`All Channels` + dynamic distinct channels) passed directly to `GET /api/batch/queue?queue_kind=episodes&status=...&channel_id=...`.
     - Windowed pagination (e.g., 40–50 rows/page with Load More / page buttons) to keep DOM lightweight at 200+ jobs (`§8`).
     - Each FIFO row displays: `#pos` (or terminal timestamp), channel badge, episode ID + title/summary, clip count + visible duration, render profile + `Dialogue Lock` badge when `dialogue_lock_active`, lifecycle state badge, failure diagnostics (`error.code` + `error.message`) for `FAILED`, playable preview/link (`web_video_url` / `master_video_url` + inline `<video>` toggle + GCS link) for `COMPLETED`, **Cancel** button for `QUEUED`/active items (`EC-10`), and **Retry** button for `FAILED`/`CANCELLED` items (`EC-11`).
5. **Episode Studio Clip Card Voice & Dialogue UI Declutter (`platodoom/films.py:15595–15636`, `16017–16060`, `17015–17038`, `17247–17486`):**
   - **Hide Legacy Voice Controls When Dialogue Track Locked (`EC-15`):**
     - When `isClipDialogueLocked === true`, completely omit/hide `+ Attach Voice` (`lines 17308–17321`) and the bottom `Attach Voice & Re-Compact` bar (`lines 17386–17486`), and clear `kcState.attachingVoiceClipIndex` whenever dialogue lock activates.
   - **Tuck Legacy Voice Controls Under Collapsed Advanced Disclosure When Unlocked (`EC-16`):**
     - When `isClipDialogueLocked === false`, render legacy `<Audio 1..3>` voice-timbre controls inside a single collapsed-by-default `<details class="kc-legacy-timbre-disclosure" data-legacy-timbre-disclosure="<clip_index>"><summary>Legacy Timbre Reference (Advanced)</summary>...</details>` (expanding automatically only when user opens it or when legacy `clip.voice_references.length > 0`). Remove the top-level `+ Attach Voice` button from `.ref-pills` so it no longer competes with `Dialogue Track (Voice Studio)`.
   - **Eliminate Redundant Locked-State Chips (`§7.4 #3`):**
     - Keep the single canonical `Audio-Guided Dialogue Lock Active` badge (`data-audio-guided-lock-badge="<clip_index>"`) inside `Dialogue Track (Voice Studio)` `<summary>`.
     - Remove the duplicate `Audio-Guided Dialogue Lock OK` chip in `updateClipGuardChips()` (`lines 15628–15632`) while preserving error chips whenever `dialogueLockErrors.length > 0`.
     - Remove redundant right-side summary caption `"Legacy <Audio> bypassed · 48 kHz master"` (`line 16057`).
   - **Preserve Required Controls & Existing Selectors:**
     - Keep per-character `Voice:` dropdown (`createInlineCharVoiceBadgeJS`, `lines 11127–11168`, `17247–17249`).
     - Keep single-row `Dialogue Track (Voice Studio)` add bar (`Speaker` -> `Voice` -> `Pick Existing Take` / `Generate Line Inline`), **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and verbatim prompt sync.
     - Keep `details[data-clip-dialogue-editor="<n>"]` collapsed by default when `0` lines are attached (and open when `dtLocked` or user-expanded) so `tests/test_fs043_part3_studio_dialogue_bridge_ui.py:1777` (`dt_box.locator("summary").click()`) continues to expand rather than collapse it!

### 4.3 Critical Upstream/Downstream Test & Compatibility Callers
| File | Lines | Exact Assertion / Constraint | Required Handling in Part 6 |
|---|---|---|---|
| `tests/test_fs034_studio_declutter_and_previews.py` | `362–470` | `assertNotIn` for retired FS-034 IDs (`batchQueuePanel`, `batchQueueTopBtn`, `batchQueueHeroBtn`, `kcAddToBatchBtn`, `swapAddToBatchBtn`) and JS symbols (`refreshBatchQueue`, `enqueueKcEpisodeToBatch`, `enqueueSwapJobToBatch`). | **CRITICAL:** Use clean new FS-044 `BatchBacklog` DOM IDs & JS function names (`wsTabBatchBacklog`, `batchBacklogView`, `kcPublishQueueBtn`, `batchBacklogStartBtn`, `batchBacklogOpenColabBtn`, `batchBacklogStopBtn`, `loadBatchBacklog`, `publishAndEnqueueEpisode`, etc.) — avoids breaking any FS-034 test with zero regressions! |
| `tests/test_batch_architecture_and_ui.py` | `1262–1359` | `assertNotIn` for `batchQueuePanel`, `kcAddToBatchBtn`, `swapAddToBatchBtn`, `batchOpenColabBtn`, `batchAutorunColabBtn`; tests `/api/batch/launch` (empty noop + `open_tab`), `/api/channels/<id>/batch/enqueue`, `/api/batch/queue`, `/api/batch/jobs/<id>/(cancel|retry)`, `node --check`. | Preserved 100% by using clean FS-044 IDs and keeping backward-compatible `/api/batch/*` response keys (`demand`, `episodes`, `swap`, `batch_autorun`). |
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` | `1777`, `1800–1801` | Line `1777` clicks `details[data-clip-dialogue-editor="1"] summary` to expand; line `1800` waits for `[data-audio-guided-lock-badge="1"]`; **line `1801` asserts `button[data-action="attach-legacy-voice"].is_disabled()`**. | Keep `details[data-clip-dialogue-editor]` collapsed when 0 lines and keep `[data-audio-guided-lock-badge]`. **Update line `1801`** in lockstep with FS-044 §7.4 / EC-15 to assert `button[data-action="attach-legacy-voice"]` is hidden/absent (`count() == 0` or `not is_visible()`) when Audio-Guided Dialogue Lock is active! |
| `tests/test_fs042_part2_custom_clip_builder_ui.py` | `1044–1120` | Playwright E2E checks `#kcPublishBtn` and workspace tabs (`#wsTabVoiceStudio` -> `#voiceStudioView`). | Preserved 100%; `#kcPublishBtn` and existing tabs remain untouched. |
| `tests/test_fs044_part6_studio_batch_backlog_and_declutter_ui.py` | *(NEW)* | Comprehensive Part 6 live verification suite mirroring `test_fs043_part3_studio_dialogue_bridge_ui.py` + `test_batch_architecture_and_ui.py`: live HTTP `FilmsLocalServer` + linearizable HTTP GCS server + real FFmpeg dirty dialogue auto-assembly + `node --check` + Playwright Chromium E2E covering `§7.1`, `§7.2`, `§7.4`, `EC-01..EC-04`, `EC-09..EC-11`, `EC-13..EC-16`, `§10 #8/#9/#10` with `0` console/page errors. | New dedicated verification suite to create in Part 6. |

