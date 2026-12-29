# Functional Specification 016: Interactive `Esc` Mid-Response Interruption, Warm GPU Re-Entry Stability & Complete `omp` Harness Tool Accessibility

**Document ID:** `functional_specification_016`  
**Status:** Requirements Specification (`DO NOT CODE YET` — Pure Functional & Operational Contract)  
**Governing Standards:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`), `RULE[user_global]`, `functional_specification_009.md`, `functional_specification_015.md`  
**Scope:** Strictly Capabilities 1, 2, and 3 described below (interactive `Esc` turn interruption, warm GPU exit/re-entry serving stability, and complete `omp` harness system + MCP tool accessibility).

---

## 1. Executive Summary, Desired `{functionality}` & Scope Boundaries

### 1.1 Business Objective & Problem Statement

Following `platodoom` v1.5.0 (`functional_specification_015.md`), model serving successfully delegates inference to native `vLLM` and native `llama.cpp` without custom serving math, and conversational turns execute through the native `omp` coding-agent harness (`functional_specification_009.md`). However, three high-impact operational defects degrade real-world interactive sessions:

1. **Uninterruptible Model Responses (`Esc` No-Op):** While the model is thinking, streaming output, or running a turn in the `platodoom` interactive terminal REPL, pressing the Escape key (`Esc`) has no effect. The operator is forced to wait until the model finishes its entire reply before regaining the prompt to redirect or speak to the model.
2. **Warm GPU Re-Entry Failure ("Model Not Found" / Empty Served-Model List After Chatting):** When an operator exits the `platodoom` terminal and re-enters on an already-warm Colab GPU, the session attaches and handles initial turns, then fails shortly thereafter with a model-not-found / model-mismatch error reporting that the attached endpoint serves no models (`[]`), stranding the conversation even though the operator just re-entered a warm session.
3. **Incomplete `omp` Harness System & MCP Tool Access:** The `omp` harness invoked by `platodoom` must reliably expose and execute **every tool a model can use on the system**—all applicable built-in local system tools (filesystem inspection/editing, search, shell/bash execution, evaluation, web search, code intelligence, etc.) **and** all configured project and host MCP server tools—uniformly across both `vLLM` and `llama.cpp` serving backends and across the active workflow/access modes.

### 1.2 Core Desired `{functionality}`

1. **Immediate Mid-Response `Esc` Interruption:**
   - At any moment while a model turn is active in the interactive terminal REPL (pre-first-token thinking/prefill, reasoning stream, text token stream, or in-flight tool execution), pressing a lone `Esc` key immediately cuts off the active response, terminates the in-flight turn cleanly, keeps the `platodoom` session and GPU lease alive, and returns the operator directly to a clean REPL input prompt so they can type and submit a new message immediately.
2. **Stable Warm GPU Re-Entry & Continuous Model Availability:**
   - Exiting the `platodoom` terminal and re-entering on an existing warm GPU (whether once or repeatedly) must maintain continuous, uninterrupted access to the loaded model throughout the operator's active session.
   - Re-entered borrower sessions must not lose the model after several minutes of chatting due to stale tunnel URLs, premature keepalive teardowns, unrenewed idle timers, false-positive keepalive probe failures during active inference, or conflated empty-model responses.
   - Whenever a warm endpoint genuinely cannot be recovered (e.g., irreversible cloud VM reclamation), the system must distinguish that condition truthfully instead of surfacing a misleading model-not-found / empty-models mismatch error.
3. **Complete `omp` Harness System & MCP Tool Accessibility:**
   - Every tool a model can use on the host system—all built-in `omp` local/system tools compatible with the active workflow/access mode plus all healthy configured project-scoped and user/host-scoped MCP servers and their tools—must be discoverable, invocable, and executable end-to-end through the `omp` harness during `platodoom` sessions, across both `vLLM` and `llama.cpp` backends.

### 1.3 Strict Scope Boundaries & Non-Goals

- **No Implementation Prescriptions:** This document strictly defines required `{functionality}`, behavioral contracts, state transitions, operational budgets, edge cases, and measurable `{correct required outputs}`. It intentionally omits internal syntax, code scaffolding, and implementation recipes.
- **No Change to Dual-Engine Serving Architecture:** Native `vLLM` and native `llama.cpp` engine delegation (`functional_specification_015.md`) remains intact; zero custom memory/context math may be reintroduced.
- **No Retirement of Native `omp` Harness:** All turns remain routed through the native `omp` harness (`functional_specification_009.md`).
- **No Weakening of Security / Access Boundaries:** Full tool accessibility must preserve existing access-mode boundaries (`read-only`/Plan vs. `confirm-writes` vs. `workspace-write` vs. `full-access`), secret hygiene (preventing host serving credentials from leaking to untrusted tool processes), and explicit trust gates where required.

---

## 2. Empirically Verified Ground Truth & Physical Feasibility

### 2.1 Measured Current-State Defects Driving This Specification

Direct read-only inspection of live runtime telemetry and host state establishes the exact failure phenomena that this specification eliminates:

1. **Escape Interruption Gap:**
   - During interactive turn execution, standard terminal line input is idle and no active keystroke listener watches for bare `Esc` (`0x1B`). Pressing `Esc` during generation produces zero interruption, leaving the operator blocked until the remote completion finishes and allowing stray escape bytes to leak into subsequent terminal input.
2. **Observed Warm GPU Re-Entry Failure Chain:**
   - In live warm-reentry sessions, an initial owner session provisioned a warm Colab GPU serving a `llama.cpp` model, exited cleanly while leaving the warm GPU and background keepalive active, and a second terminal re-entered as a borrower and completed multiple turns successfully before failing on subsequent turns with:
     `Model mismatch at <endpoint>: requested '<model>', but endpoint serves []`.
   - Four compounding lifecycle defects create this failure mode:
     - **Non-renewing idle lifetime:** The background keepalive timer currently tracks elapsed time since initial GPU boot rather than resetting on active borrower leases or active inference requests, causing warm GPUs to expire or tear down even while a re-entered borrower is actively chatting.
     - **False-positive tunnel teardown under load or in-place switch:** The keepalive heartbeat probes against a fixed initial boot model with a short timeout; brief probe misses during long prefills/generations or model switches trigger automatic tunnel re-establishment underneath live borrower sessions.
     - **Frozen borrower endpoint binding:** A re-entered borrower retains a static copy of the initial tunnel URL and never refreshes from updated endpoint metadata when a tunnel rotates or recovers, nor does it wait/re-resolve during transient recovery.
     - **Conflated liveness and empty-model diagnostics:** Server liveness checks do not verify whether the underlying child inference engine process is still alive, and client endpoint probing classifies an empty model list (`[]`) identically to an active wrong-model mismatch, masking engine crashes, unloading states, tunnel resets, or dead runtimes as a cryptic model-not-found error.
3. **Observed `omp` Tool Surface Gap:**
   - On the target host machine, `omp` natively provides 16 default built-in system tools (including `read`, `edit`, `write`, `bash`, `grep`, `glob`, `eval`, `task`, `wait`, `todo`, `web_search`, `lsp`, `ast_edit`, `debug`, plus gated `find` and `ask`) and optional built-in tools, while 16 host MCP servers are configured in standard user-global host MCP configuration files.
   - However, default `platodoom` sessions only surface workspace-local `.platodoom/mcp.json` servers and do not bridge discovered host/user-global MCP servers into `omp`. As a result, when a workspace lacks a dedicated `.platodoom/mcp.json`, the `omp` harness sees zero configured host MCP servers despite 16 servers being installed on the system.

### 2.2 Physical Realities & Feasibility Constraints (Constructive Modeling)

All three capabilities are **`FEASIBLE`**, subject to three physical constraints that the behavioral contracts and budgets below explicitly honor rather than ignoring:

1. **POSIX Byte-Stream Ambiguity Between Bare `Esc` and ANSI Escape Sequences:**
   - Over a Unix TTY byte stream, a lone `Esc` keypress and the prefix byte of arrow keys, function keys, Home/End, PageUp/PageDown, and bracketed paste sequences are identically byte `0x1B`. Distinguishing them in `0 ms` is physically impossible without falsely aborting turns on arrow/scroll input.
   - **Required Design Constraint:** Input detection must enforce a short, bounded escape-sequence disambiguation window (`25–50 ms`) after receiving `0x1B` before classifying the keystroke as a lone `Esc` interrupt. Multi-byte escape sequences arriving within this window must be discarded harmlessly without interrupting the turn.
2. **Local Cutoff Latency vs. Remote WAN Stream Cancellation & Platform Reclamation:**
   - Cutting off local streaming output and returning the operator to the REPL prompt is bounded by local IPC and process-group teardown (`<= 500 ms`), whereas aborting remote token generation across a public HTTPS tunnel (`ngrok` / `cloudflared`) depends on WAN round-trip latency and upstream engine cancellation (`<= 3.0 s`). Local prompt return must never block waiting for slow remote cleanup.
   - Similarly, while local software can guarantee zero self-inflicted teardowns and transparent recovery from transient tunnel rotations or probe stalls, cloud providers (Google Colab) can still forcibly reclaim a VM due to hard quota limits or backend preemption. The system must transparently prevent/recover all recoverable warm-reentry disruptions and fail fast with an unambiguous runtime-reclaimed diagnostic (never `"endpoint serves []"` mismatch) when a cloud VM is irreversibly gone.
3. **Startup Latency & Context-Window Scaling Across Many Host MCP Servers (`16+` Servers):**
   - Eagerly spawning `16+` external stdio/HTTP MCP server processes synchronously on every single conversational turn—or blindly dumping hundreds of full tool JSON schemas into every prompt—would violate interactive latency budgets (adding `10–30 s` per turn) and consume a large fraction of the context window.
   - **Required Design Constraint:** Full system + MCP tool accessibility must expose every healthy configured server and its tools to `omp` without making turn startup proportional to the slowest or broken MCP server. Individual failing, unreachable, or slow MCP servers must be isolated so they never block built-in system tools or healthy MCP servers, and lazy/on-demand schema discovery or bounded startup discovery must keep interactive turn latency within budget while ensuring every healthy server's tools remain discoverable and callable.

---

## 3. Detailed Functional Requirements

### 3.1 Capability 1: Mid-Response `Esc` Interruption in Interactive Terminal REPL

#### 3.1.1 Trigger Scope & Input Classification
- **Active Turn Coverage:** Pressing a lone `Esc` key must interrupt the active turn across every non-prompting phase of a turn:
  1. Initial pre-flight / prefill wait before the first reasoning or text token arrives.
  2. Active reasoning/thinking stream (`reasoning_delta` / `<think>` blocks).
  3. Active assistant response text stream (`token_delta`).
  4. Active in-flight tool execution inside `omp` (e.g., long-running `bash` command, `web_search`, MCP call, or subagent execution).
- **Escape-Sequence Disambiguation:**
  - Receiving `0x1B` followed within the disambiguation window (`25–50 ms`) by additional sequence bytes (such as `[` or `O` from arrow keys, function keys, mouse scroll, or paste sequences) MUST NOT trigger a turn abort.
  - Receiving a lone `0x1B` with no trailing sequence bytes within the disambiguation window MUST immediately trigger turn cancellation.
  - Double-pressing `Esc` rapidly must remain idempotent: it triggers a single clean abort for the active turn and must never exit the REPL or double-cancel a subsequent turn.
- **Interaction with `Ctrl-C`:**
  - `Ctrl-C` during an active turn continues to cancel the active turn and return to the REPL prompt.
  - `Ctrl-C` or `Ctrl-D` while idle at the REPL prompt continues to exit the REPL cleanly with session state persistence and lease release.
  - Pressing `Esc` while idle at the REPL prompt MUST NOT exit the REPL; it is ignored or clears pending line state cleanly without terminating the session.

#### 3.1.2 Cutoff Behavior, Terminal Restoration & Prompt Return
- **Immediate Output Cessation:** Once a lone `Esc` is confirmed, no further streamed reasoning tokens, assistant text tokens, or trailing tool output from the cancelled turn may be printed to the terminal.
- **Visual Formatting Closure:** If a reasoning/thinking visual frame is open at the moment of interruption, the terminal renderer MUST close the frame cleanly before printing the concise interruption notice (e.g., indicating the response was interrupted and returning to the prompt).
- **Guaranteed Terminal Restoration:**
  - Any non-canonical (`cbreak`/`raw`) TTY mode used to observe `Esc` during a turn MUST be restored deterministically to the terminal's exact prior `termios` state before returning to the REPL input prompt, before handing stdin to any interactive tool-approval prompt, and upon any exception or signal exit.
  - Residual buffered bytes from the interrupting `Esc` keystroke must be flushed so the returned REPL prompt starts completely empty and ready for clean typing (no leaked `^[` characters).
- **Interactive Tool-Approval Prompt Coordination:**
  - While an interactive approval prompt (`confirm-writes` or `workspace-write`) is waiting for operator input (`[y/a/n]`), stdin ownership must belong exclusively to the approval prompt (zero competing stdin readers).
  - Pressing `Esc` during an interactive approval prompt MUST cleanly cancel/deny the pending approval and abort the turn (or return safely to the prompt) without hanging or corrupting terminal echo/line-editing.
- **Non-TTY Safety:** When stdin is non-interactive (piped input, headless CI, automated unit tests with injected `input_fn`, or one-shot CLI mode), TTY mode manipulation and background stdin reading MUST be bypassed completely without raising terminal I/O errors.

#### 3.1.3 Process, Transport & Session-State Integrity After Interruption
- **Upstream & Subprocess Cancellation:**
  - Triggering `Esc` MUST propagate abort cleanly to the active `omp` session (RPC abort frame when in RPC mode, followed by deterministic process-group termination if it does not exit within grace bounds) and close the active HTTP/SSE connection so the remote serving engine (`vLLM` or `llama.cpp`) stops decoding and releases its generation slot.
  - Zero orphan `omp` or child tool processes may remain alive after the cancellation teardown window closes.
- **Session & Warm GPU Preservation:**
  - Interrupting a response with `Esc` MUST NOT exit `platodoom`, MUST NOT release the session's active GPU lease, and MUST NOT trigger remote Colab shutdown.
- **Conversation & History Consistency:**
  - After an `Esc` cutoff, the session must remain fully usable for the immediately following user prompt.
  - Transcript and persisted session metadata must record the interrupted/cancelled turn cleanly (including any partial output or completed tool events prior to cutoff, if applicable, without leaving dangling unclosed tool-call records or corrupt JSONL/JSON files that would cause the next turn to fail on OpenAI message-ordering validation).
  - The immediately subsequent user message typed after `Esc` must execute normally with intact conversation continuity.

---

### 3.2 Capability 2: Warm GPU Re-Entry Stability & Continuous Model Availability

#### 3.2.1 Exit & Re-Entry Lease Continuity Contract
- **Owner Exit Leaving Warm GPU Running:**
  - When an interactive session exits normally without explicit `/shutdown`, its individual consumer lease is released while the warm Colab GPU, serving supervisor, and keepalive daemon remain alive and discoverable.
- **Borrower Re-Entry Attachment:**
  - When a new `platodoom` terminal starts and attaches to that warm GPU, it acquires a live borrower lease recorded in the shared lease registry and begins serving against the resident model within the warm-attach latency budget.
- **Activity-Driven Idle TTL (Zero Premature Expiration During Active Chat):**
  - The warm GPU's idle-TTL countdown MUST track **true idle time** (time since the last active lease heartbeat, borrower presence, or completed/in-flight inference request)—NEVER a static wall-clock deadline fixed at original boot time.
  - As long as at least one live owner or borrower lease exists OR recent inference activity has occurred within the idle-TTL window, the keepalive daemon MUST NOT expire, shut down, or unassign the Colab runtime.
  - Only after all live leases are absent AND no inference activity has occurred for the full configured idle-TTL period may the keepalive daemon execute active runtime unassignment.

#### 3.2.2 Keepalive Non-Interference & Tunnel Stability Contract
- **Zero Self-Inflicted Tunnel Teardown Under Load:**
  - Keepalive heartbeats MUST tolerate transient inference saturation (e.g., a large `llama.cpp` or `vLLM` prefill/generation temporarily slowing HTTP probe response) without falsely classifying a healthy busy server as dead.
  - Heartbeat liveness checks MUST verify server/supervisor health rather than rejecting a warm GPU simply because a borrower legitimately switched the resident model to a different alias or because a single probe timed out under active load.
  - Automatic tunnel recovery (Cell 5 re-run) MUST ONLY engage when the public HTTPS tunnel is genuinely unreachable while the Colab kernel and local Port-8000 supervisor remain alive—never while active traffic is flowing cleanly or merely because the loaded model changed.
- **Multi-Session Tunnel Isolation / Anti-Collision:**
  - If an account uses a single-domain tunnel provider (such as free-tier `ngrok` where opening a second tunnel steals or invalidates the first session's hostname), the system MUST prevent a second session or tunnel recovery cycle from silently hijacking or invalidating an actively leased warm GPU's public endpoint without explicit reconciliation or isolated tunnel fallback (e.g., per-session Cloudflare tunnel when a primary ngrok domain is already held by another live session).

#### 3.2.3 Truthful Supervisor Liveness & Empty-Model Differentiation
- **Child Engine Process Liveness Truth:**
  - The Port-8000 supervisor MUST check actual liveness of each backing engine subprocess (`vllm serve` or `llama-server`) when reporting `/v1/models` and `/health`.
  - A crashed or exited child inference engine MUST NEVER be reported as resident or healthy; `/health` must accurately surface the crashed/unloaded engine state and diagnostic tail.
- **Strict Separation of Failure Classes on Pre-Flight & Turn Execution:**
  - Client endpoint probing and turn pre-flight checks MUST explicitly distinguish these five states and never collapse them into a single misleading `"Model mismatch ... endpoint serves []"` message:
    1. **Healthy Match:** Endpoint is reachable and serves the requested model (or valid alias/root match).
    2. **Transient Tunnel Rotation / Re-Establishment:** Owner/daemon metadata shows tunnel recovery in progress or a freshly rotated `endpoint_url` for the same warm GPU session.
    3. **In-Progress Model Switch / Reload:** Supervisor reports an active switch or reload in progress.
    4. **True Model Mismatch:** Endpoint is healthy and serving a non-empty set of *different* model(s) (`served_models` non-empty and none match the requested model).
    5. **Unloaded / Crashed Engine or Dead Runtime:** Endpoint returns `served_models == []` while idle (engine crashed/unloaded) OR tunnel returns `404` / `ERR_NGROK_3200` / connection refused / unreachable.

#### 3.2.4 Deterministic Borrower Re-Resolution & Recovery Before Failing a Turn
- Before failing a warm-attached session's turn on a stale endpoint, tunnel error, or empty model list (`[]`), `platodoom` MUST execute a bounded, deterministic recovery sequence:
  1. **Registry & Owner Metadata Refresh:** Check the owner/daemon's latest persisted endpoint record (and lease record) for an updated `endpoint_url` or active `Provisioning` / tunnel-recovery status. If the tunnel URL rotated, atomically re-bind the session (and `omp` provider configuration) to the fresh live URL and verify the model.
  2. **Bounded Wait During Active Tunnel Recovery or Switch:** If the owner daemon or supervisor explicitly reports tunnel recovery or model switching in progress, wait up to a bounded recovery window with visible status feedback rather than immediately aborting the user's turn.
  3. **Warm Re-Discovery Fallback:** If the previously bound URL is dead (`404` / `ERR_NGROK_3200` / unreachable) and the owner daemon is no longer serving on that URL, attempt bounded warm-endpoint re-discovery for the requested model before failing.
  4. **Engine Crash / Unloaded Recovery or Truthful Fail-Fast:**
     - If the Colab supervisor is reachable and alive on Port 8000 but reports zero resident models (`[]`) because the backing `llama-server`/`vllm` child exited or unloaded unexpectedly, the system MUST either surface the exact supervisor crash diagnostic or execute a bounded reload/fail-fast decision—never looping silently or blaming the user with an unexplained `"endpoint serves []"` mismatch.
     - If the underlying Colab VM was genuinely terminated/unassigned or is permanently unreachable, mark the stale attachment offline cleanly and report an explicit, actionable diagnostic stating why the warm GPU is gone and how the next turn or command will re-provision.

---

### 3.3 Capability 3: Complete `omp` Harness System & MCP Tool Accessibility

#### 3.3.1 Universal Built-In System Tool Surface
- Across all Build workflow modes (`confirm-writes`, `workspace-write`, `full-access`), the `omp` harness invoked by `platodoom` MUST preserve full, unobstructed access to every built-in local/system tool supported by the installed `omp` binary for the session's execution mode—including without artificial stripping:
  - **Filesystem & Codebase Tools:** `read`, `edit`, `write`, `grep`, `glob`, `ast_edit`, `lsp`.
  - **Shell & Execution Tools:** `bash` (local host shell execution in the session's working directory and configured `--add-dir` workspace roots), `eval`, `debug`.
  - **Orchestration, Search & Planning Tools:** `task`, `wait`, `todo`, `web_search`.
  - **Optional / Gated Built-In Tools:** When explicitly enabled by configuration or user request (and compatible with session runtime flags), optional built-in tools must remain accessible; incompatible tools (e.g., interactive-only or judge-only tools when unavailable) must be surfaced transparently rather than crashing the entire turn.
- **Read-Only / Plan Mode Enforcement:** When `workflow_mode=plan` or `access_mode=read-only`, the tool surface MUST remain strictly bounded to read-only inspection tools (`read`, `grep`, `glob`) with file-mutating tools, shell mutation, and external MCP mutation disabled.

#### 3.3.2 Full Discovery & Bridging of All Configured MCP Servers (Project + User/Host-Global)
- **Unified MCP Discovery Scope:** In all Build modes (`confirm-writes`, `workspace-write`, `full-access`), unless MCP is explicitly disabled by the operator, the `omp` harness MUST have access to **all configured MCP servers on the system**, spanning both:
  1. **Workspace / Project-Scoped MCP Configurations** (e.g., project `.mcp.json`, `.omp/mcp.json`, `.platodoom/mcp.json`, `.gemini/mcp.json`, `.cursor/mcp.json`, `.claude/mcp.json`).
  2. **User / Host-Global MCP Configurations** (e.g., `~/.platodoom/mcp.json`, `~/.omp/agent/mcp.json`, `~/.gemini/config/mcp_config.json`, `~/.gemini/antigravity/mcp_config.json`, `~/.gemini/antigravity-ide/mcp_config.json`, `~/.gemini/antigravity-cli/mcp_config.json`, `~/.cursor/mcp.json`, `~/.claude.json`).
- **Deterministic Precedence & Non-Destructive Materialization:**
  - Project-scoped definitions take precedence over user-global definitions on server-name collision; duplicate server entries across mirrored host config files must be deduplicated deterministically by server name.
  - Bridging host and workspace MCP servers into `omp` MUST NEVER overwrite, corrupt, or delete preexisting user-authored `.mcp.json`, `.omp/mcp.json`, or host config files, and any ephemeral bridge files must be cleaned up cleanly even on `Esc` abort or crash.
- **Fault Isolation Across MCP Servers:**
  - If one or more configured MCP servers fail to boot, time out, lack credentials, or crash, that failure MUST be isolated to the affected server(s) with concise diagnostic visibility.
  - A broken or slow MCP server MUST NEVER prevent built-in system tools (`bash`, `read`, `write`, `edit`, `grep`, `glob`, etc.) or any other healthy MCP server from being discovered and executed by `omp`.
- **Security & Secret Hygiene:**
  - Stdio MCP server child processes MUST continue to receive sanitized host environments (scrubbing serving/cloud secrets unless explicitly declared in that server's own `env` config) and preserve project-scoped untrusted-stdio trust checks and HTTP metadata-IP SSRF protections.

#### 3.3.3 Dual-Engine Tool-Calling Parity (`vLLM` AND `llama.cpp`)
- Tool definitions, tool-call generation, streaming tool-call deltas, and tool-result round-trips MUST work identically and reliably through `omp` regardless of whether the active Colab GPU is serving via:
  - **Native `vLLM`** (e.g., FP8 / NVFP4 / BF16 safetensors checkpoints), OR
  - **Native `llama.cpp` (`llama-server`)** (e.g., GGUF checkpoints with Jinja chat-template tool formatting).
- Specifically, for both engines:
  - OpenAI-compatible `tools`, `tool_choice`, structured `tool_calls` (with valid tool call IDs, names, and JSON arguments), and subsequent `role: "tool"` result messages MUST round-trip cleanly without HTTP 400 schema rejections, dropped arguments, raw unparsed `<tool_call>` leaks into assistant text, or lost multi-step tool loops.
  - Both single tool calls and multi-step chained tool calls (e.g., calling `bash` or an MCP tool, inspecting the result, then calling another tool or synthesizing the final reply) MUST complete reliably within a single turn.

#### 3.3.4 Access-Mode, Approval & Model-Awareness Alignment
- **Authoritative Access-Mode Matrix:**

| Active Mode | Built-In Read/Search (`read`, `grep`, `glob`) | Built-In Write/Edit (`write`, `edit`, `ast_edit`) | Shell / Exec (`bash`, `eval`, `debug`) | Configured MCP Tools (Project + Host) |
| :--- | :--- | :--- | :--- | :--- |
| **Plan (`read-only`)** | Auto-approved | Disabled | Disabled | Disabled |
| **Build (`confirm-writes`)** | Auto-approved | Interactive approval (`y` / `a` / `n`) | Interactive approval (`y` / `a` / `n`) | Accessible; governed by interactive approval |
| **Build (`workspace-write`)** | Auto-approved | Auto-approved in workspace | Interactive approval (`y` / `a` / `n`) | Accessible; governed by approval policy |
| **Build (`full-access` / `--yolo`)** | Auto-approved | Auto-approved | Auto-approved | Accessible & auto-approved |

- **Truthful Model Capability Awareness:**
  - In Build modes, the system context provided to the model via `omp` MUST truthfully reflect its live access to local workspace files, system/shell tools, and available MCP tools so the model does not falsely refuse or deny having access to the host system when asked to inspect files or invoke tools.
  - Approval denials by the user (e.g., selecting `n`) must cleanly return a denial result to the model without crashing the turn; approvals (`y` once or `a` for session) must execute the tool immediately and persist session-scoped approvals across subsequent turns until mode switch or session reset.
- **Working Directory & Multi-Root Parity:**
  - Tools executed by `omp` must operate in the session's active working directory (`cwd`) and respect any additional workspace roots added via `--add-dir` / `/dirs`.

---

## 4. External Interface & User-Experience Contract

### 4.1 Interactive REPL Controls & Output
- **During Active Generation / Tool Execution:**
  - Pressing `Esc` immediately stops streamed output, closes any active reasoning box cleanly, prints a concise single-line interruption status (e.g., `[platodoom] Response interrupted (Esc).`), and renders the active REPL prompt immediately on the next line.
  - The operator can immediately type their next message and press `Enter` without restarting `platodoom` or re-selecting a model.
- **During Warm GPU Re-Entry & Mid-Session Recovery:**
  - On startup re-entry against a warm GPU, the session banner displays the attached warm GPU status, active model, engine (`vllm` or `llama.cpp`), and role cleanly.
  - If a transient tunnel recovery or endpoint URL refresh occurs mid-session, the REPL displays a brief, transparent status notice (e.g., refreshing warm endpoint URL / waiting for tunnel recovery) and completes the turn seamlessly rather than aborting with a raw `"Model mismatch ... endpoint serves []"` error.
  - If a warm GPU is genuinely and irreversibly lost, the error message explicitly states the true cause (e.g., remote Colab runtime disconnected/unassigned or backing engine exited with diagnostic excerpt) rather than reporting a model mismatch against `[]`.
- **Tool Visibility & Diagnostics:**
  - Every tool invocation (built-in or MCP) displays its live tool-call badge (`[tool:<name>]`) and concise execution result summary (`[result:<name>]` or `[result:<name> ERROR]`).
  - MCP availability/diagnostics (e.g., `/mcp` or session capability introspection) accurately reflect the bridged project and host MCP servers visible to `omp`, clearly surfacing any individual server that failed initialization without hiding healthy servers.

---

## 5. Operational & Performance Budgets

All operational budgets below are mandatory runtime envelopes evaluated under realistic host and live-Colab conditions:

| Metric / Operational Envelope | Mandatory Budget | Scope & Measurement Basis |
| :--- | :--- | :--- |
| **`Esc` Disambiguation Window** | `25 ms – 50 ms` | Window after receiving `0x1B` to distinguish lone `Esc` from multi-byte ANSI sequences (arrows/function/paste keys). |
| **Local `Esc` Cutoff -> Clean REPL Prompt Return** | `<= 500 ms` (p95) | Wall-clock elapsed from lone `Esc` keypress to cessation of streamed output, terminal mode restoration, and ready REPL input prompt. |
| **Cancelled `omp` Process-Tree Teardown** | `<= 2.0 s` hard ceiling | Zero surviving `omp` or descendant tool processes after `Esc` abort; remote HTTP/SSE socket closed within `<= 500 ms`. |
| **Remote Slot Cancellation Propagation** | `<= 3.0 s` over WAN | Upstream `vLLM` / `llama.cpp` generation stops decoding after client socket closure so the next user message does not stall behind the aborted generation. |
| **Warm GPU Re-Entry Attach Latency** | `<= 1.0 s` (p95) | Time from re-entering `platodoom` to live warm-GPU verification and REPL readiness when target model is already resident. |
| **Active-Session Warm Stability Window** | `>= 100%` retention while leased/active (zero idle-TTL expiry during active use) | Idle-TTL clock MUST reset on active leases and inference turns; no upper wall-clock cap from initial boot while actively used (subject only to Colab platform hard runtime limits). |
| **Keepalive Probe Fault Tolerance** | No tunnel teardown on single probe miss or active inference saturation | Requires confirmed sustained tunnel failure (`>= 3` consecutive non-busy failures with verified alive kernel) before triggering tunnel recovery; never tears down due to model alias switch. |
| **Stale Borrower URL Re-Bind Latency** | `<= 1.5 s` (when owner registry already holds fresh URL) | Time for a borrower session to detect a rotated tunnel URL from registry/owner state, re-verify `/v1/models`, sync `omp` provider config, and proceed with the user's turn. |
| **Bounded Wait During Active Tunnel Recovery / Switch** | `<= 35 s` bounded cap | Maximum wait when owner daemon explicitly reports tunnel re-establishment or switch in progress before failing fast with truthful diagnostic. |
| **MCP Discovery & Bridge Materialization Overhead** | `<= 250 ms` local config merge/dedup | Local discovery, deduplication, and non-destructive bridge preparation across all project + host MCP configs (`16+` servers). |
| **Per-Turn Tool Readiness Latency (With `16+` Host MCPs)** | Built-in tools ready in `<= 2.0 s`; per-MCP server boot isolated with bounded timeout | Unhealthy or slow MCP servers MUST NOT add unbounded blocking delay to turns that only use built-in tools or healthy MCP servers. |
| **Orphan / Leak Ceiling** | `0` leaked processes, `0` uncleaned temp bridge files, `0` corrupted TTY states | Verified across repeated `Esc` interrupts, repeated warm exits/re-entries, and multi-tool turns. |

---

## 6. Edge Cases, Failure Modes & Fail-Fast Invariants

### 6.1 Capability 1 Edge Cases (`Esc` Interrupt)
1. **Arrow Keys / Scroll / Bracketed Paste During Streaming:** Pressing Up/Down/Left/Right, PageUp/PageDown, Home/End, or pasting text while tokens stream sends `0x1B` prefixes; NONE of these may falsely abort the turn.
2. **`Esc` Before First Token (Slow Prefill / Thinking Start):** Pressing `Esc` 200 ms after hitting Enter—before any token or RPC event has arrived from Colab—must still immediately cancel the turn and return cleanly to the prompt.
3. **`Esc` Mid-Tool Execution (e.g., Long `bash` Sleep or Slow MCP Call):** Pressing `Esc` while `omp` is executing a local tool must terminate the `omp` process group and its child tool process cleanly within the `2.0 s` hard ceiling without hanging.
4. **`Esc` During Open `<think>` / Reasoning Box:** Interrupting mid-thought must emit the closing frame border, flush stdout, and leave terminal colors reset (`\033[0m`).
5. **`Esc` During Interactive Approval Prompt:** Pressing `Esc` at a `[y/a/n]` approval prompt must never deadlock `omp` RPC or cause dual-reader character loss; it cleanly cancels/denies the request and restores canonical terminal input.
6. **Rapid Repeated `Esc` Presses:** Tapping `Esc` 3–5 times rapidly during a turn must produce one clean cancellation and leave zero stray escape bytes on the next REPL prompt line.
7. **Immediate Follow-Up Message After `Esc`:** Typing and submitting a new message immediately after `Esc` must succeed cleanly with intact conversation state (no broken alternating user/assistant/tool message sequence, no locked `omp` session file).
8. **Non-TTY / Piped / Headless Execution:** Running `platodoom` with piped stdin, redirected input, or automated test harnesses must never raise `termios` / `isatty` errors or swallow piped lines.

### 6.2 Capability 2 Edge Cases (Warm GPU Re-Entry Stability)
1. **Multiple Sequential Exit / Re-Entry Cycles:** Exiting and re-entering `platodoom` 3+ times in succession against the same warm GPU must reliably re-attach and keep serving every time without accumulating stale/dead leases or dropping the model.
2. **Owner Exits -> Borrower Chats Past Original Boot TTL:** Session A boots at `t=0` and exits at `t=20m`; Session B re-enters at `t=21m` and chats through `t=75m`. Because Session B holds an active lease and sends turns, the keepalive daemon MUST NOT shut down the GPU at `t=60m`.
3. **Borrower Chats Through Heavy Inference Prefill:** While Session B sends a long prompt on `llama.cpp` or `vLLM` causing `/v1/models` latency spikes `> 5 s`, the keepalive daemon MUST NOT misinterpret busy inference as tunnel death or restart Cell 5 mid-generation.
4. **Borrower Performs In-Place `/model` Switch on Warm GPU:** If a borrower switches the warm GPU to a new compatible model, the keepalive daemon MUST NOT treat the new model alias as a probe failure against the original boot alias and MUST NOT tear down the tunnel.
5. **Genuine Transient Tunnel Drop & URL Rotation:** If the public tunnel drops while the Colab kernel and Port-8000 supervisor are still healthy and Cell 5 publishes a rotated endpoint URL, the re-entered borrower MUST pick up the rotated URL on its next turn (without requiring exit/restart) and complete the turn normally.
6. **Second Session Booting Another GPU While Warm GPU Is Active:** Launching a second GPU session (e.g., `--new-gpu` or a different model requiring a second Colab instance) MUST NOT silently hijack or knock offline the first warm GPU's public tunnel URL without clean isolation or reconciliation.
7. **Backing Engine Subprocess Crash (`llama-server` or `vllm serve` Dies While Supervisor Stays Up):** Port-8000 `/v1/models` and `/health` MUST detect that the child process is dead, stop advertising a phantom resident slot, and surface the child engine's real crash diagnostic rather than returning an unexplained `"Model mismatch ... endpoint serves []"`.
8. **Irreversible Colab VM Preemption / Disconnect:** If Google Colab terminates the backend VM (`ERR_NGROK_3200` / dead kernel / unassigned runtime), the session MUST mark the stale warm attachment offline immediately and output an explicit, truthful runtime-offline diagnostic instead of reporting a model-not-found mismatch.

### 6.3 Capability 3 Edge Cases (`omp` Tool Accessibility)
1. **Zero Workspace `.platodoom/mcp.json`, Populated Host MCP Configs:** Even when a workspace contains no `.platodoom/mcp.json`, all healthy host-configured MCP servers must be discovered and accessible to `omp` in Build modes.
2. **Preexisting Workspace `.mcp.json` / `.omp/mcp.json` Present:** Bridging additional host or `.platodoom` MCP servers MUST preserve all preexisting workspace MCP definitions untouched and restore workspace files cleanly after the turn.
3. **Mixed Healthy & Broken MCP Servers:** If 1 of `N` configured host MCP servers has a missing binary, invalid auth, or hangs on startup, the remaining `N - 1` healthy MCP servers and all built-in system tools (`bash`, `read`, `write`, `edit`, `grep`, `glob`, etc.) MUST remain fully usable with explicit diagnostic reporting for the broken server.
4. **Built-In Tool Execution Across Both Serving Engines (`vLLM` & `llama.cpp`):** Tool calling (`bash`, `read`, `write`, `edit`, `grep`, `glob`, MCP tool invocation, and multi-step tool chains) MUST succeed cleanly against both `vLLM` and `llama.cpp` endpoints without malformed arguments, raw tool-tag leaks, or protocol errors.
5. **Approval Denial & Session-Scoped Approval Persistence:** Denying a tool call in `confirm-writes` or `workspace-write` returns a clean denial result so the model can respond gracefully; approving a tool for the session avoids redundant re-prompts for that tool across subsequent turns while resetting on mode switch (`/plan` <-> `/build`).
6. **Plan Mode Isolation:** Switching to `/plan` (`read-only`) immediately strips write/edit/bash/MCP mutation capabilities even when host MCP servers exist on the machine; switching back via `/build` immediately restores full built-in + MCP tool access.
7. **Concurrent / Multi-Session Isolation:** Two concurrent `platodoom` sessions running in the same workspace must not race or clobber each other's temporary MCP bridge configs or `omp` model registries.

---

## 7. Objective `{correct required outputs}` & `{sufficient}` Verification Criteria

In strict adherence to `LANGUAGE.md`, implementation is `{sufficient}` ONLY when **every** observable `{correct required outputs}` criterion below is empirically verified against live runtime execution with zero `{errors}`:

### 7.1 Capability 1 — `Esc` Mid-Response Interruption
- **CRO-1.1 (Mid-Stream Cutoff):** Pressing bare `Esc` during active reasoning/text streaming halts output within `<= 500 ms`, closes any open reasoning box cleanly, prints an interruption confirmation, restores canonical TTY echo/editing, and returns immediately to a clean REPL prompt with zero stray escape characters.
- **CRO-1.2 (Pre-First-Token & Mid-Tool Cutoff):** Pressing bare `Esc` prior to first token or during an active long-running tool execution cancels the in-flight `omp` process group within `<= 2.0 s` with `0` leaked child processes.
- **CRO-1.3 (Escape-Sequence Non-Interference):** Sending arrow-key and multi-byte ANSI escape sequences (`\x1b[A`, `\x1b[B`, etc.) during active streaming causes `0` false turn interruptions.
- **CRO-1.4 (Immediate Post-Interrupt Continuity):** Submitting a new user prompt immediately after an `Esc` interruption succeeds cleanly on the same warm GPU session with intact conversation history and zero session-lock or message-ordering `{errors}`.
- **CRO-1.5 (Approval Prompt & Non-TTY Safety):** `Esc` during interactive tool approval cleanly cancels without hanging or breaking TTY state; non-TTY / piped invocations run without terminal I/O `{errors}`.

### 7.2 Capability 2 — Warm GPU Re-Entry Stability
- **CRO-2.1 (Sustained Multi-Turn Warm Re-Entry):** Exiting an interactive `platodoom` session and re-entering on the warm GPU attaches in `<= 1.0 s` and completes sustained multi-turn conversation (across repeated turns and multiple exit/re-entry cycles) with `0` occurrences of `Model mismatch ... endpoint serves []`.
- **CRO-2.2 (Activity-Extended Idle TTL):** A re-entered borrower session actively chatting past the original boot timestamp's initial TTL interval stays online uninterrupted; idle unassignment occurs only after true inactivity with zero live leases.
- **CRO-2.3 (Keepalive Resilience Under Load & Model Switch):** Heavy inference load and legitimate in-place model switches by a borrower cause `0` false-positive keepalive tunnel teardowns.
- **CRO-2.4 (Transparent Tunnel Rotation Recovery):** When the warm GPU's public tunnel URL rotates during an active borrower session, the borrower automatically detects the updated URL from live metadata within `<= 1.5 s` (or bounded recovery wait) and completes the next turn without operator restart.
- **CRO-2.5 (Truthful Failure Classification):** Simulated or real backing-engine process death (`llama-server` / `vllm serve` crash) and hard Colab VM termination produce explicit, accurate engine-crash or runtime-offline diagnostics—never a phantom healthy slot or a misleading `"Model mismatch ... endpoint serves []"` error.

### 7.3 Capability 3 — Complete `omp` Harness Tool Accessibility
- **CRO-3.1 (Built-In System Tools End-to-End):** In Build modes, the `omp` harness successfully discovers and executes core local system tools (filesystem `read`/`write`/`edit`, `grep`/`glob`, `bash` shell execution, and additional built-in tools) within the session workspace, honoring access-mode approval rules.
- **CRO-3.2 (Project & Host MCP Tools End-to-End):** All healthy configured project-scoped and host/user-global MCP servers on the system are discovered, bridged non-destructively without clobbering existing config files, and callable through `omp` in Build modes—even when `<workspace>/.platodoom/mcp.json` does not exist.
- **CRO-3.3 (Dual-Engine Tool Parity):** Built-in system tools and MCP tool calls round-trip cleanly through `omp` against both native `vLLM` and native `llama.cpp` serving endpoints (including multi-step chained tool calls) with zero malformed tool-call errors or raw tag leakage.
- **CRO-3.4 (Fault Isolation & Security Invariants):** Introducing an unhealthy/unresponsive MCP server does not block built-in tools or healthy MCP servers and surfaces a clear diagnostic; switching to `/plan` (`read-only`) cleanly disables mutating tools and MCP calls; host serving secrets remain scrubbed from stdio MCP child environments.

### 7.4 Explicit `{insufficient}` Disqualifiers
Any deliverable exhibiting any of the following is automatically classified `{insufficient}` per `LANGUAGE.md`:
- Pressing `Esc` requires waiting for the current token/tool batch to finish, leaves the terminal in raw/no-echo mode, leaks `^[` into the next prompt, or kills the whole `platodoom` session.
- Arrow keys or scroll events during streaming falsely cancel the active response.
- Re-entering a warm GPU still fails after several minutes with `Model mismatch ... endpoint serves []`, or silently expires on a boot-relative timer while a borrower is actively chatting.
- `omp` can only run built-in tools while ignoring host-configured MCP servers, or fails tool calling on `llama.cpp` while only passing on `vLLM` (or vice versa).
- Verification relies solely on mocked/synthetic unit tests without confirming real runtime behavior against the live terminal TTY, live warm-reentry lifecycle, and live `omp` tool execution.
