# How to Search for & Discover `platodoom` Conversations for the `myCastle` AFK RSI Loop

**Status:** Discovery Architecture & Implementation Guide (Documentation Only — Not Yet Merged into `main`)  
**Source Prototype Branches (Preserved Intact for Later Implementation):**
- `myCastle`: branch `agent/plan-20261218T171021-297-d6lr` (`67ef4d9` — `rsi/config.mjs`, `rsi/extract.mjs`, `rsi/diff-gen.mjs`, `rsi/cli.mjs`, `afk/outer-loop-hook.mjs`)
- `platodoom-cli`: branch `agent/plan-20261218T171021-297-d6lr` (`bc81ba2` — `platodoom/rsi/config.py`, `platodoom/rsi/extract.py`, `platodoom/rsi/audit.py`, `platodoom/rsi/diff_gen.py`)

---

## 1. Plain-English Summary

Right now, `myCastle` RSI explicitly ignores `.platodoom` directories while walking repos for logs, so it can only see Antigravity brain conversations and `.sandcastle/logs/*.log` runs.

When you are ready to include `platodoom` conversations in the `myCastle` AFK RSI loop, discovery should **keep pruning `.platodoom` during Sandcastle `.log` walks** (so stray logs inside `.platodoom/` are never mistaken for Sandcastle runs) and add a **dedicated, read-only `discoverPlatodoomSessions()` scanner** that:

1. Finds every real `platodoom-chat-<8hex>` folder across workspace-local and user-global stores.
2. Reads the authoritative native `omp/*.jsonl` transcript first (falling back to `transcript.jsonl` only for legacy pre-`omp` sessions).
3. Correlates per-turn `~/.omp/logs/omp.<date>.<pid>.log` diagnostic files onto the single parent chat without double-counting.
4. Filters out synthetic test fixtures, 0-turn failed Colab startups, active/in-progress chats (live GPU leases or modified `< 5 min` ago), and already-watermarked sessions.
5. Exempts verified `platodoom-interactive` sessions from Antigravity's `tool_call_count < 3` trivial-QA drop so short real chats (`501a5205`, `56e69004`) are still eligible.

---

## 2. Authoritative On-Disk Storage Map

| Store | Exact Path Pattern(s) | What Lives Inside | Primary Role in RSI |
| :--- | :--- | :--- | :--- |
| **Workspace-Local `platodoom` Chats (Primary)** | `<project>/.platodoom/sessions/platodoom-chat-<8hex>/` (e.g., `platodoom-cli`, `myCastle`, `myCastle-gui`, enrolled repos in `~/.rsi/repos.json`, `RSI_SCAN_ROOTS`, DB workspace paths) | • `omp/<ISO-ts>_<uuidv7>.jsonl` (**authoritative transcript**)<br>• `omp/<ISO-ts>_<uuidv7>/changes.jsonl` (file edit checkpoints)<br>• `transcript.jsonl` (legacy summary)<br>• `session.json` (model, engine, GPU tier, workflow/access mode, workspace, turn count, timestamps)<br>• `colab_headless_session.log`, `keepalive_daemon.log` (boot diagnostics)<br>• `endpoint.json`, `omp_agent/mcp.json` *(contain credentials — never feed raw to scorers!)* | **Primary discovery target** (preferred over global copy on duplicate slug). |
| **User-Global `platodoom` Chats (Legacy / Mixed)** | `~/.platodoom/sessions/<slug>/` (override via `PLATODOOM_HOME`) | Older `platodoom-chat-*` sessions **mixed with** swarm dirs (`swarm-project-*`) and synthetic test fixtures (`platodoom-chat-owner1`, `borrower1`, `fatal1`, `fs015-*`, `test-ac3-*`). | Scanned with strict slug/fixture filtering. |
| **`omp` Per-Turn Diagnostic Logs** | `~/.omp/logs/omp.YYYY-MM-DD.<pid>.log` (override via `RSI_OMP_LOGS_DIR`) | Structured JSONL startup/MCP/provider/async warnings. One file per `omp` subprocess invocation (`16` files for a 16-turn pre-persistent chat; `<= 1` after persistent `OmpRpcSession`). | **Diagnostic attachment only** — correlated via `"sessionId"` onto parent `platodoom` session (never emitted as standalone sessions). |
| **Active GPU Lease Files (Read-Only Gate)** | `<project>/.platodoom/leases/*.json` and `~/.platodoom/leases/*.json` | Lease records (`status: "active"`, `session_slug`, `consumer_pid`, `heartbeat_epoch`, `ttl_sec`). | **Read-only active-session guard** (never lock or mutate). |
| **Sandcastle Blackboard Logs & Ledgers** | `<repo>/.sandcastle/logs/` and `~/.rsi/runs/<runId>/sandcastle-logs/` | `<runId>[-round<N>]-<agent>.log`, `<runId>[-<stage>]-blackboard.json`, `<runId>[-<stage>]-events.ndjson` (exclude `*-cli.log`). | Linked 1:1 to brain `conversation_id` (Gemini) or standalone `<runId>-<agent>` (Qwen), with sibling blackboards attached. |

---

## 3. Recommended Search & Discovery Algorithm

### Step 1: Resolve Search Roots
Collect candidate session roots (deduplicated by real directory/inode):
1. Explicit fast-path directories (from `outer-loop-hook.mjs`: `turnResult.platodoomSessionDirs`)
2. Enrolled repos from `~/.rsi/repos.json` (`repos[].local_path`)
3. `MYCASTLE_REPO` and active workspace paths from Antigravity's `conversation_summaries.db` (opened strictly `?mode=ro`)
4. 1-level child project folders under `RSI_SCAN_ROOTS` (default: `~/Desktop`)
5. User-global `~/.platodoom/sessions/` (checked last so workspace-local takes precedence)

Strip `/.sandcastle/worktrees/<name>` suffixes back to the main repo root before checking `<repo>/.platodoom/sessions/`.

### Step 2: Deterministic Noise & Fixture Exclusions
Reject a candidate directory immediately if **any** of these hold:
- **Synthetic / non-canonical slug:** Does not match `^platodoom-chat-[0-9a-f]{8}$`, or starts with `platodoom-chat-owner`, `platodoom-chat-borrower`, `platodoom-chat-fatal`, `fs015-`, `test-`, `swarm-project-`, or `agent-`. *(Only allow non-canonical slugs if explicitly targeted via `--session` AND `session.json` exists AND not synthetic.)*
- **Ephemeral / temp paths:** `session_dir` or `workspace_dir` contains `/tmp/`, `/private/tmp/`, `/var/folders/`, `/private/var/folders/`, `/.pytest_cache/`, or `/pytest-of-`.
- **Missing transcript:** Directory contains neither `omp/*.jsonl` nor a non-empty `transcript.jsonl`.
- **Zero-turn failed startups / boot stubs:** `user_turn_count == 0` (e.g., Colab auth expiry `328cbce9`/`83b50005` or interrupted Cell 4 boot `6c57dc68`). Keep these **out** of behavioral RSI `manifest.json`; surface them only in a separate read-only infrastructure audit (`audit.py`).
- **RSI-internal marker:** Transcript contains internal RSI scorer/improver markers.
- **Active / in-progress session (unless `--include-recent` or fast-path override):**
  - Latest transcript `mtime` is within the last **5 minutes**, **OR**
  - `session_slug` appears in a read-only scan of `leases/*.json` with `status == "active"` AND either `consumer_pid` is alive (`kill(pid, 0)`) or `heartbeat_epoch + min(ttl_sec, 120) > now`.
- **Watermark / `--since` cutoff:** `completed_at` / `updated_at` < `since`, or `session_slug` is already in `watermark.json` (unless `--force-rescore`).

### Step 3: 1:1 Deduplication & Transcript Selection
- Deduplicate strictly `1:1` by `session_slug`:
  - **Workspace-local wins** over `~/.platodoom/sessions/` if both contain the same slug; otherwise pick the newer `updated_at`.
- **Authoritative transcript hierarchy:**
  1. **Primary:** All `omp/<ISO-ts>_<uuidv7>.jsonl` files sorted chronologically (`transcript_format = "platodoom-omp-jsonl"`). Multiple `omp/*.jsonl` files in one session dir aggregate under the single parent `session_slug`.
  2. **Legacy fallback:** `transcript.jsonl` only when no `omp/*.jsonl` exists (`transcript_format = "platodoom-legacy-transcript"`).
- **Metadata extraction during streaming scan:**
  - Pull `active_model`, `active_engine`, `gpu_tier`, `workflow_mode`, `access_mode`, `workspace_dir`, `created_at`, `updated_at` from `session.json`.
  - Count `user` messages (`turn_count`), assistant steps (`step_count`), `toolCall` blocks (`tool_call_count`), edit/write calls (`file_edit_count`), `loaded_skills`, `git commit` SHAs (for Tier 2a diffs), and `edit`/`write` args + sibling `omp/<stem>/changes.jsonl` (for Tier 2b diff reconstruction).
  - Extract `omp_session_ids` from `omp/*.jsonl` filename suffixes and `{"type": "session", "id": "..."}` records.

### Step 4: Single-Pass `~/.omp/logs/` Correlation (`O(M)`)
Instead of scanning `~/.omp/logs/` per session:
1. Collect the set of `omp_session_ids` across all eligible `platodoom` sessions plus their `[min_mtime - 24h, max_mtime + 24h]` window.
2. Scan `~/.omp/logs/omp.*.log` **once**, skip files outside the mtime window, read at most the **first `16 KiB`** of each matching file, extract `"sessionId": "<uuid>"`, and attach matching paths to `session.omp_log_paths` (measured **`~76 ms`** across 370 live logs).

### Step 5: Ranking, Diversity & Diff Generation
- **Do NOT apply Antigravity's `tool_call_count < 3` filter** to `platodoom-interactive` sessions (admit any verified session with `user_turn_count >= 1`).
- Add a `"platodoom"` diversity bucket in `rankAndCapSessions` (`seed` mode: `1` slot when `limit <= 10`, `ceil(limit * 0.20)` when `limit > 10`).
- Order deterministically by completion/update timestamp descending.
- Extend `diff-gen.mjs` (`renderToolCallToPatchSection`) to handle `omp` `edit` payloads (`args.diff`, `edits: [{old_text, new_text}]`, `oldText`/`newText`, and `changes.jsonl` fallback) plus `git commit` SHAs parsed from `omp/*.jsonl` `bash` outputs.

---

## 4. Wiring Into the `myCastle` AFK Loop Later

To connect this into `myCastle` without touching `platodoom` runtime code:
1. **`myCastle/rsi/config.mjs`:** Add `PLATODOOM_HOME` (default `~/.platodoom`) and `OMP_LOGS_DIR` (default `~/.omp/logs`) to `getPaths()`.
2. **`myCastle/rsi/extract.mjs`:**
   - Add `loadEnrolledRepoPaths`, `isSyntheticPlatodoomSlugOrPath`, `collectActiveLeaseSlugs`, `indexOmpDiagnosticLogs`, `inspectPlatodoomSession`, and `discoverPlatodoomSessions`.
   - Also scan `~/.rsi/runs/*/sandcastle-logs/` (`<runId>-round<N>-<agent>.log`) and attach sibling `*-blackboard.json` / `*-events.ndjson` via `attachSiblingBlackboardFiles`.
   - Populate `manifest.sessions[]` with `source: "platodoom-interactive"`, `transcript_format`, `omp_transcript_paths`, `omp_session_ids`, `omp_log_paths`, `blackboard_path(s)`, `events_path(s)`, `distilled_path`, and `compression_stats`.
3. **`myCastle/rsi/cli.mjs`:** Add `--include-recent` flag (forwards to `runExtractStage({ includeRecent })`).
4. **`myCastle/afk/outer-loop-hook.mjs`:** Accept optional `turnResult.platodoomSessionDirs` and `turnResult.blackboardPaths` into the fast-path `runExtractStage` call.

---

## 5. Known Prototype Bugs to Fix When Implementing Later

Our audit of the preserved `agent/plan-20261218T171021-297-d6lr` prototype branches caught two Python-side bugs (Node `myCastle/rsi/extract.mjs` already avoids both) that should be fixed if porting both sides:
1. **macOS case-insensitive double-scan (`platodoom/rsi/extract.py`):** `_add_log_dir_if_present()` deduplicated using raw `os.path.realpath()` strings without inode `(st_dev, st_ino)` tracking, causing `/Users/diesel/Desktop/...` and `/Users/diesel/desktop/...` (from SQLite `workspace_uris`) to both be scanned (`50` vs `25` logs). Deduplicate log directories by `(st_dev, st_ino)` (or `os.path.normcase`).
2. **Missing `agent_role` on Python Sandcastle entries (`platodoom/rsi/extract.py`):** Set `"agent_role": joined_sc.get("agent_name")` (matching Node `extract.mjs`) so distilled Sandcastle headers do not print `- agent_role: none`.
3. **Manifest parity test (`platodoom-cli`):** Whenever new files (like `platodoom/rsi/distill.py` or `audit.py`) are added to `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`, also update the hardcoded length assertion in `tests/test_fs015_local_control_plane.py:129` (currently `76`).
