# Implementation Blueprint (Auto-Bridged Stage 2 for FS-044 Part 3 Run `20261228T022822-988-3dj0`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_044.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T022822-988-3dj0/refined-specification.md`, `wayfinder/20261228T022822-988-3dj0/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T022822-988-3dj0/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Design & Execution DAG — FS-044 Part 3 of 6

**Run ID:** `20261228T022822-988-3dj0`  
**Branch:** `agent/architecture-planner-20261228T022822-988-3dj0`  
**Role:** `architecture-planner` (Sole Stage 2 Planner — Unified Part 3 Architecture & Execution Plan)  
**Stage 3 Owner:** `architecture-implementer` (Single-Owner Stage 3 — Zero Worktree Merge Collisions)  
**Authoritative References:**
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T022822-988-3dj0/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T022822-988-3dj0/wayfinder/20261228T022822-988-3dj0/refined-specification.md) (FS-044 Part 3 Mandatory Contracts: `§1 [ERR-04, ERR-05]`, `§1.3 [P-04, P-05]`, `§4.1`, `§4.2 #1–#2`, `§4.3`, `§6`, `§8 rows 4–5`, `§9 rows 1, 6, 7, 9, 10`, `§10 #4, #5a, #7`)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261228T022822-988-3dj0/wayfinder/20261228T022822-988-3dj0/codebase-map.md)

---

## 1. Executive Architecture Summary & Scope Boundary

FS-044 Part 3 resolves two verified production failure cascades (**ERR-04** and **ERR-05**) across the **AFK Software Factory (`platodoom/afk/*`)** and **Outer-Loop / Standalone RSI (`platodoom/rsi/*`)** without duplicating storage, adding shadow loops, or touching any deferred Part 1/2/4/5/6 surfaces:

1. **Single Authoritative Provider Outage & Circuit-Breaker State (`~/.platodoom/rsi/state/quota-queue.json`):** Extends `provider_cooldowns` in `platodoom/rsi/state.py` to serve as the single POSIX-locked (`0o600`) truth for both AFK Factory and Outer-Loop/Standalone RSI, persisting provider-scoped outage metadata, bounded exponential backoff (`300s -> 600s -> 1200s -> 1800s`), atomic single-alert Telegram claiming (`telegram_notified_at`), waiting repo lists, and terminal cold-boot circuit-breaker state.
2. **Hard Zero-Churn Cooldown Enforcement Across Every Loop:** Enforces provider-scoped gating (`in_cooldown` OR `circuit_breaker_tripped`) non-destructively at `EventQueue.pop_next` (`can_dispatch`), `appliance.py` (`run_catch_up_sync` + consumer loop), `coordinator.py` (top-of-`execute_turn_for_signal` BEFORE `run_dir` creation + `run_afk_cycle`), `outer_loop_hook.py` (`drain_due_quota_queue`), and `rsi/afk.py` (`run_afk_cycle`). Guarantees **`0` new `~/.platodoom/afk/runs/*` dirs, `0` worktrees, `0` cold boots, `0` duplicate Telegram alerts, and `0` fake `quota-queue.json` attempt increments** while a provider is cooled down or circuit-broken.
3. **Terminal Cold-Boot Circuit Breaker with Zero `llm_runner.py` Edits:** Introduces `TerminalColdBootError(EndpointUnreachableError)` in `platodoom/rsi/omp_runner.py` and integrates Part 1's canonical `ColabColdBootError` / `classify_colab_cold_boot_error()` from `scripts/provision_colab_serving.py`. Because `platodoom/afk/llm_runner.py:run_colab_turn` already catches `EndpointUnreachableError` and preserves `__cause__`, terminal faults (`COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`) trip the circuit breaker immediately and flow cleanly into `coordinator.py`, `improve.py`, and `score.py` with **zero edits to `platodoom/afk/llm_runner.py`** (strictly preserving Part 4 deferral).
4. **Fast Passive Warm-Reconnect Wakeup (`<= 1.5 s` Probe, `<= 15 s` Recovery SLA) & Stale-Endpoint Eviction:** Adds a bounded passive HTTP probe `probe_warm_colab_recovery()` (`<= 1.5 s`, `0` cold boots, `0` worktrees, `0` network I/O in pure `"agy"`) polled every `3.0 s` (configurable via `PLATODOOM_AFK_WARM_PROBE_INTERVAL_SEC`) during an active `platodoom-colab` outage. On detection of a healthy warm endpoint, atomically evicts stale cached managers (`release_shared_colab_endpoint_managers()`), clears cooldown + circuit breaker, resets `consecutive_failures = 0`, emits strictly **`1`** concise recovery Telegram alert, and wakes queued work immediately without waiting out a 30-minute backoff.
5. **At-Most-One Consolidated Provider-Scoped Telegram Alert & Full Operator Control Plane:** Deduplicates outage notifications across `1..N` enrolled repos via atomic `claim_provider_outage_telegram_alert()`, includes all waiting repos, Part-2 preserved recovery branches (`afk-saved/<turn_id>` + SHA), and actionable commands (`/resume`, `/provider set hybrid`, `/provider set agy`). Surfaces active outage/cooldown/circuit-breaker telemetry in Telegram `/status`, CLI `platodoom afk status [--json]`, and wires `/resume` + `/provider set hybrid|agy` (both Telegram & CLI) to clear/bypass blocks and resume queued work.
6. **Outer-Loop RSI Outage Deduplication & Bounded Quota-Queue Hygiene:** Deduplicates consecutive identical infrastructure outages in `unreviewed-failures.json` (`<= 1` record per outage fingerprint/episode), excludes pure zero-transcript infrastructure outages from incrementing `unreviewed_turn_failure_count` or spawning empty-transcript LLM self-improvement agents (with defense-in-depth filtering in `rsi/improve.py`), and caps deferred `quota-queue.json` items at `<= 5` real post-cooldown attempts (`status = "expired"` at ceiling, `0` attempt increments during cooldown).

### 1.1 Strict Scope & Read-Only Boundary Verification

| Category | Exact Paths | Governance |
|---|---|---|
| **In-Scope Production Edits (14 files)** | `platodoom/rsi/state.py`, `platodoom/rsi/omp_runner.py`, `platodoom/rsi/improve.py`, `platodoom/rsi/score.py`, `platodoom/rsi/afk.py`, `platodoom/afk/provider_status.py`, `platodoom/afk/event_queue.py`, `platodoom/afk/telegram.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/appliance.py`, `platodoom/afk/telegram_commands.py`, `platodoom/afk/human_questions.py`, `platodoom/afk/cli.py`, `platodoom/afk/outer_loop_hook.py` | Owned exclusively by `architecture-implementer`. Note: `event_queue.py` (non-destructive `can_dispatch` predicate) and `human_questions.py` (authoritative Telegram `/status` renderer `format_telegram_status_reply`) are direct Part 3 integration surfaces confirmed by `codebase-map.md`. |
| **In-Scope Test Suite (1 new + 5 regression)** | **New:** `tests/test_fs044_part3_outage_cooldown_telegram_rsi.py`<br>**Regression:** `tests/test_fs044_part2_worktree_shim_preservation.py`, `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `tests/test_fs026_part1_afk_foundation.py`, `tests/test_fs026_part2_afk_factory_e2e.py`, `tests/test_rsi_pipeline_and_cli.py` | Must run real isolated temp homes + real loopback HTTP servers (Telegram Bot API + Colab `/health` & `/v1/models`) and pass 100%. |
| **Read-Only Prerequisites (DO NOT MODIFY)** | `scripts/provision_colab_serving.py` (`ColabColdBootError`, `TERMINAL_COLD_BOOT_ERROR_CODES`, `classify_colab_cold_boot_error`, `discover_warm_colab_endpoints`), `curation/api_client.py` (`normalize_colab_endpoint_url`, `probe_colab_qwen_endpoint`, `resolve_serving_bearer_token`), `platodoom/afk/llm_runner.py` (`PlatodoomRunnerError`, `get_shared_colab_endpoint_manager`, `release_shared_colab_endpoint_managers`), `platodoom/afk/git_stacking.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/state.py` | Reused directly; zero edits permitted. |
| **Strictly Deferred Out-of-Scope (DO NOT TOUCH)** | `platodoom/afk/llm_runner.py` (vision gating — Part 4), `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/control_plane.py`, `curation/colab_server.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*.mts`, `.sandcastle/*.md` | Strictly untouched in Part 3. |

### 1.2 First-Principles Architectural Findings Resolved in This Design

Inspecting the live source code revealed **four subtle root-cause hazards** beyond surface symptoms; this architecture eliminates all four at the source:

1. **Stale Shared `ColabEndpointManager._endpoint` Across Outage → Warm Reconnect (`llm_runner.py` + `omp_runner.py`):**
   - `_SHARED_ENDPOINT_MANAGERS` caches long-lived `ColabEndpointManager` instances whose `self._endpoint` caches the dead tunnel URL (`https://old-tunnel...`). When a new Colab notebook reconnects at a new URL, calling `mgr.acquire()` would immediately return the stale dead `EndpointContext` without re-discovering the new warm session.
   - **Root-Cause Fix (0 edits to `llm_runner.py`):** Add `ColabEndpointManager.invalidate()` in `omp_runner.py` AND invoke the already-exported `release_shared_colab_endpoint_managers()` on every `platodoom-colab` outage transition, warm-reconnect recovery, `/resume`, and `/provider set` switch.
2. **Double-Incrementing `consecutive_failures` Across `omp_runner.py -> coordinator.py` and `improve.py/score.py -> outer_loop_hook.py`:**
   - If `omp_runner.acquire()` persists `record_provider_cooldown(..., terminal_cold_boot=True)` AND `coordinator.py` catches `PlatodoomRunnerError` and calls `record_provider_cooldown(...)` again, a single failure would bump `consecutive_failures` from `1 -> 2` (`600s` instead of `300s`).
   - **Root-Cause Fix:** Attach `recorded_in_state: bool = True` to `TerminalColdBootError` (and `"cooldown_recorded": True` to `endpoint_paused` in `improve.py`/`score.py`) and add `increment_failure: bool = True` to `record_provider_cooldown(...)`. Downstream callers pass `increment_failure=not already_recorded` so `waiting_repos` is persisted atomically with exact `1`-per-failure backoff progression.
3. **Silent Loss of Recovery Telegram Alert If `omp_runner.acquire()` Clears `telegram_notified_at` Before `coordinator.py` Sees It:**
   - If a guarded post-backoff turn succeeds on Colab and `omp_runner.acquire()` silently cleared `telegram_notified_at` first, `coordinator.py` would miss emitting the `1` recovery Telegram notice.
   - **Root-Cause Fix:** `coordinator.py` runs `_maybe_recover_warm_colab_and_notify()` BEFORE turn dispatch whenever `outage_active` is True (capturing `was_notified_before_turn`), and emits strictly `1` recovery message if the warm probe succeeds OR if a guarded post-backoff turn succeeds without prior recovery notice.
4. **Pre-Existing Bug in `coordinator.py:run_afk_cycle` (`L1122`) + Ungated `eq.pop_next()` (`L1060`) + Legacy `attempts: 17+` Sanitization:**
   - `select_next_work_candidate()` returns `{"candidate": ...}`, while `coordinator.py:L1122` erroneously read `pick.get("signal")`. Fix to `pick.get("candidate") or pick.get("signal")`.
   - `run_afk_cycle` called `eq.pop_next()` without `repos`, `afk_state`, `target_repo_id`, or `can_dispatch`, allowing cooled-down items to pop and vanish. Pass full context + `can_dispatch` and requeue on `status == "queued"`.
   - `_normalize_quota_queue()` automatically transitions any pre-existing on-disk item with `attempts >= max_attempts` (such as live production's `attempts: 17`) to `status = "expired"` on load.

---

## 2. End-to-End System Architecture & Dataflow

### 2.1 High-Level Control Plane & Dataflow Diagram

```mermaid
flowchart TD
    subgraph Producers["Work & Operator Producers"]
        TG_IN["Telegram Owner Commands\n(/status, /resume, /provider set, tasks)"]
        CATCHUP["run_catch_up_sync()\n(Cooldown-Filtered Repos)"]
        WATCH["LocalWatchers / Webhooks / Chores"]
        CLI_CMD["CLI: platodoom afk status|provider|on|run-once|drain"]
    end

    subgraph SSOT["Authoritative Persistent State (POSIX flock + RLock, 0o600)"]
        QQ["~/.platodoom/rsi/state/quota-queue.json\n• provider_cooldowns (outage, backoff, circuit breaker, telegram_notified_at, waiting_repos)\n• pending_items (bounded attempts <= 5, status=pending|deferred_waiting_for_provider|expired)"]
        UF["~/.platodoom/rsi/state/unreviewed-failures.json\n• entries (scored FAIL)\n• turn_failure_events (deduped outage_fingerprint, is_infra_outage, has_transcripts)"]
        EQ["~/.platodoom/afk/state/event-queue.json\n(Non-Destructive Priority Queue)"]
        AFKS["~/.platodoom/afk/state/afk-state.json\n(factory_paused, preserved_work_by_repo)"]
    end

    subgraph Daemon["AFK Appliance & Coordinator Runtime"]
        POLLER["Passive Warm-Reconnect Poller\nprobe_warm_colab_recovery() <= 1.5s\n(Every 3s during outage; 0 cold boots, 0 run dirs)"]
        GATE["Provider Dispatch Gate\nis_repo_blocked_by_provider_outage()\n(can_dispatch + top-of-turn guard)"]
        COORD["coordinator.py:execute_turn_for_signal()\n• Pre-run_dir cooldown check\n• Part-2 work preservation on outage\n• Atomic 1-alert Telegram claim"]
        RSI_HOOK["outer_loop_hook.py\n• drain_due_quota_queue() (0 churn in cooldown)\n• evaluate_and_maybe_run_improve() (0 empty-transcript runs)"]
    end

    subgraph Endpoint["Colab Endpoint & RSI Execution"]
        OMP["omp_runner.py:ColabEndpointManager.acquire()\n1. Warm reuse first (clears stale outage)\n2. Cold-boot circuit-breaker gate (0 Selenium spawns if open)\n3. Classify ColabColdBootError -> TerminalColdBootError"]
        IMP_SC["rsi/improve.py & rsi/score.py & rsi/afk.py\n• Empty-transcript outage filter\n• Shared cooldown & circuit-breaker persistence"]
    end

    subgraph External["Live External Surfaces"]
        COLAB["Live Colab Serving Endpoint\n(/health, /v1/models, /v1/chat/completions)"]
        TG_OUT["Telegram Bot API\n(At most 1 Outage Alert + 1 Recovery Alert)"]
    end

    TG_IN -->|"mutate settings/repos\n/resume resets CB\n/provider clears block"| QQ
    TG_IN --> EQ
    CATCHUP -->|"skip blocked repos"| EQ
    WATCH --> EQ

    EQ -->|"pop_next(can_dispatch)"| GATE
    QQ -->|"read cooldown / CB"| GATE
    QQ -->|"read cooldown / CB"| CATCHUP
    QQ -->|"read cooldown / CB"| RSI_HOOK
    GATE -->|"unblocked only"| COORD

    COORD --> OMP
    OMP -->|"warm probe / inference"| COLAB
    OMP -->|"TerminalColdBootError\n(trip CB)"| QQ
    COORD -->|"record backoff + waiting_repos\nclaim_provider_outage_telegram_alert"| QQ
    COORD -->|"1 deduplicated infra record"| UF
    COORD -->|"strictly 1 consolidated alert"| TG_OUT

    POLLER -->|"passive GET /v1/models & /health <= 1.5s"| COLAB
    POLLER -->|"online -> release_shared_managers()\nclear_provider_cooldown()"| QQ
    POLLER -->|"strictly 1 recovery alert"| TG_OUT
    POLLER -->|"notify_wake() + catch-up"| EQ

    RSI_HOOK --> IMP_SC
    IMP_SC --> OMP
    UF -->|"actionable only\n(excludes pure 0-transcript outages)"| RSI_HOOK
    CLI_CMD --> QQ
    CLI_CMD --> UF
    CLI_CMD --> AFKS
```

### 2.2 Provider Outage & Circuit-Breaker State Machine

```mermaid
stateDiagram-v2
    [*] --> HEALTHY

    HEALTHY --> COOLDOWN_ACTIVE: Transient outage / COLAB_UNAVAILABLE\n• consecutive_failures = 1\n• next_retry_at = now + 300s (5m)\n• claim_telegram -> send 1 consolidated alert\n• release_shared_colab_endpoint_managers()

    HEALTHY --> CIRCUIT_OPEN: Terminal cold-boot fault\n(COLAB_SESSION_LIMIT | COLAB_VLLM_INCOMPATIBLE | COLAB_AUTH_EXPIRED)\n• circuit_breaker_tripped = True\n• consecutive_failures = 1, next_retry_at = now + 300s\n• claim_telegram -> send 1 consolidated alert\n• 0 further Selenium launches

    COOLDOWN_ACTIVE --> COOLDOWN_ACTIVE: Loop ticks while now < next_retry_at\n• 0 run dirs, 0 worktrees, 0 cold boots\n• 0 duplicate Telegram alerts\n• 0 quota-queue attempt increments

    COOLDOWN_ACTIVE --> GUARDED_PROBE: now >= next_retry_at (circuit closed)

    GUARDED_PROBE --> COOLDOWN_ACTIVE: Guarded retry fails (transient)\n• consecutive_failures += 1\n• backoff: 5m -> 10m -> 20m -> 30m cap\n• telegram_notified_at already set -> 0 alerts

    GUARDED_PROBE --> CIRCUIT_OPEN: Guarded retry hits terminal cold-boot\n• circuit_breaker_tripped = True\n• 0 duplicate Telegram alerts if already notified

    GUARDED_PROBE --> HEALTHY: Guarded retry succeeds\n• clear_provider_cooldown()\n• consecutive_failures = 0\n• send 1 recovery Telegram alert

    COOLDOWN_ACTIVE --> HEALTHY: Passive warm probe <= 1.5s detects live Colab\n• release_shared_colab_endpoint_managers()\n• clear_provider_cooldown()\n• consecutive_failures = 0\n• send 1 recovery Telegram alert + wake EventQueue

    CIRCUIT_OPEN --> HEALTHY: Passive warm probe detects live Colab\n• clear_provider_cooldown(clear_circuit_breaker=True)\n• send 1 recovery Telegram alert + wake EventQueue

    CIRCUIT_OPEN --> HEALTHY: Operator /resume or /provider set hybrid|agy\n• reset_cold_boot_circuit_breaker(clear_cooldown=True)\n• notify_wake() + confirmation reply

    COOLDOWN_ACTIVE --> HEALTHY: Operator /resume or /provider set hybrid|agy\n• clear_provider_cooldown() + notify_wake()
```

### 2.3 Multi-Repo & Per-Repo Provider Isolation Semantics

Provider cooldowns are **strictly provider-scoped** (`"platodoom-colab"` vs `"agy-gemini"`), never per-repo:

| Effective Repo Provider Mode | `failover_policy` | Blocked by `platodoom-colab` Outage/CB? | Blocked by `agy-gemini` Cooldown? | Waiting Repos List Inclusion |
|---|---|---|---|---|
| `platodoom-colab` | `queue` or `fail-fast` | **YES** (`in_cooldown` OR `circuit_breaker_tripped`) | No | Included in `platodoom-colab` `waiting_repos` |
| `platodoom-colab` | `fallback-agy` | Only if **both** `platodoom-colab` AND `agy-gemini` are blocked | Only if `platodoom-colab` is also blocked | Not blocked while AGY healthy |
| `hybrid` | any | **NO** (control-plane / eligible stages run on AGY; `/provider set hybrid` explicitly bypasses/clears Colab outage block) | **YES** (`agy-gemini` `in_cooldown`) | Included in `agy-gemini` `waiting_repos` |
| `agy` | any | **NO** (`0` Colab probes, `0` Colab checks) | **YES** (`agy-gemini` `in_cooldown`) | Included in `agy-gemini` `waiting_repos` |
| any (`mode == "paused"`) | any | Skipped as paused | Skipped as paused | Excluded from `waiting_repos` |

---

## 3. Authoritative Storage Schemas & Atomic State Contracts

### 3.1 `~/.platodoom/rsi/state/quota-queue.json` (Owned by `platodoom/rsi/state.py`)

Lock: `~/.platodoom/rsi/state/.quota-queue.lock` (`fcntl.flock(LOCK_EX)` + in-process `_STATE_RLOCK`, `0o600` atomic write + `fsync_dir=True`).

#### `provider_cooldowns[provider_key]` Record Schema
```json
{
  "provider": "platodoom-colab",
  "outage_active": true,
  "reason": "COLAB_SESSION_LIMIT",
  "reason_code": "COLAB_SESSION_LIMIT",
  "reason_detail": "Too many sessions. Terminate an existing session to continue.",
  "first_failed_at": "2026-12-27T21:00:00.000Z",
  "last_failed_at": "2026-12-27T21:00:00.000Z",
  "recorded_at": "2026-12-27T21:00:00.000Z",
  "recovered_at": null,
  "consecutive_failures": 1,
  "next_retry_at": "2026-12-27T21:05:00.000Z",
  "reset_at_iso": "2026-12-27T21:05:00.000Z",
  "telegram_notified_at": "2026-12-27T21:00:00.250Z",
  "circuit_breaker_tripped": true,
  "cold_boot_circuit_open": true,
  "cold_boot_circuit_reason_code": "COLAB_SESSION_LIMIT",
  "cold_boot_circuit_reason": "Too many sessions. Terminate an existing session to continue.",
  "cold_boot_circuit_opened_at": "2026-12-27T21:00:00.000Z",
  "waiting_repos": ["demo-app", "demo-app2"]
}
```
- **Synchronized Aliases:** `next_retry_at == reset_at_iso`, `circuit_breaker_tripped == cold_boot_circuit_open`, and `reason == reason_code` (fallback to `"rate_limited"` for legacy records).
- **Backoff Schedule Constant:** `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC = (300.0, 600.0, 1200.0, 1800.0)` (`5m -> 10m -> 20m -> 30m` hard cap).
- **Recovery Reset Contract:** `clear_provider_cooldown()` sets `outage_active = False`, `consecutive_failures = 0`, `next_retry_at = None`, `reset_at_iso = None`, `telegram_notified_at = None`, `waiting_repos = []`, `recovered_at = now_iso`, and (when `clear_circuit_breaker=True`) `circuit_breaker_tripped = False`, `cold_boot_circuit_open = False`, `cold_boot_circuit_reason_code = None`, `cold_boot_circuit_reason = None`, `cold_boot_circuit_opened_at = None`.

#### `pending_items[]` Item Schema (`MAX_QUOTA_QUEUE_ATTEMPTS = 5`)
```json
{
  "id": "qq-de6de062fcbb07",
  "kind": "improve",
  "provider": "platodoom-colab",
  "run_id": "imp-20261227T215506-131-f654",
  "turn_id": "20261227T215506-131-f654",
  "manifest_path": null,
  "reasons": ["unreviewed_turn_failures=1"],
  "status": "deferred_waiting_for_provider",
  "enqueued_at": "2026-12-27T21:55:06.000Z",
  "not_before_iso": "2026-12-27T22:00:06.000Z",
  "attempts": 0,
  "max_attempts": 5,
  "last_attempt_at": null,
  "last_error": null,
  "expired_at": null
}
```
- **Lifecycle Status Values:** `"pending"` | `"deferred_waiting_for_provider"` | `"expired"`.
- **Attempt Accounting Invariant:**
  - Enqueuing during an active cooldown (pre-execution deferral): `increment_attempt=False` -> `attempts` initializes to `0` (and stays unchanged on repeated deferral!).
  - Real post-cooldown execution failure (`record_quota_work_attempt_failure` or `enqueue_quota_work(..., increment_attempt=True)`): increments `attempts` by `1`, sets `last_attempt_at = now_iso`, advances `not_before_iso` via `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC`, and when `attempts >= max_attempts` (`<= 5`), sets `status = "expired"` and `expired_at = now_iso`.
  - `_normalize_quota_queue()` automatically marks any legacy item already on disk with `attempts >= max_attempts` as `status = "expired"`.

### 3.2 `~/.platodoom/rsi/state/unreviewed-failures.json` (Owned by `platodoom/rsi/state.py`)

Lock: `~/.platodoom/rsi/state/.unreviewed-failures.lock` (`0o600` atomic write).

#### Upgraded `turn_failure_events[]` Record Schema
```json
{
  "event_id": "tfe-20261227T210000-001-abcd",
  "turn_id": "20261227T210000-001-abcd",
  "latest_turn_id": "20261227T210500-002-efgh",
  "repo_id": "demo-app",
  "signal_id": "human-spec:demo-app:specs/001.md@a1b2c3",
  "failure_category": "queued",
  "error_code": "COLAB_SESSION_LIMIT",
  "summary": "Too many sessions. Terminate an existing session to continue.",
  "session_ids": [],
  "judge_verdict_path": null,
  "is_infra_outage": true,
  "has_transcripts": false,
  "outage_fingerprint": "outage:COLAB_SESSION_LIMIT:9f4a21c8e3d10b72",
  "outage_episode_id": "2026-12-27T21:00:00.000Z",
  "occurrence_count": 14,
  "recorded_at": "2026-12-27T21:00:00.100Z",
  "first_seen_at": "2026-12-27T21:00:00.100Z",
  "last_seen_at": "2026-12-27T21:06:12.400Z",
  "reviewed": false,
  "reviewed_run_id": null,
  "reviewed_at": null
}
```
- **Deduplication Rule:** When `is_infra_outage == True`, `record_turn_failure_event` checks existing **unreviewed** `turn_failure_events` for the same `outage_fingerprint` (and matching `outage_episode_id` if both are present). On match: increments `occurrence_count`, updates `last_seen_at` and `latest_turn_id`, and returns `{"recorded": False, "deduplicated": True, "event_id": existing["event_id"], "occurrence_count": existing["occurrence_count"], "doc": doc}`.
- **Trigger Isolation Rule:** `get_unreviewed_failure_stats()` partitions unreviewed `turn_failure_events` via `classify_turn_failure_infra(ev)` (handling legacy records lacking `is_infra_outage` too!):
  - Actionable failures (`not is_pure_outage_no_transcript`) -> `unreviewed_turn_failure_count` / `unreviewed_turn_failure_events`.
  - Pure zero-transcript infrastructure outages (`is_infra_outage and not has_transcripts`) -> `unreviewed_infra_outage_count` / `unreviewed_infra_outage_events`.

---

## 4. Discrete Module & Function Design Specifications

Every function below integrates directly into its existing module with zero shadow files and strict backward compatibility for all existing callers and tests.

### Module 1: `platodoom/rsi/state.py`
**Ownership:** Single authoritative outage/cooldown/circuit-breaker store, deduplicated outage failure ledger, and bounded deferred quota queue.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| Constants | `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC: Tuple[float, ...] = (300.0, 600.0, 1200.0, 1800.0)`<br>`MAX_QUOTA_QUEUE_ATTEMPTS: int = 5`<br>`TERMINAL_COLD_BOOT_CODES: FrozenSet[str] = frozenset({"COLAB_SESSION_LIMIT", "COLAB_VLLM_INCOMPATIBLE", "COLAB_AUTH_EXPIRED"})`<br>`INFRA_OUTAGE_ERROR_CODES: FrozenSet[str] = frozenset({"COLAB_UNAVAILABLE", "COLAB_SESSION_LIMIT", "COLAB_VLLM_INCOMPATIBLE", "COLAB_AUTH_EXPIRED", "COLAB_RATE_LIMIT", "COLAB_ENDPOINT_DROPPED", "COLAB_RUNTIME_OUTAGE", "COLAB_PROVISIONING_ERROR", "AGY_QUOTA_EXHAUSTED", "PROVIDER_COOLDOWN"})` |
| `compute_provider_outage_backoff_sec` | `(consecutive_failures: int) -> float` — Returns `300.0` (#1), `600.0` (#2), `1200.0` (#3), `1800.0` (#4+). |
| `classify_turn_failure_infra` | `(event: Mapping[str, Any]) -> Dict[str, Any]` — Returns `{"is_infra_outage": bool, "error_code": Optional[str], "has_transcripts": bool, "is_pure_outage_no_transcript": bool, "outage_fingerprint": Optional[str]}`. Uses `INFRA_OUTAGE_ERROR_CODES`, `classify_colab_cold_boot_error` (lazy import with pure-stdlib fallback), and outage text markers (`"too many sessions"`, `"terminate an existing session"`, `"colab_unavailable"`, `"endpoint unreachable"`, `"tunnel dropped"`, `"connection refused"`, `"bad gateway"`, `"502"`, `"503"`, `"504"`). `has_transcripts` is True iff non-empty `session_ids`, `agent_conversation_ids`, `transcript_paths`, or `filtered_path`. |
| `compute_outage_failure_fingerprint` | `(failure_category: str, error_code: Optional[str], summary: str) -> str` — Strips timestamps, run/turn IDs, URLs (`http(s)://...`), filesystem paths, hex IDs, PIDs, and port numbers; returns `f"outage:{norm_code}:{sha256[:16]}"`. |
| `record_turn_failure_event` *(extended)* | `(event: Mapping[str, Any], paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Stamps `is_infra_outage`, `has_transcripts`, `outage_fingerprint`, `occurrence_count`; deduplicates matching unreviewed `outage_fingerprint` (`recorded=False, deduplicated=True, occurrence_count=N`). |
| `get_unreviewed_failure_stats` *(extended)* | `(now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Preserves all existing return keys; filters `unreviewed_turn_failure_count` / `unreviewed_turn_failure_events` to exclude pure zero-transcript infrastructure outages; adds `unreviewed_infra_outage_count` and `unreviewed_infra_outage_events`. |
| `record_provider_cooldown` *(extended)* | `(provider_key: str, *, reset_at_iso: Optional[str] = None, cooldown_sec: Optional[float] = None, reason: str = "rate_limited", reason_code: Optional[str] = None, reason_detail: Optional[str] = None, terminal_cold_boot: bool = False, waiting_repos: Optional[Sequence[str]] = None, increment_failure: bool = True, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Atomically creates/updates `provider_cooldowns[provider_key]`. Applies `compute_provider_outage_backoff_sec(consecutive_failures)` whenever `reset_at_iso is None and cooldown_sec is None`. Preserves `first_failed_at` & `telegram_notified_at` across an active outage. Sets `circuit_breaker_tripped = cold_boot_circuit_open = True` if `terminal_cold_boot` or `reason_code in TERMINAL_COLD_BOOT_CODES`. |
| `is_provider_in_cooldown` *(extended)* | `(provider_key: str, *, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Returns existing keys (`in_cooldown`, `reset_at_iso`, `wait_sec`, `reason`) plus `provider`, `blocked` (`in_cooldown or circuit_breaker_tripped`), `outage_active`, `reason_code`, `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `telegram_notified_at`, `circuit_breaker_tripped`, `cold_boot_circuit_open`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at`, `waiting_repos`. |
| `get_all_provider_outages` *(new)* | `(*, only_active: bool = True, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Dict[str, Any]]` — Returns normalized cooldown/outage dicts per provider (only active/cooldown/circuit-open when `only_active=True`). |
| `is_cold_boot_circuit_open` *(new)* | `(provider_key: str = "platodoom-colab", *, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Returns `{"open": bool, "provider": str, "reason_code": Optional[str], "reason": Optional[str], "opened_at": Optional[str]}`. |
| `claim_provider_outage_telegram_alert` *(new)* | `(provider_key: str, *, waiting_repos: Optional[Sequence[str]] = None, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Atomic check-and-stamp of `telegram_notified_at` under `_state_file_mutex`. Returns `{"should_notify": bool, "notified_at": str, "outage": dict}`. Guarantees at most 1 Telegram outage alert across concurrent threads/processes and `1..N` repos. |
| `clear_provider_cooldown` *(new)* | `(provider_key: str, *, clear_circuit_breaker: bool = True, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Atomically clears `outage_active`, resets `consecutive_failures = 0`, clears `next_retry_at`/`reset_at_iso`/`telegram_notified_at`/`waiting_repos` and circuit-breaker fields, stamps `recovered_at`, and returns `{"cleared": bool, "was_outage_active": bool, "was_telegram_notified": bool, "previous": Optional[dict]}`. |
| `reset_cold_boot_circuit_breaker` *(new)* | `(provider_key: str = "platodoom-colab", *, clear_cooldown: bool = True, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Atomically resets cold-boot circuit breaker (and clears cooldown when `clear_cooldown=True`), returning `{"was_open": bool, "cleared_cooldown": bool, "previous": Optional[dict]}`. |
| `enqueue_quota_work` *(extended)* | `(item: Mapping[str, Any], *, increment_attempt: bool = False, max_attempts: int = MAX_QUOTA_QUEUE_ATTEMPTS, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Persists `provider`, `status`, `max_attempts` (`<= 5`), `attempts` (`0` on initial cooldown deferral when `increment_attempt=False`). Increments `attempts` ONLY when `increment_attempt=True`; applies exponential backoff and expires at `attempts >= max_attempts`. |
| `record_quota_work_attempt_failure` *(new)* | `(item_id: str, *, reason: Optional[str] = None, not_before_iso: Optional[str] = None, max_attempts: int = MAX_QUOTA_QUEUE_ATTEMPTS, now_epoch: Optional[float] = None, paths: Optional[RsiPaths] = None) -> Dict[str, Any]` — Atomically increments `attempts` by `1` after a real post-cooldown failure, updates exponential backoff `not_before_iso`, and transitions `status -> "expired"` once `attempts >= max_attempts`. |
| `get_due_quota_work` *(extended)* | `(now_epoch: Optional[float] = None, *, include_cooled_down: bool = False, include_expired: bool = False, paths: Optional[RsiPaths] = None) -> List[Dict[str, Any]]` — Skips expired / ceiling-reached items and (unless `include_cooled_down=True`) items whose `provider` is in active cooldown (`now < next_retry_at`) or has `circuit_breaker_tripped == True`. |

---

### Module 2: `platodoom/rsi/omp_runner.py`
**Ownership:** Terminal cold-boot exception hierarchy, circuit-breaker enforcement before headless Selenium launches, warm-attach cooldown clearing, and dead-endpoint invalidation.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| `TerminalColdBootError` *(new class)* | Subclass of `EndpointUnreachableError`. Attributes: `error_code: str`, `code: str`, `terminal_cold_boot: bool = True`, `category: str`, `reason: str`, `circuit_already_open: bool = False`, `recorded_in_state: bool = False`. |
| `ColabEndpointManager.invalidate` *(new method)* | `(self) -> None` — Under `self._lock`, releases own borrower lease (never interactive GPU) and resets `self._endpoint = None`, `self._session = None`. |
| `ColabEndpointManager.acquire` *(extended)* | `(self, cancel_event: Optional[threading.Event] = None) -> EndpointContext`:<br>1. Warm reuse paths (Path 1 `active_session`, Path 2 `attached_endpoint`, Path 3 `discover_warm_colab_endpoints`, `recheck_warm`, `try_attach_warm_endpoint`) ALWAYS execute BEFORE the cold-boot circuit-breaker gate.<br>2. Immediately before `session.ensure_endpoint(auto_provision=True, headless_launch=True)`: call `cb = is_cold_boot_circuit_open("platodoom-colab", paths=rsi_paths)`. If `cb["open"]`: raise `TerminalColdBootError(..., error_code=cb["reason_code"], circuit_already_open=True, recorded_in_state=True)` with **`0` `PlatodoomSession` / Selenium calls**.<br>3. Wrap `session.ensure_endpoint(...)` in `try/except`: classify `ColabColdBootError` or generic `RuntimeError` via `classify_colab_cold_boot_error()`. On terminal fault (`COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`): persist `record_provider_cooldown("platodoom-colab", reason=err_code, reason_code=err_code, reason_detail=detail, terminal_cold_boot=True, paths=rsi_paths)` and raise `TerminalColdBootError(..., recorded_in_state=True) from exc`. On non-terminal fault: raise `EndpointUnreachableError(detail) from exc`.<br>4. Note on recovery notification safety: when `acquire()` succeeds on a warm path and `clear_stale_outage` is needed for standalone callers, only clear if `telegram_notified_at` is NOT set OR let `coordinator.py` handle recovery notification first (see §1.2 #3). Specifically: inside `acquire()`, if `cb["open"]` or `cd["outage_active"]` and `not cd.get("telegram_notified_at")`: call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=rsi_paths)` cleanly; when `telegram_notified_at` IS set, `coordinator.py` / `appliance.py` already cleared it & emitted the `1` recovery Telegram message prior to `acquire()`, or clears it on turn success! |

---

### Module 3: `platodoom/afk/provider_status.py`
**Ownership:** Fast `<= 1.5 s` passive warm-endpoint recovery probe, provider-scoped outage gating predicate, and waiting-repo resolution.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| `probe_warm_colab_recovery` *(new)* | `(settings: Optional[Mapping[str, Any]], repos: Sequence[Mapping[str, Any]] = (), *, active_session: Any = None, timeout_sec: float = 1.2, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`<br>Returns `{"available": bool, "skipped_pure_agy": bool, "source": Optional[str], "endpoint_url": Optional[str], "model_alias": Optional[str], "gpu_tier": Optional[str], "elapsed_ms": float}`.<br>**Strict Guarantees:**<br>• Pure `"agy"` (`is_pure_agy_configuration(settings, repos)`) -> immediate return `available=False, skipped_pure_agy=True, elapsed_ms=0.0` (`0` imports/calls to `platodoom.swarm`, `platodoom.leases`, or sockets).<br>• Total wall-clock budget capped at `min(max(timeout_sec, 0.2), 1.4)` seconds (`<= 1.5 s`).<br>• Checks in order (`verify_inference=False`, `0` worktrees, `0` run folders, `0` cold boots): (A) `active_session.endpoint_url`, (B) explicit `settings.providers.colab_endpoint_url` / `PLATODOOM_AFK_COLAB_ENDPOINT_URL` via `probe_colab_qwen_endpoint(..., timeout_sec=min(0.6, rem), verify_inference=False, fetch_health=True)`, (C) `discover_warm_colab_endpoints(target_model=eff["platodoom_model"], allow_leased_switch=False, probe_timeout_sec=min(0.65, rem), env=...)`. |
| `is_repo_blocked_by_provider_outage` *(new)* | `(settings: Optional[Mapping[str, Any]], repo: Optional[Mapping[str, Any]] = None, *, rsi_paths: Optional[RsiPaths] = None, now_epoch: Optional[float] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`<br>Implements §2.3 matrix exactly. Returns `{"blocked": bool, "provider": Optional[str], "in_cooldown": bool, "circuit_breaker_tripped": bool, "outage_active": bool, "reason_code": Optional[str], "reason_detail": Optional[str], "next_retry_at": Optional[str], "wait_sec": float, "cooldown": Optional[Dict[str, Any]]}`. |
| `list_waiting_repos_for_provider` *(new)* | `(settings: Optional[Mapping[str, Any]], repos: Sequence[Mapping[str, Any]], provider_key: str = "platodoom-colab", *, include_repo_id: Optional[str] = None) -> List[str]` — Returns sorted unique list of non-paused repo IDs dependent on `provider_key` (always including `include_repo_id` if given). |

---

### Module 4: `platodoom/afk/event_queue.py`
**Ownership:** Non-destructive cooldown-aware dispatch predicate in `EventQueue`.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| `EventQueue.pop_next` *(extended)* | `(self, *, paused: bool = False, repos: Sequence[Mapping[str, Any]] = (), afk_state: Optional[Mapping[str, Any]] = None, target_repo_id: Optional[str] = None, can_dispatch: Optional[Callable[[Mapping[str, Any]], bool]] = None) -> Optional[Dict[str, Any]]` — When `callable(can_dispatch)` returns `False` for an item, preserves the item in `keep` (leaving it safely queued on disk) and scans subsequent items so unblocked repos (e.g., `agy`) continue dispatching cleanly. |
| `EventQueue.wait_for_next` *(extended)* | Passes `can_dispatch=ctx.get("can_dispatch")` into `self.pop_next(...)`. Zero change to polling/wakeup behavior or existing signatures. |

---

### Module 5: `platodoom/afk/telegram.py`
**Ownership:** Pure, secret-redacted consolidated outage and recovery Telegram message formatters.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| `format_provider_outage_alert` *(new)* | `(*, provider_key: str = "platodoom-colab", reason_code: str = "COLAB_UNAVAILABLE", reason_detail: str = "", waiting_repos: Sequence[str] = (), terminal_cold_boot: bool = False, next_retry_at: Optional[str] = None, preserved_branch: Optional[str] = None, preserved_commit_sha: Optional[str] = None) -> str`<br>Produces concise UTF-8 text (`<= 3800` chars, passed through `redact_text`) containing:<br>1. `"⏸ Queued"` header naming `provider_key` and canonical `reason_code` (preserves Part 2 regression contract!).<br>2. Human-readable cause explanation (mapped clearly for `COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`, `COLAB_UNAVAILABLE`, `COLAB_RATE_LIMIT`) + trimmed `reason_detail`.<br>3. `Waiting repos: <comma-separated waiting_repos>` (all `1..N` waiting enrolled repos).<br>4. Status line: `"Status: waiting for warm Colab session (cold-boot circuit breaker open)"` when `terminal_cold_boot=True`, else `"Next probe: <next_retry_at>"`.<br>5. Optional `Preserved branch: \`<preserved_branch>\` (<preserved_commit_sha>)` when both are set.<br>6. Recovery line: `"Recovery: reconnect a Colab notebook, send /resume, or switch with /provider set hybrid or /provider set agy"`. |
| `format_provider_recovery_alert` *(new)* | `(*, provider_key: str = "platodoom-colab", model_alias: Optional[str] = None, gpu_tier: Optional[str] = None, via: str = "warm_reconnect") -> str`<br>Produces concise single-line recovery notice: `"✓ Colab back online (<model> on <GPU>) — resuming queued work"` (gracefully omitting unknown GPU/model parts if absent, or `"✓ Provider <provider_key> back online — resuming queued work"` for non-Colab providers). |

---

### Module 6: `platodoom/afk/coordinator.py`
**Ownership:** Top-of-turn zero-churn gate, consolidated single-alert outage & terminal cold-boot handling, shared warm-reconnect recovery helper, fixed `run_afk_cycle`, and CLI/JSON status snapshot.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| `try_recover_warm_colab_outage` *(new exported helper)* | `(*, settings: Mapping[str, Any], repos: Sequence[Mapping[str, Any]] = (), active_session: Any = None, timeout_sec: float = 1.2, paths: Optional[AfkPaths] = None, rsi_paths: Optional[RsiPaths] = None, env: Optional[Mapping[str, str]] = None, notify_telegram: bool = True) -> Dict[str, Any]`<br>Shared by `coordinator.py` AND `appliance.py` (single recovery implementation!):<br>1. Checks `cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)`. If not `(cd["outage_active"] or cd["in_cooldown"] or cd["circuit_breaker_tripped"])`: returns `{"recovered": False, "probed": False, "cooldown": cd}`.<br>2. Calls `probe = probe_warm_colab_recovery(settings, repos, active_session=active_session, timeout_sec=timeout_sec, env=env)`.<br>3. If `probe.get("available")`: calls `release_shared_colab_endpoint_managers()`, calls `cleared = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)`, and if `notify_telegram and (cleared["was_outage_active"] or cleared["was_telegram_notified"])`: sends strictly `1` recovery Telegram message via `format_provider_recovery_alert(...)` -> returns `{"recovered": True, "probed": True, "probe": probe, "cleared": cleared}`.<br>4. Else returns `{"recovered": False, "probed": True, "probe": probe, "cooldown": cd}`. |
| `_extract_provider_outage_metadata` *(new internal helper)* | `(exc: BaseException) -> Dict[str, Any]` — Walks `exc`, `exc.__cause__`, `exc.__context__` for `TerminalColdBootError`, `ColabColdBootError`, `EndpointUnreachableError`, `PlatodoomRunnerError`, and runs `classify_colab_cold_boot_error(str(exc), explicit_error_code=...)`. Returns `{"is_provider_outage": bool, "is_terminal_cold_boot": bool, "error_code": str, "already_recorded": bool, "reset_at_iso": Optional[str]}`. |
| `execute_turn_for_signal` *(extended)* | 1. **Pre-`run_dir` Cooldown Gate (BEFORE `ensure_dir_cached(run_dir)` & `_set_active_turn_state`):**<br>   • Call `block = is_repo_blocked_by_provider_outage(settings, repo, rsi_paths=eff_rsi, env=env)`.<br>   • If `block["blocked"]` and `block["provider"] == "platodoom-colab"`: attempt `try_recover_warm_colab_outage(...)`; if recovered, re-evaluate `block`.<br>   • If still `block["blocked"]`: return immediately with `status="queued"`, `run_dir=None`, `cooldown_active=True`, `circuit_open=block["circuit_breaker_tripped"]`, `error_code=block["reason_code"]`, `next_retry_at=block["next_retry_at"]` (`0` run folders, `0` worktrees, `0` cold boots, `0` Telegram messages).<br>   • Else if `eff_prov["provider_mode"] == "platodoom-colab"`: check `colab_cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)` — if `colab_cd["outage_active"]`, try `try_recover_warm_colab_outage(...)` first and track `pending_recovery_notice = bool(colab_cd.get("outage_active") or colab_cd.get("telegram_notified_at"))` if not yet recovered.<br>2. **Outage & Terminal Cold-Boot Exception Handler (`PlatodoomRunnerError` + `(TerminalColdBootError, ColabColdBootError, EndpointUnreachableError)`):**<br>   • Preserve verified work first (`_preserve_work_if_needed` — Part 2 contract intact!).<br>   • Call `release_shared_colab_endpoint_managers()`.<br>   • Compute `waiting_repos = list_waiting_repos_for_provider(settings, repos or (repo,), "platodoom-colab", include_repo_id=repo_id)`.<br>   • Persist `record_provider_cooldown("platodoom-colab", reset_at_iso=..., cooldown_sec=None, reason=eff_code, reason_code=eff_code, reason_detail=str(err), terminal_cold_boot=is_terminal, waiting_repos=waiting_repos, increment_failure=not already_recorded, paths=eff_rsi)`.<br>   • Record at most `1` deduplicated infra outage record via `record_turn_failure_event(...)` with `is_infra_outage=True`, `session_ids=[]`, `error_code=eff_code`, `outage_episode_id=cd_rec["first_failed_at"]`.<br>   • If Telegram credentials are enabled & configured: call `claim_provider_outage_telegram_alert("platodoom-colab", waiting_repos=waiting_repos, paths=eff_rsi)` and send `format_provider_outage_alert(...)` **iff `should_notify == True`** (`0` duplicate alerts across all waiting repos & backoff ticks!).<br>   • Set `skip_rsi = True` and return `turn_result` (`status="queued"`) when `failover_policy == "queue"` (or re-raise after tripping circuit breaker & alerting if `failover_policy == "fail-fast"`).<br>3. **Guarded Post-Backoff Recovery Completion:** If turn finishes cleanly without outage and `pending_recovery_notice` is True: call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)` and send strictly `1` recovery notice if `was_outage_active or was_telegram_notified`. |
| `run_afk_cycle` *(extended)* | 1. Pass `rsi_paths=eff_rsi` to `poll_and_process_telegram_updates(...)`.<br>2. Call `try_recover_warm_colab_outage(...)` if `platodoom-colab` outage active.<br>3. Pass `repos=repos, afk_state=state, target_repo_id=target_repo_id, can_dispatch=_can_dispatch` into `eq.pop_next(...)`; if `execute_turn_for_signal` returns `status == "queued"`, call `eq.requeue_front(queued_item)`.<br>4. Filter `eligible_repos = [r for r in repos if r.get("mode") != "paused" and not is_repo_blocked_by_provider_outage(settings, r, rsi_paths=eff_rsi)["blocked"]]`; if all non-paused repos are blocked by provider outage, return `{"status": "quota_paused", "cooldown_active": True, "provider_outages": get_all_provider_outages(paths=eff_rsi)}` with `0` scans / `0` run dirs.<br>5. Fix `chosen_sig = pick.get("candidate") or pick.get("signal")` (`L1122`). |
| `collect_afk_status_snapshot` & `handle_afk_status_cli` *(extended)* | Add `"provider_outages": get_all_provider_outages(only_active=True, paths=eff_rsi)` and `"rsi": {..., "unreviewed_infra_outages": rsi_stats["unreviewed_infra_outage_count"], "quota_queue_pending": active_pending_count, "quota_queue_expired": expired_count}`. Render clear `Outage [<provider>]` lines in `handle_afk_status_cli()` showing `reason_code`, `consecutive_failures`, next probe time (`next_retry_at` / `wait_sec`), or `"waiting for warm Colab session (circuit breaker open)"` when `circuit_breaker_tripped=True`. |

---

### Module 7: `platodoom/afk/appliance.py`
**Ownership:** Zero-churn daemon consumer loop, cooldown-gated `run_catch_up_sync`, `<= 15 s` passive warm-reconnect poller, and wired `/resume` runtime hook.

| Symbol | Exact Signature & Input/Output Contract |
|---|---|
| `run_catch_up_sync` *(extended)* | Add optional `rsi_paths: Optional[RsiPaths] = None`. Filter `repos` through `not is_repo_blocked_by_provider_outage(settings, r, rsi_paths=eff_rsi, env=env)["blocked"]` before `scan_all_repos` and `list_recent_failed_deployments`. Skip scanning completely when zero repos are unblocked, returning `enqueued_signals=0` and `skipped_cooled_down_repos=[...]` (`0` churn, `0` wasted `gh` calls). |
| `run_appliance_foreground` *(extended)* | 1. **Dispatch Predicate (`_can_dispatch_item`):** Passed via `get_context()["can_dispatch"]` to `event_queue.wait_for_next`. For `work_signal`/`propose_chore`, checks `is_repo_blocked_by_provider_outage(_get_settings(), repo_match, rsi_paths=eff_rsi)["blocked"]`; for `explicit_rsi`/`rsi_review`, checks global provider block `is_repo_blocked_by_provider_outage(_get_settings(), None, rsi_paths=eff_rsi)["blocked"]`. Returns `False` when blocked -> item stays safely in `event-queue.json` (`0` pops, `0` run dirs, `0` worktrees, `0` cold boots).<br>2. **Requeue on Outage Turn:** Captures `turn_res = execute_turn_for_signal(...)`; if `isinstance(turn_res, Mapping) and turn_res.get("status") == "queued"`, calls `event_queue.requeue_front(item)` (immediately held passively by `_can_dispatch_item`).<br>3. **Fast Passive Warm-Reconnect Poller (`<= 15 s` SLA):** On each consumer iteration (`not paused` and `not shutdown_event.is_set()`), checks `colab_cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)`. If `colab_cd["outage_active"] or colab_cd["in_cooldown"] or colab_cd["circuit_breaker_tripped"]` and not `is_pure_agy_configuration(...)`: every `warm_probe_interval = min(max(float(eff_env.get("PLATODOOM_AFK_WARM_PROBE_INTERVAL_SEC") or 3.0), 0.2), 10.0)` seconds, calls `rec = try_recover_warm_colab_outage(settings=cur_settings, repos=cur_repos, active_session=active_session, timeout_sec=1.2, paths=eff_paths, rsi_paths=eff_rsi, env=eff_env, notify_telegram=True)`. On `rec["recovered"]`: immediately calls `event_queue.notify_wake()`, `drain_due_quota_queue(...)`, and `run_catch_up_sync(..., poll_telegram=False)`!<br>4. **Wired `on_resume` Hook:** Passes `on_resume=_on_resume` into `TelegramRuntimeHooks`: reloads configs, calls `release_shared_colab_endpoint_managers()`, calls `reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=eff_rsi)`, wakes `event_queue.notify_wake()`, and triggers zero-LLM catch-up sync if unpaused. |

---

### Module 8: `platodoom/afk/telegram_commands.py`, `platodoom/afk/human_questions.py` & `platodoom/afk/cli.py`
**Ownership:** Operator visibility and control plane for outage cooldowns, circuit-breaker reset, and provider switching.

| File & Function | Exact Extension Contract |
|---|---|
| `platodoom/afk/telegram_commands.py:route_authorized_telegram_message` | Resolve `eff_rsi = rsi_paths or resolve_rsi_paths(env=env)`.<br>• **`/resume`:** Call `cb_res = reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=eff_rsi)` and `release_shared_colab_endpoint_managers()` BEFORE calling `on_resume()` & `eff_queue.notify_wake()`; report cleared cooldown/circuit breaker in reply.<br>• **`/provider set <mode>`:** When `mode in ("hybrid", "agy")`, call `clr = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)` and `release_shared_colab_endpoint_managers()`, call `_trigger_hooks_refresh(runtime_hooks, settings_changed=True)` BEFORE `eff_queue.notify_wake()`, and confirm queued work resumption in reply.<br>• **`/provider repo <id> <mode>`:** Call `_trigger_hooks_refresh(runtime_hooks, repos_changed=True)` and if `new_val in ("hybrid", "agy")`, call `eff_queue.notify_wake()` so that repo's queued work resumes immediately.<br>• **`/provider status`:** Pass `provider_outages=get_all_provider_outages(only_active=True, paths=eff_rsi)` into `format_telegram_provider_reply(...)`. |
| `platodoom/afk/telegram_commands.py:format_telegram_provider_reply` | Add optional `provider_outages: Optional[Mapping[str, Any]] = None`; append active outage/cooldown/circuit-breaker status lines when non-empty. |
| `platodoom/afk/human_questions.py:format_telegram_status_reply` | Add optional `rsi_paths: Any = None` (passed from `question_helpers["format_status"]`). Load `get_all_provider_outages(only_active=True, paths=eff_rsi)` and render active outage/cooldown/circuit-breaker lines (`reason_code`, `wait_sec` / `next_retry_at`, or `"waiting for warm Colab session (circuit breaker open)"`). |
| `platodoom/afk/cli.py:_handle_status`, `_handle_telegram`, `_handle_provider` | • `_handle_status`: Mirror `provider_outages` in JSON snapshot and human output (matches `coordinator.py:handle_afk_status_cli`).<br>• `_handle_telegram` (`poll`): Pass `rsi_paths=resolve_rsi_paths(env=env)`.<br>• `_handle_provider` (`set`): When `mode in ("hybrid", "agy")`, call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=resolve_rsi_paths(env=env))` so CLI matches Telegram `/provider set`. |

---

### Module 9: `platodoom/afk/outer_loop_hook.py` & `platodoom/rsi/{improve,score,afk}.py`
**Ownership:** Outer-loop & standalone RSI outage hygiene, zero empty-transcript LLM self-improvement runs, and bounded `<= 5` quota-queue attempts.

| File & Function | Exact Extension Contract |
|---|---|
| `outer_loop_hook.py:check_agy_quota_reserve` | For `provider_mode == "platodoom-colab"`: treat `cd["in_cooldown"] or cd["circuit_breaker_tripped"]` as `exhausted = reserve_reached = True`; return `"provider": "platodoom-colab"`, `"circuit_open": bool(cd["circuit_breaker_tripped"])`, `"reason_code": cd.get("reason_code")`, `"next_retry_at": cd.get("next_retry_at")`. For `"agy"`/`"hybrid"`, include `"provider": "agy-gemini"`, `"circuit_open": False`. |
| `outer_loop_hook.py:_classify_turn_failure_event` | Populate `error_code = turn_result.get("error_code")`, merge `session_ids` + `agent_conversation_ids`, and attach `is_infra_outage`, `has_transcripts`, `outage_fingerprint` via `classify_turn_failure_infra(...)`. |
| `outer_loop_hook.py:evaluate_and_maybe_run_improve` | Add optional `enqueue_on_pause: bool = True`.<br>• Condition 1 uses `stats["unreviewed_turn_failure_count"]` (strictly excluding pure zero-transcript infrastructure outages!).<br>• On `quota["reserve_reached"]`: if `enqueue_on_pause`, enqueue with `provider=quota["provider"]`, `status="deferred_waiting_for_provider"`, `not_before_iso=quota.get("next_retry_at") or quota.get("reset_at_iso")`, **`increment_attempt=False`** (`0` fake attempt increments!).<br>• On `imp_res.get("endpoint_paused")` or `imp_res.get("quota_paused")`: if `endpoint_paused` and not `endpoint_paused.get("cooldown_recorded")`, call `record_provider_cooldown("platodoom-colab", ...)`; if `enqueue_on_pause`, call `enqueue_quota_work(..., increment_attempt=True, provider=...)`. |
| `outer_loop_hook.py:drain_due_quota_queue` | 1. Calls `due = get_due_quota_work(paths=eff_rsi)` (already excludes cooled-down, circuit-broken, and expired items).<br>2. Per-item defense-in-depth cooldown check: resolve `item_prov`, check `is_provider_in_cooldown(item_prov, paths=eff_rsi)` -> skip if `blocked` (`0` subprocess spawns, `0` attempt increments!).<br>3. For `kind == "improve"`: call `evaluate_and_maybe_run_improve(..., enqueue_on_pause=False)`. If `res["triggered"]` and paused (`quota_paused` or `endpoint_paused`) -> `record_quota_work_attempt_failure(item["id"], ...)`; if `not res["triggered"] and res["quota_paused"]` -> leave untouched (`0` attempt increment); else dequeue `item["id"]`.<br>4. For `kind == "score"`: run `run_score_stage(...)`; if `endpoint_paused` or `quota_paused` -> `record_quota_work_attempt_failure(item["id"], ...)` (exponential backoff + `expired` at `attempts >= 5`); else dequeue `item["id"]`.<br>5. Return `drained_scoring`, `drained_improve`, `remaining_scoring`, `remaining_improve`, `skipped_cooldown_count`, `expired_count`. |
| `platodoom/rsi/improve.py:run_improve_stage` | 1. Defense-in-depth empty-transcript outage filter: strip entries from `eff_turn_failures` where `classify_turn_failure_infra(ev)["is_pure_outage_no_transcript"]` is True. If `not failed_entries and not eff_human_feedback and not actionable_turn_failures`: short-circuit immediately with `skipped_zero_failures=True`, `skipped_outage_only=True` (`0` worktrees, `0` Colab boots, `0` LLM calls).<br>2. On `except EndpointUnreachableError as exc:`: extract `error_code`, `terminal_cold_boot`, `recorded_in_state`; call `record_provider_cooldown("platodoom-colab", ..., increment_failure=not already_recorded, paths=eff_paths)`; include `error_code`, `terminal_cold_boot`, `cooldown_recorded=True` in `endpoint_paused`. |
| `platodoom/rsi/score.py:run_score_stage` | On `except EndpointUnreachableError as exc:` (both pre-dispatch `L1098` and `_run_omp_lane` `L1687`/`L1776`): preserve `TerminalColdBootError.error_code` / `.terminal_cold_boot`, persist `record_provider_cooldown("platodoom-colab", ..., increment_failure=not already_recorded, paths=eff_paths)` once per run when `failover_policy != "fallback-agy"`, and include `terminal_cold_boot` + `cooldown_recorded=True` in `endpoint_paused`. |
| `platodoom/rsi/afk.py:run_afk_cycle` | Before creating `run_dir` (`L160`) when `fleet == "colab"` and `active_session is None` and `attached_endpoint is None`: check `cd = is_provider_in_cooldown("platodoom-colab", paths=eff_paths)`. If `cd["blocked"]`: run passive `discover_warm_colab_endpoints(..., probe_timeout_sec=1.2)` -> if exact warm match found, clear cooldown & continue; else immediately return `action="cooldown_paused"`, `run_id=None`, `colab_boots=0`, `llm_calls=0`, `reason_code=cd["reason_code"]`, `circuit_open=cd["circuit_breaker_tripped"]`. |

---

## 5. Dependency Graph & Execution DAG

### 5.1 Module Dependency Graph

```mermaid
flowchart LR
    P1["[Read-Only Part 1]\nscripts/provision_colab_serving.py\n(ColabColdBootError, classify_*, discover_warm_*)"]
    API["[Read-Only]\ncuration/api_client.py\n(probe_colab_qwen_endpoint)"]
    LLM["[Read-Only Part 4 Boundary]\nplatodoom/afk/llm_runner.py\n(PlatodoomRunnerError, release_shared_*)"]

    S1["1. platodoom/rsi/state.py\n(Outage SSOT, Backoff, CB,\nDedup Failures, Bounded Quota Q)"]
    S2["2. platodoom/rsi/omp_runner.py\n(TerminalColdBootError,\nCB Gate, invalidate)"]
    S3["3. platodoom/afk/provider_status.py\n(probe_warm_colab_recovery,\nis_repo_blocked, waiting_repos)"]
    S4["4. platodoom/afk/event_queue.py\n(can_dispatch predicate)"]
    S5["5. platodoom/afk/telegram.py\n(Outage & Recovery Formatters)"]

    S6["6. platodoom/rsi/improve.py\nplatodoom/rsi/score.py\nplatodoom/rsi/afk.py"]
    S7["7. platodoom/afk/outer_loop_hook.py"]
    S8["8. platodoom/afk/coordinator.py"]
    S9["9. platodoom/afk/telegram_commands.py\nplatodoom/afk/human_questions.py\nplatodoom/afk/cli.py"]
    S10["10. platodoom/afk/appliance.py"]
    S11["11. tests/test_fs044_part3_outage_cooldown_telegram_rsi.py\n+ 5 Regression Suites"]

    P1 --> S1
    P1 --> S2
    P1 --> S3
    API --> S3

    S1 --> S2
    S1 --> S3
    S1 --> S6
    S2 --> S6
    S1 --> S7
    S3 --> S7
    S6 --> S7

    S1 --> S8
    S2 --> S8
    S3 --> S8
    S4 --> S8
    S5 --> S8
    S7 --> S8
    LLM --> S8

    S1 --> S9
    S3 --> S9
    S8 --> S9
    LLM --> S9

    S1 --> S10
    S3 --> S10
    S4 --> S10
    S5 --> S10
    S7 --> S10
    S8 --> S10
    S9 --> S10

    S8 --> S11
    S9 --> S11
    S10 --> S11
```

### 5.2 Staged Execution DAG for `architecture-implementer`

Because `architecture-implementer` is the sole Stage 3 owner (single worktree, zero merge collisions), phases execute in strict dependency order while independent leaf modules within a wave can be edited and syntax-checked together in batched turns:

| Wave | Execution Mode | Target Files | Exact Milestone & Gate |
|---|---|---|---|
| **Wave 1 (Foundation SSOT)** | Sequential root | `platodoom/rsi/state.py` | Implement upgraded `provider_cooldowns` schema, `5m->10m->20m->30m` exponential backoff, `claim_provider_outage_telegram_alert`, `clear_provider_cooldown`, `reset_cold_boot_circuit_breaker`, `is_cold_boot_circuit_open`, `get_all_provider_outages`, `classify_turn_failure_infra`, `compute_outage_failure_fingerprint`, deduplicated `record_turn_failure_event`, partitioned `get_unreviewed_failure_stats`, and bounded `<= 5` `quota-queue.json` helpers (`enqueue_quota_work`, `record_quota_work_attempt_failure`, `get_due_quota_work`). |
| **Wave 2 (Independent Leaf Contracts)** | Parallel batch (4 independent modules depending only on Wave 1 + read-only Part 1) | `platodoom/rsi/omp_runner.py`, `platodoom/afk/provider_status.py`, `platodoom/afk/event_queue.py`, `platodoom/afk/telegram.py` | • `omp_runner.py`: `TerminalColdBootError`, `invalidate()`, circuit-breaker gate before cold boot, `ColabColdBootError` classification.<br>• `provider_status.py`: `probe_warm_colab_recovery` (`<= 1.5s`, pure-`agy` short-circuit), `is_repo_blocked_by_provider_outage`, `list_waiting_repos_for_provider`.<br>• `event_queue.py`: `can_dispatch` predicate in `pop_next` / `wait_for_next`.<br>• `telegram.py`: `format_provider_outage_alert` (retaining `"Queued"` + preserved branch suffix) & `format_provider_recovery_alert`. |
| **Wave 3 (RSI Pipeline Hygiene)** | Parallel batch (3 RSI modules -> then `outer_loop_hook.py`) | Stage 3a: `platodoom/rsi/improve.py`, `platodoom/rsi/score.py`, `platodoom/rsi/afk.py`<br>Stage 3b: `platodoom/afk/outer_loop_hook.py` | • Empty-transcript outage short-circuit in `improve.py`; shared cooldown/terminal-CB recording in `improve.py` & `score.py`; cooldown fast-path in `rsi/afk.py`.<br>• Cooldown/CB awareness in `check_agy_quota_reserve`, `evaluate_and_maybe_run_improve`, `_classify_turn_failure_event`, and zero-churn / bounded-attempt `drain_due_quota_queue`. |
| **Wave 4 (AFK Coordinator & Operator Control Plane)** | Sequential (`coordinator.py` -> then parallel `telegram_commands.py`, `human_questions.py`, `cli.py`) | Stage 4a: `platodoom/afk/coordinator.py`<br>Stage 4b: `platodoom/afk/telegram_commands.py`, `platodoom/afk/human_questions.py`, `platodoom/afk/cli.py` | • `coordinator.py`: `try_recover_warm_colab_outage`, pre-`run_dir` cooldown gate, consolidated outage + terminal CB handler + Part-2 work preservation + stale manager eviction, fixed `run_afk_cycle`, status snapshot & CLI rendering.<br>• Control plane: Telegram `/status`, `/resume` CB reset, `/provider set hybrid|agy` clear+wake, CLI `status` + `provider set` parity. |
| **Wave 5 (AFK Daemon Loop Integration)** | Sequential | `platodoom/afk/appliance.py` | Wire `_can_dispatch_item` into `wait_for_next`, requeue on `status=="queued"`, cooldown-filter `run_catch_up_sync`, add `<= 15s` passive warm-reconnect poller tick, and wire `on_resume` hook. |
| **Wave 6 (Live Runtime Verification & Regression Gate)** | Sequential (write test suite -> run full pytest gate -> audit git diff scope) | `tests/test_fs044_part3_outage_cooldown_telegram_rsi.py` + 5 existing regression suites | Execute all 6 pytest suites against real temp homes & real loopback HTTP servers (Telegram + Colab) and verify `git diff --name-only` touches strictly in-scope Part 3 files (`0` out-of-scope edits). |

---

## 6. Verification Plan & Objectively Measurable `{correct required outputs}`

Implementation is **`{sufficient}`** if and only if every verification case below passes against real isolated temp homes, real git repositories, and real local loopback HTTP servers (mock Telegram Bot API + mock Colab `/health` & `/v1/models` server), with zero out-of-scope file changes:

| Test Case (`tests/test_fs044_part3_outage_cooldown_telegram_rsi.py`) | Observable Runtime Assertion (`{correct required outputs}`) | Spec Mapping |
|---|---|---|
| **T1: Exponential Backoff & Outage SSOT** | Sequential failures advance `next_retry_at - last_failed_at` through `300s -> 600s -> 1200s -> 1800s -> 1800s` (cap `30m`); all schema keys (`outage_active`, `reason_code`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `reset_at_iso`, `telegram_notified_at`, `circuit_breaker_tripped`, `cold_boot_circuit_open`, `waiting_repos`) persist at `0o600`; `claim_provider_outage_telegram_alert` returns `should_notify=True` once and `False` thereafter; `clear_provider_cooldown` resets `consecutive_failures == 0`. | §4.1 #1, #3 |
| **T2: Two-Repo Outage Zero-Churn & Single Alert (Live Daemon)** | With `repo-a` & `repo-b` (`platodoom-colab`) + `repo-agy` (`agy`) enrolled and loopback Colab stopped: live `run_appliance_foreground` sends strictly **`1`** Telegram outage alert (contains `"Queued"`, `COLAB_UNAVAILABLE`, `repo-a`, `repo-b`, `/resume`, `/provider set hybrid`, `/provider set agy`), sends **`0`** duplicate alerts across repeated periodic ticks/`run_catch_up_sync`, creates **`0`** new run dirs under `~/.platodoom/afk/runs/` during cooldown, keeps queued `quota-queue.json` `attempts == 0`, and still allows `repo-agy` to dispatch without Colab probes. | §4.1 #2, §4.3 #1, §8 Row 4, §9 Row 6, §10 #4 |
| **T3: Fast Passive Warm-Reconnect (`<= 15 s`) & Stale Cache Eviction** | During an active 30-minute `platodoom-colab` cooldown (and separately with circuit breaker open), bring loopback Colab `/health` + `/v1/models` back online (including on a new port/URL): passive probe (`elapsed_ms <= 1500`, `0` cold boots) detects recovery within `<= 15 s`, clears cooldown + circuit breaker, resets `consecutive_failures == 0`, sends strictly **`1`** recovery Telegram alert (`Colab back online (<model> on <GPU>) — resuming queued work`), and automatically resumes queued work against the new endpoint. | §4.1 #3, §4.3 #2, §8 Row 5, §10 #4 |
| **T4: Terminal Cold-Boot Circuit Breaker (`0` Repeated Selenium Spawns)** | Inject `ColabColdBootError` for `"Too many sessions"` (`COLAB_SESSION_LIMIT`), incompatible `vLLM --max-model-len auto` (`COLAB_VLLM_INCOMPATIBLE`), and expired auth (`COLAB_AUTH_EXPIRED`): first call trips `circuit_breaker_tripped=True`, emits strictly **`1`** Telegram alert naming the exact root cause; repeated `acquire()`, `execute_turn_for_signal()`, and `run_afk_cycle()` calls trigger strictly **`0`** further `PlatodoomSession.ensure_endpoint` spawns. | §4.2 #1–#2, §9 Row 7, §10 #5a |
| **T5: Status Telemetry & Operator Recovery Control Plane** | Telegram `/status` (via loopback `getUpdates` / `sendMessage`) AND CLI `platodoom afk status` + `--json` clearly display active outage, `reason_code`, and `"waiting for warm Colab session"` (when circuit-broken) or next probe countdown. Telegram `/resume` resets circuit breaker & cooldown cleanly. Telegram `/provider set hybrid`, `/provider set agy`, and CLI `platodoom afk provider set agy` clear/bypass the `platodoom-colab` block and wake queued work. Pure `"agy"` executes `0` Colab probes. | §4.3 #2, §9 Row 9, §10 #5a |
| **T6: Part-2 Preserved-Work Compatibility Inside Consolidated Alert** | Late-stage `COLAB_UNAVAILABLE` drop after verified Stage-A commit preserves `afk-saved/<turn_id>` + SHA and includes both in the single consolidated `"Queued"` Telegram alert (`0` duplicate alerts). | §4.3 #1, Part 2 Compat |
| **T7: Outer-Loop RSI Deduplication, Zero Empty-Transcript Improve & Bounded Quota Queue** | 15 identical zero-transcript provider outages record strictly **`1`** deduplicated record in `unreviewed-failures.json` (`occurrence_count == 15`), `unreviewed_turn_failure_count == 0`, `unreviewed_infra_outage_count == 1`, and trigger **`0`** worktrees / **`0`** Colab boots / **`0`** LLM calls in both `evaluate_and_maybe_run_improve` and direct `run_improve_stage`. Deferred `quota-queue.json` `score`/`improve` items sustain `0` increments during cooldown, advance `1..5` across real post-cooldown failures with exponential backoff, and transition cleanly to `status == "expired"` at `attempts == 5`. Standalone `platodoom/rsi/afk.py:run_afk_cycle` skips with `action == "cooldown_paused"` (`0` run dirs, `0` Colab boots). | §6.1 #1–#3, §9 Row 10, §10 #7 |

### Mandatory Pytest Verification Command
```bash
pytest -q \
  tests/test_fs044_part3_outage_cooldown_telegram_rsi.py \
  tests/test_fs044_part2_worktree_shim_preservation.py \
  tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py \
  tests/test_fs026_part1_afk_foundation.py \
  tests/test_fs026_part2_afk_factory_e2e.py \
  tests/test_rsi_pipeline_and_cli.py
```
And verify scope discipline:
```bash
git status --short && git diff --name-only main...HEAD
```
confirming zero modifications to any deferred Part 1, 2, 4, 5, or 6 files (including `platodoom/afk/llm_runner.py`).

