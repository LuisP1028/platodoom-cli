# Functional Specification 020: Live-Verified `platodoom` CLI & `omp` Tool-Harness Defect Catalog and Target Behavioral Contract (`2026-12-18`)

**Document ID:** `functional_specification_020`  
**Status:** Pure Requirements & Descriptive Defect Specification (`DO NOT CODE YET` — Strictly Implementation-Free, Zero Solution Instructions)  
**Target System:** `platodoom-cli` (`/Users/diesel/Desktop/platodoom-cli`, audited at `main` commit `584e2827d1fec5082609a4890ce6edbbb74447c7`, `omp/18.22.1`)  
**Empirical Evidence Basis:** Live Google Colab `NVIDIA A100-SXM4-80GB` serving `qwen4-cyberfrost-35b` (`Blackfrost-AI/Cyber-Frost-35B-FP8`, `vllm`, `ctx=1,048,576`) combined with historical `platodoom` chat logs (`platodoom-chat-858a795f`, `828e2a61`, `56e69004`, `501a5205`, `4cf4b0a0`), live session logs (`platodoom-chat-870bfb37`, `dcdb015f`, `eb8dfbfa`, `cba68c83`), and `~/.omp/logs/omp.2026-12-{17,18}.*.log`  
**Governing Standards:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`), `RULE[user_global]`  
**Scope:** Strictly descriptive catalog of empirically verified `{errors}`, exact observed runtime behavior, desired external `{functionality}`, mandatory operational budgets, edge cases, and objective `{correct required outputs}`. **Contains zero code syntax, zero scaffolding, and zero instructions on how to solve or implement fixes.**

---

## 1. Executive Summary & Scope Boundaries

### 1.1 Purpose of This Document

Live end-to-end testing of `platodoom` on `2026-12-18` against a real Google Colab `A100-80GB` GPU session (following commits `21f9ce9` and `584e282`) together with direct reproduction of failures from real overnight `platodoom` chat logs confirmed that several previously audited issues are now resolved, while exposing **nine distinct, empirically reproduced `{errors}` clusters** in `platodoom` and its `omp` tool-harness integration, plus **three adjacent host/validation-infrastructure observations** explicitly separated outside `platodoom` product scope.

This document strictly describes:
1. Every empirically confirmed `{errors}` defect, its reproduction conditions, and verbatim (redacted) runtime evidence.
2. The desired observable `{functionality}` and `{correctness}` invariants that must hold once the system operates without these defects.
3. Mandatory operational budgets, failure-isolation envelopes, edge cases, and measurable `{correct required outputs}`.

### 1.2 Strict Scope Boundaries & Non-Prescriptive Invariant

- **Strictly Descriptive (`DO NOT CODE YET`):** This specification does **not** prescribe how to fix any defect, does **not** recommend implementation strategies or workarounds, and does **not** dictate code syntax, internal abstractions, or file diffs.
- **No Regression of Live-Verified Working Behavior:** Every capability already verified passing during the `2026-12-18` live Colab run (Section 5) is a mandatory non-regression baseline.
- **Explicit Exclusion of Non-Product Artifacts:** Host OS package faults and external Sandcastle runner issues observed during testing are documented strictly in Section 2.10 so downstream engineering work neither conflates them with `platodoom` defects nor overlooks them.

---

## 2. Empirically Verified `{errors}` Catalog (`platodoom` Product Scope)

Each defect below was directly observed and verified against real runtime output, session transcripts, or process telemetry on `2026-12-18`.

### 2.1 `ERR-20-01` (Critical) — Complete Browser Capability Dead-End Under Default Host MCP Bridging

- **Observed Defective Behavior:**
  - Under default `platodoom` invocation (all 16 host MCP servers bridged), `omp`'s built-in JavaScript `eval` browser capability is unavailable (`typeof browser === "undefined"`, verified in `platodoom-chat-870bfb37` Turn 6b).
  - Simultaneously, both bridged browser MCP servers fail on launch on this macOS host:
    - `playwright` MCP returns: `Error: Chromium distribution 'chrome' is not found at /Applications/Google Chrome.app/Contents/MacOS/Google Chrome` (only Brave Browser exists at that path, while Chromium exists under `~/Library/Caches/ms-playwright/chromium-1260/`).
    - `puppeteer` MCP returns: `MCP error -32603: Could not find Chrome (ver. 131.0.6778.204)` (`~/.cache/puppeteer` is empty).
  - **Empirical Control Comparison (`Repro 2` & `Repro 2b`):** When `playwright` and `puppeteer` MCP servers were excluded via scoped MCP selection (`craft-lookup` only), `omp`'s built-in macOS WebKit browser (`ABHost`) was present (`typeof browser === "object"`), launched cleanly, loaded `http://127.0.0.1:53810/page`, executed page JavaScript, and returned the exact DOM marker `RENDERED_TOKEN_FS018_7741` in `13s` (`Repro 2`, exit `0`).
- **Impact on `{functionality}`:** Default `platodoom` leaves interactive and autonomous users with **zero usable web-browsing path** even though a functional native browser runtime already exists on the host machine.
- **Desired Observable `{functionality}`:** When a user or agent requests live browser navigation and DOM inspection on a host where a working browser capability exists, `platodoom` MUST provide a working browser path rather than disabling a working browser runtime in favor of non-functional browser MCP servers; if every available browser backend genuinely fails, the user MUST receive an explicit, truthful error identifying the unavailable backend(s).

---

### 2.2 `ERR-20-02` (Critical) — Post-Completion Hang / Indefinite Deadlock in One-Shot `platodoom -p --yolo`

- **Observed Defective Behavior:**
  - During `Repro 3` (`platodoom-chat-eb8dfbfa`, one-shot `--yolo -p` with default 16 bridged MCP servers), the model completed all tool calls and printed its complete final answer to stdout at `13:07:28` (`46s` elapsed).
  - `~/.omp/logs/omp.2026-12-18.73523.log` recorded `agent_end maintenance routing` with `stopReason: "stop"` and `hasToolCalls: false` at `13:07:28.476`.
  - Despite turn completion, `platodoom.cli` (`PID 73518`), its child `bun omp --mode rpc-ui` (`PID 73523`), and all `14` spawned MCP child processes remained alive and blocked indefinitely (`>3 minutes` elapsed with open stdin/stdout/stderr pipes) until forcibly terminated externally.
- **Impact on `{functionality}`:** One-shot CLI invocations (`platodoom -p ...`), scripts, and automated callers hang indefinitely after producing output and leak all child processes until externally killed.
- **Desired Observable `{functionality}`:** Every one-shot `platodoom -p` invocation MUST terminate deterministically shortly after the assistant turn finishes (whether successful, errored, or aborted), returning a valid exit code and leaving zero running `omp` or MCP child processes.

---

### 2.3 `ERR-20-03` (Critical) — Non-Interactive `-p` Approval Deadlock, Misleading Rejection Loops & Opaque Browser Prompts

Three tightly coupled approval-handling `{errors}` were confirmed live:

1. **Sub-defect A — Indefinite Keyboard Wait in One-Shot `-p` Mode:**
   - Executing `platodoom --access workspace-write -p "..."` with stdout and stderr redirected to files (`Repro 2b`, `PID 74016`) printed `[approve] [y=Approve / a=Approve eval for this session / n=Deny / Esc=Abort] (Enter=Deny):` and blocked indefinitely waiting for terminal input rather than enforcing non-interactive execution semantics.
2. **Sub-defect B — Misleading Denial Reason Under `--non-interactive`:**
   - Executing `platodoom --non-interactive --access workspace-write -p "..."` with closed stdin (`Repro 2c`) returned `Tool call denied by user: eval` without indicating that approval is impossible in non-interactive mode.
   - As a direct result, the model misinterpreted the refusal as a user rejection of its code formulation and retried the same `eval` call **4 consecutive times** before stopping.
3. **Sub-defect C — Excessive & Opaque Browser Prompts in Interactive `workspace-write`:**
   - Opening `http://127.0.0.1:53810/page`, reading `#dynamic-marker`, and closing the tab via the built-in browser in `workspace-write` (`Repro 2b`) required **5 separate approval prompts** (`eval`, `browser`, `browser`, `eval`, `browser`).
   - Each `browser` prompt displayed only `Allow tool: browser` with **no URL, action, or target summary** and **no session-wide approval option** (`[y=Approve / n=Deny / Esc=Abort]`), whereas `eval` prompts displayed code details and offered `a=Approve eval for this session`.

- **Desired Observable `{functionality}`:**
  - Non-interactive invocations MUST never block indefinitely waiting for keyboard input; when an action cannot be approved non-interactively, the harness MUST fail fast with an unambiguous policy message distinguishing non-interactive denial from interactive user refusal so the model does not loop-retry.
  - Interactive approval prompts for browser actions MUST show the concrete action/target context and support consistent session-level approval semantics without requiring redundant blind confirmations for a single page read.

---

### 2.4 `ERR-20-04` (High) — Post-`Esc` Interrupt State Corruption, Aborted-Prompt Replay & Duplicate Glued `[platodoom async]` Notices

- **Observed Defective Behavior:**
  - Verified live in `platodoom-chat-870bfb37` (`repl1.clean.log` and `transcript.jsonl` entries `tx[23]`, `tx[25]`, `tx[37]`, `tx[43]`, `tx[77]`, `tx[79]`, `tx[80]`):
    1. **Aborted-Prompt Replay on Follow-Up Turn:** After pressing `Esc` mid-stream to abort an 800-word TCP essay (`tx[77]`, `[platodoom] Response interrupted (Esc).`), the subsequent user turn (`"strictly in one word: POST_ESC_OK"`, `tx[80]`) caused the model to see both prompts as active (`The user is asking for two things: a detailed 800-word essay... and to reply "strictly in one word: POST_ESC_OK"`) and stream the entire aborted TCP essay before printing `POST_ESC_OK`.
    2. **Misclassification of Aborted Turns as Async Job Wakeups:** Both `Esc` interruptions (`tx[23]` at `20:01:12Z` at an approval prompt, and `tx[77]` at `20:12:39Z` mid-stream) emitted `async_job_wakeup` events carrying the aborted turn's partial text at the exact timestamp of cancellation (`tx[25]`, `tx[79]`).
    3. **Duplicate, Glued, Mid-Word-Truncated Terminal Notices:** Across all 4 async wakeup deliveries in `repl1.clean.log` (`8` total `[platodoom async]` lines — `2×` per event), the first notice was appended directly to the final character of the assistant's response with **no separating newline**, truncated mid-word, and immediately repeated verbatim on the next line. Observed verbatim excerpts:
       - `POST_ESC_OK[platodoom async] **1. Introduction: The Purpose of Congestion Control**` ... `shared, best-effort env` (followed immediately by an identical second `[platodoom async]` block).
       - `contains exactly \`BG_MARKER_FS018_DONE\`.[platodoom async] ✅ \`bg_1\` finished... Nothing else pend` (repeated twice).
       - `BG2_WAIT_FS018_OK\`** (wall time 14.15s).[platodoom async] ✅ \`bg_2\` completed... no other pendi` (repeated twice).
- **Desired Observable `{functionality}`:**
  - Interrupting a turn via `Esc` MUST cleanly terminate that turn's conversational intent so subsequent turns answer only the new user prompt and never replay aborted prompts or aborted output.
  - Cancelled turns MUST NOT be classified or delivered as `async_job_wakeup` notifications.
  - Legitimate async background-job notifications MUST render at most **once** per event, cleanly separated onto their own line(s), without gluing onto assistant reply text or truncating mid-word in a way that corrupts readability.

---

### 2.5 `ERR-20-05` (High) — Turn-1 MCP Discovery Race, 30-Second Unreachable-MCP Stalls, Scoped Prompt Mismatch & 9 MB Cache Churn

- **Observed Defective Behavior:**
  - Across **6 out of 6** un-scoped live `omp` startups on `2026-12-18` (`59944`, `62408`, `63830`, `63961`, `64099`, `73114`, `73523`), `~/.omp/logs/omp.2026-12-18.*.log` recorded:
    1. **Turn-1 MCP Discovery Race:** Every un-scoped boot logged `Turn started before MCP discovery finished` (`Error: MCP discovery still pending`) before slower MCP servers finished initializing.
    2. **Recurring 30-Second Stalls on Unreachable/Slow MCP Servers:**
       - `postgres` (`10.0.0.62:5432`, returning `connect EHOSTDOWN`) timed out after `30000ms` (or closed transport) during MCP resource loading on every un-scoped boot (`6/6`).
       - `neo4j-cypher` hung and failed with `Request timeout after 30000ms, outcome unknown` when invoked (`Repro 1`).
       - `motion-canvas` timed out after `30000ms` during tool load on `62408` (`12:02:08`) before reconnecting `18s` later (`12:02:26`).
       - `google-colab` MCP initialized but returned `authenticated: false` (`setup required`).
    3. **System Prompt / Actual MCP Scope Mismatch:** When MCP servers were explicitly scoped to `craft-lookup` only (`PID 74025`, stderr: `[omp-mcp] Scoped MCP servers active (xd:// lazy mode): craft-lookup`), the system prompt passed to the model still advertised `Bridged MCP servers available (16): blender-mcp, context7, ...`.
    4. **Repeated 9 MB Provider-Cache Rewrite:** Fresh sessions repeatedly logged `model refresh rewrote many model cache rows` (`38` third-party providers, `~9,021,824 bytes` rewritten per session) despite targeting only the single active Colab `sandcastle` provider.
- **Desired Observable `{functionality}`:**
  - The system prompt's advertised MCP server list MUST accurately reflect the actual active/scoped MCP servers for that session.
  - Unreachable or slow individual MCP servers MUST be strictly failure-isolated so they cannot stall session startup, block turn exit, or trigger repeated `30s` blocking waits on every session launch.
  - Turn 1 MUST have deterministic MCP availability without silent discovery-pending races, and single-provider Colab sessions MUST NOT incur unnecessary multi-megabyte third-party provider catalog rewrites on every boot.

---

### 2.6 `ERR-20-06` (High — Security) — Orphaned Raw Serving Bearer-Token `.tok` Files on Abnormal Exit & Unredacted `sessions --json` Output

- **Observed Defective Behavior:**
  1. **Leaked Temporary Token Files in `$TMPDIR`:** While clean exits remove temporary serving token files referenced by `models.yml`, any killed, hung, or abnormally terminated `platodoom` process leaves raw 73-byte serving bearer-token files permanently in `/var/folders/.../T/platodoom-SANDCASTLE_VLLM_API_KEY-*.tok` (`mode 0600`). Two orphaned `.tok` files (`10:36` and `13:06`) persisted on disk after their parent processes exited.
  2. **Unredacted Tokens & Stale Test Pollution in `platodoom sessions --json`:** Observed in Run 1 (`DEF-02`): `platodoom sessions --json` emitted `90` raw unredacted `bearer_token` values to stdout (including non-local 73-character tokens) alongside `771` stale temp/`pytest` entries (`1,040` total entries, `~1.5 MB`).
- **Desired Observable `{functionality}`:**
  - Raw serving bearer tokens MUST never be emitted unredacted by CLI inspection commands (`platodoom sessions --json` or equivalent) and MUST NOT accumulate as orphaned files in temporary directories after interrupted or terminated runs.
  - Session listing commands MUST surface genuine user sessions cleanly without unbounded pollution from ephemeral temp/`pytest` registries.

---

### 2.7 `ERR-20-07` (High) — Masked Tool Failures in Python `eval` MCP Calls and Piped `bash` Commands

Two distinct masked-failure `{errors}` violate `{correctness}` by reporting functional failures as successes:

1. **Sub-defect A — Python `eval` Swallowing Failed MCP Tool Calls:**
   - Verified live in `platodoom-chat-dcdb015f` (`omp/*.jsonl` `L14`–`L16`): invoking `await tool.mcp__puppeteer_navigate(url="http://127.0.0.1:53810/page")` inside Python `eval` returned an error dictionary (`details.isError: True`) rather than raising an error, so the `eval` tool call completed with `isError=False` and printed `puppeteer: success`.
   - Because the failure was masked, the live model falsely reported to the user that Puppeteer had opened the page without error, even though `http_requests.jsonl` proved **`0` requests** reached `http://127.0.0.1:53810/page`.
2. **Sub-defect B — Pipe-Masked `bash` Exit Codes:**
   - Verified live in `platodoom-chat-870bfb37` (`transcript.jsonl` `tx[50]` and `repl1.clean.log`): executing `(echo "PIP_TEST_ERR: externally-managed-environment" >&2; exit 2) 2>&1 | tail -n 5` displayed `✔ [result:bash]` in the terminal UI and persisted `"is_error": false` in `transcript.jsonl` with no masked-error metadata.
- **Desired Observable `{functionality}`:**
  - Failed MCP invocations called from `eval` MUST surface as explicit failures rather than silently resolving as successful calls.
  - Shell pipelines in `bash` whose upstream command exits non-zero MUST NOT be misclassified as clean successes in terminal status badges or persisted session transcripts.

---

### 2.8 `ERR-20-08` (Medium) — Stale Interactive REPL Prompt Badge After `/access` Change & Duplicate Warm-Attach Notice

- **Observed Defective Behavior:**
  1. **Stale Prompt Mode Indicator:** Running `/access workspace-write` in an active REPL (`platodoom-chat-870bfb37`, `repl1.clean.log`) printed `Access mode updated: confirm-writes -> workspace-write` and updated actual write enforcement immediately, yet the prompt continued displaying `platodoom [BUILD | confirm-writes] (qwen4-cyberfrost-35b · A100-80GB)>`.
  2. **Duplicate Warm-Attach Lifecycle Line:** Launching a borrower session against an active Colab runtime (`platodoom-chat-dcdb015f`, `repl2.clean.log`) printed the exact line `[platodoom] Warm-attached as borrower to ...` **twice** — once before the startup banner and once immediately beneath it.
- **Desired Observable `{functionality}`:**
  - The interactive REPL prompt badge MUST always reflect the true active workflow and access mode immediately after any `/access`, `/plan`, or `/build` transition.
  - Warm-attach startup status MUST print once cleanly without duplication.

---

### 2.9 `ERR-20-09` (Medium) — Global Runtime Drift & Additional CLI / Session Lifecycle Contract Defects

Observed across Run 1 preflight (`DEF-03`, `DEF-04`, `DEF-06`, `DEF-07`, `DEF-08`), Run 2 preflight, and historical `platodoom` session inspection:

1. **Global Binary / Runtime Template Drift:** `/opt/homebrew/bin/platodoom` dispatched outside-repo invocations to an outdated pre-`21f9ce9` runtime at `/opt/homebrew/share/platodoom/runtime` (`VERSION=5a26d0d75865314c`) rather than matching the current checkout (`VERSION=6db13d137be28a1d`).
2. **Superficial `auth status` Reporting:** `platodoom auth status --json` reported `colab_logged_in: true` solely from cookie-file presence immediately prior to a live Colab boot failing with Google sign-in required.
3. **Broken `--json` Error Contract on `--no-colab`:** `platodoom -p "hello" --no-colab --json` exited `1` with empty stdout and emitted plain duplicated error text to stderr instead of valid structured JSON output.
4. **Inaccurate `/exit` Message on Detached/Offline Sessions:** Exiting an `Offline`/detached session printed `"Lease released; Colab GPU session '...' remains warm in background."` despite no live Colab session being warm.
5. **Disk Profile Leakage on Failed Colab Boots:** Failed headless Colab startups left `~108 MB` per `headless_<slug>` Chrome profile (`2.1 GB` accumulated across `15` profiles in `~/.mcp-colab/chrome_profiles/`) plus stale `keepalive.lock` files.
6. **Historical Silent Turn & Missing `omp/*.jsonl` Files:**
   - Real session `platodoom-chat-56e69004` (`qwen4-obliteratus-35b`, `llama.cpp`) ended with two consecutive user messages (`msg[9]` and `msg[10]`: `"??"`) and zero assistant reply or error recorded.
   - Real sessions `platodoom-chat-858a795f/omp/` and `platodoom-chat-828e2a61/omp/` retained `.jsonl.lock.os` and timestamped subdirectories (`mtime` `Dec 18 11:01`) with no `.jsonl` transcript file remaining inside `omp/`.

- **Desired Observable `{functionality}`:**
  - CLI `--json` flags MUST emit machine-parseable JSON on both success and failure without duplicated error prose.
  - Status and lifecycle messages (`auth status`, `/exit`, global runtime version reporting) MUST reflect true runtime state rather than stale files or unconditional template strings.
  - Failed Colab startup profiles and locks MUST NOT leak unbounded disk space (`>100 MB` per failed boot), and session turns MUST never terminate silently without either an assistant response or a surfaced error.

---

### 2.10 Explicitly Separated Non-`platodoom` Observations (Host Environment & External Validation Infrastructure)

These findings were empirically isolated during testing and are **explicitly outside `platodoom-cli` product code** so scope boundaries remain unambiguous:

1. **Host macOS Homebrew Python 3.14 Dynamic Library Fault (Not a `platodoom` Bug):**
   - Recreated live in `Repro 3` (originally seen in `platodoom-chat-858a795f` `L53`): Homebrew Python `3.14.7`'s `pyexpat` references symbol `_XML_SetAllocTrackerActivationThreshold`, absent from macOS system `/usr/lib/libexpat.1.dylib`. This breaks `plistlib`, causes `platform.mac_ver()` to return `""`, and causes `pip 26.2.1`'s vendored `truststore` to crash inside `python3 -m venv` even offline.
2. **Test Harness PTY Chunk-Decoding Artifact (Confirmed NOT a `platodoom` Bug):**
   - `U+FFFD` replacement characters and partial ANSI fragments observed in `repl1.clean.log` and `repl2.clean.log` were verified absent from raw `platodoom` output (`repl1.raw.log` had `0` `U+FFFD` bytes and 100% valid UTF-8); the artifact came from the validator's temporary `pty_controller.py` decoding arbitrary byte-read boundaries.
3. **External Sandcastle / `agy --output-format stream-json` Head-of-Line Blocking & Orphaned Child Processes (Validation Runner Defect — `myCastle` / `agy`, Not `platodoom`):**
   - During FS-018 Run 2 (`20261218T193607-090-snz4`), `agy --output-format stream-json` stopped emitting `step_update` events after `step_index: 65` entered `RUNNING` (`test_http_server.py` daemon) even though the agent executed `334` more active steps (`step_index 66..398`, max inter-step gap `91s`), triggering a false `AgentIdleTimeoutError` at `12:06:26` (`1500s` after `11:41:26`).
   - Verified identically in Run 1 (`20261218T190128-803-u1of`): `agy` suppressed all `step_update` output for `369.18s` while `step_index: 64` was `RUNNING`, then flushed steps `65+` in a single burst only after step 64 exited.
   - Additionally, `@ai-hero/sandcastle`'s `noSandbox().exec` lacked child-process termination on timeout, allowing the timed-out agent to continue running for ~10 additional minutes (`12:06:26`–`12:16:11`) and orphaning the live Colab keepalive daemon (`PID 53339`) and local HTTP fixture server (`PID 53245`).

---

## 3. Mandatory Operational & Performance Budgets

Any remediated `platodoom` system satisfying this specification MUST meet every measurable budget below under real live Colab GPU + host MCP runtime conditions:

| Operational Metric / Envelope | Mandatory Constraint | Empirical Basis & Verification Method |
| :--- | :--- | :--- |
| **One-Shot `-p` Post-Completion Exit Latency** | Process exits with valid status code within **`<= 5.0 s`** after final assistant output (`agent_end`), leaving **`0`** running `omp` or MCP child processes | Measured wall time from final response emission to process exit + post-exit `ps` audit (`ERR-20-02`). |
| **Non-Interactive Approval Fail-Fast Latency** | **`0`** indefinite stdin waits; non-interactive unapprovable tool requests return a deterministic policy error in **`< 1.0 s`** with **`<= 1`** redundant retry | Run `platodoom --non-interactive --access workspace-write -p ...` and `platodoom --access workspace-write -p ... < /dev/null` with redirected stdout/stderr (`ERR-20-03`). |
| **Live Browser Execution Availability** | **`100%`** success opening a local JS-rendered HTML test page (`http://127.0.0.1:<port>/page`) and reading its post-JS DOM marker under default host configuration when at least one working browser engine exists on the host | Verified against live local HTTP server hit logs + exact rendered DOM token (`ERR-20-01`). |
| **Interactive Browser Approval Ergonomics** | **`<= 1`** session-level approval required after operator grants session approval (with target/action context visible before approval) | Verified in live PTY session under `confirm-writes` / `workspace-write` (`ERR-20-03`). |
| **Post-`Esc` Turn Isolation & Async Delivery Integrity** | **`0`** replayed text from cancelled prompts on follow-up turns; **`0`** `async_job_wakeup` events emitted for `Esc`-cancelled turns; **`<= 1`** rendered notice per genuine async completion; **`0`** notices glued onto assistant output without a preceding newline | Verified via raw PTY capture + `transcript.jsonl` inspection after mid-stream and approval-prompt `Esc` interrupts (`ERR-20-04`). |
| **Startup MCP Failure Isolation & Prompt Accuracy** | **`0`** `Turn started before MCP discovery finished` races blocking advertised tools; unreachable MCP servers isolated without adding `30 s` stalls per turn or hanging process exit; system prompt active MCP count matches actual mounted MCP set **`100%`** | Verified via `~/.omp/logs/omp.*.log`, live scoped/un-scoped invocation timing, and argv/prompt inspection (`ERR-20-05`). |
| **Secret & Temp-Artifact Hygiene** | **`0`** unredacted bearer tokens in CLI `--json` outputs or persisted transcripts; **`0`** leaked `platodoom-SANDCASTLE_VLLM_API_KEY-*.tok` files left in `$TMPDIR` after normal exit or signal termination (`SIGINT`/`SIGTERM`); **`0`** leaked `~108 MB` browser profiles on failed Colab boots | Verified via regex secret scan, `$TMPDIR` file check post-exit/post-signal, and `~/.mcp-colab/chrome_profiles/` directory delta (`ERR-20-06`, `ERR-20-09`). |
| **Masked-Failure Detection Fidelity** | **`100%`** of failed MCP invocations called via `eval` and **`100%`** of non-zero upstream shell pipeline failures surfaced as explicit failures (never `isError=false` / `✔` clean-success with zero failure signal) | Verified via live `eval` failing-MCP probe + `(exit 2) \| tail` probe against terminal UI and `transcript.jsonl` (`ERR-20-07`). |
| **UI State & Contract Parity** | **`100%`** prompt badge parity immediately after `/access`, `/plan`, `/build`; **`1`** (never `2`) warm-attach status banner per borrower launch; **`100%`** valid JSON on stdout for every `--json` invocation (including non-zero exits) | Verified via live PTY captures and CLI `--json` error exit tests (`ERR-20-08`, `ERR-20-09`). |

---

## 4. Edge Cases & Failure Modes

| ID | Edge Case / Failure Scenario | Mandatory Deterministic System Behavior |
| :--- | :--- | :--- |
| **EC-20-01** | **Bridged Browser MCP Configured on Host, But Browser Binary Missing (`playwright` / `puppeteer` Broken) While Native Browser Exists** | The user MUST still have a working browser path rather than an unrecoverable dead-end; unavailable browser MCPs MUST fail transparently without blackholing working alternatives. |
| **EC-20-02** | **Every Browser Backend on Host Genuinely Fails or Is Unavailable** | Tool execution MUST fail fast with an explicit, verbatim diagnostic listing the failing backend(s) — never falsely claiming success when `0` HTTP requests reached the target URL. |
| **EC-20-03** | **One-Shot `-p` Invocation With Unreachable or Hanging Stdio/Remote MCP Server (e.g., `postgres` `EHOSTDOWN`, `neo4j-cypher` 30s Hang)** | Unreachable MCP servers MUST NOT prevent `platodoom -p` from exiting cleanly once the model finishes its turn, and MUST NOT leave orphaned MCP child processes running after exit. |
| **EC-20-04** | **One-Shot `-p` Invoked in `workspace-write` / `confirm-writes` Without a Controlling TTY or With Redirected Stdio** | Must never hang awaiting interactive keypresses; must return a clear non-interactive policy diagnostic distinct from interactive user denial so the model halts cleanly instead of retrying in a loop. |
| **EC-20-05** | **Mid-Stream `Esc` Interrupt Followed Immediately by a Short Unrelated Follow-Up Prompt** | The cancelled turn's prompt and partial generation MUST be cleanly closed out so the next turn answers strictly the new prompt, emits `0` false `[platodoom async]` wakeups, and preserves valid JSONL transcripts. |
| **EC-20-06** | **Genuine Cross-Turn Background Job Completes While Another Turn or Idle Prompt Is Rendering** | Async completion notice MUST appear exactly once, separated cleanly on its own line(s) without overwriting or colliding with active response text, and MUST NOT truncate meaningful completion markers mid-word. |
| **EC-20-07** | **Process Receives `SIGINT` / `SIGTERM` or Terminates Abnormally Mid-Turn** | Temporary credential files (`*.tok`), lock files, and child `omp`/MCP process trees MUST be cleaned up reliably without leaving raw bearer tokens in `$TMPDIR` or stray child processes. |
| **EC-20-08** | **Piped Shell Command (`failing_cmd 2>&1 \| tail -n 5`) Exits Non-Zero Upstream While `tail` Exits `0`** | Both terminal result rendering and persisted session logs MUST accurately indicate failure rather than marking the tool execution clean (`✔` / `is_error: false`). |
| **EC-20-09** | **Scoped MCP Session (`SANDCASTLE_MCP_SERVERS` Subset)** | Model-facing capability disclosures MUST list only the servers actually mounted in that session, never advertising unmounted servers. |
| **EC-20-10** | **Global `platodoom` Invocation Outside Repository Checkout** | Version and runtime state MUST be truthful and never silently run an outdated pre-update runtime without surfacing staleness or staying in parity with the installed version. |

---

## 5. Non-Regression Baseline (Confirmed Passing Live on `2026-12-18`)

The following capabilities were verified passing live against `qwen4-cyberfrost-35b` on Colab `A100-80GB` (`584e282`) and MUST remain intact (`0` regressions):

1. **Headless Colab DBSC Auth & GPU Boot (`584e282`):** Headless Colab authenticates without `accounts.google.com` sign-in redirect, boots `A100-80GB High-RAM`, serves `vllm` `/health` and `/v1/models`, and warm-attaches borrower sessions instantaneously.
2. **Persistent `omp` Worker Across Interactive Turns (`ERR-02`):** Single `omp` PID and healthy MCP servers persist across consecutive interactive turns (verified across `9` consecutive turns on `PID 62408`).
3. **Cross-Turn Background Jobs & Active `wait` (`ERR-03`):** Backgrounded shell commands survive turn completion and deliver completion markers via auto-delivery and explicit `wait`.
4. **Zero Local Provider `ECONNREFUSED` Spam (`ERR-09`):** `0` `ollama` / `lm-studio` / `llama.cpp` `ECONNREFUSED` warnings across all `2026-12-18` live `omp` logs (down from `1,068` on `2026-12-17`).
5. **Bounded `429`/`403` Fail-Fast (`ERR-08`):** Unprompted live probing of `/rate-limit` (`429`) and `/forbidden` (`403`) stopped after `1` hit each with `0` retry/`sleep` loops.
6. **Multi-Step Reasoning Delimiters (`ERR-11`):** `transcript.jsonl` preserves separate multi-step thinking blocks with explicit delimiters (`\n\n---\n\n` and `reasoning_steps`).
7. **Serving-Secret Environment Isolation (`ERR-11`):** `SANDCASTLE_VLLM_API_KEY`, `PLATODOOM_SERVING_TOKEN`, `SANDCASTLE_SERVING_BEARER_TOKEN`, and `COLAB_SERVING_TOKEN` are `UNSET` inside `bash`, Python `eval`, and JS `eval`, and `omp_agent/models.yml` is `0600` with zero raw bearer key embedded.
8. **Interactive Mode Boundaries & Clean `/exit`:** `/plan` enforces read-only tool boundaries and recycles the worker cleanly; `/build` restores writes; `/exit` releases borrower leases cleanly with `0` stray `omp`/MCP children.

---

## 6. Objective `{correct required outputs}` & `{sufficient}` Verification Criteria

Per [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md), remediation of the `{errors}` documented in Section 2 is **`{sufficient}`** **only** when every live verification criterion below passes against the real `platodoom` CLI and a live Colab GPU session (with zero mocked LLM endpoints and zero regressions in Section 5):

1. **CRO-1 (Default Live Browsing):** Under default host MCP configuration (with no manual env overrides), prompting `platodoom` to open a local JS-rendered HTTP test page and read a dynamic DOM marker succeeds end-to-end (`HTTP 200` observed in local server logs + exact rendered token returned).
2. **CRO-2 (Deterministic One-Shot `-p` Exit & Non-Interactive Semantics):**
   - `platodoom --yolo -p ...` with all host MCP servers enabled (including unreachable `postgres`/`neo4j-cypher`) prints its answer and exits cleanly within `<= 5.0 s` of `agent_end` with `0` lingering `omp`/MCP processes.
   - `platodoom --access workspace-write -p ...` without interactive TTY input (and `--non-interactive`) never hangs, returns a clear non-interactive approval-policy diagnostic, and does not trigger multi-attempt retry loops.
3. **CRO-3 (Clean `Esc` Interrupt & Async Notice Integrity):**
   - Mid-stream `Esc` interruption followed by a short follow-up turn returns **only** the follow-up answer (`0` aborted-essay replay), records `0` false `async_job_wakeup` events for the cancelled turn, and renders genuine async completions at most once per event on a cleanly separated line with no mid-word truncation.
4. **CRO-4 (Truthful Masked-Error Surfacing):**
   - A failing MCP call invoked from Python `eval` surfaces as an explicit error (never `isError=false` / false success when `0` target requests occurred).
   - A piped shell failure (`(...; exit 2) 2>&1 | tail -n 5`) surfaces failure accurately in both terminal UI and persisted `transcript.jsonl`.
5. **CRO-5 (Zero Secret/Artifact Leakage & Accurate UI/CLI Contracts):**
   - `0` unredacted bearer tokens in `platodoom sessions --json` or any log/transcript artifact; `0` orphaned `.tok` files in `$TMPDIR` after normal exit or `SIGINT`/`SIGTERM`; `0` accumulated failed-boot browser profiles.
   - Prompt badge updates immediately on `/access workspace-write`; borrower warm-attach prints once; `--json` error exits emit valid JSON on stdout; scoped MCP sessions advertise strictly the active MCP subset in model context.

### Explicit `{insufficient}` Disqualifiers

A claimed fix or verification pass is strictly **`{insufficient}`** if it:
- Relies solely on unit tests or mocked OpenAI/MCP servers without live verification against the real `platodoom` CLI and live Colab GPU runtime.
- Solves browser failures only by requiring manual environment overrides rather than functioning under default configuration.
- Leaves `platodoom -p` hanging after `agent_end`, leaking child MCP processes, or leaking raw `.tok` credential files on interrupted exits.
- Masks or suppresses error telemetry instead of resolving the underlying behavioral defect, or regresses any item in Section 5.
