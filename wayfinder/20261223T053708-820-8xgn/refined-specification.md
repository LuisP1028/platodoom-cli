# Refined Specification — FS-026 Part 2 of 2 (Auto-Bridged Stage 1 for Run `20261223T053708-820-8xgn`)

## Active FS-026 Part 2 Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261223T053708-820-8xgn/codebase-map.md`).
- **Stage 2 Active Planner ONLY:** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). Own the complete unified Part 2 plan (`wayfinder/20261223T053708-820-8xgn/architecture-and-dag.md`) and start immediately without waiting on disabled peers.
- **Stage 3 Active Implementer ONLY:** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero merge collisions; owns all Part 2 modules, bundled prompts, CLI/REPL/RSI wiring, `RUNTIME_BUNDLE_MANIFEST` sync, and full §6 e2e verification).
- **Stage 4 & 5 Disabled:** Finished Part 2 work stays cleanly on `agent/plan-20261223T053708-820-8xgn` for independent verification before merging.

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

## Seed Specification (`functional_specification_026.md`)
# Functional Specification 026: Complete Native Autonomous AFK Software Factory & Integrated Outer-Loop RSI Inside `platodoom-cli`

**Document ID:** `functional_specification_026`  
**Status:** Pure Requirements & Behavioral Specification (`DO NOT CODE YET` — Implementation-Free Functional Contract)  
**Target Repository:** `/Users/diesel/desktop/platodoom-cli` (strictly `platodoom-cli` only)  
**Target Local State & Configuration Store (Outside Git):** `~/.platodoom/afk/` and `~/.platodoom/rsi/` (overrideable via environment variables; zero writes to `~/.rsi/`)  
**Builds On:** [functional_specification_023.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_023.md) (standalone `platodoom-cli` outer-loop RSI, native FS-011 log/Blackboard filtering, Sandcastle idle-timeout removal, and decoupled warm-GPU borrow discipline)  
**Feature Parity Reference:** Complete feature parity with the autonomous AFK software factory established across `myCastle` specifications (`FS-001` through `FS-011`) — delivered natively inside `platodoom-cli` with **nothing excluded**, completely standalone (zero requirement for a separate `myCastle` repository or `agy` installation in default Colab-only mode).  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) and the System Evaluation Parameters (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) plus `RULE[user_global]`.

---

## 1. Executive Summary & Scope Boundaries

### 1.1 Core Desired `{functionality}`

Make the **entire autonomous AFK software factory** a native, first-class, standalone capability inside **`platodoom-cli`** — with **zero excluded subsystems** — so any operator who installs `platodoom` can authenticate their own accounts, talk to their agent over Telegram, kick off brand-new projects or repository tasks autonomously, run multi-agent Sandcastle fleets with hidden holdout & visual satisfaction judging end-to-end on their Colab GPU (or hybrid Colab + AGY), and automatically grade and self-improve every run through the outer-loop RSI pipeline:

1. **Native Onboarding & Credential Authentication:**
   - Guided, skippable, revisitable authentication and setup directly inside `platodoom` CLI and interactive terminal for **Telegram** (bot token + owner chat ID), **GitHub (`gh`)**, **dedicated webhook tunnel (`cloudflared`)**, **repository enrollment**, and **provider/model policy** (defaulting to **`"platodoom-colab"`** with `$0` AGY quota, plus opt-in `"hybrid"` and `"agy"` modes).
2. **Full On/Off Event-Driven AFK Factory Daemon & CLI/REPL Control (`platodoom afk` & `/afk`):**
   - Complete command parity for turning the factory ON/OFF, checking `< 1 s` status, running read-only preflight checks, draining queued work, running single scheduling cycles, executing human specification files immediately, managing Telegram polling/testing, configuring optional OS nightly schedules, switching providers/models, and exposing the progressive-disclosure agent capability CLI (`platodoom afk tools`).
3. **Full Two-Way Telegram Control Plane & Phone-Driven Project Creation:**
   - Owner-only Telegram communication matching the complete command set: starting brand-new projects from a phone (`/new`, `new project:`), browsing/searching live GitHub repositories (`/repos`), dispatching repository edits (`/task`, `<repo>:`), managing factory pause/resume, agent caps (`/agents`), provider routing (`/provider` with immediate same-batch refresh), waking self-improvement (`/rsi`), answering agent clarifying questions (`Q-NNN`), and approving/dismissing proactive Suggestion Cards (`S-NNN`).
4. **Dedicated Webhook Server, Isolated Tunnel, Triggers & Local Watchers:**
   - Authenticated local GitHub webhook receiver behind an isolated named Cloudflare tunnel (user-configured hostname, zero hardcoded personal domains, zero interference with unrelated tunnels), paired with the complete trigger suite (GitHub scanner, goals scanner, specs scanner, live-error scanner, exploratory QA scheduler, manual queue, local filesystem watchers, and periodic chores) feeding a deduplicated priority event queue with sleep/wake recovery.
5. **Complete Autonomous Inner Loop (Control Plane, 18-Role Sandcastle Fleets, Quality Contract, Hidden Holdouts & Best-of-N Satisfaction Judge):**
   - All 9 control-plane roles (`triage`, `spec`, `spec-reviewer`, `orchestrator`, `exploratory-qa`, `holdout-planner`, `probe-binder`, `satisfaction-judge`, `judge-pairwise`), all 18 allowed Sandcastle inner-loop roles (Stages 1–4) with strict git worktree isolation and complete idle-timeout removal, repo-owned `QUALITY.md` respect, hidden holdout verification checklists, GUI runtime + visual evidence capture (screenshots, keyframe strips, accessibility/DOM snapshots, console/network telemetry), Best-of-N satisfaction polish rounds with pairwise judging, stacked PR delivery, and progressive-disclosure tool/MCP access (`platodoom afk tools`).
6. **Automatic Post-Turn Outer-Loop RSI Integration (Reusing FS-023 & FS-011):**
   - Automatically passes completed inner-loop turns, Sandcastle Blackboard runs, redacted diffs, visual bundles, and human PR/Telegram feedback into `platodoom-cli`'s existing FS-023 outer-loop RSI pipeline (1 local zero-LLM FS-011 filter, `1` `0600` filtered file with `100%` verbatim redacted CoT -> `1` scorer chat per session, secret canary, CoT-immutable joint context budgeting with per-session overflow isolation, signal-only self-improvement with strict anti-spillover guardrails).

### 1.2 Hard Scope Boundaries & Prohibitions (`DO NOT CODE YET`)

- **100% Standalone & User-Agnostic:** Every prompt, scorer rubric, trigger, control-plane role, Sandcastle role, and runtime asset required to operate the full factory MUST ship inside `platodoom-cli` and run without requiring a separate `myCastle` checkout, without hardcoding any username, home path, personal domain (e.g., no hardcoded `platodoom.com`), or static repository list, and without requiring `agy` to be installed in default `"platodoom-colab"` mode.
- **Strict State & Repository Isolation (`platodoom-cli` Only):** All source changes belong strictly inside `/Users/diesel/desktop/platodoom-cli`. All factory and RSI state belongs strictly under `~/.platodoom/afk/` and `~/.platodoom/rsi/` (overrideable via environment variables), performing strictly `0` writes into `/Users/diesel/desktop/mycastle` or `~/.rsi/`.
- **Reuse Existing Capabilities (Zero Redundant Subsystems):** Reuse `platodoom-cli`'s existing Colab serving endpoints (`vLLM` / `llama.cpp`), live model catalog, warm-GPU lease/borrow discipline, Sandcastle idle-timeout removal, secret-redaction primitives, FS-023 outer-loop RSI + FS-011 filter, and standalone runtime bundle mechanics. Strictly forbid client-side 1-at-a-time sequential GPU locks, custom GPU/VRAM/context-math equations, duplicate model catalogs, duplicate transcript filters, or unwired dead configuration keys.
- **Zero Implementation Instructions (`DO NOT CODE YET`):** This document strictly describes desired `{functionality}`, external interfaces, operational budgets, edge cases, and objectively measurable `{correct required outputs}`. It intentionally omits source code, implementation language prescriptions, internal module/file layouts, internal helper/class/variable names, regex recipes, and step-by-step coding instructions.

---

## 2. Physical Realities & Architectural Invariants

1. **Single-Warm-Colab-GPU Serving With Native Server-Side Concurrency:**
   - One active Google Colab Pro+ GPU runtime serves one LLM at a time via `vLLM` or `llama.cpp` and handles concurrent incoming requests natively via server-side continuous batching and queueing.
   - The factory MUST support one active/selected PlatoDoom Colab LLM (alone in default `"platodoom-colab"` mode, or combined with verified AGY models in opt-in `"hybrid"` mode), governed by explicit factory concurrency settings (`max_concurrent_stage_agents`, `max_concurrent_heavy_jobs`, `post_turn_score_concurrency`) with **zero** Mac-side 1-at-a-time sequential GPU locks.
2. **Cold-Boot Patience, Warm-GPU Borrowing & Interactive Session Stewardship:**
   - Because Colab notebooks may be cold when a Telegram message, webhook, or scheduled trigger arrives — and booting a Colab VM + downloading/loading weights can produce extended silence — Sandcastle's idle timeout MUST remain **completely removed/disabled** across all inner-loop and outer-loop runs (`0` idle-timeout aborts, `0` instant `t = 0 s` aborts, `0` 32-bit timer overflows).
   - When an interactive `platodoom` terminal session already holds a compatible warm Colab GPU, the factory MUST borrow it cleanly (`<= 2 s`, `0` duplicate notebook boots) and MUST NEVER hijack, force-switch models on, or unassign/tear down the interactive user's warm Colab session across completion, failure, or cancellation.
   - When no warm notebook is running and multiple parallel workers need Colab, cold-booting MUST coordinate cleanly so parallel stages/scorers do not race to boot duplicate Colab notebooks simultaneously.
3. **Strict Cost Protection & Provider Independence:**
   - Default provider mode is **`"platodoom-colab"`** (`0%` AGY quota): under default failover policies (`"fail-fast"` or `"queue"`), strictly `0` AGY LLM calls occur under all conditions (including Colab outages, model mismatches, vision incompatibility, context overflows, or rate limits), and the factory operates cleanly even when `agy` is not installed.
   - Switching to `"agy"` mode incurs `0 ms` of Colab probing and `0` Colab boots; switching to `"hybrid"` visibly attributes every stage/role to its actual provider (`platodoom-colab` vs. `agy`).
4. **Strict Git Worktree Isolation & Clean Process-Group Lifecycle:**
   - Every inner-loop stage and self-improvement edit executes strictly inside an isolated git worktree on a dedicated branch; `main` and the operator's host working tree MUST remain `100%` untouched, and `0` `.platodoom/` runtime/session artifacts may ever be committed to repository git history.
   - Turning the factory OFF or cancelling any run MUST cleanly terminate all factory-owned child process groups (`<= 15 s`, `0` zombie PIDs) without disturbing unrelated local tunnels, unrelated servers, or an interactive user's borrowed Colab GPU.
5. **Security, Secret Redaction & Owner-Only Control Plane:**
   - Every credential (Telegram bot token, webhook HMAC secret, GitHub token, tunnel token, Colab/HF/API tokens) MUST be stored strictly outside git with owner-only (`0600`) permissions, masked in all CLI output, Telegram replies, logs, and status JSON, and scrubbed by the fail-fast secret gate before any disk write or model call.
   - Telegram commands are strictly **owner-only** (bound to the authenticated owner chat ID); webhook payloads MUST verify HMAC-SHA256 signatures before enqueueing any event.
6. **Exact FS-011 Filtering & Anti-Spillover Integrity:**
   - Every outer-loop RSI review consumes FS-011's single `0600` filtered file (`100%` verbatim redacted CoT, `1` scorer chat per session, redacted diff, joint context budgeting with per-session overflow isolation).
   - Every target repository's `QUALITY.md` is strictly operator-owned: autonomous agents and the self-improvement agent MUST NEVER modify a repository's `QUALITY.md` or spill project-specific aesthetic preferences into global baseline rules.

---

## 3. Desired `{functionality}` & External Contracts

### 3.1 Capability 1 — Guided Authentication, Onboarding & Configuration (`~/.platodoom/afk/`)

1. **Interactive & Revisitable Onboarding (`platodoom auth` / `/auth` & `platodoom afk setup`):**
   - Every setup step is individually runnable, skippable, and revisitable at any time without breaking non-configured features:
     - **Telegram Bot Authentication (`platodoom afk telegram setup` / `platodoom auth telegram`):**
       - Prompts for (or accepts securely) a Telegram Bot API token created via BotFather, validates the token live against Telegram's `getMe` endpoint, and binds the owner's numeric Telegram chat ID (either entered explicitly or auto-captured cleanly when the owner sends a one-time `/start` or verification message to their bot during setup).
       - Sends a live confirmation message to the bound owner chat ID and persists credentials with `0600` permissions (never echoing the raw bot token in terminal history/logs or status output).
       - Supports `telegram status`, `telegram test`, and `telegram poll [--wait] [--timeout <sec>]`.
     - **GitHub (`gh`) Authentication & Verification:**
       - Checks live `gh` authentication status and required scopes (`repo`, plus `admin:repo_hook` when automated webhook registration is enabled), guiding the user through `gh auth login` / scope refresh when missing.
     - **Dedicated Webhook Tunnel Configuration (Optional for Polling-Only; Required for Live Webhooks):**
       - Guides configuration of the user's own named Cloudflare tunnel (`cloudflared`) credentials, tunnel name, and user-chosen webhook hostname/domain (zero hardcoded personal domains), plus generates/stores a high-entropy webhook HMAC signing secret (`0600`).
       - Explicitly allows running the factory in **Telegram + local-watchers mode without a tunnel** when the user skips webhook/tunnel setup, clearly surfacing webhook status as unconfigured rather than crashing the factory.
     - **Provider & Model Policy Configuration:**
       - Sets default provider mode (`"platodoom-colab"` default, `"hybrid"`, or `"agy"`), PlatoDoom model target (`"active"` or live catalog LLM alias), failover policy (`"fail-fast"`, `"queue"` default, or explicit opt-in `"fallback-agy"`), and optional per-role overrides.
     - **Repository Enrollment Management:**
       - Add, inspect, pause, resume, or remove enrolled repositories (`id`, `local_path`, optional `github_slug`, mode `active | maintenance | paused`, optional per-repo `max_agents` cap `1..18`, optional per-repo provider/model override).
2. **Fail-Fast Configuration Validation:**
   - All settings (`~/.platodoom/afk/settings.json`) and enrolled repository definitions (`~/.platodoom/afk/repos.json`) MUST validate atomically with fail-fast schema errors: unknown keys, invalid or non-LLM diffusion model aliases, disallowed roles, out-of-range agent/round caps, or per-repo `max_pipeline_iterations` MUST fail immediately without corrupting existing files on disk.
   - Zero silent coercion and zero unwired/dead configuration keys.

### 3.2 Capability 2 — Native Factory CLI & Interactive Terminal Surface (`platodoom afk` & `/afk`)

Accessible identically from the shell (`platodoom afk <subcommand> [options]`) and from inside an active `platodoom` terminal session (`/afk <subcommand> [options]`):

1. **`on` / `start`:** Starts the event-driven factory (detached background daemon by default, or `--foreground`), acquiring an exclusive single-instance PID lock, starting Telegram two-way polling, local filesystem watchers, trigger schedulers, and (when configured) the local webhook server + isolated named Cloudflare tunnel. Supports optional `--repo <id>` scoping.
2. **`off` / `stop`:** Cleanly shuts down the running factory (`<= 15 s`), stopping its webhook server, its dedicated tunnel, and all active factory child process groups (`0` lingering factory PIDs) while leaving unrelated tunnels, user processes, and borrowed interactive Colab GPU sessions completely untouched.
3. **`status [--json]`:** Zero-LLM, `< 1 s` operational snapshot reporting: On/Off/Paused state, active provider mode, selected model & live Colab reachability/model (when Colab/hybrid is active), tunnel & webhook health, enrolled repos (active/maintenance/paused + per-repo caps), queued/in-progress turns, open human questions (`Q-NNN`), open Suggestion Cards (`S-NNN`), chore status, nightly schedule status, and outer-loop RSI watermark/failure summary.
4. **`preflight [--json]`:** Read-only, zero-LLM diagnostic checking: active provider readiness (Colab auth/warm session or `agy` when selected), `gh` auth & scopes, Telegram bot reachability (when configured), `cloudflared` binary & tunnel isolation (when configured), browser/Playwright GUI verification runtime availability (when GUI judging is enabled), bundled prompts/rubrics, config validity, disk headroom, and `0600` credential permissions.
5. **`drain`:** Works through queued tasks sequentially per repo (1 repo at a time) until the queue is empty or hits a configured cap/cooldown/quota floor, then exits. Supports `--repo <id>`, `--max-tasks <n>`, `--max-rounds <1..5>`, `--dry-run`, `--wait-for-human`, and `--timeout <sec>`.
6. **`run-once`:** Executes exactly one trigger-scan and scheduling cycle and exits cleanly.
7. **`run-spec --repo <id> <spec-path>`:** Immediately runs one human specification file through the full inner loop (and post-turn RSI hook) against the target repo, refusing paused repos unless `--force` is passed.
8. **`telegram <setup|status|test|poll>`:** Configures, inspects, pings, or long-polls (`--wait`, `--timeout`) the owner's two-way Telegram channel.
9. **`provider [show|set ...]`:** Views or atomically updates global/per-repo provider mode (`platodoom-colab`, `hybrid`, `agy`), PlatoDoom target model (`active` or live catalog LLM), and failover policy (`fail-fast`, `queue`, `fallback-agy`).
10. **`repos [list|add|pause|resume|remove ...]`:** Manages enrolled repositories cleanly from the CLI.
11. **`schedule <status|set HH:MM|remove>`:** Configures an optional OS-native nightly drain schedule (macOS `launchd` where supported, with clear cross-platform status/guidance elsewhere).
12. **`tools <list|search|read|inspect|call|session|help>`:** Self-discoverable progressive-disclosure agent capability CLI exposing skills (project, user, builtin), local CLIs, and on-demand MCP servers (with managed MCP session start/stop/status and 3-layer secret redaction), ensuring inner-loop agents never carry bloated global tool schemas in every turn.

### 3.3 Capability 3 — Complete Two-Way Telegram Control Plane & Phone-Driven Project Creation

Strictly enforces **owner-only authentication** (bound to the authenticated owner chat ID; messages from any other chat ID or user are rejected/ignored with zero state disclosure):

1. **Phone-Driven New Project Creation:**
   - Natural-language and slash starters:
     - `new project: <description>` / `new project --agents <1..18|off>: <description>`
     - `/new <slug> [--agents <1..18|off>]: <description>`
   - Bootstraps a new local git repository inside the configured projects directory, creates a corresponding **private** GitHub repository and registers its webhook when `gh` + tunnel are configured (or proceeds cleanly locally when GitHub/tunnel is unconfigured, stating so visibly), enrolls the repo automatically, and kicks off end-to-end autonomous construction.
2. **Live Repository Discovery & Search:**
   - `/repos` (enrolled repos + latest live GitHub repos, paginated), `/repos <page>`, `/repos all`, `/repos <keyword>` — strictly dynamic with zero hardcoded repo lists, and deterministic closest-name suggestions when an operator typos a repo ID.
3. **Task Dispatch on Existing Repositories:**
   - `<repo>: <request>`, `<repo> --agents <1..18|off>: <request>`, and `/task <repo> [--agents <1..18|off>] <request>`.
   - Inline `--agents` caps apply cleanly to the dispatched turn without breaking repo/global defaults.
4. **Factory, Roster & Provider Controls:**
   - `/help` / `/start` (plain-English guide with concrete examples based on the user's actual enrolled repos),
   - `/status` / `status` / `/questions` (live factory, active turn, provider, queue, and open `Q-NNN`/`S-NNN` summary),
   - `/pause` & `/resume` (pause/resume new job dispatch while keeping the bot online and responsive),
   - `/agents` (view global + per-repo `max_agents` caps; `/agents <repo> <1..18|off>`; `/agents global <1..18|off>`),
   - `/provider` (view/update global & per-repo provider mode, PlatoDoom target model, and failover policy; mutations MUST persist atomically and **immediately refresh in-memory config** so a `/status` or task command in the very same Telegram poll batch immediately sees the updated settings),
   - `/rsi <feedback note>` (records explicit operator feedback and immediately wakes the outer-loop RSI pipeline).
5. **Two-Way Human-in-the-Loop (Questions `Q-NNN` & Suggestion Cards `S-NNN`):**
   - **Clarifying Questions (`Q-NNN`):** When triage, spec, or an inner-loop stage encounters genuine product ambiguity or a blocking decision, it emits a structured numbered question (`Q-NNN`) to Telegram and parks that turn cleanly without blocking other repos; replying (via swipe-reply or `Q-NNN`) delivers the human answer and automatically resumes the parked turn.
   - **Proactive Suggestion Cards (`S-NNN`):** Proactive findings from exploratory QA, goals/specs/error scanners, or maintenance chores post concise numbered Suggestion Cards (`S-NNN`) to Telegram; replying with approval (`approve`, `yes`, `go ahead`, `build it`, `lgtm`) enqueues the work item, while dismissal (`dismiss`, `mute`, `ignore`, `no`, `reject`) archives/mutes it cleanly.

### 3.4 Capability 4 — Event-Driven Triggers, Dedicated Webhook Server, Isolated Tunnel & Sleep/Wake Resilience

1. **Dedicated Webhook Server & Isolated Named Tunnel:**
   - Local HTTP webhook server verifying GitHub `X-Hub-Signature-256` HMAC signatures (rejecting unsigned/tampered payloads with `401`/`403` and `0` enqueued events) and handling issues, issue comments, PR review comments, PR reviews (`CHANGES_REQUESTED`), PR closures, and CI/check failures.
   - Dedicated `cloudflared` tunnel process managed strictly by the factory's own PID/process group — never terminating or interfering with unrelated `cloudflared` tunnels on the machine.
2. **Complete Trigger & Watcher Suite:**
   - Priority-ordered, deduplicated event queue fed by all 6 trigger scanners + local watchers + maintenance chores:
     1. **Manual Queue / Telegram / `run-spec`** (highest priority — human requests),
     2. **GitHub Scanner** (open issues, mentions, PR review feedback, failing checks),
     3. **Live-Error Scanner** (configured error/log anomaly feeds),
     4. **Specs Scanner** (new or modified specification files in enrolled repos),
     5. **Goals Scanner** (project goal/roadmap items),
     6. **Exploratory QA Scheduler** (periodic read-only/live exploration generating high-signal `S-NNN` Suggestion Cards),
     7. **Local Filesystem Watchers & Periodic Chores** (debounced change detection and bounded housekeeping).
   - **Quota/Resource-Safe Proactivity:** Proactive background triggers (exploratory QA, goals, chores) defer cleanly whenever Colab is offline/busy with human work or when AGY quota (in hybrid/AGY mode) reaches its configured reserve floor.
3. **Sleep/Wake & Crash Recovery:**
   - Survives laptop sleep/wake cycles cleanly without corrupting state files, duplicating in-flight turns, or stranding child processes; interrupted work re-queues cleanly on restart with atomic checkpoints.

### 3.5 Capability 5 — Full Autonomous Inner Loop (Control Plane, 18-Role Sandcastle Fleets, Quality Contract & Best-of-N Satisfaction Judge)

1. **All 9 Control-Plane Roles (Bundled Natively Inside `platodoom-cli`):**
   - `triage`, `spec`, `spec-reviewer`, `orchestrator`, `exploratory-qa`, `holdout-planner`, `probe-binder`, `satisfaction-judge`, and `judge-pairwise`.
   - Every role executes on the active effective provider (`platodoom-colab` default, `hybrid`, or `agy`), enforcing strict structured JSON schema validation with bounded retries.
2. **Lean 18-Role Sandcastle Inner-Loop Pipeline (Stages 1–4):**
   - **Allowed 18-Role Catalog:**
     - Stage 1 (Discovery): `codebase-mapper`, `api-schema-mapper`, `mcp-provisioner`, `library-installer`, `function-mapper`, `spec-refiner`,
     - Stage 2 (Planning): `architecture-planner`, `storage-planner`, `stack-planner`, `optimization-planner`, `visual-planner`,
     - Stage 3 (Implementation): `architecture-implementer`, `storage-implementer`, `stack-implementer`, `optimization-implementer`, `visual-implementer`,
     - Stage 4 (Validation): `visual-tester`, `e2e-validator`.
   - **Strict Roster Guardrails:** Strictly bans excluded roles (`planning-coordinator`, `implementation-coordinator`, `verification-coordinator`, unit `*-tester`, `branch-merger`), enforces effective `max_agents` cap (`1..18`, honoring inline `--agents`, per-repo cap, and global cap), and enforces global-only `max_pipeline_iterations` (`1..3`, default `1`, strictly forbidden in `repos.json`).
   - **Zero Idle Timeout & Strict Worktree Isolation:** Every stage executes inside its isolated git worktree with **zero idle-timeout kills** (surviving arbitrarily slow Colab cold boots and heavy reasoning turns), respects per-stage MCP allowlists, records provider/model attribution in Blackboard & run telemetry, merges commits cleanly onto the turn branch (never touching `main` or committing `.platodoom/` metadata), and delivers reviewable stacked branches / Draft PRs.
3. **Quality Contract (`QUALITY.md`), Hidden Holdouts & Best-of-N Satisfaction Polish Loop:**
   - **Operator-Owned `QUALITY.md`:** Reads target repo `QUALITY.md` when present to anchor project-specific design/craft expectations; strictly forbids any agent from modifying `QUALITY.md`.
   - **Hidden Holdout Verification (`holdout-planner` + `probe-binder`):** Generates hidden behavioral/edge-case holdout checklists withheld from Stage 3 implementers and evaluates them independently after build completion.
   - **GUI Runtime & Visual Evidence Capture:** For web/GUI repos, launches the built app or static preview server cleanly inside an isolated lifecycle, captures real browser evidence bundles (screenshots, 3x2 keyframe strips, accessibility/DOM snapshots, console/network error telemetry — never raw video files), and tears down all preview/browser processes cleanly (`0` stray processes).
   - **Best-of-N Satisfaction Polish & Pairwise Judge (`1..5` rounds, default `3`):** Evaluates build evidence against the spec, hidden holdouts, and `QUALITY.md` (`satisfaction-judge`); if dissatisfied, runs bounded remediation rounds and uses `judge-pairwise` (order-swapped / blinded against self-report bias) to select the winning build rather than regressing quality.
4. **Vision / Multimodal Capability Boundary:**
   - Before dispatching any vision-dependent role (`visual-tester`, `visual-implementer`, or GUI visual-evidence judging with attached screenshots), queries the active Colab model's vision capability from `platodoom`'s live catalog:
     - Vision-capable Colab model -> executes natively on Colab.
     - Text-only Colab model in `"hybrid"` or explicit `"fallback-agy"` mode -> routes visibly to a vision-capable AGY model with explicit attribution.
     - Text-only Colab model in strict `"platodoom-colab"` mode (`"fail-fast"` / `"queue"`) -> fails fast or queues (for vision-required GUI turns) with an explicit capability-mismatch `{errors}` diagnostic, `0` broken image payloads sent, and `0` AGY calls made.

### 3.6 Capability 6 — Automatic Post-Turn Outer-Loop RSI Integration (FS-023 + FS-011)

- **Signal-Only Automatic Post-Turn Hook:** After every completed inner-loop turn (and on human PR review feedback such as `CHANGES_REQUESTED`, inline review comments, unmerged PR closure, or explicit Telegram `/rsi`), automatically invokes `platodoom-cli`'s existing FS-023 outer-loop RSI pipeline under `~/.platodoom/rsi/`:
  1. Discovers/attaches the turn's transcripts, Sandcastle Blackboard runs, redacted diffs, visual evidence bundle, and human feedback.
  2. Filters each session locally with `0` LLM calls via FS-023's native FS-011 filter (`1` `0600` filtered file with `100%` verbatim redacted CoT + `0600` redacted diff, suppressed duplicate `.sandcastle/logs/*.log`, secret scrubbing + fail-fast canary without echoing secrets, CoT-immutable joint context budgeting with per-session overflow isolation).
  3. Grades all 10 existing scorer dimensions in **1 scorer chat per session** on the configured provider (`platodoom-colab` default, `hybrid`, or `agy`).
  4. Triggers the self-improvement stage **only on real signal** (scored failures exceeding threshold/staleness, human PR feedback, or explicit `/rsi` — zero wasted self-improvement runs on clean passes).
- **Judge Calibration & Strict Anti-Spillover:** When human PR feedback contradicts a Judge-`PASS` build, feeds the correlated Judge transcript, verdict, and evidence into self-improvement so universal judge strictness or reusable domain skills improve — strictly via isolated worktrees / dry-run proposals / human-reviewed Draft PRs, NEVER creating global personal-taste files and NEVER modifying any target repository's `QUALITY.md`.

---

## 4. Operational & Performance Budgets

| Subsystem / Invariant | Mandatory Operational Budget |
| :--- | :--- |
| **Standalone & User-Agnostic Packaging** | `0` hard runtime dependencies on `/Users/diesel/desktop/mycastle` or `agy` in default `"platodoom-colab"` mode; `0` hardcoded usernames, home paths, personal domains, or static repo lists; `100%` of factory prompts, scorer rubrics, and runtime assets bundled inside `platodoom-cli`. |
| **State & Repository Isolation** | `100%` of factory and RSI state persisted strictly under `~/.platodoom/afk/` and `~/.platodoom/rsi/` (env overrideable); `0` writes into `~/.rsi/` or `/Users/diesel/desktop/mycastle`. |
| **CLI Status & Preflight Latency** | `platodoom afk status` (`--json` and human) completes in `< 1.0 s` with `0` LLM calls and `0` Colab boots; `platodoom afk preflight` executes `0` LLM calls and `0` Colab boots. |
| **Factory Shutdown & Tunnel Isolation** | `platodoom afk off` terminates daemon, webhook server, dedicated tunnel, and all factory child process groups cleanly in `<= 15 s` with `0` stray factory PIDs and `0` interference with unrelated tunnels or interactive warm Colab sessions. |
| **Sandcastle Idle Timeout** | Completely removed/disabled across all factory inner-loop and outer-loop runs (`0` idle-timeout aborts during long Colab cold boots or quiet inference, `0` instant `t = 0 s` aborts, `0` 32-bit timer overflows). |
| **Warm-GPU Borrowing & Cold-Boot Coordination** | Borrows an active compatible warm Colab GPU in `<= 2 s` with `0` duplicate notebook boots, `0` hijacks/model switches, and `0` unassign/teardown calls against interactive sessions; parallel workers never race to cold-boot duplicate notebooks. |
| **Concurrency & Anti-Bloat Boundary** | Governed by explicit factory concurrency controls (`peakConcurrent >= 2` when concurrency `>= 2`), relying natively on Colab `vLLM`/`llama.cpp` server-side batching (`0` Mac-side 1-at-a-time sequential GPU locks, `0` custom VRAM/context-math equations, `0` duplicate transcript filters, `0` dead config keys). |
| **Telegram Security & Config Freshness** | `100%` of non-owner Telegram messages rejected/ignored; `100%` of unsigned/invalid GitHub webhooks rejected (`401`/`403`); `0` stale config reads in the same Telegram poll batch immediately following a `/provider` or `/agents` mutation. |
| **Worktree & Git Safety** | `100%` of inner-loop and self-improvement edits stay strictly inside isolated branch worktrees; `0` mutations or commits onto `main` or host working trees; `0` `.platodoom/` artifacts committed to git; `0` edits to target repos' `QUALITY.md`. |
| **Secret Protection & File Permissions** | `100%` of stored credentials, filtered traces, and redacted diffs written with `0600` permissions; `0` plaintext secrets in logs, CLI output, Telegram replies, outbound payloads, or git commits; surviving-secret canary aborts with `0` writes/sends and never echoes the secret value. |
| **Outer-Loop RSI Filtering & Overflow Isolation** | Reuses FS-023/FS-011 budgets verbatim: `0` LLM calls for filtering, `<= 250 ms` (`<= 4 MB`) / `<= 600 ms` (`6–9 MB`) / `<= 50 ms` (Blackboard), `~80–90%+` byte reduction, `100%` verbatim redacted CoT, `1` filtered file -> `1` scorer chat, and isolated per-session `CONTEXT_WINDOW_EXCEEDED` skip without aborting the batch or AFK loop. |
| **Cost Protection** | Strictly `0` AGY LLM calls in default `"platodoom-colab"` mode under `"fail-fast"` or `"queue"` failover policies across all failure modes (outages, mismatches, vision incompatibility, context overflows, rate limits). |

---

## 5. Edge Cases & Deterministic Failure Modes

1. **Fresh User With Minimal Auth Configured (Progressive Degradation):**
   - If a user authenticates Telegram + Colab but skips GitHub webhooks / Cloudflare tunnel, `platodoom afk on` MUST start cleanly in Telegram + local-watchers mode, report webhooks/tunnel clearly as unconfigured in `status` and `preflight`, and operate `/new` (local git repo), `/task`, inner loop, and outer RSI cleanly without crashing on missing `cloudflared`.
   - If Telegram is not configured, local CLI workflows (`run-spec`, `drain`, `run-once`, `tools`, `status`, `preflight`) MUST still work cleanly without requiring a Telegram token.
2. **Unauthorized Telegram Senders & Forged Webhook Payloads:**
   - Any Telegram message from a chat ID other than the authenticated owner MUST be ignored/rejected with `0` tasks enqueued and `0` internal details disclosed.
   - Any webhook HTTP request lacking a valid HMAC-SHA256 signature MUST return `401`/`403` with `0` events enqueued.
3. **Slow Colab Cold Boot, Mid-Turn Drop, Rate Limit & Served Model Mismatch:**
   - Slow Colab cold boots wait indefinitely without idle-timeout aborts while respecting immediate clean process-group cancellation on `afk off` / `SIGINT` / `SIGTERM`.
   - Colab drops or rate limits mid-turn classify accurately as Colab unavailability, leave partial edits isolated in the stage worktree (`main` untouched), terminate child process groups (`0` zombies), and obey `"fail-fast"`, `"queue"` (`0` AGY calls, cooldown + operator Telegram notice), or explicit opt-in `"fallback-agy"` (with visible attribution).
   - If an explicit non-`"active"` model is configured while an interactive warm session serves a different model, NEVER hijack or reboot the user's session; fail fast or queue naming **both** requested and live served models with `0` AGY calls.
4. **Vision-Dependent Role on Text-Only Colab Model:**
   - Strictly caught before sending broken image payloads: routes visibly to vision-capable AGY only in `"hybrid"` / explicit `"fallback-agy"` mode; fails fast or queues with explicit capability-mismatch `{errors}` diagnostic and `0` AGY calls in strict `"platodoom-colab"` mode.
5. **Same-Batch Telegram Config Mutation + Status / Task Dispatch:**
   - Receiving `/provider ...` or `/agents ...` followed immediately by `/status` or `/task` inside the same Telegram poll batch MUST immediately reflect the updated persisted settings with `0` stale reads.
6. **Laptop Sleep/Wake, Duplicate Daemon Launch & Orphaned Locks:**
   - Launching `platodoom afk on` while a live factory PID already holds the lock fails fast with an actionable diagnostic naming the live PID; stale lockfiles from crashed processes recover safely.
   - Resuming from laptop sleep reconnects Telegram polling and tunnel health cleanly without duplicating active turns.
7. **Paused Repo Safety & Repo ID Typos:**
   - Tasks targeting a paused repo refuse execution cleanly (unless `--force` on `run-spec`); typoed repo IDs in Telegram commands return deterministic closest-match suggestions rather than silently failing or guessing a repo.
8. **Oversized Verbatim-CoT Session in Post-Turn Outer-Loop RSI:**
   - Fails fast **for that single session only** (`CONTEXT_WINDOW_EXCEEDED`, measured vs. target model limit, watermark unadvanced, `0` CoT trimming, `0` silent AGY fallback) while remaining sessions and the factory loop continue normally.
9. **Pure-`"agy"` Mode Independence & Secret Canary Breach:**
   - When switched to `"agy"` (including after previously using `"platodoom-colab"`), incurs `0 ms` Colab probing and `0` Colab boots.
   - Any surviving secret signature in credentials, filtered traces, diffs, or outbound payloads aborts fail-fast before disk write or transmission without printing the secret value.

---

## 6. Objectively Measurable `{correct required outputs}` (Acceptance Matrix)

Implementation is `{sufficient}` and passes `{correctness}` + end-to-end `{functionality}` ONLY when **all** of the following outcomes are verified against **real isolated runtime environments** (isolated `~/.platodoom/` home via env var, real local git repositories, real loopback OpenAI-compatible `/v1` Colab server, real loopback Telegram Bot API mock server, real webhook HTTP requests, and zero mutations to live `~/.rsi/`, live `~/.platodoom/`, or `/Users/diesel/desktop/mycastle` — never synthetic unit mocks alone):

1. **Standalone Packaging, Zero `myCastle` / `agy` Dependency & Auth Onboarding:**
   - Running in a clean isolated environment with **no `myCastle` directory present** and **no `agy` binary on `PATH`**:
     - Guided Telegram auth (`platodoom afk telegram setup`) validates token against loopback Telegram API, binds owner chat ID, writes `0600` credentials, masks tokens in `status`/`preflight`, and passes `telegram test`.
     - `platodoom afk preflight` and `platodoom afk status --json` complete in `< 1.0 s` with `0` LLM calls, `0` Colab boots, `0` writes into `~/.rsi/`, and exit code `0`.
     - All bundled runtime files pass standalone runtime-bundle manifest parity checks.
2. **Full Two-Way Telegram Control Plane, Security & Same-Batch Refresh:**
   - Against the loopback Telegram Bot API:
     - Non-owner chat IDs are `100%` rejected/ignored (`0` tasks enqueued, `0` secrets/state leaked).
     - Owner commands `/help`, `/repos` (pagination + keyword search), `/new <slug> --agents 3: <prompt>`, `/task <repo>: <prompt>`, `<repo>: <prompt>`, `/agents`, `/provider`, `/pause`, `/resume`, `/status`, `/rsi <note>`, question reply (`Q-NNN`), and Suggestion Card approval/dismissal (`S-NNN`) all execute end-to-end with verified state persistence.
     - Sending `/provider` or `/agents` followed immediately by `/status` in the **same poll batch** reflects `100%` of updated settings (zero stale reads).
3. **Dedicated Webhook Server, Isolated Tunnel, Triggers & Clean Daemon Teardown:**
   - Unsigned or bad-HMAC webhook requests return `401`/`403` with `0` enqueued events; validly signed GitHub issue/PR-review/comment webhooks enqueue cleanly into the priority event queue.
   - `platodoom afk on` + `platodoom afk off` starts and stops cleanly in `<= 15 s` with `0` lingering factory PIDs and `0` disruption to an unrelated dummy background `cloudflared`/sleep process; launching a second concurrent `afk on` fails fast on the exclusive PID lock.
4. **End-to-End Autonomous Inner Loop + Quality/Holdout/Judge + Worktree Isolation + Idle-Timeout Removal (`0` AGY Calls):**
   - Triggering a project creation or `run-spec` turn in default `"platodoom-colab"` mode against a live loopback OpenAI-compatible `/v1` server (including a simulated extended silent cold-boot delay exceeding legacy idle timers):
     - Runs triage -> spec -> orchestrator (strictly enforcing 18-role allowlist, banned roles, `max_agents`, global-only `max_pipeline_iterations`) -> parallel Sandcastle stages (`peakConcurrent >= 2`, zero 1-at-a-time lock) -> hidden holdout + satisfaction/pairwise judge -> branch delivery.
     - Completes with exit code `0`, `0` idle-timeout aborts, `0` `t = 0 s` aborts, `0` AGY calls, `0` duplicate warm-GPU boots, `0` interactive warm-session teardowns, `main` HEAD SHA and working tree `100%` unchanged, `0` `.platodoom/` files committed to git, `0` edits to target `QUALITY.md`, and `0` stray preview/browser/child PIDs.
   - Vision capability boundary verified live: text-only Colab model visibly routes vision roles to AGY in `"hybrid"` mode, and halts/queues cleanly with an explicit capability-mismatch `{errors}` diagnostic and `0` AGY calls in strict `"platodoom-colab"` mode.
   - `platodoom afk tools` (list/search/read/inspect/call/session) executes cleanly with progressive disclosure and `100%` secret redaction.
5. **Automatic Post-Turn Outer-Loop RSI Integration (FS-023 + FS-011) & Signal-Only Self-Improvement:**
   - Immediately following an inner-loop turn and human PR/Telegram `/rsi` feedback, the post-turn hook automatically runs FS-023's native FS-011 filter (`0` LLM calls, `0600` filtered trace with `100%` verbatim redacted CoT + `0600` redacted diff, suppressed duplicate `.sandcastle/logs/*.log`) and grades the turn in **1 scorer chat per session** on Colab (`0` AGY calls), persisting all outputs strictly under `~/.platodoom/rsi/`.
   - Clean passing turns trigger `0` self-improvement runs; failing turns or human PR feedback on a Judge-`PASS` build trigger isolated `--dry-run` self-improvement proposals respecting strict anti-spillover rules (`0` `QUALITY.md` edits, `0` global taste files).
   - An extreme verbatim-CoT outlier during post-turn RSI fails fast **for that single session only** (`CONTEXT_WINDOW_EXCEEDED`, watermark unadvanced, `0` CoT trimming) while remaining sessions and the factory daemon continue normally.
6. **Outage, Model Mismatch, Secret Canary & Pure-AGY Switch-Back Non-Regression:**
   - Simulating Colab offline, active warm-session model mismatch (naming both requested and live served models with `0` hijacks/teardowns), rate limits, and mid-turn drops under `"fail-fast"`, `"queue"`, and explicit `"fallback-agy"` produces accurate error classification and strictly `0` AGY calls unless `"fallback-agy"` is opted in.
   - Synthetic secrets injected across config, Telegram output, filtered traces, CoT, Blackboards, and diffs are `100%` redacted (`0600` perms), and a deliberate unredacted bypass halts fail-fast with `0` writes/sends and without echoing the secret.
   - Switching `platodoom-colab` -> `agy` produces strictly `0` Colab probes or boots across `status`, `preflight`, and Telegram `/status`.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-026 Part 2 of 2 (Native Autonomous AFK Software Factory)

> **Run:** `20261223T053708-820-8xgn` | **Branch:** `agent/codebase-mapper-20261223T053708-820-8xgn`
> **Target Specification:** `functional_specification_026.md` (Part 2 of 2 Scope Override)
> **Domain Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)
> **Reference Source (READ-ONLY — zero runtime dependency):** `/Users/diesel/Desktop/myCastle`

---

## 1. Executive Summary & Architectural Invariants

FS-026 **Part 1 of 2** is **merged and complete** on this branch (`HEAD`). It delivered the foundation layer under `platodoom/afk/`: canonical paths/constants (`paths.py`), fail-fast `settings.json`/`repos.json` schema validation (`config_schema.py`), cross-process locked state + PGID ledger (`state.py`), priority event queue (`event_queue.py`), provider/catalog status guards (`provider_status.py`), guided onboarding (`onboarding.py`), Telegram bot API + 9-tier intent parser + human Q&A + suggestion cards (`telegram.py`, `telegram_commands.py`, `human_questions.py`, `suggestions.py`), phone-driven project bootstrap (`project_bootstrap.py`), isolated Cloudflare tunnel + HMAC webhook server (`tunnel.py`, `webhook_server.py`), local FS watchers + sleep/wake monitor + launchd schedule + process groups + calendar chores (`local_watchers.py`, `sleep_wake.py`, `schedule.py`, `process_groups.py`, `chores.py`), git/gh API helpers (`git_gh.py`), 7 deterministic zero-LLM trigger scanners (`triggers/*`), and 13 dynamic tool/MCP/skill discovery modules (`tools/*`).

**FS-026 Part 2 of 2** completes the native autonomous AFK Software Factory inside `platodoom-cli` with **1:1 behavioral parity** to `/Users/diesel/Desktop/myCastle` while maintaining **zero runtime dependency on `myCastle` or Node `@ai-hero/sandcastle`**:

1. **Zero Shadow Catalog / Zero Custom VRAM Math:** All model metadata, LLM-vs-diffusion filtering, and vision capability checks MUST delegate directly to `platodoom/catalog.py` (`MODEL_CATALOG`, `is_vision_capable_model`) and `platodoom/afk/provider_status.py` (enforced by `tests/test_fs015_local_control_plane.py`).
2. **Zero Runtime Dependency on `myCastle`:** All 8 control-plane prompt files + 18 Sandcastle inner-loop role prompt files MUST be bundled under `platodoom/afk/prompts/`, de-personalized (`~/.platodoom/afk/`, `platodoom afk tools`), and included in `RUNTIME_BUNDLE_MANIFEST`.
3. **Zero Idle-Timeout Killer on Long-Running Inner-Loop Agents:** Native Python Sandcastle workers MUST NOT kill long-running `agy` or `platodoom` Colab sessions on idle timers; cancellation happens strictly via explicit `threading.Event` / `AbortSignal` / `SIGTERM` / `SIGINT` or sleep/wake teardown with deterministic `-pgid` cleanup.
4. **Warm-GPU Borrowing & Non-Hijacking:** Colab turns MUST reuse `platodoom/rsi/omp_runner.py:ColabEndpointManager` (borrow warm lease via `platodoom/leases.py`, serialize single-VM cold boot under lock, fail fast with `COLAB_MODEL_MISMATCH` rather than hijacking a live interactive session serving a different model).
5. **Pure-AGY Zero-Subprocess Invariant:** When global `providers.default == "agy"` and no enrolled repo overrides `provider` away from `"agy"`, zero Colab/GPU probes or boots execute.
6. **Lockstep Bundle Manifest Parity:** `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` MUST stay byte-for-byte identical (currently **134** entries) and every listed file MUST exist on disk.

---

## 2. Current Project Shape & Entry Points

### 2.1 Repository Layout & Packaging

| Path | Role | Current Part 2 Status |
| :--- | :--- | :--- |
| `package.json` | npm package (`platodoom-cli` v1.6.1, `"dependencies": {}`), ships `bin/`, `platodoom/`, `scripts/` | Already ships entire `platodoom/` tree (including future `platodoom/afk/prompts/`) |
| `bin/platodoom.mjs` | Node.js launcher + bootstrapper with `RUNTIME_BUNDLE_MANIFEST` (134 entries) | **MUST EDIT:** add every new Part 2 `.py` & bundled `.md` prompt in lockstep with `platodoom/bundle.py` |
| `platodoom/bundle.py` | Python runtime bundle manifest (`RUNTIME_BUNDLE_MANIFEST`, 134 entries) + SHA-256 digest & integrity verifier | **MUST EDIT:** lockstep mirror of `bin/platodoom.mjs` |
| `platodoom/cli.py` | Top-level Python CLI dispatcher (`platodoom ...`) | **ALREADY WIRED:** `L719-727` routes `platodoom afk ...` -> `platodoom.afk.cli:run_afk_cli` and `platodoom auth telegram\|afk ...` -> `platodoom.afk.onboarding:run_auth_afk_cli` |
| `platodoom/repl.py` | Interactive terminal REPL (`platodoom`) | **MUST EDIT:** `/afk ...` missing; `/auth` (`L2518`) only handles `status`, `reset`, and default Colab auth (missing `/auth telegram` and `/auth afk`); footer (`L1520`) omits `/afk` |
| `platodoom/session.py` | Interactive session manager, `BUILTIN_SLASH_COMMANDS` (`L98-130`), `handle_slash_command` (`L6733-6845`), `/help` (`L7079-7105`) | **MUST EDIT:** add `/afk` to `BUILTIN_SLASH_COMMANDS`, route `/afk ...` and `/auth telegram\|afk ...`, document in `/help` |
| `platodoom/afk/` | Merged FS-026 Part 1 AFK foundation (22 top-level modules + `tools/` [13] + `triggers/` [7]) | **EXTEND:** edit 6 existing modules + add Part 2 Brain/Engine/Eval/Daemon modules + `prompts/` |
| `platodoom/rsi/` | Merged FS-023 Native Self-Improvement Engine (20 modules + `prompts/` [11]) | **EXTEND:** add Golden-Test Diff Lock, explicit AFK-turn extract inputs, RSI quota-queue/turn-failure state, and AGY usage/read-only/MCP-scoping helpers |
| `platodoom/sandcastle.py` | Lightweight 4-role interactive `/sandcastle` runner (1715 lines) | **KEEP INTACT** for interactive `/sandcastle`; Part 2's 18-role AFK Blackboard Sandcastle inner loop lives in `platodoom/afk/sandcastle_engine.py` + `platodoom/afk/blackboard.py` |
| `scripts/omp_qwen_adapter.py` | Live `omp` RPC harness driver for Colab Qwen/OpenAI-compatible models | **REUSE AS-IS** via `platodoom/rsi/omp_runner.py` |

### 2.2 Active CLI & REPL Entry Points

```text
Shell CLI:
  bin/platodoom.mjs
    └─> python3 -m platodoom.cli <argv>
          ├─ "afk" ...               ──> platodoom.afk.cli:run_afk_cli(argv)         [ALREADY WIRED]
          ├─ "auth" "telegram"|"afk" ──> platodoom.afk.onboarding:run_auth_afk_cli() [ALREADY WIRED]
          ├─ "rsi" ...               ──> platodoom.rsi.cli:run_rsi_cli(argv)         [ALREADY WIRED]
          └─ "sandcastle" ...        ──> platodoom.sandcastle:run_sandcastle_cli()   [ALREADY WIRED]

Interactive REPL (platodoom/repl.py & platodoom/session.py):
  /sandcastle ...  ──> platodoom.sandcastle:run_sandcastle_cli()        [ALREADY WIRED: repl.py L2664]
  /rsi ...         ──> platodoom.rsi.cli:run_rsi_cli()                  [ALREADY WIRED: repl.py L2689]
  /auth ...        ──> Colab onboarding ONLY                            [GAP: needs /auth telegram & /auth afk]
  /afk ...         ──> NOT YET ROUTED                                   [GAP: needs repl.py + session.py wiring]
```

### 2.3 Existing `platodoom/afk/cli.py` Part 2 Plugin Hook

`platodoom/afk/cli.py` ALREADY built a Part 2 extension hook:
- `register_subcommand_handler(name: str, handler: Callable[..., int]) -> None` (`L72`)
- `get_registered_subcommand_handlers() -> Dict[str, Callable[..., int]]` (`L80`)
- `run_afk_cli(...)` (`L729`) checks `_EXTRA_SUBCOMMANDS` **before** built-in Part 1 handlers.
- Currently implemented built-in subcommands: `help`, `status` (Part 1 lite), `preflight` (Part 1 lite), `auth`/`setup`, `telegram`, `provider`, `repos`, `schedule`, `tools`.
- **Missing Part 2 subcommands:** `on` / `start`, `off` / `stop`, `drain`, `run-once`, `run-spec`, plus upgraded `status` (full daemon/tunnel/queue/RSS/RSI/quota snapshot) and upgraded `preflight` (validating all 26 bundled prompts, Playwright/ffmpeg for GUI repos, and live provider checks).
- **Important wiring note:** `run_afk_cli` must trigger a lazy registration call (e.g. `_ensure_part2_handlers_registered()` importing Part 2 CLI handlers) so fresh invocations of `platodoom afk on|off|drain|run-once|run-spec` always find the Part 2 handlers without requiring callers to pre-import another module.

---

## 3. End-to-End Dataflow & Storage Layout

### 3.1 On-Disk Storage Architecture

```text
~/.platodoom/
├── afk/                                    # Resolved by platodoom/afk/paths.py:resolve_afk_paths()
│   ├── config/                             # mode 0700
│   │   ├── settings.json                   # mode 0600 (providers, satisfaction_loop, limits, retention, github, telegram, tunnel, rsi, schedule)
│   │   ├── repos.json                      # mode 0600 (enrolled repos[], mode, interface_type, provider, runtime, chores)
│   │   └── .env                            # mode 0600 (AFK_TELEGRAM_BOT_TOKEN, AFK_GITHUB_WEBHOOK_SECRET, etc.)
│   ├── state/                              # mode 0700
│   │   ├── afk-state.json                  # round_robin_index, task_attempts, completed_specs_by_repo, shipped_judge_turns_by_repo, recent_provider_runs, factory_paused, active_turn, chore_runs_by_repo
│   │   ├── afk-runtime-pids.json           # POSIX PGID ledger (pgid, pid, port, label, repo_id, turn_id, kind, owner_pid, socket_path)
│   │   ├── afk.lock                        # Exclusive daemon/drain/run-spec PID lock (flock + JSON metadata)
│   │   ├── daemon-status.json              # [PART 2 ADD] Live daemon state (on/paused/off, pid, started_at, idle_since, tunnel, webhooks_by_repo, rss_mib)
│   │   ├── event-queue.json                # Priority durable EventQueue + delivery_id dedupe ring (max 500)
│   │   ├── human-questions.json            # Telegram Q-NNN records + update_offset + unauthorized audit
│   │   ├── suggestions.json                # S-NNN suggestion cards + dismissed fingerprints
│   │   └── agy-usage-cache.json            # [PART 2 ADD] Persisted `agy usage --json` snapshot for 0-network `status`
│   ├── runs/
│   │   └── <turn_id>/                      # Per-turn artifacts: triage.json, spec-review.json, seed.md, visible-checklist.md,
│   │                                       # orchestrator-config.json, tools-turn-state.json, round-<N>/ (stage-a, stage-b,
│   │                                       # evidence/, judge-verdict.json, pairwise-verdict.json), sandcastle logs & blackboards
│   ├── holdouts/                           # [PART 2 ADD, mode 0700] Out-of-repo hidden holdouts:
│   │   └── <repo_id>/<turn_id>/holdout.json  # STRICTLY outside worktree; NEVER passed to Orchestrator or Stage 1-4 workers!
│   ├── worktrees/                          # [PART 2 ADD] Isolated per-turn AFK git worktrees:
│   │   └── <repo_id>/<turn_id>/            # Ephemeral turn worktree on branch `afk/turn-<turn_id>` (cleaned in finally)
│   ├── logs/                               # Daemon, drain, run-spec, and per-turn logs
│   └── cloudflared/                        # Isolated factory Cloudflare Tunnel config/credentials (never touches unrelated tunnels)
│
├── rsi/                                    # Resolved by platodoom/rsi/config.py:resolve_rsi_paths()
│   ├── state/
│   │   ├── watermark.json                  # Scored session IDs + rsi_internal_ids
│   │   ├── unreviewed-failures.json        # Failed scorer verdicts + [PART 2] turn failure events
│   │   ├── human-feedback-events.json      # Condition C PR review / unmerged closure / judge-disagreement events
│   │   ├── resume-queue.json               # Queued sessions for resume
│   │   ├── quota-queue.json                # [PART 2 ADD] Deferred scoring/improve work + provider_cooldowns
│   │   └── improve-runs.json               # [PART 2 ADD] Weekly improve throttle ledger
│   └── runs/<run_id>/                      # manifest.json, filtered/, diffs/, scores/, score-index.json, proposals.json
│
└── platodoom/afk/prompts/                  # [PART 2 ADD — BUNDLED IN PACKAGE + RUNTIME_BUNDLE_MANIFEST]
    ├── control-plane/                      # 8 prompt .md files (triage, spec, spec-reviewer, orchestrator, exploratory-qa, holdout-planner, satisfaction-judge, judge-pairwise)
    └── roles/                              # 18 allowed Sandcastle role .md files (6 Stage 1, 5 Stage 2, 5 Stage 3, 2 Stage 4)
```

### 3.2 End-to-End Runtime Dataflow (Part 2 Complete Factory Loop)

```mermaid
flowchart TD
    subgraph Ingress["Event-Driven Ingress (Part 1 + Part 2 Appliance)"]
        TG["Telegram Long-Poll<br/>(telegram_commands.py)"]
        WH["GitHub Webhook + Tunnel<br/>(webhook_server.py + tunnel.py)"]
        FS["Local FS Watchers<br/>(local_watchers.py)"]
        CH["Chore Calendar Ticker<br/>(chores.py)"]
        CLI["CLI/REPL: on/drain/run-once/run-spec<br/>(afk/cli.py + repl.py + session.py)"]
    end

    EQ["Priority EventQueue<br/>(event_queue.py)"]
    TG --> EQ
    WH --> EQ
    FS --> EQ
    CH --> EQ
    CLI --> EQ

    subgraph Coord["Single-Turn Coordinator (coordinator.py — Concurrency 1)"]
        S1["Step 1: Disk Floor + Orphan Sweep +<br/>Quota Queue Drain + Telegram Poll + Quota Gate"]
        S2["Step 2-3: Zero-LLM Trigger Scan +<br/>Human Feedback Correlation + Fair Rotation"]
        S4A["Branch Sync + Isolated Worktree +<br/>QUALITY.md Anchor (git_stacking.py, quality_contract.py)"]
        S1 --> S2 --> S4A
    end

    EQ --> S1

    S4A -->|"exploratory-qa"| EQA["Exploratory QA (2/2 Flake Gate)<br/>-> S-NNN Suggestion Cards"]
    S4A -->|"propose_only chore"| PCH["Propose-Only Chore (Read-Only)<br/>-> S-NNN Suggestion Cards"]
    S4A -->|"human-spec"| SR["Branch B1: spec-reviewer<br/>(already-satisfied | ask-human | approved/refined)"]
    S4A -->|"issue/PR/error/goal/tg"| TR["Branch B2: triage<br/>(ignore | ask-human | propose-feature | needs-spec | run-afk)"]
    TR -->|"needs-spec"| SP["spec role -> internal spec.md"]

    SR -->|"approved/refined"| HP
    TR -->|"run-afk"| HP
    SP --> HP

    subgraph Loop["Best-of-N Satisfaction Polish Loop (polish_loop.py + evaluation_cascade.py)"]
        HP["holdout-planner<br/>-> visible-checklist.md + hidden ~/.platodoom/afk/holdouts/.../holdout.json"]
        ORCH["orchestrator<br/>-> Validated JSON RunConfig (<=18 roles, <=max_agents, 0 .mts)"]
        SC["Native Python Sandcastle Inner Loop<br/>(sandcastle_engine.py + blackboard.py)<br/>Stages 1->2->3->4 in isolated git worktrees"]
        STGA["Stage A: Fast Build/Lint/Unit +<br/>Golden-Test Diff Lock + QUALITY.md Immutability"]
        STGB["Stage B: Live Runtime Proof<br/>(GUI: single Chromium 1280x720 + 390x844 + ffmpeg 3x2 + blank/frozen)<br/>(CLI: isolated tmpdir probes + repeat-run) + probe-binder"]
        STGC["Stage C: Independent Read-Only satisfaction-judge<br/>(6 Universal Dimensions, binary PASS/BLOCK/INSUFFICIENT_EVIDENCE)"]
        PW["judge-pairwise Tournament<br/>(2-Pass A/B + B/A Swapped Comparison)"]
        REC["orchestrator Recovery<br/>(retry | needs-spec | ask-human)"]

        HP --> ORCH --> SC --> STGA
        STGA -->|"FAIL"| REC
        STGA -->|"PASS"| STGB --> STGC
        STGC -->|"Compare vs Best"| PW
        PW -->|"Not All PASS & round < max"| ORCH
        REC -->|"retry"| SC
    end

    PW -->|"Best Checkpoint Verified"| STK["git_stacking.py:<br/>Clean Squash/Stack onto origin/afk_branch + Cumulative PR<br/>(NEVER auto-merges to main)"]
    STK --> TD["Step 5 Finally: Guaranteed -pgid + Port +<br/>MCP Sessions + Worktree + Checkpoint Ref Teardown"]
    EQA --> TD
    PCH --> TD
    TD --> RSI["Step 6: Immediate Post-Turn FS-023 Outer-Loop RSI Hook<br/>(outer_loop_hook.py -> extract -> score -> Condition A/B/C improve)"]
```

---

## 4. Existing Modules & Functions to Reuse (Zero Duplication)

### 4.1 Merged Part 1 Modules under `platodoom/afk/`

| Module | Key Reusable Exports & Signatures | Part 2 Consumers |
| :--- | :--- | :--- |
| `platodoom/afk/paths.py` | `AfkPaths`, `resolve_afk_paths(env=None)`, `ensure_afk_layout(paths=None)`, `AFK_STAGE_ROLES`, `AFK_ALLOWED_ROLES` (18), `AFK_EXCLUDED_ROLES` (4), `AFK_MAX_AGENTS_LIMIT=18`, `AFK_DEFAULT_MAX_PIPELINE_ITERATIONS=2`, `AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND=3`, `VALID_PROVIDER_MODES`, `VALID_FAILOVER_POLICIES`, `VALID_AGY_MODELS`, `resolve_env_secret(key, paths=None, env=None)`, `upsert_afk_env_secret(...)` | Every Part 2 module (extend `AfkPaths` with `holdouts_dir`, `worktrees_dir`, `daemon_status_path`, `prompts_dir`, `agy_usage_cache_path`) |
| `platodoom/afk/config_schema.py` | `SchemaValidationError`, `default_settings_dict()`, `default_repos_dict()`, `validate_settings_object(raw, file_path, ...)`, `load_and_validate_settings(...)`, `validate_repos_object(raw, file_path, ...)`, `load_and_validate_repos(...)`, `resolve_max_pipeline_iterations_cap(settings)`, `resolve_effective_max_agents(repo, settings)`, `upsert_settings_providers_config(...)`, `upsert_settings_satisfaction_loop_config(...)`, `upsert_settings_tunnel_config(...)`, `append_enrolled_repo(...)`, `update_enrolled_repo(...)`, `remove_enrolled_repo(...)`, `discover_host_mcp_servers(env=None, cwd=None)` | Control-plane, coordinator, appliance, polish loop, Sandcastle engine (extend with the 9 control-plane JSON schema builders & validators) |
| `platodoom/afk/state.py` | `PidLockError`, `PidLockHandle`, `with_cross_process_lock(target_path, ...)`, `acquire_exclusive_pid_lock(lock_path, metadata)`, `inspect_pid_lock(lock_path)`, `is_pid_alive(pid)`, `compute_failure_fingerprint(stage, error, file_path)`, `load_afk_state(paths)`, `update_afk_state(mutator, paths)`, `record_task_attempt(signal_id, ...)`, `unblock_task(signal_id, ...)`, `mark_spec_completed(...)`, `mark_task_skipped(...)`, `record_repo_served(...)`, `record_shipped_judge_turn(...)`, `find_shipped_judge_turn(...)`, `set_factory_paused_state(...)`, `record_webhook_delivery_id(...)`, `consume_interrupted_active_turn(...)`, `record_chore_run(...)`, `load_runtime_pgids(...)`, `register_runtime_pgid(...)`, `unregister_runtime_pgid(...)`, `resolve_runtime_owner_pid(...)` | Coordinator, appliance, gui_runtime, llm_runner, sandcastle_engine, outer_loop_hook |
| `platodoom/afk/event_queue.py` | `EVENT_PRIORITIES`, `EventQueue(queue_path=..., paths=...)` with `.enqueue(...)`, `.requeue_front(...)`, `.pop_next()`, `.wait_for_next(timeout_sec, cancel_event)`, `.is_duplicate_delivery(delivery_id)`, `.mark_delivery_seen(delivery_id)`, `.get_summary()`, `.ack(...)`; `summarize_event_queue_store(raw)` | Appliance daemon, coordinator, webhook server, local watchers, chores, status |
| `platodoom/afk/provider_status.py` | `is_diffusion_or_non_llm_profile(profile)`, `is_model_vision_capable(model_name, catalog=None)`, `validate_platodoom_targets_against_catalog(targets, ...)`, `resolve_effective_provider_config(settings, repo=None)`, `is_pure_agy_configuration(settings, repos=None)`, `collect_live_colab_status_summary(settings, repos=None, env=None)` | `llm_runner.py`, `control_plane.py`, `sandcastle_engine.py`, `coordinator.py`, `outer_loop_hook.py` |
| `platodoom/afk/process_groups.py` | `ProcessGroupHandle`, `TeardownVerificationError`, `is_process_group_alive(pgid)`, `send_signal_to_group(pgid, sig)`, `spawn_detached_process_group(...)`, `teardown_process_group(handle, grace_sec=..., port_verify_timeout_sec=...)`, `cleanup_orphaned_processes(...)`, `cleanup_turn_runtime_processes(...)`, `sample_process_rss_mib_by_pids(pids)` | `gui_runtime.py`, `llm_runner.py`, `sandcastle_engine.py`, `coordinator.py`, `appliance.py` |
| `platodoom/afk/sleep_wake.py` | `SleepInterruptedError`, `ShutdownInterruptedError`, `is_sleep_interruption_error(err, cancel_event)`, `is_shutdown_interruption_error(err, cancel_event)`, `is_operational_interruption_error(err, cancel_event)`, `throw_if_operational_interruption(cancel_event, err)`, `SleepWakeMonitor` | Appliance daemon, coordinator, polish loop, evaluation cascade, gui_runtime, visual_evidence |
| `platodoom/afk/telegram.py` | `TelegramApiError`, `resolve_telegram_credentials(settings, ...)`, `send_telegram_message(...)`, `get_telegram_updates(...)`, `send_telegram_document(...)` | Coordinator ship summary, escalation, appliance startup/shutdown alerts |
| `platodoom/afk/telegram_commands.py` | `TelegramRuntimeHooks` (dataclass with ALL daemon callbacks pre-defined!), `parse_telegram_intent(text, ...)`, `route_authorized_telegram_message(message, hooks=..., ...)` | Appliance Telegram long-poll loop & coordinator short-poll |
| `platodoom/afk/human_questions.py` | `load_human_questions_store(...)`, `get_open_human_questions(...)`, `escalate_task_to_human(...)`, `resolve_open_questions_for_signal(...)`, `poll_and_process_telegram_updates(...)` (returns `config_updated` flag for same-batch reload!) | Coordinator, control-plane (`triage` / `spec-reviewer` / `orchestrator` recovery), appliance |
| `platodoom/afk/suggestions.py` | `compute_suggestion_fingerprint(...)`, `load_suggestions_store(...)`, `publish_suggestion_card(...)`, `mark_suggestion_shipped(...)` | Coordinator (Exploratory QA, propose-only chores, shipped approved proposals) |
| `platodoom/afk/chores.py` | `PROPOSE_CHORE_JSON_SCHEMA`, `ChoreCalendarTicker`, `run_propose_only_chore_turn(..., structured_llm_runner=..., worktree_integrity_guard=...)` | Appliance (calendar ticker) + Coordinator (Branch A2 passes Part 2's `llm_runner` + read-only worktree guard!) |
| `platodoom/afk/triggers/index.py` | `scan_all_repos(repos, settings, state, ..., live_url_probe_fn=...)`, `select_next_work_candidate(signals, repos, state)` | Coordinator Step 2-3 + Appliance catch-up scan |
| `platodoom/afk/triggers/specs_scanner.py` | `parse_spec_metadata(text, rel_path)`, `resolve_specs_base_ref(repo)` | Coordinator `run_single_spec_turn` (`run-spec`) |
| `platodoom/afk/triggers/github_scanner.py` | `AFK_BOT_COMMENT_MARKER`, `scan_repo_github_signals(...)` | Coordinator escalation comments & PR feedback scan |
| `platodoom/afk/local_watchers.py` | `LocalSpecsWatcherManager` (`start`, `refresh_repos`, `stop`) | Appliance daemon |
| `platodoom/afk/tunnel.py` | `CloudflareTunnelSupervisor` (`start`, `stop`, `get_status`), `run_tunnel_setup(...)` | Appliance daemon |
| `platodoom/afk/webhook_server.py` | `GitHubWebhookServer` (`start`, `stop`, `port`), `sync_repo_webhooks(...)`, `parse_github_webhook_event(...)` | Appliance daemon |
| `platodoom/afk/schedule.py` | `get_launchd_drain_schedule_status(...)` | `collect_afk_status_snapshot` |
| `platodoom/afk/git_gh.py` | `check_gh_auth_detailed`, `list_issues`, `create_issue`, `comment_issue`, `edit_issue_labels`, `close_issue`, `list_failed_workflow_runs`, `git_resolve_ref_sha`, `git_is_ancestor`, `git_get_blob_sha`, `git_show_file_at_ref`, `git_list_tree_at_ref`, `resolve_committed_default_ref` | Coordinator, git_stacking, quality_contract (extend with PR & rebase helpers in §6.1) |
| `platodoom/afk/tools/*` | `build_agent_child_env`, `append_tool_discovery_hint`, `read_raw_host_mcp_configs`, `list_live_host_mcp_server_names`, `merge_effective_allowed_mcp_servers`, `teardown_turn_sessions`, `redact_text`, `redact_mcp_server_config`, `run_tools_cli` | `llm_runner.py`, `sandcastle_engine.py`, `coordinator.py`, `control_plane.py` |

### 4.2 Existing `platodoom` Core & `platodoom/rsi/` Modules to Reuse

| Module | Exact Reusable Primitives | How Part 2 Uses Them |
| :--- | :--- | :--- |
| `platodoom/catalog.py` | `MODEL_CATALOG`, `resolve_model_profile(alias)`, `is_vision_capable_model(alias)`, `get_default_model()` | Single Source of Truth for PlatoDoom model resolution, LLM filtering, `max_model_len`, and vision capability checks |
| `platodoom/vision.py` | Multimodal image attachment validation & payload preparation | Used whenever vision-capable Colab models inspect screenshots / 3x2 strips |
| `platodoom/leases.py` | `acquire_borrower_lease(...)`, `release_lease(...)`, `list_live_sessions(...)`, `get_active_session(...)` | Non-destructive warm-GPU borrowing & non-hijacking checks (`ColabModelMismatchError`) |
| `platodoom/rsi/omp_runner.py` | `ColabEndpointManager` (warm borrow + single-VM serialized cold-boot + `ColabModelMismatchError` + `ColabEndpointUnavailableError`), `run_omp_rsi_turn(...)`, `extract_first_json_object(...)`, `OmpTurnResult` | Backbone for `platodoom-colab` control-plane structured turns, Sandcastle stage turns, and post-turn RSI scoring/improving |
| `platodoom/rsi/agy_runner.py` | `run_agy_stream_json(...)`, `AgyExecutionError`, `AgyTurnResult`, `infer_quota_bucket(...)`, `parse_quota_reset_info(...)`, `archive_and_clean_rsi_conversation(...)` | Backbone for `agy` control-plane & Sandcastle turns (extend with `query_agy_usage_json`, `prepare_scoped_mcp_workdir`, read-only/deny-shell/MCP-allowlist enforcement) |
| `platodoom/rsi/extract.py` | `run_extract_stage(...)`, `discover_platodoom_sessions(...)`, `discover_sandcastle_log_files(...)` | Post-turn RSI hook calls `run_extract_stage` with explicit turn sessions/logs/blackboards (after adding optional explicit params) |
| `platodoom/rsi/score.py` | `run_score_stage(...)`, `load_scorer_templates(...)` | Post-turn RSI hook scores every AFK turn (pass, fail, or escalate) |
| `platodoom/rsi/improve.py` | `run_improve_stage(...)` | Condition A (7d / >=5 unreviewed failures), Condition B (backlog >=15 / >=21d), Condition C (immediate human PR feedback / judge-disagreement calibration) |
| `platodoom/rsi/diff_gen.py` | `detect_has_test_diff(...)`, `generate_session_diff(...)` | Extend with `inspect_golden_test_mutations(patch_content)` for Stage A & `git_stacking.py` Golden-Test Diff Lock |
| `platodoom/rsi/state.py` | `load_unreviewed_failures`, `append_unreviewed_failures`, `mark_failures_reviewed`, `record_human_feedback_event`, `load_human_feedback_events`, `mark_human_feedback_processed`, `load_resume_queue`, `enqueue_resume_sessions`, `dequeue_resume_sessions` | Reuse directly; extend with `quota-queue.json`, `turn_failure_events`, `get_unreviewed_failure_stats`, `record_improve_run` |
| `platodoom/rsi/preflight.py` | `PreflightError`, `validate_model_hardware_compatibility`, `verify_prompt_assets`, `run_preflight` | Reuse in `platodoom afk preflight` & pre-turn guards |
| `platodoom/rsi/fs_utils.py` | `write_atomic`, `read_json_safe`, `ensure_dir_cached`, `generate_run_id`, `create_run_logger` | Reuse for atomic artifacts, run IDs, and structured logging |
| `platodoom/rsi/secret_guard.py` | 3-pass outbound secret scrubbing & canary verification | Reuse before any outbound prompt/PR/Telegram/RSI emission |

---

## 5. Complete 1:1 Behavioral Parity Map (`myCastle` Reference -> Native `platodoom-cli` Part 2)

### 5.1 New Part 2 Python Modules Under `platodoom/afk/`

| Target Native Module | Reference `myCastle` Source | Core Responsibilities & Key Public Contracts |
| :--- | :--- | :--- |
| `platodoom/afk/llm_runner.py` | `myCastle/rsi/platodoom-runner.mjs` + `myCastle/rsi/agy-runner.mjs` + `myCastle/afk/control-plane.mjs` dispatch | Unified multi-provider runner for `agy`, `platodoom-colab`, and `hybrid`: `PlatodoomRunnerError` (`COLAB_UNAVAILABLE`, `COLAB_MODEL_MISMATCH`, `COLAB_VISION_MISMATCH`, `COLAB_CONTEXT_OVERFLOW`, `COLAB_RATE_LIMIT`, `MCP_ALLOWLIST_VIOLATION`, `READ_ONLY_VIOLATION`), `resolve_role_dispatch_target(...)`, `compute_orchestrator_allowed_models(...)`, `run_structured_control_plane_turn(...)`, `run_agentic_stage_turn(...)`. Delegates Colab directly to `platodoom.rsi.omp_runner.ColabEndpointManager` (in-process Python + `omp` RPC — zero subprocess `platodoom` recursion!) and AGY to `platodoom.rsi.agy_runner.run_agy_stream_json`. Enforces pure-AGY 0-call short-circuit, vision boundary (`COLAB_VISION_MISMATCH` vs visible AGY routing in `hybrid`/`fallback-agy`), scoped `.agents/mcp_config.json`, read-only/deny-shell, and schema-repair retry (max 1 repair turn). |
| `platodoom/afk/quality_contract.py` | `myCastle/afk/quality-contract.mjs` (493 lines) | `STARTER_QUALITY_MD` (full 6-dimension contract with `Quality Tier: production \| prototype`, Judge Verdict Rules, Verify Commands, Operator-Managed Project Direction), `parse_quality_contract(text)`, `ensure_repo_quality_contract(worktree_path, quality_rel_path="QUALITY.md")`, `verify_quality_contract_immutable(worktree_path, anchor_sha, quality_rel_path)` (fail-fast `QualityContractTamperedError` if any worker modifies `QUALITY.md`!). |
| `platodoom/afk/holdout_checklist.py` | `myCastle/afk/holdout-checklist.mjs` (509 lines) | `generate_dual_checklists(...)`: runs `holdout-planner` read-only, validates via `validate_holdout_plan_output` (5–12 scenarios `H1..Hn`, 10 categories, declarative `gui_steps`/`cli_commands`/`manual_evidence`), writes **visible** checklist inside `run_dir/visible-checklist.md` (passed to Orchestrator/workers) and **hidden** holdout strictly out-of-repo under `~/.platodoom/afk/holdouts/<repo_id>/<turn_id>/holdout.json` (`0o700`/`0o600`, NEVER passed to workers), plus `append_discovered_regression_checks(...)` & `load_holdout_checklist(...)`. |
| `platodoom/afk/static_preview_server.py` | `myCastle/afk/static-preview-server.mjs` (128 lines) | Zero-dependency Python `http.server` static preview server (callable via `python3 -m platodoom.afk.static_preview_server --root <dir> --host 127.0.0.1 --port <port>`) with SPA fallback, path traversal block, and clean MIME types for bootstrap GUI repos without a bundler dev server. |
| `platodoom/afk/gui_runtime.py` | `myCastle/afk/gui-runtime.mjs` (1971 lines) | Reuses `process_groups.py` for detached `-pgid` spawn/teardown; adds `PortCollisionError`, `AppStartupError`, `with_browser_mutex` (reentrant thread-local concurrency-1 lock for 8 GiB RAM safety), `check_port_availability` (IPv4 `127.0.0.1` + IPv6 `::1` + `lsof` holder detection), `allocate_ephemeral_port`, `discover_bootstrap_runtime(repo, worktree_path)` (auto-discovers Stage A commands + GUI/CLI runtime without mutating `repo`), `start_and_wait_for_app(...)`, `run_stage_a_fast_commands(...)`, `run_playwright_click_through_suite(...)`, `run_cli_verification(...)`, `run_cli_live_probes(...)` (isolated tmpdir + repeat-run + regex assertions), `run_with_flake_quarantine(...)` (`1/2` flake vs `2/2` confirmed defect). |
| `platodoom/afk/visual_evidence.py` | `myCastle/afk/visual-evidence.mjs` (1612 lines) | `build_bounded_telemetry_payload(raw_events)` (`<=200` entries / `<=32 KiB`, prioritizing `pageerror`/`requestfailed`/`http_error`), `inspect_screenshot_blank_or_solid(image_path)` (`ffmpeg` 160x90 raw RGB24 std-dev + dominant-color detector), `inspect_video_frozen_frames(video_path)` (`ffmpeg` 4fps 160x90 RGB24 frame-diff detector), `extract_failure_keyframe_strip(...)` (two-pass clipped `ffmpeg` 3x2 tile `<=512 KiB` with 480px PNG / q4 JPEG fallback), `capture_multi_viewport_evidence(...)` (single shared headless Playwright Chromium: Desktop `1280x720` with video + interactive controls inventory + holdout actions + ARIA snapshot, then Mobile `390x844` overflow & broken-image audit + ARIA snapshot -> close browser -> parallel ffmpeg checks), `capture_playwright_evidence(...)`, `prune_retention_artifacts(...)` (`video_retention_days` TTL + `max_video_dir_gib` LRU + merged PR cleanup + orphan worktree sweep). Note: invoke Playwright via `playwright.sync_api` (or fallback Node helper if only Node Playwright is installed; fail fast in `preflight` if GUI repos lack Playwright/ffmpeg). |
| `platodoom/afk/blackboard.py` | `myCastle/engine/sandcastle-engine.mts` (`BlackboardServer`) + `myCastle/bin/blackboard` | Native Python `ThreadingHTTPServer` bound to `127.0.0.1:0` implementing exact Blackboard HTTP API: `POST /api/finding`, `POST /api/request` (with conditional-agent wake + disabled-target `TARGET_DISABLED_UNFULFILLABLE`), `POST /api/claim` (request claim + exclusive file/scope claim with `409 FILE_CLAIM_CONFLICT`), `POST /api/reply`, `GET /api/read` (long-poll `--wait`), `GET /api/wait-request`, `GET /api/wait-scanners`, `POST /api/done` (enforces `409 REJECTED_OBLIGATIONS` if unread peer entries or open requests remain), crash-safe NDJSON event log + debounced atomic JSON snapshot. Also acts as CLI (`python3 -m platodoom.afk.blackboard <cmd> ...`) bootstrapped via `.sandcastle/bin/blackboard` shim! |
| `platodoom/afk/sandcastle_engine.py` | `myCastle/engine/sandcastle-engine.mts` (6277 lines) | Native Python 18-role Sandcastle Inner Loop (`validate_run_config`, `EngineConfigError`, `AfkInvariantError`, `ensure_worktree`, `merge_into` with conflict recovery, `teardown_worktree`, `commit_leftovers`, `assert_stage_manifest`, `run_stage_with_manifest_gate`, `sync_relative_files_between_worktrees`, `ensure_synthesized_stage_bridge`, `parse_validation_verdict` [fail-closed `STATUS: PASS`], `prepare_plan_branch_for_next_iteration`, `run_discovery_session`, `run_planning_session`, `run_implementation_session`, `run_testing_session`, `run_configured_pipeline`). Enforces `afk_mode=True` (rejects all 4 excluded roles including `branch-merger`, requires >=1 Stage 4 agent, caps `enabled_agents <= max_agents_cap` and `max_pipeline_iterations <= cap`, caps Stage 4 GUI concurrency to `min(2, max_concurrent_stage_agents)` + 1-browser mutex), **ZERO idle-timeout killer**, and guaranteed `-pgid` + worktree cleanup on `finally`/abort. |
| `platodoom/afk/control_plane.py` | `myCastle/afk/control-plane.mjs` (2299 lines) | `is_transient_infra_error(err)`, `run_triage_stage(...)`, `handle_triage_terminal_verdict(...)`, `run_spec_stage(...)`, `run_spec_review_stage(...)` (writes verbatim seed + addendum for `approved-as-is`/`refined-ready`), `run_orchestrator_stage(...)` (produces validated JSON RunConfig, ZERO `.mts` generation), `run_orchestrator_recovery(...)` (`retry` / `needs-spec` / `ask-human`), `run_exploratory_qa_turn(...)` (live capture + 2/2 confirmation), and prompt renderer loading exclusively from `platodoom/afk/prompts/control-plane/*.md`. |
| `platodoom/afk/evaluation_cascade.py` | `myCastle/afk/evaluation-cascade.mjs` (1311 lines) | Deterministic Stage A + Stage B orchestrator per polish round: `run_stage_a_gates(...)` (QUALITY.md immutability check + Golden-Test Diff Lock via `platodoom.rsi.diff_gen.inspect_golden_test_mutations` + `run_stage_a_fast_commands`), `run_probe_binder_stage(...)` (inline `probe-binder` prompt binding holdout scenarios to live interactive controls / CLI `--help` using `build_probe_binding_json_schema` / `validate_probe_binding_plan`), `execute_gui_holdout_steps(...)` (executes the 12 declarative GUI step actions safely inside Playwright), `run_stage_b_live_proof(...)` (GUI multi-viewport capture + click-through suite OR CLI live probes -> structured evidence manifest). |
| `platodoom/afk/satisfaction_judge.py` | `myCastle/afk/satisfaction-judge.mjs` (704 lines) | `ReadOnlyViolationError`, `run_satisfaction_judge(...)` (strictly read-only + `deny_shell=True` + worktree git-status diff audit before/after; evaluates all 6 `UNIVERSAL_QUALITY_DIMENSIONS` + every hidden holdout scenario with evidence-before-verdict, zero numeric scores; enforces `anti_shortcut_audit`), `run_pairwise_comparison(...)` (2-pass position-bias-eliminating tournament: Pass 1 `A vs B`, Pass 2 swapped `B vs A`; inconsistent winner -> `TIE` favoring incumbent/higher-pass checkpoint), `derive_overall_verdict(...)`. |
| `platodoom/afk/polish_loop.py` | `myCastle/afk/polish-loop.mjs` (998 lines) | `resolve_max_polish_rounds(cli_override, repo, settings)`, `cleanup_turn_checkpoints(repo_local_path, turn_id)`, `run_satisfaction_polish_loop(...)`: bounded multi-round Best-of-N loop (`refs/afk-ckpt/<turn_id>/round-<N>` git checkpoints). Per round: runs `sandcastle_engine.run_configured_pipeline` -> Stage A -> Stage B -> Stage C Judge -> Pairwise tournament against `best_checkpoint` -> early exit if all applicable dimensions & holdouts are `PASS` -> else builds structured critique seed (hiding raw holdout file path!) & invokes `orchestrator` for next round or recovery (`retry`/`needs-spec`/`ask-human`). Handles cycle detection, quota reserve check between rounds, and operational interruption propagation. |
| `platodoom/afk/git_stacking.py` | `myCastle/afk/git-stacking.mjs` (805 lines) | `sync_repo_afk_branch_before_turn(...)` (fetches remote, resets `afk_branch` cleanly after merged/closed PR, rebases onto updated `default_branch` + runs quick rebase verification, returns `conflict_blocked=True` cleanly instead of looping infinitely), `provision_turn_worktree(...)` (`~/.platodoom/afk/worktrees/<repo_id>/<turn_id>`), `cleanup_turn_worktree(...)`, `stack_verified_turn_and_update_pr(...)` (verifies Golden-Test Diff Lock + strips internal specs/wayfinder/handoff/transient files + squashes/stacks verified `best_checkpoint.commit_sha` onto `origin/<afk_branch>` + opens/updates single cumulative PR with satisfaction summary; **NEVER** touches `default_branch`). |
| `platodoom/afk/outer_loop_hook.py` | `myCastle/afk/outer-loop-hook.mjs` (792 lines) | Post-turn FS-023 Outer-Loop RSI integration: `check_agy_quota_reserve(...)` (caches `agy usage --json` to `agy-usage-cache.json`, bypasses completely in pure `platodoom-colab` scope, checks `reserve_percent`), `read_persisted_agy_usage_cache()`, `reset_agy_usage_cache()`, `drain_due_quota_queue(...)`, `evaluate_and_maybe_run_improve(...)` (Condition A: >=7d since last improve & >=5 failures; Condition B: >=15 unreviewed failures OR oldest >=21d; Condition C: immediate on human PR feedback / judge-disagreement), `run_post_turn_rsi_hook(...)` (immediately extracts turn sessions/logs/blackboards -> runs FS-023 `run_score_stage` -> records turn failures -> evaluates improve -> enqueues to `quota-queue.json` on provider cooldown/rate-limit). |
| `platodoom/afk/coordinator.py` | `myCastle/afk/coordinator.mjs` (2931 lines) | `correlate_human_feedback_events(events, afk_state)` (Landmine L5 fix: enriches PR feedback with shipped judge session IDs BEFORE dedup), `run_afk_cycle(...)`, `execute_turn_for_signal(...)` (Steps 1–6 shared identically by `drain`, `run-once`, `run-spec`, and `on`), `run_single_spec_turn(...)` (`afk run-spec --repo <id> <spec-path>`, fails fast on `paused` repos unless `--force`), `drain_afk_queue(...)` (back-to-back drain with `--max-tasks`, `--max-polish-rounds`, `--dry-run`, `--wait-for-human`), `start_afk_daemon(...)`, `stop_afk_daemon(timeout_sec=15.0)` (graceful SIGTERM -> SIGKILL -> scoped factory PGID sweep leaving unrelated processes untouched), `collect_afk_status_snapshot()` (`<=200ms`, zero-LLM, zero-network). |
| `platodoom/afk/appliance.py` | `myCastle/afk/appliance.mjs` (1840 lines) | Always-on event-driven daemon (`platodoom afk on` / `start`): acquires exclusive `afk.lock`, writes `daemon-status.json`, runs crash-recovery orphan sweep (`only_dead_owners=True`) + re-enqueues any `consume_interrupted_active_turn()` at front of `EventQueue`, starts `GitHubWebhookServer` + `CloudflareTunnelSupervisor` (if enabled) + `sync_repo_webhooks`, starts `LocalSpecsWatcherManager`, starts `ChoreCalendarTicker`, starts `SleepWakeMonitor` (cancels in-flight turn cleanly on sleep, re-enqueues without penalty, runs catch-up scan on wake), starts Telegram long-poll thread wired to `TelegramRuntimeHooks` (supports `/pause`, `/resume`, `/status`, `/agents`, `/provider`, `/repos`, `/new`, `/rsi`, `Q-NNN`, `S-NNN`, and free-text tasks), and runs the concurrency-1 `EventQueue` consumer loop executing `execute_turn_for_signal` / `run_afk_cycle`. |

### 5.2 Bundled Prompt Asset Catalog (`platodoom/afk/prompts/` — 26 Files + 1 Inline)

Every file below MUST be copied/adapted from `/Users/diesel/Desktop/myCastle/<name>.md` into `platodoom/afk/prompts/`, de-personalized (replace `~/.rsi` -> `~/.platodoom/afk`, `afk tools` -> `platodoom afk tools`, remove any `myCastle` literal paths), verified by `preflight`, and added to `RUNTIME_BUNDLE_MANIFEST`:

#### A. Control-Plane Prompts (`platodoom/afk/prompts/control-plane/` — 8 `.md` files + 1 inline)

| # | Target Path | Source (`myCastle/`) | Required Template Placeholders (`{{...}}`) | De-personalization Needed |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `control-plane/triage.md` | `triage.md` (38L) | `EVIDENCE_DIR`, `GOALS_PATH`, `INTERFACE_TYPE`, `QUALITY_MD_PATH`, `QUALITY_TIER`, `REPO_ID`, `REPO_MODE`, `REPO_SLUG`, `SIGNAL_JSON_PATH`, `WORKTREE_PATH` | Clean |
| 2 | `control-plane/spec.md` | `spec.md` (35L) | `EVIDENCE_DIR`, `GOALS_PATH`, `INTERFACE_TYPE`, `QUALITY_MD_PATH`, `QUALITY_TIER`, `REPO_ID`, `REPO_SLUG`, `SPEC_OUTPUT_PATH`, `TRIAGE_JSON_PATH`, `WORKTREE_PATH` | Clean |
| 3 | `control-plane/spec-reviewer.md` | `spec-reviewer.md` (48L) | `HUMAN_ANSWERS_PATH`, `INTERFACE_TYPE`, `IS_BOOTSTRAP`, `IS_REVISION`, `PRIOR_SHIPPED_CONTEXT`, `QUALITY_MD_PATH`, `QUALITY_TIER`, `REPO_ID`, `REPO_MODE`, `REPO_SLUG`, `RUN_DIR`, `SPEC_PATH`, `SPEC_REL_PATH`, `WORKTREE_PATH` | Clean |
| 4 | `control-plane/orchestrator.md` | `orchestrator.md` (46L) | `ALLOWED_MODELS`, `ALLOWED_ROLES`, `HOST_MCP_SERVERS`, `INTERFACE_TYPE`, `MAX_AGENTS_CAP`, `MAX_PIPELINE_ITERATIONS_CAP`, `QUALITY_MD_PATH`, `QUALITY_TIER`, `REPO_ID`, `SEED_PATH`, `TRIAGE_JSON_PATH`, `VISIBLE_CHECKLIST_PATH`, `WORKTREE_PATH` | Clean |
| 5 | `control-plane/exploratory-qa.md` | `exploratory-qa.md` (28L) | `EVIDENCE_DIR`, `GOALS_PATH`, `INTERFACE_TYPE`, `REPO_ID`, `REPO_SLUG`, `TARGET_ENDPOINT`, `WORKTREE_PATH` | Clean |
| 6 | `control-plane/holdout-planner.md` | `holdout-planner.md` (36L) | `INTERFACE_TYPE`, `QUALITY_MD_PATH`, `QUALITY_TIER`, `REPO_ID`, `REPO_SLUG`, `RUN_DIR`, `SPEC_PATH`, `WORKTREE_PATH` | Replace `~/.rsi` -> `~/.platodoom/afk` |
| 7 | `control-plane/satisfaction-judge.md` | `satisfaction-judge.md` (56L) | `EVIDENCE_DIR`, `EVIDENCE_FILES_LIST`, `HOLDOUT_PATH`, `INTERFACE_TYPE`, `MAX_ROUNDS`, `PRIOR_ROUNDS_SUMMARY_PATH`, `QUALITY_MD_PATH`, `QUALITY_TIER`, `REPO_ID`, `REPO_SLUG`, `ROUND`, `SPEC_PATH`, `STAGE_A_JSON_PATH`, `STAGE_B_JSON_PATH`, `WORKTREE_PATH` | Replace `afk tools` -> `platodoom afk tools` |
| 8 | `control-plane/judge-pairwise.md` | `judge-pairwise.md` (25L) | `HOLDOUT_PATH`, `INTERFACE_TYPE`, `OPTION_A_MANIFEST_PATH`, `OPTION_B_MANIFEST_PATH`, `PASS_LABEL`, `QUALITY_MD_PATH`, `REPO_ID`, `SPEC_PATH` | Clean |
| 9 | *(Inline in `evaluation_cascade.py`)* | `evaluation-cascade.mjs` L708–750 (`probe-binder`) | Inline system/user prompt binding holdouts to live DOM controls / CLI `--help` | Native Python template |

#### B. Sandcastle 18 Allowed Inner-Loop Role Prompts (`platodoom/afk/prompts/roles/` — 18 `.md` files)

- **Stage 1 — Discovery & Spec Refinement (6):** `codebase-mapper.md`, `api-schema-mapper.md`, `mcp-provisioner.md` *(replace `afk tools` -> `platodoom afk tools`)*, `library-installer.md`, `function-mapper.md`, `spec-refiner.md`. Template vars: `{{BRANCH}}`, `{{RUN_ID}}`, `{{SEED_PATH}}`.
- **Stage 2 — Architecture Planning (5):** `architecture-planner.md`, `storage-planner.md`, `stack-planner.md`, `optimization-planner.md`, `visual-planner.md`. Template vars: `{{BRANCH}}`, `{{RUN_ID}}`.
- **Stage 3 — Production Implementation (5):** `architecture-implementer.md`, `storage-implementer.md`, `stack-implementer.md`, `optimization-implementer.md`, `visual-implementer.md`. Template vars: `{{BRANCH}}`, `{{RUN_ID}}`.
- **Stage 4 — Verification & Validation (2):** `visual-tester.md` (`{{BRANCH}}`, `{{RUN_ID}}`), `e2e-validator.md` (`{{BRANCH}}`, `{{RUN_ID}}`, `{{SEED_PATH}}`).
- **Strictly EXCLUDED in AFK Mode (4 — NEVER bundled for AFK, rejected by `validate_run_config`):** `planning-coordinator`, `implementation-coordinator`, `verification-coordinator`, `branch-merger`.

### 5.3 Control-Plane JSON Schemas & Fail-Fast Validators to Add to `platodoom/afk/config_schema.py`

Part 1 `platodoom/afk/config_schema.py` validates `settings.json` and `repos.json` only. Part 2 MUST add exact Python equivalents of `myCastle/afk/config-schema.mjs` L1889–3666:
1. `build_triage_json_schema()` + `validate_triage_verdict(raw)` (`ignore | ask-human | propose-feature | needs-spec | run-afk`)
2. `build_spec_review_json_schema()` + `validate_spec_review_verdict(raw)` (`approved-as-is | refined-ready | ask-human | already-satisfied`)
3. `build_orchestrator_json_schema(...)` + `validate_orchestrator_run_config(raw, ...)` (enforces 18-role allowlist, 4-role exclusion, `max_agents_cap`, `max_pipeline_iterations_cap`, `<=2` MCP servers/agent, >=1 Stage 4 role, `verification_profile == repo.interface_type`)
4. `build_orchestrator_recovery_json_schema(...)` + `validate_orchestrator_recovery_decision(raw, ...)` (`retry | needs-spec | ask-human`)
5. `build_exploratory_qa_json_schema()` (`findings[]`: `bug | proposal`)
6. `build_holdout_plan_json_schema()` + `validate_holdout_plan_output(raw)` (`HOLDOUT_CATEGORIES` [10], 5–12 scenarios `H1..Hn`, 12 `GUI_STEP_ACTIONS`, `cli_commands` with regex syntax validation & `repeat_count` 1..5)
7. `build_probe_binding_json_schema()` + `validate_probe_binding_plan(raw)`
8. `build_satisfaction_judge_json_schema()` + `validate_satisfaction_judge_verdict(raw, expected_holdout_ids=...)` (ordered `rationale_before_verdict` first, zero numeric score fields, all 6 `UNIVERSAL_QUALITY_DIMENSIONS`, `NOT_APPLICABLE` forbidden on first 4 universal dimensions and on `engineering_and_test_integrity` in `production` tier, mandatory `blocking_findings` whenever any dimension/holdout is `BLOCK` or `INSUFFICIENT_EVIDENCE`, `anti_shortcut_audit`)
9. `build_pairwise_comparison_json_schema()` + `validate_pairwise_comparison_verdict(raw)` (`winner: A | B | TIE`, `confidence: high | medium | low`)

---

## 6. Required Code Edits, Additions & Callers

### 6.1 Existing Files Requiring Targeted Modifications

| File | Exact Edits Required | Callers / Consumers |
| :--- | :--- | :--- |
| `platodoom/afk/paths.py` | Add `holdouts_dir` (`afk_home / "holdouts"`), `worktrees_dir` (`afk_home / "worktrees"`), `daemon_status_path` (`state_dir / "daemon-status.json"`), `agy_usage_cache_path` (`state_dir / "agy-usage-cache.json"`), `prompts_dir` (`Path(__file__).resolve().parent / "prompts"`), `control_plane_prompts_dir`, `role_prompts_dir` to `AfkPaths` and create `holdouts_dir`/`worktrees_dir` (`0o700`) in `ensure_afk_layout`. | All Part 2 modules (`holdout_checklist`, `git_stacking`, `appliance`, `coordinator`, `outer_loop_hook`, `control_plane`, `sandcastle_engine`, `cli`) |
| `platodoom/afk/config_schema.py` | Append constants (`HOLDOUT_CATEGORIES`, `UNIVERSAL_QUALITY_DIMENSIONS`, `GUI_STEP_ACTIONS`, etc.) and the 9 control-plane JSON schema builders + fail-fast validators listed in §5.3. | `control_plane.py`, `holdout_checklist.py`, `evaluation_cascade.py`, `satisfaction_judge.py`, `sandcastle_engine.py`, `polish_loop.py` |
| `platodoom/afk/git_gh.py` | Add missing stacking/PR primitives matching `myCastle/rsi/git-gh.mjs`: `list_prs`, `view_pr_details`, `create_or_update_cumulative_pr`, `rebase_onto_default_branch`, `reset_afk_branch_from_default`, `fast_forward_or_merge_onto_branch`, `list_recent_failed_deployments`. | `git_stacking.py`, `coordinator.py`, `triggers/live_error_scanner.py` |
| `platodoom/afk/project_bootstrap.py` | Replace short 11-line `STARTER_QUALITY_MD` with import of canonical full 6-dimension `STARTER_QUALITY_MD` from `platodoom/afk/quality_contract.py` so phone-bootstrapped repos and `ensure_repo_quality_contract` share a single SSOT. | `telegram_commands.py` (`/new`), `quality_contract.py` |
| `platodoom/afk/cli.py` | Auto-register Part 2 subcommands (`on`, `start`, `off`, `stop`, `drain`, `run-once`, `run-spec`) + upgrade `status` (delegates to `collect_afk_status_snapshot`) and `preflight` (validates 26 bundled prompts, Playwright/ffmpeg for GUI repos, provider checks); update `_format_afk_help()`. | `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` |
| `platodoom/afk/__init__.py` | Re-export Part 2 public facade entrypoints (`run_afk_cycle`, `execute_turn_for_signal`, `run_single_spec_turn`, `drain_afk_queue`, `start_afk_daemon`, `stop_afk_daemon`, `collect_afk_status_snapshot`, `run_configured_pipeline`, `ensure_repo_quality_contract`, etc.). | External Python callers & test suites |
| `platodoom/rsi/diff_gen.py` | Add `inspect_golden_test_mutations(patch_content: str) -> Dict[str, Any]` (exact port of `myCastle/rsi/diff-gen.mjs` L253–418 detecting deleted/renamed test files, `.skip`/`.only`/`xfail`/`@unittest.skip` additions, and net removed assertions). | `platodoom/afk/evaluation_cascade.py`, `platodoom/afk/git_stacking.py` |
| `platodoom/rsi/extract.py` | Extend `run_extract_stage(...)` (`L1785`) with optional keyword args `explicit_session_ids`, `explicit_log_paths`, `explicit_blackboard_paths`, `explicit_platodoom_session_dirs`, `extra_session_meta_by_id` so post-turn AFK extraction targets the exact turn artifacts without broad time-window scans. | `platodoom/afk/outer_loop_hook.py` |
| `platodoom/rsi/state.py` | Add `turn_failure_events` recording (`record_turn_failure_event`, `load_turn_failure_events`), `get_unreviewed_failure_stats` (distinct failed sessions, oldest age, unreviewed human feedback count, unreviewed turn failure count), `quota-queue.json` management (`load_quota_queue`, `enqueue_quota_work`, `get_due_quota_work`, `mark_quota_work_done`, `record_provider_cooldown`, `get_earliest_quota_reset`, `is_provider_in_cooldown`), and `record_improve_run` / `load_last_improve_run`. | `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/coordinator.py` |
| `platodoom/rsi/agy_runner.py` | Add `query_agy_usage_json(...)` (`agy usage --json`), `READ_ONLY_DENIED_TOOLS`, `SHELL_DENIED_TOOLS`, `build_read_only_deny_settings`, `build_mcp_deny_settings`, `prepare_scoped_mcp_workdir` (writes git-excluded `.agents/mcp_config.json`, never mutates `~/.gemini/config/mcp_config.json`), and wire optional `read_only`, `deny_shell`, `allowed_mcp_servers`, `fail_on_read_only_violation`, `fail_on_mcp_violation`, `settings_json` into `run_agy_stream_json`. | `platodoom/afk/llm_runner.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/satisfaction_judge.py` |
| `platodoom/repl.py` | (1) In `/auth` handler (`L2518`), route `/auth telegram ...` and `/auth afk ...` to `platodoom.afk.onboarding:run_auth_afk_cli`. (2) Add `/afk ...` slash command block next to `/rsi` (`L2689`) invoking `platodoom.afk.cli:run_afk_cli` (preserving TTY stdin/stdout cleanly). (3) Add `/afk` to interactive footer/hints (`L1520`). | Interactive terminal REPL users |
| `platodoom/session.py` | Add `"/afk"` to `BUILTIN_SLASH_COMMANDS` (`L98-130`), handle `/afk ...` and `/auth telegram\|afk ...` in `handle_slash_command` (`L6733-6845`), and document `/afk` + `/auth telegram` in `/help` (`L7079-7105`). | Headless / programmatic `Session.handle_slash_command` callers & REPL autocomplete |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | Append ALL new Part 2 Python modules (16 files under `platodoom/afk/`) AND ALL 26 bundled prompt files under `platodoom/afk/prompts/` to `RUNTIME_BUNDLE_MANIFEST` in **identical order** in both files. | Global npm `platodoom` launcher hydration, integrity checks, and manifest parity tests |
| `tests/test_fs015_local_control_plane.py` & `tests/test_fs026_part1_afk_foundation.py` | Update hardcoded `self.assertEqual(len(py_manifest), 134)` assertions (`test_fs015_local_control_plane.py:131`, `test_fs026_part1_afk_foundation.py:1432`) to match the new exact manifest count (note: `test_fs024_terminal_ux_and_routing.py:1347` also carries a historical `== 95` assertion). Keep all zero-shadow-catalog and zero-VRAM-math assertions untouched and passing! | `unittest` / `pytest` CI regression suite |

### 6.2 New Files Summary (16 Python Modules + 26 Bundled Prompts)

- **16 New Python Modules under `platodoom/afk/`:**
  1. `platodoom/afk/llm_runner.py`
  2. `platodoom/afk/quality_contract.py`
  3. `platodoom/afk/holdout_checklist.py`
  4. `platodoom/afk/static_preview_server.py`
  5. `platodoom/afk/gui_runtime.py`
  6. `platodoom/afk/visual_evidence.py`
  7. `platodoom/afk/blackboard.py`
  8. `platodoom/afk/sandcastle_engine.py`
  9. `platodoom/afk/control_plane.py`
  10. `platodoom/afk/evaluation_cascade.py`
  11. `platodoom/afk/satisfaction_judge.py`
  12. `platodoom/afk/polish_loop.py`
  13. `platodoom/afk/git_stacking.py`
  14. `platodoom/afk/outer_loop_hook.py`
  15. `platodoom/afk/coordinator.py`
  16. `platodoom/afk/appliance.py`
- **26 New Bundled Prompts under `platodoom/afk/prompts/`:**
  - `platodoom/afk/prompts/control-plane/{triage,spec,spec-reviewer,orchestrator,exploratory-qa,holdout-planner,satisfaction-judge,judge-pairwise}.md` (8)
  - `platodoom/afk/prompts/roles/{codebase-mapper,api-schema-mapper,mcp-provisioner,library-installer,function-mapper,spec-refiner,architecture-planner,storage-planner,stack-planner,optimization-planner,visual-planner,architecture-implementer,storage-implementer,stack-implementer,optimization-implementer,visual-implementer,visual-tester,e2e-validator}.md` (18)

---

## 7. Critical Landmines & Verification Guardrails for Downstream Stages

1. **Landmine L1 — Hidden Holdout Isolation:** `holdout.json` MUST reside under `~/.platodoom/afk/holdouts/<repo_id>/<turn_id>/holdout.json` (never inside `worktreePath` or `wayfinder/`) and its path/contents MUST NEVER be passed to `orchestrator`, Stage 1–4 Sandcastle workers, or polish-loop critique seeds.
2. **Landmine L2 — `QUALITY.md` Immutability:** Anchor `quality_anchor_sha` right after `ensure_repo_quality_contract` and re-verify on every round in Stage A; any worker modification MUST fail fast (`QualityContractTamperedError`).
3. **Landmine L3 — Condition C Dedup Starvation:** Always run `correlate_human_feedback_events(raw_events, current_state)` BEFORE `record_human_feedback_event(...)` so Judge/Pairwise session IDs are attached prior to event-ID deduplication.
4. **Landmine L4 — Operational Interruptions vs Coding Failures:** `ShutdownInterruptedError`, `SleepInterruptedError`, `is_transient_infra_error`, `COLAB_RATE_LIMIT`/`COLAB_UNAVAILABLE` under `queue` policy, and AGY 429 quota exhaustion MUST NEVER increment task failure attempts, escalate as bugs, or trigger post-turn RSI.
5. **Landmine L5 — `platodoom-colab` Non-Recursion:** Unlike `myCastle` (which spawned `platodoom --non-interactive --json` subprocesses from Node), native `platodoom-cli` Part 2 runs INSIDE Python — `llm_runner.py` should call `platodoom.rsi.omp_runner.ColabEndpointManager` + `run_omp_rsi_turn` directly (or isolated `omp` worker process group) so warm-GPU borrowing, single-VM cold-boot serialization, and `-pgid` cleanup stay strictly in-process with zero recursive launcher overhead.
6. **Landmine L6 — Manifest Lockstep & Existing Regression Guardrails:** Adding the 16 modules + 26 prompts increases `RUNTIME_BUNDLE_MANIFEST` from 134 -> **176** entries (if exact layout above is used). Both `platodoom/bundle.py` and `bin/platodoom.mjs` MUST match identically, and `tests/test_fs015_local_control_plane.py` + `tests/test_fs026_part1_afk_foundation.py` must be updated in lockstep.

