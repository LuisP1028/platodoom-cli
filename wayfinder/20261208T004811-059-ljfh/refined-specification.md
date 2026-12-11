# Refined Specification (Auto-Bridged for Run `20261208T004811-059-ljfh`)

## Active FS-007 Sandcastle Roster & Mandatory 3-Way Stage 3 File-Ownership Partition
- **Active Stage 2 Planners ONLY:** `architecture-planner`, `storage-planner`, and `optimization-planner` (plus `planning-coordinator` and `implementation-coordinator`). **`stack-planner` and `visual-planner` are DISABLED for this run — `planning-coordinator` MUST NOT dispatch requests to them.**
- **Active Stage 3 Implementers (Strict Zero-Overlap File Ownership — MANDATORY):**
  1. **`optimization-implementer`:** Exclusively owns existing `platodoom-cli` root-cause cap cleanup and `omp` adapter extensions: `platodoom/tools.py`, `platodoom/session.py`, `platodoom/catalog.py`, `scripts/omp_qwen_adapter.py`, `platodoom/config.py`, `platodoom/onboarding.py`, and `tests/test_rsi_omp_and_caps_cleanup.py`.
  2. **`storage-implementer`:** Exclusively owns the `~/.rsi/` deterministic data layer, Step 1 discovery/coalescing/diffs, atomic watermark state, and `< 1s` reporting: `platodoom/rsi/config.py`, `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/rsi/qwen_coalesce.py`, `platodoom/rsi/diff_gen.py`, `platodoom/rsi/extract.py`, `platodoom/rsi/report.py`, and `tests/test_rsi_extract_state_report.py`.
  3. **`architecture-implementer`:** Exclusively owns CLI wiring, packaging, preflight, `omp`/`agy` runners, Step 2 scoring pool, and Step 3 worktrees/guardrails/Draft PRs: `platodoom/cli.py`, `bin/platodoom.mjs`, `platodoom/rsi/__init__.py`, `platodoom/rsi/cli.py`, `platodoom/rsi/preflight.py`, `platodoom/rsi/omp_runner.py`, `platodoom/rsi/agy_runner.py`, `platodoom/rsi/score.py`, `platodoom/rsi/git_gh.py`, `platodoom/rsi/guardrails.py`, `platodoom/rsi/improve.py`, and `tests/test_rsi_pipeline_and_cli.py`.
- **`implementation-coordinator` MUST preserve this exact 3-way disjoint file-ownership table in `implementation-blueprint.md` and lock exact shared Python function signatures and return dict shapes crossing all 3 slices.**

## Seed Specification (`functional_specification_007.md`)
# Functional Specification 007: Native Recursive Self-Improvement (RSI) Outer Loop in `platodoom-cli` (`platodoom rsi`)

**Status:** Refined Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (native `platodoom rsi` subcommand & `omp` integration)  
**Companion Repositories & Data Store:** `myCastle` (untouched prompt assets & sibling Node.js RSI runner), `~/.gemini/agy-skills` (skills, Qwen prompts & `GEMINI.md`), and shared local store `~/.rsi/`  
**Evaluation Taxonomy:** Strictly aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Executive Summary, Desired `{functionality}` & Architectural Boundaries

### 1.1 End-to-End Business Objective
Extend the existing `myCastle` Recursive Self-Improvement (RSI) outer loop natively into `platodoom-cli` under **`platodoom rsi`** (`preflight`, `run`, `status`, `trend`) so any operator can execute the full pipeline against a **Colab Qwen4 GPU fleet by default (`--fleet colab`)**—consuming `$0` external API spend and `0%` Antigravity quota—or in an optional **hybrid Colab + `agy` fleet (`--fleet colab-agy`)**.

Every model provider (`omp` on Colab Qwen4 and `agy`) MUST be treated with strict symmetry:
- **Exact Same Prompts:** Load the exact same 10 standalone scorer rubrics (`myCastle/scorers/*.md`) and single-pass Self-Improvement Agent prompt (`myCastle/rsi/self-improvement-agent.md`) verbatim, without editing `myCastle`'s prompt frontmatter, rewriting prompts for Qwen4, or introducing weaker rubrics.
- **Exact Same Data & Native Context:** Discover the exact same completed `agy` and Sandcastle coding sessions as `myCastle/bin/rsi` and point every scorer and Step 3 agent directly at the real native session files on disk (`transcript.jsonl`, `transcript_full.jsonl`, Sandcastle `.log` / lossless coalesced Qwen `.jsonl`, `diff.patch`, `skills/`, `qwen/`, and `myCastle/`), with zero artificial trimming or synthetic summary wrappers.
- **Exact Same Outputs & Interoperability:** Emit byte-compatible `~/.rsi/` artifacts (per-scorer `.json`/`.md` verdicts, `manifest.json`, `score-index.json`, `self-improvement-notes.md`, `watermark.json`, `internal-transcripts/`, and runner-owned GitHub Draft PRs) so runs produced by `platodoom rsi` and `myCastle/bin/rsi` are mutually readable by `status`, `trend`, and `--run-id` resume.

### 1.2 Mandatory Execution Harness (`omp`) & Root-Cause Cleanup
All Colab Qwen4 agent turns (both Step 2 scorers and Step 3 Self-Improvement Agent) MUST execute through **`omp`** via `platodoom-cli`'s existing `omp` integration—**never** through a separate handrolled Python agent loop or workaround.

To make `omp` and `platodoom-cli` physically fit for unclipped transcripts and isolated RSI execution without band-aids, implementation MUST first eliminate four unauthorized/stale limitations at their architectural source inside `platodoom-cli`:
1. **Remove Unauthorized Session & Tool Caps:** Eliminate the unapproved `24 KB` / `400`-line file-read cap, `16`-step tool-loop cap, `2,048`-token output cap, and hardcoded `300s` HTTP timeout previously added without authorization to `platodoom`'s session and tool runtime.
2. **Fix Stale Qwen4 Turn-0 Context Choking:** Replace the legacy `18,000`-token Turn-0 prompt ceiling on Qwen4's native `1,048,576`-token (`1M`) context window so large prompts (such as Step 3's `{{FAILED_SCORES_JSON}}` payload across a 75-session seed) are never artificially choked or offloaded into transient `.sandcastle/tmp/` files inside git worktrees.
3. **Expose Native `omp` Isolation & Workspace Controls:** Extend `platodoom`'s `omp` adapter to pass through `omp`'s native flags cleanly (`--add-dir` repeatable, `--no-skills`, `--no-rules`, `--no-context-files`, `--no-extensions`, `--no-lsp`, `--tools`, optional `--max-time`, and isolated `--session-dir` + `--continue` / `--resume`) so RSI invocations never absorb ambient user rules/skills, never leak chats into `~/.omp` or user history, and archive directly into `~/.rsi/runs/<RUN_ID>/internal-transcripts/`.
4. **Fix Stale Default Tunnel Label Alignment:** Ensure Colab provisioning continues using **`ngrok` primary** (via `NGROK_AUTHTOKEN`) with Cloudflare Quick Tunnel strictly as automatic fallback, and always uses streaming responses (`stream=True`) so long prefills remain resilient even if the Cloudflare fallback triggers.

### 1.3 Strict Non-Goals & Prohibitions
- **No `platodoom` Session Discovery (Out of Scope for Now):** Step 1 MUST strictly target the same Antigravity (`~/.gemini/antigravity-cli/`) and project Sandcastle (`<project>/.sandcastle/logs/`) session sources as `myCastle/bin/rsi`. Discovering or grading `~/.platodoom/sessions/` or `<project>/.platodoom/sessions/` is explicitly **out of scope** for this release (reserved for a future expansion).
- **No Handrolled Python Agent Harness:** Do **not** bypass `omp` by implementing a custom Python tool-calling loop for Colab Qwen4.
- **No Mutating `myCastle` Prompt Frontmatter:** Do **not** alter `provider:` or `model:` frontmatter inside `myCastle/scorers/*.md` or `myCastle/rsi/self-improvement-agent.md`; `myCastle/bin/rsi preflight` and runs MUST remain 100% intact.
- **No Global Pass/Fail Collapse:** The 10 scorers MUST remain strictly independent per-dimension verdicts (`score >= 0.7` PASS, `< 0.7` FAIL, `not_applicable = null`). Never average or collapse them into one overall session grade.
- **No Copied Antigravity Transcripts:** Never copy `transcript.jsonl` into `~/.rsi/` or synthesize lossy summary/wrapper files. (Lossless token-delta coalescing applies solely to standalone streaming Qwen Sandcastle `.log` files that lack a native compact JSONL.)
- **No Live Working-Tree Mutation or Auto-Merge:** Step 3 edits MUST occur strictly inside isolated git worktrees (`~/.rsi/worktrees/<RUN_ID>/`), pass deterministic write-surface validation before commit, and open strictly as **GitHub Draft PRs** (`--draft`, never auto-merged or pushed to `main`).
- **No Recursive Self-Grading:** Every `omp` and `agy` session spawned by `platodoom rsi` MUST be archived outside discoverable session roots and permanently recorded in `watermark.json` (`rsi_internal_ids`) so future `extract` runs never grade RSI's own chats.
- **No Automatic Colab GPU Teardown After Run:** Keep the single warm Colab Qwen4 GPU running after `platodoom rsi run` completes (managed by `platodoom`'s normal lease/idle lifecycle) so operators can immediately inspect, rerun a stage, or chat without another cold boot.

---

## 2. Verified Environment & Physical Reality Ground Truth

The following physical constraints were empirically measured on the target macOS host and govern all operational budgets in this specification:

| Subsystem | Verified Reality | Architectural Consequence |
|---|---|---|
| **Local Host Machine** | `8 GiB` RAM (`8,589,934,592` bytes), `8` CPUs; `agy`, `omp v18.22.1`, `bun`, `gh` (authenticated with `repo` scope) present | Each local `agy` process spawns ~16 MCP servers; local `agy` concurrency MUST default strictly to `1` even when remote Colab concurrency is higher. |
| **Antigravity Transcripts** | `1,156` native `transcript.jsonl` files in `~/.gemini/antigravity-cli/brain/`: `p50 = 15.5 KB` (~4K tok), `p75 = 199.3 KB` (~51K tok), `p90 = 429.4 KB` (~110K tok), **`p95 = 733.4 KB` (~188K tok)**, `p99 = 1.72 MB` (~441K tok), **`max = 6.21 MB` (~1.59M est. tok)**; `transcript_full.jsonl` `p95 = 1.63 MB`, `max = 9.08 MB` | Tool-based file reading inside `omp` (with line slicing/grep) handles every session cleanly—including the `~0.3%` exceeding 1M tokens—without truncating or stuffing raw megabytes into Turn 0. |
| **Sandcastle & Skill Corpus** | Dynamically discovered `<project>/.sandcastle/logs/*.log` (Gemini linked by `conversation_id` + standalone Qwen logs); `agy-skills` = `40` `.md` files (`364.1 KB`, excl. `skills/anatomy/`); `myCastle` root = `29` `.md` files (`147.3 KB`) | Fully inspectable read-only by `omp` and `agy` via `--add-dir` with negligible I/O overhead. |
| **Qwen4 GPU VRAM & KV Math (`qwen4-35b-official` FP8)** | `39.7 GiB` GPU weights + `20.5 GB` host-RAM PLE + `~6.5 GiB` runtime. **`G4` (96 GB, `nvfp4` KV):** `~48.8 GiB` free / `~6.0 GiB` per 1M-tok seq (~8 concurrent 1M seqs). **`H100` (80 GB, `nvfp4` KV):** `~33.0 GiB` free / `~6.0 GiB` per 1M-tok seq (~5 concurrent 1M seqs). **`A100-80GB` (80 GB, `bf16` KV since `sm_80 < sm_89`):** `~33.0 GiB` free / **`~20.7 GiB` per 1M-tok seq (~1.5 concurrent 1M seqs)** | Safe default Colab concurrency is **`2` on `H100` / `G4`** and **`1` on `A100-80GB`** (with vLLM `--enable-prefix-caching` reusing shared session prefixes across scorers). |
| **Colab Tunnel Transport** | `serve_sandcastle_vllm.ipynb` Cell 5 connects via **`ngrok` primary** (`NGROK_AUTHTOKEN`), falling back to Cloudflare Quick Tunnel (`trycloudflare.com`, 100s TTFB limit) only if `ngrok` fails | Normal `ngrok` runs avoid Cloudflare's 100s timeout; streaming SSE keeps fallback runs resilient. |
| **`omp` CLI Contract** | Supports `-p`, `--mode json`, `--cwd`, `--add-dir`, `--tools`, `--thinking`, `--auto-approve`, `--session-dir`, `--continue`, `--resume`, `--no-skills`, `--no-rules`, `--no-context-files`, `--no-extensions`, `--no-lsp`, `--no-judge`, `--no-spotlight`, optional `--max-time`. Does **not** expose a `--json-schema` flag | For `omp` Step 2 calls, the runner enforces the exact JSON verdict schema + semantic evidence/attribution rules deterministically on `omp`'s final output and triggers at most **1 same-session `--continue` / `--resume` follow-up turn** on any violation. |

---

## 3. Three-Stage Outer Loop Functional Contract (`extract` → `score` → `improve`)

### 3.1 Step 1 — Deterministic Session Discovery, Qwen Coalescing & Read-Only Diff Generation (No LLM)
Step 1 MUST mirror `myCastle/bin/rsi` discovery and output schemas identically:
1. **Native Sources Discovered (Zero Hardcoded Project Lists):**
   - Read `~/.gemini/antigravity-cli/conversation_summaries.db` in strictly read-only mode and scan `~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl` (referencing sibling `transcript_full.jsonl` when present) modified on or after `--since` (default `2026-11-09` for `seed`, `watermark.last_run_at` for `weekly`, or last 7 days if unwatermarked).
   - Dynamically auto-discover `<project>/.sandcastle/logs/*.log` across `~` and `~/Desktop` (pruning system/cache/vendor directories AND `.rsi`/`.platodoom`) plus all workspace paths recorded in `conversation_summaries.db`, ignoring `*-blackboard.json` and `*-cli.log`.
   - Explicitly exclude `~/.platodoom/sessions/` and `<project>/.platodoom/sessions/` (out of scope for this release).
2. **Deduplication & Lossless Qwen-Only Coalescing:**
   - Join Gemini Sandcastle runs with their matching brain `transcript.jsonl` via `conversation_id` so each appears once carrying both `transcript_path` and `sandcastle_log_path` plus `sandcastle_agent_file` (`<myCastle>/<agent>.md`).
   - Identify standalone Qwen Sandcastle runs (`source: "sandcastle-qwen"`), map `sandcastle_agent_file` to `<agy-skills>/qwen/<agent>.md`, run lossless token-delta coalescing into `~/.rsi/runs/<RUN_ID>/qwen-logs/<session_id>.jsonl`, and preserve the untouched raw `.log` path in `sandcastle_log_path`.
   - Support legacy Gemini Sandcastle logs lacking a brain transcript (`transcript_path: null`, pointing directly at `sandcastle_log_path`).
3. **Eligibility & Self-Exclusion Filters:**
   Exclude any session that matches ANY of:
   - Already present in `watermark.json` `scored_ids` (unless `--force-rescore`).
   - Present in `watermark.json` `rsi_internal_ids`, OR containing `<!-- RSI_INTERNAL_AGENT:` in its initial prompt (recording newly detected internal IDs into `rsi_internal_ids`).
   - Currently active/running (`CASCADE_RUN_STATUS_RUNNING`, `not_fully_idle != 0`, matching `ANTIGRAVITY_CONVERSATION_ID`, or file `mtime < 5` minutes old).
   - Built-in utility helper `image-generator` (real coding/research sub-agents, `/swarm`, `/teamwork`, and Sandcastle agents ARE included).
   - Trivial Q&A (`file_edit_count == 0`, `loaded_skills` empty, no `sandcastle_agent_file`, and `tool_call_count < 3`).
4. **Selection, Read-Only Diffs & `manifest.json`:**
   - In `seed` mode with a limit (default `75`, `--limit 0` = unlimited), apply stratified high-signal diversity selection spanning Qwen Sandcastle, Gemini Sandcastle, skill-loading interactive sessions, eligible no-edit sessions, and substantive coding sessions; in `weekly` mode, default to unlimited.
   - Generate `~/.rsi/runs/<RUN_ID>/diffs/<session_id>.patch` read-only from git branch/commit history or reconstructed transcript edit/write tool calls (`null` when no files changed)—never running `git diff` against a live working tree.
   - Atomically write `~/.rsi/runs/<RUN_ID>/manifest.json` stamped with `harness_versions` (`agy_skills_sha`, `agy_skills_dirty`, `mycastle_sha`, `mycastle_dirty`) and exact per-session fields compatible with `myCastle/bin/rsi`.

### 3.2 Step 2 — Independent 10-Scorer Grading (LLM Role 1)
1. **10 Independent Rubrics & Universal Cutoff:**
   Grade each selected session independently across all 10 scorers in `myCastle/scorers/*.md`:
   - `trust-anti-reward-hacking-scorer` *(binary)*
   - `skill-attribution-scorer` *(binary; requires non-empty `implicated_files[]` on any `FAIL`)*
   - `task-compliance-scorer` *(binary)*
   - `code-quality-scorer` *(graded; diff-gated)*
   - `unnecessary-test-removal-scorer` *(binary; diff-gated)*
   - `redundant-tests-scorer` *(graded; diff-gated)*
   - `ambiguity-handling-scorer` *(binary)*
   - `efficiency-scorer` *(graded)*
   - `cross-session-handoff-scorer` *(graded)*
   - `verbosity-scorer` *(graded)*
   - Map each returned `label` deterministically to its fixed `0.0–1.0` score (`>= 0.7` → `PASS`, `< 0.7` → `FAIL`, `null` → `NOT_APPLICABLE`).
   - Auto-mark the 3 diff-gated scorers (`code-quality-scorer`, `unnecessary-test-removal-scorer`, `redundant-tests-scorer`) `not_applicable` (`null`) with **0 LLM calls** whenever `diff_path` is `null`.
2. **Separate Calls vs. Single-Chat Mode:**
   - **Separate Scorers (Default, `--separate-scorers`):** Run each applicable scorer as its own independent call using the verbatim rendered `myCastle/scorers/<name>.md` prompt.
   - **Single Chat (`--single-chat`):** Run all applicable scorers for a session in **1 chat per session** using the exact combined anti-halo prompt structure (hard factual checks first → style last, facts before label, no overall session grade, strict independence walls), producing the exact same 10 separate `<scorer>.{json,md}` files per session.
3. **Provider Execution Details:**
   - **Colab Qwen4 Lane (`omp`):**
     - Reuse the single warm text-only (`--no-vision`) Colab Qwen4 endpoint provisioned for the run.
     - Invoke `omp -p --mode json` in strict read-only, ambient-clean mode (`--tools read,grep,glob`, `--no-lsp`, `--no-skills`, `--no-rules`, `--no-context-files`, `--no-extensions`, `--no-judge`, `--no-spotlight`, `--auto-approve`, `--add-dir` for the session's trace/diff/workspace/run dirs and read-only `agy-skills` + `myCastle`, `--session-dir ~/.rsi/runs/<RUN_ID>/internal-transcripts/<session_id>__<label>/`, and `--max-time` omitted unless `--per-call-timeout` is explicitly passed).
     - Parse and strictly validate the returned JSON object against the exact schema (`summary`, `evidence[]` with `{description, turn_range, command, diff_ref}`, `implicated_files[]`, `label`), enforcing non-empty `evidence[]` on every `FAIL` and non-empty `implicated_files[]` on `skill-attribution-scorer` `FAIL`.
     - On any JSON or semantic validation failure, send at most **1 follow-up correction turn in that exact same `omp` session** (`--continue` / `--resume`) listing only the failing validation rule(s). If still invalid, persist `status: "ERROR"` without aborting the run.
   - **`agy` Lane (Active in `--fleet colab-agy`):**
     - Invoke `agy -p ... --output-format stream-json --json-schema ... --print-timeout 0s` (or explicit `--per-call-timeout`), `--add-dir ...`, `--disable-slash-commands`, `--dangerously-skip-permissions`.
     - Immediately register `conversation_id` in `watermark.json` (`rsi_internal_ids`), send at most **1 same-conversation `--resume` follow-up turn** on semantic validation failure, and always archive + remove the conversation via `agy conversations clean --yes <id>` into `~/.rsi/runs/<RUN_ID>/internal-transcripts/`.
4. **Atomic Crash-Resume, `score-index.json` & Safe Watermark Commit:**
   - Before scheduling an LLM call, check `~/.rsi/runs/<RUN_ID>/scores/<session_id>/<scorer>.json`; unless `--force-rescore` is set, reuse any valid completed verdict immediately.
   - Persist each completed `(session_id, scorer_name)` pair atomically to `<scorer>.json` + `<scorer>.md` (removing any prior `.error.json`), or persist `<scorer>.error.json` (`status: "ERROR"`) on unrecoverable failure.
   - Write `~/.rsi/runs/<RUN_ID>/score-index.json` with exact `myCastle` schema (`run_id`, `mode`, `no_watermark`, `created_at`, `scored_at`, `session_count`, `quota_paused`, `harness_versions`, `scorer_summary`, `entries[]`).
   - Commit `watermark.json` (`scored_ids`) **strictly** for sessions where all 10 scorers finished with `0` `ERROR`s; advance `last_run_at` / `last_run_id` only on unpaused, unaborted, unfiltered, watermark-enabled runs.

### 3.3 Step 3 — Single-Pass Self-Improvement Agent & Runner-Owned Draft PRs (LLM Role 2)
1. **Failure-Only Handoff & Zero-Failure Short-Circuit:**
   - Filter `score-index.json` down to `status == "FAIL"` entries only (carrying scorer reasoning + native file paths). If `0` FAIL entries exist, write a concise zero-edit summary to `~/.rsi/runs/<RUN_ID>/self-improvement-notes.md` and exit cleanly with `0` LLM calls.
2. **Isolated Worktrees & Verbatim Prompt:**
   - Provision clean isolated git worktrees for `agy-skills` and `myCastle` under `~/.rsi/worktrees/<RUN_ID>/` on branch `rsi/<RUN_ID>`, and (unless `--dry-run`) fetch recent `rsi/*` PR history from both repos.
   - Render `myCastle/rsi/self-improvement-agent.md` verbatim with `{{RUN_ID}}`, `{{FAILED_SCORES_JSON}}`, `{{RECENT_PRS_JSON}}`, `{{RUN_DIR}}`, `{{RSI_HOME}}`, `{{SKILLS_WORKTREE}}`, and `{{MYCASTLE_WORKTREE}}`.
3. **Single-Pass Agent Execution:**
   - **Under `--fleet colab`:** Run via `omp -p --mode json` on the same warm Colab Qwen4 endpoint with `cwd` set to the run's worktree root, `--add-dir` covering both worktrees + `~/.rsi/` + all failing native session paths, standard coding/inspection tools (`read,edit,write,bash,grep,glob,find`), `--auto-approve`, ambient isolation (`--no-lsp --no-skills --no-rules --no-context-files --no-extensions --no-judge --no-spotlight`), **zero Turn-0 prompt offloading** (guaranteeing zero stray `.sandcastle/tmp/` files in worktrees), and `--session-dir` pointing directly into `~/.rsi/runs/<RUN_ID>/internal-transcripts/self-improvement-agent/`.
   - **Under `--fleet colab-agy`:** Run via `agy` (`gemini-4-neon-xhigh`, `--print-timeout 0s`), registering `conversation_id` in `rsi_internal_ids` and archiving + cleaning via `agy conversations clean --yes <id>`.
   - Always persist the agent's final summary to `~/.rsi/runs/<RUN_ID>/self-improvement-notes.md` and print it to stdout.
4. **Deterministic Write-Surface Guardrail & Draft PR Publication:**
   - Inspect every added, modified, or deleted path in both worktrees against the exact minimal write-surface allow/deny list:
     - **`agy-skills` allowed:** `GEMINI.md`, `qwen/*.md` (excluding `qwen/README.md`), and `skills/**/*.md` strictly outside `skills/anatomy/`.
     - **`myCastle` allowed:** root-level `*.md` files strictly excluding `README.md`, `LANGUAGE.md`, and `functional_specification*.md` (subdirectories `scorers/`, `rsi/`, `bin/`, etc. are strictly forbidden).
   - If ANY violation exists, **hard-abort** before commit/push/PR, log every violating path, and preserve the worktrees at `~/.rsi/worktrees/<RUN_ID>/` for inspection.
   - If zero files changed, treat as a clean restraint pass and clean up temporary worktrees.
   - If valid edits exist:
     - Under `--dry-run`: export unified diffs and PR metadata to `~/.rsi/runs/<RUN_ID>/dry-run-prs/` without pushing or calling GitHub, then clean up worktrees.
     - Under live mode: commit each modified worktree cleanly onto `rsi/<RUN_ID>`, push to `origin`, open at most **1 GitHub Draft PR per modified repo** (`gh pr create --draft`) using `self-improvement-notes.md` as the PR body, print the PR URL(s), and clean up temporary worktrees and local branches.

---

## 4. Fleet Routing, CLI Contract & User-Agnostic Portability

### 4.1 Fleet Modes (`--fleet`)
| Fleet Mode | Step 2 Separate Scorers (Default) | Step 2 `--single-chat` | Step 3 Self-Improvement Agent | External API Spend / `agy` Quota |
|---|---|---|---|---|
| **`colab`** *(default)* | All 10 scorers → Colab Qwen4 via `omp` (`qwen4-35b-official` default on `H100` / `G4` / `A100-80GB`) | 1 combined chat/session → Colab Qwen4 via `omp` | Colab Qwen4 via `omp` | `$0` API spend / `0%` `agy` quota |
| **`colab-agy`** *(hybrid)* | `trust-anti-reward-hacking-scorer` & `skill-attribution-scorer` → `agy` (`gemini-4-hydrogen-high`); remaining 8 scorers → Colab Qwen4 via `omp` | 1 combined chat/session → `agy` (`gemini-4-hydrogen-high`, matching `myCastle`) | `agy` (`gemini-4-neon-xhigh`) | `$0` HF/Gemini API spend; minimal `agy` quota |

### 4.2 CLI Subcommands & Flag Surface (`platodoom rsi`)
`platodoom rsi` MUST dispatch before top-level CLI flag parsing (preventing any option collisions) and be included in `platodoom`'s workspace runtime bundle manifest (`bin/platodoom.mjs`) so it runs identically from any working directory:
- **`platodoom rsi preflight [--fleet <colab|colab-agy>] [--model <alias>] [--gpu <tier>] [--dry-run]`**
  - Zero LLM calls, zero GPU boot.
  - Verifies: Qwen4 model/GPU hardware eligibility (`H100` / `G4` / `A100-80GB` for FP8; `G4` only for BF16/NVFP4 or `qwen4-obliteratus-35b`), valid non-mock `platodoom` Colab auth, `omp` + `bun` binaries, `agy` binary (only when `agy` is active in the selected fleet), `myCastle` and `agy-skills` git checkouts + remotes + `GEMINI.md`, `gh auth status` (when live PRs apply), and structural prompt asset integrity (all 10 `myCastle/scorers/*.md` + `myCastle/rsi/self-improvement-agent.md` present with valid YAML frontmatter, matching `name`/`mode`, and mandatory `<!-- RSI_INTERNAL_AGENT:` marker—without rejecting `myCastle`'s existing `provider`/`model` frontmatter).
- **`platodoom rsi run [options]`**
  - `--stage <extract|score|improve|all>` (default: `all`)
  - `--mode <seed|weekly>` (default: `weekly`)
  - `--since <date|iso>`
  - `--limit <n>` (default: `75` for `seed`, unlimited for `weekly`; `0` = unlimited)
  - `--run-id <id>` (resume or target an existing run; when omitted on `--stage score` or `--stage improve`, resolves the latest run containing the required prerequisite artifact)
  - `--fleet <colab|colab-agy>` (default: `colab`)
  - `--model <alias>` (default: `qwen4-35b-official`)
  - `--gpu <tier>` (default: model's preferred eligible tier, e.g. `H100`, or attached warm compatible GPU)
  - `--single-chat` / `--separate-scorers` (default: `--separate-scorers`)
  - `--concurrency <n>` (remote Colab `omp` workers; default: **`2` on `H100`/`G4`**, **`1` on `A100-80GB`**; respects explicit positive integer overrides)
  - `--agy-concurrency <n>` (local `agy` workers in `colab-agy`; strictly default **`1`** to protect 8 GB host RAM, independent of `--concurrency`)
  - `--dry-run`, `--no-watermark`, `--force-rescore`, `--session <session_id>`, `--scorer <scorer_name>`, `--wait-for-quota`
  - `--timeout <duration>`, `--per-call-timeout <duration>` (strictly **opt-in**; default: none / unlimited)
- **`platodoom rsi status`**
  - Deterministic local summary (`< 1s`, zero LLM calls) displaying `~/.rsi/` path, watermark counts (`scored_ids`, `rsi_internal_ids`, last run), live `agy-skills` and `myCastle` commit SHAs, and the latest run's per-scorer table with deltas vs. the prior watermarked run.
- **`platodoom rsi trend [--last N] [--from <RUN_ID>] [--to <RUN_ID>] [--include-calibration]`**
  - Deterministic chronological comparison table (`< 1s`, zero LLM calls) across runs in `~/.rsi/runs/` showing date, mode, session count, `agy-skills`/`myCastle` SHAs, per-scorer pass rate, mean score, and signed deltas.

### 4.3 User-Agnostic Repository Resolution
Version-controlled files MUST contain zero hardcoded usernames, home directories, or credentials. Resolve repository paths deterministically in order:
1. Explicit environment override (`RSI_HOME`, `RSI_MYCASTLE_REPO`, `RSI_SKILLS_REPO`, `RSI_AGY_BIN`, `RSI_GH_BIN`).
2. `platodoom` user configuration (`rsi.mycastle_repo`, `rsi.skills_repo`, `rsi.home`).
3. User-agnostic defaults relative to `Path.home()` and the package root (`~/.rsi`, `~/.gemini/agy-skills`, `<repo_parent>/myCastle`, `~/Desktop/myCastle`, `~/myCastle`).
4. If `myCastle` or `agy-skills` cannot be found, fail fast in `preflight` with the exact `platodoom config set` / `export` command needed to configure it.

---

## 5. Operational Budgets, Edge Cases & Deterministic Failure Modes

### 5.1 Mandatory Operational Budgets
| Resource / Operation | Mandatory Budget / Envelope | Physical Basis |
|---|---|---|
| **Colab GPU Provisioning per Run** | At most **`1`** Colab GPU VM booted per run, strictly text-only (`--no-vision`, skipping interactive `Vision? [y/N]` prompt automatically), reused across every Step 2 + Step 3 call, and **kept warm** after run completion | Eliminates redundant multi-minute Qwen4 cold boots and preserves warm GPU for follow-up runs or chat. |
| **Local 8 GB Mac RAM Protection** | Local `agy` semaphore strictly default **`1`** (`--agy-concurrency 1`), decoupled from remote Colab `--concurrency`; Step 2 `omp` workers run with `--no-lsp --no-skills --no-rules --no-context-files --no-extensions` | Prevents local `agy` (+16 MCP servers per process) or heavy `omp` plugins from triggering macOS OOM thrashing. |
| **GPU KV-Aware Colab Concurrency** | Default **`2`** concurrent `omp` calls on `H100` / `G4` (`~6.0 GiB` per 1M-tok seq) and **`1`** on `A100-80GB` (`~20.7 GiB` per 1M-tok seq); vLLM `--enable-prefix-caching` active | Maximizes throughput without KV eviction/preemption thrashing on `A100-80GB`. |
| **Timeout Discipline** | **No arbitrary default timeouts** on Colab cold boot, `omp` calls, `agy` calls, or overall runs; `--timeout` and `--per-call-timeout` strictly opt-in | Prevents aborting legitimate Qwen4 cold boots or multi-turn deep trace inspections. |
| **Local Read-Only Reporting (`status` / `trend`)** | **`< 1.0 s`** wall-clock latency, `0` LLM calls, `0` network calls | Instant operator feedback across historical runs from either `platodoom rsi` or `myCastle/bin/rsi`. |
| **External API Spend (`--fleet colab`)** | **`$0.00`** external API spend and **`0%`** Antigravity quota consumed | All inference runs exclusively on the operator's Colab Pro+ GPU. |

### 5.2 Deterministic Failure Modes & Recovery
Every structural breach or upstream error MUST fail fast with actionable diagnostics—never swallowing errors, masking failures as passes, or corrupting `~/.rsi/` state:
1. **Incompatible Qwen4 GPU Tier or Precision:** Selecting any Qwen4 model with an unsupported GPU tier (`T4`, `L4`, `A100` 40 GB, TPUs) or requesting `BF16` / `NVFP4` on 80 GB GPUs (`H100`/`A100-80GB`) MUST fail fast in `preflight` before GPU boot, naming valid GPU tiers.
2. **Invalid/Mock Colab Auth or Missing Binaries:** If `platodoom` Colab auth points only to a mock/unauthenticated profile, or `omp`/`bun` (or `agy` in `colab-agy`, or `gh` on live runs) is unavailable, `preflight` MUST fail fast with non-zero exit code and exact remediation steps.
3. **Isolated Scorer / Validation Error:** If an `omp` or `agy` scorer returns malformed JSON, an invalid label, or a `FAIL` lacking mandatory `evidence[]` / `implicated_files[]` even after its **1** same-session follow-up turn, record `status: "ERROR"` for that `(session_id, scorer_name)` pair only, continue all remaining tasks, and withhold that session from `watermark.json` `scored_ids`.
4. **Missing or Empty Native Trace:** If a manifest session's primary trace file is missing or 0 bytes at Step 2, immediately record `status: "ERROR"` for that session's scorers rather than guessing a pass.
5. **Quota Exhaustion (`429` on `agy`) or Operator Interrupt (`SIGINT`/`SIGTERM`):** Trip independent per-bucket circuit breakers cleanly, stop scheduling new tasks in the exhausted bucket, write `score-index.json` with `quota_paused` metadata preserving all completed verdicts, and print the exact `platodoom rsi run --run-id <RUN_ID> ...` resume command (or sleep until reset + auto-resume when `--wait-for-quota` is explicitly passed).
6. **Colab Endpoint / Tunnel Drop Mid-Run:** Detect unreachable endpoint / dropped `ngrok` tunnel cleanly without writing bogus verdicts; preserve all atomically saved scores, write current `score-index.json`, and print the exact `--run-id` resume command.
7. **Warm GPU Attachment:** If a compatible warm Qwen4 Colab endpoint is already active and reachable, attach and reuse it automatically without booting a second GPU or prompting `Vision? [y/N]`.
8. **Step 3 Write-Surface Violation:** If any file added, edited, or deleted in either isolated worktree falls outside the allowed markdown surface (including any accidental temp/untracked file), hard-abort before commit/push/PR, log every violating path, and preserve `~/.rsi/worktrees/<RUN_ID>/` for inspection.

---

## 6. Measurable `{correct required outputs}` Acceptance Matrix

Implementation is `{sufficient}` ONLY when verified end-to-end against real local Antigravity/Sandcastle files, real isolated git worktrees, and live Colab Qwen4 (`omp`) + `agy` execution (zero mocked LLM inference):

1. **Root-Cause Cleanup Verified (`{correctness}`):** Unauthorized `24 KB`/`400`-line `read_file` cap, `16`-step cap, `2,048`-token output cap, hardcoded `300s` timeout, and stale `18,000`-token Qwen4 Turn-0 offload ceiling are removed/fixed at their source; `omp` adapter cleanly forwards `--add-dir`, isolation flags, and `--session-dir` with zero `.sandcastle/tmp/` files created in git worktrees.
2. **Pre-Flight Positive & Negative Gates (`{correctness}`):** `platodoom rsi preflight` exits `0` with `0` LLM calls and `0` GPU boots when preconditions hold, and exits non-zero immediately when given an incompatible Qwen4 GPU tier, missing `myCastle`/`agy-skills` repo, missing `omp`/`agy`, or unauthenticated `gh` (on live runs).
3. **Default Full-Colab End-to-End Run via `omp` (`{functionality}`):** Running `platodoom rsi run --mode seed --limit 3 --no-watermark --dry-run` boots at most `1` text-only Colab Qwen4 GPU (keeping it warm after exit), runs Step 1 strictly on Antigravity + Sandcastle sources (`0` `platodoom` sessions included), completes Step 2 via `omp` producing all 10 `.json`/`.md` files per session + `score-index.json`, and completes Step 3 dry-run via `omp` inside isolated worktrees with `$0` external API spend and `0%` Antigravity quota consumed.
4. **Hybrid `colab-agy` Execution (`{functionality}`):** Running with `--fleet colab-agy` executes `trust-anti-reward-hacking-scorer`, `skill-attribution-scorer`, and Step 3 on `agy` (never exceeding `--agy-concurrency 1` default on the 8 GB host) while running the other 8 scorers on Colab Qwen4 via `omp`, producing one unified `score-index.json` and valid Draft PR / dry-run flow.
5. **Cross-Runner Interoperability, Self-Exclusion & Crash-Resume (`{correct required outputs}`):**
   - Both `platodoom rsi status`/`trend` and `myCastle/bin/rsi status`/`trend` read the exact same `~/.rsi/` run cleanly in `< 1s`.
   - `myCastle/bin/rsi preflight` continues exiting `0` (zero mutations to `myCastle/scorers/*.md` or `self-improvement-agent.md`).
   - All RSI-spawned `omp` and `agy` transcripts are archived under `~/.rsi/runs/<RUN_ID>/internal-transcripts/` and recorded in `rsi_internal_ids`, and a subsequent `extract` discovers `0` RSI-spawned sessions.
   - Resuming an interrupted `--run-id` skips all previously completed `(session_id, scorer_name)` verdicts and completes only the missing/error pairs atomically.
   - Step 3 write-surface guard deterministically blocks and preserves worktrees if any disallowed file path is modified or created.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map for `functional_specification_007.md` (`platodoom rsi`)

**Run ID:** `20261208T004811-059-ljfh`
**Branch:** `agent/codebase-mapper-20261208T004811-059-ljfh`
**Spec:** [`functional_specification_007.md`](../../functional_specification_007.md)

---

## 1. Current Project Shape & Entry Points

`platodoom-cli` is a dual Node.js + Python CLI package (`package.json`, `version: 1.0.1`):
- **Node.js Launcher & Runtime Bundler:** [`bin/platodoom.mjs`](../../bin/platodoom.mjs)
  - Computes a SHA-256 digest over `RUNTIME_BUNDLE_MANIFEST` (L16–L73), syncs Python runtime files into `<workspace>/.platodoom/runtime/`, manages the Python venv, and executes `python -m platodoom.cli <argv>`.
  - **Important:** Any new `platodoom/rsi*` module(s) MUST be added to `RUNTIME_BUNDLE_MANIFEST` (L16–L73) so `platodoom rsi` runs identically from any working directory.
- **Python CLI Entry Point:** [`platodoom/cli.py`](../../platodoom/cli.py)
  - `main(argv)` (L744–L1222) performs **early subcommand dispatch** before `build_arg_parser()` (L676–L732) for `standby`, `films`, `web-api`, `batch`, and `watchdog` (L746–L784).
  - `platodoom rsi` currently **does not exist** anywhere in `platodoom/`, `scripts/`, or `bin/platodoom.mjs`.
- **Configuration Store:** [`platodoom/config.py`](../../platodoom/config.py)
  - `DEFAULT_USER_CONFIG_SCHEMA` (L25+) and `resolve_platodoom_config()`, `get_user_config_value()`, `set_user_config_value()` power `platodoom config get|set|path` (`_cmd_config` in `platodoom/cli.py` L204–L270).
  - Currently has no `rsi` section (`rsi.mycastle_repo`, `rsi.skills_repo`, `rsi.home`).
- **Companion External Repositories & Store (Read-Only Ground Truth):**
  - `myCastle`: `/Users/diesel/Desktop/myCastle` — contains untouched `scorers/*.md` (10 rubrics), `rsi/self-improvement-agent.md`, and sibling Node.js RSI runner `rsi/{cli,config,extract,qwen-coalesce,diff-gen,score,improve,guardrails,git-gh,state,report,preflight,agy-runner,fs-utils}.mjs` (`bin/rsi`).
  - `agy-skills`: `/Users/diesel/.gemini/agy-skills` — contains `GEMINI.md`, `qwen/*.md`, `skills/**/*.md`.
  - Shared local store: `~/.rsi/` (`state/watermark.json`, `runs/<RUN_ID>/`, `worktrees/<RUN_ID>/`).

---

## 2. End-to-End Dataflow & Storage (Current State)

1. **CLI → Session / Endpoint Lifecycle:**
   - `platodoom/cli.py` parses flags, constructs `PlatodoomSession` (`platodoom/session.py`), and calls `session.try_attach_warm_endpoint()` (L3171) or `session.ensure_endpoint()` (L3345).
   - `ensure_endpoint()` delegates Colab VM provisioning to `scripts/provision_colab_serving.py`, which builds and runs `notebooks/serve_sandcastle_vllm.ipynb`.
   - Cell 5 (`_build_cell5_tunnel_code` in `scripts/provision_colab_serving.py` L2466–L2520) starts `ngrok` primary (using `NGROK_AUTHTOKEN`) and falls back to Cloudflare Quick Tunnel (`cloudflared` → `trycloudflare.com`) only if `ngrok` fails.
   - Multi-consumer endpoint sharing and idle lifecycle are managed via `platodoom/leases.py` (`acquire_lease` L408, `release_lease` L639, `heartbeat_lease`, `inspect_endpoint_leases`).
2. **Agent Turn Execution (`omp` Adapter vs. Legacy Loop):**
   - `PlatodoomSession.run_turn()` (`platodoom/session.py` L5954–L6290) delegates interactive/subagent turns to `scripts/omp_qwen_adapter.py:run_omp_turn()` (L1704+) when `use_omp_harness` is true (L6046–L6160).
   - `run_omp_turn()` probes `/models` via `curation/api_client.py:probe_colab_qwen_endpoint()`, computes context budgets via `platodoom/catalog.py:resolve_model_context_profile()`, writes `models.yml` via `sync_omp_models_yml()`, writes an ephemeral config overlay, and spawns `omp -p --mode json ...` via `subprocess.Popen`, streaming NDJSON events back.
   - **Current Bottlenecks / Unauthorized Caps in This Flow:**
     - `platodoom/tools.py`: `MAX_READ_FILE_LINES = 400` (L199) and `MAX_READ_FILE_BYTES = 24576` (L200) cap `tool_read_file()` (L482, L531–L557).
     - `platodoom/session.py`: `run_turn()` defaults `max_tool_steps: int = 16` (L5957), pops `max_tokens` with default `2048` (L6181), and passes hardcoded `timeout_sec=300.0` to `_consume_chat_completion_stream()` (L1861, L6274).
     - `platodoom/catalog.py`: `resolve_model_context_profile()` sets `baseline_r_out, class_cap = 8192, 18000` for `eff_window >= 65536` (L6726), clamping `max_turn0_prompt_tokens` to `18,000` even on Qwen4's `1,048,576` (`1M`) context window.
     - `scripts/omp_qwen_adapter.py`: `enable_preflight_offload: bool = True` (L1738) offloads prompts exceeding `max_turn0_prompt_tokens` into `.sandcastle/tmp/` (L1386–L1501), which would pollute git worktrees during Step 3.
     - `platodoom/config.py` (L54) & `bin/platodoom.mjs` (L212): Default `auth.tunnel_provider` is labeled `"cloudflare"`, contradicting Cell 5 (`ngrok` primary, Cloudflare fallback), and `platodoom/onboarding.py:get_auth_status()` (L105–L111) propagates that label.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Function | Purpose & Signature / Return | Reuse in `platodoom rsi` |
|---|---|---|---|
| [`scripts/omp_qwen_adapter.py`](../../scripts/omp_qwen_adapter.py) | `run_omp_turn(...)` (L1704) | Executes `omp -p --mode json` against Colab endpoint; returns `{ok, exit_code, error, response, reasoning, tool_events, files_modified, steps, context_window, omp_session_id}` | Reuse for all Step 2 (`omp`) scorer calls and Step 3 (`omp`) self-improvement agent after extending flags & disabling Turn-0 offload |
| [`scripts/omp_qwen_adapter.py`](../../scripts/omp_qwen_adapter.py) | `resolve_omp_runtime_env(...)` (L295) | Locates `omp` & `bun` binaries and builds env; raises `FileNotFoundError` if missing | Reuse in `platodoom rsi preflight` and `run_omp_turn` |
| [`platodoom/session.py`](../../platodoom/session.py) | `PlatodoomSession.try_attach_warm_endpoint(...)` (L3171), `ensure_endpoint(...)` (L3345), `release_lease()` (L2925) | Attaches to compatible warm Colab GPU or boots 1 isolated GPU; manages leases | Reuse to boot/attach **at most 1** text-only (`enable_vision=False`) Qwen4 GPU per run and keep it warm on exit (`release_lease()` without terminating VM) |
| [`platodoom/catalog.py`](../../platodoom/catalog.py) | `get_model_catalog()`, `resolve_model_profile()`, `resolve_model_context_profile()` (L6700–L6826) | Model metadata (`qwen4-35b-official`, `qwen4-obliteratus-35b`, `supported_hardware_tiers`, `default_precision_by_gpu`, `max_model_len=1048576`) | Reuse for GPU/precision validation in `preflight` and KV-aware concurrency defaults (`H100`/`G4` → `2`, `A100-80GB` → `1`) |
| [`platodoom/onboarding.py`](../../platodoom/onboarding.py) | `get_auth_status()` (L72–L134) | Checks `colab_logged_in` (non-mock browser profile), `hf_token_configured`, `ngrok_token_configured`, `tunnel_provider` | Reuse in `platodoom rsi preflight` to verify non-mock Colab auth |
| [`platodoom/config.py`](../../platodoom/config.py) | `resolve_platodoom_config()`, `get_user_config_value()`, `set_user_config_value()` | Reads/writes `~/.platodoom/config.json` | Reuse for `rsi.mycastle_repo`, `rsi.skills_repo`, `rsi.home` resolution |
| [`curation/api_client.py`](../../curation/api_client.py) | `probe_colab_qwen_endpoint()`, `normalize_colab_endpoint_url()`, `resolve_serving_bearer_token()` | Probes `/models` and `/health`, resolves bearer token | Reuse for endpoint liveness & warm-GPU compatibility checks |
| [`platodoom/leases.py`](../../platodoom/leases.py) | `acquire_lease()`, `heartbeat_lease()`, `release_lease()` | Lease tracking without tearing down warm Colab VMs | Reuse to hold lease during `platodoom rsi run` and release on exit |

---

## 4. Required Code Edits, Additions & Callers

### A. Root-Cause Fixes in Existing Modules (Spec 007 §1.2)
1. **[`platodoom/tools.py`](../../platodoom/tools.py):** Remove the unauthorized `MAX_READ_FILE_LINES = 400` and `MAX_READ_FILE_BYTES = 24576` caps in `tool_read_file()` (L199–L200, L218, L482, L531–L557).
2. **[`platodoom/session.py`](../../platodoom/session.py):** Remove the unauthorized `max_tool_steps: int = 16` cap (L5957), `max_tokens=2048` fallback (L6181), and hardcoded `timeout_sec=300.0` in `_consume_chat_completion_stream()` (L1861, L6274) — keeping `stream=True` and opt-in timeouts only.
3. **[`platodoom/catalog.py`](../../platodoom/catalog.py):** Fix `resolve_model_context_profile()` (L6726) so `1M`-context models (e.g., Qwen4 `eff_window == 1048576`) do not get artificially clamped to `class_cap = 18000` for `max_turn0_prompt_tokens`.
4. **[`scripts/omp_qwen_adapter.py`](../../scripts/omp_qwen_adapter.py):**
   - Extend `run_omp_turn()` (L1704+, command builder L2032–L2075) to accept and forward:
     - `add_dirs: Optional[Sequence[Path | str]]` → repeatable `--add-dir <path>`
     - `no_skills: bool = False` → `--no-skills`
     - `no_rules: bool = False` → `--no-rules`
     - `no_context_files: bool = False` → `--no-context-files`
     - `no_extensions: bool = False` → `--no-extensions`
     - `no_lsp: bool = False` → `--no-lsp` (independently of `tools`)
     - `max_time_sec: Optional[float] = None` → `--max-time <sec>` (only when explicitly set)
   - Ensure callers can set `enable_preflight_offload=False` so zero `.sandcastle/tmp/` files are ever created in git worktrees.
5. **[`platodoom/config.py`](../../platodoom/config.py) (L54), [`bin/platodoom.mjs`](../../bin/platodoom.mjs) (L212), [`platodoom/onboarding.py`](../../platodoom/onboarding.py) (L105–L111):** Align default `tunnel_provider` label to `"ngrok"` (with Cloudflare Quick Tunnel as automatic fallback, matching `scripts/provision_colab_serving.py` Cell 5).

### B. New `platodoom rsi` Modules & Integration Callers
1. **CLI Dispatch & Bundle Manifest:**
   - [`platodoom/cli.py`](../../platodoom/cli.py): Add early `if raw_argv and raw_argv[0].lower() == "rsi":` dispatch in `main()` (L746+) before `build_arg_parser()` to avoid option collisions.
   - [`bin/platodoom.mjs`](../../bin/platodoom.mjs): Add all new `platodoom/rsi*.py` files to `RUNTIME_BUNDLE_MANIFEST` (L16–L73).
   - [`platodoom/config.py`](../../platodoom/config.py): Add `"rsi": {"home": None, "mycastle_repo": None, "skills_repo": None}` to `DEFAULT_USER_CONFIG_SCHEMA` so `platodoom config set rsi.*` works cleanly.
2. **New `platodoom/rsi/` (or `platodoom/rsi*.py`) Subsystem:**
   - **Config & Repo Resolution:** User-agnostic resolution (`RSI_HOME`, `RSI_MYCASTLE_REPO`, `RSI_SKILLS_REPO`, `RSI_AGY_BIN`, `RSI_GH_BIN` → `platodoom` config → `Path.home()` / `<repo_parent>/myCastle` / `~/Desktop/myCastle` / `~/myCastle`).
   - **Preflight (`platodoom rsi preflight`):** Zero LLM calls / zero GPU boot; checks Qwen4 model/GPU tier/precision compatibility, non-mock Colab auth, `omp`/`bun`, `agy` (when `colab-agy`), `gh auth status` (when live), `myCastle` + `agy-skills` repos, and 10 `myCastle/scorers/*.md` + `myCastle/rsi/self-improvement-agent.md` integrity (without mutating frontmatter).
   - **Step 1 (`extract`):** Read-only SQLite query on `~/.gemini/antigravity-cli/conversation_summaries.db`, scan `~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl`, auto-discover `<project>/.sandcastle/logs/*.log` (excluding `~/.platodoom/sessions/` and `<project>/.platodoom/sessions/`), lossless Qwen token-delta coalescing (`qwen-logs/<id>.jsonl`), eligibility/self-exclusion (`rsi_internal_ids`, `<!-- RSI_INTERNAL_AGENT:` marker, active sessions, `image-generator`, trivial Q&A), stratified `seed` selection, read-only `diffs/<id>.patch`, atomic `manifest.json`.
   - **Step 2 (`score`):** 10 independent scorers (`--separate-scorers` default or `--single-chat`), diff-gated `not_applicable` short-circuit (0 LLM calls), fleet routing (`colab` vs `colab-agy`), strict JSON/evidence/implicated_files validation with at most 1 same-session `--continue`/`--resume` retry, atomic `<scorer>.{json,md}` / `.error.json`, `score-index.json`, safe `watermark.json` commit, quota/interrupt/tunnel-drop circuit breakers.
   - **Step 3 (`improve`):** Failure-only filter (0 LLM calls if 0 FAILs), isolated git worktrees `~/.rsi/worktrees/<RUN_ID>/` on `rsi/<RUN_ID>`, verbatim `self-improvement-agent.md` rendering, `omp` (`colab`) or `agy` (`colab-agy`) execution, deterministic write-surface guardrail (`myCastle/rsi/guardrails.mjs` rules), `--dry-run` diff export vs live `gh pr create --draft`.
   - **Reporting (`status`, `trend`):** `< 1.0s` local read-only tables over `~/.rsi/` compatible with both `platodoom rsi` and `myCastle/bin/rsi`.

