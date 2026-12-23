# Refined Specification — FS-026 Part 1 of 2 (Auto-Bridged Stage 1 for Run `20261223T044557-426-e61c`)

## Active FS-026 Part 1 Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261223T044557-426-e61c/codebase-map.md`).
- **Stage 2 Active Planner ONLY:** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). Own the complete unified Part 1 plan (`wayfinder/20261223T044557-426-e61c/architecture-and-dag.md`) and start immediately without waiting on disabled peers.
- **Stage 3 Active Implementer ONLY:** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero merge collisions; owns all Part 1 modules, `RUNTIME_BUNDLE_MANIFEST` sync, and isolated loopback verification).
- **Stage 4 & 5 Disabled:** Finished Part 1 work stays cleanly on `agent/plan-20261223T044557-426-e61c` for independent review & merge before Part 2.

## FS-026 PART 1 OF 2 Governance, Strict Scope Split & Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Own root causes end-to-end; strictly reject shallow stubs, dead config keys, hardcoded personal values, silent fallbacks, or mock-only verification.
- **Read-Only Cross-Repo Reference (`/Users/diesel/Desktop/myCastle`):** Mounted read-only via `--add-dir`. You MAY inspect `afk/{config-schema,state,event-queue,sleep-wake,telegram,telegram-commands,human-questions,suggestions,project-bootstrap,webhook-server,tunnel,local-watchers,chores,schedule}.mjs`, `afk/triggers/*.mjs`, and `afk/tools/*.mjs` for exact 1:1 behavioral parity. **NEVER create, edit, or delete any file inside `/Users/diesel/Desktop/myCastle`.** Strip ALL hardcoded personal domains (e.g. `platodoom.com`), personal usernames, home paths, and static repo lists.
- **STRICT PART 1 vs. PART 2 BOUNDARY (2-Pass Architecture):**
  - **THIS RUN (PART 1) OWNS AND COMPLETES:**
    1. **Standalone `~/.platodoom/afk/` State, Config, Queue, PID Lock & Sleep/Wake (§3.1, §3.4.3):** Atomic persistence under `~/.platodoom/afk/` (overrideable via `PLATODOOM_AFK_HOME` / `PLATODOOM_HOME`; `0` writes to `~/.rsi/` or `myCastle`), fail-fast `settings.json` & `repos.json` schema validation (default provider `"platodoom-colab"`, failover `"queue"`/`"fail-fast"`/`"fallback-agy"`, live catalog LLM alias validation rejecting non-LLM/diffusion models, global-only `max_pipeline_iterations` `1..3` strictly forbidden in `repos.json`, `max_agents` `1..18`, zero dead keys), deduplicated priority event queue, exclusive single-instance PID lock with stale-lock recovery, and sleep/wake checkpoint recovery.
    2. **Guided, Skippable, Revisitable Auth & Onboarding (§3.1):** `0600` credential vault + secret masking reusing `platodoom/security.py`: Telegram BotFather token setup (live `getMe` validation, owner chat ID explicit or auto-captured via `/start`, live confirmation ping, `telegram status|test|poll`), GitHub `gh` auth & scope checks (`repo`, optional `admin:repo_hook`), optional named Cloudflare tunnel setup (user-configured hostname + high-entropy `0600` HMAC secret; clean degradation to Telegram+local-watchers mode when unconfigured), provider/model policy config, and repository enrollment (`list|add|pause|resume|remove`).
    3. **Complete Two-Way Owner-Only Telegram Control Plane & Phone Project Bootstrap (§3.3):** Strict owner chat ID enforcement (`100%` non-owner messages ignored/rejected with `0` disclosure), full command parity (`/help`, `/start` with dynamic examples from enrolled repos, `/status`, `status`, `/questions`, `/pause`, `/resume`, `/repos` paginated + `all` + keyword search + deterministic typo suggestions, `/new <slug> [--agents <1..18|off>]: <desc>`, `new project [--agents ...]: <desc>` with local git repo bootstrap + optional private GitHub repo/webhook registration + auto-enrollment, `/task <repo> [--agents ...] <req>`, `<repo> [--agents ...]: <req>`, `/agents`, `/provider` with **atomic persist + immediate in-memory config refresh inside the same Telegram poll batch**, `/rsi <feedback note>` recording feedback + calling optional wake hook, numbered clarifying questions `Q-NNN` park/auto-resume, and proactive Suggestion Cards `S-NNN` approve/dismiss).
    4. **Dedicated Webhook Server, Isolated Tunnel, All 6 Trigger Scanners, Local Watchers, Chores & OS Schedule (§3.4, §3.2.11):** Local HTTP GitHub webhook receiver verifying `X-Hub-Signature-256` HMAC-SHA256 (`401`/`403` on missing/invalid signatures with `0` enqueued events; handles issues, issue comments, PR review comments, PR reviews `CHANGES_REQUESTED`, PR closures, CI/check failures), isolated `cloudflared` tunnel process strictly bound to its own PID/PGID (`<= 15 s` teardown, `0` interference with unrelated tunnels), all 6 trigger scanners (manual queue, GitHub scanner, live-error scanner, specs scanner, goals scanner, exploratory QA scheduler), debounced local filesystem watchers, periodic chores, quota/resource-safe proactivity deferral, and optional OS nightly schedule (`launchd` on macOS).
    5. **Progressive-Disclosure `platodoom afk tools` (§3.2.12):** Self-discoverable `list`, `search`, `read`, `inspect`, `call`, `session`, `help` exposing skills (project/user/builtin), local CLIs, and on-demand MCP servers with managed MCP sessions and 3-layer secret redaction reusing `platodoom/skills.py`, `platodoom/tools.py`, `platodoom/mcp_bridge.py`, and `platodoom/security.py`.
    6. **Clean Part 2 Extension Seams & Bundle Parity:** Export clean, well-typed package APIs from `platodoom/afk/__init__.py` (queue enqueue/dequeue, state/config reload, Telegram notify/question/suggestion hooks, trigger cycle runner, webhook/tunnel lifecycle, tools CLI dispatcher) so Part 2 plugs in the daemon, inner loop, CLI/REPL, and post-turn RSI hook cleanly without refactoring Part 1. Keep every new file under `platodoom/afk/` synced in `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` & `bin/platodoom.mjs`) and `tests/test_fs015_local_control_plane.py`.
  - **EXPLICITLY DEFERRED TO PART 2 (DO NOT IMPLEMENT IN PART 1):**
    - Do **NOT** implement the 9 control-plane LLM role runners or bundle the 27 control-plane/Sandcastle prompts (`triage`, `spec`, `spec-reviewer`, `orchestrator`, `exploratory-qa`, `holdout-planner`, `probe-binder`, `satisfaction-judge`, `judge-pairwise`, or the 18 Sandcastle role `.md` files).
    - Do **NOT** implement the 18-role Sandcastle inner-loop engine, `QUALITY.md` contract/guard, hidden holdout verification, GUI runtime/visual evidence capture, Best-of-N satisfaction/pairwise judge, full `platodoom afk on/off/drain/run-once/run-spec` daemon orchestration loop, `/afk` REPL integration, or automatic post-turn FS-023 RSI integration.
    - Keep `platodoom/cli.py` and `platodoom/repl.py` untouched (or minimal helper exports only if strictly required — Part 2 owns full `platodoom afk` & `/afk` top-level CLI/REPL wiring).
- **Runtime Verification Hygiene:** Verify all Part 1 features in `tests/test_fs026_part1_afk_foundation.py` against **real isolated environments** (temp `PLATODOOM_AFK_HOME`, real loopback Telegram Bot API HTTP server testing auth + non-owner rejection + all commands + same-batch `/provider` -> `/status` refresh + `Q-NNN`/`S-NNN`, real loopback GitHub webhook HTTP server testing valid HMAC vs `401`/`403` unsigned/tampered payloads, real local git repo bootstrap for `/new`, real PID lock contention/stale recovery, real process-group teardown leaving unrelated dummy processes untouched, real `0600` permission checks + secret masking, real `afk tools` execution, and zero dependency on `myCastle` or `agy`). Leave zero stray processes running.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..025.mts`, or stock `.sandcastle/*.md` files.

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
# Codebase & Dataflow Map — FS-026 Part 1 of 2 (AFK Foundation, Auth, State, Telegram, Webhooks/Tunnel, Triggers, Watchers, Chores & `afk tools`)

**Run ID:** `20261223T044557-426-e61c`  
**Target Specification:** `functional_specification_026.md` (strictly scoped to **Part 1 of 2** per Blackboard Discovery Scope Override `[seq=#1]`)  
**Target Repository:** `/Users/diesel/Desktop/platodoom-cli` (strictly `platodoom-cli` only; `/Users/diesel/Desktop/myCastle` was inspected strictly read-only and MUST NEVER be modified)  
**Authoritative Glossary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape, Runtime Architecture & Entry Points

`platodoom-cli` (`package.json` v`1.6.1`, `"type": "module"`, zero npm runtime dependencies) is a **Python-first CLI package** (`platodoom/*.py`, `platodoom/rsi/*.py`) wrapped by a thin Node.js bootstrap launcher (`bin/platodoom.mjs`):

### 1.1 Active Entry Points
| Entry Point | Role & Control Flow | Key Notes for FS-026 Part 1 |
| :--- | :--- | :--- |
| `bin/platodoom.mjs` | Node ESM launcher (`>=18.0.0`). Bootstraps `<cwd>/.platodoom/runtime/` from `RUNTIME_BUNDLE_MANIFEST` (91 files), creates `<cwd>/.platodoom/config.json` (`0600`), appends `.platodoom/` to `.git/info/exclude`, locates Python (`~/.platodoom/venv/bin/python3` / system Python with `PyYAML` + `pydantic`), sets `PLATODOOM_HOME` (workspace-local unless overridden) and `PLATODOOM_USER_HOME` (user-global `~/.platodoom`), then spawns `python -m platodoom.cli <argv>`. | **Must stay 100% in sync** with `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` (verified by 6 test suites, with `tests/test_fs015_local_control_plane.py:130` asserting exact manifest length). Also exposes `PLATODOOM_USER_HOME` which Part 1 MUST use so `~/.platodoom/afk/` NEVER collapses into workspace-local `<cwd>/.platodoom/`. |
| `platodoom/cli.py` | Main Python CLI dispatcher (`main(argv)` at L702). Early-dispatches standalone subcommands before `argparse`: `skills`, `sandcastle`, `rsi`, `standby`, `films`, `web-api`, `batch`, `watchdog`. Handles `auth`, `models`, `sessions`, `config`, `init`, `swarm`, `cache-model` via `argparse`, and launches `PlatoSession` + `run_interactive_repl()` otherwise. Calls `fast_non_hanging_exit()` (`os._exit`) on exit. | Add early dispatch `if raw_argv and raw_argv[0].lower() == "afk": from platodoom.afk.cli import run_afk_cli; return run_afk_cli(raw_argv[1:])`, and extend `auth` (`platodoom auth telegram` / `platodoom auth afk`) to invoke the new revisitable AFK auth flows in `platodoom/onboarding.py` & `platodoom/afk/onboarding.py`. |
| `platodoom/session.py` | Core interactive & one-shot session engine (`PlatoSession`), `BUILTIN_SLASH_COMMANDS` (L98), and `handle_slash_command()` (L5849), including `/auth` (L6816), `/skills` (L6452), `/sandcastle` (L6733), `/rsi` (L6761). | Part 1 can keep `/auth` aligned with new Telegram/AFK auth status; Part 2 will register `/afk` in `BUILTIN_SLASH_COMMANDS` and `handle_slash_command()` alongside full daemon wiring (or Part 1 can wire `/afk` directly into `platodoom.afk.cli.run_afk_cli` mirroring `/rsi` at L6761-L6788). |
| `platodoom/repl.py` | Interactive terminal REPL (`run_interactive_repl` at L2002), handling `/auth` (L2518), `/sandcastle` (L2664), `/rsi` (L2689). | Mirrors `session.py` dispatch for interactive TTY flows (e.g., `/auth` invokes `run_interactive_onboarding`). |
| `platodoom/bundle.py` | Hermetic runtime bundler (`RUNTIME_BUNDLE_MANIFEST`, `compute_bundle_digest`, `bootstrap_directory_platodoom_runtime`, `sync_global_platodoom_template`). | Every new Python module created under `platodoom/afk/` MUST be added in exact identical order to BOTH `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST`. |

### 1.2 Python Runtime Dependencies (`requirements.txt`)
Already installed in managed venv: `PyYAML==6.0.1`, `pydantic==2.14.1`, `httpx==0.28.1`, `selenium==4.41.0`, `Pillow>=10.0.0`, `numpy>=1.26.0`, `scipy>=1.11.0`, `google-genai>=1.0.0`, `google-cloud-storage>=2.14.0`.
- **Zero new third-party dependencies required for Part 1:** stdlib `http.server` / `threading` / `socket` / `urllib.request` (or `httpx`), `hmac`, `hashlib`, `fcntl`, `subprocess`, `json`, `re`, `os`, `signal`, `difflib`, `pathlib`, plus `PyYAML` (already in `requirements.txt` with stdlib fallback) cover 100% of Part 1 (Telegram HTTPS, loopback webhook server, Unix-domain socket MCP session daemon, local FS watchers via `kqueue`/polling or lightweight stdlib mtime/stat watcher, `cloudflared` supervision, `gh`/`git` calls, `launchd` plist generation).

### 1.3 Authoritative Directory Layout & State Isolation
| State Store | Path Resolution | Isolation Invariant |
| :--- | :--- | :--- |
| Global PlatoDoom User Home | `platodoom.config.resolve_user_platodoom_home(env)` -> `PLATODOOM_CONFIG_DIR` > non-workspace `PLATODOOM_HOME` > `PLATODOOM_USER_HOME` > `~/.platodoom` | Never collapses to `<cwd>/.platodoom/` when launched via `bin/platodoom.mjs` (`PLATODOOM_HOME_IS_WORKSPACE=1`). |
| Existing Standalone Skills | `resolve_skills_root_dir(env)` -> `PLATODOOM_SKILLS_DIR` or `<user_home>/skills/` | Zero runtime reads of `~/.gemini/` unless explicitly requested by user scope in `afk tools`. |
| Existing Standalone RSI | `platodoom.rsi.config.resolve_rsi_paths(env)` -> `PLATODOOM_RSI_HOME` / `RSI_HOME` / `config.rsi.home` / `<user_home>/rsi/` | Strictly isolated from `~/.rsi/`. |
| **NEW Part 1 AFK Factory Home** | `resolve_afk_paths(env)` -> `PLATODOOM_AFK_HOME` > `AFK_HOME` > `<user_home>/afk/` | **Strictly `0` writes to `~/.rsi/` or `/Users/diesel/Desktop/myCastle`.** All secrets/state files `0600`, directories `0700`. |

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Existing `platodoom-cli` Dataflow (Preserved & Reused)
1. **Configuration Hierarchy (`platodoom/config.py`):** 5-level merge (`cli_overrides` > `env` > `<workspace>/.platodoom.json` with `_FORBIDDEN_PROJECT_SECRET_KEYS` stripped > `~/.platodoom/config.json` (`0600`) > `DEFAULT_USER_CONFIG_SCHEMA`).
2. **Secret Redaction & Zero-Trust Guardrail (`platodoom/security.py` + `platodoom/rsi/secret_guard.py`):**
   - `redact_secrets_strict(text, placeholder="[REDACTED_SECRET]", collect_literals=set)` covers 8 classes: PEM private keys, DB/HTTP credential URIs, URL query params, CLI `-u/--user` & secret headers, JSON/YAML KV pairs, `.env`/inline `UPPER_SNAKE` assignments, prose-pasted credentials, and 13 typed token prefixes (`sk-plato-`, `sk-`, `hf_`, `gh[pousr]_`, `github_pat_`, `AIza`, `ya29.`, `xox`, `AKIA`, ngrok, Telegram `/bot<token>` + bare `<digits>:AA...`, JWT, `Bearer`/`Basic`).
   - `assert_no_unredacted_secrets(text, artifact_label)` enforces a fail-fast canary raising `SecretRedactionError` **without echoing any substring of the secret**.
   - `scrub_and_verify_pair()` coordinates 3-pass redaction + cross-artifact literal propagation + canary assertion.
3. **Live Model Catalog & Warm-GPU Telemetry (`platodoom/catalog.py` + `platodoom/swarm.py` + `platodoom/leases.py`):**
   - Single Source of Truth (SSOT) catalog via `get_merged_model_catalog(cfg)` and `is_vision_capable_model(alias, config=cfg)` (explicitly distinguishes LLMs from `modality == "image"` / `model_type == "diffusion_image"` models).
   - Live warm GPU status via `platodoom.swarm.list_active_sessions(probe_live=False, redact_secrets=True)` and `platodoom.leases.list_all_endpoint_leases()` — **zero subprocess calls** and **zero Colab probes** in `"agy"` mode!
4. **Atomic Cross-Process State Persistence (`platodoom/rsi/fs_utils.py` + `platodoom/rsi/state.py`):**
   - `write_atomic` / `write_atomic_json` (`sort_keys=False`, temp file in same dir, `fchmod(mode)`, `fsync`, `os.replace`, parent dir `fsync`).
   - Two-tier mutex: in-process `threading.RLock` + cross-process POSIX `fcntl.flock(LOCK_EX)`.
   - Single-instance PID lock: `fcntl.flock(LOCK_EX | LOCK_NB)` writing PID.

### 2.2 Target Part 1 AFK Factory Storage Layout (`~/.platodoom/afk/`, `0700` dir, `0600` files)
```text
~/.platodoom/afk/                           (0700, overrideable via PLATODOOM_AFK_HOME)
├── .env                                    (0600: TELEGRAM_BOT_TOKEN, AFK_WEBHOOK_SECRET, optional API keys)
├── settings.json                           (0600: validated AfkSettings v1 — default provider="platodoom-colab", failover="queue")
├── repos.json                              (0600: validated EnrolledReposRegistry v1)
├── cloudflared-webhook-creds.json          (0600: dedicated named tunnel credentials, only when tunnel configured)
├── cloudflared-webhook.yml                 (0600: loopback ingress -> 127.0.0.1:<local_port> + catch-all 404)
├── state/                                  (0700)
│   ├── afk.lock                            (0600: exclusive non-blocking PID flock)
│   ├── afk-state.json                      (0600: task_attempts, round_robin_index, cursors, ETags, blob SHAs, paused, webhook deliveries, chore runs, shipped_judge_turns)
│   ├── afk-runtime-pids.json               (0600: PGID ledger for factory-owned tunnel, MCP sessions, Part 2 preview servers)
│   ├── event-queue.json                    (0600: priority-ordered, canonical-deduped durable EventQueue <= 500 items)
│   ├── human-questions.json                (0600: Q-NNN store, Telegram update_offset, unauthorized_attempts ring)
│   ├── suggestions.json                    (0600: S-NNN Suggestion Cards + permanent dismissed_fingerprints)
│   ├── cli-version-cache.json              (0600: stat-keyed (realpath, mtime_ns, size, ino) CLI version cache)
│   └── tools-turn-state.json               (0600: fallback turn-scoped MCP enable/session state when AFK_RUN_DIR unset)
├── runs/<turn_id>/tools-turn-state.json    (0600: per-turn git-excluded MCP allowlist & active Unix-socket sessions)
└── logs/                                   (0700: cloudflared-tunnel.log, launchd-drain.log, afk.log)
```

### 2.3 Target Part 1 Event & Control-Plane Dataflow
```text
 [Telegram Bot API]          [GitHub Webhooks]          [6 Trigger Scanners]       [Local Watchers & Chores]
  (getUpdates poll)       (127.0.0.1 HMAC-SHA256         (GraphQL batch, specs/,    (.git/refs debounce 1.5s,
         │                  via isolated tunnel)          GOALS, AFK_QUEUE, logs,    server logs, calendar 60s,
         ▼                          │                     Actions ETag, QA)          on_pr_merged/push/deploy)
  owner-only auth gate              ▼                            │                              │
  + 9-step intent parser   translate_webhook_payload()           ▼                              ▼
         │                  (401/403/404/405/413/202)      scan_all_repos()           evaluate_event_chores()
         ├─► /provider, /agents -> atomic settings/repos upsert + SAME-BATCH in-memory refresh
         ├─► /new, new project: -> project_bootstrap (local git + optional private GH + webhook) ─┐
         ├─► Q-NNN answer/skip  -> human_questions + unblock_task/mark_task_skipped + GH co-sync  ├─► EventQueue
         ├─► S-NNN approve/mute -> suggestions + dismissed_fingerprints + GH/TG co-sync           │   (priority,
         ├─► /rsi / PR reject   -> rsi.state.record_human_feedback_event() + rsi_review event ────┤   canonical
         └─► /pause, /resume    -> afk-state.json factory_paused + wake EventQueue                │   dedupe)
                                                                                                  ▼
                                                                             [Part 2 Plug-In Consumer Loop]
                                                                             pop_next() / wait_for_next()
```

---

## 3. Existing `platodoom-cli` Modules & Functions to Reuse Natively

Downstream planners and implementers MUST reuse these exact modules and signatures rather than creating duplicate shadow logic:

### 3.1 `platodoom/config.py`
- `resolve_user_platodoom_home(env=None) -> Path` (L286): Resolves user-global `~/.platodoom` without collapsing to workspace `.platodoom/`. **Anchor for `~/.platodoom/afk/`.**
- `resolve_skills_root_dir(env=None) -> Path` (L319): Resolves standalone `~/.platodoom/skills/` (or `PLATODOOM_SKILLS_DIR`).
- `load_user_config(config_path=None, env=None) -> Dict[str, Any]` (L470), `save_user_config(config_data, config_path=None, env=None) -> Path` (L492), `get_user_config_value(key_path=None, config_path=None, env=None) -> Any` (L594), `set_user_config_value(key_path, value, config_path=None, env=None) -> Dict[str, Any]` (L563).
- `atomic_write_json(target_path, data, mode=None) -> Path` (L181): Atomic JSON writer (note: sorts keys; use `platodoom.rsi.fs_utils.write_atomic_json` when preserving key order matters).

### 3.2 `platodoom/security.py` & `platodoom/rsi/secret_guard.py`
- `redact_secrets_strict(text, *, placeholder="[REDACTED_SECRET]", collect_literals=None) -> Tuple[str, int]` (`security.py` L788): Single authoritative multi-layer secret redactor (includes Telegram `/bot<token>` and bare bot tokens, DB URIs, PEM keys, JWT, Bearer/Basic, CLI `-u`, JSON/YAML/env KV). **Reuse directly inside `platodoom/afk/tools/redact.py` instead of re-implementing regexes.**
- `assert_no_unredacted_secrets(text, artifact_label="artifact") -> None` (`security.py` L982) & `SecretRedactionError` (`security.py` L375): Fail-fast canary before disk write or outbound send.
- `sanitize_record_for_display(record) -> Dict[str, Any]` (`security.py` L543): Recursive secret stripper for CLI/status/JSON display.
- `is_denylisted_secret_path(target_path, home_dir=None, extra_globs=None) -> bool` (`security.py` L612) & `DEFAULT_SECRET_PATH_PATTERNS` (L19): **Extend patterns** to cover `*/.platodoom/afk/.env`, `*/.platodoom/afk/cloudflared-*`, `*/.platodoom/afk/settings.json`.
- `scrub_and_verify_pair(...)` & `propagate_redacted_literals(...)` (`rsi/secret_guard.py` L30, L62): Coordinated multi-artifact scrubbing.

### 3.3 `platodoom/onboarding.py`
- `mask_secret_preview(secret) -> str` (L30): Masks tokens (`abcd...wxyz` / `***` / `<not set>`).
- `get_auth_status(config=None, *, env=None) -> Dict[str, Any]` (L164) & `format_auth_status(status) -> str` (L228): Extend to report AFK Telegram, GitHub (`gh`), and optional Cloudflare webhook tunnel readiness (strictly masked, zero raw secrets).
- `run_interactive_onboarding(...)` (L292): Existing 3-step skippable wizard (Colab, HF, ngrok/Cloudflare Quick Tunnel) — extend cleanly or compose with `platodoom/afk/onboarding.py` so `platodoom auth` / `platodoom auth telegram` / `platodoom afk setup` share the same interactive/skippable UX.

### 3.4 `platodoom/catalog.py`
- `get_merged_model_catalog(config=None) -> Dict[str, Dict[str, Any]]` (L4387): Authoritative live model catalog (built-in + custom models). **Reuse to validate `providers.platodoom_model` and `repo.platodoom_model` in `platodoom/afk/config_schema.py` and reject `modality == "image"` / `model_type == "diffusion_image"` diffusion models fail-fast!**
- `resolve_model_profile(alias_or_hf_id, config=None) -> Dict[str, Any]` (L4395): Canonical alias & metadata lookup.
- `is_vision_capable_model(model_alias, *, config=None) -> bool` (L4153): O(1) vision capability predicate (returns `False` for diffusion models and text-only LLMs) — directly reusable by `provider` status and Part 2 vision routing.

### 3.5 `platodoom/skills.py` & `platodoom/discovery.py`
- `parse_skill_frontmatter_only(skill_file) -> Tuple[Optional[Dict], Optional[str]]` (`skills.py` L261): Line-by-line YAML frontmatter reader with zero body reads and stdlib fallback when PyYAML is absent.
- `find_skill_primary_file(skill_dir) -> Optional[Path]` (`skills.py` L131): Case-insensitive `SKILL.md` / `skill.md` finder.
- `scan_standalone_skills(skills_dir=None, *, env=None) -> SkillScanResult` (`skills.py` L335) & `read_standalone_skill(name, *, caller_mode="user", ...)` (`skills.py` L641): Standalone `~/.platodoom/skills/` discovery & reading. **`platodoom/afk/tools/skills.py` MUST integrate `~/.platodoom/skills/` as the primary user skill root (plus project `.platodoom/skills`, `.agents/skills`, `.claude/skills`, `skills`, and optional builtin scope) so `afk tools` has zero dependency on `~/.gemini/`.**
- `discover_workspace_capabilities(workspace_dir, home_dir=None, ...)` (`discovery.py` L426): Discovers project & global MCP configs (`.platodoom/mcp.json`, `.mcp.json`, Claude/Cursor/Gemini configs) — reuse in `platodoom/afk/tools/mcp_catalog.py` so `afk tools mcp` works natively for standalone `platodoom` users even when `~/.gemini/` does not exist!

### 3.6 `platodoom/mcp_bridge.py` & `platodoom/tools.py`
- `build_bridged_mcp_config(workspace_dir, ...)` (`mcp_bridge.py` L644): Authoritative MCP bridge builder with SSRF validation (`_validate_mcp_http_url`), browser runnability check, parallel `<=150 ms` TCP reachability probe, and sensitive env scrubbing.
- `_validate_mcp_http_url(raw_url)` (`mcp_bridge.py` L522), `_execute_stdio_jsonrpc(...)` (`mcp_bridge.py` L866), `_execute_http_jsonrpc(...)` (`mcp_bridge.py` L1035), `_load_cached_schemas_for_server(...)` (`mcp_bridge.py` L830), `list_mcp_tools(...)` (L1149), `inspect_mcp_tool(...)` (L1239), `call_mcp_tool(...)` (L1294): Reuse SSRF validation, cached schema parsing, and JSON-RPC 2.0 protocol helpers inside `platodoom/afk/tools/mcp_client.py` and `mcp_catalog.py` (while preserving `afk tools`'s detached PGID teardown, Streamable HTTP SSE early-cancel, and `Mcp-Session-Id` header parity).
- `platodoom/tools.py`: Existing `RG_PATH`, `LocalToolExecutor`, and `execute_local_tool` — no changes needed in Part 1; note `afk tools` is a separate progressive-disclosure CLI for skills/CLIs/MCPs (`platodoom/afk/tools/`).

### 3.7 `platodoom/rsi/{config,fs_utils,secret_guard,state,git_gh}.py` & `platodoom/leases.py` / `platodoom/swarm.py`
- `platodoom/rsi/fs_utils.py`: Reuse `write_atomic` (L70), `write_atomic_json` (L107), `read_json_safe` (L119), `ensure_dir_cached` (L34), `parse_frontmatter` (L174), `to_sqlite_utc_now` (L346), `generate_run_id` (L358), `create_run_logger` (L439) directly across all `platodoom/afk/` modules!
- `platodoom/rsi/config.py`: Reuse `VALID_FAILOVER_POLICIES`, `DEFAULT_MODEL_ALIAS`, `resolve_rsi_paths`, `derive_github_repo_slug`.
- `platodoom/rsi/state.py`: Reuse `fcntl.flock` pattern (and add `record_human_feedback_event` so Telegram `/rsi` and GitHub PR rejection webhooks persist feedback straight into `~/.platodoom/rsi/state/`).
- `platodoom/rsi/git_gh.py`: Reuse `exec_cmd` (L37), `get_repo_ref_set` (L74), `check_gh_auth` (L193) from `platodoom/afk/git_gh.py`.
- `platodoom/leases.py`: Reuse `is_pid_alive(pid)` (L86) and `list_all_endpoint_leases(env=...)` (L1132).
- `platodoom/swarm.py`: Reuse `list_active_sessions(probe_live=False, redact_secrets=True)` (L550) for zero-subprocess live Colab warm-GPU summary in `afk provider status` and Telegram `/status` & `/provider` (strictly bypassed with `0 ms` overhead when effective provider mode is `"agy"`!).

### 3.8 `platodoom/bundle.py`, `bin/platodoom.mjs`, `tests/test_fs015_local_control_plane.py`
- `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` (L28) and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` (L16) currently contain **91 identical entries** in exact order.
- `tests/test_fs015_local_control_plane.py`:
  - L128-135 (`test_bundle_manifest_parity_between_python_and_mjs`): Hardcodes `self.assertEqual(len(py_manifest), 91)` AND asserts exact list equality between Python and `.mjs`.
  - L66-126 (`test_zero_forbidden_serving_math_or_shadow_catalogs_in_slice_a`): Audits 16 `SLICE_A_FILES` for forbidden serving math or shadow catalog symbols — ensure no edits to `platodoom/config.py`, `platodoom/cli.py`, `platodoom/bundle.py`, or `bin/platodoom.mjs` ever introduce any of those symbols.

---

## 4. `myCastle` Read-Only Part 1 Reference Parity Map & De-Personalization Audit

Every Part 1 file in `/Users/diesel/Desktop/myCastle/afk/` was inspected read-only. Below is the exact 1:1 mapping into native Python under `platodoom/afk/`, highlighting every personal reference to eliminate and every FS-026 behavioral enhancement:

| Read-Only `myCastle` Reference | Native `platodoom-cli` Target Module | Key Behaviors to Preserve 1:1 | Mandatory FS-026 De-Personalization & Enhancements |
| :--- | :--- | :--- | :--- |
| `rsi/config.mjs` (AFK paths & constants subset) | `platodoom/afk/paths.py` | `AfkPaths` frozen dataclass, `resolve_afk_paths(env)`, `resolve_env_secret(key, env)` reading `env` + `~/.platodoom/afk/.env` (`0600`), 18-role `AFK_ALLOWED_ROLES` / `AFK_STAGE_ROLES`, 8 `AFK_EXCLUDED_ROLES`, `AFK_MAX_AGENTS_LIMIT = 18`, `AFK_DEFAULT_MAX_PIPELINE_ITERATIONS = 1`, `AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND = 3`, `VALID_PROVIDER_MODES`, `VALID_FAILOVER_POLICIES`. | Default root `~/.platodoom/afk/` via `resolve_user_platodoom_home(env) / "afk"` (env override `PLATODOOM_AFK_HOME`). **Zero `~/.rsi/`, zero `myCastle`, zero `LuisP1028`, zero hardcoded `/opt/homebrew` assumptions without `shutil.which` fallback.** Default `DEFAULT_PROVIDER_MODE = "platodoom-colab"`, `DEFAULT_FAILOVER_POLICY = "queue"`. |
| `afk/config-schema.mjs` (L1-L1888 Part 1 portion) | `platodoom/afk/config_schema.py` | `SchemaValidationError`, `validate_settings_object`, `load_and_validate_settings`, `load_and_validate_repos`, `resolve_max_pipeline_iterations_cap`, `resolve_effective_max_agents`, atomic locked `upsert_settings_providers_config`, `upsert_settings_satisfaction_loop_config`, `upsert_settings_tunnel_config`, `upsert_settings_telegram_config`, `append_enrolled_repo`, `update_enrolled_repo`, `remove_enrolled_repo`, `default_settings_dict()`. Strict unknown-key rejection (forbids `max_pipeline_iterations` in `repos.json`). | 1) `providers.default` defaults to `"platodoom-colab"`, `failover_policy` defaults to `"queue"`. 2) `tunnel.zone_domain` defaults to `None` (**remove hardcoded `"platodoom.com"`!**). 3) `repos[i].github_slug` is **optional (`None` allowed)** for local-only enrolled repos when GitHub/tunnel is skipped (FS-026 §3.1, §5.1). 4) Validate `platodoom_model` against live `platodoom.catalog.get_merged_model_catalog()` and **reject diffusion/image models** (`modality == "image"` / `model_type == "diffusion_image"`). 5) Leave Part 2 LLM verdict schemas (`buildTriageJsonSchema`..`validatePairwiseComparisonVerdict`, L1889-3666) to Part 2. |
| `afk/state.mjs` + `rsi/state.mjs` lock helpers | `platodoom/afk/state.py` | `with_cross_process_lock`, `acquire_exclusive_pid_lock`, `inspect_pid_lock`, `compute_failure_fingerprint`, `load_afk_state`, `update_afk_state`, `record_task_attempt` (cycle detection via `visited_fingerprints`), `unblock_task`, `mark_spec_completed`, `mark_task_skipped`, `record_repo_served`, `record_shipped_judge_turn`, `find_shipped_judge_turn`, `set_factory_paused_state`, `record_webhook_delivery_id` (ring `<=1000`), `consume_interrupted_active_turn`, `record_chore_run`, `resolve_runtime_owner_pid`, `load_runtime_pgids`, `register_runtime_pgid`, `unregister_runtime_pgid`. | Store under `<afk_home>/state/` with `0600` files & `0700` dir. Reuse `platodoom.rsi.fs_utils.{write_atomic_json, read_json_safe}` and `platodoom.leases.is_pid_alive`. Normalize `.platodoom/afk/runs/` paths in `compute_failure_fingerprint` instead of `.rsi/runs/`. |
| Process-group primitives from `afk/gui-runtime.mjs` | `platodoom/afk/process_groups.py` | `is_process_group_alive(pgid)`, `send_signal_to_group(pgid, sig)`, `check_port_availability(port, host="127.0.0.1")`, `spawn_detached_process_group(...)` (`start_new_session=True`, registers PGID in `afk-runtime-pids.json`), `teardown_process_group(handle_or_pgid, grace_ms, pids_path)` (SIGTERM -> grace -> SIGKILL `-pgid`, unregisters ledger). | **Clean architectural extraction:** avoids any Part 1 import of Part 2's `gui_runtime.py`. Shared cleanly by Part 1 (`tunnel.py`, `tools/mcp_client.py`, `tools/mcp_session.py`) AND Part 2 (`gui_runtime.py`, daemon, Sandcastle). |
| `afk/event-queue.mjs` | `platodoom/afk/event_queue.py` | `EVENT_PRIORITIES` (10..70), `priority_for_work_signal`, `canonical_event_key`, `summarize_event_queue_store`, `EventQueue` (`enqueue`, `requeue_front`, `pop_next`, `wait_for_next` with zero-CPU `threading.Condition`/`Event` wakeup, `notify_wake`, `is_duplicate_delivery`, `mark_delivery_seen`, `get_summary`, `ack`). Drops paused/unknown repo items on pop; defers blocked tasks. | Persist `event-queue.json` (`0600`) under `<afk_home>/state/`. |
| `afk/sleep-wake.mjs` | `platodoom/afk/sleep_wake.py` | `SleepInterruptedError`, `ShutdownInterruptedError`, `is_sleep_interruption_error`, `is_shutdown_interruption_error`, `is_operational_interruption_error`, `get_operational_interruption_error`, `throw_if_operational_interruption`, `SleepWakeMonitor` comparing `time.time()` vs `time.monotonic()` (`check_interval=5s`, `wake_gap=20s`, `drift=15s`, coalesced `on_wake`, `trigger_manual_wake_for_test`). | Pure stdlib `threading.Thread` daemon timer with clean `Event.wait()` shutdown. |
| `afk/telegram.mjs` | `platodoom/afk/telegram.py` | `TELEGRAM_HARD_MAX_CHARS = 4096`, `TelegramAuthError`, `TelegramDeliveryError`, `resolve_telegram_credentials`, `split_telegram_message` (safe boundary split + `[i/N]\n` prefix), `format_question_telegram_message`, `call_telegram_api` (401/403 immediate fail-fast 0 retries, 429 honoring `retry_after`, 5xx bounded backoff, token-redacted errors), `verify_telegram_bot`, `send_telegram_message`, `fetch_telegram_updates`, `is_authorized_telegram_message` (strict owner-only chat_id + optional allowed_user_ids + reject bots), `TELEGRAM_BOT_COMMANDS`, `set_telegram_bot_commands`. | Support `PLATODOOM_AFK_TELEGRAM_API_BASE_URL` / `AFK_TELEGRAM_API_BASE_URL` for loopback mock testing. Read `TELEGRAM_BOT_TOKEN` from env or `~/.platodoom/afk/.env` (`0600`). Scrub every error via `platodoom.security.redact_secrets_strict`. |
| `afk/telegram-commands.mjs` | `platodoom/afk/telegram_commands.py` | `find_closest_repo_ids`, `find_enrolled_repo_by_ref`, `format_telegram_help_reply`, `format_telegram_repos_reply` (live `gh` + enrolled, paging `/repos 2`, `/repos all`, keyword search), `format_telegram_agents_reply`, `parse_provider_command_args`, `parse_owner_telegram_intent` (exact 9-tier precedence + inline `--agents N\|off`), `route_authorized_telegram_message` (crash-safe **mutate SSOT first -> refresh live daemon config -> commit Telegram offset second**). | **Branding:** `"PlatoDoom AFK Factory — How to Use Telegram"` (zero `"MyCastle"` strings). **Live Colab status:** call native in-process `collect_live_colab_status_summary()` using `platodoom.swarm.list_active_sessions()` + `platodoom.catalog` (`0` subprocesses; returns `None` with `0 ms` probes in `"agy"` mode). **`/rsi` hook:** writes via `platodoom.rsi.state.record_human_feedback_event()` + enqueues `rsi_review` in `EventQueue`. |
| `afk/human-questions.mjs` | `platodoom/afk/human_questions.py` | `compute_question_fingerprint`, `load_human_questions_store`, `update_human_questions_store`, `get_open_human_questions`, `resolve_open_questions_for_signal`, `escalate_task_to_human` (dedupes open `Q-NNN` by fingerprint), `match_inbound_reply_to_question` (4-tier: native reply -> explicit `Q-NNN` -> single-open -> ambiguity guard), `parse_telegram_control_action`, `format_telegram_status_reply`, `enqueue_unblocked_question_signal` (uses `signal_snapshot` for ephemeral tasks), `poll_and_process_telegram_updates` (**same-batch immediate reload of BOTH `active_settings` and `active_repos` after `/provider` or `/agents` mutation**). | Persist `<afk_home>/state/human-questions.json` (`0600`). GitHub co-sync cleanly skips when repo has `github_slug=None`. |
| `afk/suggestions.mjs` | `platodoom/afk/suggestions.py` | `compute_suggestion_fingerprint`, `load_suggestions_store`, `update_suggestions_store`, `get_open_suggestions`, `scan_diff_for_todo_suggestions` (zero-LLM `+` TODO/FIXME/HACK diff scan), `publish_suggestion_card` (dual-channel GH + Telegram with transactional rollback if BOTH fail, honors `dismissed_fingerprints`), `run_change_batch_suggestion_scan` (caps `<= max_per_change_batch`), `match_inbound_reply_to_suggestion` (4-tier), `approve_suggestion` (canonical `gh-issue:<repo>:#<N>` or `suggestion:<repo>:<id>`), `dismiss_suggestion` (permanent fingerprint mute + opposite-channel sync), `mark_suggestion_shipped`, `reconcile_closed_proposal_issues`. | Works cleanly in Telegram-only mode when `github_slug` is `None` (publishes to Telegram without failing on GitHub). |
| `afk/project-bootstrap.mjs` | `platodoom/afk/project_bootstrap.py` | `ProjectBootstrapError`, `STARTER_QUALITY_MD` (embedded self-contained constant), `derive_repo_slug`, `infer_interface_type`, `build_initial_spec_markdown`, `create_and_bootstrap_project_from_telegram` (collision checks, `git init -b main`, starter `QUALITY.md` + `specs/001-initial-build.md` + `.gitignore`, commit, atomic `repos.json` enrollment, watcher attach + `on_repo_enrolled` BEFORE queue wake, rollback local dir on failure before enrollment). | **FS-026 §3.3.1 & §5.1 Enhancement:** If `gh` is authenticated, creates private GitHub repo + pushes `main` + syncs webhook (when tunnel configured). If `gh` is **not** authenticated or unavailable, **proceeds cleanly in local-only mode** (`github_slug=None`, `github_url=None`, `webhook_status="skipped_no_github"`), explicitly stating this in the Telegram reply instead of failing! **Zero hardcoded `"platodoom.com"`.** |
| `afk/webhook-server.mjs` | `platodoom/afk/webhook_server.py` | `MANAGED_WEBHOOK_EVENTS` (8 events), `MAX_WEBHOOK_BODY_BYTES = 1_048_576`, `compute_webhook_signature`, `verify_webhook_signature` (`hmac.compare_digest`), `translate_github_webhook_payload` (exact 8-event canonical translator sharing IDs with `github_scanner` & `live_error_scanner`), `WebhookServer` bound **strictly to `127.0.0.1`** (`404` wrong path, `405` non-POST, `413` `>1MiB`, `401` missing sig, `403` bad sig, `200` ping/dup, `202` accepted with commit-last delivery ID), `compute_secret_fingerprint`, `sync_single_repo_webhook`, `sync_repo_webhooks` (bounded concurrency 4, skips paused/local-only repos). | **Zero hardcoded `"platodoom.com"`:** `zone_domain` comes strictly from `tunnel_config["zone_domain"]` (when `None`, `is_factory_managed_hook` matches exact `webhook_url` only). |
| `afk/tunnel.mjs` | `platodoom/afk/tunnel.py` | `DEFAULT_WEBHOOK_PATH = "/webhooks/github"`, `DEFAULT_WEBHOOK_LOCAL_PORT = 18790`, `FORBIDDEN_TUNNEL_NAMES`, `TunnelError`, `TunnelIsolationError`, `generate_opaque_tunnel_name` (`t-<20 hex>` >=80 bits), `generate_opaque_webhook_hostname(zone_domain)`, `validate_tunnel_identifiers` (entropy >=64/80 bits, rejects predictable names), `list_cloudflared_tunnels`, `verify_tunnel_isolation` (checks external unmanaged `cloudflared` processes & DNS CNAME collisions), `ensure_dedicated_tunnel_provisioned`, `ensure_tunnel_dns_route`, `write_cloudflared_ingress_config` (`0600`, catch-all `http_status:404`), `TunnelSupervisor` (reuses `process_groups.py`, `/ready` metrics probe, bounded backoff reconnect, `verify_or_reconnect`, PGID-scoped stop leaving unrelated host tunnels untouched). | **MUST REMOVE all personal hardcodings:** remove `MOBILE_WORKSTATION_TUNNEL_ID = "1e915170-..."`, remove `DEFAULT_ZONE_DOMAIN = "platodoom.com"`, remove `/Users/diesel/desktop/mobile-tunnel` message strings, remove `"mycastle"` from defaults (keep generic predictable-name denylist like `afk`, `webhook`, `tunnel`, `default`, `prod`, `dev`, `mobile` and require user-configured `zone_domain` before provisioning). |
| `afk/local-watchers.mjs` | `platodoom/afk/local_watchers.py` | `DEFAULT_DEBOUNCE_MS = 1500`, `LocalWatchers` (`sync_repos`, `get_status`, `close`). Resolves normal & worktree `.git` dirs, watches committed refs (`refs/heads`, `refs/remotes/origin`, `HEAD`, `packed-refs`, `FETCH_HEAD`) ignoring `.lock`, `afk-turn/`, `agent/`, and `repo.afk_branch` + verifying `resolve_committed_scan_ref` SHA changed (so uncommitted `specs/` edits NEVER trigger!), plus rotation-safe parent-dir watching of `runtime.server_log_paths`. | Pure Python stdlib implementation (debounced background watcher thread polling `os.stat` / `kqueue` at lightweight cadence or `select.kqueue` on macOS with zero third-party deps) with clean `close()` termination (`0` lingering threads). |
| `afk/chores.mjs` | `platodoom/afk/chores.py` | `evaluate_event_chores_for_repo` (`on_pr_merged`, `on_push`, `on_deploy_failed`), `evaluate_due_calendar_chores` (`daily` / weekdays + `HH:MM` deduped per `YYYY-MM-DD@HH:MM`), `ChoreCalendarTicker` (60s ticker, `<1ms` when idle/paused), `validate_propose_chore_output`, `run_propose_only_chore_turn`. | **Part 2 Plug-In Hook:** `run_propose_only_chore_turn` accepts injectable `structured_llm_runner` and `worktree_integrity_guard` callbacks (raising clear `NotImplementedError` / `RuntimeError` only if invoked without Part 2's runner wired). Zero Part 2 imports! |
| `afk/schedule.mjs` | `platodoom/afk/schedule.py` | `LAUNCHD_LABEL = "com.platodoom.afk.drain"`, `get_launchd_plist_path`, `parse_schedule_time`, `build_launchd_drain_plist`, `get_launchd_drain_schedule_status`, `set_launchd_drain_schedule`, `remove_launchd_drain_schedule`. | Replace `com.mycastle.afk.drain` with `com.platodoom.afk.drain`; invoke `[platodoom_bin, "afk", "drain", ...]` (or `[sys.executable, "-m", "platodoom.cli", "afk", "drain", ...]`) with `WorkingDirectory = <afk_home>` and `logPath = <afk_home>/logs/launchd-drain.log`. Provide clean non-macOS status/guidance when `sys.platform != "darwin"`. |
| `afk/triggers/*.mjs` (7 files) | `platodoom/afk/triggers/` (`__init__.py`, `index.py`, `github_scanner.py`, `goals_scanner.py`, `specs_scanner.py`, `live_error_scanner.py`, `manual_queue_scanner.py`, `exploratory_qa_scheduler.py`) | 100% parity on all 6 scanners + `scan_all_repos` (bounded pool concurrency 4, single coalesced `update_afk_state`, skips paused repos with `0` API/git calls, single batched GraphQL query across repos with `github_slug`, ETag 304 Actions + 6h Pages cache, rotation-safe 64 KiB chunked 2 MiB-capped log tailing, SHA-cached `GOALS.md` & `AFK_QUEUE.md`, tree-SHA-cached committed-only `specs/` head-of-line queue, QA cadence gate) + `select_next_work_candidate` (Priority 1 reactive + human-unblocked subrank 0; Priority 2 round-robin proactive for `active` only). | 1) Skip GitHub GraphQL / Actions for local-only enrolled repos (`github_slug is None`) without erroring. 2) **Part 2 Plug-In Hook:** `scan_live_urls_with_shared_browser` accepts injectable `live_url_probe_fn` (so Part 1 has zero dependency on Part 2's Playwright `gui_runtime` / `visual_evidence`; when `None`, returns cleanly with an explicit unconfigured note rather than crashing). |
| `afk/tools/*.mjs` (13 files) | `platodoom/afk/tools/` (`__init__.py`, `cli.py`, `cli_discovery.py`, `env_wiring.py`, `format.py`, `mcp_catalog.py`, `mcp_client.py`, `mcp_registry.py`, `mcp_session.py`, `mcp_session_daemon.py`, `redact.py`, `search.py`, `skills.py`, `turn_state.py`) | Complete `platodoom afk tools <list\|search\|skills\|read\|info\|cli\|mcp\|inspect\|enable\|disable\|call\|session\|help>` CLI: dual output contract (text `<=20` items / `<=1500` chars vs full JSON envelope), resource-tier search ranking (`cli/script < skill < stateless MCP < stateful MCP < remote registry`), zero-subprocess default CLI scan + stat-keyed version cache, 2-level redacted MCP inspect, presence-only credential gate, `<=2` concurrent stateful MCP cap (`STATEFUL_MCP_SERVERS`), one-shot stdio/Streamable-HTTP+SSE `call`, and turn-scoped `0600` Unix-domain-socket MCP session daemon (`<100`B `sun_path`, stdin bootstrap config never in `ps`, idle timeout + owner-PID watch + `teardown_turn_sessions`). | 1) **`redact.py`:** Thin wrapper delegating Layer 2/3 text scrubbing to `platodoom.security.redact_secrets_strict` + Layer 1 argv/env/headers/MCP-config redaction + presence-only `.env` inspection (`<afk_home>/.env`). 2) **`skills.py`:** Primary user root = `resolve_skills_root_dir(env)` (`~/.platodoom/skills/`), project roots = `[.platodoom/skills, .agents/skills, .claude/skills, skills]`, optional builtin root via `PLATODOOM_AFK_BUILTIN_SKILLS_DIR` (zero hard dependency on `~/.gemini/`). 3) **`mcp_catalog.py`:** Unifies `platodoom.discovery.discover_workspace_capabilities()` + optional `~/.platodoom/mcp.json` (plus `~/.gemini/config/mcp_config.json` when present on host). 4) **`env_wiring.py`:** Hint references `platodoom afk tools --help`; strips `TELEGRAM_BOT_*`, `*_WEBHOOK_SECRET`, `CLOUDFLARED_*`, `TUNNEL_CRED_*`, `PLATODOOM_SERVING_TOKEN`, `SANDCASTLE_VLLM_API_KEY`; resolves `platodoom` binary natively (**zero `myCastle/bin`**). 5) **`mcp_session_daemon.py`:** Lightweight standalone Python module (`python3 -m platodoom.afk.tools.mcp_session_daemon`) using stdlib `socket.AF_UNIX` + `umask(0o077)` + `selectors`/threads. |
| `rsi/git-gh.mjs` (AFK subset) | `platodoom/afk/git_gh.py` | `parse_gh_auth_status`, `check_gh_auth_detailed` (returns `ok, username, scopes, detail`), `run_graphql_batch_query`, `fetch_github_rest_with_etag`, `list_issues`, `ensure_repo_label`, `create_issue`, `comment_issue`, `edit_issue_labels`, `close_issue`, `list_failed_workflow_runs`, `get_failed_run_log`, `get_repo_pages_config`, `check_github_repo_exists`, `create_private_github_repo`, `list_repo_webhooks`, `create_repo_webhook`, `update_repo_webhook`, `delete_repo_webhook`, `list_authenticated_github_repos`, `git_get_blob_sha`, `git_show_file_at_ref`, `git_list_tree_at_ref`, `git_resolve_ref_sha`, `git_is_ancestor`, `resolve_committed_default_ref`, `resolve_committed_scan_ref`. | Reuses `platodoom.rsi.git_gh.exec_cmd` and `resolve_rsi_paths().gh_bin`. Zero duplication with RSI worktree/PR helpers. |
| (New FS-026 Requirement §3.1) | `platodoom/afk/onboarding.py` | Guided, skippable, revisitable setup for: 1) **Telegram** (`setup_telegram_auth`: validates bot token live via `getMe`, accepts explicit chat ID OR auto-captures chat ID from owner's `/start` / verification message via `getUpdates`, sends live confirmation, writes `TELEGRAM_BOT_TOKEN` to `~/.platodoom/afk/.env` (`0600`) & updates `settings.json` (`0600`), never echoes raw token), 2) **GitHub (`gh`)** scope check (`repo`, `admin:repo_hook`), 3) **Optional Cloudflare Tunnel** (user-chosen `zone_domain`, checks `cloudflared`, generates high-entropy `AFK_WEBHOOK_SECRET` in `.env` `0600`; cleanly skippable for Telegram+local-watchers mode), 4) **Provider/Model Policy**, 5) **Repository Enrollment**. | Invokable from `platodoom afk setup`, `platodoom afk telegram setup`, `platodoom auth telegram`, and `/auth telegram`. Non-interactive flags (`--token`, `--chat-id`, `--api-base-url`, `--non-interactive`, `--json`) support full automated acceptance testing against loopback Telegram mock server. |
| (Part 1 CLI Entrypoint) | `platodoom/afk/cli.py` | Subcommand dispatcher for `platodoom afk <subcommand>`: implements Part 1 subcommands (`setup`, `telegram <setup\|status\|test\|poll>`, `provider <show\|status\|set\|model\|failover\|cold-boot\|repo\|repo-model>`, `repos <list\|add\|pause\|resume\|remove>`, `schedule <status\|set\|remove>`, `tools <...>`, plus minimal Part 1 `status --json` / `preflight --json` foundation) AND exports a clean `register_afk_subcommand_handler(name, handler)` / `PART2_HANDLERS` registry for Part 2 (`on/start`, `off/stop`, `drain`, `run-once`, `run-spec`, full `status`/`preflight`). | Reuses `platodoom/afk/provider_status.py` (`collect_live_colab_status_summary`, `resolve_effective_provider_config`, `validate_platodoom_targets_against_catalog`) natively in Python with zero `platodoom` subprocess spawns! |

---

## 5. Required Code Edits to Existing Files, Upstream Callers & Downstream Consumers

| Existing File | Required Part 1 Edit | Upstream Callers | Downstream Consumers / Invariants |
| :--- | :--- | :--- | :--- |
| `platodoom/cli.py` | Add early dispatch for `platodoom afk ...` -> `platodoom.afk.cli.run_afk_cli(raw_argv[1:])` (right alongside `skills`/`sandcastle`/`rsi` at L704-L720); extend `_cmd_auth` to dispatch `platodoom auth telegram` and `platodoom auth afk` to `platodoom.afk.onboarding`; include `afk` in positional help text. | `bin/platodoom.mjs`, `python3 -m platodoom.cli`, `tests/test_fs015_local_control_plane.py` (`build_arg_parser`). | Must preserve `< 1.0 s` startup, `fast_non_hanging_exit`, and zero Slice A forbidden symbols. |
| `platodoom/onboarding.py` | Update `get_auth_status()` and `format_auth_status()` to optionally include masked AFK Telegram / `gh` / webhook tunnel status summaries (strictly masked via `mask_secret_preview`, zero raw tokens, zero network calls). | `platodoom/cli.py` (`_cmd_auth`), `platodoom/session.py` (`/auth`), `platodoom/repl.py` (`/auth`), onboarding tests. | Never breaks existing 3-step `run_interactive_onboarding` return shape or `needs_onboarding` semantics. |
| `platodoom/security.py` | Add `*/.platodoom/afk/.env`, `*/.platodoom/afk/cloudflared-*`, `*/.platodoom/afk/settings.json` to `DEFAULT_SECRET_PATH_PATTERNS` (L19) and `"telegram_bot_token"`, `"afk_webhook_secret"`, `"webhook_secret"` to `DISPLAY_SECRET_FIELD_NAMES` (L503). | `platodoom/tools.py`, `platodoom/rsi/secret_guard.py`, `platodoom/afk/tools/redact.py`, `platodoom/cli.py`. | Prevents agents from reading AFK credentials or leaking them in display JSON. |
| `platodoom/rsi/state.py` | Add `record_human_feedback_event(event, paths=None)` persisting structured operator feedback (`telegram_rsi`, `changes_requested`, `pr_comment`, `pr_inline_comment`, `pr_closed_unmerged`, `slash_rsi`) atomically (`0600`) under `~/.platodoom/rsi/state/human-feedback.json` (or `unreviewed-failures.json` hook) under `_state_file_mutex`. | `platodoom/afk/telegram_commands.py` (`/rsi`), `platodoom/afk/webhook_server.py`, Part 2 `outer_loop_hook.py`. | Zero writes to `~/.rsi/`; strict `0600` permissions; preserves all existing RSI state functions & tests. |
| `platodoom/bundle.py` | Append all new Part 1 `platodoom/afk/*.py`, `platodoom/afk/triggers/*.py`, and `platodoom/afk/tools/*.py` paths to `RUNTIME_BUNDLE_MANIFEST` (deterministic sorted order within `platodoom/afk/`). | `bin/platodoom.mjs`, `platodoom/cli.py` (`--version`), 6 test files verifying bundle parity. | Every listed path MUST exist on disk; `compute_bundle_digest()` covers 100% of Part 1 files. |
| `bin/platodoom.mjs` | Append the **exact same** `platodoom/afk/...` paths in the **exact same order** to `RUNTIME_BUNDLE_MANIFEST` (L16). | Global `platodoom` npm bin, `tests/test_fs015_local_control_plane.py`, `tests/test_fs024_terminal_ux_and_routing.py`, `tests/test_fs029_native_engine_lifecycle_no_timers.py`, `tests/test_batch_architecture_and_ui.py`, `tests/test_omp_harness_rpc_cutover.py`, `tests/test_rsi_pipeline_and_cli.py`. | Byte-exact array equality with `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST`. |
| `tests/test_fs015_local_control_plane.py` | Update L130 `self.assertEqual(len(py_manifest), 91)` to match the exact new `RUNTIME_BUNDLE_MANIFEST` count (`91 + N_new_part1_files`). | `pytest` / `unittest` CI suite. | Keeps existing FS-015 Slice A audit green while verifying full bundle parity. |

---

## 6. Clean Exported Plug-In Hooks for Part 2 of 2 (Zero Rewrite Contract)

Part 1 MUST export these exact, stable Python interfaces under `platodoom/afk/` so Part 2 (9 control-plane roles, 18-role Sandcastle inner loop, `QUALITY.md` parser, hidden holdouts, satisfaction/pairwise judge, GUI runtime + visual evidence, full `afk on/off/drain/run-once/run-spec` daemon, `/afk` REPL wiring, and post-turn FS-023 RSI hook) plugs in cleanly without modifying Part 1 code:

1. **Daemon & Turn Queue Interface (`platodoom.afk.event_queue.EventQueue` + `platodoom.afk.state`):**
   - `queue.enqueue(event)`, `queue.requeue_front(event)`, `queue.pop_next(paused, repos, afk_state, target_repo_id)`, `queue.wait_for_next(stop_event, is_paused, get_context)`
   - `update_afk_state`, `record_task_attempt`, `unblock_task`, `mark_spec_completed`, `mark_task_skipped`, `record_repo_served`, `record_shipped_judge_turn`, `find_shipped_judge_turn`, `consume_interrupted_active_turn`, `acquire_exclusive_pid_lock`, `inspect_pid_lock`.
2. **Telegram Runtime Hooks Protocol (`TelegramRuntimeHooks` in `platodoom/afk/telegram_commands.py`):**
   - Optional callbacks passed into `poll_and_process_telegram_updates(..., runtime_hooks=...)`: `get_repos`, `get_settings`, `refresh_configs`, `refresh_repos`, `refresh_settings`, `get_daemon_status`, `get_quota_summary`, `get_tunnel_config`, `get_webhook_secret`, `is_paused`, `get_active_turn`, `on_pause_changed`, `on_resume`, `on_rsi_requested`, `on_question_unblocked`, `on_webhook_synced`, `event_queue`, `local_watchers`.
   - When `runtime_hooks` is `None` (standalone `platodoom afk telegram poll`), every command falls back cleanly to durable disk state (`settings.json`, `repos.json`, `event-queue.json`) AND reloads in-memory `active_settings` + `active_repos` immediately inside the same poll batch after any `/provider` or `/agents` mutation.
3. **Human Escalation & Suggestion Publishing Hooks (`platodoom.afk.human_questions` + `platodoom.afk.suggestions`):**
   - `escalate_task_to_human(...)` (ready for all 5 Part 2 escalation sites: spec-review, triage, orchestrator-recovery, cycle-block, rebase-conflict) and `resolve_open_questions_for_signal(...)`.
   - `publish_suggestion_card(...)`, `run_change_batch_suggestion_scan(...)`, `approve_suggestion(...)`, `dismiss_suggestion(...)`, `mark_suggestion_shipped(...)`, `reconcile_closed_proposal_issues(...)`.
4. **Propose-Only Chore LLM & Worktree Guard Hook (`platodoom.afk.chores.run_propose_only_chore_turn`):**
   - Accepts `structured_llm_runner: Callable[..., Dict[str, Any]]` and `worktree_integrity_guard: Optional[Callable[[Path], ContextManager]]` so Part 2 plugs in `control_plane.run_structured_llm_with_repair` and `satisfaction_judge.assert_worktree_unchanged` with zero circular imports.
5. **Live-URL Browser Probe Hook (`platodoom.afk.triggers.live_error_scanner.scan_live_urls_with_shared_browser` & `triggers.index.scan_all_repos`):**
   - Accepts `live_url_probe_fn: Optional[Callable[..., Dict[str, Any]]]` so Part 2 injects Playwright + flake quarantine without Part 1 importing `gui_runtime` or `visual_evidence`.
6. **Process-Group & MCP Turn-State Hooks (`platodoom.afk.process_groups` + `platodoom.afk.tools.{turn_state,mcp_session,env_wiring}`):**
   - `spawn_detached_process_group`, `teardown_process_group`, `check_port_availability`, `is_process_group_alive`, `send_signal_to_group`.
   - `merge_effective_allowed_mcp_servers(static_allowed, turn_state)` (for Part 2 Sandcastle stage allowlist merging), `teardown_turn_sessions(turn_id, turn_state_path, pids_path)`, `build_agent_child_env(...)`, `append_tool_discovery_hint(prompt)`.
7. **Provider Resolution & Live Colab Status (`platodoom.afk.provider_status`):**
   - `resolve_effective_provider_config(settings, repo=None)` (defaulting to `"platodoom-colab"` / `"queue"`), `validate_platodoom_targets_against_catalog(targets, config=None)`, `collect_live_colab_status_summary(settings, repos, env=None)` (strictly `None` with `0` Colab probes in `"agy"` mode), `is_model_vision_capable(model_alias, config=None)` (wrapping `platodoom.catalog.is_vision_capable_model`).
8. **CLI Extension Registry (`platodoom.afk.cli`):**
   - Exports `register_subcommand_handler(name, fn)` and `run_afk_cli(argv, *, active_session=None, output_fn=None, env=None)` so Part 2 registers `on/start`, `off/stop`, `drain`, `run-once`, `run-spec`, and upgrades `status`/`preflight` cleanly without rewriting Part 1's CLI router.

---

## 7. Complete Part 1 File Inventory (Proposed New Modules Under `platodoom/afk/`)

1. `platodoom/afk/__init__.py` — Public Part 1 package exports
2. `platodoom/afk/paths.py` — `AfkPaths`, `resolve_afk_paths`, `resolve_env_secret`, role/cap constants
3. `platodoom/afk/provider_status.py` — Native catalog validation (rejects diffusion models), effective provider/model resolution, zero-subprocess live Colab status (`0` probes in `"agy"` mode)
4. `platodoom/afk/config_schema.py` — Strict `settings.json` & `repos.json` validation + atomic locked upserts
5. `platodoom/afk/state.py` — Cross-process `flock` locks, exclusive PID lock, `afk-state.json`, `afk-runtime-pids.json`
6. `platodoom/afk/process_groups.py` — Detached PGID spawn, port probe, graceful SIGTERM->SIGKILL `-pgid` teardown
7. `platodoom/afk/event_queue.py` — Priority-ordered, canonical-deduped durable `EventQueue` + zero-CPU async wakeup
8. `platodoom/afk/sleep_wake.py` — Wall-clock vs monotonic sleep/wake monitor & interruption error taxonomy
9. `platodoom/afk/git_gh.py` — AFK GitHub GraphQL batch, ETag REST, issues/labels/webhooks/private-repo creation, committed git ref/blob/tree helpers (reusing `platodoom.rsi.git_gh.exec_cmd`)
10. `platodoom/afk/telegram.py` — Owner-only Telegram Bot API client, chunking, retry/401/429 handling, `setMyCommands`
11. `platodoom/afk/human_questions.py` — `Q-NNN` store, escalation dedupe, 4-tier reply matching, status formatter, poll batch processor with same-batch config refresh
12. `platodoom/afk/suggestions.py` — `S-NNN` store, zero-LLM diff TODO scanner, dual-channel card publisher with rollback, permanent dismissal memory, 4-tier matching, approve/dismiss co-sync
13. `platodoom/afk/project_bootstrap.py` — Phone-driven `/new` / `new project:` bootstrap (embedded `STARTER_QUALITY_MD`, private GitHub + webhook OR clean local-only fallback, rollback on failure)
14. `platodoom/afk/telegram_commands.py` — Full 9-tier owner intent parser & command router (`/help`, `/repos`, `/new`, `/task`, `<repo>:`, `/agents`, `/provider`, `/status`, `/pause`, `/resume`, `/rsi`, `Q-NNN`, `S-NNN`)
15. `platodoom/afk/webhook_server.py` — Loopback `127.0.0.1` HMAC-SHA256 webhook server, 8-event canonical payload translator, idempotent repo webhook sync
16. `platodoom/afk/tunnel.py` — User-agnostic isolated named `cloudflared` tunnel provisioning, isolation checks, DNS routing, `0600` ingress YAML, supervised reconnect & PGID-scoped stop
17. `platodoom/afk/local_watchers.py` — Debounced committed-only `.git/refs` & rotation-safe `server_log_paths` watchers
18. `platodoom/afk/chores.py` — Event & calendar chore evaluators, 60s calendar ticker, `propose_only` schema validator + Part 2 hook
19. `platodoom/afk/schedule.py` — macOS `launchd` (`com.platodoom.afk.drain`) schedule manager + cross-platform status
20. `platodoom/afk/onboarding.py` — Guided, skippable, revisitable Telegram / `gh` / tunnel / provider / repo setup (`0600` persistence)
21. `platodoom/afk/cli.py` — Native `platodoom afk` CLI router for Part 1 subcommands + Part 2 handler registration hooks
22. `platodoom/afk/triggers/__init__.py`
23. `platodoom/afk/triggers/index.py` — `scan_all_repos` (concurrency 4, coalesced state write) & `select_next_work_candidate`
24. `platodoom/afk/triggers/github_scanner.py` — Batched GraphQL Issues + AFK PR scanner
25. `platodoom/afk/triggers/goals_scanner.py` — Blob-SHA-cached `GOALS.md` scanner
26. `platodoom/afk/triggers/specs_scanner.py` — Tree-SHA-cached committed-only `specs/` head-of-line scanner
27. `platodoom/afk/triggers/live_error_scanner.py` — Rotation-safe 2 MiB-capped log tailer, ETag Actions + 6h Pages cache, injectable live-URL browser probe hook
28. `platodoom/afk/triggers/manual_queue_scanner.py` — Blob-SHA-cached `AFK_QUEUE.md` scanner
29. `platodoom/afk/triggers/exploratory_qa_scheduler.py` — Cadence & commit-change-gated QA scheduler
30. `platodoom/afk/tools/__init__.py`
31. `platodoom/afk/tools/format.py` — Compact text cap (`<=20` items / `<=1500` chars), JSON metadata envelope, fuzzy suggestions, help text
32. `platodoom/afk/tools/redact.py` — 3-layer redactor delegating to `platodoom.security.redact_secrets_strict` + presence-only credential inspector
33. `platodoom/afk/tools/env_wiring.py` — Agent child env sanitizer (strips factory secrets), `PATH` + `AFK_*` turn-state wiring, `platodoom afk tools` prompt hint
34. `platodoom/afk/tools/skills.py` — Multi-scope progressive-disclosure skill discovery (`project > ~/.platodoom/skills > optional builtin`)
35. `platodoom/afk/tools/cli_discovery.py` — Zero-subprocess PATH & repo-script scanner + stat-keyed version cache
36. `platodoom/afk/tools/mcp_catalog.py` — Live MCP server catalog (reusing `platodoom.discovery`), tier classification (`STATEFUL_MCP_SERVERS`), 2-level redacted inspect
37. `platodoom/afk/tools/mcp_registry.py` — Bounded Official MCP Registry client (`>=3` chars, `<=3s`, `<=256 KiB`)
38. `platodoom/afk/tools/turn_state.py` — Git-excluded `tools-turn-state.json`, atomic `<=2` stateful RAM cap reservation, `merge_effective_allowed_mcp_servers`
39. `platodoom/afk/tools/mcp_client.py` — Detached stdio & Streamable-HTTP/SSE JSON-RPC 2.0 probe & one-shot `call`
40. `platodoom/afk/tools/mcp_session_daemon.py` — Lightweight `0600` Unix-domain-socket stdio MCP session worker (`umask(0o077)`, stdin config, idle + owner-PID watch)
41. `platodoom/afk/tools/mcp_session.py` — `<100`B socket allocator, `start`/`stop`/`status`/`call`, `teardown_turn_sessions`
42. `platodoom/afk/tools/search.py` — Concurrent cross-catalog ranked search (lightest resource tier first)
43. `platodoom/afk/tools/cli.py` — `platodoom afk tools` subcommand CLI router

*(Total Part 1 new modules: 43 files -> updates `RUNTIME_BUNDLE_MANIFEST` from 91 to 134 entries in `platodoom/bundle.py`, `bin/platodoom.mjs`, and `tests/test_fs015_local_control_plane.py`.)*

