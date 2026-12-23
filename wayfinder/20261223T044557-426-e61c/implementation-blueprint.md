# Implementation Blueprint — FS-026 Part 1 of 2 (Auto-Bridged Stage 2 for Run `20261223T044557-426-e61c`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_026.md`
- Refined Specification & Codebase Map: `wayfinder/20261223T044557-426-e61c/refined-specification.md`, `wayfinder/20261223T044557-426-e61c/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261223T044557-426-e61c/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-026 Part 1 of 2

**Run ID:** `20261223T044557-426-e61c`  
**Branch:** `agent/architecture-planner-20261223T044557-426-e61c`  
**Owner:** `architecture-planner` (sole active Stage 2 planner; single Stage 3 implementer: `architecture-implementer`)  
**Target Repository:** `/Users/diesel/Desktop/platodoom-cli` (strictly `platodoom-cli` only)  
**Authoritative Glossary & Evaluation Contract:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) & `RULE[user_global]`  
**Source Artifacts:** [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/wayfinder/20261223T044557-426-e61c/refined-specification.md) · [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/wayfinder/20261223T044557-426-e61c/codebase-map.md)

---

## 1. Governance, Strict Part 1 vs. Part 2 Boundary & Architectural Invariants

### 1.1 Exact Scope Split (2-Pass Architecture)

| Scope | Owned Subsystems | Explicit Prohibitions |
| :--- | :--- | :--- |
| **IN SCOPE — Part 1 (This Plan)** | 1. Standalone `~/.platodoom/afk/` path resolution, fail-fast `settings.json` & `repos.json` schemas (with live catalog LLM validation rejecting diffusion models), `0600` `.env` secret vault, cross-process `flock` state (`afk-state.json`), PGID ledger (`afk-runtime-pids.json`), exclusive PID lock, `process_groups.py`, durable priority `EventQueue`, and `SleepWakeMonitor`.<br>2. Guided, skippable, revisitable onboarding & auth (`platodoom afk setup`, `platodoom afk telegram setup\|status\|test\|poll`, `platodoom auth telegram\|afk`, `gh` scope checks, optional named Cloudflare tunnel setup, provider/model policy, repo enrollment).<br>3. Complete owner-only two-way Telegram control plane (`/help`, `/start`, `/status`, `status`, `/questions`, `/pause`, `/resume`, `/repos`, `/new`, `new project:`, `/task`, `<repo>:`, `/agents`, `/provider` with **same-batch in-memory config refresh**, `/rsi`, `Q-NNN` questions, `S-NNN` Suggestion Cards, local-only & private-GitHub project bootstrap).<br>4. Loopback `127.0.0.1` HMAC-SHA256 GitHub webhook server, user-agnostic isolated named `cloudflared` tunnel supervisor, all 6 trigger scanners + `scan_all_repos` + `select_next_work_candidate`, debounced committed-only `LocalWatchers`, event/calendar `Chores`, and macOS `launchd` (`com.platodoom.afk.drain`) schedule.<br>5. Complete progressive-disclosure `platodoom afk tools` (`list`, `search`, `skills`, `read`, `info`, `cli`, `mcp`, `inspect`, `enable`, `disable`, `call`, `session`, `help`) with 3-layer redaction, `<= 2` stateful RAM cap, one-shot stdio/Streamable-HTTP+SSE client, and `< 100` B `0600` Unix-socket MCP session daemon.<br>6. Clean Part 2 extension seams in `platodoom/afk/__init__.py` & `platodoom/afk/cli.py`, minimal CLI dispatch in `platodoom/cli.py`, `RUNTIME_BUNDLE_MANIFEST` parity (`91 -> 134` files), and full live isolated verification in `tests/test_fs026_part1_afk_foundation.py`. | **NEVER** modify `/Users/diesel/Desktop/myCastle`, `~/.rsi/`, `platodoom/repl.py`, `platodoom/session.py`, `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/`, existing `.sandcastle/scan-plan-implement-fs003..025.mts`, or stock `.sandcastle/*.md` files. |
| **DEFERRED — Part 2 (Do NOT Implement Now)** | 9 control-plane LLM runners & 27 bundled prompts (`triage`, `spec`, `spec-reviewer`, `orchestrator`, `exploratory-qa`, `holdout-planner`, `probe-binder`, `satisfaction-judge`, `judge-pairwise`, 18 Sandcastle roles), 18-role Sandcastle inner-loop engine, `QUALITY.md` parser/guard, hidden holdout verification, GUI runtime & Playwright visual evidence capture, Best-of-N satisfaction/pairwise polish loop, full `platodoom afk on/off/drain/run-once/run-spec` daemon orchestration loop, `/afk` REPL/session wiring, and automatic post-turn FS-023 RSI orchestration. | Zero Part 2 prompt `.md` files, zero Part 2 LLM runners, zero `playwright` runtime imports in Part 1. |

### 1.2 First-Principles Architectural Invariants & Anti-Regression Decisions

1. **Zero New Third-Party Dependencies:** `requirements.txt` remains unchanged. 100% of Part 1 uses Python stdlib (`http.server`, `urllib.request`, `socket`, `threading`, `subprocess`, `fcntl`, `hmac`, `hashlib`, `secrets`, `signal`, `difflib`, `json`, `re`, `os`, `pathlib`, `selectors`, `ssl`, `plistlib`) plus existing `PyYAML` (with stdlib fallback via `platodoom.skills.parse_skill_frontmatter_only` and `platodoom.rsi.fs_utils.parse_frontmatter`).
2. **User-Global Home Resolution (Anti-Collapse Rule):** When launched via `bin/platodoom.mjs`, `PLATODOOM_HOME` points to `<cwd>/.platodoom` (`PLATODOOM_HOME_IS_WORKSPACE=1`). Therefore `platodoom/afk/paths.py:resolve_afk_paths(env)` MUST resolve:
   `PLATODOOM_AFK_HOME` > `AFK_HOME` > `platodoom.config.resolve_user_platodoom_home(env) / "afk"`.
   It MUST NEVER call `resolve_platodoom_home(env)` and MUST perform strictly `0` reads/writes against `~/.rsi/` or `/Users/diesel/Desktop/myCastle`.
3. **100% De-Personalization Audit:**
   - Remove `DEFAULT_ZONE_DOMAIN = "platodoom.com"` -> `tunnel.zone_domain` defaults to `None` (required only when configuring a named tunnel).
   - Remove `MOBILE_WORKSTATION_TUNNEL_ID = "1e915170-..."` and `/Users/diesel/desktop/mobile-tunnel` -> replace with general host-process + Cloudflare active-connector + local credential UUID + DNS CNAME isolation checks.
   - Remove `"MyCastle"` branding in Telegram help/status/replies -> `"PlatoDoom AFK Factory"`.
   - Remove `com.mycastle.afk.drain` -> `com.platodoom.afk.drain` invoking `platodoom` / `python3 -m platodoom.cli afk drain`.
   - Remove `myCastle/bin` PATH wiring -> resolve active `platodoom` CLI binary and `sys.executable` directory natively.
   - Default `projects.default_projects_dir` -> `PLATODOOM_AFK_PROJECTS_DIR` or `Path.home() / "platodoom-projects"` (never hardcoded user home paths).
   - Default `providers.default = "platodoom-colab"`, `providers.platodoom_model = "active"`, `providers.failover_policy = "queue"`.
4. **Zero Dead Keys & Live Catalog Fail-Fast Validation:**
   - Eliminate dead legacy `myCastle` keys (`providers.secondary`, `providers.optional_colab_enabled`, `providers.hf_default_model`). Keep only live, wired keys (including optional `providers.colab_endpoint_url: Optional[str]` for explicit endpoint pinning / loopback verification).
   - Validate every PlatoDoom model target (`providers.platodoom_model`, `repos[i].platodoom_model`, `providers.rsi_scorer_model`, `providers.rsi_improver_model`, `providers.control_plane_models[*]`) against `platodoom.catalog.get_merged_model_catalog()` (in-memory, `0` network I/O). Reject unknown aliases AND non-LLM image/diffusion models (`modality == "image"` or `model_type == "diffusion_image"`, e.g. `flux-klein-*`, `z-image-turbo`) fail-fast with `SchemaValidationError` before touching disk.
   - `repos[i].github_slug` is **optional (`None` allowed)** so local-only enrolled repos and Telegram `/new` without `gh` auth work seamlessly.
   - `repos[i].max_pipeline_iterations` is **strictly forbidden** (rejected with an explicit diagnostic directing the operator to global `settings.satisfaction_loop.max_pipeline_iterations`, range `1..3`, default `1`).
5. **Pure-`"agy"` Mode Zero-Colab-Probe Guarantee:**
   - When the effective provider mode across global settings and all non-paused enrolled repos is pure `"agy"`, `collect_live_colab_status_summary()` MUST short-circuit immediately returning `None` with **`0` calls** to `platodoom.swarm.list_active_sessions()`, `platodoom.leases.list_all_endpoint_leases()`, or any HTTP endpoint (`0 ms` Colab probing).
   - When `"platodoom-colab"` or `"hybrid"` is active, `collect_live_colab_status_summary()` runs in-process via `platodoom.swarm.list_active_sessions(probe_live=False, redact_secrets=True)` (`< 5 ms`, `0` subprocesses, `0` Colab boots).
6. **Zero Circular Imports & Minimal Top-Level CLI Surface:**
   - Extract `platodoom/afk/process_groups.py` at Layer 1 so Part 1 (`tunnel.py`, `tools/mcp_client.py`, `tools/mcp_session.py`) and Part 2 (`gui_runtime.py`, daemon) share detached PGID management with zero cross-part imports.
   - Keep `platodoom/repl.py` and `platodoom/session.py` **100% untouched** (zero diff) for Part 2.
   - Restrict `platodoom/cli.py` edits strictly to an 8-line early dispatch (`platodoom afk ...` -> `platodoom.afk.cli.run_afk_cli(raw_argv[1:])`, and `platodoom auth telegram|afk ...` -> `platodoom.afk.onboarding.run_auth_afk_cli(raw_argv[1:])`) plus adding `afk` to the help text — introducing zero `SLICE_A` forbidden symbols (`tests/test_fs015_local_control_plane.py`) while making all Part 1 CLI commands immediately executable end-to-end.
7. **Single-Lock Atomic Persistence & Secret Zero-Leakage:**
   - Every state and config file under `~/.platodoom/afk/` is written atomically via `platodoom.rsi.fs_utils.write_atomic` / `write_atomic_json` (`mode=0o600`, `fsync_dir=True`) inside a single-file two-tier mutex (`threading.RLock` + POSIX `fcntl.flock(LOCK_EX)`). **Never acquire nested cross-process locks** across two state files simultaneously.
   - All error strings, logs, CLI outputs, and Telegram replies pass through `platodoom.security.redact_secrets_strict()`, and critical outbound/disk gates run `platodoom.security.assert_no_unredacted_secrets()` (which raises `SecretRedactionError` without echoing any secret substring).

---

## 2. End-to-End System Architecture, Dataflow & Storage

### 2.1 Storage Layout & Permissions (`0700` Directories, `0600` Files)

```text
~/.platodoom/afk/                               (0700; override via PLATODOOM_AFK_HOME or AFK_HOME)
├── .env                                        (0600; TELEGRAM_BOT_TOKEN, AFK_WEBHOOK_SECRET, optional MCP secrets)
├── settings.json                               (0600; AfkSettings v1 — default provider="platodoom-colab", failover="queue")
├── repos.json                                  (0600; EnrolledReposRegistry v1 — github_slug optional)
├── cloudflared-webhook-creds.json              (0600; optional dedicated named tunnel credentials)
├── cloudflared-webhook.yml                     (0600; loopback ingress -> 127.0.0.1:<local_port> + http_status:404)
├── state/                                      (0700)
│   ├── afk.lock                                (0600; exclusive non-blocking POSIX flock + JSON {pid, pgid, started_at, mode})
│   ├── afk-state.json                          (0600; task_attempts, round_robin_index, cursors, ETags, blob/tree SHAs,
│   │                                                  factory_paused, handled_webhook_deliveries<=1000, chore_runs,
│   │                                                  shipped_judge_turns<=50/repo, active_turn, flake_log<=200)
│   ├── afk-runtime-pids.json                   (0600; PGID ledger for managed cloudflared, MCP sessions, Part 2 preview servers)
│   ├── event-queue.json                        (0600; priority-sorted, canonical-deduped durable EventQueue <= 500 items)
│   ├── human-questions.json                    (0600; Q-NNN records, update_offset, last_poll_at/error, unauthorized_attempts<=50)
│   ├── suggestions.json                        (0600; S-NNN Suggestion Cards + permanent dismissed_fingerprints)
│   ├── cli-version-cache.json                  (0600; stat-keyed (realpath, mtime_ns, size, ino) CLI version cache)
│   └── tools-turn-state.json                   (0600; fallback turn-scoped MCP allowlist & active Unix-socket sessions)
├── runs/<turn_id>/tools-turn-state.json        (0600; per-turn git-excluded MCP state when AFK_RUN_DIR is set)
└── logs/                                       (0700; cloudflared-tunnel.log, launchd-drain.log, afk.log)

~/.platodoom/rsi/state/                         (existing FS-023 store; override via PLATODOOM_RSI_HOME)
└── human-feedback.json                         (0600; NEW additive store written by record_human_feedback_event())
```

### 2.2 End-to-End Runtime Dataflow

```mermaid
flowchart TD
    subgraph Auth["Guided Onboarding & Auth (0600 Vault)"]
        CLIAuth["platodoom auth telegram|afk<br/>platodoom afk setup"] --> Onb["onboarding.py"]
        Onb -->|"getMe + /start auto-capture + test ping"| TG_API["Telegram Bot API<br/>(or Loopback Test Server)"]
        Onb -->|"0600 atomic write"| EnvVault["~/.platodoom/afk/.env"]
        Onb -->|"validated upsert"| Settings["settings.json & repos.json"]
    end

    subgraph Ingress["Event Ingress & Two-Way Control Plane"]
        TG_API -->|"getUpdates poll"| HQ["human_questions.py<br/>(Owner-Only Auth Gate)"]
        HQ -->|"authorized msg"| TGCmd["telegram_commands.py<br/>(9-Tier Intent Parser)"]
        TGCmd -->|"1. mutate SSOT<br/>2. SAME-BATCH in-mem reload<br/>3. advance update_offset"| Settings
        TGCmd -->|"/new, new project:"| Boot["project_bootstrap.py<br/>(git init main + QUALITY.md + spec<br/>+ optional private GH + webhook)"]
        TGCmd -->|"Q-NNN / S-NNN"| Sug["suggestions.py"]
        TGCmd -->|"/rsi note"| RsiFb["platodoom/rsi/state.py<br/>record_human_feedback_event()"]

        CF["Isolated cloudflared Tunnel<br/>(tunnel.py, own PGID)"] -->|"127.0.0.1 HTTP"| WH["webhook_server.py<br/>(HMAC-SHA256 401/403<br/>8-event translator)"]
        Scanners["triggers/index.py<br/>(6 scanners, pool=4,<br/>1 GraphQL batch, 1 state flush)"]
        Watchers["local_watchers.py<br/>(.git/refs committed-only<br/>+ rotation-safe log stat)"]
        Chores["chores.py<br/>(on_pr_merged/push/deploy<br/>+ 60s calendar ticker)"]
    end

    subgraph CoreQueue["Durable State, Queue & Recovery"]
        EQ["event_queue.py<br/>(Priority 10..70, canonical dedupe,<br/>zero-CPU Condition wakeup)"]
        State["state.py<br/>(flock + PID lock + PGID ledger)"]
        SW["sleep_wake.py<br/>(wall vs monotonic drift monitor)"]
    end

    subgraph Tools["Progressive-Disclosure Agent Capability CLI"]
        ToolsCLI["platodoom afk tools"] --> ToolsCore["tools/{search,skills,cli_discovery,<br/>mcp_catalog,mcp_registry,turn_state}"]
        ToolsCore -->|"3-layer redact"| Sec["platodoom/security.py"]
        ToolsCore -->|"one-shot / persistent"| MCP["tools/{mcp_client,mcp_session,<br/>mcp_session_daemon} (0600 Unix sock)"]
    end

    TGCmd --> EQ
    Boot --> EQ
    Sug --> EQ
    WH -->|"commit delivery_id LAST"| EQ
    WH --> RsiFb
    WH --> Chores
    Scanners --> EQ
    Watchers --> Scanners
    Chores --> EQ
    SW -->|"coalesced on_wake"| EQ
    EQ -->|"pop_next() / wait_for_next()"| Part2["Part 2 Plug-In Consumer<br/>(Daemon, Inner Loop & Post-Turn RSI)"]
```

### 2.3 Critical Sequence Guarantees

1. **Same-Batch Telegram Config Refresh (`human_questions.py` -> `telegram_commands.py`):**
   - For every authorized update in `sorted(updates, key=update_id)` inside a single `poll_and_process_telegram_updates()` call:
     1. Route intent and atomically persist any mutation (`/provider`, `/agents`, `/new`, `/task --agents`) to `settings.json` / `repos.json` **first**.
     2. Immediately refresh live hooks (`runtime_hooks.refresh_configs()` / `refresh_settings()` / `refresh_repos()`) AND reload the in-loop `active_settings` and `active_repos` variables from hooks or disk **second** (before the loop advances to the next update in the same batch).
     3. Advance `update_offset = update_id + 1` in `human-questions.json` **last** (crash-safe: an interrupted mutation is retried rather than silently lost).
2. **Webhook Commit-Last Delivery Idempotency (`webhook_server.py`):**
   - Verify path (`404`) -> method (`405`) -> body limit `<= 1 MiB` (`413`) -> presence of `X-Hub-Signature-256` (`401`) -> `hmac.compare_digest` over exact raw body bytes (`403`) -> `ping` (`200`) -> duplicate `X-GitHub-Delivery` check (`200`, `0` re-enqueue) -> JSON parse (`400`) -> translate -> durably enqueue/dispatch actions -> **only then** call `event_queue.mark_delivery_seen(delivery_id)` -> return `202`.
3. **Phase-Coalesced Trigger Scanning (`triggers/index.py`):**
   - Runs 1 batched GitHub GraphQL query (only for non-paused repos with `github_slug != None`) in parallel with a `ThreadPoolExecutor(max_workers=4)` running per-repo `specs/`, `server_log_paths`, GitHub Actions ETag (skipped if `github_slug is None`), `AFK_QUEUE.md`, `GOALS.md` (`active` only), and `exploratory_qa` (`active` + `suggestions_enabled=True` only), followed by optional `live_url_probe_fn` hook, and flushes ALL cursor/ETag/SHA/flake/unblock mutations in **exactly one** atomic `update_afk_state()` call.

---

## 3. Required Integration Edits to Existing Files (7 Files Only)

| # | Existing File | Exact Part 1 Modification | Upstream / Downstream Invariants |
| :--- | :--- | :--- | :--- |
| 1 | [platodoom/security.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/platodoom/security.py) | Append `"*/.platodoom/afk/.env"`, `"*/.platodoom/afk/cloudflared-*"`, `"*/.platodoom/afk/settings.json"` to `DEFAULT_SECRET_PATH_PATTERNS` (L19). Add `"telegram_bot_token"`, `"afk_webhook_secret"`, `"webhook_secret"` to `DISPLAY_SECRET_FIELD_NAMES` (L503). | Prevents agents from reading AFK credentials or leaking them via `sanitize_record_for_display`. Zero behavioral change for existing callers. |
| 2 | [platodoom/rsi/state.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/platodoom/rsi/state.py) | Add `load_human_feedback_events(paths=None)`, `record_human_feedback_event(event, paths=None)`, and `mark_human_feedback_processed(event_ids, run_id, paths=None)` persisting `0600` JSON atomically to `resolved.state_dir / "human-feedback.json"` under `_state_file_mutex(resolved, resolved.state_dir / ".human-feedback.lock")` (deduped by `event_id`, bounded ring `<= 500`). | Zero changes to `RsiPaths` constructor signature; `0` writes to `~/.rsi/`; directly consumed by Telegram `/rsi`, webhook PR feedback, and Part 2 outer-loop RSI hook. |
| 3 | [platodoom/onboarding.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/platodoom/onboarding.py) | In `get_auth_status()` (L164), add non-breaking optional key `"afk"` summarizing local masked AFK readiness (`telegram_configured`, `telegram_token_preview`, `telegram_chat_id_set`, `webhook_tunnel_configured`, `provider_default`, `afk_home`) via zero-network local inspection (`platodoom.afk.onboarding.get_afk_auth_status_summary(env=eff_env)` wrapped in clean fallback if absent). Render compact masked lines in `format_auth_status()` when configured. | Strictly `0` network calls, `0` raw tokens, preserves 100% of existing keys and `needs_onboarding` semantics. |
| 4 | [platodoom/cli.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/platodoom/cli.py) | Minimal 8-line early dispatch at top of `main()` (right after `rsi` at L718): (a) `if raw_argv and raw_argv[0].lower() == "afk": from platodoom.afk.cli import run_afk_cli; return run_afk_cli(raw_argv[1:])`, (b) `if len(raw_argv) >= 2 and raw_argv[0].lower() == "auth" and raw_argv[1].lower() in ("telegram", "afk"): from platodoom.afk.onboarding import run_auth_afk_cli; return run_auth_afk_cli(raw_argv[1:])`. Add `afk` to `positional` help string (L690). | Strictly zero `SLICE_A` forbidden symbols; keeps `< 1 s` cold startup; leaves `platodoom/repl.py` & `platodoom/session.py` 100% untouched for Part 2. |
| 5 | [platodoom/bundle.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/platodoom/bundle.py) | Insert all 43 new `platodoom/afk/...` paths in deterministic alphabetical order into `RUNTIME_BUNDLE_MANIFEST` (91 -> 134 entries). | Every path must exist on disk; `compute_bundle_digest()` covers 100% of Part 1. |
| 6 | [bin/platodoom.mjs](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/bin/platodoom.mjs) | Insert the **exact same 43 paths in exact identical order** into `RUNTIME_BUNDLE_MANIFEST` (91 -> 134 entries). | Byte-exact array equality with `platodoom/bundle.py` across all 6 manifest parity test suites. |
| 7 | [tests/test_fs015_local_control_plane.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261223T044557-426-e61c/tests/test_fs015_local_control_plane.py) | Update L130 `self.assertEqual(len(py_manifest), 91)` -> `self.assertEqual(len(py_manifest), 134)`. | Preserves Slice A audit + exact bundle parity assertion. |

---

## 4. Discrete Modules, Data Structures & Function Contracts (43 New Modules)

### Layer 0 — Paths, Constants & Native Provider/Catalog Status

#### 1. `platodoom/afk/paths.py`
- **Responsibility:** Authoritative AFK home path resolution, `0600` `.env` secret reader/writer, and shared factory constants (18 allowed roles, 8 excluded roles, provider/failover sets, agent/iteration limits). Zero hardcoding of usernames, `myCastle`, `platodoom.com`, or `~/.rsi/`.
- **Reuses:** `platodoom.config.resolve_user_platodoom_home`, `platodoom.rsi.fs_utils.write_atomic`.
- **Constants:**
  - `AFK_ALLOWED_ROLES: Tuple[str, ...]` (18 roles across Stages 1–4: `codebase-mapper`, `api-schema-mapper`, `mcp-provisioner`, `library-installer`, `function-mapper`, `spec-refiner`; `architecture-planner`, `storage-planner`, `stack-planner`, `optimization-planner`, `visual-planner`; `architecture-implementer`, `storage-implementer`, `stack-implementer`, `optimization-implementer`, `visual-implementer`; `visual-tester`, `e2e-validator`).
  - `AFK_STAGE_ROLES: Mapping[int, Tuple[str, ...]]` (stage 1..4 mapping).
  - `AFK_EXCLUDED_ROLES: FrozenSet[str]` (`planning-coordinator`, `implementation-coordinator`, `verification-coordinator`, `branch-merger`, `unit-tester`, `architecture-tester`, `storage-tester`, `stack-tester`).
  - `AFK_MAX_AGENTS_LIMIT = 18`, `AFK_DEFAULT_MAX_PIPELINE_ITERATIONS = 1`, `AFK_MAX_PIPELINE_ITERATIONS_UPPER_BOUND = 3`.
  - `VALID_PROVIDER_MODES = frozenset({"platodoom-colab", "hybrid", "agy"})`, `DEFAULT_PROVIDER_MODE = "platodoom-colab"`.
  - `VALID_FAILOVER_POLICIES = frozenset({"fail-fast", "queue", "fallback-agy"})`, `DEFAULT_FAILOVER_POLICY = "queue"`, `DEFAULT_PLATODOOM_MODEL = "active"`.
  - `VALID_AGY_MODELS: FrozenSet[str]` (verified AGY model IDs: `gemini-4-neon-xhigh`, `gemini-4-neon-high`, `gemini-4-neon-medium`, `gemini-4-neon-low`, `gemini-4-hydrogen-xhigh`, `gemini-4-hydrogen-high`, `gemini-4-hydrogen-medium`, `gemini-4-hydrogen-low`, `gemini-4-carbon-high`, `gemini-4-carbon-medium`, `gemini-4-carbon-low`).
- **Data Structure — `@dataclass(frozen=True) class AfkPaths`:**
  - `afk_home: Path`, `env_file: Path`, `settings_path: Path`, `repos_path: Path`, `state_dir: Path`, `runs_dir: Path`, `logs_dir: Path`, `afk_lock_path: Path`, `afk_state_path: Path`, `afk_runtime_pids_path: Path`, `event_queue_path: Path`, `human_questions_path: Path`, `suggestions_path: Path`, `cli_version_cache_path: Path`, `tools_turn_state_fallback_path: Path`, `cloudflared_cred_path: Path`, `cloudflared_config_path: Path`, `cloudflared_cert_path: Path`, `default_projects_dir: Path`, `gh_bin: str`, `cloudflared_bin: Optional[str]`, `platodoom_user_home: Path`.
- **Functions:**
  - `resolve_afk_paths(env: Optional[Mapping[str, str]] = None) -> AfkPaths`: Precedence `PLATODOOM_AFK_HOME` > `AFK_HOME` > `resolve_user_platodoom_home(env) / "afk"`. Resolves `gh_bin` via `env["GH_BIN"]` / `shutil.which("gh")` / `"gh"` and `cloudflared_bin` via `env["PLATODOOM_CLOUDFLARED_BIN"]` / `shutil.which("cloudflared")`.
  - `ensure_afk_layout(paths: Optional[AfkPaths] = None) -> AfkPaths`: Creates `afk_home`, `state_dir`, `runs_dir`, `logs_dir` with `0o700` permissions.
  - `parse_dotenv_file(env_path: Path) -> Dict[str, str]`: Parses `KEY=VALUE` lines (strips optional surrounding quotes, ignores comments/blanks).
  - `resolve_env_secret(key_name: str, env: Optional[Mapping[str, str]] = None, *, paths: Optional[AfkPaths] = None) -> Dict[str, Optional[str]]`: Checks `env[key_name]` first (`source="env"`), then `<afk_home>/.env` (`source="afk_env_file"`). Returns `{"key": Optional[str], "source": Optional[str]}`. Never logs or prints raw values.
  - `upsert_afk_env_secret(key_name: str, value: str, *, paths: Optional[AfkPaths] = None, env: Optional[Mapping[str, str]] = None) -> Path`: Atomically updates/inserts `key_name` in `<afk_home>/.env` preserving other keys/comments, enforcing `0o600` mode (`write_atomic(..., mode=0o600, fsync_dir=True)`).

#### 2. `platodoom/afk/provider_status.py`
- **Responsibility:** Live catalog LLM alias validation (rejecting non-LLM diffusion models), effective provider/model resolution, vision capability query, and zero-subprocess live Colab session summary (strictly `0 ms` / `0` probes in pure `"agy"` mode).
- **Reuses:** `platodoom.catalog.get_merged_model_catalog`, `platodoom.catalog.is_vision_capable_model`, `platodoom.swarm.list_active_sessions`, `platodoom.leases.list_all_endpoint_leases`.
- **Functions:**
  - `extract_platodoom_alias(raw: Any) -> str`: Strips optional `"platodoom:"` prefix and trims whitespace.
  - `is_valid_platodoom_alias_syntax(raw: Any) -> bool`: Non-empty string matching `^(?:platodoom:)?[A-Za-z0-9][A-Za-z0-9._:@/-]{0,127}$`.
  - `is_valid_multi_provider_model_syntax(raw: Any) -> bool`: Accepts `"active"`, `raw in VALID_AGY_MODELS`, or `platodoom:<valid_alias>` / catalog alias syntax.
  - `is_diffusion_or_non_llm_profile(profile: Mapping[str, Any]) -> bool`: Returns `True` when `profile.get("modality") == "image"` or `str(profile.get("model_type") or "").lower() == "diffusion_image"`.
  - `validate_platodoom_targets_against_catalog(targets: Sequence[Tuple[str, str]], *, config: Optional[Dict[str, Any]] = None) -> List[str]`: Given `(field_path, raw_alias)` pairs, loads `get_merged_model_catalog(config)` once; skips `"active"` and verified AGY IDs when tagged as multi-provider; for any PlatoDoom alias, returns fail-fast error messages if alias is absent from catalog OR `is_diffusion_or_non_llm_profile(profile)` is `True`.
  - `is_model_vision_capable(model_alias: str, *, config: Optional[Dict[str, Any]] = None) -> bool`: Delegates directly to `platodoom.catalog.is_vision_capable_model(extract_platodoom_alias(model_alias), config=config)`.
  - `resolve_effective_provider_config(settings: Mapping[str, Any], repo: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]`: Resolves `{provider_mode, platodoom_model, failover_policy, allow_cold_boot, colab_endpoint_url, provider_source, model_source}` with precedence `repo override > settings.providers > defaults ("platodoom-colab", "active", "queue", True)`.
  - `is_pure_agy_configuration(settings: Mapping[str, Any], repos: Sequence[Mapping[str, Any]] = ()) -> bool`: Returns `True` iff `settings.providers.default == "agy"` AND every non-paused repo has `repo.get("provider") in (None, "agy")`.
  - `collect_live_colab_status_summary(settings: Mapping[str, Any], repos: Sequence[Mapping[str, Any]] = (), *, env: Optional[Mapping[str, str]] = None) -> Optional[Dict[str, Any]]`:
    - **Short-circuit invariant:** If `is_pure_agy_configuration(settings, repos)` is `True`, immediately returns `None` without calling `platodoom.swarm` or `platodoom.leases` (`0` probes, `0 ms`).
    - Otherwise calls `platodoom.swarm.list_active_sessions(probe_live=False, redact_secrets=True)` and `platodoom.leases.list_all_endpoint_leases(env=env)` and returns `{active_session_count, alive_sessions: [{session_slug, model_alias, gpu_tier, vision_capable, status, gpu_role, active_borrower_count}], lease_count, warm_available: bool}` (zero raw bearer tokens, zero subprocesses).

#### 3. `platodoom/afk/config_schema.py`
- **Responsibility:** Strict in-memory & disk validation of `settings.json` (`AfkSettings v1`) and `repos.json` (`EnrolledReposRegistry v1`), effective cap resolution, and cross-process locked atomic upserts.
- **Reuses:** `platodoom.afk.paths`, `platodoom.afk.provider_status`, `platodoom.afk.state.with_cross_process_lock`, `platodoom.rsi.fs_utils.{read_json_safe, write_atomic_json}`.
- **Classes:**
  - `class SchemaValidationError(ValueError)`: Attributes `.errors: List[str]`, `.source_path: Optional[str]`.
  - `class ControlPlaneModelsDict(dict)`: Plain `dict` subclass (serializes cleanly as standard JSON object) with `.explicit_roles: FrozenSet[str]` tracking operator-overridden roles for Part 2 hybrid routing.
- **Exact Wire Schemas (Zero Dead Keys):**
  - `AfkSettings` (`version=1`):
    - `scheduling`: `{max_concurrent_heavy_jobs: int>=1 (1), max_concurrent_stage_agents: int>=1 (3), poll_interval_seconds: Optional[float>0] (None), live_url_probe_interval_seconds: float>0 (900), exploratory_qa_cadence_hours: float>0 (24), exploratory_qa_require_new_commit: bool (True)}`
    - `limits`: `{agy_quota_reserve_percent: float in [0,100) (15), max_attempts_per_task: Optional[int>=1] (None), max_runs_per_repo_per_window: Optional[int>=1] (None), window_hours: Optional[float>0] (None; required when max_runs set), max_log_delta_bytes: int>=65536 (2097152)}`
    - `retention`: `{min_free_disk_gib: float>0 (10), video_retention_days: float>=0 (7), max_video_dir_gib: float>0 (4), cleanup_artifacts_on_pr_merge: bool (True)}`
    - `rsi`: `{failed_run_threshold: int>=1 (3), max_failure_age_days: float>0 (7), trigger_on_human_pr_feedback: bool (True), trigger_on_failed_or_blocked_turn: bool (True), post_turn_score_concurrency: int>=1 (2), improve_dry_run: bool (False)}`
    - `providers`: `{default: "platodoom-colab"|"hybrid"|"agy" ("platodoom-colab"), platodoom_model: "active"|<catalog LLM> ("active"), failover_policy: "fail-fast"|"queue"|"fallback-agy" ("queue"), allow_cold_boot: bool (True), colab_endpoint_url: Optional[http(s) url] (None), rsi_scorer_model: Optional[model] (None), rsi_improver_model: Optional[model] (None), control_plane_models: ControlPlaneModelsDict (9 keys)}`
    - `github`: `{afk_pr_label: str ("afk-managed"), proposal_label: str ("agent-proposal"), approval_label: str ("afk-approved"), blocked_label: str ("blocked-needs-human")}`
    - `telegram`: `{enabled: bool (False), chat_id: Optional[numeric str] (None; required iff enabled), allowed_user_ids: List[numeric str] ([]), poll_timeout_seconds: int 1..50 (25), max_message_chars: int 500..4096 (1500)}`
    - `satisfaction_loop`: `{max_polish_rounds: int 1..5 (3), max_pipeline_iterations: int 1..3 (1), max_agents: Optional[int 1..18] (None), stage_b_timeout_seconds: int 30..180 (180), judge_timeout_seconds: int 30..240 (240), pairwise_timeout_seconds: int 20..90 (90), notify_telegram_on_ship: bool (True)}`
    - `tunnel`: `{tunnel_name: Optional[str] (None), tunnel_id: Optional[str] (None), webhook_hostname: Optional[str] (None), webhook_path: str starting with '/' ("/webhooks/github"), local_port: int 1024..65535 (18790), zone_domain: Optional[domain str] (None)}`
    - `projects`: `{default_projects_dir: abs Path str, default_interface_type: "gui"|"cli" ("gui")}`
    - `suggestions`: `{max_per_change_batch: int 1..10 (3)}`
  - `EnrolledReposRegistry` (`version=1`, `repos: List[EnrolledRepo]`):
    - `EnrolledRepo`: `id` (kebab-case unique), `local_path` (absolute path; verified git dir when `check_paths_exist=True`), `github_slug` (`Optional[owner/repo]`), `mode` (`active|maintenance|paused`), `default_branch`, `afk_branch` (`!= default_branch`), `interface_type` (`gui|cli`), `runtime` (`start_command`, `readiness_url`, `readiness_timeout_seconds`, `port`, `supports_ephemeral_port`, `ephemeral_port_env`, `live_urls`, `test_command`, `verify_commands`, `server_log_paths`, `bootstrap`), `goals_path` (`"GOALS.md"`), `manual_queue_path` (`"AFK_QUEUE.md"`), `specs_dir` (safe relative `"specs"`), `quality_path` (safe relative `"QUALITY.md"`), `max_polish_rounds` (optional `1..5`), `max_agents` (optional `1..18`), `suggestions_enabled` (`bool`, default `False`), `chores` (`List[ChoreDef]`), `provider` (optional `platodoom-colab|hybrid|agy`), `platodoom_model` (optional `"active"` or live catalog LLM alias). **Explicitly forbids `max_pipeline_iterations` on any repo entry.**
- **Functions:**
  - `default_settings_dict(paths: Optional[AfkPaths] = None) -> Dict[str, Any]`
  - `default_repos_dict() -> Dict[str, Any]`
  - `validate_settings_object(raw: Any, file_path: Optional[Path | str] = None, *, validate_catalog: bool = True, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]` -> `{"settings": dict, "warnings": List[str]}`.
  - `load_and_validate_settings(settings_path: Optional[Path | str] = None, *, validate_catalog: bool = True, create_if_missing: bool = False) -> Dict[str, Any]`
  - `validate_repo_entry(raw: Any, idx: int, seen_ids: Set[str], check_paths_exist: bool, errors: List[str], *, validate_catalog: bool = True, config: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]`
  - `load_and_validate_repos(repos_path: Optional[Path | str] = None, *, check_paths_exist: bool = True, validate_catalog: bool = True, create_if_missing: bool = False) -> Dict[str, Any]`
  - `resolve_max_pipeline_iterations_cap(settings: Optional[Mapping[str, Any]] = None) -> int`
  - `resolve_effective_max_agents(repo: Optional[Mapping[str, Any]] = None, settings: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]` -> `{"cap": int, "source": str, "repo_cap": Optional[int], "global_cap": Optional[int], "is_capped": bool}`.
  - Atomic locked upserts (all validate COMPLETE candidate in memory BEFORE writing `0600` atomically):
    - `ensure_default_afk_configs(paths: Optional[AfkPaths] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]`
    - `upsert_settings_providers_config(providers_patch: Mapping[str, Any], settings_path: Optional[Path | str] = None) -> Dict[str, Any]`
    - `upsert_settings_satisfaction_loop_config(patch: Mapping[str, Any], settings_path: Optional[Path | str] = None) -> Dict[str, Any]`
    - `upsert_settings_tunnel_config(tunnel_patch: Mapping[str, Any], settings_path: Optional[Path | str] = None) -> Dict[str, Any]`
    - `upsert_settings_telegram_config(telegram_patch: Mapping[str, Any], settings_path: Optional[Path | str] = None) -> Dict[str, Any]`
    - `append_enrolled_repo(repo_entry: Mapping[str, Any], repos_path: Optional[Path | str] = None, *, check_paths_exist: bool = True) -> Dict[str, Any]`
    - `update_enrolled_repo(repo_id: str, mutator: Callable[[Dict[str, Any]], Optional[Dict[str, Any]]], repos_path: Optional[Path | str] = None, *, check_paths_exist: bool = False) -> Dict[str, Any]`
    - `remove_enrolled_repo(repo_id: str, repos_path: Optional[Path | str] = None) -> Dict[str, Any]`
    - `discover_host_mcp_servers(env: Optional[Mapping[str, str]] = None) -> Set[str]` (lazy import of `tools.mcp_catalog.list_live_host_mcp_server_names`).

---

### Layer 1 — Locking, State, Process Groups, Priority Event Queue & Sleep/Wake

#### 4. `platodoom/afk/state.py`
- **Responsibility:** Cross-process file mutex, exclusive single-instance PID lock with stale-lock recovery, atomic `afk-state.json` mutations, and `afk-runtime-pids.json` PGID ledger.
- **Reuses:** `platodoom.rsi.fs_utils.{write_atomic_json, read_json_safe, ensure_dir_cached}`, `platodoom.leases.is_pid_alive`.
- **Exception:** `class PidLockContentionError(RuntimeError)` (attributes `.holder_pid: Optional[int]`, `.lock_path: Path`, `.holder_meta: Dict[str, Any]`).
- **Functions:**
  - `@contextmanager with_cross_process_lock(target_path: Path | str) -> Iterator[None]`: Per-path `threading.RLock` + sibling `.lock` file `fcntl.flock(LOCK_EX)` (`0600`).
  - `acquire_exclusive_pid_lock(lock_path: Optional[Path | str] = None, *, mode: str = "daemon", metadata: Optional[Mapping[str, Any]] = None) -> PidLockHandle`: Uses `fcntl.flock(LOCK_EX | LOCK_NB)` on `afk.lock` (`0600`). If `BlockingIOError`, reads holder metadata and fails fast with `PidLockContentionError` naming the live holder PID. If lock is acquired and prior contents had a dead PID, logs stale-lock recovery cleanly and writes `{pid, pgid, mode, started_at, ...}`. `PidLockHandle.release()` truncates, unlocks, and closes cleanly (supports context manager).
  - `inspect_pid_lock(lock_path: Optional[Path | str] = None) -> Dict[str, Any]`: Non-destructive read returning `{locked: bool, alive: bool, stale: bool, pid: Optional[int], pgid: Optional[int], mode: Optional[str], started_at: Optional[str]}` (tests non-blocking `flock` probe + `is_pid_alive(pid)`).
  - `compute_failure_fingerprint(stage="verify", error="", failing_output="", changed_files=()) -> str`: Deterministic 16-hex SHA-256 normalizing run IDs, timestamps, `/worktrees/afk/...`, `/.platodoom/afk/runs/...`, PIDs.
  - `load_afk_state(state_path=None) -> Dict[str, Any]` & `update_afk_state(mutator, *, state_path=None, window_hours=None) -> Dict[str, Any]` (with compaction bounds: `flake_log <= 200`, `shipped_judge_turns_by_repo[r] <= 50`, `handled_webhook_deliveries <= 1000`, `handled_deployment_status_ids_by_repo[r] <= 200`).
  - `record_task_attempt(...)`, `unblock_task(...)`, `mark_spec_completed(...)`, `mark_task_skipped(...)`, `record_repo_served(...)`, `record_shipped_judge_turn(...)`, `find_shipped_judge_turn(...)`, `set_factory_paused_state(...)`, `record_webhook_delivery_id(...)`, `consume_interrupted_active_turn(...)`, `record_chore_run(...)`.
  - PGID ledger: `resolve_runtime_owner_pid(explicit_owner_pid=None, env=None) -> int`, `load_runtime_pgids(pids_path=None) -> List[Dict[str, Any]]`, `register_runtime_pgid(entry, *, pids_path=None) -> Dict[str, Any]`, `unregister_runtime_pgid(pgid, *, pids_path=None) -> None`.

#### 5. `platodoom/afk/process_groups.py`
- **Responsibility:** Shared detached POSIX process-group lifecycle and port probe primitives used by Part 1 (`tunnel.py`, `tools/mcp_client.py`, `tools/mcp_session.py`) AND Part 2 (`gui_runtime.py`, daemon) with zero circular dependencies.
- **Reuses:** `platodoom.afk.state.{register_runtime_pgid, unregister_runtime_pgid}`.
- **Data Structure — `@dataclass class ManagedProcessGroup`:** `proc: subprocess.Popen`, `pid: int`, `pgid: int`, `label: str`, `kind: Optional[str]`, `port: Optional[int]`, `repo_id: Optional[str]`, `turn_id: Optional[str]`, `pids_path: Path`.
- **Functions:**
  - `is_process_group_alive(pgid: int) -> bool`: Sends `os.killpg(pgid, 0)`; returns `True` on success or `EPERM`, `False` on `ESRCH`/`ProcessLookupError`.
  - `send_signal_to_group(pgid: int, sig: int) -> bool`: Guardrails strictly refuse `pgid <= 1` or `pgid == os.getpgrp()`; calls `os.killpg(pgid, sig)`.
  - `check_port_availability(port: int, host: str = "127.0.0.1") -> bool`: Attempts non-blocking `socket.bind((host, port))` with immediate close.
  - `spawn_detached_process_group(cmd: Sequence[str], *, cwd=None, env=None, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, label="managed-process", kind=None, port=None, repo_id=None, turn_id=None, server=None, stateful=False, socket_path=None, owner_pid=None, pids_path=None) -> ManagedProcessGroup`: Spawns with `start_new_session=True` (`pgid == proc.pid`) and immediately registers PGID in `afk-runtime-pids.json` (`0600`).
  - `teardown_process_group(handle_or_pgid: Union[ManagedProcessGroup, int], *, grace_sec: float = 5.0, pids_path: Optional[Path | str] = None) -> Dict[str, Any]`: Sends `SIGTERM` to `-pgid`, polls every `50 ms` up to `grace_sec`, escalates to `SIGKILL` to `-pgid` if still alive, reaps `proc.wait(timeout=1.0)` if `ManagedProcessGroup`, unregisters from `afk-runtime-pids.json`, returns `{pgid, terminated, escalated_sigkill, elapsed_ms}`. Never touches any other PGID!

#### 6. `platodoom/afk/event_queue.py`
- **Responsibility:** Durable priority-ordered, canonical-deduped event queue (`event-queue.json`, `0600`, `<= 500` items), `X-GitHub-Delivery` bounded dedupe ring (`<= 1000`), and zero-CPU `threading.Condition` wakeup for Part 2's daemon loop.
- **Reuses:** `platodoom.afk.state.{with_cross_process_lock, load_afk_state, record_webhook_delivery_id}`, `platodoom.rsi.fs_utils.{read_json_safe, write_atomic_json}`.
- **Constants:** `EVENT_PRIORITIES` (`catch_up_sync: 10`, `webhook_sync: 10`, `sleep_requeue: 15`, `verify_pr_comment: 15`, `human_unblocked: 20`, `telegram_task: 20`, `live_error: 30`, `pr_feedback: 35`, `rsi_review: 35`, `human_spec: 40`, `github_issue: 40`, `approved_suggestion: 40`, `manual_queue: 50`, `suggestion_scan: 60`, `goal_milestone: 70`, `custom_chore_execute: 70`, `propose_chore: 70`, `exploratory_qa: 70`).
- **Functions & Class:**
  - `priority_for_work_signal(signal, afk_state=None) -> int`
  - `canonical_event_key(event) -> str`
  - `summarize_event_queue_store(raw) -> Dict[str, Any]` (`{depth, by_kind, items}`)
  - `class EventQueue`:
    - `__init__(self, *, queue_path=None, state_path=None, logger=None)`
    - `enqueue(self, raw_event: Mapping[str, Any]) -> Dict[str, Any]` (`{enqueued, deduplicated, item}`; upgrades priority to `min(existing, new)` on dedupe; wakes waiters via `notify_wake()`).
    - `requeue_front(self, raw_event: Mapping[str, Any]) -> Dict[str, Any]` (priority `<= 15`).
    - `pop_next(self, *, paused=False, repos=(), afk_state=None, target_repo_id=None) -> Optional[Dict[str, Any]]` (drops paused/unknown repo items, drops `passed`/`skipped`/`ignored`, defers `blocked-needs-human` without spinning).
    - `wait_for_next(self, *, stop_event: threading.Event, is_paused=lambda: False, get_context=lambda: {}, poll_fallback_sec: Optional[float] = None) -> Optional[Dict[str, Any]]` (0% CPU `Condition.wait()`).
    - `notify_wake(self) -> None`, `is_duplicate_delivery(self, delivery_id: str) -> bool`, `mark_delivery_seen(self, delivery_id: str) -> None`, `get_summary(self) -> Dict[str, Any]`, `ack(self, event_id: str) -> bool`.

#### 7. `platodoom/afk/sleep_wake.py`
- **Responsibility:** Interruption error taxonomy (`SleepInterruptedError`, `ShutdownInterruptedError`) and lightweight wall-clock (`time.time()`) vs. monotonic (`time.monotonic()`) drift detector for laptop lid-close/sleep recovery.
- **Classes & Functions:**
  - `SleepInterruptedError(RuntimeError)`, `ShutdownInterruptedError(RuntimeError)`
  - `is_sleep_interruption_error`, `is_shutdown_interruption_error`, `is_operational_interruption_error`, `get_operational_interruption_error`, `throw_if_operational_interruption`.
  - `class SleepWakeMonitor`:
    - `__init__(self, *, check_interval_sec=5.0, wake_gap_threshold_sec=20.0, drift_threshold_sec=15.0, on_wake=None, logger=None, wall_fn=time.time, mono_fn=time.monotonic)`
    - `start()`, `stop()` (wakes `stop_event` and joins daemon thread cleanly), `trigger_manual_wake_for_test(gap_sec=60.0)`, `get_stats() -> {wake_count, last_wake_at, recovering}` (coalesces overlapping wake callbacks via lock).

---

### Layer 2 — AFK Git/GitHub Helpers & Complete Two-Way Telegram Control Plane

#### 8. `platodoom/afk/git_gh.py`
- **Responsibility:** AFK-specific GitHub GraphQL/REST/repo/webhook operations and committed-only git object/ref inspection (reusing `platodoom.rsi.git_gh.exec_cmd`).
- **Functions:**
  - `parse_gh_auth_status(output: str) -> Dict[str, Any]` -> `{authenticated, username, scopes: List[str], has_repo_scope: bool, has_admin_hook_scope: bool}`.
  - `check_gh_auth_detailed(gh_bin=None, *, timeout_sec=10.0) -> Dict[str, Any]` (`ok, username, scopes, has_repo_scope, has_admin_hook_scope, detail`).
  - `run_graphql_batch_query(query: str, variables: Mapping[str, Any], *, gh_bin=None, timeout_sec=15.0) -> Dict[str, Any]`.
  - `fetch_github_rest_with_etag(endpoint: str, *, etag: Optional[str] = None, gh_bin=None, timeout_sec=15.0) -> Dict[str, Any]` (`{status, not_modified, etag, data}`).
  - Issue & label ops: `list_issues`, `ensure_repo_label`, `create_issue`, `comment_issue`, `edit_issue_labels`, `close_issue`.
  - Actions & Pages ops: `list_failed_workflow_runs`, `get_failed_run_log`, `get_repo_pages_config`.
  - Repo & webhook ops: `check_github_repo_exists`, `create_private_github_repo`, `list_repo_webhooks`, `create_repo_webhook`, `update_repo_webhook`, `delete_repo_webhook`, `list_authenticated_github_repos`.
  - Committed-only git inspection: `git_get_blob_sha(repo_path, ref, rel_path)`, `git_show_file_at_ref(repo_path, ref, rel_path)`, `git_list_tree_at_ref(repo_path, ref, tree_path="")`, `git_resolve_ref_sha(repo_path, ref)`, `git_is_ancestor(repo_path, ancestor_ref, descendant_ref)`, `resolve_committed_default_ref(repo)`, `resolve_committed_scan_ref(repo)`.

#### 9. `platodoom/afk/telegram.py`
- **Responsibility:** Pure stdlib HTTPS/HTTP Telegram Bot API client (`urllib.request`), strict owner-only auth check, deterministic `<= 4096` message chunking, and token-redacted error taxonomy.
- **Reuses:** `platodoom.afk.paths.resolve_env_secret`, `platodoom.security.redact_secrets_strict`.
- **Constants & Exceptions:** `TELEGRAM_HARD_MAX_CHARS = 4096`, `TELEGRAM_BOT_COMMANDS` (help, status, repos, new, task, agents, provider, pause, resume, rsi, questions), `TelegramAuthError`, `TelegramDeliveryError`.
- **Functions:**
  - `resolve_telegram_credentials(settings, env=None, *, paths=None) -> Dict[str, Any]`: Honors `PLATODOOM_AFK_TELEGRAM_API_BASE_URL` > `AFK_TELEGRAM_API_BASE_URL` > `"https://api.telegram.org"` for real loopback testing.
  - `split_telegram_message(text: str, max_chars: int = 4000) -> List[str]`: Safe paragraph/line/space boundary split with `[i/N]\n` multi-chunk prefix strictly `<= 4096`.
  - `format_question_telegram_message(question: Mapping[str, Any], *, max_message_chars: int = 1500) -> str`.
  - `call_telegram_api(token, method, payload=None, *, api_base_url=..., timeout_sec=4.5, max_attempts=3, retry_base_sec=0.4, max_retry_wait_sec=15.0, stop_event=None) -> Any`: HTTP `401/403` -> immediate `TelegramAuthError` (`0` retries); HTTP `429` -> bounded retry honoring `parameters.retry_after`; HTTP `5xx`/network -> bounded exponential backoff; scrubs every error via `redact_secrets_strict`.
  - `verify_telegram_bot(token, *, api_base_url=...) -> Dict[str, Any]` (`getMe`).
  - `send_telegram_message(token, chat_id, text, *, reply_to_message_id=None, api_base_url=..., max_chars=4000, stop_event=None) -> Dict[str, Any]` (`{first_message_id, message_ids, chunk_count}`).
  - `fetch_telegram_updates(token, *, offset=None, timeout_seconds=0, api_base_url=..., stop_event=None) -> List[Dict[str, Any]]`.
  - `is_authorized_telegram_message(message, telegram_config) -> Dict[str, Any]`: Strictly rejects bots, missing chat ID, non-owner `chat_id`, or `user_id` outside `allowed_user_ids` (when configured) -> `{authorized: bool, reason: Optional[str], chat_id, user_id}`.
  - `set_telegram_bot_commands(token, *, api_base_url=...) -> bool`.

#### 10. `platodoom/afk/suggestions.py`
- **Responsibility:** Proactive `S-NNN` Suggestion Cards store (`suggestions.json`, `0600`), zero-LLM diff TODO/FIXME/HACK scanner, dual-channel (GitHub + Telegram) publishing with transactional rollback if BOTH fail, permanent `dismissed_fingerprints` memory, 4-tier inbound matching, and approve/dismiss co-sync.
- **Functions:**
  - `compute_suggestion_fingerprint(repo_id, kind="todo-marker", file_path=None, summary="") -> str` (16-hex SHA-256 normalizing line numbers & timestamps).
  - `load_suggestions_store(suggestions_path=None)`, `update_suggestions_store(mutator, *, suggestions_path=None)`, `get_open_suggestions(store_or_path=None)`.
  - `scan_diff_for_todo_suggestions(repo, *, before_sha=None, after_sha, max_findings=3) -> List[Dict[str, Any]]` (inspects `+` added lines only, ignores vendor/lockfiles/`QUALITY.md`).
  - `publish_suggestion_card(repo, candidate, settings, *, logger=None, suggestions_path=None, env=None) -> Dict[str, Any]` (gracefully handles `github_slug is None` by publishing Telegram-only; rolls back reservation if BOTH channels fail).
  - `run_change_batch_suggestion_scan(repo, *, before_sha=None, after_sha, settings, logger=None, suggestions_path=None, env=None) -> Dict[str, Any]` (caps `<= settings.suggestions.max_per_change_batch`).
  - `match_inbound_reply_to_suggestion(message, open_suggestions, all_suggestions=None) -> Dict[str, Any]` (4-tier: native reply -> explicit `S-NNN` -> single-open -> ambiguity guard).
  - `approve_suggestion(suggestion_id, *, resolved_via="telegram", note="", repos=(), settings=None, event_queue=None, queue_path=None, state_path=None, suggestions_path=None, logger=None, env=None) -> Dict[str, Any]` (enqueues canonical `gh-issue:<repo>:#<N>` or `suggestion:<repo>:<id>`).
  - `dismiss_suggestion(suggestion_id, *, resolved_via="telegram", note="", repos=(), settings=None, suggestions_path=None, logger=None, env=None) -> Dict[str, Any]` (records permanent `dismissed_fingerprints[fp]` + opposite-channel co-sync).
  - `mark_suggestion_shipped(...)`, `reconcile_closed_proposal_issues(...)`.

#### 11. `platodoom/afk/project_bootstrap.py`
- **Responsibility:** Transactional phone-driven project creation (`/new`, `new project:`) creating a local `main`-branch git repo with embedded `STARTER_QUALITY_MD`, `specs/001-initial-build.md`, `.gitignore`, atomic `repos.json` enrollment, optional private GitHub repo + webhook registration, and v1 `EventQueue` handoff.
- **Constants & Exception:** `STARTER_QUALITY_MD: str` (self-contained, user-agnostic starter quality contract), `ProjectBootstrapError(RuntimeError)` (`.code`, `.details`).
- **Functions:**
  - `derive_repo_slug(description: str, explicit_name: Optional[str] = None) -> str` (kebab-case `<= 36` chars).
  - `infer_interface_type(description: str, default_type: str = "gui") -> str` (`"gui"` | `"cli"`).
  - `build_initial_spec_markdown(slug: str, description: str, created_at_iso: Optional[str] = None) -> str`.
  - `create_and_bootstrap_project_from_telegram(*, description, explicit_name=None, max_agents=None, settings, repos=(), gh_user=None, allow_local_only_fallback=True, tunnel_config=None, webhook_secret=None, event_queue=None, local_watchers=None, on_repo_enrolled=None, on_webhook_synced=None, logger=None, repos_path=None, state_path=None, queue_path=None, env=None) -> Dict[str, Any]`:
    - **Progressive Degradation (FS-026 §3.3.1 & §5.1):** Checks `check_gh_auth_detailed()` (unless `gh_user` provided). If authenticated: checks remote collision, creates **private** GitHub repo, pushes `main`, registers webhook (if `tunnel_config.webhook_hostname` + `webhook_secret` present). If `gh` is NOT authenticated (and `allow_local_only_fallback=True`): proceeds cleanly in local-only mode (`github_slug=None`, `github_url=None`, `webhook_status="skipped_no_github"`), explicitly surfacing this in the returned summary & Telegram reply!
    - **Transactional Rollback:** On any failure prior to atomic `repos.json` enrollment, deletes the partially created local directory so zero broken entries or orphan folders remain.

#### 12. `platodoom/afk/telegram_commands.py`
- **Responsibility:** Complete 9-tier owner Telegram intent parser and command router, including `TelegramRuntimeHooks` protocol for Part 2 daemon integration and standalone disk-backed fallback.
- **Protocol — `class TelegramRuntimeHooks` (dataclass / TypedDict with all optional callbacks):**
  `get_repos`, `get_settings`, `refresh_configs`, `refresh_repos`, `refresh_settings`, `get_daemon_status`, `get_quota_summary`, `get_tunnel_config`, `get_webhook_secret`, `is_paused`, `get_active_turn`, `on_pause_changed`, `on_resume`, `on_rsi_requested`, `on_question_unblocked`, `on_webhook_synced`, `event_queue`, `local_watchers`.
- **Functions:**
  - `find_closest_repo_ids(candidate, repos, max_results=3) -> List[str]` (deterministic Levenshtein + substring ranker).
  - `find_enrolled_repo_by_ref(ref, repos) -> Optional[Dict[str, Any]]`.
  - `format_telegram_help_reply(repos=()) -> str` (dynamic examples from actual enrolled repos; `"PlatoDoom AFK Factory — How to Use Telegram"`).
  - `format_telegram_repos_reply(enrolled_repos=(), github_repos=(), query="", page_size=15, settings=None) -> str` (pagination `/repos 2`, `/repos all`, keyword search).
  - `format_telegram_agents_reply(repos=(), settings=None, target_repo=None, global_only=False) -> str`.
  - `format_telegram_provider_reply(settings, repos=(), *, live_colab_summary=None) -> str` (shows global + per-repo modes, models, failover, and live warm Colab status ONLY when non-pure-`"agy"`).
  - `parse_provider_command_args(raw_args: str) -> Dict[str, Any]` (`status`, `set_mode`, `set_model`, `set_failover`, `set_cold_boot`, `set_repo_mode`, `set_repo_model`, `provider_invalid`).
  - `parse_owner_telegram_intent(message, repos=(), open_questions=(), all_questions=(), open_suggestions=(), all_suggestions=()) -> Dict[str, Any]` (strict 9-tier precedence: 1. native reply S-NNN -> 2. native reply Q-NNN -> 3. `/help`/`/start`/`/repos`/`/agents`/`/provider`/`status`/`/pause`/`/resume`/`/rsi` -> 4. `new project`/`/new` -> 5. explicit `S-NNN` -> 6. explicit `Q-NNN` -> 7. `/task`/`<repo>:` with optional `--agents <1..18|off>` -> 8. bare `approve`/`dismiss` -> 9. fallback `question_reply`).
  - `route_authorized_telegram_message(*, message, update_id, settings, repos, advance_offset, reply_safe, question_helpers, runtime_hooks=None, logger=None, questions_path=None, suggestions_path=None, state_path=None, repos_path=None, settings_path=None, queue_path=None, rsi_paths=None, env=None) -> Dict[str, Any]`:
    - Mutates SSOT (`upsert_settings_providers_config`, `upsert_settings_satisfaction_loop_config`, `update_enrolled_repo`, `set_factory_paused_state`, `record_human_feedback_event`, `create_and_bootstrap_project_from_telegram`, `event_queue.enqueue`), invokes `runtime_hooks.refresh_configs()` / `refresh_settings()` / `refresh_repos()`, and commits `advance_offset(update_id + 1)` **after** durable mutation. Returns `{handled_as, config_updated, provider_change, agents_cap_change, created_project, enqueued_task, suggestion_action, ...}`.

#### 13. `platodoom/afk/human_questions.py`
- **Responsibility:** `Q-NNN` question lifecycle store (`human-questions.json`, `0600`), unified 5-site escalation dispatcher with fingerprint dedupe, 4-tier inbound reply matching, Telegram status formatter, and poll batch processor with **same-batch in-memory config refresh**.
- **Functions:**
  - `compute_question_fingerprint(repo_id, signal_id, question_text) -> str`
  - `load_human_questions_store(questions_path=None)`, `update_human_questions_store(mutator, *, questions_path=None)`, `get_open_human_questions(store_or_path=None)`, `resolve_open_questions_for_signal(signal_id, *, status="resolved_externally", reason=None, questions_path=None)`.
  - `escalate_task_to_human(*, repo, signal, settings, source_stage="unknown", title=None, question_text, options=(), spec_path=None, spec_content_hash=None, issue_number=None, pr_number=None, github_url=None, run_dir=None, logger=None, questions_path=None, env=None) -> Dict[str, Any]` (dedupes open already-sent `Q-NNN` by fingerprint; records locally even when Telegram disabled).
  - `match_inbound_reply_to_question(message, open_questions, all_questions=None) -> Dict[str, Any]` (4 tiers: native reply -> explicit `Q-NNN` -> single open -> ambiguity guard when `>= 2` open).
  - `parse_telegram_control_action(text: str) -> Dict[str, Any]` (`empty` | `status` | `skip` | `answer`).
  - `format_telegram_status_reply(questions_store, afk_state, *, suggestions_store=None, repos=(), settings=None, runtime_hooks=None, env=None) -> str`: Displays On/Off/Paused state, effective provider/model + live Colab summary (zero probes in `"agy"` mode), enrolled repos, queue depth, open `Q-NNN` & `S-NNN`.
  - `enqueue_unblocked_question_signal(question, *, human_answer, event_queue=None, queue_path=None, state_path=None, logger=None) -> Dict[str, Any]`.
  - `poll_and_process_telegram_updates(*, settings, repos=(), logger=None, timeout_seconds=0, stop_event=None, runtime_hooks=None, questions_path=None, suggestions_path=None, state_path=None, repos_path=None, settings_path=None, queue_path=None, rsi_paths=None, env=None) -> Dict[str, Any]`:
    - Enforces `is_authorized_telegram_message()` (logs unauthorized attempts up to 50 ring, sends `0` replies, mutates `0` factory state).
    - After ANY `provider_updated`, `agents_updated`, `new_project`, or `config_updated` mutation inside the batch, **immediately reloads BOTH `active_settings` and `active_repos`** before processing the next update in `sorted_updates`.

---

### Layer 3 — Webhook Server, Isolated Tunnel, Watchers, Triggers, Chores & Schedule

#### 14. `platodoom/afk/webhook_server.py`
- **Responsibility:** Loopback-only (`127.0.0.1`) HTTP GitHub webhook server with constant-time HMAC-SHA256 verification, 8-event canonical payload translator, and idempotent per-repo GitHub webhook synchronization.
- **Constants:** `MANAGED_WEBHOOK_EVENTS` (`deployment_status`, `issue_comment`, `issues`, `pull_request`, `pull_request_review`, `pull_request_review_comment`, `push`, `workflow_run`), `MAX_WEBHOOK_BODY_BYTES = 1_048_576`.
- **Functions & Class:**
  - `compute_webhook_signature(raw_body: bytes | str, secret: str) -> str` (`sha256=<64 hex>`).
  - `verify_webhook_signature(raw_body: bytes | str, signature_header: Optional[str], secret: str) -> Dict[str, Any]` (`{valid, reason}` using `hmac.compare_digest`).
  - `compute_secret_fingerprint(secret: str) -> str` (16-hex SHA-256 non-reversible fingerprint for rotation detection).
  - `translate_github_webhook_payload(*, event_name, delivery_id, payload, repos, settings=None, afk_state=None, now_iso=None) -> Dict[str, Any]`: Maps all 8 events into `{repo, ignored_reason, queue_events, suggestion_actions, chore_triggers, rsi_events, unblock_actions, pr_lifecycle_events}` using exact canonical IDs shared with `triggers/github_scanner.py` & `triggers/live_error_scanner.py`.
  - `class WebhookServer`:
    - `__init__(self, *, host="127.0.0.1", port=18790, webhook_path="/webhooks/github", secret_provider, get_repos, get_settings, get_afk_state, event_queue, on_translated=None, state_path=None, rsi_paths=None, logger=None)`
    - Enforces `host in ("127.0.0.1", "localhost", "::1")` (refuses `0.0.0.0` binding!).
    - `start() -> int` (returns actual bound port, supporting ephemeral `port=0` in tests), `stop(timeout_sec=5.0) -> None`, `get_stats() -> Dict[str, Any]`.
  - `sync_single_repo_webhook(...)` & `sync_repo_webhooks(...)` (bounded `ThreadPoolExecutor(max_workers=4)`, skips paused repos and local-only repos where `github_slug is None`; when `zone_domain` is `None`, matches strictly exact `webhook_url`).

#### 15. `platodoom/afk/tunnel.py`
- **Responsibility:** User-agnostic dedicated named `cloudflared` tunnel provisioning, strict host/DNS isolation checks, `0600` ingress config generation, supervised reconnect, and PGID-scoped stop (`<= 15 s`, zero interference with unrelated tunnels).
- **Exceptions & Constants:** `DEFAULT_WEBHOOK_PATH = "/webhooks/github"`, `DEFAULT_WEBHOOK_LOCAL_PORT = 18790`, `FORBIDDEN_TUNNEL_NAMES` (generic predictable words only: `afk`, `webhook`, `tunnel`, `default`, `prod`, `dev`, `api`, `hook`, `bot`, `rsi`, etc.), `TunnelError`, `TunnelIsolationError`.
- **Functions & Class:**
  - `generate_opaque_tunnel_name() -> str` (`t-<20 hex>`, 80 bits CSPRNG).
  - `generate_opaque_webhook_hostname(zone_domain: str) -> str` (19 base36 chars from 96 CSPRNG bits under user-configured `zone_domain`; raises `TunnelError` if `zone_domain` is empty/missing).
  - `validate_tunnel_identifiers(*, tunnel_name=None, webhook_hostname=None, zone_domain, require_name=True, require_hostname=True) -> Dict[str, Any]` (rejects predictable prefixes and `< 64`-bit tunnel names / `< 80`-bit hostname labels).
  - `list_cloudflared_tunnels(*, cert_path=None, cloudflared_bin=None, timeout_sec=15.0) -> List[Dict[str, Any]]`.
  - `verify_tunnel_isolation(*, tunnel_name=None, tunnel_id=None, webhook_hostname=None, cert_path=None, cred_path=None, pids_path=None, tunnels_list=None, cloudflared_bin=None) -> Dict[str, Any]`: Checks (1) unmanaged external `cloudflared` processes in `ps` matching `tunnel_id`/`tunnel_name`, (2) active Cloudflare connectors without matching local `cred_path` `TunnelID`, and (3) DNS CNAME pointing to a different tunnel UUID.
  - `ensure_dedicated_tunnel_provisioned(...)`, `ensure_tunnel_dns_route(...)`, `write_cloudflared_ingress_config(*, tunnel_id, cred_path, webhook_hostname, webhook_path, local_port, config_path) -> Path` (`0600`, routes strictly `webhook_hostname + webhook_path` -> `http://127.0.0.1:<local_port>` + catch-all `http_status:404`).
  - `class TunnelSupervisor`:
    - Manages a single dedicated `cloudflared` process via `process_groups.spawn_detached_process_group(..., kind="cloudflared-tunnel")`, probes local `/ready` metrics endpoint, performs bounded exponential backoff reconnect, exposes `start()`, `verify_or_reconnect()`, `get_status()`, and `stop(grace_sec=5.0)` calling `teardown_process_group()` strictly on its own PGID (leaving unrelated tunnels 100% untouched). Cleanly reports `status="unconfigured"` if `tunnel.zone_domain` / `tunnel.webhook_hostname` is `None`.

#### 16. `platodoom/afk/local_watchers.py`
- **Responsibility:** Pure stdlib, debounced (`1.5 s` default), macOS/Linux-safe local filesystem watchers for non-paused enrolled repos: (1) committed-only `.git` refs (ignoring `.lock`, `afk-turn/`, `agent/`, `repo.afk_branch` and confirming `resolve_committed_scan_ref(repo)` SHA changed — so uncommitted working-tree edits to `specs/` NEVER trigger), and (2) rotation-safe stat monitoring of `runtime.server_log_paths`.
- **Class `LocalWatchers`:**
  - `__init__(self, *, repos=(), debounce_sec=1.5, poll_interval_sec=0.25, on_git_ref_change=None, on_server_log_change=None, logger=None)`
  - `resolve_git_dirs(repo_local_path: Path | str) -> Optional[Tuple[Path, Path]]` (supports normal `.git/` dirs and worktree `.git` gitdir + `commondir` files).
  - `start() -> None`, `sync_repos(next_repos) -> Dict[str, int]`, `get_status() -> Dict[str, Any]`, `close() -> None` (cancels all pending `threading.Timer`s and joins watcher thread cleanly with `0` lingering threads).

#### 17. `platodoom/afk/chores.py`
- **Responsibility:** Event-driven (`on_pr_merged`, `on_push`, `on_deploy_failed`) and calendar-scheduled (`daily` / weekday `HH:MM`) custom chore evaluators, 60 s calendar ticker, `propose_only` strict JSON output validator, and Part 2 injectable runner hook.
- **Functions & Class:**
  - `evaluate_event_chores_for_repo(*, repo, event_type, event_key, commit_sha=None, metadata=None, afk_state=None, event_queue=None, logger=None, state_path=None) -> Dict[str, List[str]]`
  - `evaluate_due_calendar_chores(*, repos, afk_state=None, now_dt=None, event_queue=None, logger=None, state_path=None) -> Dict[str, List[Dict[str, Any]]]`
  - `class ChoreCalendarTicker`: Background `threading.Thread` waiting on `stop_event.wait(interval_sec)` (`< 1 ms` when idle/paused or 0 enabled schedule chores); `start()`, `tick_now(now_dt=None)`, `stop()`.
  - `PROPOSE_CHORE_JSON_SCHEMA: Dict[str, Any]` & `validate_propose_chore_output(candidate: Any) -> Dict[str, Any]` (raises `SchemaValidationError` on unknown keys, `> 5` findings, or invalid types).
  - `run_propose_only_chore_turn(*, repo, chore, event_meta=None, worktree_path, run_dir, turn_id, settings, structured_llm_runner, worktree_integrity_guard=None, logger=None, stop_event=None, suggestions_path=None, env=None) -> Dict[str, Any]` (Part 2 plugs in its read-only LLM runner & worktree integrity guard cleanly; publishes up to `max_per_change_batch` `S-NNN` Suggestion Cards).

#### 18. `platodoom/afk/schedule.py`
- **Responsibility:** Optional OS-native nightly drain schedule manager (`launchd` on macOS with label `com.platodoom.afk.drain`; explicit non-macOS status & cron guidance on Linux/other platforms).
- **Constants & Functions:**
  - `LAUNCHD_LABEL = "com.platodoom.afk.drain"`
  - `get_launchd_plist_path(home_dir=None) -> Path` (`~/Library/LaunchAgents/com.platodoom.afk.drain.plist`)
  - `parse_schedule_time(raw: str) -> Tuple[int, int]` (validates `HH:MM` 00:00..23:59)
  - `build_launchd_drain_plist(*, hour, minute, repo_id=None, python_bin=None, paths=None, log_path=None, env_path=None) -> str` (uses `plistlib.dumps`, invokes `[python_bin, "-m", "platodoom.cli", "afk", "drain", ...]`, sets `WorkingDirectory = str(paths.afk_home)` and `PLATODOOM_AFK_HOME`, `RunAtLoad = False`).
  - `get_launchd_drain_schedule_status(*, plist_path=None, paths=None) -> Dict[str, Any]`
  - `set_launchd_drain_schedule(*, time_str, repo_id=None, plist_path=None, paths=None, skip_launchctl=False) -> Dict[str, Any]`
  - `remove_launchd_drain_schedule(*, plist_path=None, skip_launchctl=False) -> Dict[str, Any]`

#### 19–26. `platodoom/afk/triggers/` (8 Modules: All 6 Trigger Scanners + Unified Orchestrator + Package Init)
- **`platodoom/afk/triggers/__init__.py`:** Exports all 6 scanners, `scan_all_repos`, `select_next_work_candidate`, and `AFK_BOT_COMMENT_MARKER`.
- **`platodoom/afk/triggers/github_scanner.py`:**
  - `AFK_BOT_COMMENT_MARKER = "<!-- AFK_FACTORY_BOT -->"`, `is_afk_automated_comment`, `is_approval_comment`, `is_rsi_trigger_comment`.
  - `build_batch_github_graphql_query(eligible_repos) -> Tuple[str, Dict[str, str]]` (typed variables, zero string interpolation; filters strictly to repos with `github_slug != None`).
  - `scan_github_triggers_batch(repos, settings, state, *, now_iso=None, timeout_sec=15.0, gh_bin=None) -> Dict[str, Any]`: Batches all `active`+`maintenance` repos with `github_slug` into ONE `gh api graphql` call (`0` API calls for paused or local-only repos). Emits canonical `gh-issue:<repo>:#<N>`, `pr-feedback:<repo>:#<N>:<id>`, `pr_lifecycle_events`, `human_feedback_events`, and `blocked_auto_unblocked`.
- **`platodoom/afk/triggers/specs_scanner.py`:**
  - `normalize_specs_dir(specs_dir="specs") -> str` (rejects absolute paths / `..`), `is_ignored_spec_filename(name) -> bool` (ignores non-`.md`, leading `_`, `draft*`), `parse_spec_metadata(markdown, fallback_name) -> Dict[str, Any]` (frontmatter + first-30-lines draft checks via `parse_frontmatter`), `resolve_specs_base_ref(repo)`, `scan_specs_trigger(repo, state, *, now_iso=None) -> Dict[str, Any]` (tree-SHA-cached committed-only head-of-line queue; skips completed/skipped exact content hashes).
- **`platodoom/afk/triggers/goals_scanner.py`:**
  - `parse_goals_markdown(markdown) -> List[Dict[str, Any]]`, `scan_goals_trigger(repo, state, *, now_iso=None) -> Dict[str, Any]` (`active` repos only; blob-SHA-cached committed `GOALS.md`).
- **`platodoom/afk/triggers/manual_queue_scanner.py`:**
  - `parse_manual_queue_markdown(markdown) -> List[Dict[str, Any]]`, `scan_manual_queue_trigger(repo, state, *, now_iso=None) -> Dict[str, Any]` (`active`+`maintenance`; blob-SHA-cached committed `AFK_QUEUE.md`).
- **`platodoom/afk/triggers/live_error_scanner.py`:**
  - `normalize_error_fingerprint(text) -> str` (16-hex SHA-256).
  - `scan_mac_server_logs(repo, settings, state, *, now_iso=None) -> Dict[str, Any]`: Rotation-safe `(ino, byte_offset)` tailing in `64 KiB` chunks capped at `max_log_delta_bytes` (`2 MiB` default), deduplicated stack-trace clusters (`<= 5` signals/file).
  - `scan_github_actions_failures(repo, state, *, now_ms=None, evidence_dir=None, gh_bin=None) -> Dict[str, Any]`: Skips local-only repos (`github_slug is None`); uses ETag `304` + 6h Pages cache.
  - `scan_live_urls_with_shared_browser(repos, state, settings, *, now_ms=None, force_probe_repo_ids=(), live_url_probe_fn=None) -> Dict[str, Any]`: Cadence-gated (`live_url_probe_interval_seconds`); delegates browser probing to Part 2's injected `live_url_probe_fn` (when `None`, cleanly returns `{signals: [], probed_repo_timestamps: {}, flake_records: [], unconfigured: True}` with zero crash).
- **`platodoom/afk/triggers/exploratory_qa_scheduler.py`:**
  - `has_bootstrapped_project_in_git(repo, head_ref, state) -> bool`, `scan_exploratory_qa_trigger(repo, settings, state, *, now_ms=None) -> List[Dict[str, Any]]` (`active` + `suggestions_enabled=True` only; cadence + HEAD SHA change gated).
- **`platodoom/afk/triggers/index.py`:**
  - `scan_all_repos(repos, settings, state, *, logger=None, now_ms=None, skip_live_urls=False, include_proactive_qa=True, proactivity_allowed=True, live_url_probe_fn=None, persist_state=True, state_path=None, questions_path=None, paths=None) -> Dict[str, Any]`:
    - Supports `proactivity_allowed: bool` (quota/resource-safe proactivity deferral: when `False`, cleanly defers `goals`, `exploratory_qa`, and `propose_chore` triggers while continuing reactive P1 scans!).
    - Runs GraphQL batch + `ThreadPoolExecutor(max_workers=4)` per-repo pool in parallel, flushes ONE atomic `update_afk_state()`, resolves externally unblocked `Q-NNN` questions, deduplicates `signal_id`, and enforces per-repo rate window (`max_runs_per_repo_per_window` / `window_hours`).
  - `select_next_work_candidate(signals, repos, state, *, proactivity_allowed=True) -> Dict[str, Any]`: Pure deterministic selector returning `{candidate, skipped_blocked, p1_count, p2_count}` (P1 reactive + `human_unblocked` subrank 0, tie-broken by least-recently-served repo; P2 proactive round-robin starting at `round_robin_index` for `active` repos only when P1 is empty and `proactivity_allowed=True`).

---

### Layer 4 — Progressive-Disclosure `platodoom afk tools` (14 Modules)

#### 27–40. `platodoom/afk/tools/` (14 Modules)
- **`platodoom/afk/tools/__init__.py`:** Exports `run_tools_cli`, `TOOLS_SUBCOMMANDS`, `build_agent_child_env`, `append_tool_discovery_hint`, `merge_effective_allowed_mcp_servers`, `teardown_turn_sessions`, `redact_text`, `inspect_credential_status`.
- **`platodoom/afk/tools/format.py`:**
  - `DEFAULT_TEXT_MAX_ITEMS = 20`, `DEFAULT_TEXT_MAX_CHARS = 1500`.
  - `build_json_envelope(command, items=None, *, data=None, total=None, truncated=False, warnings=(), meta=None) -> Dict[str, Any]`.
  - `format_list_output(items, format_line_fn, *, max_items=20, max_chars=1500, show_all=False, header=None, empty_message="(none)") -> str`.
  - `suggest_closest_names(query: str, candidates: Sequence[str], max_results: int = 3) -> List[str]`.
  - `get_tools_help_text(subcommand: Optional[str] = None) -> str` (all examples use `platodoom afk tools ...`).
- **`platodoom/afk/tools/redact.py`:**
  - **Layer 1 (Structured):** `redact_argv(argv)`, `redact_env_map(env_map)`, `redact_headers_map(headers)`, `redact_mcp_server_config(cfg)` (masks sensitive env keys, auth headers, CLI secret flags like `--token`/`--api-key`/`--password`).
  - **Layer 2 & 3 (Text & Canary):** `redact_text(text) -> str` delegating directly to `platodoom.security.redact_secrets_strict(text)[0]`, plus `assert_clean_output(text, label="tools_output")` calling `platodoom.security.assert_no_unredacted_secrets()`.
  - **Presence-Only Credential Gate:** `inspect_credential_status(raw_cfg, *, env=None, paths=None) -> Dict[str, Any]` inspects `${VAR}` placeholders in `env`/`args`/`headers` against `env` and `<afk_home>/.env` strictly returning `{status: "ok"|"missing_credentials", required_vars, present_vars, missing_vars}` (**never reads or returns any secret value!**).
- **`platodoom/afk/tools/env_wiring.py`:**
  - `AFK_TOOLS_HINT_MARKER = "platodoom afk tools --help"`, `AFK_TOOLS_PROMPT_HINT` (`<= 60` tokens).
  - `resolve_canonical_factory_bin(env=None) -> List[str]` (resolves `platodoom` executable dir + `Path(sys.executable).parent`; zero `myCastle` references).
  - `build_agent_child_env(*, base_env=None, worktree_root=None, run_dir=None, turn_id=None, turn_state_path=None, owner_pid=None, prepend_paths=()) -> Dict[str, Any]`: Strips `TELEGRAM_BOT_*`, `*_WEBHOOK_SECRET`, `CLOUDFLARED_*`, `TUNNEL_CRED_*`, `PLATODOOM_SERVING_TOKEN`, `SANDCASTLE_VLLM_API_KEY`, `COLAB_SERVING_TOKEN`; prepends factory bin & Python dir to deduplicated `PATH`; injects `AFK_WORKTREE_ROOT`, `AFK_RUN_DIR`, `AFK_TURN_ID`, `AFK_TURN_STATE_PATH`, `AFK_TURN_OWNER_PID`.
  - `append_tool_discovery_hint(prompt: str) -> str`.
- **`platodoom/afk/tools/skills.py`:**
  - Multi-scope progressive-disclosure skill discovery reusing `platodoom.skills.parse_skill_frontmatter_only`, `platodoom.skills.find_skill_primary_file`, and `platodoom.config.resolve_skills_root_dir`.
  - Scope precedence: `project` (`.platodoom/skills`, `.agents/skills`, `.claude/skills`, `skills`) > `user` (`resolve_skills_root_dir(env)` = `~/.platodoom/skills/`) > optional `builtin` (`PLATODOOM_AFK_BUILTIN_SKILLS_DIR`, hidden by default unless `--include-builtin` or `--scope builtin|all`). Strictly `0` hard dependency on `~/.gemini/`.
  - `discover_skills(*, cwd=None, scope="default", include_builtin=False, env=None) -> List[Dict[str, Any]]` (frontmatter-only scan, tracks `.overrides`), `read_skill(name, *, cwd=None, scope="all", include_builtin=True, env=None) -> Dict[str, Any]` (redacted body + `SKILL.md` path + siblings).
- **`platodoom/afk/tools/cli_discovery.py`:**
  - Zero-subprocess default `PATH` executable scan + repo-local script discovery (`package.json` scripts, `Makefile` targets, `pyproject.toml` scripts, `scripts/` executables).
  - Stat-keyed (`(realpath, mtime_ns, size, ino)`) version cache persisted atomically (`0600`) in `<afk_home>/state/cli-version-cache.json` (`inspect_cli_tool` runs `--version`/`--help` with `<= 3 s` timeout only on explicit `inspect`).
  - `discover_cli_tools(*, cwd=None, include_scripts=True, env=None) -> List[Dict[str, Any]]`, `inspect_cli_tool(name, *, cwd=None, env=None, paths=None) -> Dict[str, Any]`.
- **`platodoom/afk/tools/mcp_catalog.py`:**
  - Reuses `platodoom.discovery.discover_workspace_capabilities(cwd, include_global=True)` + user `<user_home>/mcp.json` + optional `~/.gemini/config/mcp_config.json` (only if present on host) + cached schema directories.
  - `STATEFUL_MCP_SERVERS: FrozenSet[str]` (`playwright`, `chrome-devtools`, `puppeteer`, `browserbase`, `blender`, `blender-mcp`, `google-colab`).
  - `classify_mcp_tier(server_name, raw_cfg=None) -> str` (`"stateful_ram_heavy"` | `"stateless"`), `detect_mcp_transport(raw_cfg) -> str` (`"stdio"` | `"http"` | `"unknown"`), `read_raw_host_mcp_configs(*, cwd=None, env=None) -> Dict[str, Dict[str, Any]]`, `list_live_host_mcp_server_names(*, cwd=None, env=None) -> List[str]`, `list_mcp_catalog(*, cwd=None, env=None, paths=None) -> List[Dict[str, Any]]`, `inspect_mcp_server(name, *, tool_name=None, probe_live=False, cwd=None, env=None, paths=None) -> Dict[str, Any]` (2-level redacted inspect: Level 1 server summary + tool names, Level 2 single tool full JSON input schema).
- **`platodoom/afk/tools/mcp_registry.py`:**
  - Bounded Official MCP Registry HTTP search client (`query` `>= 3` chars, timeout `<= 3.0 s`, response body strictly capped `<= 256 KiB`, `PLATODOOM_AFK_MCP_REGISTRY_URL` overrideable for loopback testing).
  - `search_remote_mcp_registry(query: str, *, limit=10, timeout_sec=3.0, base_url=None) -> Dict[str, Any]`.
- **`platodoom/afk/tools/turn_state.py`:**
  - Git-excluded per-turn state (`AFK_TURN_STATE_PATH` -> `AFK_RUN_DIR/tools-turn-state.json` -> `SANDCASTLE_RUN_ID` -> `<afk_home>/state/tools-turn-state.json`, `0600`).
  - `MAX_STATEFUL_SERVERS_PER_TURN = 2`, `class StatefulCapExceededError(RuntimeError)` (`.code = "STATEFUL_CAP_EXCEEDED"`, `.active_stateful`, `.remediation`).
  - `resolve_turn_state_path`, `read_turn_state`, `enable_mcp_in_turn_state`, `disable_mcp_in_turn_state`, `reserve_session_slot_in_turn_state` (atomic `flock` reservation checking live sessions + enabled stateful servers + live stateful PGIDs in `afk-runtime-pids.json` <= 2), `upsert_session_in_turn_state`, `remove_session_from_turn_state`, `merge_effective_allowed_mcp_servers(static_allowed, turn_state) -> List[str]` (Part 2 Sandcastle allowlist hook).
- **`platodoom/afk/tools/mcp_client.py`:**
  - Reuses `platodoom.mcp_bridge._validate_mcp_http_url` for SSRF protection and `platodoom.afk.process_groups.{spawn_detached_process_group, teardown_process_group}` for one-shot stdio execution.
  - `call_stdio_mcp_oneshot(raw_cfg, method, params=None, *, timeout_sec=15.0, env=None, pids_path=None) -> Dict[str, Any]` (performs JSON-RPC 2.0 `initialize` -> `notifications/initialized` -> target method, then unconditionally tears down detached PGID!).
  - `call_http_mcp_oneshot(raw_cfg, method, params=None, *, timeout_sec=15.0, env=None) -> Dict[str, Any]` (supports Streamable HTTP JSON AND `text/event-stream` SSE with `Mcp-Session-Id` header propagation and early-cancel as soon as matching response `id` arrives).
  - `probe_and_call_mcp(server_name, tool_name, arguments, *, cwd=None, timeout_sec=15.0, env=None, paths=None) -> Dict[str, Any]` (enforces presence-only credential gate, reuses live turn session if running, else one-shot call, redacts response text via `redact_text`).
- **`platodoom/afk/tools/mcp_session_daemon.py`:**
  - Executable standalone worker (`python3 -m platodoom.afk.tools.mcp_session_daemon`):
    1. Reads single JSON bootstrap line from **stdin** (`socket_path`, `server_name`, `command`, `args`, `env`, `idle_timeout_ms`, `owner_pid`) so secrets NEVER appear in `argv`/`ps`.
    2. Sets `os.umask(0o077)`, removes stale socket if present, binds `socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)`, enforces `os.chmod(socket_path, 0o600)`.
    3. Launches stdio MCP child in daemon's own session/process group, executes JSON-RPC `initialize` + `notifications/initialized`, writes `{"ready": true, "pid": ..., "pgid": ..., "socket_path": ...}` to stdout and flushes.
    4. Runs threaded Unix-socket newline-JSON RPC server (`ping`, `list_tools`, `call_tool`, `shutdown`) + watchdog thread checking `idle_timeout_ms` and `is_pid_alive(owner_pid)` every `1.0 s`. On shutdown/SIGTERM/idle/owner-exit, terminates child, unlinks socket, and exits `0`.
- **`platodoom/afk/tools/mcp_session.py`:**
  - `MAX_SUN_PATH_BYTES = 100`.
  - `allocate_session_socket_path(server_name, *, run_dir=None, turn_id=None, tmp_dir=None) -> str` (3-tier cascade guaranteeing UTF-8 byte length `< 100`).
  - `resolve_session_owner_pid(*, owner_pid=None, env=None) -> Optional[int]`.
  - `start_mcp_session(server_name, *, cwd=None, idle_timeout_ms=120_000, timeout_sec=15.0, turn_state_path=None, pids_path=None, env=None, paths=None) -> Dict[str, Any]` (enforces credential gate + atomic `<= 2` stateful slot reservation, spawns `python3 -m platodoom.afk.tools.mcp_session_daemon` via `spawn_detached_process_group`, writes bootstrap JSON to stdin, waits for `ready` line, updates `turn_state`).
  - `call_mcp_session(server_name, tool_name, arguments, *, timeout_sec=15.0, turn_state_path=None, env=None) -> Dict[str, Any]`.
  - `stop_mcp_session(server_name, *, turn_state_path=None, pids_path=None, env=None) -> Dict[str, Any]` (sends `shutdown` RPC -> `teardown_process_group` -> unlinks socket -> removes from `turn_state`).
  - `get_mcp_sessions_status(*, turn_state_path=None, env=None) -> Dict[str, Any]`.
  - `teardown_turn_sessions(turn_id=None, *, turn_state_path=None, pids_path=None, env=None) -> Dict[str, Any]` (Part 2 turn cleanup hook: stops all active sessions & stateful session PGIDs for `turn_id` leaving `0` stray PIDs and `0` stale sockets).
- **`platodoom/afk/tools/search.py`:**
  - Concurrent (`ThreadPoolExecutor`) cross-catalog ranked search with strict resource-tier tie-breaking: `cli / project_script (tier 1) < skill (tier 2) < stateless MCP (tier 3) < stateful MCP (tier 4) < remote MCP registry (tier 5, only when --remote)`.
  - `search_capabilities(query, *, cwd=None, include_builtin=False, include_remote=False, limit=20, env=None, paths=None) -> Dict[str, Any]`.
- **`platodoom/afk/tools/cli.py`:**
  - `TOOLS_SUBCOMMANDS = ("help", "list", "search", "skills", "read", "info", "cli", "mcp", "inspect", "enable", "disable", "call", "session")`.
  - `run_tools_cli(argv=None, *, stdout=None, stderr=None, cwd=None, env=None) -> int`: Dual output contract (compact text `<= 20` items / `<= 1500` chars vs full `--json` envelope), deterministic "Did you mean" suggestions on unknown names, exit codes `0` (ok), `1` (runtime/auth/cap error), `2` (usage error).

---

### Layer 5 — Guided Onboarding, CLI Router & Public Part 2 Facade

#### 41. `platodoom/afk/onboarding.py`
- **Responsibility:** Guided, skippable, revisitable authentication & setup wizard for Telegram, GitHub (`gh`), optional named Cloudflare tunnel + high-entropy HMAC secret, provider/model policy, and repository enrollment.
- **Reuses:** `platodoom.onboarding.mask_secret_preview`, `platodoom.afk.paths`, `platodoom.afk.config_schema`, `platodoom.afk.telegram`, `platodoom.afk.git_gh`, `platodoom.afk.tunnel`, `platodoom.afk.provider_status`.
- **Functions:**
  - `get_afk_auth_status_summary(*, env=None, paths=None) -> Dict[str, Any]`: Strictly zero-network, zero-raw-secret local status used by `platodoom/onboarding.py:get_auth_status()`, `afk status`, and `afk telegram status`.
  - `setup_telegram_auth(*, token=None, chat_id=None, auto_capture=False, capture_timeout_sec=30.0, api_base_url=None, send_confirmation=True, non_interactive=False, input_fn=None, output_fn=None, env=None, paths=None) -> Dict[str, Any]`:
    1. Prompts securely via `getpass` (or accepts `--token`).
    2. Validates token live via `verify_telegram_bot()` (`getMe`).
    3. Resolves owner `chat_id`: uses explicit `chat_id` if given, OR when `auto_capture=True` / interactive user presses Enter, polls `fetch_telegram_updates()` cleanly in a bounded loop waiting for the owner's `/start` (or verification message), extracts `chat.id` + `from.id`, and advances `update_offset` past the captured message in `human-questions.json`!
    4. Sends live confirmation message to bound owner chat ID.
    5. Atomically persists `TELEGRAM_BOT_TOKEN` to `<afk_home>/.env` (`0600`) and updates `settings.json` (`0600`) with `telegram.enabled = True`, `chat_id`, and `allowed_user_ids`. Never echoes raw token!
  - `check_github_onboarding_status(*, gh_bin=None) -> Dict[str, Any]` (reports `authenticated`, `username`, `repo` scope, optional `admin:repo_hook` scope, actionable remediation).
  - `setup_webhook_tunnel_config(*, zone_domain=None, local_port=18790, webhook_path="/webhooks/github", generate_secret=True, skip=False, env=None, paths=None) -> Dict[str, Any]`: Stores user-chosen `zone_domain`, opaque `tunnel_name` + `webhook_hostname`, and generates 256-bit `AFK_WEBHOOK_SECRET` (`secrets.token_hex(32)`) into `<afk_home>/.env` (`0600`); cleanly skips when `skip=True` leaving Telegram+local-watchers mode fully operational.
  - `run_interactive_afk_setup(*, env=None, paths=None, input_fn=None, output_fn=None) -> Dict[str, Any]` (5 skippable steps: Telegram -> GitHub -> Optional Tunnel -> Provider/Model Policy -> Repo Enrollment).
  - `run_auth_afk_cli(argv: Sequence[str], *, env=None) -> int`: Handles `platodoom auth telegram [...]` and `platodoom auth afk [...]`.

#### 42. `platodoom/afk/cli.py`
- **Responsibility:** Native `platodoom afk <subcommand>` CLI router owning all Part 1 subcommands + clean registration seam for Part 2 daemon/inner-loop subcommands (`on`/`start`, `off`/`stop`, `drain`, `run-once`, `run-spec`, upgraded `status`/`preflight`).
- **Extension Registry:**
  - `register_subcommand_handler(name: str, handler: Callable[..., int]) -> None`
  - `get_registered_subcommand_handlers() -> Dict[str, Callable[..., int]]`
- **Part 1 Subcommands Implemented Directly:**
  - `setup` -> guided skippable onboarding (`onboarding.run_interactive_afk_setup`)
  - `telegram <setup|status|test|poll>` -> `--token`, `--chat-id`, `--auto-capture`, `--capture-timeout`, `--api-base-url`, `--non-interactive`, `--wait`, `--timeout`, `--json`
  - `provider [show|status|set <mode>|model <active|alias>|failover <policy>|cold-boot <on|off>|repo <id> <mode|off>|repo-model <id> <alias|off>] [--json]`
  - `repos [list|add|pause|resume|remove] [...] [--json]`
  - `schedule <status|set HH:MM [--repo <id>]|remove> [--json]`
  - `tools <...>` -> delegates directly to `platodoom.afk.tools.cli.run_tools_cli`
  - `status [--json]` -> `< 1.0 s`, `0` LLM calls, `0` Colab boots, `0` Colab probes in `"agy"` mode (reports PID lock liveness, paused flag, effective provider/model, live warm Colab summary if Colab/hybrid, webhook/tunnel configured state, enrolled repos, queue depth, open `Q-NNN` & `S-NNN`, schedule status, masked credentials).
  - `preflight [--json]` -> read-only, `0` LLM calls, `0` Colab boots (checks config schema validity, `0600` perms on `.env`/`settings.json`/`repos.json`, `gh` auth & scopes, Telegram reachability if enabled, `cloudflared` availability & isolation if tunnel configured, disk headroom, active provider readiness).
  - `help` / `--help`
- **Entrypoint:** `run_afk_cli(argv=None, *, active_session=None, output_fn=None, env=None) -> int` (and `if __name__ == "__main__": raise SystemExit(run_afk_cli())`).

#### 43. `platodoom/afk/__init__.py`
- **Responsibility:** Stable public Part 1 package facade exporting clean typed APIs for Part 2 zero-rewrite integration (paths, schemas, state, PID locks, process groups, EventQueue, sleep/wake, provider status, Telegram client + commands + `TelegramRuntimeHooks`, human questions, suggestions, project bootstrap, webhook server, tunnel supervisor, local watchers, triggers, chores, schedule, onboarding, tools CLI & turn-state hooks, and CLI subcommand registration).

---

## 5. Clean Part 2 Extension Seams (Zero-Rewrite Contract)

Part 2 plugs directly into Part 1 with **zero edits to Part 1 modules** via 8 stable seams:

| Seam | Part 1 Export | How Part 2 Plugs In |
| :--- | :--- | :--- |
| 1. Daemon Queue & Lock | `EventQueue`, `acquire_exclusive_pid_lock`, `consume_interrupted_active_turn`, `SleepWakeMonitor` | Part 2's `daemon.py` acquires `afk.lock`, starts `WebhookServer`, `TunnelSupervisor`, `LocalWatchers`, `ChoreCalendarTicker`, Telegram long-poll thread, and blocks on `queue.wait_for_next()` with `0%` idle CPU. |
| 2. Telegram Live Hooks | `TelegramRuntimeHooks` passed to `poll_and_process_telegram_updates()` | Part 2 wires live `get_repos`, `get_settings`, `refresh_configs`, `get_active_turn`, `on_pause_changed`, `on_rsi_requested`, `event_queue`, `local_watchers` without changing any Telegram command logic. |
| 3. Human Escalation & Suggestions | `escalate_task_to_human()`, `resolve_open_questions_for_signal()`, `publish_suggestion_card()`, `run_change_batch_suggestion_scan()` | Part 2's 5 escalation sites (`spec-reviewer`, `triage`, `orchestrator`, cycle-block, rebase-conflict) and `exploratory-qa` call these directly. |
| 4. Propose-Only Chores | `chores.run_propose_only_chore_turn(..., structured_llm_runner=..., worktree_integrity_guard=...)` | Part 2 passes its read-only control-plane LLM runner and worktree integrity snapshot/assert context manager. |
| 5. Live-URL Browser Probe | `triggers.index.scan_all_repos(..., live_url_probe_fn=...)` | Part 2 injects its Playwright browser + flake quarantine probe without Part 1 importing Playwright. |
| 6. Process Groups & Tool Turn State | `process_groups.{spawn_detached_process_group, teardown_process_group, check_port_availability}`, `tools.turn_state.merge_effective_allowed_mcp_servers`, `tools.mcp_session.teardown_turn_sessions`, `tools.env_wiring.{build_agent_child_env, append_tool_discovery_hint}` | Part 2's GUI preview server, Playwright runtime, and 18-role Sandcastle stages share the exact same PGID ledger, env sanitizer, dynamic MCP allowlist merger, and turn teardown. |
| 7. Provider & Vision Routing | `provider_status.{resolve_effective_provider_config, collect_live_colab_status_summary, is_model_vision_capable, validate_platodoom_targets_against_catalog}` | Part 2 routes text vs. vision roles (`visual-tester`, `visual-implementer`, GUI judge) against live catalog capability with zero shadow catalogs. |
| 8. CLI & Post-Turn RSI | `afk.cli.register_subcommand_handler(name, fn)` & `platodoom.rsi.state.{load_human_feedback_events, record_human_feedback_event, mark_human_feedback_processed}` | Part 2 registers `on/start`, `off/stop`, `drain`, `run-once`, `run-spec`, upgraded `status`/`preflight`, wires `/afk` into `session.py`/`repl.py`, and consumes recorded human feedback in its automatic post-turn FS-023 RSI hook. |

---

## 6. Module Dependency Graph & Execution DAG

### 6.1 Acyclic Module Dependency Graph (Verified Zero Circular Imports)

```mermaid
flowchart BT
    subgraph Existing["Existing platodoom-cli Reused Modules"]
        Cfg["platodoom/config.py"]
        Sec["platodoom/security.py"]
        Cat["platodoom/catalog.py"]
        Swarm["platodoom/swarm.py + leases.py"]
        Disc["platodoom/skills.py + discovery.py + mcp_bridge.py"]
        RsiBase["platodoom/rsi/{fs_utils,git_gh,state}.py"]
        OnbBase["platodoom/onboarding.py"]
    end

    subgraph W1["Wave 1: Core Foundation (Parallelizable)"]
        Paths["afk/paths.py"]
        Prov["afk/provider_status.py"]
        State["afk/state.py"]
        SW["afk/sleep_wake.py"]
        GitGh["afk/git_gh.py"]
    end

    subgraph W2["Wave 2: Schema, Process Groups, Queue & Base Redact/Format (Parallelizable)"]
        PG["afk/process_groups.py"]
        Schema["afk/config_schema.py"]
        EQ["afk/event_queue.py"]
        TRedact["afk/tools/redact.py"]
        TFormat["afk/tools/format.py"]
        TEnv["afk/tools/env_wiring.py"]
    end

    subgraph W3["Wave 3: Comms, Tunnel, Watchers, Triggers & Tools Catalog (Parallelizable)"]
        TG["afk/telegram.py"]
        Tunnel["afk/tunnel.py"]
        Watch["afk/local_watchers.py"]
        Sched["afk/schedule.py"]
        TrigSub["afk/triggers/{github,specs,goals,manual_queue,live_error,exploratory_qa}.py"]
        ToolsCat["afk/tools/{skills,cli_discovery,mcp_catalog,mcp_registry,turn_state}.py"]
    end

    subgraph W4["Wave 4: Higher-Level Control Plane, Webhook, Chores & MCP Execution (Parallelizable)"]
        Sug["afk/suggestions.py"]
        WH["afk/webhook_server.py"]
        Boot["afk/project_bootstrap.py"]
        Chores["afk/chores.py"]
        TClient["afk/tools/{mcp_client,mcp_session_daemon,mcp_session,search}.py"]
    end

    subgraph W5["Wave 5: Command Routing, Triggers Index & Tools CLI (Sequential/Bounded)"]
        TGCmd["afk/telegram_commands.py"]
        HQ["afk/human_questions.py"]
        TrigIdx["afk/triggers/{index,__init__}.py"]
        TCli["afk/tools/{cli,__init__}.py"]
    end

    subgraph W6["Wave 6: Onboarding, AFK CLI, Existing File Wiring & Bundle Parity (Sequential)"]
        AfkOnb["afk/onboarding.py"]
        AfkCli["afk/cli.py + afk/__init__.py"]
        Wiring["Existing edits: security.py, rsi/state.py, onboarding.py, cli.py, bundle.py, bin/platodoom.mjs, test_fs015"]
    end

    Paths --> Cfg & RsiBase
    Prov --> Paths & Cat & Swarm
    State --> Paths & RsiBase & Swarm
    GitGh --> Paths & RsiBase
    PG --> State
    Schema --> Paths & Prov & State & RsiBase
    EQ --> State & RsiBase
    TRedact --> Paths & Sec
    TEnv --> Paths

    TG --> Paths & TRedact & Sec
    Tunnel --> Paths & Schema & PG & State & GitGh
    Watch --> GitGh
    Sched --> Paths & TEnv
    TrigSub --> GitGh & RsiBase
    ToolsCat --> Paths & State & Disc & TRedact & TFormat

    Sug --> State & EQ & TG & GitGh & TrigSub
    WH --> EQ & State & GitGh & TRedact & TrigSub & RsiBase
    Boot --> Schema & EQ & State & GitGh & WH
    Chores --> Schema & EQ & State & Sug & SW & TEnv
    TClient --> PG & State & ToolsCat & TRedact & TFormat & Disc

    TGCmd --> Paths & Prov & Schema & State & EQ & Sug & Boot & GitGh & RsiBase & TRedact
    HQ --> Schema & State & EQ & TG & TGCmd & GitGh & TRedact
    TrigIdx --> State & HQ & TrigSub
    TCli --> ToolsCat & TClient & TFormat & TRedact

    AfkOnb --> OnbBase & Paths & Schema & Prov & TG & HQ & GitGh & Tunnel
    AfkCli --> AfkOnb & Prov & Schema & State & EQ & TG & HQ & Sug & Tunnel & Sched & TCli & TrigIdx & WH & Watch & Chores
    Wiring --> AfkCli & AfkOnb
```

### 6.2 Implementation Build DAG (Sequential Wave Order for `architecture-implementer`)

Because Stage 3 runs a single implementer (`architecture-implementer`), execute strictly in topological wave order so every module is import-verified as it lands, while batching independent file writes within each wave in parallel tool calls:

| Wave | Execution Mode | Modules / Files | Verification Gate |
| :--- | :--- | :--- | :--- |
| **Wave 0 (Existing Prep)** | Parallel batch | `platodoom/security.py`, `platodoom/rsi/state.py` | Existing `tests/test_rsi_pipeline_and_cli.py` stays green |
| **Wave 1 (L0–L1 Core)** | Parallel batch (5 files) | `afk/paths.py`, `afk/provider_status.py`, `afk/state.py`, `afk/sleep_wake.py`, `afk/git_gh.py` | Clean import + pure-`"agy"` 0-probe sanity check |
| **Wave 2 (L1–L2 Primitives)** | Parallel batch (6 files) | `afk/process_groups.py`, `afk/config_schema.py`, `afk/event_queue.py`, `afk/tools/redact.py`, `afk/tools/format.py`, `afk/tools/env_wiring.py` | Schema validation rejects diffusion models & `repos.max_pipeline_iterations` |
| **Wave 3 (Leaf Subsystems)** | Parallel batch (15 files) | `afk/telegram.py`, `afk/tunnel.py`, `afk/local_watchers.py`, `afk/schedule.py`, 6 trigger scanners (`afk/triggers/{github,specs,goals,manual_queue,live_error,exploratory_qa}_scanner.py` / `scheduler.py`), 5 tools catalog files (`afk/tools/{skills,cli_discovery,mcp_catalog,mcp_registry,turn_state}.py`) | Clean import across all leaf modules (`0` circular imports) |
| **Wave 4 (Mid-Tier Engines)** | Parallel batch (8 files) | `afk/suggestions.py`, `afk/webhook_server.py`, `afk/project_bootstrap.py`, `afk/chores.py`, `afk/tools/mcp_client.py`, `afk/tools/mcp_session_daemon.py`, `afk/tools/mcp_session.py`, `afk/tools/search.py` | Clean import + loopback webhook HMAC check |
| **Wave 5 (Control-Plane & CLI)** | Sequential pair (`TGCmd` -> `HQ`) + parallel (`TrigIdx`, `TCli`) (6 files) | `afk/telegram_commands.py`, `afk/human_questions.py`, `afk/triggers/index.py`, `afk/triggers/__init__.py`, `afk/tools/cli.py`, `afk/tools/__init__.py` | Same-batch Telegram `/provider` -> `/status` check |
| **Wave 6 (Facade, Wiring & Bundle)** | Sequential (3 new + 5 edits) | `afk/onboarding.py`, `afk/cli.py`, `afk/__init__.py`; then edits to `platodoom/onboarding.py`, `platodoom/cli.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `tests/test_fs015_local_control_plane.py` | `RUNTIME_BUNDLE_MANIFEST` == 134 identical entries in `.py` & `.mjs` |
| **Wave 7 (Live Runtime Verification)** | Sequential | Write & run `tests/test_fs026_part1_afk_foundation.py` + run `tests/test_fs015_local_control_plane.py` + `tests/test_rsi_pipeline_and_cli.py` + manifest parity tests | 100% green, `< 1.0 s` status latency, `0` stray processes/sockets, `0` writes to `~/.rsi/` or `myCastle` |

### 6.3 Runtime Concurrency vs. Serialization DAG

| Runtime Path | Parallel Execution Paths | Strictly Sequential / Serialized Critical Sections |
| :--- | :--- | :--- |
| **Trigger Scan Cycle (`scan_all_repos`)** | 1 batched GitHub GraphQL call runs **in parallel** with a `max_workers=4` pool scanning per-repo `specs/`, `server_log_paths`, Actions ETag, `AFK_QUEUE.md`, `GOALS.md`, and `exploratory_qa`. | Single coalesced `update_afk_state()` atomic write at cycle end; live-URL probe runs sequentially after pool; single-file `flock` never nested. |
| **Telegram Poll Batch (`poll_and_process_telegram_updates`)** | Outbound Telegram long-poll runs concurrently with webhook HTTP server & local watchers in Part 2 daemon. | Updates inside a batch process strictly sequentially in ascending `update_id` order: `SSOT atomic upsert -> immediate in-memory active_settings/active_repos refresh -> commit update_offset`. |
| **Webhook HTTP Server (`WebhookServer`)** | `ThreadingHTTPServer` accepts concurrent GitHub deliveries (each HMAC-verified in `< 1 ms`). | `event_queue.enqueue()` & `mark_delivery_seen()` serialize cleanly via per-file `RLock + flock`; `mark_delivery_seen` commits strictly AFTER durable enqueue. |
| **Progressive-Disclosure Search (`tools/search.py`)** | `ThreadPoolExecutor` queries local CLI, skills, local MCP catalog, and (when `--remote`) remote MCP registry concurrently. | Stateful MCP activation (`reserve_session_slot_in_turn_state`) serializes under `tools-turn-state.json` `flock` to enforce the `<= 2` RAM cap atomically. |

### 6.4 Authoritative 43-File `RUNTIME_BUNDLE_MANIFEST` Additions (Exact Alphabetical Order)

Insert directly after `"platodoom/__init__.py"` in BOTH `platodoom/bundle.py` and `bin/platodoom.mjs` (`91 + 43 = 134` entries):
1. `platodoom/afk/__init__.py`
2. `platodoom/afk/chores.py`
3. `platodoom/afk/cli.py`
4. `platodoom/afk/config_schema.py`
5. `platodoom/afk/event_queue.py`
6. `platodoom/afk/git_gh.py`
7. `platodoom/afk/human_questions.py`
8. `platodoom/afk/local_watchers.py`
9. `platodoom/afk/onboarding.py`
10. `platodoom/afk/paths.py`
11. `platodoom/afk/process_groups.py`
12. `platodoom/afk/project_bootstrap.py`
13. `platodoom/afk/provider_status.py`
14. `platodoom/afk/schedule.py`
15. `platodoom/afk/sleep_wake.py`
16. `platodoom/afk/state.py`
17. `platodoom/afk/suggestions.py`
18. `platodoom/afk/telegram.py`
19. `platodoom/afk/telegram_commands.py`
20. `platodoom/afk/tunnel.py`
21. `platodoom/afk/webhook_server.py`
22. `platodoom/afk/tools/__init__.py`
23. `platodoom/afk/tools/cli.py`
24. `platodoom/afk/tools/cli_discovery.py`
25. `platodoom/afk/tools/env_wiring.py`
26. `platodoom/afk/tools/format.py`
27. `platodoom/afk/tools/mcp_catalog.py`
28. `platodoom/afk/tools/mcp_client.py`
29. `platodoom/afk/tools/mcp_registry.py`
30. `platodoom/afk/tools/mcp_session.py`
31. `platodoom/afk/tools/mcp_session_daemon.py`
32. `platodoom/afk/tools/redact.py`
33. `platodoom/afk/tools/search.py`
34. `platodoom/afk/tools/skills.py`
35. `platodoom/afk/tools/turn_state.py`
36. `platodoom/afk/triggers/__init__.py`
37. `platodoom/afk/triggers/exploratory_qa_scheduler.py`
38. `platodoom/afk/triggers/github_scanner.py`
39. `platodoom/afk/triggers/goals_scanner.py`
40. `platodoom/afk/triggers/index.py`
41. `platodoom/afk/triggers/live_error_scanner.py`
42. `platodoom/afk/triggers/manual_queue_scanner.py`
43. `platodoom/afk/triggers/specs_scanner.py`

---

## 7. Live Isolated Runtime Verification Matrix (`tests/test_fs026_part1_afk_foundation.py`)

Per `LANGUAGE.md` and `RULE[user_global]`, Part 1 is `{sufficient}` ONLY when all 10 live isolated verification groups pass against real temp directories, real local git repos, real loopback HTTP servers, real Unix sockets, and real subprocesses (zero synthetic HTTP/process/git mocks; zero writes to `~/.rsi/`, live `~/.platodoom/`, or `/Users/diesel/Desktop/myCastle`; zero `agy` binary required on `PATH`; zero stray processes left running):

1. **Isolation, Permissions (`0600`/`0700`) & De-Personalization Audit:**
   - Isolated `PLATODOOM_AFK_HOME`, `PLATODOOM_RSI_HOME`, and stripped `PATH` without `agy`.
   - Assert `0700` dir / `0600` file permissions on `.env`, `settings.json`, `repos.json`, and all `state/*.json`.
   - Static & runtime audit confirming `0` references to `platodoom.com`, `1e915170-f148-40e2-a5cf-bf97bc7c8442`, `/Users/diesel`, `com.mycastle`, or `myCastle` in `platodoom/afk/`.
   - Confirm `platodoom/security.py` denylist blocks `~/.platodoom/afk/.env` & `settings.json` and masks Telegram/webhook secrets in stdout, stderr, JSON, and error exceptions.
2. **Fail-Fast Config Schema & Live Catalog Validation:**
   - Default `settings.json` uses `providers.default == "platodoom-colab"`, `failover_policy == "queue"`, `tunnel.zone_domain is None`.
   - Rejects unknown keys, `max_pipeline_iterations` in `repos.json`, `max_agents` outside `1..18`, unknown catalog aliases, and non-LLM diffusion models (`z-image-turbo`, `flux-klein-*`) without corrupting existing files on disk.
   - Accepts local-only enrolled repos (`github_slug=None`) and unconfigured tunnel (`zone_domain=None`).
3. **Pure-`"agy"` Mode Zero-Colab-Probe & `< 1.0 s` Status/Preflight Latency:**
   - Switching to `"agy"` makes strictly `0` calls to `platodoom.swarm.list_active_sessions` / `platodoom.leases.list_all_endpoint_leases`.
   - `platodoom afk status --json` and `platodoom afk preflight --json` complete in `< 1.0 s` with `0` LLM calls and `0` Colab boots.
4. **Loopback Telegram Onboarding + Complete Owner-Only Control Plane + Same-Batch Refresh:**
   - Real loopback HTTP Telegram Bot API server verifying:
     - `platodoom afk telegram setup` with explicit `--chat-id` AND with `--auto-capture` (owner sends `/start`), live `getMe`, live confirmation ping, `0600` `.env`, masked token output, `telegram status`, `telegram test`.
     - `100%` non-owner chat ID rejection (`0` replies, `0` queue items, recorded in `unauthorized_attempts`).
     - All owner commands: `/help`, `/start`, `/repos` (pagination, `all`, keyword), `/new demo-app --agents 3: minimalist cli tool` (real local git init on `main`, `QUALITY.md`, `specs/001-initial-build.md`, `repos.json` enrollment in local-only mode), `/task demo-app --agents 4 add tests`, `demo-app: fix lint`, typoed repo closest-name suggestions, `/agents`, `/provider`, `/pause`, `/resume`, `/status`, `/rsi tighten judge rubric` (persisted in isolated `<PLATODOOM_RSI_HOME>/state/human-feedback.json` + `rsi_review` enqueued).
     - **Same-batch mutation refresh:** Single `getUpdates` batch `[/provider set agy, /status]` and `[/agents demo-app 5, /status]` reflects updated settings immediately in the very same batch (`0` stale reads).
     - `Q-NNN` dedupe, 4-tier matching (native reply, `Q-NNN`, single-open, multi-open ambiguity guard), unblock/requeue, and `skip`.
     - `S-NNN` publish (Telegram-only when local-only), approve -> enqueue, dismiss -> permanent `dismissed_fingerprints` mute.
5. **Real Loopback GitHub Webhook Server (`127.0.0.1:0`):**
   - Verifies `404` wrong path, `405` GET, `413` `> 1 MiB`, `401` missing signature (`0` enqueued), `403` bad HMAC (`0` enqueued), `200` `ping`, `202` validly signed `issues`, `issue_comment`, `pull_request_review` (`CHANGES_REQUESTED`), `pull_request_review_comment`, `pull_request` (`closed` unmerged -> RSI feedback), `workflow_run` (`failure`), `push` -> canonical queue/chore/RSI dispatch + `200` duplicate `X-GitHub-Delivery` (`0` duplicates).
6. **Exclusive PID Lock, Stale-Lock Recovery, Isolated PGID Teardown & Sleep/Wake:**
   - Live lock blocks second contender naming holder PID; dead-PID lock recovers cleanly.
   - `spawn_detached_process_group` + `teardown_process_group` kills managed process group in `<= 2 s` while leaving an unrelated dummy background process `100%` alive and untouched (cleaned up by test `finally`).
   - `SleepWakeMonitor` detects simulated wall-vs-monotonic drift, coalesces concurrent wakes, and stops cleanly.
7. **Isolated Tunnel Validation, Watchers, All 6 Triggers, Chores & `launchd` Schedule:**
   - Tunnel opaque slug/hostname entropy validation, isolation rejection on colliding external process / CNAME, `0600` ingress YAML generation with `http_status:404` catch-all.
   - `LocalWatchers`: fires on real `git commit` to `main`, produces `0` events on uncommitted `specs/` edit or `afk-turn/` branch commit, and fires after log file rotate + recreate.
   - All 6 trigger scanners (`specs/`, `GOALS.md`, `AFK_QUEUE.md`, `server_log_paths` with rotation + `2 MiB` cap, `exploratory_qa`, `github_scanner` GraphQL query/parser) + `scan_all_repos` coalesced flush + `select_next_work_candidate` P1/P2 fair round-robin + `proactivity_allowed=False` deferral.
   - `chores.py` event/calendar evaluators (`YYYY-MM-DD@HH:MM` dedupe) + `validate_propose_chore_output`; `schedule.py` `com.platodoom.afk.drain` plist build/status/remove (`skip_launchctl=True`).
8. **Real End-to-End `platodoom afk tools` & `0600` Unix-Socket MCP Session Daemon:**
   - `list`, `search` (resource-tier ranking), `skills` (project + `~/.platodoom/skills`, zero `~/.gemini`), `read`, `cli` (stat-keyed version cache), `mcp`, `inspect` (2-level redacted), `enable`/`disable` (`<= 2` stateful RAM cap enforcement).
   - Real minimal Python stdio JSON-RPC 2.0 MCP echo server tested with both one-shot `call` AND persistent `session start` -> `session status` -> `call` -> `session stop` + `teardown_turn_sessions`, asserting `< 100` B socket path, `0600` socket perms, secrets never in `argv`, and `0` stray processes/sockets after stop.
9. **CLI Subprocess Smoke & Bundle Manifest Parity:**
   - Invoke `python3 -m platodoom.cli afk status --json` and `python3 -m platodoom.cli afk tools list --json` in clean isolated env (`exit 0`).
   - Run `tests/test_fs015_local_control_plane.py`, `tests/test_rsi_pipeline_and_cli.py`, and manifest parity assertions verifying all `134` entries match byte-for-byte between `platodoom/bundle.py` and `bin/platodoom.mjs` and exist on disk.

