# Refined Specification (Auto-Bridged Stage 1 for FS-044 Part 4 Run `20261228T030721-219-g5db`)

## Active FS-044 Part 4 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261228T030721-219-g5db/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 4 plan (`wayfinder/20261228T030721-219-g5db/architecture-and-dag.md`) and MUST start immediately without waiting on disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns Part 4 live vision propagation, zero-fallback text-only GUI E2E/Stage C/QA & pytest suites).
- **Stage 4 & 5 Disabled:** Finished Part 4 code stays cleanly on `agent/plan-20261228T030721-219-g5db` for human review and final FS-044 merge to `main`.

## FS-044 PART 4 OF 6 Governance, Live Vision Truthfulness & Zero-Fallback Text-Only GUI Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never fall back to AGY or any other external provider when a live Colab model is text-only; never transmit image payloads to a live `vision: false` server; never falsely claim pixel inspection occurred when judged in text-only mode.
- **STRICT PART 4 SCOPE ONLY (`platodoom/rsi/omp_runner.py`, `platodoom/afk/{provider_status,llm_runner,sandcastle_engine,control_plane,satisfaction_judge,git_stacking,coordinator}.py` & Part 4 pytest suites):**
  - **IN SCOPE (§5.1 #1–#3, §8 row 7, §9 row 8, §10 #6):**
    1. **Authoritative Live Capability Resolution (`platodoom/rsi/omp_runner.py`, `platodoom/afk/provider_status.py`):**
       - Extract authoritative `live_vision_capable: Optional[bool]` and `live_input_modalities: List[str]` from the live connected endpoint's already-probed `/v1/models` and `/health` metadata (`<= 2.0 s`, `0` extra network roundtrips when cached on `EndpointContext` or live session metadata).
       - When live metadata explicitly reports `vision: false` or `input_modalities` excluding `"image"` (e.g., `["text"]`), treat the live endpoint strictly as **text-only** (`live_vision_capable = False`) even if the static model-family catalog marks the alias (e.g., `qwen4-obliteratus-35b`) as vision-capable.
    2. **Zero-Fallback Text-Only GUI Inner Loop, Stage C & Exploratory QA (`platodoom/afk/sandcastle_engine.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/llm_runner.py`):**
       - **Strictly Zero Cross-Provider Fallbacks:** Remove/disable automatic AGY or external fallback routing triggered by text-only Colab vision capability—regardless of whether `provider_mode` is `platodoom-colab` or `hybrid` and regardless of `failover_policy` (`0` AGY/external fallback calls).
       - **Text-Compatible Inner-Loop Roles (`sandcastle_engine.py`, `control_plane.py`):** When targeting a live text-only Colab endpoint (`live_vision_capable == False`) on a `gui` repository, prevent `visual-implementer` / `visual-tester` from demanding vision (`requires_vision=False` / adapt or substitute coding implementer + text-compatible `e2e-validator`) so live Playwright E2E executes cleanly on the text-only Colab model with `0` crashes and `0` image attachments.
       - **Full Stage B Structured Live Evidence Preserved:** Keep full Stage B Python Playwright capture intact (holdout `PASS`/`FAIL` steps, desktop & mobile `ariaSnapshot` DOM trees, interactive controls, console/pageerror/network 4xx–5xx telemetry, `ffmpeg` blank/frozen screen report, broken `<img>` counts, `mobile_overflow_px`, plus screenshots saved on disk for human review).
       - **Text-Only Stage C Satisfaction Judge & Exploratory QA (`satisfaction_judge.py`, `control_plane.py`):** On a live `vision: false` Colab endpoint, execute Stage C Satisfaction Judge and Exploratory QA directly on the active text-only Colab model with `requires_vision=False`, `enable_vision=False`, and `image_paths=[]` (`0` image bytes sent, `0` `COLAB_VISION_MISMATCH` halts, `0` external fallbacks), instructing the judge clearly to evaluate all quality dimensions and holdouts from Stage A + Stage B's structured live evidence and git diff so passing builds promote, stack, and ship PRs cleanly.
       - **Defense-in-Depth Image Dispatch Guard (`llm_runner.py`):** Retain a local fail-fast guard at the low-level transport boundary so if any direct caller explicitly passes non-empty `image_paths` with `enable_vision=True` against a live `vision: false` endpoint, it fails fast locally with typed `COLAB_VISION_MISMATCH` BEFORE transmitting any image bytes over the wire (`0` corrupted/broken multimodal HTTP payloads sent).
    3. **Transparent Non-Pixel Disclosure & Native Vision Preservation (`platodoom/afk/satisfaction_judge.py`, `platodoom/afk/git_stacking.py`, `platodoom/afk/coordinator.py`):**
       - Persist explicit structured metadata (`vision_mode: "text_only_live_evidence"`, `pixel_inspection_performed: False`, `live_model`, `live_gpu`) into `judge-verdict.json`, `satisfaction_summary`, AFK turn state, and the stacked PR description / Telegram ship notice whenever Stage C runs in Text-Only Live-Evidence Mode.
       - Whenever the live Colab endpoint reports `vision: true` (and `"image"` in `input_modalities`), preserve full native Colab multimodal screenshot & 3x2 keyframe-strip inspection cleanly (`vision_mode: "native_multimodal"`, `pixel_inspection_performed: True`, still `0` external fallbacks).
  - **STRICTLY OUT OF SCOPE FOR PART 4 (DO NOT TOUCH):** Do NOT re-implement or regress Parts 1, 2, or 3, and do NOT touch Parts 5–6 (§7 FILMS Cross-Channel Batch Backlog & Clip Dialogue UI Declutter). Do NOT edit `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/appliance.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram*.py`, `platodoom/afk/cli.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,2,3,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 4 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part4_live_vision_text_only_gui.py` against a real local loopback OpenAI-compatible HTTP server serving a catalog-vision-capable alias (`qwen4-obliteratus-35b`) with `"vision": false` and `"input_modalities": ["text"]` verifying: (1) full GUI inner-loop + Stage B + Stage C Satisfaction Judge + Exploratory QA + PR body generation completes cleanly with `0` crashes, `0` `COLAB_VISION_MISMATCH` halts, strictly `0` image payloads received by the server, and strictly `0` AGY/external fallback calls in BOTH `platodoom-colab` and `hybrid` modes; (2) `judge-verdict.json` and the generated PR body explicitly record `vision_mode='text_only_live_evidence'` and `pixel_inspection_performed=False`; (3) flipping the same loopback server to `"vision": true, "input_modalities": ["text", "image"]` preserves native Colab multimodal screenshot inspection cleanly; (4) low-level direct image dispatch against a live `vision: false` endpoint still fails fast locally with `0` image bytes sent — plus keep `tests/test_fs025_multimodal_vision.py`, `tests/test_fs026_part1_afk_foundation.py`, and `tests/test_fs026_part2_afk_factory_e2e.py` (updating any legacy tests that asserted old AGY vision fallback to match FS-044 §5 zero-fallback contract where applicable) 100% green.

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
# Codebase & Dataflow Map — FS-044 Part 4 of 6: Live Endpoint Vision Truthfulness & Zero-Fallback Text-Only GUI Completion

**Run ID:** `20261228T030721-219-g5db`  
**Branch:** `agent/codebase-mapper-20261228T030721-219-g5db`  
**Authoritative Spec Slice:** `functional_specification_044.md` — `§1` (`[ERR-06]`), `§1.3` (`[P-06]`), `§5` (`§5.1 #1–#3`), `§8` row 7, `§9` row 8, `§10 #6` **ONLY**.  
**Domain Vocabulary & Invariants:** Strictly aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Strict Part 4 Scope & Hard Part 1–3 / Part 5–6 Boundaries

### In Scope (FS-044 Part 4 ONLY)
1. **Authoritative Live Capability Resolution (`§5.1 #1`):** Live endpoint metadata (`vision` boolean and `input_modalities` from `/v1/models` and `/health` / live session records) ALWAYS overrides static model-family catalog assumptions (`platodoom/catalog.py`, where `qwen4-obliteratus-35b` and all Qwen4 aliases default to `vision_capable: True`).
2. **Zero-Fallback Text-Only GUI Completion (`§5.1 #2`, `[P-06]`):** When a live Colab endpoint reports `vision: false` / `input_modalities: ["text"]` on a `gui` repo:
   - **Zero cross-provider fallbacks:** NEVER route, fall back, or escalate to `agy` or any external provider because the live Colab model lacks vision — across **all** `provider_mode`s (`platodoom-colab`, `hybrid`) and **all** `failover_policy` values (`queue`, `fail-fast`, `fallback-agy`).
   - **Text-compatible inner-loop roles:** Omit image-dependent `visual-implementer` and `visual-tester` roles in orchestration and `sandcastle_engine`; use coding implementers (e.g., `architecture-implementer`) paired with text-compatible `e2e-validator` (`requires_vision=False`, `0` image attachments).
   - **Full Stage B structured live evidence preserved:** Keep pure-Python Playwright capture intact (holdout execution `PASS`/`FAIL`, desktop & mobile `ariaSnapshot` DOM trees, `interactive_controls`, bounded console/pageerror/HTTP 4xx–5xx telemetry, `ffmpeg` blank/solid/frozen detection, broken `<img>` counts, `mobile_overflow_px`, plus screenshots preserved on disk for human inspection).
   - **Text-only Stage C Satisfaction Judge & Exploratory QA:** Execute directly on the active text-only Colab model with `requires_vision=False`, `enable_vision=False`, and `image_paths=[]` (`0` images transmitted), evaluating strictly from Stage A + Stage B structured live telemetry and git diff.
   - **Defense-in-depth image dispatch guard:** Direct low-level callers attempting to transmit raw image bytes (`image_paths` / `images`) to a live `vision: false` endpoint MUST still fail fast locally (`COLAB_VISION_MISMATCH`) **before** serializing/sending image bytes over HTTP or `omp`.
3. **Transparent Review Disclosure & Native Vision Preservation (`§5.1 #3`):**
   - Persist deterministic, Python-verified metadata (`vision_mode: "text_only_live_evidence"`, `pixel_inspection_performed: false`, `live_model`, `live_gpu`) into `judge-verdict.json`, AFK turn state (`afk-state.json` `shipped_judge_turns_by_repo` + `turn_result` / `satisfaction_summary`), PR description (`_build_pr_body`), and Telegram ship notice.
   - When the live Colab endpoint reports `vision: true` / `input_modalities: ["text", "image"]`, preserve full native Colab multimodal screenshot & 3x2 keyframe-strip inspection cleanly (still with `0` external fallbacks).

### Explicitly Out of Scope — DO NOT EDIT (Parts 1–3 Merged / Parts 5–6 Deferred)
- `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/` (Part 1)
- `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/afk/blackboard.py` (Part 2 & 3)
- `platodoom/afk/appliance.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram.py`, `platodoom/afk/telegram_commands.py` (Part 3)
- `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle` (Parts 5–6 / external)
- `curation/api_client.py` and `scripts/omp_qwen_adapter.py` already return and parse live `vision` / `input_modalities` accurately; read-only contracts only (no edits needed).

---

## 2. Current Project Shape & Entry Points

### Active Entry Points
- **AFK CLI & Daemon Orchestration:** `platodoom/afk/cli.py` → `platodoom/afk/coordinator.py` (`run_afk_cycle`, `execute_turn_for_signal`, `run_single_spec_turn`, `drain_afk_queue`, `collect_afk_status_snapshot`, `run_afk_preflight`).
- **Inner-Loop Orchestration & Pipeline:**
  - `platodoom/afk/control_plane.py` (`run_orchestrator_stage`, `run_orchestrator_recovery_stage`, `run_sandcastle_engine_turn`, `run_exploratory_qa_turn`)
  - `platodoom/afk/sandcastle_engine.py` (`run_configured_pipeline`, `_execute_stage_roles`, `_VISION_ROLES`)
- **Multi-Round Evaluation & Polish Loop:**
  - `platodoom/afk/polish_loop.py` (`run_satisfaction_polish_loop`, `build_satisfaction_summary`)
  - `platodoom/afk/evaluation_cascade.py` (`run_stage_a_fast_gate`, `run_stage_b_live_capture`)
  - `platodoom/afk/visual_evidence.py` (`capture_multi_viewport_evidence`, `capture_playwright_evidence`)
  - `platodoom/afk/satisfaction_judge.py` (`run_stage_c_satisfaction_judge`, `derive_deterministic_judge_summary`, `build_insufficient_evidence_verdict`)
- **Provider Resolution, Endpoint Lifecycle & LLM Dispatch:**
  - `platodoom/afk/provider_status.py` (`is_model_vision_capable`, `collect_live_colab_status_summary`, `resolve_effective_provider_config`, `probe_warm_colab_recovery`)
  - `platodoom/afk/llm_runner.py` (`get_shared_colab_endpoint_manager`, `_probe_live_model_for_active`, `resolve_role_dispatch_target`, `run_colab_turn`, `_run_colab_via_http`, `run_structured_control_plane_turn`, `run_agentic_stage_turn`)
  - `platodoom/rsi/omp_runner.py` (`EndpointContext`, `ColabEndpointManager`, `run_omp_rsi_turn`)
- **Delivery, Persistence & Telemetry:**
  - `platodoom/afk/git_stacking.py` (`stack_verified_turn_and_update_pr`, `_build_pr_body`)
  - `platodoom/afk/state.py` (`record_shipped_judge_turn`, `load_afk_state`, `update_afk_state`)
  - `platodoom/afk/coordinator.py` (turn ship notice via `_notify_telegram_optional`, `turn_result`, `record_shipped_judge_turn` call)

### Upstream Live Serving Contract (Read-Only Verified)
- **`curation/colab_server.py`:**
  - `GET /v1/models` emits per-model records containing `"vision": bool(slot_vision)` and `"input_modalities": ["text", "image"] if slot_vision else ["text"]` (`L7099-L7100`, `L7958-L7959`, `L8062-L8063`).
  - `GET /health` emits `"vision": active_vis` and `"input_modalities": ["text", "image"] if active_vis else ["text"]` (`L7351-L7352`).
- **`curation/api_client.py:probe_colab_qwen_endpoint` (`L1544-L2060`):**
  - Preserves raw `/v1/models` dicts in `probe["model_details"][model_id]` (including `"vision"` and `"input_modalities"`).
  - Extracts `"vision"` into top-level `probe["vision"]` via `_extract_primary_live_telemetry` (`L1540`).
  - Optionally populates `probe["health"]` when `fetch_health=True`.
- **`scripts/provision_colab_serving.py`:**
  - `_extract_live_probe_model_metadata` (`L1029-L1044`) extracts `vision` (bool) and `input_modalities` (`List[str]`) from `/v1/models` and `/health`.
  - `discover_warm_colab_endpoints` (`L7715-L8010`) merges those fields into `warm_res["candidate"]` and returns raw `warm_res["probe"]`.
- **`platodoom/session.py` (`L2335-L2338`, `L3832-L3876`, `L3943-L3944`):**
  - Persists `"vision"` (`self.warm_vision_enabled`) and `"input_modalities"` into session `endpoint.json` / `active_endpoints/*.json` and keeps `active_session.warm_vision_enabled` and `active_session.input_modalities` in memory.
- **`scripts/omp_qwen_adapter.py` (`L1326-L1364`):**
  - Already inspects `live_model_record["vision"]` and `live_model_record["input_modalities"]`, failing fast if `explicit_agent_vision is True` while `server_vision_known is False`.
- **`platodoom/catalog.py` (`L252-L262`, `L2210`, `L4181-L4247`):**
  - Static catalog marks `qwen4-obliteratus-35b` and all Qwen4 models (`is_qwen4_model`) as `vision_capable=True`. This is the static assumption that currently overrides live `vision: false` GGUF serving (`ERR-06`).

---

## 3. End-to-End Runtime Dataflow, Storage & Verified `ERR-06` Failure Points

### Current Broken Dataflow on a GUI Repo with a Text-Only Live Colab Endpoint (`qwen4-obliteratus-35b`, `vision: false`, `input_modalities: ["text"]`)

```
Live Colab Server (/v1/models: {id: "qwen4-obliteratus-35b", vision: false, input_modalities: ["text"]})
  │
  ├─► [1] platodoom/rsi/omp_runner.py (ColabEndpointManager.acquire)
  │       • Stores raw /v1/models dict in EndpointContext.live_model_record
  │       • GAP-1: Does NOT surface parsed live vision_capable / input_modalities on EndpointContext,
  │         nor inspect /health or attached_endpoint/active_session if /v1/models omits vision fields.
  │       • GAP-2: run_omp_rsi_turn() has no local defense-in-depth guard if images are passed against
  │         a live vision=false EndpointContext (relies downstream on omp_qwen_adapter or silently ignores in http fallback).
  │
  ├─► [2] platodoom/afk/provider_status.py
  │       • GAP-3 (L156-L165): is_model_vision_capable(model_alias) ONLY checks static platodoom.catalog!
  │         Returns True for "qwen4-obliteratus-35b" even when live endpoint reports vision=false.
  │       • GAP-4 (L368): collect_live_colab_status_summary() ignores sess["vision"] / sess["input_modalities"]
  │         persisted on disk and overwrites "vision_capable" with static is_model_vision_capable(model_alias).
  │         (Downstream: telegram_commands.py:381 & cli.py report "vision=yes" falsely!)
  │
  ├─► [3] platodoom/afk/control_plane.py (run_orchestrator_stage L560, run_orchestrator_recovery_stage L657)
  │       • GAP-5: Passes full AFK_ALLOWED_ROLES (including "visual-implementer", "visual-tester") to prompt
  │         and JSON schema even when live Colab endpoint is text-only!
  │
  ├─► [4] platodoom/afk/sandcastle_engine.py (run_configured_pipeline L569, _execute_stage_roles L459)
  │       • GAP-6: Dispatches _VISION_ROLES ("visual-implementer", "visual-tester") with requires_vision=True
  │         on gui repos without checking live endpoint vision capability or adapting to coding implementer
  │         ("architecture-implementer") + text-compatible "e2e-validator".
  │
  ├─► [5] platodoom/afk/evaluation_cascade.py + visual_evidence.py (Stage B — ALREADY GOOD!)
  │       • Pure Python Playwright runs cleanly: collects desktop/mobile screenshots on disk,
  │         desktop-aria-snapshot.json, mobile-aria-snapshot.json, interactive_controls,
  │         console-network-telemetry.json, blank-frozen-report.json (ffmpeg), mobile_overflow_px,
  │         broken_images, and holdout_step_results. ZERO LLM image dispatch occurs here.
  │
  ├─► [6] platodoom/afk/satisfaction_judge.py (run_stage_c_satisfaction_judge L221)
  │       & platodoom/afk/control_plane.py (run_exploratory_qa_turn L775)
  │       • GAP-7: Both unconditionally set requires_vision = (iface == "gui" and len(image_paths) > 0)
  │         and pass PNG paths into run_structured_control_plane_turn().
  │       • GAP-8: Satisfaction Judge prompt lists PNG files in EVIDENCE_FILES_LIST and asks Judge to inspect
  │         screenshots; neither Judge nor Exploratory QA enters Text-Only Live-Evidence Mode or persists
  │         vision_mode / pixel_inspection_performed / live_model / live_gpu into judge-verdict.json.
  │
  ├─► [7] platodoom/afk/llm_runner.py
  │       • GAP-9 (_probe_live_model_for_active L261): Only runs when model=="active" AND returns only alias str,
  │         discarding live vision / input_modalities / gpu_tier metadata. Never reuses cached EndpointContext.
  │       • GAP-10 (resolve_role_dispatch_target L381-L411):
  │         - Checks static is_model_vision_capable() -> returns True for text-only qwen4-obliteratus-35b GGUF
  │           (causing image bytes to be dispatched and crashing inference!).
  │         - For catalog text-only models, routes to AGY in hybrid/fallback-agy (violating ZERO-FALLBACK rule!)
  │           or raises COLAB_VISION_MISMATCH in strict mode (halting GUI completion!).
  │       • GAP-11 (run_structured_control_plane_turn L1477, run_agentic_stage_turn L1661):
  │         `can_fallback` includes `or err.is_vision_mismatch`, causing AGY fallback under fallback-agy!
  │       • GAP-12 (run_colab_turn L1116-L1130): Post-acquire image guard checks static is_model_vision_capable()
  │         instead of endpoint's live vision capability! Image bytes leak over HTTP to vision=false servers!
  │         Also `_run_colab_via_http` itself lacks a direct guard if invoked with image_paths on vision=false.
  │
  └─► [8] platodoom/afk/polish_loop.py + git_stacking.py + state.py + coordinator.py
          • GAP-13 (polish_loop.py:309 build_satisfaction_summary): Drops vision_mode,
            pixel_inspection_performed, live_model, live_gpu from satisfaction_summary.
          • GAP-14 (git_stacking.py:741 _build_pr_body): Omits vision_mode / pixel_inspection_performed=false
            transparency section from PR body.
          • GAP-15 (state.py:872 record_shipped_judge_turn & coordinator.py:1003-1028): Drops vision_mode /
            pixel_inspection_performed / live_model / live_gpu when persisting shipped turn to afk-state.json
            and omits non-pixel review disclosure from Telegram ship notice.
```

### Storage & Persistence Artifacts Touched by Part 4
- **Round Verdict Artifact (`<run_dir>/rounds/round-<N>/judge-verdict.json`, mode `0o600`):**
  - Validated LLM output keys remain unchanged (`config_schema.py:validate_satisfaction_judge_verdict`).
  - Deterministic post-validation enrichment (`derive_deterministic_judge_summary` / `run_stage_c_satisfaction_judge`) adds top-level transparency metadata:
    - `vision_mode`: `"text_only_live_evidence"` | `"native_vision"` | `"not_applicable"`
    - `pixel_inspection_performed`: `bool` (`False` for text-only live evidence or CLI; `True` only when images were actually sent to a vision-capable model)
    - `live_model`: `Optional[str]` (served model alias/ID from live endpoint or active model)
    - `live_gpu`: `Optional[str]` (live GPU tier, e.g. `"L4"`, `"A100-80GB"`, or `None`)
- **AFK Factory State (`~/.platodoom/afk/state/afk-state.json`, mode `0o600`):**
  - `shipped_judge_turns_by_repo[repo_id][-1]` normalized by `state.py:record_shipped_judge_turn()` — extend with optional `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` (and fix `coordinator.py:1016` reading `total_rounds_run` vs non-existent `rounds_executed`).
- **Session Registry / Active Endpoints (Read-Only Consumer):**
  - `~/.platodoom/sessions/*/endpoint.json` and `~/.platodoom/active_endpoints/*.json` already persist `"vision"` and `"input_modalities"` from Part 1 (`platodoom/session.py`, `scripts/provision_colab_serving.py`). `provider_status.py:collect_live_colab_status_summary()` must read them directly instead of overriding them with static catalog values.

---

## 4. Existing Modules & Functions to Reuse (Signatures & Contracts)

| File | Symbol & Signature | Current Return / Behavior | Reuse & Backwards-Compatibility Notes |
|---|---|---|---|
| `curation/api_client.py` (RO) | `probe_colab_qwen_endpoint(endpoint_url, *, api_key=None, bearer_token=None, timeout_sec=5.0, verify_inference=False, expected_model=None, fetch_health=False)` | Returns `{ok, online, models, served_models, model_details: {id: dict}, health, vision, gpu_tier, ...}` | Already preserves raw `/v1/models` `vision` & `input_modalities` in `model_details`; pass `fetch_health=True` ONLY if `/v1/models` omits vision fields (`0` extra roundtrips otherwise). |
| `curation/api_client.py` (RO) | `probe_colab_health(endpoint_url, *, bearer_token=None, api_key=None, timeout_sec=5.0)` | Returns `/health` JSON dict with `vision`, `input_modalities`, `gpu_tier`, `active_model` | Use only as bounded fallback when `/v1/models` lacks explicit vision keys. |
| `platodoom/catalog.py` (RO) | `is_vision_capable_model(model_alias, config=None) -> bool` | Static catalog check (`True` for `qwen4-obliteratus-35b` & all Qwen4 models) | **Fallback ONLY** when zero live endpoint metadata exists; never allowed to override live `vision` / `input_modalities`. |
| `platodoom/rsi/omp_runner.py` | `EndpointContext` dataclass (`L195-L210`) | Holds `endpoint_url, api_key, model_id, served_model_id, gpu_tier, context_window, live_model_record, session, reused_warm, lease_acquired, agent_dir=None, borrowed_external_session=False, borrower_lease_slug=None` | **CRITICAL COMPAT:** Existing tests (`test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `test_rsi_pipeline_and_cli.py`) construct `EndpointContext(...)` directly. Any new fields (`vision_capable: Optional[bool] = None`, `input_modalities: Optional[List[str]] = None`, `health_metadata: Optional[Dict[str, Any]] = None`) **MUST** have defaults and appear at the end! |
| `platodoom/rsi/omp_runner.py` | `ColabEndpointManager.acquire(cancel_event=None) -> EndpointContext` (`L585`) & `.current_endpoint` (`L404`) | Probes `/v1/models` once on acquire and caches `self._endpoint` | Reuse `mgr.current_endpoint` in `llm_runner` for `0`-roundtrip live capability lookups (`§8` row 7). |
| `platodoom/afk/provider_status.py` | `is_model_vision_capable(model_alias, *, config=None)` (`L156`) & `collect_live_colab_status_summary(settings, repos=(), *, env=None)` (`L252`) | Currently static-only; `collect_live_colab_status_summary` returns `None` in pure `"agy"` (`0 ms`) | Preserve pure-`"agy"` `None` short-circuit and `"vision_capable"` key consumed by `telegram_commands.py:381`, `cli.py`, `coordinator.py`, `human_questions.py`. |
| `platodoom/afk/llm_runner.py` | `get_shared_colab_endpoint_manager(...)`, `resolve_role_dispatch_target(...)`, `run_colab_turn(...)`, `run_structured_control_plane_turn(...)`, `run_agentic_stage_turn(...)` | Manages shared process-wide `ColabEndpointManager` cache (`_SHARED_ENDPOINT_MANAGERS`) and routes Colab vs AGY turns | Reuse `_SHARED_ENDPOINT_MANAGERS` cache for `0`-roundtrip live capability lookup; keep `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)` for the low-level transport image guard. |
| `platodoom/afk/sandcastle_engine.py` | `run_configured_pipeline(...)` (`L569`), `_execute_stage_roles(...)` (`L395`), `_VISION_ROLES` (`L52`) | Validates config against `AFK_ALLOWED_ROLES` and executes Stages 1–4 worktrees | `e2e-validator.md` already operates standalone without `visual-tester` (`L19`); `validate_orchestrator_run_config` already accepts `e2e-validator` as sole Stage 4 agent (`config_schema.py:2333`). |
| `platodoom/afk/visual_evidence.py` | `capture_multi_viewport_evidence(...)` (`L290`) & `capture_playwright_evidence(...)` (`L507`) | Captures screenshots + ARIA snapshots + interactive controls + console/network telemetry + `ffmpeg` blank/frozen report + `mobile_overflow_px` + `broken_images` | Reuse unchanged! Screenshots remain on disk for optional human inspection; text-only Judge & QA consume the structured JSON outputs. |
| `platodoom/afk/satisfaction_judge.py` | `derive_deterministic_judge_summary(verdict, holdout_checklist=None)` (`L92`), `run_stage_c_satisfaction_judge(...)` (`L221`) | Runs 3-layer read-only Judge, validates raw JSON via `validate_satisfaction_judge_verdict`, enriches `derived`, writes `judge-verdict.json` | Keep strict `validate_satisfaction_judge_verdict` untouched on LLM output; attach deterministic `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` post-validation before writing `judge-verdict.json`. |
| `platodoom/afk/polish_loop.py` | `build_satisfaction_summary(...)` (`L309`) | Builds summary dict passed to `coordinator.py` and `git_stacking.py:_build_pr_body` | Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `best_checkpoint["judge_verdict"]`. |
| `platodoom/afk/git_stacking.py` | `_build_pr_body(...)` (`L741`) & `stack_verified_turn_and_update_pr(...)` (`L777`) | Builds redacted PR Markdown body and stacks onto `afk_branch` | Extend `_build_pr_body` with explicit `vision_mode` / `pixel_inspection_performed: false` transparency disclosure. |
| `platodoom/afk/state.py` | `record_shipped_judge_turn(repo_id, record, *, state_path=None)` (`L872`) | Normalizes and persists shipped turn records into `afk-state.json` | Add optional `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` fields cleanly with `None` defaults for backwards compatibility. |

---

## 5. Required Code Edits, Additions & Upstream/Downstream Callers

### 5.1 Canonical Live Vision Resolution Helper (Shared SSOT)
- **Where:** `platodoom/afk/provider_status.py` (and lightweight mirror / import in `platodoom/rsi/omp_runner.py` to avoid circular imports between `rsi` and `afk` — note `platodoom/afk/*` imports from `platodoom/rsi/*`, NOT vice-versa!).
  - **CRITICAL ARCHITECTURE NOTE ON IMPORT DIRECTION:** `platodoom/afk/llm_runner.py` and `platodoom/afk/provider_status.py` import from `platodoom/rsi/*`. Therefore, put the pure stdlib helper `resolve_live_vision_from_metadata(live_model_record=None, *, health=None, session_meta=None) -> Tuple[Optional[bool], Optional[List[str]]]` in `platodoom/rsi/omp_runner.py` (or a zero-dependency helper imported by both), so `platodoom/afk/provider_status.py` can import it with **zero circular imports**!
  - **Exact Precedence Rules (Fail-Safe & Truthful):**
    1. **Live `/v1/models` record (`live_model_record`):**
       - Extract `input_modalities` from `rec.get("input_modalities") or rec.get("input")` if it is a non-empty list/tuple of strings.
       - If `isinstance(rec.get("vision"), bool)`:
         - If `rec["vision"] is False` → **`False`** (strictly overrides catalog AND any stale hint!).
         - If `rec["vision"] is True`: if `input_modalities` is explicitly present and does NOT contain `"image"`, treat conservatively as `False`; else **`True`**.
       - Else if `input_modalities` is present → **`"image" in [m.lower() for m in input_modalities]`**.
       - Else if `str(rec.get("modality") or "").strip().lower() in ("multimodal", "vision", "vlm")` → **`True`**.
    2. **Live `/health` payload (`health`):** Same exact `vision` bool → `input_modalities` precedence when `/v1/models` did not declare either.
    3. **Persisted/in-memory live session metadata (`session_meta` / `active_session`):** Check explicit bool keys (`vision`, `warm_vision_enabled`), then `input_modalities` / `input` list.
    4. **Return `(None, None)` when ZERO live metadata is present** — ONLY THEN may callers fall back to static `platodoom.catalog.is_vision_capable_model(alias)`.

### 5.2 Exact Module-by-Module Edit Plan

1. **`platodoom/rsi/omp_runner.py`**
   - Add pure helper `extract_live_endpoint_vision(live_model_record=None, *, health=None, session_meta=None) -> Tuple[Optional[bool], Optional[List[str]]]` (strictly checking `isinstance(..., bool)` so `False` is never dropped).
   - Extend `EndpointContext` dataclass (`L195`) with defaulted trailing fields:
     - `vision_capable: Optional[bool] = None`
     - `input_modalities: Optional[List[str]] = None`
     - `health_metadata: Optional[Dict[str, Any]] = None`
     - Add helper method/property `resolve_live_vision_capable(self) -> Optional[bool]` that checks `self.vision_capable`, `self.live_model_record`, `self.health_metadata`, `self.input_modalities`, and `self.session` (`warm_vision_enabled` / `vision` / `input_modalities`).
   - Update `_acquire_borrowed_external_locked` (`L480-L580`) and `acquire` Path 3 (`L855-L930`):
     - Populate `vision_capable`, `input_modalities`, and `health_metadata` from `live_model_record`, `probe`, `source_session`, `attached_endpoint`, or `warm_cand`.
     - If `/v1/models` already returned `vision` or `input_modalities`: **0 extra network calls**. ONLY if both are absent AND session/attached metadata lacked them, call `probe_colab_health(...)` once (bounded `timeout_sec=1.5`) to populate `health_metadata` / `vision_capable` / `input_modalities`.
   - Update `run_omp_rsi_turn` (`L977`):
     - Defense-in-depth guard: if `images` is non-empty (or `vision=True` with `images`) and `endpoint.resolve_live_vision_capable() is False`, fail fast locally (`ValueError` / `RuntimeError` or typed exception caught by `llm_runner`) BEFORE invoking `omp` or HTTP!
   - **Callers verified:** `platodoom/rsi/score.py:1083`, `platodoom/afk/llm_runner.py`, `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `tests/test_rsi_pipeline_and_cli.py`. All stay 100% compatible because new `EndpointContext` fields are optional with defaults.

2. **`platodoom/afk/provider_status.py`**
   - Update `is_model_vision_capable(model_alias, *, config=None, live_model_record=None, health=None, live_metadata=None) -> bool` (`L156`):
     - First call `extract_live_endpoint_vision(live_model_record, health=health, session_meta=live_metadata)`.
     - If live capability is a `bool` (`True` or `False`), return it immediately — **overriding** static `platodoom.catalog.is_vision_capable_model`.
     - Fall back to static `is_vision_capable_model(cleaned, config=config)` ONLY when live capability is `None`.
   - Update `collect_live_colab_status_summary` (`L364-L374`):
     - Extract live `(live_vis, live_mods)` from `sess` (`vision`, `warm_vision_enabled`, `input_modalities`, `live_model_record`).
     - Set `"vision_capable": live_vis if isinstance(live_vis, bool) else (is_model_vision_capable(model_alias) if model_alias else False)` and include `"input_modalities": live_mods` (default `["text", "image"]` if vision else `["text"]`) and `"vision_source": "live"` vs `"catalog"`.
     - Pure-`"agy"` short-circuit (`L263`) remains untouched (`0 ms`, returns `None`).
   - Update `probe_warm_colab_recovery` (`L421-L579`):
     - Include extracted `"vision"` / `"input_modalities"` in returned dict from `probe` / `cand` (non-breaking additive keys).
   - **Callers verified:** `platodoom/afk/telegram_commands.py:381,1081,1119` (Part 3 boundary — automatically displays truthful `vision=no` without editing!), `platodoom/afk/cli.py:210,350,581`, `platodoom/afk/coordinator.py:1798,1956`, `platodoom/afk/human_questions.py:462`, `platodoom/afk/llm_runner.py:301`, `tests/test_afk_auth_warm_and_github_enroll.py`, `tests/test_fs026_part1_afk_foundation.py`, `tests/test_fs044_part3_outage_cooldown_telegram_rsi.py`.

3. **`platodoom/afk/llm_runner.py`**
   - Add authoritative live capability probe/cache helper `resolve_live_colab_capabilities(*, settings, repo=None, active_session=None, model_alias=None, env=None, allow_network_probe=True) -> Dict[str, Any]` (superseding/extending `_probe_live_model_for_active`, keeping `_probe_live_model_for_active` as a thin backwards-compatible wrapper if anything calls it):
     - Pure `"agy"` short-circuit → returns immediately (`0 ms`, `0` probes).
     - **Priority 1 (`0` network roundtrips, `0 ms`):** Scan `_SHARED_ENDPOINT_MANAGERS` for an already-acquired `mgr.current_endpoint` matching `(endpoint_override, active_session, env_home)` (and matching `model_alias` or `"active"`). Reuse its `served_model_id`, `gpu_tier`, `live_model_record`, `vision_capable`, `input_modalities`.
     - **Priority 2 (`0` network roundtrips when populated):** Check `active_session` (`warm_vision_enabled` / `vision`, `input_modalities`, `live_model_record`, `active_model`, `gpu_tier`, `endpoint_url`). If `active_session` has `endpoint_url` but no live vision metadata yet and `allow_network_probe`, run one bounded `probe_colab_qwen_endpoint(..., timeout_sec=1.5, verify_inference=False)`.
     - **Priority 3 (bounded `<= 1.5s`):** If explicit `colab_endpoint_url` / `PLATODOOM_AFK_COLAB_ENDPOINT_URL` is configured and `allow_network_probe`, run one bounded `probe_colab_qwen_endpoint(..., timeout_sec=1.5, verify_inference=False)` (fetching `/health` ONLY if `/v1/models` omitted `vision` & `input_modalities`), selecting the matching model's `model_details` record.
     - **Priority 4 (`0` extra probes if disk has live metadata, else bounded `<= 1.2s`):** Check `collect_live_colab_status_summary(settings, [repo] if repo else (), env=env)` (or `discover_warm_colab_endpoints` if needed) for a warm session's `vision_capable` / `input_modalities` / `model_alias` / `gpu_tier`.
     - **Priority 5 (Fallback ONLY when NO live endpoint exists):** Return `has_live_endpoint=False`, `live_vision_capable=is_model_vision_capable(chosen_alias)` (or `False` for unknown/`"active"`), `source="catalog"`.
     - Returns: `{has_live_endpoint, endpoint_url, live_model, live_gpu, live_vision_capable, input_modalities, live_model_record, source}`.
   - Update `resolve_role_dispatch_target(...)` (`L311-L421`):
     - Keep pure `"agy"` short-circuit (`L352-L361`) and explicit `hybrid` user AGY override (`L364-L374`) untouched.
     - When target resolves to `platodoom-colab` (in BOTH `platodoom-colab` AND `hybrid` modes):
       - Resolve live capabilities via `resolve_live_colab_capabilities(...)` (regardless of whether `chosen_colab_model == "active"` OR an explicit alias like `"qwen4-obliteratus-35b"`!).
       - **ZERO-FALLBACK RULE (`§5.1 #2`):** NEVER route to `agy` and NEVER raise `COLAB_VISION_MISMATCH` when `requires_vision=True` and `live_vision_capable` is `False`!
       - Instead return `provider="platodoom-colab"`, `enable_vision=bool(requires_vision and live_vision_capable)`, `live_vision_capable=bool(live_vision_capable)`, `vision_mode=("native_vision" if (requires_vision and live_vision_capable) else ("text_only_live_evidence" if requires_vision else "not_applicable"))`, `pixel_inspection_performed=bool(requires_vision and live_vision_capable)`, `live_model`, `live_gpu`, `routed_from=None`, `route_reason=("text_only_live_evidence" if (requires_vision and not live_vision_capable) else None)`.
   - Update `run_colab_turn(...)` (`L1116-L1130`) & `_run_colab_via_http(...)` (`L840`):
     - **Defense-in-Depth Image Dispatch Guard (`§5.1 #2`, `§10 #6`):** Whenever `image_paths` is non-empty (and `enable_vision=True` — or even if a direct caller passes raw `image_paths` into `run_colab_turn` with `enable_vision=True` or directly into `_run_colab_via_http`), check **live** vision capability from `endpoint.resolve_live_vision_capable()` (falling back to static catalog ONLY if `endpoint.resolve_live_vision_capable() is None`).
     - If `live_vision is False`: raise `PlatodoomRunnerError(..., code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)` **strictly BEFORE** `_prepare_normalized_images`, `_post_openai_chat_completion`, or `run_omp_rsi_turn` (`0` image bytes read/encoded/sent over the wire!).
     - Also return `"live_model": endpoint.served_model_id or endpoint.model_id`, `"live_gpu": endpoint.gpu_tier`, `"live_vision_capable": endpoint_live_vision` in `run_colab_turn` / `_run_colab_via_http` results!
   - Update `run_structured_control_plane_turn(...)` (`L1379-L1538`) & `run_agentic_stage_turn(...)` (`L1541-L1687`):
     - Pass `enable_vision=bool(dispatch["enable_vision"] and image_paths)` and `image_paths=(image_paths if (dispatch["enable_vision"] and resume_id is None) else ())` to `run_colab_turn` so text-only dispatch sends `0` images.
     - **CRITICAL (`L1477` & `L1661`):** Remove `or err.is_vision_mismatch` from `can_fallback` so `COLAB_VISION_MISMATCH` NEVER triggers AGY fallback even under `failover_policy == "fallback-agy"`!
     - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu`, `live_vision_capable` into returned metadata dicts.
   - **Callers verified:** `control_plane.py`, `satisfaction_judge.py`, `sandcastle_engine.py`, `evaluation_cascade.py`, `coordinator.py`, `holdout_checklist.py`, `tests/test_fs026_part2_afk_factory_e2e.py`.

4. **`platodoom/afk/sandcastle_engine.py`**
   - Add deterministic role-adaptation helper (e.g., `adapt_run_config_for_live_vision(validated_config, *, settings, repo, active_session=None, env=None, logger=None)`) invoked in `run_configured_pipeline` (`L569-L610`) right after `validate_run_config`:
     - Only applies when `validated["verification_profile"] == "gui"` (or any `_VISION_ROLES` present) AND effective provider mode != `"agy"` AND `resolve_live_colab_capabilities(...)["live_vision_capable"] is False`.
     - Strips `visual-implementer` and `visual-tester` from `enabled_agents`:
       - If `visual-implementer` was removed and NO other Stage 3 implementer (`AFK_STAGE_ROLES[3]`) remains, adds `architecture-implementer` (inheriting `stage_models`, `stage_mcp_allowlist=[]`, and `disjoint_file_ownership_notes`).
       - If `visual-tester` was removed and `e2e-validator` is not already in `enabled_agents`, adds `e2e-validator` (inheriting `stage_models`, `stage_mcp_allowlist`, and notes) so mandatory Stage 4 Playwright E2E verification always runs!
       - Respects `max_agents_cap` and removes dropped vision roles from `stage_models`, `stage_mcp_allowlist`, `disjoint_file_ownership_notes`.
     - In `_execute_stage_roles` (`L459`): compute `requires_vision = role in _VISION_ROLES and run_config.get("verification_profile") == "gui" and live_vision_capable` so text-only runs always dispatch with `requires_vision=False`.
     - Include `live_vision_capable` and `adapted_vision_roles` in `run_configured_pipeline` return dict.
   - **Callers verified:** `platodoom/afk/control_plane.py:run_sandcastle_engine_turn` (`L910`), `platodoom/afk/polish_loop.py:482`.

5. **`platodoom/afk/control_plane.py`**
   - **`run_orchestrator_stage` (`L560-L654`) & `run_orchestrator_recovery_stage` (`L657-L754`):**
     - Check live Colab capability via `resolve_live_colab_capabilities(...)` when effective provider != `"agy"`.
     - When `live_vision_capable is False`: filter `visual-implementer` and `visual-tester` out of `eff_allowed_roles` passed to BOTH `ALLOWED_ROLES` prompt text AND `build_orchestrator_json_schema(allowed_roles=eff_allowed_roles, ...)` AND `build_orchestrator_recovery_json_schema(...)`.
     - Append a clear concise note to the orchestrator prompt explaining that the active live Colab endpoint is text-only (`vision: false`), so use coding implementers (e.g., `architecture-implementer`) + `e2e-validator` (text-compatible Playwright E2E) and omit `visual-implementer`/`visual-tester`.
     - Also defensively sanitize `run_config` if needed so `visual-implementer`/`visual-tester` cannot slip through.
   - **`run_exploratory_qa_turn` (`L757-L866`):**
     - Keep `capture_playwright_evidence(...)` running unchanged on `iface == "gui"` (keeps screenshots on disk and writes ARIA snapshots, interactive controls, console/network telemetry, and `ffmpeg` blank/frozen report).
     - Before calling `run_structured_control_plane_turn`, determine live vision capability:
       - If `iface == "gui"` and effective provider != `"agy"` and `live_vision_capable is False`:
         - Set `qa_requires_vision = False`, `qa_image_paths = []`, `vision_mode = "text_only_live_evidence"`, `pixel_inspection_performed = False`.
         - Append explicit **Text-Only Live-Evidence Mode** guidance to the prompt directing QA to inspect the structured JSON artifacts in `ev_dir` (`console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`) without reading PNG images.
       - Else if `iface == "gui"` and `len(image_paths) > 0`:
         - Keep `qa_requires_vision = True`, `qa_image_paths = image_paths`, `vision_mode = "native_vision"`, `pixel_inspection_performed = True`.
       - Else (`cli`): `qa_requires_vision = False`, `qa_image_paths = []`, `vision_mode = "not_applicable"`, `pixel_inspection_performed = False`.
     - Return `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `run_exploratory_qa_turn` output dict.
   - **Callers verified:** `platodoom/afk/coordinator.py:626,901`, `platodoom/afk/polish_loop.py:534,692`.

6. **`platodoom/afk/satisfaction_judge.py`**
   - Update `run_stage_c_satisfaction_judge` (`L221-L357`):
     - Resolve effective provider & live Colab capability (`resolve_live_colab_capabilities(...)`).
     - Determine `text_only_gui = (iface == "gui" and eff_provider != "agy" and live_vision_capable is False)`.
     - **When `text_only_gui` is True:**
       - Set `requires_vision = False` and `dispatch_image_paths = []` (`0` image payloads sent! Captured PNGs stay on disk in `ev_dir` for human inspection).
       - Filter image/video extensions (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.webm`) out of `EVIDENCE_FILES_LIST` passed to the prompt so the text-only model reads structured JSON/text files (`stage-a.json`, `stage-b.json`, `console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`, `round-diff.patch`).
       - Append explicit **Text-Only Live-Evidence Mode** instructions to the prompt explaining:
         - The live Colab model is text-only (`vision: false`, `pixel_inspection_performed: false`); DO NOT fail or return `INSUFFICIENT_EVIDENCE` solely because raw PNG pixels are not attached.
         - Judge all 6 universal dimensions and every hidden holdout honestly from Stage A + Stage B's structured live evidence (Playwright holdout `PASS`/`FAIL`, desktop & mobile ARIA snapshots, `interactive_controls`, console/pageerror/HTTP 4xx–5xx logs, `ffmpeg` blank/solid/frozen checks, broken `<img>` counts, `mobile_overflow_px`, and `round-diff.patch`).
         - Note transparently in `rationale_before_verdict` that pixel-level visual inspection was skipped (`pixel_inspection_performed: false`).
       - Set `vision_mode = "text_only_live_evidence"`, `pixel_inspection_performed = False`.
     - **When `iface == "gui"` and `not text_only_gui` and `len(image_paths) > 0`:**
       - Preserve full native multimodal inspection: `requires_vision = True`, `dispatch_image_paths = image_paths`, `vision_mode = "native_vision"`, `pixel_inspection_performed = True`.
     - **When `iface != "gui"` (or no images):**
       - `requires_vision = False`, `dispatch_image_paths = []`, `vision_mode = "not_applicable"`, `pixel_inspection_performed = False`.
     - Attach deterministic Python-verified fields onto `derived` verdict dict BEFORE writing `judge-verdict.json` (both normal path and Stage B incomplete-capture early-return path):
       - `derived["vision_mode"] = vision_mode`
       - `derived["pixel_inspection_performed"] = pixel_inspection_performed`
       - `derived["live_model"] = live_model` (from `res.get("live_model") or res.get("model_used") or cap.get("live_model")`)
       - `derived["live_gpu"] = live_gpu` (from `res.get("live_gpu") or cap.get("live_gpu")`)
       - Also mirror in `derived["derived"]` or keep top-level (top-level keys `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` directly match `§5.1 #3` & `§10 #6`!).
     - Return `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `run_stage_c_satisfaction_judge` return dict.
   - **Callers verified:** `platodoom/afk/polish_loop.py:573`.

7. **`platodoom/afk/polish_loop.py`**
   - Update `build_satisfaction_summary` (`L309-L336`):
     - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `verdict` (with sensible `None` defaults when absent on legacy verdicts).
   - **Callers verified:** `platodoom/afk/coordinator.py:948,975,1016-1024`, `platodoom/afk/git_stacking.py:746`.

8. **`platodoom/afk/git_stacking.py`**
   - Update `_build_pr_body` (`L741-L774`):
     - Read `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `satisfaction_summary`.
     - When `vision_mode == "text_only_live_evidence"` or `pixel_inspection_performed is False` (when explicitly set on a GUI/text-only review):
       - Emit a clear `### Visual Verification Mode` section including literal machine- and human-readable transparency:
         - `- **Vision Mode:** \`text_only_live_evidence\``
         - `- **Pixel Inspection Performed:** \`false\`` (`pixel_inspection_performed: false`)
         - `- **Live Model / GPU:** \`<live_model>\` (\`<live_gpu>\`)` (when present)
         - Explicit note that live Playwright E2E holdouts, desktop/mobile ARIA DOM snapshots, console/pageerror/network 4xx–5xx telemetry, `ffmpeg` blank/frozen frame checks, broken-image checks, and mobile layout-overflow checks passed, while pixel-level aesthetic review was skipped because the live Colab model is text-only (`vision: false`).
     - When `vision_mode == "native_vision"` and `pixel_inspection_performed is True`:
       - Emit concise `- **Vision Mode:** \`native_vision\` (\`pixel_inspection_performed: true\`)`.
   - **Callers verified:** `platodoom/afk/git_stacking.py:907` (`stack_verified_turn_and_update_pr`).

9. **`platodoom/afk/state.py`**
   - Update `record_shipped_judge_turn` (`L872-L950`):
     - Preserve optional fields on each shipped turn record in `afk-state.json`:
       - `"vision_mode"`: non-empty str or `None`
       - `"pixel_inspection_performed"`: `bool` if `isinstance(..., bool)` else `None`
       - `"live_model"`: non-empty str or `None`
       - `"live_gpu"`: non-empty str or `None`
   - **Callers verified:** `platodoom/afk/coordinator.py:1003`, `tests/test_fs026_part2_afk_factory_e2e.py:87`.

10. **`platodoom/afk/coordinator.py`**
    - Update `execute_turn_for_signal`:
      - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `polish_res["satisfaction_summary"]` into:
        1. `turn_result` (top-level convenience fields alongside `turn_result["satisfaction_summary"]`),
        2. `record_shipped_judge_turn(...)` call (`L1003-L1019`) — also fix `total_rounds` reading `polish_res["satisfaction_summary"].get("total_rounds_run")` (was `.get("rounds_executed")`),
        3. Ship notice sent to `_notify_telegram_optional(...)` (`L1021-L1028`): append transparent text-only disclosure (e.g., `"\nVision: text_only_live_evidence (pixel_inspection_performed=false)"` + model/GPU) when shipped in `text_only_live_evidence` mode!
      - In `_extract_provider_outage_metadata` (`L397`): do NOT treat `cur.is_vision_mismatch` as a provider outage cooldown (a direct low-level image-dispatch guard breach is a capability mismatch, not a Colab server outage/disconnect!).
    - Also in `exploratory-qa` branch (`L626-L654`): propagate `vision_mode` and `pixel_inspection_performed` on `turn_result["qa_result"]`.

11. **Existing & New Test Suites (`tests/`)**
    - **SUPERSEDED CONTRACT ALERT — `tests/test_fs026_part2_afk_factory_e2e.py` (`L1207-L1223`):**
      - Lines 1215–1222 currently assert the **old FS-026 behavior**: `resolve_role_dispatch_target(role="satisfaction-judge", settings=strict_settings, requires_vision=True)` raises `COLAB_VISION_MISMATCH`, and `hybrid_settings` routes to `provider="agy", routed_from="platodoom-colab"`.
      - **FS-044 `§5.1 #2` & `§10 #6` explicitly supersede this:** BOTH `platodoom-colab` AND `hybrid` MUST stay on `platodoom-colab` in text-only live-evidence mode (`enable_vision=False`, `0` AGY calls, `0` `COLAB_VISION_MISMATCH` halts on dispatch), while `COLAB_VISION_MISMATCH` is asserted on **direct low-level image dispatch** (`run_colab_turn(..., enable_vision=True, image_paths=[png])` against a live `vision: false` endpoint).
      - Stage 3 implementer MUST update `tests/test_fs026_part2_afk_factory_e2e.py:1207-1223` to align with FS-044 `§5.1` while keeping all other Group 6 assertions intact!
    - **New Comprehensive Live-Runtime Test Suite:** `tests/test_fs044_part4_live_vision_text_only_gui.py` verifying EVERY item in `§10 #6`, `§8` row 7, and `§9` row 8 against a real loopback HTTP server serving `qwen4-obliteratus-35b` (catalog-vision-capable alias!) with live `"vision": false, "input_modalities": ["text"]` AND toggling to `"vision": true, "input_modalities": ["text", "image"]`:
      1. Live `/v1/models` & `/health` override static catalog (`qwen4-obliteratus-35b` → `live_vision_capable=False`); `collect_live_colab_status_summary` reports `vision_capable=False`; cached `EndpointContext` incurs `0` extra network roundtrips (`<= 2.0s` budget).
      2. Full GUI turn (`run_orchestrator_stage` + `run_configured_pipeline` + Stage B live capture + `run_stage_c_satisfaction_judge` + `run_exploratory_qa_turn` + `stack_verified_turn_and_update_pr` + `execute_turn_for_signal`) on `vision: false` completes and ships cleanly in BOTH `platodoom-colab` (with `queue`/`fail-fast`/`fallback-agy`) AND `hybrid` modes with **`0` image payloads sent**, **`0` AGY calls**, **`0` `COLAB_VISION_MISMATCH` halts**, inner-loop role adaptation (`visual-implementer`/`visual-tester` omitted, `architecture-implementer` + `e2e-validator` run), screenshots retained on disk, and explicit `vision_mode: "text_only_live_evidence"` + `pixel_inspection_performed: false` persisted in `judge-verdict.json`, `afk-state.json`, PR body, and ship notice.
      3. Same live endpoint reporting `"vision": true, "input_modalities": ["text", "image"]` preserves native Colab multimodal screenshot inspection (`image_url` payloads received on Colab, `vision_mode: "native_vision"`, `pixel_inspection_performed: true`, still `0` AGY fallbacks).
      4. Direct low-level image dispatch (`run_colab_turn(..., enable_vision=True, image_paths=[png])` and `_run_colab_via_http`) against a live `vision: false` endpoint fails fast locally with `COLAB_VISION_MISMATCH` and `0` `/chat/completions` POST requests received by the server (`0` image bytes transmitted over the wire).
      5. Pure `"agy"` mode continues to incur `0` Colab probes (`0 ms`) and `collect_live_colab_status_summary` returns `None`.

