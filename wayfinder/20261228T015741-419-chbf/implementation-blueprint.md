# Implementation Blueprint (Auto-Bridged Stage 2 for FS-044 Part 2 Run `20261228T015741-419-chbf`)

## FS-044 PART 2 OF 6 Governance, Worktree/Shim Integrity & Work Preservation Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Eliminate the root cause of `ERR-02` and `ERR-03` directly—never swallow `FileNotFoundError` or rely on stale in-memory caches; fail fast with typed `HARNESS_BOOTSTRAP_ERROR` on genuine bootstrap failure; keep `.sandcastle/` strictly excluded from git commits (FS-026 clean-diff invariant).
- **STRICT PART 2 SCOPE ONLY (`platodoom/rsi/fs_utils.py`, `platodoom/afk/{blackboard,sandcastle_engine,polish_loop,git_stacking,coordinator,state}.py` & Part 2 pytest suites):**
  - **IN SCOPE (§3.1, §3.2, §8 rows 3 & 6, §9 rows 4–5, §10 #2 & #3):**
    1. **Physical Disk Verification in Directory Helpers (`platodoom/rsi/fs_utils.py`):**
       - Fix `ensure_dir_cached(dir_path)` so a cached hit MUST verify `target.is_dir()` physically on disk before returning; if the directory was removed externally or via `git clean -fd`, re-create it (`mkdir(parents=True, exist_ok=True)`) transparently in the same long-lived daemon process.
    2. **Multi-Round Reset Boundary & Pre-Dispatch Harness Readiness Gate (`platodoom/afk/blackboard.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/polish_loop.py`):**
       - Define a typed `HarnessBootstrapError` (`code='HARNESS_BOOTSTRAP_ERROR'`) and a deterministic shim-readiness verification helper that ensures `.sandcastle/bin/blackboard` and `.sandcastle/bin/context-manifest` physically exist on disk as executable (`0o755` / `os.access(..., os.X_OK)`) files while keeping `.sandcastle/` excluded via `.git/info/exclude` (never modifying tracked `.gitignore` or staging harness artifacts).
       - In `polish_loop.py`, immediately after Round `N >= 2` executes `git reset --hard` + `git clean -fd`, re-materialize and verify harness shims before launching any Round `N >= 2` stage (`<= 2.0 s`).
       - In `sandcastle_engine.py`, invoke the pre-dispatch harness readiness gate immediately before spawning any Stage 1–4 agent subprocess (Round 1 and every Round `N >= 2`), failing fast with `HARNESS_BOOTSTRAP_ERROR` if any required shim cannot be materialized.
    3. **Completed-Work Preservation on Late-Stage Failures (`platodoom/afk/polish_loop.py`, `platodoom/afk/git_stacking.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/state.py`):**
       - Track the latest verified implementation commit SHA produced by Stage 3/4 (or `best_checkpoint['commit_sha']` / verified `HEAD` ahead of `anchor_sha`) across rounds—including when a subsequent polish round, review gate, or infrastructure call raises an exception mid-loop (attach/expose the latest verified SHA so `coordinator.py` can always read it in error/finally paths!).
       - Add a deterministic recovery-branch preservation helper in `git_stacking.py` creating a named local git branch `afk-saved/<turn_id>` pointing to the latest verified commit BEFORE `cleanup_turn_checkpoints` and `cleanup_turn_worktree` run, whenever a turn terminates without shipping a PR due to an infrastructure failure (`COLAB_UNAVAILABLE`, `HARNESS_BOOTSTRAP_ERROR`, etc.) or exhausted polish rounds.
       - Enforce a hard retention cap of at most **`5`** `afk-saved/*` branches per repository, automatically pruning the oldest saved recovery branches (ordered deterministically by commit/ref timestamp) so local git ref tables stay bounded.
       - Record `preserved_branch` and `preserved_commit_sha` in `turn_result`, AFK state (`platodoom/afk/state.py`), and the failure notification message in `coordinator.py` so the operator (and Part 3's consolidated Telegram alert) can report the exact recovery branch and SHA.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do NOT implement Part 3's provider cooldown enforcement, outage circuit breakers, Telegram deduplication, or RSI quota-queue hygiene (keep `coordinator.py` edits strictly focused on pre-teardown work preservation & recording `preserved_branch`/`preserved_commit_sha`). Do NOT edit `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/{cli,repl,session,terminal_ui}.py`, `platodoom/afk/appliance.py`, `platodoom/afk/provider_status.py`, `platodoom/afk/llm_runner.py`, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram*.py`, `platodoom/afk/cli.py`, `platodoom/rsi/{state,omp_runner,improve,afk,score}.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,3,4,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part2_worktree_shim_preservation.py` against real temporary git repositories and real git worktrees verifying: (1) `ensure_dir_cached` transparently re-creates a directory after external `shutil.rmtree` in the same process; (2) real multi-round `git reset --hard` + `git clean -fd` -> Round 2 executes blackboard & agent dispatch with `0` `ENOENT` errors and verified `0o755` shims (`<= 2.0 s`), while keeping `.sandcastle/` untracked/unstaged; (3) unrecoverable shim failure raises typed `HARNESS_BOOTSTRAP_ERROR` pre-dispatch; (4) simulating a late-stage infrastructure crash or exhausted polish rounds after a verified Stage 3/4 commit preserves the commit on `afk-saved/<turn_id>` (verified via real `git branch` and `git show`), surfaces branch & SHA in `turn_result` and AFK state, and bounds retention to `<= 5` `afk-saved/*` branches across `7+` simulated failures — plus keep `tests/test_fs026_part1_afk_foundation.py` and `tests/test_fs026_part2_afk_factory_e2e.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_044.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T015741-419-chbf/refined-specification.md`, `wayfinder/20261228T015741-419-chbf/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T015741-419-chbf/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Specification & Execution DAG — FS-044 Part 2 of 6

**Run ID:** `20261228T015741-419-chbf`  
**Branch:** `agent/architecture-planner-20261228T015741-419-chbf`  
**Authoritative Scope:** `functional_specification_044.md` **Part 2 of 6 ONLY** (`§1` [ERR-02, ERR-03], `§3.1`, `§3.2`, `§8` rows 3 & 6, `§9` rows 4–5 + row 1 work-preservation hook, `§10` #2 & #3)  
**Authoritative Evaluation Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`  
**Single-Owner Stage 3 Implementer:** `architecture-implementer` (zero parallel Stage 3 worktree collision risk)

---

## 1. Architectural Scope, Invariants & First-Principles Physical Model

### 1.1 Hard Scope & Packaging Boundaries

All Part 2 edits integrate strictly into **9 existing runtime modules** already listed in `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` (183 entries — verified for exact parity with `bin/platodoom.mjs` by `tests/test_fs026_part1_afk_foundation.py::test_09` and `tests/test_fs026_part2_afk_factory_e2e.py::test_group1`) plus **1 new verification test suite**:

| Category | Exact File Paths | Ownership |
|---|---|---|
| **In-Scope Production Modules (9)** | `platodoom/rsi/fs_utils.py`, `platodoom/afk/local_watchers.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/state.py`, `platodoom/afk/git_stacking.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/polish_loop.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/__init__.py` | `architecture-implementer` |
| **In-Scope Verification Suite (1)** | `tests/test_fs044_part2_worktree_shim_preservation.py` | `architecture-implementer` |
| **Strictly Deferred (DO NOT MODIFY)** | `platodoom/afk/{appliance,control_plane,llm_runner,outer_loop_hook,provider_status,satisfaction_judge,telegram,telegram_commands,cli}.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, `platodoom/rsi/{state,omp_runner,improve,afk,score}.py`, `curation/`, `scripts/`, `notebooks/`, `platodoom/films*.py`, `web/`, `server/` | Parts 1, 3, 4, 5, 6 |

> **Backward-Compatibility Invariant for Deferred Callers:** `control_plane.run_sandcastle_engine_turn()` (`platodoom/afk/control_plane.py:910`), `appliance.run_appliance_foreground()` (`platodoom/afk/appliance.py:618`), and `outer_loop_hook.run_post_turn_rsi_hook()` (`platodoom/afk/outer_loop_hook.py:430`) are strictly read-only in Part 2. Every edited function preserves 100% existing required parameters; any new parameters are strictly keyword-optional with safe defaults.

### 1.2 Root-Cause Architectural Resolution (`ERR-02` & `ERR-03`)

1. **`ERR-02` (Multi-Round `[Errno 2] No such file or directory: '.../.sandcastle/bin/blackboard'`):** Eliminated at all three compounding root causes simultaneously (defense-in-depth):
   - **Root Cause A (`platodoom/rsi/fs_utils.py`):** `_ENSURED_DIRS` blindly returned on cache hits without verifying physical disk existence (`target.is_dir()`). Fixed so every cache hit verifies `target.is_dir()` (`~2–10 µs` local `stat()`), evicts stale entries if absent/replaced, re-creates the directory, and asserts `target.is_dir()`. `write_atomic()` adds a single bounded parent re-materialization retry on TOCTOU `FileNotFoundError`.
   - **Root Cause B (`platodoom/afk/blackboard.py`):** Linked worktree `.git` exclusion wrote `.sandcastle/` to `<wt_git_dir>/info/exclude` (which Git ignores!) instead of `<common_dir>/info/exclude` (`git rev-parse --git-path info/exclude`), causing `git clean -fd` to delete `.sandcastle/` AND exposing `.sandcastle/` to `git status`. Furthermore, `bb_shim.write_text(...)` overwrote executable shims in-place (creating truncation and `ETXTBSY` hazards under parallel agent dispatch). Fixed by resolving `(git_dir, common_dir)` via `resolve_git_dirs(root)`, writing `.sandcastle/` atomically under a lock to `<common_dir>/info/exclude`, writing shims atomically with `write_atomic(..., mode=0o755)` + explicit `os.chmod(..., 0o755)`, and postcondition-verifying via `verify_harness_shims_ready(root)`.
   - **Root Cause C (`platodoom/afk/sandcastle_engine.py` & `platodoom/afk/polish_loop.py`):** `_execute_stage_roles()` previously called `board.start()` BEFORE `bootstrap_shims()` and OUTSIDE `try...finally`, leaking `BlackboardServer` threads/sockets on bootstrap failure, and lacked a pre-dispatch readiness gate; `polish_loop.py` did not check `git reset --hard` / `git clean -fd` return codes or re-materialize/verify shims before Round `N >= 2`. Fixed by placing `bootstrap_shims(repo_dir)` before `board.start()`, moving `board.start()` + `ensure_worktree()` inside `try...finally`, enforcing `verify_harness_shims_ready()` immediately before every agent invocation (with 1 bounded `bootstrap_shims()` recovery or immediate fail-fast `HarnessBootstrapError`), and enforcing reset-status check + `bootstrap_shims(eff_wt)` at the Round `N >= 2` boundary.

2. **`ERR-03` (Silent Destruction of Verified Implementation Commits on Late-Stage Failures):** Eliminated across all 5 late-stage failure boundaries:
   - **Boundary 1 (Stage 4 crash after Stage 3 merged into `plan_wt`):** `sandcastle_engine.run_configured_pipeline()` pins GC-safe checkpoint refs (`refs/afk-checkpoints/<turn_id>/inner-<round_run_id>-i<iter>-s<3|4>`) immediately after Stage 3 and Stage 4 merge into `plan_wt`, BEFORE Stage 4 or subsequent iterations execute and BEFORE `finally:` tears down `plan_branch`.
   - **Boundary 2 (Stage B or Stage C crash after Stage 3/4 + Stage A succeeded):** `polish_loop.run_satisfaction_polish_loop()` pins `refs/afk-checkpoints/<turn_id>/round-<R>-impl` right after `run_sandcastle_engine_turn()` merges into `eff_wt` and `refs/afk-checkpoints/<turn_id>/round-<R>-stage-a` right after `stage_a["passed"] == True`, BEFORE Stage B or Stage C executes.
   - **Boundary 3 (Round `N >= 2` crash after Round 1 built code, including when Round 1 failed Stage A and Round 2 reset `eff_wt` to `anchor_sha`):** Because `round-1-impl`, `round-1-stage-a`, and `round-1` are already pinned under `refs/afk-checkpoints/<turn_id>/`, Round 2 resets or crashes cannot erase Round 1's verified commit.
   - **Boundary 4 (Exhausted polish rounds with remaining defects — both `blocked` and `best_effort_blocked`):** `coordinator.execute_turn_for_signal()` gates PR stacking strictly on `polish_res["status"] == "passed" and best_ckpt is not None and not dry_run`. Turns that exhaust polish rounds with remaining Stage C `BLOCK` defects (`best_effort_blocked`) or Stage A / `INSUFFICIENT_EVIDENCE` failures (`blocked`) DO NOT ship broken PRs onto `afk_branch` or falsely mark specs complete; instead they transition to `status = "blocked"` and preserve the Best-of-N (`best_ckpt["commit_sha"]`) or latest verified commit onto `refs/heads/afk-saved/<turn_id>`.
   - **Boundary 5 (Stacking / PR push failure or unexpected `Exception` / `HarnessBootstrapError` / `PlatodoomRunnerError` / `BaseException`):** `coordinator.py` runs an idempotent `_preserve_work_if_needed(...)` helper BEFORE `record_task_attempt()`, BEFORE `_notify_telegram_optional()`, BEFORE `return turn_result`, and as a safety net in `finally:` strictly BEFORE `cleanup_turn_checkpoints()` and `cleanup_turn_worktree()`.
   - **Zero-False-Positive Baseline Invariant:** Candidates are compared against `anchor_sha = quality_contract["quality_anchor_sha"] or worktree_info["base_sha"]` using `commit_has_project_changes(...)` (filtering both `is_factory_scratch_path` and turn-scoped `wayfinder/<turn_id>*`, `handoff/<turn_id>*`, `assets/<turn_id>*`). A turn failing during triage/spec/orchestrator or Stage 1/2 with zero non-scratch project diffs creates **0** `afk-saved/*` branches.
   - **Bounded Local Ref Retention (`<= 5` per repo):** Every preservation runs `prune_preserved_work_branches(repo_path, max_keep=5, keep_branches=(branch_name,))` using strictly monotonic nanosecond ref timestamps (`st_mtime_ns` with `+1ms` monotonic guard on creation) so rapid back-to-back failures deterministically keep the 5 newest recovery branches and prune older `refs/heads/afk-saved/*` refs only.

### 1.3 First-Principles Latency, I/O & Memory Budget Proof (`FS-044 §8`)

| Operation | Physical Syscalls / Subprocesses | Modeled Latency | Mandatory Budget (`§8`) | Headroom |
|---|---|---|---|---|
| `ensure_dir_cached(path)` (warm hit) | 1 `stat()` (`is_dir()`) | `0.002–0.01 ms` | `<= 2,000 ms` | `> 200,000×` |
| `ensure_dir_cached(path)` (post-deletion recovery) | 1 `stat()` + `mkdir(parents=True)` + 1 `stat()` | `0.1–0.5 ms` | `<= 2,000 ms` | `> 4,000×` |
| Round `N >= 2` reset + clean + `bootstrap_shims` + `verify_harness_shims_ready` | `git reset --hard` (`~20 ms`) + `git clean -fd` (`~15 ms`) + 2× atomic `write_atomic(0o755)` (`~12 ms`) + `<common_dir>/info/exclude` check (`~0.2 ms`) + 2× `stat/access/shebang` (`~0.2 ms`) | `~45–100 ms` (`0.05–0.10 s`) | `<= 2.0 s` | `20×` |
| Pre-dispatch readiness gate (`_run_one`) | Fast path: 2× `stat/access/shebang` (`~0.2 ms`); Recovery path: 1× `bootstrap_shims` (`~15 ms`) | `0.2–15 ms` | `<= 2.0 s` | `130×` |
| Pre-teardown work preservation + `<= 5` pruning + state persistence | `git for-each-ref` (`~8 ms`) + `git diff --name-only` (`~15 ms`) + `git update-ref` (`~6 ms`) + `prune` (`~15 ms`) + `flock` atomic JSON write (`~10 ms`) | `~55–90 ms` | Bounded `<= 5` refs/repo, `0` extra worktrees, `0` network | `O(1)` amortized |

---

## 2. End-to-End System Dataflow & State Machine

### 2.1 Multi-Round Worktree, Shim & Checkpoint Dataflow

```mermaid
flowchart TD
    A["coordinator.execute_turn_for_signal()"] --> B["provision_turn_worktree() -> afk-turn/&lt;turn_id&gt;"]
    B --> C["ensure_repo_quality_contract() -> anchor_sha"]
    C --> D["polish_loop.run_satisfaction_polish_loop(r_num = 1..max_rounds)"]

    D --> E{"r_num >= 2?"}
    E -- "Yes" --> F["git reset --hard reset_target + git clean -fd (checked rc)"]
    F --> G["blackboard.bootstrap_shims(eff_wt) -> 0o755 + common_dir/info/exclude + verify"]
    E -- "No (Round 1)" --> H["control_plane.run_sandcastle_engine_turn() [UNMODIFIED]"]
    G --> H

    H --> I["sandcastle_engine.run_configured_pipeline()"]
    I --> J["Stage 1..4: _execute_stage_roles()"]
    J --> J1["1. bootstrap_shims(repo_dir) -> verify 0o755 (BEFORE board.start)"]
    J1 --> J2["2. try: board.start() + ensure_worktree(agent/&lt;role&gt;)"]
    J2 --> J3["3. ThreadPoolExecutor: _run_one() -> verify_harness_shims_ready() -> _invoke()"]
    J3 --> J4["4. merge_into(plan_wt) + finally: board.stop() + teardown role worktrees"]
    J4 --> K{"Stage 3 or 4?"}
    K -- "Yes & non-scratch diff" --> L["Pin refs/afk-checkpoints/&lt;turn_id&gt;/inner-&lt;rid&gt;-i&lt;iter&gt;-s&lt;3|4&gt;"]
    K -- "No" --> M["Next stage / merge plan_branch -> eff_wt"]
    L --> M

    M --> N["Pin refs/afk-checkpoints/&lt;turn_id&gt;/round-&lt;R&gt;-impl (if non-scratch diff vs anchor_sha)"]
    N --> O["Stage A Fast Gate"]
    O -- "Passed" --> P["Pin refs/afk-checkpoints/&lt;turn_id&gt;/round-&lt;R&gt;-stage-a"]
    O -- "Failed" --> Q["Round R+1 recovery / loop break (round-R-impl preserved!)"]
    P --> R["Stage B Live Capture -> Stage C Judge"]
    R --> S["create_round_checkpoint() -> refs/afk-checkpoints/&lt;turn_id&gt;/round-&lt;R&gt;"]
    S --> T["evaluate_best_of_n_promotion() -> update best_checkpoint"]
    T -- "PASS" --> U["Early Exit: status='passed'"]
    T -- "BLOCK & r < max" --> D
    T -- "Exhausted" --> V["Exit: status='best_effort_blocked' or 'blocked'"]
```

### 2.2 Pre-Teardown Work Preservation & Notification Dataflow (`coordinator.py`)

```mermaid
flowchart TD
    S["Turn Outcome in execute_turn_for_signal()"] --> C1{"polish_res.status == 'passed'<br/>AND best_ckpt != None<br/>AND not dry_run?"}
    C1 -- "Yes" --> STK["stack_verified_turn_and_update_pr()"]
    STK -- "Success" --> SHIP["status='shipped', record_task_attempt(passed=True), Telegram Shipped"]
    STK -- "Raises Exception" --> EXC["Exception Handler Path"]

    C1 -- "No: dry_run & passed" --> DRY["status='completed' (no branch mutation)"]
    C1 -- "No: blocked / best_effort_blocked" --> BLK["status='blocked'"]
    S -- "Raises PlatodoomRunnerError" --> PRR["PlatodoomRunnerError Handler"]
    S -- "Raises HarnessBootstrapError" --> HBE["HarnessBootstrapError Handler"]
    S -- "Raises Exception / Interrupted" --> EXC

    BLK --> PRES["_preserve_work_if_needed(reason, error_code) [IDEMPOTENT]"]
    PRR --> PRES
    HBE --> PRES
    EXC --> PRES

    PRES --> RES["git_stacking.resolve_latest_preservable_commit() (Tiers 5..0)"]
    RES -- "None (no project diff vs anchor_sha)" --> NONE["preserved_branch=None, preserved_commit_sha=None"]
    RES -- "Valid commit_sha" --> BR["git_stacking.preserve_turn_work_branch()"]
    BR --> BR1["git update-ref refs/heads/afk-saved/&lt;turn_id&gt; &lt;sha&gt; (+monotonic mtime)"]
    BR1 --> BR2["prune_preserved_work_branches(max_keep=5)"]
    BR2 --> BR3["state.record_preserved_work_branch() (afk-state.json 0o600)"]
    BR3 --> NOTIFY["record_task_attempt(..., preserved_branch, preserved_commit_sha)<br/>+ Single Telegram Notification with exact branch &amp; SHA"]
    NONE --> NOTIFY

    SHIP --> FIN["finally: (1) idempotent _preserve_work_if_needed safety net<br/>(2) teardown_turn_sessions + cleanup_turn_runtime_processes<br/>(3) cleanup_turn_checkpoints (4) cleanup_turn_worktree<br/>(5) clear active_turn (6) post-turn RSI hook"]
    DRY --> FIN
    NOTIFY --> FIN
```

### 2.3 Preserved Commit Candidate Resolution Priority (6 Deterministic Tiers)

`git_stacking.resolve_latest_preservable_commit(...)` evaluates candidates strictly in descending quality order and returns the **first** SHA that resolves to a valid commit, differs from `anchor_sha`, and passes `commit_has_project_changes(...)`:

| Tier | Source | Ordering Within Tier | Rationale |
|---:|---|---|---|
| **5** | `preferred_sha` (`best_checkpoint["commit_sha"]`) | Single highest-value SHA | Honors Best-of-N Promotion Gate (e.g., if Round 1 beat a regressed Round 2) |
| **4** | `refs/afk-checkpoints/<turn_id>/round-<R>` | Highest integer `<R>` first | Completed Stage A + Stage B + Stage C |
| **3** | `refs/afk-checkpoints/<turn_id>/round-<R>-stage-a` | Highest integer `<R>` first | Passed Stage A fast gate (immutable `QUALITY.md`, 0 holdouts, Stage 4 passed, Golden-Test Diff Lock, build/tests passed) before Stage B/C crashed |
| **2** | `refs/afk-checkpoints/<turn_id>/round-<R>-impl` | Highest integer `<R>` first | Full Sandcastle pipeline merged into `eff_wt` before Stage A or before Round `R+1` reset |
| **1** | `refs/afk-checkpoints/<turn_id>/inner-<rid>-i<iter>-s<stage>` | Highest parsed round `<R>`, then highest `<iter>`, then `s4` > `s3` | Stage 3 or Stage 4 merged into `plan_wt` even if Stage 4 crashed before merging back into `eff_wt` |
| **0** | `worktree_path` `HEAD` (on `afk-turn/<turn_id>`) | Single live `HEAD` | Fallback for direct commits on turn worktree not pinned by checkpoint refs |

---

## 3. Discrete Modules & Function Responsibilities

### 3.1 Module 1: `platodoom/rsi/fs_utils.py` (Layer 0)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `ensure_dir_cached` (EDIT) | `ensure_dir_cached(dir_path: Union[Path, str]) -> Path` | Normalizes `target = Path(dir_path)`. Checks membership in `_ENSURED_DIRS` under `_DIR_CACHE_LOCK` (releasing lock before filesystem I/O). On cache hit: calls `target.is_dir()`; if `True`, returns `target` immediately; if `False` (deleted externally, wiped by `git clean`, or replaced by a file/broken symlink), acquires `_DIR_CACHE_LOCK`, discards `target`, releases lock, and falls through to recreation. Calls `target.mkdir(parents=True, exist_ok=True)`. Verifies `target.is_dir()` (raising `NotADirectoryError` if non-directory). Adds `target` back into `_ENSURED_DIRS` under lock and returns `target`. |
| `clear_dir_cache` (KEEP) | `clear_dir_cache() -> None` | Preserved unchanged for `tests/test_rsi_extract_state_report.py:167`. |
| `write_atomic` (EDIT) | `write_atomic(target_path: Union[Path, str], content: str, *, fsync_dir: bool = False, mode: Optional[int] = None) -> Path` | Calls `ensure_dir_cached(parent)` before creating `.tmp-<pid>-<uuid4>`. Wraps initial `open(tmp_path, "w", ...)` in a single bounded TOCTOU guard: if `FileNotFoundError` occurs and `not parent.is_dir()`, calls `ensure_dir_cached(parent)` once and retries `open(...)` once (any subsequent `OSError` propagates fail-fast). Preserves `fchmod`/`chmod`, `fsync`, `os.replace`, temp cleanup on `BaseException`, and optional `fsync_dir`. |

---

### 3.2 Module 2: `platodoom/afk/local_watchers.py` (Layer 0)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `resolve_git_dirs` (REUSE) | `resolve_git_dirs(repo_local_path: Path \| str) -> Optional[Tuple[Path, Path]]` | Unchanged; reused by `blackboard.py` and `git_stacking.py` to resolve `(git_dir, common_dir)` across both standard repos and linked/nested worktrees. |
| `_is_ignored_ref_relpath` (EDIT) | `_is_ignored_ref_relpath(rel_posix: str, afk_branch: str) -> bool` | Add `if "/afk-saved/" in f"/{rel_posix}" or rel_posix.startswith("afk-saved/"): return True` so creating or pruning `refs/heads/afk-saved/*` recovery branches never fires false watcher events or redundant `resolve_committed_scan_ref` subprocesses. |

---

### 3.3 Module 3: `platodoom/afk/blackboard.py` (Layer 1)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `REQUIRED_SHIM_NAMES` (ADD) | `Tuple[str, ...] = ("blackboard", "context-manifest")` | Authoritative tuple of mandatory executable harness shims under `<repo_dir>/.sandcastle/bin/`. |
| `REQUIRED_SHIM_MODE` (ADD) | `int = stat.S_IRWXU \| stat.S_IRGRP \| stat.S_IXGRP \| stat.S_IROTH \| stat.S_IXOTH` (`0o755`) | Exact target POSIX permission bits for materialized harness shims. |
| `_SHIM_BOOTSTRAP_LOCK` (ADD) | `threading.RLock()` | Process-local lock serializing concurrent `bootstrap_shims()` writes and `<common_dir>/info/exclude` updates across parallel stage workers. |
| `HarnessBootstrapError` (ADD) | `class HarnessBootstrapError(RuntimeError)` with `__init__(self, message: str, *, code: str = "HARNESS_BOOTSTRAP_ERROR", repo_dir: Optional[str] = None, missing_or_invalid: Sequence[str] = ())` | Typed fail-fast infrastructure exception. Sets `self.code = str(code or "HARNESS_BOOTSTRAP_ERROR")`, `self.repo_dir = repo_dir`, `self.missing_or_invalid = list(missing_or_invalid)`. Ensures `str(self)` always includes `self.code` (`HARNESS_BOOTSTRAP_ERROR`) and actionable target/shim diagnostics. |
| `_ensure_sandcastle_git_excluded` (ADD) | `_ensure_sandcastle_git_excluded(root: Path) -> Optional[Path]` | Calls `resolve_git_dirs(root)` from `platodoom.afk.local_watchers`. If `None` (non-git directory), returns `None`. Otherwise selects `exclude_file = common_dir / "info" / "exclude"` (Git's authoritative local exclude file for BOTH main repos and all linked/nested worktrees — never touches tracked `.gitignore`). Checks if `".sandcastle/"` is already in `[ln.strip() for ln in existing.splitlines()]`; if absent, ensures `exclude_file.parent` via `ensure_dir_cached` and writes atomically via `write_atomic(exclude_file, new_text)`. Wraps any `OSError` into `HarnessBootstrapError` (fail-fast: never silently leaves `.sandcastle/` unexcluded in a git repo). Returns `exclude_file`. |
| `verify_harness_shims_ready` (ADD) | `verify_harness_shims_ready(repo_dir: Path \| str) -> Dict[str, Path]` | Pure read-only physical disk verification (does NOT silently recreate!). Resolves `root = Path(repo_dir).expanduser().resolve()` and `bin_dir = root / ".sandcastle" / "bin"`. Checks: (1) `root.is_dir()`, (2) `bin_dir.is_dir()`, (3) for each shim in `REQUIRED_SHIM_NAMES`: `st = shim.stat()` succeeds, `stat.S_ISREG(st.st_mode)` is `True`, `st.st_size > 0`, `(stat.S_IMODE(st.st_mode) & 0o755) == 0o755` AND `os.access(shim, os.X_OK \| os.R_OK)` is `True`, and first 2 bytes equal `b"#!"`. Collects all defects into `problems: List[str]`. If non-empty, raises `HarnessBootstrapError(..., code="HARNESS_BOOTSTRAP_ERROR", repo_dir=str(root), missing_or_invalid=problems)` immediately. Returns `{"shim_bin_dir": bin_dir, "blackboard_shim": bin_dir / "blackboard", "context_manifest_shim": bin_dir / "context-manifest"}`. |
| `bootstrap_shims` (EDIT) | `bootstrap_shims(repo_dir: Path \| str) -> Dict[str, Path]` | Under `_SHIM_BOOTSTRAP_LOCK`: (1) Validates `root.is_dir()` (else raises `HarnessBootstrapError`). (2) Calls `ensure_dir_cached(bin_dir)` wrapping `OSError` (including file-at-dir collision `FileExistsError`/`NotADirectoryError`) into `HarnessBootstrapError`. (3) Materializes `blackboard` (`#!/bin/sh\nexec {shlex.quote(py_exe)} -m platodoom.afk.blackboard "$@"\n`) and `context-manifest` (`#!/bin/sh\necho "context-manifest ready"\n`) using `write_atomic(..., fsync_dir=False, mode=REQUIRED_SHIM_MODE)` followed by explicit `os.chmod(..., REQUIRED_SHIM_MODE)` (eliminating both truncation races and `ETXTBSY` under parallel dispatch; wrapping `OSError` into `HarnessBootstrapError`). (4) Calls `_ensure_sandcastle_git_excluded(root)`. (5) Postcondition-verifies and returns `verify_harness_shims_ready(root)`. |
| `BlackboardServer._append_entry_locked` (EDIT) | Existing signature unchanged | Calls `ensure_dir_cached(self.log_dir)` immediately before appending to `self.events_path` so external removal of `log_dir` mid-turn recovers cleanly. |

---

### 3.4 Module 4: `platodoom/afk/state.py` (Layer 1)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `MAX_PRESERVED_WORK_BRANCHES_PER_REPO` (ADD) | `int = 5` | Hard retention cap matching `git_stacking.MAX_PRESERVED_BRANCHES_PER_REPO` (`FS-044 §8` row 6). |
| `default_afk_state` / `_normalize_afk_state` / `_compact_afk_state` (EDIT) | Existing signatures unchanged | Add `"preserved_work_by_repo": {}` to `default_afk_state()`. Normalize via `_dict_or_empty(raw.get("preserved_work_by_repo"))` in `_normalize_afk_state()`. Compact each `repo_id`'s list to valid dict entries trimmed to `[-MAX_PRESERVED_WORK_BRANCHES_PER_REPO:]` in `_compact_afk_state()`. |
| `record_preserved_work_branch` (ADD) | `record_preserved_work_branch(repo_id: str, *, turn_id: str, branch: str, commit_sha: str, signal_id: Optional[str] = None, source_ref: Optional[str] = None, reason: Optional[str] = None, error_code: Optional[str] = None, pruned_branches: Sequence[str] = (), max_keep: int = MAX_PRESERVED_WORK_BRANCHES_PER_REPO, state_path: Optional[Path \| str] = None) -> Dict[str, Any]` | Validates non-empty `repo_id`, `turn_id`, `branch`, `commit_sha`. Atomically updates `afk-state.json` under `update_afk_state`: builds normalized record `{turn_id, repo_id, signal_id, preserved_branch, preserved_commit_sha, source_ref, reason (capped 1000 chars), error_code, preserved_at}`; filters out any prior entry matching `turn_id`, `preserved_branch`, or any branch listed in `pruned_branches`; appends new record and slices `[-max(1, int(max_keep)):]`. Returns the persisted normalized record dict. |
| `record_task_attempt` (EDIT) | `record_task_attempt(task_key: str, *, passed: bool, error: Optional[str] = None, fingerprint: Optional[str] = None, blocked: bool = False, blocked_reason: Optional[str] = None, max_attempts: Optional[int] = None, spec_path: Any = ..., spec_content_hash: Any = ..., preserved_branch: Any = ..., preserved_commit_sha: Any = ..., state_path: Optional[Path \| str] = None) -> Dict[str, Any]` | Backward-compatible extension using `...` sentinel. On `passed=True`, sets `"preserved_branch": None` and `"preserved_commit_sha": None` on `task_attempts[clean_key]`. On `passed=False`, persists explicit `preserved_branch` / `preserved_commit_sha` (if not `...`, else preserves prior value). Also includes `"preserved_branch"` and `"preserved_commit_sha"` keys in the returned dict. |

---

### 3.5 Module 5: `platodoom/afk/git_stacking.py` (Layer 1)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `PRESERVED_BRANCH_PREFIX` (ADD) | `str = "afk-saved/"` | Canonical branch prefix for preserved failure recovery commits. |
| `MAX_PRESERVED_BRANCHES_PER_REPO` (ADD) | `int = 5` | Hard per-repo retention cap (`FS-044 §8` row 6 & `§10` #3). |
| `_is_turn_scoped_scratch_path` (ADD) | `_is_turn_scoped_scratch_path(rel_path: str, turn_id: Optional[str]) -> bool` | Normalizes `rel_path` (POSIX) and returns `True` if it matches `(wayfinder\|handoff\|assets)/<seg>(/.*)?` where `<seg> == turn_id` or `<seg>.startswith(f"{turn_id}-")`. Ensures mid-loop crashes (where `polish_loop` never returned `turn_run_ids`) never mistake `wayfinder/<turn_id>-r1/...` or `handoff/<turn_id>-r1/...` for real project code. |
| `commit_has_project_changes` (ADD) | `commit_has_project_changes(repo_path: Path \| str, base_sha: Optional[str], candidate_sha: str, *, turn_id: Optional[str] = None, turn_run_ids: Sequence[str] = (), internal_spec_rel_paths: Sequence[str] = ()) -> bool` | Resolves `cand = git_resolve_ref_sha(repo_path, candidate_sha)`. If `None`, returns `False`. If `base_sha` resolves to `base`: if `base == cand`, returns `False`; runs `git diff --name-only <base>..<cand>`. If `base_sha` is empty/None: runs `git diff-tree --no-commit-id --name-only -r --root <cand>`. Returns `True` iff at least one changed path is neither `is_factory_scratch_path(...)` nor `_is_turn_scoped_scratch_path(..., turn_id)`. |
| `_parse_checkpoint_ref_priority` (ADD) | `_parse_checkpoint_ref_priority(ref_name: str, turn_id: str) -> Tuple[int, int, int, int, str]` | Parses `refs/afk-checkpoints/<turn_id>/<leaf>` into a deterministic descending-sortable priority tuple `(tier, round_num, iter_num, stage_num, leaf)`: `round-<R>` -> `(4, R, 0, 0, leaf)`; `round-<R>-stage-a` -> `(3, R, 0, 0, leaf)`; `round-<R>-impl` -> `(2, R, 0, 0, leaf)`; `inner-<rid>-i<I>-s<S>` (extracting `-r<R>` from `<rid>` if present) -> `(1, R, I, S, leaf)`; any other ref -> `(0, 0, 0, 0, leaf)`. |
| `resolve_latest_preservable_commit` (ADD) | `resolve_latest_preservable_commit(*, repo_path: Path \| str, turn_id: str, worktree_path: Optional[Path \| str] = None, anchor_sha: Optional[str] = None, preferred_sha: Optional[str] = None, turn_run_ids: Sequence[str] = (), internal_spec_rel_paths: Sequence[str] = ()) -> Optional[Dict[str, str]]` | Builds ordered candidate list across Tiers 5 → 0 (deduplicating already-checked SHAs): (Tier 5) `preferred_sha` if provided; (Tiers 4..1) `git for-each-ref --format=%(refname)\t%(objectname) refs/afk-checkpoints/<turn_id>/` sorted by `_parse_checkpoint_ref_priority` descending; (Tier 0) `git_resolve_ref_sha(worktree_path, "HEAD")` if `worktree_path` exists on disk. Returns `{"commit_sha": resolved_sha, "source_ref": source_label}` for the first candidate where `commit_has_project_changes(...)` is `True`; otherwise returns `None`. |
| `_sanitize_preserved_turn_id` (ADD) | `_sanitize_preserved_turn_id(turn_id: str) -> str` | Sanitizes `turn_id` to safe git branch segment characters (`[A-Za-z0-9._-]+`, collapsing `..`, stripping leading/trailing `./-`) so `refs/heads/afk-saved/<safe>` is always a valid git ref name. |
| `prune_preserved_work_branches` (ADD) | `prune_preserved_work_branches(repo_path: Path \| str, *, max_keep: int = MAX_PRESERVED_BRANCHES_PER_REPO, keep_branches: Sequence[str] = ()) -> Dict[str, List[str]]` | Lists all `refs/heads/afk-saved/*` via `git for-each-ref --format=%(refname)\t%(refname:short)\t%(objectname)\t%(committerdate:unix) refs/heads/afk-saved/`. Resolves `common_dir` via `resolve_git_dirs(repo_path)`. Computes timestamp per ref from loose ref `(common_dir / full_ref).stat().st_mtime_ns` (fallback `committer_unix * 1_000_000_000`). Sorts entries descending by `(short_name in keep_set, mtime_ns, committer_unix, short_name)`. Keeps top `eff_keep = max(1, int(max_keep))` branches and deletes every remaining branch strictly matching `full_ref.startswith("refs/heads/afk-saved/")` via `git update-ref -d <full_ref>`. Returns `{"kept_branches": [...], "pruned_branches": [...]}`. |
| `preserve_turn_work_branch` (ADD) | `preserve_turn_work_branch(*, repo: Mapping[str, Any], turn_id: str, commit_sha: str, max_keep: int = MAX_PRESERVED_BRANCHES_PER_REPO, logger: Any = None) -> Dict[str, Any]` | Resolves `repo_path = Path(str(repo["local_path"])).expanduser().resolve()` and validates `resolved_sha = git_resolve_ref_sha(repo_path, commit_sha)` (raising `AfkStackingInvariantError` if invalid). Constructs `branch_name = f"{PRESERVED_BRANCH_PREFIX}{_sanitize_preserved_turn_id(turn_id)}"` and `full_ref = f"refs/heads/{branch_name}"`. Captures current max `st_mtime_ns` among existing loose `refs/heads/afk-saved/*` files before update. Runs `git update-ref <full_ref> <resolved_sha>` (raising `AfkStackingInvariantError` on non-zero exit — never touches `main`, `afk_branch`, or host checkout!). Best-effort enforces strictly monotonic `st_mtime_ns` via `os.utime(new_loose_ref, ns=(max_ns + 1_000_000, max_ns + 1_000_000))` when `new_ns <= max_ns` so back-to-back sub-millisecond failures prune deterministically oldest-first. Calls `prune_preserved_work_branches(repo_path, max_keep=max_keep, keep_branches=(branch_name,))`. Logs info summary and returns `{"preserved_branch": branch_name, "preserved_commit_sha": resolved_sha, "kept_branches": [...], "pruned_branches": [...]}`. |

---

### 3.6 Module 6: `platodoom/afk/sandcastle_engine.py` (Layer 2)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `_resolve_checkpoint_turn_id` (ADD) | `_resolve_checkpoint_turn_id(repo_dir: Path, explicit_turn_id: Optional[str] = None) -> Optional[str]` | Returns `explicit_turn_id.strip()` if provided. Otherwise runs `git rev-parse --abbrev-ref HEAD` in `repo_dir`; if stdout starts with `"afk-turn/"`, extracts and returns `branch[len("afk-turn/"):]`; else returns `None`. Allows `run_configured_pipeline` to pin Stage 3/4 checkpoints automatically without altering deferred `control_plane.py`. |
| `_pin_inner_stage_checkpoint` (ADD) | `_pin_inner_stage_checkpoint(*, repo_dir: Path, plan_wt: Path, turn_id: Optional[str], base_sha: str, round_run_id: str, iter_idx: int, stage_num: int, iter_run_id: str) -> Optional[str]` | No-op if `not turn_id` or `stage_num not in (3, 4)`. Calls `commit_leftovers(plan_wt, f"stage{stage_num}-checkpoint", iter_run_id)`. Resolves `plan_sha = git_resolve_ref_sha(plan_wt, "HEAD")`. Checks `plan_sha` exists and `commit_has_project_changes(repo_dir, base_sha, plan_sha, turn_id=turn_id, turn_run_ids=(round_run_id, iter_run_id))`. Pins `ref_name = f"refs/afk-checkpoints/{turn_id}/inner-{round_run_id}-i{iter_idx}-s{stage_num}"` via `git update-ref` in `repo_dir`. Returns `plan_sha` if pinned else `None`. |
| `_execute_stage_roles` (EDIT) | Existing signature unchanged | **Critical Ordering & Leak Fix:** (1) Call `shims = bootstrap_shims(repo_dir)` BEFORE `board.start()` and BEFORE creating any stage worktrees (postcondition-verifies `0o755` shims; raises `HarnessBootstrapError` with zero leaked threads/sockets/worktrees on failure). (2) Initialize `role_branches = []` BEFORE `try:`. (3) Inside `try:`: call `bb_url = board.start()`, create `role_branches` via `ensure_worktree(...)`, run `ThreadPoolExecutor`. (4) **Pre-dispatch harness readiness gate inside `_run_one` immediately before `_invoke()`:** call `verify_harness_shims_ready(repo_dir)`; on `HarnessBootstrapError`, attempt **1** bounded re-materialization via `bootstrap_shims(repo_dir)` (which itself calls `verify_harness_shims_ready(repo_dir)` and fails fast with `HarnessBootstrapError` if unrecoverable — never raw `FileNotFoundError`). (5) Inside `finally:`: unconditionally call `board.stop()` and `teardown_worktree(...)` for every created entry in `role_branches`. |
| `run_configured_pipeline` (EDIT) | Add strictly optional kwarg `checkpoint_turn_id: Optional[str] = None` (preserving 100% compatibility with deferred `control_plane.run_sandcastle_engine_turn`) | Resolves `eff_turn_id = _resolve_checkpoint_turn_id(eff_repo_dir, checkpoint_turn_id)` and `pipeline_base_sha = git_resolve_ref_sha(eff_repo_dir, base_branch) or ""`. Immediately after `_execute_stage_roles(...)` finishes for `stage_num in (3, 4)`, calls `_pin_inner_stage_checkpoint(...)` BEFORE proceeding to Stage 4 or next iteration. Records `merge_res = merge_into(eff_repo_dir, plan_branch, role="plan-branch")` and adds `"plan_merge_ok": bool(merge_res.get("ok"))` and `"merged_head_sha": git_resolve_ref_sha(eff_repo_dir, "HEAD")` to the returned dict. Note: NEVER call `commit_leftovers(eff_repo_dir, ...)` directly (only on `plan_wt` and role worktrees) so `<eff_repo_dir>/.sandcastle/` is never deleted by `_clean_transient_dirs_in_worktree`. |

---

### 3.7 Module 7: `platodoom/afk/polish_loop.py` (Layer 3)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `_pin_turn_checkpoint_ref` (ADD) | `_pin_turn_checkpoint_ref(repo_local_path: Path, turn_id: str, leaf: str, commit_sha: str) -> str` | Runs `git update-ref refs/afk-checkpoints/<turn_id>/<leaf> <commit_sha>` in `repo_local_path`, checking exit code (raising `RuntimeError` if ref update fails instead of silently ignoring). Returns full ref name. |
| `create_round_checkpoint` (EDIT) | Existing signature unchanged | Uses `_pin_turn_checkpoint_ref` (or verifies `exec_cmd` `code == 0`) so checkpoint ref creation never fails silently. |
| `run_satisfaction_polish_loop` (EDIT) | Existing signature unchanged | Tracks `latest_verified_commit_sha: Optional[str] = None`. **(1) Round `r_num >= 2` Reset & Shim Boundary:** Executes `git reset --hard <reset_target>` and `git clean -fd`, verifying `code == 0` on both (raising `HarnessBootstrapError` with stdout/stderr diagnostics if either fails!). Immediately calls `bootstrap_shims(eff_wt)` (which atomically re-materializes `.sandcastle/bin/{blackboard,context-manifest}` at `0o755`, guarantees `<common_dir>/info/exclude` contains `.sandcastle/`, and runs `verify_harness_shims_ready(eff_wt)` — completing in `~50 ms`, well under the `<= 2.0 s` budget) BEFORE launching Round `r_num`'s Sandcastle engine. **(2) Post-Engine Checkpoint Pinning:** Right after `run_sandcastle_engine_turn(...)` completes, resolves `post_eng_sha = git_resolve_ref_sha(eff_wt, "HEAD") or ""`; if `commit_has_project_changes(repo_local_path, anchor_sha, post_eng_sha, turn_id=turn_id, turn_run_ids=turn_run_ids)`, pins `refs/afk-checkpoints/<turn_id>/round-{r_num}-impl` and updates `latest_verified_commit_sha = post_eng_sha` (so Round `r_num + 1` reset to `anchor_sha` on Stage A failure NEVER destroys Round `r_num`'s implementation commit!). **(3) Post-Stage-A Checkpoint Pinning:** Right after `stage_a["passed"] == True` (BEFORE Stage B / Stage C execute), resolves `stage_a_sha = str(stage_a.get("head_sha") or post_eng_sha)`; if `commit_has_project_changes(...)`, pins `refs/afk-checkpoints/<turn_id>/round-{r_num}-stage-a` and updates `latest_verified_commit_sha = stage_a_sha`. **(4) Return Dict Addition:** Includes `"latest_verified_commit_sha": (best_checkpoint["commit_sha"] if best_checkpoint is not None else latest_verified_commit_sha)`. |

---

### 3.8 Module 8: `platodoom/afk/coordinator.py` (Layer 4)

| Symbol | Exact Signature | Responsibility & Behavioral Contract |
|---|---|---|
| `_format_preserved_work_suffix` (ADD) | `_format_preserved_work_suffix(preserved_branch: Optional[str], preserved_commit_sha: Optional[str]) -> str` | Returns `""` when no work was preserved, or `f"\nPreserved branch: `{preserved_branch}` ({preserved_commit_sha})"` (including exact branch name AND full commit SHA) for Telegram operator notices. |
| `execute_turn_for_signal` (EDIT) | Existing signature unchanged | **(1) Turn Result Schema:** Initializes `turn_result["preserved_branch"] = None`, `turn_result["preserved_commit_sha"] = None`, `turn_result["error_code"] = None`. Tracks `anchor_sha: Optional[str] = None` (set from `quality_contract.get("quality_anchor_sha") or worktree_info.get("base_sha")`), `turn_run_ids: List[str] = []`, `best_ckpt_sha: Optional[str] = None`. **(2) Idempotent Local Helper `_preserve_work_if_needed(*, reason=None, error_code=None)`:** No-op if `turn_result["preserved_branch"]` already set, `turn_result["stacked_result"]` is not None, `turn_result["status"] in ("shipped", "completed", "already_satisfied", "proposed", "skipped", "escalated")`, or `worktree_info is None`. Calls `resolve_latest_preservable_commit(repo_path=repo["local_path"], turn_id=turn_id, worktree_path=worktree_info["worktree_path"], anchor_sha=anchor_sha, preferred_sha=best_ckpt_sha, turn_run_ids=turn_run_ids)`. If candidate found: calls `preserve_turn_work_branch(repo=repo, turn_id=turn_id, commit_sha=cand["commit_sha"], logger=logger)`, updates `turn_result["preserved_branch"]` and `turn_result["preserved_commit_sha"]`, and persists via `record_preserved_work_branch(repo_id, turn_id=turn_id, branch=..., commit_sha=..., signal_id=sig_id, source_ref=cand["source_ref"], reason=reason, error_code=error_code, pruned_branches=pres["pruned_branches"], state_path=eff_paths.afk_state_path)`. **(3) Strict Stacking Gate:** Only calls `stack_verified_turn_and_update_pr(...)` when `polish_res["status"] == "passed" and best_ckpt is not None and not dry_run`. On `dry_run and polish_res["status"] == "passed" and best_ckpt is not None`, sets `status = "completed"`. Otherwise (`blocked` or `best_effort_blocked` — exhausted polish rounds with remaining defects): sets `best_ckpt_sha = (best_ckpt["commit_sha"] if best_ckpt else polish_res.get("latest_verified_commit_sha"))`, sets `status = "blocked"`, calls `_preserve_work_if_needed(reason=turn_result["error"], error_code="POLISH_ROUNDS_EXHAUSTED")`, calls `record_task_attempt(..., preserved_branch=..., preserved_commit_sha=...)`, and sends 1 Telegram blocked notification including `_format_preserved_work_suffix(...)`. **(4) Typed `except HarnessBootstrapError as err:` Handler (before generic `Exception`):** Calls `_preserve_work_if_needed(reason=str(err), error_code=err.code)`, sets `status="failed"`, `error=str(err)`, `error_code=err.code`, calls `record_task_attempt(..., preserved_branch=..., preserved_commit_sha=...)`, sends 1 Telegram failure notification with preserved branch & SHA (when present), and re-raises `err`. **(5) `except PlatodoomRunnerError as err:` Handler:** Calls `_preserve_work_if_needed(reason=str(err), error_code=err.code)` BEFORE `record_provider_cooldown` and BEFORE `_notify_telegram_optional` (appending `_format_preserved_work_suffix(...)` to the `"⏸ Queued ..."` alert so returned `turn_result` and Telegram message both carry the exact preserved branch & SHA; on non-queue re-raise path, still preserves and notifies if work was preserved before re-raising). **(6) `except Exception as exc:` Handler:** Calls `_preserve_work_if_needed(reason=str(exc), error_code=getattr(exc, "code", None))` BEFORE `record_task_attempt(...)` (passing `preserved_branch`/`preserved_commit_sha`) and sends 1 Telegram notification if work was preserved, before re-raising. **(7) `finally:` Pre-Teardown Safety Net:** Calls `_preserve_work_if_needed(...)` wrapped in safe warning handler **strictly BEFORE** `cleanup_turn_checkpoints(repo["local_path"], turn_id)` and `cleanup_turn_worktree(...)` so even `BaseException` (`KeyboardInterrupt`) preserves verified commits before ephemeral refs and worktrees are removed. |
| `collect_afk_status_snapshot` (EDIT) | Existing signature unchanged | Adds `"preserved_work_by_repo": state.get("preserved_work_by_repo") or {}` to the returned `< 1s` status snapshot dict (zero extra I/O, zero network, aligned with future Part 3 consumers). |

---

### 3.9 Module 9: `platodoom/afk/__init__.py` (Layer 5)

| Symbol | Exact Change | Responsibility |
|---|---|---|
| Package Re-exports & `__all__` (EDIT) | Import & export: `HarnessBootstrapError`, `REQUIRED_SHIM_NAMES`, `verify_harness_shims_ready` (from `blackboard`); `PRESERVED_BRANCH_PREFIX`, `MAX_PRESERVED_BRANCHES_PER_REPO`, `commit_has_project_changes`, `preserve_turn_work_branch`, `prune_preserved_work_branches`, `resolve_latest_preservable_commit` (from `git_stacking`); `MAX_PRESERVED_WORK_BRANCHES_PER_REPO`, `record_preserved_work_branch` (from `state`). | Keeps public `platodoom.afk` facade complete and consistent with Part 3 consumers and test suites. |

---

## 4. Dependency Graph & Execution DAG

### 4.1 Strict Acyclic Module Dependency Graph (Zero Circular Imports)

```mermaid
flowchart BT
    L0_FS["Layer 0: platodoom/rsi/fs_utils.py<br/>ensure_dir_cached(), write_atomic()"]
    L0_LW["Layer 0: platodoom/afk/local_watchers.py<br/>resolve_git_dirs(), _is_ignored_ref_relpath()"]

    L1_BB["Layer 1: platodoom/afk/blackboard.py<br/>HarnessBootstrapError, bootstrap_shims(), verify_harness_shims_ready()"]
    L1_ST["Layer 1: platodoom/afk/state.py<br/>record_preserved_work_branch(), record_task_attempt()"]
    L1_GS["Layer 1: platodoom/afk/git_stacking.py<br/>commit_has_project_changes(), resolve_latest_preservable_commit(),<br/>preserve_turn_work_branch(), prune_preserved_work_branches()"]

    L2_SE["Layer 2: platodoom/afk/sandcastle_engine.py<br/>_execute_stage_roles(), run_configured_pipeline()"]
    L3_PL["Layer 3: platodoom/afk/polish_loop.py<br/>create_round_checkpoint(), run_satisfaction_polish_loop()"]
    L4_CO["Layer 4: platodoom/afk/coordinator.py<br/>execute_turn_for_signal(), collect_afk_status_snapshot()"]
    L5_IN["Layer 5: platodoom/afk/__init__.py<br/>Public facade & __all__"]

    L1_BB --> L0_FS
    L1_BB --> L0_LW
    L1_ST --> L0_FS
    L1_GS --> L0_FS
    L1_GS --> L0_LW

    L2_SE --> L0_FS
    L2_SE --> L1_BB
    L2_SE --> L1_GS

    L3_PL --> L0_FS
    L3_PL --> L1_BB
    L3_PL --> L1_GS
    L3_PL --> L1_ST
    L3_PL -. "via deferred control_plane.py" .-> L2_SE

    L4_CO --> L1_BB
    L4_CO --> L1_GS
    L4_CO --> L1_ST
    L4_CO --> L3_PL

    L5_IN --> L0_LW
    L5_IN --> L1_BB
    L5_IN --> L1_GS
    L5_IN --> L1_ST
    L5_IN --> L2_SE
    L5_IN --> L3_PL
    L5_IN --> L4_CO
```

### 4.2 Runtime Concurrency & Sequential vs. Parallel Execution Boundaries

| Execution Phase | Mode | Concurrency / Locking Contract | Failure & Teardown Behavior |
|---|---|---|---|
| **Turn Bootstrap & Worktree Provisioning** (`coordinator.py`) | **Sequential** | Exclusive per-turn worktree (`afk-turn/<turn_id>`); `afk-state.json` protected by `RLock` + `fcntl.flock` | Fails before `worktree_info` exists -> zero recovery branches created |
| **Round `N >= 2` Reset & Shim Re-Materialization** (`polish_loop.py`) | **Sequential (Barrier)** | Runs strictly BEFORE Round `N` spawns `sandcastle_engine`; `bootstrap_shims` guarded by `_SHIM_BOOTSTRAP_LOCK` + atomic `os.replace` | Checked `git reset`/`git clean` + `verify_harness_shims_ready` -> fails fast with `HarnessBootstrapError` before spawning any agent |
| **Stage Bootstrap (`_execute_stage_roles`)** (`sandcastle_engine.py`) | **Sequential (Barrier)** | `bootstrap_shims(repo_dir)` runs BEFORE `board.start()` and BEFORE `ensure_worktree()` | Zero leaked `BlackboardServer` threads/sockets or orphan role worktrees if bootstrap fails |
| **Stage 1–4 Role Execution (`_run_one`)** (`sandcastle_engine.py`) | **Parallel (`ThreadPoolExecutor`, `max_workers <= max_concurrent`)** | Each worker runs in its own isolated `agent/<role>-<run_id>` worktree; pre-dispatch `verify_harness_shims_ready(repo_dir)` runs per worker (read-only `stat/access`); concurrent fallback recovery serialized by `_SHIM_BOOTSTRAP_LOCK` + atomic `write_atomic` (zero `ETXTBSY`) | First exception cancels/propagates after `as_completed`; `finally:` stops `board` and tears down all role worktrees |
| **Role Branch Merge & Stage 3/4 Checkpoint Pinning** (`sandcastle_engine.py`) | **Sequential (Barrier)** | Merges finished role branches into `plan_wt` sequentially; pins `refs/afk-checkpoints/<turn_id>/inner-...-s<3\|4>` before Stage 4 starts | Stage 3 commit remains GC-safe even if Stage 4 crashes and `finally:` deletes `plan_branch` |
| **Post-Engine / Post-Stage-A / Post-Stage-C Checkpoints** (`polish_loop.py`) | **Sequential** | Pins `round-<R>-impl`, `round-<R>-stage-a`, `round-<R>` strictly before advancing to Stage A / Stage B / Round `R+1` reset | Protects verified commits against Stage B/C outages and Round `R+1` `git reset --hard` |
| **Pre-Teardown Work Preservation & Pruning** (`coordinator.py` + `git_stacking.py`) | **Sequential (Idempotent Barrier)** | Executes strictly BEFORE `record_task_attempt`, BEFORE Telegram notification, and BEFORE `cleanup_turn_checkpoints` / `cleanup_turn_worktree`; `afk-state.json` updated under cross-process `flock` | Guarantees `afk-saved/<turn_id>` + `<= 5` retention cap even on `PlatodoomRunnerError`, `HarnessBootstrapError`, `AfkStackingInvariantError`, or `KeyboardInterrupt` |

### 4.3 Stage 3 Implementation Execution DAG (for `architecture-implementer`)

Because `architecture-implementer` is the single Stage 3 owner in one worktree, implement bottom-up along the dependency layers so every edit compiles and stays testable at every step:

```mermaid
flowchart LR
    T1["Step 1 (Layer 0)<br/>fs_utils.py + local_watchers.py"] --> T2["Step 2 (Layer 1)<br/>blackboard.py + state.py + git_stacking.py"]
    T2 --> T3["Step 3 (Layer 2)<br/>sandcastle_engine.py"]
    T3 --> T4["Step 4 (Layer 3)<br/>polish_loop.py"]
    T4 --> T5["Step 5 (Layer 4 & 5)<br/>coordinator.py + __init__.py"]
    T5 --> T6["Step 6 (Live Verification)<br/>tests/test_fs044_part2_worktree_shim_preservation.py"]
    T6 --> T7["Step 7 (Regression Suite)<br/>test_rsi_extract_state_report.py +<br/>test_fs026_part1 + test_fs026_part2"]
```

---

## 5. Runtime Verification Plan & `{correct required outputs}` (`tests/test_fs044_part2_worktree_shim_preservation.py`)

All verification tests MUST execute against **real temporary git repositories, real linked worktrees, real subprocesses, real filesystem deletions/permissions, and real loopback HTTP servers (Colab & Telegram)** — zero shallow mocks hiding POSIX/git semantics:

| Test Case | Live Runtime Scenario | Objectively Measurable `{correct required outputs}` |
|---|---|---|
| **T1: `ensure_dir_cached` & `write_atomic` Post-Deletion Recovery** | Call `ensure_dir_cached(d)` -> `shutil.rmtree(d)` in same process -> call `ensure_dir_cached(d)` and `write_atomic(d / "f.txt", "ok", mode=0o755)` without calling `clear_dir_cache()`. Also place a regular file at `d2` and call `ensure_dir_cached(d2)`. | `d.is_dir() == True`, `f.txt` exists with `0o755`, `0` `ENOENT`; file collision at `d2` fails fast with `FileExistsError`/`NotADirectoryError` (`0` silent overwrites). |
| **T2: Linked Worktree `bootstrap_shims`, `<common_dir>/info/exclude` & Fail-Fast `HarnessBootstrapError`** | Create real git repo + linked worktree via `provision_turn_worktree()` -> run `bootstrap_shims(wt)`. Verify `git status --porcelain` is empty (`""`), `.sandcastle/` is in `<repo>/.git/info/exclude` (NOT tracked `.gitignore`), both shims exist with `0o755` and execute cleanly (`./.sandcastle/bin/context-manifest` exits `0`). Then test: (a) `chmod(0o644)` on `blackboard` -> `verify_harness_shims_ready` raises `HarnessBootstrapError(code="HARNESS_BOOTSTRAP_ERROR")`; (b) delete `.sandcastle/bin` -> `verify_harness_shims_ready` raises `HarnessBootstrapError`; (c) replace `.sandcastle/bin` with a regular file -> `bootstrap_shims` and `_execute_stage_roles` fail fast with `HarnessBootstrapError` AND leak `0` `BlackboardServer` threads/ports. | Exact `code == "HARNESS_BOOTSTRAP_ERROR"`, clean `git status == ""`, exact `0o755` permissions, `0` raw `FileNotFoundError`, `0` leaked threads. |
| **T3: Real Multi-Round Reset (`git reset --hard` + `git clean -fd` + External `.sandcastle/bin` Wipe) -> Round 2 Dispatch** | Execute real 2-round `run_satisfaction_polish_loop` (and `run_configured_pipeline`) in a single persistent process where Round 1 commits project code and triggers Round 2 (forcing `git reset --hard` + `git clean -fd`, plus explicit `shutil.rmtree(wt / ".sandcastle" / "bin")` before Round 2). Measure reset + re-verify wall time and execute `blackboard post-finding` via the materialized shim inside Round 2's agent callback. | Round 2 completes with `0` `ENOENT` errors, reset + shim re-verification elapsed `<= 2.0 s`, both shims physically verified `0o755`, `blackboard` CLI shim communicates with live `BlackboardServer`, and `.sandcastle/` remains untracked/unstaged (`git diff --name-only` contains `0` `.sandcastle/` entries). |
| **T4: Pre-Teardown Work Preservation Across All Late-Stage Failure Boundaries** | Against real git repo + loopback Colab & Telegram servers, verify all 5 failure modes: (a) Stage 4 crash after Stage 3 merged into `plan_wt`; (b) Stage C `COLAB_UNAVAILABLE` drop (`failover_policy="queue"`) after Stage 3/4 + Stage A succeeded; (c) Round 2 `HarnessBootstrapError` after Round 1 built & committed app code; (d) Exhausted polish rounds with Stage C `BLOCK` defects (`best_effort_blocked` -> `status="blocked"`, preserving Best-of-N Round 1 commit rather than regressed Round 2); (e) Failure before Stage 3 (triage/orchestrator fail with zero project commits). | For (a)–(d): `refs/heads/afk-saved/<turn_id>` exists (`git branch --list 'afk-saved/*'`), `git show afk-saved/<turn_id>` contains exact committed project files, `main` and `afk` branches untouched, ephemeral `afk-turn/<turn_id>` worktree/branch and `refs/afk-checkpoints/<turn_id>/*` cleanly removed, `afk-state.json["preserved_work_by_repo"][repo_id]` + `task_attempts` + `turn_result` (where returned) + loopback Telegram notification ALL report exact `preserved_branch` and `preserved_commit_sha`. For (e): `0` `afk-saved/*` branches created (`preserved_branch is None`). |
| **T5: Deterministic `<= 5` Retention Cap Across Rapid Failures** | Trigger `7` simulated late-stage preservation calls in rapid back-to-back succession (`< 1 s` total) on the same repo (plus verify `LocalWatchers` ignores `refs/heads/afk-saved/*` changes). | Strictly `5` `refs/heads/afk-saved/*` branches remain in git (exact 5 newest retained, 2 oldest pruned), `afk-state.json["preserved_work_by_repo"][repo_id]` has `<= 5` entries matching live git refs 1:1, and `LocalWatchers` emits `0` spurious git ref events. |
| **T6: Non-Regression & Bundle Manifest Parity** | Execute `pytest -q tests/test_rsi_extract_state_report.py tests/test_fs026_part1_afk_foundation.py tests/test_fs026_part2_afk_factory_e2e.py tests/test_fs044_part2_worktree_shim_preservation.py`. | 100% pass rate; 183-entry `RUNTIME_BUNDLE_MANIFEST` parity preserved unchanged. |

---

## 6. Downstream Part 3 Alignment Contract (Read-Only Guarantee)

To guarantee zero schema drift when Part 3 (`appliance.py`, `telegram*.py`, `outer_loop_hook.py`) is implemented later, Part 2 locks these exact canonical field names and codes:
- **Typed bootstrap error:** `HarnessBootstrapError` with `.code == "HARNESS_BOOTSTRAP_ERROR"`
- **Turn result fields:** `turn_result["preserved_branch"]` (`Optional[str]`), `turn_result["preserved_commit_sha"]` (`Optional[str]`), `turn_result["error_code"]` (`Optional[str]`)
- **State fields (`afk-state.json`):** `state["preserved_work_by_repo"][repo_id]` (list capped at `<= 5`), `state["task_attempts"][task_key]["preserved_branch"]`, `state["task_attempts"][task_key]["preserved_commit_sha"]`
- **Status snapshot field (`collect_afk_status_snapshot`):** `snapshot["preserved_work_by_repo"]`
- **Local recovery ref convention:** `refs/heads/afk-saved/<turn_id>` (`PRESERVED_BRANCH_PREFIX = "afk-saved/"`, `MAX_PRESERVED_BRANCHES_PER_REPO = 5`)

