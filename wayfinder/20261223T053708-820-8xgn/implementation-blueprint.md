# Implementation Blueprint — FS-026 Part 2 of 2 (Auto-Bridged Stage 2 for Run `20261223T053708-820-8xgn`)

## FS-026 PART 2 OF 2 Governance, Full Integration & Acceptance Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Own architectural root causes end-to-end; strictly reject shallow stubs, 1-at-a-time GPU locks, custom VRAM/context math, duplicate filters, dead config keys, or mock-only verification.
- **Read-Only Cross-Repo Reference (`/Users/diesel/Desktop/myCastle`):** Mounted read-only via `--add-dir`. You MAY inspect `afk/{appliance,cli,control-plane,coordinator,evaluation-cascade,git-stacking,gui-runtime,holdout-checklist,outer-loop-hook,polish-loop,quality-contract,satisfaction-judge,static-preview-server,visual-evidence}.mjs`, `engine/sandcastle-engine.mts`, and the 9 control-plane + 18 Sandcastle role `*.md` prompt files for exact 1:1 behavioral parity. **NEVER create, edit, or delete any file inside `/Users/diesel/Desktop/myCastle`.**
- **PART 1 REUSE MANDATE:** Part 1 (`platodoom/afk/` — auth/0600 vault, state/config/queue, PID lock, sleep/wake, Telegram bot/commands, webhook server, isolated tunnel, triggers, watchers, chores, schedule, `afk tools`) is ALREADY merged on `main`. Build directly on top of Part 1's modules and extend them cleanly; never rewrite or duplicate Part 1 subsystems.
- **THIS RUN (PART 2) OWNS AND COMPLETES:**
  1. **All 9 Control-Plane Roles & All 27 Bundled Prompts Inside `platodoom-cli` (§3.5.1):** Bundle all 9 control-plane prompts (`triage`, `spec`, `spec-reviewer`, `orchestrator`, `exploratory-qa`, `holdout-planner`, `probe-binder`, `satisfaction-judge`, `judge-pairwise`) and all 18 allowed Sandcastle role prompts inside `platodoom/afk/prompts/` (zero runtime dependency on `myCastle`, zero hardcoded personal paths/domains). Run every role on the effective provider (`"platodoom-colab"` default with `$0` AGY quota, `"hybrid"`, or `"agy"`) with strict structured JSON validation & bounded retries.
  2. **Complete 18-Role Sandcastle Inner-Loop Engine (§3.5.2, §3.5.4):** Reuse `platodoom/sandcastle.py`, `platodoom/leases.py`, `platodoom/catalog.py`, `platodoom/vision.py`, and `platodoom/security.py`. Strictly enforce the 18-role allowlist + banned roles (`planning-coordinator`, `implementation-coordinator`, `verification-coordinator`, unit `*-tester`, `branch-merger`), effective `max_agents` (`1..18`), global-only `max_pipeline_iterations` (`1..3`), **complete idle-timeout removal** (`0` idle aborts during slow Colab cold boots, `0` instant `t=0s` aborts, `0` 32-bit timer overflows), parallel serving (`peakConcurrent >= 2`, zero 1-at-a-time GPU lock), warm-GPU borrow (`<= 2s`, `0` duplicate boots, `0` interactive teardowns/hijacks, cold-boot coalescing across parallel workers), strict git worktree isolation (`main` untouched, `0` `.platodoom/` commits), stacked PR delivery, and live catalog vision-capability boundary routing (text-only Colab model routes vision roles to AGY only in `hybrid`/`fallback-agy`, and halts/queues with explicit capability-mismatch `{errors}` + `0` AGY calls in strict `platodoom-colab` mode).
  3. **Quality Contract (`QUALITY.md`), Hidden Holdouts, GUI Runtime/Visual Evidence & Best-of-N Pairwise Judge (§3.5.3):** Read target repo `QUALITY.md` strictly read-only (`0` edits allowed); run hidden holdout checklists withheld from Stage 3 implementers; run isolated GUI preview/browser lifecycle capturing real screenshots, 3x2 keyframe strips, DOM/accessibility snapshots, and console/network telemetry (`0` stray processes on teardown); run Best-of-N satisfaction polish (`1..5` rounds, default `3`) with order-swapped/blinded `judge-pairwise`.
  4. **Full Event-Driven Daemon & Complete CLI + REPL Surface (§3.2):** Wire every command identically into `platodoom/cli.py` (`platodoom afk on|start|off|stop|status|preflight|drain|run-once|run-spec|telegram|provider|repos|schedule|tools|setup` and `platodoom auth telegram`) and `platodoom/repl.py` (`/afk ...` and `/auth ...`). Ensure `afk status` and `afk preflight` run in `< 1.0 s` with `0` LLM calls and `0` Colab boots, `afk off` stops daemon + webhook + isolated tunnel + all child PGIDs in `<= 15 s` leaving unrelated processes & borrowed warm GPUs untouched, and switching to `"agy"` mode incurs `0 ms` Colab probing and `0` Colab boots.
  5. **Automatic Post-Turn Outer-Loop RSI Integration (FS-023 + FS-011) (§3.6):** Automatically invoke `platodoom/rsi/` after completed inner-loop turns and human PR/Telegram `/rsi` feedback using FS-023's native FS-011 filter (`0` LLM calls, `1` `0600` filtered file with `100%` verbatim redacted CoT + `0600` redacted diff -> `1` scorer chat, secret canary without echoing secret, CoT-immutable budgeting with per-session `CONTEXT_WINDOW_EXCEEDED` isolation, signal-only self-improvement with Judge calibration & strict anti-spillover guardrails — `0` `QUALITY.md` edits, `0` global taste files, `0` writes into `~/.rsi/`).
  6. **`RUNTIME_BUNDLE_MANIFEST` Sync & Full End-to-End Acceptance Verification (§6):** Sync ALL Part 2 modules and bundled prompts under `platodoom/afk/` into `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py`, `bin/platodoom.mjs`, `tests/test_fs015_local_control_plane.py`). Verify all Acceptance Matrix §6 outcomes in `tests/test_fs026_part2_afk_factory_e2e.py` using real isolated temp homes, real loopback OpenAI-compatible `/v1` Colab server (including extended silent cold-boot delay), real loopback Telegram Bot API, real webhook HTTP requests, real git repos, zero `myCastle` / zero `agy` on `PATH` in default `platodoom-colab` mode, outage/model-mismatch/vision/secret-canary/pure-`agy` switch-back checks, and `0` stray child PIDs.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..025.mts`, `.sandcastle/scan-plan-implement-fs026-part1.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_026.md`
- Refined Specification & Codebase Map: `wayfinder/20261223T053708-820-8xgn/refined-specification.md`, `wayfinder/20261223T053708-820-8xgn/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261223T053708-820-8xgn/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-026 Part 2 of 2

> **Document Role:** Complete Unified Stage 2 Architecture & Execution DAG (`architecture-planner`, sole active Stage 2 planner)
> **Run ID:** `20261223T053708-820-8xgn` | **Branch:** `agent/architecture-planner-20261223T053708-820-8xgn`
> **Target Specification:** `functional_specification_026.md` (Part 2 of 2 Scope Override)
> **Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)
> **Stage 3 Owner:** `architecture-implementer` (single-owner worktree, zero merge collisions)
> **Read-Only Parity Reference:** `/Users/diesel/Desktop/myCastle` (**zero runtime dependency; zero writes permitted**)

---

## 1. Executive Summary & Architectural Invariants

FS-026 **Part 1 of 2** is merged on `HEAD` and provides the `platodoom/afk/` foundation (paths/vault, `settings.json`/`repos.json` fail-fast validation, cross-process locks/state/PGID ledger, priority `EventQueue`, catalog-backed provider status, onboarding, Telegram 9-tier command parser/Q&A/suggestions, project bootstrap, isolated Cloudflare tunnel, HMAC webhook server, local FS watchers, sleep/wake monitor, launchd schedule, chores, 7 zero-LLM triggers, and 13 progressive-disclosure `platodoom afk tools` modules).

FS-026 **Part 2 of 2** delivers the complete, standalone, zero-`myCastle`-dependency autonomous AFK Software Factory inside `platodoom-cli`:

1. **16 New Python Modules under `platodoom/afk/`** implementing the unified multi-provider LLM runner (`llm_runner.py`), operator-owned `QUALITY.md` contract (`quality_contract.py`), out-of-repo hidden holdouts (`holdout_checklist.py`), zero-dep static preview server (`static_preview_server.py`), GUI/CLI live runtime harness (`gui_runtime.py`), multimodal visual evidence & retention pruner (`visual_evidence.py`), native Python Blackboard HTTP server + CLI shim (`blackboard.py`), native 18-role Sandcastle inner-loop engine (`sandcastle_engine.py`), 9-role control plane (`control_plane.py`), Stage A/B evaluation cascade (`evaluation_cascade.py`), 3-layer read-only Satisfaction Judge & 2-pass swapped Pairwise tournament (`satisfaction_judge.py`), Best-of-N polish loop (`polish_loop.py`), remote + local-only git stacking & PR delivery (`git_stacking.py`), automatic post-turn FS-023/FS-011 outer-loop RSI hook (`outer_loop_hook.py`), single-turn coordinator (`coordinator.py`), and always-on event-driven daemon appliance (`appliance.py`).
2. **26 Bundled De-Personalized Prompts under `platodoom/afk/prompts/`** (8 control-plane `.md` files + 18 allowed Sandcastle role `.md` files; plus 1 inline `probe-binder` prompt in `evaluation_cascade.py`), bringing `RUNTIME_BUNDLE_MANIFEST` cleanly from **134 -> 176** entries in byte-for-byte lockstep across `platodoom/bundle.py` and `bin/platodoom.mjs`.
3. **Targeted Extensions to Existing Modules (Zero Duplication):**
   - Part 1 `platodoom/afk/` (`paths.py`, `config_schema.py`, `git_gh.py`, `project_bootstrap.py`, `cli.py`, `__init__.py`),
   - Existing `platodoom/rsi/` (`omp_runner.py`, `agy_runner.py`, `diff_gen.py`, `extract.py`, `state.py`, `config.py`, `improve.py`),
   - Interactive REPL & Session (`platodoom/repl.py`, `platodoom/session.py`),
   - Bundle manifest & parity tests (`platodoom/bundle.py`, `bin/platodoom.mjs`, `tests/test_fs015_local_control_plane.py`, `tests/test_fs026_part1_afk_foundation.py`, plus new comprehensive `tests/test_fs026_part2_afk_factory_e2e.py`).

### Non-Negotiable Physical & Architectural Invariants

| Invariant | Exact Enforcement Mechanism |
| :--- | :--- |
| **Zero Idle-Timeout Kill** | `IDLE_TIMEOUT_SECONDS = math.inf` in `sandcastle_engine.py`; `PI_OPENAI_STREAM_IDLE_TIMEOUT_MS="0"` & `PI_STREAM_IDLE_TIMEOUT_MS="0"` in `omp`; `max_time_sec=None` and `socket timeout=None` on Colab `/v1` reads. Cancellation happens strictly via explicit `threading.Event` (`afk off` / `SIGINT` / `SIGTERM` / macOS sleep) with `-pgid` teardown (`<= 15s`). |
| **Zero 1-at-a-Time GPU Lock & Cold-Boot Coalescing** | Module-level `_COLD_BOOT_COALESCE_LOCK` in `platodoom/rsi/omp_runner.py` serializes ONLY cold-boot VM provisioning (0 duplicate boots across parallel threads). Once warm, parallel workers (`max_concurrent_stage_agents >= 2`, `post_turn_score_concurrency >= 2`) dispatch concurrently (`peakConcurrent >= 2`) via Colab `vLLM`/`llama.cpp` server-side continuous batching, each with its own isolated `.omp-agent` directory. |
| **Warm-GPU Borrow & Non-Hijacking** | `ColabEndpointManager.acquire()` borrows `active_session` -> `attached_endpoint` (`colab_endpoint_url`) -> warm session (`allow_leased_switch=False`) in `<= 2s` with a `borrower` lease (`consumer_type="afk"`). Explicit non-`"active"` model conflicting with a live warm session raises `ColabModelMismatchError` naming BOTH requested and served models with `0` hijacks and `0` teardowns. `release()` NEVER calls `runtime.unassign()` on borrowed sessions. |
| **Zero Shadow Catalog / Zero Custom VRAM Math** | `llm_runner.py` and `provider_status.py` delegate `100%` of model lookups, diffusion filtering, and vision checks to `platodoom/catalog.py` (`get_merged_model_catalog`, `resolve_model_profile`, `is_vision_capable_model`). Never introduce any symbol listed in `TestSliceAAntiRegression.FORBIDDEN_SYMBOLS`. |
| **Cost Protection & Pure-AGY Independence** | Default mode is `"platodoom-colab"` (`failover_policy="queue"`): strictly `0` AGY calls across outages, mismatches, vision incompatibility, context overflows, or rate limits (only explicit `"fallback-agy"` routes to AGY, and never on `COLAB_CONTEXT_OVERFLOW`). Pure `"agy"` mode short-circuits with `0 ms` Colab probing and `0` Colab boots. |
| **Hidden Holdout & `QUALITY.md` Isolation** | `holdout-checklist.json` lives strictly at `<afk_home>/holdouts/<repo_id>/<turn_id>/holdout-checklist.json` (`0o700`/`0o600`), verified outside `worktree_path`, `repo.local_path`, and `run_dir` before every build round; NEVER passed to Orchestrator or Stage 1–4 workers. `QUALITY.md` is SHA-anchored before Round 1 and verified immutable in every Stage A (`QualityContractTamperedError`). |
| **Worktree, Git & Scratch Safety** | Every inner-loop and RSI edit executes inside an isolated worktree on a dedicated branch. `main` / `default_branch` and the operator's host working tree remain `100%` untouched. `is_factory_scratch_path` strips `handoff/<run_id>/`, `wayfinder/<run_id>/`, `assets/<run_id>/`, `.agents/`, `.playwright-mcp/`, `.sandcastle/`, `.platodoom/`, and internal auto-specs before stacking (`0` scratch files ever committed). |
| **Anti-Spillover & Secret Canary** | `platodoom/rsi/config.py:is_allowed_worktree_rel_path` deterministically rejects `QUALITY.md` and global personal-taste filenames across all `repo_key`s. All credentials, filtered traces, diffs, and state files persist at `0o600`; outbound secret canary (`assert_no_unredacted_secrets`) aborts with `0` writes/sends and never echoes secret values. |
| **Strict Out-of-Scope Protection** | Zero edits to `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/Desktop/myCastle`, `~/.rsi/`, or stock `.sandcastle/*.md` / `.sandcastle/scan-plan-implement-fs003..026-part1.mts`. |

---

## 2. First-Principles Physical Reality & Latency Model

Before defining modules, we ground all design decisions in the verified local environment and physical budgets:

1. **In-Process Python Execution vs. Subprocess Recursion:**
   - Spawning `platodoom` CLI recursively per control-plane or Sandcastle turn adds `~400–900 ms` startup overhead, duplicates lease bookkeeping, and fragments PGID ownership. Running `ColabEndpointManager` + `llm_runner.py` in-process reduces warm-GPU borrow latency to **5–50 ms** (budget `<= 2.0 s`), enables exact in-process cold-boot coalescing (`threading.Lock`), and preserves single-owner PGID tracking.
2. **Dual-Transport Colab Client (`auto`: `omp` Primary + Direct Stdlib OpenAI `/v1` HTTP):**
   - **Primary (`omp` harness):** When `omp` is present on `PATH` (verified at `/opt/homebrew/bin/omp`), `llm_runner.py` invokes extended `platodoom.rsi.omp_runner.run_omp_rsi_turn(...)` using per-worker isolated `agent_dir` (`<session_dir>/.omp-agent`), zero idle timeout (`PI_OPENAI_STREAM_IDLE_TIMEOUT_MS="0"`), scoped built-in tools (`OMP_READ_ONLY_AUDIT_TOOLS` vs `OMP_WORKTREE_CODING_TOOLS`), scoped MCP allowlist, and `platodoom.vision` normalized images when `vision=True`.
   - **Direct OpenAI `/v1` HTTP Transport (`http` / fallback when `omp` binary is absent from `PATH` or `PLATODOOM_AFK_COLAB_TRANSPORT=http`):** Uses stdlib `http.client` against `<endpoint_url>/chat/completions` with `connect_timeout=10.0s` and `read_timeout=None` (cancellable via `cancel_event` closing the socket cleanly in `< 500 ms`), supporting:
     - Structured JSON responses & OpenAI `tool_calls` execution loop (`read`, `grep`, `glob`, and when `not read_only`: `write`, `edit`, `bash` inside `cwd`/`worktree_path` with `blackboard` shim on `PATH`),
     - Multimodal `image_url` data URIs normalized via `platodoom.vision.normalize_image_attachment(...)` ONLY when `vision=True`,
     - Native `0o600` session transcript persistence (`<run_dir>/platodoom-sessions/<slug>/session.json` + `transcript.jsonl` preserving `100%` verbatim `reasoning_content` CoT) so FS-023/FS-011 extraction works identically on both transports!
   - **Fail-Fast Guarantee:** Neither transport masks Colab outages, model mismatches, vision mismatches, rate limits, or context overflows; all transport/HTTP errors classify into typed `PlatodoomRunnerError` codes.
3. **Playwright Runtime Reality (Verified Locally):**
   - Local probe confirmed Python `playwright` is not preinstalled in `/opt/homebrew/bin/python3` (`ModuleNotFoundError`) and repo `node_modules` has no `playwright` (`package.json` has `"dependencies": {}`), while `ffmpeg` (`/opt/homebrew/bin/ffmpeg`) IS installed.
   - Therefore `gui_runtime.py` + `visual_evidence.py` implement a **Dual-Driver Playwright Adapter**:
     1. Probes `playwright.sync_api` in-process first;
     2. Falls back cleanly to a standalone Node `playwright` driver subprocess (detached `-pgid`, tracked in PGID ledger) when Node `playwright` is discoverable via `NODE_PATH` or `PLATODOOM_PLAYWRIGHT_NODE_MODULES`;
     3. If neither is available: `preflight` passes cleanly when zero `gui` repos are enrolled, flags `gui_browser_runtime: ok=False` with exact install guidance when `gui` repos are enrolled, and Stage B fails closed (`capture_complete=False` -> deterministic `INSUFFICIENT_EVIDENCE`, NEVER `PASS`).
4. **8 GiB Apple Silicon RAM Discipline:**
   - Single-turn coordinator concurrency = `1` heavy job at a time (configurable `scheduling.max_concurrent_heavy_jobs`).
   - Stage 4 GUI testing (`visual-tester`) and Stage B live capture share a single reentrant `with_browser_mutex` (strictly `<= 1` Chromium instance + `<= 1` app server alive at once).
   - Stage A executes first (`< 200 MiB`, `0` browser, `0` LLM) to short-circuit broken builds before launching any browser or Judge.
   - Raw `.webm` recordings are NEVER sent to any LLM; `ffmpeg` extracts compact `3x2` keyframe strips (`<= 512 KiB`) and runs RGB24 blank/frozen checks after Chromium closes.
5. **Fast-Path Status & Preflight Budgets (`< 1.0 s`, `0` LLM, `0` Colab Boots):**
   - `collect_afk_status_snapshot()` reads local JSON files (`settings.json`, `repos.json`, `afk-state.json`, `daemon-status.json`, `afk.lock`, `event-queue.json`, `human-questions.json`, `suggestions.json`, `agy-usage-cache.json`, `quota-queue.json`, `unreviewed-failures.json`, `watermark.json`) + `collect_live_colab_status_summary(..., probe_live=False)` (skipped entirely in pure `"agy"` mode). Total wall time: **< 50 ms** (20x faster than the `1.0 s` budget).
6. **On-Disk Path Truth (Authoritative `platodoom/afk/paths.py`):**
   - Note that Part 1 `paths.py` stores `settings.json`, `repos.json`, and `.env` directly under `<afk_home>/` (not `<afk_home>/config/`). Every Part 2 module MUST obtain all paths exclusively from `resolve_afk_paths(env=...)` and `resolve_rsi_paths(env=...)` — zero hardcoded paths.

---

## 3. End-to-End System Architecture & Dataflow

### 3.1 On-Disk Storage Architecture (Exact Part 1 + Part 2 Layout)

```text
~/.platodoom/                               # Overrideable via PLATODOOM_HOME
├── afk/                                    # Resolved by platodoom/afk/paths.py:resolve_afk_paths() (0o700)
│   ├── settings.json                       # 0o600 — validated global settings (providers, satisfaction_loop, rsi, etc.)
│   ├── repos.json                          # 0o600 — enrolled repos (github_slug optional for local-only repos)
│   ├── .env                                # 0o600 — secret vault (AFK_TELEGRAM_BOT_TOKEN, AFK_GITHUB_WEBHOOK_SECRET, etc.)
│   ├── cloudflared-webhook-creds.json      # 0o600 — isolated factory Cloudflare tunnel credentials
│   ├── cloudflared-webhook.yml             # 0o600 — isolated factory tunnel ingress config
│   ├── state/                              # 0o700
│   │   ├── afk.lock                        # 0o600 — exclusive POSIX flock + PID/PGID/mode JSON metadata
│   │   ├── afk-state.json                  # 0o600 — attempts, round-robin, shipped judge turns, active_turn, paused, chores
│   │   ├── afk-runtime-pids.json           # 0o600 — active POSIX PGID ledger (app servers, preview servers, browsers, workers)
│   │   ├── daemon-status.json              # [PART 2] 0o600 — live daemon state (pid, state, tunnel, webhooks, rss_mib)
│   │   ├── agy-usage-cache.json            # [PART 2] 0o600 — cached `agy usage --json` for 0-network `status`
│   │   ├── event-queue.json                # 0o600 — durable priority EventQueue + delivery dedupe ring
│   │   ├── human-questions.json            # 0o600 — Telegram Q-NNN records + update_offset
│   │   └── suggestions.json                # 0o600 — S-NNN suggestion cards + dismissed fingerprints
│   ├── runs/<turn_id>/                     # Per-turn artifacts: triage, spec-review, visible-seeds/, rounds/round-<N>/,
│   │                                       # stage-a.json, stage-b.json, evidence/, videos/, judge-verdict.json,
│   │                                       # pairwise-verdict.json, platodoom-sessions/, sandcastle-logs/, blackboards/
│   ├── holdouts/<repo_id>/<turn_id>/       # [PART 2] 0o700 — STRICTLY OUTSIDE worktree/repo/run_dir!
│   │   └── holdout-checklist.json          # 0o600 — hidden scenarios H1..Hn (NEVER exposed to Orchestrator/Stage 1-4)
│   ├── worktrees/<repo_id>/<turn_id>/      # [PART 2] Ephemeral isolated git worktree on branch `afk/turn-<turn_id>`
│   └── logs/                               # Daemon, drain, run-spec, and turn logs
│
└── rsi/                                    # Resolved by platodoom/rsi/config.py:resolve_rsi_paths() (0o700; ZERO ~/.rsi/ writes!)
    ├── state/
    │   ├── watermark.json                  # 0o600 — scored_ids + rsi_internal_ids
    │   ├── unreviewed-failures.json        # 0o600 — failed scorer verdicts + [PART 2] turn_failure_events
    │   ├── human-feedback.json             # 0o600 — PR review / unmerged closure / /rsi / judge-disagreement events
    │   ├── resume-queue.json               # 0o600 — deferred sessions for resume
    │   ├── quota-queue.json                # [PART 2] 0o600 — deferred scoring/improve work + provider_cooldowns
    │   └── improve-runs.json               # [PART 2] 0o600 — self-improvement execution history
    └── runs/<run_id>/                      # manifest.json, filtered/*.md (0o600), diffs/*.patch (0o600), scores/, proposals.json

<package_root>/platodoom/afk/prompts/       # [PART 2] Bundled in npm/Python package + RUNTIME_BUNDLE_MANIFEST (176 entries)
├── control-plane/                          # 8 `.md` files (triage, spec, spec-reviewer, orchestrator, exploratory-qa,
│                                           # holdout-planner, satisfaction-judge, judge-pairwise)
└── roles/                                  # 18 allowed Sandcastle role `.md` files (Stages 1-4; 0 banned roles)
```

### 3.2 End-to-End Runtime Dataflow

```mermaid
flowchart TD
    subgraph Ingress["Ingress & CLI/REPL Surfaces"]
        CLI["platodoom afk ... & /afk ...<br/>(afk/cli.py + repl.py + session.py)"]
        TG["Owner-Only Telegram Long-Poll<br/>(telegram_commands.py + human_questions.py)"]
        WH["HMAC Webhook Server + Isolated Tunnel<br/>(webhook_server.py + tunnel.py)"]
        FSW["Local FS Watchers + Chore Ticker<br/>(local_watchers.py + chores.py)"]
    end

    EQ["Durable Priority EventQueue<br/>(event_queue.py)"]
    CLI --> EQ
    TG --> EQ
    WH --> EQ
    FSW --> EQ

    subgraph Daemon["Appliance Daemon & Single-Turn Coordinator (appliance.py + coordinator.py)"]
        PRE["Step 1: Disk Floor + Orphan PGID Sweep +<br/>Due Quota-Queue Drain + Telegram Poll + Quota Gate"]
        SCAN["Step 2-3: Zero-LLM Trigger Scan +<br/>Judge-Turn Feedback Correlation + Fair Selection"]
        SYNC["Step 4a: Branch Sync (Remote OR Local-Only)<br/>+ Isolated Turn Worktree + QUALITY.md Anchor"]
        PRE --> SCAN --> SYNC
    end

    EQ --> PRE

    SYNC -->|"exploratory-qa"| QA["Branch A1: Exploratory QA<br/>(Live Capture + 2/2 Flake Gate -> S-NNN)"]
    SYNC -->|"propose_only chore"| CH["Branch A2: Propose-Only Chore<br/>(Read-Only -> S-NNN, 0 Commits)"]
    SYNC -->|"human-spec"| SR["Branch B1: spec-reviewer<br/>(already-satisfied | ask-human | approved/refined)"]
    SYNC -->|"issue/PR/error/goal/tg/chore"| TR["Branch B2: triage<br/>(ignore | ask-human | propose-feature | needs-spec | run-afk)"]
    TR -->|"needs-spec"| SP["spec role -> internal spec.md"]

    SR -->|"approved/refined"| HP
    TR -->|"run-afk"| HP
    SP --> HP

    subgraph Polish["Step 4c-4d: Best-of-N Satisfaction Polish Loop (polish_loop.py)"]
        HP["holdout-planner (Read-Only)<br/>-> visible-checklist.md + hidden ~/.platodoom/afk/holdouts/..."]
        ORCH["orchestrator (Read-Only)<br/>-> Validated JSON RunConfig (<=18 roles, <=max_agents, global iter cap)"]
        SC["Native Python Sandcastle Engine (sandcastle_engine.py + blackboard.py)<br/>Stages 1->2->3->4 in isolated worktrees (peakConcurrent>=2, 0 idle timeout)"]
        SA["Stage A (0 LLM, 0 Browser, <200 MiB):<br/>QUALITY.md Immutability + Holdout Leak Check + Golden-Test Diff Lock + Build/Test"]
        SB["Stage B (Live Proof, <=180s, 1-Browser Mutex):<br/>GUI (Desktop 1280x720 + Mobile 390x844 + ARIA + ffmpeg 3x2 + blank/frozen)<br/>OR CLI (Isolated tmpdir probes + repeat-run) + optional probe-binder"]
        SCJ["Stage C (3-Layer Read-Only satisfaction-judge):<br/>6 Universal Dimensions + All Holdouts + Anti-Shortcut Audit<br/>(Vision Boundary Checked via catalog.is_vision_capable_model)"]
        PW["Best-of-N Promotion Gate + judge-pairwise<br/>(Zero Holdout Regressions -> Fewer Hard Blocks -> 2-Pass Swapped A/B vs B/A)"]
        REC["orchestrator Recovery (retry | needs-spec | ask-human)"]

        HP --> ORCH --> SC --> SA
        SA -->|"FAIL"| REC
        REC -->|"retry"| SC
        SA -->|"PASS"| SB --> SCJ --> PW
        PW -->|"Not All PASS & round < max"| ORCH
    end

    PW -->|"Best Checkpoint Verified"| STK["Step 4e: git_stacking.py<br/>Strip Scratch -> Squash/Stack onto afk_branch (Remote PR or Local-Only)<br/>NEVER Touches main"]
    STK --> FIN["Step 5 Finally: Unconditional -pgid + Port + MCP Session +<br/>Worktree + Checkpoint Ref Teardown (0 Stray PIDs)"]
    QA --> FIN
    CH --> FIN
    FIN --> RSI["Step 6: Automatic Post-Turn FS-023/FS-011 Outer-Loop RSI<br/>(outer_loop_hook.py -> O(k) extract/filter 0600 -> 1-chat 10-scorer -> Signal-Only Improve)"]
```

---

## 4. Targeted Modifications to Existing Modules (Zero Duplication)

### 4.1 Existing `platodoom/afk/` Modules (6 Edits)

1. **`platodoom/afk/paths.py`**
   - Extend `AfkPaths` frozen dataclass with:
     - `holdouts_dir: Path` (`afk_home / "holdouts"`)
     - `worktrees_dir: Path` (`afk_home / "worktrees"`)
     - `daemon_status_path: Path` (`state_dir / "daemon-status.json"`)
     - `agy_usage_cache_path: Path` (`state_dir / "agy-usage-cache.json"`)
     - `prompts_dir: Path` (`Path(__file__).resolve().parent / "prompts"`)
     - `control_plane_prompts_dir: Path` (`prompts_dir / "control-plane"`)
     - `role_prompts_dir: Path` (`prompts_dir / "roles"`)
   - Update `ensure_afk_layout(...)` to create `holdouts_dir` and `worktrees_dir` with `0o700` permissions.

2. **`platodoom/afk/config_schema.py`**
   - Export constants:
     - `VALID_TRIAGE_VERDICTS = frozenset({"ignore", "ask-human", "propose-feature", "needs-spec", "run-afk"})`
     - `VALID_TASK_CATEGORIES = frozenset({"bug-fix", "qa-finding", "feature-milestone", "chore", "refactor", "docs"})`
     - `VALID_SPEC_REVIEW_OUTCOMES = frozenset({"approved-as-is", "refined-ready", "ask-human", "already-satisfied"})`
     - `VALID_SPEC_SUFFICIENCY = frozenset({"sufficient", "needs-refinement", "ambiguous"})`
     - `VALID_SPEC_INTENTS = frozenset({"feature", "bug-fix", "audit", "refactor", "chore"})`
     - `HOLDOUT_CATEGORIES` (10 categories), `HOLDOUT_SURFACES` (`gui`, `cli`, `api`), `PROBE_KINDS` (`gui_steps`, `cli_commands`, `manual_evidence`), `GUI_STEP_ACTIONS` (12 actions), `CLI_EXPECT_EXIT_VALUES` (`zero`, `nonzero`, `any`), `UNIVERSAL_QUALITY_DIMENSIONS` (6 dimensions), `ALWAYS_APPLICABLE_DIMENSIONS` (first 4), `VALID_DIMENSION_VERDICTS`, `VALID_HOLDOUT_VERDICTS`, `VALID_RECOVERY_ACTIONS`.
   - Append the **9 control-plane JSON schema builders & fail-fast validators** (1:1 parity with `myCastle/afk/config-schema.mjs` L1889–3666):
     1. `build_triage_json_schema()` / `validate_triage_verdict(raw)`
     2. `build_spec_review_json_schema()` / `validate_spec_review_verdict(raw)`
     3. `build_orchestrator_json_schema(...)` / `validate_orchestrator_run_config(raw, ...)` (enforces 18-role allowlist, 4-role + unit-tester exclusion, `max_agents_cap`, global `max_pipeline_iterations_cap`, `<= 2` MCP servers per role, `>= 1` Stage 4 agent, `verification_profile == repo.interface_type`, and prompt existence in `prompts_dir`)
     4. `build_orchestrator_recovery_json_schema(...)` / `validate_orchestrator_recovery_decision(raw, ...)`
     5. `build_exploratory_qa_json_schema()` / `validate_exploratory_qa_output(raw)`
     6. `build_holdout_plan_json_schema()` / `validate_holdout_plan_output(raw)` (validates 5–12 `H\d+` scenarios, 12 GUI step actions, regex compilation on `expect_stdout_regex`/`expect_stderr_regex`, `repeat_count` 1..5)
     7. `build_probe_binding_json_schema()` / `validate_probe_binding_plan(raw)`
     8. `build_satisfaction_judge_json_schema()` / `validate_satisfaction_judge_verdict(raw, expected_holdout_ids=None)` (ordered `rationale_before_verdict` first, zero numeric scores, all 6 universal dimensions, `NOT_APPLICABLE` forbidden on first 4 and on `engineering_and_test_integrity` in `production` tier, mandatory `blocking_findings` for every `BLOCK`/`INSUFFICIENT_EVIDENCE` dimension or holdout, `anti_shortcut_audit`)
     9. `build_pairwise_comparison_json_schema()` / `validate_pairwise_comparison_verdict(raw)` (`winner: A | B | TIE`, `confidence: high | medium | low`)

3. **`platodoom/afk/git_gh.py`**
   - Add stacking & PR primitives (preserving all Part 1 exports):
     - `git_has_remote(repo_path, remote="origin") -> bool` (enables clean local-only repo support!)
     - `git_fetch_ref(repo_path, ref=None, *, timeout_sec=30.0) -> Dict[str, Any]`
     - `list_prs(github_slug, *, state="open", head=None, base=None, limit=10, gh_bin=None) -> List[Dict[str, Any]]`
     - `view_pr_details(github_slug, pr_number, *, gh_bin=None) -> Dict[str, Any]`
     - `create_or_update_cumulative_pr(github_slug, *, head_branch, base_branch, title, body, labels=(), draft=True, gh_bin=None) -> Dict[str, Any]`
     - `rebase_onto_default_branch(*, worktree_path, base_ref) -> Dict[str, Any]` (returns `{ok, conflict_files, stderr}`; aborts rebase cleanly on conflict)
     - `reset_afk_branch_from_default(*, repo_path, afk_branch, default_branch, push=True) -> Dict[str, Any]`
     - `fast_forward_or_merge_onto_branch(*, worktree_path, source_branch_or_sha, commit_msg) -> Dict[str, Any]`
     - `list_recent_failed_deployments(github_slug, *, limit=5, etag=None, gh_bin=None) -> Dict[str, Any]`

4. **`platodoom/afk/project_bootstrap.py`**
   - Import canonical 6-dimension `STARTER_QUALITY_MD` from `platodoom.afk.quality_contract` (replacing the 11-line Part 1 stub) so phone-bootstrapped repos and `ensure_repo_quality_contract` share a single SSOT.

5. **`platodoom/afk/cli.py`**
   - Add lazy `_ensure_part2_handlers_registered()` invoked at the top of `run_afk_cli(...)` registering:
     - `on`, `start` -> `appliance.handle_afk_on_cli` (detached daemon by default with ready-handshake, or `--foreground`, optional `--repo <id>`)
     - `off`, `stop` -> `coordinator.handle_afk_off_cli` (`<= 15s` clean teardown, `--timeout`, `--json`)
     - `drain` -> `coordinator.handle_afk_drain_cli` (`--repo`, `--max-tasks`, `--max-rounds`, `--dry-run`, `--wait-for-human`, `--timeout`, `--json`)
     - `run-once` -> `coordinator.handle_afk_run_once_cli` (`--repo`, `--dry-run`, `--json`)
     - `run-spec` -> `coordinator.handle_afk_run_spec_cli` (`--repo <id> <spec-path>`, `--max-rounds`, `--force`, `--dry-run`, `--json`)
     - Upgraded `status` -> delegates to `coordinator.collect_afk_status_snapshot(...)` (includes daemon state, tunnel/webhook status, live Colab / pure-AGY skip, active turn, queue, `Q-NNN`/`S-NNN`, chores, schedule, RSI watermark/failures/quota-queue, RSS MiB — `< 1.0s`, `0` LLM, `0` Colab boot)
     - Upgraded `preflight` -> validates all 26 bundled prompt files under `platodoom/afk/prompts/`, Playwright + `ffmpeg` readiness when `gui` repos exist, live provider readiness (0 Colab probes in pure `"agy"` mode), `gh`, Telegram, tunnel, `0600` permissions, disk floor (`< 1.0s` local, `0` LLM, `0` Colab boot)
   - Update `_format_afk_help()` to document all 13 commands cleanly.

6. **`platodoom/afk/__init__.py`**
   - Re-export Part 2 public entrypoints (`run_afk_cycle`, `execute_turn_for_signal`, `run_single_spec_turn`, `drain_afk_queue`, `start_afk_daemon`, `stop_afk_daemon`, `collect_afk_status_snapshot`, `run_configured_pipeline`, `ensure_repo_quality_contract`, `generate_dual_checklists`, `run_post_turn_rsi_hook`, `PlatodoomRunnerError`).

### 4.2 Existing `platodoom/rsi/` Modules (7 Targeted Extensions — Zero Duplication)

1. **`platodoom/rsi/omp_runner.py`**
   - Add module-level `_COLD_BOOT_COALESCE_LOCK = threading.Lock()` around cold-boot VM provisioning inside `ColabEndpointManager.acquire(...)` so parallel workers (`peakConcurrent >= 2`) never race to boot duplicate Colab notebooks.
   - Add optional init kwargs to `ColabEndpointManager`: `enable_vision: bool = False`, `consumer_type: str = "rsi"` (passed through to `acquire_endpoint_lease(...)` and `PlatodoomSession(..., enable_vision=self.enable_vision)`).
   - Extend `run_omp_rsi_turn(...)` with backward-compatible optional kwargs:
     - `vision: bool = False`
     - `images: Optional[Sequence[Mapping[str, Any]]] = None`
     - `base_env: Optional[Mapping[str, str]] = None`
     - `mcp_servers: Optional[Sequence[str]] = None`
     - `no_extensions: bool = True`
     - `append_system_prompt: Optional[str] = None`
     and forward them directly to `run_omp_turn(...)`.
   - Add `extract_first_json_object(text: str) -> Optional[Dict[str, Any]]` (or reuse/export balanced JSON object extractor for structured output parsing).

2. **`platodoom/rsi/agy_runner.py`**
   - Add constants `READ_ONLY_DENIED_TOOLS`, `SHELL_DENIED_TOOLS`.
   - Add helpers:
     - `query_agy_usage_json(*, timeout_sec: float = 8.0, cancel_event=None, paths=None) -> Optional[Dict[str, Any]]` (parses `agy usage --json` into normalized `{by_quota_bucket: {"agy-gemini": {min_remaining_fraction, exhausted, reset_at_iso, buckets}}}`).
     - `build_read_only_deny_settings(*, deny_shell: bool = False) -> Dict[str, Any]`
     - `build_mcp_deny_settings(allowed_servers: Sequence[str], all_host_servers: Sequence[str]) -> Dict[str, Any]`
     - `prepare_scoped_mcp_workdir(work_dir: Path | str, allowed_mcp_servers: Sequence[str], *, raw_host_mcp_configs: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` (writes git-excluded `<work_dir>/.agents/mcp_config.json` with `0o600`, adding `.agents/` to `.git/info/exclude` if inside a git repo — NEVER mutates `~/.gemini/config/mcp_config.json`; returns a cleanup callback).
   - Extend `run_agy_stream_json(...)` with backward-compatible optional kwargs: `read_only: bool = False`, `deny_shell: bool = False`, `allowed_mcp_servers: Optional[Sequence[str]] = None`, `fail_on_read_only_violation: bool = False`, `fail_on_mcp_violation: bool = False`, `env: Optional[Mapping[str, str]] = None`. Monitor NDJSON tool-call events live for Layer 2 read-only & MCP allowlist enforcement.

3. **`platodoom/rsi/diff_gen.py`**
   - Add `inspect_golden_test_mutations(patch_content: str) -> Dict[str, Any]` (exact port of `myCastle/rsi/diff-gen.mjs` L253–418 returning `{eroded: bool, deleted_test_files: List[str], skipped_tests: List[Dict], weakened_assertions: List[Dict], violations: List[str]}` using `platodoom.rsi.config.is_test_file_path`).

4. **`platodoom/rsi/extract.py`**
   - Extend `run_extract_stage(...)` with backward-compatible optional keyword arguments:
     - `explicit_session_ids: Optional[Sequence[str]] = None`
     - `explicit_log_paths: Optional[Sequence[str]] = None`
     - `explicit_blackboard_paths: Optional[Sequence[str]] = None`
     - `explicit_platodoom_session_dirs: Optional[Sequence[str]] = None`
     - `extra_session_meta_by_id: Optional[Mapping[str, Mapping[str, Any]]] = None`
   - When any `explicit_*` argument is supplied, execute O(k) targeted discovery directly over those exact session dirs / log files / blackboard files / AGY conversation IDs (skipping full home scans), while STILL applying `100%` of FS-011's native zero-LLM filter (`filter_and_persist_session`), duplicate `.sandcastle/logs/*.log` suppression, 3-pass `secret_guard` scrubbing + fail-fast canary, `0o600` filtered trace + redacted diff output, and merging `extra_session_meta_by_id[sid]` into the manifest session record.

5. **`platodoom/rsi/state.py`**
   - Keep `record_human_feedback_event(...)` return value backward-compatible (`doc`), and add:
     - `record_human_feedback_event_result(event, paths=None) -> Dict[str, Any]` returning `{"recorded": bool, "event_id": str, "doc": doc}`.
     - `record_turn_failure_event(event, paths=None) -> Dict[str, Any]` (`state/unreviewed-failures.json` section `turn_failure_events[]`, deduped by `event_id`, `0o600`).
     - `load_turn_failure_events(paths=None) -> List[Dict[str, Any]]` & `mark_turn_failures_reviewed(run_id, event_ids, paths=None)`.
     - `get_unreviewed_failure_stats(now_epoch=None, paths=None) -> Dict[str, Any]` returning `{distinct_failed_sessions, oldest_failure_age_days, unreviewed_failures, unreviewed_turn_failure_count, unreviewed_turn_failure_events, unreviewed_human_feedback_count, unreviewed_human_feedback_events}`.
     - Quota-queue persistence (`state/quota-queue.json`, `0o600`, cross-process locked): `load_quota_queue`, `enqueue_quota_work`, `get_due_quota_work`, `dequeue_quota_work`, `record_provider_cooldown`, `is_provider_in_cooldown`, `get_earliest_quota_reset`.
     - Improve-run history (`state/improve-runs.json`, `0o600`): `record_improve_run`, `load_last_improve_run`.

6. **`platodoom/rsi/config.py`**
   - In `is_allowed_worktree_rel_path(repo_key, rel_path)` (L722), add a **universal anti-spillover denylist** evaluated BEFORE any per-repo allow rule:
     - Reject any path whose basename is `quality.md` (`QUALITY.md` anywhere in the tree is strictly operator-owned — `0` edits allowed).
     - Reject any global personal-taste / preference filename (`taste.md`, `personal-taste.md`, `global-taste.md`, `user-taste.md`, `aesthetic-preferences.md`, `style-preferences.md`, `design-taste.md`, or regex `(?:^|/)(?:personal[-_]?taste|global[-_]?taste|user[-_]?taste|taste)\.md$`).

7. **`platodoom/rsi/improve.py`**
   - Accept optional `human_feedback_events` and `turn_failure_events` in `score_index` (or kwargs) so when human PR feedback contradicts a Judge-`PASS` build, the correlated Judge conversation transcript, verdict path, and evidence dir are included in the Step 3 prompt context and marked reviewed (`mark_human_feedback_processed` + `mark_turn_failures_reviewed`) upon completion.

### 4.3 Interactive REPL, Session & Runtime Bundle Manifest (4 Edits)

1. **`platodoom/repl.py`**
   - In `/auth` handler (`L2518`), check if `cmd_arg` starts with `telegram` or `afk` (via `shlex.split`): if so, delegate directly to `platodoom.afk.onboarding:run_auth_afk_cli(auth_argv, input_fn=read_line, output_fn=output_fn, env=...)` and `continue`.
   - Add `elif cmd_root == "/afk":` immediately after `/rsi` (`L2689`), parsing `shlex.split(cmd_arg)` (default `["--help"]`) and invoking `platodoom.afk.cli:run_afk_cli(afk_argv, active_session=session, output_fn=output_fn, env=afk_env)` with clean `KeyboardInterrupt` handling returning to the REPL.
   - Add `/afk` to the welcome footer (`L1520`).

2. **`platodoom/session.py`**
   - Add `"/afk"` to `BUILTIN_SLASH_COMMANDS` (`L98–130`).
   - In `handle_slash_command(...)`, handle `/afk ...` (calling `platodoom.afk.cli:run_afk_cli` capturing output via buffer `output_fn`) and `/auth telegram|afk ...` (calling `platodoom.afk.onboarding:run_auth_afk_cli`).
   - Document `/afk <on|off|status|preflight|drain|run-once|run-spec|telegram|provider|repos|schedule|tools|setup>` and `/auth telegram` in `/help` (`L7079–7105`).

3. **`platodoom/bundle.py` & `bin/platodoom.mjs`**
   - Append all **16 new Python modules** under `platodoom/afk/` and all **26 bundled prompt `.md` files** under `platodoom/afk/prompts/` in **identical sorted order** to `RUNTIME_BUNDLE_MANIFEST` in BOTH files (`134 + 16 + 26 = 176` entries).

4. **Existing Parity Test Updates**
   - Update hardcoded `134` length assertion to `176` in `tests/test_fs015_local_control_plane.py:130` and `tests/test_fs026_part1_afk_foundation.py:1432` (preserving every zero-shadow-catalog and zero-VRAM-math assertion verbatim). Note: check `tests/test_fs024_terminal_ux_and_routing.py:1347` (historically pinned at `95`) and update to `>= 95` or `176` only if included in test runs so there are zero false failures.

---

## 5. Discrete New Part 2 Modules & Exact Function Responsibilities (16 Modules)

### Module 1: `platodoom/afk/llm_runner.py`
**Purpose:** Single unified multi-provider LLM execution layer (`platodoom-colab`, `hybrid`, `agy`) enforcing catalog vision boundaries, warm-GPU borrowing, cold-boot coalescing, zero idle timeouts, read-only/deny-shell/MCP-allowlist enforcement, secret canary checks, and bounded 1-turn structured JSON repair.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility & Error Behavior |
| :--- | :--- | :--- | :--- |
| `PlatodoomRunnerError(RuntimeError)` | `message`, `code`, `is_colab_unavailable`, `is_model_mismatch`, `is_vision_mismatch`, `is_context_too_large`, `is_quota_exhausted`, `requested_model`, `served_models`, `session_slug`, `session_dir`, `reset_at_iso`, `mcp_violations`, `read_only_violations` | Typed exception with redacted message | Canonical failure codes: `COLAB_UNAVAILABLE`, `COLAB_MODEL_MISMATCH`, `COLAB_VISION_MISMATCH`, `COLAB_CONTEXT_OVERFLOW`, `COLAB_RATE_LIMIT`, `MCP_ALLOWLIST_VIOLATION`, `READ_ONLY_VIOLATION`, `PLATODOOM_EXEC_ERROR`. |
| `get_shared_colab_endpoint_manager(...)` | `model_alias`, `workspace_dir`, `settings`, `active_session`, `enable_vision`, `env`, `logger` | `ColabEndpointManager` | Thread-safe process-wide registry sharing `ColabEndpointManager` instances per `(model_key, colab_endpoint_url, enable_vision, env_home)` so warm leases and cold-boot coalescing span parallel stage workers and post-turn RSI. Never instantiated in pure `"agy"` mode. |
| `release_shared_colab_endpoint_managers()` | none | `None` | Releases ONLY AFK borrower leases on `afk off` / coordinator exit; never tears down borrowed interactive notebooks. |
| `resolve_role_dispatch_target(...)` | `role`, `settings`, `repo`, `default_agy_model`, `requires_vision=False`, `cancel_event=None`, `env=None`, `active_session=None` | `Dict` (`provider`, `model`, `target_id`, `enable_vision`, `routed_from`, `route_reason`, `effective_provider`) | Resolves effective provider for a control-plane or Sandcastle role. Short-circuits in pure `"agy"` (`0` Colab probes). Queries `catalog.is_vision_capable_model(resolved_model)` BEFORE any image dispatch: routes to AGY ONLY in `"hybrid"` or `"fallback-agy"`; raises `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)` in strict `"platodoom-colab"` (`fail-fast` / `queue`) with `0` AGY calls. |
| `compute_orchestrator_allowed_models(...)` | `settings`, `repo`, `env=None` | `Dict` (`allowed_models: List[str]`, `allowed_model_set: Set[str]`, `default_stage_model: str`) | Returns the exact legal model IDs the Orchestrator may assign in `stage_models` (in `"platodoom-colab"`: `["platodoom:<model>"]` + `"active"`; in `"agy"`: `VALID_AGY_MODELS`; in `"hybrid"`: both). |
| `extract_json_from_response(text)` | `text: str` | `Optional[Dict[str, Any]]` | Parses direct JSON, fenced ````json` blocks, or last balanced top-level `{...}` respecting string escapes. |
| `run_colab_turn(...)` | `prompt`, `model`, `cwd`, `run_dir`, `session_label`, `read_only`, `deny_shell`, `enable_vision`, `image_paths`, `add_dirs`, `allowed_mcp_servers`, `resume_session_id`, `settings`, `active_session`, `cancel_event`, `env`, `logger` | `Dict` (`ok`, `response_text`, `reasoning`, `session_slug`, `session_dir`, `active_model`, `read_only_violations`, `mcp_violations`) | Runs secret canary on prompt, acquires `EndpointContext` via shared `ColabEndpointManager` (warm borrow `<= 2s` or coalesced cold boot), enforces vision gate + `platodoom.vision.normalize_image_attachment` for `image_paths`, executes via `run_omp_rsi_turn` (or direct OpenAI `/v1` HTTP tool/JSON client when `omp` absent or `PLATODOOM_AFK_COLAB_TRANSPORT=http`), persists `0o600` session dir (`session.json` + `transcript.jsonl`), and classifies transport/429/context-length/model-mismatch into typed `PlatodoomRunnerError`. |
| `run_structured_control_plane_turn(...)` | `prompt`, `model`, `role`, `settings`, `repo`, `requires_vision`, `image_paths`, `schema_obj`, `validate_fn`, `add_dirs`, `cwd`, `run_dir`, `allowed_mcp_servers`, `read_only`, `deny_shell`, `fail_on_read_only_violation`, `timeout_sec`, `cancel_event`, `active_session`, `env`, `logger`, `label` | `Dict` (`parsed`, `conversation_id`, `repaired`, `raw_response_text`, `read_only_violations`, `provider`, `model_used`, `session_dir`, `routed_from`, `route_reason`, `fallback_from`, `fallback_reason`) | Dispatches via `resolve_role_dispatch_target`, runs AGY (`run_agy_stream_json`) or Colab (`run_colab_turn`), validates JSON via `validate_fn`, executes **at most 1** `--resume` repair turn on schema validation error, raises `ControlPlaneOutputError` if repair also fails. Fails over to AGY ONLY when `failover_policy == "fallback-agy"` AND `not err.is_context_too_large`. |
| `run_agentic_stage_turn(...)` | `role`, `prompt`, `model_target`, `worktree_path`, `log_path`, `run_dir`, `allowed_mcp_servers`, `read_only`, `requires_vision`, `settings`, `repo`, `extra_env`, `active_session`, `cancel_event`, `logger` | `Dict` (`ok`, `conversation_id`, `provider`, `model_used`, `session_dir`, `routed_from`, `mcp_violations`, `response_text`) | Executes one Sandcastle Stage 1–4 worker turn inside its isolated worktree with **zero idle timeout**, scoped MCP allowlist, and live provider attribution. |

---

### Module 2: `platodoom/afk/quality_contract.py`
**Purpose:** Single Source of Truth for operator-owned `QUALITY.md` parsing, safe provisioning, and fail-fast immutability enforcement.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `QualityContractError` / `QualityContractTamperedError` | `message`, `quality_path`, `code` | Typed exceptions | Raised on invalid path/symlink escape or any agent modification to `QUALITY.md`. |
| `STARTER_QUALITY_MD` | constant `str` | Canonical 6-dimension markdown | Genre-free starter contract (`Quality Tier: production \| prototype`, Judge Verdict Rules, 6 Universal Standards referencing `platodoom afk tools`, Operator-Managed Direction). Re-imported by `project_bootstrap.py`. |
| `parse_quality_contract(markdown_text)` | `markdown_text: str` | `Dict` (`quality_tier`, `verify_commands`, `direction`, `line_count`, `has_custom_direction`) | Parses `QUALITY.md` strictly read-only without mutating content. |
| `ensure_repo_quality_contract(worktree_path, quality_rel_path="QUALITY.md", logger=None)` | `worktree_path: Path \| str`, `quality_rel_path: str` | `Dict` (`quality_path`, `quality_rel_path`, `provisioned`, `sha256`, `quality_anchor_sha`, `parsed`, `raw_text`) | Validates regular file inside worktree (blocks path traversal & escaping symlinks). If present, reads verbatim and records `sha256` + `HEAD` as `quality_anchor_sha`. If absent, writes `STARTER_QUALITY_MD` and commits ONLY `quality_rel_path` on the turn branch so subsequent `git reset --hard` preserves it. |
| `verify_quality_contract_immutable(worktree_path, expected_sha256, quality_rel_path="QUALITY.md")` | `worktree_path`, `expected_sha256: str`, `quality_rel_path: str` | `Dict` (`intact: True`, `sha256`) | Re-hashes `QUALITY.md` on disk and verifies `git status --porcelain -- <quality_rel_path>`. Raises `QualityContractTamperedError` on ANY modification, deletion, or symlink swap! |

---

### Module 3: `platodoom/afk/holdout_checklist.py`
**Purpose:** Generates paired Visible Goals Checklist + Hidden Out-of-Repo Holdout Checklist with mathematical path-isolation guarantees.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `HoldoutIsolationError` | `message`, `holdout_path`, `code`, `leaking_paths` | Typed exception | Fail-fast breach error if a holdout path ever enters a repo, worktree, `run_dir`, or coding-visible text. |
| `resolve_holdout_dir(repo_id, turn_id, paths=None)` / `resolve_holdout_path(...)` | `repo_id`, `turn_id`, `paths` | `Path` | Resolves `<afk_home>/holdouts/<repo_id>/<turn_id>/holdout-checklist.json`. |
| `assert_holdout_outside_repo(holdout_path, worktree_path, repo_local_path=None, run_dir=None, paths=None)` | Paths | `Dict` (`ok: True`, `canonical_holdout_path`) | Canonicalizes via `os.path.realpath` (defeating `/var -> /private/var` symlink aliasing) and proves `holdout_path` is strictly inside `paths.holdouts_dir` and strictly outside `worktree_path`, `repo_local_path`, and `run_dir`. |
| `assert_no_holdout_leak_in_worktree(worktree_path, holdout_path=None, holdout_id=None, base_sha=None, paths=None)` | Worktree + holdout metadata | `Dict` (`ok: bool`, `leaking_paths: List[str]`, `reason: Optional[str]`) | Scans `git status --porcelain -uall` and `git diff --name-only <base_sha>` for forbidden holdout filenames or holdout path/ID strings (`<= 256 KiB` text scan). |
| `assert_visible_text_clean_of_holdout(text, holdout_path, holdout_dir=None, paths=None)` | Coding-visible text | `Dict` (`ok: True`) | Raises `HoldoutIsolationError` if any visible seed, checklist, or polish brief leaks private holdout paths. |
| `generate_dual_checklists(...)` | `repo`, `signal`, `triage`, `spec_path`, `quality_contract`, `worktree_path`, `run_dir`, `turn_id`, `settings`, `active_session`, `cancel_event`, `paths`, `logger` | `Dict` (`visible_checklist_path`, `holdout_dir`, `holdout_path`, `holdout_checklist`, `conversation_id`, `provider`, `model_used`) | Runs `holdout-planner` strictly read-only (`prompts/control-plane/holdout-planner.md`), validates 5–12 scenarios via `validate_holdout_plan_output`, writes `visible-checklist.md` inside `run_dir/visible-seeds/` (verified clean of holdout paths) and `holdout-checklist.json` inside `0o700` `holdouts_dir` with `0o600` perms. |
| `load_holdout_checklist(holdout_path)` / `append_holdout_regression_checks(holdout_path, new_checks, round_num)` | Holdout path & checks | Validated `HoldoutChecklist` dict | Loads `holdout-checklist.json` and atomically (`0o600`) appends Judge-discovered regression checks as `H<next>` scenarios for subsequent rounds. |

---

### Module 4: `platodoom/afk/static_preview_server.py`
**Purpose:** Zero-dependency stdlib Python static HTTP server (`python3 -m platodoom.afk.static_preview_server --root <dir> --host 127.0.0.1 --port <port>`) for bootstrap/static GUI repos lacking a bundler dev server.

| Function / Class | Inputs | Outputs | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `StaticPreviewHandler` | HTTP `GET`/`HEAD` requests | `200`/`403`/`404` responses | Serves files from `--root` with strict `realpath` traversal block, accurate MIME types (`.html`, `.js`, `.mjs`, `.css`, `.svg`, `.png`, `.json`, `.wasm`), `Cache-Control: no-store`, and SPA `index.html` fallback for extensionless routes. |
| `serve_static_preview(root_dir, host="127.0.0.1", port=0)` / `main(argv)` | CLI args / params | Prints `READY http://127.0.0.1:<port>` & serves until `SIGTERM`/`SIGINT` | Graceful shutdown on `SIGTERM`/`SIGINT` with `SO_REUSEADDR` and `0` lingering sockets. |

---

### Module 5: `platodoom/afk/gui_runtime.py`
**Purpose:** Live app/preview lifecycle, 1-browser concurrency mutex, Stage A fast deterministic runner, CLI isolated live probes, Playwright click-through suite, and 2/2 flake quarantine. Reuses `platodoom/afk/process_groups.py` for all `-pgid` spawn/teardown!

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `PortCollisionError` / `AppStartupError` | `message`, `port`, `holder_info` | Typed exceptions | Distinguishes host port collision from app boot failure. |
| `with_browser_mutex(fn)` | Context manager / callable | Result of `fn` | Reentrant thread-local concurrency-1 lock ensuring `<= 1` headless Chromium runs across Stage 4 `visual-tester` and Stage B capture (8 GiB RAM discipline). |
| `check_port_availability(port)` / `allocate_ephemeral_port()` | `port: int` | `Dict` (`available`, `port`, `holder`) / `int` | Probes both IPv4 `127.0.0.1` and IPv6 `::1` bindability; allocates ephemeral port cleanly. |
| `discover_bootstrap_runtime(repo, worktree_path)` | `repo`, `worktree_path` | `Dict` (`verify_commands`, `test_command`, `start_command`, `readiness_url`, `port`, `supports_ephemeral_port`, `is_static_preview`, `cli_entrypoint`) | Non-mutating auto-discovery for `package.json` scripts (`build`, `typecheck`, `lint`, `test`, `dev`/`preview`), `pyproject.toml`/`pytest`/`unittest`, static `index.html`/`dist/` (wiring `python3 -m platodoom.afk.static_preview_server`), and CLI entrypoints. |
| `start_and_wait_for_app(repo, worktree_path, run_dir, cancel_event=None, *, turn_id=None, runtime_override=None, paths=None, logger=None)` | Repo + worktree + runtime config | `Dict` (`handle: ProcessGroupHandle`, `url: str`, `port: int`, `log_path: str`, `startup_ms: int`) | Allocates ephemeral port (when supported) or checks configured port, spawns via `process_groups.spawn_detached_process_group(...)` (registered in PGID ledger), polls `readiness_url` until HTTP `2xx/3xx` or child crash (fail-fast immediately on non-zero child exit!), tears down `-pgid` automatically on startup failure or `cancel_event`. |
| `run_stage_a_fast_commands(repo, worktree_path, quality_contract, run_dir, cancel_event=None, logger=None)` | Repo + worktree + `QUALITY.md` commands | `Dict` (`passed: bool`, `commands_run: List[Dict]`, `failure_stage`, `failure_reason`, `failing_output`, `build_completed_at_ms`) | Runs build/check/lint/unit commands sequentially in isolated process groups (`0` browsers, `0` LLM), enforcing clean `-pgid` teardown and capturing bounded logs. |
| `run_cli_verification(...)` / `run_cli_live_probes(repo, worktree_path, holdout_scenarios, round_dir, cancel_event=None, logger=None)` | CLI repo + holdout `cli_commands` | `Dict` (`passed`, `results`, `unmatched_scenarios`, `evidence_path`, `cli_help_output`) | Executes each CLI holdout command (`repeat_count` 1..5) in an isolated temp dir when `isolated_tmp_cwd=True`, checks exit code (`zero`/`nonzero`/`any`), compiles/matches `expect_stdout_regex` & `expect_stderr_regex`, writes `cli-probes.json` (`0o600`), and captures `--help` surface for optional `probe-binder`. |
| `run_playwright_click_through_suite(url, evidence_dir, cancel_event=None, logger=None)` | Live URL | `Dict` (`ok`, `interactions_tested`, `console_errors`, `page_errors`, `failed_requests`) | Smoke-clicks visible non-destructive interactive controls under `with_browser_mutex`, verifying zero uncaught console/page/5xx errors. |
| `run_with_flake_quarantine(run_once_fn)` | Callable returning `{ok, ...}` | `Dict` (`confirmed_defect: bool`, `flaky: bool`, `attempts: List[Dict]`) | Runs once; if it fails, immediately retries once to distinguish `1/2` flake from `2/2` confirmed defect (used by Exploratory QA & Stage B). |

---

### Module 6: `platodoom/afk/visual_evidence.py`
**Purpose:** Single-browser multi-viewport GUI evidence capture, blank/frozen frame detection, 3x2 failure keyframe strip extraction, bounded telemetry, and TTL/LRU retention pruning.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `detect_playwright_runtime(env=None)` | `env` | `Dict` (`available: bool`, `driver: "python" \| "node" \| None`, `detail: str`, `ffmpeg_bin: Optional[str]`) | Fast `< 150ms` probe checking `playwright.sync_api` first, then Node `playwright`, plus `ffmpeg`. Used by `preflight` and Stage B. |
| `build_bounded_telemetry_payload(raw_events)` | `raw_events: Sequence[Dict]` | `Dict` (`events`, `total_count`, `dropped_count`, `error_count`, `truncated`) | Enforces `<= 200` entries and `<= 32 KiB` serialized JSON, prioritizing `pageerror`, `requestfailed`, `http_error` (`>= 400`), and `console.error`. |
| `inspect_screenshot_blank_or_solid(image_path, ffmpeg_bin=None)` | PNG/JPG path | `Dict` (`blank_or_solid: bool`, `std_dev: float`, `dominant_ratio: float`, `detail: str`) | Uses `ffmpeg` (scaled to `160x90` `rgb24`) to compute RGB standard deviation and dominant-color coverage, catching white/black/blank screens deterministically. |
| `inspect_video_frozen_frames(video_path, ffmpeg_bin=None)` | `.webm` path | `Dict` (`frozen: bool`, `frame_count: int`, `mean_diff: float`, `detail: str`) | Uses `ffmpeg` at 4 fps `160x90` `rgb24` to compute inter-frame delta, flagging frozen/unresponsive apps. |
| `extract_failure_keyframe_strip(video_path, out_path, *, max_bytes=524_288, ffmpeg_bin=None)` | `.webm` path + output path | `Dict` (`ok: bool`, `strip_path: Optional[str]`, `byte_size: int`) | Two-pass `ffmpeg` tile (`3x2` grid) capped at `<= 512 KiB` (480px PNG first, falling back to q4 JPEG if oversized). Raw video is NEVER passed to LLMs. |
| `capture_multi_viewport_evidence(...)` | `url`, `evidence_dir`, `video_dir`, `holdout_scenarios`, `cancel_event`, `logger` | `Dict` (`desktop_before_path`, `desktop_after_path`, `mobile_before_path`, `mobile_after_path`, `keyframe_strip_paths`, `console_network_log_path`, `blank_frozen_report_path`, `desktop_aria_snapshot_path`, `mobile_aria_snapshot_path`, `interactive_controls`, `holdout_step_results`, `unmatched_scenarios`, `mobile_overflow_px`, `broken_images`, `capture_complete`) | Runs inside `with_browser_mutex`: opens **1 shared headless Chromium**, visits Desktop `1280x720` (captures `desktop-before.png`, records transient `.webm`, audits interactive controls + ARIA snapshot, executes declarative GUI holdout steps, captures `desktop-after.png`), switches to Mobile `390x844` (captures `mobile-before.png` / `mobile-after.png`, audits horizontal overflow & broken `<img>` elements + ARIA snapshot), closes Chromium completely, then runs parallel `ffmpeg` blank/frozen checks + 3x2 strip extraction. Supports both Python `playwright.sync_api` and Node fallback driver cleanly. |
| `capture_playwright_evidence(...)` | Exploratory QA / single-page capture args | Visual evidence bundle dict | Lightweight single-capture entrypoint for `exploratory-qa`. |
| `prune_retention_artifacts(settings, paths=None, logger=None)` | `settings`, `paths` | `Dict` (`deleted_videos`, `freed_bytes`, `pruned_worktrees`) | Enforces `retention.video_retention_days` TTL, `retention.max_video_dir_gib` LRU eviction, merged PR artifact cleanup, and orphaned worktree sweep. |

---

### Module 7: `platodoom/afk/blackboard.py`
**Purpose:** Native Python `ThreadingHTTPServer` implementing the exact Sandcastle Blackboard HTTP protocol + standalone CLI (`python3 -m platodoom.afk.blackboard <cmd>`) replacing `myCastle/engine/sandcastle-engine.mts:BlackboardServer` and `myCastle/bin/blackboard`.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `BlackboardServer` | `run_id`, `participants: Sequence[str]`, `conditional_agents: Sequence[str]`, `log_dir: Path`, `on_wake_conditional: Optional[Callable[[str], None]]` | Thread-safe HTTP server (`127.0.0.1:0` -> `.url`, `.events_path`, `.snapshot_path`, `.start()`, `.stop()`) | Implements all 8 HTTP endpoints with `threading.Condition` long-poll wakeup: `POST /api/finding`, `POST /api/request` (wakes conditional target or rejects disabled target with `409 TARGET_DISABLED_UNFULFILLABLE`), `POST /api/claim` (request claim OR exclusive file/scope claim returning `409 FILE_CLAIM_CONFLICT`), `POST /api/reply`, `GET /api/read` (supports `since`, `wait`, `timeout`), `GET /api/wait-request`, `GET /api/wait-scanners`, `POST /api/done` (enforces `409 REJECTED_OBLIGATIONS` if unread peer entries or open requests targeting agent remain). Appends every event atomically to `<log_dir>/<run_id>-events.ndjson` and writes debounced atomic `<log_dir>/<run_id>-blackboard.json` (`0o600`). |
| `bootstrap_shims(repo_dir: Path \| str) -> Dict[str, Path]` | `repo_dir` | `{"shim_bin_dir": Path, "blackboard_shim": Path, "context_manifest_shim": Path}` | Writes executable `.sandcastle/bin/blackboard` invoking `exec "<sys.executable>" -m platodoom.afk.blackboard "$@"` (and `.sandcastle/bin/context-manifest`), ensuring `.sandcastle/` is in `.git/info/exclude` (never committed). |
| `main(argv)` (CLI entrypoint) | `read`, `post-finding`, `post-request`, `claim`, `reply`, `done`, `wait-request`, `wait-scanners` | Formatted Blackboard ledger stdout + exit code (`0` on ok, `1` on conflict/obligation error) | Reads `BLACKBOARD_URL` and `BLACKBOARD_AGENT` env vars, speaks HTTP JSON to `BlackboardServer`, returns human-readable delta matching exact format expected by all 18 Sandcastle role prompts. |

---

### Module 8: `platodoom/afk/sandcastle_engine.py`
**Purpose:** Native Python 18-role Sandcastle Inner-Loop Engine (Stages 1–4) with strict worktree isolation, parallel execution (`peakConcurrent >= 2`), ZERO idle timeout, manifest gating, synthesized stage bridges, fail-closed validation parsing, and deterministic `-pgid` / worktree / MCP cleanup.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `IDLE_TIMEOUT_SECONDS = math.inf` | constant | `inf` | Explicitly removes idle-timeout kills (0 idle aborts, 0 instant `t=0s` aborts, 0 32-bit timer overflows). |
| `EngineConfigError` / `AfkInvariantError` | `message` | Typed exceptions | Fail-fast configuration / invariant violation errors. |
| `validate_run_config(raw_config, *, prompts_dir, repo_dir, host_mcp_servers, allowed_models, provider_mode, afk_mode=True, max_pipeline_iterations_cap=1, max_agents_cap=18)` | RunConfig dict + bounds | Validated `RunConfig` dict | Delegates to `validate_orchestrator_run_config(...)`; additionally checks `seed_path` readability and enforces `afk_mode=True` invariants (bans `planning-coordinator`, `implementation-coordinator`, `verification-coordinator`, `branch-merger`, unit `*-tester`; caps `len(enabled_agents) <= max_agents_cap`; enforces global `max_pipeline_iterations <= max_pipeline_iterations_cap`; requires `>= 1` Stage 4 agent). |
| `ensure_worktree(branch, repo_dir, base_ref)` / `teardown_worktree(...)` / `merge_into(...)` / `commit_leftovers(...)` | Git worktree params | `Path` / `bool` | Creates isolated worktree at `<repo_dir>/.sandcastle/worktrees/<sanitized_branch>`, cleans transient artifacts (`.agents/`, `.sandcastle/`, `.platodoom/`), commits leftover stage edits cleanly, merges agent branches into `agent/plan-<run_id>` with git-lock retry and conflict reporting, NEVER mutates `main`. |
| `assert_stage_manifest(worktree_dir, manifest_rel_path)` / `sync_relative_files_between_worktrees(...)` / `ensure_synthesized_stage_bridge(stage_num, run_id, seed_path, plan_branch, repo_dir, ownership_notes)` | Stage outputs | `List[str]` / `None` | Verifies required `handoff/<run_id>/<role>.txt` manifest exists & lists non-empty outputs; synthesizes bridge artifacts (e.g., `wayfinder/<run_id>/refined-specification.md` if `spec-refiner` omitted) so downstream stages always receive complete inputs. |
| `parse_validation_verdict(report_path)` | `Path` to `validation-report.md` | `Dict` (`passed: bool`, `status: "PASS" \| "FAIL" \| "MISSING"`, `summary: str`) | Fail-closed parser: returns `passed=True` ONLY when `wayfinder/<run_id>/validation-report.md` exists and declares explicit `STATUS: PASS`. |
| `run_discovery_session(...)` / `run_planning_session(...)` / `run_implementation_session(...)` / `run_testing_session(...)` | Stage config, `BlackboardServer`, `ThreadPoolExecutor` (`max_workers=max_concurrent_stage_agents`) | Stage results & validation verdict | Runs enabled roles for Stages 1, 2, 3, 4 in parallel isolated worktrees (`peakConcurrent >= 2` whenever `>= 2` stage roles are enabled and `max_concurrent_stage_agents >= 2`; Stage 4 GUI capped at `min(2, max_concurrent_stage_agents)` + `with_browser_mutex`). Loads role prompts strictly from `platodoom/afk/prompts/roles/<role>.md` with `{{BRANCH}}`, `{{RUN_ID}}`, `{{SEED_PATH}}` rendered + `append_tool_discovery_hint`. |
| `run_configured_pipeline(run_config, *, repo_dir, run_id, base_branch="HEAD", settings, repo, run_dir, active_session=None, cancel_event=None, task_runner=None, logger=None)` | Validated config + runtime context | `EnginePipelineResult` dict (`run_id`, `plan_branch`, `validation_passed`, `validation_status`, `iterations_run`, `log_paths`, `blackboard_log_paths`, `agent_conversation_ids`, `mcp_violations`, `platodoom_session_dirs`, `provider_attribution`, `remediation_spec_path`) | Top-level inner-loop pipeline runner. Loops `1..max_pipeline_iterations`, boots per-stage `BlackboardServer`, runs Stages 1->2->3->4, re-branches cleanly on iteration > 1 via `prepare_plan_branch_for_next_iteration`, and unconditionally cleans all stage worktrees, active PGIDs, and MCP turn sessions in `finally`. Never runs Stage 5 `branch-merger` in AFK mode. |

---

### Module 9: `platodoom/afk/control_plane.py`
**Purpose:** All control-plane stages (`triage`, `spec`, `spec-reviewer`, `orchestrator`, `orchestrator-recovery`, `exploratory-qa`) plus bundled prompt template loading and terminal triage verdict handling.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `ControlPlaneOutputError` | `message`, `conversation_id`, `cause` | Typed exception | Raised if structured JSON fails schema validation after bounded 1-turn repair. |
| `is_transient_infra_error(err_or_text)` | Error / string | `bool` | Classifies transient DNS/WiFi/TLS/502/503/504 hiccups (so they never penalize task attempt counters or trigger outer RSI). |
| `load_control_plane_prompt(name, paths=None)` / `render_prompt_template(template_text, variables)` | Prompt name + dict | Rendered prompt string | Loads strictly from `platodoom/afk/prompts/control-plane/<name>.md` (zero `myCastle` dependency) and fails fast if any unresolved `{{PLACEHOLDER}}` remains. |
| `build_control_plane_child_env(worktree_path, run_dir, turn_id, env=None)` | Paths + `turn_id` | Sanitized child env dict | Calls `platodoom.afk.tools.env_wiring.build_agent_child_env(...)` setting `AFK_TOOLS_TURN_STATE` & `PLATODOOM_AFK_HOME`. |
| `run_triage_stage(...)` | `signal`, `repo`, `worktree_path`, `run_dir`, `turn_id`, `human_answers`, `quality_contract`, `settings`, `active_session`, `cancel_event`, `logger` | `Dict` (`verdict`, `conversation_id`, `provider`, `model_used`, `session_dir`, `verdict_path`, `repaired`) | Read-only triage gatekeeper (`prompts/control-plane/triage.md`) -> `validate_triage_verdict`. |
| `handle_triage_terminal_verdict(...)` | `verdict` (`ignore \| ask-human \| propose-feature`), `signal`, `repo`, `settings`, `run_dir`, `logger` | `Dict` (`action`, `question`, `suggestion`, `telegram_delivered`) | `ignore`: marks skipped; `ask-human`: records blocked + calls `escalate_task_to_human` (`Q-NNN`); `propose-feature`: publishes `S-NNN` Suggestion Card. |
| `run_spec_stage(...)` | `signal`, `triage`, `repo`, `worktree_path`, `run_dir`, ... | `Dict` (`spec_path`, `spec_rel_path`, `conversation_id`, `provider`, `model_used`, `session_dir`) | Runs `prompts/control-plane/spec.md` ONLY when `triage.verdict == "needs-spec"`; writes implementation-free internal spec to `visible-seeds/internal-spec.md`. |
| `run_spec_review_stage(...)` | `signal`, `repo`, `worktree_path`, `run_dir`, `original_spec_text`, `spec_rel_path`, `is_revision`, `prior_shipped`, `human_answers`, `quality_contract`, ... | `Dict` (`verdict`, `seed_path`, `conversation_id`, `provider`, `model_used`, `session_dir`) | Runs `prompts/control-plane/spec-reviewer.md` strictly read-only for `human-spec` signals -> `validate_spec_review_verdict`. Preserves human spec verbatim + appends `refinement_addendum` when `refined-ready`. |
| `run_orchestrator_stage(...)` / `run_orchestrator_recovery_stage(...)` | Spec + visible checklist + `QUALITY.md` + `host_mcp_servers` + failure context (for recovery) | `Dict` (`run_config`, `config_path`, `conversation_id`, ...) / (`action`, `diagnosis`, `human_note`, `run_config`, ...) | Produces validated JSON `OrchestratorRunConfig` (ZERO `.mts` script generation!) bounded by `max_agents_cap` (`1..18`, honoring inline `--agents` override > repo cap > global cap) and global `max_pipeline_iterations_cap` (`1..3`). Never receives `holdout_path`. |
| `run_exploratory_qa_turn(...)` | `repo`, `worktree_path`, `run_dir`, `turn_id`, `settings`, ... | `Dict` (`confirmed_bugs`, `proposals`, `visual_bundle`, `visual_bundle_dir`, `conversation_id`, `provider`, `model_used`) | Boots app / probes live URL (for `gui` with `requires_vision=True`), runs `prompts/control-plane/exploratory-qa.md` strictly read-only, confirms defects via 2/2 `run_with_flake_quarantine` before emitting `S-NNN` Suggestion Cards. |
| `run_sandcastle_engine_turn(...)` | `config_path`, `repo`, `worktree_path`, `run_dir`, `turn_id`, `settings`, `active_session`, `cancel_event`, `logger` | `EnginePipelineResult` dict | Clean facade calling `sandcastle_engine.run_configured_pipeline(...)` in-process with `afk_mode=True`, `max_concurrent_stage_agents`, `max_agents_cap`, `max_pipeline_iterations_cap`, and `prompts_dir=paths.role_prompts_dir`. |

---

### Module 10: `platodoom/afk/evaluation_cascade.py`
**Purpose:** Deterministic per-round Stage A fast gate and Stage B live runtime proof + optional read-only `probe-binder`.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `run_stage_a_fast_gate(...)` | `repo`, `worktree_path`, `quality_contract`, `holdout_path`, `engine_res`, `triage`, `run_dir`, `round_dir`, `round_run_id`, `turn_run_ids`, `internal_spec_rel_paths`, `cancel_event`, `logger` | `Dict` (`passed`, `head_sha`, `changed_project_files`, `diff_patch_path`, `golden_test_report`, `commands_result`, `build_completed_at_ms`, `failure_stage`, `failure_reason`, `failing_output`) | Executes in strict fail-fast order (`0` LLM, `0` browser): (1) `verify_quality_contract_immutable`, (2) `assert_no_holdout_leak_in_worktree`, (3) Stage 4 `engine_res.validation_passed` check, (4) compute diff vs `quality_anchor_sha` + Golden-Test Diff Lock (`platodoom.rsi.diff_gen.inspect_golden_test_mutations` — blocks erosion unless `triage.allow_test_modification=True`), (5) `run_stage_a_fast_commands`. Persists `round_dir/stage-a.json` (`0o600`). |
| `bind_unmatched_holdout_probes(...)` | `repo`, `holdout_checklist`, `unmatched_scenarios`, `live_surface_snapshot`, `round_dir`, `round_run_id`, `settings`, `active_session`, `cancel_event`, `logger` | `Dict` (`bindings: List[Dict]`, `conversation_id`) | Inline `probe-binder` control-plane role invoked ONLY when `unmatched_scenarios` is non-empty; maps unmatched holdout intents onto observed ARIA controls or CLI `--help` via `validate_probe_binding_plan` strictly read-only without weakening expected outcomes. |
| `execute_gui_holdout_steps(...)` | Browser page handle, `scenarios`, `capture_screenshot_fn`, `cancel_event`, `logger` | `List[Dict]` (`holdout_id`, `status`, `observed`, `screenshot_path`, `error`) | Safely executes the 12 declarative `GUI_STEP_ACTIONS` (`goto`, `click_role`, `fill_label`, `fill_placeholder`, `type`, `press`, `select_option`, `assert_visible_text`, `assert_not_visible`, `reload`, `wait_settle`, `screenshot`). |
| `run_stage_b_live_capture(...)` | `repo`, `worktree_path`, `quality_contract`, `holdout_checklist`, `stage_a_result`, `round_dir`, `round_run_id`, `settings`, `active_session`, `cancel_event`, `logger` | `Dict` (`capture_complete`, `evidence_dir`, `visual_bundle`, `cli_probe_results`, `holdout_execution_results`, `binder_conversation_id`, `failure_reason`, `duration_ms`) | Enforces `stage_b_timeout_seconds` (`<= 180s`), verifies build freshness (`HEAD == stage_a.head_sha`), then: for `gui`, boots app via `start_and_wait_for_app` -> `capture_multi_viewport_evidence` -> optional `bind_unmatched_holdout_probes` re-run -> unconditional `-pgid` + port teardown in `finally`; for `cli`, runs `run_cli_live_probes` -> optional `bind_unmatched_holdout_probes` re-run (`0` Chromium launches). Persists `round_dir/stage-b.json` (`0o600`). |

---

### Module 11: `platodoom/afk/satisfaction_judge.py`
**Purpose:** 3-layer read-only Stage C Satisfaction Judge + order-swapped 2-pass Pairwise Tournament Judge (eliminating position bias and LLM self-summary sycophancy).

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `ReadOnlyViolationError` | `message`, `label`, `before_snapshot`, `after_snapshot` | Typed exception (`code="READ_ONLY_VIOLATION"`) | Raised if any read-only Judge mutates the worktree. |
| `snapshot_worktree_integrity(worktree_path)` / `assert_worktree_unchanged(worktree_path, before_snap, label)` | Worktree path + snapshot | Snapshot dict / `{ok: True}` | Layer 3 integrity gate hashing `HEAD`, `git status --porcelain -uall`, and `git diff`; rolls back stray mutations and raises `ReadOnlyViolationError` on any diff. |
| `derive_deterministic_judge_summary(verdict, holdout_checklist=None)` | Validated verdict + holdout | Verdict + `derived` (`overall_passed`, `overall_verdict`, `hard_defect_count`, `block_count`, `insufficient_count`, `failed_holdout_count`, `anti_shortcut_breach`, `passed_holdout_ids`) | Deterministic Python derivation (anti-sycophancy gate): `overall_passed` is `True` iff `hard_defect_count == 0`, `failed_holdout_count == 0`, `len(blocking_findings) == 0`, and `not anti_shortcut_breach`. |
| `build_insufficient_evidence_verdict(quality_tier, reason, holdout_checklist=None, location=...)` | Tier + reason | Full deterministic `INSUFFICIENT_EVIDENCE` verdict | Emitted whenever Stage B capture is incomplete or Judge times out — NEVER waves through as `PASS`. |
| `run_stage_c_satisfaction_judge(...)` | `repo`, `worktree_path`, `quality_contract`, `spec_path`, `triage`, `holdout_checklist`, `holdout_path`, `stage_a_result`, `stage_b_result`, `prior_rounds_summary`, `round_dir`, `round_num`, `max_rounds`, `settings`, `active_session`, `cancel_event`, `logger` | `Dict` (`verdict`, `verdict_path`, `conversation_id`, `provider`, `model_used`, `routed_from`, `session_dir`, `repaired`, `timed_out`, `duration_ms`) | Runs `prompts/control-plane/satisfaction-judge.md` in a fresh isolated read-only + `deny_shell=True` session with 3-layer enforcement (Layer 1 tool deny, Layer 2 live tool monitor, Layer 3 git integrity diff). Sets `requires_vision=True` + passes screenshot/strip `image_paths` whenever `repo.interface_type == "gui"` and raster evidence exists (triggering exact catalog vision boundary check!). Never swallows `PlatodoomRunnerError`. |
| `run_order_swapped_pairwise_comparison(...)` | `repo`, `worktree_path`, `quality_contract`, `spec_path`, `holdout_checklist`, `holdout_path`, `current_best`, `candidate`, `round_dir`, `settings`, `active_session`, `cancel_event`, `logger` | `Dict` (`promote_candidate: bool`, `decision_reason: str`, `pass1`, `pass2`, `conversation_ids`, `session_dirs`) | Runs blinded 2-pass tournament (`prompts/control-plane/judge-pairwise.md`): Pass 1 (`A=current_best, B=candidate`) and Pass 2 swapped (`A=candidate, B=current_best`). Promotes `candidate` ONLY when BOTH passes consistently prefer `candidate` (inconsistent -> `TIE` keeping incumbent `current_best`, preventing quality regressions). |

---

### Module 12: `platodoom/afk/polish_loop.py`
**Purpose:** Bounded multi-round (`1..5`, default `3`) Best-of-N Satisfaction Polish Loop with GC-safe Git checkpoints, deterministic + pairwise promotion, refine-vs-pivot feedback synthesis, cycle detection, and mid-loop quota checks.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `resolve_max_polish_rounds(cli_override=None, repo=None, settings=None)` | Override, repo, settings | `int` in `1..5` | Precedence: CLI `--max-rounds` > `repo.max_polish_rounds` > `settings.satisfaction_loop.max_polish_rounds` > `3`. |
| `create_round_checkpoint(...)` / `cleanup_turn_checkpoints(repo_local_path, turn_id)` | Repo, worktree, round results | Checkpoint dict / `{deleted_refs}` | Pins `refs/afk-checkpoints/<turn_id>/round-<N>` -> `commit_sha`; unconditionally deleted in Coordinator Step 5 `finally`. |
| `evaluate_best_of_n_promotion(...)` | `current_best`, `candidate`, ... | `Dict` (`promoted`, `next_best`, `reason`, `regressed_holdout_ids`, `pairwise_result`) | Strict promotion cascade: reject `INSUFFICIENT_EVIDENCE` -> Gate 2a zero holdout regressions -> Gate 2b full `PASS` / strictly fewer `hard_defect_count` / strictly more holdouts passed -> Gate 2c order-swapped `run_order_swapped_pairwise_comparison` on ties. |
| `build_round_feedback_seed(...)` | Round, `strategy` (`refine \| pivot`), base seed, visible checklist, `QUALITY.md`, prior outcome, `best_checkpoint`, `holdout_path` | `Path` to `visible-seeds/round-<N>-polish-seed.md` | Preserves base spec verbatim, appends structured critique + `QUALITY.md` immutability reminder, and enforces `assert_visible_text_clean_of_holdout` before writing. |
| `build_satisfaction_summary(...)` | Winning checkpoint + metadata | Structured summary dict | Generates PR body & Telegram ship summary payload (`final_status`, `winning_round`, `dimension_breakdown`, `holdout_summary`, `evidence_paths`, `promotion_history`). |
| `run_satisfaction_polish_loop(...)` | All turn state + initial `OrchestratorRunConfig` | `Dict` (`status`, `best_checkpoint`, `total_rounds_run`, `rounds`, `judge_conversation_ids`, `pairwise_conversation_ids`, `satisfaction_summary`, `last_failure`, `escalation_note`, `quota_exhausted_hit`, `platodoom_session_dirs`, `provider_attribution`) | Iterates `1..effective_max_rounds`: resets worktree to `best_checkpoint.commit_sha or quality_anchor_sha` on Round >= 2 -> runs `run_sandcastle_engine_turn` -> Stage A -> Stage B -> Stage C -> Promotion Gate -> early exit immediately on full `PASS` (zero wasted rounds!). Invokes `run_orchestrator_recovery_stage` on Stage A failure when no best checkpoint exists yet; tracks cycle fingerprints & cleans temporary `agent/plan-*` branches in `finally`. |

---

### Module 13: `platodoom/afk/git_stacking.py`
**Purpose:** Branch synchronization, isolated turn worktree lifecycle, scratch/holdout stripping, Golden-Test Diff Lock double-check, and verified stacking onto `afk_branch` (supporting BOTH remote GitHub PRs and local-only git repos!).

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `AfkStackingInvariantError` | `message` | Typed exception | Raised if `afk_branch == default_branch`, scratch/holdout files remain staged, or zero real project files changed. |
| `is_holdout_leak_path(rel_path)` / `is_factory_scratch_path(rel_path, ...)` / `assert_no_factory_scratch_staged(worktree_path, ...)` | Paths / worktree | `bool` / `List[str]` | Identifies and fails fast on `handoff/<run_id>/`, `wayfinder/<run_id>/`, `assets/<run_id>/`, `.agents/`, `.playwright-mcp/`, `.sandcastle/`, `.platodoom/`, internal auto-specs, and any holdout leak path. Preserves legitimate project files and `specs/*.md`. |
| `sync_repo_afk_branch_before_turn(repo, settings, pr_lifecycle_events=(), cancel_event=None, logger=None)` | Repo + lifecycle events | `Dict` (`base_ref`, `base_sha`, `has_remote`, `rebased`, `conflict_blocked`, `conflict_reason`, `reset_from_default`, `pr_number`, `pr_url`) | **Remote mode (`has_remote` & `github_slug`):** fetches `origin`, resets `afk_branch` if missing or PR merged/closed, rebases onto updated `origin/<default_branch>` in an isolated temp worktree (returning `conflict_blocked=True` + commenting/labeling PR on conflict). **Local-only mode (no `origin` remote or `github_slug is None`):** resolves local `<default_branch>` and local `<afk_branch>` cleanly without network calls; never touches `main`! |
| `provision_turn_worktree(repo, turn_id, base_ref, paths=None)` / `cleanup_turn_worktree(repo, worktree_path, turn_branch=None)` | Repo + turn metadata | `Dict` (`worktree_path`, `turn_branch`, `base_sha`) / `None` | Creates isolated worktree under `<afk_home>/worktrees/<repo_id>/<turn_id>` on `afk/turn-<turn_id>`, symlinks local `node_modules`/`.venv` if present; removes worktree + temporary turn branch cleanly in Step 5 `finally`. |
| `stack_verified_turn_and_update_pr(...)` | `repo`, `worktree_path`, `source_commit_sha`, `turn_id`, `signal`, `triage`, `visual_bundle`, `satisfaction_summary`, `settings`, `run_dir`, `turn_run_ids`, `internal_spec_rel_paths`, `logger` | `Dict` (`stacked_branch`, `stacked_sha`, `local_only`, `pr_number`, `pr_url`, `staged_files`) | Archives scratch artifacts to `<run_dir>/sandcastle-artifacts/`, strips all scratch paths, re-verifies Golden-Test Diff Lock + `assert_no_factory_scratch_staged`, squashes/stacks verified `source_commit_sha` cleanly onto `<afk_branch>` (refusing `default_branch` unconditionally!), pushes & opens/updates single cumulative Draft PR via `create_or_update_cumulative_pr` when remote+`github_slug` exist (or completes cleanly locally when `local_only=True`). |

---

### Module 14: `platodoom/afk/outer_loop_hook.py`
**Purpose:** Automatic post-turn outer-loop RSI integration reusing FS-023 + FS-011 natively under `~/.platodoom/rsi/`, shared quota reserve gating, signal-only self-improvement with zero dead config keys, and due quota-queue draining.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `read_persisted_agy_usage_cache(paths=None)` / `reset_agy_usage_cache()` | `paths` | Cached usage dict or `None` | Zero-network `< 1ms` reader for `status`. |
| `should_trigger_rsi_for_feedback_event(ev, settings)` | Feedback event + settings | `bool` | Always `True` for explicit `/rsi` (`slash_rsi`, `telegram_rsi`); respects `settings.rsi.trigger_on_human_pr_feedback` for PR feedback events. |
| `check_agy_quota_reserve(settings, repo=None, logger=None, cancel_event=None, bypass_cache=False, paths=None)` | Settings + repo | `Dict` (`exhausted`, `reserve_reached`, `remaining_percent`, `reserve_percent`, `reset_at_iso`, `wait_sec`, `reason`, `agy_skipped`) | In `"platodoom-colab"` scope: **completely bypasses `agy usage --json`** (`agy_skipped=True`, `0` AGY calls) and checks ONLY local `platodoom-colab` cooldown in `quota-queue.json`. In `"agy"`/`"hybrid"` scope: checks `quota-queue.json` cooldowns + cached `agy usage --json` against `limits.agy_quota_reserve_percent`. |
| `evaluate_and_maybe_run_improve(...)` | `settings`, `trigger_run_id`, `dry_run`, `quiet`, `active_session`, `logger`, `cancel_event`, `rsi_paths`, `afk_paths` | `Dict` (`triggered`, `reasons`, `stats`, `improve_run_id`, `improve_result`, `quota_paused`) | Evaluates ALL 4 real-signal conditions (zero dead keys, zero wasted runs on clean passes): (1) `trigger_on_failed_or_blocked_turn` & `unreviewed_turn_failure_count >= 1`, (2) explicit `/rsi` (`slash_rsi`/`telegram_rsi`) `>= 1`, (3) `trigger_on_human_pr_feedback` & automatic PR feedback `>= 1`, (4) scored failures exceeding `failed_run_threshold` OR oldest failure `>= max_failure_age_days`. Enforces quota reserve gate (bypassing AGY check when improver runs on Colab), runs `platodoom.rsi.improve.run_improve_stage(...)` in standalone isolated worktree (`improve_dry_run` respected, `0` `QUALITY.md` edits, `0` global taste files, `0` `~/.rsi/` writes), and records run in `improve-runs.json`. |
| `trigger_explicit_rsi_review(event, settings, ...)` | Operator `/rsi` event | Improve evaluation dict | Persists event into `human-feedback.json` and immediately runs `evaluate_and_maybe_run_improve`. |
| `run_post_turn_rsi_hook(...)` | `turn_result`, `repo`, `settings`, `enrolled_repos`, `human_feedback_events`, `dry_run`, `active_session`, `logger`, `cancel_event`, `rsi_paths`, `afk_paths` | `Dict` (`turn_id`, `extracted_count`, `scored_count`, `quota_paused`, `recorded_feedback_count`, `recorded_turn_failure`, `improve_evaluation`) | (1) Records newly observed correlated human feedback events, (2) classifies & records `turn_failure_event` ONLY if turn failed/blocked/had Judge `BLOCK` or Stage A/B failure, (3) calls FS-023 `run_extract_stage` with O(k) explicit turn targets (`explicit_session_ids`, `explicit_log_paths`, `explicit_blackboard_paths`, `explicit_platodoom_session_dirs`, `extra_session_meta_by_id`) -> native FS-011 zero-LLM filter (`0o600` filtered trace with `100%` verbatim redacted CoT + `0o600` redacted diff, suppressed duplicate `.sandcastle/logs/*.log`), (4) calls FS-023 `run_score_stage` (`single_chat=True`, 1 scorer chat per session on effective provider, `post_turn_score_concurrency`, per-session `CONTEXT_WINDOW_EXCEEDED` isolation without aborting batch/daemon!), (5) invokes `evaluate_and_maybe_run_improve` ONLY when real signal exists (clean passing turns with 0 failures & 0 feedback -> **0** self-improvement calls!). |
| `drain_due_quota_queue(settings, ...)` | Settings | `Dict` (`drained_scoring`, `drained_improve`, `remaining_scoring`, `remaining_improve`) | Resumes due `quota-queue.json` scoring/improve work once provider cooldown expires. |

---

### Module 15: `platodoom/afk/coordinator.py`
**Purpose:** Authoritative Steps 1–6 single-turn execution orchestrator shared identically by `on`, `drain`, `run-once`, and `run-spec`, plus daemon shutdown (`stop_afk_daemon`) and `< 1s` status/preflight collectors.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `correlate_human_feedback_events(events, afk_state)` | Raw PR feedback events + `afk-state.json` | Enriched events list | Attaches `judge_conversation_ids`, `pairwise_conversation_ids`, `session_ids`, `judge_verdict_path`, `judge_evidence_dir`, `winning_round`, `judge_status` from `find_shipped_judge_turn(...)` **BEFORE** deduplicated recording (Landmine L3 fix). |
| `execute_turn_for_signal(...)` | `signal`, `repo`, `repos`, `settings`, `afk_state`, `max_polish_rounds`, `dry_run`, `active_session`, `cancel_event`, `paths`, `rsi_paths`, `logger` | Turn result dict (`status`, `turn_id`, `repo_id`, `signal_id`, `stacked_result`, `satisfaction_summary`, `escalation`, `rsi_result`, `provider_attribution`) | Runs complete Steps 1–6 turn lifecycle: records `active_turn`, runs Branch Sync -> Provision Worktree -> `QUALITY.md` Anchor -> dispatches Branch A1 (`exploratory-qa`), Branch A2 (`propose_only` chore passing `llm_runner` + `assert_worktree_unchanged`), Branch B1 (`human-spec` -> `spec-reviewer`), or Branch B2 (`triage` -> optional `spec`) -> `generate_dual_checklists` -> `run_orchestrator_stage` -> `run_satisfaction_polish_loop` -> `stack_verified_turn_and_update_pr` -> records shipped judge turn & optional Telegram ship summary -> Step 5 unconditional `finally` (`-pgid`, port, MCP turn sessions, checkpoint refs, turn worktree, clear `active_turn`) -> Step 6 `run_post_turn_rsi_hook` (skipped on operational interruptions/sleep/shutdown/colab-queued!). |
| `run_afk_cycle(...)` | `target_repo_id=None`, `max_polish_rounds=None`, `dry_run=False`, `active_session=None`, `cancel_event=None`, `paths=None`, `logger=None` | Cycle result dict | Runs Step 1 (disk floor, orphan PGID sweep, quota-queue drain, Telegram poll, quota gate) -> Step 2–3 (`scan_all_repos` + feedback correlation + `select_next_work_candidate`) -> `execute_turn_for_signal` (one cycle, then returns cleanly). |
| `run_single_spec_turn(repo_id, spec_path, *, max_polish_rounds=None, force=False, dry_run=False, active_session=None, cancel_event=None, paths=None, logger=None)` | Repo ID + spec file path | Turn result dict | Acquires exclusive `afk.lock`, fails fast if repo is `paused` (unless `force=True`), synthesizes `human-spec` signal with `content_hash`, runs `execute_turn_for_signal`. |
| `drain_afk_queue(...)` | `target_repo_id`, `max_tasks`, `max_polish_rounds`, `dry_run`, `wait_for_human`, `timeout_sec`, `active_session`, `cancel_event`, `paths`, `logger` | Drain summary dict (`tasks_completed`, `results`, `stop_reason`) | Acquires exclusive `afk.lock`, loops `run_afk_cycle` back-to-back until queue empty, `max_tasks` hit, quota floor/cooldown reached, or timeout/cancel. |
| `stop_afk_daemon(timeout_sec=15.0, paths=None, logger=None)` | Timeout + paths | `Dict` (`stopped: bool`, `pid`, `reaped_pgids`, `elapsed_sec`, `was_running`) | Reads `afk.lock` / `daemon-status.json`, sends `SIGTERM` to daemon process group, polls up to `timeout_sec` (escalating to `SIGKILL` before deadline), sweeps factory-owned PGIDs in `afk-runtime-pids.json`, writes `daemon-status.json` `state="off"`, leaves unrelated tunnels/processes and borrowed warm Colab GPUs `100%` untouched. |
| `collect_afk_status_snapshot(paths=None, rsi_paths=None, env=None)` | Paths + env | Status dict (`< 1.0s`, `0` LLM, `0` Colab boot) | Aggregates daemon lock/status, paused flag, effective provider, live Colab summary (`None` in pure `"agy"`), tunnel/webhook status, enrolled repos, queue summary, open `Q-NNN`/`S-NNN`, chores, launchd schedule, RSI watermark/unreviewed-failures/quota-queue, and daemon RSS MiB. |
| `run_afk_preflight(paths=None, rsi_paths=None, env=None, check_network=False)` | Paths + env | Preflight dict (`ok`, `checks[]`, `elapsed_ms`) | Validates config schemas, `0o600` perms, disk floor, all **26** bundled prompts in `platodoom/afk/prompts/`, provider policy (0 Colab probes in pure `"agy"`), Telegram, `gh`, optional `cloudflared` tunnel isolation, and Playwright+`ffmpeg` (only required when enrolled `gui` repos exist). |
| CLI Handlers (`handle_afk_off_cli`, `handle_afk_drain_cli`, `handle_afk_run_once_cli`, `handle_afk_run_spec_cli`, `handle_afk_status_cli`, `handle_afk_preflight_cli`) | CLI args + `active_session` + `output_fn` + `env` + `paths` | Exit code `int` | Registered lazily into `platodoom/afk/cli.py`. |

---

### Module 16: `platodoom/afk/appliance.py`
**Purpose:** Always-on event-driven AFK factory daemon (`platodoom afk on|start`) uniting Telegram long-polling, HMAC webhook server, isolated Cloudflare tunnel, local FS watchers, chore calendar ticker, sleep/wake resilience, and concurrency-1 `EventQueue` dispatch.

| Function / Class | Inputs | Outputs / Return Structure | Exact Responsibility |
| :--- | :--- | :--- | :--- |
| `write_daemon_status(status, paths=None)` / `read_daemon_status(paths=None)` | Status dict | Persisted `daemon-status.json` (`0o600`) | Atomic daemon state visibility for `< 1s` `afk status` and `afk off`. |
| `run_catch_up_sync(repos, settings, event_queue, runtime_hooks, cancel_event, paths, logger)` | Configs + queue + hooks | Catch-up summary dict (`duration_ms`, `enqueued_signals`, `human_feedback_count`, `telegram_updates`, `errors`) | Bounded (`<= 10s`) strictly **zero-LLM** sync executed on startup, macOS wake, Telegram `/resume`, and tunnel reconnect: runs `scan_all_repos`, failed deployments check, Telegram catch-up poll, feedback correlation, and event-chore evaluation. |
| `run_appliance_foreground(*, target_repo_id=None, ready_file=None, active_session=None, env=None, paths=None, rsi_paths=None, logger=None)` | Daemon options | Exit code `int` | (1) Acquires exclusive `afk.lock` (fail-fast `PidLockContentionError` naming live PID on duplicate launch; auto-recovers stale dead locks), (2) sweeps dead-owner orphan PGIDs + re-enqueues `consume_interrupted_active_turn()` at front of `EventQueue`, (3) wires `TelegramRuntimeHooks` (supporting live same-batch config refresh via `refresh_configs` -> immediately reloading `settings`/`repos` in memory before subsequent messages in the same poll batch!), (4) starts optional `GitHubWebhookServer` + isolated `CloudflareTunnelSupervisor` (degrading cleanly to Telegram + local-watchers mode when unconfigured!), (5) starts `LocalSpecsWatcherManager`, `ChoreCalendarTicker`, `SleepWakeMonitor` (cancels active turn on sleep via `SleepInterruptedError` without failure penalty, re-enqueues at front, triggers `run_catch_up_sync` on wake), and Telegram long-poll thread, (6) writes ready handshake + `daemon-status.json`, (7) runs concurrency-1 `EventQueue` consumer loop executing `execute_turn_for_signal` / `trigger_explicit_rsi_review` / `run_propose_only_chore_turn`, (8) installs `SIGTERM`/`SIGINT` handlers triggering graceful `ShutdownInterruptedError` teardown (`<= 15s`, `0` stray factory PIDs, `0` interference with unrelated tunnels or borrowed warm GPUs). |
| `launch_detached_appliance(*, target_repo_id=None, timeout_sec=15.0, env=None, paths=None, output_fn=None)` | CLI options | `Dict` (`ok`, `pid`, `pgid`, `daemon_status`) | Spawns `python3 -m platodoom.cli afk on --foreground --ready-file <tmp>` detached (`start_new_session=True`), waits up to `timeout_sec` for ready handshake or fast-fail exit (e.g. PID lock contention!), returns cleanly to operator terminal. |
| `handle_afk_on_cli(args, *, active_session, output_fn, env, paths)` | CLI args | Exit code `int` | Registered for `on` and `start` in `platodoom/afk/cli.py`. |

---

## 6. Bundled Prompt Assets (`platodoom/afk/prompts/` — 26 Files)

All 26 prompt files MUST be ported verbatim from `/Users/diesel/Desktop/myCastle/<name>.md` into `platodoom/afk/prompts/`, de-personalized, verified by `preflight`, and added to `RUNTIME_BUNDLE_MANIFEST`:

1. **Control-Plane Prompts (`platodoom/afk/prompts/control-plane/` — 8 files):**
   - `triage.md`, `spec.md`, `spec-reviewer.md`, `orchestrator.md`, `exploratory-qa.md`, `holdout-planner.md`, `satisfaction-judge.md`, `judge-pairwise.md`.
   - *(9th control-plane role `probe-binder` is templated inline inside `platodoom/afk/evaluation_cascade.py`.)*
2. **Sandcastle Inner-Loop Role Prompts (`platodoom/afk/prompts/roles/` — 18 files):**
   - Stage 1 (6): `codebase-mapper.md`, `api-schema-mapper.md`, `mcp-provisioner.md`, `library-installer.md`, `function-mapper.md`, `spec-refiner.md`
   - Stage 2 (5): `architecture-planner.md`, `storage-planner.md`, `stack-planner.md`, `optimization-planner.md`, `visual-planner.md`
   - Stage 3 (5): `architecture-implementer.md`, `storage-implementer.md`, `stack-implementer.md`, `optimization-implementer.md`, `visual-implementer.md`
   - Stage 4 (2): `visual-tester.md`, `e2e-validator.md`
3. **Mandatory De-Personalization Audit Across All 26 Prompts (0 Hits Allowed):**
   - Replace `~/.rsi` -> `~/.platodoom/afk` (for AFK holdouts/runs/config) and `~/.platodoom/rsi` (where referencing RSI state).
   - Replace `afk tools` -> `platodoom afk tools`.
   - Remove any literal `/Users/diesel`, `myCastle`, or `platodoom.com` strings.
   - Verify every required `{{PLACEHOLDER}}` matches `control_plane.py` / `sandcastle_engine.py` render dicts identically (`0` unresolved placeholders).

---

## 7. Module Dependency Graph & Implementation Execution DAG

### 7.1 Module Dependency Graph (Strictly Acyclic)

```mermaid
graph TD
    subgraph Existing["Existing Part 1 & Core (Zero Duplication)"]
        CAT["platodoom/catalog.py<br/>vision.py · leases.py"]
        RSI_BASE["platodoom/rsi/<br/>omp_runner · agy_runner · diff_gen<br/>extract · score · improve · state · config · secret_guard"]
        AFK_P1["platodoom/afk/ (Part 1)<br/>paths · config_schema · state · event_queue<br/>provider_status · process_groups · sleep_wake<br/>git_gh · telegram* · human_questions · suggestions<br/>chores · tunnel · webhook_server · local_watchers<br/>triggers/* · tools/*"]
    end

    subgraph L1["Layer 1: Core Primitives & Schemas"]
        PROMPTS["prompts/control-plane/* (8)<br/>prompts/roles/* (18)"]
        LLM["llm_runner.py"]
        QC["quality_contract.py"]
        SP["static_preview_server.py"]
        BB["blackboard.py"]
    end

    subgraph L2["Layer 2: Runtime, Holdouts & Engine"]
        HC["holdout_checklist.py"]
        GR["gui_runtime.py"]
        VE["visual_evidence.py"]
        SC["sandcastle_engine.py"]
        GS["git_stacking.py"]
        OLH["outer_loop_hook.py"]
    end

    subgraph L3["Layer 3: Control Plane, Cascade & Judge"]
        CP["control_plane.py"]
        EC["evaluation_cascade.py"]
        SJ["satisfaction_judge.py"]
    end

    subgraph L4["Layer 4: Polish Loop, Coordinator & Daemon"]
        PL["polish_loop.py"]
        COORD["coordinator.py"]
        APP["appliance.py"]
    end

    subgraph L5["Layer 5: Entrypoints, Manifest & E2E"]
        WIRING["afk/cli.py · afk/__init__.py<br/>repl.py · session.py<br/>bundle.py · bin/platodoom.mjs"]
        TESTS["tests/test_fs026_part2_afk_factory_e2e.py<br/>+ manifest parity test updates"]
    end

    CAT --> LLM
    RSI_BASE --> LLM
    AFK_P1 --> LLM
    AFK_P1 --> QC
    AFK_P1 --> BB

    LLM --> HC
    PROMPTS --> HC
    AFK_P1 --> GR
    SP --> GR
    GR --> VE
    LLM --> SC
    BB --> SC
    PROMPTS --> SC
    GR --> SC
    AFK_P1 --> GS
    RSI_BASE --> GS
    LLM --> OLH
    RSI_BASE --> OLH
    AFK_P1 --> OLH

    LLM --> CP
    PROMPTS --> CP
    SC --> CP
    VE --> CP
    GR --> EC
    VE --> EC
    QC --> EC
    HC --> EC
    LLM --> EC
    RSI_BASE --> EC
    LLM --> SJ
    PROMPTS --> SJ
    AFK_P1 --> SJ

    CP --> PL
    EC --> PL
    SJ --> PL
    HC --> PL
    QC --> PL
    PL --> COORD
    CP --> COORD
    HC --> COORD
    QC --> COORD
    GS --> COORD
    OLH --> COORD
    COORD --> APP
    AFK_P1 --> APP
    OLH --> APP

    APP --> WIRING
    COORD --> WIRING
    PROMPTS --> WIRING
    WIRING --> TESTS
```

### 7.2 Stage 3 Execution DAG (Sequential Phases vs. Parallel Batches)

Because Stage 3 runs in a single worktree (`architecture-implementer`), phases execute sequentially across dependency layers while independent modules within each phase can be written and unit-verified in tight batches:

| Phase | Mode | Exact Work Items & Files | Phase Exit Gate |
| :--- | :---: | :--- | :--- |
| **Phase 1: Foundations, Prompts & RSI Extensions** | Parallel-eligible batch | 1. Extend `platodoom/afk/paths.py`, `platodoom/afk/config_schema.py` (9 schemas+validators), `platodoom/afk/git_gh.py`.<br>2. Extend `platodoom/rsi/{omp_runner,agy_runner,diff_gen,extract,state,config,improve}.py` (preserving 100% backward compat).<br>3. Port & de-personalize all **26** bundled prompts under `platodoom/afk/prompts/{control-plane,roles}/*.md`. | Existing `test_fs026_part1_afk_foundation.py` + `test_rsi_pipeline_and_cli.py` pass; zero `myCastle`/`~/.rsi`/personal-path strings in `prompts/`. |
| **Phase 2: Core Primitives (`llm_runner`, `quality_contract`, `static_preview_server`, `blackboard`)** | Parallel-eligible batch | 1. `platodoom/afk/llm_runner.py` (dual-transport Colab + AGY, vision boundary, cold-boot coalescing, zero idle timeout, 1-turn JSON repair).<br>2. `platodoom/afk/quality_contract.py` + wire `STARTER_QUALITY_MD` into `platodoom/afk/project_bootstrap.py`.<br>3. `platodoom/afk/static_preview_server.py`.<br>4. `platodoom/afk/blackboard.py` (HTTP server + CLI + `.sandcastle/bin/blackboard` shim). | Prompt rendering, schema validation, `QUALITY.md` tamper check, static preview HTTP, and Blackboard 8-endpoint/409-conflict/409-obligation checks pass live. |
| **Phase 3: Runtime, Holdouts, Stacking, Sandcastle Engine & RSI Hook** | Parallel-eligible batch | 1. `platodoom/afk/holdout_checklist.py` (mathematical out-of-repo isolation).<br>2. `platodoom/afk/gui_runtime.py` + `platodoom/afk/visual_evidence.py` (dual-driver Playwright + `ffmpeg` blank/frozen/3x2 + PGID teardown + retention pruner).<br>3. `platodoom/afk/sandcastle_engine.py` (18-role Stages 1–4, `peakConcurrent >= 2`, zero idle timeout, fail-closed validation).<br>4. `platodoom/afk/git_stacking.py` (remote PR + local-only stacking, scratch/holdout strip, `main` untouched).<br>5. `platodoom/afk/outer_loop_hook.py` (O(k) FS-011 post-turn hook, shared quota reserve, signal-only improve). | Parallel Sandcastle stage run (`peakConcurrent >= 2`), holdout isolation, local-only stacking (`main` untouched), and post-turn FS-011 1-chat scoring verified live. |
| **Phase 4: Control Plane, Evaluation Cascade, Judge & Polish Loop** | Sequential (4a -> 4b) | **4a (parallel):** `platodoom/afk/control_plane.py`, `platodoom/afk/evaluation_cascade.py`, `platodoom/afk/satisfaction_judge.py`.<br>**4b (depends on 4a):** `platodoom/afk/polish_loop.py`. | End-to-end Best-of-N polish loop (Stage A -> Stage B -> Stage C -> 2-pass swapped Pairwise -> early exit on `PASS`) verified against real git repo + loopback `/v1` server. |
| **Phase 5: Coordinator, Appliance Daemon & CLI/REPL/Manifest Wiring** | Sequential (5a -> 5b -> 5c) | **5a:** `platodoom/afk/coordinator.py`.<br>**5b:** `platodoom/afk/appliance.py`.<br>**5c:** Wire `platodoom/afk/cli.py`, `platodoom/afk/__init__.py`, `platodoom/repl.py`, `platodoom/session.py`, and lockstep **176-entry** `RUNTIME_BUNDLE_MANIFEST` in `platodoom/bundle.py` & `bin/platodoom.mjs` + manifest parity tests. | `platodoom afk on|off|status|preflight|drain|run-once|run-spec` and REPL `/afk` + `/auth telegram` work identically; `test_fs015_local_control_plane.py` + `test_fs026_part1_afk_foundation.py` pass 100%. |
| **Phase 6: Live Acceptance Matrix §6 E2E Suite & Final Verification** | Sequential | Implement and execute `tests/test_fs026_part2_afk_factory_e2e.py` covering all 6 Acceptance Matrix §6 pillars against real isolated environments, real git repos, real loopback `/v1` OpenAI server (with extended cold-boot delay & concurrency probe), real loopback Telegram Bot API, real webhook HTTP requests, zero `myCastle`, zero `agy` on `PATH` in default Colab mode, and zero stray child PIDs. | All existing + new tests pass (`0` failures, `0` skipped invariants, `0` stray PIDs, `0` writes to `~/.rsi/` or `myCastle`). |

### 7.3 Runtime Parallelism vs. Serialization Matrix

| Runtime Scope | Concurrency Model | Exact Synchronization Primitive |
| :--- | :--- | :--- |
| **Appliance Ingress (`Telegram`, `Webhook HTTP`, `Tunnel`, `FS Watchers`, `Chore Ticker`, `Sleep/Wake`)** | **Parallel** background daemon threads/processes feeding `EventQueue` | Per-file `with_cross_process_lock` (`RLock` + `flock`) on state/queue files |
| **Heavy Turn Execution (`EventQueue` Consumer)** | **Sequential (1 turn at a time)** by default (`max_concurrent_heavy_jobs=1`) | Exclusive `afk.lock` + single consumer loop in `appliance.py` |
| **Colab Cold-Boot Provisioning** | **Serialized** (at most 1 VM cold-boot in flight) | Module-level `_COLD_BOOT_COALESCE_LOCK` in `platodoom/rsi/omp_runner.py` |
| **Sandcastle Stage 1 / Stage 2 / Stage 3 Workers** | **Parallel** (`peakConcurrent >= 2`, up to `max_concurrent_stage_agents`) | `ThreadPoolExecutor` + per-worker isolated git worktree + `.omp-agent` dir + `BlackboardServer` file-claim mutex (`409 FILE_CLAIM_CONFLICT`) |
| **Sandcastle Stage 4 GUI (`visual-tester`) & Stage B Live Browser Capture** | **Browser-Serialized (`<= 1` Chromium)**; `ffmpeg` checks parallel after browser close | Reentrant `with_browser_mutex` in `gui_runtime.py` |
| **Post-Turn RSI Extraction & 10-Scorer Evaluation** | **Parallel** (`post_turn_score_concurrency >= 2`, `1` scorer chat per session) | `ThreadPoolExecutor` + per-session `CONTEXT_WINDOW_EXCEEDED` isolation + locked `watermark.json` |

---

## 8. Acceptance Matrix §6 Verification Blueprint (`tests/test_fs026_part2_afk_factory_e2e.py`)

Stage 3 MUST verify every FS-026 §6 requirement against **real isolated runtime environments** (isolated `HOME` / `PLATODOOM_HOME` / `PLATODOOM_AFK_HOME` / `PLATODOOM_RSI_HOME`, real git repos, real loopback `ThreadingHTTPServer` OpenAI `/v1` server, real loopback Telegram Bot API server, real HTTP webhook requests, `0` writes to `~/.rsi/` or `myCastle`, `0` `agy` binary on `PATH` in default `"platodoom-colab"` tests):

1. **Test Group 1 — Standalone Packaging, Bundled Prompts, Zero `myCastle`/`agy` & Auth Onboarding:**
   - Assert all **176** `RUNTIME_BUNDLE_MANIFEST` entries match byte-for-byte between `platodoom/bundle.py` and `bin/platodoom.mjs`, every file exists, all 26 bundled prompts contain `0` references to `myCastle` / `~/.rsi` / `platodoom.com` / `/Users/diesel`.
   - With stripped `PATH` (no `agy`) and no `myCastle` dir: run `platodoom afk telegram setup` against loopback Telegram API (`0o600` creds, masked tokens), run `platodoom afk preflight --json` and `platodoom afk status --json` (`< 1.0s`, `0` LLM calls, `0` Colab boots, `0` writes into `~/.rsi/`, exit code `0`).
   - Verify REPL `/afk status` and `/auth telegram` dispatch cleanly via `Session.handle_slash_command` and `repl.py`.
2. **Test Group 2 — Full Two-Way Telegram Control Plane, Security & Same-Batch Config Refresh:**
   - Non-owner chat IDs `100%` rejected (`0` queued tasks, `0` state leaked).
   - Owner `/help`, `/repos`, `/new <slug> --agents 3: <prompt>`, `/task`, `<repo>:`, `/agents`, `/provider`, `/pause`, `/resume`, `/status`, `/rsi <note>`, `Q-NNN` reply, and `S-NNN` approve/dismiss all verified end-to-end.
   - Same poll batch containing `/provider set agy` (or `/agents global 4`) immediately followed by `/status` returns `100%` fresh updated config (`0` stale reads).
3. **Test Group 3 — Webhook HMAC Verification, Daemon Lifecycle (`on`/`off`), PID Lock & Unrelated Process Safety:**
   - Unsigned / invalid-HMAC webhook POST returns `401`/`403` (`0` enqueued); valid HMAC GitHub issue & PR-review webhooks enqueue into `EventQueue`.
   - Spawn unrelated dummy background process (`sleep 60`); launch `platodoom afk on`, verify duplicate `platodoom afk on` fails fast naming the live PID; run `platodoom afk off`, assert clean teardown `<= 15s`, `0` lingering factory PIDs, and dummy unrelated process remains `100%` alive.
4. **Test Group 4 — Full Autonomous Inner Loop + Quality/Holdout/Judge + Worktree Isolation + Idle-Timeout Removal (`0` AGY Calls):**
   - Against a real loopback `/v1` OpenAI server configured with an intentional silent cold-boot delay (`> 3.5s` silence before headers/body) and concurrent request tracking (`peakConcurrent`):
     - Run `platodoom afk run-spec` on a real local git repo with `QUALITY.md` in default `"platodoom-colab"` mode (no `agy` on `PATH`):
     - Verify `triage`/`spec-reviewer` -> `holdout-planner` (asserting `holdout-checklist.json` is strictly outside repo/worktree/`run_dir` at `0o600`) -> `orchestrator` (enforcing 18-role allowlist, rejecting banned roles, enforcing `max_agents` & global-only `max_pipeline_iterations`) -> parallel Sandcastle Stages 1–4 (`peakConcurrent >= 2`, `0` idle-timeout aborts, `0` `t=0s` aborts, `0` duplicate warm-GPU boots, `0` interactive session teardowns) -> Stage A (`QUALITY.md` immutability + Golden-Test Diff Lock) -> Stage B live CLI probes -> Stage C Judge + 2-pass swapped Pairwise -> clean branch delivery on `afk_branch`.
     - Assert `main` HEAD SHA and host working tree `100%` unchanged, `0` `.platodoom/` or holdout files committed to git, `0` edits to `QUALITY.md`, `0` AGY calls, and `0` stray child PIDs.
   - Verify live vision capability boundary: text-only Colab catalog model raises `COLAB_VISION_MISMATCH` (`0` broken image payloads, `0` AGY calls) in strict `"platodoom-colab"` mode, and visibly routes to AGY in `"hybrid"` mode.
   - Verify `platodoom afk tools` (`list`/`search`/`read`/`inspect`/`call`/`session`) with `100%` secret redaction.
5. **Test Group 5 — Automatic Post-Turn Outer-Loop RSI (FS-023 + FS-011) & Signal-Only Self-Improvement:**
   - Immediately after the inner-loop turn, assert `run_post_turn_rsi_hook` executes FS-023's native FS-011 filter (`0` LLM calls, `0o600` filtered trace with `100%` verbatim redacted CoT + `0o600` redacted diff, suppressed duplicate `.sandcastle/logs/*.log`) and grades in **1 scorer chat per session** on loopback Colab (`0` AGY calls), persisting strictly under `<isolated>/rsi/` (`0` writes to `~/.rsi/`).
   - Assert clean passing turn triggers **0** self-improvement runs; failing turn or human PR feedback on a Judge-`PASS` build triggers `--dry-run` isolated self-improvement respecting anti-spillover guardrails (`0` `QUALITY.md` edits, `0` global taste files).
   - Inject an oversized verbatim-CoT session alongside a normal session: assert single-session `CONTEXT_WINDOW_EXCEEDED` isolation (watermark unadvanced for outlier only, `0` CoT trimming, normal session completes cleanly).
6. **Test Group 6 — Outage, Model Mismatch, Secret Canary & Pure-AGY Switch-Back Non-Regression:**
   - Simulate Colab offline, warm-session model mismatch (asserting BOTH requested and served models named, `0` hijacks, `0` teardowns), HTTP 429 rate limit, and mid-turn drop across `"fail-fast"`, `"queue"` (`0` AGY calls), and explicit `"fallback-agy"`.
   - Inject synthetic secrets across config, Telegram output, filtered traces, CoT, Blackboards, and diffs: assert `100%` redaction (`0o600` perms) and fail-fast canary abort without echoing the raw secret.
   - Switch `platodoom-colab` -> `agy` and assert strictly `0` Colab probes or boots across `status`, `preflight`, and Telegram `/status`.

---

## 9. Critical Landmine Checklist for Stage 3 (`architecture-implementer`)

1. **No Dead Config Keys:** Ensure `settings.rsi.failed_run_threshold` and `settings.rsi.max_failure_age_days` ARE wired alongside `trigger_on_failed_or_blocked_turn` and `trigger_on_human_pr_feedback` in `outer_loop_hook.py:evaluate_and_maybe_run_improve(...)`, while keeping `0` self-improvement runs on clean passing turns (`0` turn failures, `0` failed scored sessions, `0` operator feedback).
2. **Local-Only Repo Support:** Every code path in `git_stacking.py`, `coordinator.py`, and `appliance.py` MUST check `git_has_remote(repo["local_path"]) and bool(repo.get("github_slug"))` before calling `git fetch origin`, `git push`, or `gh` CLI so fresh users without GitHub auth and isolated §6 tests work seamlessly end-to-end.
3. **Path SSOT:** Always use `resolve_afk_paths(env=...)` (`settings.json` / `repos.json` / `.env` directly under `afk_home`) and `resolve_rsi_paths(env=...)`; never hardcode `~/.platodoom/afk/config/` or `~/.rsi/`.
4. **Condition C Correlation Order:** Always execute `correlate_human_feedback_events(raw_events, afk_state)` BEFORE `record_human_feedback_event_result(...)` so Judge/Pairwise session IDs are attached prior to `event_id` deduplication.
5. **Operational Interruptions vs. Failures:** Never increment `task_attempts`, escalate as bugs, or trigger outer RSI on `ShutdownInterruptedError`, `SleepInterruptedError`, `is_transient_infra_error`, `COLAB_UNAVAILABLE`/`COLAB_RATE_LIMIT`/`COLAB_VISION_MISMATCH` under `"queue"` policy, or AGY 429 quota exhaustion.
6. **Lockstep 176-Entry Bundle Manifest:** Keep `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` byte-for-byte identical at **176** entries and verify `tests/test_fs015_local_control_plane.py` passes with zero forbidden symbols.

