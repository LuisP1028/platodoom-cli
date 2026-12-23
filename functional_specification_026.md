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
