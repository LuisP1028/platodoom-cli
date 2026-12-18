# Recommended Minimal-Token Chain-of-Thought-First Log Filters for `myCastle` AFK RSI

**Status:** Design & Filter Reference (Documentation Only — Not Yet Merged into `main`)  
**Source Prototype Branches (Preserved Intact for Later Implementation):**
- `myCastle`: branch `agent/plan-20261218T171021-297-d6lr` (`67ef4d9` — `rsi/distill.mjs`, `rsi/gemini-api-runner.mjs`, `rsi/score.mjs`, `rsi/qwen-coalesce.mjs`)
- `platodoom-cli`: branch `agent/plan-20261218T171021-297-d6lr` (`bc81ba2` — `platodoom/rsi/distill.py`, `platodoom/rsi/score.py`, `platodoom/rsi/qwen_coalesce.py`)

---

## 1. Plain-English Summary

When `myCastle` RSI scores a session today, it feeds **raw logs** (`transcript_full.jsonl` + raw `.sandcastle/logs/*.log` + `diff.patch`) into Gemini up to a `3.2 MB` limit. Measurements on live `2026-12-17` / `12-18` runs show **90%–99% of those bytes are noise** (shell execution trace trees, per-token streaming JSON wrappers, plain-text stdout echoes, raw file dumps, and repeated system prompts). Heavy runs (`3.51 MB` `platodoom-chat-828e2a61`, `3.69 MB` `ma74-stack-implementer`) blow past the `3.2 MB` cap.

The recommended solution is a **single-pass, local, deterministic filter (`0` LLM calls, strictly read-only on raw logs)** that converts any raw conversation or Sandcastle Blackboard run into a compact **Chain-of-Thought-First Distilled View** (`<= 100 KB`, **`90%–99%` smaller**) before any scorer sees it:

- **Keep 100% of the model's thinking (`thinking` / `thought`)** verbatim (after redacting secrets).
- **Keep short 1-line anchors** for user intent, every tool call + outcome/error, masked shell errors, turn cancellations, short assistant reply previews + length stats, and concise Blackboard decisions.
- **Strip 100% of raw bloat** (`toolResult.details.trace`, SSE streaming wrappers, plain-text stdout echoes, full file reads, DOM/HTML/base64 blobs, telemetry chatter, repeated system prompts, and duplicate raw `.sandcastle/logs/*.log` when a linked brain transcript exists).

### Critical Design Rule: Why "Thinking-Only" Fails
Real logs prove models frequently emit **zero** `thinking` text on error steps and follow-up turns:
- `platodoom-chat-828e2a61`: **110 of 127 steps (`86.6%`)** have `0 bytes` of `thinking`, including the browser approval crash, tool denials, `jq` errors, and 30× HTTP 429 retries.
- `platodoom-chat-858a795f`: **15 of 19 tool steps** and **all 4 final turns** have `0 bytes` of `thinking`.

Because `trust-anti-reward-hacking-scorer`, `efficiency-scorer`, `task-compliance-scorer`, `skill-attribution-scorer`, and `verbosity-scorer` need to see errors, loaded skills, and final answers even when thinking is absent, the filter **never drops zero-thinking steps** — it pairs `100%` of Chain-of-Thought blocks with minimal structured anchors.

---

## 2. What to Strip (`100%` Removed Bloat)

| Bloat Category | Exact Raw Fields / Patterns Stripped | Measured Real Impact |
| :--- | :--- | :--- |
| **`omp` execution traces & details** | Entire `toolResult.details` object (`details.trace`, `details.response`, `details.displayContent`, internal runner timing dicts) | **`88.2%`** (`3.10 MB` of `3.51 MB`) in `platodoom-chat-828e2a61` |
| **Streaming transport & JSON envelopes** | Per-token `step_update` JSON framing, `conversation_id`, `trace_id`, `responseId`, `parentId`, `ttft`, `duration`, `usage`, `contextSnapshot`, `attribution`, `model_usage`, and `omp` `custom` records (`system-prompt-digest`, `date-cwd-reminder`, `session_exit`, `tool_execution_start`) | `15–69 KB` per `platodoom` session; hundreds of KB in Qwen logs |
| **Plain-text stdout echoes & host chatter** | Interleaved non-JSON `[thought]` / tool-echo lines in `.sandcastle/logs/*.log`, `GetG1Credits`, `ECONNREFUSED` local provider warnings, `Starting MCP server`, `MCP prompt refresh`, ANSI escape codes | `217–348 KB` per Sandcastle `.log` |
| **Duplicate raw Gemini `.sandcastle/logs/*.log`** | When a Gemini Sandcastle `.log` links via `conversation_id` to `~/.gemini/antigravity-cli/brain/<cid>/.../transcript.jsonl`, **never** feed the raw `.log` to scorers (Gemini `.log` files hold **`0 B`** of thinking; all thinking lives in `PLANNER_RESPONSE.thinking` inside the brain transcript) | Eliminates `542–905 KB` redundant file per Sandcastle run |
| **Raw tool outputs & binary blobs** | Full `bash` stdout/stderr dumps, full file contents from `read`/`read_file`/`view_file`, full `grep`/`glob` listings, HTML/DOM/aria snapshots, `data:image/...;base64,...` strings (replaced with `[omitted base64 image]`), full MCP JSON tool schemas | `250 KB–2+ MB` per run |
| **Repeated system boilerplate** | `<workspace_compass>...</workspace_compass>`, `<system-reminder>...</system-reminder>`, Jinja `chat_template` blocks (`{% for/if/set ... %}` > 200 chars), repeated system prompts | `10–50 KB` per session |

---

## 3. What to Keep (6 High-Signal Elements in Chronological Order)

1. **Compact Session Header (`10` metadata fields, `<= 12` cap):**
   `session_id`, `source`, `model_used`, `engine`, `workspace_path`, `agent_role`, `timestamps`, `loaded_skills` (paths only), `raw_sources` (`primary`, `blackboard`, `events`, `omp_logs` count), and `stats` (turns, steps, tools, edits, thinking blocks, errors, masked errors, collapsed retries, secrets redacted).
2. **User Turn Intent Anchors (`[T<turn> | L<line>] USER:`):**
   Redacted request text capped at **`1,200` chars**, with explicit truncation pointer `[... truncated <N> bytes; raw: <path>:L<line>]`.
3. **100% Coalesced Chain-of-Thought (`[T<turn>.S<step> | L<line>] THINKING:`):**
   - Preserved **verbatim** (post-redaction, never truncated) in exact chronological order.
   - Streaming deltas (Qwen `step_update.thought`) coalesced contiguously and **flushed at every tool/text/result boundary** so separate steps never glue together.
   - For Antigravity brain transcripts: stream compact `transcript.jsonl` (`~4×` faster) and lazily hydrate any truncated `thinking` field from `transcript_full.jsonl` only when needed.
4. **Minimal 1-Line Tool Action & Error Anchors (`[T<turn>.S<step> | L<start>->L<end>] TOOL ...`):**
   - Terse tool summary (max `110–140` chars): file path + line range for read/edit/write, intent label or collapsed command for `bash`, language + intent for `eval`, pattern/path for `grep`/`glob`, query/URL for `web_search`/`fetch`, server/tool for MCP.
   - Outcome status: `ok`, `DENIED`, `TIMEOUT`, `ABORTED`, `ERROR: <single concise diagnostic line <= 180 chars>`, or `MASKED_ERROR[<category>]: <concise line>`.
   - Explicit turn termination & corrupt tail markers:
     - `[T<turn> | L<line>] TURN_TERMINATED: stopReason=<aborted|error> error="<redacted>"`
     - `[TRUNCATED_JSONL_TAIL at L<line>; raw: <path>]` (never crash extraction on a partial/corrupt JSONL line after Esc/Ctrl-C/kill).
5. **Bounded Assistant Reply Preview (`[T<turn> | L<line>] ASSISTANT (chars=<N>, lines=<M>):`):**
   - Always records exact total `chars` and `lines` (for `verbosity-scorer`).
   - Head + tail excerpt when longer than cap:
     - Prototype tuned defaults to **`100` head / `30` tail chars** so medium `platodoom` sessions (`858a795f`, `501a5205`) stay strictly `>= 90%` reduced (`600/200` dropped them to `85.5%` / `87.8%`).
     - *Recommendation for later implementation:* Consider `300/100` or `600/200` for Sandcastle / heavy runs (where replies are tiny vs multi-MB raw logs) and tighter caps only on short chats if strict `>= 90%` is desired everywhere.
6. **Concise Sandcastle Blackboard Decisions (`## Blackboard Coordination Decisions` — Sandcastle Only):**
   - From `*-blackboard.json`: `run_id`, `participants`, up to `25` `fileClaims` (scope capped at `160` chars), and up to `60` `entries[]` (`[seq=<N> <type> <sender>-><target>]: <redacted content <= 280 chars>`).
   - From `*-events.ndjson`: up to `40` key state transitions matching `blocked`, `resolved`, `done`, `failed`, `error`, `finding`, `request`, `handoff`, `decision`, or `complete` (capped at `200` chars each).

---

## 4. Specialized Filter Sub-Rules

### A. Pipe-Masked Error Detection (`12` Categories + Benign Whitelist)
Shell commands piped to `tail`/`head` (e.g., `pip3 install bleak 2>&1 | tail -5`) exit with `0` (`isError=false`) even when the upstream command failed. When `isError=false`, inspect bounded output (`<= 24 KB` head+tail) on active tools (skipping passive file-read/grep/edit tools so source-code text never false-triggers):

| Category | Matched Signatures |
| :--- | :--- |
| `pep668` | `externally-managed-environment`, `peps.python.org/pep-0668` |
| `ensurepip` | `ensurepip ... (non-zero exit\|error\|failed\|status 1)` |
| `python_traceback` | `Traceback (most recent call last):` (extracts final exception line) |
| `http_429` | `HTTP/... 429`, `429 Too Many Requests`, `status=429`, `rate limit exceeded`, `search usage limit reached` |
| `anti_bot` | `title: Client Challenge`, `Just a moment...`, `verify you are human`, `cf-chl-`, `captcha required`, `cloudflare`, `bot detection` |
| `http_403` | `HTTP/... 403`, `403 Forbidden`, `status=403`, `access forbidden`, `upgrade your plan`, `membership required` |
| `http_401` | `HTTP/... 401`, `401 Unauthorized`, `invalid api key`, `authentication failed` |
| `http_5xx` | `HTTP/... 500/502/503/504` |
| `bg_job_missing` | `Nothing to wait for: no background job`, `Yield queue entry became stale` |
| `timeout` | `Command timed out`, `timed out after <N>`, `ETIMEDOUT`, `TimeoutError`, `ReadTimeout` |
| `jq_parse` | `jq: parse error:`, `jq: compile error:` |
| `cli_usage` | `Unexpected value:`, `unrecognized option`, `invalid option --`, `unknown flag:`, `Command exited with code 64/2` *(skipped for single benign probes: `which`, `command -v`, `type`, `test`, `[`, `pgrep`, `ls`, `grep`, `rg` without pipes/chains)* |

### B. Consecutive Identical Retry Collapse
If `>= 3` consecutive tool events share the same `(tool_name, error_status_key)` with no intervening `THINKING` block, keep the **first** and **last** event verbatim and replace the middle `K` repeats with:
```text
[REPEATED <K>x: <tool> -> <status>, L<first>-L<last>]
```

### C. Mandatory Pre-Scorer Secret Redaction & Fail-Fast Gate
Before writing `distilled/<session_id>.md` (`0o600` permissions) or sending context to a scorer:
1. Redact all **6 secret classes** with `[REDACTED_SECRET]` (skipping safe sentinels like `null`, `UNSET`, `<set>`, `[REDACTED_SECRET]` and safe key suffixes like `_path`, `_count`, `_url`, `_sha256`):
   - PEM private key blocks (`-----BEGIN ... PRIVATE KEY-----`)
   - Database/HTTP credential URIs (`postgres://user:PASS@host` → preserves scheme/user/host)
   - URL query secrets (`?api_key=...`, `&token=...`) & CLI auth flags (`-u user:PASS`)
   - JSON/env/header assignments (`password`, `api_key`, `bearer_token`, `NEO4J_PASSWORD`, `x-api-key`, etc.)
   - Prose-pasted credentials (`API key: ...`, `password is ...`, `<token> --- my shodan api key`)
   - Typed tokens (`sk-plato-*`, `sk-*`, `hf_*`, `gh*_*`, `github_pat_*`, `AIza*`, `ya29.*`, `xox*`, `AKIA*`, `Bearer/Basic ...`)
2. **Second-pass literal propagation:** Any high-entropy secret literal discovered in a labeled context (e.g., a user-pasted key) is scrubbed everywhere else in the document even if echoed later without a label.
3. **Fail-fast canary (`assertNoUnredactedSecrets`):** Scans the completed buffer before writing; if any high-confidence secret pattern survives, aborts write and throws `SecretRedactionError`.

---

## 5. Scorer Wiring Contract (No Changes to the 10 `myCastle/scorers/*.md` Rubrics)

When `session.distilled_path` is present:
- **`myCastle/rsi/gemini-api-runner.mjs` (`buildGeminiSessionContext`):** Load **only** `distilled_path` + `diff_path` (never attach raw `transcript_full_path`, raw `transcript_path`, or raw `sandcastle_log_path`).
- **`myCastle/rsi/score.mjs` (`renderScorerPrompt`, `renderCombinedSessionScorerPrompt`):** Bind `{{TRANSCRIPT_PATH}}` → `distilled_path`, `{{TRANSCRIPT_FULL_PATH}}` → `"none"`, `{{SANDCASTLE_LOG_PATH}}` → `"none"`. Raw file paths + `L<n>` line pointers live inside the distilled file header for on-demand drill-down.

---

## 6. Verified Live Compression Benchmarks (Measured on Real `2026-12-17` / `12-18` Logs)

| Session / Sandcastle Run | Raw Size (~Tokens) | Distilled Size (~Tokens) | Reduction | Single-Pass Time (Node / Py) |
| :--- | :---: | :---: | :---: | :---: |
| `platodoom-chat-858a795f` (`16` turns, `19` tools) | `172 KB` (`~43k`) | `16.5 KB` (`~4.1k`) | **`90.4%`** | `35 ms` / `80 ms` |
| `platodoom-chat-828e2a61` (`6` turns, `127` tools) | `3.51 MB` (`~878k`) | `83.0 KB` (`~20.7k`) | **`97.6%`** | `249 ms` / `101 ms` |
| `platodoom-chat-501a5205` (`3` turns, `2` tools) | `43.6 KB` (`~10.9k`) | `4.4 KB` (`~1.1k`) | **`90.0%`** | `26 ms` / `<20 ms` |
| `platodoom-chat-56e69004` (`4` turns, `0` tools) | `12.3 KB` (`~3.1k`) | `2.7 KB` (`~0.7k`) | **`77.7%`** | `27 ms` / `3 ms` |
| `5a3d-architecture-implementer` (Sandcastle + brain) | `2.31 MB` (`~578k`) | `69.1 KB` (`~17.3k`) | **`97.0%`** | `148 ms` / — |
| `5a3d-codebase-mapper` (Sandcastle + brain) | `2.19 MB` (`~546k`) | `29.3 KB` (`~7.3k`) | **`98.7%`** | `83 ms` / — |
| `ma74-stack-implementer` (Sandcastle + brain) | `3.69 MB` (`~922k`) | `70.8 KB` (`~17.7k`) | **`98.1%`** | `209 ms` / `80 ms` |
| `nrtm-...-e2e-validator` (Sandcastle + brain) | `1.80 MB` (`~449k`) | `54.1 KB` (`~13.5k`) | **`97.0%`** | `114 ms` / — |
| `6gk3-architecture-implementer` (Sandcastle + brain) | `2.70 MB` (`~675k`) | `95.7 KB` (`~23.9k`) | **`96.5%`** | `173 ms` / — |

---

## 7. Notes / Known Prototype Caveats Before Implementing Later

1. **Live 10-Scorer End-to-End Check Still Needed:** Offline `buildGeminiSessionContext` (`tooLarge: false`) and prompt bindings were verified, but a live 10-scorer `myCastle` run against a distilled session still needs to be run when wiring this into `myCastle`.
2. **Test Filename Fix in `myCastle` Prototype:** In `myCastle` branch `agent/plan-20261218T171021-297-d6lr`, `rsi/__tests__/fs017.test.mjs:175` references `20261217T101627-578-5a3d-architecture-implementer.log` instead of `20261217T215003-143-5a3d-architecture-implementer.log` — fix that path so the live Sandcastle distillation test actually executes.
3. **Output File Extension Consistency:** `extract.mjs` writes `distilled/<session_id>.md`; ensure test assertions and downstream callers consistently reference `.md`.
